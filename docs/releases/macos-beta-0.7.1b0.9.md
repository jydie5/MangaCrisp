# MangaCrisp for macOS — Beta 0.7.1b0.9

Apple Silicon · [Standalone ZIP](https://github.com/jydie5/MangaCrisp/releases/download/macos-beta-0.7.1b0.9/MangaCrisp-v0.7.1b0.9-macos-apple-silicon-standalone.zip) · [SHA-256](https://github.com/jydie5/MangaCrisp/releases/download/macos-beta-0.7.1b0.9/MangaCrisp-v0.7.1b0.9-macos-apple-silicon-standalone.zip.sha256)

## Macで少しだけ次のページをのぞく

**P → ページ送りの効果 → 紙めくり** を選び、全体表示で左ボタンを押しながら横にドラッグします。半分まででゆっくり離すと元のページに戻り、半分を越えるか短く速く払うと次へ進みます。拡大中はドラッグで画像を移動できます。

![Macの紙めくり](https://raw.githubusercontent.com/jydie5/MangaCrisp/main/docs/images/mac-paper-turn.png)

- 「高速」はOpenCVで2倍に拡大します。「自然」は引き続きReal-CUGANを使います。原画との比較は **O** です。
- 紙の色、紙目、影、めくる速さ、原稿に合わせた余白を設定できます。見開きのずれは途中の区間から調整できます。
- 大容量の単巻ZIP・CBZは圧縮した状態で保存し、必要なページから展開します。
- 「クラウド・NAS」からFinderにマウントしたフォルダと読み取り専用HTTPS WebDAVを開けます。読み込んだ本はMacにも保存されます。
- 音声ページ送りは初期状態でオフです。対応するMacで利用者が開始し、マイクと音声認識を許可したときに端末内で認識します。

Appleの公証を受けていないアドホック署名版です。EPUBは対象外です。[インストール手順](https://github.com/jydie5/MangaCrisp/blob/main/INSTALL.ja.md) · [前のMac版](https://github.com/jydie5/MangaCrisp/releases/tag/macos-beta-0.7.1b0.8)

## Peek at the next page on Mac

Select **Page curl** in Reading Settings (**P**). With the page fitted, hold the left mouse button and drag sideways. Release up to halfway to return, drag farther or flick to turn. Dragging while zoomed still pans the image.

Try 2× OpenCV **Fast** alongside Real-CUGAN **Natural**. Adjust paper color, texture, shadows and speed. Fix spread pairing from the point where alignment changes. Large single-volume ZIPs and CBZs stay compressed until pages are needed. Cloud & NAS supports mounted folders and read-only HTTPS WebDAV with local reading copies. Optional voice paging uses on-device recognition and starts off.

This ad-hoc signed Apple Silicon beta is not notarized. EPUB is excluded. [Installation help](https://github.com/jydie5/MangaCrisp/blob/main/INSTALL.md)

## iOS版は開発中です / iOS in development

iPhone Duoシミュレーターで収録した操作見本です。iOS版はスクリーンショットと動画のみを公開しています。The iOS preview contains screenshots and an animation only. No iOS download or source code is included.

<img src="https://raw.githubusercontent.com/jydie5/MangaCrisp/1e7aeb029a596b5535885cb07e5c2f17f42933c1/docs/images/iphone/duo-turn.gif" width="300" alt="Page turn in the iOS development build">

[Gallery and credits / 画面と出典](https://github.com/jydie5/MangaCrisp/blob/main/docs/images/README.md#iphone-preview) · Mac artwork by David Revoy, *Pepper&Carrot*, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). iOS uses the project's original Quality Lab pages.

## 検証 / Verification

Macの自動テストは561件とサブテスト16件が成功し、8件をスキップしました。展開した配布物で本棚、カラーPDF、CBZを開き、高速とAI自然でそれぞれ7枚の2倍画像を確認しました。音声認識での実発話と外部NASでの実運用は未確認です。

The extracted app passed strict signature verification, shelf startup, PDF and CBZ checks. Both filters produced seven 2× results. The audit verified Real-CUGAN and 36 model files. Microphone input and live NAS operation were not tested.

SHA-256 `ce33a44a2a209bfe7a2fc4c79d0d261a85c9f0c9113803ba19581d1bfeade9f5`
