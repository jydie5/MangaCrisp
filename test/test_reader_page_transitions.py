from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from PIL import Image
from PySide6.QtGui import QColor, QImage, QPixmap

import mangacrisp_app.viewer as viewer_module
from mangacrisp_app.quality_settings import load_page_turn_mode
from mangacrisp_app.viewer import SpreadWindow


def _pages(root: Path, count: int = 10) -> list[Path]:
    pages = []
    for index in range(count):
        path = root / f"page-{index:04d}.png"
        Image.new("RGB", (120, 180), (20 + index * 8, 50, 140)).save(path)
        pages.append(path)
    return pages


@pytest.fixture
def reader(tmp_path: Path, qapp):
    window = SpreadWindow(
        _pages(tmp_path),
        "page transition test",
        cover_single=False,
        auto_prefetch=False,
        settings_path=tmp_path / "settings.json",
    )
    window.resize(1200, 800)
    window.show()
    qapp.processEvents()
    window.resize_quality_timer.stop()
    window.prefetch_request_timer.stop()
    yield window, tmp_path / "settings.json", qapp
    window.resize_quality_timer.stop()
    window.prefetch_request_timer.stop()
    window.display_warm_timer.stop()
    window.cache_maintenance_timer.stop()
    window.clear_queued_display_requests()
    window.visible_display_pool.waitForDone(2000)
    window.warm_display_pool.waitForDone(2000)
    if not window.is_closing:
        window.close()
    window.deleteLater()
    qapp.processEvents()


def test_page_turn_mode_is_loaded_and_saved_without_overwriting_quality_settings(reader) -> None:
    window, settings_path, _qapp = reader
    settings_path.write_text(
        json.dumps({"quality": {"ui_mode": "manual"}, "page_turn_mode": "curl"}),
        encoding="utf-8",
    )
    # Reload through a second reader so this also covers the persisted setting
    # boundary rather than only the in-memory combo state.
    window.close()
    window.deleteLater()
    window = SpreadWindow(
        _pages(settings_path.parent),
        "page transition settings",
        cover_single=False,
        auto_prefetch=False,
        settings_path=settings_path,
    )
    try:
        assert window.page_turn_mode == "curl"
        assert window.page_turn_mode_combo.currentData() == "curl"
        assert [window.page_turn_mode_combo.itemData(index) for index in range(window.page_turn_mode_combo.count())] == [
            "slide",
            "curl",
            "fade",
            "instant",
        ]
        window.page_turn_mode_combo.setCurrentIndex(window.page_turn_mode_combo.findData("instant"))
        assert load_page_turn_mode(settings_path) == "instant"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        assert settings["quality"]["ui_mode"] == "manual"
    finally:
        window.close()
        window.deleteLater()


@pytest.mark.parametrize(
    ("reading_direction", "step", "expected"),
    [
        ("rtl", 1, True),
        ("rtl", -1, False),
        ("ltr", 1, False),
        ("ltr", -1, True),
    ],
)
def test_page_turn_direction_follows_reading_direction(reading_direction: str, step: int, expected: bool) -> None:
    reader = SimpleNamespace(reading_direction=reading_direction)
    assert SpreadWindow._page_turn_forward_from_left(reader, step) is expected


