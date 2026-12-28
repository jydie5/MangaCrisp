# Windows development handover

## Windows Preview b0.11 (2026-12-28)

[Published preview](https://github.com/jydie5/MangaCrisp/releases/tag/windows-preview-0.7.1b0.11)
from the main tree at 61db0ea ([verification and SHA-256](../releases/windows-preview-0.7.1b0.11.md)).
All four downloaded assets matched the local CI artifacts and GitHub digests.
Windows desktop EXE: Natural completed 7/7 color demo pages, a drag advanced
to pages 2–3 and a restart restored the spread and Page curl setting.
A separate 148 MiB synthetic CBZ test materialized only four distinct pages
across six requests with the source offline. Live network shares were not tested.

The verified 380-file app was moved into place, retaining the previous app
for rollback. Recursive cleanup was blocked by local policy (0 bytes reclaimed;
294,290,793 bytes of CI, download and isolated demo data remain under build/windows).
The installed EXE passed its isolated startup smoke test. Repeat after cleanup.
Open: clean account, Intel and AMD GPUs. No Mac Fast mode or voice control.

See also the [automatic resume handover (日本語)](auto-resume-platform-handover.ja.md).

## Windows Preview b0.10 (2026-12-24)

[Windows Preview b0.10](https://github.com/jydie5/MangaCrisp/releases/tag/windows-preview-0.7.1b0.10)
was published from main 188c53d by [Windows CI](https://github.com/jydie5/MangaCrisp/actions/runs/51486973401).
The automated build, distribution audit and extracted ZIP startup passed.
All four downloaded files matched their GitHub API digests. The 110,318,997-byte
ZIP also matched the checksum file and manifest. Its SHA-256 is
`8d6cb31c877cfb4f88f3b47cd4221f8ff7e788f8ed50ce6f688f34441666406f`.
Removed verification copies and temporary notes (110,326,304 bytes).
The local build below passed isolated installed startup again after cleanup.
Manual acceptance, clean-account and Intel/AMD checks remain open.

## Windows local automatic resume build (2026-12-24)

Built and installed main 188c53d on Windows x64 build 26340, Python 3.13.6,
PySide6 6.11.1, RTX 2070 SUPER, 96 DPI (100% on the test window).
Qt offscreen suite passed with 511 tests, 9 skips and 12 subtests passed.
The 380-file preview passed the distribution audit and sanitized ZIP startup.
Local ZIP SHA-256 is
`91a9ecdd80822f39ddf38b2c3206dc867468c195ce8f98d42e302788368f85cb`.

The extracted executable and the installed copy after cleanup both passed
automated native checks with a disposable image folder. First launch opened
the shelf. A seeded book reopened twice across normal window closes.
`--bookshelf` skipped resume without disabling it. Moving the folder returned
to the shelf and cleared the saved ID. Page and vertical offsets were covered
by the shared tests. Manual checks were waived. Separate clean-account,
Intel and AMD checks remain open.

Removed the build tree, extracted source, duplicate app and test profile,
reclaiming 319,863,394 bytes. Kept the previous installation for rollback
and retained the preview ZIP, checksum, manifest, audit and logs.

## Windows Preview b0.9 (2026-12-12)

[Release details](../releases/windows-preview-0.7.1b0.9.md) · PR #95.
Tag `windows-preview-0.7.1b0.9` points to main 4f6f38f. Verified all four
release digests, re-downloaded the public ZIP and checksum and compared them
to CI. After installation, removed both local ZIP/checksum pairs (220,629,128
bytes). The installed executable passed isolated startup after cleanup.
Preserved the b0.8 rollback folder and existing user data.

Windows local Qt offscreen suite with Vertical available, and again with
`MANGACRISP_VERTICAL_READER=0`: 503 passed, 9 skipped and 12 subtests passed
in each configuration. See the [ten-minute navigation workload](vertical-reader.md#synthetic-workload--合成画像の測定)
for sampling limits. No manual acceptance has been performed for b0.9.

### Deferred visual checks / 後日の確認

1. Open a sample book, press P, choose Vertical. Drag, zoom with Ctrl + wheel,
   compare with O and reopen midway down a page. Switch to Spread and Single.
   縦読みで拡大縮小・原画比較・ページ途中の再開を確認し、見開き・単ページへ戻す。
2. Open Reader shortcuts, assign J to comparison and Shift+R to settings,
   check the help and badges, then restore defaults and save.
   キー変更・競合・既定への復元を試す。日本語入力中の誤作動も確認する。
3. Use disposable external image folders only. Move one, recheck locations,
   cancel relinking once, then confirm the new path and check bookmarks.
   テスト用フォルダーで保存先変更としおり保持、重複候補の表示を確認する。
4. Check native high-DPI interactions, fullscreen, page turns and GPU demo.
   実モニターの高DPI、全画面、ページ送り、GPU補正を確認する。

Intel/AMD and separate clean-account evidence remain open. Mac and Linux
downloads are unchanged; use the same checklist on native builds.

## Windows Preview b0.8 (2026-12-11)

[Published ZIP and provenance](../releases/windows-preview-0.7.1b0.8.md):
Windows x64, main 5922c96. Local suite: 452 passed, 9 skipped, 12 subtests passed.
Distribution audit, isolated ZIP startup and native bookshelf startup passed.
The downloaded release matched the CI SHA-256. Removed the duplicate verification
ZIP and checksum (110,279,250 bytes); retained the pending visual-check profile
and candidate plus the previous installation for rollback. The updated installed
app passed isolated startup after cleanup.

Still unverified: [visual acceptance checklist](page-turn-platform-handover.ja.md#windows)
(all effects, rapid navigation, original comparison, directions, fullscreen,
DPI and GPU demo), separate account and Intel/AMD evidence. Do not infer
Windows visual acceptance from the Mac results.

This document is the starting point for continuing MangaCrisp on a Windows PC.
The Windows version must preserve the completed macOS product behavior rather
than become a separate implementation.

## macOS beta 0.7.1b0.5 release checkpoint (2026-10-25)

The user accepted the Apple Silicon macOS candidate for release. A new
[`macos-beta-0.7.1b0.5`](../releases/macos-beta-0.7.1b0.5.md) tag/release is
published from main `b062dda`; do not treat this publication as a
Windows release or as a substitute for Windows evidence. Its shared runtime is
the same `7605b64` reading-records checkpoint plus release documentation:
reading-status filters and bulk actions, same-library record backup/restore,
bookmark labels/notes, reimport-history preservation, and the declarative
reader shortcut registry are included. Comic EPUB remains unconnected and is
not a reading feature.

The macOS source suite recorded **414 passed, 8 skipped, and 12 subtests
passed**. On the target Mac, the packaged candidate passed ad-hoc signing,
startup and color-PDF smoke checks; real-GPU color correction; and actual-app
navigation, overview, Help (`H`) and fullscreen (`F`) checks. Existing candidate
coverage also includes reading-status bulk actions, backup preview/cancel/restore,
bookmark-note editing, and same-ID reimport history preservation. This is
macOS-only evidence. Keep Windows Preview 0.7.1b0.7 unchanged, build any future
Windows package on Windows, and retain the Windows clean-account, Intel/AMD GPU,
high-DPI, keyboard-focus and `Ctrl`+wheel gates.

## Incoming macOS beta 0.7.1b0.4 checkpoint (2026-10-24)

The current Apple Silicon download is
[`macos-beta-0.7.1b0.4`](../releases/macos-beta-0.7.1b0.4.md). It introduces
shared bookshelf discovery, physical page jumps, bookmarks, per-book state
restoration, zoom/pan, page overview, and lazy processed-page lookup with
ZIP-page isolation. It does not introduce Comic EPUB reading.

Do not describe the existing Windows preview as containing these additions.
Before publishing a Windows update, merge the current `origin/main`, build on
Windows, and record the portable-package smoke result separately from source
tests. Use redistributable demo material and check high-DPI scaling, `Ctrl` +
wheel zoom, keyboard focus in inputs, drag-pan without page turns, `T` overview
open/select/cancel, and Intel/AMD/NVIDIA GPU behavior. The macOS suite result
of 367 passed / 8 skipped / 12 subtests and the general macOS user acceptance
are not Windows evidence.

The release remains ad-hoc signed and not notarized on macOS. Windows signing,
clean-account validation, and Intel/AMD engine-matched evidence remain separate
Windows release gates. See [next-features handover](next-features-handover.md)
and [shared UX handover](ux-maintenance-handover.md).

## Product baseline

The macOS beta is the behavioral reference:

- visual bookshelf and multi-archive drag and drop
- ZIP/CBZ, RAR/CBR, 7z/CB7, folders, and individual images
- lazy color-preserving PDF reading without extracting every page up front
- right-bound manga reading with a single cover and two-page spreads
- one-page alignment correction
- natural title and volume ordering
- continue to the next volume while retaining full screen
- translucent progress overlay
- original/enhanced comparison
- automatic Real-CUGAN processing around the reading position
- adaptive forward prefetch and a revolving backward cache
- simple quality modes and saved manual presets
- English and Japanese UI

Do not redesign these workflows during the first Windows port.

## Initial Windows target

- Windows 10 and Windows 11
- x86-64
- portable ZIP distribution
- no Python, uv, CUDA, or installer required by the end user
- `MangaCrisp.exe` launches by double-click
- bundled `realcugan-ncnn-vulkan.exe` and verified models
- Intel, AMD, and NVIDIA Vulkan-capable graphics
- immediate original-image viewing when enhancement is unavailable or behind
- optional CPU engine mode only after its user experience is measured

Windows on ARM, a native installer, file associations, CUDA-specific builds,
and automatic updates are later work.

## Historical Windows checkpoint (2026-07-27)

- Phase 1 source compatibility is implemented on Windows 11 x64; all 46 shared
  and platform tests pass.
- ZIP/CBZ and 7z/CB7 demo flows pass. The pinned 7-Zip 26.02 x64 backend is
  bundled for RAR/CBR and a RAR5 solid archive was extracted through the app's
  fallback path.
- A PyInstaller one-folder development baseline bundles the audited Zig-built
  Real-CUGAN engine, passes the distribution audit, packages as a portable ZIP,
  and starts after extraction from a separate directory.
- The extracted ZIP passes the sanitized-environment smoke test with Python,
  uv, and virtual-environment paths removed. A separate clean-account test is
  still required.
- PyInstaller remains the selected first-release packager after a measured
  pyside6-deploy/Nuitka comparison. See
  `docs/development/windows-packaging-comparison.md`.
- Original-image reading remains available without the AI engine.
- The fixed-recipe Real-CUGAN validation passes on the NVIDIA GeForce RTX 2070
  SUPER (2.216 seconds for the latest fixed demo run). The pinned Zig build
  imports no Microsoft VC/OpenMP or MinGW runtime DLL and bundles its complete
  notices and provenance. The path-sanitized source report is committed and
  revalidated by the distribution audit.
- The current development account passed interactive launch, bookshelf import,
  reader rendering, and original/enhanced comparison on 2026-07-27. This does
  not replace the separate clean-account gate.
- `.github/workflows/windows-preview.yml` rebuilds and audits the exact Windows
  package on GitHub Actions. It can publish a clearly marked prerelease only
  when the engine matches the committed NVIDIA evidence and no blockers other
  than Intel, AMD, and separate clean-account validation remain.

Remaining release work is Intel/AMD coverage and a clean-account test without
development tools. Reports are registered with their evidence SHA-256 and must
match the bundled engine. See
`docs/development/windows-release-validation.md`.

## Incoming main checkpoint: macOS v0.7.0-beta (2026-08-03)

`main` now contains the macOS `v0.7.0-beta` work merged by PR #16. The Windows
`0.6.0` Development Preview remains the latest verified Windows package. Do not
describe the following changes as Windows-supported until they pass on a real
Windows x64 machine and in the Windows portable package:

- lazy PDF page rendering through pinned `pypdfium2==5.12.1`
- managed PDF import that copies the original PDF and generates only its cover
- bounded PDF render-cache cleanup when a managed PDF is removed
- database schema versioning, pre-migration backup, and newer-schema rejection
- atomic staged imports
- archive path, member-count, expanded-size, per-item-size, and compression-ratio
  limits
- diagnostics copying without local paths or book names
- user-triggered cache clearing

### Required Windows sync branch

1. Update from `origin/main` and create `windows/pdf-v0.7`.
2. Run the complete source test suite before making Windows-specific changes.
3. Verify that the pinned `pypdfium2` Windows x64 wheel installs and that its
   PDFium DLL and nested license files are included by PyInstaller and the
   distribution audit.
4. Test direct PDF opening and managed bookshelf import with the redistributable
   color fixture only. Confirm that color survives both original and enhanced
   display paths.
5. Confirm that a 300-page PDF opens without eagerly rendering or storing all
   pages and that removing a managed PDF removes only its managed copy and
   render cache.
6. Re-run ZIP/RAR/7z import checks because archive safety rules changed in
   shared code.
7. Build the one-folder portable application, audit it, and run the extracted
   sanitized-environment smoke test.
8. Record the result in this document and in
   `docs/development/windows-release-validation.md` before publishing a new
   Windows preview.

Do not modify or replace the macOS `v0.7.0-beta` release assets from the Windows
branch. Windows artifacts must be built on Windows and published under their
own Windows preview tag.

### Windows v0.7 synchronization result (2026-08-03)

- `pypdfium2==5.12.1` installs from its Windows x64 wheel. PyInstaller bundles
  `_internal/pypdfium2_raw/pdfium.dll`; the Windows build now copies all 19
  nested pypdfium2/PDFium notices, and the distribution audit requires both
  the DLL and the notice set.
- The complete Windows source suite passes with `69 passed, 1 skipped`. The
  skipped test is the symbolic-link rejection setup on a Windows account that
  lacks symlink-creation privilege; the test still runs on accounts and
  platforms where a symlink can be created.
- A generated three-page color PDF opens directly in the packaged application.
  The red cover and green/blue spread remain in color in both original and
  Real-CUGAN-enhanced display paths; the packaged reader reported `processed
  3/3`.
- Automated tests verify managed PDF import creates only the cover, preserves
  the source when the managed copy is removed, and renders only three requested
  pages from a 300-page PDF.
- The rebuilt 0.7.0b0 portable ZIP passes the distribution audit with
  `baseline_ready=true` and the sanitized-environment extracted ZIP smoke test.
  Intel, AMD, and separate clean-account evidence remain the only preview
  blockers.

## Windows v0.7.1 capture synchronization (2026-08-13)

`main` now includes the macOS `v0.7.1-beta` sequential-capture and Single Page
reader work. The Windows synchronization branch is `windows/capture-v0.7.1`.

- Added a Windows fixed-region screen-capture backend using Qt's public screen
  capture API. It does not bypass black screens or capture protection.
- Added global capture and undo shortcuts through the public Windows
  `RegisterHotKey` API with no keyboard hook, process injection, or new runtime
  dependency.
- Enabled the Capture entry point on the Windows bookshelf and changed shared
  Dock-specific UI wording to app-icon wording.
- The Windows backend saves color RGBA images, preserves the common six-digit
  numbering and atomic session behavior, and produces the same CBZ/ZIP format
  as macOS.
- The complete Windows suite passes with `93 passed, 3 skipped`. Two skips are
  macOS-only capture integration tests; one is the existing optional Windows
  symlink-privilege setup.
- A real Windows message-loop check delivered capture and undo notifications
  through the registered global hotkeys.
- An end-to-end backend check captured two `160x120` RGBA frames, saved
  `000001.png` and `000002.png`, and packaged them in the expected CBZ order.
- The packaged application exposes the Capture controller with Windows
  displays, `Alt+C`/`Alt+Z` and alternative presets, and no permission prompt.
- The packaged reader was opened with the redistributable Pepper&Carrot demo;
  `V` switched between Spread and Single Page and kept original/enhanced
  comparison available.
- The 0.7.1b0 one-folder build and development-preview ZIP pass the distribution
  audit with `baseline_ready=true`. The final local candidate also passed the
  sanitized-environment ZIP smoke test; CI must repeat both checks on the merged
  commit before publishing.

The first external human check follows
`docs/testing/capture-human-check.windows.ja.md`. Intel, AMD, and a separate
clean Windows account remain stable-release gates, so 0.7.1b0 may only be
published as a clearly marked Windows Development Preview until those gates
pass.

## Windows v0.7.1 hotkey conflict fix (2026-08-14)

The first external check of `windows-preview-0.7.1b0.1` found that the default
undo shortcut, `Alt+Z`, could not be registered (`ERROR_HOTKEY_ALREADY_REGISTERED`,
Windows error 1409). On the validation PC, NVIDIA Overlay owned that shortcut;
the other MangaCrisp presets were available.

- The Windows default is now `Control+Alt+C` for capture and `Control+Alt+Z`
  for undo.
- `Alt+C` / `Alt+Z` remains an optional preset instead of being removed.
- `Control+Return` / `Control+Delete` remains the third preset.
- This change does not affect macOS shortcuts or shared capture/session behavior.
- Publish the fix under a new preview tag; never replace the 0.7.1b0.1 assets.

Repeat the external 10-page check with 0.7.1b0.2 before marking Windows capture
accepted.

## Windows v0.7.1 taskbar restore fix (2026-08-14)

The next 0.7.1b0.2 human-check attempt found that starting capture hid both the
bookshelf and capture controller. That behavior is recoverable from the macOS
Dock, but on Windows it removed the only taskbar entry and gave the appearance
that MangaCrisp had exited.

- Windows now hides the bookshelf and minimizes the active capture controller.
- The minimized controller remains in the taskbar and stays outside the capture region.
- Clicking the MangaCrisp taskbar icon restores the active controller so capture
  can be stopped, reviewed, or completed.
- macOS keeps the existing hidden-window and Dock restore behavior.

Repeat the external 10-page check with 0.7.1b0.3. Confirm taskbar restore before
recording the first page.

## Windows v0.7.1 two-key shortcut follow-up (2026-08-14)

The b0.3 taskbar recovery check passed, but the external tester found the
three-key `Control+Alt` defaults unnecessarily difficult compared with the
macOS two-key workflow.

- The Windows default is now `Alt+C` for capture and `Alt+U` for undo.
- `Alt+U` replaces the conflicting `Alt+Z`; `U` is mnemonic for Undo and was
  available through a real `RegisterHotKey` probe on the validation PC.
- `Control+Alt+C` / `Control+Alt+Z` and `Control+Return` / `Control+Delete`
  remain selectable fallbacks.
- The obsolete `Alt+C` / `Alt+Z` pair is no longer offered because NVIDIA
  Overlay owns `Alt+Z` on the validation PC.

Repeat the external 10-page capture and undo check with 0.7.1b0.4.

The external b0.4 check subsequently accepted the two-key controls. Treat
`Alt+C` / `Alt+U` as the current Windows capture baseline.

## Shared storage and sustainability checkpoint (2026-08-15)

PR #27 added shared cache hygiene, interrupted-import recovery, and the public
support strategy. PDF render and AI enhancement caches are each limited to
2 GiB and remove entries unused for more than 30 days while protecting active
reader files. Capture-session PNGs remain user-owned documents and are not
automatically deleted. The PR passed macOS CI and the complete Windows portable
build and audit. macOS continuation is documented in
`docs/development/macos-handover.md`.

## Windows catch-up after the Linux preview (2026-09-30)

The reviewed shared baseline is `f50daa2` (PR #41), which links Linux preview
`0.7.1b0.2`. Linux screen capture, global hotkeys, Vulkan diagnostics, and Linux
packaging use platform-specific adapters; Windows already has the corresponding
reader and capture workflows and does not need duplicate implementations.

At this historical 2026-09-30 checkpoint, the published Windows preview was
`windows-preview-0.7.1b0.4`. A new local
candidate includes the shared storage hygiene from PR #27 and the RAR fixes from
PR #40: fall back to bundled 7-Zip when `rarfile` can list but cannot decompress
an archive, and retain only the selected volume's pages during normalization.

Local packaging exposed a separate build-environment issue: PyInstaller picked
an unrelated tool's ICU DLL from inherited `PATH`. Its version-suffixed exports
did not match Qt's Windows ICU imports, so the packaged app could not load
`QtCore`, even though source startup passed. The Windows build now limits DLL
discovery to Windows system directories and the active Python runtime, and
removes inherited Python/Qt search-path overrides for the PyInstaller process.
The caller's environment and other platforms' build scripts are unchanged.

Verification on Windows x64:

- `130 passed, 9 skipped` in the complete source suite.
- Packaged-app smoke test and distribution audit pass (`baseline_ready=true`).
- The ZIP extracted to a temporary directory passes startup with only Windows
  system directories on `PATH`, without Python/uv/virtual-environment paths.
- The local candidate's archive/manifest build identifier is
  `0.7.1b0+win.sync.20260930`; the shared application version remains `0.7.1b0`.

Stop for a human check of startup, color reading/comparison, capture and undo,
and (when using multi-volume RARs) volume-specific page counts. This checkpoint
does not publish or replace a release asset. Intel/AMD GPU and separate
clean-account evidence remain the stable-release gates.

## Reader/bookshelf follow-up: PR #47 and #48 (2026-10-15)

Updated main with `git pull --ff-only origin main` to `b892536`, then created
`windows/corrected-flash-sync`. The local integration candidate also retains
the shared `core/managed-removal-errors` fix (PR #49), published separately
before the dependent Windows acceptance-document PR.

The local build identifier is `0.7.1b0+win.ux.20261015.2`, distinct from the
earlier UX candidate and then-public Windows b0.4. The full Windows suite passes
with 186 tests, 9 skips and 5 passing subtests. Distribution audit and
extracted-ZIP startup without development-tool paths pass.

Eight-item coverage and remaining manual checks are recorded in
`docs/testing/windows-ux-pr47-validation.ja.md`; the next preview's bilingual
draft is `docs/releases/windows-ux-20261015.2-candidate.md`. The user accepted
the local Windows candidate on 2026-10-15 ("問題なさそうです"); individual checklist
sign-offs were not reported. Intel/AMD and clean-account gates remain pending.
Source and documents are updated on GitHub, not the existing release ZIPs.
Linux Wayland/X11 is not verified from this Windows PC, and no Linux adapter
changes were made. Continue with [the Linux handover](linux-handover.md).

## Previous reader UI and correction-cache handover (2026-10-20)

The current PR #53/#54 release line is UI merge `35f2936` on current `main`
`d7bbf50`; its implementation checkpoints are `32d569e`, `1c1a8a6`,
`5320092`, `8fd3c81`, and `97dc06f`. The final reader has no persistent bottom
toolbar. A center click opens the translucent controls pane over the reader;
navigation, one-page movement, original/enhanced comparison, settings, layout,
fullscreen, bookshelf, and help remain available there. The shared details and
earlier platform checks are in the [reader/bookshelf UX handover](ux-maintenance-handover.md).

`H` (or `?`) opens `ShortcutHelpDialog`, a modal with a window-sized translucent
backdrop and centered help card. A left/right click outside the card dismisses
only on the matching release; a blank click inside the card does not dismiss it.
`Esc` closes the help dialog and is consumed by it, so it must not page-turn,
exit fullscreen, or close the reader. Focused spinboxes, combo boxes and their
popups retain arrow-key handling, and Space/Return on a focused button activates
that button without invoking reader navigation.

The pro enhancement path now uses synchronization gap 1 and versions its disk
key with `syncgap1` (for example,
`scale3_noise3_tile0_models-pro_syncgap1`, with `_tta` appended when enabled).
Legacy pro directories without this suffix are intentionally isolated from the
corrected path. The correction/cache lifecycle also uses stable PDF and ZIP
page identities, touches completed outputs once per reader session, prioritizes
visible work, rejects stale generations, and keeps the current desired/fallback
display keys protected within the bounded 18-entry display cache. This prevents
the corrected spread from flashing back to the original while late work arrives;
old pages may be evicted after navigation. The macOS verification run for this
candidate records **274 passed, 8 skipped, 12 subtests**.

On 2026-10-20, before these preview packages were published, the user confirmed
this current UI on Windows and reported that it worked on a real Linux machine.
Record this as general native success only: the report does not provide Windows
package-smoke, GPU/driver, clean-account, or individual checklist evidence.
Keep those detailed gates explicit below.

The current Windows Development Preview is
[windows-preview-0.7.1b0.5](../releases/windows-preview-0.7.1b0.5.md), built from
`main` at `d7bbf50` by the native preview workflow
[39342829512](https://github.com/jydie5/MangaCrisp/actions/runs/39342829512).
The prior `windows-preview-0.7.1b0.4` remains available as an unchanged
historical rollback artifact; it was not overwritten. The release note uses the
clean demo gallery and [capture procedure](../images/README.md).

For the remaining Windows evidence, use the current preview and record
environment-specific results. Rebase from current `main`, run
`uv run pytest -q`, build the portable package on Windows, and check the
center-pane controls, help dismissal and focus behavior on the packaged reader
together with a cold/warm pro correction run and cache cleanup. Record those
results before making any stable-release claim. Intel/AMD engine-matched Vulkan,
clean-account, and other unreported GPU/session evidence remain open.

## Technology decision

Continue with PySide6 and the existing Python code for the first Windows
release. Do not port the UI to C#, C++, Rust, or a web runtime before measuring
an actual blocker.

The packaging comparison is complete:

1. PyInstaller one-folder is selected for the first release.
2. `pyside6-deploy` standalone is deferred as a later optimization experiment.

Do not use one-file packaging for the first release. Qt and the AI models are
better kept as visible application files, and one-file extraction can delay
startup.

## First setup on Windows

1. Install Git and uv.
2. Clone `https://github.com/jydie5/MangaCrisp.git`.
3. Read `AGENTS.md`.
4. Create a branch named `windows/bootstrap`.
5. Run `uv sync --extra dev`.
6. Run `uv run pytest`.
7. Run the source application before adding packaging.

Use only the freely redistributable books in `demo/` for development,
screenshots, and automated checks.

## Implementation order

### Phase 1: source compatibility

- Make the existing source application launch on Windows.
- Add platform adapters for storage paths, opening folders and URLs, full
  screen behavior, and process creation flags.
- Preserve all shared reader tests.

### Phase 2: archive and library validation

- Validate ZIP/CBZ and 7z/CB7.
- Select and license-audit the RAR/CBR extraction path.
- Confirm batch import, deletion of managed copies, and preservation of source
  archives.
- Use a Windows user-data directory for settings/cache and a user-visible or
  user-selected location for the managed library.

### Phase 3: AI engine

- Build the pinned Real-CUGAN source with the pinned Zig toolchain and copy-only
  Vulkan SDK; use the official package only for verified model files.
- Record source/submodule commits, tool and archive SHA-256 values, PE imports,
  model hashes, and all licenses in generated provenance.
- Detect engine availability without blocking bookshelf or reader startup.
- Require engine-matched Intel, AMD, and NVIDIA evidence before release.
- Retain original-image fallback when Vulkan or the engine fails.

### Phase 4: portable release

- Build a one-folder application.
- Remove unused Qt modules and plugins.
- Create `MangaCrisp-<version>-windows-x64-portable.zip`.
- Audit the ZIP for local paths, private data, unlicensed binaries, and missing
  notices.
- Test on a clean Windows account without Python installed.

## Acceptance checks

- ZIP extraction followed by double-click starts the application.
- First bookshelf paint is not blocked by engine discovery.
- A demo ZIP imports and opens.
- A color demo PDF opens directly and after bookshelf import without becoming
  monochrome.
- A long PDF renders pages lazily and keeps its cache within the documented
  bound.
- Right-bound page order and all keyboard shortcuts match macOS.
- Original pages remain responsive when AI processing is behind.
- Direction changes reuse nearby caches rather than restarting all work.
- Full screen remains active when moving to the next volume.
- Removing a book deletes only the managed copy.
- No Python console window appears during normal operation.

## Files to add on the Windows branch

Expected first additions:

```text
src/mangacrisp_app/platform/windows.py
packaging/windows/
scripts/build_windows_app.py
scripts/audit_windows_distribution.py
INSTALL.windows.md
INSTALL.windows.ja.md
```

Keep Windows build outputs in `dist/`; they are release artifacts and must not
be committed.
