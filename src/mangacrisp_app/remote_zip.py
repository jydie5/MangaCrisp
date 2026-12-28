"""Bounded HTTP-range CBZ preview for WebDAV sources.

This never performs a normal download.  Callers either receive a few decoded
page bytes or ``RemoteZipRangeUnavailable`` and may then use the existing
staged full-download path exactly once.
"""
from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass

from .archive_utils import is_archive_image_member, natural_sort_key
from .remote_sources import (
    REMOTE_ZIP_DOWNLOAD_MAX_BYTES,
    RemoteItem,
    RemoteSourceError,
    WebDAVClient,
)

# This protects only the whole-archive identity asserted by a range response.
# Every actual response remains bounded to a tail, central directory, local
# header, or one page, and per-page limits below remain unchanged.
MAX_ARCHIVE_BYTES = REMOTE_ZIP_DOWNLOAD_MAX_BYTES
MAX_CENTRAL_DIRECTORY_BYTES = 8 * 1024 * 1024
MAX_ENTRY_BYTES = 80 * 1024 * 1024
MAX_COMPRESSED_PAGE_BYTES = 16 * 1024 * 1024
MAX_ENTRIES = 4_000


class RemoteZipRangeUnavailable(RemoteSourceError):
    """The caller can use the normal full-download path without duplication."""


@dataclass(frozen=True)
class RemoteZipPreviewPage:
    name: str
    ordinal: int
    data: bytes


@dataclass(frozen=True)
class _Entry:
    name: str
    ordinal: int
    flags: int
    method: int
    crc: int
    compressed: int
    expanded: int
    offset: int


@dataclass(frozen=True)
class RemoteZipPreviewSession:
    """One validated, memory-only ZIP index for short-lived range previews."""

    reader: WebDAVZipRangePreview
    item: RemoteItem
    total: int
    pages: tuple[_Entry, ...]

    @property
    def page_count(self) -> int:
        return len(self.pages)

    def page(self, index: int) -> RemoteZipPreviewPage:
        if not 0 <= index < self.page_count:
            raise RemoteZipRangeUnavailable("ページ番号が範囲外です。")
        entry = self.pages[index]
        return RemoteZipPreviewPage(entry.name, index, self.reader._extract(self.item, entry, self.total))


