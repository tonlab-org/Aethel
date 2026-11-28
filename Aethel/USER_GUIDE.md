# Project Aethel by TONLab — User Prompt Playbook & Quick Reference
> **Your Local-First AI Assistant for LibreOffice Writer & Calc**  
> *Private. High-Performance. Zero Cloud Dependencies.*

Welcome to **Project Aethel**! Aethel integrates local large language models (LLMs) and vision transformers directly into LibreOffice. Whether you are generating complex multi-column spreadsheets, styling polished executive reports, or cloning document layouts from pasted screenshots, Aethel works alongside you right from the LibreOffice sidebar.

---

## 1. Quick Start: Controls Explained

The Aethel sidebar gives you instant control over how your AI assistant interacts with your documents.

```
+--------------------------------------------------------------+
| [ AETHEL SIDEBAR ]                                           |
|                                                              |
| [ Tools: ON / OFF ]  <-- Action switch: Edits vs Consultation|
|                                                              |
| Context: ( ) Selected   ( ) Entire Doc   ( ) Smart RAG       |
|                                                              |
| Max Context: [======|----------------]  8k (1k - 32k)         |
|                                                              |
| Model: [ qwen3-vl:8b-instruct                     v ]        |
|                                                              |
| Persona: [ Spreadsheet Architect                  v ]        |
+--------------------------------------------------------------+
```

### The Tools Switch (Edits vs. Consultation)
* **`Tools: ON` (Default):** Aethel acts as an active **co-pilot**. When you give an instruction, Aethel executes real actions in LibreOffice: creating tables, formatting text, writing spreadsheet formulas, inserting banners, resizing graphics, and saving files.
* **`Tools: OFF` (Chat Mode):** Aethel acts as a **consultant and editor**. It reads your text, answers questions, writes summaries, proofs grammar, or audits financial numbers in the chat panel **without modifying a single character** in your active document.

### Essential Action Buttons
* **`Clear` (Brain & Chat Reset):** Resets both the chat window and Aethel's short-term DNA Memory log on the local daemon back to the clean welcome screen, giving you a fresh slate for a new topic or task.
* **`Save Prompt` (Reusable Templates):** Saves your current prompt as a reusable template.
  * *To save a template:* Type your prompt into the box and click **Save Prompt** (status confirms *"Prompt template saved."*).
  * *To load a template:* Click **Save Prompt** anytime the input box is empty to instantly reload your saved prompt!
* **`Stop` (Emergency Halt):** Immediately halts active model inferencing, freezes UI animations, and restores full interactive controls.
* **`🎙 Mic` (Speech-to-Text Dictation):** Activates your operating system's native voice recognition:
  * **Windows:** Dispatches native Windows Voice Typing (`Win + H`).
  * **macOS:** Prompts you to press `Fn` twice to start Apple Dictation.
  * **Linux:** Connects via ALSA/PortAudio or Vocalinux audio input.
  * *Hands-Free Submissions:* Dictate your prompt and end by saying **"press enter"** — Aethel automatically cleans the trigger phrase and submits your instruction!

### Context Modes (How Aethel Sees Your Work)
* **`Selected`:** Aethel only reads the text or Calc cells you currently have highlighted with your cursor.  
  * *Best for:* Laser-focused updates (e.g., "Add 10% to these numbers", "Make this paragraph more persuasive", "Highlight these cells in teal").
* **`Entire Doc`:** Aethel reads the full content of your open document or spreadsheet.  
  * *Best for:* Summaries, document-wide consistency audits, proofreading, and general Q&A (ideal for documents up to 15–20 pages).
* **`Smart RAG` (Retrieval-Augmented Generation):** Structure-aware semantic search that dynamically retrieves only the most relevant sections of very large files.  
  * *Best for:* 30+ page manuals, comprehensive legal agreements, or multi-tab financial workbooks where you need specific answers without exceeding model memory.

