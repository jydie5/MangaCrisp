from __future__ import annotations

import json

from mangacrisp_app.paper_preferences import (
    PaperTurnPreferences,
    load_paper_turn_preferences,
    normalize_paper_turn_preferences,
    save_paper_turn_preferences,
)


def test_paper_preferences_are_validated_and_default_to_legible_motion() -> None:
    assert normalize_paper_turn_preferences({"speed": "nope", "tint": []}) == PaperTurnPreferences()
    assert normalize_paper_turn_preferences({"speed": "quick", "tint": "ivory", "texture": False}) == PaperTurnPreferences(speed="quick", tint="ivory", texture=False)


def test_paper_preferences_preserve_existing_settings(tmp_path) -> None:
    path = tmp_path / "settings.json"
    path.write_text('{"language":"ja","quality":{"ui_mode":"manual"}}', encoding="utf-8")
    selected = PaperTurnPreferences("gentle", "warm", True, False)
    save_paper_turn_preferences(path, selected)
    assert load_paper_turn_preferences(path) == selected
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["language"] == "ja"
    assert saved["quality"]["ui_mode"] == "manual"
