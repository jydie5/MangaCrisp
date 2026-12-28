from __future__ import annotations

import json
import os
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget

from mangacrisp_app.quality_settings import save_voice_phrases
from mangacrisp_app.voice_controls import VoiceControls, voice_phrases


def test_voice_words_are_distinct_and_never_store_listening_state(tmp_path):
    assert voice_phrases([" NEXT", "next"], "ja") == ("次へ", "戻る")
    assert voice_phrases(["a,b", "b"], "en") == ("next", "back")
    assert voice_phrases([" 進む ", "前へ"], "ja") == ("進む", "前へ")
    path = tmp_path / "settings.json"
    path.write_text('{"language":"ja"}', encoding="utf-8")
    save_voice_phrases(path, ["次", "前"])
    assert json.loads(path.read_text(encoding="utf-8")) == {"language": "ja", "voice_phrases": ["次", "前"]}


def test_voice_requires_start_and_stops_when_inactive():
    app = QApplication.instance() or QApplication([])
    window = QWidget()
    window.image_host = window
    window.is_closing = False
    window.page_turn_step = lambda: 2
    window.move_by = Mock()
    factory = Mock()
    bridge = factory.return_value
    bridge.start.return_value = 1
    bridge.poll.side_effect = [1, 2, 3, 2, 4]
    ui = VoiceControls(window, window, QVBoxLayout(window), factory)
    window.show()
    app.processEvents()
    factory.assert_not_called()
    try:
        with patch.object(QApplication, "applicationState", return_value=Qt.ApplicationActive):
            ui.start("次へ", "戻る")
            for _ in range(5):
                ui.poll()
            assert ui.indicator.isVisible()
            assert [c.args[0] for c in window.move_by.call_args_list] == [2, -2]
            ui.application_changed(Qt.ApplicationInactive)
            ui.application_changed(Qt.ApplicationActive)
            assert not ui.indicator.isVisible()
            assert not ui.timer.isActive()
            bridge.start.assert_called_once()
            bridge.stop.assert_called_once()
    finally:
        ui.stop()
        window.close()
        window.deleteLater()
        app.processEvents()
