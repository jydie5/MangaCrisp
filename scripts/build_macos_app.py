from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import plistlib
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from fetch_realcugan import ensure_realcugan, fetch_license_files, write_provenance

ROOT_DIR = Path(__file__).resolve().parents[1]
ENTRYPOINT = ROOT_DIR / "src" / "mangacrisp_app" / "main.py"
DIST_APP = ROOT_DIR / "dist" / "MangaCrisp.app"
APP_ICON_SOURCE = ROOT_DIR / "assets" / "mangacrisp-app-icon.png"
APP_ICON = ROOT_DIR / "build" / "MangaCrisp.icns"
BUNDLE_IDENTIFIER = "com.jydie5.mangacrisp"
ADHOC_DESIGNATED_REQUIREMENT = f'=designated => identifier "{BUNDLE_IDENTIFIER}"'
APP_VERSION = "0.7.1"
LICENSES_DIR = ROOT_DIR / "build" / "licenses"
RUNTIME_DISTRIBUTIONS = (
    "PyInstaller",
    "setuptools",
    "packaging",
    "Pillow",
    "py7zr",
    "backports-zstd",
    "brotli",
    "inflate64",
    "multivolumefile",
    "psutil",
    "pybcj",
    "pycryptodomex",
    "pyppmd",
    "texttable",
    "rarfile",
    "pypdfium2",
)

ICONSET_FILES = {
    "icon_16x16.png": 16,
    "icon_16x16@2x.png": 32,
    "icon_32x32.png": 32,
    "icon_32x32@2x.png": 64,
    "icon_128x128.png": 128,
    "icon_128x128@2x.png": 256,
    "icon_256x256.png": 256,
    "icon_256x256@2x.png": 512,
    "icon_512x512.png": 512,
    "icon_512x512@2x.png": 1024,
}


def build_app_icon() -> Path:
    if not APP_ICON_SOURCE.is_file():
        raise RuntimeError(f"app icon source was not found: {APP_ICON_SOURCE}")
    iconset_dir = ROOT_DIR / "build" / "MangaCrisp.iconset"
    iconset_dir.mkdir(parents=True, exist_ok=True)
    for filename, size in ICONSET_FILES.items():
        subprocess.run(
            [
                "sips",
                "-z",
                str(size),
                str(size),
                str(APP_ICON_SOURCE),
                "--out",
                str(iconset_dir / filename),
            ],
            check=True,
            capture_output=True,
        )
    subprocess.run(
        ["iconutil", "-c", "icns", str(iconset_dir), "-o", str(APP_ICON)],
        check=True,
    )
    return APP_ICON


def copy_runtime_license_files(destination: Path, *, fast: bool = False) -> int:
    copied = 0
    packages = RUNTIME_DISTRIBUTIONS
    if fast:
        packages += ("numpy", "opencv-python-headless")
        lock = tomllib.loads((ROOT_DIR / "uv.lock").read_text(encoding="utf-8"))
        releases = {}
        for name in ("numpy", "opencv-python-headless"):
            version = importlib.metadata.version(name)
            package = next((p for p in lock["package"] if p["name"] == name and p["version"] == version), None)
            if not package:
                raise RuntimeError(f"{name} {version} is not pinned in uv.lock")
            wheel_metadata = importlib.metadata.distribution(name).read_text("WHEEL") or ""
            tags = [line.removeprefix("Tag: ") for line in wheel_metadata.splitlines()
                    if line.startswith("Tag: ") and "macosx" in line]
            wheels = [w for w in package["wheels"]
                      if any(w["url"].endswith(f"-{tag}.whl") for tag in tags)]
            if not wheels or not all(w["hash"].startswith("sha256:") for w in wheels):
                raise RuntimeError(f"No pinned macOS wheel for {name}")
            releases[name] = {"version": version, "macos_wheels": wheels}
        (destination / "OpenCV-provenance.json").write_text(json.dumps(releases, indent=2) + "\n", encoding="utf-8")
    for package_name in packages:
        distribution = importlib.metadata.distribution(package_name)
        license_paths = [
            path
            for path in distribution.files or []
            if any(part in str(path).lower() for part in ("license", "copying", "notice"))
            and path.suffix.lower() != ".xml"
        ]
        if not license_paths:
            raise RuntimeError(f"no license file found for runtime dependency: {package_name}")
        for index, relative_path in enumerate(license_paths, start=1):
            source = Path(distribution.locate_file(relative_path))
            suffix = "" if len(license_paths) == 1 else f"-{index}"
            filename = f"Python-{package_name}-{distribution.version}{suffix}-{source.name}"
            shutil.copy2(source, destination / filename)
            copied += 1

    python_license = Path(sys.base_prefix) / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "LICENSE.txt"
    if not python_license.is_file():
        raise RuntimeError(f"Python runtime license was not found: {python_license}")
    shutil.copy2(python_license, destination / f"Python-{platform.python_version()}-LICENSE.txt")
    return copied + 1


