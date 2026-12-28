from dataclasses import replace
from pathlib import Path

from mangacrisp_app.bookshelf import RemoteRegistration
from mangacrisp_app.library import Book, LibraryPaths, LibraryService
from mangacrisp_app.remote_sources import (
    RemoteItem,
    remember_cached_revision,
    remote_cache_path,
)


def _downloaded_book(tmp_path):
    from hashlib import sha256

    paths = LibraryPaths.for_base_dir(tmp_path / "library")
    item = RemoteItem("ab12", "series/book.cbz", "book.cbz", False, '"v1"', 3)
    digest = LibraryService.remote_digest(item.identity)
    version = sha256(item.revision.encode()).hexdigest()
    path = remote_cache_path(paths.cache_dir / "remote-sources", item)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"cbz")
    remember_cached_revision(path, item.revision)
    target = paths.library_dir / "book" / "original" / "book.cbz"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"cbz")
    book = Book(
        id="remote:" + digest[:32], title="book", source_uri=f"remote:{digest}/{version}",
        source_kind="remote", file_kind="cbz", local_path=str(target), page_count=10,
    )
    job = RemoteRegistration(path, item.identity, item.revision, item.title, (4, 10))
    return paths, job, book


def test_transfer_handoff_requires_one_matching_book_and_displayed_index(tmp_path):
    _, job, book = _downloaded_book(tmp_path)
    assert job.reading_page([book]) == 4
    assert job.reading_page([]) is None
    assert job.reading_page([book, book]) is None
    assert job.reading_page([replace(book, page_count=9)]) is None
    assert job.reading_page([replace(book, source_uri=book.source_uri + "#mangacrisp-group=a")]) is None
    assert replace(job, identity="other").reading_page([book]) is None
    for revision in [None, 'W/"v1"', '"v2"']:
        assert replace(job, revision=revision).reading_page([book]) is None
    for position in [None, (-1, 10), (10, 10), (2, 8)]:
        assert replace(job, preview_position=position).reading_page([book]) is None


def test_cache_cleanup_is_scoped_to_verified_managed_webdav_copy(tmp_path):
    paths, job, book = _downloaded_book(tmp_path)
    external = tmp_path / "original.cbz"
    external.write_bytes(b"cbz")
    library = LibraryService.open(paths)
    try:
        replace(job, path=external).discard_staged_zip(library, [book])
        assert external.read_bytes() == b"cbz"
        job.discard_staged_zip(library, [replace(book, local_path=str(external))])
        job.discard_staged_zip(library, [replace(book, file_kind="folder")])
        job.discard_staged_zip(library, [book, book])
        remember_cached_revision(job.path, '"newer"')
        job.discard_staged_zip(library, [book])
        assert job.path.exists()
        remember_cached_revision(job.path, job.revision)
        job.discard_staged_zip(library, [book])
        assert not job.path.exists()
        assert not list(job.path.parent.iterdir())
        assert Path(book.local_path).read_bytes() == b"cbz"
    finally:
        library.close()


def test_download_reading_respects_binding_and_disables_duplicate_clicks(qapp):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QWidget

    from mangacrisp_app.remote_sources import _RangePreviewDialog

    owner = QWidget()
    owner.show()
    try:
        for rtl, left in [(True, 1), (False, -1)]:
            moves = []
            dialog = _RangePreviewDialog(
                owner, lambda _checked=False, moves=moves: moves.append(-1),
                lambda _checked=False, moves=moves: moves.append(1), rtl=rtl,
            )
            image = QImage(300, 430, QImage.Format_RGB32)
            image.fill(Qt.white)
            dialog.show_page(image, 1, 3)
            dialog.show()
            dialog.activateWindow()
            qapp.processEvents()
            QTest.mouseClick(dialog.image, Qt.LeftButton, pos=QPoint(10, 30))
            QTest.keyClick(dialog, Qt.Key_Right)
            assert moves == [left, -left]
            dialog.set_page_loading(True)
            QTest.keyClick(dialog, Qt.Key_Left)
            assert moves == [left, -left]
            dialog.close()
    finally:
        for preview in owner.findChildren(_RangePreviewDialog):
            preview.close()
        owner.close()
        qapp.processEvents()
