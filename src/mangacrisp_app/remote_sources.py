"""Read-only mounted-folder and WebDAV sources for the desktop bookshelf.

The module deliberately stores only a source name and location.  Passwords are
kept in a dialog-owned :class:`WebDAVCredentials` value for one session, and
downloaded books live in the ordinary disposable cache rather than beside a
user's original files.  It is consequently safe to include the source store
in diagnostics/backups without leaking a WebDAV password.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import tempfile
import threading
import uuid
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from mangacrisp_app.archive_utils import IMAGE_EXTENSIONS, natural_sort_key
from mangacrisp_app.i18n import tr

try:
    from PySide6.QtCore import QObject, QSize, Qt, Signal
    from PySide6.QtGui import QIcon, QImage, QPixmap, QShortcut
    from PySide6.QtWidgets import (
        QDialog,
        QDialogButtonBox,
        QFileDialog,
        QHBoxLayout,
        QInputDialog,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMessageBox,
        QProgressDialog,
        QPushButton,
        QVBoxLayout,
        QWidget,
    )
except ImportError:  # pragma: no cover - imported by non-GUI tooling only.
    QDialog = QObject = object  # type: ignore[assignment,misc]
    def Signal(*_types):
        return None


REMOTE_SOURCE_STORE_VERSION = 1
REMOTE_CACHE_MAX_BYTES = 8 * 1024 * 1024 * 1024
REMOTE_DOWNLOAD_MAX_BYTES = 4 * 1024 * 1024 * 1024
# A CBZ is normally read lazily after import, so an 8 GiB source does not
# imply an equally large resident image set.  Other formats still use the
# established transfer limit because their import paths can require full
# extraction or rendering before reading begins.
REMOTE_ZIP_DOWNLOAD_MAX_BYTES = 8 * 1024 * 1024 * 1024
_REMOTE_ZIP_SUFFIXES = frozenset({".zip", ".cbz"})
_SUPPORTED_BOOK_SUFFIXES = IMAGE_EXTENSIONS | {".pdf", ".zip", ".cbz", ".rar", ".cbr", ".7z", ".cb7"}


class RemoteSourceError(RuntimeError):
    """A recoverable error shown in the remote-source dialog."""


class RemoteDownloadCancelled(RemoteSourceError):
    pass


class WebDAVAuthenticationRequired(RemoteSourceError):
    """The server requested credentials; callers may offer a session prompt."""



@dataclass(frozen=True)
class RemoteSource:
    id: str
    kind: str  # ``folder`` or ``webdav``
    name: str
    location: str

    def __post_init__(self) -> None:
        if self.kind not in {"folder", "webdav"}:
            raise ValueError("unsupported remote source kind")
        if not self.id or any(character not in "0123456789abcdef" for character in self.id):
            raise ValueError("remote source id must be a hex identifier")
        if not self.name.strip() or not self.location.strip():
            raise ValueError("remote source name and location are required")
        if self.kind == "webdav":
            normalize_webdav_url(self.location)


@dataclass(frozen=True)
class RemoteItem:
    source_id: str
    relative_path: str
    title: str
    is_directory: bool
    revision: str | None = None
    size: int | None = None

    @property
    def identity(self) -> str:
        # Revision deliberately does not participate: it is the stable reading
        # identity when the same remote file changes in place.
        return f"remote:{self.source_id}:{self.relative_path}"


@dataclass(frozen=True)
class WebDAVCredentials:
    username: str
    password: str


def normalize_webdav_url(value: str) -> str:
    """Return a canonical HTTPS collection URL or reject unsafe endpoints."""
    candidate = value.strip()
    parts = urlsplit(candidate)
    if (
        parts.scheme.lower() != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
    ):
        raise RemoteSourceError(tr("WebDAV はユーザー情報を含まない HTTPS URL を指定してください。"))
    try:
        port = parts.port
    except ValueError as exc:
        raise RemoteSourceError(tr("WebDAV のポート番号が正しくありません。")) from exc
    host = parts.hostname.encode("idna").decode("ascii").lower()
    if ":" in host:
        host = f"[{host}]"
    netloc = host if port in {None, 443} else f"{host}:{port}"
    path = "/" + "/".join(part for part in parts.path.split("/") if part)
    if not path.endswith("/"):
        path += "/"
    return urlunsplit(("https", netloc, quote(path, safe="/%"), "", ""))


def _origin(url: str) -> tuple[str, str, int]:
    parts = urlsplit(url)
    if parts.scheme.lower() != "https" or not parts.hostname or parts.username is not None or parts.password is not None:
        raise RemoteSourceError(tr("安全でない WebDAV URL です。"))
    return ("https", parts.hostname.lower(), parts.port or 443)


def same_webdav_origin(url: str, base_url: str) -> bool:
    """True only for HTTPS URLs on exactly the configured origin."""
    try:
        return _origin(url) == _origin(base_url)
    except (RemoteSourceError, ValueError):
        return False


def _within_collection(url: str, base_url: str) -> bool:
    if not same_webdav_origin(url, base_url):
        return False
    candidate = urlsplit(url).path
    base = urlsplit(base_url).path
    return candidate == base.rstrip("/") or candidate.startswith(base)


def _safe_relative_path(value: str) -> str:
    # Remote server hrefs are untrusted input.  Do not let them escape the
    # cache namespace or create a different identity through dot segments.
    pieces = [piece for piece in value.replace("\\", "/").split("/") if piece and piece not in {".", ".."}]
    if not pieces or any(part in {".", ".."} for part in value.split("/")) or "\\" in value or "\x00" in value:
        raise RemoteSourceError(tr("無効なリモートのパスです。"))
    return "/".join(pieces)


def _filename_from_relative(relative_path: str) -> str:
    return Path(relative_path).name


def _is_supported_file(name: str) -> bool:
    return Path(name).suffix.lower() in _SUPPORTED_BOOK_SUFFIXES


def remote_download_max_bytes(item: RemoteItem) -> int:
    """Return the transfer cap for one remote book without trusting its size."""
    suffix = Path(item.relative_path).suffix.lower()
    return REMOTE_ZIP_DOWNLOAD_MAX_BYTES if suffix in _REMOTE_ZIP_SUFFIXES else REMOTE_DOWNLOAD_MAX_BYTES


class RemoteSourceStore:
    """Atomic source definitions; this class intentionally has no credentials."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> list[RemoteSource]:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return []
        if not isinstance(payload, dict) or payload.get("version") != REMOTE_SOURCE_STORE_VERSION:
            return []
        sources: list[RemoteSource] = []
        seen: set[str] = set()
        for raw in payload.get("sources", []):
            try:
                source = RemoteSource(
                    id=str(raw["id"]), kind=str(raw["kind"]), name=str(raw["name"]), location=str(raw["location"])
                )
            except (KeyError, TypeError, ValueError, RemoteSourceError):
                continue
            if source.id not in seen:
                seen.add(source.id)
                sources.append(source)
        return sources

    def save(self, sources: Iterable[RemoteSource]) -> None:
        payload = {"version": REMOTE_SOURCE_STORE_VERSION, "sources": [asdict(source) for source in sources]}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(prefix=".remote-sources-", suffix=".json", dir=self.path.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        return None


class WebDAVClient:
    """Small, deliberately restrictive read-only WebDAV client.

    WebDAV's response body controls hrefs, so every derived URL is checked
    against both the original HTTPS origin and collection path.  Redirects are
    rejected rather than silently accepting a different host.
    """

    def __init__(self, base_url: str, credentials: WebDAVCredentials | None = None, *, timeout: float = 20.0) -> None:
        self.base_url = normalize_webdav_url(base_url)
        self.credentials = credentials
        self.timeout = timeout
        self._opener = build_opener(_NoRedirect())

    def _url_for(self, relative_path: str = "") -> str:
        relative = _safe_relative_path(relative_path) if relative_path else ""
        candidate = urljoin(self.base_url, quote(relative, safe="/"))
        if not _within_collection(candidate, self.base_url):
            raise RemoteSourceError(tr("WebDAV の参照先が接続先の外を指しています。"))
        return candidate

    def _request(self, url: str, method: str, *, data: bytes | None = None) -> Request:
        if not _within_collection(url, self.base_url):
            raise RemoteSourceError(tr("WebDAV の参照先が接続先の外を指しています。"))
        request = Request(url, data=data, method=method)
        if self.credentials is not None:
            token = base64.b64encode(f"{self.credentials.username}:{self.credentials.password}".encode()).decode("ascii")
            request.add_header("Authorization", f"Basic {token}")
        return request

    def _open(self, request: Request):  # type: ignore[no-untyped-def]
        try:
            response = self._opener.open(request, timeout=self.timeout)
        except HTTPError as exc:
            if 300 <= exc.code < 400:
                raise RemoteSourceError(tr("WebDAV のリダイレクトは許可されていません。")) from exc
            if exc.code == 401:
                raise WebDAVAuthenticationRequired(tr("WebDAV の認証情報が必要か、正しくありません。")) from exc
            raise RemoteSourceError(tr("WebDAV に接続できません: {error}", error=exc.reason)) from exc
        except (URLError, OSError) as exc:
            raise RemoteSourceError(tr("WebDAV に接続できません: {error}", error=exc)) from exc
        final_url = response.geturl()
        if final_url != request.full_url or not _within_collection(final_url, self.base_url):
            response.close()
            raise RemoteSourceError(tr("WebDAV のリダイレクトは許可されていません。"))
        return response

    def list(self, relative_path: str = "") -> list[RemoteItem]:
        url = self._url_for(relative_path)
        request = self._request(url, "PROPFIND", data=b'<?xml version="1.0"?><propfind xmlns="DAV:"><prop><displayname/><getcontentlength/><getetag/><resourcetype/></prop></propfind>')
        request.add_header("Depth", "1")
        request.add_header("Content-Type", "application/xml; charset=utf-8")
        with self._open(request) as response:
            raw = response.read(10 * 1024 * 1024 + 1)
        if len(raw) > 10 * 1024 * 1024:
            raise RemoteSourceError(tr("WebDAV の一覧が大きすぎます。"))
        try:
            root = ET.fromstring(raw)
        except ET.ParseError as exc:
            raise RemoteSourceError(tr("WebDAV の応答を読み取れません。")) from exc
        namespace = "{DAV:}"
        current_path = urlsplit(url).path.rstrip("/")
        items: list[RemoteItem] = []
        for entry in root.findall(f".//{namespace}response"):
            href = entry.findtext(f"{namespace}href")
            if not href:
                continue
            item_url = urljoin(url, href)
            if not _within_collection(item_url, self.base_url):
                continue
            item_path = urlsplit(item_url).path.rstrip("/")
            if item_path == current_path:
                continue
            collection = entry.find(f".//{namespace}resourcetype/{namespace}collection") is not None
            relative = unquote(item_path.removeprefix(urlsplit(self.base_url).path).lstrip("/"))
            try:
                relative = _safe_relative_path(relative)
            except RemoteSourceError:
                continue
            name = _filename_from_relative(relative)
            if not collection and not _is_supported_file(name):
                continue
            etag = entry.findtext(f".//{namespace}getetag")
            length_text = entry.findtext(f".//{namespace}getcontentlength")
            try:
                size = int(length_text) if length_text is not None else None
            except ValueError:
                size = None
            items.append(RemoteItem("", relative, name, collection, etag.strip() if etag else None, size))
        return sorted(items, key=lambda item: (not item.is_directory, natural_sort_key(item.title)))

    def download(
        self,
        item: RemoteItem,
        destination: Path,
        *,
        progress: Callable[[int, int | None], bool] | None = None,
    ) -> Path:
        if item.is_directory:
            raise RemoteSourceError(tr("フォルダはダウンロードできません。"))
        maximum_bytes = remote_download_max_bytes(item)
        if item.size is not None and (item.size < 0 or item.size > maximum_bytes):
            raise RemoteSourceError(tr("リモートファイルが上限を超えています。"))
        destination.parent.mkdir(parents=True, exist_ok=True)
        # The suffix makes cleanup and ownership inspection unambiguous.  It is
        # always in our cache directory; an arbitrary provider URL is never
        # deleted or moved.
        temporary = destination.with_name(f".{destination.name}.download-{uuid.uuid4().hex}")
        received = 0
        try:
            request = self._request(self._url_for(item.relative_path), "GET")
            request.add_header("Accept-Encoding", "identity")
            if item.revision and item.revision.startswith('"'):
                request.add_header("If-Match", item.revision)
            with self._open(request) as response:
                revision = response.headers.get("ETag")
                if response.status != 200 or (revision and item.revision and revision != item.revision):
                    raise RemoteSourceError(tr("本が更新されました。一覧を更新してください。"))
                content_length = response.headers.get("Content-Length")
                try:
                    expected = int(content_length) if content_length is not None else item.size
                except ValueError:
                    expected = item.size
                if expected is not None and (expected < 0 or expected > maximum_bytes):
                    raise RemoteSourceError(tr("リモートファイルが上限を超えています。"))
                with temporary.open("xb") as handle:
                    while True:
                        block = response.read(1024 * 256)
                        if not block:
                            break
                        received += len(block)
                        if received > maximum_bytes:
                            raise RemoteSourceError(tr("リモートファイルが上限を超えています。"))
                        handle.write(block)
                        if progress is not None and not progress(received, expected):
                            raise RemoteDownloadCancelled(tr("ダウンロードを中止しました。"))
                    handle.flush()
                    os.fsync(handle.fileno())
            if not received or any(n is not None and received != n for n in (item.size, expected)):
                raise RemoteSourceError(tr("WebDAV のダウンロードサイズが一致しません。"))
            if progress and not progress(received, expected):
                raise RemoteDownloadCancelled(tr("ダウンロードを中止しました。"))
            _revision_path(destination).unlink(missing_ok=True)
            temporary.replace(destination)
            return destination
        except Exception:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
            raise


def list_folder_items(source: RemoteSource, relative_path: str = "") -> list[RemoteItem]:
    """List books/directories without recursively scanning a mounted drive."""
    root = Path(source.location).expanduser()
    try:
        resolved_root = root.resolve(strict=True)
        current = (resolved_root / relative_path).resolve(strict=True)
    except OSError as exc:
        raise RemoteSourceError(tr("接続先フォルダにアクセスできません: {error}", error=exc)) from exc
    if current != resolved_root and resolved_root not in current.parents:
        raise RemoteSourceError(tr("接続先フォルダの外は開けません。"))
    if not current.is_dir():
        raise RemoteSourceError(tr("接続先フォルダが見つかりません。"))
    items: list[RemoteItem] = []
    try:
        children = list(current.iterdir())
    except OSError as exc:
        raise RemoteSourceError(tr("接続先フォルダを読み取れません: {error}", error=exc)) from exc
    for child in children:
        if child.name.startswith("."):
            continue
        try:
            relative = _safe_relative_path(str(child.relative_to(resolved_root)))
            stat = child.stat()
        except OSError:
            continue
        if child.is_dir():
            items.append(RemoteItem(source.id, relative, child.name, True, f"{stat.st_mtime_ns}:{stat.st_size}"))
        elif _is_supported_file(child.name):
            items.append(RemoteItem(source.id, relative, child.name, False, f"{stat.st_mtime_ns}:{stat.st_size}", stat.st_size))
    return sorted(items, key=lambda item: (not item.is_directory, natural_sort_key(item.title)))


def list_remote_items(
    source: RemoteSource, relative_path: str, credentials: WebDAVCredentials | None = None
) -> list[RemoteItem]:
    """List one remote directory without exposing a provider implementation to UI."""
    if source.kind == "folder":
        return list_folder_items(source, relative_path)
    return [
        RemoteItem(source.id, item.relative_path, item.title, item.is_directory, item.revision, item.size)
        for item in WebDAVClient(source.location, credentials).list(relative_path)
    ]


class _WorkerSignals(QObject):
    browse_ready = Signal(int, object)
    browse_failed = Signal(int, object)
    # received may exceed signed 32-bit Qt integers for a legitimate archive.
    download_progress = Signal(int, object, object)
    download_ready = Signal(int, object, object)
    download_failed = Signal(int, object)
    preview_ready = Signal(int, object)
    range_preview_ready = Signal(int, int, object, int, int, object)
    range_preview_failed = Signal(int, int)
    finished = Signal(int)


class _BrowseWorker:
    def __init__(
        self, source: RemoteSource, relative_path: str, credentials: WebDAVCredentials | None,
        generation: int, signals: _WorkerSignals,
    ) -> None:
        self.source = source
        self.relative_path = relative_path
        self.credentials = credentials
        self.generation = generation
        self.signals = signals

    def run(self) -> None:
        try:
            self.signals.browse_ready.emit(self.generation, list_remote_items(self.source, self.relative_path, self.credentials))
        except Exception as exc:  # noqa: BLE001 - propagated as a recoverable dialog error
            self.signals.browse_failed.emit(self.generation, exc)
        finally:
            self.signals.finished.emit(self.generation)


class _DownloadWorker:
    def __init__(
        self,
        source: RemoteSource,
        item: RemoteItem,
        destination: Path,
        credentials: WebDAVCredentials | None,
        cancelled: threading.Event,
        generation: int,
        signals: _WorkerSignals,
    ) -> None:
        self.source = source
        self.item = item
        self.destination = destination
        self.credentials = credentials
        self.cancelled = cancelled
        self.generation = generation
        self.signals = signals

    def run(self) -> None:
        try:
            local_path = WebDAVClient(self.source.location, self.credentials).download(
                self.item,
                self.destination,
                progress=lambda received, total: self._progress(received, total),
            )
            self.signals.download_ready.emit(self.generation, self.item, local_path)
        except Exception as exc:  # noqa: BLE001 - propagated as a recoverable dialog error
            self.signals.download_failed.emit(self.generation, exc)
        finally:
            self.signals.finished.emit(self.generation)

    def _progress(self, received: int, total: int | None) -> bool:
        self.signals.download_progress.emit(self.generation, received, total)
        return not self.cancelled.is_set()


def remote_cache_path(cache_root: Path, item: RemoteItem) -> Path:
    """A deterministic, path-traversal-safe cache location for an item."""
    source_namespace = hashlib.sha256(item.source_id.encode("utf-8")).hexdigest()[:24]
    # Keep the *path* stable over revisions. The library keys local books by
    # source path, so replacing this owned copy retains reading position.
    # Revision only decides whether a fresh download is required in _open_item.
    digest = hashlib.sha256(item.identity.encode("utf-8")).hexdigest()
    suffix = Path(item.relative_path).suffix.lower()
    return cache_root / source_namespace / f"{digest}{suffix}"


def _revision_path(cache_path: Path) -> Path:
    return cache_path.with_name(f".{cache_path.name}.revision")


def cached_revision_matches(cache_path: Path, revision: str | None) -> bool:
    if not revision or not cache_path.is_file():
        return False
    try:
        return _revision_path(cache_path).read_text(encoding="utf-8") == revision
    except OSError:
        return False


def remember_cached_revision(cache_path: Path, revision: str | None) -> None:
    """Atomically pair an owned cache object with its remote ETag/revision."""
    if not revision:
        return
    target = _revision_path(cache_path)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{target.name}-", dir=target.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(revision)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def prune_remote_cache(cache_root: Path, *, maximum_bytes: int = REMOTE_CACHE_MAX_BYTES, keep: Path | None = None) -> None:
    """Bound our own final cache files without touching active/staging copies."""
    try:
        candidates = [
            path for path in cache_root.rglob("*")
            if path.is_file() and ".download-" not in path.name and path != keep
            and (keep is None or path != _revision_path(keep))
        ]
    except OSError:
        return
    entries: list[tuple[float, int, Path]] = []
    try:
        total = keep.stat().st_size if keep else 0
    except OSError:
        total = 0
    for path in candidates:
        try:
            stat = path.stat()
        except OSError:
            continue
        total += stat.st_size
        entries.append((stat.st_mtime, stat.st_size, path))
    for _mtime, size, path in sorted(entries):
        if total <= maximum_bytes:
            break
        try:
            path.unlink()
            total -= size
        except OSError:
            continue


class _CredentialsDialog(QDialog):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("WebDAV 認証"))
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("認証情報は今回の接続中だけメモリに保持し、保存しません。"), self))
        self.username = QLineEdit(self)
        self.username.setPlaceholderText(tr("ユーザー名"))
        self.password = QLineEdit(self)
        self.password.setPlaceholderText(tr("パスワード"))
        self.password.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.username)
        layout.addWidget(self.password)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def credentials(self) -> WebDAVCredentials | None:
        username, password = self.username.text(), self.password.text()
        return WebDAVCredentials(username, password) if username or password else None


