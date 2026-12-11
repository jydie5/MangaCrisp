"""Explicit relinking of missing external images, never managed storage."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .archive_utils import collect_folder_images, is_image
from .book_availability import Availability, check_source
from .i18n import tr
from .library import Book, Bookmark, LibraryService, ReadingState, managed_book_dir_from_book


@dataclass(frozen=True)
class RelinkPreview:
    original: Book
    candidate: Book
    state: ReadingState | None
    bookmarks: tuple[Bookmark, ...]
    pages: tuple[tuple[str, int, int], ...]


def external_image(book: Book, library_dir: Path) -> bool:
    return (
        book.source_kind == "local"
        and book.file_kind in {"image", "folder"}
        and book.local_path == book.source_uri
        and Path(book.local_path).is_absolute()
        and managed_book_dir_from_book(book, library_dir) is None
        and Path(book.local_path) != library_dir
    )


def _records(library: LibraryService, book: Book, path: Path):
    if library.books.get(book.id) != book:
        raise ValueError(tr("記録が変わりました。もう一度確認してください。"))
    if any(other.id != book.id and Path(other.local_path) == path for other in library.books.list_books()):
        raise ValueError(tr("この保存先は別の本に登録されています。"))
    state = library.reading_states.get(book.id)
    bookmarks = tuple(library.bookmarks.list_for_book(book.id))
    return state, bookmarks


def preview_relink(library: LibraryService, book: Book, selected: Path) -> RelinkPreview:
    root = library.paths.library_dir.resolve()
    if (
        not external_image(book, library.paths.library_dir)
        or Path(book.local_path).resolve().is_relative_to(root)
        or check_source(book) != Availability.MISSING
    ):
        raise ValueError(tr("見つからない外部画像または画像フォルダーだけが対象です。"))
    path = selected.expanduser().resolve(strict=True)
    if path.is_relative_to(root) or root.is_relative_to(path):
        raise ValueError(tr("本棚の管理領域と重なる場所は選べません。"))
    if not (path.is_dir() if book.file_kind == "folder" else path.is_file() and is_image(path)):
        raise ValueError(tr("元と同じ種類の画像またはフォルダーを選んでください。"))
    candidate = library.scanner.scan(path)
    if candidate.file_kind != book.file_kind or not candidate.page_count or candidate.page_count != book.page_count:
        raise ValueError(tr("種類またはページ数が一致しません。"))
    state, marks = _records(library, book, path)
    indices = [mark.page_index for mark in marks]
    if state is not None:
        indices.append(state.page_index)
    if any(not 0 <= index < candidate.page_count for index in indices):
        raise ValueError(tr("読書位置またはしおりがページ範囲外です。"))
    pages = collect_folder_images(path) if book.file_kind == "folder" else [path]
    if len(pages) != candidate.page_count:
        raise ValueError(tr("候補が変わりました。もう一度確認してください。"))
    signatures = []
    for page in pages:
        info = page.stat()
        signatures.append((str(page), info.st_size, info.st_mtime_ns))
    return RelinkPreview(book, candidate, state, marks, tuple(signatures))


def apply_relink(library: LibraryService, preview: RelinkPreview) -> None:
    original = preview.original
    path = Path(preview.candidate.local_path)
    if preview_relink(library, original, path) != preview:
        raise ValueError(tr("候補が変わりました。もう一度確認してください。"))
    connection = library.db.connection
    if connection.in_transaction:
        raise RuntimeError(tr("本棚の更新中です。"))
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        if _records(library, original, path) != (preview.state, preview.bookmarks):
            raise ValueError(tr("記録が変わりました。もう一度確認してください。"))
        changed = connection.execute(
            "UPDATE books SET local_path = ?, source_uri = ? WHERE id = ? AND local_path = ?",
            (str(path), str(path), original.id, original.local_path),
        )
        if changed.rowcount != 1:
            raise ValueError(tr("記録が変わりました。もう一度確認してください。"))
