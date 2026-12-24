"""Exercise 7z failures without requiring system tools on every CI runner."""

import os
from pathlib import Path
from types import SimpleNamespace

import py7zr
import pytest
from PIL import Image

from mangacrisp_app import archive_utils as archives


def test_corrupt_7z_without_external_tools_keeps_cause(tmp_path, monkeypatch):
    source = tmp_path / "bad.7z"
    source.write_bytes(b"not an archive")
    monkeypatch.setattr(archives, "external_archive_tool", lambda *names: None)
    monkeypatch.setattr(archives.shutil, "which", lambda name: None)
    with pytest.raises(
        RuntimeError, match="no usable external archive lister"
    ) as error:
        archives.extract_7z_images(source, tmp_path / "out")
    assert isinstance(error.value.__cause__, py7zr.exceptions.Bad7zFile)
    assert list(tmp_path.iterdir()) == [source]


@pytest.mark.parametrize("name", ["../invalid.png", "C:/invalid.png", "../notes.txt"])
def test_external_listing_rejected_before_extraction(tmp_path, monkeypatch, name):
    monkeypatch.setattr(archives, "external_archive_tool", lambda *names: "fake")

    def listing(command, **kwargs):
        assert command[1:3] == ["l", "-slt"]
        return SimpleNamespace(
            returncode=0, stdout=f"----------\nPath = {name}\nSize = 10\n"
        )

    monkeypatch.setattr(archives.subprocess, "run", listing)
    with pytest.raises(RuntimeError, match="unsafe archive member"):
        archives.extract_external_archive_images(
            tmp_path / "sample.7z", tmp_path / "out"
        )
    assert not list(tmp_path.iterdir())


@pytest.mark.skipif(
    not os.getenv("MANGACRISP_ARCHIVE_TOOL_PATH"), reason="requires pinned 7-Zip"
)
def test_external_7zip_roundtrip_and_corruption(tmp_path):
    assert Path(os.environ["MANGACRISP_ARCHIVE_TOOL_PATH"]).is_file()
    page = tmp_path / "source.png"
    Image.new("RGB", (32, 48), (49, 120, 222)).save(page)
    source = tmp_path / "sample.7z"
    with py7zr.SevenZipFile(source, "w") as archive:
        archive.write(page, arcname="Part 1/page.png")
    destination = tmp_path / "out"
    pages = archives.extract_external_archive_images(source, destination)
    assert pages == [destination / "Part 1" / "page.png"]
    assert pages[0].read_bytes() == page.read_bytes()
    source.write_bytes(b"truncated")
    with pytest.raises(RuntimeError):
        archives.extract_external_archive_images(source, destination)
    assert pages[0].read_bytes() == page.read_bytes()
    assert not list(tmp_path.glob("mangacrisp_extract_*"))
