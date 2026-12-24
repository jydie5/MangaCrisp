# Windows / Linux 作業者向け引き継ぎ

## 対象

macOS Beta 0.7.1b0.8 の共有機能「起動時の読書自動再開」です。実装元は
`3331f6a`（`core/auto-resume`、当時の `origin/main` `3ec97f0` から作成）です。
[PR #99](https://github.com/jydie5/MangaCrisp/pull/99) を含む最新の `origin/main` から各OSの作業を始めてください。
現在の配布版は [Windows Preview b0.9](windows-handover.md) と [Linux Preview b0.4](linux-handover.ja.md) のままです。
この書面のMac結果はMac実機でのヒューマンチェック合格を含みますが、Windows/Linuxの受入結果ではありません。

## 共有動作

- 初期状態は自動再開オンです。`settings.json` に `startup` がない既存環境もオンとして扱います。
- 本棚の **… → 起動時に読書を自動再開** で、オン／オフを切り替えます。
- 本棚に登録した本を開いたまま通常終了すると、`startup.book_id` にその本のIDを保存します。起動時の自動再開は `startup.auto_resume` で制御します。
- 次回起動は保存済みの本を開き、既存の読書状態からページ、見開き／単ページ、方向、画質を復元します。縦読みではページ内の相対位置も復元します。
- 「本棚へ」で読書画面を閉じてから終了した場合、画質比較デモを閉じずに終了した場合は自動再開しません。
- 本棚の `--bookshelf` 起動はその一回だけ自動再開をスキップします。自動再開設定自体はオンのままです。
- 保存先が移動・削除・アクセス不可になった場合は本棚へ戻り、確認済みの本のIDを次回へ持ち越しません。確認中の画面には「本棚へ戻る」があります。
- オフでも本ごとの読書位置保存は維持され、手動で本を開けば続きから読めます。

実装は共有コードです。主な変更箇所は `src/mangacrisp_app/bookshelf.py`、
`src/mangacrisp_app/quality_settings.py`、`src/mangacrisp_app/viewer.py`、
`src/mangacrisp_app/i18n.py` と `test/test_startup_resume.py` です。設定保存は既存設定を
保持する原子的な更新を使います。読書DBスキーマ、読書記録JSON、キャッシュ形式は変更していません。


## 各OSでの開始手順

共有PRのマージ後に、各OS自身で以下を実行します。古いMac版や別OSのバイナリをコピーして使わないでください。

```bash
git fetch origin
git switch main
git pull --ff-only origin main
git switch -c windows/auto-resume-check   # Windows
# または git switch -c linux/auto-resume-check
uv sync --extra dev --extra app
uv run pytest -q
```

WindowsはWindows上で `scripts/build_windows_app.py` と配布監査を実行し、展開した
portable ZIPを別のテスト用プロファイルで起動してください。LinuxはUbuntu 24.04以上の
x86_64上で `uv run python scripts/build_linux_app.py` を実行し、tar展開後のアプリを確認してください。
既存の `windows-handover.md`、`linux-handover.md`、各OSのインストール手順にある監査と
エンジンの入手元とチェックサム確認の手順を省略しないでください。

## Windows実機チェック

個人ライブラリを使わず、`demo/` の再配布可能な素材と一時の外部画像フォルダーを使います。

1. 初回起動が本棚になることを確認する。
2. 本を開いて途中のページまで移動し、Alt+F4 とウィンドウの閉じるボタンでそれぞれ終了して再起動する。同じ本とページから始まることを確認する。
3. 読書画面の「本棚へ」で戻ってから終了し、次回は本棚になることを確認する。
4. 自動再開をオフにして読書中に終了し、次回は本棚になることを確認する。オフのまま本を手動で開くと保存ページへ戻ることも確認する。
5. `P` から縦読みを有効にできるビルドでは、ページ内をスクロールした位置を保存して再開する。見開き／単ページへ戻る操作も確認する。
6. 外部画像フォルダーを一時的に移動して起動し、本棚へのフォールバックと再開対象IDの消去を確認する。元に戻した後、勝手に再試行しないことを確認する。
7. `--bookshelf` 起動、画質比較デモ、ページ送り、全画面、DPI、入力フォーカス、原画／補正比較、GPU補正を既存のWindows受入項目と合わせて確認する。

Windowsの結果にはOS、Python/PySide6、GPU、表示倍率、DPI設定、
パッケージSHA-256、テスト数、スキップ数、実機チェック結果を記録してください。Macの成功をWindowsの証跡として扱わないでください。

## Linux実機チェック

Ubuntu 24.04以上のx86_64で、clean installまたは専用ユーザー環境を使います。

1. tar展開後の初回起動が本棚になることを確認する。
2. X11とWaylandの各セッションで、読書中終了→同じ本・ページから自動再開を確認する。
3. 「本棚へ」から終了した場合、自動再開オフの場合、画質比較デモの場合が本棚起動になることを確認する。
4. 縦読み対応ビルドではスクロール位置の再開、見開き／単ページ切替、ホイール・ドラッグ・倍率を確認する。
5. 外部画像フォルダーの移動、PDF、CBZ、RAR/7z、CPU/Vulkan、実GPU、画面倍率を既存のLinux受入項目と合わせて確認する。
6. GLib/gvfs、portal、Wayland/X11、Vulkanドライバーの警告を隠さず、stdout/stderrと依存状態を保存する。

Linuxの結果にはディストリビューション、デスクトップ、セッション種別、GPU/ドライバー、倍率、
パッケージSHA-256、テスト数、スキップ数、実機チェック結果を記録してください。CIやMac実機の成功だけでLinux受入を宣言しないでください。

## Macで確認済みの範囲

Macでは共通テストが **512 passed、8 skipped、12 subtests passed** でした。隔離した本棚で、
2回連続の自動再開、`--bookshelf` の一回スキップ、移動した保存先の本棚フォールバック、カラーPDF、CBZ、
同梱エンジンの2倍補正を確認し、ユーザーのヒューマンチェックにも合格しています。
これはWindows/Linuxのテスト・GPU・表示・パッケージの証跡ではありません。

## リリースと境界

- 各OSの配布物は各OSでビルドし、検証後に専用のpreviewタグとリリースを作成する。既存のWindows/Linux公開版のタグ・資産を上書きしない。
- 共有PRのマージ前に各OSのリリースを作らない。リリースタグは `main` から作成する。
- 今回のMac Beta 0.7.1b0.8でも **EPUB読書は未対応**。EPUB Stage Aのprobeを読書機能として案内したり、今回の作業へ接続したりしない。
- Windows/Linuxで差分が必要になった場合は、OS固有の `platform/` または `packaging/` の責務へ限定し、共有readerのOS別分岐を増やさない。

## 完了時の整理

対象OSの配布ZIP/tar、チェックサム、検証ログを確認した後、`build/`、`dist/` の中間物、展開先、
一時ライブラリ、使い捨て仮想環境を削除します。現在のインストール済みアプリ、ユーザーライブラリ、
設定、キャッシュ、ロールバック用配布物は保持してください。削除対象と回収容量を記録し、整理後に
インストール済みアプリをもう一度起動して結果を引き継ぎ書へ追記します。
