"""Optional in-bundle speech bridge. Importing this module never takes microphone access."""
from __future__ import annotations

import ctypes
import sys
from pathlib import Path


def bundled_voice_path() -> Path | None:
    if sys.platform != "darwin" or not getattr(sys, "frozen", False):
        return None
    path = Path(sys.executable).resolve().parents[1] / "Frameworks" / "ReaderVoice.dylib"
    return path if path.is_file() else None


class VoiceBridge:
    def __init__(self) -> None:
        path = bundled_voice_path()
        if path is None:
            raise OSError("Speech is not included in this build")
        self.lib = ctypes.CDLL(str(path))
        self.lib.mc_voice_start.argtypes = [ctypes.c_char_p] * 3
        self.lib.mc_voice_start.restype = ctypes.c_int32
        self.lib.mc_voice_stop.argtypes = []
        self.lib.mc_voice_stop.restype = None
        self.lib.mc_voice_poll.argtypes = []
        self.lib.mc_voice_poll.restype = ctypes.c_int32

    def start(self, locale: str, forward: str, previous: str) -> int:
        return self.lib.mc_voice_start(locale.encode(), forward.encode(), previous.encode())

    def stop(self) -> None:
        self.lib.mc_voice_stop()

    def poll(self) -> int:
        return self.lib.mc_voice_poll()
