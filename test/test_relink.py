import sqlite3
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtWidgets import QFileDialog, QMessageBox

from mangacrisp_app.bookshelf import BookshelfWindow
from mangacrisp_app.correction_cache import output_cache_source_key
from mangacrisp_app.i18n import set_language
from mangacrisp_app.library import LibraryPaths, LibraryService, ReadingState, save_library_settings
from mangacrisp_app.relink import apply_relink, preview_relink


@pytest.fixture
def moved(tmp_path):
    paths = LibraryPaths.for_base_dir(tmp_path / "state")
    save_library_settings(paths, library_dir_confirmed=True)
    lib = LibraryService.open(paths)
    source = tmp_path / "Original"
    source.mkdir()
    for n in (10, 2):
        Image.new("RGB", (n, 8)).save(source / f"{n}.png")
    book = lib.register_local_book(source)
    book = lib.books.upsert(book.with_updates(reading_status="completed"))
    lib.reading_states.save(ReadingState(book.id, 1, spread_mode="single", reading_direction="ltr"))
    lib.bookmarks.add(book.id, 1, "Later", "Keep me")
    yield lib, book, source.rename(tmp_path / "Moved")
    lib.close()


def test_relink_preserves_records_and_external_files(moved):
    lib, book, path = moved
    preview = preview_relink(lib, book, path)
    assert [Path(p[0]).name for p in preview.pages] == ["2.png", "10.png"]
    apply_relink(lib, preview)
    updated = lib.books.get(book.id)
    assert updated == book.with_updates(local_path=str(path), source_uri=str(path))
    assert lib.reading_states.get(book.id) == preview.state
    assert tuple(lib.bookmarks.list_for_book(book.id)) == preview.bookmarks
    assert output_cache_source_key(path / "2.png") != output_cache_source_key(Path(book.local_path) / "2.png")
    assert lib.delete_book(book.id)
    assert (path / "2.png").is_file()


def test_single_image_relink(moved):
    lib, _, path = moved
    src = path / "2.png"
    book = lib.register_local_book(src)
    target = src.rename(path / "other.png")
    apply_relink(lib, preview_relink(lib, book, target))
    assert lib.books.get(book.id).local_path == str(target)


@pytest.mark.parametrize("case", ["managed", "type", "pages", "bookmark", "position", "duplicate", "restored"])
def test_refuse_unsafe_candidates(moved, case):
    lib, book, path = moved
    if case == "managed":
        path = path.rename(lib.paths.library_dir / "Managed")
    elif case == "type":
        path = path / "2.png"
    elif case == "pages":
        (path / "2.png").rename(path / "2.txt")
    elif case == "bookmark":
        lib.bookmarks.add(book.id, 2, "Outside")
    elif case == "position":
        lib.reading_states.save(ReadingState(book.id, 2))
    elif case == "duplicate":
        lib.register_local_book(path)
    elif case == "restored":
        Path(book.local_path).mkdir()
    with pytest.raises(ValueError):
        preview_relink(lib, book, path)
    assert lib.books.get(book.id) == book


@pytest.mark.parametrize("change", ["file", "marks", "database"])
def test_stale_or_failed_relink_leaves_original(moved, change):
    lib, book, path = moved
    preview = preview_relink(lib, book, path)
    if change == "file":
        Image.new("RGB", (16, 16)).save(path / "2.png")
    elif change == "marks":
        lib.bookmarks.add(book.id, 0, "New")
    else:
        lib.db.connection.execute(
            "CREATE TRIGGER fail AFTER UPDATE ON books BEGIN SELECT RAISE(ABORT, 'failure'); END"
        )
    with pytest.raises(sqlite3.IntegrityError if change == "database" else ValueError):
        apply_relink(lib, preview)
    assert not lib.db.connection.in_transaction
    assert lib.books.get(book.id) == book


def test_confirmation_defaults_to_cancel(moved, qapp, monkeypatch):
    lib, book, path = moved
    set_language("en")
    window = BookshelfWindow(lib)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(path))
    seen = []

    def cancel(dialog):
        assert dialog.defaultButton() == dialog.button(QMessageBox.Cancel)
        assert "page order cannot be verified" in dialog.informativeText()
        assert book.local_path in dialog.informativeText()
        assert str(path) in dialog.informativeText()
        seen.append(True)
        return QMessageBox.Cancel

    monkeypatch.setattr(QMessageBox, "exec", cancel)
    try:
        window.relink_book(book)
        assert seen and lib.books.get(book.id) == book
    finally:
        window.close()
