"""Synthetic vertical-reader workload. Optional psutil supplies sampled RSS."""

import argparse
import os
import tempfile
import time
from pathlib import Path

try:
    import psutil
except ImportError:
    psutil = None

from PIL import Image
from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtWidgets import QApplication

from mangacrisp_app.quality_settings import save_reader_shortcuts
from mangacrisp_app.viewer import SpreadWindow


def wait(ms):
    # Run the Qt event loop normally so Python workers can acquire the GIL.
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=600)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error("duration must be positive")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ.pop("MANGACRISP_VERTICAL_READER", None)
    print("seconds jumps [labels pending cache_MiB rss_MiB] [sampled maxima]")
    if psutil is None:
        print(
            "RSS unavailable (-1); install psutil in the benchmark environment to measure it."
        )
    app = QApplication([])
    proc = psutil.Process() if psutil else None
    with tempfile.TemporaryDirectory(prefix="vertical-check-") as d:
        root = Path(d)
        pages = []
        for n in range(83):
            path = root / f"{n}.png"
            Image.new("RGB", (360, 240 + 127 * (n % 7)), (n, 120, 190)).save(path)
            pages.append(path)
        path = root / "settings.json"
        save_reader_shortcuts(path, {"original": "J", "settings": "Shift+R"})
        reader = SpreadWindow(
            (pages * 121)[:10000], "stress", auto_prefetch=False, settings_path=path
        )
        reader.resize(920, 720)
        reader.show()
        wait(60)
        reader.set_page_layout("vertical")
        area = reader.vertical_reader
        peak = [0, 0, 0, -1]
        rendered = 0
        start = time.monotonic()
        n = 0
        while time.monotonic() - start < args.seconds:
            reader.jump_to_page(1 + (n * 137) % 10000)
            assert reader.index == (n * 137) % 10000, (reader.index, n)
            if n % 30 == 0:
                if not reader.handle_navigation_key(Qt.Key_J):
                    raise RuntimeError("Original comparison shortcut not handled")
                reader.resize(920 + n % 89, 720)
            if n % 60 == 0:
                reader.handle_navigation_key(Qt.Key_R, Qt.ShiftModifier)
            area.verticalScrollBar().setValue(area.verticalScrollBar().value() + 28)
            wait(180)
            rendered += int(not area.labels[reader.index].pixmap().isNull())
            sample = [
                len(area.labels),
                len(reader.pending_display_renders),
                reader.display_pixmap_cache.total_bytes // 1048576,
                proc.memory_info().rss // 1048576 if proc else -1,
            ]
            peak = [max(a, b) for a, b in zip(peak, sample)]
            if (n + 1) % 120 == 0:
                print(round(time.monotonic() - start), n + 1, sample, peak, flush=True)
            n += 1
        deadline = time.monotonic() + 5
        while area.labels[reader.index].pixmap().isNull():
            if time.monotonic() >= deadline:
                raise RuntimeError("Final page did not render")
            wait(20)
        print("Nonempty current page at sample time:", rendered, "/", n)
        print("final", round(time.monotonic() - start), n, sample, peak, flush=True)
        reader.close()
        app.processEvents()


if __name__ == "__main__":
    main()
