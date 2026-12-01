"""Lightweight page-turn painting for :class:`~.image_viewport.SpreadViewport`.

The reader keeps page selection, decoding, and correction outside this module.
``PageTurnLayer`` only paints two already-decoded surfaces while a page change
is in flight.  The outgoing surface is normally produced by
``capture_page_surface`` immediately before the labels are changed to the next
spread::

    layer.hold(capture_page_surface(viewport))
    layer.play(next_surface, mode="slide", forward_from_left=True)

The layer is intentionally a transparent, mouse-through child of the viewport;
it is an animation surface, not a second input or reader state owner.
"""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QRectF,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPixmap,
    QRegion,
)
from PySide6.QtWidgets import QWidget

# A page-turn snapshot is a visible viewport framebuffer, not a decoded source
# page.  Keep the same order of magnitude as the reader's display decode cap so
# a Retina window cannot accidentally allocate an unbounded animation buffer.
MAX_PAGE_SURFACE_PHYSICAL_PIXELS = 8 * 1024 * 1024
SLIDE_DURATION_MS = 180
CURL_DURATION_MS = 240
FADE_DURATION_MS = 160
PAGE_SURFACE_BACKGROUND = QColor(17, 17, 17, 255)


def _safe_device_pixel_ratio(widget: QWidget) -> float:
    try:
        dpr = float(widget.devicePixelRatioF())
    except (AttributeError, TypeError, ValueError):  # pragma: no cover - Qt fallback
        dpr = 1.0
    return dpr if math.isfinite(dpr) and dpr > 0.0 else 1.0


def _surface_dimensions(
    logical_width: int, logical_height: int, requested_dpr: float
) -> tuple[int, int, float] | None:
    """Choose bounded physical dimensions while retaining logical coverage."""

    if logical_width <= 0 or logical_height <= 0:
        return None
    requested_dpr = max(0.01, requested_dpr)
    logical_area = float(logical_width) * float(logical_height)
    effective_dpr = requested_dpr
    if logical_area * effective_dpr * effective_dpr > MAX_PAGE_SURFACE_PHYSICAL_PIXELS:
        effective_dpr = math.sqrt(MAX_PAGE_SURFACE_PHYSICAL_PIXELS / logical_area)
    if not math.isfinite(effective_dpr) or effective_dpr <= 0.0:
        return None

    # Floor both axes after selecting the DPR.  This is O(1), stays under the
    # cap even when a synthetic test supplies extreme dimensions, and avoids a
    # per-pixel decrement loop on a very wide 5K/8K surface.
    physical_width = max(1, math.floor(logical_width * effective_dpr))
    physical_height = max(1, math.floor(logical_height * effective_dpr))
    if physical_width * physical_height > MAX_PAGE_SURFACE_PHYSICAL_PIXELS:
        return None
    if physical_width > 2**31 - 1 or physical_height > 2**31 - 1:
        return None
    return physical_width, physical_height, effective_dpr


def capture_page_surface(viewport: QWidget) -> QPixmap:
    """Capture the visible page surface of ``viewport`` into a bounded pixmap.

    Only ``viewport.content`` and its normal page children are painted.  This
    is important for zoom/pan: ``SpreadViewport.content`` may be larger than
    the viewport and may be positioned at a negative offset, but the returned
    surface is always exactly the clipped, visible viewport area.  Sibling
    widgets (including a page-turn layer, controls, and status overlays) are
    never rendered.  Qt's clipped ``QWidget.render`` is used rather than a
    widget grab, so QLabel alignment, margins, styles, and device-pixel
    rounding remain identical to the reader.

    The returned pixmap has the viewport DPR (downsampled only when needed to
    stay within the physical-pixel budget) and an opaque #111111 background.
    ``QPixmap()`` is returned for a zero-area viewport or an allocation that
    Qt rejects; an oversized Retina surface is downsampled before allocation.
    """

    size = viewport.size()
    logical_width, logical_height = size.width(), size.height()
    if logical_width <= 0 or logical_height <= 0:
        return QPixmap()

    dimensions = _surface_dimensions(
        logical_width, logical_height, _safe_device_pixel_ratio(viewport)
    )
    if dimensions is None:
        return QPixmap()
    physical_width, physical_height, dpr = dimensions

    try:
        surface = QPixmap(physical_width, physical_height)
    except (MemoryError, OverflowError):  # pragma: no cover - allocator guard
        return QPixmap()
    if surface.isNull():
        return QPixmap()
    surface.setDevicePixelRatio(dpr)
    surface.fill(PAGE_SURFACE_BACKGROUND)

    content = getattr(viewport, "content", None)
    painter = QPainter(surface)
    try:
        if not isinstance(content, QWidget):
            return surface
        content_pos = content.pos()
        clip = viewport.rect().translated(-content_pos).intersected(content.rect())
        if not clip.isEmpty():
            content.render(
                painter,
                clip.topLeft() + content_pos,
                QRegion(clip),
                # The surrounding viewport owns the #111111 page gutter.  Do
                # not ask content to paint its default QWidget palette over the
                # already-filled gutter; DrawChildren still reproduces QLabel
                # borders, margins, and DPR rounding exactly.
                QWidget.DrawChildren,
            )
    finally:
        painter.end()
    return surface


