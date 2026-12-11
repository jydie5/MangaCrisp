# Vertical reading experiment / 縦読み試験版

Choose Reading Settings → Vertical in the new preview. Spread remains the default.
Set `MANGACRISP_VERTICAL_READER=0` before launch to hide the experiment.

- Wheel, trackpad or drag to scroll. Ctrl/Command + wheel zooms around the
  pointer's vertical position. Center click opens controls. Edge clicks and
  arrow shortcuts navigate physical pages in reading order, without animation.
- Page jumps, bookmarks and original comparison use the same physical indices.
  [Local resume](vertical-resume.md) restores the top visible page and fraction
  in enabled builds. Backups and older builds use a single-page fallback.
- Only visible images and immediate neighbors are requested for vertical
  display. Header reads and materialization can still block on slow sources.
  PDF and ZIP jump tests use synthetic 40-page sources, not a memory guarantee.
  Before release measure sustained scrolling, GPU corrections and fractional
  DPI on Windows, macOS and Linux. No stable-release approval is implied.

既定は見開きのままです。環境変数 `MANGACRISP_VERTICAL_READER=0` で非表示にできます。読書設定から
「縦読み」を選択します。ホイール、トラックパッド、ドラッグでスクロール、
Ctrl／⌘＋ホイールで拡大縮小、中央クリックで操作パネルを表示します。
左右端クリックと矢印は演出なしの物理ページ移動です。しおりや原画比較も利用できます。
縦読み有効時はページ内の位置まで再開し、旧版やバックアップでは単ページで復元します。
低速ストレージ・高DPI・実GPU・長時間読書は実機評価が必要です。

## Synthetic workload / 合成画像の測定

Run from a development checkout with the GUI dependencies:

```console
uv run --extra dev --with psutil python scripts/benchmark_vertical.py --seconds 600
```

The script uses a temporary settings file, 83 generated PNGs (360 × 240–1002)
repeated to 10,000 logical pages, and a 920 × 720 offscreen Qt window. Each
iteration advances 137 pages modulo 10,000, scrolls 28 pixels and runs the Qt
event loop for 180 ms. It also exercises resize, original comparison and
remapped settings. Samples count labels, pending display work, cache MiB
and process RSS MiB. Without optional psutil, RSS is -1. Samples are not
continuous peaks. Repeated files and disabled AI prefetch make this a test
of navigation and recycling, not a realistic GPU or cold-storage workload.

一時設定と合成画像だけを使います。表示枠、描画待ち、表示キャッシュ、プロセスの
メモリ使用量を移動ごとに記録します。実書籍1万枚を読み込む試験ではありません。
終了時は描画を最長5秒待ち、最後のページが空白のままなら失敗します。
電力、低メモリ端末、実GPU、スクロールの見た目は別途検証してください。

Windows x64, 2026-12-12, source 5f05f49, 600 seconds: 3,137/3,137 samples
had a nonempty current page. Sample maxima: 4 labels, 0 pending displays
at sample time, 128 MiB display cache, 210 MiB process RSS (173 MiB at the
last sample). This does not prove absence of leaks or visual correctness.
The automated reader subset also passed 73 tests at each offscreen Qt scale
factor of 1.25, 1.5 and 2.0; this is not a monitor or input-device check.

Windowsの10分測定では全3,137回で表示中の画像が空でないことを確認。
表示枠は最大4枚、表示キャッシュ最大128 MiB、プロセスメモリ最大210 MiB、
末尾173 MiB。メモリリークの不存在や絵柄の正しさを保証する結果ではありません。
