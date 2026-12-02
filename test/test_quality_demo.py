from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtWidgets import QLabel

import mangacrisp_app.bookshelf as bookshelf_module
from mangacrisp_app.bookshelf import BookshelfWindow, quality_demo_pages
from mangacrisp_app.i18n import set_language
from mangacrisp_app.library import LibraryPaths, LibraryService, save_library_settings
from mangacrisp_app.quality_settings import (
    save_page_turn_mode,
    save_quality_preferences,
)


def _write_demo_assets(monkeypatch: pytest.MonkeyPatch, root: Path, count: int = 3) -> list[Path]:
    asset_dir = root / "quality_demo"
    asset_dir.mkdir(parents=True)
    pages: list[Path] = []
    for index in range(1, count + 1):
        path = asset_dir / f"{index:02d}.png"
        Image.new("RGB", (160, 240), (20 + index * 40, 60, 120)).save(path)
        pages.append(path)
    monkeypatch.setattr(bookshelf_module, "QUALITY_DEMO_DIR", asset_dir)
    return pages


def _bookshelf(tmp_path: Path, count: int = 0) -> BookshelfWindow:
    paths = LibraryPaths.for_base_dir(tmp_path / "state")
    save_library_settings(paths, library_dir_confirmed=True)
    library = LibraryService.open(paths)
    for index in range(count):
        folder = tmp_path / f"book-{index}"
        folder.mkdir()
        Image.new("RGB", (80, 120), (30 + index * 20, 80, 120)).save(folder / "001.png")
        library.register_local_book(folder)
    return BookshelfWindow(library)


def _close_bookshelf(window: BookshelfWindow, qapp) -> None:
    if window.active_reader is not None:
        window.active_reader.close()
        qapp.processEvents()
    window.close()
    window.library.close()
    qapp.processEvents()


@pytest.mark.parametrize("book_count", [0, 1])
def test_quality_demo_button_is_visible_for_empty_and_populated_bookshelves(
    qapp, tmp_path: Path, book_count: int
) -> None:
    set_language("en")
    window = _bookshelf(tmp_path, count=book_count)
    try:
        window.show()
        qapp.processEvents()
        assert window.quality_demo_button.isVisible()
        assert window.quality_demo_button.text() == "Image Quality Demo"
        assert window.quality_demo_button.objectName() == "secondaryButton"
    finally:
        _close_bookshelf(window, qapp)


def test_quality_demo_uses_embedded_reader_and_preserves_library_and_settings(
    qapp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_language("en")
    pages = _write_demo_assets(monkeypatch, tmp_path)
    paths = LibraryPaths.for_base_dir(tmp_path / "state")
    save_library_settings(paths, library_dir_confirmed=True)
    save_quality_preferences(
        paths.settings_path,
        ui_mode="manual",
        selected_preset="高画質",
        custom_presets=[],
    )
    save_page_turn_mode(paths.settings_path, "curl")
    settings_before = paths.settings_path.read_bytes()
    window = BookshelfWindow(LibraryService.open(paths))
    try:
        window.show()
        qapp.processEvents()
        window.quality_demo_button.click()
        qapp.processEvents()

        reader = window.active_reader
        assert reader is not None
        assert reader.embedded is True
        assert reader.parent() is window.stack
        assert reader.pages == pages
        assert reader.page_layout_mode == "single"
        assert reader.index == 0
        assert reader.auto_prefetch_default is True
        assert reader.page_turn_mode == "curl"
        assert reader.quality_preset_for_state == "自然"
        assert "Image Quality Demo" in reader.windowTitle()
        hint = reader.findChild(QLabel, "qualityDemoHint")
        assert hint is not None
        assert "Left/Right" in hint.text()

        reader.move_by(1)
        qapp.processEvents()
        assert reader.index == 1
        reader.invoke_reader_action("original")
        qapp.processEvents()
        assert reader.original_check.isChecked() is True
        reader.invoke_reader_action("original")
        qapp.processEvents()
        assert reader.original_check.isChecked() is False

        reader.close()
        qapp.processEvents()
        assert window.active_reader is None
        assert window.stack.currentWidget() is window.bookshelf_page
        assert window.list_widget.count() == 0
        assert paths.settings_path.read_bytes() == settings_before
        settings = json.loads(paths.settings_path.read_text(encoding="utf-8"))
        assert settings["quality"]["selected_preset"] == "高画質"
        assert settings["page_turn_mode"] == "curl"
    finally:
        _close_bookshelf(window, qapp)


def test_quality_demo_missing_asset_is_recoverable_without_library_changes(
    qapp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_language("en")
    _write_demo_assets(monkeypatch, tmp_path, count=2)
    window = _bookshelf(tmp_path)
    try:
        with pytest.raises(OSError, match="missing quality demo images"):
            quality_demo_pages()
        window.show()
        qapp.processEvents()
        window.quality_demo_button.click()
        qapp.processEvents()
        assert window.active_reader is None
        assert window.list_widget.count() == 0
        assert "Cannot open the image quality demo" in window.status_label.text()
        assert "03.png" in window.status_label.text()
    finally:
        _close_bookshelf(window, qapp)
