<p align="center">
  <img src="docs/assets/aethel-logo.gif" width="160" alt="Project Aethel Animated Logo" />
</p>

<h1 align="center">Aethel</h1>

<p align="center">
  <strong>Local-First Multi-Modal AI Workspace for LibreOffice Writer & Calc</strong>
</p>

<p align="center">
  <a href="https://github.com/tonlab-org/aethel"><img src="https://img.shields.io/badge/version-v2.0.0-blue.svg" alt="Version v2.0.0" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MPL--2.0%20%2F%20LGPLv3-green.svg" alt="License: MPL-2.0 / LGPLv3" /></a>
  <img src="https://img.shields.io/badge/python-3%20stdlib%20(zero%20pip%20deps)-brightgreen.svg" alt="Python 3 stdlib (Zero pip deps)" />
  <img src="https://img.shields.io/badge/libreoffice-Writer%20%26%20Calc-orange.svg" alt="LibreOffice Writer & Calc" />
  <img src="https://img.shields.io/badge/backends-Ollama%20%2B%20llama.cpp-purple.svg" alt="Ollama + llama.cpp" />
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux-lightgrey.svg" alt="Windows & Linux" />
  <a href="https://tonlab.org"><img src="https://img.shields.io/badge/maintained%20by-TONLab-blueviolet.svg" alt="TONLab" /></a>
</p>

<p align="center">
  <a href="https://github.com/tonlab-org/aethel/releases/latest/download/Aethel.oxt"><img src="https://img.shields.io/badge/Download-Aethel.oxt%20v2.0.0-00B4D8?style=for-the-badge&logo=libreoffice&logoColor=white" alt="Download Aethel.oxt v2.0.0" /></a>&nbsp;&nbsp;<a href="https://github.com/tonlab-org/aethel/releases"><img src="https://img.shields.io/badge/All%20Releases-GitHub-181717?style=for-the-badge&logo=github&logoColor=white" alt="All Releases" /></a>
</p>

<p align="center">
  🌐 <strong>English</strong> | <a href="docs/README.de.md">Deutsch</a> | <a href="docs/README.fr.md">Français</a> | <a href="docs/README.es.md">Español</a> | <a href="docs/README.it.md">Italiano</a> | <a href="docs/README.pt.md">Português</a> | <a href="docs/README.ro.md">Română</a> | <a href="docs/README.ru.md">Русский</a> | <a href="docs/README.zh.md">简体中文</a> | <a href="docs/README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="#-hero-demo-videos">Demo Videos</a> &middot;
  <a href="#-visual-showcase">Visual Showcase</a> &middot;
  <a href="#-core-capabilities">Core Capabilities</a> &middot;
  <a href="#-quick-start--installation">Quick Start</a> &middot;
  <a href="#-building-from-source--testing">Build &amp; Test</a> &middot;
  <a href="#-privacy--open-source-license">Privacy &amp; License</a>
</p>

---

<a id="-hero-demo-videos"></a>
## 📽️ Hero Demo Videos

### 1. Calc Vision Cloner & Live Formulas


https://github.com/user-attachments/assets/73e3977d-9297-440e-9303-a56a96f5a8d8



### 2. Writer Autonomous Layout Engine



https://github.com/user-attachments/assets/726f93d6-2167-4483-9cbf-fd46b8f15b9e



### 3. Multi-Modal Sidebar & Voice Workflow



https://github.com/user-attachments/assets/e143ea31-ddff-4554-b65e-c08b1edb6cae



---

<a id="-visual-showcase"></a>
## 🖼️ Visual Showcase

### Seamless Dual Local Backends

Switch friction-free between **llama.cpp** (`llama-server`) and **Ollama** directly from the sidebar with automated host probing and live status indicators.

| llama.cpp / OpenAI Server | Ollama Local Daemon |
| :---: | :---: |
| ![Aethel Sidebar with llama.cpp](docs/assets/sidebar-llamacpp.png) | ![Aethel Sidebar with Ollama](docs/assets/sidebar-ollama.png) |
| *Active inference via llama.cpp (`http://127.0.0.1:8080`)* | *Active inference via Ollama (`http://127.0.0.1:11434`)* |

---

### Calc Vision-to-Layout Cloner & Live Formulas

Paste any table image or dashboard screenshot into LibreOffice Calc. Project Aethel converts it into native editable grid cells, styled headers, alternating row colors, and working mathematical formulas (`=SUM`, `=AVERAGE`, calculated ratios).

