# macOS開発引き継ぎ

[English](macos-handover.md)

Windows側の作業がPR #27まで先行したあと、macOSでMangaCrisp開発を再開するための
引き継ぎです。Macでは必ず最新の`origin/main`から続けてください。古いMac側チェックアウトで
共有ファイルを上書きしてはいけません。

## macOS Beta 0.7.1b0.9（2026-12-28）

[リリース手順と結果](../releases/macos-beta-0.7.1b0.9.md) · [他OS向けの確認項目](reader-parity.ja.md) · [ビルド方法](../../packaging/macos/README.md)

アプリのソースはmainの `61db0ea`。共通の紙めくり、区間ずらし、大容量書庫と読み取り専用WebDAVはWindows・Linuxでも実機確認が必要。OpenCVはオプションで、音声ブリッジはMac用。音声での実操作と家庭内NASは未確認。EPUBは含めない。iOSは開発画面だけを掲載し、配布物・ソースは別管理。

公開後にGitHubから再取得したZIPは配布原本とバイト単位で一致し、SHA-256も確認済み。今回のビルド専用環境、中間生成物、検証用のアプリとZIP、撮影用の一時ファイルを削除し、空き容量が約1,709 MiB増加。整理後に本番アプリの署名検証と起動テストに合格した。

## 前回のMacリリース（2026-12-24）

[Apple Silicon版 b0.8](../releases/macos-beta-0.7.1b0.8.md) から起動時の自動再開が既定でオンです。
実装は PR #99。自動テスト512件とサブテスト12件が成功、8件をスキップしました。Mac実機での利用者確認も合格しました。
配布ZIPとチェックサムは公開後の再取得で一致しました。アドホック署名で未公証です。
前版、ビルド中間物、一時環境、検証用本棚を整理し、空き容量は約877 MiB増加しました。整理後に本番アプリの署名と起動を再確認しました。
[Windows・Linuxへの引き継ぎ](auto-resume-platform-handover.ja.md)

## 前回のMacリリース（2026-12-19）

[Apple Silicon向けBeta 0.7.1b0.7](../releases/macos-beta-0.7.1b0.7.md)は
`main` の `a7012e93f` から作成しました。Windows Preview b0.9で公開した縦読み、
ページ内の位置からの再開、読書ショートカット13項目の変更、重複候補の確認、
外部画像の再接続を収録しています。初期設定は見開きです。EPUBは別ブランチで開発中です。

自動テストは504件とサブテスト12件が成功し、他OS専用の8件をスキップしました。
Cocoaでの初回実行ではフォーカスに関する6件が失敗しました。ウィンドウのアクティブ状態を
確認したうえで、同じテスト群を変更せずに単独で再実行し、108件とサブテスト7件が成功しました。
AIを無効にした合成画像の2分間の負荷試験では、665回の移動すべてで計測時に画像を表示できました。
別のQtオフスクリーン試験ではReal-CUGANが6枚を補正し、原画比較の前後でページと縦位置を維持しました。
実際のモニターでの滑らかさは未評価です。

