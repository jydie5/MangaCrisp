# ページ送りと画質比較デモの引き継ぎ（Windows・Linux）

2026年12月2日。Mac版で受け入れ済みのページ送りと画質比較デモを、Windows・Linuxの配布候補でも実機確認するための手順です。各担当者は自分のOSの手順から始め、同じ配布物で「読書操作の確認」を行い、結果を記録してください。

| 担当 | 今回の候補 | 引き継ぎ時点の公開版 |
| --- | --- | --- |
| [Windows](#windows) | x64 ポータブル ZIP | [Windows Preview b0.7](https://github.com/jydie5/MangaCrisp/releases/tag/windows-preview-0.7.1b0.7) |
| [Linux](#linux) | x86_64 展開型 tar.gz | [Linux Preview b0.4](https://github.com/jydie5/MangaCrisp/releases/tag/linux-preview-0.7.1b0.4) |

共有実装は [PR #85](https://github.com/jydie5/MangaCrisp/pull/85)、照合基準は [Mac Beta b0.6 のタグ](https://github.com/jydie5/MangaCrisp/releases/tag/macos-beta-0.7.1b0.6) です。Macでは配布アプリで3ページの表示、実GPUでの補正、原画比較、本棚への復帰を確認しました。Windows・Linuxの実機判定は各担当者の作業です。今回の対象はクリックやキー操作で始まるページ送りと同梱デモです。連続スクロールとEPUBは対象外です。[Mac版の画面例と検証記録](../releases/macos-beta-0.7.1b0.6.md)

## Windows

1. Windows x64 の検証ユーザーで [PR #85 の成功した Windows Actions](https://github.com/jydie5/MangaCrisp/actions/runs/46782296516) を開き、Artifacts の `MangaCrisp-windows-x64-preview-…` をダウンロードします。外側のZIPを空の作業フォルダーに展開すると、配布用ZIP、同名の `.sha256`、監査・マニフェストのJSONが入っています。この候補ではCIによるビルド、監査、開発ツールを外した環境での展開後の起動確認が成功しています。公開候補を作るとき、または保存期間（30日）を過ぎたときは [Windows portable preview](../../.github/workflows/windows-preview.yml) を `main` で `publish=false` のまま実行し、その成果物を検証します。
2. 配布用ZIPのあるフォルダーで次を実行します。ハッシュ照合と起動確認のあと、通常起動した同じ実行ファイルで読書操作を試します。

   ```powershell
   $zip = Get-Item .\MangaCrisp-*-windows-x64-portable-preview.zip
   $expected = ((Get-Content -Raw ($zip.FullName + '.sha256')).Trim() -split '\s+')[0]
   if ((Get-FileHash -Algorithm SHA256 $zip.FullName).Hash -ne $expected) { throw 'ZIP SHA-256 mismatch' }
   Expand-Archive -LiteralPath $zip.FullName -DestinationPath .\unpacked
   $exe = (Resolve-Path .\unpacked\MangaCrisp\MangaCrisp.exe).Path
   if ((Start-Process -FilePath $exe -ArgumentList '--smoke-test' -Wait -PassThru).ExitCode -ne 0) { throw 'Smoke test failed' }
   Start-Process -FilePath $exe
   ```

3. 標準倍率と高DPI（例 100%・150%）で、ウィンドウと全画面の両方を確認します。ページの端が欠けないか、画像の描画位置とクリックの反応位置が合うか、実GPUでデモの補正が完了するかを記録します。引き継ぎ時点で、正式配布に必要なIntel GPU・AMD GPU・別アカウントでの検証は未完了です。結果は既存の検証表に追記します。[Windowsビルド手順](../../packaging/windows/README.md) · [Windows公開判定](windows-release-validation.md)

## Linux

1. Ubuntu x86_64 の検証ユーザーで [main の成功した Linux Actions](https://github.com/jydie5/MangaCrisp/actions/runs/46784757184) を開き、Artifacts の `mangacrisp-linux-x86_64` を取得します。これはMacリリースタグと同じ `5d877e8` のビルドです。外側のZIPを空の作業ディレクトリに展開すると、tar.gz と `SHA256SUMS.txt` が入っています。保存期間（14日）を過ぎた場合や新しいソースで公開する場合は [Linux source checks](../../.github/workflows/linux-ci.yml) を `main` で実行し、新しい成果物を使います。
2. tar.gz のあるディレクトリで次を実行します。最後の行で起動したアプリを実機確認に使います。

   ```sh
   sha256sum -c SHA256SUMS.txt &&
     tar -xzf MangaCrisp-*-linux-x86_64.tar.gz &&
     ./MangaCrisp/MangaCrisp --smoke-test &&
     ./MangaCrisp/MangaCrisp
   ```

3. CIの起動確認はオフスクリーンで行われています。WaylandとX11の各デスクトップで、通常起動した配布物のページ送り、全画面復帰、端数倍率での描画、実GPU補正を確認します。表示倍率とセッションを結果に添え、XWayland経由ならその旨を記載します。実機のない環境は「未確認」と記録します。公開候補はUbuntu 24.04・26.04のクリーンコンテナでも検証します。必要なランタイムとコマンドは手引きにあります。[インストールと依存関係](../../INSTALL.linux.ja.md) ·[Linuxビルド手順](../../packaging/linux/README.md) · [Linux実機検証の引き継ぎ](linux-handover.ja.md)

## 読書操作の確認

| 操作 | 合格の目安 |
| --- | --- |
| 空の本棚で「画質比較デモ」を開き、3ページを往復する。本棚に戻って、もう一度開く | 登録操作なしで3枚とも読める。本棚の冊数は増えず、デモは再び1ページ目から始まる。 |
| `P` →「ページ送りの効果」で横スライド・紙めくり・フェード・即時切替を順に選ぶ。左右端のクリック、中央ペインの前後ボタン、矢印キーで進む／戻る | 各入力で同じ効果が出る。全体表示で、右綴じの「次」は現在面が右へ抜け、紙めくりは左下から始まる。「前」は逆。フェードは暗転せず、即時切替は演出を挟まない。アプリを開き直すと最後に選んだ効果が残る。 |
| 単ページのデモで、初回の補正中に1枚目から「進む→進む→戻る」。補正済みの状態でも繰り返す | 最後は2枚目で止まり、あとから1枚目や3枚目に戻らない。切替中の白い明滅、補正完了時のちらつき、目立つコマ送りの有無を記録する。 |
| 補正済みのページで細線や網点を拡大し、`O` を2回押す | 1回目で原画、2回目で補正版に戻り、ページ・倍率・見ていた箇所を維持する。 |
| 同梱デモと再配布可能なサンプルで右綴じ・左綴じ、単ページ・見開きを試す | 右綴じは左端で次、右端で前。左綴じは逆。見開きで `Shift`＋左右矢印は演出を挟まず物理1ページ分だけ移動する。左綴じは配布実行ファイルにサンプルのパスと `--direction ltr` を渡して再現できる。[サンプルZIP](../../demo/) |
| `F` で全画面にし、画面中央をクリック。`H` でヘルプを表示して `Esc` で閉じる | 中央ペインから前後移動とショートカットを確認できる。ヘルプを閉じた後は同じページで矢印キーが効く。 |

Macのディスプレイ同期と「視差効果を減らす」への追従はmacOS向けです。Windows・Linuxの描画は16ミリ秒間隔のQtタイマーを使用します。動きに問題が出たら、効果名、表示倍率、リフレッシュレート、初回表示か往復後かを控えてください。初回表示は新しい検証ユーザーで試せます。[ページ送りの設計](mac-page-turn-design.ja.md)

## 結果の返し方と配布後の片付け

- 担当OSの引き継ぎ書またはPRに、OS・GPU・ドライバー、ソースSHA／Actionsの実行リンク、配布ファイル名とSHA-256、項目ごとの「合格・不合格・未確認」を記録します。不合格には操作順、期待した結果、実際の画面を添えてください。公開する画面は画質比較デモまたはクレジットを確認したサンプルで撮影します。[素材のクレジット](../../demo/ATTRIBUTION.md)
- 修正が必要ならOS固有のものは `windows/<topic>`・`linux/<topic>`、共通の読書動作は `core/<topic>` でPRにします。公開時は実機確認を通した配布物のSHA-256を照合し、各OSの新しいタグを `main` から作成します。
- **配布担当者の作業は、片付け後に現行アプリをもう一度起動するところまでです。** 公開済みファイルを再取得してSHA-256を照合後、今回使ったビルド中間物、仮展開先、古い候補、使い捨て環境を整理します。現行アプリ、未提出の成果物、作業中のソース、利用者の本棚と設定を保護し、削除した対象・回収容量・アプリの起動結果を記録してください。[共通のデプロイ完了条件](cross-platform-workflow.md#deployment-cleanup)
