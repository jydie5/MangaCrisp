"""Small, non-library metadata used to present a local shelf.

The database remains authoritative for registered books and reading state.
This sidecar only remembers a reader's grouping and presentation choices, so
old databases and other platform builds can ignore it safely.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ShelfEntry:
    series_name: str | None = None
    volume_order: int | None = None
    hide_from_continue: bool = False


@dataclass
class ShelfPreferences:
    columns: int = 0
    theme: str = "dark"


_VOLUME = re.compile(
    r"^(.*?)(?:[\s_\-—－]*(?:第\s*)?(\d+)\s*(?:巻|冊|話|巻目)|[\s_\-—－]+(?:vol\.?|v)\s*(\d+))$",
    re.IGNORECASE,
)


def inferred_series_name(title: str) -> str:
    """Drop only a clear final volume marker from a display title."""
    normalized = unicodedata.normalize("NFKC", title).strip()
    match = _VOLUME.match(normalized)
    if not match:
        return normalized
    prefix = match.group(1).strip(" _-—－")
    return prefix or normalized


def inferred_volume(title: str) -> int | None:
    match = _VOLUME.match(unicodedata.normalize("NFKC", title).strip())
    if not match:
        return None
    value = match.group(2) or match.group(3)
    return int(value) if value is not None else None


class ShelfMetadataStore:
    """Atomic local metadata store. It never opens a book source."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.entries: dict[str, ShelfEntry] = {}
        self.preferences = ShelfPreferences()
        self.load()

    def load(self) -> None:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return
        raw_entries = payload.get("entries", {}) if isinstance(payload, dict) else {}
        if isinstance(raw_entries, dict):
            for book_id, raw in raw_entries.items():
                if not isinstance(book_id, str) or not isinstance(raw, dict):
                    continue
                name = raw.get("series_name")
                order = raw.get("volume_order")
                self.entries[book_id] = ShelfEntry(
                    series_name=name.strip() if isinstance(name, str) and name.strip() else None,
                    volume_order=order if isinstance(order, int) and order >= 0 else None,
                    hide_from_continue=bool(raw.get("hide_from_continue", False)),
                )
        raw_preferences = payload.get("preferences", {}) if isinstance(payload, dict) else {}
        if isinstance(raw_preferences, dict):
            columns = raw_preferences.get("columns", 0)
            theme = raw_preferences.get("theme", "dark")
            self.preferences = ShelfPreferences(
                columns=columns if columns in {0, 2, 3, 4, 5} else 0,
                theme=theme if theme in {"dark", "light"} else "dark",
            )

    def entry(self, book_id: str) -> ShelfEntry:
        return self.entries.get(book_id, ShelfEntry())

    def set_entry(self, book_id: str, entry: ShelfEntry) -> None:
        self.entries[book_id] = entry
        self.save()

    def remove(self, book_id: str) -> None:
        if self.entries.pop(book_id, None) is not None:
            self.save()

    def set_preferences(self, *, columns: int | None = None, theme: str | None = None) -> None:
        self.preferences = ShelfPreferences(
            columns=columns if columns in {0, 2, 3, 4, 5} else self.preferences.columns,
            theme=theme if theme in {"dark", "light"} else self.preferences.theme,
        )
        self.save()

    def series_name(self, book: Any) -> str:
        return self.entry(book.id).series_name or inferred_series_name(book.title)

    def ordered_series(self, books: Iterable[Any], series_name: str) -> list[Any]:
        selected = [book for book in books if self.series_name(book) == series_name]
        return sorted(
            selected,
            key=lambda book: (
                self.entry(book.id).volume_order
                if self.entry(book.id).volume_order is not None
                else inferred_volume(book.title)
                if inferred_volume(book.title) is not None
                else 2**31,
                book.title.casefold(),
                book.id,
            ),
        )

    def next_book(self, current: Any, books: Iterable[Any]) -> Any | None:
        ordered = self.ordered_series(books, self.series_name(current))
        for index, book in enumerate(ordered):
            if book.id == current.id:
                return ordered[index + 1] if index + 1 < len(ordered) else None
        return None

    def save(self) -> None:
        payload = {
            "version": 1,
            "entries": {
                book_id: {
                    "series_name": entry.series_name,
                    "volume_order": entry.volume_order,
                    "hide_from_continue": entry.hide_from_continue,
                }
                for book_id, entry in sorted(self.entries.items())
            },
            "preferences": {"columns": self.preferences.columns, "theme": self.preferences.theme},
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".shelf-", suffix=".json", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
