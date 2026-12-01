from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap

from mangacrisp_app.image_viewport import SpreadViewport
from mangacrisp_app.page_turn import (
    CURL_DURATION_MS,
    FADE_DURATION_MS,
    MAX_PAGE_SURFACE_PHYSICAL_PIXELS,
    SLIDE_DURATION_MS,
    PageTurnLayer,
    capture_page_surface,
)


def _surface(size, color: str) -> QPixmap:
    pixmap = QPixmap(size)
    pixmap.fill(QColor(color))
    return pixmap


def _pixel(pixmap: QPixmap, x: int, y: int) -> QColor:
    return pixmap.toImage().pixelColor(x, y)


def _close(widget, qapp) -> None:
    widget.close()
    widget.deleteLater()
    qapp.processEvents()


def _small_viewport(qapp) -> SpreadViewport:
    viewport = SpreadViewport()
    # SpreadViewport's production minimum is useful in a window, but small
    # deterministic surfaces make animation direction easier to inspect.
    viewport.setMinimumSize(0, 0)
    viewport.resize(240, 120)
    viewport.show()
    qapp.processEvents()
    return viewport


def _render(layer: PageTurnLayer) -> QPixmap:
    frame = QPixmap(layer.size())
    frame.fill(QColor("#111111"))
    layer.render(frame)
    return frame


