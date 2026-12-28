# Windows Preview 0.7.1b0.11 — Interactive paper turns / 紙めくり（2026-12-28）

Drag a fitted page to turn it and read large ZIP/CBZ books without extracting every page up front. Startup resume from b0.10 is included.

Windowsでも全体表示でのドラッグによる紙めくりと、大容量ZIP・CBZの必要なページだけの展開に対応しました。[Details / 詳細](docs/releases/windows-preview-0.7.1b0.11.md)

# macOS Beta 0.7.1b0.9 — Interactive paper turns / 紙めくり（2026-12-28）

Choose Page curl and drag a fitted page to peek, release or turn. Try Fast correction and read large ZIPs without unpacking the entire book up front.

「紙めくり」を選び、全体表示で横にドラッグ。途中で離すと元のページに戻ります。OpenCVの高速補正、区間ごとの見開き調整、大容量ZIPの遅延展開にも対応しました。

[配布と検証 / Release details](docs/releases/macos-beta-0.7.1b0.9.md)

# macOS Beta 0.7.1b0.8 — Resume reading on startup / 起動時に読書を自動再開 (2026-12-24)

Quit with a library book open to resume it next time. To always start on the shelf,
uncheck **… → Resume reading on startup**. The first launch after upgrading opens the shelf.

読書中に終了すると、次回はその本の続きから始まります。初期設定はオンです。
毎回本棚から始めるには「… → 起動時に読書を自動再開」のチェックを外します。
[配布と検証 / Release details](docs/releases/macos-beta-0.7.1b0.8.md)

# macOS Beta 0.7.1b0.7 — Vertical reading / 縦読み (2026-12-19)

Select Vertical in Reading Settings to scroll continuously and resume within a page.
You can now edit 13 reader shortcuts, find possible duplicates and reconnect missing external images or folders.
This Apple Silicon beta uses an ad-hoc signature. Apple notarization and manual UI review were skipped.

読書設定の「縦読み」で連続スクロールとページ途中からの再開に対応しました。
読書ショートカット13項目の変更、重複候補の確認、移動した外部画像・画像フォルダーの再接続もできます。
Apple Silicon向けのアドホック署名版です。今回は自動テストで検証しました。[Mac release notes / 配布と検証の詳細](docs/releases/macos-beta-0.7.1b0.7.md)

# Windows Preview 0.7.1b0.9 — Vertical reading / 縦読み (2026-12-12)

Continuous scrolling with local resume, 13 configurable reader commands and
read-only duplicate suggestions. Missing external images and folders can be relinked.
縦読みとページ内再開、13操作のキー編集、重複候補の表示、外部画像・画像フォルダーの保存先変更に対応しました。
[Release notes / 検証範囲](docs/releases/windows-preview-0.7.1b0.9.md)

# Windows Preview 0.7.1b0.8 — Page turns / ページ送り (2026-12-11)

Four page-turn effects via P and a three-page Image Quality Demo on the bookshelf.
本棚の画質比較デモと、読書設定（P）から選べる4種類のページ送りを追加しました。
[Release notes / 検証範囲](docs/releases/windows-preview-0.7.1b0.8.md)

# macOS Beta 0.7.1b0.6 — page turns and image-quality demo (2026-12-02)

The accepted Apple Silicon Mac release is anchored at source `4ac7a0b`. It adds
four selectable page-turn effects, a clean built-in Image Quality Demo, and
visible-first correction/cache handling while retaining the bookshelf, reading
records, bookmarks, zoom/pan and page overview. It is ad-hoc signed and not
notarized; Windows/Linux packages remain unchanged. [Full Mac release notes](docs/releases/macos-beta-0.7.1b0.6.md)

## 日本語

受入済みApple Silicon Mac版のソース来歴は`4ac7a0b`です。4種類のページ送り効果、本棚から開く
クリーンな画質比較デモ、表示中のページを優先する補正・cacheを追加し、本棚、読書記録、しおり、
ズーム／パン、ページ一覧は継続して収録します。ad-hoc署名のみでnotarizationは未実施、Windows／Linux配布物は変更しません。
[Macリリース詳細](docs/releases/macos-beta-0.7.1b0.6.md)