### Max Context Slider (1k – 32k)
The slider allows you to dial in the exact token memory allocated to your document:
* **`1k – 4k` (Fast & Agile):** Perfect for quick cell edits, single-paragraph rewrites, and laptops with modest GPU memory.
* **`8k – 16k` (Balanced Workhorse):** Recommended default for standard documents, multi-page reports, and medium-sized spreadsheets.
* **`32k` (Deep Research):** Ideal for comprehensive analysis of long reports on desktop workstations with dedicated GPUs.

### Recommended Local Models (Ollama & llama.cpp)
Aethel seamlessly connects to your local **Ollama** (`http://localhost:11434`) or **llama-server** (`http://localhost:8080`):
* **`qwen3-vl:8b-instruct` (Recommended All-Rounder):** Exceptional multimodal intelligence. Excels at document layout cloning, image understanding, complex data tables, and structured writing.
* **`qwen3:8b` (Data & Text Champion):** Outstanding logic and math. Highly reliable for Calc formulas, financial schedules, and corporate prose.
* **`qwen3-vl:4b-instruct` (Agile Vision):** Fast layout cloning and text generation optimized for laptops and 8GB VRAM environments.
* **`gemma3:4b` (Ultra-Fast Assistant):** Snappy response speed for drafting, proofreading, and quick formatting.

---

## 2. DNA Personas — Choosing the Right Mode

Aethel provides 6 tailored **DNA Personas** in the sidebar dropdown. Each persona dynamically adjusts temperature, tone, sampling, and system instructions for maximum effectiveness:

| Persona | Focus & Tone | Default Temp | Recommended Use Cases |
| :--- | :--- | :--- | :--- |
| **`Default Assistant`** | Balanced, helpful, app-neutral | `0.3` *(Tools: 0.2)* | Everyday drafting, editing, general formatting, and running actions across both Writer and Calc. |
| **`Spreadsheet Architect`** | Rigorous, formula-driven, structural | `0.15` *(Tools: 0.15)* | **Calc spreadsheets**, multi-column financial models, live formulas (`=B2*C2`, `=SUM`, `=AVERAGE`), budget matrices, and sheet management. |
| **`Technical Editor`** | Precise, concise, zero passive voice | `0.2` *(Tools: 0.2)* | Engineering specs, technical proposals, user manuals, and rigorous structural proofreading. |
| **`Creative Copywriter`** | Vivid, engaging, narrative-driven | `0.7` *(Tools: 0.2)* | Marketing copy, keynote speeches, blog articles, persuasive introductions, and creative prose. |
| **`Corporate Executive`** | Decisive, active-voice, KPI-oriented | `0.25` *(Tools: 0.2)* | Executive summaries, board briefing memos, strategy decks, KPI highlights, and high-level updates. |
| **`Legal Analyst`** | Formal statutory phrasing, risk-focused | `0.1` *(Tools: 0.1)* | Contract reviews, statutory phrasing, compliance scrutiny, and liability audits (especially powerful with **Tools: OFF**). |

> [!TIP]
> When **`Tools: ON`** is active, Aethel automatically clamps the temperature to `<= 0.2` across every persona to ensure deterministic, zero-hallucination execution of document actions.

---

## 3. LibreOffice Writer — What to Say

When working in Writer with **`Tools: ON`**, Aethel automatically defaults to Microsoft Word format (**`.docx`**) whenever you save. Here are copy-pasteable prompts for common tasks:

### Colored Banners & Header Bars
Create crisp, professional callout banners at your cursor position:
> "Insert a dark navy banner titled 'EXECUTIVE SUMMARY' with white bold centered text."

> "Create a dark slate header banner titled 'PROJECT MILESTONES — Q4 2026'."

> "Add an emerald green banner titled 'ACTION REQUIRED' above the table."

### Structured Tables & Schedules
Generate styled tables with explicit column widths, colored header rows, and alternating data:
> "Create a 4-column project milestone table with headers: Milestone, Owner, Target Date, and Status. Make the header background dark slate (#1E293B) with bold white text. Add 4 realistic rows."

> "Insert a 2-column key findings table with headers 'Observation' and 'Risk Level'. Set column widths to 70% and 30%."