def test_cold_turn_keeps_original_outgoing_surface_for_rapid_navigation(reader) -> None:
    window, _settings_path, _qapp = reader
    window.fast_resize_render = False
    outgoing = QPixmap(32, 32)
    outgoing.fill(QColor(230, 40, 60))
    window.left.setPixmap(outgoing)
    window.right.setPixmap(outgoing)
    with (
        patch.object(viewer_module, "capture_page_surface", return_value=outgoing),
        patch.object(viewer_module, "prefers_reduced_motion", return_value=False),
        patch.object(window, "_page_turn_surface_ready", return_value=True),
        patch.object(window, "_page_turn_target_ready", return_value=False),
        patch.object(window.page_turn_layer, "repaint") as repaint,
    ):
        window.move_by(2)
        assert window.index == 2
        assert window.page_turn_waiting
        repaint.assert_called_once()
        assert not window.page_turn_layer.outgoing_pixmap.isNull()
        first_outgoing = window.page_turn_layer.outgoing_pixmap.toImage().pixelColor(0, 0)
        window.on_display_image_done(("late-correction",), QImage(8, 8, QImage.Format_RGB32), 1)
        assert not window.left.pixmap().isNull()
        assert window.page_turn_layer.outgoing_pixmap.toImage().pixelColor(0, 0) == first_outgoing

        # A second turn changes the logical target but must not replace the
        # outgoing frame with a blank/incomplete destination.
        window.move_by(2)
        assert window.index == 4
        assert window.page_turn_waiting
        second_outgoing = window.page_turn_layer.outgoing_pixmap.toImage().pixelColor(0, 0)
        assert second_outgoing == first_outgoing

        window.move_by(2)
        window.move_by(2)
        assert window.index == 8
        window.move_by(2)  # clamped endpoint: retain the pending held frame
        assert window.page_turn_waiting
        endpoint_outgoing = window.page_turn_layer.outgoing_pixmap.toImage().pixelColor(0, 0)
        assert endpoint_outgoing == first_outgoing

    window.cancel_page_turn()
    assert not window.page_turn_waiting
    assert not window.page_turn_active
    assert not window.page_turn_layer.isVisible()


def test_shift_one_page_turn_is_always_instant(reader) -> None:
    window, _settings_path, _qapp = reader
    with patch.object(viewer_module, "prefers_reduced_motion", return_value=False):
        window.handle_reader_click("next", one_page=True)
    assert window.index == 1
    assert not window.page_turn_waiting
    assert not window.page_turn_active


def test_shift_interrupt_does_not_flash_when_cold_turn_is_waiting(reader) -> None:
    window, _settings_path, _qapp = reader
    window.fast_resize_render = False
    outgoing = QPixmap(32, 32)
    outgoing.fill(QColor(230, 40, 60))
    window.left.setPixmap(outgoing)
    window.right.setPixmap(outgoing)
    with (
        patch.object(viewer_module, "capture_page_surface", return_value=outgoing),
        patch.object(viewer_module, "prefers_reduced_motion", return_value=False),
        patch.object(window, "_page_turn_surface_ready", return_value=True),
        patch.object(window, "_page_turn_target_ready", return_value=False),
    ):
        window.move_by(2)
        assert window.page_turn_waiting
        window._move_by_instant(1)

    assert window.index == 3
    assert not window.page_turn_waiting
    assert not window.page_turn_active
    assert not window.left.pixmap().isNull()
    assert not window.right.pixmap().isNull()


def test_reduced_motion_disables_visual_turn_but_keeps_navigation(reader) -> None:
    window, _settings_path, _qapp = reader
    with patch.object(viewer_module, "prefers_reduced_motion", return_value=True):
        window.move_by(2)
    assert window.index == 2
    assert not window.page_turn_waiting
    assert not window.page_turn_active


def test_finish_keeps_incoming_frame_when_late_render_has_no_complete_pair(reader) -> None:
    window, _settings_path, _qapp = reader
    incoming = QPixmap(32, 32)
    incoming.fill(QColor(40, 120, 220))
    window.left.setPixmap(incoming)
    window.right.setPixmap(incoming)
    window.page_turn_active = True
    window.page_turn_old_surface = incoming

    def late_render(**_kwargs) -> None:
        # Model a correction/source identity change arriving exactly at the
        # animation endpoint: neither desired nor fallback is ready yet.
        for label in (window.left, window.right):
            window.desired_display_keys[id(label)] = ("late-desired", id(label))
            window.fallback_display_keys[id(label)] = ("late-fallback", id(label))
        window.apply_ready_spread_pixmaps()

    with patch.object(window, "render_spread", side_effect=late_render):
        window._page_turn_finished()

    assert not window.page_turn_active
    assert window.page_turn_old_surface is None
    assert not window.left.pixmap().isNull()
    assert not window.right.pixmap().isNull()


