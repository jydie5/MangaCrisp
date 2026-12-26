from __future__ import annotations

import re
import shutil
import sqlite3
import sys
import threading
import time
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from mangacrisp_app.archive_utils import is_image, natural_sort_key
from mangacrisp_app.book_availability import Availability, AvailabilityScan
from mangacrisp_app.branding import APP_NAME
from mangacrisp_app.capture_window import CaptureWindow
from mangacrisp_app.correction_cache import remove_enhancement_cache_for_sources
from mangacrisp_app.diagnostics import diagnostics_text
from mangacrisp_app.i18n import (
    current_language,
    load_language_preference,
    save_language_preference,
    tr,
)
from mangacrisp_app.library import (
    Book,
    Bookmark,
    LibraryPaths,
    LibraryService,
    ReadingState,
    is_library_dir_confirmed,
    managed_book_dir_from_book,
    save_library_settings,
)
from mangacrisp_app.page_provider import (
    PdfPageIdentityProvider,
    PdfPageList,
    open_pages_for_viewer,
)
from mangacrisp_app.platform import open_directory
from mangacrisp_app.quality_settings import (
    load_startup_preferences,
    save_startup_preferences,
)
from mangacrisp_app.relink import apply_relink, external_image, preview_relink
from mangacrisp_app.shelf_metadata import (
    ShelfEntry,
    ShelfMetadataStore,
    inferred_volume,
)
from mangacrisp_app.viewer import (
    DEFAULT_FORWARD_PREFETCH_COUNT,
    DEFAULT_PREVIOUS_PREFETCH_COUNT,
    PYSIDE_IMPORT_ERROR,
    SpreadWindow,
    collect_processed_pages,
    default_spread_order,
    show_help_dialog,
)


def duplicate_candidates(books: Iterable[Book]) -> list[list[Book]]:
    """Group shelf metadata only; never open files or infer content equality."""
    groups: dict[tuple[str, int], list[Book]] = {}
    for book in books:
        title = " ".join(unicodedata.normalize("NFKC", book.title).casefold().split())
        if title and book.page_count and book.page_count > 0:
            groups.setdefault((title, book.page_count), []).append(book)
    return [group for group in groups.values() if len(group) > 1]


if PYSIDE_IMPORT_ERROR is None:
    from PySide6.QtCore import (
        QEvent,
        QItemSelectionModel,
        QObject,
        QSize,
        Qt,
        QTimer,
        Signal,
    )
    from PySide6.QtGui import QAction, QIcon
    from PySide6.QtWidgets import (
        QApplication,
        QCheckBox,
        QComboBox,
        QDialog,
        QDialogButtonBox,
        QFileDialog,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMainWindow,
        QMenu,
        QMessageBox,
        QPlainTextEdit,
        QPushButton,
        QStackedWidget,
        QToolButton,
        QVBoxLayout,
        QWidget,
    )
else:
    QEvent = QItemSelectionModel = QTimer = QObject = QSize = Qt = Signal = QAction = QIcon = QApplication = QFileDialog = QCheckBox = QComboBox = QHBoxLayout = QLabel = QListWidget = QListWidgetItem = QLineEdit = QMessageBox = QMenu = QPushButton = QStackedWidget = QToolButton = QVBoxLayout = QWidget = None
    QMainWindow = object


class BookshelfSignals(QObject):
    register_progress = Signal(object, object)
    register_done = Signal(object, object)


READING_STATUS_LABELS = {
    "unread": "未読",
    "reading": "読書中",
    "completed": "読了",
}
READING_STATUS_FILTER_ALL = "all"
READING_STATUS_FILTERS = (READING_STATUS_FILTER_ALL, "unread", "reading", "completed")

BOOK_SORT_TITLE = "title"
BOOK_SORT_LAST_OPENED = "last_opened"
BOOK_SORT_CREATED = "created"
BookSnapshot = tuple[Book, ReadingState | None]

# These are ordinary image files rather than a registered book. Keeping the
# path relative to the package also works from a source checkout and bundle.
QUALITY_DEMO_DIR = Path(__file__).resolve().parent / "assets" / "quality_demo"
QUALITY_DEMO_FILENAMES = ("01.png", "02.png", "03.png")


def quality_demo_pages() -> list[Path]:
    """Return the shipped originals, or fail clearly when packaging omitted one."""
    pages = [QUALITY_DEMO_DIR / name for name in QUALITY_DEMO_FILENAMES]
    missing = [path for path in pages if not path.is_file()]
    if missing:
        raise OSError(
            "missing quality demo images: " + ", ".join(str(path) for path in missing)
        )
    return pages


def volume_badge(title: str) -> str:
    match = re.search(r"第\s*([0-9０-９]+)\s*巻", title)
    if match:
        return f"第{match.group(1)}巻"
    match = re.search(r"\bv(?:ol(?:ume)?\.?)?\s*(\d+[a-zA-Z]?)\b", title, flags=re.IGNORECASE)
    if match:
        return f"v{match.group(1)}"
    return ""


def compact_book_title(title: str, badge: str) -> str:
    compact = title
    if badge:
        compact = compact.replace(badge, "")
        compact = re.sub(r"\bv(?:ol(?:ume)?\.?)?\s*" + re.escape(badge[1:]) + r"\b", "", compact, flags=re.IGNORECASE)
    compact = re.sub(r"[_\s]+", " ", compact).strip(" -_")
    if len(compact) > 19:
        compact = compact[:18] + "…"
    return compact or title[:19]


def bookshelf_label(book: Book, state: ReadingState | None) -> str:
    pages = tr("未解析") if book.page_count is None else tr("{count}ページ", count=book.page_count)
    status_key = READING_STATUS_LABELS.get(book.reading_status)
    status = tr(status_key) if status_key else book.reading_status
    parts = [book.title, pages, status]
    if state is not None:
        parts.append(f"p.{state.page_index + 1}")
    return "    ".join(parts)


def bookshelf_grid_label(book: Book, state: ReadingState | None) -> str:
    badge = volume_badge(book.title)
    title = compact_book_title(book.title, badge)
    page_text = tr("未解析") if book.page_count is None else f"{book.page_count}"
    lines = [badge or title]
    if badge:
        lines.append(title)
    if state is not None:
        lines.append(f"p.{state.page_index + 1} / {page_text}")
    status_key = READING_STATUS_LABELS.get(book.reading_status)
    lines.append(tr(status_key) if status_key else book.reading_status)
    return "\n".join(lines)


def _book_title_sort_key(book: Book) -> tuple:
    return (natural_sort_key(book.title), natural_sort_key(str(Path(book.local_path).parent)), book.id)


def books_in_folder_display_order(books: list[Book]) -> list[Book]:
    return sorted(books, key=_book_title_sort_key)


def filter_books_for_discovery(
    snapshot: list[BookSnapshot],
    query: str = "",
    sort_key: str = BOOK_SORT_TITLE,
    recent_only: bool = False,
    reading_status: str = READING_STATUS_FILTER_ALL,
) -> list[BookSnapshot]:
    """Filter and sort a cached bookshelf snapshot without touching storage."""
    normalized_query = query.strip().casefold()
    entries = [
        entry
        for entry in snapshot
        if (not normalized_query or normalized_query in entry[0].title.casefold())
        and (not recent_only or entry[0].last_opened_at is not None)
        and (reading_status == READING_STATUS_FILTER_ALL or entry[0].reading_status == reading_status)
    ]
    if sort_key == BOOK_SORT_LAST_OPENED:
        entries.sort(key=lambda entry: _book_title_sort_key(entry[0]))
        return sorted(
            entries,
            key=lambda entry: (entry[0].last_opened_at is not None, entry[0].last_opened_at or ""),
            reverse=True,
        )
    if sort_key == BOOK_SORT_CREATED:
        entries.sort(key=lambda entry: _book_title_sort_key(entry[0]))
        return sorted(
            entries,
            key=lambda entry: (entry[0].created_at is not None, entry[0].created_at or ""),
            reverse=True,
        )
    return sorted(entries, key=lambda entry: _book_title_sort_key(entry[0]))


def series_ordered_entries(
    entries: list[BookSnapshot], metadata: ShelfMetadataStore
) -> list[BookSnapshot]:
    """Present inferred/manual series as adjacent, volume-ordered shelf cards."""
    return sorted(
        entries,
        key=lambda entry: (
            metadata.series_name(entry[0]).casefold(),
            metadata.entry(entry[0].id).volume_order
            if metadata.entry(entry[0].id).volume_order is not None
            else inferred_volume(entry[0].title)
            if inferred_volume(entry[0].title) is not None
            else 2**31,
            _book_title_sort_key(entry[0]),
        ),
    )


def next_book_after_reading(
    current_book_id: str,
    books: list[Book],
    metadata: ShelfMetadataStore | None = None,
) -> Book | None:
    """Return the next volume in a configured series, or legacy shelf order.

    The optional metadata argument keeps callers outside the bookshelf (and
    older tests) compatible while the reader gains a predictable next-volume
    action for both inferred and manually named series.
    """
    current = next((book for book in books if book.id == current_book_id), None)
    if current is None:
        return None
    if metadata is not None:
        return metadata.next_book(current, books)
    ordered_books = books_in_folder_display_order(books)
    for index, book in enumerate(ordered_books):
        if book.id == current_book_id:
            if index + 1 >= len(ordered_books):
                return None
            return ordered_books[index + 1]
    return None


def reading_state_from_window(book_id: str, window: SpreadWindow) -> ReadingState:
    return ReadingState(
        book_id=book_id,
        page_index=window.index,
        spread_mode="single" if window.page_layout_mode == "vertical" else window.page_layout_mode,
        reading_direction=window.reading_direction,
        cover_single=window.cover_single,
        fit_mode="page",
        correction_preset=window.quality_preset_for_state,
    )


