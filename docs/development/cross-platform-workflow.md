# Cross-platform development workflow

MangaCrisp uses one repository and one product version for macOS, Windows, and Linux.
The goal is to share reader behavior while isolating packaging and operating
system integration.

## Repository strategy

Use short-lived branches and pull requests:

| Change | Branch prefix | Examples |
|---|---|---|
| Shared reader, library, cache, or tests | `core/` | `core/archive-contract` |
| Windows integration and packaging | `windows/` | `windows/portable-build` |
| macOS integration and packaging | `macos/` | `macos/notarization-fix` |
| Linux integration and packaging | `linux/` | `linux/appimage` |
| Documentation only | `docs/` | `docs/windows-install` |

`main` must remain usable by both platforms. Release tags are created only from
`main`.

Platform handover checkpoints are maintained in:

- [Automatic resume — Windows and Linux acceptance (日本語)](auto-resume-platform-handover.ja.md)
- [Page turns and Image Quality Demo — Windows and Linux acceptance (日本語)](page-turn-platform-handover.ja.md)
- `docs/development/macos-handover.md`
- `docs/development/windows-handover.md`
- `docs/development/linux-handover.md` ([日本語](linux-handover.ja.md))
- `docs/development/linux-port-plan.ja.md` (Linux port history and plan)
- `docs/development/ux-maintenance-handover.md` (macOS-first reader/bookshelf UX
  changes awaiting Windows and Linux verification)
- `docs/development/next-features-handover.md` (unreleased shared feature status
  and Windows/Linux verification boundary)
- `docs/development/reading-records-handover.md` (reading records, action
  definitions and bookmark notes; PRs #77–#81 and per-platform release status)
- `docs/development/epub-probe-handover.md` (F13 Stage A metadata probe and
  staged Comic EPUB integration boundary)

Read the receiving platform's handover before continuing work after the other
platform has moved shared code forward.

## Conflict prevention

1. Start from the current `origin/main`.
2. Keep platform code in platform-specific files.
3. Avoid formatting or renaming unrelated shared files.
4. Make shared API changes in a separate `core/` pull request.
5. Merge the shared pull request before platform pull requests depend on it.
6. Update the branch from `origin/main` and run tests before merging.

Typical parallel work:

- Windows PC changes `packaging/windows/` and Windows adapters.
- Mac changes `packaging/macos/`, signing, notarization, and Mac adapters.
- Linux changes `packaging/linux/` and Linux adapters.
- Either PC may change common code, but only in a dedicated `core/` branch.

## Target source layout

The current shared modules remain the source of truth. Introduce platform
boundaries only where actual behavior differs:

```text
src/mangacrisp_app/
  archive_utils.py
  bookshelf.py
  engine_utils.py
  library.py
  viewer.py
  platform/
    __init__.py
    common.py
    linux.py
    macos.py
    windows.py
packaging/
  linux/
  macos/
  windows/
```

Do not duplicate `viewer.py`, cache scheduling, page order, quality presets, or
library metadata for Windows.

## Files that are not transferred through Git

The following are intentionally local:

- `.venv/`
- `build/` and `dist/`
- `sample/`
- the user's MangaCrisp Library
- AI caches and application settings
- signing and notarization credentials
- downloaded engine bundles before provenance verification

If a Windows developer needs a local sample, use the redistributable archives
under `demo/`.

## Deployment cleanup

The person deploying a build owns cleanup through the final launch check. This
applies to local production installs and GitHub releases on macOS, Windows and Linux.

1. Identify the installed app and the exact package and checksum needed for any
   pending human check or upload. For a published release, verify the downloaded
   package against its checksum before removing the local release archive.
2. After verification, remove the job's build intermediates, staging and
   extraction directories, superseded test apps, generated test libraries and
   disposable worktree virtual environments that can be restored from `uv.lock`.
   Check the paths and `git status` first. Preserve the current app, pending
   delivery files, source edits, untracked work, personal libraries and settings.
3. Launch the installed app after cleanup. Record the result, what was removed
   and the disk space reclaimed in the handover.

## Pull request checklist

- Scope is one of shared, Windows, macOS, or documentation.
- Shared tests pass.
- Target-platform tests pass.
- No local absolute paths or private data are present.
- New dependencies and binaries have license and provenance records.
- User-visible behavior is documented in English and Japanese where applicable.
