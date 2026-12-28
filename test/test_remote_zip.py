from __future__ import annotations

import io
import zipfile

import pytest

from mangacrisp_app.remote_sources import RemoteItem
from mangacrisp_app.remote_zip import RemoteZipRangeUnavailable, WebDAVZipRangePreview


def _archive() -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as bundle:
        bundle.writestr("001.png", b"first")
        bundle.writestr("002.png", b"resume")
    return output.getvalue()


class _Preview(WebDAVZipRangePreview):
    def __init__(self, data: bytes, *, ranges: bool = True, archive_size: int | None = None) -> None:
        self.data = data
        self.ranges = ranges
        self.archive_size = archive_size or len(data)
        self.requests: list[tuple[int, int | None]] = []

    def _range(self, item, start, end):  # type: ignore[no-untyped-def,override]
        if not self.ranges:
            raise RemoteZipRangeUnavailable("range unsupported")
        self.requests.append((start, end))
        if end is None or (start == max(0, self.archive_size - 65_557) and end == self.archive_size - 1):
            start, end = max(0, len(self.data) - 65_557), len(self.data) - 1
        assert 0 <= start <= end < len(self.data)
        return self.data[start : end + 1], self.archive_size


def test_range_preview_selects_first_and_resume_without_full_download() -> None:
    data = _archive()
    item = RemoteItem("source", "book.cbz", "book.cbz", False, "etag", len(data))
    result = _Preview(data).preview(item, resume_page_index=1)
    assert [(page.name, page.ordinal, page.data) for page in result] == [
        ("001.png", 0, b"first"), ("002.png", 1, b"resume"),
    ]


def test_preview_session_reuses_verified_index_for_next_and_previous_pages() -> None:
    data = _archive()
    item = RemoteItem("source", "book.cbz", "book.cbz", False, '"etag"', len(data))
    reader = _Preview(data)

    session = reader.open(item)
    assert session.page_count == 2
    assert len(reader.requests) == 2  # ZIP tail and central directory only.

    assert session.page(1).data == b"resume"
    assert session.page(0).data == b"first"
    # Each selected page needs only a local header and its own compressed data.
    assert len(reader.requests) == 6


def test_range_preview_never_falls_back_to_a_full_download() -> None:
    data = _archive()
    item = RemoteItem("source", "book.cbz", "book.cbz", False, "etag", len(data))
    with pytest.raises(RemoteZipRangeUnavailable):
        _Preview(data, ranges=False).preview(item)


def test_range_supports_directories_deflate_and_natural_page_order() -> None:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as book:
        book.writestr("巻/", b"")
        book.writestr("巻/10.png", b"ten")
        book.writestr("巻/2.png", b"two" * 900)
    data = output.getvalue()
    item = RemoteItem("s", "a.cbz", "a.cbz", False, '"v1"', len(data))
    result = _Preview(data).preview(item, resume_page_index=1)
    assert [page.data for page in result] == [b"two" * 900, b"ten"]


def test_standard_zip_preview_allows_archive_above_legacy_750_mib_limit() -> None:
    data = _archive()
    large_size = 801 * 1024 * 1024
    item = RemoteItem("source", "large.cbz", "large.cbz", False, '"etag"', large_size)

    result = _Preview(data, archive_size=large_size).preview(item)

    assert [(page.name, page.data) for page in result] == [("001.png", b"first")]


def test_zip64_preview_skips_gracefully_without_requesting_full_download() -> None:
    data = bytearray(_archive())
    eocd = data.rfind(b"PK\x05\x06")
    assert eocd >= 0
    data[eocd + 8:eocd + 12] = b"\xff\xff\xff\xff"
    item = RemoteItem("source", "zip64.cbz", "zip64.cbz", False, '"etag"', len(data))

    with pytest.raises(RemoteZipRangeUnavailable, match="ZIP64"):
        _Preview(bytes(data)).preview(item)
