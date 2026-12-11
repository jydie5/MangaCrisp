from pathlib import Path
from threading import Event
from unittest.mock import patch

import pytest
from PIL import Image
from PySide6.QtTest import QTest

from mangacrisp_app import book_availability as probes
from mangacrisp_app.book_availability import Availability as A
from mangacrisp_app.bookshelf import BookshelfWindow
from mangacrisp_app.i18n import set_language
from mangacrisp_app.library import Book, LibraryPaths, LibraryService, save_library_settings


def wait_until(condition):
    for _ in range(200):
        if condition():
            return
        QTest.qWait(10)
    assert condition()


@pytest.fixture
def library_book(tmp_path, qapp):
    set_language("en")
    paths = LibraryPaths.for_base_dir(tmp_path / "state")
    save_library_settings(paths, library_dir_confirmed=True)
    library = LibraryService.open(paths)
    folder = tmp_path / "Sample"
    folder.mkdir()
    Image.new("RGB", (40, 60)).save(folder / "1.png")
    book = library.register_local_book(folder)
    yield library, book, folder
    library.close()


def test_only_local_path_metadata_is_checked(tmp_path):
    book = Book("1", "A", "missing.zip", str(tmp_path), "managed", "folder")
    with patch.object(Path, "iterdir", side_effect=AssertionError):
        assert probes.check_source(book) == A.AVAILABLE
        assert probes.check_source(book.with_updates(file_kind="pdf")) == A.INACCESSIBLE
        assert probes.check_source(book.with_updates(local_path=str(tmp_path / "gone"))) == A.MISSING
    with patch.object(Path, "stat", side_effect=PermissionError):
        assert probes.check_source(book) == A.INACCESSIBLE
    image = tmp_path / "page.png"
    image.touch()
    assert probes.check_source(book.with_updates(file_kind="image", local_path=str(image))) == A.AVAILABLE


def test_recheck_and_search_do_not_rescan_or_mutate_records(library_book):
    library, book, folder = library_book
    moved = folder.rename(folder.with_name("moved"))
    with patch.object(probes, "check_source", wraps=probes.check_source) as probe:
        shelf = BookshelfWindow(library)
        try:
            wait_until(lambda: not shelf._unchecked)
            assert "Missing" in shelf.list_widget.item(0).text()
            shelf._on_search_text_changed("nothing")
            shelf._refresh_book_view()
            assert not shelf.list_widget.count()
            shelf._on_search_text_changed("")
            shelf._refresh_book_view()
            assert "Missing" in shelf.list_widget.item(0).toolTip()
            assert probe.call_count == 1
            moved.rename(folder)
            shelf.recheck_action.trigger()
            wait_until(lambda: not shelf._unchecked)
            assert "Missing" not in shelf.list_widget.item(0).text()
            assert probe.call_count == 2
            assert library.books.get(book.id) == book
        finally:
            shelf.close()


def test_delayed_scan_does_not_override_a_new_reload(library_book, monkeypatch):
    library, book, _ = library_book
    entered, release = Event(), Event()

    def check(_):
        if not entered.is_set():
            entered.set()
            release.wait(5)
            return A.MISSING
        return A.AVAILABLE

    monkeypatch.setattr(probes, "check_source", check)
    shelf = BookshelfWindow(library)
    try:
        assert entered.wait(1)
        assert "Checking" in shelf.list_widget.item(0).text()
        shelf.reload_books()
        wait_until(lambda: not shelf._unchecked)
        release.set()
        wait_until(lambda: not shelf._scan._workers)
        assert shelf._scan.take()[1] == {}
        assert shelf._availability[book.id] == A.AVAILABLE
    finally:
        release.set()
        shelf.close()


def test_missing_at_open_never_falls_back_or_deletes(library_book):
    library, book, folder = library_book
    shelf = BookshelfWindow(library)
    try:
        wait_until(lambda: not shelf._unchecked)
        folder.rename(folder.with_name("moved"))
        with patch("mangacrisp_app.bookshelf.open_pages_for_viewer") as load:
            shelf.open_book(book.id)
            wait_until(lambda: shelf._pending_open is None)
            load.assert_not_called()
        assert "not found" in shelf.status_label.text()
        assert "Missing" in shelf.list_widget.item(0).text()
        assert library.books.get(book.id) == book
    finally:
        shelf.close()


def test_slow_probe_does_not_block_open_timeout_or_close(library_book, monkeypatch):
    library, book, _ = library_book
    release = Event()
    monkeypatch.setattr(probes, "check_source", lambda _: release.wait(5) or A.MISSING)
    shelf = BookshelfWindow(library)
    try:
        shelf.open_book(book.id)
        shelf._pending_open = (book, False, 0)
        shelf._finish_open_check()
        assert "Inaccessible" in shelf.list_widget.item(0).text()
        assert shelf.active_reader is None
        shelf.close()
        assert not shelf._scan_timer.isActive()
        assert not shelf._open_timer.isActive()
    finally:
        release.set()
