# macOS development handover

[日本語](macos-handover.ja.md)

This is the starting point for resuming MangaCrisp development on macOS after
the Windows work merged through PR #27. The receiving Mac must continue from
the current `origin/main`; it must not restore an older macOS checkout over the
shared files.

## macOS Beta 0.7.1b0.9 (2026-12-28)

[Release and checks](../releases/macos-beta-0.7.1b0.9.md) · [Platform checklist](reader-parity.ja.md) · [Build flags and wheel targets](../../packaging/macos/README.md)

Application source matches main `61db0ea`. Verify interactive curl, segment pairing, large books and read-only WebDAV on Windows and Linux before packaging. OpenCV is optional. The speech bridge is Mac-only. Live speech and a physical NAS remain untested. Keep EPUB out of this release. The iOS preview contains media only.

The ZIP downloaded from GitHub matched the uploaded file byte for byte and passed SHA-256 verification. Removing the temporary build environment, intermediate files, app and ZIP copies, and capture workspace freed about 1,709 MiB. The installed app passed signature verification and the launch smoke test after cleanup.

## macOS Beta 0.7.1b0.8 — [published December 24, 2026](../releases/macos-beta-0.7.1b0.8.md)

App source `3331f6a` on `core/auto-resume`, based on main `3ec97f0`. The accepted app source matches the release tag on main. Mac human acceptance passed. Both published files matched the local artifacts on download. The Mac beta remains ad-hoc signed and unnotarized. Gatekeeper assessment returned 3. Prior Windows and Linux downloads are unchanged.

Run the shared test suite and exercise reader quit, return to shelf, the demo, OFF and re-enable, missing sources, vertical offsets and explicit `--bookshelf` launches on each target OS. The session hint contains a library book ID only. The app consumes it before the availability check. The reading database and backup schema are unchanged. A forced termination does not guarantee a resume hint.

Mac QA used isolated settings and generated media. All 512 tests and 12 subtests passed offscreen with 8 skips. The packaged and installed apps reopened page 4 on consecutive launches, respected `--bookshelf` and returned to the shelf after a source move. The packaged app passed color PDF and CBZ launches and generated seven 2× images. The ZIP passed extraction, signature and startup checks. Audit verified the engine, 36 model files, and required licenses.

Removed the previous app after verification, build intermediates, the unpackaged executable directory, extracted copy, temporary QA libraries and environment. Available space increased by about 877 MiB. After cleanup the installed app again passed strict signature verification and isolated startup.

## Previous published checkpoint (2026-12-19)

[Apple Silicon Beta 0.7.1b0.7](../releases/macos-beta-0.7.1b0.7.md) uses
`main` commit `a7012e93f`, including the shared reader changes shipped in Windows
Preview b0.9. The release includes vertical scrolling, local within-page resume,
13 configurable reader commands, duplicate suggestions and external image
relinking. Spread is the default. EPUB work is on a separate branch.

The automated suite passed 504 tests and 12 subtests with 8 other-platform
skips. Six focus-sensitive checks failed in the first Cocoa run. After checking
window activation, we reran the same unmodified subset separately on Cocoa.
All 108 tests and 7 subtests passed. A 120-second synthetic workload sampled
665 nonempty current pages in 665 jumps with AI disabled. A separate Qt
offscreen run processed six images with Real-CUGAN and preserved the page and
offset across original comparison. These checks did not measure display cadence.