def format_bytes(size: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


def directory_size(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for item in path.rglob("*"):
        if item.is_file():
            try:
                total += item.stat().st_size
            except OSError:
                continue
    return total


def library_location_label(paths: LibraryPaths) -> str:
    return tr(
        "保存先: {path}    使用量: {size}",
        path=paths.library_dir,
        size=format_bytes(directory_size(paths.library_dir)),
    )


def preferred_reader_size(screen_geometry) -> QSize:
    if screen_geometry is None:
        return QSize(1400, 900)
    width = screen_geometry.width()
    height = screen_geometry.height()
    target_width = min(1600, max(1200, int(width * 0.88)))
    target_height = min(1000, max(820, int(height * 0.88)))
    return QSize(min(target_width, width), min(target_height, height))


def bookshelf_shortcuts_text() -> str:
    return "\n".join(
        tr(item)
        for item in [
            "ファイル/フォルダをドロップ: 本棚へ登録",
            "ダブルクリック: 読む",
            "読む: 選択中の本を開く",
            "Command/Ctrl+クリック, Shift+クリック: 複数選択",
            "右クリック: 読む / 進捗を変更 / 本棚から削除",
            "Delete: 選択中の本を本棚から削除。元ZIP/RARは残す",
            "本棚から削除: 確認後、MangaCrisp管理フォルダを削除。元ZIP/RARは残す",
            "保存先を開く: ファイル管理画面でMangaCrisp Libraryを表示",
            "H / ?: このヘルプを表示",
        ]
    )


def dropped_local_paths(mime_data) -> list[Path]:
    if mime_data is None or not mime_data.hasUrls():
        return []
    paths: list[Path] = []
    for url in mime_data.urls():
        if not url.isLocalFile():
            continue
        local_path = url.toLocalFile()
        if local_path:
            paths.append(Path(local_path))
    return paths


DELETE_CONFIRMATION_TITLE_PREVIEW = 3


BOOKSHELF_STYLE_SHEET = """
QWidget#bookshelfRoot {
    background: #0e1622;
    color: #eef5f3;
}
QWidget#bookshelfRoot QLabel#headerTitle {
    color: #f3faf8;
    font-size: 28px;
    font-weight: 700;
}
QWidget#bookshelfRoot QLabel#headerSubtitle {
    color: #aeb8c2;
    font-size: 14px;
}
QWidget#bookshelfRoot QLabel#languageLabel,
QWidget#bookshelfRoot QLabel#libraryLocation,
QWidget#bookshelfRoot QLabel#statusLabel {
    color: #aeb8c2;
}
QWidget#bookshelfRoot QWidget#librarySummaryCard,
QWidget#bookshelfRoot QWidget#libraryInfoCard,
QWidget#bookshelfRoot QWidget#discoveryBar,
QWidget#bookshelfRoot QWidget#actionBar {
    background: #151f2e;
    border: 1px solid #26364a;
    border-radius: 14px;
}
QWidget#bookshelfRoot QWidget#discoveryBar QLabel {
    color: #aeb8c2;
    font-size: 13px;
    font-weight: 600;
}
QWidget#bookshelfRoot QLineEdit#bookSearch,
QWidget#bookshelfRoot QComboBox#bookSort,
QWidget#bookshelfRoot QComboBox#readingStatusFilter {
    background: #0b1320;
    border: 1px solid #3b4d62;
    border-radius: 9px;
    color: #eef5f3;
    min-height: 38px;
    padding: 0 10px;
}
QWidget#bookshelfRoot QLineEdit#bookSearch:focus,
QWidget#bookshelfRoot QComboBox#bookSort:focus,
QWidget#bookshelfRoot QComboBox#readingStatusFilter:focus {
    border: 2px solid #66d9c4;
}
QWidget#bookshelfRoot QLineEdit#bookSearch::placeholder {
    color: #778695;
}
QWidget#bookshelfRoot QComboBox#bookSort QAbstractItemView,
QWidget#bookshelfRoot QComboBox#readingStatusFilter QAbstractItemView {
    background: #151f2e;
    border: 1px solid #3b4d62;
    color: #eef5f3;
    selection-background-color: #183d3b;
    selection-color: #66d9c4;
}
QWidget#bookshelfRoot QPushButton#recentButton:checked {
    background: #183d3b;
    border-color: #66d9c4;
    color: #66d9c4;
}
QWidget#bookshelfRoot QLabel#libraryCount {
    color: #66d9c4;
    font-size: 16px;
    font-weight: 700;
}
QWidget#bookshelfRoot QListWidget#bookGrid {
    background: #0b1320;
    border: 1px solid #26364a;
    border-radius: 14px;
    padding: 10px;
    outline: 0;
}
QWidget#bookshelfRoot QListWidget#bookGrid::item {
    background: #151f2e;
    border: 1px solid #26364a;
    border-radius: 12px;
    color: #eef5f3;
    margin: 6px;
    padding: 10px;
}
QWidget#bookshelfRoot QListWidget#bookGrid::item:hover {
    background: #1c2b3d;
    border-color: #436074;
}
QWidget#bookshelfRoot QListWidget#bookGrid::item:selected {
    background: #183d3b;
    border: 2px solid #66d9c4;
    color: #f3faf8;
}
QWidget#bookshelfRoot QPushButton,
QWidget#bookshelfRoot QToolButton {
    background: #1d293a;
    border: 1px solid #3b4d62;
    border-radius: 9px;
    color: #eef5f3;
    font-size: 14px;
    font-weight: 600;
    min-height: 38px;
    padding: 0 14px;
}
QWidget#bookshelfRoot QPushButton:hover,
QWidget#bookshelfRoot QToolButton:hover {
    border-color: #66d9c4;
}
QWidget#bookshelfRoot QPushButton:pressed,
QWidget#bookshelfRoot QToolButton:pressed {
    background: #183d3b;
    color: #66d9c4;
}
QWidget#bookshelfRoot QPushButton:focus,
QWidget#bookshelfRoot QToolButton:focus {
    border: 2px solid #66d9c4;
}
QWidget#bookshelfRoot QPushButton#primaryButton {
    background: #66d9c4;
    border-color: #66d9c4;
    color: #0b1820;
    font-weight: 700;
    min-width: 112px;
}
QWidget#bookshelfRoot QPushButton#primaryButton:hover {
    background: #8ae8d5;
    border-color: #8ae8d5;
}
QWidget#bookshelfRoot QPushButton#dangerButton {
    background: #242a36;
    border-color: #5a4350;
    color: #ffb8b0;
}
QWidget#bookshelfRoot QPushButton#dangerButton:hover {
    border-color: #ff8d87;
}
QWidget#bookshelfRoot QPushButton:disabled,
QWidget#bookshelfRoot QPushButton#primaryButton:disabled,
QWidget#bookshelfRoot QPushButton#dangerButton:disabled {
    background: #1a2431;
    border-color: #2b394a;
    color: #697888;
}
QWidget#bookshelfRoot QMenu {
    background: #151f2e;
    color: #eef5f3;
    border: 1px solid #3b4d62;
    padding: 6px;
}
QWidget#bookshelfRoot QMenu::item { padding: 6px 14px; }
QWidget#bookshelfRoot QMenu::item:selected { background: #183d3b; color: #66d9c4; }
QWidget#bookshelfRoot QPushButton#iconButton,
QWidget#bookshelfRoot QToolButton#iconButton {
    min-width: 40px;
    max-width: 40px;
    padding: 6px;
}
QWidget#bookshelfRoot QComboBox#languageSelector {
    background: #151f2e;
    border: 1px solid #3b4d62;
    border-radius: 8px;
    color: #eef5f3;
    min-height: 34px;
    min-width: 118px;
    padding: 0 10px;
}
QWidget#bookshelfRoot QComboBox#languageSelector:focus {
    border: 2px solid #66d9c4;
}
QWidget#bookshelfRoot QComboBox#languageSelector QAbstractItemView {
    background: #151f2e;
    border: 1px solid #3b4d62;
    color: #eef5f3;
    selection-background-color: #183d3b;
    selection-color: #66d9c4;
}
QWidget#bookshelfRoot QScrollBar:vertical {
    background: #0e1622;
    width: 10px;
    margin: 0;
}
QWidget#bookshelfRoot QScrollBar::handle:vertical {
    background: #3b4d62;
    border-radius: 5px;
    min-height: 28px;
}
QWidget#bookshelfRoot QScrollBar::add-line:vertical,
QWidget#bookshelfRoot QScrollBar::sub-line:vertical { height: 0; }
QWidget#bookshelfRoot QScrollBar::handle:vertical:hover {
    background: #66d9c4;
}
"""


def bookshelf_style_sheet(theme: str) -> str:
    """Keep both shelf themes on the same calm, high-contrast visual system."""
    if theme != "light":
        return BOOKSHELF_STYLE_SHEET
    replacements = {
        "#0e1622": "#f4f7f8",
        "#0b1320": "#ffffff",
        "#151f2e": "#ffffff",
        "#1d293a": "#edf2f4",
        "#1c2b3d": "#e5f3f0",
        "#183d3b": "#d6f1ea",
        "#26364a": "#d0dadd",
        "#3b4d62": "#9babb0",
        "#436074": "#6e888d",
        "#1a2431": "#e4eaec",
        "#2b394a": "#c6d0d3",
        "#eef5f3": "#17242a",
        "#f3faf8": "#102027",
        "#aeb8c2": "#52676e",
        "#778695": "#718187",
        "#697888": "#728188",
        "#0b1820": "#103c36",
    }
    stylesheet = BOOKSHELF_STYLE_SHEET
    for source, replacement in replacements.items():
        stylesheet = stylesheet.replace(source, replacement)
    return stylesheet


def context_menu_target_ids(clicked_id: str | None, selected_ids: list[str]) -> list[str]:
    """Books a right-click acts on: the selection when the clicked book is in it, otherwise just that book."""
    if clicked_id is None:
        return []
    if clicked_id in selected_ids:
        return list(selected_ids)
    return [clicked_id]


def delete_confirmation_text(titles: list[str], preview_limit: int = DELETE_CONFIRMATION_TITLE_PREVIEW) -> tuple[str, str]:
    """Question and detail text for one shared delete confirmation, whatever the book count."""
    count = len(titles)
    if count == 1:
        question = tr("この本を本棚から削除しますか？")
    else:
        question = tr("{count}冊を本棚から削除しますか？", count=count)
    shown = titles[:preview_limit]
    lines = list(shown)
    if count > len(shown):
        lines.append(tr("ほか{count}冊", count=count - len(shown)))
    detail = "\n".join(lines) + "\n\n" + tr(
        "MangaCrispが作成した展開済みフォルダ、読書位置、しおりを削除します。\n元のZIP/RAR/7zファイルは削除しません。"
    )
    return question, detail


def delete_outcome_message(deleted_titles: list[str], failed_titles: list[str]) -> str:
    if failed_titles and not deleted_titles:
        if len(failed_titles) == 1:
            return tr("削除できませんでした: {title}", title=failed_titles[0])
        return tr("削除できませんでした: {count}冊 ({titles})", count=len(failed_titles), titles=", ".join(failed_titles))
    if failed_titles:
        return tr(
            "{deleted}冊を削除しました。削除できませんでした: {titles}",
            deleted=len(deleted_titles),
            titles=", ".join(failed_titles),
        )
    if len(deleted_titles) == 1:
        return tr("本棚から削除しました: {title}", title=deleted_titles[0])
    return tr("{count}冊を本棚から削除しました。", count=len(deleted_titles))


@dataclass(frozen=True)
class RemoteRegistration:
    path: Path
    identity: str
    revision: str | None
    title: str
    preview_position: tuple[int, int] | None = None

    def matches(self, book: Book) -> bool:
        """Only a complete single volume at the requested strong revision."""
        if not self.revision or not (self.revision.startswith('"') and self.revision.endswith('"')):
            return False
        digest = LibraryService.remote_digest(self.identity)
        version = sha256(self.revision.encode()).hexdigest()
        return (
            book.source_kind == "remote"
            and book.id == "remote:" + digest[:32]
            and book.source_uri == f"remote:{digest}/{version}"
        )

    def reading_page(self, books: list[Book]) -> int | None:
        if self.preview_position is None or len(books) != 1 or not self.matches(books[0]):
            return None
        page, count = self.preview_position
        return page if count == books[0].page_count and 0 <= page < count else None

    def discard_staged_zip(self, library: LibraryService, books: list[Book]) -> None:
        """Retire only our exact WebDAV staging file after a managed copy exists."""
        from mangacrisp_app.remote_sources import (
            RemoteItem,
            _revision_path,
            cached_revision_matches,
            remote_cache_path,
        )

        if len(books) != 1 or books[0].file_kind not in {"zip", "cbz"} or not self.matches(books[0]):
            return
        parts = self.identity.split(":", 2)
        if len(parts) != 3 or parts[0] != "remote":
            return
        root = library.paths.cache_dir / "remote-sources"
        item = RemoteItem(parts[1], parts[2], self.title, False, self.revision)
        expected = remote_cache_path(root, item)
        if self.path != expected or self.path.is_symlink() or self.path.parent.is_symlink() or root.is_symlink():
            return
        target = Path(books[0].local_path)
        try:
            if not target.resolve().is_relative_to(library.paths.library_dir.resolve()):
                return
            if (not target.is_file() or not cached_revision_matches(expected, self.revision)
                    or target.samefile(expected) or target.stat().st_size != expected.stat().st_size):
                return
            expected.unlink()
            _revision_path(expected).unlink(missing_ok=True)
        except OSError:
            # A cache miss or concurrent eviction cannot invalidate the import.
            return


class BookshelfWindow(QMainWindow):
    def __init__(self, library: LibraryService | None = None, *, resume_on_startup: bool = True) -> None:
        super().__init__()
        self.library = library or LibraryService.open()
        self.active_reader: SpreadWindow | None = None
        self._active_book_id: str | None = None
        self._resume_page: QWidget | None = None
        self._closing = False
        self._settings_path = self.library.paths.settings_path or self.library.paths.base_dir / "settings.json"
        self.shelf_metadata = ShelfMetadataStore(self.library.paths.base_dir / "shelf-metadata.json")
        auto_resume, resume_id = load_startup_preferences(self._settings_path)
        self.active_capture: CaptureWindow | None = None
        self.capture_windows_hidden = False
        self.suppress_reader_return = False
        self.register_queue: list[Path | RemoteRegistration] = []
        self._opening_remote: RemoteRegistration | None = None
        self._preview_page: int | None = None
        self.register_total = 0
        self.register_done_count = 0
        self.register_running = False
        self._book_snapshot: list[BookSnapshot] = []
        self._scan = AvailabilityScan()
        self._open_scan = AvailabilityScan()
        self._pending_open: tuple[Book, bool, float] | None = None
        self._open_timer = QTimer(self)
        self._open_timer.setInterval(20)
        self._open_timer.timeout.connect(self._finish_open_check)
        self._scan_timer = QTimer(self)
        self._scan_timer.setInterval(100)
        self._scan_timer.timeout.connect(self._apply_availability)
        self._availability: dict[str, Availability] = {}
        self._visible_items: dict[str, QListWidgetItem] = {}
        self._book_icon_cache: dict[str, QIcon | None] = {}
        self._book_icon_signatures: dict[str, tuple[str, int, int] | None] = {}
        self._discovery_selected_ids: set[str] = set()
        self._discovery_current_id: str | None = None
        self._discovery_query = ""
        self._discovery_sort = BOOK_SORT_TITLE
        self._discovery_recent_only = False
        self._discovery_reading_status = READING_STATUS_FILTER_ALL
        self._updating_book_view = False
        self.signals = BookshelfSignals()
        self.signals.register_progress.connect(self.on_register_progress)
        self.signals.register_done.connect(self.on_register_done)
        app = QApplication.instance()
        if app is not None:
            app.applicationStateChanged.connect(self._on_application_state_changed)
        self.setWindowTitle(f"{APP_NAME} Bookshelf")
        self.setMinimumSize(900, 620)
        self.resize(1180, 760)
        self.setAcceptDrops(True)

        self.stack = QStackedWidget(self)
        root = QWidget(self.stack)
        root.setObjectName("bookshelfRoot")
        root.setAttribute(Qt.WA_StyledBackground, True)
        root.setStyleSheet(bookshelf_style_sheet(self.shelf_metadata.preferences.theme))
        self.bookshelf_page = root
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(14)

        header_row = QHBoxLayout()
        header_row.setSpacing(12)
        header_block = QWidget(root)
        header_block.setObjectName("headerBlock")
        header_block_layout = QVBoxLayout(header_block)
        header_block_layout.setContentsMargins(0, 0, 0, 0)
        header_block_layout.setSpacing(3)
        header = QLabel(APP_NAME, header_block)
        header.setObjectName("headerTitle")
        header_block_layout.addWidget(header)
        header_subtitle = QLabel(
            tr("ローカルのPDF、画像フォルダ、単画像、zip/cbz/rar/cbr/7z/cb7 を本棚へ登録します。"),
            header_block,
        )
        header_subtitle.setObjectName("headerSubtitle")
        header_subtitle.setWordWrap(True)
        header_block_layout.addWidget(header_subtitle)
        header_row.addWidget(header_block, 1)

        self.continue_button = QPushButton(tr("続きから"), root)
        self.continue_button.setObjectName("secondaryButton")
        self.continue_button.setToolTip(tr("最後に読んだ、非表示にしていない本を開きます。"))
        self.continue_button.clicked.connect(self.open_continue_book)
        header_row.addWidget(self.continue_button)

        self.quality_demo_button = QPushButton(tr("画質比較デモ"), root)
        self.quality_demo_button.setObjectName("secondaryButton")
        self.quality_demo_button.setToolTip(
            tr("3枚の画像でページ送りと原画比較を試せます。")
        )
        self.quality_demo_button.clicked.connect(self.open_quality_demo)
        header_row.addWidget(self.quality_demo_button)

        summary_card = QWidget(root)
        summary_card.setObjectName("librarySummaryCard")
        summary_card.setMinimumWidth(178)
        summary_layout = QVBoxLayout(summary_card)
        summary_layout.setContentsMargins(10, 8, 10, 8)
        summary_layout.setSpacing(0)
        self.library_count_label = QLabel("", summary_card)
        self.library_count_label.setObjectName("libraryCount")
        self.library_count_label.setAlignment(Qt.AlignCenter)
        self.library_count_label.setWordWrap(False)
        summary_layout.addWidget(self.library_count_label)
        header_row.addWidget(summary_card)

        help_button = QPushButton("?", root)
        help_button.setObjectName("iconButton")
        help_button.setToolTip(tr("ショートカットを表示"))
        help_button.clicked.connect(self.show_shortcuts_help)
        header_row.addWidget(help_button)
        more_button = QToolButton(root)
        more_button.setObjectName("iconButton")
        more_button.setText("…")
        more_button.setToolTip(tr("その他の操作"))
        more_button.setPopupMode(QToolButton.InstantPopup)
        more_menu = QMenu(more_button)
        self.auto_resume_action = more_menu.addAction(tr("起動時に読書を自動再開"))
        self.auto_resume_action.setCheckable(True)
        self.auto_resume_action.setChecked(auto_resume)
        self.auto_resume_action.triggered.connect(self._toggle_auto_resume)
        more_menu.addSeparator()
        remote_sources_action = more_menu.addAction(tr("クラウド・NAS"))
        remote_sources_action.triggered.connect(self.open_remote_sources)
        series_action = more_menu.addAction(tr("シリーズを整理…"))
        series_action.triggered.connect(self.edit_selected_series)
        columns_menu = more_menu.addMenu(tr("本棚の列"))
        self.shelf_columns_actions: dict[int, QAction] = {}
        for columns, label in ((0, tr("自動")), (2, "2"), (3, "3"), (4, "4"), (5, "5")):
            action = columns_menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(self.shelf_metadata.preferences.columns == columns)
            action.triggered.connect(lambda _checked=False, value=columns: self.set_shelf_columns(value))
            self.shelf_columns_actions[columns] = action
        theme_menu = more_menu.addMenu(tr("表示テーマ"))
        self.shelf_theme_actions: dict[str, QAction] = {}
        for theme, label in (("dark", tr("ダーク")), ("light", tr("ライト"))):
            action = theme_menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(self.shelf_metadata.preferences.theme == theme)
            action.triggered.connect(lambda _checked=False, value=theme: self.set_shelf_theme(value))
            self.shelf_theme_actions[theme] = action
        more_menu.addSeparator()
        self.recheck_action = more_menu.addAction(tr("本の保存場所を再確認"))
        self.recheck_action.triggered.connect(self.reload_books)
        self.duplicates_action = more_menu.addAction(tr("重複候補"))
        self.duplicates_action.triggered.connect(self.show_duplicate_candidates)
        copy_diagnostics_action = QAction(tr("診断情報をコピー"), more_menu)
        copy_diagnostics_action.triggered.connect(self.copy_diagnostics)
        more_menu.addAction(copy_diagnostics_action)
        clear_cache_action = QAction(tr("キャッシュを削除"), more_menu)
        clear_cache_action.triggered.connect(self.clear_cache)
        more_menu.addAction(clear_cache_action)
        more_menu.addSeparator()
        self.export_records_action = QAction(tr("読書記録を書き出す"), more_menu)
        self.export_records_action.triggered.connect(self.export_reading_records)
        more_menu.addAction(self.export_records_action)
        self.restore_records_action = QAction(tr("読書記録を復元する"), more_menu)
        self.restore_records_action.triggered.connect(self.restore_reading_records)
        more_menu.addAction(self.restore_records_action)
        more_button.setMenu(more_menu)
        header_row.addWidget(more_button)
        language_label = QLabel(tr("言語"), root)
        language_label.setObjectName("languageLabel")
        header_row.addWidget(language_label)
        self.language_combo = QComboBox(root)
        self.language_combo.setObjectName("languageSelector")
        self.language_combo.addItem(tr("システム設定"), "auto")
        self.language_combo.addItem(tr("英語"), "en")
        self.language_combo.addItem(tr("日本語"), "ja")
        preference = load_language_preference(self.library.paths.settings_path)
        preference_index = self.language_combo.findData(preference)
        self.language_combo.setCurrentIndex(max(0, preference_index))
        self.language_combo.currentIndexChanged.connect(self.on_language_preference_changed)
        header_row.addWidget(self.language_combo)
        layout.addLayout(header_row)

        info_card = QWidget(root)
        info_card.setObjectName("libraryInfoCard")
        info_layout = QHBoxLayout(info_card)
        info_layout.setContentsMargins(14, 8, 10, 8)
        info_layout.setSpacing(12)
        self.library_location_label = QLabel("", info_card)
        self.library_location_label.setObjectName("libraryLocation")
        self.library_location_label.setWordWrap(True)
        info_layout.addWidget(self.library_location_label, 1)
        self.open_library_button = QPushButton(tr("保存先を開く"), info_card)
        self.open_library_button.setObjectName("secondaryButton")
        self.open_library_button.clicked.connect(self.open_library_folder)
        info_layout.addWidget(self.open_library_button)
        layout.addWidget(info_card)

        discovery_bar = QWidget(root)
        discovery_bar.setObjectName("discoveryBar")
        discovery_layout = QHBoxLayout(discovery_bar)
        discovery_layout.setContentsMargins(10, 8, 10, 8)
        discovery_layout.setSpacing(8)
        search_label = QLabel(tr("検索"), discovery_bar)
        discovery_layout.addWidget(search_label)
        self.search_edit = QLineEdit(discovery_bar)
        self.search_edit.setObjectName("bookSearch")
        self.search_edit.setPlaceholderText(tr("タイトルを検索"))
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._on_search_text_changed)
        discovery_layout.addWidget(self.search_edit, 1)
        sort_label = QLabel(tr("並べ替え"), discovery_bar)
        discovery_layout.addWidget(sort_label)
        self.sort_combo = QComboBox(discovery_bar)
        self.sort_combo.setObjectName("bookSort")
        self.sort_combo.addItem(tr("タイトル順"), BOOK_SORT_TITLE)
        self.sort_combo.addItem(tr("最終閲覧"), BOOK_SORT_LAST_OPENED)
        self.sort_combo.addItem(tr("追加日"), BOOK_SORT_CREATED)
        self.sort_combo.currentIndexChanged.connect(self._on_sort_changed)
        discovery_layout.addWidget(self.sort_combo)
        status_label = QLabel(tr("進捗"), discovery_bar)
        discovery_layout.addWidget(status_label)
        self.reading_status_combo = QComboBox(discovery_bar)
        self.reading_status_combo.setObjectName("readingStatusFilter")
        self.reading_status_combo.setAccessibleName(tr("進捗で絞り込む"))
        self.reading_status_combo.addItem(tr("すべて"), READING_STATUS_FILTER_ALL)
        for status in READING_STATUS_FILTERS[1:]:
            self.reading_status_combo.addItem(tr(READING_STATUS_LABELS[status]), status)
        self.reading_status_combo.currentIndexChanged.connect(self._on_reading_status_changed)
        discovery_layout.addWidget(self.reading_status_combo)
        self.recent_button = QPushButton(tr("最近読んだ本"), discovery_bar)
        self.recent_button.setObjectName("recentButton")
        self.recent_button.setCheckable(True)
        self.recent_button.setToolTip(tr("最近読んだ本だけを最終閲覧順で表示"))
        self.recent_button.toggled.connect(self._on_recent_toggled)
        discovery_layout.addWidget(self.recent_button)
        layout.addWidget(discovery_bar)

        self._book_view_timer = QTimer(self)
        self._book_view_timer.setSingleShot(True)
        self._book_view_timer.setInterval(150)
        self._book_view_timer.timeout.connect(self._refresh_book_view)

        self.list_widget = QListWidget(root)
        self.list_widget.setObjectName("bookGrid")
        self.list_widget.setViewMode(QListWidget.IconMode)
        self.list_widget.setMovement(QListWidget.Static)
        self.list_widget.setResizeMode(QListWidget.Adjust)
        self.list_widget.setUniformItemSizes(True)
        self.list_widget.setWordWrap(True)
        self._apply_shelf_columns()
        self.list_widget.setSpacing(16)
        self.list_widget.setSelectionMode(QListWidget.ExtendedSelection)
        self.list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self.show_book_context_menu)
        self.list_widget.itemSelectionChanged.connect(self.update_action_states)
        self.list_widget.setAcceptDrops(True)
        self.list_widget.viewport().setAcceptDrops(True)
        self.list_widget.installEventFilter(self)
        self.list_widget.viewport().installEventFilter(self)
        self.list_widget.itemDoubleClicked.connect(lambda _item: self.open_selected_book())
        layout.addWidget(self.list_widget, 1)

        action_bar = QWidget(root)
        action_bar.setObjectName("actionBar")
        buttons = QHBoxLayout(action_bar)
        buttons.setContentsMargins(10, 8, 10, 8)
        buttons.setSpacing(8)
        self.add_file_button = QPushButton(tr("ファイルを追加"), root)
        self.add_file_button.setObjectName("secondaryButton")
        self.add_file_button.clicked.connect(self.add_file)
        buttons.addWidget(self.add_file_button)

        self.add_folder_button = QPushButton(tr("フォルダを追加"), root)
        self.add_folder_button.setObjectName("secondaryButton")
        self.add_folder_button.clicked.connect(self.add_folder)
        buttons.addWidget(self.add_folder_button)

        self.capture_button = QPushButton(tr("画面を連番キャプチャ"), root)
        self.capture_button.setObjectName("secondaryButton")
        self.capture_button.setToolTip(tr("固定範囲をPNGで連番保存し、CBZまたはZIPにまとめます。"))
        self.capture_button.clicked.connect(self.open_capture_window)
        self.capture_button.setVisible(sys.platform in {"darwin", "win32"} or sys.platform.startswith("linux"))
        buttons.addWidget(self.capture_button)

        buttons.addStretch(1)

        self.reading_status_button = QToolButton(root)
        self.reading_status_button.setObjectName("readingStatusActions")
        self.reading_status_button.setText(tr("進捗を変更"))
        self.reading_status_button.setAccessibleName(tr("選択した本の進捗を変更"))
        self.reading_status_button.setPopupMode(QToolButton.InstantPopup)
        self.reading_status_menu = QMenu(self.reading_status_button)
        self.mark_completed_action = QAction(tr("読了にする"), self.reading_status_menu)
        self.mark_completed_action.triggered.connect(
            lambda: self.set_selected_reading_status("completed")
        )
        self.reading_status_menu.addAction(self.mark_completed_action)
        self.mark_unread_action = QAction(tr("未読に戻す"), self.reading_status_menu)
        self.mark_unread_action.triggered.connect(lambda: self.set_selected_reading_status("unread"))
        self.reading_status_menu.addAction(self.mark_unread_action)
        self.reading_status_button.setMenu(self.reading_status_menu)
        buttons.addWidget(self.reading_status_button)

        self.delete_button = QPushButton(tr("本棚から削除"), root)
        self.delete_button.setObjectName("dangerButton")
        self.delete_button.clicked.connect(self.delete_selected_book)
        buttons.addWidget(self.delete_button)

        self.open_button = QPushButton(tr("読む"), root)
        self.open_button.setObjectName("primaryButton")
        self.open_button.clicked.connect(self.open_selected_book)
        buttons.addWidget(self.open_button)
        layout.addWidget(action_bar)

        self.status_label = QLabel("", root)
        self.status_label.setObjectName("statusLabel")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.stack.addWidget(self.bookshelf_page)
        self.setCentralWidget(self.stack)
        self.reload_books()
        # Consume before probing the source. An unavailable or broken book
        # must not be retried every time the app starts.
        if resume_id and not self._save_startup(auto_resume):
            resume_id = None
        if resume_id and auto_resume and resume_on_startup and is_library_dir_confirmed(self.library.paths):
            self._resume_book(resume_id)
        else:
            QTimer.singleShot(0, self.confirm_library_location_if_needed)

    def _resume_book(self, book_id: str) -> None:
        self.open_book(book_id)
        if self._pending_open is None:
            return
        # Avoid flashing covers before the reader. A slow volume can be
        # skipped immediately without waiting for the file check timeout.
        page = self._resume_page = QWidget(self.stack)
        page.setObjectName("bookshelfRoot")
        page.setAttribute(Qt.WA_StyledBackground, True)
        page.setStyleSheet(bookshelf_style_sheet(self.shelf_metadata.preferences.theme))
        layout = QVBoxLayout(page)
        layout.addStretch()
        message = QLabel(tr("読書を再開しています…"), page)
        message.setObjectName("headerSubtitle")
        layout.addWidget(message, alignment=Qt.AlignCenter)
        cancel = QPushButton(tr("本棚へ戻る"), page)
        cancel.setShortcut(Qt.Key_Escape)
        cancel.clicked.connect(self._cancel_open)
        layout.addWidget(cancel, alignment=Qt.AlignCenter)
        layout.addStretch()
        self.stack.addWidget(page)
        self.stack.setCurrentWidget(page)

    def _save_startup(self, enabled: bool, book_id: str | None = None) -> bool:
        try:
            save_startup_preferences(self._settings_path, enabled, book_id)
        except (OSError, ValueError):
            self.status_label.setText(tr("自動再開の設定を保存できませんでした。"))
            return False
        return True

    def _toggle_auto_resume(self, enabled: bool) -> None:
        if not self._save_startup(enabled):
            self.auto_resume_action.setChecked(not enabled)
        elif not enabled and self._resume_page is not None:
            self._cancel_open()

    def _apply_shelf_columns(self) -> None:
        """Set a touch-friendly card density; IconMode wraps to the window width."""
        columns = self.shelf_metadata.preferences.columns
        # "自動" is intentionally a balanced desktop card rather than an
        # unreliable viewport measurement before the window is shown.
        dimensions = {
            0: (132, 192, 190, 292),
            2: (202, 292, 270, 398),
            3: (156, 228, 218, 334),
            4: (132, 192, 190, 292),
            5: (110, 160, 164, 252),
        }
        icon_width, icon_height, cell_width, cell_height = dimensions[columns]
        self._shelf_grid_size = QSize(cell_width, cell_height)
        self.list_widget.setIconSize(QSize(icon_width, icon_height))
        self.list_widget.setGridSize(self._shelf_grid_size)
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            if item is not None:
                item.setSizeHint(self._shelf_grid_size)

    def set_shelf_columns(self, columns: int) -> None:
        self.shelf_metadata.set_preferences(columns=columns)
        for value, action in self.shelf_columns_actions.items():
            action.setChecked(value == self.shelf_metadata.preferences.columns)
        self._apply_shelf_columns()
        self._refresh_book_view()

    def _apply_shelf_theme(self) -> None:
        self.bookshelf_page.setStyleSheet(
            bookshelf_style_sheet(self.shelf_metadata.preferences.theme)
        )
        if self._resume_page is not None:
            self._resume_page.setStyleSheet(
                bookshelf_style_sheet(self.shelf_metadata.preferences.theme)
            )

    def set_shelf_theme(self, theme: str) -> None:
        self.shelf_metadata.set_preferences(theme=theme)
        for value, action in self.shelf_theme_actions.items():
            action.setChecked(value == self.shelf_metadata.preferences.theme)
        self._apply_shelf_theme()

    def _continue_book(self) -> Book | None:
        candidates = [
            book
            for book, _state in self._book_snapshot
            if book.last_opened_at is not None
            and not self.shelf_metadata.entry(book.id).hide_from_continue
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda book: (book.last_opened_at or "", book.id))

    def _update_continue_button(self) -> None:
        book = self._continue_book()
        self.continue_button.setEnabled(book is not None)
        self.continue_button.setToolTip(
            tr("最後に読んだ、非表示にしていない本を開きます。")
            if book is None
            else tr("続きから: {title}", title=book.title)
        )

    def open_continue_book(self) -> None:
        book = self._continue_book()
        if book is None:
            self.status_label.setText(tr("続きから開ける本はありません。"))
            return
        self.open_book(book.id)

    def open_remote_sources(self) -> None:
        """Open optional Remote Sources without making it a startup dependency."""
        try:
            from mangacrisp_app.remote_sources import open_sources

            open_sources(self)
        except Exception as exc:  # optional provider UI must never break the shelf
            self.status_label.setText(tr("クラウド・NASを開けません: {error}", error=exc))

    def open_remote_book(
        self, local_path: Path | str, identity: str | None = None,
        revision: str | None = None, title: str | None = None,
        *, preview_position: tuple[int, int] | None = None,
    ) -> None:
        """Queue a remote import on the existing worker and open it once committed."""
        path = Path(local_path)
        if not path.exists():
            self.status_label.setText(tr("取得した本が見つかりません。"))
            return
        if not identity:
            self.enqueue_register_paths([path])
            return
        self.register_queue.append(RemoteRegistration(path, identity, revision, title or path.name, preview_position))
        self.register_total += 1
        self.start_next_register()

    def edit_selected_series(self) -> None:
        book = self.selected_book()
        if book is None:
            self.status_label.setText(tr("シリーズを整理する本を選んでください。"))
            return
        self.edit_book_series(book)

    def edit_book_series(self, book: Book) -> None:
        entry = self.shelf_metadata.entry(book.id)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("シリーズを整理"))
        layout = QVBoxLayout(dialog)
        hint = QLabel(
            tr("自動判定を上書きできます。順番が空欄なら巻番号から並べます。"), dialog
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        series_label = QLabel(tr("シリーズ名"), dialog)
        layout.addWidget(series_label)
        series_edit = QLineEdit(entry.series_name or self.shelf_metadata.series_name(book), dialog)
        series_edit.setAccessibleName(tr("シリーズ名"))
        layout.addWidget(series_edit)
        order_label = QLabel(tr("巻の順番"), dialog)
        layout.addWidget(order_label)
        order_edit = QLineEdit(
            "" if entry.volume_order is None else str(entry.volume_order), dialog
        )
        order_edit.setPlaceholderText(tr("自動"))
        order_edit.setAccessibleName(tr("巻の順番"))
        layout.addWidget(order_edit)
        hide_continue = QCheckBox(tr("「続きから」に表示しない"), dialog)
        hide_continue.setChecked(entry.hide_from_continue)
        layout.addWidget(hide_continue)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel | QDialogButtonBox.Save, dialog)
        buttons.rejected.connect(dialog.reject)
        buttons.accepted.connect(dialog.accept)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.Accepted:
            dialog.deleteLater()
            return
        raw_order = order_edit.text().strip()
        try:
            order = int(raw_order) if raw_order else None
        except ValueError:
            QMessageBox.warning(dialog, APP_NAME, tr("巻の順番は0以上の整数で入力してください。"))
            dialog.deleteLater()
            return
        if order is not None and order < 0:
            QMessageBox.warning(dialog, APP_NAME, tr("巻の順番は0以上の整数で入力してください。"))
            dialog.deleteLater()
            return
        self.shelf_metadata.set_entry(
            book.id,
            ShelfEntry(
                series_name=series_edit.text().strip() or None,
                volume_order=order,
                hide_from_continue=hide_continue.isChecked(),
            ),
        )
        dialog.deleteLater()
        self._refresh_book_view()

    def show_duplicate_candidates(self) -> None:
        groups = duplicate_candidates(book for book, _ in self._book_snapshot)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("重複候補"))
        layout = QVBoxLayout(dialog)
        hint = QLabel(tr("タイトルとページ数が一致する本です。内容の照合や削除は行いません。"))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        report = QPlainTextEdit()
        report.setReadOnly(True)
        report.setAccessibleName(dialog.windowTitle())
        report.setPlainText("\n\n".join(
            "\n".join(f"{book.title} ({book.page_count})\n    {book.local_path}" for book in group)
            for group in groups
        ) or tr("重複候補はありません。"))
        layout.addWidget(report)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        dialog.resize(640, 400)
        dialog.exec()
        dialog.deleteLater()

    def reload_books(self) -> None:
        self._cancel_open()
        self._remember_visible_selection()
        books = self.library.books.list_books()
        book_ids = {book.id for book in books}
        self._discovery_selected_ids.intersection_update(book_ids)
        if self._discovery_current_id not in book_ids:
            self._discovery_current_id = None
        self._book_snapshot = [(book, self.library.reading_states.get(book.id)) for book in books]
        self._availability = {book.id: Availability.CHECKING for book in books}
        self._scan_generation = self._scan.replace(books)
        self._unchecked = set(self._availability)
        if books:
            self._scan_timer.start()
        else:
            self._scan_timer.stop()
        self._refresh_book_icon_cache(books)
        self.library_location_label.setText(library_location_label(self.library.paths))
        self._refresh_book_view()
        self.status_label.clear()

    def _apply_availability(self) -> None:
        generation, results = self._scan.take()
        if generation != self._scan_generation:
            return
        for book_id, result in results.items():
            if book_id in self._unchecked:
                self._set_availability(book_id, result)

    def _set_availability(self, book_id: str, result: Availability) -> None:
        self._unchecked.discard(book_id)
        if not self._unchecked:
            self._scan_timer.stop()
        self._availability[book_id] = result
        item = self._visible_items.get(book_id)
        if item is not None:
            self._decorate_availability(item, result)

    @staticmethod
    def _decorate_availability(item: QListWidgetItem, result: Availability) -> None:
        label, tooltip = item.data(Qt.UserRole + 1)
        message = {
            Availability.CHECKING: tr("確認中"),
            Availability.MISSING: tr("保存先なし"),
            Availability.INACCESSIBLE: tr("アクセス不可"),
        }.get(result)
        if message:
            label = label.rsplit("\n", 1)[0] + "\n" + message
            tooltip = f"{tooltip}\n{message}"
        item.setText(label)
        item.setToolTip(tooltip)

    def _refresh_book_icon_cache(self, books: list[Book]) -> None:
        book_ids = {book.id for book in books}
        for book_id in set(self._book_icon_cache) - book_ids:
            self._book_icon_cache.pop(book_id, None)
            self._book_icon_signatures.pop(book_id, None)
        for book in books:
            signature: tuple[str, int, int] | None = None
            if book.cover_thumbnail_path:
                cover_path = Path(book.cover_thumbnail_path).expanduser()
                try:
                    stat = cover_path.stat()
                    if cover_path.is_file():
                        signature = (str(cover_path), stat.st_mtime_ns, stat.st_size)
                except OSError:
                    signature = None
            if self._book_icon_signatures.get(book.id) == signature and book.id in self._book_icon_cache:
                continue
            self._book_icon_signatures[book.id] = signature
            self._book_icon_cache[book.id] = QIcon(str(signature[0])) if signature else None

    def _on_search_text_changed(self, text: str) -> None:
        self._discovery_query = text
        self._book_view_timer.start()

    def _on_sort_changed(self, _index: int) -> None:
        if self._updating_book_view:
            return
        sort_key = self.sort_combo.currentData()
        if sort_key in {BOOK_SORT_TITLE, BOOK_SORT_LAST_OPENED, BOOK_SORT_CREATED}:
            self._discovery_sort = sort_key
        self._book_view_timer.stop()
        self._refresh_book_view()

    def _on_recent_toggled(self, checked: bool) -> None:
        if self._updating_book_view:
            return
        self._discovery_recent_only = checked
        if checked:
            self._set_sort_combo(BOOK_SORT_LAST_OPENED)
            self.sort_combo.setEnabled(False)
        else:
            self.sort_combo.setEnabled(True)
        self._book_view_timer.stop()
        self._refresh_book_view()

    def _on_reading_status_changed(self, _index: int) -> None:
        if self._updating_book_view:
            return
        status = self.reading_status_combo.currentData()
        self._discovery_reading_status = (
            status if status in READING_STATUS_FILTERS else READING_STATUS_FILTER_ALL
        )
        self._book_view_timer.stop()
        self._refresh_book_view()

    def _set_sort_combo(self, sort_key: str) -> None:
        index = self.sort_combo.findData(sort_key)
        if index < 0 or self.sort_combo.currentIndex() == index:
            self._discovery_sort = sort_key
            return
        self._updating_book_view = True
        try:
            self.sort_combo.setCurrentIndex(index)
        finally:
            self._updating_book_view = False
        self._discovery_sort = sort_key

    def _remember_visible_selection(self) -> None:
        if self._updating_book_view or not hasattr(self, "list_widget"):
            return
        visible_ids = {
            self.list_widget.item(row).data(Qt.UserRole)
            for row in range(self.list_widget.count())
            if self.list_widget.item(row) is not None
        }
        self._discovery_selected_ids.difference_update(visible_ids)
        self._discovery_selected_ids.update(self.selected_book_ids())
        current = self.list_widget.currentItem()
        if current is not None:
            self._discovery_current_id = current.data(Qt.UserRole)

    def _discovery_sort_label(self) -> str:
        return {
            BOOK_SORT_TITLE: tr("タイトル順"),
            BOOK_SORT_LAST_OPENED: tr("最終閲覧"),
            BOOK_SORT_CREATED: tr("追加日"),
        }.get(self._discovery_sort, tr("タイトル順"))

    def _refresh_book_view(self) -> None:
        if not hasattr(self, "list_widget"):
            return
        self._book_view_timer.stop()
        self._remember_visible_selection()
        entries = filter_books_for_discovery(
            self._book_snapshot,
            query=self._discovery_query,
            sort_key=self._discovery_sort,
            recent_only=self._discovery_recent_only,
            reading_status=self._discovery_reading_status,
        )
        if self._discovery_sort == BOOK_SORT_TITLE:
            entries = series_ordered_entries(entries, self.shelf_metadata)
        series_counts: dict[str, int] = {}
        for book, _state in entries:
            series = self.shelf_metadata.series_name(book)
            series_counts[series] = series_counts.get(series, 0) + 1
        visible_ids = {book.id for book, _state in entries}
        self._updating_book_view = True
        signals_were_blocked = self.list_widget.blockSignals(True)
        try:
            self._visible_items.clear()
            self.list_widget.clear()
            for book, state in entries:
                item = QListWidgetItem()
                series = self.shelf_metadata.series_name(book)
                label = bookshelf_grid_label(book, state)
                if series_counts[series] > 1 and series != book.title:
                    label = f"{series}\n{label}"
                item.setData(Qt.UserRole + 1, (label, bookshelf_label(book, state)))
                self._visible_items[book.id] = item
                self._decorate_availability(item, self._availability[book.id])
                item.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
                item.setSizeHint(self._shelf_grid_size)
                icon = self._book_icon_cache.get(book.id)
                if icon is not None:
                    item.setIcon(icon)
                item.setData(Qt.UserRole, book.id)
                self.list_widget.addItem(item)
                item.setSelected(book.id in self._discovery_selected_ids)
            current_item = None
            if self._discovery_current_id in visible_ids:
                for row in range(self.list_widget.count()):
                    item = self.list_widget.item(row)
                    if item is not None and item.data(Qt.UserRole) == self._discovery_current_id:
                        current_item = item
                        break
            if current_item is not None:
                self.list_widget.setCurrentItem(current_item, QItemSelectionModel.NoUpdate)
        finally:
            self.list_widget.blockSignals(signals_were_blocked)
            self._updating_book_view = False
        if (
            not self._discovery_query.strip()
            and not self._discovery_recent_only
            and self._discovery_sort == BOOK_SORT_TITLE
            and len(entries) == len(self._book_snapshot)
        ):
            self.library_count_label.setText(tr("{count}冊 / タイトル昇順", count=len(self._book_snapshot)))
        else:
            self.library_count_label.setText(
                tr(
                    "{visible}/{total}冊 / {sort}",
                    visible=len(entries),
                    total=len(self._book_snapshot),
                    sort=self._discovery_sort_label(),
                )
            )
        self._update_continue_button()
        self.update_action_states()

    def update_action_states(self) -> None:
        """Keep the primary and destructive actions clear when nothing is selected."""
        self._remember_visible_selection()
        has_selection = bool(self.selected_book_ids())
        actions_allowed = has_selection and self.active_reader is None and not self.register_running
        self.open_button.setEnabled(actions_allowed)
        self.delete_button.setEnabled(actions_allowed)
        self.reading_status_button.setEnabled(actions_allowed)
        records_allowed = self.active_reader is None and not self.register_running
        self.export_records_action.setEnabled(records_allowed)
        self.restore_records_action.setEnabled(records_allowed)

    def confirm_library_location_if_needed(self) -> None:
        if self._closing or is_library_dir_confirmed(self.library.paths):
            return
        message = QMessageBox(self)
        message.setWindowTitle(tr("本棚保存先"))
        message.setIcon(QMessageBox.Information)
        message.setText(tr("MangaCrispの本棚保存先を確認してください。"))
        message.setInformativeText(
            tr(
                "展開済み漫画は容量が大きくなるため、ファイル管理画面で見つけやすい場所に保存します。\n\n現在の保存先:\n{path}",
                path=self.library.paths.library_dir,
            )
        )
        use_button = message.addButton(tr("この場所を使う"), QMessageBox.AcceptRole)
        change_button = message.addButton(tr("変更..."), QMessageBox.ActionRole)
        message.addButton(tr("後で"), QMessageBox.RejectRole)
        message.exec()
        clicked = message.clickedButton()
        if clicked == use_button:
            save_library_settings(self.library.paths, library_dir_confirmed=True)
            self.reload_books()
        elif clicked == change_button:
            self.choose_library_location()

    def on_language_preference_changed(self, _index: int) -> None:
        preference = self.language_combo.currentData()
        save_language_preference(preference, self.library.paths.settings_path)
        QMessageBox.information(
            self,
            tr("言語設定"),
            tr("言語設定を保存しました。MangaCrispを再起動すると反映されます。"),
        )

    def eventFilter(self, watched, event) -> bool:
        if (
            watched in {self.list_widget, self.list_widget.viewport()}
            and event.type() == QEvent.KeyPress
            and event.key() in {Qt.Key_H, Qt.Key_Question}
            and not (event.modifiers() & (Qt.ControlModifier | Qt.MetaModifier | Qt.AltModifier))
            and self.stack.currentWidget() is self.bookshelf_page
            and QApplication.activeModalWidget() is None
        ):
            self.show_shortcuts_help()
            return True
        if watched in {self.list_widget, self.list_widget.viewport()} and self.handle_drop_event(event):
            return True
        return super().eventFilter(watched, event)

    def dragEnterEvent(self, event) -> None:
        self.accept_drag_event_if_supported(event)

    def dragMoveEvent(self, event) -> None:
        self.accept_drag_event_if_supported(event)

    def dropEvent(self, event) -> None:
        self.accept_drop_event(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in {Qt.Key_H, Qt.Key_Question}:
            self.show_shortcuts_help()
            return
        if event.key() in {Qt.Key_Delete, Qt.Key_Backspace} and self.stack.currentWidget() is self.bookshelf_page:
            self.delete_selected_book()
            return
        super().keyPressEvent(event)

    def export_reading_records(self) -> None:
        if self.active_reader is not None or self.register_running:
            return
        from mangacrisp_app.reading_backup_dialogs import export_records

        export_records(self, self.library)

    def restore_reading_records(self) -> None:
        if self.active_reader is not None or self.register_running:
            return
        from mangacrisp_app.reading_backup_dialogs import restore_records

        if restore_records(self, self.library):
            self.reload_books()

    def show_shortcuts_help(self) -> None:
        show_help_dialog(self, bookshelf_shortcuts_text())

    def open_capture_window(self) -> None:
        if self.active_capture is not None:
            self.active_capture.showNormal()
            self.active_capture.raise_()
            self.active_capture.activateWindow()
            return
        try:
            window = CaptureWindow(
                on_import=lambda path: self.enqueue_register_paths([path]),
                on_capture_mode_changed=self.on_capture_mode_changed,
                on_return_to_bookshelf=self.return_from_capture,
            )
        except (OSError, RuntimeError) as exc:
            QMessageBox.warning(
                self,
                tr("連番キャプチャ"),
                tr("この環境では連番キャプチャを開始できません: {error}", error=exc),
            )
            return
        window.setAttribute(Qt.WA_DeleteOnClose)
        window.destroyed.connect(self._capture_window_closed)
        self.active_capture = window
        window.show()

    def _capture_window_closed(self) -> None:
        self.active_capture = None
        self.capture_windows_hidden = False
        if not self.isVisible():
            self.showNormal()

    def on_capture_mode_changed(self, running: bool) -> None:
        self.capture_windows_hidden = running
        if running:
            self.hide()
            if self.active_capture is not None:
                if sys.platform == "win32" or sys.platform.startswith("linux"):
                    # Keep a taskbar entry so the controller can be restored
                    # while global capture remains active. Only macOS can
                    # reopen a hidden window from the Dock.
                    self.active_capture.showMinimized()
                else:
                    self.active_capture.hide()
            return
        self.showNormal()
        if self.active_capture is not None:
            self.active_capture.showNormal()
            self.active_capture.raise_()
            self.active_capture.activateWindow()

    def restore_capture_controller(self) -> None:
        if not self.capture_windows_hidden or self.active_capture is None:
            return
        self.capture_windows_hidden = False
        self.active_capture.showNormal()
        self.active_capture.raise_()
        self.active_capture.activateWindow()

    def _on_application_state_changed(self, state) -> None:
        if state == Qt.ApplicationActive and self.capture_windows_hidden:
            QTimer.singleShot(0, self.restore_capture_controller)

    def return_from_capture(self) -> None:
        self.capture_windows_hidden = False
        if self.active_capture is not None:
            self.active_capture.hide()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def copy_diagnostics(self) -> None:
        text = diagnostics_text(
            book_count=len(self.library.books.list_books()),
            cache_dir=self.library.paths.cache_dir,
        )
        QApplication.clipboard().setText(text)
        self.status_label.setText(tr("診断情報をクリップボードへコピーしました。"))

    def clear_cache(self) -> None:
        message = QMessageBox(self)
        message.setWindowTitle(tr("キャッシュを削除"))
        message.setIcon(QMessageBox.Question)
        message.setText(tr("PDF描画、画像補正、クラウド・NASの一時キャッシュを削除しますか？"))
        message.setInformativeText(tr("本棚、元ファイル、読書位置、しおりは削除しません。"))
        message.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        message.setDefaultButton(QMessageBox.No)
        if message.exec() != QMessageBox.Yes:
            return
        shutil.rmtree(self.library.paths.cache_dir, ignore_errors=True)
        self.library.paths.cache_dir.mkdir(parents=True, exist_ok=True)
        self.status_label.setText(tr("キャッシュを削除しました。"))

    def handle_drop_event(self, event) -> bool:
        if event.type() in {QEvent.DragEnter, QEvent.DragMove}:
            self.accept_drag_event_if_supported(event)
            return event.isAccepted()
        if event.type() == QEvent.Drop:
            self.accept_drop_event(event)
            return event.isAccepted()
        return False

    def accept_drag_event_if_supported(self, event) -> None:
        if dropped_local_paths(event.mimeData()):
            event.acceptProposedAction()

    def accept_drop_event(self, event) -> None:
        paths = dropped_local_paths(event.mimeData())
        if not paths:
            return
        event.acceptProposedAction()
        if self.confirm_register_paths(paths, tr("ドロップしたファイル/フォルダ")):
            self.enqueue_register_paths(paths)

    def confirm_register_paths(self, paths: list[Path], source_label: str) -> bool:
        if not paths:
            return False
        archive_suffixes = {".zip", ".cbz", ".rar", ".cbr", ".7z", ".cb7"}
        archive_count = sum(1 for path in paths if path.suffix.lower() in archive_suffixes)
        pdf_count = sum(1 for path in paths if path.suffix.lower() == ".pdf")
        folder_count = sum(1 for path in paths if path.is_dir())
        file_count = len(paths) - folder_count - archive_count - pdf_count
        examples = "\n".join(f"- {path.name}" for path in paths[:5])
        if len(paths) > 5:
            examples += tr("\n- ほか {count} 件", count=len(paths) - 5)
        detail = tr(
            "{source}を本棚へ登録します。\n\n対象: {total}件（圧縮ファイル {archives}件 / PDF {pdfs}件 / フォルダ {folders}件 / ファイル {files}件）\n\n{examples}\n\n圧縮ファイルは展開し、PDFは原本をコピーして表紙だけを生成します。\n元のファイルは削除しません。",
            source=source_label,
            total=len(paths),
            archives=archive_count,
            pdfs=pdf_count,
            folders=folder_count,
            files=file_count,
            examples=examples,
        )
        message = QMessageBox(self)
        message.setWindowTitle(tr("本棚へ登録"))
        message.setIcon(QMessageBox.Question)
        message.setText(tr("展開して本棚へ登録しますか？"))
        message.setInformativeText(detail)
        message.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        message.setDefaultButton(QMessageBox.Yes)
        if message.exec() != QMessageBox.Yes:
            self.status_label.setText(tr("登録をキャンセルしました。"))
            return False
        self.status_label.setText(detail.splitlines()[0])
        return True

    def choose_library_location(self) -> None:
        path = QFileDialog.getExistingDirectory(self, tr("本棚保存先を選択"), str(self.library.paths.library_dir))
        if not path:
            return
        new_library_dir = Path(path).expanduser()
        try:
            self.move_library_storage(new_library_dir)
        except Exception as exc:
            self.status_label.setText(tr("保存先を変更できません: {error}", error=exc))
            return
        save_library_settings(self.library.paths, library_dir_confirmed=True)
        self.reload_books()
        self.status_label.setText(tr("保存先を変更しました: {path}", path=self.library.paths.library_dir))

    def move_library_storage(self, new_library_dir: Path) -> None:
        old_paths = self.library.paths
        old_library_dir = old_paths.library_dir.expanduser()
        new_paths = old_paths.with_library_dir(new_library_dir)
        if old_library_dir == new_paths.library_dir:
            self.library.paths.ensure()
            return
        new_paths.library_dir.mkdir(parents=True, exist_ok=True)
        for source in sorted(old_library_dir.iterdir(), key=lambda item: item.name) if old_library_dir.exists() else []:
            destination = new_paths.library_dir / source.name
            if destination.exists():
                continue
            source.replace(destination)
        for book in self.library.books.list_books():
            local_path = rewrite_visible_library_path(book.local_path, old_library_dir, new_paths.library_dir)
            cover_path = (
                rewrite_visible_library_path(book.cover_thumbnail_path, old_library_dir, new_paths.library_dir)
                if book.cover_thumbnail_path
                else book.cover_thumbnail_path
            )
            if local_path != book.local_path or cover_path != book.cover_thumbnail_path:
                self.library.books.upsert(book.with_updates(local_path=local_path, cover_thumbnail_path=cover_path))
        try:
            old_library_dir.rmdir()
        except OSError:
            pass
        self.library.paths = new_paths
        self.library.importer.paths = new_paths

    def add_file(self) -> None:
        paths, _selected_filter = QFileDialog.getOpenFileNames(
            self,
            tr("本棚に追加"),
            str(Path.home()),
            "PDF, images and archives (*.pdf *.zip *.cbz *.rar *.cbr *.7z *.cb7 *.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff *.avif);;All files (*)",
        )
        self.enqueue_register_paths([Path(path) for path in paths])

    def add_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, tr("画像フォルダを本棚に追加"), str(Path.home()))
        if path:
            self.enqueue_register_paths([Path(path)])

    def enqueue_register_paths(self, paths: list[Path]) -> None:
        if not paths:
            return
        self.register_queue.extend(paths)
        self.register_total += len(paths)
        self.status_label.setText(tr("取り込み待ち {count}件", count=len(self.register_queue)))
        self.start_next_register()

    def register_path(self, path: Path) -> None:
        self.enqueue_register_paths([path])

    def start_next_register(self) -> None:
        if self.register_running:
            return
        if not self.register_queue:
            self.register_total = 0
            self.register_done_count = 0
            return
        job = self.register_queue.pop(0)
        self._opening_remote = job if isinstance(job, RemoteRegistration) else None
        path = job.path if isinstance(job, RemoteRegistration) else job
        self.register_running = True
        self.update_action_states()
        position = self.register_done_count + 1
        total = self.register_done_count + 1 + len(self.register_queue)
        self.status_label.setText(
            tr("取り込み中 {position}/{total}: {name}", position=position, total=total, name=path.name)
        )
        threading.Thread(target=self._register_worker, args=(job,), daemon=True).start()

    def _register_worker(self, path: Path | RemoteRegistration) -> None:
        worker_library = LibraryService.open(self.library.paths)
        try:
            if isinstance(path, RemoteRegistration):
                remote = worker_library.import_remote_books(path.path, path.identity, path.revision, path.title)
                path.discard_staged_zip(worker_library, remote)
                self.signals.register_done.emit(remote, None)
                return
            books = worker_library.scanner.scan_many(path)
            self.signals.register_progress.emit(
                books,
                tr("内容を確認しました。取り込み中: {name}", name=path.name),
            )
            imported_books = worker_library.import_local_books(path)
            self.signals.register_done.emit(imported_books, None)
        except Exception as exc:
            self.signals.register_done.emit(None, exc)
        finally:
            worker_library.close()

    def on_register_progress(self, books: list[Book] | None, message: str | None) -> None:
        self.reload_books()
        if message:
            self.status_label.setText(message)

    def on_register_done(self, books: list[Book] | None, error: Exception | None) -> None:
        self.register_running = False
        self.update_action_states()
        self.register_done_count += 1
        remote, self._opening_remote = self._opening_remote, None
        if error is not None:
            self.status_label.setText(tr("登録失敗: {error}", error=error))
            self.start_next_register()
            return
        self.reload_books()
        label = ("、" if current_language() == "ja" else ", ").join(
            book.title for book in (books or [])[:2]
        )
        if books and len(books) > 2:
            label += tr(" ほか{count}冊", count=len(books) - 2)
        if self.register_queue:
            self.status_label.setText(tr("登録しました: {label}", label=label))
            self.start_next_register()
        else:
            self.status_label.setText(tr("登録しました: {label}", label=label))
            self.register_total = 0
            self.register_done_count = 0
        if remote and books and self.active_reader is None and not self._closing:
            self.open_book(books[0].id, preview_page=remote.reading_page(books))

    def set_register_buttons_enabled(self, enabled: bool) -> None:
        self.add_file_button.setEnabled(enabled)
        self.add_folder_button.setEnabled(enabled)

    def open_library_folder(self) -> None:
        self.library.paths.library_dir.mkdir(parents=True, exist_ok=True)
        try:
            open_directory(self.library.paths.library_dir)
        except Exception as exc:
            self.status_label.setText(tr("保存先を開けません: {error}", error=exc))

    def selected_book(self) -> Book | None:
        item = self.list_widget.currentItem()
        if item is None:
            return None
        book_id = item.data(Qt.UserRole)
        return self.library.books.get(book_id)

    def selected_book_ids(self) -> list[str]:
        ids: list[str] = []
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            if item is not None and item.isSelected():
                ids.append(item.data(Qt.UserRole))
        return ids

    def show_book_context_menu(self, position) -> None:
        menu = self.build_book_context_menu(self.list_widget.itemAt(position))
        if menu is not None:
            menu.exec(self.list_widget.viewport().mapToGlobal(position))

    def build_book_context_menu(self, item) -> QMenu | None:
        """Select the clicked book unless it is already part of the selection, then build its menu."""
        if item is None:
            return None
        clicked_id = item.data(Qt.UserRole)
        target_ids = context_menu_target_ids(clicked_id, self.selected_book_ids())
        if clicked_id not in self.selected_book_ids():
            self.list_widget.clearSelection()
            item.setSelected(True)
        self.list_widget.setCurrentItem(item, QItemSelectionModel.NoUpdate)
        menu = QMenu(self.list_widget)
        read_action = QAction(tr("読む"), menu)
        read_action.triggered.connect(lambda: self.open_book(clicked_id))
        menu.addAction(read_action)
        if len(target_ids) == 1:
            book = self.library.books.get(clicked_id)
            if book is not None:
                series_action = QAction(tr("シリーズと順番を編集…"), menu)
                series_action.triggered.connect(lambda: self.edit_book_series(book))
                menu.addAction(series_action)
                hidden = self.shelf_metadata.entry(clicked_id).hide_from_continue
                continue_action = QAction(
                    tr("「続きから」に表示する") if hidden else tr("「続きから」に表示しない"),
                    menu,
                )
                continue_action.triggered.connect(
                    lambda: self.set_hide_from_continue(book, not hidden)
                )
                menu.addAction(continue_action)
        if len(target_ids) == 1 and self._availability.get(clicked_id) == Availability.MISSING:
            book = self.library.books.get(clicked_id)
            if book is not None and external_image(book, self.library.paths.library_dir):
                relink = menu.addAction(tr("保存先を選び直す…"))
                relink.setEnabled(not self.register_running and self.active_reader is None)
                relink.triggered.connect(lambda: self.relink_book(book))
        status_menu = menu.addMenu(tr("進捗を変更"))
        status_menu.setEnabled(not self.register_running and self.active_reader is None)
        completed_action = QAction(tr("読了にする"), status_menu)
        completed_action.triggered.connect(
            lambda: self.set_books_reading_status(target_ids, "completed")
        )
        status_menu.addAction(completed_action)
        unread_action = QAction(tr("未読に戻す"), status_menu)
        unread_action.triggered.connect(lambda: self.set_books_reading_status(target_ids, "unread"))
        status_menu.addAction(unread_action)
        delete_label = tr("本棚から削除") if len(target_ids) == 1 else tr("{count}冊を本棚から削除", count=len(target_ids))
        delete_action = QAction(delete_label, menu)
        delete_action.triggered.connect(lambda: self.delete_books(target_ids))
        menu.addAction(delete_action)
        return menu

    def set_hide_from_continue(self, book: Book, hidden: bool) -> None:
        entry = self.shelf_metadata.entry(book.id)
        self.shelf_metadata.set_entry(
            book.id,
            ShelfEntry(
                series_name=entry.series_name,
                volume_order=entry.volume_order,
                hide_from_continue=hidden,
            ),
        )
        self._update_continue_button()

    def relink_book(self, book: Book) -> None:
        if self.register_running or self.active_reader is not None:
            return
        self._cancel_open()
        title = tr("保存先を選び直す…")
        if book.file_kind == "folder":
            selected = QFileDialog.getExistingDirectory(self, title)
        else:
            selected, _ = QFileDialog.getOpenFileName(self, title)
        if not selected:
            return
        try:
            preview = preview_relink(self.library, book, Path(selected))
            message = QMessageBox(self)
            message.setWindowTitle(title)
            message.setTextFormat(Qt.PlainText)
            message.setIcon(QMessageBox.Warning)
            message.setText(tr("「{title}」の保存先を変更しますか？", title=book.title))
            message.setInformativeText("\n".join((
                tr("変更前: {path}", path=book.local_path),
                tr("変更後: {path}", path=preview.candidate.local_path),
                tr("{pages}ページ・しおり{marks}件", pages=book.page_count, marks=len(preview.bookmarks)),
                tr("読書位置としおりはページ番号で維持します。内容や順序の一致は確認できません。"),
            )))
            message.setStandardButtons(QMessageBox.Yes | QMessageBox.Cancel)
            message.setDefaultButton(QMessageBox.Cancel)
            if message.exec() != QMessageBox.Yes:
                return
            apply_relink(self.library, preview)
        except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
            self.status_label.setText(tr("保存先の変更に失敗しました: {error}", error=exc))
            return
        self.reload_books()
        self.status_label.setText(tr("保存先を変更しました。"))

    def delete_selected_book(self) -> None:
        self.delete_books(self.selected_book_ids())

    def set_selected_reading_status(self, status: str) -> None:
        self.set_books_reading_status(self.selected_book_ids(), status)

    def set_books_reading_status(self, book_ids: list[str], status: str) -> None:
        if self.active_reader is not None or self.register_running:
            return
        if not book_ids:
            self.status_label.setText(tr("進捗を変更する本を選んでください。"))
            return
        try:
            changed = self.library.books.set_reading_status(book_ids, status)
        except (ValueError, sqlite3.Error) as exc:
            self.status_label.setText(tr("進捗を変更できませんでした: {error}", error=exc))
            return
        self.reload_books()
        status_key = READING_STATUS_LABELS.get(status, status)
        self.status_label.setText(
            tr("{count}冊を{status}にしました。", count=changed, status=tr(status_key))
        )

    def delete_books(self, book_ids: list[str]) -> None:
        books = [book for book in (self.library.books.get(book_id) for book_id in book_ids) if book is not None]
        if not books:
            self.status_label.setText(tr("削除する本を選んでください。"))
            return
        question, detail = delete_confirmation_text([book.title for book in books])
        message = QMessageBox(self)
        message.setWindowTitle(tr("本棚から削除"))
        message.setIcon(QMessageBox.Warning)
        message.setText(question)
        message.setInformativeText(detail)
        message.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        message.setDefaultButton(QMessageBox.No)
        if message.exec() != QMessageBox.Yes:
            self.status_label.setText(tr("削除をキャンセルしました。"))
            return
        deleted: list[str] = []
        failed: list[str] = []
        for book in books:
            try:
                self.remove_enhancement_cache(book)
                removed = self.library.delete_book(book.id)
            except OSError:
                removed = False
            (deleted if removed else failed).append(book.title)
            if removed:
                self.shelf_metadata.remove(book.id)
                self._discovery_selected_ids.discard(book.id)
                if self._discovery_current_id == book.id:
                    self._discovery_current_id = None
        self.reload_books()
        self.status_label.setText(delete_outcome_message(deleted, failed))

    def remove_enhancement_cache(self, book: Book) -> None:
        book_dir = managed_book_dir_from_book(book, self.library.paths.library_dir)
        if book_dir is None or not book_dir.is_dir():
            return

        if book.file_kind == "pdf":
            pdf_path = Path(book.local_path).expanduser()
            if not pdf_path.is_file():
                return
            if book.page_count is not None:
                try:
                    # A recorded page count is enough to enumerate keys.  Do
                    # not open or render a PDF during cache cleanup.
                    pages = PdfPageIdentityProvider(pdf_path, book.page_count)
                except OSError:
                    return
            else:
                try:
                    # Legacy records without a count still use the lazy PDF
                    # provider; construction counts pages but materializes none.
                    pages = PdfPageList(pdf_path, self.library.paths.cache_dir / "pdf-render")
                except (OSError, RuntimeError):
                    return
            remove_enhancement_cache_for_sources(pages)
            return

        sources = [path for path in book_dir.rglob("*") if path.is_file() and is_image(path)]
        remove_enhancement_cache_for_sources(sources)

    def open_selected_book(self) -> None:
        book = self.selected_book()
        if book is None:
            self.status_label.setText(tr("読む本を選んでください。"))
            return
        self.open_book(book.id)

    def _show_reader(
        self, window: SpreadWindow, title: str, *, book_id: str | None = None, fullscreen: bool = False
    ) -> None:
        """Attach a reader to the stack and apply the common bookshelf sizing."""
        self.active_reader = window
        self._active_book_id = book_id
        self.stack.addWidget(window)
        self.stack.setCurrentWidget(window)
        self.setWindowTitle(f"{APP_NAME} - {title}")
        if fullscreen:
            window.toggle_fullscreen()
        elif not self.isMaximized():
            screen = self.screen()
            geometry = screen.availableGeometry() if screen is not None else None
            self.resize(preferred_reader_size(geometry))
        window.setFocus(Qt.ActiveWindowFocusReason)

    def open_quality_demo(self) -> None:
        """Open the bundled quality gallery without creating a library book."""
        self._cancel_open()
        try:
            pages = quality_demo_pages()
        except OSError as exc:
            self.status_label.setText(tr("画質比較デモを開けません: {error}", error=exc))
            return

        self.close_active_reader(return_to_bookshelf=False)
        try:
            window = SpreadWindow(
                pages,
                tr("画質比較デモ"),
                close_callback=self.on_reader_closed,
                settings_path=self.library.paths.settings_path,
                embedded=True,
                parent=self.stack,
                initial_page_layout="single",
                initial_quality_preset="自然",
            )
        except Exception as exc:  # noqa: BLE001 - reader startup must fail recoverably.
            self.status_label.setText(tr("画質比較デモを開けません: {error}", error=exc))
            return

        hint = QLabel(window.statusBar())
        hint.setObjectName("qualityDemoHint")
        window.refresh_shortcut_hints()
        hint.setStyleSheet("color: #aaaaaa; padding: 0 6px;")
        hint.setToolTip(tr("3枚の画像でページ送りと原画比較を試せます。"))
        window.statusBar().addPermanentWidget(hint)
        # Keep the status bar quiet after the first-use cue; the bookshelf
        # button tooltip and the reader's center controls remain discoverable.
        hint_timer = QTimer(hint)
        hint_timer.setSingleShot(True)
        hint_timer.timeout.connect(hint.hide)
        hint_timer.start(10000)
        self._show_reader(window, tr("画質比較デモ"))

    def open_book(self, book_id: str, fullscreen: bool = False, *, preview_page: int | None = None) -> None:
        self._cancel_open()
        book = self.library.books.get(book_id)
        if book is None:
            self.status_label.setText(tr("本が見つかりません。"))
            return
        self._preview_page = preview_page
        self._pending_open = (book, fullscreen, time.monotonic() + 10)
        self._open_scan.replace([book])
        self.status_label.setText(tr("確認中"))
        self._open_timer.start()

    def _cancel_open(self) -> None:
        self._open_timer.stop()
        if self._resume_page is not None:
            self.stack.removeWidget(self._resume_page)
            self._resume_page.deleteLater()
            self._resume_page = None
            self.status_label.clear()
        self._pending_open = None
        self._preview_page = None
        self._open_scan.replace([])

    def _finish_open_check(self) -> None:
        if self._pending_open is None:
            return
        book, fullscreen, deadline = self._pending_open
        _, results = self._open_scan.take()
        result = results.get(book.id)
        if result is None and time.monotonic() < deadline:
            return
        preview_page = self._preview_page
        self._cancel_open()
        self.status_label.clear()
        if self.library.books.get(book.id) != book:
            self.reload_books()
            return
        source = Path(book.local_path)
        if result is None:
            result = Availability.INACCESSIBLE
        self._set_availability(book.id, result)
        if result != Availability.AVAILABLE:
            self.status_label.setText(
                tr("保存先が見つかりません: {source}", source=source)
                if result == Availability.MISSING else tr("保存先にアクセスできません: {source}", source=source)
            )
            return
        try:
            pages, cleanup_dir = open_pages_for_viewer(source)
        except Exception as exc:
            self.status_label.setText(tr("読み込み失敗: {error}", error=exc))
            return
        if not pages:
            self.status_label.setText(tr("画像が見つかりません: {source}", source=source))
            return
        state = self.library.reading_states.get(book.id)
        next_book = next_book_after_reading(
            book.id, self.library.books.list_books(), self.shelf_metadata
        )
        reading_direction = state.reading_direction if state and state.reading_direction in {"rtl", "ltr"} else "rtl"
        cover_single = state.cover_single if state else True
        initial_page_layout = state.spread_mode if state and state.spread_mode in {"spread", "single"} else "spread"
        initial_page_index = state.page_index if state else 0
        if preview_page is not None and 0 <= preview_page < len(pages):
            initial_page_index = preview_page
        initial_quality_preset = state.correction_preset if state else None
        self.close_active_reader(return_to_bookshelf=False)
        window = SpreadWindow(
            pages,
            book.title,
            cleanup_dir,
            processed_pages=collect_processed_pages(pages, None),
            reading_direction=reading_direction,
            spread_order=default_spread_order(reading_direction),
            cover_single=cover_single,
            auto_prefetch=True,
            prefetch_count=DEFAULT_FORWARD_PREFETCH_COUNT,
            previous_prefetch_count=DEFAULT_PREVIOUS_PREFETCH_COUNT,
            page_changed_callback=lambda _index: self.save_reading_state(book.id, window),
            bookmark_callback=lambda page_index: self.add_bookmark(book.id, page_index),
            bookmarks_provider=lambda: self.library.bookmarks.list_for_book(book.id),
            bookmark_delete_callback=lambda bookmark_id: self.delete_bookmark(book.id, bookmark_id),
            bookmark_edit_callback=lambda bookmark_id, label, note: self.update_bookmark(
                book.id, bookmark_id, label, note
            ),
            next_book_callback=(lambda: self.open_next_book_from_window(book.id, window)) if next_book else None,
            next_book_label=next_book.title if next_book else None,
            close_callback=self.on_reader_closed,
            settings_path=self.library.paths.settings_path,
            embedded=True,
            parent=self.stack,
            initial_page_index=initial_page_index,
            initial_page_layout=initial_page_layout,
            initial_quality_preset=initial_quality_preset,
        )
        self._show_reader(window, book.title, book_id=book.id, fullscreen=fullscreen)
        if state and state.spread_mode == "single" and window.vertical_reader is not None:
            fraction = self.library.reading_states.vertical_fraction(book.id)
            if fraction is not None and 0 <= state.page_index < len(pages):
                window.select_page_layout("vertical")
                window.vertical_reader.jump(initial_page_index, fraction if initial_page_index == state.page_index else 0.0)

    def open_next_book_from_window(self, current_book_id: str, window: SpreadWindow) -> None:
        next_book = next_book_after_reading(
            current_book_id, self.library.books.list_books(), self.shelf_metadata
        )
        if next_book is None:
            window.statusBar().showMessage(tr("次の巻はありません。"))
            return
        self.save_reading_state(current_book_id, window)
        was_fullscreen = window.is_fullscreen
        self.suppress_reader_return = True
        window.close()
        self.suppress_reader_return = False
        self.open_book(next_book.id, fullscreen=was_fullscreen)

    def close_active_reader(self, return_to_bookshelf: bool = True) -> None:
        if self.active_reader is None:
            return
        self.suppress_reader_return = not return_to_bookshelf
        self.active_reader.close()
        self.suppress_reader_return = False

    def on_reader_closed(self, window: SpreadWindow) -> None:
        if self.active_reader is window:
            self.active_reader = None
            self._active_book_id = None
        if self.stack.indexOf(window) >= 0:
            self.stack.removeWidget(window)
        window.deleteLater()
        if self._closing:
            return
        self.reload_books()
        if not self.suppress_reader_return:
            self.stack.setCurrentWidget(self.bookshelf_page)
            self.setWindowTitle(f"{APP_NAME} Bookshelf")
            self.raise_()
            self.activateWindow()

    def save_reading_state(self, book_id: str, window: SpreadWindow) -> None:
        fraction = window.vertical_reader.reading_fraction() if window.page_layout_mode == "vertical" else None
        self.library.reading_states.save(reading_state_from_window(book_id, window), vertical_fraction=fraction)
        self.library.books.record_reading_progress(book_id)

    def add_bookmark(self, book_id: str, page_index: int) -> bool:
        if self.library.books.get(book_id) is None:
            return False
        if any(bookmark.page_index == page_index for bookmark in self.library.bookmarks.list_for_book(book_id)):
            return False
        self.library.bookmarks.add(book_id, page_index, label=f"p.{page_index + 1}")
        return True

    def delete_bookmark(self, book_id: str, bookmark_id: str) -> bool:
        if not any(bookmark.id == bookmark_id for bookmark in self.library.bookmarks.list_for_book(book_id)):
            return False
        return self.library.bookmarks.delete(bookmark_id)

    def update_bookmark(
        self, book_id: str, bookmark_id: str, label: str, note: str | None
    ) -> Bookmark | None:
        if self.library.books.get(book_id) is None:
            return None
        return self.library.bookmarks.update(book_id, bookmark_id, label, note)

    def closeEvent(self, event) -> None:
        if self._closing:
            super().closeEvent(event)
            return
        self._closing = True
        # Closing the reader flushes its debounced position and clears its ID.
        # Only a library book still open at app exit should launch next time.
        book_id = self._active_book_id
        if self.active_reader is not None:
            self.close_active_reader(return_to_bookshelf=False)
        if book_id and self.auto_resume_action.isChecked():
            self._save_startup(True, book_id)
        self._cancel_open()
        self._scan_timer.stop()
        self._scan_generation = self._scan.replace([])
        self.library.close()
        super().closeEvent(event)


def rewrite_visible_library_path(path_text: str, old_root: Path, new_root: Path) -> str:
    old = str(old_root.expanduser())
    new = str(new_root.expanduser())
    if path_text == old:
        return new
    prefix = old + "/"
    if path_text.startswith(prefix):
        return new + "/" + path_text[len(prefix):]
    return path_text
