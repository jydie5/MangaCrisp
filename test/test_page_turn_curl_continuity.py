from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QPainter, QPixmap

from mangacrisp_app.image_viewport import SpreadViewport
from mangacrisp_app.page_turn import PageTurnLayer


def _solid(size, color: str) -> QPixmap:
    pixmap = QPixmap(size)
    pixmap.fill(QColor(color))
    return pixmap


def _layer(qapp) -> tuple[SpreadViewport, PageTurnLayer]:
    viewport = SpreadViewport()
    viewport.setMinimumSize(0, 0)
    viewport.resize(240, 120)
    viewport.show()
    qapp.processEvents()
    layer = PageTurnLayer(viewport)
    layer.hold(_solid(viewport.size(), "#d22a2a"))
    assert layer.play(_solid(viewport.size(), "#2a62d2"), "curl", True)
    return viewport, layer


def _frame(layer: PageTurnLayer, progress: float):
    # Paint the curl directly so p=.99 can be inspected without relying on a
    # wall-clock frame or letting the lifecycle finish and release surfaces.
    frame = QPixmap(layer.size())
    frame.fill(QColor("#111111"))
    painter = QPainter(frame)
    layer._paint_curl(painter, progress, float(layer.width()), float(layer.height()))
    painter.end()
    return frame.toImage()


def _difference_ratio(first, second, threshold: int = 16) -> float:
    changed = 0
    total = first.width() * first.height()
    for y in range(first.height()):
        for x in range(first.width()):
            a, b = first.pixelColor(x, y), second.pixelColor(x, y)
            if max(
                abs(a.red() - b.red()),
                abs(a.green() - b.green()),
                abs(a.blue() - b.blue()),
            ) > threshold:
                changed += 1
    return changed / total


def _red_pixels(image) -> int:
    return sum(
        1
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).red() > 180
        and image.pixelColor(x, y).blue() < 100
    )


def test_curl_is_continuous_through_the_old_phase_boundary(qapp) -> None:
    viewport, layer = _layer(qapp)
    try:
        before = _frame(layer, 0.549)
        after = _frame(layer, 0.551)
        # The crease has no special 0.55 branch: adjacent frames differ only
        # by the small physical movement of the swept diagonal.
        assert _difference_ratio(before, after) < 0.01
    finally:
        layer.cancel()
        viewport.close()
        viewport.deleteLater()
        qapp.processEvents()


def test_curl_corner_and_final_frames_do_not_flicker(qapp) -> None:
    viewport, layer = _layer(qapp)
    try:
        start = _frame(layer, 0.0)
        early = _frame(layer, 0.10)
        late = _frame(layer, 0.99)
        almost_done = _frame(layer, 0.999)
        final = _frame(layer, 1.0)

        total = viewport.width() * viewport.height()
        # The opening remains a lower-corner reveal, rather than a full-height
        # side peel, while the near-end frame contains no large old sheet.
        assert _red_pixels(start) == total
        assert _red_pixels(early) > total * 0.90
        assert _red_pixels(late) < total * 0.08
        assert _red_pixels(almost_done) < _red_pixels(late)
        assert _red_pixels(final) == 0
        assert _difference_ratio(almost_done, final) < 0.01
    finally:
        layer.cancel()
        viewport.close()
        viewport.deleteLater()
        qapp.processEvents()


def test_curl_direction_mirrors_without_a_late_fold_triangle(qapp) -> None:
    viewport, layer = _layer(qapp)
    try:
        forward = _frame(layer, 0.99)
        layer.hold(_solid(viewport.size(), "#d22a2a"))
        assert layer.play(_solid(viewport.size(), "#2a62d2"), "curl", False)
        reverse = _frame(layer, 0.99)
        # Mirroring swaps the location but not the amount of folded paper.
        assert abs(_red_pixels(forward) - _red_pixels(reverse)) <= viewport.width()
        assert reverse.pixelColor(viewport.width() - 1, viewport.height() // 2).blue() > 100
        assert forward.pixelColor(0, viewport.height() // 2).blue() > 100
    finally:
        layer.cancel()
        viewport.close()
        viewport.deleteLater()
        qapp.processEvents()
