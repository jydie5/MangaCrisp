from __future__ import annotations

import json
import re
import shutil
import sqlite3
import uuid
import zipfile
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

from PIL import Image

from mangacrisp_app.branding import (
    APP_SUPPORT_DIR,
    CACHE_DIR,
    DEFAULT_LIBRARY_DIR,
    LEGACY_APP_SUPPORT_DIR,
    LEGACY_CACHE_DIR,
    LEGACY_DEFAULT_LIBRARY_DIR,
)

from .archive_utils import (
    ArchiveImageMember,
    ArchiveVolumeGroup,
    archive_display_name,
    collect_folder_images,
    copy_stream_limited,
    discover_archive_volume_groups,
    extract_7z_images,
    extract_external_archive_images,
    is_archive,
    is_archive_image_member,
    is_image,
    list_archive_image_members,
    natural_sort_key,
)
from .page_provider import (
    PdfPageList,
    is_pdf,
    open_zip_pages_for_viewer,
    pdf_page_count,
    pdf_source_key,
)

CURRENT_SCHEMA_VERSION = 1
MAX_BOOKMARK_LABEL_LENGTH = 1024
MAX_BOOKMARK_NOTE_LENGTH = 4096
MANUAL_READING_STATUSES = frozenset({"unread", "completed"})
# ZIP/CBZ files above this size are kept as one verified managed archive. The
# reader already opens these through LazyZipPageList, so extracting every page
# during import would create an unnecessary second full copy.
LARGE_ZIP_STREAM_THRESHOLD_BYTES = 128 * 1024 * 1024
LARGE_ZIP_EXPANDED_THRESHOLD_BYTES = 1_500 * 1024 * 1024
_INTERRUPTED_IMPORT_DIRECTORY = re.compile(
    r"^\.(?P<book_name>.+)\.(?P<kind>import|backup)-[0-9a-f]{32}$"
)


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class Book:
    id: str
    title: str
    source_uri: str
    local_path: str
    source_kind: str
    file_kind: str
    page_count: int | None = None
    cover_page_index: int = 0
    cover_thumbnail_path: str | None = None
    reading_status: str = "unread"
    last_opened_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None

    def with_updates(self, **updates: Any) -> Book:
        return replace(self, **updates)


@dataclass(frozen=True)
class ReadingState:
    book_id: str
    page_index: int
    spread_mode: str = "spread"
    reading_direction: str = "rtl"
    cover_single: bool = True
    fit_mode: str = "page"
    zoom: float | None = None
    pan_x: float | None = None
    pan_y: float | None = None
    correction_preset: str = "標準"
    updated_at: str | None = None


@dataclass(frozen=True)
class Bookmark:
    id: str
    book_id: str
    page_index: int
    label: str
    note: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


@dataclass(frozen=True)
class ImportResult:
    book_id: str
    book_dir: Path
    original_path: Path
    pages_dir: Path
    page_paths: list[Path]
    page_count: int


@dataclass(frozen=True)
class LibraryPaths:
    base_dir: Path
    database_path: Path
    library_dir: Path
    cache_dir: Path
    legacy_library_dir: Path | None = None
    settings_path: Path | None = None

    @classmethod
    def for_base_dir(cls, base_dir: Path) -> LibraryPaths:
        root = base_dir.expanduser()
        return cls(
            base_dir=root,
            database_path=root / "mangacrisp.sqlite3",
            library_dir=root / "Library",
            cache_dir=root / "Cache",
            settings_path=root / "settings.json",
        )

    @classmethod
    def default(cls) -> LibraryPaths:
        app_support = APP_SUPPORT_DIR
        migrate_legacy_application_state(app_support)
        settings_path = app_support / "settings.json"
        settings = load_library_settings(settings_path)
        configured_library_dir = Path(
            settings.get("library_dir") or DEFAULT_LIBRARY_DIR
        ).expanduser()
        legacy_library_dir = LEGACY_APP_SUPPORT_DIR / "Library"
        if paths_equal(configured_library_dir, LEGACY_DEFAULT_LIBRARY_DIR):
            migrate_legacy_default_library_root(
                LEGACY_DEFAULT_LIBRARY_DIR,
                DEFAULT_LIBRARY_DIR,
            )
            configured_library_dir = DEFAULT_LIBRARY_DIR
            legacy_library_dir = LEGACY_DEFAULT_LIBRARY_DIR
        elif paths_equal(configured_library_dir, DEFAULT_LIBRARY_DIR):
            for candidate in (LEGACY_APP_SUPPORT_DIR / "Library", app_support / "Library"):
                if candidate.exists():
                    migrate_legacy_default_library_root(candidate, DEFAULT_LIBRARY_DIR)
                    legacy_library_dir = candidate
                    break
        return cls(
            base_dir=app_support,
            database_path=app_support / "mangacrisp.sqlite3",
            library_dir=configured_library_dir,
            cache_dir=CACHE_DIR,
            legacy_library_dir=legacy_library_dir,
            settings_path=settings_path,
        )

    def ensure(self) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.library_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def with_library_dir(self, library_dir: Path) -> LibraryPaths:
        return replace(self, library_dir=library_dir.expanduser())


def load_library_settings(settings_path: Path) -> dict[str, Any]:
    try:
        with settings_path.expanduser().open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return {}
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def migrate_legacy_application_state(
    app_support: Path = APP_SUPPORT_DIR,
    *,
    legacy_app_support: Path = LEGACY_APP_SUPPORT_DIR,
    cache_dir: Path = CACHE_DIR,
    legacy_cache_dir: Path = LEGACY_CACHE_DIR,
) -> None:
    """Import persistent state from the previous application name once."""
    if not app_support.exists() and legacy_app_support.exists():
        app_support.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            legacy_app_support,
            app_support,
            ignore=shutil.ignore_patterns("Library"),
        )
        legacy_database = app_support / "raiv.sqlite3"
        current_database = app_support / "mangacrisp.sqlite3"
        if legacy_database.exists() and not current_database.exists():
            legacy_database.replace(current_database)

    migrate_legacy_cache(legacy_cache_dir, cache_dir)


def migrate_legacy_cache(legacy_cache_dir: Path, cache_dir: Path) -> None:
    """Move disposable cached results into the current cache without replacing newer files."""
    legacy = legacy_cache_dir.expanduser()
    target = cache_dir.expanduser()
    if not legacy.exists() or paths_equal(legacy, target):
        return
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            legacy.replace(target)
            return
        except OSError:
            target.mkdir(parents=True, exist_ok=True)
    _merge_disposable_cache_directory(legacy, target)


