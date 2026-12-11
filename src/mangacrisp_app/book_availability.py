"""Metadata-only shelf probes. Workers never touch Qt objects or the database."""

from __future__ import annotations

import stat
import threading
from collections import deque
from enum import Enum
from pathlib import Path

from mangacrisp_app.library import Book


class Availability(Enum):
    CHECKING = "checking"
    AVAILABLE = "available"
    MISSING = "missing"
    INACCESSIBLE = "inaccessible"


def check_source(book: Book) -> Availability:
    if not book.local_path:
        return Availability.MISSING
    try:
        mode = Path(book.local_path).expanduser().stat().st_mode
    except (FileNotFoundError, NotADirectoryError):
        return Availability.MISSING
    except (OSError, ValueError, RuntimeError):
        return Availability.INACCESSIBLE
    expected = stat.S_ISDIR if book.file_kind == "folder" else stat.S_ISREG
    return Availability.AVAILABLE if expected(mode) else Availability.INACCESSIBLE


class AvailabilityScan:
    """Bound blocked network stats across reloads; never join them on UI shutdown."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._generation = 0
        self._pending: deque[Book] = deque()
        self._results: dict[str, Availability] = {}
        self._workers = 0

    def replace(self, books: list[Book]) -> int:
        with self._lock:
            self._generation += 1
            self._pending = deque(books)
            self._results.clear()
            # A new generation can overtake one blocked request, even for one book.
            for _ in range(min(2 - self._workers, len(books))):
                self._workers += 1
                threading.Thread(target=self._run, daemon=True, name="book-stat").start()
            return self._generation

    def _run(self) -> None:
        while True:
            with self._lock:
                if not self._pending:
                    self._workers -= 1
                    return
                generation, book = self._generation, self._pending.popleft()
            result = check_source(book)
            with self._lock:
                if generation == self._generation:
                    self._results[book.id] = result

    def take(self) -> tuple[int, dict[str, Availability]]:
        with self._lock:
            results, self._results = self._results, {}
            return self._generation, results