# macOS Beta 0.7.1b0.5 — reading records and bookmark notes (2026-10-25)

Apple Silicon now ships reading-status filters/bulk actions, same-library JSON
record backup, editable bookmark labels/notes and reimport-history protection.
The user accepted the Mac build. Clean English/Japanese screenshots use only
the redistributable Pepper&Carrot demo in a temporary library.

Mac版へ読了管理・読書記録バックアップ・しおりメモを収録しました。
Windows b0.7は公開済み、Linux b0.4は未更新です。Comic EPUBは含みません。
このMacベータはad-hoc署名済み、Developer ID署名・notarization未実施です。

[Mac release notes / 詳細](docs/releases/macos-beta-0.7.1b0.5.md) ·
[Windows handover](docs/development/windows-handover.md) ·
[Linux引き継ぎ](docs/development/linux-handover.ja.md)

# Windows Preview 0.7.1b0.7 — reading records and bookmark notes (2026-10-25)

PRs #77–#81 are merged in dependency order. Windows now ships reading-status
filters/bulk actions, same-library reading-record backup, editable bookmark
labels/notes, shared action definitions and reimport-history preservation.
The user accepted the Windows candidate; the unchanged CI ZIP is published.
macOS/Linux downloads are unchanged. This is an unsigned Development Preview.

依存順にmainへ統合し、Windowsの実機確認を受けた読書記録・しおりメモ版を公開しました。
バックアップは同じ本棚の記録用で、別PCへの本棚移行ではありません。

[Windows release notes / 詳細](docs/releases/windows-preview-0.7.1b0.7.md) ·
[Linux continuation / Linux引継ぎ](docs/development/linux-handover.ja.md)

# Windows Preview 0.7.1b0.6 — navigation and page overview (2026-10-25)

Bookshelf discovery, page jumps, bookmarks, per-book settings, zoom/pan and lazy
page overview now ship on Windows, with processed-page and ZIP cache fixes.
The unchanged Windows-native CI artifact was checksum-verified and its
sanitized startup repeated; the user confirmed startup, overview selection,
zoom and fit. This is an unsigned Development Preview, not stable certification.

Windows版へ本棚検索・ページ移動・しおり・状態復元・ズーム／パン・遅延ページ一覧を収録しました。
CI成果物をそのまま配布し、利用者から起動・一覧選択・拡大と全体復帰の確認を受領しています。
Linux配布物は未更新です。

[Windows release notes / 詳細](docs/releases/windows-preview-0.7.1b0.6.md) ·
[Linux handover / Linux引継ぎ](docs/development/linux-handover.ja.md)

# UI/UX and minor fixes — platform previews (2026-10-20)

The updated UI is available in macOS Beta 0.7.1b0.3, Windows Development Preview
0.7.1b0.5, and Linux Preview 0.7.1b0.4. Windows and Linux native operation was
reported by the user on 2026-10-20; individual hardware/session evidence remains
recorded separately. The README now shows clean English/Japanese screenshots
using only the CC BY 4.0 Pepper&Carrot demo in a temporary library.

各OSのUI/UX・軽微なバグ修正を公開しました。2026-10-20にWindows／Linuxの利用者による
実機動作確認を受領し、READMEにはデモ専用本棚で撮影した日英の画像を掲載しています。

- [macOS Beta 0.7.1b0.3](docs/releases/macos-beta-0.7.1b0.3.md)
- [Windows Preview 0.7.1b0.5](docs/releases/windows-preview-0.7.1b0.5.md)
- [Linux Preview 0.7.1b0.4](docs/releases/linux-preview-0.7.1b0.4.md)
- [Screenshot provenance and reproduction / 撮影手順・出典](docs/images/README.md)

# MangaCrisp for macOS — Beta 0.7.1b0.3

UI/UX features and minor bug fixes: refreshed bookshelf and settings, on-demand
translucent controls with shortcut badges, modern H/? help with Escape/outside
click dismissal, and reliable correction/cache reuse during navigation.
High-quality correction now prevents false colors using accurate synchronization.

