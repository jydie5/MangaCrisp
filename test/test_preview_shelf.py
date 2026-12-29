"""Exercise the duplicate report through the actual shelf action."""

import pytest
from PIL import Image
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialogButtonBox, QPlainTextEdit

from mangacrisp_app.bookshelf import BookshelfWindow
from mangacrisp_app.i18n import current_language, set_language
from mangacrisp_app.library import LibraryPaths, LibraryService, save_library_settings


@pytest.mark.parametrize("language", ["ja", "en"])
@pytest.mark.parametrize("count", [0, 2])
def test_duplicate_report_is_read_only(tmp_path, qapp, language, count):
    paths = LibraryPaths.for_base_dir(tmp_path / "state")
    save_library_settings(paths, library_dir_confirmed=True)
    library = LibraryService.open(paths)
    previous = current_language()
    set_language(language)
    try:
        for i in range(count):
            folder = tmp_path / str(i) / "Sample"
            folder.mkdir(parents=True)
            Image.new("RGB", (40, 60)).save(folder / "1.png")
            library.register_local_book(folder)
        before = library.books.list_books()
        shelf = BookshelfWindow(library)
        seen = []

        def inspect_report():
            dialog = qapp.activeModalWidget()
            try:
                report = dialog.findChild(QPlainTextEdit)
                seen.append(
                    (dialog.windowTitle(), report.isReadOnly(), report.toPlainText())
                )
                dialog.findChild(QDialogButtonBox).button(
                    QDialogButtonBox.Close
                ).click()
            finally:
                if dialog.isVisible():
                    dialog.reject()

        try:
            QTimer.singleShot(0, inspect_report)
            shelf.duplicates_action.trigger()
            title, locked, report = seen[0]
            assert title == ("重複候補" if language == "ja" else "Possible duplicates")
            assert locked
            assert len(before) == count
            if count:
                assert all(book.local_path in report for book in before)
            else:
                assert report == (
                    "重複候補はありません。"
                    if language == "ja"
                    else "No possible duplicates found."
                )
            assert before == library.books.list_books()
        finally:
            shelf.close()
    finally:
        library.close()
        set_language(previous)
