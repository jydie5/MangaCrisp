from __future__ import annotations

import json
import time
from contextlib import contextmanager
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton

import mangacrisp_app.viewer as viewer_module
from mangacrisp_app.bookshelf import BookshelfWindow
from mangacrisp_app.library import LibraryPaths, LibraryService, save_library_settings
from mangacrisp_app.quality_settings import (
    load_startup_preferences,
    save_quality_preferences,
    save_startup_preferences,
)


@pytest.fixture
def library_book(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(viewer_module, "DEFAULT_UPSCALE_DIR", tmp_path / "upscale")
    monkeypatch.setattr(viewer_module, "DISPLAY_CACHE_DIR", tmp_path / "display")
    monkeypatch.setattr(viewer_module, "realcugan_executable", lambda: None)
    paths = LibraryPaths.for_base_dir(tmp_path / "state")
    save_library_settings(paths, library_dir_confirmed=True)
    source = tmp_path / "pages"
    source.mkdir()
    for page in range(10):
        Image.new("RGB", (120, 180), (20 + page, 80, 140)).save(
            source / f"{page:03d}.png"
        )
    service = LibraryService.open(paths)
    try:
        book = service.register_local_book(source)
    finally:
        service.close()
    return paths, book


@contextmanager
def _launch(qapp, paths, **kwargs):
    shelf = BookshelfWindow(LibraryService.open(paths), **kwargs)
    try:
        shelf.show()
        qapp.processEvents()
        yield shelf
    finally:
        shelf.close()
        qapp.processEvents()


def _wait_for_open(shelf):
    deadline = time.monotonic() + 5
    while shelf._pending_open is not None and time.monotonic() < deadline:
        QTest.qWait(10)
    assert shelf._pending_open is None
    return shelf.active_reader


def _assert_shelf(window):
    assert window.active_reader is None
    assert window._pending_open is None
    assert window.stack.currentWidget() is window.bookshelf_page


def test_startup_resumes_immediate_jump_then_return_to_shelf_clears_it(
    qapp, library_book
):
    paths, book = library_book
    with _launch(qapp, paths) as first:
        _assert_shelf(first)
        assert first.auto_resume_action.isChecked()
        first.open_book(book.id)
        assert _wait_for_open(first).jump_to_page(6)
        # Quit before the position save timer fires.
    with _launch(qapp, paths) as second:
        resumed = _wait_for_open(second)
        assert second.stack.currentWidget() is resumed
        assert resumed.index == 5
        resumed.close()
        _assert_shelf(second)
    with _launch(qapp, paths) as third:
        _assert_shelf(third)


def test_startup_preserves_vertical_position(qapp, library_book, monkeypatch):
    monkeypatch.setenv("MANGACRISP_VERTICAL_READER", "1")
    paths, book = library_book
    with _launch(qapp, paths) as first:
        first.open_book(book.id)
        reader = _wait_for_open(first)
        reader.select_page_layout("vertical")
        reader.vertical_reader.jump(4, 0.38)
    with _launch(qapp, paths) as second:
        resumed = _wait_for_open(second)
        assert resumed.page_layout_mode == "vertical"
        assert resumed.index == 4
        assert resumed.vertical_reader.reading_fraction() == pytest.approx(
            0.38, abs=0.002
        )


def test_quitting_in_quality_demo_does_not_resume_a_book(qapp, library_book):
    paths, book = library_book
    with _launch(qapp, paths) as first:
        first.open_book(book.id)
        _wait_for_open(first).close()
        first.open_quality_demo()
        assert first.active_reader is not None
    with _launch(qapp, paths) as second:
        _assert_shelf(second)


def test_disable_persists_but_manual_open_still_restores_page(qapp, library_book):
    paths, book = library_book
    with _launch(qapp, paths) as first:
        first.auto_resume_action.trigger()
        assert not first.auto_resume_action.isChecked()
        first.open_book(book.id)
        assert _wait_for_open(first).jump_to_page(6)
    with _launch(qapp, paths) as second:
        _assert_shelf(second)
        assert not second.auto_resume_action.isChecked()
        second.auto_resume_action.trigger()
        second.open_book(book.id)
        assert _wait_for_open(second).index == 5
    with _launch(qapp, paths) as third:
        assert _wait_for_open(third).index == 5


def test_missing_source_falls_back_once_and_keeps_position(qapp, library_book):
    paths, book = library_book
    with _launch(qapp, paths) as first:
        first.open_book(book.id)
        assert _wait_for_open(first).jump_to_page(6)
    source = Path(book.local_path)
    moved = source.rename(source.with_name("moved"))
    with _launch(qapp, paths) as second:
        assert _wait_for_open(second) is None
        _assert_shelf(second)
        assert second.list_widget.item(0).data(Qt.UserRole) == book.id
    moved.rename(source)
    with _launch(qapp, paths) as third:
        _assert_shelf(third)
        third.open_book(book.id)
        assert _wait_for_open(third).index == 5


def test_explicit_bookshelf_skips_once_without_disabling_preference(qapp, library_book):
    paths, book = library_book
    save_startup_preferences(paths.settings_path, True, book.id)
    with _launch(qapp, paths, resume_on_startup=False) as shelf:
        _assert_shelf(shelf)
        assert shelf.auto_resume_action.isChecked()
    assert load_startup_preferences(paths.settings_path) == (True, None)


def test_can_cancel_pending_resume_without_opening_the_book(
    qapp, library_book, monkeypatch
):
    paths, book = library_book
    save_startup_preferences(paths.settings_path, True, book.id)
    monkeypatch.setattr(
        "mangacrisp_app.bookshelf.AvailabilityScan.take", lambda _: (0, {})
    )
    with _launch(qapp, paths) as shelf:
        assert shelf.stack.currentWidget() is not shelf.bookshelf_page
        shelf.stack.currentWidget().findChild(QPushButton).click()
        _assert_shelf(shelf)
    assert load_startup_preferences(paths.settings_path) == (True, None)


def test_startup_preferences_do_not_overwrite_other_settings(tmp_path):
    path = tmp_path / "settings.json"
    save_quality_preferences(
        path, ui_mode="simple", selected_preset="自然", custom_presets=[]
    )
    before = json.loads(path.read_text(encoding="utf-8"))
    assert load_startup_preferences(path) == (True, None)
    save_startup_preferences(path, True, "local:book")
    assert load_startup_preferences(path) == (True, "local:book")
    save_startup_preferences(path, False, "local:book")
    assert load_startup_preferences(path) == (False, None)
    assert json.loads(path.read_text(encoding="utf-8")) == {
        **before,
        "startup": {"auto_resume": False},
    }
