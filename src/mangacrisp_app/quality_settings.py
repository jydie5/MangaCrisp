from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from mangacrisp_app.branding import APP_SUPPORT_DIR

DEFAULT_QUALITY_SETTINGS_PATH = APP_SUPPORT_DIR / "settings.json"
QUALITY_SETTINGS_KEY = "quality"
PAGE_TURN_MODES = ("slide", "curl", "fade", "instant")
VALID_MODELS = {"models-se", "models-pro"}
VALID_NOISE = {
    "models-se": {-1, 0, 1, 2, 3},
    "models-pro": {3},
}


def load_settings_file(settings_path: Path) -> dict[str, Any]:
    try:
        with settings_path.expanduser().open("r", encoding="utf-8") as handle:
            value = json.load(handle)
    except (UnicodeError, json.JSONDecodeError, OSError):
        return {}
    return value if isinstance(value, dict) else {}


def _save_setting(path: Path, key: str, value: Any) -> None:
    path = path.expanduser()
    try:
        with path.open(encoding="utf-8") as handle:
            settings = json.load(handle)
    except FileNotFoundError:
        settings = {}
    if not isinstance(settings, dict):
        raise ValueError("Cannot update a non-object settings file")
    settings[key] = value
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as staging:
        temporary_path = Path(staging) / path.name
        temporary_path.write_text(
            json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        temporary_path.replace(path)


def load_startup_preferences(path: Path) -> tuple[bool, str | None]:
    """The book ID is a one-launch hint. Reading positions stay in the library."""
    startup = load_settings_file(path).get("startup")
    if not isinstance(startup, dict):
        return True, None
    enabled = startup.get("auto_resume", True) is True
    book_id = startup.get("book_id")
    return enabled, book_id if isinstance(book_id, str) and book_id else None


def save_startup_preferences(path: Path, enabled: bool, book_id: str | None = None) -> None:
    startup: dict[str, Any] = {"auto_resume": enabled}
    if enabled and book_id:
        startup["book_id"] = book_id
    _save_setting(path, "startup", startup)


def load_reader_shortcuts(path: Path) -> dict[str, str]:
    from .reader_actions import effective_bindings

    value = load_settings_file(path).get("reader_shortcuts")
    if not isinstance(value, dict):
        return {}
    try:
        effective_bindings("rtl", value)
    except ValueError:
        return {}
    return value


def save_reader_shortcuts(path: Path, overrides: dict[str, str]) -> None:
    from .reader_actions import effective_bindings

    effective_bindings("rtl", overrides)
    _save_setting(path, "reader_shortcuts", overrides)


def load_page_turn_mode(settings_path: Path | None) -> str:
    settings = load_settings_file(settings_path or DEFAULT_QUALITY_SETTINGS_PATH)
    mode = settings.get("page_turn_mode")
    return mode if mode in PAGE_TURN_MODES else "slide"


def save_page_turn_mode(settings_path: Path | None, mode: str) -> None:
    if mode not in PAGE_TURN_MODES:
        raise ValueError(f"Unknown page turn mode: {mode!r}")
    _save_setting(
        settings_path or DEFAULT_QUALITY_SETTINGS_PATH, "page_turn_mode", mode
    )


def validate_quality_preset(value: object) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    name = str(value.get("name", "")).strip()
    model = str(value.get("model", ""))
    try:
        scale = int(value.get("scale"))
        noise = int(value.get("noise"))
        tile = int(value.get("tile", 0))
        threshold = int(value.get("threshold", 2234))
    except (TypeError, ValueError):
        return None
    if not name or len(name) > 40 or model not in VALID_MODELS:
        return None
    if scale < 1 or scale > 4 or noise not in VALID_NOISE[model]:
        return None
    if model == "models-pro" and scale != 3:
        return None
    if tile < 0 or tile > 4096 or threshold < 1 or threshold > 12000:
        return None
    return {
        "name": name,
        "mode": "corrected",
        "model": model,
        "scale": scale,
        "noise": str(noise),
        "tile": tile,
        "threshold": threshold,
        "tta": bool(value.get("tta", False)),
        "description": str(value.get("description", "")).strip(),
    }


def load_quality_preferences(settings_path: Path | None) -> dict[str, Any]:
    path = settings_path or DEFAULT_QUALITY_SETTINGS_PATH
    settings = load_settings_file(path)
    quality = settings.get(QUALITY_SETTINGS_KEY)
    if not isinstance(quality, dict):
        quality = {}
    custom_presets = [
        preset
        for item in quality.get("custom_presets", [])
        if (preset := validate_quality_preset(item)) is not None
    ]
    return {
        "ui_mode": "manual" if quality.get("ui_mode") == "manual" else "simple",
        "selected_preset": str(quality.get("selected_preset") or "自然"),
        "custom_presets": custom_presets,
    }


def save_quality_preferences(
    settings_path: Path | None,
    *,
    ui_mode: str,
    selected_preset: str,
    custom_presets: list[dict[str, Any]],
) -> None:
    path = (settings_path or DEFAULT_QUALITY_SETTINGS_PATH).expanduser()
    valid_presets = [
        preset
        for item in custom_presets
        if (preset := validate_quality_preset(item)) is not None
    ]
    _save_setting(
        path,
        QUALITY_SETTINGS_KEY,
        {
            "ui_mode": "manual" if ui_mode == "manual" else "simple",
            "selected_preset": str(selected_preset or "自然"),
            "custom_presets": valid_presets,
        },
    )


def save_voice_phrases(path: Path, phrases: list[str]) -> None:
    _save_setting(path, "voice_phrases", phrases)