| Before (Pasted Screenshot) | After (Editable LibreOffice Output) |
| :---: | :---: |
| ![Calc Before Clone](docs/assets/calc-before-clone.png) | ![Calc After Clone](docs/assets/calc-after-clone.png) |
| *Input screenshot pasted into Calc* | *Autonomous native grid generation with live formulas* |

---

### Writer Vision-to-Layout & Document Generation

Paste an image of a report, structured schedule, or memo into LibreOffice Writer. Aethel reconstructs the document with styled headers, custom-padded banners, structured tables, and cohesive typography.

| Before (Pasted Screenshot) | After (Editable LibreOffice Output) |
| :---: | :---: |
| ![Writer Before Clone](docs/assets/writer-before-1-clone.png) | ![Writer After Clone](docs/assets/writer-after-1-clone.png) |
| *Input layout pasted into Writer* | *Reconstructed native document layout with styled elements* |

---

### Writer Image Resizing with Aspect-Ratio Lock

Aethel's autonomous UNO Action Engine handles graphics geometry cleanly, resizing embedded screenshots and figures with strict proportional locking.

| Raw Pasted Image | Scaled with Aspect-Ratio Lock |
| :---: | :---: |
| ![Writer Before Resize](docs/assets/writer-before-2-resize-img.png) | ![Writer After Resize](docs/assets/writer-after-2-resize-img.png) |
| *Original image before dimension adjustment* | *Padded, centered, and scaled with aspect-ratio locked* |

---

<a id="-core-capabilities"></a>
## ⚡ Core Capabilities

### 👁️ Vision-to-Layout Cloner
- **Instant Optical Cloning:** Paste any screenshot, invoice, matrix, or report layout into Writer or Calc.
- **Multi-Modal Vision Support:** Native support for local vision models (Qwen3.5, Qwen3-VL, Gemma 3/4, Llama 3.2 Vision) running through Ollama or `llama-server` (with `--mmproj`).
- **Native Document Elements:** Produces real, editable LibreOffice Writer tables, banners, callout blocks, and Calc sheets rather than static images.

### 🤖 Autonomous UNO Action Engine
- **Direct LibreOffice API Integration:** Deep Universal Network Objects (UNO) bridge executing deterministic document operations.
- **Spreadsheets (Calc):** Multi-range cell population, formula injection (`=SUM()`, `=PRODUCT()`, dynamic lookups), column auto-sizing, header backgrounds, and currency/percentage number formatting.
- **Documents (Writer):** Colored title banners, multi-column tables, styled bullet lists, inline bold/italic formatting, vector shapes, headers/footers, and page margins.
- **Precision Graphics:** Embedded image resizing with strict aspect-ratio locking and text wrapping controls.
- **Safety & Control:** Instant Undo/Redo stack integration, automated `.docx` and `.xlsx` saving, and one-click PDF export.

### 🔄 Dual Local Backends
- **Ollama Engine:** Automatic model discovery via `GET /api/tags` and streaming execution via `POST /api/chat`.
- **llama.cpp / OpenAI Server:** Connect to high-throughput `llama-server` or any OpenAI-compatible API (`GET /v1/models` and `POST /v1/chat/completions`).
- **Zero-Friction Fallback:** Auto-detects active ports (`11434` vs `8080`) when servers restart.

### 🎭 6 Specialized DNA Personas
Fine-tuned temperature profiles and system instructions engineered for office automation:

| Persona | Primary Focus | Default Temp | Recommended Tasks |
| :--- | :--- | :---: | :--- |
| **`Default Assistant`** | Balanced, versatile, app-neutral | `0.3` *(Tools: 0.2)* | Everyday drafting, formatting, and cross-application tasks. |
| **`Spreadsheet Architect`** | Rigorous, formulaic, structural | `0.15` *(Tools: 0.15)* | Calc financial models, dynamic formulas, and audit schedules. |
| **`Technical Editor`** | Concise, unambiguous, active-voice | `0.2` *(Tools: 0.2)* | Specifications, procedures, manuals, and technical audits. |
| **`Creative Copywriter`** | Vivid, engaging, narrative-driven | `0.7` *(Tools: 0.2)* | Executive speeches, marketing prose, and persuasive summaries. |
| **`Corporate Executive`** | High-level, decisive, KPI-driven | `0.25` *(Tools: 0.2)* | Board briefing memos, strategy decks, and executive briefings. |
| **`Legal Analyst`** | Formal phrasing, risk analysis | `0.1` *(Tools: 0.1)* | Contract clauses, compliance cross-referencing, and scrutiny. |

### 🛡️ Smart Context & 100% Privacy
- **Selective Context Modes:**
  - `Selected`: Interacts strictly with highlighted cells or paragraphs.
  - `Entire Doc`: Analyzes the full document for comprehensive summaries.
  - `Smart RAG`: Fast keyword-indexed retrieval-augmented extraction for large files.
