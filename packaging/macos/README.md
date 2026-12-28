# macOS reader build

Use the pinned development environment with the optional app and OpenCV dependencies. The normal CI smoke build can omit the two optional features. The local feature build uses the following commands from the repository root.

```sh
uv sync --locked --extra dev --extra app --extra opencv
uv run --no-sync python scripts/build_macos_app.py --bundle-engine --with-opencv --with-voice
uv run --no-sync python scripts/audit_distribution.py
codesign --verify --deep --strict dist/MangaCrisp.app
```

The voice bridge is project source compiled with the macOS SDK. The app only loads it when the user enables voice paging. Speech and microphone permission checks, on-device support, a visible stop control and stopping on deactivation are required. A build without the bridge does not show the control. Launch smoke tests must never access a microphone.

Use a temporary HOME for both PDF and CBZ checks. Check AI and OpenCV cache files separately, then verify the final app still launches after removing build products, PyInstaller's duplicate distribution directory and the temporary library. Preserve user files and the installed app. This local ad-hoc build is not notarized.

For the Apple Silicon beta targeting macOS 13, use Python 3.13 and the
macOS 11 arm64 NumPy wheel in `uv.lock`. Newer build hosts can select
the macOS 14 wheel by default. After syncing, install the compatible
locked wheel into the build environment and keep using `--no-sync`.

```sh
uv pip install --no-deps --reinstall "$(.venv/bin/python - <<'PY'
import tomllib
from pathlib import Path
packages = tomllib.loads(Path("uv.lock").read_text())["package"]
wheel = next(w for p in packages if p["name"] == "numpy" for w in p["wheels"]
             if w["url"].endswith("-cp313-cp313-macosx_11_0_arm64.whl"))
print(wheel["url"] + "#" + wheel["hash"].replace(":", "="))
PY
)"
```

Check the recorded wheel tags and hashes in `OpenCV-provenance.json` and
verify the NumPy, OpenCV and third-party notices in the extracted bundle.
Confirm the deployment targets of the native filter and the voice bridge
with `otool -l`. The voice bridge explicitly targets macOS 13.
