"""Non-destructive paper stock overlay for corrected reader pages."""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QLabel, QWidget

from mangacrisp_app.page_turn import PAPER_TINT_COLORS


class PaperSurfaceOverlay(QWidget):
    """A mouse-through static stock layer; hidden for unfiltered original art."""

    def __init__(self, viewport: QWidget) -> None:
        super().__init__(viewport)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._tint = "neutral"
        self._texture = True
        self.setGeometry(viewport.rect())
        viewport.installEventFilter(self)
        self.show()

    def set_appearance(self, *, tint: str, texture: bool, enabled: bool) -> None:
        self._tint = tint if tint in PAPER_TINT_COLORS else "neutral"
        self._texture = bool(texture)
        self.setVisible(bool(enabled))
        self.update()

    def eventFilter(self, watched: object, event: QEvent) -> bool:
        if watched is self.parentWidget() and event.type() == QEvent.Resize:
            self.setGeometry(self.parentWidget().rect())
        return super().eventFilter(watched, event)

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        try:
            paper = PAPER_TINT_COLORS[self._tint]
            if self._tint != "neutral":
                painter.fillRect(self.rect(), QColor(paper.red(), paper.green(), paper.blue(), 18))
            if self._texture:
                painter.setPen(QColor(255, 255, 255, 13))
                # Stable, sparse fibres: no frame-to-frame shimmer.
                for index in range(72):
                    x = (index * 89) % max(1, self.width())
                    y = (index * 53) % max(1, self.height())
                    painter.drawPoint(x, y)
        finally:
            painter.end()

def sampled_edge(image: QImage) -> QColor | None:
    """Median visible colour on the rim. Ignore art in the page interior."""
    if image.isNull():
        return None
    w, h = image.width() - 1, image.height() - 1
    pixels = []
    for index in range(1, 17):
        x, y = w * index // 17, h * index // 17
        for pair in ((x, 0), (x, h), (0, y), (w, y)):
            color = image.pixelColor(*pair)
            if color.alpha() >= 192:
                pixels.append(color.getRgb())
    if len(pixels) < 16:
        return None
    return QColor(*(sorted(row[i] for row in pixels)[len(pixels) // 2] for i in range(3)))


def apply_page_margin(label: QLabel, pixmap: QPixmap | None, enabled: bool) -> None:
    """Tint only the label behind the page and reuse the result across repaints."""
    key = pixmap.cacheKey() if enabled and pixmap is not None and not pixmap.isNull() else 0
    if getattr(label, "_margin_key", 0) == key:
        return
    color = sampled_edge(pixmap.toImage()) if key and pixmap is not None else None
    style = f"QLabel#pagePane {{ background-color: {color.name()}; }}" if color else ""
    if style != label.styleSheet():
        label.setStyleSheet(style)
    label._margin_key = key
