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


def test_edge_sampling_ignores_page_art_corners_and_transparency():
    from PySide6.QtGui import QColor, QImage, QPainter

    from mangacrisp_app.paper_surface import sampled_edge

    image = QImage(50, 80, QImage.Format_ARGB32)
    image.fill(QColor("#f3ead8"))
    painter = QPainter(image)
    painter.fillRect(1, 1, 48, 78, QColor("black"))
    painter.fillRect(0, 0, 5, 5, QColor("red"))
    painter.end()
    assert sampled_edge(image).name() == "#f3ead8"
    image.fill(QColor(0, 0, 0, 0))
    assert sampled_edge(image) is None
    assert sampled_edge(QImage()) is None


def test_margin_opt_in_is_not_an_animation_parameter(tmp_path):
    path = tmp_path / "settings.json"
    assert not load_paper_turn_preferences(path).match_margins
    save_paper_turn_preferences(path, PaperTurnPreferences(match_margins=True))
    assert load_paper_turn_preferences(path).match_margins
    assert "match_margins" not in load_paper_turn_preferences(path).turn_options()
