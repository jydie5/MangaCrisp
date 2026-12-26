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
