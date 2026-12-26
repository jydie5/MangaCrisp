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
    def __init__(self, data: bytes, *, ranges: bool = True) -> None:
        self.data = data
        self.ranges = ranges

    def _range(self, item, start, end):  # type: ignore[no-untyped-def,override]
        if not self.ranges:
            raise RemoteZipRangeUnavailable("range unsupported")
        if end is None:
            start, end = max(0, len(self.data) - 65_557), len(self.data) - 1
        assert 0 <= start <= end < len(self.data)
        return self.data[start : end + 1], len(self.data)


def test_range_preview_selects_first_and_resume_without_full_download() -> None:
    data = _archive()
    item = RemoteItem("source", "book.cbz", "book.cbz", False, "etag", len(data))
    result = _Preview(data).preview(item, resume_page_index=1)
    assert [(page.name, page.ordinal, page.data) for page in result] == [
        ("001.png", 0, b"first"), ("002.png", 1, b"resume"),
    ]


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
