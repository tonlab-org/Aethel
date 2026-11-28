<p align="center">
  <img src="assets/aethel-logo.gif" width="160" alt="Project Aethel Animated Logo" />
</p>

<h1 align="center">Project Aethel</h1>

<p align="center">
  <strong>LibreOffice Writer & Calc のためのローカルファーストなマルチモーダルAIワークスペース</strong>
</p>

<p align="center">
  <a href="https://github.com/tonlab-dev/aethel"><img src="https://img.shields.io/badge/version-v2.0.0-blue.svg" alt="Version v2.0.0" /></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MPL--2.0%20%2F%20LGPLv3-green.svg" alt="License: MPL-2.0 / LGPLv3" /></a>
  <img src="https://img.shields.io/badge/python-3%20stdlib%20(zero%20pip%20deps)-brightgreen.svg" alt="Python 3 stdlib (Zero pip deps)" />
  <img src="https://img.shields.io/badge/libreoffice-Writer%20%26%20Calc-orange.svg" alt="LibreOffice Writer & Calc" />
  <img src="https://img.shields.io/badge/backends-Ollama%20%2B%20llama.cpp-purple.svg" alt="Ollama + llama.cpp" />
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux-lightgrey.svg" alt="Windows & Linux" />
  <a href="https://tonlab.org"><img src="https://img.shields.io/badge/maintained%20by-TONLab-blueviolet.svg" alt="TONLab" /></a>
</p>

<p align="center">
  <a href="https://github.com/tonlab-dev/aethel/releases/latest/download/Aethel.oxt"><img src="https://img.shields.io/badge/Download-Aethel.oxt%20v2.0.0-00B4D8?style=for-the-badge&logo=libreoffice&logoColor=white" alt="Download Aethel.oxt v2.0.0" /></a>&nbsp;&nbsp;<a href="https://github.com/tonlab-dev/aethel/releases"><img src="https://img.shields.io/badge/All%20Releases-GitHub-181717?style=for-the-badge&logo=github&logoColor=white" alt="All Releases" /></a>
</p>

<p align="center">
  🌐 <a href="../README.md">English</a> | <a href="README.de.md">Deutsch</a> | <a href="README.fr.md">Français</a> | <a href="README.es.md">Español</a> | <a href="README.it.md">Italiano</a> | <a href="README.pt.md">Português</a> | <a href="README.ro.md">Română</a> | <a href="README.ru.md">Русский</a> | <a href="README.zh.md">简体中文</a> | <strong>日本語</strong>
</p>

<p align="center">
  <a href="#-hero-demo-videos">デモ動画</a> &middot;
  <a href="#-visual-showcase">ビジュアル紹介</a> &middot;
  <a href="#-core-capabilities">主要機能</a> &middot;
  <a href="#-quick-start--installation">クイックスタート</a> &middot;
  <a href="#-building-from-source--testing">ビルドとテスト</a> &middot;
  <a href="#-privacy--open-source-license">プライバシーとライセンス</a>
</p>

---

<a id="-hero-demo-videos"></a>
## 📽️ デモ動画

### 1. Calc ビジュアルクローン & リアルタイム数式生成

https://github.com/user-attachments/assets/643a6dca-3586-4eb2-a9d9-3477d6743df9

### 2. Writer 自律レイアウトエンジン & スタイル適用

https://github.com/user-attachments/assets/5dbae7ba-8689-4b9a-80f1-f183231b1046

### 3. マルチモーダルサイドバー & 音声入力ワークフロー

https://github.com/user-attachments/assets/533e1d12-76a4-4287-a08f-c5bbafe284ed

---

<a id="-visual-showcase"></a>
## 🖼️ ビジュアル紹介

### シームレスなデュアルローカルバックエンド

サイドバーから **llama.cpp** (`llama-server`) と **Ollama** をスムーズに切り替え可能。自動ポート検出とリアルタイムの接続ステータス表示を備えています。

