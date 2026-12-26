from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from mangacrisp_app.remote_sources import (
    REMOTE_DOWNLOAD_MAX_BYTES,
    REMOTE_ZIP_DOWNLOAD_MAX_BYTES,
    RemoteItem,
    RemoteSource,
    RemoteSourceError,
    RemoteSourceStore,
    WebDAVAuthenticationRequired,
    WebDAVClient,
    cached_revision_matches,
    list_folder_items,
    normalize_webdav_url,
    remember_cached_revision,
    remote_cache_path,
    remote_download_max_bytes,
    same_webdav_origin,
)


def _source(kind: str = "folder", location: str = "/tmp") -> RemoteSource:
    return RemoteSource("a" * 32, kind, "Shelf", location)


def test_webdav_url_is_https_only_and_has_no_embedded_secret() -> None:
    assert normalize_webdav_url(" HTTPS://Example.test:443/books ") == "https://example.test/books/"
    for unsafe in ("http://example.test/books", "https://user:pass@example.test/books", "https://example.test/books?a=1"):
        with pytest.raises(RemoteSourceError):
            normalize_webdav_url(unsafe)


def test_webdav_same_origin_rejects_host_scheme_and_port_changes() -> None:
    base = "https://files.example.test/dav/"
    assert same_webdav_origin("https://files.example.test/dav/book.cbz", base)
    assert not same_webdav_origin("https://other.example.test/dav/book.cbz", base)
    assert not same_webdav_origin("http://files.example.test/dav/book.cbz", base)
    assert not same_webdav_origin("https://files.example.test:444/dav/book.cbz", base)


def test_authentication_failure_has_a_typed_error_not_a_localized_message(monkeypatch) -> None:
    from urllib.error import HTTPError

    client = WebDAVClient("https://files.example.test/dav/")
    request = client._request("https://files.example.test/dav/book.cbz", "GET")
    monkeypatch.setattr(
        client._opener,
        "open",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(HTTPError(request.full_url, 401, "Unauthorized", {}, None)),
    )
    with pytest.raises(WebDAVAuthenticationRequired):
        client._open(request)


def test_source_store_is_atomic_shape_and_never_accepts_unknown_fields(tmp_path: Path) -> None:
    path = tmp_path / "remote-sources.json"
    store = RemoteSourceStore(path)
    store.save([_source("webdav", "https://example.test/dav/")])

    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload == {
        "sources": [{"id": "a" * 32, "kind": "webdav", "location": "https://example.test/dav/", "name": "Shelf"}],
        "version": 1,
    }
    payload["sources"][0]["password"] = tmp_path.name
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert store.load() == [_source("webdav", "https://example.test/dav/")]


def test_folder_listing_never_escapes_root_and_only_lists_supported_books(tmp_path: Path) -> None:
    root = tmp_path / "mounted"
    root.mkdir()
    (root / "book.cbz").write_bytes(b"zip")
    (root / "notes.txt").write_text("not a book", encoding="utf-8")
    (root / "volume").mkdir()
    source = _source(location=str(root))

    items = list_folder_items(source)
    assert [(item.title, item.is_directory) for item in items] == [("volume", True), ("book.cbz", False)]
    with pytest.raises(RemoteSourceError):
        list_folder_items(source, "../outside")


def test_cache_path_is_namespaced_and_cannot_use_remote_path_for_traversal(tmp_path: Path) -> None:
    item = RemoteItem("a" * 32, "folder/book.cbz", "book.cbz", False, "etag-a")
    cache = remote_cache_path(tmp_path, item)
    assert cache.parent.parent == tmp_path
    assert cache.suffix == ".cbz"
    assert "folder" not in cache.name
    changed = remote_cache_path(tmp_path, RemoteItem(item.source_id, item.relative_path, item.title, False, "etag-b"))
    assert changed == cache  # revisions replace the same reading-copy path


def test_cached_revision_is_paired_with_stable_reading_copy(tmp_path: Path) -> None:
    cache = tmp_path / "book.cbz"
    cache.write_bytes(b"book")
    remember_cached_revision(cache, "etag-a")
    assert cached_revision_matches(cache, "etag-a")
    assert not cached_revision_matches(cache, "etag-b")


class _Response:
    def __init__(self, body: bytes, url: str, headers: dict[str, str] | None = None) -> None:
        self._body = body
        self._offset = 0
        self._url = url
        self.headers = headers or {}
        self.closed = False

    def read(self, length: int = -1) -> bytes:
        if length < 0:
            length = len(self._body) - self._offset
        result = self._body[self._offset : self._offset + length]
        self._offset += len(result)
        return result

    def geturl(self) -> str:
        return self._url

    def close(self) -> None:
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_args) -> None:
        self.close()


