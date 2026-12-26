"""Validated, presentation-only preferences for the reader's paper turn."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from mangacrisp_app.quality_settings import (
    DEFAULT_QUALITY_SETTINGS_PATH,
    load_settings_file,
)

PAPER_TURN_SETTINGS_KEY = "paper_turn"
PAPER_TURN_SPEEDS = ("gentle", "standard", "quick")
PAPER_TINTS = ("neutral", "warm", "ivory")


@dataclass(frozen=True)
class PaperTurnPreferences:
    speed: str = "standard"
    tint: str = "neutral"
    texture: bool = False
    shadows: bool = True
    match_margins: bool = False

    def turn_options(self) -> dict:
        return {"speed": self.speed, "tint": self.tint, "texture": self.texture, "shadows": self.shadows}


def normalize_paper_turn_preferences(value: object) -> PaperTurnPreferences:
    value = value if isinstance(value, dict) else {}
    speed, tint = value.get("speed"), value.get("tint")
    return PaperTurnPreferences(
        speed=speed if speed in PAPER_TURN_SPEEDS else "standard",
        tint=tint if tint in PAPER_TINTS else "neutral",
        texture=value.get("texture") is True,
        shadows=value.get("shadows", True) is not False,
        match_margins=value.get("match_margins") is True,
    )


def load_paper_turn_preferences(path: Path | None) -> PaperTurnPreferences:
    return normalize_paper_turn_preferences(load_settings_file(path or DEFAULT_QUALITY_SETTINGS_PATH).get(PAPER_TURN_SETTINGS_KEY))


def save_paper_turn_preferences(path: Path | None, preferences: PaperTurnPreferences) -> None:
    if not isinstance(preferences, PaperTurnPreferences):
        raise TypeError("preferences must be PaperTurnPreferences")
    target = (path or DEFAULT_QUALITY_SETTINGS_PATH).expanduser()
    settings = load_settings_file(target)
    settings[PAPER_TURN_SETTINGS_KEY] = preferences.__dict__.copy()
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as staging:
        temporary = Path(staging) / target.name
        temporary.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(target)
