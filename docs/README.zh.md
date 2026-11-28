<p align="center">
  <img src="assets/aethel-logo.gif" width="160" alt="Project Aethel Animated Logo" />
</p>

<h1 align="center">Project Aethel</h1>

<p align="center">
  <strong>面向 LibreOffice Writer 与 Calc 的本地优先多模态 AI 工作区</strong>
</p>

<p align="center">
  <a href="https://github.com/tonlab-org/aethel"><img src="https://img.shields.io/badge/version-v2.0.0-blue.svg" alt="Version v2.0.0" /></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/license-MPL--2.0%20%2F%20LGPLv3-green.svg" alt="License: MPL-2.0 / LGPLv3" /></a>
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
  🌐 <a href="../README.md">English</a> | <a href="README.de.md">Deutsch</a> | <a href="README.fr.md">Français</a> | <a href="README.es.md">Español</a> | <a href="README.it.md">Italiano</a> | <a href="README.pt.md">Português</a> | <a href="README.ro.md">Română</a> | <a href="README.ru.md">Русский</a> | <strong>简体中文</strong> | <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="#-hero-demo-videos">演示视频</a> &middot;
  <a href="#-visual-showcase">视觉效果展示</a> &middot;
  <a href="#-core-capabilities">核心功能</a> &middot;
  <a href="#-quick-start--installation">快速开始</a> &middot;
  <a href="#-building-from-source--testing">源码构建与测试</a> &middot;
  <a href="#-privacy--open-source-license">隐私与开源许可证</a>
</p>

---

<a id="-hero-demo-videos"></a>
## 📽️ 演示视频

### 1. Calc 视觉克隆与实时动态公式

https://github.com/user-attachments/assets/643a6dca-3586-4eb2-a9d9-3477d6743df9

### 2. Writer 自主排版引擎与样式生成

https://github.com/user-attachments/assets/5dbae7ba-8689-4b9a-80f1-f183231b1046

### 3. 多模态侧边栏与语音交互工作流

https://github.com/user-attachments/assets/533e1d12-76a4-4287-a08f-c5bbafe284ed

---

<a id="-visual-showcase"></a>
## 🖼️ 视觉效果展示

### 无缝切换本地双引擎

在侧边栏中直接在 **llama.cpp** (`llama-server`) 与 **Ollama** 之间顺畅切换，具备自动服务探测与实时连接状态指示。

| llama.cpp / OpenAI Server | Ollama Local Daemon |
| :---: | :---: |
| ![Aethel Sidebar with llama.cpp](assets/sidebar-llamacpp.png) | ![Aethel Sidebar with Ollama](assets/sidebar-ollama.png) |
| *通过 llama.cpp 执行推理 (`http://127.0.0.1:8080`)* | *通过 Ollama 执行推理 (`http://127.0.0.1:11434`)* |

---

### Calc 视觉转版面克隆与实时公式

将任何表格截图或仪表盘图像粘贴到 LibreOffice Calc 中。Project Aethel 会自主将其转换为原生可编辑单元格、样式化表头、交替行底色以及真实有效的数学公式（`=SUM`、`=AVERAGE`、自动计算比率）。

| 处理前（粘贴的截图） | 处理后（LibreOffice 原生可编辑工作表） |
| :---: | :---: |
| ![Calc Before Clone](assets/calc-before-clone.png) | ![Calc After Clone](assets/calc-after-clone.png) |
| *粘贴至 Calc 电子表格中的原始表格截图* | *自主生成的原生电子表格，含计算公式与样式* |

---

### Writer 视觉排版与文档自主生成

将报告、时间表或公文备忘录截图粘贴至 LibreOffice Writer。Aethel 能够完美重构文档：包含自定义内边距的标题横幅、结构化多列表格与和谐一致的版式字号。

| 处理前（粘贴的截图） | 处理后（LibreOffice 原生可编辑文档） |
| :---: | :---: |
| ![Writer Before Clone](assets/writer-before-1-clone.png) | ![Writer After Clone](assets/writer-after-1-clone.png) |
| *粘贴至 Writer 文档中的原始版面图像* | *完整重构的原生文档排版，带有专业段落样式* |

---

### Writer 等比例锁定图像尺寸微调

Aethel 的自主 UNO Action 引擎精准掌控图形几何参数，在调整嵌入式截图或配图尺寸时严格锁定原始纵横比，绝不拉伸变形。