> "Insert a 3-column deliverables schedule with a subtle grey zebra-striping background on alternating rows."

### Headers, Footers & Dynamic Page Numbers
Configure professional document margins and running headers/footers in one step:
> "Configure the document header with 'TONLab | Confidential' and add a footer with dynamic page numbers centered as 'Page X of Y'."

> "Add a page footer with 'Internal Use Only' aligned to the left and page numbers on the right."

### Inline Text Formatting (Styling Phrases & Words)
Format specific phrases across your document without losing your place:
> "Make every mention of 'Approved' bold and dark green."

> "Make every mention of 'Huang' bold and dark blue across the document."

> "Highlight all safety warnings containing the word 'CAUTION' in soft yellow with bold text."

> "Format the heading 'Q4 Financial Highlights' to 16pt bold Navy Blue."

### Resizing & Aligning Images
Control pictures, diagrams, and screenshots already in your document:
> "Resize the image to 70% and center it on the page."

> "Resize the photo to 12cm wide and align it to the center."

> "Resize the screenshot to 50% of page width."

### Search & Replace, Page Setup, Saving & Export
> "Replace all occurrences of 'Acme Corp' with 'TONLab Technologies'."

> "Change page orientation to Landscape with 2cm margins all around."

> "Save this document as Q4_Strategy_Report."  
*(Automatically saves as `Q4_Strategy_Report.docx`)*

> "Export this document as PDF."  
*(Generates a pristine PDF in your working directory)*

---

## 4. LibreOffice Calc — What to Say

When working in Calc with **`Tools: ON`**, Aethel defaults to Microsoft Excel format (**`.xlsx`**) and preserves full numeric and formula integrity. Select **`Spreadsheet Architect`** from the Persona dropdown for optimal performance!

### Multi-Column Tables with Live Formulas
Aethel writes genuine spreadsheet formulas (`=B2*C2`, `=SUM(...)`), never static numbers that fail to update:
> "Create a 5-column Budget Breakdown table starting at A1 with headers: Category, Budget, Actual, Variance, and Status. Put live formulas in the Variance column (=B2-C2). Include 4 data rows and a TOTAL row at the bottom with =SUM(B2:B5), =SUM(C2:C5), and =SUM(D2:D5)."

> "Generate an Employee Payroll table with Employee, Hourly Rate, Hours Worked, and Gross Pay (=B2*C2). Add 5 employee rows and a Total Gross Pay row."

> "Build a Sales Commission schedule with Salesperson, Monthly Target, Actual Sales, and Achievement % (=C2/B2). Format the Achievement column as percentage."

### Formatting Rows, Ranges & Totals (Colors & Fonts)
Style your data with modern corporate palettes (Navy, Dark Teal, Slate, Charcoal, Emerald):
> "Format the header row A1:E1 with dark teal background (#0F766E) and white bold centered text."

> "Make the TOTAL row at A6:E6 bold with a light slate background and top/bottom borders."

> "Format column B and C as currency ($) with 2 decimal places."

> "Highlight cells D2:D5 in soft amber if they are under budget."

### Updating Highlighted / Selected Cells (`Selected` Mode)
Highlight cells on your sheet with your mouse, switch Context to **`Selected`**, and talk directly to those cells:
> **Math on Selection:**  
> "Add 10 to each of the selected cells."  
> "Increase all highlighted numbers by 15%."  
> "Subtract 500 from the selected values."

> **Styling on Selection:**  
> "Make the font color white and background dark navy on selected cells."  
> "Make the selected cells bold and center-aligned."

### Managing Sheets
Control multi-tab workbooks effortlessly:
> "Add a new sheet named '2026 Forecast'."

> "Rename the active sheet to 'Q4 EV Fleet'."

> "Switch to the 'Summary' sheet."

> "Delete the sheet named 'Scratchpad'."

### Saving & Exporting Spreadsheets
> "Save this workbook as EV_Fleet_Nov_2026."  
*(Automatically saves as `EV_Fleet_Nov_2026.xlsx`)*

> "Export this spreadsheet as PDF."

