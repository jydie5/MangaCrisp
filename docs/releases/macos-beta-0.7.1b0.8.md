# MangaCrisp for macOS — Beta 0.7.1b0.8

Apple Silicon · [Download the standalone ZIP](https://github.com/jydie5/MangaCrisp/releases/download/macos-beta-0.7.1b0.8/MangaCrisp-v0.7.1b0.8-macos-apple-silicon-standalone.zip) · [SHA-256](https://github.com/jydie5/MangaCrisp/releases/download/macos-beta-0.7.1b0.8/MangaCrisp-v0.7.1b0.8-macos-apple-silicon-standalone.zip.sha256)

## 読んでいた本の続きから起動

本を開いたまま `⌘Q` で終了すると、次の起動で同じ本の続きから読めます。縦読みではページ内の位置まで復元します。

- **更新後の初回**は本棚が開きます。本棚から本を選び、途中まで読んでアプリを終了すると、次回から自動で再開します。
- **次回は本棚から始めたいとき**は「本棚へ」で戻ってから終了します。画質比較デモも自動再開の対象外です。
- **毎回本棚から始めたいとき**は、本棚の **… → 起動時に読書を自動再開** のチェックを外します。本ごとの読書位置は引き続き保存されます。
- 外付けドライブを外した場合など、本が見つからなければ本棚に戻ります。確認中は「本棚へ戻る」で中止できます。次の起動時に同じ本を探し続けることはありません。

Appleの公証を受けていないアドホック署名版です。EPUBは未対応です。[Mac版のインストール手順](https://github.com/jydie5/MangaCrisp/blob/main/INSTALL.ja.md) · [前のMac版](https://github.com/jydie5/MangaCrisp/releases/tag/macos-beta-0.7.1b0.7)

## Resume reading on startup

Quit with a library book open and MangaCrisp reopens it at the saved page. Vertical reading also restores your position within the page.

- **First launch after upgrading** opens the shelf. Open a book there and quit while reading to resume it next time.
- **To start on the shelf next time**, return to the shelf before quitting. The Image Quality Demo also leaves you on the shelf at the next launch.
- **To always start on the shelf**, uncheck **… → Resume reading on startup** in the bookshelf. Each book still remembers its reading position.
- If a book is unavailable, MangaCrisp returns to the shelf and skips further automatic attempts. Choose **Back to Bookshelf** to cancel a slow location check.

This Apple Silicon beta bundles Real-CUGAN. It uses an ad-hoc signature without Apple notarization. EPUB is unsupported. [Mac installation help](https://github.com/jydie5/MangaCrisp/blob/main/INSTALL.md#if-macos-blocks-the-app)

## 検証 / Verification

Apple Siliconで512件のテストと12件のサブテストが成功し、8件をスキップしました。本番アプリで検証用の本棚を使い、2回続けて同じページからの再開と、移動した本が見つからない場合の本棚への復帰を確認しました。

Macユーザーによる動作確認も完了しました。

Mac human acceptance passed. The Qt offscreen suite passed 512 tests and 12 subtests with 8 skips. Native Mac checks covered repeated automatic resume, explicit shelf startup, a moved source, color PDF, CBZ and bundled 2× enhancement. The extracted ZIP and installed app passed signature verification and startup checks.

SHA-256 `d9832e628b9a33742110e59fb6901f32d5f9a57fb91a82abe91753ae7b032105`
