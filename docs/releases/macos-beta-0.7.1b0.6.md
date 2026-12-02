# MangaCrisp for macOS — Beta 0.7.1b0.6

December 2, 2026 · Apple Silicon · [Download the standalone ZIP](https://github.com/jydie5/MangaCrisp/releases/download/macos-beta-0.7.1b0.6/MangaCrisp-v0.7.1b0.6-macos-apple-silicon-standalone.zip) · [SHA-256](https://github.com/jydie5/MangaCrisp/releases/download/macos-beta-0.7.1b0.6/MangaCrisp-v0.7.1b0.6-macos-apple-silicon-standalone.zip.sha256)

## Mac版の変更

読書中に **P → ページ送りの効果** を開くと、横スライド・紙めくり・フェード・即時切替を選べます。画面の左右クリック、中央ペインの前後ボタン、矢印キーのどれでも同じ効果で移動します。Macで「視差効果を減らす」を有効にすると、保存した好みを保ったまま即時切替になります。

本棚上部の **画質比較デモ** から、作例3ページを登録なしで開けます。補正が終わったら **O** を押して、細い線・小さな文字・網点を同じ場所で見比べてください。もう一度押すと補正版に戻ります。

## Changes

Open **P → Page turn effect** while reading to choose Slide, Page curl, Fade or Instant. Click either edge, use the center controls or press the arrow keys to turn pages. The animation follows the display refresh rate on Mac. Turning on Reduce Motion switches pages instantly and keeps your saved preference.

Select **Image Quality Demo** at the top of the bookshelf to open three original sample pages without importing a book. Once enhancement finishes, press **O** to compare the fine lines, lettering and screentones with the source at the same position. Press **O** again to return to the enhanced image.

![The Image Quality Demo button on a clean bookshelf](../images/quality-demo-bookshelf-macos.png)

![The demo reader showing the Page curl setting](../images/quality-demo-macos.png)

Both screenshots use an isolated bookshelf. The three sample pages are original MangaCrisp artwork distributed under the project's MIT license. [Artwork credits](../../demo/ATTRIBUTION.md)

## Installation and verification

Unzip the download and move MangaCrisp.app to Applications. This standalone beta bundles Real-CUGAN and uses an ad-hoc signature. It has not been notarized by Apple. The previous Mac beta remains available for rollback. [Mac installation help](../../INSTALL.md#if-macos-blocks-the-app) · [日本語のインストール手順](../../INSTALL.ja.md) · [Previous release](https://github.com/jydie5/MangaCrisp/releases/tag/macos-beta-0.7.1b0.5)

The ZIP contains the Apple Silicon app accepted on the Mac from commit `4ac7a0b`. Its executable and code-signature resources matched the installed app after extraction. The local suite recorded 453 tests passed, 8 skipped and 12 subtests passed. The bundled engine produced a 2× correction on the first demo page. Original/enhanced switching preserved the page and viewport. All three pages, bookshelf return, package signature and extracted launch were verified. GitHub's hosted Mac job stopped before checkout because its configured macOS 14 runner was unavailable. [CI run](https://github.com/jydie5/MangaCrisp/actions/runs/46782296614)

## Receiving checklist for Windows and Linux maintainers

Use the release tag as the source reference for the next Windows or Linux package. From an empty shelf in that package, open Image Quality Demo, visit all three pages, compare with **O**, and return to the shelf. Check each page turn effect with the arrow keys and edge clicks in both reading directions. Include high-DPI checks on Windows and Wayland/X11 checks on Linux. Record native GPU and extracted package results in the platform handover. This release publishes the Mac package only. [Windows handover](../development/windows-handover.md) · [Linux handover](../development/linux-handover.md)