def test_webdav_listing_discards_cross_origin_and_unsupported_hrefs(monkeypatch) -> None:
    body = b"""<?xml version='1.0'?><d:multistatus xmlns:d='DAV:'>
      <d:response><d:href>/dav/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat></d:response>
      <d:response><d:href>/dav/Book.cbz</d:href><d:propstat><d:prop><d:getetag>\"r1\"</d:getetag><d:getcontentlength>42</d:getcontentlength><d:resourcetype/></d:prop></d:propstat></d:response>
      <d:response><d:href>https://evil.example/steal.cbz</d:href><d:propstat><d:prop><d:resourcetype/></d:prop></d:propstat></d:response>
      <d:response><d:href>/dav/readme.txt</d:href><d:propstat><d:prop><d:resourcetype/></d:prop></d:propstat></d:response>
    </d:multistatus>"""
    client = WebDAVClient("https://files.example/dav/")
    monkeypatch.setattr(client, "_open", lambda _request: _Response(body, "https://files.example/dav/"))

    assert client.list() == [RemoteItem("", "Book.cbz", "Book.cbz", False, '"r1"', 42)]


def test_download_rejects_oversized_content_before_writing(tmp_path: Path, monkeypatch) -> None:
    client = WebDAVClient("https://files.example/dav/")
    item = RemoteItem("a" * 32, "book.pdf", "book.pdf", False, "etag", REMOTE_DOWNLOAD_MAX_BYTES + 1)
    monkeypatch.setattr(client, "_open", lambda _request: _Response(b"", "https://files.example/dav/book.pdf"))

    with pytest.raises(RemoteSourceError):
        client.download(item, tmp_path / "book.pdf")
    assert not list(tmp_path.iterdir())


def test_zip_and_cbz_use_the_larger_transfer_cap_only() -> None:
    five_gib = 5 * 1024 * 1024 * 1024
    assert remote_download_max_bytes(RemoteItem("s", "book.cbz", "book.cbz", False, size=five_gib)) == REMOTE_ZIP_DOWNLOAD_MAX_BYTES
    assert remote_download_max_bytes(RemoteItem("s", "book.ZIP", "book.ZIP", False, size=five_gib)) == REMOTE_ZIP_DOWNLOAD_MAX_BYTES
    assert remote_download_max_bytes(RemoteItem("s", "book.pdf", "book.pdf", False, size=five_gib)) == REMOTE_DOWNLOAD_MAX_BYTES


def test_webdav_rejects_zip_beyond_eight_gib_before_creating_a_partial_file(tmp_path: Path, monkeypatch) -> None:
    client = WebDAVClient("https://files.example/dav/")
    item = RemoteItem("a" * 32, "book.cbz", "book.cbz", False, "etag", REMOTE_ZIP_DOWNLOAD_MAX_BYTES + 1)
    monkeypatch.setattr(client, "_open", lambda _request: _Response(b"", "https://files.example/dav/book.cbz"))

    with pytest.raises(RemoteSourceError):
        client.download(item, tmp_path / "book.cbz")
    assert not list(tmp_path.iterdir())


