"""
Aethel Backend Service Configuration
Loads settings from environment variables with sensible local-first defaults.
"""

import os
from pathlib import Path
from typing import Optional

# Base Paths
BACKEND_DIR = Path(__file__).resolve().parent
AETHEL_DIR = BACKEND_DIR.parent
DATA_DIR = Path(os.getenv("AETHEL_DATA_DIR", Path.home() / ".aethel"))
MEMORY_DIR = DATA_DIR / "dna_memory"
CACHE_DIR = DATA_DIR / "cache"

# Ensure data directories exist
MEMORY_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Server Settings
AETHEL_HOST = os.getenv("AETHEL_HOST", "127.0.0.1")
AETHEL_PORT = int(os.getenv("AETHEL_PORT", "8000"))

# Ollama / Local Model Settings
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
CURRENT_OLLAMA_URL = OLLAMA_BASE_URL


def get_ollama_url() -> str:
    """Returns the currently active Ollama server URL."""
    global CURRENT_OLLAMA_URL
    return CURRENT_OLLAMA_URL


def set_ollama_url(url: str):
    """Dynamically updates the active Ollama server URL."""
    global CURRENT_OLLAMA_URL
    if url and url.strip():
        u = url.strip().rstrip("/")
        if not u.startswith("http://") and not u.startswith("https://"):
            u = f"http://{u}"
        CURRENT_OLLAMA_URL = u
DEFAULT_TEXT_MODEL = os.getenv("AETHEL_DEFAULT_MODEL", "")
DEFAULT_VISION_MODEL = os.getenv("AETHEL_VISION_MODEL", "")

# Fallback models in priority order (empty by default; populated live from server)
VISION_FALLBACK_MODELS = []

# Context and RAG Defaults
DEFAULT_MAX_CONTEXT_TURNS = int(os.getenv("AETHEL_MAX_TURNS", "8"))
DEFAULT_RAG_TOP_K = int(os.getenv("AETHEL_RAG_TOP_K", "3"))
DEFAULT_RAG_MIN_PARAGRAPH_LEN = 15
MAX_INPUT_CHAR_LIMIT = 200_000


def find_blueprint_path() -> Optional[Path]:
    """Locates the Project Aethel Markdown architectural blueprint file."""
    candidates = [
        AETHEL_DIR / "AETHEL.md",
        AETHEL_DIR.parent / "Aethel.md",
        AETHEL_DIR / "Aethel.md",
        BACKEND_DIR / "AETHEL.md",
        BACKEND_DIR / "Aethel.md",
        BACKEND_DIR.parent.parent / "Aethel.md",
    ]
    for p in candidates:
        if p.is_file():
            return p
    return None


def load_architectural_blueprint() -> str:
    """Reads and returns the architectural blueprint Markdown content."""
    bp_path = find_blueprint_path()
    if bp_path and bp_path.is_file():
        try:
            return bp_path.read_text(encoding="utf-8").strip()
        except Exception as e:
            print(f"[Aethel Config] Warning: Failed to read blueprint from {bp_path}: {e}")
    return ""


STRICT_TOOL_CALLING_RULE = (
    "CRITICAL: NEVER invent or hallucinate action tools (e.g. do NOT emit 'document_analyze_risks_and_action_points', "
    "'document_summarize', or 'document_read'). Tools are STRICTLY limited to document mutations "
    "(writer_insert_text, writer_insert_table, writer_format_text, calc_generate_table, calc_format_cell_color, calc_set_cell_value, calc_inject_formula, document_configure_page_setup, document_save, document_export_target, document_insert_chart, vision_clone_layout). "
    "When the user asks to analyze, review, summarize, critique, or extract risks from a document, answer directly in "
    "plain conversational markdown text. Do NOT emit ||AETHEL_EXECUTE|| for analysis questions."
)

BANNER_GENERATION_RULE = (
    "BANNER GENERATION RULE: When a user asks for a 'banner', 'header banner', or 'colored banner' (e.g. 'insert a blue banner titled \"PROJECT MILESTONES\"'): "
    "Explicitly forbid inserting raw text with placeholder markers like <BLUE BANNER> or [BLUE BANNER]. "
    "Enforce using writer_insert_table with rows: 1, cols: 1, header_bg_hex: '#1E40AF', and centered white/bold text: "
    '{"tool": "writer_insert_table", "args": {"rows": 1, "cols": 1, "header_bg_hex": "#1E40AF", "headers": ["**PROJECT MILESTONES**"], "data": [["**PROJECT MILESTONES**"]]}}. '
    "Ensure the banner step is ordered BEFORE the data table."
)

