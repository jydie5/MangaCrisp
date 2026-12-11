"""Windowed vertical reading surface using the reader's existing decode pools."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QAbstractScrollArea, QLabel

from .vertical_layout import VerticalLayout


class VerticalReader(QAbstractScrollArea):
    def __init__(self, reader):
        super().__init__(reader.image_host)
        self.reader = reader
        self.geometry_model = VerticalLayout(len(reader.pages), 600)
        self.zoom = 1.0
        self.labels = {}
        self.visible = []
        self.wanted = ()
        self._busy = False
        self._press = None
        self._dragging = False
        self._jump = None
        self._at_end = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.refresh)
        self.setFocusPolicy(Qt.NoFocus)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.verticalScrollBar().setSingleStep(48)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setFrameShape(QAbstractScrollArea.NoFrame)
        self.viewport().setStyleSheet("background: #101010;")

    def scrollContentsBy(self, dx, dy):
        if not self._busy:
            if dy and self.reader.page_layout_mode == "vertical" and not self.reader.is_closing:
                self.reader.notify_page_changed()
            # Scrolling within the same set of pages only moves widgets. In
            # particular, never stat, decode or queue corrections per pixel.
            view = self.viewport()
            y = self.verticalScrollBar().value()
            if (view.height() > 0 and self.labels and self.geometry_model.requests(y, view.height()) == self.wanted
                    and list(self.geometry_model.visible(y, view.height())) == self.visible):
                left = max(0, (view.width() - self.geometry_model.width) // 2) - self.horizontalScrollBar().value()
                for i, label in self.labels.items():
                    label.move(left, self.geometry_model.bounds(i)[0] - y)
                self._update_end()
                return
            self.refresh()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._timer.start(0)

    def reading_fraction(self):
        top, bottom = self.geometry_model.bounds(self.reader.index)
        return max(0.0, min((bottom - top - 1) / (bottom - top),
                            (self.verticalScrollBar().value() - top) / (bottom - top)))

    def jump(self, index, fraction=0.0):
        self._jump = (index, fraction)
        self.refresh()
        self.reader.notify_page_changed()

    def _update_end(self):
        at_end = self.verticalScrollBar().value() + self.viewport().height() >= self.geometry_model.height
        if self._at_end != at_end:
            self._at_end = at_end
            self.reader.update_next_book_action()

    def set_zoom(self, zoom, anchor_y=0, mode="custom"):
        self.zoom = min(4.0, max(0.25, zoom))
        combo = self.reader.zoom_mode_combo
        blocked = combo.blockSignals(True)
        combo.setCurrentIndex(combo.findData(mode))
        combo.blockSignals(blocked)
        self.refresh(anchor_y)

    def wheelEvent(self, event):
        if event.modifiers() & (Qt.ControlModifier | Qt.MetaModifier):
            dy = event.angleDelta().y() or event.pixelDelta().y()
            if dy:
                self.set_zoom(self.zoom * (1.15 if dy > 0 else 1 / 1.15), event.position().y())
            event.accept()
        elif event.pixelDelta().y():
            bar = self.verticalScrollBar()
            bar.setValue(bar.value() - event.pixelDelta().y())
            event.accept()
        else:
            super().wheelEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press = event.position()
            self._dragging = False
            self._start = self.horizontalScrollBar().value(), self.verticalScrollBar().value()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._press is None:
            return
        delta = event.position() - self._press
        if self._dragging or delta.manhattanLength() > 6:
            self._dragging = True
            self.horizontalScrollBar().setValue(self._start[0] - round(delta.x()))
            self.verticalScrollBar().setValue(self._start[1] - round(delta.y()))

    def mouseReleaseEvent(self, event):
        from .viewer import reader_click_action

        if event.button() == Qt.LeftButton and self._press is not None and not self._dragging:
            self.reader.handle_reader_click(reader_click_action(
                event.position().x(), self.viewport().width(), self.reader.reading_direction
            ))
        elif event.button() == Qt.RightButton:
            self.reader.handle_reader_click("previous")
        self._press = None

    def clear(self):
        self._timer.stop()
        self._press = None
        self.visible = []
        self.wanted = ()
        for index in list(self.labels):
            self._drop(index)

    def _drop(self, index):
        label = self.labels.pop(index)
        for keys in (self.reader.desired_display_keys, self.reader.fallback_display_keys,
                     self.reader.shown_display_keys):
            keys.pop(id(label), None)
        label.clear()
        label.hide()
        label.deleteLater()

    def refresh(self, anchor_y=0):
        if self._busy or self.reader.is_closing or self.reader.page_layout_mode != "vertical":
            return
        self._busy = True
        try:
            self._layout(anchor_y)
        finally:
            self._busy = False

    def _layout(self, anchor_y):
        host, model = self.reader, self.geometry_model
        view = self.viewport()
        height = max(1, view.height())
        width = max(1, round(view.width() * self.zoom))
        bar, horizontal = self.verticalScrollBar(), self.horizontalScrollBar()
        old = bar.value()
        if self._jump is not None:
            index, fraction = self._jump
            top, bottom = model.bounds(index)
            old = top + fraction * (bottom - top)
            anchor_y = 0
            self._jump = None
        anchor = model.anchor(old + anchor_y)
        y = old
        # Refine only nearby estimates. More pages can enter after short images load.
        for _ in range(3):
            wanted = model.requests(y, height)
            sizes = {i: size for i in wanted if min(size := host.image_size(i)) > 0}
            y = max(0, round(model.update(anchor, width=width, sizes=sizes) - anchor_y))
            if model.requests(y, height) == wanted:
                break
        else:
            self._timer.start(0)
        bar.setPageStep(height)
        bar.setRange(0, max(model.bounds(len(host.pages) - 1)[0], model.height - height))
        bar.setValue(y)
        y = bar.value()
        horizontal.setPageStep(view.width())
        horizontal.setRange(0, max(0, width - view.width()))
        left = max(0, (view.width() - width) // 2) - horizontal.value()
        visible = list(model.visible(y, height)) or [model.anchor(y).index]
        wanted = model.requests(y, height)
        changed = visible != self.visible or wanted != self.wanted
        if changed or any(label.width() != width for label in self.labels.values()):
            host.clear_queued_visible_requests()
        self.visible, self.wanted = visible, wanted
        for index in set(self.labels).difference(wanted):
            self._drop(index)
        host.load_cached_outputs(visible)
        for index in wanted:
            if index not in self.labels:
                label = QLabel(view)
                label.setAttribute(Qt.WA_TransparentForMouseEvents)
                label.setAlignment(Qt.AlignCenter)
                label.setScaledContents(True)
                self.labels[index] = label
            label = self.labels[index]
            top, bottom = model.bounds(index)
            label.setGeometry(left, top - y, width, bottom - top)
            label.show()
            host.render_label(label, index, high_quality=True)
        self.apply_ready()
        self._update_end()
        if host.index != visible[0]:
            host.index = visible[0]
            host.notify_page_changed()
        if changed:
            host.invalidate_prefetch_for_navigation()
            host.request_prefetch()
            host.update_reading_info()
            host.update_next_book_action()
            from .viewer import page_progress_text
            host.statusBar().showMessage(page_progress_text(visible, len(host.pages)))
        host.zoom_value_label.setText(f"{self.zoom:.0%}")

    def apply_ready(self):
        host = self.reader
        for label in self.labels.values():
            desired = host.desired_display_keys.get(id(label))
            fallback = host.fallback_display_keys.get(id(label))
            key = desired if desired in host.display_pixmap_cache else fallback
            if key is not None and key in host.display_pixmap_cache and host.shown_display_keys.get(id(label)) != key:
                host.show_display_pixmap(label, key)