class _RangePreviewDialog(QDialog):
    """A cancellable download sheet with one verified remote page at a time."""

    def __init__(self, parent: QWidget, previous, following, *, rtl: bool = True) -> None:  # type: ignore[no-untyped-def]
        super().__init__(parent)
        self.setWindowTitle(tr("ページ"))
        self.setWindowModality(Qt.WindowModal)
        self.setMinimumSize(380, 420)
        layout = QVBoxLayout(self)
        self.image = QLabel(self)
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setMinimumHeight(280)
        layout.addWidget(self.image, 1)
        controls = QHBoxLayout()
        self.previous = QPushButton(tr("前へ"), self)
        self.previous.clicked.connect(previous)
        self.page = QLabel("", self)
        self.page.setMinimumWidth(72)
        self.page.setAlignment(Qt.AlignCenter)
        self.following = QPushButton(tr("次へ"), self)
        self.following.clicked.connect(following)
        self.left, self.right = (self.following, self.previous) if rtl else (self.previous, self.following)
        for control in (self.left, self.page, self.right):
            controls.addWidget(control)
        QShortcut("Left", self, activated=self.left.click)
        QShortcut("Right", self, activated=self.right.click)
        layout.addLayout(controls)
        self.progress = QLabel(tr("ダウンロード中…"), self)
        self.progress.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.progress)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel, self)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.image.geometry().contains(event.position().toPoint()):
            fraction = (event.position().x() - self.image.x()) / max(self.image.width(), 1)
            if fraction < 0.35:
                self.left.click()
            elif fraction > 0.65:
                self.right.click()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def show_page(self, image: QImage, page: int, count: int) -> None:
        self.image.setPixmap(QPixmap.fromImage(image).scaled(620, 620, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.page.setText(f"{page + 1}/{count}")
        self.previous.setEnabled(page > 0)
        self.following.setEnabled(page + 1 < count)

    def set_page_loading(self, loading: bool) -> None:
        if loading:
            self.previous.setEnabled(False)
            self.following.setEnabled(False)

    def set_progress(self, received: int, total: int | None) -> None:
        suffix = f" {received // (1024 * 1024)} MB"
        if total:
            suffix += f" / {total // (1024 * 1024)} MB"
        self.progress.setText(tr("ダウンロード中…") + suffix)


class RemoteSourcesDialog(QDialog):
    """Minimal modal browser for read-only mounted folders and WebDAV shelves."""

    def __init__(self, window) -> None:  # type: ignore[no-untyped-def]
        super().__init__(window)
        self.window = window
        self.library = window.library
        self.store = RemoteSourceStore(self.library.paths.base_dir / "remote-sources.json")
        self.sources = self.store.load()
        self.credentials: dict[str, WebDAVCredentials] = {}
        self.current_source: RemoteSource | None = None
        self.current_relative_path = ""
        self.current_items: list[RemoteItem] = []
        self._browse_generation = 0
        self._workers: dict[int, threading.Thread] = {}
        self._pending_done: int | None = None
        self._download_dialog: QProgressDialog | _RangePreviewDialog | None = None
        self._active_download_generation: int | None = None
        self._cancelled_downloads: set[int] = set()
        self._next_download_generation = -1
        self._stop_preview = threading.Event()
        self._range_preview_session: object | None = None
        self._range_preview_request = 0
        self._range_preview_page: int | None = None
        self._range_preview_count = 0
        self._range_preview_loading = False
        self._range_rtl = True
        self._range_preview_manual_request: int | None = None
        self._range_preview_manually_changed = False
        self._cover_request: tuple[int, str, threading.Event] | None = None
        self._worker_signals = _WorkerSignals(self)
        self._worker_signals.browse_ready.connect(self._browse_ready)
        self._worker_signals.browse_failed.connect(self._browse_failed)
        self._worker_signals.download_progress.connect(self._download_progress)
        self._worker_signals.download_ready.connect(self._download_ready)
        self._worker_signals.download_failed.connect(self._download_failed)
        self._worker_signals.preview_ready.connect(self._preview_ready)
        self._worker_signals.range_preview_ready.connect(self._range_preview_ready)
        self._worker_signals.range_preview_failed.connect(self._range_preview_failed)
        self._worker_signals.finished.connect(self._worker_finished)
        self.setWindowTitle(tr("クラウド・NAS"))
        self.setMinimumSize(760, 480)
        self._build()
        self._reload_sources()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        description = QLabel(tr("Finderで接続済みのクラウド/NASフォルダ、または読み取り専用 WebDAV を開けます。接続情報にパスワードは保存しません。"), self)
        description.setWordWrap(True)
        layout.addWidget(description)
        row = QHBoxLayout()
        self.source_list = QListWidget(self)
        self.source_list.currentRowChanged.connect(self._select_source)
        row.addWidget(self.source_list, 1)
        self.item_list = QListWidget(self)
        self.item_list.setIconSize(QSize(38, 50))
        self.item_list.itemDoubleClicked.connect(self._activate_item)
        self.item_list.currentRowChanged.connect(self._selection_changed)
        row.addWidget(self.item_list, 2)
        layout.addLayout(row, 1)
        controls = QHBoxLayout()
        add_folder = QPushButton(tr("フォルダを追加…"), self)
        add_folder.clicked.connect(self._add_folder)
        controls.addWidget(add_folder)
        add_webdav = QPushButton(tr("WebDAV を追加…"), self)
        add_webdav.clicked.connect(self._add_webdav)
        controls.addWidget(add_webdav)
        self.back_button = QPushButton(tr("上の階層"), self)
        self.back_button.clicked.connect(self._go_up)
        controls.addWidget(self.back_button)
        self.open_button = QPushButton(tr("開く"), self)
        self.open_button.clicked.connect(self._open_selected)
        controls.addWidget(self.open_button)
        self.cover_button = QPushButton(tr("表紙を確認"), self)
        self.cover_button.clicked.connect(self._request_cover)
        self.cover_button.hide()
        controls.addWidget(self.cover_button)
        self.disconnect_button = QPushButton(tr("接続を解除"), self)
        self.disconnect_button.clicked.connect(self._disconnect_selected)
        controls.addWidget(self.disconnect_button)
        controls.addStretch(1)
        layout.addLayout(controls)
        self.status = QLabel("", self)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.preview_label = QLabel("", self)
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setMaximumHeight(120)
        layout.addWidget(self.preview_label)
        close = QDialogButtonBox(QDialogButtonBox.Close, self)
        close.rejected.connect(self.reject)
        layout.addWidget(close)

    def _reload_sources(self, select_id: str | None = None) -> None:
        # Invalidate a late result before clearing the visible source that
        # originated it (notably when disconnecting the final source).
        self._browse_generation += 1
        self.source_list.clear()
        selected = 0
        for index, source in enumerate(self.sources):
            item = QListWidgetItem(source.name)
            item.setData(Qt.UserRole, source.id)
            item.setToolTip(source.location)
            self.source_list.addItem(item)
            if source.id == select_id:
                selected = index
        if self.sources:
            self.source_list.setCurrentRow(selected)
        else:
            self.item_list.clear()
            self.current_source = None
            self.current_items = []
            self.item_list.setEnabled(True)
            self.back_button.setEnabled(False)

    def _select_source(self, row: int) -> None:
        if row < 0 or row >= len(self.sources):
            return
        self.current_source = self.sources[row]
        self.current_relative_path = ""
        self._browse()

    def _browse(self) -> None:
        source = self.current_source
        if source is None:
            return
        self._browse_generation += 1
        generation = self._browse_generation
        self.item_list.clear()
        self.current_items = []
        self.status.setText(tr("接続先を読み込み中…"))
        self.item_list.setEnabled(False)
        worker = _BrowseWorker(source, self.current_relative_path, self.credentials.get(source.id), generation, self._worker_signals)
        thread = threading.Thread(target=worker.run, name="MangaCrispRemoteBrowse", daemon=True)
        self._workers[generation] = thread
        thread.start()

    def _selection_changed(self, _row: int) -> None:
        if self._cover_request:
            self._cover_request[2].set()
            self._cover_request = None
        self.preview_label.clear()
        self.preview_label.setMaximumHeight(0)
        self._clear_range_preview()
        item = self._selected_item()
        self.cover_button.setVisible(bool(
            self.current_source and self.current_source.kind == "webdav" and item and not item.is_directory
            and Path(item.title).suffix.lower() in {".zip", ".cbz"}
            and (item.revision or "").startswith('"')
        ))

    def _request_cover(self) -> None:
        item = self._selected_item()
        source = self.current_source
        if not item or not source or self._cover_request or self._download_dialog:
            return
        generation = self._next_download_generation
        self._next_download_generation -= 1
        stop = threading.Event()
        self._cover_request = (generation, item.identity, stop)
        self.status.setText(tr("表紙を確認中…"))
        threading.Thread(
            target=self._preview_cover,
            args=(generation, source, item, self.credentials.get(source.id), stop, self._worker_signals),
            name="MangaCrispRemoteCover", daemon=True,
        ).start()

    def _worker_finished(self, generation: int) -> None:
        self._workers.pop(generation, None)
        self._cancelled_downloads.discard(generation)
        if self._pending_done is not None and not self._workers:
            result, self._pending_done = self._pending_done, None
            QDialog.done(self, result)

    def done(self, result: int) -> None:
        if self._cover_request:
            self._cover_request[2].set()
            self._cover_request = None
        # The background task must outlive its network operation. Delaying dismissal rather
        # than terminating it avoids corrupting a partial download or crashing
        # if a user closes this modal while a server is responding.
        if self._workers:
            self._stop_preview.set()
            self._clear_range_preview()
            self._pending_done = result
            self.status.setText(tr("接続処理を終了しています…"))
            return
        super().done(result)

    def _browse_ready(self, generation: int, items: list[RemoteItem]) -> None:
        if generation != self._browse_generation:
            return
        self.current_items = items
        self.status.setText(tr("{count} 件", count=len(self.current_items)))
        library_books = self.library.books.list_books() if hasattr(self.library, "books") else []
        covers = {book.id: book.cover_thumbnail_path for book in library_books
                  if book.source_kind == "remote" and book.cover_thumbnail_path}
        for remote_item in self.current_items:
            prefix = "📁 " if remote_item.is_directory else ""
            item = QListWidgetItem(prefix + remote_item.title)
            item.setData(Qt.UserRole, remote_item.relative_path)
            if covers and not remote_item.is_directory:
                key = "remote:" + self.library.remote_digest(remote_item.identity)[:32]
                if key in covers:
                    item.setIcon(QIcon(str(covers[key])))
            if remote_item.size is not None:
                item.setToolTip(f"{remote_item.relative_path}\n{remote_item.size:,} bytes")
            self.item_list.addItem(item)
        self.item_list.setEnabled(True)
        self.back_button.setEnabled(bool(self.current_relative_path))

    def _browse_failed(self, generation: int, error: Exception) -> None:
        if generation != self._browse_generation:
            return
        self.current_items = []
        self.item_list.setEnabled(True)
        if (isinstance(error, WebDAVAuthenticationRequired) and self.current_source
                and self.current_source.kind == "webdav" and self._pending_done is None
                and self._request_credentials()):
            self._browse()
            return
        self.status.setText(str(error))

    def _request_credentials(self) -> bool:
        if self.current_source is None:
            return False
        dialog = _CredentialsDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return False
        credentials = dialog.credentials()
        if credentials is None:
            return False
        self.credentials[self.current_source.id] = credentials
        return True

    def _selected_item(self) -> RemoteItem | None:
        row = self.item_list.currentRow()
        return self.current_items[row] if 0 <= row < len(self.current_items) else None

    def _activate_item(self, _item: QListWidgetItem) -> None:
        remote_item = self._selected_item()
        if remote_item is None:
            return
        if remote_item.is_directory:
            self.current_relative_path = remote_item.relative_path
            self._browse()
        else:
            self._open_item(remote_item)

    def _go_up(self) -> None:
        parts = self.current_relative_path.split("/")
        self.current_relative_path = "/".join(parts[:-1])
        self._browse()

    def _add_folder(self) -> None:
        location = QFileDialog.getExistingDirectory(self, tr("クラウド・NAS のフォルダを選択"))
        if not location:
            return
        path = Path(location).expanduser()
        if not path.is_dir():
            QMessageBox.warning(self, tr("クラウド・NAS"), tr("選択したフォルダを開けません。"))
            return
        default_name = path.name or str(path)
        name, accepted = QInputDialog.getText(self, tr("接続名"), tr("本棚に表示する名前"), text=default_name)
        if not accepted or not name.strip():
            return
        source = RemoteSource(uuid.uuid4().hex, "folder", name.strip(), str(path))
        self.sources.append(source)
        self.store.save(self.sources)
        self._reload_sources(source.id)

    def _add_webdav(self) -> None:
        location, accepted = QInputDialog.getText(self, tr("WebDAV を追加"), tr("HTTPS のフォルダ URL"))
        if not accepted or not location.strip():
            return
        try:
            normalized = normalize_webdav_url(location)
        except RemoteSourceError as error:
            QMessageBox.warning(self, tr("WebDAV を追加"), str(error))
            return
        default_name = urlsplit(normalized).hostname or "WebDAV"
        name, accepted = QInputDialog.getText(self, tr("接続名"), tr("本棚に表示する名前"), text=default_name)
        if not accepted or not name.strip():
            return
        source = RemoteSource(uuid.uuid4().hex, "webdav", name.strip(), normalized)
        self.sources.append(source)
        self.store.save(self.sources)
        self._reload_sources(source.id)

    def _disconnect_selected(self) -> None:
        source = self.current_source
        if source is None:
            return
        answer = QMessageBox.question(
            self,
            tr("接続を解除"),
            tr("接続先を一覧から外します。既に本棚へ追加したローカルコピーと読書位置は残ります。"),
            QMessageBox.Yes | QMessageBox.Cancel,
            QMessageBox.Cancel,
        )
        if answer != QMessageBox.Yes:
            return
        self.sources = [candidate for candidate in self.sources if candidate.id != source.id]
        self.credentials.pop(source.id, None)
        self.store.save(self.sources)
        self._reload_sources()

    def _open_selected(self) -> None:
        remote_item = self._selected_item()
        if remote_item is None:
            self.status.setText(tr("開く本を選んでください。"))
            return
        self._activate_item(self.item_list.currentItem())

    def _open_item(self, item: RemoteItem) -> None:
        source = self.current_source
        if source is None:
            return
        try:
            if source.kind == "webdav" and self._open_verified_managed_zip(item):
                return
            if source.kind == "folder":
                root = Path(source.location).expanduser().resolve(strict=True)
                candidate = (root / item.relative_path).resolve(strict=True)
                if candidate != root and root not in candidate.parents:
                    raise RemoteSourceError(tr("接続先フォルダの外は開けません。"))
                local_path = candidate
            else:
                cache_root = self.library.paths.cache_dir / "remote-sources"
                destination = remote_cache_path(cache_root, item)
                if cached_revision_matches(destination, item.revision):
                    destination.touch()
                    local_path = destination
                else:
                    self._start_webdav_download(source, item, destination)
                    return
                prune_remote_cache(cache_root, keep=local_path)
            self._finish_open_item(item, local_path)
        except RemoteDownloadCancelled:
            self.status.setText(tr("ダウンロードを中止しました。"))
        except (OSError, RemoteSourceError) as error:
            self.status.setText(str(error))

    def _open_verified_managed_zip(self, item: RemoteItem) -> bool:
        """Reuse a matching managed ZIP without issuing another WebDAV request."""
        if not item.revision or not (item.revision.startswith('"') and item.revision.endswith('"')):
            return False
        digest = self.library.remote_digest(item.identity)
        version = hashlib.sha256(item.revision.encode()).hexdigest()
        source_uri = f"remote:{digest}/{version}"
        books = getattr(self.library, "books", None)
        finder = getattr(books, "get", None)
        if not callable(finder):
            return False
        book = finder("remote:" + digest[:32])
        if (book is not None and book.source_kind == "remote" and book.source_uri == source_uri
                and book.file_kind in {"zip", "cbz"} and Path(book.local_path).is_file()):
            opener = getattr(self.window, "open_book", None)
            if callable(opener):
                opener(book.id)
                self.accept()
                return True
        return False

    def _finish_open_item(self, item: RemoteItem, local_path: Path,
                          preview_position: tuple[int, int] | None = None) -> None:
        opener = getattr(self.window, "open_remote_book", None)
        if not callable(opener):
            raise RemoteSourceError(tr("この版ではリモート本を開けません。"))
        if preview_position is None:
            opener(local_path, item.identity, item.revision, item.title)
        else:
            opener(local_path, item.identity, item.revision, item.title, preview_position=preview_position)
        self.accept()

    def _start_webdav_download(self, source: RemoteSource, item: RemoteItem, destination: Path) -> None:
        if self._download_dialog is not None:
            return
        self._selection_changed(self.item_list.currentRow())
        dialog = QProgressDialog(tr("ダウンロード中…"), tr("中止"), 0, 0, self)
        dialog.setWindowModality(Qt.WindowModal)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.setMinimumDuration(0)
        dialog.show()
        self._download_dialog = dialog
        generation = self._next_download_generation
        self._next_download_generation -= 1
        cancelled = threading.Event()
        dialog.canceled.connect(lambda: self._cancel_download(generation, cancelled))
        worker = _DownloadWorker(source, item, destination, self.credentials.get(source.id), cancelled, generation, self._worker_signals)
        thread = threading.Thread(target=worker.run, name="MangaCrispRemoteDownload", daemon=True)
        self._workers[generation] = thread
        self._active_download_generation = generation
        self._stop_preview = cancelled
        self.preview_label.clear()
        thread.start()
        # Range preview is independent and never gates the normal staged copy.
        # A server that ignores Range therefore adds no startup delay.
        if (item.size or 0) < 2 * 1024 * 1024 or not (item.revision or "").startswith('"'):
            return
        if Path(item.title).suffix.lower() not in {".cbz", ".zip"}:
            return
        digest = self.library.remote_digest(item.identity)
        state = self.library.reading_states.get("remote:" + digest[:32])
        resume = state.page_index if state else None
        self._range_rtl = state is None or state.reading_direction != "ltr"
        self._range_preview_request += 1
        request = self._range_preview_request
        self._range_preview_loading = True
        threading.Thread(
            target=self._start_range_preview,
            args=(generation, source, item, self.credentials.get(source.id), cancelled,
                  self._worker_signals, resume, request),
            name="MangaCrispRemotePreview", daemon=True,
        ).start()

    @staticmethod
    def _preview_cover(generation, source, item, credentials, cancelled, signals) -> None:
        if cancelled.wait(0.05):
            return
        try:
            from mangacrisp_app.remote_zip import WebDAVZipRangePreview

            reader = WebDAVZipRangePreview(WebDAVClient(source.location, credentials, timeout=6))
            pages = reader.preview(item, maximum_pages=1)
            if not pages or cancelled.is_set():
                return
            image = RemoteSourcesDialog._range_preview_image(pages[0].data)
            if image is None:
                return
            if not cancelled.is_set():
                signals.preview_ready.emit(generation, image)
        except (RemoteSourceError, OSError, ValueError, RuntimeError):
            if not cancelled.is_set():
                try:
                    signals.preview_ready.emit(generation, None)
                except RuntimeError:
                    pass  # The dialog was already dismissed.

    @staticmethod
    def _start_range_preview(generation, source, item, credentials, cancelled, signals, resume, request) -> None:
        if cancelled.wait(0.35):
            return
        try:
            from mangacrisp_app.remote_zip import WebDAVZipRangePreview

            session = WebDAVZipRangePreview(WebDAVClient(source.location, credentials, timeout=6)).open(item)
            index = resume if resume is not None and 0 <= resume < session.page_count else 0
            page = session.page(index)
            image = RemoteSourcesDialog._range_preview_image(page.data)
            if cancelled.is_set():
                return
            if image is None:
                signals.range_preview_failed.emit(generation, request)
                return
            signals.range_preview_ready.emit(generation, request, session, index, session.page_count, image)
        except (RemoteSourceError, OSError, ValueError, RuntimeError):
            if not cancelled.is_set():
                try:
                    signals.range_preview_failed.emit(generation, request)
                except RuntimeError:
                    pass  # The dialog was already dismissed.

    @staticmethod
    def _load_range_preview_page(generation, request, session, index, cancelled, signals) -> None:
        try:
            if cancelled.is_set():
                return
            page = session.page(index)
            image = RemoteSourcesDialog._range_preview_image(page.data)
            if cancelled.is_set():
                return
            if image is None:
                signals.range_preview_failed.emit(generation, request)
                return
            signals.range_preview_ready.emit(generation, request, session, index, session.page_count, image)
        except (RemoteSourceError, OSError, ValueError, RuntimeError):
            if not cancelled.is_set():
                try:
                    signals.range_preview_failed.emit(generation, request)
                except RuntimeError:
                    pass  # The dialog was already dismissed.

    @staticmethod
    def _range_preview_image(data: bytes) -> QImage | None:
        from PIL import Image

        try:
            with Image.open(io.BytesIO(data)) as page:
                if page.width * page.height > 24_000_000:
                    return None
                page.thumbnail((720, 950))
                rgb = page.convert("RGB")
                return QImage(rgb.tobytes(), rgb.width, rgb.height, rgb.width * 3, QImage.Format_RGB888).copy()
        except Image.DecompressionBombError:
            return None

    def _preview_ready(self, generation: int, image: QImage | None) -> None:
        if self._cover_request and self._cover_request[0] == generation:
            request, self._cover_request = self._cover_request, None
            selected = self._selected_item()
            if not selected or request[1] != selected.identity or request[2].is_set():
                return
            if image is None:
                self.status.setText(tr("表紙だけを取得できません。「開く」で本を取得できます。"))
                return
            cover = QPixmap.fromImage(image)
            self.item_list.currentItem().setIcon(QIcon(cover.scaled(76, 100, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
            self.preview_label.setMaximumHeight(220)
            self.preview_label.setPixmap(cover.scaledToHeight(min(image.height(), 220), Qt.SmoothTransformation))
            self.status.setText(selected.title)
            return
        if image is None:
            return
        if generation != self._active_download_generation or generation in self._cancelled_downloads:
            return
        self.preview_label.setMaximumHeight(260)
        self.preview_label.setPixmap(QPixmap.fromImage(image).scaledToHeight(min(image.height(), 260), Qt.SmoothTransformation))
        self.status.setText(tr("プレビューを表示中です。取得が終わると開きます。"))

    def _clear_range_preview(self) -> None:
        self._range_preview_request += 1
        self._range_preview_session = None
        self._range_preview_page = None
        self._range_preview_count = 0
        self._range_preview_loading = False
        self._range_preview_manual_request = None
        self._range_preview_manually_changed = False

    def _request_range_preview(self, direction: int) -> None:
        page = self._range_preview_page
        session = self._range_preview_session
        generation = self._active_download_generation
        if page is None or session is None or generation is None or self._range_preview_loading:
            return
        target = page + direction
        if not 0 <= target < self._range_preview_count:
            return
        self._range_preview_request += 1
        request = self._range_preview_request
        self._range_preview_loading = True
        self._range_preview_manual_request = request
        if isinstance(self._download_dialog, _RangePreviewDialog):
            self._download_dialog.set_page_loading(True)
        threading.Thread(
            target=self._load_range_preview_page,
            args=(generation, request, session, target, self._stop_preview, self._worker_signals),
            name="MangaCrispRemotePreviewPage", daemon=True,
        ).start()

    def _range_preview_ready(self, generation: int, request: int, session: object,
                             page: int, count: int, image: QImage) -> None:
        if (generation != self._active_download_generation or generation in self._cancelled_downloads
                or request != self._range_preview_request):
            return
        if self._range_preview_session is not None and session is not self._range_preview_session:
            return
        if not 0 <= page < count:
            return
        self._range_preview_session = session
        self._range_preview_page = page
        self._range_preview_count = count
        self._range_preview_loading = False
        if request == self._range_preview_manual_request:
            self._range_preview_manually_changed = True
        dialog = self._download_dialog
        if not isinstance(dialog, _RangePreviewDialog):
            if dialog is not None:
                dialog.blockSignals(True)
                dialog.close()
                dialog.deleteLater()
            dialog = _RangePreviewDialog(
                self,
                lambda: self._request_range_preview(-1),
                lambda: self._request_range_preview(1),
                rtl=self._range_rtl,
            )
            dialog.rejected.connect(lambda: self._cancel_download(generation, self._stop_preview))
            self._download_dialog = dialog
            dialog.show()
        dialog.show_page(image, page, count)

    def _range_preview_failed(self, generation: int, request: int) -> None:
        if generation != self._active_download_generation or request != self._range_preview_request:
            return
        self._range_preview_loading = False
        if isinstance(self._download_dialog, _RangePreviewDialog):
            page = self._range_preview_page
            self._download_dialog.previous.setEnabled(bool(page is not None and page > 0))
            self._download_dialog.following.setEnabled(bool(page is not None and page + 1 < self._range_preview_count))

    def _cancel_download(self, generation: int, cancelled: threading.Event) -> None:
        self._cancelled_downloads.add(generation)
        cancelled.set()

    def _download_progress(self, _generation: int, received: int, total: int | None) -> None:
        guard_generation = self._active_download_generation
        if _generation != guard_generation or _generation in self._cancelled_downloads:
            return
        dialog = self._download_dialog
        if dialog is None:
            return
        if isinstance(dialog, _RangePreviewDialog):
            dialog.set_progress(received, total)
            return
        if total and total <= 2_147_483_647:
            dialog.setRange(0, total)
            dialog.setValue(received)
        else:
            dialog.setRange(0, 0)
        dialog.setLabelText(tr("ダウンロード中… {received} MB", received=received // (1024 * 1024)))

    def _download_ready(self, _generation: int, item: RemoteItem, local_path: Path) -> None:
        if _generation != self._active_download_generation:
            return
        if _generation in self._cancelled_downloads:
            self._close_download_dialog()
            self.status.setText(tr("ダウンロードを中止しました。"))
            return
        preview_position: tuple[int, int] | None = None
        if (self._range_preview_manually_changed and self._range_preview_page is not None
                and self._range_preview_count > self._range_preview_page
                and item.revision and item.revision.startswith('"')):
            preview_position = (self._range_preview_page, self._range_preview_count)
        self._close_download_dialog()
        try:
            remember_cached_revision(local_path, item.revision)
            prune_remote_cache(self.library.paths.cache_dir / "remote-sources", keep=local_path)
            self._finish_open_item(item, local_path, preview_position=preview_position)
        except (OSError, RemoteSourceError) as error:
            self.status.setText(str(error))

    def _download_failed(self, _generation: int, error: Exception) -> None:
        if _generation != self._active_download_generation:
            return
        self._close_download_dialog()
        self.status.setText(tr("ダウンロードを中止しました。") if isinstance(error, RemoteDownloadCancelled) else str(error))

    def _close_download_dialog(self) -> None:
        self._stop_preview.set()
        self.preview_label.clear()
        self._clear_range_preview()
        dialog, self._download_dialog = self._download_dialog, None
        if dialog is not None:
            dialog.blockSignals(True)
            dialog.close()
            dialog.deleteLater()
        self._active_download_generation = None


def open_sources(window) -> None:  # type: ignore[no-untyped-def]
    """Open a self-contained remote-source dialog from ``BookshelfWindow``."""
    dialog = RemoteSourcesDialog(window)
    dialog.exec()