本棚・読書設定を刷新し、中央クリックの操作パネルとショートカット表示を追加しました。
H/?のヘルプはEsc・外側クリックでも閉じられます。高画質補正の偽色、前後移動時の
補正とキャッシュを改善しました。下部の常時操作バーはありません。

This is an Apple Silicon beta, ad-hoc signed without Apple notarization.
Windows/Linux previews now include the same UI; see the current platform releases above.
Apple Silicon向けベータです。Windows／Linuxも同じUIを含むプレビューを公開しています。

[Full release notes / 詳細](docs/releases/macos-beta-0.7.1b0.3.md)

# MangaCrisp for macOS — Beta 0.7.1b0.2

This macOS update is built from the same shared source as the Linux preview
0.7.1b0.2 and replaces `v0.7.1-beta` as the current macOS download.

## Changes

- Limit the PDF render and AI enhancement caches to 2 GiB each and prune entries unused for more than 30 days.
- Clean up or restore interrupted imports at the next launch.
- Retry RAR/CBR extraction with an external tool when the RAR reader cannot decompress an archive.
- Split multi-volume archives into one book per volume with only that volume's pages.

## 日本語

- PDF描画キャッシュとAI補正キャッシュをそれぞれ最大2 GiBに制限し、30日以上未使用の項目を整理します。
- 中断した取り込みを次回起動時に片付けるか元へ戻します。
- RARを展開できない場合、外部ツールでRAR／CBRの展開を再試行します。
- 複数巻をまとめたアーカイブを、巻ごとに1冊ずつその巻のページだけで取り込みます。

Linux版Preview 0.7.1b0.2と同じ共通ソースからビルドした、現在の最新のmacOS版です。
実機キャプチャのヒューマンチェックはこの版では繰り返していません。

詳細は[リリース文書](docs/releases/macos-beta-0.7.1b0.2.md)を参照してください。

# MangaCrisp v0.7.1-beta

This macOS beta adds manual sequential screen capture and a Single Page reader
layout for captured images that already contain a complete spread.

## Changes

- Capture a fixed screen region to numbered, color-preserving PNG files with `Option+C`.
- Undo the last capture with `Option+Z` and reuse its page number.
- Keep MangaCrisp hidden while capturing and restore the controller from the Dock.
- Finish capture after pending saves complete, producing one CBZ/ZIP with optional bookshelf import.
- Prevent repeated completion from creating duplicate archives or bookshelf entries.
- Keep source PNG files after packaging.
- Toggle **Spread (2 images)** and **Single Page (1 image)** with `V`.
- Apply original/enhanced comparison and AI enhancement in Single Page layout.

## 日本語

- `Option+C`で固定範囲をカラー連番PNGへ保存するmacOSキャプチャを追加しました。
- `Option+Z`で直前取消を行い、同じページ番号で撮り直せます。
- 撮影中はMangaCrispを隠し、DockからCapture画面だけを復帰できます。
- 保存待ちを確定してからCBZ／ZIPを1個作り、本棚へ登録できます。
- 完成ボタン連打による重複アーカイブと重複本棚登録を防止しました。
- 完成後も元の連番PNGを保持します。
- `V`キーで見開き表示と単ページ表示を切り替えられます。
- 単ページ表示でも原画比較とAI補正を利用できます。

権利または許諾を持つ画面だけにキャプチャを使用してください。初回はmacOSの
画面収録許可とアプリ再起動が必要です。Apple Silicon Macで86枚の連続撮影を含む
実機確認を完了しています。

詳細は[リリース文書](docs/releases/v0.7.1-beta.md)を参照してください。

# MangaCrisp v0.7.0-beta

This macOS beta adds local PDF reading, safer archive imports, bounded PDF
render caching, and privacy-safe diagnostics.

## Changes

- Add PDF files through drag and drop or the file picker.
- Copy the source PDF into the managed library and generate only its cover at import time.
- Render PDF pages on demand in color, then reuse them through a bounded disk cache.
- Keep the existing spread, fullscreen, mouse, resume, and Real-CUGAN comparison behavior for PDF books.
- Reject unsafe archive paths, excessive member counts, oversized entries, and extreme compression ratios.
- Stage archive imports so a failed extraction does not replace a working managed copy.
- Back up an existing library database before applying a schema migration.
- Add **Copy Diagnostics** and **Clear Cache** to the bookshelf menu.
- Add Apple Silicon CI coverage for source tests, standalone packaging, and packaged PDF startup.