def write_qt_source_notice(destination: Path) -> None:
    pyside_version = importlib.metadata.version("PySide6")
    notice = destination / "Qt-PySide6-source-and-relinking.txt"
    notice.write_text(
        "MangaCrisp uses PySide6 and Qt under the LGPL v3 option.\n\n"
        f"Bundled PySide6 version: {pyside_version}\n"
        f"PySide6 source: https://github.com/qtproject/pyside-pyside-setup/tree/v{pyside_version}\n"
        f"Qt source: https://github.com/qt/qtbase/tree/v{pyside_version}\n"
        "MangaCrisp application source: https://github.com/jydie5/MangaCrisp\n\n"
        "The dynamically linked Qt frameworks are stored below:\n"
        "MangaCrisp.app/Contents/Frameworks/PySide6/Qt/lib/\n\n"
        "You may replace compatible Qt/PySide6 libraries for relinking and then apply your own\n"
        "ad-hoc signature with: codesign --force --deep --sign - MangaCrisp.app\n"
        "The complete LGPL v3 text is included as Qt-PySide6-LGPL-3.0-only.txt.\n",
        encoding="utf-8",
    )


def prepare_license_files(engine_dir: Path | None, *, fast: bool = False) -> Path | None:
    shutil.rmtree(LICENSES_DIR, ignore_errors=True)
    LICENSES_DIR.mkdir(parents=True, exist_ok=True)
    copied = 0
    project_license = ROOT_DIR / "LICENSE"
    if project_license.exists():
        shutil.copy2(project_license, LICENSES_DIR / "MangaCrisp-MIT.txt")
        copied += 1
    third_party_notices = ROOT_DIR / "THIRD_PARTY_NOTICES.md"
    if third_party_notices.exists():
        shutil.copy2(third_party_notices, LICENSES_DIR / "THIRD_PARTY_NOTICES.md")
        copied += 1
    copied += copy_runtime_license_files(LICENSES_DIR, fast=fast)
    copied += len(fetch_license_files(LICENSES_DIR))
    write_qt_source_notice(LICENSES_DIR)
    copied += 1
    if engine_dir is not None:
        shutil.copy2(engine_dir / "LICENSE", LICENSES_DIR / "realcugan-ncnn-vulkan-MIT.txt")
        shutil.copy2(engine_dir / "README.md", LICENSES_DIR / "realcugan-ncnn-vulkan-README.md")
        copied += 2
        write_provenance(LICENSES_DIR, engine_dir)
        copied += 1
    notice = LICENSES_DIR / "README.txt"
    notice.write_text(
        "MangaCrisp third-party notices.\n\n"
        "Standalone builds bundle the pinned official realcugan-ncnn-vulkan macOS package.\n"
        "Keep every file in this directory with redistributed app bundles.\n"
        "Without a bundled engine, set MANGACRISP_REALCUGAN_PATH to a local realcugan-ncnn-vulkan executable.\n",
        encoding="utf-8",
    )
    copied += 1
    return LICENSES_DIR if copied else None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a local MangaCrisp.app bundle.")
    parser.add_argument(
        "--bundle-engine",
        action="store_true",
        help="download, verify, and bundle the pinned official Real-CUGAN macOS package",
    )
    parser.add_argument("--with-opencv", action="store_true", help="include the locked OpenCV 2x fast filter")
    parser.add_argument("--with-voice", action="store_true", help="compile the on-device voice paging bridge")
    return parser.parse_args()


