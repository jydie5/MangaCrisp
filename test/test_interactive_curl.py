from __future__ import annotations

import os
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtTest import QSignalSpy

from mangacrisp_app.image_viewport import SpreadViewport
from mangacrisp_app.page_turn import PageTurnLayer


def _surface(size, color: str) -> QPixmap:
    image = QPixmap(size)
    image.fill(QColor(color))
    return image


def _striped_surface(size) -> QPixmap:
    image = QPixmap(size)
    painter = QPainter(image)
    for x in range(size.width()):
        painter.fillRect(x, 0, 1, size.height(), QColor(30 + (x % 180), 90, 170))
    painter.end()
    return image


def _render(layer: PageTurnLayer) -> QPixmap:
    image = QPixmap(layer.size())
    image.fill(QColor("#111111"))
    layer.render(image)
    return image


def _view(qapp) -> SpreadViewport:
    viewport = SpreadViewport()
    viewport.setMinimumSize(0, 0)
    viewport.resize(240, 120)
    viewport.show()
    qapp.processEvents()
    return viewport


def test_interactive_curl_follows_release_and_emits_commit(qapp) -> None:
    viewport = _view(qapp)
    layer = PageTurnLayer(viewport)
    try:
        layer.hold(_surface(viewport.size(), "#d22a2a"))
        incoming = _surface(viewport.size(), "#2a62d2")
        assert layer.begin_interactive(incoming, progress=0.2)
        with patch.object(layer, "update"):
            layer.set_interactive(0.32, vertical=-0.4)
        assert layer._frame_progress() == 0.32
        assert layer._interactive_vertical == -0.4
        frame = _render(layer)
        assert frame.toImage().pixelColor(0, 119).name() != "#d22a2a"

        spy = QSignalSpy(layer.interactive_finished)
        assert layer.settle_interactive(False)
        assert spy.wait(1200)
        assert spy.count() == 1 and spy.at(0)[0] is False
        assert layer.outgoing_pixmap.isNull()

        layer.hold(_surface(viewport.size(), "#d22a2a"))
        assert layer.begin_interactive(incoming, progress=0.62)
        spy = QSignalSpy(layer.interactive_finished)
        assert layer.settle_interactive(True)
        assert spy.wait(1200)
        assert spy.count() == 1 and spy.at(0)[0] is True
    finally:
        layer.cancel()
        viewport.close()
        viewport.deleteLater()
        qapp.processEvents()


def test_interactive_curl_vertical_twist_changes_the_fold(qapp) -> None:
    viewport = _view(qapp)
    layer = PageTurnLayer(viewport)
    try:
        layer.hold(_surface(viewport.size(), "#d22a2a"))
        assert layer.begin_interactive(_striped_surface(viewport.size()), progress=0.48)
        with patch.object(layer, "_frame_progress", return_value=0.48), patch.object(
            layer, "_draw_back_mesh", wraps=layer._draw_back_mesh
        ) as mesh:
            layer.set_interactive(0.48, vertical=-0.75)
            _render(layer)
            layer.set_interactive(0.48, vertical=0.75)
            _render(layer)
        assert mesh.call_count >= 2
        assert {call.kwargs["vertical_twist"] for call in mesh.call_args_list[-2:]} == {-0.75, 0.75}
        assert layer._interactive_vertical == 0.75
    finally:
        layer.cancel()
        viewport.close()
        viewport.deleteLater()
        qapp.processEvents()