The standalone ZIP passed the pinned engine, license, contents and signature
checks. The extracted and installed apps opened an isolated shelf, a color PDF
and a CBZ, and generated three 2× corrections. Automated verification only.
The app uses an ad-hoc signature and lacks Apple notarization. Gatekeeper
rejected the assessment. [First launch instructions](../../INSTALL.md#if-macos-blocks-the-app)

After publication, we downloaded the [ZIP and checksum](https://github.com/jydie5/MangaCrisp/releases/tag/macos-beta-0.7.1b0.7)
and matched both files byte-for-byte against the local release. We removed the
previous app, temporary builds, ZIP copies, QA data and disposable environment.
Available space increased by approximately 795 MB. The installed app passed
strict signature verification and `--smoke-test` again after cleanup.

## Previous published checkpoint (2026-12-02)

macOS Beta `0.7.1b0.6` is the accepted Apple Silicon Mac release. The exact
app source used for acceptance is `4ac7a0b`; the public tag is
`macos-beta-0.7.1b0.6`, created from `main` at release time.

The reader now offers slide, paper-curl, fade and instant page turns from
Reading Settings (`P`). The bookshelf's Image Quality Demo opens three clean
bundled originals without adding a book to the user's library. `O` switches
Original / Enhanced through separate display-cache keys while preserving page
index and viewport; visible correction/display work is prioritized to avoid an
empty cold frame. Comic EPUB, continuous web-style scrolling and iOS/iPadOS are
not included. Windows Preview b0.7 and Linux Preview b0.4 links remain
unchanged; they require their own target-platform builds and acceptance.

The shared suite recorded **453 passed, 8 skipped and 12 subtests passed**. The
production bundle passed identity, ad-hoc signature verification, extracted
startup and installed `--smoke-test`; the clean empty-shelf demo check covered
Real-CUGAN output difference, effective display-cache reuse, O switching,
pages 02/03, and return/reopen. The user accepted the Mac release. The clean
gallery uses the bundled quality-lab images in an isolated bookshelf; see the
[release notes](../releases/macos-beta-0.7.1b0.6.md).

The public macOS CI run was cancelled before checkout because its macOS 14
runner is unsupported. This is not a test failure; the target Mac validation
above is the evidence for this release on the target Mac. The package is ad-hoc signed and
non-notarized.

## Previous published checkpoint (2026-10-25)

[macOS Beta 0.7.1b0.5](../releases/macos-beta-0.7.1b0.5.md) ships the accepted
`main` build at `b062dda`: reading status and bulk actions, same-library record
backup, bookmark labels/notes, shared action definitions and same-ID reimport
history preservation. It passed 414 tests, 8 skips and 12 subtests, distribution
and extracted-startup checks, generated color PDF, real-GPU color enhancement,
and native reader controls. The user accepted the integrated Mac candidate.
The package remains ad-hoc signed and non-notarized. Windows b0.7 is already
published; Linux b0.4 still predates these shared features. Comic EPUB is excluded.
The English/Japanese gallery uses only temporary demo data and generated notes.
See the [reading-records handover](reading-records-handover.md).

## Previous published checkpoint (2026-10-24)

Apple Silicon beta
[`macos-beta-0.7.1b0.4`](../releases/macos-beta-0.7.1b0.4.md) is the current
macOS download. Its release tag, rather than a copied working-tree SHA, is the
authoritative source reference. It adds bookshelf discovery, physical page
jumps, bookmarks, per-book reading-state restoration, zoom/pan, a lazy page
overview, and lazy processed-page/isolated ZIP extraction fixes. Comic EPUB is
not included.

The integrated macOS source suite recorded **367 passed, 8 skipped, and 12
subtests passed**. The local Apple Silicon candidate passed the distribution
audit, startup smoke check, and interactive UI check; the user accepted it as
generally satisfactory. This package is ad-hoc signed only and is not Developer
ID signed or notarized.

Windows and Linux downloads were not rebuilt for this macOS release. A future
platform update must be built on its own OS and record high-DPI input,
Ctrl+wheel behavior (Windows/Linux), real GPU coverage, and Linux Wayland/X11
results. Start any follow-up from current `origin/main` and read the
[next-features handover](next-features-handover.md) and
[shared UX handover](ux-maintenance-handover.md).

## Previous published checkpoint (2026-10-20)

Apple Silicon beta `macos-beta-0.7.1b0.3` is published from `main` after PRs
#53/#54. It includes the bookshelf/settings/center-controls/help redesign and
correction/cache fixes. The automated suite passed 274 tests with 8 skips and
12 subtests; distribution audit, ad-hoc signature, extracted startup, and color
PDF smoke checks passed. Developer ID signing and notarization remain pending.
The current cross-platform previews are
[`windows-preview-0.7.1b0.5`](../releases/windows-preview-0.7.1b0.5.md) and
[`linux-preview-0.7.1b0.4`](../releases/linux-preview-0.7.1b0.4.md), both built
from `main` at `d7bbf50`. They remain Development Preview releases, not stable
releases. The earlier Windows b0.4 and Linux b0.3 assets remain unchanged as
historical rollback artifacts. The 2026-10-20 general native success report and
the remaining OS-specific evidence are tracked in the [shared handover](ux-maintenance-handover.md).
See the [release notes](../releases/macos-beta-0.7.1b0.3.md) and
[UI rollback checkpoints](reader-controls-checkpoint.md). The release notes use
the clean demo gallery and [capture procedure](../images/README.md).

## Historical checkpoint (2026-08-15 onward)

- The minimum shared checkpoint is commit `9f463c0` (PR #27). This handover
  itself will make `main` a later descendant, so always use the current remote
  head rather than checking out that commit directly.
- The previous macOS package was the `macos-beta-0.7.1b0.2` Apple Silicon
  prerelease (2026-10-01), built from `main` at PR #42. It supersedes
  `v0.7.1-beta` and matches the shared source of Linux preview `0.7.1b0.2`.
- At this historical checkpoint, the Windows package was Development Preview
  `windows-preview-0.7.1b0.4`; it is retained as an unchanged rollback artifact.
- PR #27 passed the complete source suite (`99 passed, 3 skipped`), macOS source
  and package CI, and the Windows portable build, distribution audit, and
  sanitized-environment smoke test.
- The b0.4 Windows human check accepted the two-key capture controls. Windows
  capture defaults to `Alt+C` / `Alt+U`; macOS remains `Option+C` / `Option+Z`.
- PR #44 (2026-10-15, `core/reader-bookshelf-ux`) landed the reader/bookshelf
  UX maintenance from the Mac side, verified on macOS only. The Windows and
  Linux checklist is in `ux-maintenance-handover.md`.

Pull `main` before macOS work. Do not replace an existing macOS release asset.
macOS updates on the unchanged product version use `macos-beta-<version>.<n>`
tags, like the Windows and Linux preview tags. A new
macOS package requires a new version/tag and a separate release decision.

## What arrived from the Windows-forward work

### Windows-only behavior

- `src/mangacrisp_app/platform/capture_windows.py` implements fixed-region
  capture and native `RegisterHotKey` handling.
- The Windows capture controller stays minimized in the taskbar while capture
  is active. macOS keeps its existing hidden-window and Dock recovery flow.
- Windows offers `Alt+C` / `Alt+U` by default and retains three-key fallbacks.
  These shortcuts do not change the macOS defaults.
- Windows packaging, provenance, validation, and preview publication remain in
  Windows-specific files. Do not rebuild or publish Windows artifacts on macOS.

### Shared behavior now on `main`

- Sequential capture and Single Page reading remain one shared product feature;
  only screen capture, global shortcuts, and window recovery differ by OS.
- `src/mangacrisp_app/cache_utils.py` now provides common PNG-cache pruning.
- PDF render and AI enhancement caches each have a 2 GiB limit. Entries unused
  for more than 30 days are pruned, while active reader files are protected.
- Reused cached pages have their modification time refreshed, providing the
  least-recently-used signal used by cleanup.
- Interrupted managed-library imports are cleaned up or restored at the next
  launch. Exact internal `.import-*` and `.backup-*` directories are handled;
  user books and capture sessions are not treated as caches.
- Capture session folders and numbered PNG files remain user-owned output and
  are never removed by automatic cache cleanup.
- The README support callout is near the download section, and
  `.github/FUNDING.yml` exposes the same optional Buy Me a Coffee link through
  GitHub's Sponsor button. Payment does not unlock features.

## Safe sync on the Mac

Start with a clean worktree. Do not use a destructive reset to discard local
Mac work.

```bash
git status --short
git fetch origin
git switch main
git pull --ff-only origin main
uv sync --extra dev --extra app
uv run pytest -q
uv run python -m mangacrisp_app.main --smoke-test
git switch -c macos/<topic>
```

If a Mac branch already contains unmerged commits, fetch `origin/main`, inspect
the diff, and rebase or merge it deliberately. Resolve shared-file conflicts by
preserving both platforms' behavior. Never choose an entire old `viewer.py`,
`bookshelf.py`, `library.py`, or `page_provider.py` as the conflict resolution.

## First macOS verification after sync

Use only the redistributable material in `demo/` and a generated color PDF.

1. Launch the bookshelf and confirm existing library metadata opens normally.
2. Open a demo archive and a color PDF. Check Spread and Single Page (`V`),
   page movement, and Original/Enhanced (`O`) without a color-to-monochrome
   transition.
3. Start sequential capture after granting Screen Recording permission. Confirm
   `Option+C` captures, `Option+Z` undoes, the controller can be restored from
   the Dock, and finishing produces ordered color PNG plus CBZ/ZIP output.
4. Open several pages with enhancement, restart the reader, and confirm cached
   results are reused. The new pruning must not remove active pages.
5. Use **Clear Cache** and confirm PDF render and AI enhancement caches can be
   regenerated while managed books remain.
6. Open Help and confirm the project and optional support links work.

If these checks pass, no macOS reimplementation of the Windows work is needed.
Record only an actual regression on a `macos/<topic>` branch; put a shared fix
on `core/<topic>`.

## Shared files that need conflict care

| File | Current responsibility |
|---|---|
| `src/mangacrisp_app/bookshelf.py` | Shared bookshelf and platform-aware capture-window recovery |
| `src/mangacrisp_app/viewer.py` | Shared reader, Single Page, correction scheduling, and AI-cache maintenance |
| `src/mangacrisp_app/library.py` | Managed imports, database state, deletion, and interrupted-import recovery |
| `src/mangacrisp_app/page_provider.py` | Lazy color PDF rendering and bounded render cache |
| `src/mangacrisp_app/cache_utils.py` | Shared size/age pruning with active-file protection |
| `src/mangacrisp_app/capture/` | Shared capture session, review, numbering, and packaging |
| `src/mangacrisp_app/platform/capture_macos.py` | macOS permission and capture integration |
| `src/mangacrisp_app/platform/capture_windows.py` | Windows capture, global hotkeys, and Windows-only presets |

Do not move Windows work into the macOS adapter or add OS conditionals to the
shared reader when a platform boundary already exists.

## Deployment cleanup

For both a local production install and a GitHub release, keep the installed
`dist/MangaCrisp.app` and the release assets needed for rollback. Remove
temporary build output and superseded test bundles, then launch the installed
app and record the result and reclaimed space. [Shared deployment checklist](cross-platform-workflow.md#deployment-cleanup)

On December 2, 2026, the local production install at `4ac7a0b` included page
turn effects and the image quality demo. Removing old test bundles, distribution
copies, the disposable build environment and temporary QA data increased free
space by about 3.2 GB. The installed app passed signature verification and its
startup smoke test after cleanup. Mac human acceptance and release approval are
complete for b0.6; the tag and asset publication step is handled from `main`.

## Remaining release boundaries

- macOS signing and notarization remain a macOS release task.
- Windows stable release still requires Intel and AMD Vulkan evidence and a
  separate clean Windows account check. This does not block macOS source work.
- Build and validate each release artifact on its target OS.
- Tags and release assets must come from `main`; never overwrite an existing
  prerelease asset to make it represent newer source.