| llama.cpp / OpenAI Server | Ollama Local Daemon |
| :---: | :---: |
| ![Aethel Sidebar with llama.cpp](assets/sidebar-llamacpp.png) | ![Aethel Sidebar with Ollama](assets/sidebar-ollama.png) |
| *llama.cpp 経由で推論中 (`http://127.0.0.1:8080`)* | *Ollama 経由で推論中 (`http://127.0.0.1:11434`)* |

---

### Calc ビジュアルレイアウトクローン & ライブ数式

表の画像やダッシュボードのスクリーンショットを LibreOffice Calc に貼り付けるだけで、Project Aethel が編集可能なセル、スタイル付き見出し、交互の背景色、そして実動作する計算式（`=SUM`、`=AVERAGE`、比率計算など）へ自動変換します。

| 変換前（貼り付けたスクリーンショット） | 変換後（LibreOffice ネイティブ編集結果） |
| :---: | :---: |
| ![Calc Before Clone](assets/calc-before-clone.png) | ![Calc After Clone](assets/calc-after-clone.png) |
| *Calc に貼り付けられた元の表スクリーンショット* | *自律生成されたネイティブ表と動作する計算式* |

---

### Writer ビジュアルレイアウト & ドキュメント生成

レポートや日程表、連絡文書の画像を LibreOffice Writer に貼り付けると、Aethel が書式付き見出し、デザインされたバナー、構造化された表、統一感のあるタイポグラフィでドキュメントを自律再構築します。

| 変換前（貼り付けたスクリーンショット） | 変換後（LibreOffice ネイティブ編集結果） |
| :---: | :---: |
| ![Writer Before Clone](assets/writer-before-1-clone.png) | ![Writer After Clone](assets/writer-after-1-clone.png) |
| *Writer に貼り付けられた元のレイアウト画像* | *段落スタイルが適用され再構築された文書* |

---

### Writer アスペクト比固定による画像サイズ変更

Aethel の自律 UNO Action エンジンは画像の幾何学属性を精密に管理し、挿入された画像や図面のアスペクト比を厳格に保持しながら美しくリサイズします。

| 元の貼り付け画像 | アスペクト比固定でリサイズ後 |
| :---: | :---: |
| ![Writer Before Resize](assets/writer-before-2-resize-img.png) | ![Writer After Resize](assets/writer-after-2-resize-img.png) |
| *サイズ変更前の元画像* | *中央配置され、余白を保ち比率を固定して拡大縮小* |

---

<a id="-core-capabilities"></a>
## ⚡ 主要機能

### 👁️ ビジュアルクローンエンジン (Vision-to-Layout Cloner)
- **ワンステップの視覚クローン：** スクリーンショット、請求書、マトリクス、報告書を Writer や Calc に直接貼り付け。
- **ローカルビジョンモデル対応：** Ollama または `llama-server`（`--mmproj` 併用）で動作するローカルビジョンモデル（Qwen3.5、Qwen3-VL、Gemma 3/4、Llama 3.2 Vision など）を完全サポート。
- **編集可能なネイティブ要素：** 静的画像ではなく、真の LibreOffice の表、見出しバナー、コールアウト、シートセルを生成。

### 🤖 自律 UNO Action エンジン
- **LibreOffice API との直接連携：** Universal Network Objects (UNO) ブリッジによる決定論的かつ高信頼なドキュメント操作。
- **表計算（Calc）：** 複数範囲のセル一括入力、数式挿入（`=SUM()`、`=PRODUCT()`、動的検索）、列幅自動調整、見出し背景色、通貨やパーセントの表示形式設定。
- **文書作成（Writer）：** カラー見出しバナー、複数列テーブル、箇条書きスタイル、太字・斜体、ベクター図形、ヘッダー/フッター、ページ余白設定。
- **高精度グラフィック制御：** 厳格な縦横比固定による画像リサイズとテキスト折り返し制御。
- **確実な元に戻す操作と保存：** Undo/Redo 履歴への完全統合、`.docx` および `.xlsx` での自動保存、ワンクリック PDF エクスポート。