class WebDAVZipRangePreview:
    """Read first/resume images from a non-ZIP64 CBZ via verified ranges."""

    def __init__(self, client: WebDAVClient) -> None:
        self.client = client

    def open(self, item: RemoteItem) -> RemoteZipPreviewSession:
        """Verify an archive once, then permit one bounded request per page."""
        if item.is_directory or not item.relative_path.lower().endswith((".zip", ".cbz")):
            raise RemoteZipRangeUnavailable("ZIP/CBZ の範囲プレビューに対応していません。")
        if item.size is not None and not 0 < item.size <= MAX_ARCHIVE_BYTES:
            raise RemoteZipRangeUnavailable("アーカイブが範囲プレビューの上限を超えています。")
        tail_start = max(0, (item.size or MAX_ARCHIVE_BYTES) - 65_557)
        tail, total = self._range(item, tail_start, None if item.size is None else item.size - 1)
        if not 0 < total <= MAX_ARCHIVE_BYTES:
            raise RemoteZipRangeUnavailable("アーカイブが範囲プレビューの上限を超えています。")
        eocd = self._eocd(tail)
        if eocd is None:
            raise RemoteZipRangeUnavailable("ZIP の中央ディレクトリを読み取れません。")
        count, directory_size, directory_offset = eocd
        if not 0 < count <= MAX_ENTRIES or not 0 < directory_size <= MAX_CENTRAL_DIRECTORY_BYTES or directory_offset + directory_size > total:
            raise RemoteZipRangeUnavailable("ZIP の中央ディレクトリが上限を超えています。")
        directory, _ = self._range(item, directory_offset, directory_offset + directory_size - 1)
        entries = self._entries(directory, count)
        pages = tuple(sorted((entry for entry in entries if is_archive_image_member(entry.name) and not entry.name.endswith("/")), key=lambda entry: natural_sort_key(entry.name)))
        if not pages:
            raise RemoteZipRangeUnavailable("画像ページがありません。")
        return RemoteZipPreviewSession(self, item, total, pages)

    def preview(self, item: RemoteItem, *, resume_page_index: int | None = None, maximum_pages: int = 2) -> list[RemoteZipPreviewPage]:
        session = self.open(item)
        indexes = [0]
        if resume_page_index is not None and 0 <= resume_page_index < session.page_count and resume_page_index not in indexes:
            indexes.append(resume_page_index)
        return [session.page(index) for index in indexes[:max(1, maximum_pages)]]

    def _range(self, item: RemoteItem, start: int, end: int | None) -> tuple[bytes, int]:
        request = self.client._request(self.client._url_for(item.relative_path), "GET")
        request.add_header("Accept-Encoding", "identity")
        request.add_header("Range", f"bytes={start}-{end}" if end is not None else "bytes=-65557")
        if item.revision and item.revision.startswith('"'):
            request.add_header("If-Match", item.revision)
        with self.client._open(request) as response:
            if response.status != 206:
                raise RemoteZipRangeUnavailable("この接続先は範囲取得に対応していません。")
            received_revision = response.headers.get("ETag")
            if item.revision and received_revision != item.revision:
                raise RemoteZipRangeUnavailable("リモート本が更新されました。")
            content_range = response.headers.get("Content-Range", "")
            parsed = self._content_range(content_range)
            if parsed is None:
                raise RemoteZipRangeUnavailable("Content-Range が正しくありません。")
            actual_start, actual_end, total = parsed
            if (end is not None and (actual_start != start or actual_end != end)) or total > MAX_ARCHIVE_BYTES:
                raise RemoteZipRangeUnavailable("範囲取得の応答が一致しません。")
            expected = actual_end - actual_start + 1
            if (item.size is not None and total != item.size) or (end is None and expected > 65_557):
                raise RemoteZipRangeUnavailable("ZIP のファイルサイズが一致しません。")
            if expected <= 0 or expected > MAX_CENTRAL_DIRECTORY_BYTES + MAX_COMPRESSED_PAGE_BYTES + 65_557:
                raise RemoteZipRangeUnavailable("範囲取得のサイズが大きすぎます。")
            data = response.read(expected + 1)
            if len(data) != expected:
                raise RemoteZipRangeUnavailable("範囲取得が途中で終了しました。")
            return data, total

    @staticmethod
    def _content_range(value: str) -> tuple[int, int, int] | None:
        try:
            unit, values = value.split(" ", 1)
            bounds, total = values.split("/", 1)
            start, end = bounds.split("-", 1)
            result = int(start), int(end), int(total)
            return result if unit.lower() == "bytes" and 0 <= result[0] <= result[1] < result[2] else None
        except ValueError:
            return None

    @staticmethod
    def _eocd(data: bytes) -> tuple[int, int, int] | None:
        marker = b"PK\x05\x06"
        offset = data.rfind(marker)
        if offset < 0 or offset + 22 > len(data):
            return None
        disk, cd_disk, count_disk, count, size, position, comment = struct.unpack_from("<HHHHIIH", data, offset + 4)
        if offset + 22 + comment != len(data) or disk or cd_disk or count != count_disk:
            return None
        if count == 0xFFFF or size == 0xFFFFFFFF or position == 0xFFFFFFFF:
            raise RemoteZipRangeUnavailable("ZIP64 は範囲プレビューに未対応です。")
        return count, size, position

    @staticmethod
    def _entries(data: bytes, count: int) -> list[_Entry]:
        entries: list[_Entry] = []
        offset = 0
        for ordinal in range(count):
            if offset + 46 > len(data) or data[offset:offset + 4] != b"PK\x01\x02":
                raise RemoteZipRangeUnavailable("ZIP 中央ディレクトリが正しくありません。")
            fields = struct.unpack_from("<HHHHHHIIIHHHHHII", data, offset + 4)
            flags, method, _time, _date, crc, compressed, expanded, name_len, extra_len, comment_len, disk, _internal, _external, local_offset = fields[2:]
            length = 46 + name_len + extra_len + comment_len
            if offset + length > len(data) or flags & 1 or method not in {0, 8} or disk or compressed > MAX_COMPRESSED_PAGE_BYTES or expanded > MAX_ENTRY_BYTES:
                raise RemoteZipRangeUnavailable("ZIP エントリが範囲プレビューに未対応です。")
            try:
                name = data[offset + 46:offset + 46 + name_len].decode("utf-8")
            except UnicodeDecodeError as exc:
                raise RemoteZipRangeUnavailable("ZIP のファイル名を読み取れません。") from exc
            if not name or name.startswith("/") or "\\" in name or any(part in {"", ".", ".."} for part in name.removesuffix("/").split("/")):
                raise RemoteZipRangeUnavailable("ZIP に安全でないパスがあります。")
            entries.append(_Entry(name, ordinal, flags, method, crc, compressed, expanded, local_offset))
            offset += length
        if offset != len(data):
            raise RemoteZipRangeUnavailable("ZIP 中央ディレクトリが正しくありません。")
        return entries

    def _extract(self, item: RemoteItem, entry: _Entry, total: int) -> bytes:
        header, _ = self._range(item, entry.offset, entry.offset + 29)
        if len(header) != 30 or header[:4] != b"PK\x03\x04":
            raise RemoteZipRangeUnavailable("ZIP ローカルヘッダーが正しくありません。")
        _version, flags, method, _time, _date, _crc, _comp, _expanded, name_len, extra_len = struct.unpack_from("<HHHHHIIIHH", header, 4)
        start = entry.offset + 30 + name_len + extra_len
        if (flags != entry.flags or method != entry.method or start < entry.offset or start + entry.compressed > total
                or name_len != len(entry.name.encode("utf-8")) or entry.compressed == 0):
            raise RemoteZipRangeUnavailable("ZIP エントリが一致しません。")
        compressed, _ = self._range(item, start, start + entry.compressed - 1)
        try:
            data = compressed
            if entry.method == 8:
                stream = zlib.decompressobj(-15)
                data = stream.decompress(compressed, entry.expanded + 1)
                if not stream.eof or stream.unconsumed_tail or stream.unused_data:
                    raise RemoteZipRangeUnavailable("ZIP ページの展開サイズが一致しません。")
        except zlib.error as exc:
            raise RemoteZipRangeUnavailable("ZIP ページを展開できません。") from exc
        if len(data) != entry.expanded or len(data) > MAX_ENTRY_BYTES or (zlib.crc32(data) & 0xFFFFFFFF) != entry.crc:
            raise RemoteZipRangeUnavailable("ZIP ページの検証に失敗しました。")
        return data