def test_capture_is_viewport_clipped_and_excludes_sibling_overlay(qapp) -> None:
    viewport = _small_viewport(qapp)
    try:
        viewport.left.setPixmap(_surface(viewport.left.size(), "#d22a2a"))
        viewport.right.setPixmap(_surface(viewport.right.size(), "#2a62d2"))
        qapp.processEvents()

        # This child is deliberately above the pages.  It is not part of
        # viewport.content and must not leak into a page-turn snapshot.
        overlay = PageTurnLayer(viewport)
        overlay.setGeometry(0, 0, viewport.width(), viewport.height())
        overlay.hold(_surface(viewport.size(), "#00aa55"))
        qapp.processEvents()
        captured = capture_page_surface(viewport)

        assert not captured.isNull()
        assert captured.deviceIndependentSize().toSize() == viewport.size()
        assert captured.size().width() * captured.size().height() <= MAX_PAGE_SURFACE_PHYSICAL_PIXELS
        assert _pixel(captured, 30, viewport.height() // 2).name() == "#d22a2a"
        assert _pixel(captured, viewport.width() - 30, viewport.height() // 2).name() == "#2a62d2"
        assert _pixel(captured, viewport.width() // 2, 0).name() != "#00aa55"
        overlay.cancel()
        _close(overlay, qapp)
    finally:
        _close(viewport, qapp)


def test_capture_remains_visible_size_after_zoom_pan_and_respects_pixel_budget(qapp) -> None:
    viewport = _small_viewport(qapp)
    try:
        viewport.left.setPixmap(_surface(viewport.left.size(), "#d22a2a"))
        viewport.right.setPixmap(_surface(viewport.right.size(), "#2a62d2"))
        viewport.set_zoom_factor(2.0)
        viewport.pan_by(-70, -20)
        qapp.processEvents()
        captured = capture_page_surface(viewport)
        assert captured.deviceIndependentSize().toSize() == viewport.size()

        viewport.resize(5000, 2000)
        qapp.processEvents()
        bounded = capture_page_surface(viewport)
        assert not bounded.isNull()
        assert bounded.width() * bounded.height() <= MAX_PAGE_SURFACE_PHYSICAL_PIXELS
        assert bounded.devicePixelRatio() <= viewport.devicePixelRatioF()
    finally:
        _close(viewport, qapp)


def test_hold_is_visible_mouse_through_and_paints_without_incoming(qapp) -> None:
    viewport = _small_viewport(qapp)
    try:
        layer = PageTurnLayer(viewport)
        outgoing = _surface(viewport.size(), "#d22a2a")
        layer.hold(outgoing)
        qapp.processEvents()
        assert layer.parentWidget() is viewport
        assert layer.testAttribute(Qt.WA_TransparentForMouseEvents)
        assert layer.focusPolicy() == Qt.NoFocus
        assert layer.isVisible()
        assert _pixel(_render(layer), 120, 60).name() == "#d22a2a"
        layer.cancel()
        assert not layer.isVisible()
        assert layer.outgoing_pixmap.isNull()
        _close(layer, qapp)
    finally:
        _close(viewport, qapp)


def test_slide_direction_and_duration_are_mirrored(qapp) -> None:
    viewport = _small_viewport(qapp)
    try:
        layer = PageTurnLayer(viewport)
        outgoing = _surface(viewport.size(), "#d22a2a")
        incoming = _surface(viewport.size(), "#2a62d2")
        layer.hold(outgoing)
        assert layer.play(incoming, "slide", forward_from_left=True)
        assert layer.animation.duration() == SLIDE_DURATION_MS
        layer.animation.setCurrentTime(SLIDE_DURATION_MS // 2)
        qapp.processEvents()
        frame = _render(layer)
        assert _pixel(frame, 30, 60).name() == "#2a62d2"
        assert _pixel(frame, 210, 60).name() == "#d22a2a"

        layer.hold(outgoing)
        assert layer.play(incoming, "slide", forward_from_left=False)
        layer.animation.setCurrentTime(SLIDE_DURATION_MS // 2)
        qapp.processEvents()
        frame = _render(layer)
        assert _pixel(frame, 30, 60).name() == "#d22a2a"
        assert _pixel(frame, 210, 60).name() == "#2a62d2"
        layer.cancel()
        _close(layer, qapp)
    finally:
        _close(viewport, qapp)


def test_fade_crossfades_without_direction_dependence(qapp) -> None:
    viewport = _small_viewport(qapp)
    try:
        layer = PageTurnLayer(viewport)
        outgoing = _surface(viewport.size(), "#d22a2a")
        incoming = _surface(viewport.size(), "#2a62d2")
        layer.hold(outgoing)
        assert layer.play(incoming, "fade", forward_from_left=True)
        assert layer.animation.duration() == FADE_DURATION_MS
        layer.animation.setCurrentTime(FADE_DURATION_MS // 2)
        qapp.processEvents()
        left_forward = _pixel(_render(layer), 120, 60)

        layer.hold(outgoing)
        assert layer.play(incoming, "fade", forward_from_left=False)
        layer.animation.setCurrentTime(FADE_DURATION_MS // 2)
        qapp.processEvents()
        left_reverse = _pixel(_render(layer), 120, 60)
        assert abs(left_forward.red() - left_reverse.red()) <= 2
        assert abs(left_forward.blue() - left_reverse.blue()) <= 2
        assert 35 < left_forward.red() < 220
        assert 35 < left_forward.blue() < 220
        layer.cancel()
        _close(layer, qapp)
    finally:
        _close(viewport, qapp)


def test_curl_has_diagonal_corner_fold_and_mirrored_paint(qapp) -> None:
    viewport = _small_viewport(qapp)
    try:
        layer = PageTurnLayer(viewport)
        outgoing = _surface(viewport.size(), "#d22a2a")
        incoming = _surface(viewport.size(), "#2a62d2")
        layer.hold(outgoing)
        assert layer.play(incoming, "curl", forward_from_left=True)
        assert layer.animation.duration() == CURL_DURATION_MS
        layer.animation.setCurrentTime(round(CURL_DURATION_MS * 0.10))
        qapp.processEvents()
        early = _render(layer)
        # The opening is a corner fold, not a full-height left-edge wipe.
        assert _pixel(early, 2, 8).name() == "#d22a2a"
        assert _pixel(early, 2, viewport.height() - 2).name() != "#d22a2a"
        layer.animation.setCurrentTime(CURL_DURATION_MS // 2)
        qapp.processEvents()
        forward = _render(layer)
        # The delayed top edge remains outgoing while the free lower corner
        # has already revealed the incoming surface/fold.
        assert _pixel(forward, viewport.width() - 20, 8).name() == "#d22a2a"
        assert _pixel(forward, 2, viewport.height() - 2).name() != "#d22a2a"

        layer.hold(outgoing)
        assert layer.play(incoming, "curl", forward_from_left=False)
        layer.animation.setCurrentTime(CURL_DURATION_MS // 2)
        qapp.processEvents()
        reverse = _render(layer)
        assert _pixel(reverse, 20, 8).name() == "#d22a2a"
        assert _pixel(reverse, viewport.width() - 3, viewport.height() - 2).name() != "#d22a2a"
        layer.cancel()
        _close(layer, qapp)
    finally:
        _close(viewport, qapp)


def test_cancel_has_no_finished_signal_and_natural_end_cleans_before_emit(qapp) -> None:
    viewport = _small_viewport(qapp)
    try:
        layer = PageTurnLayer(viewport)
        outgoing = _surface(viewport.size(), "#d22a2a")
        incoming = _surface(viewport.size(), "#2a62d2")
        finished = []
        layer.finished.connect(lambda: finished.append((layer.isVisible(), layer.outgoing_pixmap.isNull())))

        layer.hold(outgoing)
        layer.play(incoming, "slide")
        layer.cancel()
        qapp.processEvents()
        assert finished == []

        layer.hold(outgoing)
        layer.play(incoming, "slide")
        layer.animation.setCurrentTime(SLIDE_DURATION_MS)
        qapp.processEvents()
        assert finished == [(False, True)]
        _close(layer, qapp)
    finally:
        _close(viewport, qapp)
