import sqlite3

import pytest
from PIL import Image
from PySide6.QtTest import QTest

from mangacrisp_app.bookshelf import BookshelfWindow
from mangacrisp_app.library import LibraryPaths, LibraryService, ReadingState, save_library_settings
from mangacrisp_app.reading_backup import export_reading_backup, preview_reading_restore, restore_reading_backup


@pytest.fixture
def shelf_data(tmp_path):
    paths = LibraryPaths.for_base_dir(tmp_path / "state")
    save_library_settings(paths, library_dir_confirmed=True)
    source = tmp_path / "images"
    source.mkdir()
    for i in range(4):
        Image.new("RGB", (200, 500)).save(source / f"{i}.png")
    library = LibraryService.open(paths)
    book = library.register_local_book(source)
    yield library, book
    library.close()


def test_fraction_compatibility_and_invalidation(shelf_data, tmp_path):
    library, book = shelf_data
    positions = library.reading_states
    state = ReadingState(book.id, 2, spread_mode="single")
    assert positions.vertical_fraction(book.id) is None
    positions.save(state, vertical_fraction=0.6)
    assert positions.vertical_fraction(book.id) == 0.6
    assert library.db.connection.execute("PRAGMA user_version").fetchone()[0] == 1
    backup = export_reading_backup(library, tmp_path / "records.json")
    positions.save(state, vertical_fraction=0.7)
    restore_reading_backup(library, preview_reading_restore(library, backup))
    assert positions.get(book.id).page_index == 2
    assert positions.vertical_fraction(book.id) is None
    positions.save(state, vertical_fraction=0.2)
    library.books.set_reading_status([book.id], "unread")
    assert positions.vertical_fraction(book.id) is None
    positions.save(state, vertical_fraction=0.3)
    positions.save(state)
    assert positions.vertical_fraction(book.id) is None
    positions.save(state, vertical_fraction=0.4)
    library.delete_book(book.id)
    assert positions.vertical_fraction(book.id) is None


def test_failed_fraction_write_rolls_back_both(shelf_data):
    library, book = shelf_data
    positions = library.reading_states
    before = positions.save(ReadingState(book.id, 1, "single"), vertical_fraction=0.25)
    library.db.connection.execute(
        "CREATE TRIGGER fail_insert BEFORE INSERT ON vertical_resume BEGIN SELECT RAISE(ABORT, 'failure'); END"
    )
    with pytest.raises(sqlite3.IntegrityError):
        positions.save(ReadingState(book.id, 2, "single"), vertical_fraction=0.7)
    assert positions.get(book.id) == before
    assert positions.vertical_fraction(book.id) == 0.25


def test_reopen_at_same_relative_position(shelf_data, qapp, monkeypatch):
    monkeypatch.setenv("MANGACRISP_VERTICAL_READER", "1")
    lib, book = shelf_data
    window = BookshelfWindow(lib)
    window.show()

    def open_reader():
        window.open_book(book.id)
        for _ in range(100):
            QTest.qWait(10)
            if window.active_reader is not None:
                break
        assert window.active_reader is not None
        QTest.qWait(70)
        return window.active_reader

    try:
        reader = open_reader()
        reader.select_page_layout("vertical")
        reader.vertical_reader.jump(2, 0.38)
        reader.close()
        qapp.processEvents()
        assert lib.reading_states.vertical_fraction(book.id) == pytest.approx(0.38, abs=0.002)
        window.resize(945, 705)
        reader = open_reader()
        assert reader.page_layout_mode == "vertical"
        assert reader.index == 2
        assert reader.vertical_reader.reading_fraction() == pytest.approx(0.38, abs=0.002)
    finally:
        window.close()
