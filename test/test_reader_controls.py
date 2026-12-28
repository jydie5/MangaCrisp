from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QElapsedTimer, QEvent, QPoint, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from mangacrisp_app.reader_widgets import ChoiceButton, ShortcutButton

# The navigation fixture owns the temporary page set and the fairly involved
# SpreadWindow cleanup.  Add the test directory explicitly so this file also
# works when pytest is invoked with only this module as its target.
_TEST_DIR = Path(__file__).resolve().parent
if str(_TEST_DIR) not in sys.path:
    sys.path.insert(0, str(_TEST_DIR))

from test_viewer_navigation import ViewerWindowTestCase


class ReaderControlsTests(ViewerWindowTestCase):
    """Regression coverage for the reader's center-click controls overlay."""

    def _action(self, name: str, *, overlay: bool = False) -> ShortcutButton:
        actions = self.window.reader_action_buttons[name]
        self.assertTrue(actions, f"reader action {name!r} has no buttons")
        if overlay:
            panel = self.window.reading_info_panel
            actions = [button for button in actions if panel.isAncestorOf(button)]
            self.assertTrue(actions, f"reader action {name!r} is missing from the overlay")
        button = actions[0]
        self.assertIsInstance(button, ShortcutButton)
        return button

    def _show_reader(self) -> None:
        self.window.show()
        self.application.processEvents()

    @patch("mangacrisp_app.viewer.prefers_reduced_motion", return_value=False)
    def test_paper_drag_restores_or_advances_one_spread(self, _motion) -> None:
        w = self.window
        w.page_turn_mode = "curl"
        w.reading_direction = "rtl"
        self._show_reader()

        def wait_for(predicate):
            deadline = QElapsedTimer()
            deadline.start()
            while not predicate() and deadline.elapsed() < 4000:
                QTest.qWait(20)
            self.assertTrue(predicate())

        wait_for(lambda: not w.resize_quality_timer.isActive() and w._interactive_turn_allowed()
                 and len(w._page_turn_labels()) == 2)
        saved = []
        w.page_changed_callback = saved.append
        for fraction, expected in [(0.25, 0), (0.33, 0), (0.65, 2), (-0.65, 0)]:
            with self.subTest(fraction=fraction):
                label = w.left if fraction > 0 else w.right
                start = label.rect().center()
                end = start + QPoint(round(w.viewport.width() * fraction), 0)
                before = w.index
                QTest.mousePress(label, Qt.LeftButton, pos=start)
                # Keep the press receiver even across the spread gutter. Native
                # cursor warping can deliver a move to another window on CI.
                move = QMouseEvent(QEvent.MouseMove, end.toPointF(), label.mapToGlobal(end).toPointF(),
                                   Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
                QApplication.sendEvent(label, move)
                wait_for(lambda: w.page_turn_interactive and w.page_turn_active)
                QTest.qWait(420)
                w.flush_page_changed()
                self.assertEqual(set(saved), {before})
                QTest.mouseRelease(label, Qt.LeftButton, pos=end)
                wait_for(lambda: not w.page_turn_active and not w.page_turn_waiting)
                self.assertEqual(w.index, expected)
                w.flush_page_changed()
                self.assertEqual(saved[-1], expected)
                saved.clear()

    def test_reader_controls_have_stable_action_and_choice_groups(self) -> None:
        self.assertFalse(hasattr(self.window, "action_bar"))

        expected_actions = {
            "previous",
            "next",
            "back_one",
            "forward_one",
            "settings",
            "original",
            "fullscreen",
            "layout",
            "help",
        }
        self.assertTrue(expected_actions.issubset(self.window.reader_action_buttons))
        for name in expected_actions:
            actions = self.window.reader_action_buttons[name]
            self.assertTrue(actions, f"reader action {name!r} has no buttons")
            self.assertTrue(all(isinstance(button, ShortcutButton) for button in actions))

        for name in ("原画", "自然", "クリーニング", "高画質"):
            self.assertIn(name, self.window.preset_buttons)
            self.assertIsInstance(self.window.preset_buttons[name], ChoiceButton)
        expected_layouts = {"spread", "single"}
        if os.environ.get("MANGACRISP_VERTICAL_READER", "1") == "1":
            expected_layouts.add("vertical")
        self.assertEqual(set(self.window.layout_buttons), expected_layouts)
        self.assertTrue(
            all(isinstance(button, QPushButton) for button in self.window.layout_buttons.values())
        )

        self.assertIsInstance(self.window.reading_info_panel, QWidget)
        self.assertFalse(self.window.reading_info_visible)
        self.assertEqual(
            self.window.reading_info_panel.isVisible(), self.window.reading_info_visible
        )

        overlay_actions = {
            name: self._action(name, overlay=True)
            for name in expected_actions
        }
        self.assertTrue(all(not button.isVisible() for button in overlay_actions.values()))

    def test_controls_are_visible_only_after_center_overlay_opens(self) -> None:
        self._show_reader()
        self.assertFalse(self.window.reading_info_panel.isVisible())
        next_button = self._action("next", overlay=True)
        self.assertFalse(next_button.isVisible())

        self.window.toggle_reading_info()
        self.application.processEvents()
        self.assertTrue(self.window.reading_info_panel.isVisible())
        self.assertTrue(next_button.isVisible())

    def test_center_click_opens_overlay_and_blank_click_dismisses_without_navigation(self) -> None:
        self._show_reader()
        self.window.index = 4

        # The last part of the left pane is in the reader's central 20% click
        # zone. Keep the click away from page edges so this exercises the
        # center overlay gesture itself.
        QTest.mouseClick(
            self.window.left,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            QPoint(self.window.left.width() - 10, self.window.left.height() // 2),
        )
        self.application.processEvents()
        self.assertTrue(self.window.reading_info_visible)
        self.assertTrue(self.window.reading_info_panel.isVisible())

        index_before_dismiss = self.window.index
        QTest.mouseClick(
            self.window.left,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            QPoint(20, 20),
        )
        self.application.processEvents()
        self.assertEqual(self.window.index, index_before_dismiss)
        self.assertFalse(self.window.reading_info_visible)
        self.assertFalse(self.window.reading_info_panel.isVisible())

    def test_overlay_navigation_actions_move_by_spread_and_one_page(self) -> None:
        self._show_reader()
        self.window.index = 4
        self.window.toggle_reading_info()
        self.application.processEvents()
        self.assertTrue(self.window.reading_info_visible)

        self._action("next", overlay=True).click()
        self.assertEqual(self.window.index, 6)
        self._action("previous", overlay=True).click()
        self.assertEqual(self.window.index, 4)
        self._action("forward_one", overlay=True).click()
        self.assertEqual(self.window.index, 5)
        self._action("back_one", overlay=True).click()
        self.assertEqual(self.window.index, 4)

    def _show_page_jump(self) -> None:
        self._show_reader()
        self.window.toggle_reading_info()
        self.application.processEvents()
        self.assertTrue(self.window.reading_info_visible)

    def _focus_page_input(self):
        spin = self.window.reading_page_spin
        line_edit = spin.lineEdit()
        self.assertIsNotNone(line_edit)
        spin.setFocus(Qt.FocusReason.OtherFocusReason)
        self.application.processEvents()
        self.assertTrue(spin.hasFocus() or line_edit.hasFocus())
        return line_edit

    def _type_page_input(self, text: str):
        line_edit = self._focus_page_input()
        line_edit.selectAll()
        QTest.keyClicks(line_edit, text)
        self.application.processEvents()
        return line_edit

    def test_page_jump_uses_one_based_physical_page_numbers(self) -> None:
        self._show_page_jump()
        self.window.index = 4
        self.window.update_reading_info()
        self.assertEqual(self.window.reading_page_spin.value(), 5)

        self.window.reading_page_spin.setValue(7)
        self.window.reading_page_jump_button.click()
        self.application.processEvents()

        # The fixture uses normal spreads, so physical page 7 is the first
        # page of the 7-8 spread and is stored as zero-based index 6.
        self.assertEqual(self.window.index, 6)
        self.assertEqual(self.window.visible_page_indexes(), [6, 7])
        self.assertEqual(self.window.reading_page_spin.value(), 7)

    def test_page_jump_focus_loss_preserves_input_until_go(self) -> None:
        self._show_page_jump()
        self.window.index = 4
        self.window.update_reading_info()
        line_edit = self._type_page_input("9")

        # Moving focus away (including the Tab path to the Go button) must
        # leave the input pending.  Only Go or Enter commits the jump.
        QTest.keyClick(line_edit, Qt.Key.Key_Tab)
        self.application.processEvents()
        self.assertEqual(self.window.index, 4)
        self.assertEqual(line_edit.text(), "9")

        self.window.reading_page_jump_button.click()
        self.application.processEvents()
        self.assertEqual(self.window.index, 8)
        self.assertTrue(self.window.reading_info_visible)

    def test_page_jump_enter_confirms_after_spinbox_focus(self) -> None:
        self._show_page_jump()
        self.window.index = 4
        self.window.update_reading_info()
        line_edit = self._type_page_input("9")

        QTest.keyClick(line_edit, Qt.Key.Key_Return)
        self.application.processEvents()
        self.assertEqual(self.window.index, 8)
        self.assertTrue(self.window.reading_info_visible)

    def test_page_jump_escape_cancels_input_and_closes_only_overlay(self) -> None:
        self._show_page_jump()
        self.window.index = 4
        self.window.update_reading_info()
        line_edit = self._type_page_input("9")
        QTest.keyClick(line_edit, Qt.Key.Key_Escape)
        self.application.processEvents()

        self.assertEqual(self.window.index, 4)
        self.assertEqual(self.window.reading_page_spin.value(), 5)
        self.assertEqual(line_edit.text(), "5")
        self.assertFalse(self.window.reading_info_visible)
        self.assertFalse(self.window.is_closing)

    def test_page_jump_outer_click_cancels_input_without_turning_page(self) -> None:
        self._show_page_jump()
        self.window.index = 4
        self.window.update_reading_info()
        line_edit = self._type_page_input("9")
        QTest.mouseClick(
            self.window.left,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            QPoint(20, self.window.left.height() // 2),
        )
        self.application.processEvents()

        self.assertEqual(self.window.index, 4)
        self.assertEqual(self.window.reading_page_spin.value(), 5)
        self.assertEqual(line_edit.text(), "5")
        self.assertFalse(self.window.reading_info_visible)

    def test_page_jump_updown_stays_pending_through_background_update(self) -> None:
        self._show_page_jump()
        self.window.index = 4
        self.window.update_reading_info()
        spin = self.window.reading_page_spin
        self._focus_page_input()

        for _ in range(3):
            QTest.keyClick(spin, Qt.Key.Key_Up)
        self.application.processEvents()
        self.assertEqual(self.window.index, 4)
        self.assertEqual(spin.value(), 8)
        self.assertEqual(spin.lineEdit().text(), "8")

        # Rendering/status updates must not overwrite an uncommitted arrow
        # change.  The page only moves after the explicit Go action.
        self.window.update_reading_info()
        self.assertEqual(self.window.index, 4)
        self.assertEqual(spin.value(), 8)
        self.assertEqual(spin.lineEdit().text(), "8")

        self.window.reading_page_jump_button.click()
        self.application.processEvents()
        self.assertEqual(self.window.index, 6)
        self.assertEqual(self.window.visible_page_indexes(), [6, 7])

    def test_page_jump_sync_restores_original_signal_block_state(self) -> None:
        self._show_page_jump()
        spin = self.window.reading_page_spin
        for initially_blocked in (False, True):
            spin.blockSignals(initially_blocked)
            try:
                self.window.sync_page_jump_spin(5)
                self.assertEqual(spin.signalsBlocked(), initially_blocked)
            finally:
                spin.blockSignals(False)

    def test_page_jump_boundary_pages_and_ltr_notify_callback(self) -> None:
        # N=19 exercises an odd final page in spread mode.  Physical page
        # numbers remain stable when the reading direction is changed to LTR.
        self.window.pages = self.pages[:19]
        self.window.processed_pages = list(self.window.pages)
        self.window.cover_single = True
        self.window.reading_direction = "ltr"
        self.window.spread_order = "ltr"
        self.window.page_layout_mode = "spread"
        self.window.reading_page_spin.setRange(1, 19)
        self.window.reading_page_input_dirty = False
        self.window.page_state_save_timer.stop()
        changed: list[int] = []
        self.window.page_changed_callback = changed.append

        self.window.index = 4
        self.assertTrue(self.window.jump_to_page(1))
        self.window.flush_page_changed()
        self.assertEqual(self.window.index, 0)
        self.assertEqual(self.window.visible_page_indexes(), [0])
        self.assertEqual(changed, [0])

        changed.clear()
        self.assertTrue(self.window.jump_to_page(19))
        self.window.flush_page_changed()
        self.assertEqual(self.window.index, 17)
        self.assertEqual(self.window.visible_page_indexes(), [17, 18])
        self.assertEqual(changed, [17])

    def test_page_jump_api_rejects_out_of_range_values(self) -> None:
        self.window.index = 4
        self.assertFalse(self.window.jump_to_page(0))
        self.assertFalse(self.window.jump_to_page(len(self.pages) + 1))
        self.assertEqual(self.window.index, 4)

    def test_page_jump_handles_cover_and_single_page_modes(self) -> None:
        self.window.cover_single = True
        self.assertTrue(self.window.jump_to_page(2))
        self.assertEqual(self.window.index, 1)
        self.assertEqual(self.window.visible_page_indexes(), [1, 2])

        self.window.set_page_layout("single")
        self.assertTrue(self.window.jump_to_page(7))
        self.assertEqual(self.window.index, 6)
        self.assertEqual(self.window.visible_page_indexes(), [6])

    def test_page_jump_prioritizes_arrival_spread_for_prefetch(self) -> None:
        self.window.prefetch_enabled = True
        self.window.prefetch_count_default = 2
        self.window.adaptive_prefetch_count = 2
        self.window.processed_pages = [None] * len(self.window.pages)
        with (
            patch("mangacrisp_app.viewer.realcugan_executable", return_value=self.root / "realcugan"),
            patch("mangacrisp_app.viewer.threading.Thread"),
        ):
            self.window.start_prefetch()
            self.assertTrue(self.window.prefetch_running)
            self.assertTrue(self.window.jump_to_page(7))

        self.assertEqual(self.window.correction_queue.priority[:2], [6, 7])

    def test_p_toggles_sidebar_without_a_bottom_toolbar(self) -> None:
        self._show_reader()
        self.assertTrue(self.window.controls_visible)
        self.assertTrue(self.window.controls_panel.isVisible())
        self.assertFalse(hasattr(self.window, "action_bar"))

        self.assertTrue(self.window.handle_navigation_key(Qt.Key.Key_P))
        self.application.processEvents()
        self.assertFalse(self.window.controls_visible)
        self.assertFalse(self.window.controls_panel.isVisible())
        self.assertFalse(hasattr(self.window, "action_bar"))

        # P is a toggle, so the reader can restore the sidebar.
        self.assertTrue(self.window.handle_navigation_key(Qt.Key.Key_P))
        self.assertTrue(self.window.controls_visible)
        self.assertTrue(self.window.controls_panel.isVisible())

    def test_fullscreen_keeps_center_overlay_available(self) -> None:
        self._show_reader()
        self.assertFalse(self.window.is_fullscreen)
        self.window.toggle_reading_info()
        self.application.processEvents()
        self.assertTrue(self.window.reading_info_panel.isVisible())

        self.window.toggle_fullscreen()
        self.application.processEvents()
        self.assertTrue(self.window.is_fullscreen)
        self.assertTrue(self.window.reading_info_panel.isVisible())

        self.window.toggle_fullscreen()
        self.application.processEvents()
        self.assertFalse(self.window.is_fullscreen)

    def test_embedded_fullscreen_keeps_center_overlay_available(self) -> None:
        host = QWidget()
        host.resize(1000, 760)
        embedded = self.window.__class__(
            self.pages,
            "embedded controls test",
            processed_pages=list(self.pages),
            cover_single=False,
            auto_prefetch=False,
            settings_path=self.root / "embedded-settings.json",
            embedded=True,
            parent=host,
        )
        try:
            host.show()
            embedded.show()
            self.application.processEvents()

            embedded.toggle_reading_info()
            self.application.processEvents()
            self.assertTrue(embedded.reading_info_panel.isVisible())

            embedded.toggle_fullscreen()
            self.application.processEvents()
            self.assertTrue(embedded.is_fullscreen)
            self.assertTrue(embedded.reading_info_panel.isVisible())

            embedded.toggle_fullscreen()
            self.application.processEvents()
            self.assertFalse(embedded.is_fullscreen)
        finally:
            embedded.close()
            embedded.deleteLater()
            host.close()
            host.deleteLater()
            self.application.processEvents()

    def test_o_and_v_keep_action_button_checked_state_in_sync(self) -> None:
        self._show_reader()
        self.window.toggle_reading_info()
        self.application.processEvents()
        original_button = self._action("original", overlay=True)
        self.assertTrue(original_button.isCheckable())
        self.assertFalse(original_button.isChecked())
        self.assertFalse(self.window.original_check.isChecked())

        self.assertTrue(self.window.handle_navigation_key(Qt.Key.Key_O))
        self.assertTrue(self.window.original_check.isChecked())
        self.assertTrue(original_button.isChecked())
        self.assertEqual(original_button.isChecked(), self.window.original_check.isChecked())

        self.assertTrue(self.window.handle_navigation_key(Qt.Key.Key_O))
        self.assertFalse(self.window.original_check.isChecked())
        self.assertFalse(original_button.isChecked())

        self.assertEqual(self.window.page_layout_mode, "spread")
        self.assertTrue(self.window.layout_buttons["spread"].isChecked())
        self.assertFalse(self.window.layout_buttons["single"].isChecked())
        self.assertTrue(self.window.handle_navigation_key(Qt.Key.Key_V))
        self.assertEqual(self.window.page_layout_mode, "single")
        self.assertFalse(self.window.layout_buttons["spread"].isChecked())
        self.assertTrue(self.window.layout_buttons["single"].isChecked())
        self.assertTrue(self.window.handle_navigation_key(Qt.Key.Key_V))
        self.assertEqual(self.window.page_layout_mode, "spread")
        self.assertTrue(self.window.layout_buttons["spread"].isChecked())
        self.assertFalse(self.window.layout_buttons["single"].isChecked())

    def test_native_shortcuts_work_without_a_bottom_toolbar(self) -> None:
        self._show_reader()
        self.window.setFocus(Qt.FocusReason.OtherFocusReason)
        self.window.index = 4
        self.assertFalse(hasattr(self.window, "action_bar"))

        QTest.keyClick(self.window, Qt.Key.Key_O)
        self.application.processEvents()
        self.assertTrue(self.window.original_check.isChecked())

        QTest.keyClick(self.window, Qt.Key.Key_V)
        self.application.processEvents()
        self.assertEqual(self.window.page_layout_mode, "single")

        QTest.keyClick(self.window, Qt.Key.Key_P)
        self.application.processEvents()
        self.assertFalse(self.window.controls_visible)

    def test_spinbox_and_combo_popup_arrows_do_not_turn_pages(self) -> None:
        self._show_reader()
        self.window.index = 4
        self.window.apply_settings_mode("manual", persist=False)
        self.application.processEvents()

        self.window.scale_spin.setFocus()
        self.application.processEvents()
        QTest.keyClick(self.window.scale_spin, Qt.Key.Key_Up)
        self.application.processEvents()
        self.assertEqual(self.window.index, 4)

        popup = None
        try:
            self.window.page_layout_combo.setFocus()
            self.window.page_layout_combo.showPopup()
            self.application.processEvents()
            popup = QApplication.activePopupWidget()
            self.assertIsNotNone(popup)
            QTest.keyClick(popup, Qt.Key.Key_Down)
            self.application.processEvents()
            self.assertEqual(self.window.index, 4)
        finally:
            if popup is not None:
                popup.close()
            self.window.page_layout_combo.hidePopup()
            self.application.processEvents()

    def test_escape_dismisses_reading_overlay_before_closing_reader(self) -> None:
        self._show_reader()
        self.window.toggle_reading_info()
        self.assertTrue(self.window.reading_info_visible)
        self.window.setFocus(Qt.FocusReason.OtherFocusReason)
        self.application.processEvents()

        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.application.processEvents()

        self.assertFalse(self.window.reading_info_visible)
        self.assertFalse(self.window.reading_info_panel.isVisible())
        self.assertFalse(self.window.is_closing)
        self.assertTrue(self.window.isVisible())

    def test_focused_settings_button_space_activates_without_page_turn(self) -> None:
        self._show_reader()
        self.window.index = 4
        self.assertTrue(self.window.controls_visible)
        self.window.toggle_reading_info()
        self.application.processEvents()
        settings_button = self._action("settings", overlay=True)
        settings_button.setFocus()
        self.application.processEvents()

        QTest.keyClick(settings_button, Qt.Key.Key_Space)
        self.application.processEvents()

        self.assertEqual(self.window.index, 4)
        self.assertFalse(self.window.controls_visible)
        self.assertFalse(self.window.controls_panel.isVisible())
        self.assertFalse(hasattr(self.window, "action_bar"))


    def test_escape_from_manual_input_closes_overlay_before_reader(self) -> None:
        self._show_reader()
        self.window.apply_settings_mode('manual', persist=False)
        self.application.processEvents()
        self.window.scale_spin.setFocus()
        self.window.toggle_reading_info()
        QTest.keyClick(self.window.scale_spin, Qt.Key_Escape)
        self.assertFalse(self.window.reading_info_visible)
        self.assertFalse(self.window.is_closing)


class PagePreviewAndPairingTests(ViewerWindowTestCase):
    def test_preview_only_commits_on_release_and_cancels_when_closed(self):
        self.window.set_page_layout("single")
        self.window.toggle_reading_info()
        slider = self.window.page_preview_slider
        slider.setSliderDown(True)
        slider.setValue(12)
        self.assertEqual(self.window.index, 0)
        self.assertEqual(self.window.preview_page_index, 11)
        slider.setSliderDown(False)
        self.assertEqual(self.window.index, 11)
        slider.setSliderDown(True)
        slider.setValue(4)
        self.window.dismiss_reading_overlay()
        slider.setSliderDown(False)
        self.assertEqual(self.window.index, 11)

    def test_section_changes_keep_later_boundary_and_agree_with_display(self):
        self.window.jump_to_page(13)
        self.window.shift_spread_segment(1)
        self.window.jump_to_page(5)
        self.window.shift_spread_segment(1)
        self.assertEqual(self.window.spread_segment_starts, (5, 13))
        self.assertEqual(self.window.visible_page_indexes(), [5, 6])
        self.assertEqual(set(self.window.spread_pane_indexes()), {5, 6})
        self.window.shift_spread_segment(-1)
        self.assertEqual(self.window.visible_page_indexes(), [4, 5])
        self.assertIn(13, self.window.spread_segment_starts)
        self.window.reset_spread_alignment()
        self.assertFalse(self.window.spread_segment_starts)


class FastModeTests(ViewerWindowTestCase):
    def test_fast_has_separate_cache_and_survives_original_comparison(self):
        from mangacrisp_app import fast_correction
        if not fast_correction.available():
            self.skipTest("optional OpenCV")
        window = self.window
        current = window.current_parameter_key()
        window.apply_preset(window.find_quality_preset("高速"), persist=False, request_prefetch=False)
        self.assertNotEqual(current, window.current_parameter_key())
        self.assertEqual(window.current_engine_settings(), {"model": "opencv", "scale": 2})
        window.original_check.setChecked(True)
        window.original_check.setChecked(False)
        self.assertEqual(window.current_parameter_key(), fast_correction.FAST_KEY)
        window.apply_preset(window.find_quality_preset("自然"), persist=False, request_prefetch=False)
        self.assertEqual(window.current_parameter_key(), current)


class PaperComparisonTests(ViewerWindowTestCase):
    def test_original_preset_clears_the_paper_bypass_without_erasing_settings(self):
        from PySide6.QtGui import QColor, QPixmap

        window = self.window
        window.paper_margin_check.setChecked(True)
        pixmap = QPixmap(60, 90)
        pixmap.fill(QColor("#e5e8eb"))
        window.left.setPixmap(pixmap)
        window.update_paper_appearance()
        self.assertIn("#e5e8eb", window.left.styleSheet())
        window.apply_preset(window.find_quality_preset("原画"), render=False, persist=False, request_prefetch=False)
        self.assertTrue(window.paper_surface_overlay.isHidden())
        self.assertEqual(window.left.styleSheet(), "")
        window.apply_preset(window.find_quality_preset("自然"), render=False, persist=False, request_prefetch=False)
        self.assertFalse(window.paper_surface_overlay.isHidden())
        self.assertTrue(window.paper_turn_preferences.match_margins)
