import zipfile
from pathlib import Path

import pytest
from PIL import Image

from mangacrisp_app.library import LibraryPaths, LibraryService, ReadingState


def test_shelf_identity_survives_new_cache_name_and_failed_refresh(tmp_path: Path):
    library = LibraryService.open(LibraryPaths.for_base_dir(tmp_path / "library"))
    try:
        pic = tmp_path / "page.png"
        Image.new("RGB", (100, 180), "white").save(pic)
        def download(name):
            path = tmp_path / name
            with zipfile.ZipFile(path, "w") as cbz:
                for index in range(4):
                    cbz.write(pic, f"{index}.png")
            return path
        first = download("a.cbz")
        second = download("b.cbz")
        identity = "collection-a/vol1"
        book, = library.import_remote_books(first, identity, "rev-a", "旅 第1巻.cbz")
        assert book.title == "旅 第1巻"
        library.reading_states.save(ReadingState(book.id, 2))
        fresh, = library.import_remote_books(second, identity, "rev-b", "旅 第1巻.cbz")
        assert fresh.id == book.id and fresh.local_path == book.local_path
        assert library.reading_states.get(book.id).page_index == 2
        other, = library.import_remote_books(first, "collection-b/vol1", "rev-b", "旅 第1巻.cbz")
        assert other.id != book.id
        corrupt = tmp_path / "bad.cbz"
        corrupt.write_bytes(b"no pages")
        with pytest.raises((ValueError, RuntimeError, zipfile.BadZipFile)):
            library.import_remote_books(corrupt, identity, "rev-c", "旅 第1巻.cbz")
        assert Path(fresh.local_path).exists()
        assert library.books.get(book.id) == fresh
        assert library.reading_states.get(book.id).page_index == 2
    finally:
        library.close()
