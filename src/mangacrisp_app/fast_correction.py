"""Optional 2x reader filter shared with the phone's OpenCV recipe."""
from __future__ import annotations

import importlib.util
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps

from mangacrisp_app.engine_utils import EngineRunResult

FAST_KEY = "scale2_opencv_bilateral_lanczos_v1"
MAX_SOURCE_PIXELS = 6 * 1024 * 1024


def available() -> bool:
    # Avoid loading OpenCV on startup, in the GUI thread or on builds without it.
    return all(importlib.util.find_spec(name) is not None for name in ("cv2", "numpy"))


def run_fast(source: Path, output: Path) -> EngineRunResult:
    start = time.perf_counter()
    import cv2
    import numpy as np

    with Image.open(source) as original:
        if original.width * original.height > MAX_SOURCE_PIXELS:
            raise ValueError("Fast filter input exceeds the pixel limit")
        oriented = ImageOps.exif_transpose(original)
        alpha = oriented.convert("RGBA").getchannel("A") if ("A" in oriented.getbands() or "transparency" in oriented.info) else None
        rgb = np.asarray(oriented.convert("RGB"))
    # Keep a single correction job from occupying all UI/decoder cores.
    cv2.setNumThreads(2)
    smooth = cv2.bilateralFilter(rgb, 5, 22, 2)
    base = cv2.resize(smooth, None, fx=2, fy=2, interpolation=cv2.INTER_LANCZOS4)
    blurred = cv2.GaussianBlur(base, (0, 0), 1.25)
    frame = Image.fromarray(cv2.addWeighted(base, 1.42, blurred, -0.42, 0))
    if alpha is not None:
        frame.putalpha(alpha.resize(frame.size, Image.Resampling.BILINEAR))
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as staging:
        path = Path(staging) / "page.png"
        frame.save(path, compress_level=2)
        path.replace(output)
    return EngineRunResult("opencv", "in-process", str(source), str(output), 0,
                           time.perf_counter() - start, "", True, output.stat().st_size)
