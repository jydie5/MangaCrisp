import json
from unittest.mock import Mock

import pytest

from mangacrisp_app.platform import macos
from mangacrisp_app.quality_settings import (
    load_page_turn_mode,
    save_page_turn_mode,
    save_quality_preferences,
)


@pytest.mark.parametrize(
    "data",
    [b"[]", b"{", b"\xff", b'{"page_turn_mode": []}', b'{"page_turn_mode": "other"}'],
)
def test_legacy_or_invalid_page_turn_settings_use_slide(tmp_path, data):
    path = tmp_path / "settings.json"
    assert load_page_turn_mode(path) == "slide"
    path.write_bytes(data)
    assert load_page_turn_mode(path) == "slide"


def test_page_turn_mode_and_quality_can_be_saved_independently(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"language": "en", "library_dir_confirmed": true}')
    for mode in ("instant", "slide", "fade", "curl"):
        save_page_turn_mode(path, mode)
        assert load_page_turn_mode(path) == mode
    save_quality_preferences(
        path, ui_mode="manual", selected_preset="自然", custom_presets=[]
    )
    assert load_page_turn_mode(path) == "curl"
    save_page_turn_mode(path, "instant")
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["language"] == "en"
    assert saved["library_dir_confirmed"] is True
    assert saved["quality"]["ui_mode"] == "manual"
    with pytest.raises(ValueError):
        save_page_turn_mode(path, "unknown")
    assert load_page_turn_mode(path) == "instant"


def test_mac_reduce_motion_observes_setting_changes(monkeypatch):
    query = Mock(side_effect=[False, True])
    monkeypatch.setattr(macos, "_workspace_motion_preference", lambda: query)
    assert macos.reduce_motion_enabled() is False
    assert macos.reduce_motion_enabled() is True


def test_mac_without_motion_preference_uses_instant(monkeypatch):
    monkeypatch.setattr(
        macos, "_workspace_motion_preference", Mock(side_effect=OSError)
    )
    assert macos.reduce_motion_enabled() is True
