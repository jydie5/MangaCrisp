import json
from unittest.mock import patch

import pytest
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialogButtonBox

from mangacrisp_app.quality_settings import load_reader_shortcuts, save_reader_shortcuts
from mangacrisp_app.shortcut_editor import ShortcutEditor
from mangacrisp_app.viewer import SpreadWindow


@pytest.mark.parametrize("bad", [
    {"settings": "Esc"}, {"escape": "R"}, {"unknown": "A"}, {"pages": "Ctrl+A"},
    {"help": "E"}, {"layout": "Shift+B"}, {"settings": "X", "pages": "X"}, {"pages": []},
])
def test_invalid_bindings_use_defaults_and_cannot_replace_settings(tmp_path, bad):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"reader_shortcuts": bad}))
    before = path.read_bytes()
    assert load_reader_shortcuts(path) == {}
    with pytest.raises(ValueError):
        save_reader_shortcuts(path, bad)
    assert path.read_bytes() == before


def test_damaged_settings_are_not_overwritten(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"library_dir":')
    with pytest.raises(ValueError):
        save_reader_shortcuts(path, {"settings": "J"})
    assert path.read_text() == '{"library_dir":'


def test_editor_conflict_cancel_reset_and_storage_failure(qapp, tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"language":"ja","page_turn_mode":"curl"}')
    editor = ShortcutEditor(None, path, "rtl", {})
    field = editor.fields["settings"]
    field.setCurrentIndex(field.findData("B"))
    assert not editor.buttons.button(QDialogButtonBox.Save).isEnabled()
    assert "B" in editor.warning.text()
    editor.accept()
    assert not editor.result()
    editor.reset()
    assert editor.validate() and not editor.overrides
    with patch("mangacrisp_app.shortcut_editor.save_reader_shortcuts", side_effect=OSError):
        editor.accept()
        assert editor.warning.text() and not editor.result()
    editor.reject()
    assert "reader_shortcuts" not in json.loads(path.read_text())


def test_apply_to_keys_help_keycap_and_reopen(qapp, tmp_path, monkeypatch):
    path = tmp_path / "settings.json"
    path.write_text('{"language":"ja","page_turn_mode":"curl"}')
    page = tmp_path / "page.png"
    Image.new("RGB", (40, 50)).save(page)

    def choose(dialog):
        field = dialog.fields["settings"]
        field.setCurrentIndex(field.findData("Shift+R"))
        dialog.fields["width"].setCurrentIndex(dialog.fields["width"].findData("X"))
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(ShortcutEditor, "exec", choose)
    for first in (True, False):
        window = SpreadWindow([page], "demo", auto_prefetch=False, settings_path=path)
        try:
            if first:
                window.edit_shortcuts()
            assert "Shift+R:" in window.help_text()
            assert "Shift+R" in window.close_settings_button.text()
            assert window.zoom_mode_combo.itemText(1).endswith("  X")
            assert window.reader_action_buttons["settings"][0].keycap_label.text() == "Shift+R"
            with patch.object(window, "invoke_reader_action", return_value=True) as invoke:
                assert not window.handle_navigation_key(Qt.Key_P)
                assert not window.handle_navigation_key(Qt.Key_R, Qt.ControlModifier)
                assert window.handle_navigation_key(Qt.Key_R, Qt.ShiftModifier)
                invoke.assert_called_once_with("settings")
        finally:
            window.close()
    assert json.loads(path.read_text(encoding="utf-8"))["page_turn_mode"] == "curl"
    save_reader_shortcuts(path, {})
    assert load_reader_shortcuts(path) == {}