配布用ZIPのエンジン、ライセンス、収録ファイル、署名を確認しました。展開後と本番の両方で、
隔離本棚の起動、カラーPDFとCBZの読み込み、3枚の2倍補正が成功しました。今回は自動検証のみです。
アドホック署名版でAppleの公証は受けておらず、Gatekeeperの判定は拒否でした。[初回起動の手順](../../INSTALL.ja.md#開発元を確認できないと表示される場合)

[公開したZIPとチェックサム](https://github.com/jydie5/MangaCrisp/releases/tag/macos-beta-0.7.1b0.7)を再取得し、両方とも配布元のファイルとバイト単位で一致しました。
旧アプリ、ビルド中間物、配布用ZIPのローカルコピー、検証データ、一時仮想環境を削除し、
空き容量が約795 MB増えました。整理後に本番アプリの署名検証と `--smoke-test` が再度成功しました。

## 以前の公開チェックポイント（2026-12-02）

macOS Beta `0.7.1b0.6`は受入済みのApple Silicon向けMacリリースです。受入に使った正確なアプリの
ソースは`4ac7a0b`で、公開tagは`main`から作成する`macos-beta-0.7.1b0.6`です。

読書設定（`P`）から横スライド、紙めくり、フェード、即時切替を選べます。本棚の画質比較デモは
同梱のクリーンな原画3枚を本棚へ登録せずに開きます。`O`は原画／補正版に対応する表示cacheキーを
切り替えますが、物理ページとviewportを維持します。表示中の補正・デコードを優先して空フレームを避けます。
Comic EPUB、Web漫画の連続スクロール、iOS/iPadOSは含みません。Windows Preview b0.7とLinux Preview b0.4の
リンクは変更せず、各OSで別途buildと受入を行います。

共通suiteは**453成功、8スキップ、12 subtests成功**でした。本番bundleのidentity、ad-hoc署名、展開後起動、
インストール済み`--smoke-test`を通過し、空の隔離本棚でReal-CUGAN補正、表示cache再利用、`O`切替、
02／03ページ移動、本棚へ戻って再度開く操作を確認しました。ユーザーはMacリリースを受け入れ済みです。
クリーンな画質ラボ画像のギャラリーは[リリース文書](../releases/macos-beta-0.7.1b0.6.md)を参照してください。

公開macOS CIはmacOS 14 runnerが未対応のためcheckout前にcancelされました。テスト失敗ではありません。
今回のリリースの証跡は対象Macでの検証です。配布物はad-hoc署名のみで、notarizationは未実施です。

## 以前の公開チェックポイント（2026-10-25）

[macOS Beta 0.7.1b0.5](../releases/macos-beta-0.7.1b0.5.md)は、受入済みmain `b062dda`から
読了状態・一括変更、同じ本棚の読書記録バックアップ、しおりラベル／メモ、操作定義共通化、
同じIDの再登録時の履歴保護を収録しました。414テスト、8スキップ、12 subtests成功。
配布監査と展開後起動、生成カラーPDF、実GPU補正、読書画面の操作を確認しています。
利用者から統合Mac候補の受入と公開承認を受領済みです。ad-hoc署名でnotarizationは未実施です。
Windows b0.7は公開済み、Linux b0.4はこれらの機能を含みません。Comic EPUBは対象外です。
日英ギャラリーは一時的なデモ本棚と生成メモだけで撮影しました。
[読書記録の引き継ぎ](reading-records-handover.md)も参照してください。

## 現在の配布チェックポイント（2026-10-24）

Apple Silicon向け
[`macos-beta-0.7.1b0.4`](../releases/macos-beta-0.7.1b0.4.md)が現行のmacOS配布版です。
作業ツリーのSHAではなくrelease tagをソース参照とします。本棚検索、物理ページ番号ジャンプ、
しおり、本ごとの読書状態復元、ズーム／パン、遅延ページ一覧、処理済みページ探索の遅延化と
ZIP展開先の物理ページ単位分離を収録します。Comic EPUBは含みません。

macOSの統合共有suiteは**367成功、8スキップ、12 subtests成功**でした。Apple Siliconのローカル候補は
配布監査、起動smoke、対話UI確認を通過し、利用者はおおむね問題ないと確認しています。配布版は
ad-hoc署名のみで、Developer ID署名・notarizationは未実施です。

Windows／Linuxのダウンロード配布物はこのmacOSリリースで更新していません。将来の各OS版は対象OSでbuildし、
高DPI入力、Windows／LinuxのCtrl＋ホイール、実GPU、LinuxのWayland／X11を記録してください。
作業は最新の`origin/main`から開始し、[次期機能引き継ぎ](next-features-handover.md)と
[共通UX引き継ぎ](ux-maintenance-handover.ja.md)を読んでください。

## 前回の配布チェックポイント（2026-10-20）

Apple Silicon向け`macos-beta-0.7.1b0.3`を、PR #53/#54を統合した`main`から公開しました。
本棚・読書設定・中央操作パネル・H/?ヘルプのUI/UX更新と、補正・キャッシュの修正を含みます。
自動テスト274成功・8スキップ・12サブテスト成功。配布監査、ad-hoc署名、展開後の起動と
カラーPDF表示も確認しました。Developer ID署名・notarizationは未実施です。
現行のクロスプラットフォームpreviewは、`d7bbf50`の`main`から作成した
[`windows-preview-0.7.1b0.5`](../releases/windows-preview-0.7.1b0.5.md)と
[`linux-preview-0.7.1b0.4`](../releases/linux-preview-0.7.1b0.4.md)です。いずれもDevelopment Previewで、
正式版ではありません。以前のWindows b0.4／Linux b0.3は履歴・ロールバック用の成果物として変更せず残します。
2026-10-20の一般的なネイティブ成功報告とOSごとの残りの証跡は
[共通引き継ぎ](ux-maintenance-handover.ja.md)に記録しています。
[リリース文書](../releases/macos-beta-0.7.1b0.3.md)と
[UIの戻し方](reader-controls-checkpoint.md)も残しています。リリース文書はクリーンなdemoギャラリーと
[撮影手順](../images/README.md)を参照します。

## 過去のチェックポイント（2026-08-15以降）

- 最低限必要な共通チェックポイントはcommit `9f463c0`（PR #27）です。この引き継ぎ自体が
  mainへ入るとさらに先のcommitになるため、固定commitへ戻らず最新のremote headを使います。
- 前回のmacOS配布版はApple Silicon向け`macos-beta-0.7.1b0.2`（2026-10-01、PR #42時点の
  mainからビルド）です。`v0.7.1-beta`を置き換え、Linux preview `0.7.1b0.2`と同じ
  共通ソースです。
- この過去のチェックポイント時点のWindows配布版はDevelopment Preview
  `windows-preview-0.7.1b0.4`でした。上書きせずロールバック用に残します。
- PR #27は全ソーステスト（`99 passed, 3 skipped`）、macOS source/package CI、Windowsの
  portable build、配布監査、開発環境なしの展開スモークテストを通過しました。
- Windows b0.4のヒューマンチェックで2キー操作を確認済みです。Windowsは
  `Alt+C`／`Alt+U`、macOSは従来どおり`Option+C`／`Option+Z`です。
- PR #44（2026-10-15、`core/reader-bookshelf-ux`）でMac側から読書・本棚UXメンテナンスを
  mainへ入れました。確認はmacOSのみです。Windows／Linuxの確認項目は
  `ux-maintenance-handover.ja.md`にあります。

macOS作業前にmainをpullしてください。既存のmacOS release assetは置き換えません。製品
バージョンを変えないmacOS更新は、Windows／Linuxのpreview tagと同様に
`macos-beta-<version>.<n>`のtagで公開します。新しいmacOS
配布物は別のversion/tagとリリース判断で公開します。

## Windows先行作業でmainへ入った内容

### Windows固有

- `src/mangacrisp_app/platform/capture_windows.py`に固定範囲キャプチャとWindows
  `RegisterHotKey`処理があります。
- 撮影中のWindows controllerはタスクバーへ最小化して残ります。macOSは従来の非表示と
  Dockからの復帰を維持します。
- Windowsの既定は`Alt+C`／`Alt+U`で、3キーの代替presetも残しています。
  macOSのshortcutは変更していません。
- Windows packaging、来歴、検証、preview公開はWindows専用ファイルにあります。
  MacからWindows配布物を再ビルド・公開しません。

### OS共通

- 連番キャプチャと単ページ表示は共通機能です。画面取得、global shortcut、window復帰だけを
  OS別にしています。
- `src/mangacrisp_app/cache_utils.py`に共通PNG cache整理処理を追加しました。
- PDF描画cacheとAI補正cacheはそれぞれ最大2 GiBです。30日以上未使用の項目を整理し、
  読書中のfileは保護します。
- cache再利用時に更新時刻を進め、最後に使った時期に基づいて整理します。
- 強制終了で残った管理本の`.import-*`／`.backup-*`を次回起動時に削除または復元します。
  利用者の本やcapture sessionをcache扱いしません。
- 連番キャプチャのsession folderとPNGは利用者の成果物なので自動削除しません。
- README上部に任意の開発支援を表示し、`.github/FUNDING.yml`からGitHubのSponsorボタンにも
  同じBuy Me a Coffeeを表示します。支援による機能解放はありません。

## Macでの安全な同期手順

最初にworktreeがcleanか確認します。未保存のMac作業を破棄するresetは使いません。

```bash
git status --short
git fetch origin
git switch main
git pull --ff-only origin main
uv sync --extra dev --extra app
uv run pytest -q
uv run python -m mangacrisp_app.main --smoke-test
git switch -c macos/<作業名>
```

未mergeのMac branchがある場合は`origin/main`をfetchし、差分を確認して意図的にrebaseまたは
mergeします。共有fileの競合では両OSの動作を残してください。古い`viewer.py`、
`bookshelf.py`、`library.py`、`page_provider.py`をfile単位で採用して解決してはいけません。

## 同期直後のmacOS確認

`demo/`の再配布可能素材と生成したcolor PDFだけを使います。

1. 本棚を起動し、既存library metadataを正常に開けることを確認します。
2. demo archiveとcolor PDFを開き、見開き／単ページ（`V`）、ページ送り、原画／補正版（`O`）で
   colorからモノクロへ変化しないことを確認します。
3. 画面収録権限を許可して連番キャプチャを開始し、`Option+C`撮影、`Option+Z`取消、Dockからの
   controller復帰、color PNGとCBZ／ZIPの正しい順序を確認します。
4. 補正しながら複数ページを開き、readerを再起動してcacheを再利用できることを確認します。
   新しい整理処理が読書中のpageを消してはいけません。
5. `キャッシュを削除`でPDF描画／AI補正cacheだけが消え、本棚の管理本が残ることを確認します。
6. Helpを開き、project linkと任意の支援linkが動くことを確認します。

ここまで通ればWindows作業をMacで再実装する必要はありません。macOSだけのregressionは
`macos/<作業名>`、共通修正は`core/<作業名>`で扱います。

## 競合に注意する共有file

| File | 現在の責務 |
|---|---|
| `src/mangacrisp_app/bookshelf.py` | 共通本棚とOS別capture window復帰 |
| `src/mangacrisp_app/viewer.py` | 共通reader、単ページ、補正schedule、AI cache整理 |
| `src/mangacrisp_app/library.py` | 管理取り込み、DB、削除、中断取り込み復旧 |
| `src/mangacrisp_app/page_provider.py` | color保持のlazy PDF描画と上限付きcache |
| `src/mangacrisp_app/cache_utils.py` | 使用中fileを保護するsize／age共通整理 |
| `src/mangacrisp_app/capture/` | 共通session、review、採番、packaging |
| `src/mangacrisp_app/platform/capture_macos.py` | macOS権限と画面取得 |
| `src/mangacrisp_app/platform/capture_windows.py` | Windows画面取得、global hotkey、preset |

既存のplatform境界がある処理を共有readerのOS分岐へ戻したり、Windows処理をmacOS adapterへ
移したりしません。

## デプロイ完了時の後片付け

このMacの通常版への反映でも、GitHub公開でも、ビルドに使った一時ファイルの削除までが担当者の作業範囲です。
通常版の `dist/MangaCrisp.app` と確認・公開に使う配布物を確保したうえで、
ビルド中間物、旧テスト版、検証用の一時本棚、使い終えた作業専用の `.venv` を片付けます。
最後に残した通常版を起動し、結果と回収容量を引き継ぎに記録してください。[全OS共通の完了手順](cross-platform-workflow.md#deployment-cleanup)

2026年12月2日のローカル反映では、ページ送りと画質比較デモを含む `4ac7a0b` を通常版へ配置しました。
旧テスト版、過去の配布物、作業用ビルド環境と検証用一時ファイルを整理し、ボリュームの空き容量は約3.2 GB増加しました。
整理後に通常版の署名検証と起動スモークテストを通過しました。Macの実機受入とb0.6のリリース承認は完了し、
tagとassetの公開作業は`main`から行います。

## 残るリリース境界

- macOS署名／notarizationはmacOS側のリリース作業です。
- Windows正式版にはIntel／AMD Vulkan証跡と別のclean Windows account確認が残っています。
  これはmacOSのsource開発を妨げません。
- 配布物は対象OSでbuild・検証します。
- tagとrelease assetはmainから作り、既存prerelease assetを新しいsourceのものとして
  上書きしません。