CALC_COORDINATION_RULES = (
    "CALC COORDINATION RULES:\n"
    "- RULE A (Numeric columns must remain numeric): In tables with financial/budget figures, NEVER insert qualitative "
    "strings like 'Positive', 'N/A', or 'Good' into numeric columns that participate in formulas (Variance, Budget, "
    "Actual, etc.). Numbers must strictly be numbers so formulas never break with #VALUE!.\n"
    "- RULE B (Standard A1 Cell Addressing Only): Enforce that LLMs must ALWAYS specify cell references using standard "
    "alphanumeric coordinates (e.g. target: 'D2', target_range: 'B2:C4', or cells: {'B2': 528000, 'B3': 563200}). "
    "Strictly forbid emitting raw integer {'col': 3, 'row': 6} offsets for calc_inject_formula because 0-based/1-based row "
    "confusion leads to writing formulas into empty rows.\n"
    "- RULE C (Active Selection Awareness): When context includes [ACTIVE CALC SELECTION: <sheet>.<start_cell>:<end_cell>] "
    "or [SELECTED CALC CELLS: ...] and the user asks to modify, increment, or multiply the selected cells: "
    "Target the EXACT row numbers from the active selection (Rows 2, 3, 4), NEVER empty rows below the table. "
    "When asked to add, subtract, or multiply existing/selected cells (e.g. 'Add 10 overtime hours to the selected employees' "
    "with [ACTIVE CALC SELECTION: Sheet1.<EXACT_SELECTED_RANGE>]), emit ONE calc_set_cell_value call with {\"cell_range\": \"<EXACT_SELECTED_RANGE>\", \"operation\": \"add\", \"value\": 10} "
    "(or compute current_value + 10 for every listed cell in [SELECTED CALC CELLS: ...], NEVER overwrite with raw 10).\n"
    "- RULE D (Zero Writer Tools in Calc): When working in Calc, STRICTLY FORBID ALL writer_* tools (writer_configure_page_header_footer, "
    "writer_format_text, writer_insert_table). CRITICAL FOR SPREADSHEETS: You are in LibreOffice Calc! NEVER emit 'writer_format_text' or any 'writer_' tool. "
    "Never make text white unless you also explicitly set a dark cell background color with calc_format_cell_color. "
    "The tool to inject formulas is 'calc_inject_formula' (or include live formulas directly inside calc_generate_table matrix_data). "
    "Live formulas (like '=B2*C2', '=D2+E2', '=SUM(F2:F5)') can be included directly in matrix_data of calc_generate_table. "
    "In Calc spreadsheets, table headers are Row 1 (e.g. A1:E1). ALWAYS use calc_format_cell_color "
    "with cell_address (e.g. A1:E1, color_hex: '#002B36', font_color: '#FFFFFF'). Never attempt to configure page headers or use Writer tools. "
    "For the TOTAL row, use calc_format_cell_color."
)

UNSOLICITED_SAVE_PREVENTION_RULE = (
    "DOCUMENT SAVE DIRECTIVE: NEVER append or emit a document_save tool action unless the user explicitly tells you to "
    "'save', 'store', or 'save as' in their prompt! When asked to create tables, format cells, or write formulas, "
    "ONLY emit the requested creation/mutation tools."
)


__all__ = [
    "BACKEND_DIR",
    "AETHEL_DIR",
    "DATA_DIR",
    "MEMORY_DIR",
    "CACHE_DIR",
    "AETHEL_HOST",
    "AETHEL_PORT",
    "OLLAMA_BASE_URL",
    "CURRENT_OLLAMA_URL",
    "get_ollama_url",
    "set_ollama_url",
    "DEFAULT_TEXT_MODEL",
    "DEFAULT_VISION_MODEL",
    "VISION_FALLBACK_MODELS",
    "DEFAULT_MAX_CONTEXT_TURNS",
    "DEFAULT_RAG_TOP_K",
    "DEFAULT_RAG_MIN_PARAGRAPH_LEN",
    "MAX_INPUT_CHAR_LIMIT",
    "find_blueprint_path",
    "load_architectural_blueprint",
    "STRICT_TOOL_CALLING_RULE",
    "BANNER_GENERATION_RULE",
    "CALC_COORDINATION_RULES",
    "UNSOLICITED_SAVE_PREVENTION_RULE",
]
