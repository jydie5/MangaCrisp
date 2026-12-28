from __future__ import annotations

import io
import shutil
import struct
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from mangacrisp_app import library as library_module
from mangacrisp_app.library import LibraryPaths, LibraryService
from mangacrisp_app.page_provider import LazyZipPageList, open_pages_for_viewer


def _image_bytes(color: tuple[int, int, int]) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (40, 60), color).save(buffer, format="PNG")
    return buffer.getvalue()


def _write_zip(path: Path) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("pages/001.png", _image_bytes((220, 30, 40)))
        archive.writestr("pages/002.png", _image_bytes((30, 40, 220)))


def _corrupt_first_member(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        info = archive.infolist()[0]
    with path.open("r+b") as handle:
        handle.seek(info.header_offset + 26)
        name_length, extra_length = struct.unpack("<HH", handle.read(4))
        data_offset = info.header_offset + 30 + name_length + extra_length
        handle.seek(data_offset + 12)
        value = handle.read(1)
        assert value
        handle.seek(data_offset + 12)
        handle.write(bytes([value[0] ^ 0xFF]))


@pytest.fixture
def service(tmp_path: Path):
    library = LibraryService.open(LibraryPaths.for_base_dir(tmp_path / "state"))
    try:
        yield library
    finally:
        library.close()


def test_large_zip_stays_lazy_in_managed_storage(service, tmp_path, monkeypatch) -> None:
    source = tmp_path / "original.cbz"
    _write_zip(source)
    source_bytes = source.read_bytes()
    monkeypatch.setattr(library_module, "LARGE_ZIP_STREAM_THRESHOLD_BYTES", 1)

    registered = service.register_local_book(source)
    result = service.importer.import_book(registered)
    imported = service.books.get(registered.id)

    assert imported is not None
    assert imported.file_kind == "cbz"
    assert imported.page_count == 2
    assert Path(imported.local_path) == result.original_path
    assert result.original_path.is_file()
    assert result.original_path != source
    assert result.page_paths == []
    assert list(result.pages_dir.iterdir()) == []
    assert imported.cover_thumbnail_path is not None
    assert Path(imported.cover_thumbnail_path).is_file()
    assert source.read_bytes() == source_bytes

    pages, cleanup_dir = open_pages_for_viewer(Path(imported.local_path))
    try:
        assert isinstance(pages, LazyZipPageList)
        assert len(pages) == 2
        assert pages[1].is_file()
    finally:
        if cleanup_dir is not None:
            shutil.rmtree(cleanup_dir, ignore_errors=True)

    assert service.delete_book(imported.id)
    assert source.read_bytes() == source_bytes
    assert not result.book_dir.exists()


def test_large_zip_crc_failure_never_publishes_managed_copy(service, tmp_path, monkeypatch) -> None:
    source = tmp_path / "broken.zip"
    _write_zip(source)
    registered = service.register_local_book(source)
    _corrupt_first_member(source)
    monkeypatch.setattr(library_module, "LARGE_ZIP_STREAM_THRESHOLD_BYTES", 1)

    with pytest.raises(zipfile.BadZipFile, match="Bad CRC"):
        service.importer.import_book(registered)

    assert service.books.get(registered.id) is not None
    assert service.books.get(registered.id).local_path == str(source)
    assert source.is_file()
    assert not service.importer.book_dir_for_book(registered).exists()


def test_small_zip_keeps_existing_extracted_import(service, tmp_path) -> None:
    source = tmp_path / "small.zip"
    _write_zip(source)

    registered = service.register_local_book(source)
    result = service.importer.import_book(registered)
    imported = service.books.get(registered.id)

    assert imported is not None
    assert imported.file_kind == "folder"
    assert len(result.page_paths) == 2
    assert all(path.is_file() for path in result.page_paths)
