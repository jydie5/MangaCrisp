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
