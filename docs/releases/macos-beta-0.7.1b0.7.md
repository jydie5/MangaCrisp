# MangaCrisp for macOS — Beta 0.7.1b0.7

December 19, 2026 · Apple Silicon · [Download the standalone ZIP](https://github.com/jydie5/MangaCrisp/releases/download/macos-beta-0.7.1b0.7/MangaCrisp-v0.7.1b0.7-macos-apple-silicon-standalone.zip) · [SHA-256](https://github.com/jydie5/MangaCrisp/releases/download/macos-beta-0.7.1b0.7/MangaCrisp-v0.7.1b0.7-macos-apple-silicon-standalone.zip.sha256)

## Mac版の変更

- **縦読み**　読書設定（初期キー `P`）から選び、トラックパッド、ホイール、ドラッグで連続スクロールできます。`⌘`＋ホイールで拡大・縮小します。既定は見開きです。
- **ページ途中からの再開**　同じ本棚で本を開き直すと、縦読みで見ていたページ内の位置まで戻ります。読書記録のJSONにはページ番号まで保存します。
- **読書ショートカット**　13操作のキーを英字または `Shift`＋英字に変更できます。割り当てを忘れたら、画面中央をクリックして「設定」→「読書ショートカット」を開き、既定に戻して保存してください。
- **本棚の整理**　「…」から保存場所を再確認し、タイトルとページ数が一致する重複候補を一覧にできます。外部画像や画像フォルダーを移動した場合は「保存先なし」の本を右クリックし、移動先とページ順を確認して再接続してください。

Apple Silicon向けのアドホック署名版で、Appleの公証は受けていません。初回起動時にmacOSが開発元の確認を求める場合があります。EPUBは未対応です。[インストール手順](../../INSTALL.ja.md) · [前のMac版](https://github.com/jydie5/MangaCrisp/releases/tag/macos-beta-0.7.1b0.6)

## Changes

- **Vertical reading.** Open Reading Settings (default `P`) and choose Vertical to scroll with a trackpad, wheel or drag. Use `Command` + wheel to zoom. Spread remains the default.
- **Resume within a page.** Reopen the book in the same library to return to your vertical position. Reading-record JSON backups store the page number only.
- **Reader shortcuts.** Assign letters or `Shift` + letter to 13 actions. Click the center of the page, open Settings → Reader shortcuts, then restore defaults and save if needed.
- **Bookshelf.** Use **…** to check locations or list possible duplicates by normalized title and page count. Right-click a missing external image or folder to relink it. Check page order before confirming. Duplicate suggestions never merge or delete files.

Unzip the download and move `MangaCrisp.app` to Applications. This Apple Silicon beta bundles Real-CUGAN and uses an ad-hoc signature without Apple notarization. EPUB is unsupported. [Mac installation help](../../INSTALL.md#if-macos-blocks-the-app)

## 自動検証 / Automated verification

Apple Siliconで504件のテストと12件のサブテストが成功し、他OS専用の8件をスキップしました。配布用ZIPの展開後と本番アプリの両方で、本棚の起動、カラーPDF、CBZ、同梱エンジンによる3ページの2倍補正を確認しました。今回は自動検証のみです。

Built from [`a7012e93f`](https://github.com/jydie5/MangaCrisp/commit/a7012e93fe06d67175e51545c361a87bed37617d) on `main`. The source suite passed 504 tests and 12 subtests, with 8 platform-specific skips. Both the extracted and installed apps passed signature and launch checks, opened a color PDF and a CBZ, and produced 2× corrections for all three demo pages. The release used automated checks only.

ZIP SHA-256 `c758e455963ed3cf6b28ef4992f5f793dce2afd155a01d96b0df66e840a20e2d`
