# MangaCrisp

[English](README.md) | [日本語](README.ja.md)

<p align="center">
  <img src="assets/mangacrisp-app-icon.png" width="160" alt="MangaCrisp app icon">
</p>

MangaCrisp is a free, open-source manga and comic viewer for macOS, Windows, and Linux.
It reads PDF, CBZ, CBR, ZIP, RAR, 7z, image folders, and individual
images, combining a visual bookshelf, two-page manga reading, and automatic
Real-CUGAN AI upscaling in a native desktop application.

MangaCrisp began as RAIV for mac, an independent implementation inspired by
[nalltama/RAIV](https://github.com/nalltama/RAIV). It is not an official release
of the original RAIV project and now follows its own product direction.

## iOS in development

**Screenshots and animation only.** The iOS app and its source code are not distributed here.

Peek at the next page and let go. A slow drag settles back unless you pass halfway. A quick flick or a tap near the edge still turns the page.

<p align="center">
  <img src="docs/images/iphone/duo-reader.png" width="30%" alt="Opening page of the Quality Lab demo">
  <img src="docs/images/iphone/duo-turn.gif" width="30%" alt="Page curl animation from the reader">
  <img src="docs/images/iphone/duo-settings.png" width="30%" alt="Reader settings for paper, speed and shadows">
</p>

Recorded in the iPhone Duo Simulator with our Quality Lab demo. [Still frame](docs/images/iphone/duo-turn.png) · [Bookshelf, reading panel and credits](docs/images/README.md#iphone-preview)

People and AI build MangaCrisp together. We read on real devices and describe what feels awkward, then work with AI to revise the interaction, implement it and write tests. The next round starts with a book in hand.

## Turn a page on Mac

![Dragging a page of the public demo on macOS](docs/images/mac-paper-turn.png)

- **Image quality.** Try Fast for 2× OpenCV enlargement and Natural for AI enhancement. Press `O` to compare fine lines with the original.
- **Spreads.** Adjust a misaligned section with −1 or +1 without shifting earlier pages.
- **Cloud & NAS.** Browse folders mounted in Finder or use read-only HTTPS WebDAV. Imported books have a local reading copy.
- **Voice paging.** Turn it on in Reading Settings on Macs with on-device speech recognition. It starts off.

## Desktop gallery

![Refreshed bookshelf containing only freely licensed demo comics](docs/images/bookshelf.png)

![On-demand translucent reading controls with shortcut badges](docs/images/reader-controls.png)

![macOS quality-demo bookshelf](docs/images/quality-demo-bookshelf-macos.png)

![macOS quality-demo reader](docs/images/quality-demo-macos.png)

![Lazy page overview opened from the reader](docs/images/page-overview.png)

<details>
<summary>Reading settings and shortcut help</summary>

![Quality cards and layout buttons in Reading Settings](docs/images/reader.png)

![Shortcut help with Escape and outside-click dismissal](docs/images/shortcut-help.png)

![Bookmark label and note editor](docs/images/bookmark-edit.png)

</details>

Screenshots show the shared UI on macOS using an isolated demo bookshelf.
Artwork is *Pepper&Carrot* by David Revoy under
[CC BY 4.0, with attribution](demo/ATTRIBUTION.md).
See the [capture procedure and image provenance](docs/images/README.md).

## Help keep MangaCrisp moving

MangaCrisp is independent, free MIT-licensed software. If it is useful to you,
**[support continued development on Buy Me a Coffee](https://buymeacoffee.com/jydie5)**.
Support helps pay for code signing, Windows/macOS/Linux GPU validation, build
services, and development AI/API usage. It never unlocks features or changes
the license.

You can also help at no cost: star the repository, share a release, report a
reproducible bug, test on different hardware, or improve code and documentation.
See [how project reach and support are measured](docs/development/project-sustainability.md).
Trust only funding links published in this repository.

## Download

The standalone build does not require Python, uv, or Terminal.

### [Download MangaCrisp for macOS (Apple Silicon) — Beta 0.7.1b0.9](https://github.com/jydie5/MangaCrisp/releases/download/macos-beta-0.7.1b0.9/MangaCrisp-v0.7.1b0.9-macos-apple-silicon-standalone.zip)

Choose **P → Page curl** in Reading Settings. Drag across a fitted page to peek at the next one. [Mac release notes](docs/releases/macos-beta-0.7.1b0.9.md)

1. Download the standalone ZIP from the link above.
2. Unzip it and move `MangaCrisp.app` to Applications.
3. If macOS blocks the first launch, follow the [macOS blocked-app troubleshooting steps](INSTALL.md#if-macos-blocks-the-app).

The current beta is ad-hoc signed, without Apple Developer ID signing or notarization. See
[INSTALL.md](INSTALL.md) for detailed installation and troubleshooting steps.
All versions and the SHA-256 checksum are available on the
[Releases page](https://github.com/jydie5/MangaCrisp/releases).

### Windows development preview

**[Download Windows 10/11 x64 Preview 0.7.1b0.11](https://github.com/jydie5/MangaCrisp/releases/download/windows-preview-0.7.1b0.11/MangaCrisp-0.7.1b0-windows-x64-portable-preview.zip)**

- Open Reading Settings (default `P`) → [Vertical](docs/development/vertical-reader.md). Scroll or drag; reopen a book to resume within the page.
- Edit 13 [Reader shortcuts](docs/development/reader-shortcuts.md) in the same panel. To recover, click the page center → Settings, restore defaults and save.
- Use **…** on the shelf to recheck locations or list possible duplicates. Right-click a missing external image or image folder to relink it. No automatic deletion.

- **New in b0.11:** Choose **P → Page turn effect → Page curl** and drag horizontally to peek or turn. Large ZIP/CBZ books stay compressed. Startup resume is included from b0.10.

Tested on Windows: color correction (Natural), drag to turn and resume after restart. Mac Fast (OpenCV) and voice controls are not bundled.

Python, uv, CUDA, and an installer are not required. The unsigned package bundles
the pinned Zig-built Real-CUGAN engine and 7-Zip. Intel/AMD engine-matched Vulkan
and separate clean-account evidence remain stable-release requirements.
See [release notes](docs/releases/windows-preview-0.7.1b0.11.md) and
[Windows installation](INSTALL.windows.md).

### Linux (Ubuntu) preview

**[Download Linux x86_64 Preview 0.7.1b0.4](https://github.com/jydie5/MangaCrisp/releases/download/linux-preview-0.7.1b0.4/MangaCrisp-0.7.1b0-linux-x86_64.tar.gz)**

Ubuntu 24.04+ x86_64. The native Ubuntu CI archive includes the same UI/UX and
correction/cache updates, with a per-user installer and bundled official
Real-CUGAN Vulkan engine. The current UI has been confirmed on a real Linux
machine. Python, uv, and CUDA are not required.

This is a preview; platform validation and remaining GPU/session coverage are
recorded in the [release notes](docs/releases/linux-preview-0.7.1b0.4.md),
[Linux installation](INSTALL.linux.md), and the
[developer handover](docs/development/linux-handover.md).

## Read your first book

1. Launch MangaCrisp for the first time to open the bookshelf.
2. Drag a PDF, ZIP, CBZ, RAR, CBR, 7z, CB7, image folder, or image onto the window.
3. Confirm the import.
4. Double-click the cover.
5. Press Left Arrow or Space to advance in the default right-bound mode.

MangaCrisp keeps the source archive untouched. New installations store an
independent reading copy in `~/MangaCrisp Library`. For existing RAIV for mac
users, the previous default `~/RAIV Library` is renamed to this location on
first launch. A custom library location selected by the user is left unchanged.

### Resume reading on startup (Mac b0.8+, Windows b0.10+)

Quit while reading a book from your shelf and the next launch opens that book
at the saved page, including your position within a page in Vertical mode.
The bookshelf opens on your first launch after upgrading, when you return to
the shelf before quitting, or when you quit in the Image Quality Demo.

Automatic resume is on by default. To start on the shelf every time, uncheck
**… → Resume reading on startup** on the bookshelf. Each book still remembers
its position. If the book is missing, MangaCrisp opens the shelf and skips
further automatic attempts on later launches.

## Earlier reader and bookshelf UX improvements

All current platform downloads include the following earlier improvements,
alongside the new controls, help, and correction/cache fixes described above.

**Features**

- Fullscreen hides the mouse cursor after two seconds of no input.
- A **Bookshelf** button on the reading-information overlay returns to the
  bookshelf by mouse, including from full screen.
- The bookshelf supports multi-select (Command/Ctrl and Shift), a right-click
  menu, and removing several books with one confirmation.
- Prefetch follows the reader's pace: six pages behind, and the forward window
  shrinks to six pages while you linger on a page and grows back to 12-24 when
  you read faster.

**Fixes**

- The spread you are looking at is corrected before the lookahead pages, so a
  newly opened or jumped-to spread no longer waits behind 12-24 queued pages.
- A corrected spread no longer flashes to the original image a few seconds
  after a page turn when the background prefetch finishes.
- Managed-copy deletion failures are reported before removing the book's
  database entry; successful deletions of other books are retained. Source
  archives are preserved, though a failed managed copy may be partly removed.

## New in v0.7.1-beta

- **Sequential screen capture for macOS, Windows, and Linux:** manually save an authorized screen
  region as numbered color PNG files, review the pages, and finish as CBZ or ZIP.
- **Single Page layout:** center one image at full reader width and advance one
  image at a time. This is intended for captures where one image already
  contains a complete two-page spread.
- **Reliable capture completion:** each PNG is saved immediately, pending saves
  finish before packaging, and the same page set cannot be packaged twice.

See [Sequential screen capture](#sequential-screen-capture-beta) before the
first capture. macOS users must also follow the
[screen-recording permission guide](INSTALL.md#allow-screen-recording-for-capture).

## Features

- Cover-based bookshelf with multi-file drag and drop, multi-select, and right-click read/remove
- Sequential fixed-region screen capture to color PNG and CBZ/ZIP on macOS, Windows, and Linux
- PDF, ZIP/CBZ, RAR/CBR, 7z/CB7, image folders, and individual images
- On-demand PDF rendering that preserves color without converting the whole book during import
- Bounded PDF render and AI enhancement caches with a clear-cache action
- Copyable privacy-safe diagnostics for issue reports
- Right-bound manga layout with a single cover and two-page spreads
- Single Page layout for one-image spreads and captured pages
- Natural title and volume ordering
- Continue to the next volume without leaving full screen
- Reading-position persistence
- Full-screen reading with a translucent progress overlay
- Four page-turn effects, selected from Reading Settings with `P`
- A clean built-in Image Quality Demo opened from the bookshelf
- Automatic Real-CUGAN enhancement around the current reading position
- Adaptive forward prefetch and a revolving backward cache
- Non-blocking image decoding with immediate original-image fallback
- Simple quality modes and saved manual presets
- Instant original/enhanced comparison
- Managed library removal without deleting the source archive
- English and Japanese UI with operating-system language detection

See [ROADMAP.md](ROADMAP.md) for planned work and known improvement areas.

## Language

MangaCrisp follows the operating-system language preference on macOS and
Windows. English and Japanese are included. Use the **Language** selector in the
bookshelf header to choose **System**, **English**, or **Japanese**. Restart
MangaCrisp after changing it so the bookshelf, reader, dialogs, help, and status
messages all use the same language.

## AI enhancement

The macOS standalone package bundles the official
`realcugan-ncnn-vulkan 20220728 macOS` executable and models. The Windows
Development Preview bundles the pinned, audited Zig-built Windows engine and
the same models. Both need no additional engine setup.

MangaCrisp automatically processes the visible spread and nearby pages in the
background, normally preparing 6-24 pages ahead and six pages behind.
Completed corrections stay on disk within the cache size and age limits, so
returning to an earlier page can reuse them. Original pages remain available
immediately while enhancement catches up. After a processing error, moving to
another page or changing quality settings allows automatic correction to retry.
PDF and ZIP corrections are also reused after reopening the same source.

Press `P` to open Reading Settings. Press `O` to compare the source page and the
enhanced page; the comparison keeps the physical page and viewport in place.
Pages at or above the default 2234-pixel height threshold are left unchanged.

### Quality modes

| Mode | Purpose |
|---|---|
| Original | Display the source image without enhancement |
| Fast (Mac b0.9) | Enlarge 2× with OpenCV |
| Natural | Balance line clarity and screentone preservation |
| Cleaning | More strongly reduce scan and compression artifacts |
| High quality | Prioritize output quality over processing time |

High quality uses accurate tile synchronization to prevent false colors on
some pages. This takes longer than the engine's default approximation. Older
high-quality caches are regenerated automatically after this fix.

Manual mode exposes model, scale, noise, tile size, TTA, and the resolution
threshold. Custom combinations can be named and reused.

## Keyboard controls

These are the defaults for right-bound manga.

| Key | Action |
|---|---|
| `Left` / `Down` / `Space` | Next spread |
| `Right` / `Up` / `Backspace` | Previous spread |
| `Shift + Left` / `Shift + Down` / `E` | Shift one page forward |
| `Shift + Right` / `Shift + Up` / `Q` | Shift one page backward |
| `V` | Toggle Spread (2 images) / Single Page (1 image) |
| `F` | Toggle full screen |
| `P` | Show or hide Reading Settings |
| `O` | Toggle Original / Enhanced |
| `B` / `Shift + B` | Add a bookmark / open bookmarks |
| `T` | Open the page overview |
| `+` / `-` | Zoom in / out |
| `0` / `W` / `1` | Fit page / fit current page width / actual size |
| `H` / `?` | Show keyboard help and project links |
| `Esc` | Close the controls panel, exit full screen, or return to the bookshelf |

Click the center of the page to open the translucent controls panel. It shows
navigation buttons and shortcut badges for `P` (settings), `O` (original comparison),
`F` (full screen), `V` (layout), and `Shift` + arrow keys (one-page movement).
There is no persistent controls bar; keyboard shortcuts remain available while reading.
The `H` help panel uses the same design and closes with `Esc`, its Close button,
or a click outside the panel. Dismissing it does not turn a page.

## Mouse controls

The click zones follow the selected reading direction and work the same in
windowed and full-screen reading.

| Input | Action |
|---|---|
| Click the forward-side 40% | Next spread |
| Click the backward-side 40% | Previous spread |
| `Shift` + side click | Move one page forward or backward |
| Click the center 20% | Show or hide the translucent reading controls panel; click outside it to close |
| Right-click | Previous spread |
| **Bookshelf** button in the reading controls panel | Save the position and return to the bookshelf |

Click the center to show or hide the translucent reading controls panel. It includes
previous/next navigation, one-page movement, original/enhanced comparison,
settings, full screen, bookshelf, and help. Click outside the panel to close
it.

For right-bound manga, the left side advances and the right side goes back.
Left-bound comics use the opposite mapping. On Mac b0.9 and Windows b0.11, choose Page curl and fit the page to the window. Hold the left mouse button and drag horizontally. Release up to halfway to return, drag farther or flick to turn. Dragging a zoomed page still pans the image.
In full screen the mouse cursor disappears after two seconds without input
and comes back as soon as you move the mouse or press a key.

When one captured image already contains a complete two-page spread, choose
**Single Page (1 image)** in Reading Settings. MangaCrisp centers that image,
uses the full reader width, and advances one image at a time. Press `V` to
toggle between single-page and normal spread layouts.

## Sequential screen capture (beta)

Use this feature only for screens you own or are authorized to save. MangaCrisp
does not automate page turning or bypass capture protection.

1. In the bookshelf, choose **Sequential Screen Capture**.
2. Name the session, choose an output folder, and select the capture region.
3. Start capture. On first use on macOS, allow MangaCrisp under **Screen & System
   Audio Recording**, quit the app completely, then reopen the same installed app.
   On Linux Wayland, allow the screenshot and shortcut dialogs.
4. Turn pages in the source application and press `Option+C` on macOS or
   `Alt+C` on Windows and Linux once per image. Use `Option+Z` or
   `Alt+U` to undo the last capture. Windows and Linux also provide alternative
   presets when another application owns either shortcut.
5. On Windows and Linux, the controller remains minimized in the taskbar or
   Dash; click its app icon to restore it. On macOS, open MangaCrisp from the
   Dock. Then choose
   **Finish Capture**. The numbered source PNGs remain beside the finished CBZ/ZIP.

Capture images are stored locally and are not uploaded. If each capture already
contains a full spread, open the finished book and press `V` for Single Page
layout. Full permission and recovery steps are in [INSTALL.md](INSTALL.md).

## Free demo books

In builds with page turn effects, open **Image Quality Demo** from the bookshelf
to try three sample pages without importing a book. Once enhancement finishes,
press `O` to inspect the original lettering, fine lines and screentones. Press
`O` again to see the enhanced page at the same position. Click either side of
the page to turn it. Open settings with `P` to choose Slide, Page curl, Fade or Instant.

The [`demo`](demo) directory contains three small ZIP files that can be dropped
directly onto the bookshelf. They contain the English low-resolution exports of
the first three *Pepper&Carrot* episodes. Art and story are by David Revoy, and
the files are redistributed under CC BY 4.0 with attribution included both
beside and inside every archive.

## Storage and removal

- Managed reading copies: `~/MangaCrisp Library` for new installations
- PDF render and AI enhancement caches: `~/Library/Caches/MangaCrisp`
- Database and settings: `~/Library/Application Support/MangaCrisp`

Windows locations are listed in [INSTALL.windows.md](INSTALL.windows.md) and
Linux locations in [INSTALL.linux.md](INSTALL.linux.md).

Mac b0.9 and Windows b0.11 store a single-volume ZIP or CBZ compressed if it is at least 128 MiB or its images expand beyond 1,500 MiB. [Large ZIP details](docs/development/large-zip.md). For most other archives, the library stores both the original and extracted pages. PDFs are stored with a cover. Allow space for these copies and temporary files. Removing a book from the bookshelf deletes that managed copy and its
reading state, but never deletes the source ZIP, RAR, or PDF.

PDF render and AI enhancement caches are disposable. Each cache is limited to
2 GiB, except while protecting pages currently in use or being processed.
Entries unused for more than 30 days are removed when the reader opens; AI
cache maintenance also runs during reading. **Clear Cache** removes both
immediately. The database contains bookshelf
metadata and is normally small; a one-time backup can be retained when its
schema is upgraded. Interrupted imports are cleaned up or restored on the next
launch.

Sequential-capture session folders and numbered PNG files are user-created
documents in the destination you selected. They are not caches and MangaCrisp
does not delete them automatically. To uninstall the app, remove
`MangaCrisp.app`; remove the locations above only if you also want to erase the
bookshelf and cache.

On first launch, MangaCrisp migrates the previous settings, database, AI cache,
and default managed-library folder to the MangaCrisp locations. The library
folder is renamed on the same disk rather than copied. Existing books and
reading positions are preserved.

## Current limitations

- The macOS beta supports Apple Silicon only; Intel Macs are not
  currently supported.
- The Windows x64 build is a Development Preview with Intel, AMD, and clean
  account release evidence still pending.
- The Linux build targets Ubuntu 24.04+ on x86_64 and is a preview; other
  distributions and aarch64 are not validated.
- Windows/Linux packages are unsigned. The macOS beta is ad-hoc signed,
  without Apple Developer ID signing or notarization.
- Some RAR variants may not be compatible with the available macOS extraction
  backend.
- Updates are manual; download a newer build from Releases.

## Reading records on macOS and Windows

The bookshelf offers **Unread / Reading / Completed** filters and bulk
**Mark completed / Mark unread** actions. Completion is manual and survives a
reread. Mark unread returns to the first page while keeping bookmarks and
per-book display settings.

The bookshelf's **…** menu also exports and restores small reading-record JSON
backups: status, positions, per-book display settings and bookmarks. Restore
previews matching/missing/incompatible books before confirmation. It matches
existing IDs in the same bookshelf; it is not a cross-PC library migration.
Media, caches and global settings are excluded. Titles and bookmark notes are
included, so treat the file as personal data.

In **Bookmarks** (`Shift+B`), **Edit** changes a label or optional plain-text note
without moving the bookmark. Cancel keeps the original. Backup restore preserves
existing bookmark labels/notes and adds missing bookmarked pages only.

See the [development handover](docs/development/reading-records-handover.md)
for restore behavior and native acceptance checks. In macOS b0.7 and Windows
b0.9, changes to [reader shortcuts](docs/development/reader-shortcuts.md)
also update the on-screen controls and help.

## Build from source

### Current source and platform release status

The following features are in macOS Beta 0.7.1b0.7 and Windows Preview
0.7.1b0.9. The Linux download above is unchanged; its native verification and
next release are tracked in the [Linux handover](docs/development/linux-handover.md).

- **F03 — Bookshelf discovery:** Search titles and sort by natural title,
  last opened, or added order. **Recently read** uses last-opened descending order.
- **F04 — Physical page jump:** Jump by physical page number while preserving
  right/left binding and spread boundaries.
- **F05 — Bookmarks:** `B` adds the current page; `Shift+B` opens the list for
  jump and delete. The same book/page is not added twice.
- **F06 — Per-book reading state:** Layout and quality settings are restored per
  book. `O` original/enhanced comparison remains a temporary reader action.
- **F07 — Viewport:** `+` / `-`, `0` fit, `W` width, `1` actual size,
  `Ctrl`/`Meta` + wheel, and drag-to-pan. Zoom/pan are not saved per book.
- **F08 — Page overview:** `T` requests visible thumbnails only; it does not
  create source PNGs, extract the whole archive, or run AI correction. The
  thumbnail-image LRU is 16 MiB and offscreen icons are released.
- **F17 — Bookshelf recovery:** Recheck missing book locations, list duplicate
  candidates, and relink missing external image or image-folder sources after
  confirmation. Suggestions do not merge or delete books automatically.
- **F19 — Vertical reading:** Opt in from Reading Settings to scroll with a
  wheel, trackpad or drag and resume the local position within a page.
- **F20 — Reader shortcuts:** Edit or restore the 13 reader command assignments
  from the shortcut settings panel. Sequential capture keys are separate.
- **F13 / #72 — EPUB Stage A (unmerged):** The separate metadata-probe PR is
  excluded from main and this release. EPUB reading remains unsupported.
  See the [EPUB Stage A handover](docs/development/epub-probe-handover.md).

```bash
git clone https://github.com/jydie5/MangaCrisp.git
cd MangaCrisp
uv sync --extra gui
uv run mangacrisp
```

Build a local standalone application:

```bash
uv sync --extra app
uv run --extra app python scripts/build_macos_app.py --bundle-engine
```

The build script downloads the official Real-CUGAN macOS archive, verifies its
SHA-256 digest, and bundles it. Unknown local binaries are not substituted.

See [correction and cache ownership](docs/development/correction-pipeline.md)
before changing reader scheduling or cache behavior. Run the development test suite:

```bash
uv sync --extra dev
uv run pytest
```

## License

MangaCrisp is licensed under the [MIT License](LICENSE). Real-CUGAN and other
bundled dependencies are documented in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Demo artwork has its own
[CC BY 4.0 attribution](demo/ATTRIBUTION.md) and is not covered by the MIT
license.
