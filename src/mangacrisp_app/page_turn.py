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
    QPointF,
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
    QPolygonF,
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
TURN_SPEED_MULTIPLIERS = {"gentle": 1.28, "standard": 1.0, "quick": 0.72}
PAPER_TINT_COLORS = {
    "neutral": QColor(236, 237, 239),
    "warm": QColor(245, 231, 204),
    "ivory": QColor(250, 242, 221),
}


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
    interactive_finished = Signal(bool)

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
        self._turn_speed = "standard"
        self._paper_tint = "neutral"
        self._paper_texture = True
        self._paper_shadows = True
        self._grab_origin = QPointF(0.5, 0.78)
        self._interactive = False
        self._interactive_progress = 0.0
        self._interactive_vertical = 0.0
        self._settle_from = 0.0
        self._settle_to = 0.0
        self._settle_interactive = False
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

    def set_paper_appearance(
        self, *, speed: str = "standard", tint: str = "neutral", texture: bool = True, shadows: bool = True
    ) -> None:
        """Set visual-only options for following turns without touching images."""
        self._turn_speed = speed if speed in TURN_SPEED_MULTIPLIERS else "standard"
        self._paper_tint = tint if tint in PAPER_TINT_COLORS else "neutral"
        self._paper_texture = bool(texture)
        self._paper_shadows = bool(shadows)

    def set_grab_origin(self, origin: QPointF | None) -> None:
        """Use the click/gesture location to give the curl a physical bias."""
        if origin is None or self.width() <= 0 or self.height() <= 0:
            self._grab_origin = QPointF(0.5, 0.78)
            return
        self._grab_origin = QPointF(
            max(0.0, min(1.0, origin.x() / self.width())),
            max(0.0, min(1.0, origin.y() / self.height())),
        )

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
        self._interactive = False
        self._settle_interactive = False
        self._incoming = incoming
        self._mode = mode
        self._forward_from_left = bool(forward_from_left)
        base_duration = {
            "slide": SLIDE_DURATION_MS,
            "curl": CURL_DURATION_MS,
            "fade": FADE_DURATION_MS,
        }[mode]
        self._duration_ms = max(100, round(base_duration * TURN_SPEED_MULTIPLIERS[self._turn_speed]))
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

    def begin_interactive(
        self,
        incoming: QPixmap,
        mode: str = "curl",
        forward_from_left: bool = True,
        progress: float = 0.0,
    ) -> bool:
        """Show a page turn at a caller-controlled position.

        The reader owns the drag gesture and calls :meth:`set_interactive` for
        each mouse move.  This keeps the image and the page index transaction
        in the reader while allowing the paper to follow the pointer.
        """

        if mode != "curl":
            raise ValueError("interactive turns require curl mode")
        if self._outgoing.isNull() or not isinstance(incoming, QPixmap) or incoming.isNull():
            return False
        self._stop_clock()
        self._incoming = incoming
        self._mode = mode
        self._forward_from_left = bool(forward_from_left)
        self._interactive = True
        self._settle_interactive = False
        self.set_interactive(progress)
        self.setGeometry(self.parentWidget().rect() if self.parentWidget() else self.rect())
        self.raise_()
        self.show()
        self.update()
        return True

    def set_interactive(self, progress: float, vertical: float = 0.0) -> None:
        """Update a live curl from a normalized horizontal and vertical drag."""

        self._interactive_progress = max(0.0, min(1.0, float(progress)))
        self._interactive_vertical = max(-1.0, min(1.0, float(vertical)))
        self.update()

    def settle_interactive(self, commit: bool) -> bool:
        """Animate from the release position back or on to the next page."""

        if not self._interactive or self._incoming.isNull():
            return False
        self._interactive = False
        self._settle_interactive = True
        self._settle_from = self._interactive_progress
        self._settle_to = 1.0 if commit else 0.0
        remaining = abs(self._settle_to - self._settle_from)
        speed = TURN_SPEED_MULTIPLIERS.get(self._turn_speed, 1.0)
        self._duration_ms = round((130 + 160 * math.sqrt(remaining)) * speed)
        self._elapsed.start()
        self._end_timer.start(self._duration_ms)
        self._frame_timer.start()
        self.update()
        return True

    def cancel(self) -> None:
        """Stop a turn and release both surfaces without emitting ``finished``."""

        self._stop_clock()
        self._interactive = False
        self._settle_interactive = False
        self._interactive_progress = 0.0
        self._interactive_vertical = 0.0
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
        if self._settle_interactive:
            if self._duration_ms <= 0 or not self._elapsed.isValid():
                return self._settle_to
            elapsed = min(1.0, self._elapsed.nsecsElapsed() / (self._duration_ms * 1_000_000))
            eased = elapsed * elapsed * (3.0 - 2.0 * elapsed)
            return self._settle_from + (self._settle_to - self._settle_from) * eased
        if self._interactive:
            return self._interactive_progress
        if self._duration_ms <= 0 or not self._elapsed.isValid():
            return 1.0
        elapsed = min(1.0, self._elapsed.nsecsElapsed() / (self._duration_ms * 1_000_000))
        # Ease into and out of the turn to keep text readable at both ends.
        return elapsed * elapsed * (3.0 - 2.0 * elapsed)

    def _finish(self) -> None:
        if not self._elapsed.isValid():
            return
        if self._settle_interactive:
            committed = self._settle_to >= 0.5
            self.cancel()
            self.interactive_finished.emit(committed)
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
                self._paint_curl(painter, progress, width, height, self._interactive_vertical)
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

    def _paint_curl(
        self, painter: QPainter, progress: float, width: float, height: float,
        vertical_twist: float = 0.0,
    ) -> None:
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
        # The back uses the actual destination snapshot.  Narrow trapezoids
        # are individually clipped and shifted around the press vertical
        # coordinate: this is a low-cost curved strip mesh, not a rigid card
        # rotation.  It keeps ink recognisable while the paper turns.
        self._draw_back_mesh(
            painter, top_x, bottom_x, back_top, back_bottom, height, flap_strength,
            vertical_twist=vertical_twist,
        )
        painter.setOpacity(1.0)
        gradient = QLinearGradient(edge_top_x, edge_top_y, back_bottom, height)
        paper = PAPER_TINT_COLORS[self._paper_tint]
        gradient.setColorAt(0.0, QColor(paper.red(), paper.green(), paper.blue(), round(92 * flap_strength)))
        gradient.setColorAt(0.55, QColor(190, 190, 190, round(72 * flap_strength)))
        gradient.setColorAt(1.0, QColor(48, 48, 48, round((72 if self._paper_shadows else 30) * flap_strength)))
        painter.fillPath(flap, gradient)
        if self._paper_texture:
            painter.setPen(QColor(255, 255, 255, round(18 * flap_strength)))
            for index in range(24):
                y = ((index * 37) % 101) / 100.0 * height
                x = back_top + (back_bottom - back_top) * (y / height)
                painter.drawPoint(round(x), round(y))
        if self._paper_shadows:
            painter.setOpacity(0.14 * flap_strength)
            painter.setPen(QColor(20, 20, 20, round(120 * flap_strength)))
            painter.drawPath(flap)
        painter.restore()

    def _draw_back_mesh(
        self, painter: QPainter, top_x: float, bottom_x: float, back_top: float,
        back_bottom: float, height: float, strength: float, *, vertical_twist: float = 0.0,
    ) -> None:
        """Deform the live target page into short strips on the folded leaf."""
        width = float(self.width())
        strip_count = 16
        sign = -1.0 if self._forward_from_left else 1.0
        # An outer-corner grab pulls the fold farther from its hinge, while a
        # central grab remains restrained.  Together with y this uses the
        # complete click origin, not merely the navigation direction.
        horizontal_pull = 0.86 + abs(self._grab_origin.x() - 0.5) * 0.34
        for index in range(strip_count):
            a, b = index / strip_count, (index + 1) / strip_count
            # Pulling close to the chosen y produces a tighter bend there.
            bend_a = math.sin(math.pi * a) * (0.06 + abs(a - self._grab_origin.y()) * 0.13) * width * strength * horizontal_pull
            bend_b = math.sin(math.pi * b) * (0.06 + abs(b - self._grab_origin.y()) * 0.13) * width * strength * horizontal_pull
            outer_a = top_x + (bottom_x - top_x) * a
            outer_b = top_x + (bottom_x - top_x) * b
            inner_a = back_top + (back_bottom - back_top) * a + sign * bend_a
            inner_b = back_top + (back_bottom - back_top) * b + sign * bend_b
            twist_a = vertical_twist * math.sin(math.pi * a) * width * 0.10 * strength
            twist_b = vertical_twist * math.sin(math.pi * b) * width * 0.10 * strength
            inner_a += twist_a
            inner_b += twist_b
            y0, y1 = a * height, b * height
            quad = QPolygonF((QPointF(outer_a, y0), QPointF(outer_b, y1), QPointF(inner_b, y1), QPointF(inner_a, y0)))
            painter.save()
            painter.setClipRegion(QRegion(quad.toPolygon()), Qt.IntersectClip)
            painter.setOpacity(0.17 * strength)
            # Source strips are deliberately real target pixels rather than a
            # generic paper colour, so a spread never exposes a fake back.
            self._draw_surface(painter, QRectF(0.0, y0, width, y1 - y0), self._incoming)
            painter.restore()


__all__ = [
    "CURL_DURATION_MS",
    "FADE_DURATION_MS",
    "MAX_PAGE_SURFACE_PHYSICAL_PIXELS",
    "SLIDE_DURATION_MS",
    "PageTurnLayer",
    "capture_page_surface",
]