## 日本語

- PDFをドラッグ＆ドロップまたはファイル選択から本棚へ登録できます。
- 登録時はPDF原本を管理フォルダへコピーし、表紙だけを生成します。
- 本文は必要なページだけカラーのまま描画し、上限付きキャッシュで再利用します。
- PDFでも見開き、全画面、マウス操作、読書位置、原画／Real-CUGAN補正版の比較を利用できます。
- 危険なパス、過剰なファイル数、巨大ファイル、異常な圧縮率を持つ圧縮ファイルを拒否します。
- 展開失敗時に正常な管理コピーを置き換えない段階的取り込みへ変更しました。
- DB更新前のバックアップ、診断情報コピー、キャッシュ削除を追加しました。

Apple Silicon向けstandalone ZIPにはPython、Qt、PDFium、Real-CUGAN本体、
モデル、ライセンス文書を同梱します。利用者によるPythonやuvの導入は不要です。
このベータ版はad-hoc署名済みですが、Apple Developer ID署名と公証は未実施です。

# MangaCrisp v0.6.0-beta

This beta preserves color in AI-enhanced pages and adds mouse-first reading for
right-bound manga and left-bound comics.

## Changes

- Preserve RGB color channels when displaying Real-CUGAN output.
- Remove incompatible legacy grayscale display caches automatically.
- Click the forward or backward side of the reader to turn a spread.
- Use `Shift` with a side click to move one page.
- Click the center to show or hide reading progress and file information.
- Right-click to return to the previous spread.
- Ignore drags and suppress duplicate page turns from double-clicks.
- Keep mouse behavior consistent in windowed and full-screen reading.
- Update English and Japanese help and installation links.

## 日本語

- Real-CUGAN補正版のカラー原稿をRGBのまま表示します。
- 旧版が作成した互換性のないモノクロ表示キャッシュを自動削除します。
- 読書方向に連動した左右クリックで見開きを進む／戻る操作を追加しました。
- `Shift+クリック`で1ページ単位の調整ができます。
- 中央クリックで進行情報を表示／非表示にします。
- 右クリックで前の見開きへ戻ります。
- ドラッグとダブルクリックによる意図しない複数ページ送りを防止します。

# RAIV for mac v0.4.0-beta

RAIV for mac has moved from alpha to beta. The core bookshelf, archive import,
right-bound spread reader, Real-CUGAN enhancement, bounded prefetch cache, and
Python-free standalone distribution are now in place.

## Changes since v0.3.0-alpha

- New RAIV application icon, used by the app bundle and shown in the README
- `O` shortcut to toggle the visible spread between Original and Enhanced
- `H` shortcut for help without requiring Shift
- Clickable GitHub, issue-reporting, and optional support links in app help
- Direct standalone download links near the top of both READMEs
- A18 Pro MacBook Neo compatibility assessment and physical-test checklist

## β版への移行

本棚、圧縮ファイル登録、右綴じ見開き、Real-CUGAN補正、上限付き先読み
キャッシュ、Python不要のstandalone配布が一通り成立したため、β版へ移行します。

- RAIV専用アプリアイコンを追加
- `O`キーで表示中の見開きを原画／補正版へ即時切り替え
- Shift不要の`H`ヘルプキーを追加
- アプリ内ヘルプへGitHub、不具合報告、任意支援リンクを追加
- 英語／日本語README上部へstandalone版の直接ダウンロードリンクを追加
- A18 Pro搭載MacBook Neoの互換性調査と実機テスト項目を追加

このβ版はad-hoc署名済みですが、Apple Developer ID署名とnotarizationは未実施です。
正式版までに複数のApple Silicon実機で性能と起動手順を確認します。

# RAIV for mac v0.3.0-alpha

## Highlights

- English and Japanese interface with automatic macOS language detection
- Language selector in the bookshelf header
- English bookshelf, reader controls, dialogs, keyboard help, and processing status
- Faster back-and-forth page navigation with asynchronous display decoding
- Adaptive Real-CUGAN prefetch with bounded forward, backward, memory, and disk caches
- English-first public documentation and freely licensed demo books

