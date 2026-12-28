"""Per-book spread grouping with local, non-destructive alignment segments."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from mangacrisp_app.quality_settings import (
    DEFAULT_QUALITY_SETTINGS_PATH,
    load_settings_file,
)

SPREAD_SEGMENTS_KEY = "spread_segments"


def book_segment_key(pages: object) -> str:
    """Stable local identifier; paths are hashed and never written to settings."""
    # Lazy ZIP/PDF providers must not materialize a first/last page merely to
    # construct reader state.  Both expose their original source path.
    source = getattr(pages, "archive_path", None) or getattr(pages, "pdf_path", None)
    if source is None and isinstance(pages, (list, tuple)):
        source = str(pages[0].expanduser()) if pages else "empty"
    material = f"{type(pages).__module__}.{type(pages).__qualname__}\0{source}\0{len(pages)}"
    return hashlib.sha256(material.encode("utf-8", "surrogatepass")).hexdigest()[:24]


def normalize_segment_starts(value: object, page_count: int) -> tuple[int, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(sorted({item for item in value if isinstance(item, int) and 0 < item < page_count}))


def load_segment_starts(path: Path | None, book_key: str, page_count: int) -> tuple[int, ...]:
    values = load_settings_file(path or DEFAULT_QUALITY_SETTINGS_PATH).get(SPREAD_SEGMENTS_KEY)
    return normalize_segment_starts(values.get(book_key) if isinstance(values, dict) else None, page_count)


def save_segment_starts(path: Path | None, book_key: str, starts: tuple[int, ...]) -> None:
    target = (path or DEFAULT_QUALITY_SETTINGS_PATH).expanduser()
    settings = load_settings_file(target)
    all_books = settings.get(SPREAD_SEGMENTS_KEY)
    all_books = dict(all_books) if isinstance(all_books, dict) else {}
    if starts:
        all_books[book_key] = list(starts)
    else:
        all_books.pop(book_key, None)
    settings[SPREAD_SEGMENTS_KEY] = all_books
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as staging:
        temporary = Path(staging) / target.name
        temporary.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(target)


def page_groups(page_count: int, segment_starts: tuple[int, ...], landscape: set[int], cover_single: bool) -> list[tuple[int, ...]]:
    """Pair portrait pages inside each segment, retaining landscape pages solo."""
    starts = (0, *normalize_segment_starts(list(segment_starts), page_count), page_count)
    result: list[tuple[int, ...]] = []
    for position, start in enumerate(starts[:-1]):
        end = starts[position + 1]
        index = start
        if cover_single and index == 0:
            result.append((0,))
            index = 1
        while index < end:
            if index in landscape:
                result.append((index,))
                index += 1
            elif index + 1 < end and index + 1 not in landscape:
                result.append((index, index + 1))
                index += 2
            else:
                result.append((index,))
                index += 1
    return result