class PageTurnLayer(QWidget):
    """Mouse-through animation surface for one already-decoded page turn.

    ``forward_from_left=True`` means the incoming page enters from the left
    while the current page exits to the right.  ``False`` mirrors the whole
    transition.  The caller owns the reader state and should update labels
    before or alongside :meth:`play`; the layer only covers that update for the
    duration of the animation.

    Call :meth:`hold` with an opaque viewport snapshot before
    :meth:`play`.  ``play`` returns ``False`` for an invalid mode or a null
    surface and does not emit :attr:`finished` in that case.  A natural
    animation end emits :attr:`finished` once and releases both pixmaps;
    :meth:`cancel` stops and releases them without emitting the signal.
    """

    finished = Signal()

    def __init__(self, viewport: QWidget) -> None:
        super().__init__(viewport)
        self.setObjectName("pageTurnLayer")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setGeometry(viewport.rect())
        viewport.installEventFilter(self)

        self._outgoing = QPixmap()
        self._incoming = QPixmap()
        self._progress = 0.0
        self._mode = "slide"
        self._forward_from_left = True
        self._animation = QVariantAnimation(self)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        # Linear progress makes the duration a direct, inspectable contract;
        # the fold geometry itself supplies the natural-looking easing.
        self._animation.setEasingCurve(QEasingCurve.Linear)
        self._animation.valueChanged.connect(self._on_animation_value)
        self._animation.finished.connect(self._on_animation_finished)
        self.hide()
        self.raise_()

    @property
    def animation(self) -> QVariantAnimation:
        """The QObject-owned animation, exposed for diagnostics/tests."""

        return self._animation

    @property
    def outgoing_pixmap(self) -> QPixmap:
        return self._outgoing

    @property
    def incoming_pixmap(self) -> QPixmap:
        return self._incoming

    def hold(self, pixmap: QPixmap) -> None:
        """Set the opaque frame from which the next turn starts."""

        self._animation.stop()
        self._progress = 0.0
        self._incoming = QPixmap()
        self._outgoing = pixmap if isinstance(pixmap, QPixmap) else QPixmap()
        if self._outgoing.isNull():
            self.hide()
        else:
            if self.parentWidget() is not None:
                self.setGeometry(self.parentWidget().rect())
            self.raise_()
            self.show()
        self.update()

    def play(
        self,
        incoming: QPixmap,
        mode: str = "slide",
        forward_from_left: bool = True,
    ) -> bool:
        """Animate the held outgoing surface into ``incoming``.

        ``mode`` is ``"slide"`` (180 ms), ``"curl"`` (240 ms), or ``"fade"``
        (160 ms). Existing animation is replaced silently; only the newly
        started animation may emit :attr:`finished`.
        """

        if mode not in {"slide", "curl", "fade"}:
            raise ValueError("mode must be 'slide', 'curl', or 'fade'")
        if self._outgoing.isNull() or not isinstance(incoming, QPixmap) or incoming.isNull():
            return False

        self._animation.stop()
        self._incoming = incoming
        self._mode = mode
        self._forward_from_left = bool(forward_from_left)
        self._progress = 0.0
        duration = {
            "slide": SLIDE_DURATION_MS,
            "curl": CURL_DURATION_MS,
            "fade": FADE_DURATION_MS,
        }[mode]
        self._animation.setDuration(duration)
        self.setGeometry(self.parentWidget().rect() if self.parentWidget() else self.rect())
        self.raise_()
        self.show()
        self._animation.start()
        self.update()
        return True

    def cancel(self) -> None:
        """Stop a turn and release both surfaces without emitting ``finished``."""

        self._animation.stop()
        self._progress = 0.0
        self._incoming = QPixmap()
        self._outgoing = QPixmap()
        self.hide()
        self.update()

    def eventFilter(self, watched: object, event: QEvent) -> bool:
        if watched is self.parentWidget() and event.type() == QEvent.Resize:
            self.setGeometry(self.parentWidget().rect())
        return super().eventFilter(watched, event)

    def _on_animation_value(self, value: Any) -> None:
        try:
            self._progress = min(1.0, max(0.0, float(value)))
        except (TypeError, ValueError):
            self._progress = 0.0
        self.update()

    def _on_animation_finished(self) -> None:
        # ``finished`` is only connected to QVariantAnimation.finished; cancel
        # uses stop(), so it cannot reach this path.  Clean up before notifying
        # integrators so a re-entrant slot cannot observe a stale surface.
        self._progress = 1.0
        self.hide()
        self._incoming = QPixmap()
        self._outgoing = QPixmap()
        self.update()
        self.finished.emit()

    def paintEvent(self, event) -> None:
        del event
        if self._outgoing.isNull():
            return
        width, height = float(self.width()), float(self.height())
        if width <= 0.0 or height <= 0.0:
            return

        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
            painter.setClipRect(self.rect())
            # Transparent child background; every point is then covered by one
            # of the two full-surface pixmaps in both transition modes.
            painter.setCompositionMode(QPainter.CompositionMode_Source)
            painter.fillRect(self.rect(), Qt.transparent)
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            progress = min(1.0, max(0.0, self._progress))
            if self._incoming.isNull():
                self._draw_surface(painter, QRectF(0.0, 0.0, width, height), self._outgoing)
                return
            if self._mode == "curl":
                self._paint_curl(painter, progress, width, height)
            elif self._mode == "fade":
                self._paint_fade(painter, progress, width, height)
            else:
                self._paint_slide(painter, progress, width, height)
        finally:
            painter.end()

    @staticmethod
    def _draw_surface(painter: QPainter, target: QRectF, pixmap: QPixmap) -> None:
        painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))

    def _paint_slide(self, painter: QPainter, progress: float, width: float, height: float) -> None:
        direction = 1.0 if self._forward_from_left else -1.0
        # Keep both surfaces at their exact native size.  An integer logical
        # displacement lands on an integer physical coordinate at common DPRs,
        # avoiding a one-pixel seam without scaling text or page gutters.
        outgoing_x = float(direction * round(progress * width))
        incoming_x = outgoing_x - direction * width
        self._draw_surface(painter, QRectF(outgoing_x, 0.0, width, height), self._outgoing)
        self._draw_surface(painter, QRectF(incoming_x, 0.0, width, height), self._incoming)

    def _paint_fade(self, painter: QPainter, progress: float, width: float, height: float) -> None:
        """Cross-fade two complete surfaces; direction has no visual effect."""

        target = QRectF(0.0, 0.0, width, height)
        self._draw_surface(painter, target, self._outgoing)
        painter.save()
        painter.setOpacity(progress)
        self._draw_surface(painter, target, self._incoming)
        painter.restore()

    def _paint_curl(self, painter: QPainter, progress: float, width: float, height: float) -> None:
        # The incoming surface is the paper underneath.  The current surface is
        # clipped to a moving diagonal flat sheet.  The crease starts at the
        # free lower corner and climbs through the sheet before it reaches the
        # far/top edge, so the first frames expose only a small corner.
        self._draw_surface(painter, QRectF(0.0, 0.0, width, height), self._incoming)
        if progress <= 0.0:
            self._draw_surface(painter, QRectF(0.0, 0.0, width, height), self._outgoing)
            return
        if progress >= 1.0:
            return

        # Keep the top half old during the opening corner phase.  A later top
        # edge phase lets the diagonal continue all the way across the page.
        top_progress = min(1.0, max(0.0, (progress - 0.55) / 0.45))
        corner_progress = progress**1.25
        left_y = height * (1.0 - corner_progress)
        if self._forward_from_left:
            top_x = top_progress * width
            bottom_x = progress * width
        else:
            top_x = width - top_progress * width
            bottom_x = width - progress * width

        flat = QPainterPath()
        if self._forward_from_left:
            flat.moveTo(top_x, 0.0)
            flat.lineTo(width, 0.0)
            flat.lineTo(width, height)
            flat.lineTo(bottom_x, height)
            flat.lineTo(0.0, left_y)
        else:
            flat.moveTo(0.0, 0.0)
            flat.lineTo(top_x, 0.0)
            flat.lineTo(width, left_y)
            flat.lineTo(bottom_x, height)
            flat.lineTo(0.0, height)
        flat.closeSubpath()

        painter.save()
        painter.setClipPath(flat, Qt.IntersectClip)
        self._draw_surface(painter, QRectF(0.0, 0.0, width, height), self._outgoing)
        painter.restore()

        # A folded back sheet travels from the free lower corner along the same
        # diagonal.  Its curved back is filled with a live source image and a
        # light-to-dark underside gradient; this keeps the fold legible over the
        # incoming surface without allocating an intermediate framebuffer.
        fade = min(1.0, progress / 0.12, (1.0 - progress) / 0.18)
        offset = min(width * 0.48, max(1.0, width * 0.60 * progress))
        offset_y = min(height * 0.40, max(1.0, height * 0.40 * progress))
        if top_progress > 0.0:
            edge_top_x, edge_top_y = top_x, 0.0
        elif self._forward_from_left:
            edge_top_x, edge_top_y = 0.0, left_y
        else:
            edge_top_x, edge_top_y = width, left_y
        if self._forward_from_left:
            back_top = max(0.0, edge_top_x - offset)
            back_bottom = max(0.0, bottom_x - offset)
            back_top_y = min(height, edge_top_y + offset_y)
        else:
            back_top = min(width, edge_top_x + offset)
            back_bottom = min(width, bottom_x + offset)
            back_top_y = min(height, edge_top_y + offset_y)
        flap = QPainterPath()
        flap.moveTo(edge_top_x, edge_top_y)
        flap.lineTo(bottom_x, height)
        if self._forward_from_left:
            flap.cubicTo(
                back_bottom + offset * 0.18,
                height,
                back_top + offset * 0.18,
                back_top_y,
                back_top,
                back_top_y,
            )
        else:
            flap.cubicTo(
                back_bottom - offset * 0.18,
                height,
                back_top - offset * 0.18,
                back_top_y,
                back_top,
                back_top_y,
            )
        flap.closeSubpath()

        painter.save()
        painter.setClipPath(flap, Qt.IntersectClip)
        # Paint the source image into the flap first; the gradient below is the
        # paper underside/shadow, not a separate bitmap or a per-frame buffer.
        self._draw_surface(painter, QRectF(0.0, 0.0, width, height), self._outgoing)
        gradient = QLinearGradient(edge_top_x, edge_top_y, back_bottom, height)
        gradient.setColorAt(0.0, QColor(255, 255, 255, round(180 * fade)))
        gradient.setColorAt(0.55, QColor(224, 224, 224, round(155 * fade)))
        gradient.setColorAt(1.0, QColor(72, 72, 72, round(205 * fade)))
        painter.fillPath(flap, gradient)
        painter.setOpacity(0.30 * fade)
        painter.setPen(QColor(20, 20, 20, round(220 * fade)))
        painter.drawPath(flap)
        painter.restore()


__all__ = [
    "CURL_DURATION_MS",
    "FADE_DURATION_MS",
    "MAX_PAGE_SURFACE_PHYSICAL_PIXELS",
    "SLIDE_DURATION_MS",
    "PageTurnLayer",
    "capture_page_surface",
]
