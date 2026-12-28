"""Explicit, reader-scoped voice actions. Never persist a listening state."""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
)

from mangacrisp_app.i18n import current_language, tr
from mangacrisp_app.platform.voice import VoiceBridge
from mangacrisp_app.quality_settings import load_settings_file, save_voice_phrases


def voice_phrases(saved: object, language: str) -> tuple[str, str]:
    default = ("next", "back") if language == "en" else ("次へ", "戻る")
    if not isinstance(saved, list) or len(saved) != 2:
        return default
    if any(not isinstance(s, str) or not s.strip() or len(s) > 32 or "," in s or "\0" in s for s in saved):
        return default
    if saved[0].strip().casefold() == saved[1].strip().casefold():
        return default
    return saved[0].strip(), saved[1].strip()


class VoiceControls(QObject):
    def __init__(self, reader, controls, layout, bridge_factory=VoiceBridge):
        super().__init__(reader)
        self.reader = reader
        self.bridge_factory = bridge_factory
        self.bridge = None
        self.button = QPushButton(tr("音声でページ送り…"), controls)
        self.button.clicked.connect(self.toggle)
        layout.addWidget(self.button)
        self.indicator = QPushButton(reader.image_host)
        self.indicator.setStyleSheet(
            "QPushButton {background: #60241e; color: white; border-radius: 14px; padding: 5px 12px;}"
        )
        self.indicator.move(14, 14)
        self.indicator.clicked.connect(self.stop)
        self.indicator.hide()
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.poll)
        app = QApplication.instance()
        app.applicationStateChanged.connect(self.application_changed)
        app.aboutToQuit.connect(self.stop)

    def application_changed(self, state):
        if state != Qt.ApplicationActive and self.bridge is not None:
            self.stop()

    def toggle(self):
        if self.bridge is not None:
            self.stop()
            return
        dialog = QDialog(self.reader)
        dialog.setWindowTitle(tr("音声でページ送り"))
        form = QFormLayout(dialog)
        form.addRow(QLabel(tr("この本を読んでいる間だけ、端末内で音声を認識します。")))
        forward, previous = voice_phrases(
            load_settings_file(self.reader.settings_path).get("voice_phrases"), current_language()
        )
        fields = [QLineEdit(forward), QLineEdit(previous)]
        for field, label in zip(fields, (tr("次のページ"), tr("前のページ"))):
            field.setMaxLength(32)
            form.addRow(label, field)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        confirm = buttons.addButton(tr("マイクをオンにする"), QDialogButtonBox.AcceptRole)
        def validate():
            words = [field.text().strip() for field in fields]
            confirm.setEnabled(tuple(words) == voice_phrases(words, current_language()))
        for field in fields:
            field.textChanged.connect(validate)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() != QDialog.Accepted:
            return
        words = [field.text().strip() for field in fields]
        try:
            save_voice_phrases(self.reader.settings_path, words)
        except (OSError, ValueError):
            pass  # A read-only preferences file does not block this session.
        self.start(*words)

    def start(self, forward, previous):
        if self.bridge is not None or self.reader.is_closing:
            return
        try:
            self.bridge = self.bridge_factory()
            status = self.bridge.start("en-US" if current_language() == "en" else "ja-JP", forward, previous)
        except (AttributeError, OSError):
            self.bridge = None
            status = 5
        if status not in {1, 2}:
            self.fail()
            return
        self.button.setText(tr("音声送りを停止"))
        self.show_status(tr("マイクを準備中 · 停止"))
        self.timer.start()

    def show_status(self, text):
        if self.indicator.text() == text and self.indicator.isVisible():
            return
        self.indicator.setText(text)
        self.indicator.adjustSize()
        self.indicator.show()
        self.indicator.raise_()

    def poll(self):
        if self.bridge is None:
            return
        if self.reader.is_closing or not self.reader.isVisible() or QApplication.applicationState() != Qt.ApplicationActive:
            self.stop()
            return
        status = self.bridge.poll()
        if status == 1:
            return
        if status == 0:
            self.stop()
        elif status in {2, 3, 4}:
            self.show_status(tr("● マイク使用中 · 停止"))
            if status != 2 and not QApplication.activeModalWidget() and not QApplication.activePopupWidget():
                self.reader.move_by(self.reader.page_turn_step() * (1 if status == 3 else -1))
        else:
            self.fail()

    def fail(self):
        self.stop()
        QMessageBox.information(self.reader, tr("音声でページ送り"),
                                tr("マイクと音声認識の許可、端末内認識の対応言語を確認してください。"))

    def stop(self):
        self.timer.stop()
        if self.bridge is not None:
            self.bridge.stop()
            self.bridge = None
        self.indicator.hide()
        self.button.setText(tr("音声でページ送り…"))
