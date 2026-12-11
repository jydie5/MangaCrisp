import zipfile
from unittest.mock import patch

import pytest
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from mangacrisp_app.bookshelf import reading_state_from_window
from mangacrisp_app.page_provider import open_pages_for_viewer
from mangacrisp_app.viewer import SpreadWindow


@pytest.fixture
def reader(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("MANGACRISP_VERTICAL_READER", "1")
    pages = []
    for i in range(12):
        path = tmp_path / f"{i}.png"
        Image.new("RGB", (160, 240 if i % 2 else 320), (10 * i, 20, 30)).save(path)
        pages.append(path)
    window = SpreadWindow(pages, "vertical", auto_prefetch=False, settings_path=tmp_path / "settings.json")
    window.show()
    QTest.qWait(50)
    window.select_page_layout("vertical")
    QTest.qWait(70)
    yield window
    window.close()
    qapp.processEvents()


def test_scroll_jump_decode_and_return(reader):
    area = reader.vertical_reader
    assert area.isVisible() and not reader.viewport.isVisible()
    assert reader.jump_to_page(6)
    assert reader.index == 5
    reader.handle_navigation_key(Qt.Key_Left)
    assert reader.index == 6 and not reader.page_turn_active
    for _ in range(80):
        if not area.labels[6].pixmap().isNull():
            break
        QTest.qWait(15)
    assert not area.labels[6].pixmap().isNull()
    assert len(area.labels) <= 5
    assert reading_state_from_window("test", reader).spread_mode == "single"
    reader.select_page_layout("single")
    assert reader.index == 6 and not area.labels
    reader.select_page_layout("vertical")
    assert reader.index == 6


def test_scroll_anchor_resize_zoom_and_original(reader):
    area = reader.vertical_reader
    reader.jump_to_page(4)
    bar = area.verticalScrollBar()
    bar.setValue(bar.value() + 100)
    before = area.geometry_model.anchor(bar.value())
    reader.zoom_in()
    reader.resize(900, 710)
    QTest.qWait(110)
    reader.original_check.setChecked(True)
    reader.original_check.setChecked(False)
    after = area.geometry_model.anchor(bar.value())
    assert before.index == after.index == 3
    assert after.fraction == pytest.approx(before.fraction, abs=0.003)
    reader.jump_to_page(12)
    assert reader.index == 11
    assert not reader.is_at_end()
    bar.setValue(bar.maximum())
    assert reader.is_at_end()


def test_drag_wheel_overlay_and_comparison(reader, qapp):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent

    area = reader.vertical_reader
    view = area.viewport()
    center = view.rect().center()
    bar = area.verticalScrollBar()
    QTest.mousePress(view, Qt.LeftButton, pos=center)
    QTest.mouseMove(view, center - QPoint(0, 60))
    QTest.mouseRelease(view, Qt.LeftButton, pos=center - QPoint(0, 60))
    assert bar.value() == 60 and not reader.reading_info_visible
    wheel = QWheelEvent(QPointF(center), QPointF(view.mapToGlobal(center)), QPoint(), QPoint(0, 120),
                        Qt.NoButton, Qt.ControlModifier, Qt.ScrollUpdate, False)
    qapp.sendEvent(view, wheel)
    assert area.zoom > 1
    assert reader.zoom_mode_combo.currentData() == "custom"
    QTest.mouseClick(view, Qt.LeftButton, pos=center)
    assert reader.reading_info_visible
    reader.dismiss_reading_overlay()
    reader.invoke_reader_action("width")
    assert area.zoom == 1.0
    assert reader.zoom_mode_combo.currentData() == "width"
    reader.select_page_layout("spread")
    assert reader.viewport.isVisible() and not area.isVisible()


def test_scroll_inside_page_does_not_request_decodes(reader):
    area = reader.vertical_reader
    reader.jump_to_page(5)
    with patch.object(reader, "render_label") as render:
        bar = area.verticalScrollBar()
        for _ in range(20):
            bar.setValue(bar.value() + 1)
        render.assert_not_called()
    assert area.labels[4].y() == -20


@pytest.mark.parametrize("suffix", ["zip", "pdf"])
def test_lazy_source_jump_skips_middle_pages(qapp, tmp_path, monkeypatch, suffix):
    monkeypatch.setenv("MANGACRISP_VERTICAL_READER", "1")
    source = tmp_path / f"book.{suffix}"
    image = Image.new("RGB", (90, 180), "orange")
    if suffix == "pdf":
        image.save(source, format="PDF", save_all=True, append_images=[image.copy() for _ in range(39)])
    else:
        page = tmp_path / "source.png"
        image.save(page)
        with zipfile.ZipFile(source, "w") as archive:
            for i in range(40):
                archive.write(page, f"{i:04d}.png")
    pages, cleanup = open_pages_for_viewer(source, pdf_cache_dir=tmp_path / "pdf")
    window = SpreadWindow(pages, "lazy", cleanup, auto_prefetch=False, settings_path=tmp_path / "settings.json")
    try:
        window.show()
        window.select_page_layout("vertical")
        window.jump_to_page(39)
        QTest.qWait(250)
        assert window.index == 38
        assert 38 in pages.extracted
        assert not set(range(8, 32)).intersection(pages.extracted)
        assert len(window.vertical_reader.labels) <= 5
    finally:
        window.close()


def test_flag_off_keeps_two_layouts(tmp_path, qapp, monkeypatch):
    monkeypatch.delenv("MANGACRISP_VERTICAL_READER", raising=False)
    page = tmp_path / "page.png"
    Image.new("RGB", (80, 80)).save(page)
    window = SpreadWindow([page], "normal", auto_prefetch=False, settings_path=tmp_path / "settings.json")
    try:
        assert set(window.layout_buttons) == {"spread", "single"}
        assert window.vertical_reader is None
    finally:
        window.close()