### 🔄 デュアルローカルバックエンド
- **Ollama エンジン：** `GET /api/tags` によるモデル自動検出と `POST /api/chat` によるストリーミング生成。
- **llama.cpp / OpenAI Server：** 高性能な `llama-server` または任意の OpenAI 互換 API への接続（`GET /v1/models` および `POST /v1/chat/completions`）。
- **スムーズな自動再接続：** サーバー再起動時にアクティブなポート（`11434` / `8080`）を自動検知して再接続。

### 🎭 6 つの特化型 DNA ペルソナ
オフィス業務に最適化されたサンプリング温度とシステム指示：

| ペルソナ | 主な役割 | デフォルト温度 | 推奨タスク |
| :--- | :--- | :---: | :--- |
| **`Default Assistant`** | バランス重視、万能・中立 | `0.3` *(Tools: 0.2)* | 日常的な執筆、編集、書式設定全般。 |
| **`Spreadsheet Architect`** | 緻密、数式駆動、構造重視 | `0.15` *(Tools: 0.15)* | Calc での財務モデリング、関数計算、データ監査。 |
| **`Technical Editor`** | 簡潔、明瞭、受動態の排除 | `0.2` *(Tools: 0.2)* | 仕様書、業務手順書、マニュアル作成、技術校正。 |
| **`Creative Copywriter`** | 生き生きとした表現、ストーリー重視 | `0.7` *(Tools: 0.2)* | スピーチ原稿、広報文、魅力的な要約の作成。 |
| **`Corporate Executive`** | 簡潔明瞭、決断・KPI重視 | `0.25` *(Tools: 0.2)* | 役員向け報告メモ、戦略資料、エグゼクティブサマリー。 |
| **`Legal Analyst`** | 厳格な法務表現、リスク分析 | `0.1` *(Tools: 0.1)* | 契約条項の確認、コンプライアンス点検、リスク精査。 |

### 🛡️ スマートコンテキスト & 100% プライバシー保護
- **的確なコンテキストモード：**
  - `Selected`：選択中のテキストやセル範囲のみを対象に処理。
  - `Entire Doc`：文書全体を読み込み、包括的な要約を作成。
  - `Smart RAG`：大容量ファイルから関連箇所を瞬時に検索して抽出。
- **コンテキスト容量スライダー：** `1k` から `32k` トークンまで自在に設定、応答生成に必要なヘッドルームを常时確保。
- **ドキュメント単位の分離メモリ：** ファイル固有の UID に基づき、会話履歴を完全に分離して管理。
- **9 言語ネイティブ UI：** 日本語、英語、ドイツ語、フランス語、スペイン語、イタリア語、ポルトガル語、ルーマニア語、ロシア語に対応し、リアルタイム切り替えが可能。
- **完全なクラウド非依存：** バックエンドは 100% Python 3 標準ライブラリのみで構成（`pip` による追加パッケージ不要、外部バイナリ不要、テレメトリ収集一切なし）。

---

<a id="-quick-start--installation"></a>
## 🚀 クイックスタートとインストール

### ステップ 1: 拡張機能 (`Aethel.oxt`) のインストール