def _merge_disposable_cache_directory(source_dir: Path, target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    for source in source_dir.iterdir():
        target = target_dir / source.name
        if not target.exists():
            shutil.move(str(source), str(target))
            continue
        if source.is_dir() and target.is_dir() and not source.is_symlink():
            _merge_disposable_cache_directory(source, target)
            continue
        if source.is_dir() and not source.is_symlink():
            shutil.rmtree(source)
        else:
            source.unlink()
    source_dir.rmdir()


def migrate_legacy_default_library_root(legacy_dir: Path, target_dir: Path) -> bool:
    """Rename the previous default managed-library root without copying books."""
    legacy = legacy_dir.expanduser()
    target = target_dir.expanduser()
    if not legacy.exists():
        return target.exists()
    if target.exists():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    legacy.replace(target)
    return True


def save_library_settings(paths: LibraryPaths, *, library_dir_confirmed: bool) -> None:
    settings_path = paths.settings_path or paths.base_dir / "settings.json"
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings = load_library_settings(settings_path)
    settings["library_dir"] = str(paths.library_dir.expanduser())
    settings["library_dir_confirmed"] = library_dir_confirmed
    with settings_path.open("w", encoding="utf-8") as handle:
        json.dump(settings, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def is_library_dir_confirmed(paths: LibraryPaths) -> bool:
    settings_path = paths.settings_path or paths.base_dir / "settings.json"
    return bool(load_library_settings(settings_path).get("library_dir_confirmed"))


def cleanup_interrupted_import_storage(library_dir: Path) -> tuple[int, int]:
    """Remove abandoned staging folders and restore interrupted replacements."""
    root = library_dir.expanduser()
    if not root.is_dir():
        return 0, 0

    removed = 0
    restored = 0
    backups: dict[str, list[Path]] = {}
    for artifact in root.iterdir():
        if artifact.is_symlink() or not artifact.is_dir():
            continue
        match = _INTERRUPTED_IMPORT_DIRECTORY.fullmatch(artifact.name)
        if match is None:
            continue
        if match.group("kind") == "import":
            try:
                shutil.rmtree(artifact)
            except OSError:
                continue
            removed += 1
            continue
        backups.setdefault(match.group("book_name"), []).append(artifact)

    for book_name, candidates in backups.items():
        target = root / book_name
        ordered = sorted(candidates, key=_directory_mtime, reverse=True)
        if not target.exists() and ordered:
            try:
                ordered[0].replace(target)
            except OSError:
                pass
            else:
                restored += 1
                ordered = ordered[1:]
        if target.exists():
            for artifact in ordered:
                try:
                    shutil.rmtree(artifact)
                except OSError:
                    continue
                removed += 1
    return removed, restored


def _directory_mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


class LibraryDatabase:
    def __init__(self, path: Path) -> None:
        self.path = path.expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.existed_before_open = self.path.is_file() and self.path.stat().st_size > 0
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        try:
            self.migrate()
        except Exception:
            self.connection.close()
            raise

    def close(self) -> None:
        self.connection.close()

    def migrate(self) -> None:
        current_version = int(self.connection.execute("PRAGMA user_version").fetchone()[0])
        if current_version > CURRENT_SCHEMA_VERSION:
            raise RuntimeError(
                f"library database version {current_version} is newer than this app supports "
                f"({CURRENT_SCHEMA_VERSION})"
            )
        if self.existed_before_open and current_version < CURRENT_SCHEMA_VERSION:
            backup_path = self.path.with_name(f"{self.path.name}.backup-v{current_version}")
            backup_connection = sqlite3.connect(backup_path)
            try:
                self.connection.backup(backup_connection)
            finally:
                backup_connection.close()
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS books (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                source_uri TEXT NOT NULL,
                local_path TEXT NOT NULL,
                source_kind TEXT NOT NULL,
                file_kind TEXT NOT NULL,
                page_count INTEGER,
                cover_page_index INTEGER NOT NULL DEFAULT 0,
                cover_thumbnail_path TEXT,
                reading_status TEXT NOT NULL DEFAULT 'unread',
                last_opened_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS reading_state (
                book_id TEXT PRIMARY KEY,
                page_index INTEGER NOT NULL,
                spread_mode TEXT NOT NULL,
                reading_direction TEXT NOT NULL,
                cover_single INTEGER NOT NULL,
                fit_mode TEXT NOT NULL,
                zoom REAL,
                pan_x REAL,
                pan_y REAL,
                correction_preset TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(book_id) REFERENCES books(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS bookmarks (
                id TEXT PRIMARY KEY,
                book_id TEXT NOT NULL,
                page_index INTEGER NOT NULL,
                label TEXT NOT NULL,
                note TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(book_id) REFERENCES books(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_books_last_opened_at
                ON books(last_opened_at DESC, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_bookmarks_book_page
                ON bookmarks(book_id, page_index, created_at);

            UPDATE books
            SET source_uri = replace(
                source_uri,
                '#raiv-group=',
                '#mangacrisp-group='
            )
            WHERE instr(source_uri, '#raiv-group=') > 0;
            """
        )
        self.connection.execute(f"PRAGMA user_version = {CURRENT_SCHEMA_VERSION}")
        self.connection.commit()


class LibraryService:
    def __init__(self, paths: LibraryPaths, db: LibraryDatabase) -> None:
        self.paths = paths
        self.db = db
        self.books = BookshelfRepository(db)
        self.reading_states = ReadingStateService(db)
        self.bookmarks = BookmarkRepository(db)
        self.scanner = BookScanner()
        self.importer = LibraryImportService(paths, self.books)

    @classmethod
    def open(cls, paths: LibraryPaths | None = None) -> LibraryService:
        resolved_paths = paths or LibraryPaths.default()
        resolved_paths.ensure()
        cleanup_interrupted_import_storage(resolved_paths.library_dir)
        service = cls(resolved_paths, LibraryDatabase(resolved_paths.database_path))
        service.migrate_legacy_library_storage()
        service.finalize_default_library_migration()
        return service

    def close(self) -> None:
        self.db.close()

    def register_local_book(self, source_path: Path) -> Book:
        book = self.scanner.scan(source_path)
        return self.books.upsert(book, preserve_reading_history=True)

    def register_local_books(self, source_path: Path) -> list[Book]:
        books = self.scanner.scan_many(source_path)
        return [self.books.upsert(book, preserve_reading_history=True) for book in books]

    def import_local_books(self, source_path: Path) -> list[Book]:
        imported_books: list[Book] = []
        for book in self.scanner.scan_many(source_path):
            if book.file_kind in {"pdf", "zip", "cbz", "rar", "cbr", "7z", "cb7"}:
                self.importer.import_book(book)
            else:
                self.books.upsert(book, preserve_reading_history=True)
            imported_books.append(self.books.get(book.id) or book)
        return imported_books

    @staticmethod
    def remote_digest(identity: str, group: str = "") -> str:
        return sha256(f"{identity}\0{group}".encode()).hexdigest()

    def import_remote_books(
        self, path: Path, identity: str, revision: str | None, title: str
    ) -> list[Book]:
        """Refresh a read-only volume without keying its history to a cache path."""
        if not identity:
            raise ValueError("Missing shelf identity")
        scanned = self.scanner.scan_many(path)
        results = []
        for candidate in scanned:
            group = archive_group_key_from_source_uri(candidate.source_uri)
            digest = self.remote_digest(identity, group)
            book_id = "remote:" + digest[:32]
            version = sha256(revision.encode()).hexdigest() if revision else ""
            uri = f"remote:{digest}/{version}"
            if group:
                uri += "#mangacrisp-group=" + group
            prior = self.books.get(book_id)
            if prior and version and prior.source_uri == uri and Path(prior.local_path).exists():
                results.append(prior)
                continue
            # The stable title keeps the managed directory and its atomic
            # replacement path unchanged even if a provider renames a volume.
            name = candidate.title if group else (Path(title).stem or candidate.title)
            book = candidate.with_updates(
                id=book_id, title=prior.title if prior else name, source_uri=uri, source_kind="remote",
            )
            if book.file_kind in {"image", "folder"}:
                self.books.upsert(book, preserve_reading_history=True)
            else:
                self.importer.import_book(book)
            results.append(self.books.get(book_id) or book)
        return results

    def delete_book(self, book_id: str, remove_managed_storage: bool = True) -> bool:
        if remove_managed_storage:
            self.importer.delete_managed_storage(book_id)
        return self.books.delete(book_id)

    def migrate_legacy_library_storage(self) -> int:
        return LibraryStorageMigrator(self.paths, self.books).migrate()

    def finalize_default_library_migration(self) -> None:
        settings_path = self.paths.settings_path
        if settings_path is None or not paths_equal(self.paths.library_dir, DEFAULT_LIBRARY_DIR):
            return
        settings = load_library_settings(settings_path)
        configured = Path(settings.get("library_dir") or DEFAULT_LIBRARY_DIR).expanduser()
        if not paths_equal(configured, LEGACY_DEFAULT_LIBRARY_DIR):
            return
        if LEGACY_DEFAULT_LIBRARY_DIR.exists():
            return
        save_library_settings(
            self.paths,
            library_dir_confirmed=bool(settings.get("library_dir_confirmed")),
        )


class BookshelfRepository:
    def __init__(self, db: LibraryDatabase) -> None:
        self.db = db

    def upsert(self, book: Book, *, preserve_reading_history: bool = False) -> Book:
        """Refresh source metadata, optionally retaining user history on an existing ID."""
        now = utc_now_iso()
        created_at = book.created_at or self._existing_created_at(book.id) or now
        updated = replace(book, created_at=created_at, updated_at=now)
        self.db.connection.execute(
            """
            INSERT INTO books (
                id, title, source_uri, local_path, source_kind, file_kind,
                page_count, cover_page_index, cover_thumbnail_path, reading_status,
                last_opened_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,
                source_uri=excluded.source_uri,
                local_path=excluded.local_path,
                source_kind=excluded.source_kind,
                file_kind=excluded.file_kind,
                page_count=excluded.page_count,
                cover_page_index=excluded.cover_page_index,
                cover_thumbnail_path=excluded.cover_thumbnail_path,
                reading_status=CASE WHEN ? THEN books.reading_status ELSE excluded.reading_status END,
                last_opened_at=CASE WHEN ? THEN books.last_opened_at ELSE excluded.last_opened_at END,
                updated_at=excluded.updated_at
            """,
            (
                updated.id,
                updated.title,
                updated.source_uri,
                updated.local_path,
                updated.source_kind,
                updated.file_kind,
                updated.page_count,
                updated.cover_page_index,
                updated.cover_thumbnail_path,
                updated.reading_status,
                updated.last_opened_at,
                updated.created_at,
                updated.updated_at,
                int(preserve_reading_history),
                int(preserve_reading_history),
            ),
        )
        self.db.connection.commit()
        if preserve_reading_history:
            return self.get(updated.id) or updated
        return updated

    def get(self, book_id: str) -> Book | None:
        row = self.db.connection.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        return _book_from_row(row) if row else None

    def list_books(self) -> list[Book]:
        rows = self.db.connection.execute(
            """
            SELECT * FROM books
            ORDER BY
                last_opened_at IS NULL,
                last_opened_at DESC,
                updated_at DESC,
                title COLLATE NOCASE
            """
        ).fetchall()
        return [_book_from_row(row) for row in rows]

    def delete(self, book_id: str) -> bool:
        cursor = self.db.connection.execute("DELETE FROM books WHERE id = ?", (book_id,))
        self.db.connection.commit()
        return cursor.rowcount > 0

    def set_reading_status(self, book_ids: list[str], status: str) -> int:
        """Apply a manual status, resetting saved positions only for unread."""
        if status not in MANUAL_READING_STATUSES:
            raise ValueError(f"unsupported manual reading status: {status}")
        unique_ids = list(dict.fromkeys(book_id for book_id in book_ids if book_id))
        if not unique_ids:
            return 0
        now = utc_now_iso()
        variable_limit = (
            self.db.connection.getlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER)
            if hasattr(self.db.connection, "getlimit")
            else 999
        )
        # The book update has status and timestamp parameters in addition to
        # IDs.  Keep batches deliberately small on builds with custom limits.
        batch_size = max(1, min(200, variable_limit - 2))
        batches = [unique_ids[index : index + batch_size] for index in range(0, len(unique_ids), batch_size)]
        changed = 0
        # One transaction prevents a failed reset from leaving a book marked
        # unread at its old reading position.
        with self.db.connection:
            for batch in batches:
                placeholders = ", ".join("?" for _ in batch)
                cursor = self.db.connection.execute(
                    f"UPDATE books SET reading_status = ?, updated_at = ? WHERE id IN ({placeholders})",
                    (status, now, *batch),
                )
                changed += cursor.rowcount
            if status == "unread":
                for batch in batches:
                    placeholders = ", ".join("?" for _ in batch)
                    self.db.connection.execute(
                        f"UPDATE reading_state SET page_index = 0, updated_at = ? WHERE book_id IN ({placeholders})",
                        (now, *batch),
                    )
        return changed

    def record_reading_progress(self, book_id: str) -> None:
        """Save reading history without demoting manually completed books."""
        now = utc_now_iso()
        self.db.connection.execute(
            """
            UPDATE books
            SET reading_status = CASE WHEN reading_status = 'unread' THEN 'reading' ELSE reading_status END,
                last_opened_at = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (now, now, book_id),
        )
        self.db.connection.commit()

    def _existing_created_at(self, book_id: str) -> str | None:
        row = self.db.connection.execute("SELECT created_at FROM books WHERE id = ?", (book_id,)).fetchone()
        return row["created_at"] if row else None


class LibraryStorageMigrator:
    def __init__(self, paths: LibraryPaths, books: BookshelfRepository) -> None:
        self.paths = paths
        self.books = books

    def migrate(self) -> int:
        legacy_dir = self.paths.legacy_library_dir
        target_dir = self.paths.library_dir
        if legacy_dir is None:
            return self.rename_managed_book_directories()
        legacy_dir = legacy_dir.expanduser()
        target_dir = target_dir.expanduser()
        if legacy_dir == target_dir:
            return self.rename_managed_book_directories()
        if not legacy_dir.exists():
            updated_count = self._rewrite_book_paths(legacy_dir, target_dir)
            renamed_count = self.rename_managed_book_directories()
            return max(updated_count, renamed_count)

        target_dir.mkdir(parents=True, exist_ok=True)
        moved_count = self._move_book_directories(legacy_dir, target_dir)
        updated_count = self._rewrite_book_paths(legacy_dir, target_dir)
        renamed_count = self.rename_managed_book_directories()
        self._remove_empty_legacy_dir(legacy_dir)
        return max(moved_count, updated_count, renamed_count)

    def rename_managed_book_directories(self) -> int:
        renamed_count = 0
        for book in self.books.list_books():
            current_book_dir = managed_book_dir_from_book(book, self.paths.library_dir)
            if current_book_dir is None or not current_book_dir.exists():
                continue
            desired_book_dir = managed_book_dir_for_book(book, self.paths.library_dir)
            if current_book_dir == desired_book_dir:
                continue
            if desired_book_dir.exists():
                continue
            current_book_dir.rename(desired_book_dir)
            local_path = rewrite_path_prefix(book.local_path, current_book_dir, desired_book_dir)
            cover_path = (
                rewrite_path_prefix(book.cover_thumbnail_path, current_book_dir, desired_book_dir)
                if book.cover_thumbnail_path
                else book.cover_thumbnail_path
            )
            self.books.upsert(book.with_updates(local_path=local_path, cover_thumbnail_path=cover_path))
            renamed_count += 1
        return renamed_count

    def _move_book_directories(self, legacy_dir: Path, target_dir: Path) -> int:
        moved_count = 0
        for source in sorted(legacy_dir.iterdir(), key=lambda path: natural_sort_key(path.name)):
            if not source.is_dir():
                continue
            destination = target_dir / source.name
            if destination.exists():
                continue
            shutil.move(str(source), str(destination))
            moved_count += 1
        return moved_count

    def _rewrite_book_paths(self, legacy_dir: Path, target_dir: Path) -> int:
        updated_count = 0
        for book in self.books.list_books():
            local_path = rewrite_path_prefix(book.local_path, legacy_dir, target_dir)
            cover_path = (
                rewrite_path_prefix(book.cover_thumbnail_path, legacy_dir, target_dir)
                if book.cover_thumbnail_path
                else book.cover_thumbnail_path
            )
            if local_path != book.local_path or cover_path != book.cover_thumbnail_path:
                self.books.upsert(book.with_updates(local_path=local_path, cover_thumbnail_path=cover_path))
                updated_count += 1
        return updated_count

    def _remove_empty_legacy_dir(self, legacy_dir: Path) -> None:
        try:
            next(legacy_dir.iterdir())
        except StopIteration:
            legacy_dir.rmdir()
        except FileNotFoundError:
            return


def rewrite_path_prefix(path_text: str, old_root: Path, new_root: Path) -> str:
    path = Path(path_text).expanduser()
    old = old_root.expanduser()
    new = new_root.expanduser()
    try:
        relative = path.relative_to(old)
    except ValueError:
        return path_text
    return str(new / relative)


def paths_equal(left: Path, right: Path) -> bool:
    return left.expanduser().resolve(strict=False) == right.expanduser().resolve(strict=False)


class ReadingStateService:
    def __init__(self, db: LibraryDatabase) -> None:
        self.db = db

    def vertical_fraction(self, book_id: str) -> float | None:
        connection = self.db.connection
        if not connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='vertical_resume'"
        ).fetchone():
            return None
        row = connection.execute("SELECT fraction FROM vertical_resume WHERE book_id=?", (book_id,)).fetchone()
        return row[0] if row and isinstance(row[0], (float, int)) and 0 <= row[0] < 1 else None

    def save(self, state: ReadingState, *, vertical_fraction: float | None = None) -> ReadingState:
        if vertical_fraction is not None and (state.spread_mode != "single" or not 0 <= vertical_fraction < 1):
            raise ValueError("Vertical resume requires a single-page fallback and a fraction in [0, 1)")
        with self.db.connection as connection:
            updated = self._write_state(state)
            if vertical_fraction is not None:
                # No executescript here: it would commit the page before the offset.
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS vertical_resume (
                        book_id TEXT PRIMARY KEY REFERENCES reading_state(book_id) ON DELETE CASCADE,
                        fraction REAL NOT NULL CHECK (fraction >= 0 AND fraction < 1)
                    )
                """)
                connection.execute("""
                    CREATE TRIGGER IF NOT EXISTS invalidate_vertical_resume AFTER UPDATE ON reading_state
                    BEGIN DELETE FROM vertical_resume WHERE book_id = OLD.book_id; END
                """)
                connection.execute(
                    "INSERT OR REPLACE INTO vertical_resume(book_id, fraction) VALUES (?, ?)",
                    (state.book_id, vertical_fraction),
                )
        return updated

    def _write_state(self, state: ReadingState) -> ReadingState:
        updated = replace(state, updated_at=utc_now_iso())
        self.db.connection.execute(
            """
            INSERT INTO reading_state (
                book_id, page_index, spread_mode, reading_direction, cover_single,
                fit_mode, zoom, pan_x, pan_y, correction_preset, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(book_id) DO UPDATE SET
                page_index=excluded.page_index,
                spread_mode=excluded.spread_mode,
                reading_direction=excluded.reading_direction,
                cover_single=excluded.cover_single,
                fit_mode=excluded.fit_mode,
                zoom=excluded.zoom,
                pan_x=excluded.pan_x,
                pan_y=excluded.pan_y,
                correction_preset=excluded.correction_preset,
                updated_at=excluded.updated_at
            """,
            (
                updated.book_id,
                updated.page_index,
                updated.spread_mode,
                updated.reading_direction,
                int(updated.cover_single),
                updated.fit_mode,
                updated.zoom,
                updated.pan_x,
                updated.pan_y,
                updated.correction_preset,
                updated.updated_at,
            ),
        )
        return updated

    def get(self, book_id: str) -> ReadingState | None:
        row = self.db.connection.execute(
            "SELECT * FROM reading_state WHERE book_id = ?",
            (book_id,),
        ).fetchone()
        return _reading_state_from_row(row) if row else None


class BookmarkRepository:
    def __init__(self, db: LibraryDatabase) -> None:
        self.db = db

    def add(self, book_id: str, page_index: int, label: str, note: str | None = None) -> Bookmark:
        now = utc_now_iso()
        bookmark = Bookmark(
            id=str(uuid.uuid4()),
            book_id=book_id,
            page_index=page_index,
            label=label,
            note=note,
            created_at=now,
            updated_at=now,
        )
        self.db.connection.execute(
            """
            INSERT INTO bookmarks (
                id, book_id, page_index, label, note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                bookmark.id,
                bookmark.book_id,
                bookmark.page_index,
                bookmark.label,
                bookmark.note,
                bookmark.created_at,
                bookmark.updated_at,
            ),
        )
        self.db.connection.commit()
        return bookmark

    def list_for_book(self, book_id: str) -> list[Bookmark]:
        rows = self.db.connection.execute(
            """
            SELECT * FROM bookmarks
            WHERE book_id = ?
            ORDER BY page_index, created_at
            """,
            (book_id,),
        ).fetchall()
        return [_bookmark_from_row(row) for row in rows]

    def delete(self, bookmark_id: str) -> bool:
        cursor = self.db.connection.execute("DELETE FROM bookmarks WHERE id = ?", (bookmark_id,))
        self.db.connection.commit()
        return cursor.rowcount > 0

    def update(self, book_id: str, bookmark_id: str, label: str, note: str | None) -> Bookmark | None:
        """Update one bookmark only when it belongs to the supplied book."""
        normalized_label, normalized_note = normalize_bookmark_text(label, note)
        now = utc_now_iso()
        with self.db.connection:
            cursor = self.db.connection.execute(
                """
                UPDATE bookmarks
                SET label = ?, note = ?, updated_at = ?
                WHERE id = ? AND book_id = ?
                """,
                (normalized_label, normalized_note, now, bookmark_id, book_id),
            )
            if cursor.rowcount != 1:
                return None
            row = self.db.connection.execute(
                "SELECT * FROM bookmarks WHERE id = ? AND book_id = ?",
                (bookmark_id, book_id),
            ).fetchone()
            if row is None:
                raise RuntimeError("bookmark disappeared during update")
        return _bookmark_from_row(row) if row else None


def normalize_bookmark_text(label: str, note: str | None) -> tuple[str, str | None]:
    """Normalize user-editable plain text before it reaches SQLite."""
    if not isinstance(label, str):
        raise TypeError("bookmark label must be text")
    normalized_label = re.sub(r"[\r\n]+", " ", label).strip()
    if not normalized_label:
        raise ValueError("bookmark label cannot be empty")
    if len(normalized_label) > MAX_BOOKMARK_LABEL_LENGTH:
        raise ValueError("bookmark label is too long")
    if note is not None and not isinstance(note, str):
        raise TypeError("bookmark note must be text")
    normalized_note = note if note is not None and note.strip() else None
    if normalized_note is not None and len(normalized_note) > MAX_BOOKMARK_NOTE_LENGTH:
        raise ValueError("bookmark note is too long")
    return normalized_label, normalized_note


class LibraryImportService:
    def __init__(self, paths: LibraryPaths, books: BookshelfRepository) -> None:
        self.paths = paths
        self.books = books

    def book_dir_for_id(self, book_id: str) -> Path:
        return self.paths.library_dir / book_id.replace(":", "_")

    def book_dir_for_book(self, book: Book) -> Path:
        return managed_book_dir_for_book(book, self.paths.library_dir)

    def delete_managed_storage(self, book_id: str) -> None:
        storage_dirs = [self.book_dir_for_id(book_id)]
        book = self.books.get(book_id)
        if book is not None:
            if book.file_kind == "pdf":
                pdf_path = Path(book.local_path).expanduser()
                if pdf_path.is_file():
                    cache_dir = self.paths.cache_dir / "pdf-render" / pdf_source_key(pdf_path)
                    shutil.rmtree(cache_dir, ignore_errors=True)
            current_dir = managed_book_dir_from_book(book, self.paths.library_dir)
            if current_dir is not None:
                storage_dirs.insert(0, current_dir)
        for storage_dir in dict.fromkeys(storage_dirs):
            try:
                shutil.rmtree(storage_dir)
            except FileNotFoundError:
                # Missing storage is already removed. Other failures must reach
                # the caller before its database entry can be deleted.
                if storage_dir.exists():
                    raise

    def import_book(self, book: Book) -> ImportResult:
        book_dir = self.book_dir_for_book(book)
        staging_dir = self.paths.library_dir / f".{book_dir.name}.import-{uuid.uuid4().hex}"
        backup_dir = self.paths.library_dir / f".{book_dir.name}.backup-{uuid.uuid4().hex}"
        shutil.rmtree(staging_dir, ignore_errors=True)
        try:
            staged_result, staged_book = self._import_book_to_directory(book, staging_dir)
            if book_dir.exists():
                book_dir.replace(backup_dir)
            try:
                staging_dir.replace(book_dir)
                imported_book = staged_book.with_updates(
                    local_path=str(_rewrite_staged_path(Path(staged_book.local_path), staging_dir, book_dir)),
                    cover_thumbnail_path=(
                        str(_rewrite_staged_path(Path(staged_book.cover_thumbnail_path), staging_dir, book_dir))
                        if staged_book.cover_thumbnail_path
                        else None
                    ),
                )
                result_pages_dir = _rewrite_staged_path(staged_result.pages_dir, staging_dir, book_dir)
                result_page_paths = [
                    _rewrite_staged_path(path, staging_dir, book_dir) for path in staged_result.page_paths
                ]
                if imported_book.file_kind == "pdf":
                    result_pages_dir, result_page_paths = self._promote_pdf_cache(
                        staged_result.pages_dir,
                        Path(imported_book.local_path),
                    )
                self.books.upsert(imported_book, preserve_reading_history=True)
            except Exception:
                shutil.rmtree(book_dir, ignore_errors=True)
                if backup_dir.exists():
                    backup_dir.replace(book_dir)
                raise
            shutil.rmtree(backup_dir, ignore_errors=True)
            return ImportResult(
                book_id=staged_result.book_id,
                book_dir=book_dir,
                original_path=_rewrite_staged_path(staged_result.original_path, staging_dir, book_dir),
                pages_dir=result_pages_dir,
                page_paths=result_page_paths,
                page_count=staged_result.page_count,
            )
        except Exception:
            shutil.rmtree(staging_dir, ignore_errors=True)
            if backup_dir.exists() and not book_dir.exists():
                backup_dir.replace(book_dir)
            raise

    def _promote_pdf_cache(self, staged_cache_dir: Path, final_pdf_path: Path) -> tuple[Path, list[Path]]:
        final_cache_dir = self.paths.cache_dir / "pdf-render" / pdf_source_key(final_pdf_path)
        final_cache_dir.mkdir(parents=True, exist_ok=True)
        page_paths: list[Path] = []
        for staged_page in sorted(staged_cache_dir.glob("*.png"), key=lambda path: natural_sort_key(path.name)):
            final_page = final_cache_dir / staged_page.name
            if not final_page.exists():
                staged_page.replace(final_page)
            page_paths.append(final_page.resolve())
        shutil.rmtree(staged_cache_dir, ignore_errors=True)
        return final_cache_dir, page_paths

    def _import_book_to_directory(self, book: Book, book_dir: Path) -> tuple[ImportResult, Book]:
        source = Path(book.local_path).expanduser()
        group_key = archive_group_key_from_source_uri(book.source_uri)
        original_dir = book_dir / "original"
        pages_dir = book_dir / "pages"
        cover_dir = book_dir / "cover"
        original_dir.mkdir(parents=True, exist_ok=True)
        pages_dir.mkdir(parents=True, exist_ok=True)
        cover_dir.mkdir(parents=True, exist_ok=True)
        original_path = original_dir / source.name
        if source.is_file() and not group_key:
            shutil.copy2(source, original_path)
        elif source.is_file():
            original_path = source
        else:
            raise RuntimeError(f"library import currently supports archive files only: {source}")
        member_names = None
        if group_key:
            member_names = archive_member_names_for_group(source, group_key)
        if book.file_kind == "pdf":
            pdf_pages = PdfPageList(original_path, self.paths.cache_dir / "pdf-render")
            first_page = pdf_pages[0]
            page_paths = [first_page]
            cover_path = self._generate_cover(page_paths, cover_dir)
            updated = book.with_updates(
                local_path=str(original_path),
                file_kind="pdf",
                page_count=len(pdf_pages),
                cover_thumbnail_path=str(cover_path) if cover_path else book.cover_thumbnail_path,
            )
            return (
                ImportResult(
                    book_id=book.id,
                    book_dir=book_dir,
                    original_path=original_path,
                    pages_dir=pdf_pages.cache_dir,
                    page_paths=page_paths,
                    page_count=len(pdf_pages),
                ),
                updated,
            )
        if book.file_kind in {"zip", "cbz"} and not group_key:
            members = list_archive_image_members(original_path)
            if _should_stream_zip_import(original_path, members):
                self._verify_zip_image_members(original_path, members)
                cover_path = self._generate_zip_cover(original_path, cover_dir)
                updated = book.with_updates(
                    local_path=str(original_path),
                    file_kind=book.file_kind,
                    page_count=len(members),
                    cover_thumbnail_path=str(cover_path) if cover_path else book.cover_thumbnail_path,
                )
                return (
                    ImportResult(
                        book_id=book.id,
                        book_dir=book_dir,
                        original_path=original_path,
                        pages_dir=pages_dir,
                        page_paths=[],
                        page_count=len(members),
                    ),
                    updated,
                )
        if book.file_kind in {"zip", "cbz"}:
            page_paths = self._extract_zip_pages(original_path, pages_dir, member_names=member_names)
        elif book.file_kind in {"rar", "cbr"}:
            page_paths = self._extract_rar_pages(original_path, pages_dir, member_names=member_names)
        elif book.file_kind in {"7z", "cb7"}:
            page_paths = self._extract_7z_pages(original_path, pages_dir, member_names=member_names)
        else:
            raise RuntimeError(f"library import does not support {book.file_kind} yet")
        cover_path = self._generate_cover(page_paths, cover_dir)
        updated = book.with_updates(
            local_path=str(pages_dir),
            file_kind="folder",
            page_count=len(page_paths),
            cover_thumbnail_path=str(cover_path) if cover_path else book.cover_thumbnail_path,
        )
        return (
            ImportResult(
                book_id=book.id,
                book_dir=book_dir,
                original_path=original_path,
                pages_dir=pages_dir,
                page_paths=page_paths,
                page_count=len(page_paths),
            ),
            updated,
        )

    def _verify_zip_image_members(
        self, archive_path: Path, members: list[ArchiveImageMember]
    ) -> None:
        """Stream every accepted page to EOF so zipfile verifies its CRC.

        The archive remains in the unpublishable staging directory until this
        completes. Metadata validation has already checked path, count, member
        size and compression ratio through ``list_archive_image_members``.
        """
        expected = {archive_display_name(member.name) for member in members}
        verified = 0
        with zipfile.ZipFile(archive_path) as archive:
            for info in archive.infolist():
                if info.is_dir() or archive_display_name(info.filename) not in expected:
                    continue
                # Reading through ZIPExtFile to EOF performs the standard ZIP
                # CRC check without materializing any page on disk.
                with archive.open(info) as source:
                    while source.read(1024 * 1024):
                        pass
                verified += 1
        if verified != len(members):
            raise RuntimeError("archive image listing changed while importing")

    def _generate_zip_cover(self, archive_path: Path, cover_dir: Path) -> Path | None:
        pages, temporary_dir = open_zip_pages_for_viewer(archive_path)
        try:
            return self._generate_cover([pages[0]] if pages else [], cover_dir)
        finally:
            if temporary_dir is not None:
                shutil.rmtree(temporary_dir, ignore_errors=True)

    def _generate_cover(self, page_paths: list[Path], cover_dir: Path) -> Path | None:
        if not page_paths:
            return None
        cover_path = cover_dir / "cover.jpg"
        try:
            with Image.open(page_paths[0]) as image:
                image.thumbnail((360, 540))
                image.convert("RGB").save(cover_path, format="JPEG", quality=88)
            return cover_path.resolve()
        except Exception:
            return None

    def _extract_zip_pages(self, archive_path: Path, pages_dir: Path, member_names: set[str] | None = None) -> list[Path]:
        list_archive_image_members(archive_path)
        self._clear_page_dir(pages_dir)
        page_paths: list[Path] = []
        with zipfile.ZipFile(archive_path) as archive:
            members = sorted(
                [
                    info
                    for info in archive.infolist()
                    if not info.is_dir()
                    and is_archive_image_member(info.filename)
                    and (member_names is None or archive_display_name(info.filename) in member_names)
                ],
                key=lambda info: natural_sort_key(archive_display_name(info.filename)),
            )
            for index, info in enumerate(members, start=1):
                suffix = Path(archive_display_name(info.filename)).suffix.lower() or ".img"
                output = pages_dir / f"{index:06d}{suffix}"
                with archive.open(info) as source, output.open("wb") as destination:
                    copy_stream_limited(source, destination)
                page_paths.append(output.resolve())
        return page_paths

    def _extract_rar_pages(self, archive_path: Path, pages_dir: Path, member_names: set[str] | None = None) -> list[Path]:
        list_archive_image_members(archive_path)
        try:
            import rarfile
        except ImportError as exc:
            return self._extract_external_pages(
                archive_path,
                pages_dir,
                member_names=member_names,
                primary_error=exc,
            )
        try:
            with rarfile.RarFile(archive_path) as archive:
                members = sorted(
                    [
                        info
                        for info in archive.infolist()
                        if not info.isdir()
                        and is_archive_image_member(info.filename)
                        and (member_names is None or archive_display_name(info.filename) in member_names)
                    ],
                    key=lambda info: natural_sort_key(archive_display_name(info.filename)),
                )
        except Exception as exc:
            return self._extract_external_pages(
                archive_path,
                pages_dir,
                member_names=member_names,
                primary_error=exc,
            )
        self._clear_page_dir(pages_dir)
        page_paths: list[Path] = []
        try:
            with rarfile.RarFile(archive_path) as archive:
                for index, info in enumerate(members, start=1):
                    suffix = Path(archive_display_name(info.filename)).suffix.lower() or ".img"
                    output = pages_dir / f"{index:06d}{suffix}"
                    with archive.open(info) as source, output.open("wb") as destination:
                        copy_stream_limited(source, destination)
                    page_paths.append(output.resolve())
        except rarfile.Error as exc:
            # rarfile reads headers itself but needs an unrar-compatible tool on
            # PATH to decompress. Fall back to the bundled 7-Zip when it has none.
            return self._extract_external_pages(
                archive_path,
                pages_dir,
                member_names=member_names,
                primary_error=exc,
            )
        return page_paths

    def _extract_7z_pages(self, archive_path: Path, pages_dir: Path, member_names: set[str] | None = None) -> list[Path]:
        self._clear_page_dir(pages_dir)
        extract_7z_images(archive_path, pages_dir)
        return self._normalize_extracted_pages(pages_dir, member_names=member_names)

    def _extract_external_pages(
        self,
        archive_path: Path,
        pages_dir: Path,
        member_names: set[str] | None = None,
        primary_error: Exception | None = None,
    ) -> list[Path]:
        self._clear_page_dir(pages_dir)
        extract_external_archive_images(archive_path, pages_dir, member_names=member_names, primary_error=primary_error)
        return self._normalize_extracted_pages(pages_dir, member_names=member_names)

    def _normalize_extracted_pages(self, pages_dir: Path, member_names: set[str] | None = None) -> list[Path]:
        image_paths = [
            path
            for path in collect_folder_images(pages_dir)
            if member_names is None or archive_display_name(str(path.relative_to(pages_dir))) in member_names
        ]
        normalized_paths: list[Path] = []
        for index, path in enumerate(image_paths, start=1):
            suffix = path.suffix.lower() or ".img"
            output = pages_dir / f"{index:06d}{suffix}"
            if path.resolve() != output.resolve():
                output.parent.mkdir(parents=True, exist_ok=True)
                path.replace(output)
            normalized_paths.append(output.resolve())
        for item in sorted(pages_dir.rglob("*"), key=lambda value: len(value.parts), reverse=True):
            if item.is_file() and item not in normalized_paths:
                item.unlink(missing_ok=True)
            elif item.is_dir():
                try:
                    item.rmdir()
                except OSError:
                    pass
        return normalized_paths

    def _clear_page_dir(self, pages_dir: Path) -> None:
        for old_page in pages_dir.iterdir():
            if old_page.is_file():
                old_page.unlink()
            elif old_page.is_dir():
                shutil.rmtree(old_page, ignore_errors=True)


class BookScanner:
    def scan(self, source_path: Path) -> Book:
        path = source_path.expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(path)
        if path.is_dir():
            return self._scan_folder(path)
        if path.is_file() and is_image(path):
            return self._scan_image(path)
        if path.is_file() and is_pdf(path):
            return self._scan_pdf(path)
        if path.is_file() and is_archive(path):
            return self._scan_archive(path)
        raise RuntimeError(f"unsupported book source: {path}")

    def scan_many(self, source_path: Path) -> list[Book]:
        path = source_path.expanduser().resolve()
        if path.is_file() and is_archive(path):
            groups = discover_archive_volume_groups(path)
            if len(groups) >= 2:
                return [self._book_for_archive_group(path, group) for group in groups]
        return [self.scan(path)]

    def _scan_folder(self, path: Path) -> Book:
        pages = collect_folder_images(path)
        return self._book_for_path(path, file_kind="folder", page_count=len(pages))

    def _scan_image(self, path: Path) -> Book:
        return self._book_for_path(path, file_kind="image", page_count=1)

    def _scan_pdf(self, path: Path) -> Book:
        return self._book_for_path(path, file_kind="pdf", page_count=pdf_page_count(path))

    def _scan_archive(self, path: Path) -> Book:
        suffix = path.suffix.lower()
        page_count = len(list_archive_image_members(path))
        return self._book_for_path(path, file_kind=suffix.lstrip("."), page_count=page_count)

    def _book_for_archive_group(self, path: Path, group: ArchiveVolumeGroup) -> Book:
        suffix = path.suffix.lower()
        source_uri = archive_group_source_uri(path, group.key)
        return Book(
            id=local_archive_group_content_id(path, group),
            title=group.title,
            source_uri=source_uri,
            local_path=str(path),
            source_kind="local",
            file_kind=suffix.lstrip("."),
            page_count=group.page_count,
        )

    def _book_for_path(self, path: Path, file_kind: str, page_count: int | None) -> Book:
        local_path = str(path)
        return Book(
            id=local_content_id(path),
            title=path.stem if path.is_file() else path.name,
            source_uri=local_path,
            local_path=local_path,
            source_kind="local",
            file_kind=file_kind,
            page_count=page_count,
        )


def local_content_id(path: Path) -> str:
    stat = path.stat()
    digest = sha256()
    digest.update(str(path.resolve()).encode("utf-8"))
    digest.update(str(stat.st_size).encode("ascii"))
    digest.update(str(stat.st_mtime_ns).encode("ascii"))
    if path.is_file():
        _update_partial_file_hash(path, digest)
    return "local:" + digest.hexdigest()[:32]


def local_archive_group_content_id(path: Path, group: ArchiveVolumeGroup) -> str:
    stat = path.stat()
    digest = sha256()
    digest.update(str(path.resolve()).encode("utf-8"))
    digest.update(str(stat.st_size).encode("ascii"))
    digest.update(str(stat.st_mtime_ns).encode("ascii"))
    digest.update(group.key.encode("utf-8"))
    digest.update(str(group.page_count).encode("ascii"))
    for member in group.members[:3] + group.members[-3:]:
        digest.update(member.name.encode("utf-8"))
        if member.size is not None:
            digest.update(str(member.size).encode("ascii"))
    return "local-archive-group:" + digest.hexdigest()[:32]


def archive_group_source_uri(path: Path, group_key: str) -> str:
    return f"{path.resolve()}#mangacrisp-group={group_key}"


def archive_group_key_from_source_uri(source_uri: str) -> str:
    for marker in ("#mangacrisp-group=", "#raiv-group="):
        if marker in source_uri:
            return source_uri.split(marker, 1)[1]
    return ""


def archive_member_names_for_group(archive_path: Path, group_key: str) -> set[str]:
    groups = discover_archive_volume_groups(archive_path)
    for group in groups:
        if group.key == group_key:
            return {member.name for member in group.members}
    if not group_key:
        return {member.name for member in list_archive_image_members(archive_path)}
    raise RuntimeError(f"archive group not found: {group_key}")


def _should_stream_zip_import(
    archive_path: Path, members: list[ArchiveImageMember]
) -> bool:
    """Choose the lazy managed-ZIP representation before any extraction."""
    try:
        if archive_path.stat().st_size >= LARGE_ZIP_STREAM_THRESHOLD_BYTES:
            return True
    except OSError:
        raise RuntimeError(f"could not inspect archive size: {archive_path}")
    expanded = sum(max(0, int(member.size or 0)) for member in members)
    return expanded > LARGE_ZIP_EXPANDED_THRESHOLD_BYTES


def managed_book_dir_for_book(book: Book, library_dir: Path) -> Path:
    return library_dir / managed_book_dir_name(book.title, book.id)


def _rewrite_staged_path(path: Path, staging_dir: Path, book_dir: Path) -> Path:
    try:
        relative = path.relative_to(staging_dir)
    except ValueError:
        return path
    return book_dir / relative


def managed_book_dir_from_book(book: Book, library_dir: Path) -> Path | None:
    local_path = Path(book.local_path).expanduser()
    try:
        relative = local_path.relative_to(library_dir.expanduser())
    except ValueError:
        return None
    parts = relative.parts
    if not parts:
        return None
    return library_dir.expanduser() / parts[0]


def managed_book_dir_name(title: str, book_id: str) -> str:
    prefix = sanitize_path_component(title)[:80].strip(" ._") or "Untitled"
    suffix = book_id.replace(":", "_")[:18]
    return f"{prefix}__{suffix}"


def sanitize_path_component(value: str) -> str:
    sanitized = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value)
    sanitized = re.sub(r"\s+", " ", sanitized).strip()
    return sanitized or "Untitled"


def _update_partial_file_hash(path: Path, digest: Any) -> None:
    chunk_size = 65536
    size = path.stat().st_size
    with path.open("rb") as handle:
        digest.update(handle.read(chunk_size))
        if size > chunk_size:
            handle.seek(max(0, size - chunk_size))
            digest.update(handle.read(chunk_size))


def _book_from_row(row: sqlite3.Row) -> Book:
    return Book(
        id=row["id"],
        title=row["title"],
        source_uri=row["source_uri"],
        local_path=row["local_path"],
        source_kind=row["source_kind"],
        file_kind=row["file_kind"],
        page_count=row["page_count"],
        cover_page_index=row["cover_page_index"],
        cover_thumbnail_path=row["cover_thumbnail_path"],
        reading_status=row["reading_status"],
        last_opened_at=row["last_opened_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _reading_state_from_row(row: sqlite3.Row) -> ReadingState:
    return ReadingState(
        book_id=row["book_id"],
        page_index=row["page_index"],
        spread_mode=row["spread_mode"],
        reading_direction=row["reading_direction"],
        cover_single=bool(row["cover_single"]),
        fit_mode=row["fit_mode"],
        zoom=row["zoom"],
        pan_x=row["pan_x"],
        pan_y=row["pan_y"],
        correction_preset=row["correction_preset"],
        updated_at=row["updated_at"],
    )


def _bookmark_from_row(row: sqlite3.Row) -> Bookmark:
    return Bookmark(
        id=row["id"],
        book_id=row["book_id"],
        page_index=row["page_index"],
        label=row["label"],
        note=row["note"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