| 原始粘贴图像 | 等比例锁定缩放后 |
| :---: | :---: |
| ![Writer Before Resize](assets/writer-before-2-resize-img.png) | ![Writer After Resize](assets/writer-after-2-resize-img.png) |
| *尺寸调整前的原始插入图片* | *已居中、添加外边距并保持精确比例缩放* |

---

<a id="-core-capabilities"></a>
## ⚡ 核心功能

### 👁️ 视觉克隆引擎 (Vision-to-Layout Cloner)
- **即时视觉克隆：** 将任意截图、发票、矩阵数据或报表直接粘贴进 Writer 或 Calc。
- **本地多模态模型支持：** 原生兼容通过 Ollama 或 `llama-server`（配合 `--mmproj` 参数）运行的本地视觉大模型（Qwen3.5、Qwen3-VL、Gemma 3/4、Llama 3.2 Vision 等）。
- **生成原生可编辑元素：** 输出真正的 LibreOffice 表格、彩色横幅、说明框与工作表单元格，而非静态图片。

### 🤖 自主 UNO Action 引擎
- **直通 LibreOffice 原生 API：** 深度集成 Universal Network Objects (UNO) 桥接器，精准可靠地执行文档操作。
- **电子表格（Calc）：** 多区域单元格批量填充、公式注入（`=SUM()`、`=PRODUCT()`、动态查找）、列宽自适应、表头底色与货币/百分比格式化。
- **文字处理（Writer）：** 彩色标题横幅、多列表格、排版精美的项目符号列表、加粗/斜体样式、矢量形状、页眉/页脚与页边距配置。
- **高精度图像控制：** 严格遵循纵横比锁定的图像尺寸缩放与文字环绕控制。
- **完备的撤销与导出：** 完美接入撤销/重做（Undo/Redo）历史栈，自动另存为 `.docx` / `.xlsx`，支持一键导出 PDF。

### 🔄 本地双后端自适应
- **Ollama 引擎：** 通过 `GET /api/tags` 自动枚举本地模型，通过 `POST /api/chat` 进行流式生成。
- **llama.cpp / OpenAI Server：** 连接高性能 `llama-server` 或任何兼容 OpenAI 协议的推理服务（`GET /v1/models` 与 `POST /v1/chat/completions`）。
- **平滑重连：** 服务重启时自动在常用端口（`11434` 与 `8080`）间检测并重新连接。

### 🎭 6 大专用 DNA 角色模型
经过针对性调优的采样温度与系统提示词，专为办公高频场景设计：

| 角色模型 | 核心定位 | 默认温度 | 推荐使用场景 |
| :--- | :--- | :---: | :--- |
| **`Default Assistant`** | 均衡全面，通用中立 | `0.3` *(Tools: 0.2)* | 日常起草、文字编辑、排版与通用任务。 |
| **`Spreadsheet Architect`** | 严谨精确，结构化公式驱动 | `0.15` *(Tools: 0.15)* | Calc 财务建模、动态函数公式与数据复核。 |
| **`Technical Editor`** | 精炼准确，绝无被动语态 | `0.2` *(Tools: 0.2)* | 技术规范、标准操作流程、说明书与校对。 |
| **`Creative Copywriter`** | 文笔生动，叙事感强，富有感染力 | `0.7` *(Tools: 0.2)* | 演讲稿、宣传文案、营销材料与创意表达。 |
| **`Corporate Executive`** | 简明干练，决策与 KPI 导向 | `0.25` *(Tools: 0.2)* | 董事会汇报备忘录、战略分析与高管通报。 |
| **`Legal Analyst`** | 用词严密，注重合规与风险防控 | `0.1` *(Tools: 0.1)* | 合同条款审核、法律法规对照与合规审查。 |

### 🛡️ 智能上下文与 100% 隐私安全
- **精准上下文模式：**
  - `Selected`：仅与当前选中的文本段落或表格区域交互。
  - `Entire Doc`：通读整篇文档生成长篇综述与结构化提要。
  - `Smart RAG`：针对大型手册或复杂报表的高效关键词语义检索。
- **动态上下文滑块：** 自由调节 `1k` 至 `32k` tokens 预算，严格锁定回答生成安全预留空间。
- **按文档隔离的独立记忆：** 每个文档依据唯一 UID 独立维护对话历史。
- **原生 9 语言界面：** 原生支持简体中文、英语、德语、法语、西班牙语、意大利语、葡萄牙语、罗马尼亚语和日语，支持实时切换。
- **真正的零云端依赖：** 后端服务 100% 基于 Python 3 标准库构建（无需 `pip` 安装任何第三方包，无外部二进制文件，绝无遥测收集）。