The standalone ZIP includes RAIV.app and the pinned Real-CUGAN engine. End users
do not need Python, uv, or a separate AI engine installation.

## 主な変更

- macOSの優先言語に追従する英語／日本語UI
- 本棚右上に言語選択を追加
- 本棚、読書設定、確認画面、ヘルプ、補正状態を英語化
- 非同期画像デコードにより前後ページ移動を高速化
- 前後ページを過不足なく保持する適応型Real-CUGAN先読み
- 英語を基本とした公開ドキュメントと自由ライセンスのデモ本

## Features

- 縦方向に画像が最大化された見開きでも、左右ページを中央の綴じ目へ寄せて表示
- 全画面表示では下部ステータス行を隠し、画像に使える縦方向の表示領域を拡大
- 先読み範囲を前方12ページ・後方4ページへ再配分し、速いページ送りへの余裕を拡大
- 原画・自然・クリーニング・高画質の4種類に整理した「かんたん」画質モード
- モデルやnoiseなどを調整できる「マニュアル」画質モード
- 名前付きカスタム画質設定の保存・読込・上書き・削除
- 読書速度と実測補正時間に応じて前方12〜24ページへ伸縮する適応先読み
- かんたんモードでは先読みの詳細ログを隠し、読書を妨げないバックグラウンド処理へ変更

## Fixes

- 先読み中のページ移動で、見開きの片側だけ補正画像になる問題を修正
- 左右の補正がそろうまで見開き全体を原画で表示し、完成後に同時切り替え
- 古い先読み処理が完了してから現在位置へ追従する際の結果混入を防止
- 補正キャッシュと表示用キャッシュを現在位置周辺へ限定し、無制限なディスク増加を防止
- ウィンドウ終了時にタイマー、イベント監視、縮小画像キャッシュを解放
- 前後移動のたびに先読みを破棄していた処理を廃止し、補正済みページ間の往復を高速化
- 表示画像の予熱とキャッシュ整理を操作停止後へ移し、キー入力中の引っ掛かりを低減
- 補正済みディスクキャッシュを後方12ページまで保持し、短い読み返しでの再補正を防止
- PNG読込、グレースケール変換、高品質縮小を表示スレッドから分離
- 補正版が未予熱でも原画見開きを先に表示し、補正版が左右揃ってから同時に差し替え
- 15〜19MBの実画像でキー応答0.68ms、初回見開き表示15.57msを確認
- 読書位置のSQLite保存を350msデバウンスし、連続ページ送り中の同期書込みを廃止

## Next

今後の設計と実装順は[ROADMAP.md](ROADMAP.md)に記載します。

# RAIV for mac v0.2.0-alpha

一般ユーザーがPythonやターミナル操作なしで試せるstandalone版です。

## 主な変更

- 公式Real-CUGAN 20220728 macOS実行ファイルとモデルを同梱
- 公式ZIPと実行ファイルをSHA256で検証する再現可能なビルド
- Real-CUGAN、モデル、ncnn、libwebp、MoltenVK、LLVM OpenMPのライセンス全文をアプリへ収録
- 原画／補正版チェック切り替え時の表示キャッシュを破棄し、即時再描画
- 比較チェックの表示を`原画を表示（OFFで補正版）`へ明確化
- 一般ユーザー向け日本語READMEとインストールガイド

## ダウンロード

`RAIVformac-v0.2.0-alpha-macos-apple-silicon-standalone.zip`をダウンロードしてください。Python、uv、Real-CUGANの個別インストールは不要です。

## 初回起動

このα版は署名・Apple notarization未実施です。ZIPを展開して`RAIV.app`をアプリケーションへ移動し、初回だけControlキーを押しながらクリックして`開く`を選んでください。

## 対象環境

- Apple Silicon Mac
- macOS 13以降を推奨

## ライセンス

RAIV for mac本体はMIT Licenseです。同梱物の由来とライセンスは`THIRD_PARTY_NOTICES.md`およびアプリ内の`Contents/Resources/licenses/`を参照してください。