最新の [`Aethel.oxt`（直接ダウンロード）](https://github.com/tonlab-dev/aethel/releases/latest/download/Aethel.oxt) をダウンロードするか、[GitHub Releases](https://github.com/tonlab-dev/aethel/releases) で全バージョンを確認します。

#### 方法 A: GUI インストール（全プラットフォーム対応）
1. **LibreOffice Writer** または **Calc** を起動します。
2. 上部メニューから **ツール** → **拡張機能マネージャー...**（または `Ctrl + Alt + E`）を選択します。
3. **追加...** をクリックし、ダウンロードした `Aethel.oxt` を選択して承認します。
4. LibreOffice を再起動します。

#### 方法 B: コマンドラインによるインストール (`unopkg`)
- **Windows:**
  ```powershell
  & "C:\Program Files\LibreOffice\program\unopkg.com" add -f Aethel.oxt
  ```
- **Linux:**
  ```bash
  unopkg add -f Aethel.oxt
  ```

---

### ステップ 2: ローカルモデルサーバーの起動

お使いの環境でモデルサーバーを実行します：

#### Ollama を使用する場合：
```bash
# ビジョン対応のマルチモーダルモデルを実行
ollama run qwen3-vl:8b-instruct

# またはバックグラウンドサービスを起動
ollama serve
```

#### llama.cpp (`llama-server`) を使用する場合：
```bash
# マルチモーダルプロジェクターを有効にして起動
llama-server \
  -m models/qwen3-vl-8b-instruct.gguf \
  --mmproj models/qwen3-vl-8b-mmproj.gguf \
  --port 8080 \
  -ngl 99
```

---

### ステップ 3: LibreOffice で Aethel を起動

1. LibreOffice Writer または Calc で、右側の **サイドバー** を開きます。
2. **Aethel** のアイコンをクリックします。
3. ドロップダウンから使用するモデルを選択します。
4. 表の作成、数式の入力、スタイルの適用を許可するため、**`Tools: ON`** の状態を維持します。
5. 指示を入力するか画像を貼り付け、**Submit** をクリック（または `Enter` キーを押下）します！

---

<a id="-building-from-source--testing"></a>
## 🛠️ ソースコードからのビルドとテスト

### `.oxt` パッケージの作成
Aethel に外部 Python ライブラリは不要です。標準の Python 3 だけでパッケージをビルドできます：

```bash
# XML 記述子を検証し Aethel.oxt をビルド
python Aethel/build_oxt.py
```
ビルドされたファイルは `Aethel.oxt` に出力されます（`Aethel/dist/Aethel.oxt` にも自動複製）。

### テストスイートの実行
デーモンのルーティング、クライアントブリッジ、UNO アクションエンジンを検証します：

```bash
# 1. バックエンド単体テスト（HTTP デーモン、プロバイダ、RAG、トークン予算）
python Aethel/backend/test_suite.py

# 2. 拡張機能エンジンおよびアクションパーサーのテスト
python Aethel/test_extension.py
```

---

## 📖 ドキュメントと参考資料

- [ユーザープレイブック & プロンプトレシピ集](../USER_GUIDE.md) — 各種プロンプト例、見出しバナーの記述法、Calc の数式作成、音声入力の詳細。
- [システムアーキテクチャ設計書](../Aethel/AETHEL.md) — 技術仕様、UNO ブリッジの仕組み、プロセス同期の詳細。

---

<a id="-privacy--open-source-license"></a>
## 🔒 プライバシー保護とオープンソースライセンス

Project Aethel は徹底した**ローカルファースト**のセキュリティ思想に基づき構築されています：
- **ゼロ・クラウド依存：** ドキュメント、プロンプト、スプレッドシートのデータは、ローカルマシンまたはプライベートネットワーク外に一切送信されません。
- **ゼロ・テレメトリ：** 追跡、ユーザープロファイリング、外部解析サーバーへの通信は完全に存在しません。
- **ライセンス：** [Mozilla Public License 2.0 (MPL-2.0)](https://www.mozilla.org/en-US/MPL/2.0/) および [GNU Lesser General Public License v3.0 (LGPLv3)](https://www.gnu.org/licenses/lgpl-3.0.html) のデュアルライセンスです。詳細は [LICENSE](../LICENSE) をご確認ください。

開発・管理: **[TONLab](https://tonlab.org)** / **[@tonlab-dev](https://github.com/tonlab-dev)** ❤️