---

<a id="-quick-start--installation"></a>
## 🚀 快速开始与安装

### 第 1 步：安装扩展包 (`Aethel.oxt`)

从 [GitHub Releases](https://github.com/tonlab-org/aethel/releases) 下载最新发行版，或直接点击下载 [`Aethel.oxt`（直接下载）](https://github.com/tonlab-org/aethel/releases/latest/download/Aethel.oxt)。

#### 方法 A：图形界面安装（所有操作系统）
1. 启动 **LibreOffice Writer** 或 **Calc**。
2. 打开顶部菜单 **工具** → **扩展管理器...**（或快捷键 `Ctrl + Alt + E`）。
3. 点击 **添加...**，选中下载的 `Aethel.oxt` 文件并确认。
4. 重启 LibreOffice。

#### 方法 B：命令行安装 (`unopkg`)
- **Windows:**
  ```powershell
  & "C:\Program Files\LibreOffice\program\unopkg.com" add -f Aethel.oxt
  ```
- **Linux:**
  ```bash
  unopkg add -f Aethel.oxt
  ```

---

### 第 2 步：启动本地大模型服务

确保您本机的模型推理服务已正常运行：

#### 使用 Ollama：
```bash
# 启动支持视觉的多模态模型
ollama run qwen3-vl:8b-instruct

# 或在后台启动服务守护进程
ollama serve
```

#### 使用 llama.cpp (`llama-server`)：
```bash
# 启用多模态投影器的本地视觉推理
llama-server \
  -m models/qwen3-vl-8b-instruct.gguf \
  --mmproj models/qwen3-vl-8b-mmproj.gguf \
  --port 8080 \
  -ngl 99
```

---

### 第 3 步：在 LibreOffice 中启用 Aethel

1. 在 LibreOffice Writer 或 Calc 中，展开右侧 **侧边栏**（Sidebar）。
2. 点击 **Aethel** 图标切换至控制面板。
3. 从下拉菜单中选择当前就绪的模型。
4. 保持 **`Tools: ON`** 开关处于开启状态，使 Aethel 拥有操作表格、排版和写入公式的权限。
5. 输入提示词或直接粘贴截图，点击 **Submit** 按钮（或按下 `Enter` 键）！

---

<a id="-building-from-source--testing"></a>
## 🛠️ 源码构建与测试

### 打包 `.oxt` 扩展文件
Aethel 无需任何额外 Python 第三方库。只需使用标准的 Python 3 即可完成打包：

```bash
# 校验 XML 配置并构建 Aethel.oxt
python Aethel/build_oxt.py
```
生成的扩展包将保存在 `Aethel.oxt`（并同步备份到 `Aethel/dist/Aethel.oxt`）。

### 执行自动化测试套件
验证守护进程路由、客户端桥接与 UNO Action 引擎的完备性：

```bash
# 1. 后端核心单元测试（HTTP 服务、推理后端、RAG 检索、上下文限额）
python Aethel/backend/test_suite.py

# 2. 扩展界面与动作解析测试套件
python Aethel/test_extension.py
```

---

## 📖 参考文档与指南

- [用户实操手册与提示词范例库](../USER_GUIDE.md) — 详尽的提示词模版、彩色横幅指令、Calc 公式应用技巧及系统级语音输入方法。
- [系统架构蓝图与规范](../Aethel/AETHEL.md) — 详细的技术规格、UNO 桥接机制及后台进程生命周期管理。

---

<a id="-privacy--open-source-license"></a>
## 🔒 隐私保护与开源许可证

Project Aethel 严格秉持**本地优先**的纯粹安全设计：
- **绝对零云端依赖：** 您的所有文档、提示词指令及工作簿数据绝不离开本地设备或内网私有环境。
- **绝无隐私遥测：** 不追踪行为、不构建用户画像、不发送任何外部埋点分析数据。
- **开源许可证：** 采用 [Mozilla Public License 2.0 (MPL-2.0)](https://www.mozilla.org/en-US/MPL/2.0/) 与 [GNU Lesser General Public License v3.0 (LGPLv3)](https://www.gnu.org/licenses/lgpl-3.0.html) 双重开源许可。详见 [LICENSE](../LICENSE)。

由 **[TONLab](https://tonlab.org)** / **[@tonlab-dev](https://github.com/tonlab-dev)** 用 ❤️ 持续维护。
