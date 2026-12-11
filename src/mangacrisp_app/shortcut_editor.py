"""Reader-only shortcuts: no operating-system hotkeys or text interception."""

from pathlib import Path
from string import ascii_uppercase

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from .i18n import tr
from .quality_settings import save_reader_shortcuts
from .reader_actions import EDITABLE_ACTIONS, BindingConflict, action_keycap, action_label, effective_bindings


class ShortcutEditor(QDialog):
    def __init__(self, parent, path: Path, direction: str, current: dict[str, str]):
        super().__init__(parent)
        self.path = path
        self.setWindowTitle(tr("読書ショートカット"))
        self.resize(440, 560)
        layout = QVBoxLayout(self)
        hint = QLabel(tr("英字またはShift＋英字を選びます。矢印・Esc・キャプチャ操作は変更されません。"))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        area = QScrollArea()
        area.setWidgetResizable(True)
        body = QWidget()
        form = QFormLayout(body)
        self.fields = {}
        for action in EDITABLE_ACTIONS:
            field = QComboBox()
            field.setAccessibleName(tr(action_label(action)))
            field.addItem(tr("既定: {key}", key=action_keycap(action, direction)), "")
            for prefix in ("", "Shift+"):
                for letter in ascii_uppercase:
                    field.addItem(prefix + letter, prefix + letter)
            field.setCurrentIndex(max(0, field.findData(current.get(action, ""))))
            form.addRow(tr(action_label(action)), field)
            self.fields[action] = field
        area.setWidget(body)
        layout.addWidget(area)
        self.warning = QLabel()
        self.warning.setWordWrap(True)
        layout.addWidget(self.warning)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel | QDialogButtonBox.RestoreDefaults)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.buttons.button(QDialogButtonBox.RestoreDefaults).clicked.connect(self.reset)
        layout.addWidget(self.buttons)
        for field in self.fields.values():
            field.currentIndexChanged.connect(self.validate)
        self.validate()

    def reset(self):
        for field in self.fields.values():
            field.setCurrentIndex(0)

    def validate(self):
        self.overrides = {a: field.currentData() for a, field in self.fields.items() if field.currentData()}
        warning = ""
        try:
            effective_bindings("rtl", self.overrides)
        except BindingConflict as exc:
            warning = tr("{key} が重複しています: {first} / {second}", key=exc.key,
                         first=tr(action_label(exc.first)), second=tr(action_label(exc.second)))
        self.warning.setText(warning)
        self.buttons.button(QDialogButtonBox.Save).setEnabled(not warning)
        return not warning

    def accept(self):
        if not self.validate():
            return
        try:
            save_reader_shortcuts(self.path, self.overrides)
        except (ValueError, OSError):
            self.warning.setText(tr("ショートカットを保存できませんでした。"))
            return
        super().accept()
