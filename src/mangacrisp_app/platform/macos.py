from __future__ import annotations

import subprocess
from collections.abc import Callable, Mapping
from functools import cache
from pathlib import Path

from mangacrisp_app.platform.common import ApplicationDirectories

CAPTURE_SOUND = Path(
    "/System/Library/Components/CoreAudio.component/Contents/SharedSupport/"
    "SystemSounds/system/Shutter.aif"
)


@cache
def _workspace_motion_preference() -> Callable[[], bool]:
    """Bind the read-only NSWorkspace accessibility property once per process."""
    import ctypes

    ctypes.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit")
    objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
    pointer = ctypes.c_void_p
    for resolve in (objc.objc_getClass, objc.sel_registerName):
        resolve.argtypes = [ctypes.c_char_p]
        resolve.restype = pointer
    send_object = ctypes.CFUNCTYPE(pointer, pointer, pointer)(("objc_msgSend", objc))
    send_bool = ctypes.CFUNCTYPE(ctypes.c_bool, pointer, pointer)(("objc_msgSend", objc))
    workspace = send_object(
        objc.objc_getClass(b"NSWorkspace"), objc.sel_registerName(b"sharedWorkspace")
    )
    if not workspace:
        raise RuntimeError("NSWorkspace is unavailable")
    selector = objc.sel_registerName(b"accessibilityDisplayShouldReduceMotion")
    return lambda: send_bool(workspace, selector)


def reduce_motion_enabled() -> bool:
    try:
        return _workspace_motion_preference()()
    except (AttributeError, OSError, RuntimeError):
        return True


def application_directories(
    app_name: str,
    legacy_app_name: str,
    *,
    home: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> ApplicationDirectories:
    del environ
    user_home = home or Path.home()
    return ApplicationDirectories(
        app_support_dir=user_home / "Library" / "Application Support" / app_name,
        cache_dir=user_home / "Library" / "Caches" / app_name,
        default_library_dir=user_home / f"{app_name} Library",
        legacy_app_support_dir=user_home / "Library" / "Application Support" / legacy_app_name,
        legacy_cache_dir=user_home / "Library" / "Caches" / legacy_app_name,
        legacy_default_library_dir=user_home / f"{legacy_app_name} Library",
    )


def open_directory(path: Path) -> None:
    subprocess.Popen(["open", str(path)])


def play_capture_sound() -> None:
    if not CAPTURE_SOUND.is_file():
        return
    subprocess.Popen(
        ["/usr/bin/afplay", str(CAPTURE_SOUND)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def subprocess_window_kwargs() -> dict[str, int]:
    return {}


def engine_executable_names(base_name: str) -> tuple[str, ...]:
    return (base_name,)


def bundled_archive_tool_candidates() -> tuple[Path, ...]:
    return ()
