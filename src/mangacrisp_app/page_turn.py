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

from PySide6.QtCore import (
    QElapsedTimer,
    QEvent,
    QRectF,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPixmap,
    QRegion,
    QWindow,
)
from PySide6.QtWidgets import QWidget

# A page-turn snapshot is a visible viewport framebuffer, not a decoded source
# page.  Keep the same order of magnitude as the reader's display decode cap so
# a Retina window cannot accidentally allocate an unbounded animation buffer.
MAX_PAGE_SURFACE_PHYSICAL_PIXELS = 8 * 1024 * 1024
SLIDE_DURATION_MS = 300
CURL_DURATION_MS = 320
FADE_DURATION_MS = 200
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
    :meth:`play`.  ``play`` returns ``False`` for a null surface and rejects
    an unknown mode with ``ValueError``. A natural
    animation end emits :attr:`finished` once and releases both pixmaps;
    :meth:`cancel` stops and releases them without emitting the signal.
    """

    finished = Signal()

    def __init__(self, viewport: QWidget) -> None:
        super().__init__(viewport)
        self.setObjectName("pageTurnLayer")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setGeometry(viewport.rect())
        viewport.installEventFilter(self)

        self._outgoing = QPixmap()
        self._incoming = QPixmap()
        self._mode = "slide"
        self._forward_from_left = True
        self._elapsed = QElapsedTimer()
        self._duration_ms = 0
        self._frame_window: QWindow | None = None
        self._frame_timer = QTimer(self)
        self._frame_timer.setTimerType(Qt.PreciseTimer)
        self._frame_timer.setInterval(16)
        self._frame_timer.timeout.connect(self.update)
        # An occluded Cocoa window may stop receiving display updates. Finish
        # the turn on time even when there are no pixels to present.
        self._end_timer = QTimer(self)
        self._end_timer.setSingleShot(True)
        self._end_timer.setTimerType(Qt.PreciseTimer)
        self._end_timer.timeout.connect(self._finish)
        self.hide()
        self.raise_()

    @property
    def outgoing_pixmap(self) -> QPixmap:
        return self._outgoing

    @property
    def incoming_pixmap(self) -> QPixmap:
        return self._incoming

    def hold(self, pixmap: QPixmap) -> None:
        """Set the opaque frame from which the next turn starts."""

        self._stop_clock()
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

        ``mode`` is ``"slide"``, ``"curl"``, or ``"fade"``.
        Existing animation is replaced silently; only the newly
        started animation may emit :attr:`finished`.
        """

        if mode not in {"slide", "curl", "fade"}:
            raise ValueError("mode must be 'slide', 'curl', or 'fade'")
        if self._outgoing.isNull() or not isinstance(incoming, QPixmap) or incoming.isNull():
            return False

        self._stop_clock()
        self._incoming = incoming
        self._mode = mode
        self._forward_from_left = bool(forward_from_left)
        self._duration_ms = {
            "slide": SLIDE_DURATION_MS,
            "curl": CURL_DURATION_MS,
            "fade": FADE_DURATION_MS,
        }[mode]
        self.setGeometry(self.parentWidget().rect() if self.parentWidget() else self.rect())
        self.raise_()
        self.show()
        self._elapsed.start()
        self._end_timer.start(self._duration_ms)
        window = self.window().windowHandle()
        if window is not None and QGuiApplication.platformName() == "cocoa":
            self._frame_window = window
            window.installEventFilter(self)
            window.requestUpdate()
        else:
            self._frame_timer.start()
        self.update()
        return True

    def cancel(self) -> None:
        """Stop a turn and release both surfaces without emitting ``finished``."""

        self._stop_clock()
        self._incoming = QPixmap()
        self._outgoing = QPixmap()
        self.hide()
        self.update()

    def eventFilter(self, watched: object, event: QEvent) -> bool:
        if watched is self._frame_window and event.type() == QEvent.UpdateRequest:
            self.update()
        elif watched is self.parentWidget() and event.type() == QEvent.Resize:
            self.setGeometry(self.parentWidget().rect())
        return super().eventFilter(watched, event)

    def _stop_clock(self) -> None:
        self._end_timer.stop()
        self._frame_timer.stop()
        self._elapsed.invalidate()
        if self._frame_window is not None:
            self._frame_window.removeEventFilter(self)
            self._frame_window = None

    def _frame_progress(self) -> float:
        elapsed = min(1.0, self._elapsed.nsecsElapsed() / (self._duration_ms * 1_000_000))
        # Ease into and out of the turn to keep text readable at both ends.
        return elapsed * elapsed * (3.0 - 2.0 * elapsed)

    def _finish(self) -> None:
        if not self._elapsed.isValid():
            return
        self.cancel()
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
            if self._incoming.isNull():
                self._draw_surface(painter, QRectF(0.0, 0.0, width, height), self._outgoing)
                return
            progress = self._frame_progress()
            if self._mode == "curl":
                self._paint_curl(painter, progress, width, height)
            elif self._mode == "fade":
                self._paint_fade(painter, progress, width, height)
            else:
                self._paint_slide(painter, progress, width, height)
        finally:
            painter.end()
        if self._frame_window is not None:
            self._frame_window.requestUpdate()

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
        # The incoming surface is the paper underneath.  A single crease moves
        # continuously from the free lower corner to the opposite top edge;
        # using one power curve for the top intercept keeps the opening corner
        # small without introducing a second phase or a jump in the flap.
        self._draw_surface(painter, QRectF(0.0, 0.0, width, height), self._incoming)
        if progress <= 0.0:
            self._draw_surface(painter, QRectF(0.0, 0.0, width, height), self._outgoing)
            return
        if progress >= 1.0:
            return

        # The bottom intercept advances linearly while the top intercept eases
        # in continuously.  At t=.1 the incoming surface is confined to the
        # lower corner; at t=.99 the remaining flat sheet is only a sliver.
        top_progress = progress**3.5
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
        else:
            flat.moveTo(0.0, 0.0)
            flat.lineTo(top_x, 0.0)
            flat.lineTo(bottom_x, height)
            flat.lineTo(0.0, height)
        flat.closeSubpath()

        painter.save()
        painter.setClipPath(flat, Qt.IntersectClip)
        self._draw_surface(painter, QRectF(0.0, 0.0, width, height), self._outgoing)
        painter.restore()

        # A folded back sheet follows that same crease.  Its width and opacity
        # are a smooth hump, so it is visible in the middle but cannot leave a
        # bright late triangle just before the natural completion frame.
        flap_strength = math.sin(math.pi * progress)
        offset = width * 0.32 * flap_strength
        edge_top_x, edge_top_y = top_x, 0.0
        if self._forward_from_left:
            back_top = max(0.0, edge_top_x - offset)
            back_bottom = max(0.0, bottom_x - offset)
        else:
            back_top = min(width, edge_top_x + offset)
            back_bottom = min(width, bottom_x + offset)
        flap = QPainterPath()
        flap.moveTo(edge_top_x, edge_top_y)
        flap.lineTo(bottom_x, height)
        if self._forward_from_left:
            flap.cubicTo(
                back_bottom + offset * 0.18,
                height,
                back_top + offset * 0.18,
                0.0,
                back_top,
                0.0,
            )
        else:
            flap.cubicTo(
                back_bottom - offset * 0.18,
                height,
                back_top - offset * 0.18,
                0.0,
                back_top,
                0.0,
            )
        flap.closeSubpath()

        painter.save()
        painter.setClipPath(flap, Qt.IntersectClip)
        # Paint only a restrained trace of the source image; the gradient is
        # the paper underside/shadow, not a second opaque page.
        painter.setOpacity(0.14 * flap_strength)
        self._draw_surface(painter, QRectF(0.0, 0.0, width, height), self._outgoing)
        painter.setOpacity(1.0)
        gradient = QLinearGradient(edge_top_x, edge_top_y, back_bottom, height)
        gradient.setColorAt(0.0, QColor(246, 246, 246, round(92 * flap_strength)))
        gradient.setColorAt(0.55, QColor(190, 190, 190, round(72 * flap_strength)))
        gradient.setColorAt(1.0, QColor(48, 48, 48, round(106 * flap_strength)))
        painter.fillPath(flap, gradient)
        painter.setOpacity(0.14 * flap_strength)
        painter.setPen(QColor(20, 20, 20, round(120 * flap_strength)))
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