def test_folder_browse_runs_through_dialog_worker_without_blocking(qapp, tmp_path: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QMainWindow

    from mangacrisp_app.remote_sources import RemoteSourcesDialog

    root = tmp_path / "mounted"
    root.mkdir()
    (root / "Book.cbz").write_bytes(b"zip")
    window = QMainWindow()
    window.library = SimpleNamespace(paths=SimpleNamespace(base_dir=tmp_path, cache_dir=tmp_path / "cache"))
    window.open_remote_book = lambda *_args: None
    dialog = RemoteSourcesDialog(window)
    dialog.sources = [_source(location=str(root))]
    dialog._reload_sources()
    for _ in range(50):
        QTest.qWait(10)
        if dialog.item_list.count() == 1:
            break
    assert dialog.item_list.count() == 1
    assert dialog.item_list.item(0).text() == "Book.cbz"
    dialog.close()
    for _ in range(50):
        QTest.qWait(10)
        if not dialog._workers:
            break
    assert not dialog._workers
    window.close()


def test_webdav_url_encodes_a_literal_hash_and_percent_in_japanese_folder() -> None:
    client = WebDAVClient("https://books.example/本/")
    assert client._url_for("vol #4%25.cbz") == "https://books.example/%E6%9C%AC/vol%20%234%2525.cbz"
    with pytest.raises(RemoteSourceError):
        client._url_for("../book.cbz")


def test_cover_preview_is_explicit_and_stale_results_cannot_replace_selection(qapp, tmp_path: Path):
    import threading

    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QMainWindow

    from mangacrisp_app.remote_sources import RemoteSourcesDialog

    window = QMainWindow()
    window.library = SimpleNamespace(paths=SimpleNamespace(base_dir=tmp_path, cache_dir=tmp_path / "cache"))
    dialog = RemoteSourcesDialog(window)
    dialog.current_source = _source("webdav", "https://books.example/dav/")
    first = RemoteItem("a", "first.cbz", "first.cbz", False, '"r1"', 2_500_000)
    second = RemoteItem("a", "second.cbz", "second.cbz", False, '"r2"', 2_500_000)
    try:
        dialog._browse_ready(dialog._browse_generation, [first, second])
        dialog.item_list.setCurrentRow(0)
        assert not dialog.cover_button.isHidden()
        assert dialog.item_list.currentItem().icon().isNull()
        assert dialog._cover_request is None
        stopped = threading.Event()
        dialog._cover_request = (-3, first.identity, stopped)
        dialog.item_list.setCurrentRow(1)
        assert stopped.is_set()
        image = QImage(80, 110, QImage.Format_RGB32)
        image.fill(QColor("green"))
        dialog._preview_ready(-3, image)
        assert dialog.item_list.currentItem().icon().isNull()
        dialog._cover_request = (-4, second.identity, threading.Event())
        dialog._preview_ready(-4, image)
        assert not dialog.item_list.currentItem().icon().isNull()
        assert dialog.status.text() == second.title
    finally:
        dialog.close()
        window.close()


def test_download_range_preview_ignores_late_or_cancelled_pages(qapp, tmp_path: Path):
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QMainWindow

    from mangacrisp_app.remote_sources import RemoteSourcesDialog

    window = QMainWindow()
    window.library = SimpleNamespace(paths=SimpleNamespace(base_dir=tmp_path, cache_dir=tmp_path / "cache"))
    dialog = RemoteSourcesDialog(window)
    image = QImage(80, 110, QImage.Format_RGB32)
    image.fill(QColor("green"))
    session = object()
    try:
        dialog._active_download_generation = -7
        dialog._range_preview_request = 4
        dialog._range_preview_ready(-7, 3, session, 0, 3, image)
        assert dialog._range_preview_session is None

        dialog._range_preview_ready(-7, 4, session, 1, 3, image)
        assert dialog._range_preview_session is session
        assert dialog._range_preview_page == 1
        assert dialog._download_dialog.page.text() == "2/3"
        assert dialog._download_dialog.previous.isEnabled()
        assert dialog._download_dialog.following.isEnabled()

        dialog._cancelled_downloads.add(-7)
        dialog._range_preview_request = 5
        dialog._range_preview_ready(-7, 5, session, 2, 3, image)
        assert dialog._range_preview_page == 1
        assert dialog._download_dialog.page.text() == "2/3"
    finally:
        dialog._close_download_dialog()
        dialog.close()
        window.close()


def test_webdav_reopens_matching_managed_zip_without_a_second_download(qapp, tmp_path: Path):
    from PySide6.QtWidgets import QMainWindow

    from mangacrisp_app.remote_sources import RemoteSourcesDialog

    archive = tmp_path / "managed.cbz"
    archive.write_bytes(b"zip")
    source = _source("webdav", "https://books.example/dav/")
    item = RemoteItem(source.id, "book.cbz", "book.cbz", False, '"r1"', 10)
    digest = hashlib.sha256((item.identity + "\0").encode()).hexdigest()
    version = hashlib.sha256(item.revision.encode()).hexdigest()
    book_id = "remote:" + digest[:32]
    managed = SimpleNamespace(
        id=book_id,
        source_kind="remote",
        source_uri=f"remote:{digest}/{version}",
        file_kind="cbz",
        local_path=str(archive),
    )
    opened: list[str] = []
    window = QMainWindow()
    window.library = SimpleNamespace(
        paths=SimpleNamespace(base_dir=tmp_path, cache_dir=tmp_path / "cache"),
        books=SimpleNamespace(get=lambda candidate: managed if candidate == book_id else None),
        remote_digest=lambda value: hashlib.sha256((value + "\0").encode()).hexdigest(),
    )
    window.open_book = opened.append
    dialog = RemoteSourcesDialog(window)
    dialog.current_source = source
    try:
        dialog._open_item(item)
        assert opened == [book_id]
    finally:
        dialog.close()
        window.close()