---

## 5. Vision Layout Cloning (Screenshots to Live Docs & Sheets)

Aethel's multi-modal vision engine allows you to turn static images into editable documents.

```
[ Png / Screenshot ] ---> Paste into LibreOffice ---> Prompt Aethel ---> [ Editable Table & Doc ]
```

### How to Clone Any Layout:
1. **Take a screenshot** of any dashboard, invoice, PDF page, paper form, or table (e.g. with `Win+Shift+S` on Windows or `Cmd+Shift+4` on macOS).
2. **Paste the image** directly into your open Writer document or Calc sheet (`Ctrl+V`).
3. **Select a Vision Model** in the sidebar (e.g. `qwen3-vl:8b-instruct` or `qwen3-vl:4b-instruct`).
4. **Prompt Aethel in the sidebar:**

#### Exact Visual Layout Replication:
> "Clone the layout of the pasted screenshot into an editable table with the exact columns, headers, and colors shown in the image."

#### Structural Adaptation (New Data):
> "Replicate the exact design and column structure of this pasted invoice, but populate it with our new consulting services for November 2026."

#### Screenshot to Calc Spreadsheet:
> "Analyze the pasted table screenshot and build an identical live Calc spreadsheet with headers, clean numeric data, and calculated total formulas."

---

## 6. Pro Tips for Best Results with Local Models

### 1. Be Specific with Ranges & Coordinates
Local models love exact boundaries. While Aethel automatically detects selections, providing explicit hints produces flawless results on the first attempt:
* *Instead of:* "Make the headers look nice."
* *Say:* "Format the header row A1:E1 with dark teal background (#0F766E) and bold white text."

### 2. The 'Tools: OFF' Analysis Power Move
When you want feedback rather than immediate file modification, switch to **`Tools: OFF`** and **`Entire Doc`**:
* "Review this entire proposal and highlight the top 3 commercial risks."
* "Summarize this 10-page report into 5 executive bullet points."
* "Check this draft for passive voice and suggest punchier phrasing."

Aethel will give you deep, thoughtful critique in the sidebar chat while leaving your document completely untouched. Use the **`Legal Analyst`** or **`Technical Editor`** persona for best results.

### 3. One-Click Instant Undo (`Ctrl+Z`)
Every action Aethel performs is registered with LibreOffice's native transaction engine. If an AI generation isn't quite what you wanted:
* Press **`Ctrl+Z`** (or **`Cmd+Z`** on Mac) on your keyboard to instantly roll back the entire AI operation in one step.
* Or simply tell Aethel in chat: **"Undo that."**

### 4. Keep Numeric Columns Strictly Numeric in Calc
When requesting spreadsheets with formulas, instruct Aethel to leave numeric columns clean:
* "Make sure all budget numbers are pure numeric values so formulas calculate correctly without `#VALUE!` errors."

### 5. Seamless Microsoft Office Compatibility
Aethel is built for modern cross-platform workflows:
* Word documents are always saved as **`.docx`** (Word 2007–365 XML).
* Spreadsheets are always saved as **`.xlsx`** (Excel 2007–365 XML).
* You can open, edit, and share files with Microsoft 365 or Google Workspace users with zero conversion friction.

---

## 7. Advanced Diagnostics (Optional)

Aethel runs a zero-dependency local Python backend on `http://127.0.0.1:8000`, auto-started silently in the background by LibreOffice. For troubleshooting or status checks, advanced users can open these read-only diagnostic URLs directly in any web browser:

* **`http://127.0.0.1:8000/api/v2/health`** — Checks the background engine health, active uptime, and local LLM server connection status.
* **`http://127.0.0.1:8000/api/v2/models`** — Displays live discovered local models currently detected from Ollama or llama-server.
* **`http://127.0.0.1:8000/api/v2/personas`** — Views active DNA persona blueprints, system configurations, and sampling temperatures.

---

*Project Aethel is developed by TONLab — Empowering local, private, and autonomous AI productivity.*  
*Official Portal: [https://tonlab.org](https://tonlab.org)*
