import errno
import io
import sys
from types import SimpleNamespace
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from mangacrisp_app.archive_utils import (
    ArchiveImageMember,
    archive_member_output_path,
    copy_stream_limited,
    list_zip_image_members,
    validate_archive_members,
    validate_extracted_tree,
)
from mangacrisp_app.page_provider import open_pages_for_viewer
from mangacrisp_app import archive_utils


def test_7z_rejects_unsafe_listing_before_extraction(tmp_path, monkeypatch):
    from contextlib import nullcontext

    entry = SimpleNamespace(filename="../invalid.txt", is_directory=False)
    archive = SimpleNamespace(list=lambda: [entry])
    fake = SimpleNamespace(SevenZipFile=lambda *a, **kw: nullcontext(archive))
    monkeypatch.setitem(sys.modules, "py7zr", fake)
    monkeypatch.setattr(archive_utils, "extract_external_archive_images",
                        lambda *a, **kw: pytest.fail("validation must not fall back"))
    with pytest.raises(RuntimeError, match="unsafe archive member"):
        archive_utils.extract_7z_images(tmp_path / "sample.7z", tmp_path)


@pytest.mark.parametrize("failure", ["exit", "spawn", "oversized"])
def test_external_failure_discards_staging_and_preserves_destination(tmp_path, monkeypatch, failure):
    destination = tmp_path / "existing"
    destination.mkdir()
    original = destination / "page.png"
    original.write_bytes(b"original")
    monkeypatch.setattr(archive_utils, "list_external_archive_members", lambda *a, **kw: [])
    monkeypatch.setattr(archive_utils, "external_archive_extract_command",
                        lambda source, stage: ["fake", stage])
    monkeypatch.setattr(archive_utils, "MAX_ARCHIVE_SINGLE_FILE_BYTES", 2)

    def run(command, **kwargs):
        (command[1] / "page.png").write_bytes(b"partial")
        if failure == "spawn":
            raise OSError("unavailable")
        return SimpleNamespace(returncode=int(failure == "exit"), stderr="failed", stdout="")

    monkeypatch.setattr(archive_utils.subprocess, "run", run)
    with pytest.raises(OSError if failure == "spawn" else RuntimeError):
        archive_utils.extract_external_archive_images(tmp_path / "sample.rar", destination)
    assert original.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [destination]


def test_archive_member_path_rejects_traversal_and_absolute_paths(tmp_path: Path) -> None:
    assert archive_member_output_path(tmp_path, "../page.png") is None
    assert archive_member_output_path(tmp_path, "/tmp/page.png") is None
    assert archive_member_output_path(tmp_path, "C:\\temp\\page.png") is None
    assert archive_member_output_path(tmp_path, "pages/001.png") == tmp_path / "pages" / "001.png"


def test_zip_listing_rejects_unsafe_image_name(tmp_path: Path) -> None:
    archive_path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("../outside.png", b"not-an-image")

    with pytest.raises(RuntimeError, match="unsafe archive member path"):
        list_zip_image_members(archive_path)

    with pytest.raises(RuntimeError, match="unsafe archive member path"):
        open_pages_for_viewer(archive_path)


def test_archive_member_limits_reject_large_or_extreme_entries() -> None:
    with pytest.raises(RuntimeError, match="too large"):
        validate_archive_members([ArchiveImageMember("page.png", 600 * 1024 * 1024, 1000)])
    with pytest.raises(RuntimeError, match="compression ratio"):
        validate_archive_members([ArchiveImageMember("page.png", 10_000_000, 1)])


def test_copy_stream_stops_after_limit() -> None:
    with pytest.raises(RuntimeError, match="safety limit"):
        copy_stream_limited(io.BytesIO(b"123456"), io.BytesIO(), max_bytes=5)


def test_extracted_tree_rejects_symbolic_links(tmp_path: Path) -> None:
    source = tmp_path / "source.png"
    Image.new("RGB", (8, 8), "red").save(source)
    link = tmp_path / "linked.png"
    try:
        link.symlink_to(source)
    except OSError as exc:
        permission_denied = exc.errno in {errno.EACCES, errno.EPERM}
        windows_privilege_missing = getattr(exc, "winerror", None) == 1314
        if permission_denied or windows_privilege_missing:
            pytest.skip("symlink creation is unavailable for this test account")
        raise

    with pytest.raises(RuntimeError, match="symbolic link"):
        validate_extracted_tree(tmp_path)
