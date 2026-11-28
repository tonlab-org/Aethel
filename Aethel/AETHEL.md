# TONLab | Project Aethel 2.0.0: Architectural Blueprint & System Instructions
**Official Project Portal:** [https://tonlab.org](https://tonlab.org)

## 1. System Vision
Aethel is a premium, local-first multi-modal AI Assistant Engine and autonomous workspace for LibreOffice. It interfaces with rich office documents (spreadsheets, word processing documents, presentations, and vector layouts) utilizing local LLMs, vision transformers, and a self-evolving DNA Long-Term Memory log.

---

## 2. Core Architecture Rules
- **Non-Blocking Runtime:** The user interface layer must NEVER perform direct I/O blocking calls. The LibreOffice UI communicates asynchronously over local HTTP/WebSockets to a background daemon service.
- **Strictly Local Stack:** Standard models interface dynamically with `Ollama` (`http://localhost:11434`) or OpenAI-compatible engines like `llama-server` (`http://localhost:8080`), supporting any active text or multi-modal vision nodes loaded into the local environment without hardcoded model restrictions.
- **Zero-External-Dependency Backend Rule:** The backend daemon (`server.py`) and all core components must remain 100% Python standard library (no pip dependencies or third-party wheels) across Windows, Ubuntu, Arch Linux, and macOS. This guarantees that LibreOffice's embedded Python runtime can execute the entire backend seamlessly without requiring external package installations.
- **Mirrored Source Directories Rule:** The source trees across `Aethel\extension\src\pythonpath\`, `Aethel\extension\src\`, and `Aethel\backend\` must always remain synchronized. Core modules (`actions.py`, `client_bridge.py`, `server.py`, `daemon_manager.py`, `sidebar_ui.py`) are maintained as unified, identical source files across both standalone testing and extension runtime trees.
- **Standard Build & Packaging Workflow:**
  1. Create a timestamped zip backup in `_backups/` (e.g. `_backups/Aethel_pre_feature_<timestamp>.zip`).
  2. Sync all mirrored source folders across `backend/` and `extension/src/pythonpath/`.
  3. Run pre-flight bytecode compilation validation (`python -m py_compile`) across all `.py` files.
  4. Purge temporary cache folders (`__pycache__`), run package bundling (`python build_oxt.py`), and verify extension registration on Windows via:
     ```powershell
     & "C:\Program Files\LibreOffice\program\unopkg.com" add --suppress-license -f Aethel.oxt
     ```

---

## 3. Silent Daemon Auto-Start & Process Lifecycle (Port 8000)
The background daemon manager (`daemon_manager.py`) provides zero-terminal, non-blocking silent auto-start for the backend:
- **Rapid Health Check:** On extension initialization, probes `GET http://127.0.0.1:8000/health` with a fast 0.5s timeout. If responding with HTTP 200/204, connection is established immediately without spawning duplicate processes.
- **Silent Detached Spawning:** If the daemon is offline, it spawns `server.py` using `sys.executable`. If `sys.executable` points to `soffice.bin`, `soffice.exe`, or `libreoffice`, it automatically falls back to system Python interpreters (`python3` or `python`).
  - **Windows:** Applies `subprocess.CREATE_NO_WINDOW` (0x08000000) and `STARTUPINFO` with `STARTF_USESHOWWINDOW` (`wShowWindow = 0` / `SW_HIDE`) to prevent terminal flash.
  - **Linux / macOS:** Spawns with `start_new_session=True` and redirects `stdin`/`stdout`/`stderr` to `subprocess.DEVNULL` to ensure clean detachment.
- **Connection Polling:** Executes a non-blocking 3–4s polling loop against `/health` before declaring the connection ready.

---

## 4. Dual-Backend Architecture (Ollama + llama.cpp / OpenAI-Compatible)
Aethel dynamically routes inference and model discovery across local LLM providers:
- **Model Discovery:**
  - Primary probe: `GET {base_url}/api/tags` (Ollama format).
  - Fallback probe: `GET {base_url}/v1/models` (`llama-server`, LM Studio, vLLM OpenAI-compatible format).
  - Returns a unified payload with model identifiers and provider flavor (`"ollama"` vs `"openai"`).
- **Dual Inference Routing:**
  - Ollama endpoints route to `POST {base_url}/api/chat` supporting NDJSON streaming.
  - OpenAI endpoints route to `POST {base_url}/v1/chat/completions` supporting standard Server-Sent Events (`data: {json}`) and non-streaming modes.
- **Dynamic Status Indicators:**
  - Sidebar status bar dynamically reflects active provider state (e.g. `"Ollama online: 4 model(s) ready"` vs `"OpenAI / llama.cpp online: 1 model(s) ready"`).
- **Auto-Fallback Probing:**
  - On startup or manual refresh, if the saved host URL is unreachable (e.g., user stopped `llama-server` and started Ollama, or vice versa), the client bridge auto-probes `http://127.0.0.1:11434` and `http://127.0.0.1:8080`. If one responds, it automatically updates the host URL and refreshes the model dropdown.
- **UI Settings Listeners:**
  - An `XTextListener` with a 600ms debounce (`threading.Timer(0.6, ...)`) auto-detects host URL paste and edit events.
  - An `XKeyListener` intercepts keyboard events on `OllamaUrlInput`: pressing `Enter` triggers an immediate live host ping/refresh while safely preventing accidental chat prompt submissions.

---

## 5. Context Budget Enforcer & Anti-Loop Guardrails
To prevent model context choking and catastrophic repetition loops:
- **Interactive Context Slider:**
  - A scrollbar control (`UnoControlScrollBarModel`, range `1k–32k`, default `4k`) binds directly to `max_context_tokens`.
- **Pre-Flight Budget Enforcer (`enforce_prompt_budget`):**
  - **Conservative Estimator:** Uses 3.0 characters/token ratio.
  - **Output Headroom:** Always reserves 25% of `max_context_tokens` (minimum 512 tokens) for generation headroom + 128 tokens for system delimiters:
    `prompt_budget = max(512, max_context_tokens - output_reserve - 128)`.
  - **Strict Retention Priority:**
    1. System directives and the latest user prompt are always preserved intact.
    2. Oldest conversation turns are pruned first.
    3. If still exceeding budget, the injected `<document>...</document>` body is clipped with an explicit truncation notice (`[Document truncated to fit Xk context budget]`).
    4. Smart RAG dynamically scales top-k chunks down to fit the residual budget.
- **Anti-Loop Guardrails:**
  - The injected `<document>` block is positioned BEFORE the user instruction in the prompt structure, preventing LLMs from falling into document echo loops.
  - System prompt directives strictly prohibit verbatim document repetition.
  - Generation parameters enforce anti-repetition: `repeat_penalty: 1.15` and `repeat_last_n: 256` for Ollama; `frequency_penalty: 0.3` for OpenAI / `llama-server` endpoints.

---

## 6. Resilience, Disconnect Handling & Gemma 2 Compatibility
- **ThreadingHTTPServer with Disconnect Suppression:**
  - `server.py` implements a pure standard library multi-threaded HTTP server (`ThreadingHTTPServer`).
  - Network handlers safely catch and suppress socket disconnect exceptions (`BrokenPipeError`, `ConnectionResetError`, `ConnectionAbortedError`, `OSError`), terminating upstream LLM generators cleanly when the client or LibreOffice sidebar cancels a request.
- **Extended Timeouts:**
  - Generation socket timeout is set to 600s in `client_bridge.py` to support deep reasoning and large models on CPU-only machines.
  - Health checks and status probes utilize fast 0.5s–2.0s timeouts to prevent UI freezes.
- **Gemma 2 System Prompt Compatibility (`flatten_system_messages`):**
  - For models that disallow separate `system` roles (such as Google Gemma 2), system directives are automatically prepended and merged into the first `user` role message.
- **Transparent Error Surfacing:**
  - HTTP 400/500 errors and backend exceptions are surfaced directly in the chat stream with `[AETHEL ERROR]`, providing diagnostic feedback rather than silent failures.

---

## 7. UI Controls, Dropdown Management & Streaming Protocol
- **Zero Hardcoded Model Fallbacks:**
  - All stale static fallback model strings are eliminated. Before populating model lists from `/api/tags` or `/v1/models`, `ModelCombo` is wiped clean via `combo.removeItems(0, count)`.
  - If unreachable or no models exist, the dropdown displays `"No models found"`. Aethel NEVER triggers automatic model pulls.
- **Streaming & Execution Marker Protocol:**
  - Live token streaming buffers incoming deltas in an 80ms throttled window.
  - Action markers (`||AETHEL_EXECUTE:...||` and `||AETHEL_EXECUTE||...||/AETHEL_EXECUTE||`) are intercepted during streaming and completely stripped from visible chat output via `strip_execute_blocks()`.
  - Assistant responses enforce double-newline separation (`

[AETHEL]
`) to prevent text from gluing directly onto user queries. Duplicate `[AETHEL]` header blocks are suppressed after tool completion.

---

## 8. DNA Memory Specification
- **Short-Term Context:** A rolling conversational queue limited to recent message frames with automatic token-window pruning to prevent model context choking.
- **DNA Persona Profiles:** Maintain native persona archetypes (`Creative`, `Technical`, `Executive`, `Legal`) to dynamically adjust sampling parameters (temperature, top-p) and system instruction definitions.
- **Long-Term Memory:** Evolves beyond basic home-directory JSON tracking. Interactions generate semantic summaries, entity extractions, and user preference deltas written out as time-stamped vector embeddings and structured memory maps.

---

## 9. Multi-Modal Vision & RAG Engine Specifications
- **Text RAG Processing:** Breaks down active open document buffers using structure-aware chunking parameters (preserving heading hierarchies, table boundaries, and footnote references).
- **Vision RAG Processing:** When working with complex templates or dense spreadsheets, viewport frames or PDF page exports pass through local vision model pipelines to generate structural Markdown layouts before vector ingestion.
- **Multi-Modal Vision Pipeline:**
  - Raw viewport captures or spreadsheet canvas sections pass to the `/api/v2/vision/parse` worker as Base64-encoded payloads.
  - Dynamically routes through any active vision-capable model node configured in the local Ollama instance (e.g. `qwen2.5-vl`, `qwen3-vl`).
  - Converts complex visual structures (merged cell borders, coordinate boxes, floating callouts, structural text fields) into standardized, clean Markdown tables and spatial descriptors before appending to the local RAG context array.

---

## 10. Universal Tool Ingestion Architecture: LibreOffice UNO Edition

### 10.1 Core Architecture & Transport Layer
- **Model-Agnostic Intent Engine:** Exposes a deterministic subset of the LibreOffice UNO (Universal Network Objects) API to any LLM via structured system prompt definitions. The LLM remains agnostic of C++/Python-UNO internals, emitting standardized JSON transaction packets.
- **IPC Socket Bridge:** Communicates with the active LibreOffice process over a local URP socket (`uno:socket,host=127.0.0.1,port=2002;urp;StarOffice.ComponentContext`).
- **SolarMutex & Controller Locking:** To prevent UI thread deadlocks and visual flickering during multi-step mutations, the execution daemon automatically wraps batch packets in `document.lockControllers()` and `document.unlockControllers()`.

### 10.2 Context Injection Markers (Grounding the Model)
Before dispatching user instructions to the LLM, the sidebar automatically inspects the document state and injects structural context markers:
- `[ACTIVE CALC SELECTION: <range>]`: Extracts the exact active Calc selection address (e.g. `Sheet1.A1:C16`) and cell statistics so relative commands target selected cells accurately without defaulting to `A1:A1`.
- `[EMBEDDED IMAGE DETECTED: User has an image in the document]`: Injected when an embedded graphic or shape is selected or present in Writer/Calc, prompting the model to invoke `vision_clone_layout`.

---

### 10.3 Universal Action Registry (LibreOffice Suite)

#### A. State Inspection & Context Discovery (Read-Only)
*Required before mutation to ground the LLM in the active document's geometry and styles.*
- `context_get_active_selection() -> dict`
  Returns active component type (`Calc`, `Writer`, `Impress`), current cursor coordinates, selected range address, or selected object `shape_id`.
- `context_inspect_structure(scope: str, depth: int) -> dict`
  Dumps document topology (e.g., sheet names and used range bounds in Calc, heading outline tree in Writer, or slide master names in Impress).
- `context_read_range(target_address: str, include_formulas: bool) -> list[list]`
  Extracts raw values, data types, and underlying formula strings from a specified Calc range or Writer table.

#### B. Calc (Spreadsheets & Data Modeling)
- `calc_generate_table(sheet_name: str, start_cell: str, headers: list[str], matrix_data: list[list], style_preset: str)`
  Spawns structured ranges via `setDataArray()` for high-speed bulk insertion and applies native AutoFormat table themes. Evaluates live formulas starting with `=` via `setFormula()`.
- `calc_inject_formula(target_range: str, formula_array: list[str], is_array_formula: bool)`
  Injects localized or English UNO formula strings (`SUM`, `XLOOKUP`, or custom Python-UNO add-in functions) across single cells or ranges, resolving coordinates directly via `sheet.getCellRangeByName()`. Allows writing plain text strings (such as `'TOTAL'`) via `setString()`.
- `calc_set_cell_value(cell_reference: str, value: Any)`
  Sets a cell or range value/formula directly. Accepts `cell_reference` (e.g. `"B4"`, `"Sheet1.A1"`), `cell_range`, `cell`, or `target` along with `value` (numeric, string, or formula starting with `=`). Supported aliases: `set_cell_value`, `calc_set_cell`, `set_cell`.
- `calc_format_cell_color(cell_address: str, color_hex: str, font_color: str = None, sheet_name: str = None)`
  Formats cell background color (`CellBackColor`, default) and/or font color (`CharColor`) from hex strings on a cell or rectangular range in Calc. To set both background color and text color on a range (e.g. dark blue background with white text), use ONE call with both `color_hex` (background) and `font_color` (text). Supported aliases: `format_cell_color`, `calc_set_cell_color`, `calc_format_cell`, `set_cell_color`.
- `calc_manage_sheets(action: str, sheet_name: str = None, new_name: str = None)`
  Manages spreadsheet tabs/sheets in LibreOffice Calc:
  - `"create"` / `"add"`: Creates a new sheet tab via `insertNewByName(sheet_name, sheets.getCount())` and immediately switches to it.
  - `"rename"`: Renames `sheet_name` (or active sheet) to `new_name` via `sheet.setName(new_name)`.
  - `"delete"` / `"remove"`: Removes `sheet_name` via `sheets.removeByName(sheet_name)`.
  - `"switch"` / `"activate"` / `"select"`: Sets active sheet tab via `controller.setActiveSheet(sheet)`.
  - `"copy"`: Copies `sheet_name` to `new_name` via `sheets.copyByName()`.
- `calc_apply_conditional_format(range_address: str, condition_rule: dict, style_name: str)`
  Configures `XSheetConditionalEntries` for dynamic data-bars, color scales, or formula-driven threshold highlights, automatically creating CellStyles as needed and applying immediate visual highlights.
- `calc_create_pivot_table(source_range: str, target_cell: str, row_fields: list[str], column_fields: list[str], data_fields: list[dict])`
  Constructs native DataPilot (`XDataPilotTables`) summary tables with specified aggregation functions (`SUM`, `AVERAGE`, `COUNT`).
- `calc_generate_chart(sheet_name: str, data_range: str, anchor_cell: str, chart_type: str, title: str)`
  Instantiates native `com.sun.star.chart2` diagrams anchored to the grid.

#### C. Writer (Word Processing & Layout)
- `writer_insert_text(text: str, alignment: str = "left")`
  Inserts text at the current cursor or selection in LibreOffice Writer. Accepts `text` and optional paragraph `alignment` (`"left"`, `"center"`, `"right"`, `"justify"`). Features safe cursor retrieval: if a graphic or shape is selected, automatically falls back to `doc.Text.getEnd()` to prevent invalid text range exceptions. Supported aliases: `insert_text`, `writer_append_text`, `writer_type_text`.
- `writer_insert_semantic_block(cursor_anchor: str, markdown_content: str, paragraph_style: str, page_break_before: bool)`
  Parses Markdown AST and injects text via `XTextCursor`, mapping blocks to native paragraph (`Heading 1`, `Text Body`) and character styles.
- `writer_format_text(target_text: str = None, bold: bool = None, italic: bool = None, underline: bool = None, font_color_hex: str = None, highlight_color_hex: str = None, font_size: float = None, use_selection: bool = False)`
  Universal inline text formatting tool for Writer documents and Calc sheets. Searches the document body, headers/footers, and table cells for `target_text` (or applies to active text selection) and sets bold, italic, underline, font color, highlight color, and font size directly without overwriting surrounding text or structure.
- `writer_resize_images(scale_percent: float = None, width_cm: float = None, height_cm: float = None, keep_aspect_ratio: bool = True, fit_to_container: bool = True, anchor_as_char: bool = True, align: str = "CENTER", target_scope: str = "ALL", padding_mm: float = 2.0)`
  Universal image resizer and cell-fitter. Scales images by percentage or centimeters, preserves true camera bitmap aspect ratio (`keep_aspect_ratio=True`), normalizes across document (`ALL`, `TABLE_ONLY`, `BODY_ONLY`), dynamically fits table cells, locks anchors as character (`AS_CHARACTER`), applies paragraph alignment, and sets image padding/spacing.
- `writer_insert_table(rows: int, cols: int, data: list[list], col_widths_percent: list[int] = None, header_bg_hex: str = None, cell_bg_map: dict = None, border_color_hex: str = "#CBD5E1", space_after_cm: float = 0.4)`
  Universal Writer table builder. Inserts structured tables with relative column widths (`TableColumnSeparators`), Markdown cell formatting (`**bold**`, `*italic*`, `
`), header/cell background colors, and borders. Built-in safe cursor handling checks `is_valid_text_range()`; if an image or drawing shape is selected, it falls back to `doc.Text.getEnd()` so table creation never crashes.
- `writer_configure_page_header_footer(header_left: str = None, header_center: str = None, header_right: str = None, footer_left: str = None, footer_center: str = None, footer_right: str = None, include_page_numbers: bool = True, page_number_format: str = "Page X of Y")`
  Configures running headers, footers, and live dynamic PageNumber (`SubType=1`, Arabic) and PageCount UNO fields.
- `writer_search_and_replace(search_pattern: str, replace_string: str, is_regex: bool, match_case: bool)`
  Executes document-wide regex mutations using `XSearchDescriptor` and `XReplaceDescriptor`.
- `writer_manage_track_changes(action: str, author_name: str, target_anchor: str, comment_text: str)`
  Toggles redline recording, accepts/rejects specific tracked revisions, or anchors `com.sun.star.text.textfield.Annotation` notes.
- `writer_generate_toc(target_anchor: str, title: str, max_levels: int, update_existing: bool)`
  Builds or refreshes native `com.sun.star.text.ContentIndex` tables of contents and refreshes page numbering fields.

#### D. Impress & Draw (Presentations & Vector Graphics)
- `impress_create_slide(insert_index: int, master_page: str, layout_id: int, title: str, body_bullets: list[str], speaker_notes: str)`
  Spawns slides mapped to master templates (`XDrawPages`), populating title/body text frames and attached notes pages.
- `graphics_spawn_shape(page_index: int, shape_type: str, x_cm: float, y_cm: float, width_cm: float, height_cm: float, style_props: dict)`
  Creates vector primitives, connectors, or image frames (`com.sun.star.drawing.Shape`) with exact coordinate geometry.
- `graphics_transform_shape(shape_id: str, x_cm: float, y_cm: float, width_cm: float, height_cm: float, rotation_deg: float, style_props: dict)`
  Mutates position, bounding box dimensions, z-order, fill hex, or line stroke of an existing graphic object.

#### E. Global Document & Lifecycle Operations
- `document_manage_styles(family: str, style_name: str, parent_style: str, properties: dict)`
  Creates or modifies `CellStyles`, `ParagraphStyles`, or `PageStyles` (e.g., setting hex backgrounds, font families, or page margins).
- `document_configure_page_setup(orientation: str = None, margin_preset: str = None, margin_top_cm: float = None, margin_bottom_cm: float = None, margin_left_cm: float = None, margin_right_cm: float = None, fit_to_pages_wide: int = None, fit_to_pages_tall: int = None)`
  Universal page orientation, margins, and print-scaling tool for LibreOffice Writer and Calc. Flips Landscape/Portrait, adjusts margins (`NARROW`, `NORMAL`, `WIDE`, exact cm), and fits Calc sheets to 1 page wide (`fit_to_pages_wide=1`).
- `document_undo(steps: int = 1)`
  Reverts the last N actions on the active document's `XUndoManager` stack (or dispatches `.uno:Undo`).
- `document_redo(steps: int = 1)`
  Re-applies the last N undone actions on the active document's `XUndoManager` stack (or dispatches `.uno:Redo`).
- `document_execute_macro(script_uri: str, payload_args: dict)`
  Triggers allow-listed, sandboxed Python-UNO scripts (`vnd.sun.star.script:...`) embedded within the document or user profile.
- `document_save(file_name: str = None, folder_path: str = None)`
  Saves the active working document (.docx for Writer, .xlsx for Calc). If the document already has a location on disk, invokes `doc.store()` directly; otherwise saves to `folder_path` or the user's Desktop via `doc.storeAsURL()`.
- `document_export_target(format_type: str = "PDF", export_path: str = None, filter_options: dict = None)`
  Exports active document to PDF (or other formats). Automatically resolves output directory to active document folder (if saved) or user's Desktop, and selects `writer_pdf_Export` (Writer) or `calc_pdf_Export` (Calc).
- `vision_clone_layout(target_app: str = "WRITER", image_path: str = None, custom_topic: str = None, save_blueprint_as: str = None, remove_reference_image: bool = True, model: str = None)`
  Universal Vision-to-Layout Cloner powered by local vision models. Replicates or clones screenshot/reference image layout into editable Writer documents or Calc spreadsheets. Extracts image from disk path or active document graphics, decomposes layout structures (headers, metadata cards, data grids, photo slots, formula aggregations), adapts to custom topics if requested, optionally persists the blueprint to `Aethel/blueprints/<name>.json`, and executes layout blocks on the active document.
  - **Model Parameter Handling:** Resolves model from explicit parameter, active `ModelCombo`, or default (`qwen2.5-vl`); never passes an empty string or `()`.
  - **User-Facing Error Reporting:** If the backend returns HTTP 400/500 (e.g., active model lacks vision support or `llama-server` was started without `--mmproj`), the system surfaces a clear, actionable notification:
    > *"Vision failed: the active model does not support images (or llama-server was started without --mmproj). Please switch to a Vision model like qwen3-vl or qwen2.5-vl."*
- `document_insert_chart(chart_type: str = "donut", title: str = "", labels: list = None, values: list = None, colors: list = None, start_cell: str = "D2", width_cm: float = 13.5, height_cm: float = 9.0)`
  Inserts pure vector DONUT, PIE, or BAR charts with 0 external dependencies (no matplotlib/PIL) into Writer (inline at cursor) or Calc (on active sheet DrawPage). Supported aliases: `writer_insert_chart`, `calc_insert_chart`, `insert_chart`, `generate_chart`.

---

### 10.4 Transactional Execution & Rollback Protocol
When document mutations are required, the model emits an `AETHEL_EXECUTE` block. The host parser strips the outer delimiters and executes the JSON payload as a single atomic unit:

1. **Undo Grouping:** The bridge opens a single UNO Undo Context (`XUndoManager.enterUndoContext(transaction_id)`), ensuring the user can revert an entire multi-step AI turn with a single `Ctrl+Z`.
2. **Atomic Rollback:** If any action in the array raises a `com.sun.star.uno.Exception`, execution halts immediately, `leaveUndoContext()` is called, and `XUndoManager.undo()` restores the pre-transaction state.
3. **Full Argument Validation:** Every tool call is validated against a strict JSON Schema before invoking the UNO bridge.
4. **Calc Coordinates & Table Layout Rules:** When `calc_generate_table` starts at `A1` with 1 header row and `N` data rows, Row 1 is headers (`A1:D1`), data rows are Row 2 through Row `N+1` (e.g., 4 data rows = `A2:D5`), and a TOTAL row goes in Row `N+2` (Row 6: label `'TOTAL'` in `A6`, `=SUM(B2:B5)` in `B6`, `=SUM(C2:C5)` in `C6`, `=SUM(D2:D5)` in `D6`). To set both background and font colors on a range, use ONE `format_cell_color` call with both `color_hex` and `font_color`.
5. **Writer Header/Footer & Table Selection:** When the user asks for headers/footers and a table in Writer, combine both tools in a single `actions` array in order:
   - Step 1: `{"tool": "writer_configure_page_header_footer", "args": {"header_left": "<USER_HEADER_TEXT>", "include_page_numbers": true}}`
   - Step 2: `{"tool": "writer_insert_table", "args": {"rows": 3, "cols": 2, "data": [["<ROW1_COL1>", "<ROW1_COL2>"], ...]}}`
   Never call `calc_generate_table` in Writer documents; always use `writer_insert_table`.
   CRITICAL: NEVER copy placeholder strings from tool documentation. ALWAYS populate `header_left`, `headers`, and `data` / `matrix_data` using the exact text provided by the user's prompt!
6. **Inline Text Formatting Rule:** Whenever the user asks to make specific words, phrases, or titles bold, italic, underlined, colored, highlighted, or resized in the document (e.g. "make Comms Cupboard Fire Stopping bold"), ALWAYS call `writer_format_text` (e.g., `{"tool": "writer_format_text", "args": {"target_text": "Comms Cupboard Fire Stopping", "bold": true}}`). NEVER reply with `**bold**` markdown in chat instead of calling the tool.
7. **Document Save vs Export Rule:** Use `document_save` when the user says "save", "save document", or "save as <name>" to save the active editable working document (.docx for Writer, .xlsx for Calc). Use `document_export_target` ONLY when the user explicitly asks to "export" or create a "PDF".
8. **Vector Chart & Zebra Striping Rule:** Use `document_insert_chart` to insert pure vector donut, pie, or bar charts into Writer or Calc. When creating multi-row tables, pass `striped_rows: true` or `alt_row_bg_hex` into `writer_insert_table` or `calc_generate_table` to apply alternating shaded row styling. For 1-row section headers/banners, emit clean 1-row full-width banner tables (`rows: 1`).

#### Request Packet Format (LLM -> Host Bridge)
||AETHEL_EXECUTE||
```json
{
  "transaction_id": "txn_calc_q3_summary_3ab3f9",
  "atomic_rollback": true,
  "lock_controllers": true,
  "actions": [
    {
      "step": 1,
      "tool": "calc_generate_table",
      "args": {
        "sheet_name": "Q3_Financials",
        "start_cell": "A1",
        "headers": ["Category", "Projected", "Actual", "Variance"],
        "matrix_data": [
          ["Materials", 45000, 42300, "=C2-B2"],
          ["Subcontractors", 82000, 85400, "=C3-B3"]
        ],
        "style_preset": "Financial_Dark"
      }
    },
    {
      "step": 2,
      "tool": "calc_apply_conditional_format",
      "args": {
        "range_address": "Q3_Financials.D2:D3",
        "condition_rule": { "operator": "GREATER", "value": 0 },
        "style_name": "Alert_Overrun_Red"
      }
    }
  ]
}
```
||/AETHEL_EXECUTE||

#### Telemetry Response Format (Host Bridge -> LLM)
```json
{
  "transaction_id": "txn_calc_q3_summary_3ab3f9",
  "status": "COMMITTED",
  "execution_time_ms": 42,
  "undo_stack_label": "AI Action: txn_calc_q3_summary_3ab3f9",
  "results": [
    { "step": 1, "status": "OK", "mutated_range": "Q3_Financials.A1:D3" },
    { "step": 2, "status": "OK", "applied_rules": 1 }
  ]
}
```
