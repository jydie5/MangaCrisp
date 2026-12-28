## Windows 10/11 x64 · Development Preview 0.7.1b0.11

**日本語** — ZIPを新しいフォルダーに展開し、MangaCrisp.exeを起動してください。ZIP名の製品バージョンは0.7.1b0のままです。

- **P → ページ送りの効果 → 紙めくり**。全体表示で横にドラッグして次のページをのぞけます。ゆっくり半分まで引いて離すと戻り、半分を越えるか素早く払うとめくれます。拡大時は画像を移動します。
- 大容量の単巻ZIP・CBZは圧縮したまま本棚に保存し、必要なページを展開します。b0.10からの起動時の読書再開も利用できます。
- 未署名のためSmartScreenが警告する場合があります。「自然」はReal-CUGANを使用します。Mac版の「高速」（OpenCV）と音声操作は含みません。

**English** — Extract the portable ZIP to a fresh folder and run MangaCrisp.exe. The product version in the filename remains 0.7.1b0.

- Choose **P → Page turn effect → Page curl**. Drag a fitted page horizontally to peek. Release slowly up to halfway to return, or drag farther or flick to turn. Dragging while zoomed still pans.
- Single-volume ZIP/CBZ books of at least 128 MiB or over 1,500 MiB of expanded images stay compressed in the library. Pages are extracted on demand. Startup resume from b0.10 is included.
- Unsigned preview; SmartScreen may warn. Natural uses Real-CUGAN. Mac Fast (OpenCV) and voice controls are not bundled.

### Verification / 検証

[Windows build and audit](https://github.com/jydie5/MangaCrisp/actions/runs/52198656506) · main tree at 61db0ea.
On Windows, the extracted EXE processed all seven color demo pages with Natural, turned to pages 2–3 by drag and reopened there after restart. Source tests: 560 passed, 9 skipped. Separate clean-account and Intel/AMD GPU validation remain open. No live NAS/WebDAV test.

ZIP SHA-256: `d13d96bfba7e879433b39832bc7bf3c98b0e95cf9ce57f81db75a7a001d29ac3`