def build_voice_bridge() -> None:
    output = DIST_APP / "Contents" / "Frameworks" / "ReaderVoice.dylib"
    subprocess.run(
        ["xcrun", "--sdk", "macosx", "swiftc", "-O", "-parse-as-library", "-emit-library",
         "-target", f"{platform.machine()}-apple-macosx13.0", "-module-name", "ReaderVoice", "-framework", "AVFoundation", "-framework", "Speech",
         "-Xlinker", "-install_name", "-Xlinker", "@rpath/ReaderVoice.dylib",
         str(ROOT_DIR / "packaging" / "macos" / "ReaderVoice.swift"), "-o", str(output)],
        cwd=ROOT_DIR, check=True,
    )


def set_bundle_version(*, voice: bool = False) -> None:
    info_path = DIST_APP / "Contents" / "Info.plist"
    with info_path.open("rb") as file:
        info = plistlib.load(file)
    info["CFBundleShortVersionString"] = APP_VERSION
    info["CFBundleVersion"] = APP_VERSION
    if voice:
        info["NSMicrophoneUsageDescription"] = "音声ページ送りの間だけマイクを使います。録音は保存しません。"
        info["NSSpeechRecognitionUsageDescription"] = "次へ・戻るなどの言葉をこのMacの中だけで認識します。"
    with info_path.open("wb") as file:
        plistlib.dump(info, file)
    subprocess.run(
        ["codesign", "--force", "--deep", "--sign", "-", str(DIST_APP)],
        cwd=ROOT_DIR,
        check=True,
    )
    subprocess.run(
        [
            "codesign",
            "--force",
            "--sign",
            "-",
            "--requirements",
            ADHOC_DESIGNATED_REQUIREMENT,
            str(DIST_APP),
        ],
        cwd=ROOT_DIR,
        check=True,
    )


def main() -> None:
    args = parse_args()
    if platform.system() != "Darwin":
        raise SystemExit("macOS .app builds must run on macOS.")
    if not ENTRYPOINT.exists():
        raise SystemExit(f"missing entrypoint: {ENTRYPOINT}")
    shutil.rmtree(ROOT_DIR / "build", ignore_errors=True)
    shutil.rmtree(DIST_APP, ignore_errors=True)
    app_icon = build_app_icon()
    engine_dir = ensure_realcugan(ROOT_DIR / "build" / "vendor") if args.bundle_engine else None
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--icon",
        str(app_icon),
        "--name",
        "MangaCrisp",
        "--osx-bundle-identifier",
        BUNDLE_IDENTIFIER,
        "--hidden-import",
        "mangacrisp_app.bookshelf",
        "--collect-data",
        "mangacrisp_app",
        "--hidden-import",
        "mangacrisp_app.library",
        "--hidden-import",
        "mangacrisp_app.page_provider",
        "--hidden-import",
        "mangacrisp_app.diagnostics",
        "--hidden-import",
        "mangacrisp_app.capture_window",
        "--hidden-import",
        "mangacrisp_app.region_selector",
        "--hidden-import",
        "mangacrisp_app.platform.capture_macos",
        "--hidden-import",
        "pypdfium2",
        "--hidden-import",
        "pypdfium2.raw",
        "--hidden-import",
        "PySide6.QtCore",
        "--hidden-import",
        "PySide6.QtGui",
        "--hidden-import",
        "PySide6.QtWidgets",
        *(["--hidden-import", "cv2", "--hidden-import", "numpy"] if args.with_opencv else
          ["--exclude-module", "numpy", "--exclude-module", "cv2"]),
        str(ENTRYPOINT),
    ]
    licenses_dir = prepare_license_files(engine_dir, fast=args.with_opencv)
    if licenses_dir is not None:
        command[4:4] = ["--add-data", f"{licenses_dir}:licenses"]
    if engine_dir is not None:
        command[4:4] = ["--add-data", f"{engine_dir}:engines/{engine_dir.name}"]
    subprocess.run(command, cwd=ROOT_DIR, check=True)
    if not DIST_APP.exists():
        raise SystemExit(f"app build did not create {DIST_APP}")
    if args.with_voice:
        build_voice_bridge()
    set_bundle_version(voice=args.with_voice)
    print(f"built: {DIST_APP}")


if __name__ == "__main__":
    main()