- **Dynamic Context Budget Slider:** Configure memory from `1k` up to `32k` tokens with intelligent generation headroom enforcement.
- **Per-Document Isolated Memory:** Conversation history stays partitioned per document UID.
- **9-Language Localized UI:** Native interface localization for English, German, French, Spanish, Italian, Portuguese, Russian, Chinese, and Japanese with instant runtime switching.
- **Zero Cloud Footprint:** 100% pure Python 3 standard library daemon (zero `pip` dependencies, zero third-party wheels, zero cloud telemetry).

---

<a id="-quick-start--installation"></a>
## 🚀 Quick Start & Installation

### Step 1: Install the Extension (`Aethel.oxt`)

Download [`Aethel.oxt` (Direct Download)](https://github.com/tonlab-org/aethel/releases/latest/download/Aethel.oxt) or browse all releases on [GitHub Releases](https://github.com/tonlab-org/aethel/releases).

#### Option A: Graphical Installation (All Platforms)
1. Open **LibreOffice Writer** or **Calc**.
2. Navigate to **Tools** → **Extension Manager...** (or press `Ctrl + Alt + E`).
3. Click **Add...**, select `Aethel.oxt`, and accept the extension.
4. Restart LibreOffice.

#### Option B: Command-Line Installation (`unopkg`)
- **Windows:**
  ```powershell
  & "C:\Program Files\LibreOffice\program\unopkg.com" add -f Aethel.oxt
  ```
- **Linux:**
  ```bash
  unopkg add -f Aethel.oxt
  ```

---

### Step 2: Start Your Local Model Server

Ensure your local model runner is running on your machine:

#### Using Ollama:
```bash
# Pull and start a multi-modal vision model
ollama run qwen3-vl:8b-instruct

# Or run the Ollama background daemon
ollama serve
```

#### Using llama.cpp (`llama-server`):
```bash
# Vision-enabled inference with multimodal projector
llama-server \
  -m models/qwen3-vl-8b-instruct.gguf \
  --mmproj models/qwen3-vl-8b-mmproj.gguf \
  --port 8080 \
  -ngl 99
```

---

### Step 3: Launch Aethel in LibreOffice

1. In LibreOffice Writer or Calc, open the right-hand **Sidebar** panel.
2. Select the **Aethel** deck icon.
3. Choose your active model from the dropdown.
4. Keep **`Tools: ON`** enabled to allow Aethel to write formulas, create tables, and style layouts automatically.
5. Enter your prompt or paste an image and click **Submit** (or press `Enter`)!

---

<a id="-building-from-source--testing"></a>
## 🛠️ Building from Source & Testing

### Package `.oxt` Extension
Aethel requires zero external Python packages. You can bundle the extension package using standard Python 3:

```bash
# Validate XML descriptors and build Aethel.oxt
python Aethel/build_oxt.py
```
The compiled package will be output to `Aethel.oxt` (and mirrored to `Aethel/dist/Aethel.oxt`).

### Run Test Suites
Verify daemon routing, client bridging, and UNO action engine functions:

```bash
# 1. Run core backend unit tests (HTTP daemon, providers, RAG, budgeting)
python Aethel/backend/test_suite.py

# 2. Run extension engine & action parser test suite
python Aethel/test_extension.py
```

---

## 📖 Documentation & References

- [User Prompt Playbook & Quick Reference](USER_GUIDE.md) — Comprehensive guide covering prompt templates, banner styles, Calc formula recipes, and voice dictation.
- [Project Architecture Blueprint](Aethel/AETHEL.md) — System specification, UNO bridge mechanics, and process synchronization.

---

<a id="-privacy--open-source-license"></a>
## 🔒 Privacy & Open Source License

Project Aethel is built from the ground up on a **local-first** security philosophy:
- **Zero Cloud Dependencies:** Your documents, prompts, and spreadsheets never leave your local machine or self-hosted network.
- **Zero Telemetry:** No tracking, no user profiling, and no third-party analytic calls.
- **License:** Dual-licensed under the [Mozilla Public License 2.0 (MPL-2.0)](https://www.mozilla.org/en-US/MPL/2.0/) and the [GNU Lesser General Public License v3.0 (LGPLv3)](https://www.gnu.org/licenses/lgpl-3.0.html). See [LICENSE](LICENSE) for details.

Maintained with ❤️ by **[TONLab](https://tonlab.org)** / **[@tonlab-dev](https://github.com/tonlab-dev)**.