def test_warm_display_pass_waits_until_page_turn_finishes(reader) -> None:
    window, _settings_path, _qapp = reader
    window.page_turn_active = True
    with patch.object(window, "warm_display_pixmap_cache") as warm:
        window.warm_nearby_display_cache()
    warm.assert_not_called()
    assert window.display_warm_timer.isActive()

    window.page_turn_active = False
    window.display_warm_timer.stop()
    with patch.object(window, "warm_display_pixmap_cache") as warm:
        window.warm_nearby_display_cache()
    warm.assert_called_once()


@pytest.mark.parametrize("mode", ["slide", "curl", "fade"])
def test_late_correction_preserves_animation_then_reveals_corrected_pair(reader, mode):
    window, settings, app = reader
    window.fast_resize_render = False
    window.render_spread(high_quality=True)
    assert window.visible_display_pool.waitForDone(3000)
    app.processEvents()
    window.page_turn_mode_combo.setCurrentIndex(window.page_turn_mode_combo.findData(mode))
    with patch.object(viewer_module, "prefers_reduced_motion", return_value=False):
        window.invoke_reader_action("next")
    layer = window.page_turn_layer
    # Stop the monotonic completion deadline before any worker drain or event
    # processing can advance the visual turn past the correction checkpoint.
    end_timer = getattr(layer, "_end_timer", None)
    if end_timer is not None:
        end_timer.stop()
    assert window.visible_display_pool.waitForDone(3000)
    app.processEvents()
    assert window.page_turn_active and window.index == 2
    if end_timer is None:  # Compatibility with the pre-monotonic layer.
        layer.animation.pause()
    original_frame = layer.incoming_pixmap.cacheKey()
    for index in (2, 3):
        path = settings.parent / f"corrected-{index}.png"
        Image.new("RGB", (240, 360), (190, 40, 100)).save(path)
        window.processed_pages[index] = path
    window.render_spread(high_quality=True)
    assert window.visible_display_pool.waitForDone(3000)
    app.processEvents()
    assert layer.incoming_pixmap.cacheKey() == original_frame
    finish = getattr(layer, "_finish", None)
    if callable(finish):
        finish()
    else:  # Compatibility with the pre-monotonic layer during the transition.
        layer.animation.resume()
        layer.animation.setCurrentTime(layer.animation.duration())
    assert not window.page_turn_active and layer.isHidden()
    for label in (window.left, window.right):
        key = window.shown_display_keys[id(label)]
        assert key == window.desired_display_keys[id(label)]
        assert key != window.fallback_display_keys[id(label)]


def test_cover_to_spread_cold_turn_keeps_single_outgoing_pane(tmp_path: Path, qapp) -> None:
    pages = _pages(tmp_path, count=6)
    window = SpreadWindow(
        pages,
        "cover transition test",
        cover_single=True,
        auto_prefetch=False,
        settings_path=tmp_path / "settings.json",
    )
    window.resize(1200, 800)
    window.show()
    qapp.processEvents()
    window.fast_resize_render = False
    outgoing = QPixmap(32, 32)
    outgoing.fill(QColor(60, 180, 90))
    window.right.setPixmap(outgoing)
    try:
        with (
            patch.object(viewer_module, "capture_page_surface", return_value=outgoing),
            patch.object(viewer_module, "prefers_reduced_motion", return_value=False),
            patch.object(window, "_page_turn_surface_ready", return_value=True),
            patch.object(window, "_page_turn_target_ready", return_value=False),
        ):
            window.move_by(2)
            assert window.index == 1
            assert window.page_turn_waiting
            assert not window.right.pixmap().isNull()
    finally:
        window.close()
        window.deleteLater()
        qapp.processEvents()
