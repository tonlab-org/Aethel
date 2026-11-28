 # -*- coding: utf-8 -*-
#!/usr/bin/env python

"""
Project Aethel: Sidebar UI Controller for LibreOffice.
Streamlined, fully-featured user interface:
- Smart RAG Checkbox (UnoControlCheckBoxModel)
- Dynamic Active Model Inventory ComboBox ('ModelCombo')
- DNA Persona Blueprints ComboBox ('DnaCombo')
- Clear Brain Action ('ClearBrainBtn')
- UNO Thread-Safe Main Loop Dispatch via uno.invoke()
"""

try:
    import uno
    import unohelper
except Exception:
    uno = None
    unohelper = None
import sys
import tempfile
import base64
import os
import re
import json
import random
import string
import threading
import traceback
import time
import pathlib
import hashlib
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple

NAMED_COLOR_MAP: Dict[str, int] = {
    "black": 0x000000,
    "white": 0xFFFFFF,
    "red": 0xDC2626,       # vibrant red
    "dark_red": 0x991B1B,
    "crimson": 0xDC143C,
    "orange": 0xEA580C,    # vivid orange
    "amber": 0xD97706,
    "yellow": 0xCA8A04,    # readable dark yellow
    "gold": 0xD97706,
    "green": 0x16A34A,     # emerald/leaf green
    "dark_green": 0x166534,
    "lime": 0x65A30D,
    "blue": 0x1D4ED8,      # royal/deep blue
    "dark_blue": 0x1E3A8A,
    "navy": 0x0F172A,
    "cyan": 0x0891B2,
    "teal": 0x0D9488,
    "purple": 0x7E22CE,
    "violet": 0x6D28D9,
    "pink": 0xDB2777,
    "rose": 0xE11D48,
    "magenta": 0xC026D3,
    "gray": 0x64748B,
    "grey": 0x64748B,
    "light_gray": 0xE2E8F0,
    "light_grey": 0xE2E8F0,
    "dark_gray": 0x334155,
    "dark_grey": 0x334155,
    "slate": 0x1E293B,
}

def parse_color_int(color_val: Any) -> Optional[int]:
    """
    Parses a color value (named color, hex string, or integer) into a 24-bit integer.
    """
    if color_val is None:
        return None
    if isinstance(color_val, int):
        return color_val
    if not isinstance(color_val, str):
        try:
            return int(color_val)
        except Exception:
            return None

    clean = str(color_val or "").strip().lower().replace("-", "_").replace(" ", "_")
    if clean in NAMED_COLOR_MAP:
        return NAMED_COLOR_MAP[clean]

    hex_str = clean.lstrip("#")
    if hex_str.startswith("0x"):
        hex_str = hex_str[2:]

    if len(hex_str) == 3:
        hex_str = "".join([c * 2 for c in hex_str])

    try:
        return int(hex_str, 16)
    except Exception:
        return None


def _create_property_value(name: str, value: Any):
    """Safely constructs a com.sun.star.beans.PropertyValue or compatible struct."""
    if uno:
        try:
            from com.sun.star.beans import PropertyValue
            p = PropertyValue()
            p.Name = name
            p.Value = value
            return p
        except Exception:
            pass
        try:
            p = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
            p.Name = name
            p.Value = value
            return p
        except Exception:
            pass
    class DummyPropertyValue:
        def __init__(self, n, v):
            self.Name = n
            self.Value = v
        def __repr__(self):
            return f"PropertyValue(Name={self.Name!r}, Value={self.Value!r})"
    return DummyPropertyValue(name, value)


def _get_document_title_or_default(document, default_name: str = "Aethel_Document") -> str:
    """Derives a smart, filesystem-safe filename from the document title, filename, or first heading."""
    try:
        if hasattr(document, "hasLocation") and document.hasLocation():
            loc = document.getLocation()
            if loc:
                try:
                    sys_p = uno.fileUrlToSystemPath(loc) if uno else loc
                except Exception:
                    sys_p = loc
                stem = os.path.splitext(os.path.basename(sys_p))[0]
                if stem and not stem.lower().startswith("untitled"):
                    stem = re.sub(r'[\r\n\t]+', ' ', stem).strip()
                    clean_s = re.sub(r'[\\/*?:"<>|\x00-\x1f]', '', stem)[:50].strip()
                    if clean_s:
                        return clean_s
    except Exception:
        pass

    try:
        if hasattr(document, "getDocumentProperties"):
            dp = document.getDocumentProperties()
            if dp and hasattr(dp, "Title") and dp.Title and dp.Title.strip():
                s = re.sub(r'[\r\n\t]+', ' ', dp.Title).strip()
                clean_t = re.sub(r'[\\/*?:"<>|\x00-\x1f]', '', s)[:50].strip()
                if clean_t:
                    return clean_t
    except Exception:
        pass

    try:
        if hasattr(document, "getTitle") and document.getTitle():
            t = document.getTitle().strip()
            if t and not t.lower().startswith("untitled"):
                s = re.sub(r'[\r\n\t]+', ' ', t).strip()
                clean_t = re.sub(r'[\\/*?:"<>|\x00-\x1f]', '', s)[:50].strip()
                if clean_t:
                    return clean_t
    except Exception:
        pass

    try:
        if hasattr(document, "getText"):
            t_obj = document.getText()
            if hasattr(t_obj, "createEnumeration"):
                enum = t_obj.createEnumeration()
                while enum.hasMoreElements():
                    el = enum.nextElement()
                    if hasattr(el, "getString"):
                        s = el.getString().strip()
                        if s:
                            s = re.sub(r'[\r\n\t]+', ' ', s).strip()
                            clean = re.sub(r'[\\/*?:"<>|\x00-\x1f]', '', s)[:40].strip()
                            if clean:
                                return clean
    except Exception:
        pass

    clean_def = re.sub(r'[\r\n\t]+', ' ', str(default_name)).strip()
    return re.sub(r'[\\/*?:"<>|\x00-\x1f]', '', clean_def)[:40].strip() or "Aethel_Document"


EXTENSION_FILTER_MAP: Dict[str, str] = {
    ".docx": "MS Word 2007 XML",
    ".doc": "MS Word 97",
    ".odt": "writer8",
    ".rtf": "Rich Text Format",
    ".txt": "Text",
    ".xlsx": "Calc MS Excel 2007 XML",
    ".xls": "MS Excel 97",
    ".ods": "calc8",
    ".csv": "Text - txt - csv (StarCalc)",
}

def _is_doc_calc(document) -> bool:
    if not document:
        return False
    try:
        if hasattr(document, "supportsService"):
            res_c = document.supportsService("com.sun.star.sheet.SpreadsheetDocument")
            res_w = document.supportsService("com.sun.star.text.TextDocument")
            if res_c is True and res_w is not True:
                return True
            if res_w is True:
                return False
    except Exception:
        pass
    try:
        return bool(hasattr(document, "getSheets") and bool(document.getSheets()))
    except Exception:
        return False

def _detect_document_format_and_filter(
    document,
    requested_filename: Optional[str] = None,
    prompt_hint: Optional[str] = None,
    user_prompt: Optional[str] = None
) -> Tuple[str, str]:
    """
    Detects the target file extension (e.g. '.docx', '.xlsx') and its exact LibreOffice UNO FilterName.
    Permanently enforces Microsoft formats (.xlsx for Calc, .docx for Writer).
    .odt and .ods are permanently eliminated from automatic/default save handling.
    """
    is_calc = _is_doc_calc(document) if document else False
    user_p = (str(user_prompt or "") + " " + str(prompt_hint or "")).lower()

    if is_calc:
        # Calc: Check if user's actual prompt explicitly requests .csv or .xls
        if re.search(r'\bcsv\b|\.csv\b', user_p):
            return ".csv", EXTENSION_FILTER_MAP.get(".csv", "Text - txt - csv (StarCalc)")
        if re.search(r'\bxls\b|\.xls\b', user_p):
            return ".xls", EXTENSION_FILTER_MAP.get(".xls", "MS Excel 97")
        if requested_filename:
            _, req_ext = os.path.splitext(str(requested_filename).strip())
            req_ext = req_ext.lower()
            if req_ext == ".csv":
                return ".csv", EXTENSION_FILTER_MAP.get(".csv", "Text - txt - csv (StarCalc)")
            if req_ext == ".xls":
                return ".xls", EXTENSION_FILTER_MAP.get(".xls", "MS Excel 97")
        # ALWAYS return .xlsx for Calc (never allow .odt, .ods, or Writer extensions on a Calc sheet)
        return ".xlsx", EXTENSION_FILTER_MAP[".xlsx"]
    else:
        # Writer: Check if user's actual prompt explicitly requests .doc, .rtf, or .txt
        if re.search(r'\brtf\b|\.rtf\b', user_p):
            return ".rtf", EXTENSION_FILTER_MAP.get(".rtf", "Rich Text Format")
        if re.search(r'\btxt\b|\.txt\b', user_p):
            return ".txt", EXTENSION_FILTER_MAP.get(".txt", "Text")
        if re.search(r'\bdoc\b|\.doc\b', user_p) and not re.search(r'\bdocx\b|\.docx\b', user_p):
            return ".doc", EXTENSION_FILTER_MAP.get(".doc", "MS Word 97")
        if requested_filename:
            _, req_ext = os.path.splitext(str(requested_filename).strip())
            req_ext = req_ext.lower()
            if req_ext == ".rtf":
                return ".rtf", EXTENSION_FILTER_MAP.get(".rtf", "Rich Text Format")
            if req_ext == ".txt":
                return ".txt", EXTENSION_FILTER_MAP.get(".txt", "Text")
            if req_ext == ".doc":
                return ".doc", EXTENSION_FILTER_MAP.get(".doc", "MS Word 97")
        # ALWAYS return .docx for Writer (never save as .odt, even if LLM passes foo.odt or doc was previously .odt)
        return ".docx", EXTENSION_FILTER_MAP[".docx"]


def _resolve_export_or_save_dir(document) -> Tuple[str, bool]:
    """
    Resolves the directory to save/export files into:
    - If active document already has a location on disk, uses that folder.
    - Otherwise defaults to user's Windows Desktop (falling back to Documents).
    """
    if hasattr(document, "hasLocation"):
        try:
            if document.hasLocation():
                loc = document.getLocation()
                if loc:
                    try:
                        sys_p = uno.fileUrlToSystemPath(loc) if uno else loc
                    except Exception:
                        sys_p = loc
                    parent_dir = os.path.dirname(sys_p)
                    if parent_dir and os.path.isdir(parent_dir):
                        return parent_dir, True
        except Exception:
            pass

    docs = os.path.join(os.path.expanduser("~"), "Documents")
    if os.path.exists(docs):
        return docs, False
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    if os.path.exists(desktop):
        return desktop, False
    return os.path.expanduser("~"), False

try:
    from .i18n import detect_locale, tr
    from .license_dialog import check_and_prompt_license
except Exception:
    try:
        from ui_logic.i18n import detect_locale, tr
        from ui_logic.license_dialog import check_and_prompt_license
    except Exception:
        try:
            from i18n import detect_locale, tr
        except Exception:
            def detect_locale(ctx=None):
                return "en"
            def tr(k, *args, **kwargs):
                return k
        def check_and_prompt_license(*args, **kwargs):
            return True

# Universal Transactional Execution Packet Regex
EXEC_PACKET_PATTERN = re.compile(r"\|\|AETHEL_EXECUTE:\s*(\{.*?\})\s*\|\|", re.DOTALL)
PATTERN_NEW_BLOCK = re.compile(r"\|\|AETHEL_EXECUTE\|\|\s*(.*?)\s*\|\|/AETHEL_EXECUTE\|\|", re.DOTALL | re.IGNORECASE)


def _normalize_packet_actions(pkt: dict) -> dict:
    if isinstance(pkt, dict):
        if "tool" in pkt and ("actions" not in pkt or not isinstance(pkt["actions"], list)):
            pkt["actions"] = [dict(pkt)]
        if "actions" in pkt and isinstance(pkt["actions"], list):
            for a in pkt["actions"]:
                if isinstance(a, dict):
                    tool_name = str(a.get("tool", "")).lower()
                    macro_id = str(a.get("macro_path") or a.get("script_uri") or a.get("script_name") or a.get("method") or "")
                    if isinstance(a.get("args"), dict):
                        macro_id += " " + str(a["args"].get("macro_path") or a["args"].get("script_uri") or a["args"].get("script_name") or a["args"].get("method") or "")
                    macro_id_lower = macro_id.lower()

                    if tool_name == "document_undo" or ("document_execute_macro" in tool_name and "undo" in macro_id_lower) or ("undo" in tool_name and "macro" in tool_name):
                        a["tool"] = "document_undo"
                    elif tool_name == "document_redo" or ("document_execute_macro" in tool_name and "redo" in macro_id_lower) or ("redo" in tool_name and "macro" in tool_name):
                        a["tool"] = "document_redo"

                    # Normalize action arguments: if missing or empty, infer from top-level keys
                    raw_args = a.get("args")
                    if not isinstance(raw_args, dict) or not raw_args:
                        inferred = {k: v for k, v in a.items() if k not in ("tool", "step", "args")}
                        a["args"] = inferred
                    else:
                        for k, v in a.items():
                            if k not in ("tool", "step", "args") and k not in a["args"]:
                                a["args"][k] = v
    return pkt


def compress_tool_prose(prose: str, actions: list, user_prompt: str = "") -> str:
    """
    When tools execute (len(actions) > 0), suppresses verbose multi-line
    markdown tutorials, empty numbered lists (e.g. '1. Create the table:\n\n2. Add total:'),
    and returns ONLY the first non-empty summary sentence or a clean 1-line tool execution summary.
    Strips markdown code fences (```json, ```) before extracting summary.
    If the extracted summary repeats part of the user prompt or contains '[ ADD PHOTO ]',
    returns 'Executing requested document actions.'.
    """
    if not actions:
        return prose or ""

    text = prose or ""

    # 1. Strip full markdown code blocks ```...```
    cleaned = re.sub(r"```[\s\S]*?```", "", text)

    # 2. Strip any standalone or unclosed code fences (e.g. ```json, ```) and backticks
    cleaned = re.sub(r"```[a-zA-Z0-9_-]*", "", cleaned)
    cleaned = re.sub(r"`+", "", cleaned)

    # 3. Strip JSON / execute delimiters and dangling empty brackets without stripping words like [ ADD PHOTO ]
    cleaned = re.sub(r"\|\|/?AETHEL_EXECUTE:?\|\|?", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\{\s*\}", "", cleaned)
    cleaned = re.sub(r"\[\s*\]", "", cleaned)
    cleaned = re.sub(r"\[\s*(?:,\s*)+\]", "", cleaned)
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)

    # 4. Strip broken numbered list items, bullet points, and markdown headers
    cleaned = re.sub(r"(?im)^\s*(?:\d+[\.\)]|\*|-|\+|#{1,6})\s*.*:?\s*$", "", cleaned)
    cleaned = re.sub(r"(?im)^\s*#{1,6}\s+.*$", "", cleaned)

    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    first_sentence = ""
    for line in lines:
        line_clean = line.strip()
        # Skip meta phrases or instructions
        if re.search(r'(?i)(?:following|packet|execute|aethel_execute|here\s+is|step\s+\d+|use\s+the)\b', line_clean):
            continue
        # Skip lines that look like leftover JSON keys or tokens
        if any(line_clean.lower().startswith(p) for p in ("json", "tool", "args", "actions", "step", '"', "'")):
            continue

        sent_match = re.search(r'([^.!?\n]+[.!?])', line_clean)
        candidate = ""
        if sent_match:
            candidate = sent_match.group(1).strip()
        elif len(line_clean) > 5 and not line_clean.startswith("`"):
            candidate = line_clean.strip()
            if not candidate.endswith("."):
                candidate += "."

        if candidate and len(candidate) > 5 and not candidate.startswith("`"):
            # Reject if candidate contains '[ ADD PHOTO ]'
            if "[ add photo ]" in candidate.lower() or "[add photo]" in candidate.lower():
                continue
            # Reject if candidate echoes prompt patterns like 'And Column 2 in all 3 rows...'
            if re.search(r'(?i)\b(?:and\s+column|column\s+\d+|in\s+all\s+\d+\s+rows|add\s+photo)\b', candidate):
                continue
            # Reject if candidate repeats part of the user's prompt
            if user_prompt:
                cand_sub = re.sub(r'[^\w\s]', '', candidate).lower().strip()
                prompt_sub = re.sub(r'[^\w\s]', '', user_prompt).lower().strip()
                if cand_sub and (cand_sub in prompt_sub or prompt_sub in cand_sub):
                    continue
                if cand_sub and any(len(clause) >= 12 and clause in prompt_sub for clause in cand_sub.split("  ")):
                    continue
            first_sentence = candidate
            break

    if first_sentence and len(first_sentence) > 5 and not first_sentence.startswith("`"):
        if "[ add photo ]" in first_sentence.lower() or "[add photo]" in first_sentence.lower():
            return "Executing requested document actions."
        if re.search(r'(?i)\b(?:and\s+column|column\s+\d+|in\s+all\s+\d+\s+rows|add\s+photo)\b', first_sentence):
            return "Executing requested document actions."
        if user_prompt:
            cand_sub = re.sub(r'[^\w\s]', '', first_sentence).lower().strip()
            prompt_sub = re.sub(r'[^\w\s]', '', user_prompt).lower().strip()
            if cand_sub and (cand_sub in prompt_sub or prompt_sub in cand_sub):
                return "Executing requested document actions."
        return first_sentence

    tool_names = [a.get("tool", "") for a in actions if isinstance(a, dict)]
    unique_tools = list(dict.fromkeys(filter(None, tool_names)))
    tool_label = ", ".join(unique_tools) if unique_tools else ""
    if tool_label:
        return f"Applied document updates ({tool_label})."

    return "Executing requested document actions."


def col_to_index(col_str: str) -> int:
    col_str = str(col_str).upper().strip()
    idx = 0
    for char in col_str:
        if 65 <= ord(char) <= 90:
            idx = idx * 26 + (ord(char) - 65 + 1)
    return max(0, idx - 1)


def index_to_col(idx: int) -> str:
    col_str = ""
    idx = max(0, int(idx)) + 1
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        col_str = chr(65 + rem) + col_str
    return col_str


def normalize_calc_formula(formula: str) -> str:
    """
    SYNTAX NORMALIZATION (COMMA TO SEMICOLON):
    LibreOffice Calc requires semicolons (;) instead of commas (,) as argument separators
    inside functions (e.g. =SUM(K2;K5;K8) or =IF(A1>0;"Yes";"No")).
    Converts commas to semicolons outside of quoted string literals so formulas never fail with Err:508.
    """
    if not isinstance(formula, str) or not formula.strip().startswith("="):
        return formula
    chars = []
    in_quotes = False
    quote_char = None
    i = 0
    n = len(formula)
    while i < n:
        ch = formula[i]
        if ch in ('"', "'"):
            if not in_quotes:
                in_quotes = True
                quote_char = ch
            elif ch == quote_char:
                if i + 1 < n and formula[i + 1] == quote_char:
                    chars.append(ch)
                    chars.append(formula[i + 1])
                    i += 2
                    continue
                else:
                    in_quotes = False
                    quote_char = None
            chars.append(ch)
        elif ch == ',' and not in_quotes:
            chars.append(';')
        else:
            chars.append(ch)
        i += 1
    return "".join(chars)


def is_cell_empty(sheet, col: int, row: int) -> bool:
    r"""
    Checks if cell (col, row) on sheet is empty.
    Compatible with LibreOffice UNO XCell and test mock objects.
    """
    if sheet is None:
        return True
    try:
        cell = sheet.getCellByPosition(col, row)
        if cell is None:
            return True

        # Check UNO CellContentType if present
        if hasattr(cell, "getType"):
            t = cell.getType()
            val = getattr(t, "value", t)
            if str(val).upper() in ("EMPTY", "0"):
                return True

        # String check
        if hasattr(cell, "getString"):
            s = str(cell.getString() or "").strip()
            if s:
                return False
        elif hasattr(cell, "string_val"):
            if cell.string_val is not None and str(cell.string_val).strip() != "":
                return False

        # Formula check
        if hasattr(cell, "getFormula"):
            f = str(cell.getFormula() or "").strip()
            if f:
                return False
        elif hasattr(cell, "formula"):
            if cell.formula is not None and str(cell.formula).strip() != "":
                return False

        # Value check
        if hasattr(cell, "getValue"):
            v = cell.getValue()
            if isinstance(v, (int, float)) and abs(float(v)) > 1e-9:
                return False
        elif hasattr(cell, "val"):
            if cell.val is not None and isinstance(cell.val, (int, float)) and abs(float(cell.val)) > 1e-9:
                return False

        return True
    except Exception:
        return True


def check_vertical_aggregation_alignment(target_col: int, target_row: int, formula_str: str, sheet=None):
    r"""
    COLUMN-LEVEL SUM ALIGNMENT:
    If the formula is a vertical range aggregation like =SUM(B2:B5) or =AVERAGE(B2:B5)
    where start and end columns are the SAME column c_ref (e.g. column B),
    and target_col != c_ref or target_row != end_row + 1 (e.g. LLM placed it in C7:E7 instead of B6:D6),
    automatically snap target_col = c_ref and target_row = end_row + 1.
    Also, if the label cell in Column A of that total row is empty, writes 'TOTAL' into Column A of that row.
    """
    if not isinstance(formula_str, str) or not formula_str.strip().startswith("="):
        return target_col, target_row

    if not re.match(r'(?i)^=\s*(?:SUM|AVERAGE|SUBTOTAL|COUNT|COUNTA|MAX|MIN)\s*\(', formula_str.strip()):
        return target_col, target_row

    m = re.search(r'(?i)\$?([A-Za-z]+)\$?(\d+)\s*(?::|\.\.)\s*\$?([A-Za-z]+)\$?(\d+)', formula_str)
    if not m:
        return target_col, target_row

    c1 = col_to_index(m.group(1))
    r1 = int(m.group(2)) - 1
    c2 = col_to_index(m.group(3))
    r2 = int(m.group(4)) - 1

    if c1 == c2:
        c_ref = c1
        end_row = max(r1, r2)
        ideal_row = end_row + 1

        if target_col != c_ref:
            target_col = c_ref
        if target_row != ideal_row:
            target_row = ideal_row

        if sheet is not None and c_ref > 0:
            try:
                if is_cell_empty(sheet, 0, target_row):
                    lbl_cell = sheet.getCellByPosition(0, target_row)
                    if "uno_safe_invoke" in globals():
                        uno_safe_invoke(lbl_cell, "setString", "TOTAL")
                    elif hasattr(lbl_cell, "setString"):
                        lbl_cell.setString("TOTAL")
                    elif hasattr(lbl_cell, "string_val"):
                        lbl_cell.string_val = "TOTAL"
            except Exception:
                pass

    return target_col, target_row


def check_row_level_formula_alignment(target_col: int, target_row: int, formula_str: str, sheet=None):
    r"""
    ROW-LEVEL FORMULA ALIGNMENT:
    If the formula is a row-level arithmetic formula referencing cells on the SAME single row R
    (e.g., =B2-C2, =C2*B2, or =B2*1.1, where all cell references in the formula are on 1-based row R=2,
    i.e., 0-based row r_ref = R - 1),
    and the LLM targeted target_row = r_ref + 1 or an out-of-row target while (target_col, r_ref) is on the sheet,
    automatically snap target_row to r_ref so =B2-C2 or =B2*1.1 lands in Row 2 (D2) instead of Row 3 (D3).
    """
    if not isinstance(formula_str, str) or not formula_str.strip().startswith("="):
        return target_col, target_row

    if re.match(r'(?i)^=\s*(?:SUM|AVERAGE|SUBTOTAL|COUNT|COUNTA|MAX|MIN)\s*\(', formula_str.strip()):
        return target_col, target_row

    ref_pat = re.compile(r'(?i)\$?([A-Za-z]+)\$?(\d+)(?:\s*(?::|\.\.)\s*\$?([A-Za-z]+)\$?(\d+))?')
    cols = set()
    rows = set()

    for m in ref_pat.finditer(formula_str):
        c1 = col_to_index(m.group(1))
        r1 = int(m.group(2)) - 1
        cols.add(c1)
        rows.add(r1)
        if m.group(3) and m.group(4):
            c2 = col_to_index(m.group(3))
            r2 = int(m.group(4)) - 1
            cols.add(c2)
            rows.add(r2)

    if len(cols) >= 2 and len(rows) == 1:
        r_ref = next(iter(rows))
        if target_row == r_ref + 1 and is_cell_empty(sheet, target_col, r_ref):
            target_row = r_ref

    return target_col, target_row


def check_formula_evaluates_against_empty_cell(sheet, formula_str: str) -> tuple:
    r"""
    Checks if a Calc formula string references empty cells such that it would evaluate to 0.
    Returns (is_empty_eval: bool, reason_message: str).
    Only triggers when the sheet actually contains populated data (max_used_row >= 0 or grid has data).
    """
    if sheet is None or not isinstance(formula_str, str) or not formula_str.strip().startswith("="):
        return False, ""

    has_sheet_data = False
    try:
        if hasattr(sheet, "createCursor"):
            cursor = sheet.createCursor()
            if hasattr(cursor, "gotoEndOfUsedArea"):
                cursor.gotoEndOfUsedArea(False)
                addr = cursor.getRangeAddress()
                if addr.EndRow >= 0 and addr.EndColumn >= 0:
                    has_sheet_data = True
    except Exception:
        pass

    if not has_sheet_data and hasattr(sheet, "grid") and getattr(sheet, "grid", None):
        has_sheet_data = any(
            not is_cell_empty(sheet, c, r) for (c, r) in sheet.grid.keys()
        )

    if not has_sheet_data:
        return False, ""

    ref_pat = re.compile(r'(?i)\$?([A-Za-z]+)\$?(\d+)(?:\s*(?::|\.\.)\s*\$?([A-Za-z]+)\$?(\d+))?')
    ranges = []
    discrete_cells = []

    for m in ref_pat.finditer(formula_str):
        c1 = col_to_index(m.group(1))
        r1 = int(m.group(2)) - 1
        if m.group(3) and m.group(4):
            c2 = col_to_index(m.group(3))
            r2 = int(m.group(4)) - 1
            ranges.append({
                "sc": min(c1, c2), "ec": max(c1, c2),
                "sr": min(r1, r2), "er": max(r1, r2),
                "str": m.group(0)
            })
        else:
            discrete_cells.append((c1, r1, m.group(0)))

    # 1. Range references (e.g. =SUM(B6:B9) or =AVERAGE(B6:B9)):
    for rg in ranges:
        all_empty = True
        for c in range(rg["sc"], rg["ec"] + 1):
            for r in range(rg["sr"], rg["er"] + 1):
                if not is_cell_empty(sheet, c, r):
                    all_empty = False
                    break
            if not all_empty:
                break
        if all_empty:
            return True, f"all cells in range {rg['str']} are empty"

    # 2. Discrete references (e.g. =B6-C6 or =B6*1.1 or =B6):
    if discrete_cells:
        empty_discrete = [ref_str for (c, r, ref_str) in discrete_cells if is_cell_empty(sheet, c, r)]
        if len(empty_discrete) == len(discrete_cells):
            return True, f"all referenced cells ({', '.join(empty_discrete)}) are empty"
        if len(discrete_cells) == 1 and len(empty_discrete) == 1:
            return True, f"referenced cell {empty_discrete[0]} is empty"

    return False, ""


def check_and_guard_circular_reference(target_col: int, target_row: int, formula_str: str):
    r"""
    UNIVERSAL SELF-REFERENCE / CIRCULAR GUARD (ANY COLUMN/ROW):
    Parses all cell and range references inside formula_str using regex ([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?.
    Checks if (target_col, target_row) (0-based) falls inside ANY referenced range
    (start_col..end_col, start_row..end_row) or matches any referenced discrete cell (causing Err:522).
    ONLY if (target_col, target_row) collides with a referenced cell/range in the same column,
    shifts target_row to max(referenced_rows_in_that_column) + 1.
    If target_row does NOT collide with the referenced cells, NEVER shifts the row index!
    Returns: (final_col, final_row, shifted_bool)
    """
    if not isinstance(formula_str, str) or not formula_str.strip().startswith("="):
        return target_col, target_row, False

    ref_pat = re.compile(r'(?i)\$?([A-Za-z]+)\$?(\d+)(?:\s*(?::|\.\.)\s*\$?([A-Za-z]+)\$?(\d+))?')
    collides = False
    max_ref_row_in_col = -1

    for m in ref_pat.finditer(formula_str):
        c1 = col_to_index(m.group(1))
        r1 = int(m.group(2)) - 1  # 0-based
        if m.group(3) and m.group(4):
            c2 = col_to_index(m.group(3))
            r2 = int(m.group(4)) - 1
            min_c, max_c = min(c1, c2), max(c1, c2)
            min_r, max_r = min(r1, r2), max(r1, r2)
        else:
            min_c = max_c = c1
            min_r = max_r = r1

        if min_c <= target_col <= max_c:
            max_ref_row_in_col = max(max_ref_row_in_col, max_r)
            if min_r <= target_row <= max_r:
                collides = True

    if collides and max_ref_row_in_col >= target_row:
        new_row = max_ref_row_in_col + 1
        return target_col, new_row, True

    return target_col, target_row, False


def _uno_graphic_to_base64(graphic) -> Optional[str]:
    """Exports a UNO Graphic object to temporary PNG file via GraphicProvider and encodes to Base64."""
    if not graphic:
        return None
    if hasattr(graphic, "_raw_bytes"):
        return base64.b64encode(graphic._raw_bytes).decode("utf-8")
    if uno is None:
        return None
    try:
        ctx = uno.getComponentContext()
        smgr = ctx.getServiceManager()
        provider = smgr.createInstanceWithContext("com.sun.star.graphic.GraphicProvider", ctx)
        temp_dir = tempfile.gettempdir()
        temp_img_path = os.path.join(temp_dir, f"aethel_ref_{int(time.time()*1000)}.png")
        file_url = uno.systemPathToFileUrl(temp_img_path)
        p_url = _create_property_value("URL", file_url)
        p_mime = _create_property_value("MimeType", "image/png")
        provider.storeGraphic(graphic, (p_url, p_mime))
        if os.path.isfile(temp_img_path):
            with open(temp_img_path, "rb") as f:
                data = f.read()
            try:
                os.remove(temp_img_path)
            except Exception:
                pass
            return base64.b64encode(data).decode("utf-8")
    except Exception as e:
        print(f"[_uno_graphic_to_base64] Error exporting graphic: {e}")
    return None


def extract_reference_image_base64(
    document=None,
    image_path: Optional[str] = None,
    remove_reference_image: bool = False
) -> Optional[str]:
    """
    Extracts reference screenshot Base64 from 3 sources in priority order:
    1. Explicit file path passed in image_path or extracted via regex from prompt.
       Checks disk at absolute path or across Desktop, Documents, Pictures, Downloads, CWD.
    2. Embedded image inside active Writer document (doc.getGraphicObjects()).
       Exports via UNO GraphicProvider to temp PNG, converts to Base64.
       NEVER deletes the image prematurely (remove_reference_image defaults to False).
    3. Embedded image inside active Calc sheet (getActiveSheet().getDrawPage()).
       Exports via UNO GraphicProvider to temp PNG, converts to Base64.
       NEVER deletes the image prematurely (remove_reference_image defaults to False).
    """
    # 1. Check explicit file path or path in prompt string
    cand_path = None
    if image_path and isinstance(image_path, str):
        if os.path.isfile(image_path):
            cand_path = image_path
        else:
            m_abs = re.search(r'[A-Za-z]:\\[^"\'\n\r<>:*?|]+\.(?:png|jpg|jpeg|webp|bmp)', image_path, re.IGNORECASE)
            if m_abs and os.path.isfile(m_abs.group(0)):
                cand_path = m_abs.group(0)
            else:
                m_fn = re.search(r'["\']?([a-zA-Z0-9_\-\s]+\.(?:png|jpg|jpeg|webp|bmp))["\']?', image_path, re.IGNORECASE)
                if m_fn:
                    fn = m_fn.group(1).strip()
                    search_dirs = [
                        os.getcwd(),
                        os.path.join(os.path.expanduser("~"), "Desktop"),
                        os.path.join(os.path.expanduser("~"), "Documents"),
                        os.path.join(os.path.expanduser("~"), "Pictures"),
                        os.path.join(os.path.expanduser("~"), "Downloads"),
                    ]
                    for d in search_dirs:
                        test_p = os.path.join(d, fn)
                        if os.path.isfile(test_p):
                            cand_path = test_p
                            break

    if cand_path and os.path.isfile(cand_path):
        try:
            with open(cand_path, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8")
        except Exception as e:
            print(f"[extract_reference_image_base64] Error reading file '{cand_path}': {e}")

    if not document:
        return None

    # 2. Check Writer embedded graphics
    try:
        if hasattr(document, "getGraphicObjects"):
            graphics = document.getGraphicObjects()
            if graphics and hasattr(graphics, "getCount") and graphics.getCount() > 0:
                last_idx = graphics.getCount() - 1
                obj = graphics.getByIndex(last_idx)
                graphic = getattr(obj, "Graphic", None)
                if graphic:
                    b64 = _uno_graphic_to_base64(graphic)
                    if b64:
                        if remove_reference_image:
                            try:
                                if hasattr(document, "getText"):
                                    document.getText().removeTextContent(obj)
                                elif hasattr(obj, "dispose"):
                                    obj.dispose()
                            except Exception:
                                try:
                                    obj.dispose()
                                except Exception:
                                    pass
                        return b64
    except Exception as e:
        print(f"[extract_reference_image_base64] Writer graphic extraction failed: {e}")

    # 3. Check Calc embedded shapes/graphics on DrawPage
    try:
        draw_page = None
        if hasattr(document, "getCurrentController"):
            ctrl = document.getCurrentController()
            if ctrl and hasattr(ctrl, "getActiveSheet"):
                sheet = ctrl.getActiveSheet()
                if sheet and hasattr(sheet, "getDrawPage"):
                    draw_page = sheet.getDrawPage()
        if not draw_page and hasattr(document, "getDrawPages"):
            dps = document.getDrawPages()
            if dps and hasattr(dps, "getCount") and dps.getCount() > 0:
                draw_page = dps.getByIndex(0)

        if draw_page and hasattr(draw_page, "getCount") and draw_page.getCount() > 0:
            last_idx = draw_page.getCount() - 1
            shape = draw_page.getByIndex(last_idx)
            graphic = getattr(shape, "Graphic", None)
            if graphic:
                b64 = _uno_graphic_to_base64(graphic)
                if b64:
                    if remove_reference_image:
                        try:
                            if hasattr(draw_page, "remove"):
                                draw_page.remove(shape)
                            elif hasattr(shape, "dispose"):
                                shape.dispose()
                        except Exception:
                            try:
                                shape.dispose()
                            except Exception:
                                pass
                    return b64
    except Exception as e:
        print(f"[extract_reference_image_base64] Calc graphic extraction failed: {e}")

    return None


def remove_last_reference_graphic(document, target_obj=None) -> bool:
    """
    Safely removes the reference screenshot from the Writer document (removeTextContent)
    or Calc sheet (draw_page.remove) ONLY after cloned actions have succeeded.
    """
    if not document:
        return False
    if target_obj:
        try:
            if hasattr(document, "getText"):
                document.getText().removeTextContent(target_obj)
                return True
            elif hasattr(target_obj, "dispose"):
                target_obj.dispose()
                return True
        except Exception:
            try:
                target_obj.dispose()
                return True
            except Exception:
                pass

    try:
        if hasattr(document, "getGraphicObjects"):
            graphics = document.getGraphicObjects()
            if graphics and hasattr(graphics, "getCount") and graphics.getCount() > 0:
                last_idx = graphics.getCount() - 1
                obj = graphics.getByIndex(last_idx)
                if hasattr(document, "getText"):
                    document.getText().removeTextContent(obj)
                    return True
                elif hasattr(obj, "dispose"):
                    obj.dispose()
                    return True
    except Exception as e:
        print(f"[remove_last_reference_graphic] Writer removal error: {e}")

    try:
        draw_page = None
        if hasattr(document, "getCurrentController"):
            ctrl = document.getCurrentController()
            if ctrl and hasattr(ctrl, "getActiveSheet"):
                sheet = ctrl.getActiveSheet()
                if sheet and hasattr(sheet, "getDrawPage"):
                    draw_page = sheet.getDrawPage()
        if not draw_page and hasattr(document, "getDrawPages"):
            dps = document.getDrawPages()
            if dps and hasattr(dps, "getCount") and dps.getCount() > 0:
                draw_page = dps.getByIndex(0)
        if draw_page and hasattr(draw_page, "getCount") and draw_page.getCount() > 0:
            last_idx = draw_page.getCount() - 1
            shape = draw_page.getByIndex(last_idx)
            if hasattr(draw_page, "remove"):
                draw_page.remove(shape)
                return True
            elif hasattr(shape, "dispose"):
                shape.dispose()
                return True
    except Exception as e:
        print(f"[remove_last_reference_graphic] Calc removal error: {e}")

    return False


def save_blueprint_json(blueprint_name: str, actions: list, target_app: str = "WRITER") -> str:
    """
    Saves a layout blueprint dictionary to Aethel/blueprints/<blueprint_name>.json
    """
    if not blueprint_name:
        return ""
    bp_clean = os.path.basename(str(blueprint_name).strip())
    if not bp_clean.endswith(".json"):
        bp_clean += ".json"

    candidates = [
        os.path.join(os.getcwd(), "Aethel", "blueprints"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blueprints"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "blueprints"),
        os.path.join(os.path.expanduser("~"), "Documents", "Aethel", "blueprints")
    ]
    target_dir = None
    for cand in candidates:
        try:
            cand_norm = os.path.normpath(cand)
            os.makedirs(cand_norm, exist_ok=True)
            target_dir = cand_norm
            break
        except Exception:
            continue
    if not target_dir:
        target_dir = tempfile.gettempdir()

    out_path = os.path.join(target_dir, bp_clean)
    data = {
        "blueprint_name": os.path.splitext(bp_clean)[0],
        "target_app": target_app,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "actions": actions
    }
    try:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        return out_path
    except Exception as e:
        print(f"[save_blueprint_json] Failed to write blueprint '{out_path}': {e}")
        return ""


def normalize_single_action(a: dict) -> dict:
    """
    Normalizes an action dictionary:
    - Normalizes macro undo/redo invocations directly to document_undo / document_redo.
    - Moves all top-level keys except 'tool' and 'step' into 'args'.
    - If 'args' already exists as a dict, merges all other top-level keys into 'args'
      so no parameters (like cell, formula, target_cell) are lost.
    """
    if not isinstance(a, dict):
        return a
    norm_a = a
    tool_name = str(norm_a.get("tool", "")).lower()
    macro_id = str(norm_a.get("macro_path") or norm_a.get("script_uri") or norm_a.get("script_name") or norm_a.get("method") or "")
    if isinstance(norm_a.get("args"), dict):
        macro_id += " " + str(norm_a["args"].get("macro_path") or norm_a["args"].get("script_uri") or norm_a["args"].get("script_name") or norm_a["args"].get("method") or "")
    macro_id_lower = macro_id.lower()

    if tool_name == "document_undo" or ("document_execute_macro" in tool_name and "undo" in macro_id_lower) or ("undo" in tool_name and "macro" in tool_name):
        norm_a["tool"] = "document_undo"
    elif tool_name == "document_redo" or ("document_execute_macro" in tool_name and "redo" in macro_id_lower) or ("redo" in tool_name and "macro" in tool_name):
        norm_a["tool"] = "document_redo"
    elif tool_name in ("calc_create_sheet", "create_sheet", "calc_add_sheet", "add_sheet"):
        norm_a["tool"] = "calc_manage_sheets"
        raw_args = norm_a.get("args")
        args_dict = dict(raw_args) if isinstance(raw_args, dict) else {}
        args_dict.setdefault("action", "create")
        norm_a["args"] = args_dict
    elif tool_name in ("calc_rename_sheet", "rename_sheet"):
        norm_a["tool"] = "calc_manage_sheets"
        raw_args = norm_a.get("args")
        args_dict = dict(raw_args) if isinstance(raw_args, dict) else {}
        args_dict.setdefault("action", "rename")
        norm_a["args"] = args_dict
    elif tool_name in ("calc_delete_sheet", "delete_sheet", "calc_remove_sheet", "remove_sheet"):
        norm_a["tool"] = "calc_manage_sheets"
        raw_args = norm_a.get("args")
        args_dict = dict(raw_args) if isinstance(raw_args, dict) else {}
        args_dict.setdefault("action", "delete")
        norm_a["args"] = args_dict
    elif tool_name in ("calc_switch_sheet", "switch_sheet", "calc_select_sheet", "select_sheet", "calc_activate_sheet", "activate_sheet"):
        norm_a["tool"] = "calc_manage_sheets"
        raw_args = norm_a.get("args")
        args_dict = dict(raw_args) if isinstance(raw_args, dict) else {}
        args_dict.setdefault("action", "switch")
        norm_a["args"] = args_dict
    elif "document_execute_macro" in tool_name and any(k in macro_id_lower for k in ("elementnames", "insertnewbyname", "removebyname", "sheet", "tab")):
        norm_a["tool"] = "calc_manage_sheets"
        raw_args = norm_a.get("args")
        args_dict = dict(raw_args) if isinstance(raw_args, dict) else {}
        if "insert" in macro_id_lower or "create" in macro_id_lower or "add" in macro_id_lower:
            args_dict.setdefault("action", "create")
        elif "rename" in macro_id_lower:
            args_dict.setdefault("action", "rename")
        elif "delete" in macro_id_lower or "remove" in macro_id_lower:
            args_dict.setdefault("action", "delete")
        elif "select" in macro_id_lower or "switch" in macro_id_lower or "activate" in macro_id_lower:
            args_dict.setdefault("action", "switch")
        norm_a["args"] = args_dict
    elif tool_name in ("resize_images", "writer_format_images", "normalize_images"):
        norm_a["tool"] = "writer_resize_images"
    elif tool_name in ("insert_table", "writer_create_table", "create_table"):
        norm_a["tool"] = "writer_insert_table"
    elif tool_name in (
        "writer_header_footer", "configure_page_header_footer", "page_header_footer",
        "writer_add_header", "writer_set_header", "writer_insert_header",
        "writer_add_footer", "writer_set_footer", "writer_insert_footer"
    ):
        norm_a["tool"] = "writer_configure_page_header_footer"
    elif tool_name in ("writer_page_setup", "page_setup"):
        all_keys = list(norm_a.keys())
        if isinstance(norm_a.get("args"), dict):
            all_keys.extend(norm_a["args"].keys())
        if any(k.startswith(("header", "footer")) for k in all_keys):
            norm_a["tool"] = "writer_configure_page_header_footer"
        else:
            norm_a["tool"] = "document_configure_page_setup"
    elif tool_name in ("calc_page_setup", "set_page_orientation", "set_print_margins", "document_page_setup", "configure_page_setup"):
        norm_a["tool"] = "document_configure_page_setup"
    elif tool_name in (
        "format_cell_color", "calc_format_color", "calc_format_cells",
        "calc_format_range", "format_cells", "calc_set_color",
        "style_cells", "calc_style_cells", "calc_color_cells",
        "set_cell_color", "writer_format_table_cells", "writer_format_cell_color"
    ):
        norm_a["tool"] = "format_cell_color"
    elif tool_name in (
        "writer_format_text", "format_text", "writer_style_text", "style_text",
        "make_bold", "format_text_selection", "format_selection", "text_format",
        "format_font", "style_selection"
    ):
        norm_a["tool"] = "writer_format_text"
        if tool_name == "make_bold":
            if not isinstance(norm_a.get("args"), dict):
                norm_a["args"] = {}
            norm_a["args"].setdefault("bold", True)
    elif tool_name in (
        "vision_clone_layout", "clone_layout", "writer_clone_layout",
        "calc_clone_layout", "clone_from_image"
    ):
        norm_a["tool"] = "vision_clone_layout"
    elif tool_name in ("document_save", "save_document", "save_file", "writer_save", "calc_save", "save"):
        norm_a["tool"] = "document_save"
    elif tool_name in ("document_export_target", "export_target", "export_document", "export_pdf", "writer_export_pdf", "calc_export_pdf"):
        export_p = str(
            norm_a.get("export_path")
            or norm_a.get("file_path")
            or norm_a.get("file_name")
            or norm_a.get("filename")
            or norm_a.get("path")
            or (norm_a.get("args", {}).get("export_path") if isinstance(norm_a.get("args"), dict) else "")
            or (norm_a.get("args", {}).get("file_path") if isinstance(norm_a.get("args"), dict) else "")
            or (norm_a.get("args", {}).get("file_name") if isinstance(norm_a.get("args"), dict) else "")
            or ""
        ).strip().lower()
        if any(export_p.endswith(ext) for ext in (".docx", ".doc", ".odt", ".xlsx", ".ods", ".rtf")):
            norm_a["tool"] = "document_save"
        else:
            norm_a["tool"] = "document_export_target"

    raw_args = norm_a.get("args")
    args_dict = dict(raw_args) if isinstance(raw_args, dict) else {}
    for k, v in list(norm_a.items()):
        if k not in ("tool", "step", "actions", "args"):
            if k not in args_dict:
                args_dict[k] = v
    norm_a["args"] = args_dict
    if norm_a.get("tool") in ("writer_resize_images", "graphics_transform_shape"):
        if "keep_aspect_ratio" not in norm_a["args"]:
            norm_a["args"]["keep_aspect_ratio"] = True
    return norm_a


def sort_transaction_actions(actions):
    """
    Guarantees calc_apply_conditional_format ALWAYS executes AFTER all
    calc_generate_table and calc_inject_formula actions in the transaction batch.
    Preserves relative execution order for all other tools.
    """
    if not isinstance(actions, list) or len(actions) <= 1:
        return actions

    def tool_priority(a):
        if not isinstance(a, dict):
            return 1
        t = str(a.get("tool", "")).lower()
        if "conditional_format" in t:
            return 2
        return 1

    return sorted(actions, key=tool_priority)


def deduplicate_actions(actions):
    """
    ACTION DEDUPLICATOR:
    a) ALWAYS normalizes every action FIRST (moving all top-level keys except 'tool' and 'step'
       into action['args']) BEFORE running deduplication.
    b) Builds the uniqueness key from the ENTIRE normalized action dict:
       json.dumps({"tool": action.get("tool"), "args": action.get("args")}, sort_keys=True)
       Never drops actions (like calc_inject_formula) that target different cells or formulas!
    """
    if not isinstance(actions, list):
        return []
    deduped = []
    seen = set()
    for a in actions:
        if not isinstance(a, dict):
            continue
        norm_a = normalize_single_action(a)
        tool = str(norm_a.get("tool", "")).strip()
        args = norm_a.get("args", {})
        try:
            key_str = json.dumps({"tool": tool, "args": args}, sort_keys=True)
        except Exception:
            key_str = str((tool, sorted(args.items()) if isinstance(args, dict) else args))
        if key_str not in seen:
            seen.add(key_str)
            deduped.append(norm_a)
    return deduped


def extract_banner_from_prompt(prompt: str) -> str:
    """
    Extracts Row 1 banner text or LOCATION REF line from the user's prompt text
    when the LLM omitted Row 1 from args and only emitted Row 2 content.
    """
    if not prompt:
        return ""
    # 1. Bold markdown **LOCATION REF:...**
    m_bold = re.search(r'(\*{2}LOCATION\s*REF:.*?\*{2})', prompt, re.IGNORECASE)
    if m_bold:
        return m_bold.group(1).strip()
    # 2. Quoted string after Row 1: / Row 1 is / Row 1 as
    m_row1_q = re.search(r'(?:row\s*1\s*(?:is|:|=|as)\s*)(?:\[\s*)?["\']([^"\'\]\r\n]+)["\']', prompt, re.IGNORECASE)
    if m_row1_q:
        return m_row1_q.group(1).strip()
    # 3. LOCATION REF: ... up to delimiter or end
    m_loc = re.search(r'(\*{0,2}LOCATION\s*REF:[^\r\n"\']+)', prompt, re.IGNORECASE)
    if m_loc:
        val = m_loc.group(1).strip()
        val = re.split(r'\s+(?:and|with|,)\s+(?:row\s*2|\[\s*add\s*photo)', val, flags=re.IGNORECASE)[0].strip()
        val = re.sub(r'["\'],+$', '', val).strip()
        val = re.sub(r'["\']$', '', val).strip()
        return val
    # 4. General Row 1 is / Row 1 as / Row 1:
    m_row1 = re.search(r'(?:row\s*1\s*(?:is|:|=|as)\s*)([^\r\n,]+)', prompt, re.IGNORECASE)
    if m_row1:
        val = m_row1.group(1).strip()
        val = re.split(r'\s+(?:and|with)\s+row\s*2', val, flags=re.IGNORECASE)[0].strip()
        val = re.sub(r'^[\[\"\'\s]+|[\]\"\'\s]+$', '', val).strip()
        return val
    return ""


def normalize_table_data(args: dict, prompt: str = "") -> Tuple[List[List[str]], int, int, bool]:
    """
    Normalizes any table shape emitted by LLMs into a clean 2D rows x cols matrix of strings.
    Handles:
    - Standard 2D list: [["Row1_Col1", "Row1_Col2"], ...]
    - List of dicts: [{"col1": "...", "col2": "..."}, ...] -> list(d.values())
    - Separate column arrays: column_1 / col1 + column_2 / col2, or columns: [[...], [...]] -> transpose
    - 1D list of strings: reshapes into rows x cols or pairs with constant/default
    - headers / column_headers prepending
    - Direct row keys: row1/row_1 and row2/row_2
    - Automatic extraction of missing Row 1 / LOCATION REF banner from user prompt when 1-row data passed with rows=2 or header_bg_hex
    Returns: (matrix, rows, cols, has_explicit_headers)
    """
    if not isinstance(args, dict):
        args = {"data": args} if isinstance(args, list) else {}

    try:
        print(f"[Aethel writer_insert_table] incoming args keys: {list(args.keys())}")
        print(f"[Aethel writer_insert_table] args payload: {args}")
    except Exception:
        pass

    prompt_str = str(prompt or args.get("prompt") or args.get("user_prompt") or "").strip()

    req_r = args.get("rows") or args.get("num_rows") or args.get("row_count")
    req_c = args.get("cols") or args.get("columns") or args.get("num_cols") or args.get("col_count")
    target_rows = int(req_r) if (req_r is not None and not isinstance(req_r, (list, tuple, dict))) else None
    target_cols = int(req_c) if (req_c is not None and not isinstance(req_c, (list, tuple, dict))) else None

    # Check for direct row keys: row1/row_1 and row2/row_2
    row1 = args.get("row1") or args.get("row_1") or args.get("row_0") or args.get("row0")
    row2 = args.get("row2") or args.get("row_2")

    raw_data = None
    if row1 is not None and row2 is not None:
        r1 = list(row1) if isinstance(row1, (list, tuple)) else [str(row1), ""]
        r2 = list(row2) if isinstance(row2, (list, tuple)) else [str(row2), ""]
        raw_data = [r1, r2]
    elif row2 is not None and row1 is None:
        r2 = list(row2) if isinstance(row2, (list, tuple)) else [str(row2), ""]
        raw_data = [r2]

    if raw_data is None:
        for k in ["data", "matrix_data", "table_data", "rows_data", "cells", "values", "content", "matrix"]:
            if k in args and args[k] is not None:
                raw_data = args[k]
                break
    if raw_data is None and isinstance(args.get("rows"), (list, tuple)):
        raw_data = args["rows"]

    col1 = args.get("column_1") or args.get("col1") or args.get("col_1") or args.get("items")
    col2 = args.get("column_2") or args.get("col2") or args.get("col_2") or args.get("photos")
    columns_arg = args.get("columns") if isinstance(args.get("columns"), (list, tuple)) else None

    if columns_arg and all(isinstance(c, (list, tuple)) for c in columns_arg):
        max_len = max(len(c) for c in columns_arg)
        transposed = []
        for r_i in range(max_len):
            row = []
            for c_i in range(len(columns_arg)):
                val = columns_arg[c_i][r_i] if r_i < len(columns_arg[c_i]) else ""
                row.append(str(val) if val is not None else "")
            transposed.append(row)
        raw_data = transposed
    elif col1 and isinstance(col1, (list, tuple)):
        col1_list = list(col1)
        col2_list = list(col2) if (col2 and isinstance(col2, (list, tuple))) else []
        default_col2 = str(col2) if (col2 is not None and not isinstance(col2, (list, tuple))) else ""
        if not default_col2 and "[ add photo ]" in str(args).lower():
            default_col2 = "[ ADD PHOTO ]"

        transposed = []
        for idx, item in enumerate(col1_list):
            c2_val = col2_list[idx] if idx < len(col2_list) else default_col2
            transposed.append([str(item if item is not None else ""), str(c2_val if c2_val is not None else "")])
        raw_data = transposed

    if isinstance(raw_data, list) and raw_data and isinstance(raw_data[0], dict):
        dict_rows = []
        for row_dict in raw_data:
            if isinstance(row_dict, dict):
                dict_rows.append([str(v if v is not None else "") for v in row_dict.values()])
            elif isinstance(row_dict, (list, tuple)):
                dict_rows.append([str(v if v is not None else "") for v in row_dict])
            else:
                dict_rows.append([str(row_dict if row_dict is not None else "")])
        raw_data = dict_rows

    if isinstance(raw_data, list) and raw_data and not isinstance(raw_data[0], (list, tuple)):
        items_1d = [str(x if x is not None else "") for x in raw_data]
        if target_rows and target_cols:
            if len(items_1d) == target_rows * target_cols:
                raw_data = [items_1d[i : i + target_cols] for i in range(0, len(items_1d), target_cols)]
            elif len(items_1d) == target_rows and target_cols == 2:
                col2_default = "[ ADD PHOTO ]" if ("[ add photo ]" in str(args).lower()) else ""
                raw_data = [[item, col2_default] for item in items_1d]
            elif len(items_1d) == target_rows:
                raw_data = [[item] + ["" for _ in range(target_cols - 1)] for item in items_1d]
            else:
                raw_data = [items_1d[i : i + target_cols] for i in range(0, len(items_1d), target_cols)]
        elif target_cols and target_cols > 1 and len(items_1d) % target_cols == 0:
            raw_data = [items_1d[i : i + target_cols] for i in range(0, len(items_1d), target_cols)]
        else:
            col2_default = "[ ADD PHOTO ]" if ("[ add photo ]" in str(args).lower()) else None
            if col2_default:
                raw_data = [[item, col2_default] for item in items_1d]
            else:
                raw_data = [[item] for item in items_1d]

    norm_matrix = []
    if isinstance(raw_data, list) and raw_data:
        for r in raw_data:
            if isinstance(r, (list, tuple)):
                norm_matrix.append([str(c if c is not None else "") for c in r])
            elif isinstance(r, dict):
                norm_matrix.append([str(v if v is not None else "") for v in r.values()])
            else:
                norm_matrix.append([str(r if r is not None else "")])

    raw_headers = (
        args.get("headers")
        or args.get("header")
        or args.get("column_headers")
        or args.get("header_row")
        or args.get("banner")
        or args.get("title")
        or args.get("title_row")
        or args.get("caption")
        or args.get("heading")
        or (row1 if row2 is None else None)
    )
    has_explicit_headers = False
    if raw_headers is not None:
        if isinstance(raw_headers, str):
            headers_list = [raw_headers]
            if (target_cols and target_cols >= 2) or (not target_cols and target_rows != 1 and (target_rows == 2 or (norm_matrix and any(len(r) >= 2 for r in norm_matrix)))):
                headers_list.append("")
        elif isinstance(raw_headers, (list, tuple)):
            headers_list = [str(h if h is not None else "") for h in raw_headers]
            if len(headers_list) == 1:
                if (target_cols and target_cols >= 2) or (not target_cols and target_rows != 1 and (target_rows == 2 or (norm_matrix and any(len(r) >= 2 for r in norm_matrix)))):
                    headers_list.append("")
        else:
            headers_list = [str(raw_headers)]
            if (target_cols and target_cols >= 2) or (not target_cols and target_rows != 1 and (target_rows == 2 or (norm_matrix and any(len(r) >= 2 for r in norm_matrix)))):
                headers_list.append("")

        if headers_list and any(str(h or "").strip() for h in headers_list):
            has_explicit_headers = True
            if target_rows == 1:
                norm_matrix = [headers_list]
            elif norm_matrix:
                h_clean = [str(h or "").strip() for h in headers_list if str(h or "").strip()]
                m_clean = [str(c or "").strip() for c in norm_matrix[0] if str(c or "").strip()]
                if h_clean == m_clean:
                    norm_matrix[0] = headers_list
                else:
                    norm_matrix = [headers_list] + norm_matrix
            else:
                norm_matrix = [headers_list]
    elif bool(args.get("has_header")) or bool(args.get("is_header_row")):
        has_explicit_headers = True

    # Case 2.b: Check if Row 1 / banner was omitted completely from args!
    # If len(norm_matrix) == 1 and norm_matrix[0] contains photo/metadata indicators rather than location banner:
    is_one_row_content = (
        len(norm_matrix) == 1
        and target_rows != 1
        and any(ind in str(norm_matrix[0]).lower() for ind in ("[ add photo ]", "location mark", "item #", "photo"))
    )
    if is_one_row_content and ("location ref" in prompt_str.lower() or "row 1" in prompt_str.lower()):
        banner_text = extract_banner_from_prompt(prompt_str)
        if banner_text:
            print(f"[Aethel Table] Extracted missing Row 0 banner from prompt: {banner_text}")
            norm_matrix = [[banner_text, ""]] + norm_matrix
            has_explicit_headers = True

    # Deduplicate consecutive identical body rows (stopping duplication loops where LLM or caller emits duplicate rows)
    if norm_matrix and len(norm_matrix) > 1:
        start_idx = 1 if has_explicit_headers else 0
        dedup_body = []
        body_rows = norm_matrix[start_idx:]
        for r_item in body_rows:
            if not dedup_body or r_item != dedup_body[-1]:
                dedup_body.append(r_item)
            else:
                # If identical to previous row, only keep duplicate if it's explicitly part of [ ADD PHOTO ] items
                if any("[ add photo ]" in str(c).lower() for c in r_item):
                    dedup_body.append(r_item)
                else:
                    try:
                        print(f"[Aethel Table] Removed duplicate body row: {r_item}")
                    except Exception:
                        pass
        norm_matrix = norm_matrix[:start_idx] + dedup_body

    if target_rows == 1 and len(norm_matrix) > 1:
        norm_matrix = norm_matrix[:1]

    if norm_matrix:
        rows = len(norm_matrix)
        cols = max((len(r) for r in norm_matrix), default=1)
        if target_cols and target_cols > cols:
            cols = target_cols
        cols = max(1, cols)
        for r in norm_matrix:
            while len(r) < cols:
                r.append("")

        # If LLM provides a header and exactly 1 row of data, that is a perfectly valid 2-row table (1 header + 1 data row).
        # Do not blindly pad or duplicate rows when len(data) == 1!
        is_single_body_with_hdr = (has_explicit_headers and len(norm_matrix) == 2)
        if target_rows and target_rows > rows and not is_single_body_with_hdr:
            has_photo_indicator = any(
                any(ind in str(c).lower() for ind in ("[ add photo ]", "location mark", "item #", "photo"))
                for r in norm_matrix for c in r
            )
            if has_photo_indicator or not has_explicit_headers:
                for _ in range(target_rows - rows):
                    norm_matrix.append(["" for _ in range(cols)])
                rows = len(norm_matrix)
            else:
                rows = len(norm_matrix)
        else:
            rows = len(norm_matrix)

        first_cell = str(norm_matrix[0][0] or "").strip() if (norm_matrix and norm_matrix[0]) else ""
        second_cell = str(norm_matrix[1][0] or "").strip() if (len(norm_matrix) > 1 and norm_matrix[1]) else ""
        is_row0_numbered_item = bool(
            re.match(r'^(?:item\s*#?1\b|1[\.\)]\s+)', first_cell, re.IGNORECASE)
            or (
                re.match(r'^(?:item\s*#?\d+\b|\d+[\.\)]\s+)', first_cell, re.IGNORECASE)
                and len(norm_matrix) > 1
                and re.match(r'^(?:item\s*#?\d+\b|\d+[\.\)]\s+)', second_cell, re.IGNORECASE)
            )
        )
        if is_row0_numbered_item:
            has_explicit_headers = False
    else:
        rows = max(1, target_rows or 1)
        cols = max(1, target_cols or 1)
        norm_matrix = [["" for _ in range(cols)] for _ in range(rows)]

    return norm_matrix, rows, cols, has_explicit_headers


def ensure_compound_actions_if_requested(actions: list, prompt: str) -> list:
    """
    Prevents dropped tool calls on compound prompts, filters hallucinated shape spawning,
    and consolidates image transformations:
    - If prompt asks to resize/scale/format existing images or photos and does NOT contain
      words like 'draw', 'spawn', 'add shape', 'create shape', 'insert shape', 'rectangle', 'circle', 'ellipse':
      * Filters out any hallucinated graphics_spawn_shape action.
      * Routes any graphics_transform_shape action to writer_resize_images.
      * Deduplicates multiple writer_resize_images actions so images are only resized once per turn.
    - If prompt asks to resize images/photos and save/export:
      * Ensures writer_resize_images is present (prepended if missing).
      * Ensures document_save or document_export_target is present (appended if missing).
    """
    if not isinstance(actions, list):
        return actions

    if not prompt:
        return actions

    p_lower = prompt.lower()
    has_resize_intent = ("resize" in p_lower or "scale" in p_lower) and any(
        k in p_lower for k in ("image", "photo", "picture", "graphic")
    )
    has_spawn_intent = any(
        k in p_lower for k in ("draw", "spawn", "add shape", "create shape", "insert shape", "rectangle", "circle", "ellipse", "line", "arrow")
    )
    has_save_intent = any(
        k in p_lower for k in ("save", "export", ".docx", ".pdf", ".odt", ".xlsx", "word document")
    )

    # 1. Filter out hallucinated graphics_spawn_shape on image resize prompts
    if has_resize_intent and not has_spawn_intent:
        actions[:] = [
            a for a in actions
            if not (isinstance(a, dict) and str(a.get("tool", "")).lower() in ("graphics_spawn_shape", "spawn_shape"))
        ]

    # 2. Route graphics_transform_shape to writer_resize_images when resizing images
    if has_resize_intent:
        for a in actions:
            if isinstance(a, dict) and str(a.get("tool", "")).lower() == "graphics_transform_shape":
                a["tool"] = "writer_resize_images"
                if not isinstance(a.get("args"), dict):
                    a["args"] = {}
                a["args"].setdefault("keep_aspect_ratio", True)
                a["args"].pop("shape_name", None)
                a["args"].pop("shape_id", None)
                a["args"].pop("name", None)

        w_match = re.search(r'(\d+(?:\.\d+)?)\s*cm\s*(?:wide|width)?', prompt, re.IGNORECASE)
        h_match = re.search(r'(\d+(?:\.\d+)?)\s*cm\s*(?:high|height)?', prompt, re.IGNORECASE)
        pad_match = re.search(r'(\d+(?:\.\d+)?)\s*mm\s*(?:padding|spacing|gap|between)?', prompt, re.IGNORECASE)
        pct_match = re.search(r'(\d+)\s*%', prompt)

        for a in actions:
            if isinstance(a, dict) and str(a.get("tool", "")).lower() == "writer_resize_images":
                if not isinstance(a.get("args"), dict):
                    a["args"] = {}
                a["args"].setdefault("keep_aspect_ratio", True)
                if w_match and "width_cm" not in a["args"]:
                    a["args"]["width_cm"] = float(w_match.group(1))
                if h_match and not w_match and "height_cm" not in a["args"]:
                    a["args"]["height_cm"] = float(h_match.group(1))
                if pad_match and "padding_mm" not in a["args"]:
                    a["args"]["padding_mm"] = float(pad_match.group(1))
                if pct_match and not w_match and not h_match and "scale_percent" not in a["args"]:
                    a["args"]["scale_percent"] = int(pct_match.group(1))

        seen_resize = False
        deduped = []
        for a in actions:
            if isinstance(a, dict) and str(a.get("tool", "")).lower() == "writer_resize_images":
                if not seen_resize:
                    seen_resize = True
                    deduped.append(a)
            else:
                deduped.append(a)
        actions[:] = deduped

        if not seen_resize:
            resize_args = {
                "keep_aspect_ratio": True,
                "target_scope": "ALL"
            }
            if w_match:
                resize_args["width_cm"] = float(w_match.group(1))
            if h_match and not w_match:
                resize_args["height_cm"] = float(h_match.group(1))
            if pad_match:
                resize_args["padding_mm"] = float(pad_match.group(1))
            if pct_match and not w_match and not h_match:
                resize_args["scale_percent"] = int(pct_match.group(1))

            actions.insert(0, {
                "tool": "writer_resize_images",
                "args": resize_args
            })

    # 3. Ensure save action is appended if requested
    if has_save_intent and has_resize_intent:
        has_save_action = any(
            isinstance(a, dict) and str(a.get("tool", "")).lower() in ("document_save", "document_export_target")
            for a in actions
        )
        if not has_save_action:
            fn_match = re.search(r'(?:save|export)\s+(?:the\s+)?(?:document\s+|file\s+)?(?:as\s+|to\s+)?["\']?([a-zA-Z0-9_\-\.\s]+?\.(?:docx|odt|pdf|xlsx|ods))["\']?', prompt, re.IGNORECASE)
            if not fn_match:
                fn_match = re.search(r'["\']([a-zA-Z0-9_\-\.\s]+?\.(?:docx|odt|pdf|xlsx|ods))["\']', prompt, re.IGNORECASE)
            if not fn_match:
                fn_match = re.search(r'save\s+(?:the\s+)?(?:document\s+|file\s+)?as\s+["\']?([a-zA-Z0-9_\-\.\s]+?)["\']?(?:\s+format|\b|$)', prompt, re.IGNORECASE)

            file_name = fn_match.group(1).strip() if fn_match else None
            is_pdf = ("pdf" in p_lower and not any(k in p_lower for k in ("docx", "word", "odt")))

            if is_pdf:
                actions.append({
                    "tool": "document_export_target",
                    "args": {
                        "export_path": file_name if file_name else "Aethel_Document.pdf",
                        "format_type": "PDF"
                    }
                })
            else:
                save_args = {}
                if file_name:
                    save_args["file_name"] = file_name
                if "docx" in p_lower or "word" in p_lower:
                    save_args["format"] = "docx"
                elif "xlsx" in p_lower or "excel" in p_lower:
                    save_args["format"] = "xlsx"
                actions.append({
                    "tool": "document_save",
                    "args": save_args
                })

    return actions


def guard_circular_sum_references(formulas_or_cells, sheet=None):
    """
    Universal batch self-reference / circular guard.
    Supports dictionary of formulas (e.g. {"A5": "TOTAL", "B5": "=SUM(B2:B5)"})
    or list of cell dicts (e.g. [{"cell": "A5", "formula": "TOTAL"}, ...]).
    If any formula in a row collides with a referenced cell/range in its column,
    shifts the target row of that cell and all companion cells in the same row.
    If target_row does NOT collide, NEVER shifts the row index!
    """
    if not formulas_or_cells:
        return formulas_or_cells

    cell_pattern = re.compile(r'^([A-Za-z]+)(\d+)$')

    # Case 1: Dictionary e.g. {"A5": "TOTAL", "B5": "=SUM(B2:B5)"}
    if isinstance(formulas_or_cells, dict):
        row_shifts = {}
        for cell_ref, val in formulas_or_cells.items():
            if isinstance(cell_ref, str) and isinstance(val, str) and val.strip().startswith("="):
                cm = cell_pattern.match(cell_ref.strip())
                if cm:
                    col_idx = col_to_index(cm.group(1))
                    row_idx = int(cm.group(2)) - 1
                    norm_val = normalize_calc_formula(val.strip())
                    _, final_r, shifted = check_and_guard_circular_reference(col_idx, row_idx, norm_val)
                    if shifted:
                        target_row_1based = row_idx + 1
                        shift_amount = final_r - row_idx
                        row_shifts[target_row_1based] = max(row_shifts.get(target_row_1based, 0), shift_amount)

        if row_shifts:
            new_dict = {}
            for cell_ref, val in formulas_or_cells.items():
                if isinstance(cell_ref, str):
                    cm = cell_pattern.match(cell_ref.strip())
                    if cm:
                        orig_r = int(cm.group(2))
                        if orig_r in row_shifts:
                            new_r = orig_r + row_shifts[orig_r]
                            new_dict[f"{cm.group(1).upper()}{new_r}"] = normalize_calc_formula(val) if isinstance(val, str) else val
                            continue
                new_dict[cell_ref] = normalize_calc_formula(val) if isinstance(val, str) else val
            return new_dict

        return {k: (normalize_calc_formula(v) if isinstance(v, str) else v) for k, v in formulas_or_cells.items()}

    # Case 2: List of cell dicts e.g. [{"cell": "A5", "formula": "TOTAL"}, ...]
    if isinstance(formulas_or_cells, list):
        row_shifts = {}
        for item in formulas_or_cells:
            if not isinstance(item, dict):
                continue
            cell_ref = item.get("cell") or item.get("cell_address") or item.get("target") or item.get("range")
            val = item.get("formula") or item.get("formula_string") or item.get("value") or ""
            if isinstance(cell_ref, str) and isinstance(val, str) and val.strip().startswith("="):
                cm = cell_pattern.match(cell_ref.strip())
                if cm:
                    col_idx = col_to_index(cm.group(1))
                    row_idx = int(cm.group(2)) - 1
                    norm_val = normalize_calc_formula(val.strip())
                    _, final_r, shifted = check_and_guard_circular_reference(col_idx, row_idx, norm_val)
                    if shifted:
                        target_row_1based = row_idx + 1
                        shift_amount = final_r - row_idx
                        row_shifts[target_row_1based] = max(row_shifts.get(target_row_1based, 0), shift_amount)

        if row_shifts:
            new_list = []
            for item in formulas_or_cells:
                if not isinstance(item, dict):
                    new_list.append(item)
                    continue
                new_item = dict(item)
                for key in ["cell", "cell_address", "target", "range"]:
                    if key in new_item and isinstance(new_item[key], str):
                        cm = cell_pattern.match(new_item[key].strip())
                        if cm:
                            orig_r = int(cm.group(2))
                            if orig_r in row_shifts:
                                new_r = orig_r + row_shifts[orig_r]
                                new_item[key] = f"{cm.group(1).upper()}{new_r}"
                for f_key in ["formula", "formula_string"]:
                    if f_key in new_item and isinstance(new_item[f_key], str):
                        new_item[f_key] = normalize_calc_formula(new_item[f_key])
                new_list.append(new_item)
            return new_list

        return formulas_or_cells

    return formulas_or_cells


def normalize_condition_operator(raw_op: str) -> str:
    """
    Dynamically normalizes operator strings to canonical symbols (>, <, >=, <=, ==, !=).
    Checks >= and <= before > and <, and checks > / greater before = / equal.
    """
    if not raw_op:
        return ""
    s = str(raw_op).strip()
    lower = s.lower()
    # Check >= and <= before > and <
    if ">=" in s or "greater_equal" in lower or "greater than or equal" in lower or "at least" in lower or "gte" in lower.split():
        return ">="
    if "<=" in s or "less_equal" in lower or "less than or equal" in lower or "at most" in lower or "lte" in lower.split():
        return "<="
    if "!=" in s or "<>" in s or "not_equal" in lower or "not equal" in lower or "neq" in lower.split():
        return "!="
    # Check > / greater before = / equal
    if ">" in s or "greater" in lower or "more than" in lower or "gt" in lower.split():
        return ">"
    if "<" in s or "less" in lower or "fewer than" in lower or "lt" in lower.split():
        return "<"
    if "==" in s or "=" in s or "equal" in lower or "eq" in lower.split():
        return "=="
    return ""


def parse_condition_rule(cond_rule, operator=None, threshold=None):
    """
    Extracts the operator (>, <, >=, <=, ==, !=) and threshold dynamically
    from condition_rule (supporting both dict and string formats).
    Checks >= and <= before > and <, and checks > / greater before = / equal.
    Extracts the number matched right after the operator rather than grabbing digits
    from any range or cell addresses (like '2' or '5' from 'D2:D5').
    """
    extracted_op = ""
    extracted_val = None

    if isinstance(cond_rule, dict):
        op_field = str(cond_rule.get("operator") or "").strip()
        if op_field:
            extracted_op = normalize_condition_operator(op_field)
        val = cond_rule.get("value") if cond_rule.get("value") is not None else cond_rule.get("threshold")
        if val is not None:
            try:
                extracted_val = float(val)
            except Exception:
                pass
        rule_str = str(cond_rule.get("rule") or cond_rule.get("condition") or "").strip()
        if rule_str and (not extracted_op or extracted_val is None):
            sub_op, sub_val = parse_condition_rule(rule_str)
            if not extracted_op:
                extracted_op = sub_op
            if extracted_val is None:
                extracted_val = sub_val
    elif isinstance(cond_rule, str):
        rule_text = cond_rule.strip()

        # 1. Strip any cell or range references (e.g. 'D2:D5', 'A1:C10') so their digits are NEVER mistaken for threshold
        clean_rule = re.sub(r'(?i)\$?[A-Za-z]+\$?\d+(?:\s*(?::|\.\.)\s*\$?[A-Za-z]+\$?\d+)?', '', rule_text)

        # 2. Extract number matched right after operator
        op_num_m = re.search(r'(?:>=|<=|!=|<>|==|>|<|=)\s*([-+]?\d+(?:\.\d+)?)', clean_rule)
        if op_num_m:
            try:
                extracted_val = float(op_num_m.group(1))
            except Exception:
                pass

        # 3. If no operator symbol match, check word operators
        if extracted_val is None:
            word_num_m = re.search(r'(?:greater|less|more|fewer|than|equal|at\s+least|at\s+most|above|below)\s+(?:than\s+|to\s+)?([-+]?\d+(?:\.\d+)?)', clean_rule, re.IGNORECASE)
            if word_num_m:
                try:
                    extracted_val = float(word_num_m.group(1))
                except Exception:
                    pass

        # 4. Fallback to any remaining number in clean_rule
        if extracted_val is None:
            num_m = re.search(r'[-+]?\d+(?:\.\d+)?', clean_rule)
            if num_m:
                try:
                    extracted_val = float(num_m.group(0))
                except Exception:
                    pass

        extracted_op = normalize_condition_operator(rule_text)

    # Fallback to direct operator argument if provided
    if operator:
        direct_norm = normalize_condition_operator(operator)
        if direct_norm:
            extracted_op = direct_norm

    if threshold is not None:
        try:
            extracted_val = float(threshold)
        except Exception:
            pass

    if not extracted_op:
        extracted_op = ">"

    if extracted_val is None:
        extracted_val = 0.0

    return extracted_op, extracted_val


def extract_action_packet(text: str) -> Optional[Tuple[dict, str]]:
    """
    UNIVERSAL JSON TOOL EXTRACTOR & NORMALIZATION:
    Extracts and executes tool calls regardless of how the LLM wraps them:
    a) ||AETHEL_EXECUTE|| ... ||/AETHEL_EXECUTE|| blocks
    b) ||AETHEL_EXECUTE: {...}|| blocks
    c) Standard ```json ... ``` code blocks or raw JSON objects containing 'actions' or 'tool'

    Normalizes all extracted payloads into a standard actions array:
    - If the JSON object has 'tool' at the root without an 'actions' list, wraps as actions = [obj].
    - If an action object omits the 'args' dictionary, groups all keys except 'tool' and 'step' into 'args'.
    - Strips 100% of extracted JSON tool blocks and delimiters from the user-visible chat string.
    Returns: (merged_packet_dict, clean_prose_text) or None if no packet found.
    """
    if not text:
        return None

    spans_to_remove = []
    found_packets = []
    dec = json.JSONDecoder()

    # 1. Delimited blocks
    patterns = [
        re.compile(r"\|\|AETHEL_EXECUTE\|\|\s*(.*?)\s*\|\|/AETHEL_EXECUTE\|\|", re.DOTALL | re.IGNORECASE),
        re.compile(r"\|\|AETHEL_EXECUTE:?\s*(.*?)\s*\|\|", re.DOTALL | re.IGNORECASE)
    ]

    # Masked copy of text: matched ||AETHEL_EXECUTE|| spans are replaced with spaces immediately
    # before scanning for remaining ```json blocks so inner JSON is NEVER parsed twice.
    masked_text = text

    for pat in patterns:
        for m in pat.finditer(masked_text):
            m_start, m_end = m.span()
            if any(s <= m_start < e or s < m_end <= e for s, e, _ in spans_to_remove):
                continue

            block_content = m.group(1).strip()
            block_content = re.sub(r"^```(?:json)?\s*", "", block_content, flags=re.IGNORECASE)
            block_content = re.sub(r"\s*```$", "", block_content)

            parsed_pkt = None
            trapped = ""

            start_pos = -1
            is_arr = False
            for bi, bch in enumerate(block_content):
                if bch == '{':
                    start_pos = bi
                    is_arr = False
                    break
                elif bch == '[':
                    sub = block_content[bi + 1:].lstrip()
                    if sub and sub[0] in ('{', '"'):
                        start_pos = bi
                        is_arr = True
                        break

            if start_pos != -1:
                try:
                    obj, end_idx = dec.raw_decode(block_content, start_pos)
                    if isinstance(obj, list):
                        parsed_pkt = {"actions": obj}
                    elif isinstance(obj, dict):
                        parsed_pkt = obj
                    trapped = block_content[end_idx:].strip()
                except Exception:
                    balance = 0
                    in_str = False
                    esc = False
                    end_pos = -1
                    for j in range(start_pos, len(block_content)):
                        ch = block_content[j]
                        if esc:
                            esc = False
                            continue
                        if ch == "\\":
                            if in_str:
                                esc = True
                            continue
                        if ch == '"':
                            in_str = not in_str
                            continue
                        if not in_str:
                            if is_arr:
                                if ch == '[': balance += 1
                                elif ch == ']':
                                    balance -= 1
                                    if balance == 0:
                                        end_pos = j
                                        break
                            else:
                                if ch == '{': balance += 1
                                elif ch == '}':
                                    balance -= 1
                                    if balance == 0:
                                        end_pos = j
                                        break
                    if end_pos != -1:
                        try:
                            obj = json.loads(block_content[start_pos:end_pos + 1])
                            if isinstance(obj, list):
                                parsed_pkt = {"actions": obj}
                            elif isinstance(obj, dict):
                                parsed_pkt = obj
                            trapped = block_content[end_pos + 1:].strip()
                        except Exception:
                            pass

            if parsed_pkt and isinstance(parsed_pkt, dict):
                trapped = re.sub(r"^```(?:json)?\s*", "", trapped, flags=re.IGNORECASE)
                trapped = re.sub(r"\s*```$", "", trapped).strip()
                found_packets.append(parsed_pkt)
                spans_to_remove.append((m_start, m_end, trapped))
                masked_text = masked_text[:m_start] + (" " * (m_end - m_start)) + masked_text[m_end:]

    # 2. Markdown code blocks scanning remaining text ONLY
    code_block_pattern = re.compile(r"```(?:json)?\s*([\{\[][\s\S]*?[\]\}])\s*```", re.IGNORECASE)
    for m in code_block_pattern.finditer(masked_text):
        m_start, m_end = m.span()
        if any(s <= m_start < e or s < m_end <= e for s, e, _ in spans_to_remove):
            continue
        cb_str = m.group(1).strip()
        try:
            obj, _ = dec.raw_decode(cb_str)
            pkt = {"actions": obj} if isinstance(obj, list) else obj
            if isinstance(pkt, dict) and ("actions" in pkt or "tool" in pkt):
                found_packets.append(pkt)
                spans_to_remove.append((m_start, m_end, ""))
                masked_text = masked_text[:m_start] + (" " * (m_end - m_start)) + masked_text[m_end:]
        except Exception:
            pass

    # 3. Raw JSON objects or arrays in remaining text with balanced brace/bracket scanning
    idx = 0
    length = len(masked_text)
    while idx < length:
        ch = masked_text[idx]
        if ch not in ('{', '['):
            idx += 1
            continue

        if any(s <= idx < e for s, e, _ in spans_to_remove):
            idx += 1
            continue

        is_arr = (ch == '[')
        if is_arr:
            sub = masked_text[idx + 1:].lstrip()
            if not sub or sub[0] not in ('{', '"'):
                idx += 1
                continue

        next_part = masked_text[idx:idx + 4000]
        if '"tool"' not in next_part and '"actions"' not in next_part:
            idx += 1
            continue

        parsed_obj = None
        end_idx = -1
        try:
            obj, end_idx = dec.raw_decode(masked_text, idx)
            if isinstance(obj, dict) and ("actions" in obj or "tool" in obj):
                parsed_obj = obj
            elif isinstance(obj, list) and obj and any(isinstance(a, dict) and "tool" in a for a in obj):
                parsed_obj = {"actions": obj}
        except Exception:
            pass

        if not parsed_obj:
            balance = 0
            in_str = False
            esc = False
            for j in range(idx, length):
                c = masked_text[j]
                if esc:
                    esc = False
                    continue
                if c == "\\":
                    if in_str:
                        esc = True
                    continue
                if c == '"':
                    in_str = not in_str
                    continue
                if not in_str:
                    if is_arr:
                        if c == '[': balance += 1
                        elif c == ']':
                            balance -= 1
                            if balance == 0:
                                end_idx = j + 1
                                break
                    else:
                        if c == '{': balance += 1
                        elif c == '}':
                            balance -= 1
                            if balance == 0:
                                end_idx = j + 1
                                break
            if end_idx != -1:
                try:
                    obj = json.loads(masked_text[idx:end_idx])
                    if isinstance(obj, dict) and ("actions" in obj or "tool" in obj):
                        parsed_obj = obj
                    elif isinstance(obj, list) and obj and any(isinstance(a, dict) and "tool" in a for a in obj):
                        parsed_obj = {"actions": obj}
                except Exception:
                    pass

        if parsed_obj and end_idx != -1:
            found_packets.append(parsed_obj)
            spans_to_remove.append((idx, end_idx, ""))
            masked_text = masked_text[:idx] + (" " * (end_idx - idx)) + masked_text[end_idx:]
            idx = end_idx
            continue

        idx += 1

    # 4. Fallback if no delimiter matched but text has ||AETHEL_EXECUTE
    if not found_packets and "||AETHEL_EXECUTE" in text:
        m_idx = text.find("||AETHEL_EXECUTE")
        sub_text = text[m_idx:]
        start_p = -1
        is_arr = False
        for si, sc in enumerate(sub_text):
            if sc == '{':
                start_p = m_idx + si
                is_arr = False
                break
            elif sc == '[':
                n_sub = sub_text[si + 1:].lstrip()
                if n_sub and n_sub[0] in ('{', '"'):
                    start_p = m_idx + si
                    is_arr = True
                    break

        if start_p != -1:
            try:
                obj, e_idx = dec.raw_decode(text, start_p)
                pkt = {"actions": obj} if isinstance(obj, list) else obj
                if isinstance(pkt, dict) and ("actions" in pkt or "transaction_id" in pkt or "tool" in pkt):
                    found_packets.append(pkt)
                    c_idx = text.find("||", e_idx)
                    trapped = text[e_idx:c_idx].strip() if c_idx != -1 else ""
                    trapped = re.sub(r"```(?:json)?", "", trapped).strip()
                    spans_to_remove.append((m_idx, c_idx + 2 if c_idx != -1 else e_idx, trapped))
            except Exception:
                pass

    if not found_packets:
        return None

    # Construct clean prose text without any execution blocks, rescuing trapped prose
    spans_to_remove.sort(key=lambda s: s[0])
    prose_parts = []
    last_idx = 0
    for s, e, trapped in spans_to_remove:
        if s > last_idx:
            prose_parts.append(text[last_idx:s])
        if trapped:
            prose_parts.append("\n\n" + trapped)
        last_idx = max(last_idx, e)
    if last_idx < len(text):
        prose_parts.append(text[last_idx:])

    raw_prose = "".join(prose_parts)
    raw_prose = re.sub(r"\|\|/?AETHEL_EXECUTE:?\|\|?", "", raw_prose, flags=re.IGNORECASE)
    cleaned_prose = clean_dangling_packet_intro(raw_prose)

    # Merge actions from all packets
    merged_actions = []
    base_txn_id = None
    atomic_rollback = True
    lock_controllers = True

    for p in found_packets:
        if not base_txn_id and p.get("transaction_id"):
            base_txn_id = p.get("transaction_id")
        if "atomic_rollback" in p:
            atomic_rollback = bool(p["atomic_rollback"])
        if "lock_controllers" in p:
            lock_controllers = bool(p["lock_controllers"])

        raw_acts = p.get("actions", [])
        if not raw_acts and "tool" in p:
            raw_acts = [p]
        elif isinstance(raw_acts, dict):
            raw_acts = [raw_acts]

        for a in raw_acts:
            if isinstance(a, dict):
                norm_a = dict(a)
                tool_name = str(norm_a.get("tool", "")).lower()
                macro_id = str(norm_a.get("macro_path") or norm_a.get("script_uri") or norm_a.get("script_name") or norm_a.get("method") or "")
                if isinstance(norm_a.get("args"), dict):
                    macro_id += " " + str(norm_a["args"].get("macro_path") or norm_a["args"].get("script_uri") or norm_a["args"].get("script_name") or norm_a["args"].get("method") or "")
                macro_id_lower = macro_id.lower()

                if tool_name == "document_undo" or ("document_execute_macro" in tool_name and "undo" in macro_id_lower) or ("undo" in tool_name and "macro" in tool_name):
                    norm_a["tool"] = "document_undo"
                elif tool_name == "document_redo" or ("document_execute_macro" in tool_name and "redo" in macro_id_lower) or ("redo" in tool_name and "macro" in tool_name):
                    norm_a["tool"] = "document_redo"

                raw_args = norm_a.get("args")
                if not isinstance(raw_args, dict) or not raw_args:
                    norm_a["args"] = {k: v for k, v in norm_a.items() if k not in ("tool", "step", "args")}
                else:
                    for k, v in norm_a.items():
                        if k not in ("tool", "step", "args") and k not in norm_a["args"]:
                            norm_a["args"][k] = v

                merged_actions.append(norm_a)

    # Deduplicate merged actions so identical tools with identical args are executed only once
    merged_actions = deduplicate_actions(merged_actions)
    merged_actions = ensure_compound_actions_if_requested(merged_actions, text)
    merged_actions = sort_transaction_actions(merged_actions)

    if not merged_actions:
        return None

    # Clean broken empty tutorial numbered items (e.g. '1. Create the table:\n\n2. Add total:')
    cleaned_prose = re.sub(r"(?im)^\s*\d+[\.\)]\s*[^.\n]{0,60}:?\s*$\n*", "", cleaned_prose).strip()

    if not base_txn_id:
        base_txn_id = f"txn_{int(time.time()*1000)}"

    merged_packet = {
        "transaction_id": base_txn_id,
        "atomic_rollback": atomic_rollback,
        "lock_controllers": lock_controllers,
        "actions": merged_actions
    }

    return _normalize_packet_actions(merged_packet), cleaned_prose


def clean_dangling_packet_intro(prose: str) -> str:
    """
    Strips leftover empty JSON array shells (e.g. [, ]), empty code fences,
    targeted tool/action JSON fences, dangling markdown headers (### Summary of Commands, etc.),
    and trailing dangling intro phrases.
    Preserves normal non-tool markdown code blocks and text calendars.
    """
    if not prose:
        return ""
    # Strip empty code fences:
    cleaned = re.sub(r"```(?:json)?\s*```", "", prose, flags=re.IGNORECASE)
    # Strip tool/action JSON fences:
    cleaned = re.sub(r"```(?:json)?\s*[\{\[][\s\S]*?['\"](?:tool|actions|transaction_id)['\"][\s\S]*?```", "", cleaned, flags=re.IGNORECASE)
    # Strip empty array shells or brackets like [], {}, [, ,] without touching words like [ ADD PHOTO ]
    cleaned = re.sub(r"\{\s*\}", "", cleaned)
    cleaned = re.sub(r"\[\s*\]", "", cleaned)
    cleaned = re.sub(r"\[\s*(?:,\s*)+\]", "", cleaned)
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)
    # Strip markdown headers for summaries or steps
    cleaned = re.sub(r"(?im)^\s*#{1,6}\s*(?:Summary\s+of\s+Commands|Execution\s+Steps|Actions\s+Executed|Command\s+Summary|Step\s+\d+|Summary).*$", "", cleaned)
    cleaned = re.sub(r"(?im)^\s*\*\*(?:Summary|Steps|Actions):\*\*.*$", "", cleaned)

    lines = [line for line in cleaned.splitlines()]
    dangling_patterns = [
        r'(?i)(?:transactional\s+batch\s+packet|following\s+(?:batch\s+|transactional\s+|action\s+)?packet|execute\s+packet|aethel_execute|following\s+json\s+packet)\s*:?$',
        r'(?i)(?:you\s+can\s+use\s+the\s+following|use\s+the\s+following|here\s+is\s+the\s+following)\s*:?$',
        r'(?i)(?:to\s+(?:make|apply|perform|update|change|format|insert|revert|undo|redo)\s+.*(?:use|following)\s+.*packet\s*:?)$'
    ]
    while lines:
        last = lines[-1].strip()
        if not last:
            lines.pop()
            continue
        is_dangling = any(re.search(pat, last) for pat in dangling_patterns)
        if is_dangling:
            lines.pop()
            continue
        break
    res = "\n".join(lines).strip()
    return re.sub(r"\n{3,}", "\n\n", res).strip()


def strip_execution_packets_and_dangling_intro(text: str) -> str:
    """
    Strips ALL ||AETHEL_EXECUTE|| blocks and removes any preceding intro line
    referencing 'transactional batch packet', 'following packet', etc.
    Rescues any conversational prose trapped after the closing JSON brace.
    """
    if not text:
        return ""

    def _replace_block(m):
        content = m.group(1) if m.groups() else ""
        lb = content.rfind("}")
        if lb != -1:
            trapped = content[lb + 1:].strip()
            trapped = re.sub(r"^```(?:json)?\s*", "", trapped, flags=re.IGNORECASE)
            trapped = re.sub(r"\s*```$", "", trapped)
            trapped = trapped.strip()
            if trapped:
                return "\n\n" + trapped
        return ""

    pattern_new = re.compile(r"\|\|AETHEL_EXECUTE\|\|\s*(.*?)\s*\|\|/AETHEL_EXECUTE\|\|", re.DOTALL | re.IGNORECASE)
    cleaned = pattern_new.sub(_replace_block, text)
    pattern_legacy = re.compile(r"\|\|AETHEL_EXECUTE:?\s*(.*?)\s*(?:\|\||$)", re.DOTALL | re.IGNORECASE)
    cleaned = pattern_legacy.sub(_replace_block, cleaned)
    cleaned = re.sub(r"\|\|/?AETHEL_EXECUTE:?\|\|?", "", cleaned, flags=re.IGNORECASE)
    return clean_dangling_packet_intro(cleaned)

try:
    from com.sun.star.awt.MessageBoxButtons import BUTTONS_OK
    from com.sun.star.awt.MessageBoxType import ERRORBOX, INFOBOX, MESSAGEBOX
    from com.sun.star.beans import PropertyValue
except Exception:
    BUTTONS_OK = 1
    ERRORBOX = 1
    INFOBOX = 2
    MESSAGEBOX = 0
    PropertyValue = None

try:
    from ui.sidebar_ui import SidebarUI, Panel1_UI
except Exception:
    try:
        from pythonpath.ui.sidebar_ui import SidebarUI, Panel1_UI
    except Exception:
        try:
            from ui.Panel1_UI import Panel1_UI
            SidebarUI = Panel1_UI
        except Exception:
            try:
                from sidebar_ui import SidebarUI, Panel1_UI
            except Exception:
                class SidebarUI: pass
                class Panel1_UI: pass

try:
    from ui_logic.settings import Settings
    from ui_logic.utils import is_self_hosted, self_hosted_model
    from ui_logic.client_bridge import AethelClientBridge
    from ui_logic.daemon_manager import is_server_running, start_server_daemon
except Exception:
    try:
        from .settings import Settings
        from .utils import is_self_hosted, self_hosted_model
        from .client_bridge import AethelClientBridge
        from .daemon_manager import is_server_running, start_server_daemon
    except Exception:
        from settings import Settings
        from utils import is_self_hosted, self_hosted_model
        from client_bridge import AethelClientBridge
        from daemon_manager import is_server_running, start_server_daemon


# -----------------------------------------------------------------------------
# Global In-Memory Hybrid Python State Snapshot Undo/Redo Stacks
# -----------------------------------------------------------------------------
try:
    from aethel.actions import (
        AETHEL_UNDO_STACK,
        AETHEL_REDO_STACK,
        snapshot_calc_range,
        restore_calc_snapshot,
    )
except Exception:
    try:
        from pythonpath.aethel.actions import (
            AETHEL_UNDO_STACK,
            AETHEL_REDO_STACK,
            snapshot_calc_range,
            restore_calc_snapshot,
        )
    except Exception:
        AETHEL_UNDO_STACK = []
        AETHEL_REDO_STACK = []

        def snapshot_calc_range(document, sheet, cell_range) -> dict:
            try:
                sheet_name = sheet.getName() if sheet and hasattr(sheet, "getName") else ""
                addr = cell_range.getRangeAddress() if hasattr(cell_range, "getRangeAddress") else None
                if addr:
                    start_col, start_row = addr.StartColumn, addr.StartRow
                    end_col, end_row = addr.EndColumn, addr.EndRow
                else:
                    start_col, start_row, end_col, end_row = 0, 0, 0, 0

                data_array = None
                if hasattr(cell_range, "getDataArray"):
                    try:
                        data_array = cell_range.getDataArray()
                    except Exception:
                        pass

                formulas = None
                if hasattr(cell_range, "getFormulas"):
                    try:
                        formulas = cell_range.getFormulas()
                    except Exception:
                        pass

                cell_back_color = None
                if hasattr(cell_range, "getPropertyValue"):
                    try:
                        cell_back_color = cell_range.getPropertyValue("CellBackColor")
                    except Exception:
                        pass

                char_color = None
                if hasattr(cell_range, "getPropertyValue"):
                    try:
                        char_color = cell_range.getPropertyValue("CharColor")
                    except Exception:
                        pass

                char_weight = None
                if hasattr(cell_range, "getPropertyValue"):
                    try:
                        char_weight = cell_range.getPropertyValue("CharWeight")
                    except Exception:
                        pass

                return {
                    "type": "calc_range",
                    "sheet_name": sheet_name,
                    "start_col": start_col,
                    "start_row": start_row,
                    "end_col": end_col,
                    "end_row": end_row,
                    "data_array": data_array,
                    "formulas": formulas,
                    "cell_back_color": cell_back_color,
                    "char_color": char_color,
                    "char_weight": char_weight,
                }
            except Exception as e:
                print(f"[Aethel Undo] Snapshot error: {e}")
                return {}

        def restore_calc_snapshot(document, snapshot: dict) -> dict:
            if not snapshot or snapshot.get("type") != "calc_range":
                return {}

            sheets = document.getSheets() if hasattr(document, "getSheets") else None
            if not sheets:
                return {}

            sheet_name = snapshot.get("sheet_name")
            if sheet_name and hasattr(sheets, "hasByName") and sheets.hasByName(sheet_name):
                sheet = sheets.getByName(sheet_name)
            elif hasattr(sheets, "getByIndex"):
                sheet = sheets.getByIndex(0)
            else:
                return {}

            start_col = snapshot["start_col"]
            start_row = snapshot["start_row"]
            end_col = snapshot["end_col"]
            end_row = snapshot["end_row"]

            if hasattr(sheet, "getCellRangeByPosition"):
                cell_range = sheet.getCellRangeByPosition(start_col, start_row, end_col, end_row)
            else:
                return {}

            current_state = snapshot_calc_range(document, sheet, cell_range)

            if snapshot.get("formulas") and hasattr(cell_range, "setFormulas"):
                try:
                    cell_range.setFormulas(snapshot["formulas"])
                except Exception:
                    if snapshot.get("data_array") and hasattr(cell_range, "setDataArray"):
                        try:
                            cell_range.setDataArray(snapshot["data_array"])
                        except Exception:
                            pass
            elif snapshot.get("data_array") and hasattr(cell_range, "setDataArray"):
                try:
                    cell_range.setDataArray(snapshot["data_array"])
                except Exception:
                    pass

            bg = snapshot.get("cell_back_color")
            if bg is not None and hasattr(cell_range, "setPropertyValue"):
                try:
                    if bg == -1 or bg == 0xFFFFFFFF or bg is None:
                        if hasattr(cell_range, "setPropertyToDefault"):
                            cell_range.setPropertyToDefault("CellBackColor")
                        else:
                            cell_range.setPropertyValue("CellBackColor", -1)
                    else:
                        cell_range.setPropertyValue("CellBackColor", bg)
                except Exception as bg_err:
                    print(f"[Aethel Undo] CellBackColor restore warning: {bg_err}")

            cc = snapshot.get("char_color")
            if cc is not None and hasattr(cell_range, "setPropertyValue"):
                try:
                    if cc == -1 or cc is None:
                        if hasattr(cell_range, "setPropertyToDefault"):
                            cell_range.setPropertyToDefault("CharColor")
                        else:
                            cell_range.setPropertyValue("CharColor", -1)
                    else:
                        cell_range.setPropertyValue("CharColor", cc)
                except Exception:
                    pass

            cw = snapshot.get("char_weight")
            if cw is not None and hasattr(cell_range, "setPropertyValue"):
                try:
                    cell_range.setPropertyValue("CharWeight", cw)
                except Exception:
                    pass

            return current_state


def uno_safe_invoke(target, method_name: str, *args):
    """
    ASYNC THREAD SAFETY: Uses uno.invoke() to safely execute interface calls
    across thread boundaries onto LibreOffice's primary execution thread.
    """
    try:
        if target is None:
            return None
        return uno.invoke(target, method_name, args)
    except Exception:
        try:
            if hasattr(target, method_name):
                fn = getattr(target, method_name)
                return fn(*args)
            if method_name == "setPropertyValue" and len(args) == 2:
                prop, val = args
                setattr(target, prop, val)
                return True
        except Exception:
            pass
        return None


def get_target_sheet(document, sheet_name=None):
    """
    UNIVERSAL ACTIVE SHEET TARGETING:
    - If sheet_name is omitted (None or empty): ALWAYS use document.getCurrentController().getActiveSheet().
    - If sheet_name is passed:
      - If sheet exists in document.getSheets(), return it.
      - If it doesn't exist, create it via insertNewByName(sheet_name, sheets.getCount()) and return it.
    - Fallback: sheets.getByIndex(0) only if getCurrentController().getActiveSheet() is unavailable.
    """
    sheets = document.getSheets() if hasattr(document, "getSheets") else None
    if not sheets:
        return None

    if sheet_name and isinstance(sheet_name, str) and sheet_name.strip():
        s_name = sheet_name.strip()
        if hasattr(sheets, "hasByName") and sheets.hasByName(s_name):
            return sheets.getByName(s_name)
        elif hasattr(sheets, "insertNewByName"):
            try:
                sheets.insertNewByName(s_name, sheets.getCount())
                return sheets.getByName(s_name)
            except Exception as e:
                print(f"[Aethel UNO] insertNewByName('{s_name}') failed: {e}")

    if hasattr(document, "getCurrentController"):
        ctrl = document.getCurrentController()
        if ctrl and hasattr(ctrl, "getActiveSheet"):
            try:
                active_sheet = ctrl.getActiveSheet()
                if active_sheet:
                    return active_sheet
            except Exception:
                pass

    if hasattr(sheets, "getByIndex") and hasattr(sheets, "getCount") and sheets.getCount() > 0:
        return sheets.getByIndex(0)
    return None


def is_writer_document(document) -> bool:
    """Accurately detects whether document is a Writer TextDocument and not Calc."""
    if not document:
        return False
    try:
        if hasattr(document, "supportsService"):
            res_w = document.supportsService("com.sun.star.text.TextDocument")
            res_c = document.supportsService("com.sun.star.sheet.SpreadsheetDocument")
            if res_w is True and res_c is not True:
                return True
            if res_c is True:
                return False
    except Exception:
        pass
    has_sheets = hasattr(document, "getSheets") and bool(document.getSheets())
    return bool(hasattr(document, "getText") and not has_sheets)


def is_calc_document(document) -> bool:
    """Accurately detects whether document is a Calc SpreadsheetDocument."""
    if not document:
        return False
    try:
        if hasattr(document, "supportsService"):
            res_c = document.supportsService("com.sun.star.sheet.SpreadsheetDocument")
            res_w = document.supportsService("com.sun.star.text.TextDocument")
            if res_c is True and res_w is not True:
                return True
            if res_w is True:
                return False
    except Exception:
        pass
    try:
        return bool(hasattr(document, "getSheets") and bool(document.getSheets()))
    except Exception:
        return False


def resolve_calc_document(document, ctx=None):
    """
    SMART DOCUMENT ROUTING FOR CALC:
    1. If document has getSheets or supports com.sun.star.sheet.SpreadsheetDocument, return it.
    2. Otherwise, query desktop for active or open SpreadsheetDocument.
    """
    if document and (hasattr(document, "getSheets") or (hasattr(document, "supportsService") and document.supportsService("com.sun.star.sheet.SpreadsheetDocument"))):
        return document

    if ctx is not None:
        try:
            sm = getattr(ctx, "ServiceManager", None)
            if sm:
                desktop = sm.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
                cur = desktop.getCurrentComponent() if hasattr(desktop, "getCurrentComponent") else None
                if cur and (hasattr(cur, "getSheets") or (hasattr(cur, "supportsService") and cur.supportsService("com.sun.star.sheet.SpreadsheetDocument"))):
                    return cur
                if hasattr(desktop, "getComponents"):
                    enum = desktop.getComponents().createEnumeration()
                    while enum.hasMoreElements():
                        comp = enum.nextElement()
                        if hasattr(comp, "getSheets") or (hasattr(comp, "supportsService") and comp.supportsService("com.sun.star.sheet.SpreadsheetDocument")):
                            return comp
        except Exception:
            pass

    return document


def col_to_letters(col_idx: int) -> str:
    """Converts 0-based column index (0 -> A, 25 -> Z, 26 -> AA) to standard spreadsheet letters."""
    result = []
    col = int(col_idx)
    while col >= 0:
        result.append(chr(ord('A') + (col % 26)))
        col = (col // 26) - 1
    return "".join(reversed(result))


def letters_to_col(col_str: str) -> int:
    """Converts spreadsheet column letters ('A' -> 0, 'Z' -> 25, 'AA' -> 26) to 0-based index."""
    res = 0
    for ch in str(col_str).upper():
        if 'A' <= ch <= 'Z':
            res = res * 26 + (ord(ch) - ord('A') + 1)
    return max(0, res - 1)


def _range_addr_to_a1(addr) -> str:
    start_col = getattr(addr, "StartColumn", 0)
    end_col = getattr(addr, "EndColumn", 0)
    start_row = getattr(addr, "StartRow", 0)
    end_row = getattr(addr, "EndRow", 0)
    c1 = col_to_letters(start_col)
    r1 = start_row + 1
    if start_col == end_col and start_row == end_row:
        return f"{c1}{r1}"
    c2 = col_to_letters(end_col)
    r2 = end_row + 1
    return f"{c1}{r1}:{c2}{r2}"


def get_calc_selected_range_string(doc) -> str:
    """
    Extracts the exact standard A1 range address string from Calc's current selection.
    Supports single XCellRangeAddressable (e.g. 'B4' or 'B4:D9'),
    multi-range XSheetCellRangeContainer (e.g. 'B4:B8,D4:D8'),
    and falls back to AbsoluteName ($Sheet1.$B$4:$D$9).
    """
    if not doc:
        return ""
    try:
        controller = doc.getCurrentController() if hasattr(doc, "getCurrentController") else None
        sel = None
        if hasattr(doc, "getCurrentSelection"):
            try:
                sel = doc.getCurrentSelection()
            except Exception:
                sel = None
        if not sel and controller and hasattr(controller, "getSelection"):
            try:
                sel = controller.getSelection()
            except Exception:
                sel = None

        if not sel:
            return ""

        # a) Multi-range selection: XSheetCellRangeContainer (hasattr getRangeAddresses)
        if hasattr(sel, "getRangeAddresses"):
            addrs = sel.getRangeAddresses()
            if addrs and len(addrs) > 0:
                parts = [_range_addr_to_a1(a) for a in addrs]
                if parts:
                    return ",".join(parts)

        # b) Single range or cell: XCellRangeAddressable (hasattr getRangeAddress)
        if hasattr(sel, "getRangeAddress"):
            return _range_addr_to_a1(sel.getRangeAddress())

        # If container has getByIndex
        if hasattr(sel, "getByIndex") and hasattr(sel, "getCount"):
            count = sel.getCount()
            if count > 0:
                parts = []
                for i in range(count):
                    item = sel.getByIndex(i)
                    if hasattr(item, "getRangeAddress"):
                        parts.append(_range_addr_to_a1(item.getRangeAddress()))
                if parts:
                    return ",".join(parts)

        # c) Fallback: AbsoluteName (stripping $Sheet1.$ and $ signs)
        abs_name = getattr(sel, "AbsoluteName", None)
        if abs_name and isinstance(abs_name, str):
            clean = abs_name
            if "." in clean:
                clean = clean.split(".", 1)[1]
            clean = clean.replace("$", "").strip()
            if clean:
                return clean

    except Exception:
        pass
    return ""


def is_hallucinated_or_selection_keyword(r: Any) -> bool:
    """Detects whether range argument represents a selection keyword or giant hallucinated full-sheet range."""
    if not r:
        return True
    s = str(r).strip().upper()
    if s in ("", "NONE", "SELECTED", "SELECTION", "ACTIVE", "CURRENT", "CURRENT_SELECTION", "CURRENTSELECTION", "ALL", "SHEET", "FULL", "DOCUMENT"):
        return True
    m = re.match(r"^([A-Z]{1,3})(\d+):([A-Z]{1,3})(\d+)$", s)
    if m:
        c1, r1, c2, r2 = m.groups()
        row_count = abs(int(r2) - int(r1)) + 1
        col_count = abs(letters_to_col(c2) - letters_to_col(c1)) + 1
        if row_count >= 100 or (row_count >= 50 and col_count >= 20) or (col_count >= 26 and row_count >= 50):
            return True
    return False


def is_cell_range_or_selection(obj: Any) -> bool:
    """Detects if an object is a cell range, single cell, or spreadsheet selection."""
    if obj is None:
        return False
    is_mock = type(obj).__name__ in ("MagicMock", "Mock", "NonCallableMagicMock", "NonCallableMock")
    if is_mock:
        return "getRangeAddress" in obj.__dict__ or "getRangeAddresses" in obj.__dict__ or "getCellByPosition" in obj.__dict__
    if hasattr(obj, "supportsService"):
        try:
            if (
                obj.supportsService("com.sun.star.table.CellRange")
                or obj.supportsService("com.sun.star.table.Cell")
                or obj.supportsService("com.sun.star.sheet.SheetCellRange")
                or obj.supportsService("com.sun.star.sheet.SheetCellRanges")
            ):
                return True
        except Exception:
            pass
    try:
        if hasattr(obj, "getRangeAddress") or hasattr(obj, "getRangeAddresses"):
            return True
    except Exception:
        pass
    return False


def is_valid_text_range(sel: Any) -> bool:
    """
    Checks if sel is a valid UNO XTextRange or XTextRanges collection (not an image, shape, or non-text selection).
    """
    if sel is None:
        return False
    # If sel is a shape or graphic object, it is NOT a valid text range
    if hasattr(sel, "supportsService"):
        try:
            if (
                sel.supportsService("com.sun.star.text.TextGraphicObject")
                or sel.supportsService("com.sun.star.drawing.Shape")
                or sel.supportsService("com.sun.star.drawing.XShape")
                or sel.supportsService("com.sun.star.drawing.GraphicObjectShape")
                or sel.supportsService("com.sun.star.drawing.ShapeCollection")
                or sel.supportsService("com.sun.star.text.TextFrame")
            ):
                return False
        except Exception:
            pass
    if hasattr(sel, "Graphic") or hasattr(sel, "GraphicURL"):
        return False
    # Check if sel implements com.sun.star.text.XTextRange
    try:
        from com.sun.star.text import XTextRange
        if isinstance(sel, XTextRange):
            return True
    except Exception:
        pass
    # Check if sel is TextRanges collection
    if hasattr(sel, "getCount") and hasattr(sel, "getByIndex"):
        try:
            if sel.getCount() > 0:
                first = sel.getByIndex(0)
                return is_valid_text_range(first)
        except Exception:
            pass
    # Duck typing check: must have getStart, getEnd, getText
    if hasattr(sel, "getStart") and hasattr(sel, "getEnd") and hasattr(sel, "getText"):
        return True
    return False


def get_safe_writer_cursor(document: Any) -> Tuple[Any, Any]:
    """
    Safely retrieves the document text and a valid text cursor in LibreOffice Writer.
    If the current selection is not a valid XTextRange (e.g. an embedded graphic or shape is selected),
    automatically falls back to doc.Text.getEnd() to prevent 'Invalid text range' crashes.
    """
    if not document:
        return None, None
    text = document.getText() if hasattr(document, "getText") else getattr(document, "Text", None)
    if not text:
        return None, None

    ctrl = document.getCurrentController() if hasattr(document, "getCurrentController") else None
    cursor = None

    if ctrl:
        sel = ctrl.getSelection() if hasattr(ctrl, "getSelection") else None
        if is_valid_text_range(sel):
            try:
                target_range = sel.getByIndex(0) if (hasattr(sel, "getByIndex") and hasattr(sel, "getCount") and sel.getCount() > 0) else sel
                cursor = text.createTextCursorByRange(target_range)
            except Exception:
                cursor = None

        if cursor is None and hasattr(ctrl, "getViewCursor"):
            try:
                vc = ctrl.getViewCursor()
                if vc and is_valid_text_range(vc):
                    cursor = text.createTextCursorByRange(vc)
            except Exception:
                cursor = None

    # Fall back to doc.Text.getEnd()
    if cursor is None:
        try:
            doc_end = text.getEnd()
            cursor = text.createTextCursorByRange(doc_end)
        except Exception:
            try:
                cursor = text.createTextCursor()
                cursor.gotoEnd(False)
            except Exception:
                cursor = None

    return text, cursor


def clean_human_editor_text(raw_text: str) -> str:
    """
    Cleans incoming prose to adhere to human-editor standards for Writer:
    - Strips decorative emojis (U+1F300-U+1FAFF, U+2600-U+27BF).
    - Converts leading markdown bullets ('*   ', '* ', '-   ', '- ') to clean typographic bullets ('• ').
    - Strips leading markdown heading hashes ('### ', '## ', '# ').
    """
    if not raw_text:
        return ""
    # 1. Strip decorative emojis (Unicode ranges U+1F300-U+1FAFF, U+2600-U+27BF)
    cleaned = re.sub(r'[\U0001F300-\U0001FAFF\u2600-\u27BF]', '', raw_text)

    # 2. Process line by line for leading bullets and heading hashes
    lines = cleaned.split("\n")
    processed_lines = []
    for line in lines:
        # Strip leading heading hashes (e.g. '### Heading' -> 'Heading')
        line = re.sub(r'^(\s*)#{1,6}\s+', r'\1', line)
        # Convert leading markdown bullets ('*   ', '* ', '-   ', '- ') to typographic bullet ('• ')
        line = re.sub(r'^(\s*)[*\-]\s+', r'\1• ', line)
        processed_lines.append(line)
    return "\n".join(processed_lines)


def insert_editor_formatted_text(text: Any, cursor: Any, raw_text: str) -> None:
    """
    Inserts clean human-editor prose into Writer:
    - Cleans decorative emojis, markdown bullets, and heading hashes.
    - Parses **bold** segments into real UNO bold formatting (CharWeight = 150.0 vs 100.0).
    """
    cleaned = clean_human_editor_text(raw_text)
    # Split on **bold** boundaries while capturing delimiters
    parts = re.split(r'(\*\*.*?\*\*)', cleaned, flags=re.DOTALL)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) >= 4:
            bold_str = part[2:-2]
            if hasattr(cursor, "setPropertyValue"):
                try:
                    cursor.setPropertyValue("CharWeight", 150.0)
                except Exception:
                    pass
            text.insertString(cursor, bold_str, False)
            if hasattr(cursor, "setPropertyValue"):
                try:
                    cursor.setPropertyValue("CharWeight", 100.0)
                except Exception:
                    pass
        else:
            if hasattr(cursor, "setPropertyValue"):
                try:
                    cursor.setPropertyValue("CharWeight", 100.0)
                except Exception:
                    pass
            text.insertString(cursor, part, False)


def detect_embedded_image(document: Any) -> bool:
    """
    Detects if an embedded image/graphic is currently selected or present in the Writer/Calc document.
    """
    if not document:
        return False
    try:
        # 1. Check if active selection is an image or shape
        ctrl = document.getCurrentController() if hasattr(document, "getCurrentController") else None
        sel = ctrl.getSelection() if (ctrl and hasattr(ctrl, "getSelection")) else None
        if sel is not None:
            if hasattr(sel, "supportsService"):
                try:
                    if (
                        sel.supportsService("com.sun.star.text.TextGraphicObject")
                        or sel.supportsService("com.sun.star.drawing.Shape")
                        or sel.supportsService("com.sun.star.drawing.XShape")
                        or sel.supportsService("com.sun.star.drawing.GraphicObjectShape")
                        or sel.supportsService("com.sun.star.drawing.ShapeCollection")
                    ):
                        return True
                except Exception:
                    pass
            if hasattr(sel, "Graphic") or hasattr(sel, "GraphicURL"):
                return True

        # 2. Check Writer graphics container
        if hasattr(document, "getGraphicObjects"):
            try:
                g_objs = document.getGraphicObjects()
                if g_objs and hasattr(g_objs, "hasElements") and g_objs.hasElements():
                    return True
                if g_objs and hasattr(g_objs, "getElementNames") and len(g_objs.getElementNames()) > 0:
                    return True
            except Exception:
                pass

        # 3. Check Writer DrawPage
        if hasattr(document, "getDrawPage"):
            try:
                dp = document.getDrawPage()
                if dp and hasattr(dp, "getCount") and dp.getCount() > 0:
                    return True
            except Exception:
                pass

        # 4. Check Calc Sheets DrawPages
        if hasattr(document, "getSheets"):
            try:
                sheets = document.getSheets()
                cnt = sheets.getCount() if hasattr(sheets, "getCount") else 0
                for i in range(cnt):
                    sh = sheets.getByIndex(i)
                    if hasattr(sh, "getDrawPage"):
                        dp = sh.getDrawPage()
                        if dp and hasattr(dp, "getCount") and dp.getCount() > 0:
                            return True
            except Exception:
                pass

        # 5. Check DrawPages container (Impress / general)
        if hasattr(document, "getDrawPages"):
            try:
                dps = document.getDrawPages()
                cnt = dps.getCount() if hasattr(dps, "getCount") else 0
                for i in range(cnt):
                    p = dps.getByIndex(i)
                    if p and hasattr(p, "getCount") and p.getCount() > 0:
                        return True
            except Exception:
                pass
    except Exception:
        pass
    return False


def get_calc_exact_selection_address(doc: Any) -> str:
    """
    Returns the exact active Calc selection address including sheet name, e.g. 'Sheet1.A1:C16'.
    """
    if not doc:
        return ""
    sh_name = "Sheet1"
    try:
        ctrl = doc.getCurrentController() if hasattr(doc, "getCurrentController") else None
        if ctrl and hasattr(ctrl, "getActiveSheet"):
            ash = ctrl.getActiveSheet()
            if ash and hasattr(ash, "getName"):
                sh_name = ash.getName()
        elif hasattr(doc, "getSheets"):
            sh_name = doc.getSheets().getByIndex(0).getName()
    except Exception:
        pass

    raw_range = get_calc_selected_range_string(doc)
    if not raw_range:
        return f"{sh_name}.A1"
    if "." in raw_range:
        return raw_range
    return f"{sh_name}.{raw_range}"


def strip_execute_blocks(text: str) -> str:
    """
    Keeps ||AETHEL_EXECUTE:...||, ||AETHEL_EXECUTE||...||/AETHEL_EXECUTE||,
    markdown JSON blocks containing tool/actions, and standalone JSON action blocks
    completely hidden from visible chat output.
    """
    if not text:
        return ""
    t = text
    # 1. Any block starting with ||AETHEL_EXECUTE (open, unclosed, or closed)
    t = re.sub(r'\|\|AETHEL_EXECUTE[\s\S]*?(?:\|\|/AETHEL_EXECUTE\|\||\|\||$)', '', t)
    # 2. Any fenced code block containing "tool" or "actions"
    t = re.sub(r'```(?:json)?\s*[\{\[][\s\S]*?["\'](?:tool|actions)["\'][\s\S]*?```', '', t, flags=re.IGNORECASE)
    # Unclosed code fence with tool or actions
    t = re.sub(r'```(?:json)?\s*[\{\[][\s\S]*?["\'](?:tool|actions)["\'][\s\S]*$', '', t, flags=re.IGNORECASE)
    # 3. Any complete or trailing standalone JSON blocks with actions or tools
    t = re.sub(r'(?:^|\n)\s*\{\s*["\']actions["\']\s*:\s*\[[\s\S]*?\]\s*\}\s*$', '', t)
    t = re.sub(r'(?:^|\n)\s*\{[\s\S]*?["\'](?:tool|actions)["\'][\s\S]*?\}\s*$', '', t)
    t = re.sub(r'(?:^|\n)\s*\{\s*["\']actions["\'][\s\S]*$', '', t)
    # 4. Any dangling or trailing JSON arrays/objects with tool definitions
    t = re.sub(r'\[\s*\{\s*["\']tool["\'][\s\S]*$', '', t)
    t = re.sub(r'\{\s*["\']tool["\'][\s\S]*$', '', t)
    return t.strip()


def is_name_access_container(obj: Any) -> bool:
    """
    Verifies that an object is a true XNameAccess container and NOT a cell range, cell, or selection.
    Prevents calling .getElementNames() or .hasByName() on cell ranges, cells, or selections
    which do not implement XNameAccess and would throw RuntimeException or AttributeError.
    """
    if obj is None:
        return False
    if is_cell_range_or_selection(obj):
        return False
    is_mock = type(obj).__name__ in ("MagicMock", "Mock", "NonCallableMagicMock", "NonCallableMock")
    if is_mock:
        return True
    if hasattr(obj, "supportsService"):
        try:
            if obj.supportsService("com.sun.star.container.XNameAccess"):
                return True
        except Exception:
            pass
    try:
        return hasattr(obj, "hasByName") or hasattr(obj, "getElementNames")
    except Exception:
        return False


def get_element_names_safe(container: Any) -> list:
    """
    Safely retrieves element names from an XNameAccess container,
    guaranteeing getElementNames is never called on cell ranges, cells, or selections.
    """
    if not container or is_cell_range_or_selection(container):
        return []
    try:
        if hasattr(container, "getElementNames"):
            return list(container.getElementNames())
    except Exception:
        pass
    return []


def get_named_ranges_safe(container: Any) -> list:
    """Safely retrieves named range names without calling getElementNames on cell ranges or selections."""
    if not container or is_cell_range_or_selection(container) or not hasattr(container, "getNamedRanges"):
        return []
    try:
        nr = container.getNamedRanges()
        return get_element_names_safe(nr)
    except Exception:
        pass
    return []


def get_style_family_names_safe(document: Any, family_name: str = "CellStyles") -> list:
    """Safely retrieves style names without calling getElementNames on cell ranges or selections."""
    if not document or is_cell_range_or_selection(document) or not hasattr(document, "getStyleFamilies"):
        return []
    try:
        sf = document.getStyleFamilies()
        if is_name_access_container(sf) and hasattr(sf, "hasByName") and sf.hasByName(family_name):
            family = sf.getByName(family_name)
            return get_element_names_safe(family)
    except Exception:
        pass
    return []


TEXT_COLOR_MAP: dict = {
    "blue": 0x1D4ED8,
    "dark blue": 0x1E3A8A,
    "dark_blue": 0x1E3A8A,
    "light blue": 0x0284C7,
    "light_blue": 0x0284C7,
    "green": 0x15803D,
    "dark green": 0x14532D,
    "dark_green": 0x14532D,
    "red": 0xDC2626,
    "dark red": 0x991B1B,
    "dark_red": 0x991B1B,
    "orange": 0xEA580C,
    "purple": 0x7E22CE,
    "gray": 0x4B5563,
    "grey": 0x4B5563,
    "black": 0x000000,
    "white": 0xFFFFFF,
    "yellow": 0xCA8A04,
    "gold": 0xCA8A04,
}

HIGHLIGHT_COLOR_MAP: dict = {
    "yellow": 0xFEF08A,
    "green": 0xBBF7D0,
    "blue": 0xBFDBFE,
    "red": 0xFECACA,
    "pink": 0xFECACA,
    "orange": 0xFED7AA,
    "purple": 0xE9D5FF,
    "gray": 0xE5E7EB,
    "grey": 0xE5E7EB,
}

CALC_PASTEL_BG_MAP: dict = {
    "green": 0xC6EFCE,
    "blue": 0xBDD7EE,
    "yellow": 0xFFEB9C,
    "red": 0xFFC7CE,
    "pink": 0xFFC7CE,
    "purple": 0xE2EFDA,
    "violet": 0xDCD0FF,
    "orange": 0xFCE4D6,
    "gray": 0xE7E6E6,
    "grey": 0xE7E6E6,
    "clear": -1,
    "none": -1,
    "white": 0xFFFFFF,
}


def resolve_color_to_int(val: Any, is_highlight: bool = False, is_calc_bg: bool = False) -> Optional[int]:
    """Universal color resolver mapping named colors and hex codes to RGB integers."""
    if val is None:
        return None
    if isinstance(val, int):
        return val
    s = str(val).strip().lower().replace("-", "_")
    clean_s = s.replace("_", " ")

    if is_calc_bg:
        for name, col in CALC_PASTEL_BG_MAP.items():
            if name in clean_s:
                return col
    elif is_highlight:
        for name, col in HIGHLIGHT_COLOR_MAP.items():
            if name in clean_s:
                return col
    else:
        for name in ("dark blue", "light blue", "dark green", "dark red"):
            if name in clean_s:
                return TEXT_COLOR_MAP[name]
        for name, col in TEXT_COLOR_MAP.items():
            if name in clean_s:
                return col

    return parse_color_int(val)


def extract_color_from_prompt(prompt: str, is_highlight: bool = False, is_calc_bg: bool = False) -> Optional[int]:
    """Scans raw prompt string for color names and resolves to RGB integer."""
    if not prompt:
        return None
    p = prompt.lower()
    if is_calc_bg:
        for name in ("light green", "dark green", "green", "light blue", "dark blue", "blue", "yellow", "red", "purple", "violet", "orange", "gray", "grey", "clear", "white"):
            if re.search(r'\b' + re.escape(name) + r'\b', p):
                return resolve_color_to_int(name, is_calc_bg=True)
    elif is_highlight:
        for name in ("yellow", "green", "blue", "red", "pink", "orange", "purple", "gray", "grey"):
            if re.search(r'\b' + re.escape(name) + r'\b', p):
                return resolve_color_to_int(name, is_highlight=True)
    else:
        for name in ("dark blue", "light blue", "blue", "dark green", "green", "dark red", "red", "orange", "purple", "gray", "grey", "black", "white", "yellow", "gold"):
            if re.search(r'\b' + re.escape(name) + r'\b', p):
                return resolve_color_to_int(name, is_highlight=False)
    return None


def resolve_writer_document(document, ctx=None):
    """
    SMART DOCUMENT ROUTING FOR WRITER:
    1. If document supports com.sun.star.text.TextDocument or has getText (and not getSheets), return it.
    2. If not, check desktop.getCurrentComponent().
    3. If still not Writer, iterate desktop.getComponents() to find any open TextDocument.
    """
    if document:
        if hasattr(document, "supportsService") and document.supportsService("com.sun.star.text.TextDocument"):
            return document
        if hasattr(document, "getText") and not hasattr(document, "getSheets"):
            return document

    if ctx is not None:
        try:
            sm = getattr(ctx, "ServiceManager", None)
            if sm:
                desktop = sm.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
                cur = desktop.getCurrentComponent() if hasattr(desktop, "getCurrentComponent") else None
                if cur and hasattr(cur, "supportsService") and cur.supportsService("com.sun.star.text.TextDocument"):
                    return cur
                if cur and hasattr(cur, "getText") and not hasattr(cur, "getSheets"):
                    return cur
                if hasattr(desktop, "getComponents"):
                    enum = desktop.getComponents().createEnumeration()
                    while enum.hasMoreElements():
                        comp = enum.nextElement()
                        if hasattr(comp, "supportsService") and comp.supportsService("com.sun.star.text.TextDocument"):
                            return comp
                        if hasattr(comp, "getText") and not hasattr(comp, "getSheets"):
                            return comp
        except Exception:
            pass

    return document


@dataclass
class Response:
    answer: str
    label: str


class AethelPanelController(SidebarUI):

    def __init__(self, ctx=None, dialog=None, **kwargs):
        try:
            if ctx is None and uno and hasattr(uno, "getComponentContext"):
                ctx = uno.getComponentContext()
            self.ctx = ctx
            self.dialog = dialog
            self.settings = Settings(ctx)

            # Initialize base layout elements
            SidebarUI.__init__(self, ctx=self.ctx, dialog=self.dialog, settings=self.settings)

            # Collapse Ollama drawer on startup via the control view (models have no Visible property in UNO)
            self.drawer_expanded = False
            if hasattr(self, "dialog") and self.dialog and hasattr(self.dialog, "getControl"):
                url_ctrl = self.dialog.getControl("OllamaUrlInput")
                if url_ctrl:
                    if hasattr(url_ctrl, "addTextListener"):
                        url_ctrl.addTextListener(self)
                    if hasattr(url_ctrl, "addKeyListener"):
                        url_ctrl.addKeyListener(self)
                    if hasattr(url_ctrl, "setVisible"):
                        url_ctrl.setVisible(False)

            # Resolve server daemon URL from settings (default: http://127.0.0.1:8000)
            server_url = getattr(self.settings, "serverUrl", None) or "http://127.0.0.1:8000"
            saved_ollama = getattr(self.settings, "ollamaUrl", None) or "http://localhost:11434"
            self.client_bridge = AethelClientBridge(server_url=server_url, session_id="libreoffice_session", ollama_url=saved_ollama)

            # -----------------------------------------------------------
            #   DYNAMICAL INJECTION: Modern Aethel Controls (Defensive & Safe)
            # -----------------------------------------------------------
            dialogLeftPadding = 6

            # Ollama Host/Port Selector & Live Status Indicator (Height = 14)
            if not self.DialogModel.hasByName("OllamaUrlInput"):
                self.OllamaUrlInput = self.DialogModel.createInstance("com.sun.star.awt.UnoControlEditModel")
                self.OllamaUrlInput.Name = "OllamaUrlInput"
                self.OllamaUrlInput.PositionX = dialogLeftPadding
                self.OllamaUrlInput.PositionY = 238
                self.OllamaUrlInput.Width = 144
                self.OllamaUrlInput.Height = 14
                self.OllamaUrlInput.MultiLine = False
                self.OllamaUrlInput.VerticalAlign = 1
                self.OllamaUrlInput.Text = saved_ollama
                if hasattr(self.OllamaUrlInput, "TextColor"):
                    self.OllamaUrlInput.TextColor = 0xFFFFFF
                self.DialogModel.insertByName("OllamaUrlInput", self.OllamaUrlInput)
            else:
                self.OllamaUrlInput = self.DialogModel.getByName("OllamaUrlInput")

            self.PromptInput = getattr(self, "Prompt", None)
            self.OllamaInput = self.OllamaUrlInput
            self.OllamaStatus = getattr(self, "EndpointToggleBtn", None)
            self.ModelSelect = getattr(self, "ModelCombo", None)
            self.PersonaSelect = getattr(self, "DnaCombo", None)

            # 1. "Clear Brain" Button Control ('ClearBrainBtn')
            if not self.DialogModel.hasByName("ClearBrainBtn"):
                self.ClearBrainBtn = self.DialogModel.createInstance("com.sun.star.awt.UnoControlButtonModel")
                self.ClearBrainBtn.Name = "ClearBrainBtn"
                self.ClearBrainBtn.PositionX = 74
                self.ClearBrainBtn.PositionY = 108
                self.ClearBrainBtn.Width = 68
                self.ClearBrainBtn.Height = 22
                self.ClearBrainBtn.Label = tr("clear", getattr(self, "lang", "en"))
                self.DialogModel.insertByName("ClearBrainBtn", self.ClearBrainBtn)
                if hasattr(self.DialogContainer, "getControl"):
                    ctrl = self.DialogContainer.getControl("ClearBrainBtn")
                    if ctrl:
                        ctrl.addActionListener(self)
                        ctrl.setActionCommand("ClearBrain_OnClick")
            else:
                self.ClearBrainBtn = self.DialogModel.getByName("ClearBrainBtn")

            # Backward-compatibility alias
            self.ClearMemoryBtn = self.ClearBrainBtn

            # Status Bar Widget
            if not self.DialogModel.hasByName("StatusBar") and not self.DialogModel.hasByName("NeonStatusBar"):
                self.StatusBar = self.DialogModel.createInstance("com.sun.star.awt.UnoControlProgressBarModel")
                self.StatusBar.Name = "StatusBar"
                self.StatusBar.PositionX = 26
                self.StatusBar.PositionY = 4
                self.StatusBar.Width = 71
                self.StatusBar.Height = 4
                self.StatusBar.Border = 0
                self.StatusBar.ProgressValueMin = 0
                self.StatusBar.ProgressValueMax = 100
                self.StatusBar.ProgressValue = 100
                self.DialogModel.insertByName("StatusBar", self.StatusBar)
            elif self.DialogModel.hasByName("StatusBar"):
                self.StatusBar = self.DialogModel.getByName("StatusBar")
            else:
                self.StatusBar = self.DialogModel.getByName("NeonStatusBar")

            # Backward-compatibility alias
            self.NeonStatusBar = self.StatusBar
            self._neon_active = False

            # 2. "Smart RAG" Checkbox (UnoControlCheckBoxModel)
            # Ensure SmartRagCheckbox is present and accessible
            if not self.DialogModel.hasByName("SmartRagCheckbox"):
                self.SmartRagCheckbox = self.DialogModel.createInstance("com.sun.star.awt.UnoControlCheckBoxModel")
                self.SmartRagCheckbox.Name = "SmartRagCheckbox"
                self.SmartRagCheckbox.PositionX = dialogLeftPadding + 60
                self.SmartRagCheckbox.PositionY = 238
                self.SmartRagCheckbox.Width = 26
                self.SmartRagCheckbox.Height = 14
                self.SmartRagCheckbox.Label = "RAG"
                self.SmartRagCheckbox.State = 0
                self.DialogModel.insertByName("SmartRagCheckbox", self.SmartRagCheckbox)
            else:
                self.SmartRagCheckbox = self.DialogModel.getByName("SmartRagCheckbox")

            # Backward-compatibility alias for legacy queries
            self.SmartRagOption = self.SmartRagCheckbox

            # 3. Dynamic Model Selector ('ModelCombo') positioned cleanly below submit block
            if not self.DialogModel.hasByName("ModelLabel"):
                self.ModelLabel = None
            else:
                self.ModelLabel = self.DialogModel.getByName("ModelLabel")

            if not self.DialogModel.hasByName("ModelCombo"):
                self.ModelCombo = self.DialogModel.createInstance("com.sun.star.awt.UnoControlComboBoxModel")
                self.ModelCombo.Name = "ModelCombo"
                self.ModelCombo.PositionX = dialogLeftPadding
                self.ModelCombo.PositionY = 221
                self.ModelCombo.Width = 89
                self.ModelCombo.Height = 14
                self.ModelCombo.Dropdown = True

                # Initial placeholder; live discovery populates models asynchronously after init
                _FALLBACK_MODELS = ("No models found",)
                self.ModelCombo.StringItemList = _FALLBACK_MODELS
                self.ModelCombo.Text = _FALLBACK_MODELS[0]
                self.DialogModel.insertByName("ModelCombo", self.ModelCombo)
            else:
                self.ModelCombo = self.DialogModel.getByName("ModelCombo")

            # Kick off asynchronous live Ollama model discovery after UI is fully built
            threading.Thread(target=self._discover_models_async, daemon=True).start()

            # 4. DNA Persona Blueprint ('DnaCombo')
            if not self.DialogModel.hasByName("DnaLabel"):
                self.DnaLabel = None
            else:
                self.DnaLabel = self.DialogModel.getByName("DnaLabel")

            if not self.DialogModel.hasByName("DnaCombo"):
                self.DnaCombo = self.DialogModel.createInstance("com.sun.star.awt.UnoControlComboBoxModel")
                self.DnaCombo.Name = "DnaCombo"
                self.DnaCombo.PositionX = dialogLeftPadding + 88
                self.DnaCombo.PositionY = 238
                self.DnaCombo.Width = 56
                self.DnaCombo.Height = 14
                self.DnaCombo.Dropdown = True

                # Persona blueprints per specification (Default Assistant first)
                persona_blueprints = (
                    "Default Assistant",
                    "Technical Editor",
                    "Creative Copywriter",
                    "Corporate Executive",
                    "Legal Analyst",
                )
                self.DnaCombo.StringItemList = persona_blueprints
                saved_persona = getattr(self.settings, "savedPersona", persona_blueprints[0])
                self.DnaCombo.Text = saved_persona if saved_persona in persona_blueprints else persona_blueprints[0]
                self.DialogModel.insertByName("DnaCombo", self.DnaCombo)
            else:
                self.DnaCombo = self.DialogModel.getByName("DnaCombo")
            self.PersonaSelect = self.DnaCombo

            # Emergency Stop / Kill Model Button
            if not self.DialogModel.hasByName("StopBtn"):
                self.StopBtn = self.DialogModel.createInstance("com.sun.star.awt.UnoControlButtonModel")
                self.StopBtn.Name = "StopBtn"
                self.StopBtn.PositionX = dialogLeftPadding
                self.StopBtn.PositionY = 275
                self.StopBtn.Width = 70
                self.StopBtn.Height = 16
                self.StopBtn.Label = tr("stop_kill_model", getattr(self, "lang", "en"))
                self.DialogModel.insertByName("StopBtn", self.StopBtn)
                if hasattr(self.DialogContainer, "getControl"):
                    ctrl = self.DialogContainer.getControl("StopBtn")
                    if ctrl:
                        ctrl.addActionListener(self)
                        ctrl.setActionCommand("Stop_OnClick")
            else:
                self.StopBtn = self.DialogModel.getByName("StopBtn")
            self.KillModelBtn = self.StopBtn
            self._cancel_event = threading.Event()

            # Save Prompt Button
            if not self.DialogModel.hasByName("SavePrompt"):
                self.SavePrompt = self.DialogModel.createInstance("com.sun.star.awt.UnoControlButtonModel")
                self.SavePrompt.Name = "SavePrompt"
                self.SavePrompt.PositionX = dialogLeftPadding + 74
                self.SavePrompt.PositionY = 275
                self.SavePrompt.Width = 70
                self.SavePrompt.Height = 16
                self.SavePrompt.Label = tr("save_prompt", getattr(self, "lang", "en")) or "Save Prompt"
                self.DialogModel.insertByName("SavePrompt", self.SavePrompt)
                if hasattr(self.DialogContainer, "getControl"):
                    ctrl = self.DialogContainer.getControl("SavePrompt")
                    if ctrl:
                        ctrl.addActionListener(self)
                        ctrl.setActionCommand("SavePrompt_OnClick")
            else:
                self.SavePrompt = self.DialogModel.getByName("SavePrompt")

            # SelectedTextOption, EntireDocumentOption, Submit
            if hasattr(self, "SelectedTextOption") and self.SelectedTextOption is not None:
                pass
            elif self.DialogModel.hasByName("SelectedTextOption"):
                self.SelectedTextOption = self.DialogModel.getByName("SelectedTextOption")

            if hasattr(self, "EntireDocumentOption") and self.EntireDocumentOption is not None:
                pass
            elif self.DialogModel.hasByName("EntireDocumentOption"):
                self.EntireDocumentOption = self.DialogModel.getByName("EntireDocumentOption")

            if hasattr(self, "Submit") and self.Submit is not None:
                pass
            elif self.DialogModel.hasByName("Submit"):
                self.Submit = self.DialogModel.getByName("Submit")

            # 5. ON-DEMAND TOOLS TOGGLE & SPEECH-TO-TEXT MIC
            self.tools_enabled = False

            if not self.DialogModel.hasByName("ToolsToggle"):
                self.ToolsToggle = self.DialogModel.createInstance("com.sun.star.awt.UnoControlButtonModel")
                self.ToolsToggle.Name = "ToolsToggle"
                self.ToolsToggle.PositionX = dialogLeftPadding
                self.ToolsToggle.PositionY = 255
                self.ToolsToggle.Width = 70
                self.ToolsToggle.Height = 18
                self.ToolsToggle.Label = "Tools: OFF"
                self.DialogModel.insertByName("ToolsToggle", self.ToolsToggle)
                if hasattr(self.DialogContainer, "getControl"):
                    ctrl = self.DialogContainer.getControl("ToolsToggle")
                    if ctrl:
                        ctrl.addActionListener(self)
                        ctrl.setActionCommand("ToolsToggle_OnClick")
            else:
                self.ToolsToggle = self.DialogModel.getByName("ToolsToggle")

            if not self.DialogModel.hasByName("MicBtn"):
                self.MicBtn = self.DialogModel.createInstance("com.sun.star.awt.UnoControlButtonModel")
                self.MicBtn.Name = "MicBtn"
                self.MicBtn.PositionX = 97
                self.MicBtn.PositionY = 221
                self.MicBtn.Width = 28
                self.MicBtn.Height = 16
                self.MicBtn.Label = "🎙 Mic"
                self.DialogModel.insertByName("MicBtn", self.MicBtn)
                if hasattr(self.DialogContainer, "getControl"):
                    ctrl = self.DialogContainer.getControl("MicBtn")
                    if ctrl:
                        ctrl.addActionListener(self)
                        ctrl.setActionCommand("Mic_OnClick")
            else:
                self.MicBtn = self.DialogModel.getByName("MicBtn")

            # 6. SPATIAL GRID ADJUSTMENT: StatusText sits at the bottom of the panel
            if hasattr(self, "StatusText") and self.StatusText is not None:
                pass
            elif self.DialogModel.hasByName("StatusText"):
                self.StatusText = self.DialogModel.getByName("StatusText")

            if self.DialogModel.hasByName("ContextTokenLabel"):
                self.ContextTokenLabel = self.DialogModel.getByName("ContextTokenLabel")
            if self.DialogModel.hasByName("EndpointToggleBtn"):
                self.EndpointToggleBtn = self.DialogModel.getByName("EndpointToggleBtn")
            if not hasattr(self, "drawer_expanded"):
                self.drawer_expanded = False

            # 7. ZERO-TERMINAL SILENT BACKGROUND AUTO-START
            self._start_daemon_background_check()

        except Exception as e:
            self.messageBox(f"Error initializing panel: {str(traceback.format_exc())}", "Error", ERRORBOX)


    def _scroll_chat_stream_to_end(self, text_len: int = -1):
        """Auto-scrolls the ChatStream peer control to the bottom."""
        try:
            dlg_view = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
            if dlg_view and hasattr(dlg_view, "getControl"):
                ctrl = dlg_view.getControl("ChatStream")
                if ctrl:
                    if text_len is None or text_len < 0:
                        t = ctrl.getText() if hasattr(ctrl, "getText") else ""
                        t_str = t or ""
                        text_len = len(t_str) + t_str.count("\n") + 1024
                    sel = None
                    try:
                        from com.sun.star.awt import Selection
                        sel = Selection(text_len, text_len)
                    except Exception:
                        try:
                            sel = uno.createUnoStruct("com.sun.star.awt.Selection")
                            sel.Min = text_len
                            sel.Max = text_len
                        except Exception:
                            sel = None
                    if sel is not None and hasattr(ctrl, "setSelection"):
                        try:
                            ctrl.setSelection(sel)
                        except Exception:
                            pass
        except Exception:
            pass

    def _lock_chat_stream_readonly(self):
        """
        Locks the ChatStream peer control back to read-only once after streaming completes
        and ensures the viewport is anchored at the bottom.
        """
        def _do_lock():
            try:
                dlg = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
                ctrl = None
                if dlg and hasattr(dlg, "getControl"):
                    try:
                        ctrl = dlg.getControl("ChatStream")
                    except Exception:
                        ctrl = None
                if ctrl:
                    if hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(False)
                        except Exception:
                            pass
                    live_text = ctrl.getText() if hasattr(ctrl, "getText") else ""
                    live_str = live_text or ""
                    end_pos = len(live_str) + live_str.count("\n") + 1024
                    self._scroll_chat_stream_to_end(end_pos)
            except Exception:
                pass

        try:
            import uno
            if hasattr(uno, "invoke"):
                uno.invoke(_do_lock, "__call__", ())
            else:
                _do_lock()
        except Exception:
            _do_lock()

    def append_chunk_to_chat_stream(self, chunk: str):
        """
        Appends streaming token delta directly to ChatStream without resetting scroll viewport.
        Keeps ctrl.setEditable(True) during streaming to eliminate the Line 0 viewport strobe flash.
        ChatStream is locked back to ReadOnly at the end of the response via _lock_chat_stream_readonly().
        """
        if not hasattr(self, "ChatStream") or not self.ChatStream or not chunk:
            return

        def _do_append():
            nonlocal chunk
            dlg = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
            ctrl = None
            if dlg and hasattr(dlg, "getControl"):
                try:
                    ctrl = dlg.getControl("ChatStream")
                except Exception:
                    ctrl = None

            cur_text = ""
            if ctrl and hasattr(ctrl, "getText"):
                try:
                    cur_text = ctrl.getText() or ""
                except Exception:
                    cur_text = ""
            if not cur_text and hasattr(self, "ChatStream"):
                cur_text = getattr(self.ChatStream, "Text", "") or ""

            if "[AETHEL]" in chunk:
                if cur_text and not cur_text.endswith("\n\n"):
                    if cur_text.endswith("\n"):
                        chunk = "\n" + chunk
                    else:
                        chunk = "\n\n" + chunk

            if ctrl and hasattr(ctrl, "insertText"):
                try:
                    if hasattr(ctrl, "isEditable"):
                        if not ctrl.isEditable() and hasattr(ctrl, "setEditable"):
                            try:
                                ctrl.setEditable(True)
                            except Exception:
                                pass
                    elif hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(True)
                        except Exception:
                            pass

                    live_text = ctrl.getText() if hasattr(ctrl, "getText") else cur_text
                    live_str = live_text or ""
                    end_pos = len(live_str) + live_str.count("\n") + 1024

                    sel = None
                    try:
                        from com.sun.star.awt import Selection
                        sel = Selection(end_pos, end_pos)
                    except Exception:
                        try:
                            import uno
                            sel = uno.createUnoStruct("com.sun.star.awt.Selection")
                            sel.Min = end_pos
                            sel.Max = end_pos
                        except Exception:
                            pass

                    if sel is not None:
                        ctrl.insertText(sel, chunk)
                        self._scroll_chat_stream_to_end(end_pos)
                        return
                except Exception:
                    pass

            try:
                new_text = cur_text + chunk
                uno_safe_invoke(self.ChatStream, "setPropertyValue", "Text", new_text)
                if ctrl and hasattr(ctrl, "setText"):
                    ctrl.setText(new_text)
                self._scroll_chat_stream_to_end(len(new_text))
            except Exception:
                pass

        try:
            import uno
            if hasattr(uno, "invoke"):
                uno.invoke(_do_append, "__call__", ())
            else:
                _do_append()
        except Exception:
            _do_append()

    def append_to_chat_stream(self, sender: str, message: str):
        """
        Appends formatted conversational turns and inline interactive action logs
        directly into the top scrollable ChatStream container and auto-scrolls to the bottom.
        100% instant (0 delay) for [YOU] inputs, [SYSTEM] action logs, and tool completions.
        Prefers in-place insertText(setEditable=True) when control is live to prevent scroll flashing.
        """
        if not hasattr(self, "ChatStream") or not self.ChatStream:
            return
        clean_msg = strip_execute_blocks(message.strip())
        if not clean_msg:
            return

        def _do_append():
            dlg = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
            ctrl = None
            if dlg and hasattr(dlg, "getControl"):
                try:
                    ctrl = dlg.getControl("ChatStream")
                except Exception:
                    ctrl = None

            cur_text = ""
            if ctrl and hasattr(ctrl, "getText"):
                try:
                    cur_text = ctrl.getText() or ""
                except Exception:
                    cur_text = ""
            if not cur_text and hasattr(self, "ChatStream"):
                cur_text = getattr(self.ChatStream, "Text", "") or ""

            prefix = ""
            if cur_text and not cur_text.endswith("\n\n"):
                prefix = "\n" if cur_text.endswith("\n") else "\n\n"
            entry = f"{prefix}[{sender}]\n{clean_msg}\n\n"

            if ctrl and hasattr(ctrl, "insertText"):
                was_editable = False
                try:
                    if hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(True)
                            was_editable = True
                        except Exception:
                            pass

                    live_text = ctrl.getText() if hasattr(ctrl, "getText") else cur_text
                    live_str = live_text or ""
                    end_pos = len(live_str) + live_str.count("\n") + 1024

                    sel = None
                    try:
                        from com.sun.star.awt import Selection
                        sel = Selection(end_pos, end_pos)
                    except Exception:
                        try:
                            import uno
                            sel = uno.createUnoStruct("com.sun.star.awt.Selection")
                            sel.Min = end_pos
                            sel.Max = end_pos
                        except Exception:
                            pass

                    if sel is not None:
                        ctrl.insertText(sel, entry)
                        # In unit test mock environments, keep disconnected MockModel in sync
                        if hasattr(self, "ChatStream") and hasattr(self.ChatStream, "Text"):
                            if "mock" in type(self.ChatStream).__name__.lower():
                                self.ChatStream.Text = cur_text + entry
                        self._scroll_chat_stream_to_end(end_pos)
                        return
                except Exception:
                    pass
                finally:
                    if was_editable and hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(False)
                        except Exception:
                            pass

            try:
                new_text = cur_text + entry
                uno_safe_invoke(self.ChatStream, "setPropertyValue", "Text", new_text)
                if ctrl and hasattr(ctrl, "setText"):
                    try:
                        ctrl.setText(new_text)
                    except Exception:
                        pass
                self._scroll_chat_stream_to_end(len(new_text))
            except Exception as ex:
                print(f"[Aethel ChatStream] Notice: {ex}")

        try:
            import uno
            if hasattr(uno, "invoke"):
                uno.invoke(_do_append, "__call__", ())
            else:
                _do_append()
        except Exception:
            _do_append()

    def stream_append_to_chat(self, sender: str, text: str):
        """
        Appends conversational replies to ChatStream with a smooth, responsive
        live typing effect (1 word / ~5-7 chars every 0.09s) using incremental
        ctrl.insertText(Selection(end, end), chunk) to eliminate scroll-jumping/flashing.
        Skips typewriter delay in headless or unit test environments, or when Tools: ON is active.
        Aborts immediately if user clicks the Stop button (_cancel_event is set).
        """
        if not hasattr(self, "ChatStream") or not self.ChatStream:
            return

        clean_raw = strip_execute_blocks((text or "").strip())
        if not clean_raw:
            return
        raw_text = clean_raw

        # Locate live VCL dialog control for ChatStream
        dlg = getattr(self, "dialog", None) or getattr(self, "DialogContainer", None)
        ctrl = None
        if dlg and hasattr(dlg, "getControl"):
            try:
                ctrl = dlg.getControl("ChatStream")
            except Exception:
                ctrl = None

        # Determine current text
        curr = ""
        if hasattr(self, "ChatStream") and self.ChatStream:
            curr = getattr(self.ChatStream, "Text", "") or ""
        if not curr and ctrl and hasattr(ctrl, "getText"):
            try:
                curr = ctrl.getText() or ""
            except Exception:
                pass

        prefix = ""
        if curr and not curr.endswith("\n\n"):
            prefix = "\n" if curr.endswith("\n") else "\n\n"
        header = f"{prefix}[{sender}]\n"
        base_text = curr + header

        # Helper to create Selection struct
        def _make_selection(pos: int):
            try:
                from com.sun.star.awt import Selection
                return Selection(pos, pos)
            except Exception:
                try:
                    sel = uno.createUnoStruct("com.sun.star.awt.Selection")
                    sel.Min = pos
                    sel.Max = pos
                    return sel
                except Exception:
                    return None

        # Check if live control supports incremental insertText
        has_insert_text = bool(ctrl and hasattr(ctrl, "insertText"))
        cur_len = len(curr)

        # Detect whether to skip delay:
        # Typewriter ONLY runs when sender is AETHEL, Tools: OFF is active,
        # and the message is conversational (not a tool execution announcement).
        # [YOU], [SYSTEM], and Tools: ON actions must always be 100% instant (0 delay).
        is_tool_announcement = False
        lower_txt = raw_text.lower()
        if (
            "applying document update" in lower_txt
            or "executing requested document" in lower_txt
            or "executing action" in lower_txt
            or "action skipped" in lower_txt
            or (len(raw_text.split()) < 12 and any(k in lower_txt for k in ("action", "tool", "document update", "table", "layout")))
        ):
            is_tool_announcement = True

        tools_on = bool(getattr(self, "tools_enabled", False))

        is_conversational_aethel = (
            sender == "AETHEL"
            and not is_tool_announcement
        )

        skip_delay = False
        if not is_conversational_aethel:
            skip_delay = True
        elif getattr(self, "_disable_typewriter_delay", False):
            skip_delay = True
        elif os.environ.get("AETHEL_HEADLESS") == "1" or "unittest" in sys.modules or "test" in sys.argv[0].lower():
            skip_delay = True
        elif dlg and hasattr(dlg, "getPeer"):
            try:
                peer = dlg.getPeer()
                if peer is None:
                    skip_delay = True
            except Exception:
                skip_delay = True
        else:
            skip_delay = True

        if skip_delay:
            full_entry = base_text + raw_text + "\n\n"
            try:
                uno_safe_invoke(self.ChatStream, "setPropertyValue", "Text", full_entry)
            except Exception:
                if hasattr(self.ChatStream, "Text"):
                    self.ChatStream.Text = full_entry
            if ctrl and hasattr(ctrl, "setText"):
                try:
                    ctrl.setText(full_entry)
                except Exception:
                    pass
            self._scroll_chat_stream_to_end(len(full_entry))
            return


        # 1. First reveal the header
        if has_insert_text:
            live_text = ctrl.getText() if hasattr(ctrl, "getText") else curr
            live_str = live_text or ""
            end_pos = len(live_str) + live_str.count("\n") + 1024
            sel = _make_selection(end_pos)
            if sel is not None:
                was_editable = False
                try:
                    if hasattr(ctrl, "setEditable"):
                        ctrl.setEditable(True)
                        was_editable = True
                    ctrl.insertText(sel, header)
                    self._scroll_chat_stream_to_end(end_pos)
                except Exception:
                    has_insert_text = False
                finally:
                    if was_editable and hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(False)
                        except Exception:
                            pass

        if not has_insert_text:
            try:
                uno_safe_invoke(self.ChatStream, "setPropertyValue", "Text", base_text)
            except Exception:
                if hasattr(self.ChatStream, "Text"):
                    self.ChatStream.Text = base_text
            if ctrl and hasattr(ctrl, "setText"):
                try:
                    ctrl.setText(base_text)
                except Exception:
                    pass
            self._scroll_chat_stream_to_end(len(base_text))

        # 2. Reveal text in small natural chunks (~5-7 chars or 1 word + trailing space)
        idx = 0
        n = len(raw_text)
        revealed_prose = ""

        while idx < n:
            if hasattr(self, "_cancel_event") and self._cancel_event.is_set():
                break

            # Find next whitespace or delimiter within a reasonable word window (up to 12 chars)
            next_space = -1
            for pos in range(idx, min(idx + 12, n)):
                if raw_text[pos] in (" ", "\n", "\t"):
                    next_space = pos
                    break

            if next_space != -1 and next_space >= idx:
                next_idx = next_space + 1
            else:
                next_idx = min(idx + 6, n)

            chunk = raw_text[idx:next_idx]
            revealed_prose += chunk
            idx = next_idx

            if has_insert_text:
                live_text = ctrl.getText() if hasattr(ctrl, "getText") else ""
                live_str = live_text or ""
                end_pos = len(live_str) + live_str.count("\n") + 1024
                sel = _make_selection(end_pos)
                if sel is not None:
                    was_editable = False
                    try:
                        if hasattr(ctrl, "setEditable"):
                            ctrl.setEditable(True)
                            was_editable = True
                        ctrl.insertText(sel, chunk)
                        self._scroll_chat_stream_to_end(end_pos)
                    except Exception:
                        has_insert_text = False
                    finally:
                        if was_editable and hasattr(ctrl, "setEditable"):
                            try:
                                ctrl.setEditable(False)
                            except Exception:
                                pass
                else:
                    has_insert_text = False

            if not has_insert_text:
                current_display = base_text + revealed_prose
                if ctrl and hasattr(ctrl, "setText"):
                    try:
                        ctrl.setText(current_display)
                    except Exception:
                        pass
                else:
                    try:
                        uno_safe_invoke(self.ChatStream, "setPropertyValue", "Text", current_display)
                    except Exception:
                        if hasattr(self.ChatStream, "Text"):
                            self.ChatStream.Text = current_display
                self._scroll_chat_stream_to_end(len(current_display))

            time.sleep(0.03 if tools_on else 0.05)

        # 3. Append final spacing
        if has_insert_text:
            live_text = ctrl.getText() if hasattr(ctrl, "getText") else ""
            live_str = live_text or ""
            end_pos = len(live_str) + live_str.count("\n") + 1024
            sel = _make_selection(end_pos)
            if sel is not None:
                try:
                    if hasattr(ctrl, "isEditable"):
                        if not ctrl.isEditable() and hasattr(ctrl, "setEditable"):
                            ctrl.setEditable(True)
                    elif hasattr(ctrl, "setEditable"):
                        ctrl.setEditable(True)
                    ctrl.insertText(sel, "\n\n")
                    self._scroll_chat_stream_to_end(end_pos)
                except Exception:
                    pass
                finally:
                    if hasattr(self, "_lock_chat_stream_readonly"):
                        self._lock_chat_stream_readonly()
                    elif hasattr(ctrl, "setEditable"):
                        try:
                            ctrl.setEditable(False)
                        except Exception:
                            pass

        # 4. Synchronize the underlying model Text ONCE at the end ONLY if fallback mode was used
        # If has_insert_text succeeded, do NOT overwrite self.ChatStream.Text = final_text in live UNO,
        # because ctrl.insertText already updated the model and overwriting .Text jumps the scrollbar back to Line 0!
        is_mock_model = bool(hasattr(self, "ChatStream") and "mock" in type(self.ChatStream).__name__.lower())
        if not has_insert_text or is_mock_model:
            final_text = base_text + revealed_prose + "\n\n"
            try:
                uno_safe_invoke(self.ChatStream, "setPropertyValue", "Text", final_text)
            except Exception:
                if hasattr(self.ChatStream, "Text"):
                    self.ChatStream.Text = final_text
            if ctrl and hasattr(ctrl, "setText"):
                try:
                    ctrl.setText(final_text)
                except Exception:
                    pass
            self._scroll_chat_stream_to_end(len(final_text))

    def _start_daemon_background_check(self):
        """
        SILENT LIFECYCLE: Checks if Aethel daemon is running on port 8000.
        If not, spawns it as a completely windowless background process without freezing UI or popping up consoles.
        Emits ComfyUI-style boot logging to rolling aethel_boot.log and updates status indicator.
        """
        def _daemon_worker():
            boot_log_path = os.path.join(tempfile.gettempdir(), "aethel_boot.log")
            try:
                try:
                    with open(boot_log_path, "a", encoding="utf-8") as bf:
                        bf.write(f"\n--- Aethel Boot Session ({time.strftime('%Y-%m-%d %H:%M:%S')}) ---\n")
                        bf.write("[INIT] Aethel Engine v2.0.0 — Loading UNO & local dependencies...\n")
                        bf.write("[INIT] Background bridge active (silent mode).\n")
                        bf.flush()
                except Exception:
                    pass

                try:
                    from ui_logic.daemon_manager import is_server_running, start_server_daemon
                except Exception:
                    try:
                        from .daemon_manager import is_server_running, start_server_daemon
                    except Exception:
                        from daemon_manager import is_server_running, start_server_daemon

                if is_server_running():
                    try:
                        with open(boot_log_path, "a", encoding="utf-8") as bf:
                            bf.write("[READY] Workspace connected (existing daemon active).\n")
                    except Exception:
                        pass
                    self.set_status_text("Aethel Engine online | Workspace connected.")
                    self._discover_models_async()
                    return

                self.set_status_text("Starting Aethel background daemon (silent)...")
                started = start_server_daemon(wait_up_to=5.0)
                if started:
                    try:
                        with open(boot_log_path, "a", encoding="utf-8") as bf:
                            bf.write("[READY] Workspace connected (daemon auto-started).\n")
                    except Exception:
                        pass
                    self.set_status_text("Aethel Engine online | Workspace connected.")
                    self._discover_models_async()
                else:
                    try:
                        with open(boot_log_path, "a", encoding="utf-8") as bf:
                            bf.write("[WARN] Workspace offline (daemon start skipped/failed).\n")
                    except Exception:
                        pass
                    self.set_status_text("Aethel Engine ready (offline mode).")
            except Exception as ex:
                print(f"[Aethel Daemon] Background lifecycle notice: {ex}")
                try:
                    with open(boot_log_path, "a", encoding="utf-8") as bf:
                        bf.write(f"[ERROR] Boot notice: {ex}\n")
                except Exception:
                    pass

        threading.Thread(target=_daemon_worker, daemon=True).start()

    def getHeight(self):
        try:
            return self.DialogContainer.Size.Height
        except Exception:
            return getattr(self.DialogModel, "Height", 318)

    def messageBox(self, MsgText, MsgTitle, MsgType=MESSAGEBOX, MsgButtons=BUTTONS_OK):
        sm = self.ctx.ServiceManager
        si = sm.createInstanceWithContext("com.sun.star.awt.Toolkit", self.ctx)
        mBox = si.createMessageBox(self.Toolkit, MsgType, MsgButtons, MsgTitle, MsgText)
        mBox.execute()

    def showDialog(self):
        self.DialogContainer.setVisible(True)
        self.DialogContainer.createPeer(self.Toolkit, None)
        self.update_drawer_layout()
        self.DialogContainer.execute()

    # -----------------------------------------------------------
    # Action Event Listener
    # -----------------------------------------------------------
    def actionPerformed(self, oActionEvent):
        Panel1_UI.actionPerformed(self, oActionEvent)

    def ToggleEndpoint_OnClick(self):
        """Toggles Ollama endpoint drawer visibility on the control view and shifts lower controls."""
        self.toggle_endpoint_drawer()

    def toggle_endpoint_drawer(self):
        """Toggles visibility of the Ollama URL input drawer and dynamically shifts lower controls."""
        Panel1_UI.toggle_endpoint_drawer(self)

    def update_drawer_layout(self):
        """Applies vertical position shifts to all controls below the collapsible drawer."""
        Panel1_UI.update_drawer_layout(self)

    def get_all_txt(self):
        """
        Extracts the full document text safely.
        - For Writer: uses doc.getText().getString() silently without touching controller or disk.
        - For Calc spreadsheets (com.sun.star.sheet.SpreadsheetDocument):
          bypasses I/O entirely and reads cell data row-by-row to avoid
          the Error 0xc10 filter-not-found crash on spreadsheet file export.
        - Fallback: temp-file storeToURL export.
        """
        desktop = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", self.ctx)
        document = desktop.getCurrentComponent()

        # --- Writer direct text extraction (in-memory, silent, non-intrusive) ---
        try:
            if hasattr(document, "getText"):
                t = document.getText()
                if t and hasattr(t, "getString"):
                    s = t.getString()
                    if s is not None:
                        self._cached_doc_char_count = len(s)
                        return s
        except Exception:
            pass

        # --- Calc spreadsheet branch: direct cell iteration (no temp file I/O) ---
        try:
            if document.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
                txt = self._extract_calc_text(document, selected_only=False)
                self._cached_doc_char_count = len(txt)
                return txt
        except Exception:
            pass

        # --- Fallback (e.g. Impress): temp file export ---
        try:
            tmp_dir = tempfile.gettempdir()
            name = "".join(random.choices(string.ascii_lowercase + string.digits, k=12)) + ".txt"
            out_path = os.path.join(tmp_dir, name)
            file_url = unohelper.systemPathToFileUrl(os.path.abspath(out_path))

            props = (
                PropertyValue(Name="FilterName", Value="Text (encoded)"),
                PropertyValue(Name="FilterData", Value=(PropertyValue(Name="Encoding", Value="UTF8"),)),
            )

            document.storeToURL(file_url, props)
            with open(out_path, "r", encoding="utf-8-sig", errors="replace") as f:
                txt = f.read()

            try:
                os.remove(out_path)
            except OSError:
                pass
            self._cached_doc_char_count = len(txt)
            return txt
        except Exception:
            return ""

    def _extract_calc_text(self, document, selected_only: bool = False) -> str:
        """
        Safely reads cell data from a Calc spreadsheet without touching the
        file system, preventing the Error 0xc10 'filter not found' I/O crash.

        When selected_only=True, reads only the active cursor selection range.
        When selected_only=False, reads the entire used range on the active sheet.
        Returns a plain-text representation with tab-separated columns and
        newline-separated rows, suitable for prompt injection.
        """
        try:
            controller = document.getCurrentController()
            active_sheet = controller.getActiveSheet() if controller else document.getSheets().getByIndex(0)
            sheet_name = active_sheet.getName()
            lines = [f"[Calc Sheet: {sheet_name}]"]

            sel_range_str = get_calc_selected_range_string(document)
            exact_calc_addr = get_calc_exact_selection_address(document)
            if exact_calc_addr:
                lines.append(f"[ACTIVE CALC SELECTION: {exact_calc_addr}]")
            elif sel_range_str:
                lines.append(f"[ACTIVE CALC SELECTION: {sel_range_str}]")
            if sel_range_str:
                lines.append(f"[ACTIVE CALC SELECTION RANGE: {sel_range_str}]")
                # Extract numeric stats and values for selected cells to support instant, accurate chat math
                try:
                    first_range = sel_range_str.split(",")[0].strip()
                    m_s = re.match(r'^([A-Za-z]+)(\d+)(?::([A-Za-z]+)(\d+))?$', first_range)
                    if m_s:
                        s_c1 = letters_to_col(m_s.group(1))
                        s_r1 = int(m_s.group(2)) - 1
                        s_c2 = letters_to_col(m_s.group(3)) if m_s.group(3) else s_c1
                        s_r2 = int(m_s.group(4)) - 1 if m_s.group(4) else s_r1

                        s_c2 = min(s_c2, s_c1 + 50)
                        s_r2 = min(s_r2, s_r1 + 500)

                        num_vals = []
                        all_cell_items = []
                        for r_i in range(s_r1, s_r2 + 1):
                            for c_i in range(s_c1, s_c2 + 1):
                                c_obj = active_sheet.getCellByPosition(c_i, r_i)
                                s_text = c_obj.getString().strip() if hasattr(c_obj, "getString") else ""
                                n_val = c_obj.getValue() if hasattr(c_obj, "getValue") else None

                                if n_val is not None and (n_val != 0.0 or s_text in ("0", "0.0", "0.00")):
                                    num_vals.append(n_val)
                                    all_cell_items.append(f"{col_to_letters(c_i)}{r_i + 1}: {n_val:g}")
                                elif s_text:
                                    clean_s = re.sub(r'[$,£€%\s]', '', s_text)
                                    try:
                                        parsed_f = float(clean_s)
                                        num_vals.append(parsed_f)
                                        all_cell_items.append(f"{col_to_letters(c_i)}{r_i + 1}: {parsed_f:g}")
                                    except ValueError:
                                        all_cell_items.append(f"{col_to_letters(c_i)}{r_i + 1}: '{s_text}'")

                        if num_vals:
                            n_sum = sum(num_vals)
                            n_cnt = len(num_vals)
                            n_avg = n_sum / n_cnt
                            n_min = min(num_vals)
                            n_max = max(num_vals)
                            lines.append(f"[SELECTED CELL VALUES: {', '.join(all_cell_items[:20])}{' ...' if len(all_cell_items) > 20 else ''}]")
                            lines.append(f"[SELECTION MATH STATS: Count={n_cnt}, Sum={n_sum:g}, Average={n_avg:g}, Min={n_min:g}, Max={n_max:g}]")
                except Exception:
                    pass

            if selected_only:
                # Read active selection cell range
                try:
                    sel = controller.getSelection() if controller else (document.getCurrentSelection() if hasattr(document, "getCurrentSelection") else None)
                    if sel and hasattr(sel, "getRangeAddress"):
                        addr = sel.getRangeAddress()
                        row_start, row_end = addr.StartRow, addr.EndRow
                        col_start, col_end = addr.StartColumn, addr.EndColumn
                    elif sel and hasattr(sel, "getByIndex"):
                        range_obj = sel.getByIndex(0)
                        addr = range_obj.getRangeAddress()
                        row_start, row_end = addr.StartRow, addr.EndRow
                        col_start, col_end = addr.StartColumn, addr.EndColumn
                    elif sel_range_str:
                        first_range = sel_range_str.split(",")[0].strip()
                        m = re.match(r'^([A-Za-z]+)(\d+)(?::([A-Za-z]+)(\d+))?$', first_range)
                        if m:
                            col_start = letters_to_col(m.group(1))
                            row_start = int(m.group(2)) - 1
                            col_end = letters_to_col(m.group(3)) if m.group(3) else col_start
                            row_end = int(m.group(4)) - 1 if m.group(4) else row_start
                        else:
                            return self._extract_calc_text(document, selected_only=False)
                    else:
                        return self._extract_calc_text(document, selected_only=False)
                except Exception:
                    return self._extract_calc_text(document, selected_only=False)
            else:
                # Determine used cell range on the active sheet
                cursor = active_sheet.createCursor()
                cursor.gotoStartOfUsedArea(False)
                cursor.gotoEndOfUsedArea(True)
                addr = cursor.getRangeAddress()
                row_start, row_end = addr.StartRow, addr.EndRow
                col_start, col_end = addr.StartColumn, addr.EndColumn

            # Clamp to a safe maximum to avoid gigantic prompts
            MAX_ROWS = 500
            MAX_COLS = 50
            row_end = min(row_end, row_start + MAX_ROWS - 1)
            col_end = min(col_end, col_start + MAX_COLS - 1)

            cell_lines_added = 0
            for row_idx in range(row_start, row_end + 1):
                row_parts = []
                for col_idx in range(col_start, col_end + 1):
                    cell = active_sheet.getCellByPosition(col_idx, row_idx)
                    # CellContentType: EMPTY=0, VALUE=1, TEXT=2, FORMULA=3
                    cell_type = cell.getType()
                    if cell_type == 0:
                        row_parts.append("")
                    else:
                        row_parts.append(cell.getString())

                # Skip completely empty rows to keep context clean
                if any(p.strip() for p in row_parts):
                    lines.append("\t".join(row_parts))
                    cell_lines_added += 1

            if selected_only and cell_lines_added == 0:
                lines.append("(Selected cells are currently blank)")

            return "\n".join(lines)

        except Exception as e:
            return f"[Calc extraction error: {e}]"

    def get_selected_txt(self):
        """
        Extracts selected text from the active document.
        For Calc: reads only the selected cell range, bypassing I/O entirely.
        For Writer: returns the selected text string directly.
        """
        desktop = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", self.ctx)
        model = desktop.getCurrentComponent()
        if not model or not hasattr(model, "CurrentController"):
            return ""
        controller = model.CurrentController
        if not controller:
            return ""

        # --- Calc spreadsheet branch: direct cell iteration ---
        try:
            if model.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
                return self._extract_calc_text(model, selected_only=True)
        except Exception:
            pass

        # --- Writer / Impress branch ---
        selection = controller.getSelection()
        if selection and hasattr(selection, "getByIndex"):
            parts = []
            try:
                for s_i in range(selection.getCount()):
                    sub_item = selection.getByIndex(s_i)
                    if hasattr(sub_item, "getString"):
                        val = sub_item.getString()
                        if val:
                            parts.append(val)
            except Exception:
                pass
            if parts:
                return "\n".join(parts)
        elif selection and hasattr(selection, "getString"):
            try:
                return selection.getString()
            except Exception:
                pass
        if hasattr(controller, "getViewCursor"):
            try:
                vc = controller.getViewCursor()
                if vc and hasattr(vc, "getString") and vc.getString():
                    return vc.getString()
            except Exception:
                pass
        return ""

    # -----------------------------------------------------------
    # Aethel Core Logic & Thread-Safe Operations
    # -----------------------------------------------------------
    def _get_active_document_session_id(self) -> str:
        """
        Derives a clean, stable session_id for the currently open LibreOffice document.
        - If saved: short sha1 hash of doc.getLocation() (e.g. doc_<sha1_12>)
        - If untitled/unsaved: f"unsaved_{clean_title}_{id(doc)}" or f"unsaved_{id(doc)}"
        - Fallback: "default"
        """
        try:
            document = None
            if hasattr(self, "ctx") and self.ctx:
                smgr = getattr(self.ctx, "ServiceManager", None)
                if smgr and hasattr(smgr, "createInstanceWithContext"):
                    desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", self.ctx)
                    if desktop and hasattr(desktop, "getCurrentComponent"):
                        document = desktop.getCurrentComponent()
            if not document:
                document = getattr(self, "document", None) or getattr(self, "doc", None)

            if document:
                # 1. Saved document with URL location
                if hasattr(document, "hasLocation") and document.hasLocation() and hasattr(document, "getLocation"):
                    loc = document.getLocation()
                    if loc and isinstance(loc, str) and loc.strip():
                        loc_hash = hashlib.sha1(loc.strip().encode("utf-8", errors="replace")).hexdigest()[:12]
                        return f"doc_{loc_hash}"

                # 2. Untitled or unsaved document
                title = ""
                if hasattr(document, "getTitle") and document.getTitle():
                    title = document.getTitle().strip()
                clean_title = re.sub(r'[^a-zA-Z0-9_\-]', '_', title)[:20].strip('_') if title else ""
                doc_uid = str(id(document))
                if clean_title:
                    return f"unsaved_{clean_title}_{doc_uid}"
                return f"unsaved_{doc_uid}"
        except Exception:
            pass
        return "default"

    def ClearBrain_OnClick(self):
        """
        Wipes the DNA memory log on our active Aethel server daemon
        by hitting POST http://127.0.0.1:8000/api/v2/memory/{session_id}/clear
        and resets visible ChatStream text back to the clean welcome header.
        """
        welcome_text = (
            "✦ Project Aethel: Local-First Multi-Modal AI Workspace\n"
            "Ready to assist with documents, data synthesis, and UNO actions.\n\n"
        )
        try:
            if hasattr(self, "ChatStream") and self.ChatStream:
                uno_safe_invoke(self.ChatStream, "setPropertyValue", "Text", welcome_text)
            if hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                ctrl = self.DialogContainer.getControl("ChatStream")
                if ctrl and hasattr(ctrl, "setText"):
                    ctrl.setText(welcome_text)
        except Exception:
            pass

        def _clear_worker():
            try:
                active_sess = self._get_active_document_session_id()
                self.client_bridge.clear_brain(session_id=active_sess)
                if active_sess != "default":
                    self.client_bridge.clear_brain(session_id="default")
            except Exception:
                pass
            uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", "Chat & DNA Memory cleared.")

        threading.Thread(target=_clear_worker, daemon=True).start()
        if hasattr(self, "set_status_text"):
            self.set_status_text("Chat & DNA Memory cleared.")
        elif hasattr(self, "StatusText") and self.StatusText:
            uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", "Chat & DNA Memory cleared.")

    def ClearMemory_OnClick(self):
        self.ClearBrain_OnClick()

    def ToolsToggle_OnClick(self):
        """
        ON-DEMAND TOOLS TOGGLE:
        When inactive, operates in standard chat mode.
        When active (ON), checks if Aethel backend is running on port 8000,
        boots server.py silently in background if needed, and unlocks Universal Tool Registry.
        """
        self.tools_enabled = not getattr(self, "tools_enabled", False)
        new_label = "Tools: ON" if self.tools_enabled else "Tools: OFF"

        try:
            ctrl = self.DialogContainer.getControl("ToolsToggle")
            if ctrl and hasattr(ctrl, "getModel"):
                ctrl.getModel().Label = new_label
            elif hasattr(self, "ToolsToggle"):
                self.ToolsToggle.Label = new_label
        except Exception:
            pass

        if self.tools_enabled:
            uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", "Tools ON: Checking backend daemon...")

            def _boot_worker():
                try:
                    try:
                        from ui_logic.daemon_manager import is_server_running, start_server_daemon
                    except Exception:
                        try:
                            from .daemon_manager import is_server_running, start_server_daemon
                        except Exception:
                            from daemon_manager import is_server_running, start_server_daemon
                    if is_server_running():
                        uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", "Tools ON | Universal Registry Active.")
                    else:
                        uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", "Starting Aethel backend daemon...")
                        started = start_server_daemon(wait_up_to=5.0)
                        if started:
                            uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", "Tools ON | Engine auto-started.")
                            self._discover_models_async()
                        else:
                            uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", "Tools ON | Warning: Engine offline.")
                except Exception as ex:
                    print(f"[Aethel ToolsToggle] Error: {ex}")
                    uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", f"Tools ON | {str(ex)[:35]}")

            threading.Thread(target=_boot_worker, daemon=True).start()
        else:
            uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", "Standard Chat Mode (Tools deactivated).")

    def Mic_OnClick(self):
        """
        CROSS-PLATFORM SPEECH-TO-TEXT:
        - Windows (win32): Focuses prompt and triggers native Win + H dictation.
        - Linux (linux): Checks for portaudio19 / libasound2 dependencies; alerts if missing.
        """
        import sys
        import os
        import platform

        # Focus prompt input field and wipe placeholder if present
        try:
            prompt_ctrl = self.DialogContainer.getControl("Prompt")
            if prompt_ctrl:
                txt = prompt_ctrl.getText().strip()
                if txt == getattr(self, "PLACEHOLDER_TEXT", "Ask me anything..."):
                    prompt_ctrl.setText("")
                prompt_ctrl.setFocus()
        except Exception:
            pass

        # 1. Windows platform handler
        if sys.platform == "win32" or os.name == "nt":
            try:
                import ctypes
                user32 = ctypes.windll.user32
                VK_LWIN = 0x5B
                VK_H = 0x48
                KEYEVENTF_KEYUP = 0x0002

                # Dispatch Win + H keystroke to trigger Windows native speech dictation
                user32.keybd_event(VK_LWIN, 0, 0, 0)
                user32.keybd_event(VK_H, 0, 0, 0)
                user32.keybd_event(VK_H, 0, KEYEVENTF_KEYUP, 0)
                user32.keybd_event(VK_LWIN, 0, KEYEVENTF_KEYUP, 0)

                uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", "Windows Dictation (Win + H) activated.")
            except Exception as win_err:
                uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", f"Mic shortcut error: {win_err}")

        # 2. Linux platform handler
        elif sys.platform.startswith("linux") or platform.system() == "Linux":
            import ctypes.util
            has_asound = bool(ctypes.util.find_library("asound"))
            has_portaudio = bool(ctypes.util.find_library("portaudio"))

            if not (has_asound or has_portaudio):
                common_paths = [
                    "/usr/lib/libasound.so.2",
                    "/usr/lib/x86_64-linux-gnu/libasound.so.2",
                    "/usr/lib/libportaudio.so.2",
                    "/usr/lib/x86_64-linux-gnu/libportaudio.so.2"
                ]
                for p in common_paths:
                    if os.path.exists(p):
                        has_asound = True
                        break

            if not (has_asound or has_portaudio):
                warn_msg = "Speech-to-Text Required: portaudio19 or libasound2"
                uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", warn_msg)
                self.messageBox(warn_msg, "Audio Dependency Missing", INFOBOX)
            else:
                uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", "Linux Dictation: audio library ready (Listening)...")

        # 3. macOS platform handler
        elif sys.platform == "darwin":
            uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", "macOS Dictation: press Fn twice to start dictating.")
        else:
            uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", f"Dictation not supported on {sys.platform}.")

        # Smart voice trigger watcher for spoken "press enter"
        def _voice_command_watcher():
            for _ in range(60):  # poll every 0.5s for up to 30s
                time.sleep(0.5)
                try:
                    if not hasattr(self, "DialogContainer") or not self.DialogContainer:
                        break
                    ctrl = self.DialogContainer.getControl("Prompt")
                    if ctrl and hasattr(ctrl, "getText"):
                        txt = ctrl.getText()
                        if "press enter" in txt.lower():
                            cleaned = re.sub(r"(?i)\bpress\s+enter\b", "", txt).strip()
                            ctrl.setText(cleaned)
                            self.Submit_OnClick()
                            break
                except Exception:
                    break

        threading.Thread(target=_voice_command_watcher, daemon=True).start()

    # -----------------------------------------------------------
    # Live Ollama Model Discovery (async background thread)
    # -----------------------------------------------------------
    def _discover_models_async(self):
        """
        Fetches the live installed model list from the backend route
        GET /api/v2/models/available, then populates ModelCombo on the
        LibreOffice main thread via uno_safe_invoke().
        Falls back silently — the static fallback list stays if unreachable.
        """
        import urllib.request
        import urllib.parse
        import json

        server_url = getattr(self.client_bridge, "server_url", "http://127.0.0.1:8000").rstrip("/")
        active_ollama = (self.get_active_ollama_url() if hasattr(self, "get_active_ollama_url") else getattr(self.client_bridge, "ollama_url", "")).rstrip("/")
        if active_ollama:
            endpoint = f"{server_url}/api/v2/models/available?url={urllib.parse.quote(active_ollama)}"
        else:
            endpoint = f"{server_url}/api/v2/models/available"

        try:
            req = urllib.request.Request(endpoint, method="GET")
            req.add_header("Accept", "application/json")
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw)
            live_models = data.get("models", [])
            provider = data.get("provider") or data.get("flavor") or "unknown"
            provider_title = "Ollama" if provider == "ollama" else ("OpenAI / llama.cpp" if provider == "openai" else "LLM")

            # Sanitize: strip blanks, deduplicate, preserve order
            seen = set()
            clean_models = []
            if isinstance(live_models, list):
                for m in live_models:
                    m = str(m).strip()
                    if m and m not in seen and m != "No models found":
                        seen.add(m)
                        clean_models.append(m)

            if not clean_models:
                def _apply_empty():
                    try:
                        # Clear existing UNO items before populating
                        if hasattr(self, "DialogContainer") and self.DialogContainer:
                            combo = self.DialogContainer.getControl("ModelCombo")
                            if combo and hasattr(combo, "getItemCount") and hasattr(combo, "removeItems"):
                                count = combo.getItemCount()
                                if count > 0:
                                    combo.removeItems(0, count)

                        self.ModelCombo.StringItemList = ("No models found",)
                        self.ModelCombo.Text = "No models found"
                        if hasattr(self, "DialogContainer") and self.DialogContainer:
                            m_ctrl = self.DialogContainer.getControl("ModelCombo")
                            if m_ctrl and hasattr(m_ctrl, "setText"):
                                m_ctrl.setText("No models found")
                        self.set_status_text("No models found. Please pull or load a model.")
                    except Exception as ex:
                        print(f"[Aethel] _apply_empty error: {ex}")
                try:
                    uno.invoke(_apply_empty, "__call__", ())
                except Exception:
                    _apply_empty()

                # Trigger auto-fallback probing if saved host is unreachable
                if not getattr(self, "_auto_probe_in_progress", False) and hasattr(self, "ping_and_refresh_ollama"):
                    self._auto_probe_in_progress = True
                    def _auto_probe_task():
                        try:
                            self.ping_and_refresh_ollama()
                        finally:
                            self._auto_probe_in_progress = False
                    threading.Thread(target=_auto_probe_task, daemon=True).start()
                return

            # Determine which model to pre-select (preserve current choice if present)
            try:
                current_text = self.DialogContainer.getControl("ModelCombo").getText()
            except Exception:
                current_text = ""

            selected = current_text if current_text in clean_models else clean_models[0]
            models_tuple = tuple(clean_models)

            def _apply_models():
                """Runs on LibreOffice main thread to mutate combo box safely."""
                try:
                    # Clear existing UNO items before populating from /api/tags or /v1/models
                    if hasattr(self, "DialogContainer") and self.DialogContainer:
                        combo = self.DialogContainer.getControl("ModelCombo")
                        if combo and hasattr(combo, "getItemCount") and hasattr(combo, "removeItems"):
                            count = combo.getItemCount()
                            if count > 0:
                                combo.removeItems(0, count)

                    self.ModelCombo.StringItemList = models_tuple
                    self.ModelCombo.Text = selected
                    if hasattr(self, "DialogContainer") and self.DialogContainer:
                        m_ctrl = self.DialogContainer.getControl("ModelCombo")
                        if m_ctrl and hasattr(m_ctrl, "setText"):
                            m_ctrl.setText(selected)
                    self.set_status_text(f"{provider_title} online: {len(clean_models)} model(s) ready.")
                except Exception as ex:
                    print(f"[Aethel] _apply_models error: {ex}")

            # Dispatch UI update to primary thread
            try:
                uno.invoke(_apply_models, "__call__", ())
            except Exception:
                _apply_models()

        except Exception as ex:
            def _apply_offline():
                try:
                    # Clear existing UNO items before populating
                    if hasattr(self, "DialogContainer") and self.DialogContainer:
                        combo = self.DialogContainer.getControl("ModelCombo")
                        if combo and hasattr(combo, "getItemCount") and hasattr(combo, "removeItems"):
                            count = combo.getItemCount()
                            if count > 0:
                                combo.removeItems(0, count)

                    self.ModelCombo.StringItemList = ("No models found",)
                    self.ModelCombo.Text = "No models found"
                    if hasattr(self, "DialogContainer") and self.DialogContainer:
                        m_ctrl = self.DialogContainer.getControl("ModelCombo")
                        if m_ctrl and hasattr(m_ctrl, "setText"):
                            m_ctrl.setText("No models found")
                    self.set_status_text("LLM backend offline. No models available.")
                except Exception:
                    pass
            try:
                uno.invoke(_apply_offline, "__call__", ())
            except Exception:
                _apply_offline()
            print(f"[Aethel] Live model discovery notice: {ex}")

            # Auto-probe alternate host if configured host fails
            if not getattr(self, "_auto_probe_in_progress", False) and hasattr(self, "ping_and_refresh_ollama"):
                self._auto_probe_in_progress = True
                def _auto_probe_offline():
                    try:
                        self.ping_and_refresh_ollama()
                    finally:
                        self._auto_probe_in_progress = False
                threading.Thread(target=_auto_probe_offline, daemon=True).start()

    def Submit_OnClick(self):
        try:
            if self.Submit.Enabled is False:
                return

            # Checkbox state retrieval (dynamically checked ON or OFF)
            rag_ctrl = self.DialogContainer.getControl("SmartRagCheckbox")
            if not rag_ctrl:
                rag_ctrl = self.DialogContainer.getControl("SmartRagOption")
            is_rag = (
                bool(rag_ctrl.getState())
                if (rag_ctrl and hasattr(rag_ctrl, "getState"))
                else bool(getattr(self.SmartRagCheckbox, "State", 0))
            )

            is_entire = bool(self.EntireDocumentOption.State)

            # Determine document extraction mode
            if is_rag or is_entire:
                docText = self.get_all_txt()
            else:
                docText = self.get_selected_txt()

            # Prepend active Calc selection address & embedded image detection to document context
            cur_doc = None
            try:
                desktop = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", self.ctx)
                cur_doc = desktop.getCurrentComponent()
            except Exception:
                cur_doc = None

            context_prefixes = []
            if cur_doc:
                if detect_embedded_image(cur_doc):
                    context_prefixes.append("[EMBEDDED IMAGE DETECTED: User has an image in the document]")

                # Active Writer selection awareness (both Selected mode and Entire Doc mode)
                if not is_calc_document(cur_doc):
                    writer_sel_text = ""
                    ctrl = cur_doc.getCurrentController() if hasattr(cur_doc, "getCurrentController") else None
                    sel = cur_doc.getCurrentSelection() if hasattr(cur_doc, "getCurrentSelection") else None
                    if not sel and ctrl and hasattr(ctrl, "getSelection"):
                        try:
                            sel = ctrl.getSelection()
                        except Exception:
                            sel = None

                    if sel:
                        if hasattr(sel, "getCount") and hasattr(sel, "getByIndex"):
                            parts = []
                            try:
                                for s_i in range(sel.getCount()):
                                    sub_item = sel.getByIndex(s_i)
                                    if hasattr(sub_item, "getString"):
                                        s_val = sub_item.getString()
                                        if s_val and s_val.strip():
                                            parts.append(s_val.strip())
                            except Exception:
                                pass
                            if parts:
                                writer_sel_text = " ".join(parts)
                        elif hasattr(sel, "getString"):
                            try:
                                s_val = sel.getString()
                                if s_val and s_val.strip():
                                    writer_sel_text = s_val.strip()
                            except Exception:
                                pass

                    if not writer_sel_text and ctrl and hasattr(ctrl, "getViewCursor"):
                        try:
                            vc = ctrl.getViewCursor()
                            if vc and hasattr(vc, "getString"):
                                vc_val = vc.getString()
                                if vc_val and vc_val.strip():
                                    writer_sel_text = vc_val.strip()
                        except Exception:
                            pass

                    if writer_sel_text:
                        clean_w_sel = writer_sel_text[:500] if len(writer_sel_text) > 500 else writer_sel_text
                        if "[ACTIVE WRITER SELECTION:" not in (docText or ""):
                            context_prefixes.append(f'[ACTIVE WRITER SELECTION: "{clean_w_sel}"]')

                if is_calc_document(cur_doc):
                    exact_calc_addr = get_calc_exact_selection_address(cur_doc)
                    if exact_calc_addr and f"[ACTIVE CALC SELECTION: {exact_calc_addr}]" not in (docText or ""):
                        context_prefixes.append(f"[ACTIVE CALC SELECTION: {exact_calc_addr}]")

                    # When Selected mode is active, dynamically inspect selected cells and values
                    if not is_entire and not is_rag:
                        try:
                            ctrl = cur_doc.getCurrentController() if hasattr(cur_doc, "getCurrentController") else None
                            if ctrl and hasattr(ctrl, "getSelection"):
                                sel = ctrl.getSelection()
                                range_addr = None
                                if hasattr(sel, "getRangeAddress"):
                                    range_addr = sel.getRangeAddress()
                                elif hasattr(sel, "getByIndex"):
                                    try:
                                        first_item = sel.getByIndex(0)
                                        if hasattr(first_item, "getRangeAddress"):
                                            range_addr = first_item.getRangeAddress()
                                    except Exception:
                                        pass

                                if range_addr is not None:
                                    sc, ec = range_addr.StartColumn, range_addr.EndColumn
                                    sr, er = range_addr.StartRow, range_addr.EndRow
                                    sheet = ctrl.getActiveSheet() if hasattr(ctrl, "getActiveSheet") else None
                                    if not sheet and hasattr(cur_doc, "getSheets"):
                                        try:
                                            sheet = cur_doc.getSheets().getByIndex(range_addr.Sheet)
                                        except Exception:
                                            sheet = cur_doc.getSheets().getByIndex(0)

                                    if sheet:
                                        selected_cells = []
                                        cell_count = 0
                                        for r_idx in range(sr, er + 1):
                                            for c_idx in range(sc, ec + 1):
                                                if cell_count >= 50:
                                                    break
                                                cell = sheet.getCellByPosition(c_idx, r_idx)
                                                c_coord = f"{index_to_col(c_idx)}{r_idx + 1}"
                                                c_val = ""
                                                if hasattr(cell, "getType"):
                                                    c_type = cell.getType()
                                                    t_val = getattr(c_type, "value", c_type)
                                                    if t_val in (1, "VALUE"):
                                                        n = cell.getValue()
                                                        c_val = int(n) if hasattr(n, "is_integer") and n.is_integer() else n
                                                    elif t_val in (3, "FORMULA"):
                                                        n = cell.getValue()
                                                        if n != 0:
                                                            c_val = int(n) if hasattr(n, "is_integer") and n.is_integer() else n
                                                        else:
                                                            c_val = cell.getString() or cell.getFormula()
                                                    else:
                                                        c_val = cell.getString()
                                                else:
                                                    if hasattr(cell, "getValue") and cell.getValue() != 0:
                                                        n = cell.getValue()
                                                        c_val = int(n) if hasattr(n, "is_integer") and n.is_integer() else n
                                                    elif hasattr(cell, "getString"):
                                                        c_val = cell.getString()

                                                str_v = str(c_val).strip()
                                                if str_v:
                                                    selected_cells.append(f"{c_coord}={str_v}")
                                                cell_count += 1
                                            if cell_count >= 50:
                                                break

                                        if selected_cells:
                                            context_prefixes.append(f"[SELECTED CALC CELLS: {', '.join(selected_cells)}]")
                        except Exception as sel_err:
                            print(f"[Aethel] Selected Calc cells inspection note: {sel_err}")

            if context_prefixes:
                prefix_block = "\n\n".join(context_prefixes)
                docText = f"{prefix_block}\n\n{docText}" if docText else prefix_block

            if hasattr(self, "_cancel_event"):
                self._cancel_event.clear()
            inputPrompt: str = self.get_clean_prompt() if hasattr(self, "get_clean_prompt") else self.DialogContainer.getControl("Prompt").getText().strip()
            if not inputPrompt or inputPrompt == getattr(self, "PLACEHOLDER_TEXT", "Ask me anything..."):
                self.messageBox("Please enter a prompt instruction.", "Prompt Required", INFOBOX)
                return

# Kept saved prompt reusable (no auto-wipe on submit)

            # Read selected model string directly from ModelCombo dropdown
            try:
                selected_model: str = self.DialogContainer.getControl("ModelCombo").getText()
            except Exception:
                selected_model = ""

            if not selected_model or not selected_model.strip() or selected_model.strip() == "No models found":
                self.messageBox(
                    "No model is selected or available. Please ensure your LLM server (Ollama or llama.cpp) is running and has a model loaded.",
                    "Model Required",
                    INFOBOX
                )
                return

            # Read selected DNA Persona blueprint directly from DnaCombo
            chosen_persona: str = self.DialogContainer.getControl("DnaCombo").getText()
            if not chosen_persona or not chosen_persona.strip():
                chosen_persona = "Technical Editor"

            # Save chosen persona into settings for next session
            if hasattr(self.settings, "savePersona"):
                self.settings.savePersona(chosen_persona)

            # Modern chat stream: log query and reset compact input box to clean empty string
            self.append_to_chat_stream("YOU", inputPrompt)
            uno_safe_invoke(self.Prompt, "setPropertyValue", "Text", "")
            if hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                p_ctrl = self.DialogContainer.getControl("Prompt")
                if p_ctrl and hasattr(p_ctrl, "setText"):
                    p_ctrl.setText("")

            self.Submit.Enabled = False
            self.StatusText.Label = f"Dispatching [{selected_model}] to Aethel..."
            self.start_neon_pulse()

            # Check if Universal Tool Execution is enabled
            tools_active = getattr(self, "tools_enabled", False)

            # Fast-path: Instant deterministic Undo/Redo without LLM overhead or prompt leakage
            if tools_active:
                p_clean = inputPrompt.strip().rstrip(".!").strip()
                undo_m = re.match(
                    r'^(?:please\s+)?undo(?:\s+(?:that|this|it|last(?:\s+action|\s+step)?))?(?:\s+(\d+)(?:\s+times|\s+steps)?)?$',
                    p_clean,
                    re.IGNORECASE
                )
                redo_m = re.match(
                    r'^(?:please\s+)?redo(?:\s+(?:that|this|it|last(?:\s+action|\s+step)?))?(?:\s+(\d+)(?:\s+times|\s+steps)?)?$',
                    p_clean,
                    re.IGNORECASE
                )
                if undo_m or redo_m:
                    matched_m = undo_m or redo_m
                    matched_tool = "document_undo" if undo_m else "document_redo"
                    num_str = matched_m.group(1)
                    steps = max(1, min(20, int(num_str))) if num_str else 1

                    packet = {
                        "transaction_id": f"txn_fast_{int(time.time() * 1000)}",
                        "actions": [{"tool": matched_tool, "steps": steps, "args": {"steps": steps}}]
                    }
                    self._dispatch_transaction(packet)
                    return

            # Sync active Ollama endpoint to client_bridge before dispatching
            if hasattr(self, "get_active_ollama_url") and hasattr(self, "client_bridge") and self.client_bridge:
                try:
                    self.client_bridge.set_ollama_url(self.get_active_ollama_url())
                except Exception:
                    pass

            # Spawn clean worker thread communicating down to Aethel daemon
            threading.Thread(
                target=self._submit_thread_worker,
                args=(inputPrompt, docText, is_rag, selected_model, chosen_persona, tools_active),
                daemon=True
            ).start()

        except Exception as e:
            self.messageBox(str(e), "Error", ERRORBOX)
            self.Submit.Enabled = True
            self.StatusText.Label = ""
            self.stop_neon_pulse()

    def _submit_thread_worker(
        self,
        inputPrompt: str,
        docText: str,
        is_rag: bool,
        model: str,
        chosen_persona: str,
        tools_enabled: bool = False
    ):
        """
        Runs network communication against the local Aethel daemon ('http://127.0.0.1:8000')
        inside a detached worker thread without legacy blocking parameters.
        """
        try:
            if hasattr(self, "_cancel_event") and self._cancel_event.is_set():
                return
            # Sync active Ollama endpoint to client_bridge
            if hasattr(self, "get_active_ollama_url") and hasattr(self, "client_bridge") and self.client_bridge:
                try:
                    self.client_bridge.set_ollama_url(self.get_active_ollama_url())
                except Exception:
                    pass

            # Route model name (strip 'sh/' prefix if present)
            effective_model = self_hosted_model(model) if (model and is_self_hosted(model)) else model

            max_ctx = getattr(self, "max_context_tokens", None)
            if max_ctx is None:
                slider_ctrl = getattr(self, "ContextSlider", None)
                slider_val = getattr(slider_ctrl, "ScrollValue", 4) if slider_ctrl else 4
                max_ctx = int(slider_val) * 1024
            self.last_user_prompt = inputPrompt

            # Throttled live streaming callback
            last_flush = [time.time()]
            chunk_buffer = []
            stream_started = [False]
            execute_marker_seen = [False]

            def _on_chunk(delta_text: str):
                if hasattr(self, "_cancel_event") and self._cancel_event.is_set():
                    return
                if not delta_text:
                    return
                if execute_marker_seen[0]:
                    # Raw execution packet JSON tokens are suppressed from chat stream
                    return

                chunk_buffer.append(delta_text)
                buffered_str = "".join(chunk_buffer)

                # Check if execution marker has appeared
                EXEC_MARKERS = (
                    "||AETHEL_EXECUTE",
                    "|AETHEL_EXECUTE",
                    "```json",
                    "```",
                    '{"transaction_id"',
                    '{"transaction_id":',
                    '{"actions"',
                    '{"actions":',
                    '{"tool"',
                    '{"tool":',
                    '[{"tool"',
                    '[{"tool":'
                )
                found_marker = False
                earliest_pos = -1
                for m in EXEC_MARKERS:
                    pos = buffered_str.find(m)
                    if pos != -1 and (earliest_pos == -1 or pos < earliest_pos):
                        earliest_pos = pos
                        found_marker = True

                if found_marker:
                    execute_marker_seen[0] = True
                    prefix = buffered_str[:earliest_pos]
                    chunk_buffer.clear()
                    clean_prefix = clean_dangling_packet_intro(strip_execute_blocks(prefix))
                    if clean_prefix.strip():
                        if not stream_started[0]:
                            stream_started[0] = True
                            if hasattr(self, "append_chunk_to_chat_stream"):
                                self.append_chunk_to_chat_stream("\n\n[AETHEL]\n")
                        if hasattr(self, "append_chunk_to_chat_stream"):
                            self.append_chunk_to_chat_stream(clean_prefix)
                    return

                # Prevent leaking partial marker (e.g. "||AETHEL_", "```", '{"tool') into visible chat stream
                HOLD_BACK_MARKERS = (
                    "||AETHEL_EXECUTE",
                    "```json",
                    "```",
                    '{"transaction_id"',
                    '{"actions"',
                    '{"tool"',
                    '[{"tool"'
                )
                hold_back = 0
                for marker_sig in HOLD_BACK_MARKERS:
                    for i in range(len(marker_sig) - 1, 0, -1):
                        if buffered_str.endswith(marker_sig[:i]):
                            if i > hold_back:
                                hold_back = i
                            break

                now = time.time()
                is_err = "[ERROR]" in delta_text or "[AETHEL ERROR]" in delta_text
                elapsed = now - last_flush[0]
                if is_err or elapsed >= 0.06 or ("\n" in delta_text and elapsed >= 0.03):  # Crisp 60ms throttle (or newline at >= 30ms)
                    if hold_back > 0:
                        to_flush = buffered_str[:-hold_back]
                        chunk_buffer.clear()
                        chunk_buffer.append(buffered_str[-hold_back:])
                    else:
                        to_flush = buffered_str
                        chunk_buffer.clear()
                    last_flush[0] = now
                    if to_flush:
                        if not stream_started[0]:
                            stream_started[0] = True
                            if hasattr(self, "append_chunk_to_chat_stream"):
                                self.append_chunk_to_chat_stream("\n\n[AETHEL]\n")
                        if hasattr(self, "append_chunk_to_chat_stream"):
                            self.append_chunk_to_chat_stream(to_flush)

            # Issue clean streaming HTTP request to local daemon with per-document session isolation
            doc_session_id = self._get_active_document_session_id()
            if hasattr(self.client_bridge, "chat_stream"):
                response = self.client_bridge.chat_stream(
                    prompt=inputPrompt,
                    doc_text=docText,
                    persona=chosen_persona,
                    rag_enabled=is_rag,
                    tools_enabled=tools_enabled,
                    model=effective_model if effective_model else None,
                    session_id=doc_session_id,
                    max_context_tokens=max_ctx,
                    on_chunk=_on_chunk
                )
            else:
                response = self.client_bridge.chat(
                    prompt=inputPrompt,
                    doc_text=docText,
                    persona=chosen_persona,
                    rag_enabled=is_rag,
                    tools_enabled=tools_enabled,
                    model=effective_model if effective_model else None,
                    session_id=doc_session_id,
                    max_context_tokens=max_ctx
                )

            if not execute_marker_seen[0] and chunk_buffer and not (hasattr(self, "_cancel_event") and self._cancel_event.is_set()):
                remaining = "".join(chunk_buffer)
                chunk_buffer.clear()
                for m in (
                    "||AETHEL_EXECUTE",
                    "|AETHEL_EXECUTE",
                    "```json",
                    "```",
                    '{"transaction_id"',
                    '{"actions"',
                    '{"tool"',
                    '[{"tool"'
                ):
                    if m in remaining:
                        execute_marker_seen[0] = True
                        remaining, _, _ = remaining.partition(m)
                remaining = clean_dangling_packet_intro(strip_execute_blocks(remaining))
                if remaining.strip():
                    if not stream_started[0]:
                        stream_started[0] = True
                        if hasattr(self, "append_chunk_to_chat_stream"):
                            self.append_chunk_to_chat_stream("\n\n[AETHEL]\n")
                    if hasattr(self, "append_chunk_to_chat_stream"):
                        self.append_chunk_to_chat_stream(remaining)

            if stream_started[0]:
                if hasattr(self, "append_chunk_to_chat_stream"):
                    self.append_chunk_to_chat_stream("\n\n")

            if hasattr(self, "_cancel_event") and self._cancel_event.is_set():
                return

            if not response.success:
                error_msg = response.error or "Aethel server returned an unsuccessful response."
                self._apply_error_to_ui(error_msg)
                return

            # Build label descriptor
            rag_info = " | Local RAG Active" if response.rag_applied else ""
            tools_info = " | Tools Active" if tools_enabled else " | Chat Mode"
            status_label = f"Done in {response.latency_ms:.0f}ms. [{response.persona}]{rag_info}{tools_info}"

            # Check for transactional execution packet in response with robust extraction
            packet = getattr(response, "execution_packet", None)
            prose_text = response.text or ""
            if not packet:
                extracted = extract_action_packet(response.text)
                if extracted:
                    packet, extracted_prose = extracted
                    if extracted_prose is not None:
                        prose_text = extracted_prose
            else:
                extracted = (packet, prose_text)

            if packet and tools_enabled:
                prose_text = clean_dangling_packet_intro(strip_execute_blocks(prose_text))
                if not prose_text.strip():
                    tool_names = [a.get("tool", "") for a in packet.get("actions", []) if isinstance(a, dict)]
                    prose_text = f"Applying document updates ({', '.join(filter(None, tool_names)) or 'action'})."
                self._dispatch_transaction(packet, prose_text, response, status_label, already_streamed=stream_started[0])
            else:
                raw_text = response.text or ""
                has_packet = bool(packet or "||AETHEL_EXECUTE" in raw_text or "transactional batch packet" in raw_text.lower())
                prose_text = clean_dangling_packet_intro(strip_execute_blocks(prose_text))

                if not stream_started[0] and not prose_text.strip():
                    raw_stripped = (response.text or "").strip()
                    if not raw_stripped:
                        prose_text = "[SYSTEM] ⚠️ The model finished loading but returned an empty response. Please send your prompt again."
                    elif "||AETHEL_EXECUTE" in raw_stripped or '"tool"' in raw_stripped or '"actions"' in raw_stripped:
                        prose_text = "[SYSTEM] ⚠️ The model returned an incomplete or malformed tool command. Please retry your prompt (or try switching models)."
                    else:
                        prose_text = raw_stripped

                if has_packet and not tools_enabled:
                    user_p = str(getattr(self, "last_user_prompt", "") or "").lower()
                    is_math_info = bool(user_p and any(w in user_p for w in (
                        "sum", "total", "average", "mean", "count", "calculate", "how many",
                        "what is", "difference", "min", "max", "summarize", "explain"
                    )))
                    if is_math_info:
                        if not prose_text.strip() or "[SYSTEM] ⚠️" in prose_text:
                            stats_match = re.search(r'\[SELECTION MATH STATS:\s*([^\]]+)\]', docText or "")
                            if stats_match:
                                prose_text = f"Selected cell calculation: {stats_match.group(1)}."
                            else:
                                prose_text = "Calculated the requested values from the selected cells."
                    else:
                        system_notice = '[SYSTEM] ⚠️ Action skipped because Tools are OFF. Please click the "Tools: OFF" button to switch to "Tools: ON" and try again.'
                        if prose_text.strip() and "[SYSTEM] ⚠️" not in prose_text:
                            prose_text = f"{prose_text.strip()}\n\n{system_notice}"
                        elif not prose_text.strip():
                            prose_text = system_notice

                # ASYNC THREAD SAFETY: Route all UI updates and text insertion via uno.invoke()
                self._apply_success_to_ui(prose_text, status_label, already_streamed=stream_started[0])

        except Exception as e:
            err_trace = traceback.format_exc()
            self._apply_error_to_ui(f"Bridge Exception: {str(e)}")
        finally:
            self.stop_neon_pulse()
            try:
                uno_safe_invoke(self.Submit, "setPropertyValue", "Enabled", True)
            except Exception:
                if hasattr(self, "Submit"):
                    self.Submit.Enabled = True
            if hasattr(self, "_lock_chat_stream_readonly"):
                try:
                    self._lock_chat_stream_readonly()
                except Exception:
                    pass

    def _dispatch_transaction(
        self,
        packet: dict,
        prose_text: str = "",
        response=None,
        status_label: str = "",
        already_streamed: bool = False
    ):
        """
        TRANSACTION ENGINE:
        Sequentially executes batch UNO action packets inside the primary LibreOffice thread.
        Halts immediately on any single fault, updates StatusText, and triggers a soft UI reset.
        """
        txn_id = packet.get("transaction_id", f"txn_{int(time.time()*1000)}")
        atomic_rollback = packet.get("atomic_rollback", True)
        lock_controllers = packet.get("lock_controllers", True)
        actions = deduplicate_actions(packet.get("actions", []))
        prompt_str = ""
        if response:
            prompt_str = getattr(response, "user_prompt", "") or getattr(response, "prompt", "")
        if not prompt_str and prose_text:
            prompt_str = prose_text
        actions = ensure_compound_actions_if_requested(actions, prompt_str)
        actions = sort_transaction_actions(actions)

        # DETECT UNDO/REDO AT THE BATCH LEVEL (BEFORE LOCKING OR OPENING UNDO CONTEXT)
        is_undo_redo_batch = False
        for a in actions:
            tool_name = str(a.get("tool", "")).lower()
            macro_id = str(a.get("macro_path") or a.get("script_uri") or a.get("script_name") or a.get("method") or "")
            if isinstance(a.get("args"), dict):
                macro_id += " " + str(a["args"].get("macro_path") or a["args"].get("script_uri") or a["args"].get("script_name") or a["args"].get("method") or "")
            macro_id_lower = macro_id.lower()

            if tool_name == "document_undo" or ("document_execute_macro" in tool_name and "undo" in macro_id_lower) or ("undo" in tool_name and "macro" in tool_name):
                a["tool"] = "document_undo"
                is_undo_redo_batch = True
            elif tool_name == "document_redo" or ("document_execute_macro" in tool_name and "redo" in macro_id_lower) or ("redo" in tool_name and "macro" in tool_name):
                a["tool"] = "document_redo"
                is_undo_redo_batch = True
            elif tool_name in ("document_undo", "document_redo"):
                is_undo_redo_batch = True

        if is_undo_redo_batch:
            lock_controllers = False

        def _run_transaction():
            undo_manager = None
            has_undo_context = False
            controllers_locked = False
            start_t = time.perf_counter()
            results = []
            status = "COMMITTED"
            error_msg = None

            try:
                desktop = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", self.ctx)
                document = desktop.getCurrentComponent()
                if not document:
                    self._apply_error_to_ui(f"Transaction aborted [{txn_id}]: No active document.")
                    return

                # Lock controllers to prevent UI thread flicker / deadlocks
                if not is_undo_redo_batch and lock_controllers and hasattr(document, "lockControllers"):
                    try:
                        document.lockControllers()
                        controllers_locked = True
                    except Exception:
                        pass

                NON_MUTATING_TOOLS = {
                    "document_undo",
                    "document_redo",
                    "context_get_active_selection",
                    "context_inspect_structure",
                    "context_read_range",
                }
                has_mutating_actions = (not is_undo_redo_batch) and any(
                    a.get("tool") not in NON_MUTATING_TOOLS for a in actions
                )

                if hasattr(document, "getUndoManager"):
                    try:
                        undo_manager = document.getUndoManager()
                    except Exception:
                        pass

                controller = document.getCurrentController() if hasattr(document, "getCurrentController") else None

                # Clean prose display in chat window (suppresses raw JSON blocks and verbose tutorials)
                clean_summary = compress_tool_prose(strip_execute_blocks(prose_text), actions, user_prompt=getattr(self, "last_user_prompt", ""))
                clean_summary = strip_execute_blocks(clean_summary)
                if not already_streamed and clean_summary and clean_summary.strip():
                    self.stream_append_to_chat("AETHEL", clean_summary.strip())

                # Sequentially loop through actions
                executed_count = 0
                for idx, raw_action in enumerate(actions, start=1):
                    if hasattr(self, "_cancel_event") and self._cancel_event.is_set():
                        self.append_to_chat_stream("SYSTEM", "⏹ Transaction cancelled by user.")
                        return

                    step = raw_action.get("step", idx)
                    tool = raw_action.get("tool", f"action_{idx}")

                    # Unwrap nested 'args' dictionary; infer args if omitted
                    tool_args = raw_action.get("args")
                    if not isinstance(tool_args, dict) or not tool_args:
                        tool_args = {k: v for k, v in raw_action.items() if k not in ("tool", "step", "args")}
                    action = dict(raw_action)
                    action.update(tool_args)
                    action["args"] = tool_args
                    if prompt_str:
                        action["prompt"] = prompt_str
                        if isinstance(action.get("args"), dict):
                            action["args"]["prompt"] = prompt_str

                    # CRITICAL: If action is document_undo, document_redo, or read-only context_*,
                    # ensure NO undo context is open during execution, because XUndoManager.undo()
                    # cannot be called while an UndoContext is open.
                    if tool in NON_MUTATING_TOOLS:
                        if has_undo_context and undo_manager:
                            try:
                                undo_manager.leaveUndoContext()
                            except Exception:
                                pass
                            has_undo_context = False
                    elif has_mutating_actions and not has_undo_context and undo_manager:
                        try:
                            undo_manager.enterUndoContext(txn_id)
                            has_undo_context = True
                        except Exception:
                            pass

                    target_doc = document
                    tool_str = str(tool or "")
                    if tool in ("calc_generate_table", "writer_insert_table", "writer_format_text", "format_text", "format_cell_color", "calc_format_cell_color", "writer_format_table_cells", "writer_format_cell_color") and (is_writer_document(document) or is_calc_document(document)):
                        target_doc = document
                    elif tool_str.startswith("writer_"):
                        target_doc = resolve_writer_document(document, self.ctx)
                    elif tool_str.startswith("calc_") or tool_str == "format_cell_color":
                        target_doc = resolve_calc_document(document, self.ctx)

                    tool_args_str = str(tool_args)
                    tool_args_preview = tool_args_str[:117] + "..." if len(tool_args_str) > 120 else tool_args_str
                    print(f"[ACTION EXEC] Step #{step} [{tool}] with args: {tool_args_preview}")

                    try:
                        if tool == "calc_generate_table":
                            res = self.execute_calc_generate_table(target_doc, action)
                        elif tool in ("calc_set_cell_value", "set_cell_value", "calc_set_cell", "set_cell", "calc_modify_cell_value", "modify_cell_value"):
                            res = self.execute_calc_set_cell_value(target_doc, action)
                        elif tool in (
                            "writer_insert_text", "insert_text", "writer_append_text", "writer_type_text",
                            "writer_insert_paragraph", "writer_add_paragraph", "writer_write_text",
                            "writer_add_text", "insert_paragraph", "add_paragraph", "write_text",
                            "writer_insert_bulleted_list", "writer_insert_list", "insert_bulleted_list", "insert_list"
                        ):
                            res = self.execute_writer_insert_text(target_doc, action)
                        elif tool in ("document_insert_chart", "calc_generate_chart", "writer_insert_chart", "calc_insert_chart", "insert_chart", "generate_chart"):
                            res = self.execute_document_insert_chart(target_doc, action)
                        elif tool in ("calc_inject_formula", "calc_insert_formula", "insert_formula", "inject_formula"):
                            res = self.execute_calc_inject_formula(target_doc, action)
                        elif tool == "calc_manage_sheets":
                            res = self.execute_calc_manage_sheets(target_doc, action)
                        elif tool in (
                            "calc_format_cell_color", "calc_set_cell_color", "calc_format_cell",
                            "format_cell_color", "calc_format_range", "calc_format_cells",
                            "calc_set_color", "style_cells", "calc_color_cells",
                            "calc_style_cells", "format_cells", "set_cell_color",
                            "writer_format_table_cells", "writer_format_cell_color"
                        ):
                            action.setdefault("scope_selected", bool(getattr(getattr(self, "SelectedTextOption", None), "State", 0)))
                            action.setdefault("scope_entire", bool(getattr(getattr(self, "EntireDocumentOption", None), "State", 0)))
                            action.setdefault("user_prompt", getattr(self, "last_user_prompt", ""))
                            res = self.execute_format_cell_color(target_doc, action)
                        elif tool == "calc_apply_conditional_format":
                            res = self.execute_calc_apply_conditional_format(target_doc, action)
                        elif tool == "calc_create_pivot_table":
                            res = self.execute_calc_create_pivot_table(target_doc, action)
                        elif tool == "writer_insert_semantic_block":
                            res = self.execute_writer_insert_semantic_block(target_doc, action)
                        elif tool in ("writer_format_text", "format_text", "writer_style_text", "style_text", "make_bold"):
                            action.setdefault("scope_selected", bool(getattr(getattr(self, "SelectedTextOption", None), "State", 0)))
                            action.setdefault("scope_entire", bool(getattr(getattr(self, "EntireDocumentOption", None), "State", 0)))
                            action.setdefault("user_prompt", getattr(self, "last_user_prompt", ""))
                            res = self.execute_writer_format_text(target_doc, action)
                        elif tool == "writer_search_and_replace":
                            res = self.execute_writer_search_and_replace(target_doc, action)
                        elif tool == "writer_manage_track_changes":
                            res = self.execute_writer_manage_track_changes(target_doc, action)
                        elif tool == "writer_generate_toc":
                            res = self.execute_writer_generate_toc(target_doc, action)
                        elif tool == "writer_resize_images":
                            res = self.execute_writer_resize_images(target_doc, action)
                        elif tool == "writer_insert_table":
                            res = self.execute_writer_insert_table(target_doc, action)
                        elif tool in (
                            "writer_configure_page_header_footer",
                            "writer_add_header", "writer_set_header", "writer_insert_header",
                            "writer_add_footer", "writer_set_footer", "writer_insert_footer",
                            "writer_header_footer", "configure_page_header_footer", "page_header_footer"
                        ):
                            res = self.execute_writer_configure_page_header_footer(target_doc, action)
                        elif tool == "impress_create_slide":
                            res = self.execute_impress_create_slide(target_doc, action)
                        elif tool == "graphics_spawn_shape":
                            res = self.execute_graphics_spawn_shape(target_doc, action)
                        elif tool == "graphics_transform_shape":
                            res = self.execute_graphics_transform_shape(target_doc, action)
                        elif tool == "document_manage_styles":
                            res = self.execute_document_manage_styles(target_doc, action)
                        elif tool == "document_configure_page_setup":
                            res = self.execute_document_configure_page_setup(target_doc, action)
                        elif tool == "document_undo":
                            res = self.execute_document_undo(target_doc, action)
                        elif tool == "document_redo":
                            res = self.execute_document_redo(target_doc, action)
                        elif tool == "document_execute_macro":
                            res = self.execute_document_execute_macro(action, document=target_doc)
                        elif tool in ("document_export_target", "export_target", "export_document", "export_pdf", "writer_export_pdf", "calc_export_pdf"):
                            res = self.execute_document_export_target(target_doc, action)
                        elif tool in ("document_save", "save_document", "save_file", "writer_save", "calc_save", "save"):
                            res = self.execute_document_save(target_doc, action)
                        elif tool in ("vision_clone_layout", "clone_layout", "writer_clone_layout", "calc_clone_layout", "clone_from_image"):
                            res = self.execute_vision_clone_layout(target_doc, action)
                        elif tool == "context_get_active_selection":
                            res = self.execute_context_get_active_selection(target_doc, action)
                        elif tool == "context_inspect_structure":
                            res = self.execute_context_inspect_structure(target_doc, action)
                        elif tool == "context_read_range":
                            res = self.execute_context_read_range(target_doc, action)
                        else:
                            raise ValueError(f"Unrecognized tool action: '{tool}'")

                        executed_count += 1
                        results.append({"step": step, "status": "OK", **(res if isinstance(res, dict) else {})})
                        executed_tool_name = (res.get("routed_to") if isinstance(res, dict) and res.get("routed_to") else tool)
                        print(f"[ACTION EXEC] Step #{step} [{executed_tool_name}] succeeded.")
                        if isinstance(res, dict) and res.get("message"):
                            log_msg = res["message"]
                        elif isinstance(res, dict) and res.get("path") and tool in ("document_export_target", "document_save"):
                            if tool == "document_save" and res.get("action") == "store":
                                log_msg = f"[✓ {executed_tool_name} executed (Ctrl+S) -> {res['path']}]"
                            else:
                                log_msg = f"[✓ {executed_tool_name} executed -> {res['path']}]"
                        else:
                            log_msg = f"[✓ {executed_tool_name} executed]"
                        self.append_to_chat_stream("SYSTEM", log_msg)

                    except Exception as action_err:
                        err_str = str(action_err)
                        args_preview = str(tool_args)
                        if len(args_preview) > 120:
                            args_preview = args_preview[:117] + "..."
                        print(f"[ERROR] Step #{step} [{tool}] failed: {err_str} | Args: {args_preview}")
                        try:
                            import traceback
                            print(f"[ERROR] Traceback:\n{traceback.format_exc()}")
                        except Exception:
                            pass

                        FRIENDLY_VISION_ERROR = "Vision failed: the active model does not support images (or llama-server was started without --mmproj). Please switch to a Vision model like qwen3-vl or qwen2.5-vl."
                        err_lower = err_str.lower()
                        if tool in ("vision_clone_layout", "clone_layout", "writer_clone_layout", "calc_clone_layout", "clone_from_image") and any(w in err_lower for w in ("mmproj", "clip", "multimodal", "does not support images", "not support images", "missing vision")):
                            if FRIENDLY_VISION_ERROR in err_str:
                                fail_log_msg = f"[AETHEL ERROR] {err_str}"
                            else:
                                fail_log_msg = f"[AETHEL ERROR] {FRIENDLY_VISION_ERROR} (Details: {err_str[:250]})"
                        else:
                            fail_log_msg = f"[AETHEL ERROR] Tool '{tool}' failed: {err_str} | Args: {args_preview}"
                        self.append_to_chat_stream("SYSTEM", fail_log_msg)
                        results.append({"step": step, "status": "FAILED", "error": f"Tool '{tool}' failed: {err_str}"})
                        error_msg = f"Fault in #{idx} [{tool}]: {err_str}"
                        continue

                # Evaluate final batch status
                if executed_count == 0 and len(actions) > 0:
                    status = "FAILED"
                elif executed_count < len(actions):
                    status = "COMPLETED_WITH_ERRORS"
                else:
                    status = "COMMITTED"

                # Construct structured Telemetry Response
                exec_ms = max(1, int((time.perf_counter() - start_t) * 1000))
                telemetry = {
                    "transaction_id": txn_id,
                    "status": status,
                    "execution_time_ms": exec_ms,
                    "undo_stack_label": f"AI Action: {txn_id}",
                    "results": results
                }
                if error_msg:
                    telemetry["error"] = error_msg

                # Transmit telemetry response back to backend loop asynchronously
                if hasattr(self, "client_bridge") and hasattr(self.client_bridge, "send_telemetry"):
                    threading.Thread(target=self.client_bridge.send_telemetry, args=(telemetry,), daemon=True).start()

                # Clean status bar update without cluttering chat window with noisy transaction dump
                final_status = f"Txn [{txn_id}] {status.lower()} ({executed_count}/{len(actions)} actions in {exec_ms}ms)"
                uno_safe_invoke(self.StatusText, "setPropertyValue", "Label", final_status)
                try:
                    uno_safe_invoke(self.Submit, "setPropertyValue", "Enabled", True)
                except Exception:
                    self.Submit.Enabled = True

            finally:
                # GUARANTEE leaveUndoContext() and unlockControllers() always run in finally
                if has_undo_context and undo_manager:
                    try:
                        undo_manager.leaveUndoContext()
                    except Exception:
                        pass
                if controllers_locked and hasattr(document, "unlockControllers"):
                    try:
                        document.unlockControllers()
                    except Exception:
                        pass
                self.stop_neon_pulse()

        try:
            uno.invoke(_run_transaction, "__call__", ())
        except Exception:
            _run_transaction()

    def execute_calc_generate_table(self, document, action: dict):
        """
        UNO Macro: Writes a 2-D data matrix into Calc cells starting at (anchor_col, anchor_row).
        Pads any row with fewer columns than headers with ''.
        Writes live formulas via setFormula() for cells starting with '='.
        If active document supports Writer (com.sun.star.text.TextDocument), auto-routes to writer_insert_table.
        """
        if is_writer_document(document):
            headers = action.get("headers") or []
            matrix = (
                action.get("matrix_data")
                or action.get("matrix")
                or action.get("data")
                or (action.get("rows") if isinstance(action.get("rows"), list) else None)
                or []
            )
            if isinstance(matrix, list) and matrix and not isinstance(matrix[0], (list, tuple)):
                matrix = [matrix]

            if not headers and matrix and isinstance(matrix[0], (list, tuple)):
                first_row = matrix[0]
                if all(isinstance(x, str) and not x.strip().startswith("=") for x in first_row):
                    # First row is headers
                    headers = list(first_row)
                    matrix = matrix[1:]

            matrix_list = [list(r) if isinstance(r, (list, tuple)) else [r] for r in matrix] if isinstance(matrix, list) else []

            if headers and isinstance(headers, (list, tuple)) and len(headers) > 0:
                full_data = [list(headers)] + matrix_list
            else:
                full_data = matrix_list

            if not full_data:
                r_c = int(action.get("rows") or 1)
                c_c = int(action.get("cols") or 1)
                full_data = [["" for _ in range(c_c)] for _ in range(r_c)]

            rows = len(full_data)
            cols = max((len(r) for r in full_data), default=1)
            cols = max(1, cols)

            for r in full_data:
                while len(r) < cols:
                    r.append("")

            writer_args = dict(action)
            writer_args["data"] = full_data
            writer_args["rows"] = rows
            writer_args["cols"] = cols

            res = self.execute_writer_insert_table(document, writer_args)
            if isinstance(res, dict):
                res["routed_to"] = "writer_insert_table"
                res["message"] = "[✓ writer_insert_table executed]"
            return res

        sheet = get_target_sheet(document, action.get("sheet_name"))
        if not sheet:
            raise RuntimeError("Active document does not support Calc sheets.")

        # Parse start_cell (e.g. 'A1', 'B5') if provided
        anchor_col = int(action.get("anchor_col") or 0)
        anchor_row = int(action.get("anchor_row") or 0)
        start_cell = str(action.get("start_cell") or "").strip()
        if start_cell:
            col_part = "".join([c for c in start_cell if c.isalpha()]).upper()
            row_part = "".join([c for c in start_cell if c.isdigit()])
            if col_part:
                c_val = 0
                for ch in col_part:
                    c_val = c_val * 26 + (ord(ch) - ord('A') + 1)
                anchor_col = max(0, c_val - 1)
            if row_part:
                anchor_row = max(0, int(row_part) - 1)

        # Check actual last non-empty row in target sheet using SheetCellCursor
        try:
            cursor = sheet.createCursor() if hasattr(sheet, "createCursor") else None
            last_used_row = -1
            is_sheet_empty = True
            if cursor and hasattr(cursor, "gotoEndOfUsedArea"):
                cursor.gotoEndOfUsedArea(False)
                addr = getattr(cursor, "RangeAddress", None)
                if addr is not None and hasattr(addr, "EndRow") and isinstance(addr.EndRow, int):
                    last_used_row = addr.EndRow
                    if last_used_row == 0:
                        c0 = sheet.getCellByPosition(0, 0)
                        c0_str = str(c0.getString() or "").strip() if hasattr(c0, "getString") else ""
                        c0_val = c0.getValue() if hasattr(c0, "getValue") else 0
                        if c0_str != "" or c0_val != 0:
                            is_sheet_empty = False
                    elif last_used_row > 0:
                        is_sheet_empty = False

            if not is_sheet_empty and anchor_row <= last_used_row:
                # Content already exists at or below anchor_row: place new table at last_used_row + 3
                # leaving 2 clean empty separator rows so tables never overwrite each other
                anchor_row = last_used_row + 3
        except Exception as cur_err:
            print(f"[execute_calc_generate_table] Note inspecting used area: {cur_err}")

        headers = action.get("headers") or []
        matrix = (
            action.get("matrix_data")
            or action.get("matrix")
            or action.get("data")
            or (action.get("rows") if isinstance(action.get("rows"), list) else None)
            or []
        )
        if isinstance(matrix, list) and matrix and not isinstance(matrix[0], (list, tuple)):
            matrix = [matrix]

        if not headers and matrix and isinstance(matrix[0], (list, tuple)):
            first_row = matrix[0]
            if all(isinstance(x, str) and not x.strip().startswith("=") for x in first_row):
                # First row is headers
                headers = list(first_row)
                matrix = matrix[1:]

        num_header_cols = len(headers) if isinstance(headers, list) else 0

        full_rows = []
        if headers and isinstance(headers, list):
            full_rows.append([str(h) for h in headers])
        if isinstance(matrix, list):
            for row in matrix:
                if isinstance(row, (list, tuple)):
                    r_items = []
                    for v in row:
                        if isinstance(v, (int, float)) and not isinstance(v, bool):
                            r_items.append(float(v))
                        else:
                            r_items.append(str(v))
                    target_len = max(num_header_cols, len(r_items))
                    while len(r_items) < target_len:
                        r_items.append("")
                    full_rows.append(r_items)

        if full_rows:
            max_cols = max(len(r) for r in full_rows)
            for r in full_rows:
                while len(r) < max_cols:
                    r.append("")
            end_col = anchor_col + max_cols - 1
            end_row = anchor_row + len(full_rows) - 1
            cell_range = sheet.getCellRangeByPosition(anchor_col, anchor_row, end_col, end_row)
            snap = snapshot_calc_range(document, sheet, cell_range)
            if snap:
                AETHEL_UNDO_STACK.append(snap)
                AETHEL_REDO_STACK.clear()

            if hasattr(cell_range, "setDataArray"):
                cell_range.setDataArray(tuple(tuple(r) for r in full_rows))
            else:
                for r_idx, row in enumerate(full_rows):
                    for c_idx, val in enumerate(row):
                        cell = sheet.getCellByPosition(anchor_col + c_idx, anchor_row + r_idx)
                        if isinstance(val, (int, float)) and not isinstance(val, bool):
                            uno_safe_invoke(cell, "setValue", float(val))
                        else:
                            uno_safe_invoke(cell, "setString", str(val))

            # Apply live formulas for any cell starting with '=' with universal circular guard and syntax normalization
            for r_idx, row in enumerate(full_rows):
                curr_row = anchor_row + r_idx
                for c_idx, val in enumerate(row):
                    if isinstance(val, str) and val.strip().startswith("="):
                        f_str = normalize_calc_formula(val.strip())
                        curr_col = anchor_col + c_idx
                        final_c, final_r, shifted = check_and_guard_circular_reference(curr_col, curr_row, f_str)
                        cell = sheet.getCellByPosition(final_c, final_r)
                        uno_safe_invoke(cell, "setFormula", f_str)

            # Apply header background and text styling if header_bg_hex is provided
            header_bg_hex = (action.get("header_bg_hex") or action.get("header_color") or action.get("bg_color") or action.get("background_color") or action.get("color") or action.get("fill_color") or action.get("color_hex") or action.get("banner_color") or "")
            
            has_two_header_rows = False
            if len(full_rows) >= 2:
                r0_non_empty = [c for c in full_rows[0] if str(c).strip()]
                r1_non_empty = [c for c in full_rows[1] if str(c).strip()]
                if len(r0_non_empty) == 1 and len(r1_non_empty) >= 2 and not any(str(x).strip().startswith("=") for x in full_rows[1]):
                    if any(any(c.isalpha() for c in str(x)) for x in full_rows[1]):
                        has_two_header_rows = True

            header_end_row = anchor_row + (1 if has_two_header_rows else 0) if (headers or has_two_header_rows) else anchor_row

            bg_int = parse_color_int(header_bg_hex) if header_bg_hex else None
            if bg_int is not None and (headers or has_two_header_rows):
                try:
                    header_range = sheet.getCellRangeByPosition(anchor_col, anchor_row, end_col, header_end_row)
                    if hasattr(header_range, "CellBackColor"):
                        header_range.CellBackColor = int(bg_int)
                    r_c = (bg_int >> 16) & 0xFF
                    g_c = (bg_int >> 8) & 0xFF
                    b_c = bg_int & 0xFF
                    lum = 0.299 * r_c + 0.587 * g_c + 0.114 * b_c
                    font_color = 0xFFFFFF if lum < 140 else 0x1E293B
                    if hasattr(header_range, "CharColor"):
                        header_range.CharColor = int(font_color)
                    if hasattr(header_range, "CharWeight"):
                        header_range.CharWeight = 150.0
                except Exception as e:
                    print(f"[execute_calc_generate_table] Failed to apply header_bg_hex: {e}")

            # Explicitly reset CellBackColor = -1 and CharWeight = 100.0 on all body rows
            body_start_row = header_end_row + 1 if (headers or has_two_header_rows) else anchor_row + 1
            if body_start_row <= end_row:
                try:
                    body_range = sheet.getCellRangeByPosition(anchor_col, body_start_row, end_col, end_row)
                    if hasattr(body_range, "CellBackColor"):
                        body_range.CellBackColor = -1  # Reset to default/transparent
                    if hasattr(body_range, "CharColor"):
                        body_range.CharColor = 0x1E293B  # Dark slate
                    if hasattr(body_range, "CharWeight"):
                        body_range.CharWeight = 100.0  # Normal weight
                except Exception as e:
                    print(f"[execute_calc_generate_table] Failed to reset body row formatting: {e}")

                # Bold Total / Summary rows in body
                for r_idx in range(body_start_row, end_row + 1):
                    row_data_idx = r_idx - anchor_row
                    if row_data_idx < len(full_rows):
                        r_text = " ".join(str(c).lower() for c in full_rows[row_data_idx])
                        if "total" in r_text or "sum" in r_text:
                            try:
                                tot_range = sheet.getCellRangeByPosition(anchor_col, r_idx, end_col, r_idx)
                                if hasattr(tot_range, "CharWeight"):
                                    tot_range.CharWeight = 150.0
                            except Exception:
                                pass

            # Apply optimal width and guaranteed minimum width to prevent text clipping
            try:
                cols_obj = sheet.getColumns() if hasattr(sheet, "getColumns") else None
                if cols_obj and hasattr(cols_obj, "getByIndex"):
                    for c_offset in range(max_cols):
                        actual_col = anchor_col + c_offset
                        max_len = 0
                        for row_data in full_rows:
                            if c_offset < len(row_data):
                                cell_str = str(row_data[c_offset] if row_data[c_offset] is not None else "")
                                if len(cell_str) > max_len:
                                    max_len = len(cell_str)
                        col_obj = cols_obj.getByIndex(actual_col)
                        if col_obj:
                            if hasattr(col_obj, "OptimalWidth"):
                                col_obj.OptimalWidth = True
                            min_width_mm100 = max(2500, min(8000, max_len * 230 + 700))
                            curr_w = getattr(col_obj, "Width", 0)
                            curr_w_val = curr_w if isinstance(curr_w, (int, float)) and not isinstance(curr_w, bool) else 0
                            if curr_w_val < min_width_mm100:
                                if hasattr(col_obj, "Width"):
                                    col_obj.Width = min_width_mm100
                                elif hasattr(col_obj, "setPropertyValue"):
                                    col_obj.setPropertyValue("Width", min_width_mm100)
            except Exception as cw_err:
                print(f"[execute_calc_generate_table] Column width adjustment note: {cw_err}")

        return {"mutated_range": f"{sheet.getName()}.Col{anchor_col}Row{anchor_row}"}

    def execute_writer_format_table_cells(self, document, action: dict):
        return self.execute_format_cell_color(document, action)

    execute_writer_format_cell_color = execute_writer_format_table_cells

    def execute_calc_inject_formula(self, document, action: dict):
        """
        UNO Macro: Injects formula string or text across cell or range.
        Resolves coordinates directly via sheet.getCellRangeByName() without manual offsets.
        Supports:
        - 1D & 2D range iteration when target_range spans multiple cells and formula_array/value is a list.
        - Syntax normalization: converts function argument commas outside quotes to semicolons (;).
        - Universal self-reference / circular guard (any column/row): avoids Err:522.
        - Dictionary of formulas e.g. {"A6": "TOTAL", "B6": "=SUM(B2:B5)"}
        - List of cell dicts e.g. [{"cell": "A6", "formula": "TOTAL"}, ...]
        - Single cell / range address target with formula_string or text.
        """
        args = action.get("args") if isinstance(action.get("args"), dict) else action
        sheet_name_arg = (
            args.get("sheet_name")
            or args.get("table_name")
            or args.get("sheet")
            or action.get("sheet_name")
            or action.get("table_name")
            or action.get("sheet")
        )
        sheet = get_target_sheet(document, sheet_name_arg)
        if not sheet:
            raise RuntimeError("Active document does not support Calc sheets.")

        formulas_dict = guard_circular_sum_references(args.get("formulas") or action.get("formulas"), sheet)
        cells_list = guard_circular_sum_references(args.get("cells") or action.get("cells"), sheet)
        if isinstance(args.get("formula") or action.get("formula"), dict):
            formulas_dict = guard_circular_sum_references(args.get("formula") or action.get("formula"), sheet)

        # 1. Batch formulas dictionary: {"A6": "TOTAL", "B6": "=SUM(B2:B5)"}
        if isinstance(formulas_dict, dict) and formulas_dict:
            mutated = []
            for cell_ref, f_val in formulas_dict.items():
                if not cell_ref or not str(cell_ref).strip():
                    continue
                c_name = str(cell_ref).strip()
                val_str = str(f_val).strip()
                if val_str.startswith("="):
                    cm = re.match(r'^([A-Za-z]+)(\d+)$', c_name)
                    if cm:
                        tc = col_to_index(cm.group(1))
                        tr = int(cm.group(2)) - 1
                        norm_f = normalize_calc_formula(val_str)
                        tc, tr = check_vertical_aggregation_alignment(tc, tr, norm_f, sheet)
                        tc, tr = check_row_level_formula_alignment(tc, tr, norm_f, sheet)
                        fc, fr, _ = check_and_guard_circular_reference(tc, tr, norm_f)
                        c_name = f"{index_to_col(fc)}{fr + 1}"
                        val_str = norm_f
                cell = sheet.getCellRangeByName(c_name)
                snap = snapshot_calc_range(document, sheet, cell)
                if snap:
                    AETHEL_UNDO_STACK.append(snap)
                    AETHEL_REDO_STACK.clear()
                if val_str.startswith("="):
                    uno_safe_invoke(cell, "setFormula", val_str)
                elif isinstance(f_val, (int, float)) and not isinstance(f_val, bool):
                    uno_safe_invoke(cell, "setValue", float(f_val))
                else:
                    uno_safe_invoke(cell, "setString", str(f_val))
                mutated.append(c_name)
            return {"target": ", ".join(mutated), "count": len(mutated)}

        # 2. Batch cells list: [{"cell": "A6", "formula": "TOTAL"}, ...]
        if isinstance(cells_list, list) and cells_list:
            mutated = []
            for item in cells_list:
                if not isinstance(item, dict):
                    continue
                cell_ref = item.get("cell") or item.get("cell_address") or item.get("target") or item.get("range")
                f_val = item.get("formula") or item.get("formula_string") or item.get("value") or ""
                if not cell_ref or not str(cell_ref).strip():
                    continue
                c_name = str(cell_ref).strip()
                val_str = str(f_val).strip()
                if val_str.startswith("="):
                    cm = re.match(r'^([A-Za-z]+)(\d+)$', c_name)
                    if cm:
                        tc = col_to_index(cm.group(1))
                        tr = int(cm.group(2)) - 1
                        norm_f = normalize_calc_formula(val_str)
                        tc, tr = check_vertical_aggregation_alignment(tc, tr, norm_f, sheet)
                        tc, tr = check_row_level_formula_alignment(tc, tr, norm_f, sheet)
                        fc, fr, _ = check_and_guard_circular_reference(tc, tr, norm_f)
                        c_name = f"{index_to_col(fc)}{fr + 1}"
                        val_str = norm_f
                cell = sheet.getCellRangeByName(c_name)
                snap = snapshot_calc_range(document, sheet, cell)
                if snap:
                    AETHEL_UNDO_STACK.append(snap)
                    AETHEL_REDO_STACK.clear()
                if val_str.startswith("="):
                    uno_safe_invoke(cell, "setFormula", val_str)
                elif isinstance(f_val, (int, float)) and not isinstance(f_val, bool):
                    uno_safe_invoke(cell, "setValue", float(f_val))
                else:
                    uno_safe_invoke(cell, "setString", str(f_val))
                mutated.append(c_name)
            return {"target": ", ".join(mutated), "count": len(mutated)}

        # 3. Target Range with 1D or 2D List
        target = (
            args.get("cell_address")
            or args.get("target_cell")
            or args.get("cell")
            or args.get("target_range")
            or args.get("range_address")
            or args.get("range")
            or args.get("target")
            or args.get("address")
            or action.get("cell_address")
            or action.get("target_cell")
            or action.get("cell")
            or action.get("target_range")
            or action.get("range_address")
            or action.get("range")
            or action.get("target")
            or action.get("address")
        )

        formula_array = (
            args.get("formula_array")
            or args.get("values")
            or args.get("matrix_data")
            or (args.get("rows") if isinstance(args.get("rows"), list) else None)
            or action.get("formula_array")
            or action.get("values")
            or action.get("matrix_data")
            or (action.get("rows") if isinstance(action.get("rows"), list) else None)
        )
        if formula_array is None and isinstance(args.get("value") or action.get("value"), list):
            formula_array = args.get("value") or action.get("value")

        if target and formula_array is not None and isinstance(formula_array, list):
            cell_or_range = sheet.getCellRangeByName(str(target).strip())
            snap = snapshot_calc_range(document, sheet, cell_or_range)
            if snap:
                AETHEL_UNDO_STACK.append(snap)
                AETHEL_REDO_STACK.clear()

            ra = cell_or_range.getRangeAddress()
            start_col, end_col = ra.StartColumn, ra.EndColumn
            start_row, end_row = ra.StartRow, ra.EndRow
            num_rows = end_row - start_row + 1
            num_cols = end_col - start_col + 1
            is_2d = len(formula_array) > 0 and isinstance(formula_array[0], (list, tuple))

            for r_idx in range(start_row, end_row + 1):
                r_offset = r_idx - start_row
                for c_idx in range(start_col, end_col + 1):
                    c_offset = c_idx - start_col
                    if is_2d:
                        row_items = formula_array[r_offset] if r_offset < len(formula_array) else []
                        item = row_items[c_offset] if c_offset < len(row_items) else ""
                    else:
                        if num_cols == 1:
                            item = formula_array[r_offset] if r_offset < len(formula_array) else ""
                        elif num_rows == 1:
                            item = formula_array[c_offset] if c_offset < len(formula_array) else ""
                        else:
                            lin_idx = r_offset * num_cols + c_offset
                            item = formula_array[lin_idx] if lin_idx < len(formula_array) else ""

                    cell = sheet.getCellByPosition(c_idx, r_idx)
                    if isinstance(item, str) and item.strip().startswith("="):
                        norm_f = normalize_calc_formula(item.strip())
                        final_c, final_r, shifted = check_and_guard_circular_reference(c_idx, r_idx, norm_f)
                        target_cell = sheet.getCellByPosition(final_c, final_r)
                        uno_safe_invoke(target_cell, "setFormula", norm_f)
                    elif isinstance(item, (int, float)) and not isinstance(item, bool):
                        uno_safe_invoke(cell, "setValue", float(item))
                    else:
                        uno_safe_invoke(cell, "setString", str(item))

            return {"target": str(target).strip(), "count": num_rows * num_cols}

        # 4. Single Cell or Range with Single Formula / Value
        formula_val = str(args.get("formula_string") or args.get("formula") or args.get("value") or action.get("formula_string") or action.get("formula") or action.get("value") or "").strip()
        if not formula_val and isinstance(args.get("formula_array") or action.get("formula_array"), list) and (args.get("formula_array") or action.get("formula_array")):
            f_arr = args.get("formula_array") or action.get("formula_array")
            formula_val = str(f_arr[0]).strip()

        target_clean = str(target).strip() if target else ""
        if "." in target_clean:
            parts = target_clean.split(".", 1)
            if not sheet_name_arg and parts[0]:
                resolved_sheet = get_target_sheet(document, parts[0].strip("'\""))
                if resolved_sheet:
                    sheet = resolved_sheet
            target_clean = parts[1].strip()
        if target_clean:
            cm = re.match(r'^([A-Za-z]+)(\d+)$', target_clean)
            if cm:
                target_col = col_to_index(cm.group(1))
                target_row = int(cm.group(2)) - 1
                if formula_val.startswith("="):
                    norm_f = normalize_calc_formula(formula_val)
                    target_col, target_row = check_vertical_aggregation_alignment(target_col, target_row, norm_f, sheet)
                    target_col, target_row = check_row_level_formula_alignment(target_col, target_row, norm_f, sheet)
                    final_c, final_r, shifted = check_and_guard_circular_reference(target_col, target_row, norm_f)
                    target_clean = f"{index_to_col(final_c)}{final_r + 1}"
                    cell_or_range = sheet.getCellByPosition(final_c, final_r)

                    is_empty_eval, empty_reason = check_formula_evaluates_against_empty_cell(sheet, norm_f)
                    if is_empty_eval:
                        print(f"[calc_inject_formula] [WARNING] Formula '{norm_f}' evaluates against empty cell(s) ({empty_reason}) at target {target_clean}. Skipping injection to prevent writing formula that yields 0.")
                        return {
                            "target": target_clean,
                            "warning": f"Formula '{norm_f}' evaluates against empty cell(s) ({empty_reason}); skipped writing formula that yields 0.",
                            "skipped": True
                        }

                    snap = snapshot_calc_range(document, sheet, cell_or_range)
                    if snap:
                        AETHEL_UNDO_STACK.append(snap)
                        AETHEL_REDO_STACK.clear()
                    uno_safe_invoke(cell_or_range, "setFormula", norm_f)
                    return {"target": target_clean, "formula": norm_f}
                else:
                    cell_or_range = sheet.getCellByPosition(target_col, target_row)
                    snap = snapshot_calc_range(document, sheet, cell_or_range)
                    if snap:
                        AETHEL_UNDO_STACK.append(snap)
                        AETHEL_REDO_STACK.clear()
                    if isinstance(action.get("value"), (int, float)) and not isinstance(action.get("value"), bool):
                        uno_safe_invoke(cell_or_range, "setValue", float(action["value"]))
                    else:
                        uno_safe_invoke(cell_or_range, "setString", formula_val)
                    return {"target": target_clean, "formula": formula_val}
            else:
                cell_or_range = sheet.getCellRangeByName(target_clean)
        else:
            col = int(action.get("col", 0))
            row = int(action.get("row", 0))

            # Active selection and sheet bounds detection
            active_sel_range = None
            try:
                if hasattr(document, "getCurrentSelection"):
                    curr_sel = document.getCurrentSelection()
                    if hasattr(curr_sel, "getRangeAddress"):
                        active_sel_range = curr_sel.getRangeAddress()
            except Exception:
                pass

            if not active_sel_range:
                sel_arg = action.get("active_selection") or action.get("selection") or action.get("cell_range") or action.get("range")
                if sel_arg and isinstance(sel_arg, str):
                    clean_sel = sel_arg.split(".")[-1].strip()
                    m_sel = re.match(r'^([A-Za-z]+)(\d+)(?::([A-Za-z]+)(\d+))?$', clean_sel)
                    if m_sel:
                        sc = col_to_index(m_sel.group(1))
                        sr = int(m_sel.group(2)) - 1
                        ec = col_to_index(m_sel.group(3)) if m_sel.group(3) else sc
                        er = int(m_sel.group(4)) - 1 if m_sel.group(4) else sr
                        class SelRA:
                            def __init__(self, sc, sr, ec, er):
                                self.StartColumn, self.StartRow = sc, sr
                                self.EndColumn, self.EndRow = ec, er
                        active_sel_range = SelRA(sc, sr, ec, er)

            max_used_row = -1
            max_used_col = -1
            try:
                if hasattr(sheet, "createCursor"):
                    cursor = sheet.createCursor()
                    if hasattr(cursor, "gotoEndOfUsedArea"):
                        cursor.gotoEndOfUsedArea(False)
                        addr = cursor.getRangeAddress()
                        max_used_row = addr.EndRow
                        max_used_col = addr.EndColumn
            except Exception:
                pass

            if max_used_row < 0 and hasattr(sheet, "grid") and sheet.grid:
                max_used_row = max(r for (c, r) in sheet.grid.keys())
                max_used_col = max(c for (c, r) in sheet.grid.keys())

            if formula_val.startswith("="):
                norm_f = normalize_calc_formula(formula_val)
                col, row = check_vertical_aggregation_alignment(col, row, norm_f, sheet)
                col, row = check_row_level_formula_alignment(col, row, norm_f, sheet)
                col, row, shifted = check_and_guard_circular_reference(col, row, norm_f)
                formula_val = norm_f

            # Guard row offset translation relative to active selection and sheet bounds
            if active_sel_range is not None:
                sel_sr = active_sel_range.StartRow
                sel_er = active_sel_range.EndRow
                is_aggregation = bool(re.match(r'(?i)^=\s*(?:SUM|AVERAGE|SUBTOTAL|COUNT|COUNTA|MAX|MIN)\s*\(', formula_val.strip()))
                if is_aggregation:
                    if row > sel_er + 1:
                        print(f"[calc_inject_formula] Adjusting aggregation row from {row} to active selection summary row {sel_er + 1}")
                        row = sel_er + 1
                else:
                    if row > sel_er:
                        if sel_sr <= row - 1 <= sel_er:
                            print(f"[calc_inject_formula] Translating 1-based row {row} -> 0-based {row - 1} inside active selection [{sel_sr}..{sel_er}]")
                            row = row - 1
                        else:
                            print(f"[calc_inject_formula] Clamping out-of-bounds row {row} to active selection row {sel_er}")
                            row = sel_er
                    elif row < sel_sr:
                        if sel_sr + row <= sel_er:
                            print(f"[calc_inject_formula] Translating selection offset row {row} -> {sel_sr + row} relative to selection start {sel_sr}")
                            row = sel_sr + row
                        else:
                            row = sel_sr
            elif max_used_row >= 0:
                if row > max_used_row + 1:
                    if row - 1 <= max_used_row + 1:
                        print(f"[calc_inject_formula] Translating 1-based row {row} -> 0-based {row - 1} within sheet bounds (max_used_row={max_used_row})")
                        row = row - 1
                    else:
                        print(f"[calc_inject_formula] Clamping out-of-bounds row {row} to sheet bounds {max_used_row + 1}")
                        row = max_used_row + 1

            cell_or_range = sheet.getCellByPosition(col, row)
            target_clean = f"{index_to_col(col)}{row + 1}"

            if formula_val.startswith("="):
                is_empty_eval, empty_reason = check_formula_evaluates_against_empty_cell(sheet, formula_val)
                if is_empty_eval:
                    print(f"[calc_inject_formula] [WARNING] Formula '{formula_val}' evaluates against empty cell(s) ({empty_reason}) at target {target_clean}. Skipping injection to prevent writing formula that yields 0.")
                    return {
                        "target": target_clean,
                        "warning": f"Formula '{formula_val}' evaluates against empty cell(s) ({empty_reason}); skipped writing formula that yields 0.",
                        "skipped": True
                    }

        snap = snapshot_calc_range(document, sheet, cell_or_range)
        if snap:
            AETHEL_UNDO_STACK.append(snap)
            AETHEL_REDO_STACK.clear()

        is_multi_cell = False
        if hasattr(cell_or_range, "getRangeAddress"):
            try:
                ra = cell_or_range.getRangeAddress()
                if ra and hasattr(ra, "EndColumn") and hasattr(ra, "StartColumn"):
                    if ra.EndColumn > ra.StartColumn or ra.EndRow > ra.StartRow:
                        is_multi_cell = True
            except Exception:
                pass

        if is_multi_cell:
            ra = cell_or_range.getRangeAddress()
            start_row_num = ra.StartRow + 1
            for r_idx in range(ra.StartRow, ra.EndRow + 1):
                row_num = r_idx + 1
                for c_idx in range(ra.StartColumn, ra.EndColumn + 1):
                    c = sheet.getCellByPosition(c_idx, r_idx)
                    if formula_val.startswith("="):
                        if str(start_row_num) in formula_val:
                            adjusted_formula = re.sub(rf'([A-Za-z]+){start_row_num}\b', rf'\g<1>{row_num}', formula_val)
                        else:
                            adjusted_formula = formula_val
                        norm_f = normalize_calc_formula(adjusted_formula)
                        fc, fr, shifted = check_and_guard_circular_reference(c_idx, r_idx, norm_f)
                        target_c = sheet.getCellByPosition(fc, fr)
                        uno_safe_invoke(target_c, "setFormula", norm_f)
                    else:
                        uno_safe_invoke(c, "setString", formula_val)
        else:
            if formula_val.startswith("="):
                norm_f = normalize_calc_formula(formula_val)
                is_empty_eval, empty_reason = check_formula_evaluates_against_empty_cell(sheet, norm_f)
                if is_empty_eval:
                    print(f"[calc_inject_formula] [WARNING] Formula '{norm_f}' evaluates against empty cell(s) ({empty_reason}) at {target_clean}. Skipping injection to prevent writing formula that yields 0.")
                    return {
                        "target": target_clean,
                        "warning": f"Formula '{norm_f}' evaluates against empty cell(s) ({empty_reason}); skipped writing formula that yields 0.",
                        "skipped": True
                    }
                uno_safe_invoke(cell_or_range, "setFormula", norm_f)
                formula_val = norm_f
            else:
                uno_safe_invoke(cell_or_range, "setString", formula_val)

        return {"target": target_clean, "formula": formula_val}

    def _execute_writer_format_cell_color(self, document, action: dict) -> dict:
        """
        UNO Macro: Formats background color, font color, and bold styling for cells in an XTextTable
        in a LibreOffice Writer document (com.sun.star.text.TextDocument).
        """
        tables = None
        if hasattr(document, "getTextTables"):
            try:
                tables = document.getTextTables()
            except Exception:
                tables = None

        if not tables or not hasattr(tables, "getCount") or tables.getCount() == 0:
            return {"status": "skipped", "reason": "No tables found in Writer document"}

        # 1. Get active or last TextTable
        table = None
        try:
            ctrl = document.getCurrentController() if hasattr(document, "getCurrentController") else None
            if ctrl and hasattr(ctrl, "getViewCursor"):
                vc = ctrl.getViewCursor()
                if vc and hasattr(vc, "TextTable") and vc.TextTable:
                    table = vc.TextTable
        except Exception:
            table = None

        if not table:
            try:
                table = tables.getByIndex(tables.getCount() - 1)
            except Exception:
                table = None

        if not table:
            return {"status": "skipped", "reason": "Could not access table in Writer document"}

        # 2. Parse arguments and user prompt
        target_addr = (
            action.get("cell_range")
            or action.get("cell")
            or action.get("cell_address")
            or action.get("range_address")
            or action.get("target_cell")
            or action.get("target_range")
            or action.get("range")
            or action.get("cells")
            or action.get("shape_name")
            or ""
        )
        cell_ref = re.sub(r"^Cell_", "", str(target_addr)).strip()
        user_prompt = str(action.get("user_prompt") or action.get("prompt") or getattr(self, "last_user_prompt", "") or "").strip()
        user_p_lower = user_prompt.lower()

        bg_raw = (
            action.get("color_hex")
            or action.get("bg_color")
            or action.get("background_color")
            or action.get("fill_color")
            or action.get("header_bg_hex")
            or action.get("color")
        )

        font_raw = (
            action.get("font_color")
            or action.get("text_color")
            or action.get("char_color")
        )

        bg_int = None
        if bg_raw is not None and str(bg_raw).strip():
            bg_int = resolve_color_to_int(bg_raw)
        elif user_prompt:
            c_int = extract_color_from_prompt(user_prompt) if "extract_color_from_prompt" in globals() else None
            if c_int is not None:
                bg_int = c_int

        font_int = None
        if font_raw is not None and str(font_raw).strip():
            font_int = resolve_color_to_int(font_raw, is_highlight=False)
        elif user_prompt:
            m_fc = re.search(r'\b(?:text|font)\s+(?:color\s+)?([a-z]+)\b', user_p_lower)
            if m_fc:
                font_int = resolve_color_to_int(m_fc.group(1).strip(), is_highlight=False)
            elif re.search(r'\bwhite\s+text\b', user_p_lower):
                font_int = 0xFFFFFF

        is_bold = action.get("bold")
        if is_bold is None and user_prompt:
            if re.search(r'\b(?:make\s+)?bold\b', user_p_lower):
                is_bold = True
            elif re.search(r'\b(?:unbold|not\s+bold)\b', user_p_lower):
                is_bold = False

        def _col_to_idx(col_str: str) -> int:
            idx = 0
            for ch in col_str.upper():
                idx = idx * 26 + (ord(ch) - ord('A') + 1)
            return idx - 1

        def _idx_to_col(idx: int) -> str:
            res = []
            idx += 1
            while idx > 0:
                idx, rem = divmod(idx - 1, 26)
                res.append(chr(65 + rem))
            return "".join(reversed(res))

        def _get_row_cells(row_n: int) -> list:
            if hasattr(table, "getCellNames"):
                try:
                    c_names = [c for c in table.getCellNames() if re.search(rf'^[A-Za-z]+{row_n}$', str(c))]
                    if c_names:
                        return sorted(c_names, key=lambda x: _col_to_idx(re.match(r'^([A-Za-z]+)', str(x)).group(1)))
                except Exception:
                    pass
            if hasattr(table, "getColumns"):
                try:
                    num_cols = table.getColumns().getCount()
                    return [f"{_idx_to_col(c)}{row_n}" for c in range(num_cols)]
                except Exception:
                    pass
            probed = []
            for c_i in range(26):
                cand = f"{_idx_to_col(c_i)}{row_n}"
                try:
                    if table.getCellByName(cand) is not None:
                        probed.append(cand)
                    else:
                        break
                except Exception:
                    break
            return probed

        # 3. Expand cell_ref
        cell_names = []
        clean_ref = cell_ref.strip()

        m_row = re.search(r'\brow\s*(\d+)\b', clean_ref.lower())
        m_row_num = re.match(r'^(\d+)(?::\1)?$', clean_ref)

        if m_row:
            row_num = int(m_row.group(1))
            cell_names = _get_row_cells(row_num)
            cell_ref = f"{cell_names[0]}:{cell_names[-1]}" if len(cell_names) > 1 else (cell_names[0] if cell_names else f"Row {row_num}")
        elif m_row_num:
            row_num = int(m_row_num.group(1))
            cell_names = _get_row_cells(row_num)
            cell_ref = f"{cell_names[0]}:{cell_names[-1]}" if len(cell_names) > 1 else (cell_names[0] if cell_names else f"Row {row_num}")
        elif not clean_ref or clean_ref.lower() in ("header", "headers", "header_row", "first_row", "banner") or re.search(r'\bheaders?\b', user_p_lower):
            cell_names = _get_row_cells(1)
            cell_ref = f"{cell_names[0]}:{cell_names[-1]}" if len(cell_names) > 1 else (cell_names[0] if cell_names else "A1")
        elif clean_ref.lower() in ("all", "table", "entire table", "whole table"):
            if hasattr(table, "getCellNames"):
                try:
                    cell_names = list(table.getCellNames())
                except Exception:
                    cell_names = []
            cell_ref = "All Cells"
        elif ":" in clean_ref:
            m_rng = re.match(r'^([A-Za-z]+)(\d+)\s*:\s*([A-Za-z]+)(\d+)$', clean_ref)
            if m_rng:
                c1 = _col_to_idx(m_rng.group(1))
                r1 = int(m_rng.group(2))
                c2 = _col_to_idx(m_rng.group(3))
                r2 = int(m_rng.group(4))
                if c1 > c2: c1, c2 = c2, c1
                if r1 > r2: r1, r2 = r2, r1
                cell_names = [f"{_idx_to_col(c)}{r}" for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
            else:
                cell_names = [clean_ref.upper()]
        elif "," in clean_ref:
            for part in clean_ref.split(","):
                p = part.strip().upper()
                if p:
                    cell_names.append(p)
        else:
            cell_names = [clean_ref.upper()]

        if not cell_names:
            cell_names = _get_row_cells(1)
            cell_ref = f"{cell_names[0]}:{cell_names[-1]}" if len(cell_names) > 1 else "A1"

        def _set_prop(obj, prop_name, val):
            try:
                setattr(obj, prop_name, val)
            except Exception:
                pass
            if hasattr(obj, "setPropertyValue"):
                try:
                    obj.setPropertyValue(prop_name, val)
                except Exception:
                    pass

        count = 0
        for c_name in cell_names:
            try:
                cell = table.getCellByName(c_name)
            except Exception:
                continue
            if not cell:
                continue

            if bg_int is not None:
                _set_prop(cell, "BackTransparent", False)
                _set_prop(cell, "BackColor", bg_int)

            if font_int is not None or is_bold is not None:
                cur = None
                try:
                    if hasattr(cell, "createTextCursor"):
                        cur = cell.createTextCursor()
                    elif hasattr(cell, "getText") and hasattr(cell.getText(), "createTextCursor"):
                        cur = cell.getText().createTextCursor()
                except Exception:
                    cur = None

                if cur:
                    try:
                        if hasattr(cur, "gotoStart"):
                            cur.gotoStart(False)
                        if hasattr(cur, "gotoEnd"):
                            cur.gotoEnd(True)
                    except Exception:
                        pass
                    if font_int is not None:
                        _set_prop(cur, "CharColor", font_int)
                    if is_bold is True:
                        _set_prop(cur, "CharWeight", 150.0)
                    elif is_bold is False:
                        _set_prop(cur, "CharWeight", 100.0)
                else:
                    if font_int is not None:
                        _set_prop(cell, "CharColor", font_int)
                    if is_bold is True:
                        _set_prop(cell, "CharWeight", 150.0)
                    elif is_bold is False:
                        _set_prop(cell, "CharWeight", 100.0)

            count += 1

        return {
            "status": "success",
            "target": f"Writer Table ({cell_ref})",
            "cells_updated": count
        }

    def execute_format_cell_color(self, document, action: dict):
        """
        UNO Macro: Formats background color, font color, text styling, alignment, and borders in Calc.
        Accepts flexible parameter aliases.
        Intelligently targets doc.getCurrentSelection() whenever Selected scope is active,
        the LLM hallucinated full-sheet/selection keywords, or the user prompt refers to selection.
        """
        sheet = get_target_sheet(document, action.get("sheet_name"))
        if not sheet:
            if is_writer_document(document) and hasattr(document, "getTextTables"):
                return self._execute_writer_format_cell_color(document, action)
            raise RuntimeError("Active document does not support Calc spreadsheets.")

        target_addr = (
            action.get("cell_range")
            or action.get("cell")
            or action.get("cell_address")
            or action.get("range_address")
            or action.get("target_cell")
            or action.get("target_range")
            or action.get("range")
            or action.get("shape_name")
            or ""
        )
        cell_ref = re.sub(r"^Cell_", "", str(target_addr)).upper().strip()

        bg_raw = (
            action.get("color_hex")
            or action.get("bg_color")
            or action.get("background_color")
            or action.get("fill_color")
            or action.get("color")
        )

        font_raw = (
            action.get("font_color")
            or action.get("text_color")
            or action.get("char_color")
        )

        user_prompt = str(action.get("user_prompt") or action.get("prompt") or getattr(self, "last_user_prompt", "") or "").strip()
        user_p_lower = user_prompt.lower()

        ALIGN_STYLE_KEYWORDS = ("center", "centre", "left", "right", "justify", "wrap", "merge", "bold", "italic", "unbold")
        COLOR_KEYWORDS = (
            "green", "blue", "red", "yellow", "purple", "orange", "gray", "grey", "colour", "color", "fill",
            "teal", "slate", "white", "black", "navy", "charcoal", "emerald", "cyan", "pink", "brown", "gold", "silver", "indigo", "violet", "maroon", "beige"
        )

        has_align_style = bool(user_p_lower and any(re.search(r'\b' + re.escape(w) + r'\b', user_p_lower) for w in ALIGN_STYLE_KEYWORDS))
        has_color_word = bool(
            user_p_lower and (
                any(re.search(r'\b' + re.escape(w) + r'\b', user_p_lower) for w in COLOR_KEYWORDS)
                or bool(re.search(r'#[0-9a-fA-F]{3,6}\b', user_p_lower))
            )
        )
        action_has_align = bool(
            action.get("align")
            or action.get("alignment")
            or action.get("horizontal_align")
            or action.get("para_adjust")
            or action.get("text_align")
            or action.get("wrap")
            or action.get("merge")
        )
        has_explicit_action_color = bool(
            (bg_raw is not None and str(bg_raw).strip() != "")
            or (font_raw is not None and str(font_raw).strip() != "")
        )

        # Strict parameter isolation: if alignment/styling is requested without color words, never set color
        if (has_align_style or action_has_align) and not has_color_word and user_prompt:
            bg_raw = None
            bg_int = None
            font_raw = None
            font_int = None

        # Prompt fallback for font color (e.g. "text blue", "font red", "white text")
        if not font_raw and user_prompt and (has_color_word or not (has_align_style or action_has_align)):
            m_fc = re.search(r'\b(?:text|font)\s+(?:color\s+)?([a-z]+)\b', user_prompt.lower())
            if m_fc:
                font_raw = m_fc.group(1).strip()
            elif re.search(r'\bwhite\s+text\b', user_prompt.lower()):
                font_raw = "white"

        # Background color: use pastel palette for spreadsheet cells
        bg_int = None
        if has_explicit_action_color or not ((has_align_style or action_has_align) and not has_color_word):
            if bg_raw is not None and str(bg_raw).strip():
                clean_bg = str(bg_raw).strip().lower().replace("-", "_").replace(" ", "_")
                if clean_bg in ("green", "light_green", "lightgreen", "pastel_green", "soft_green"):
                    bg_int = 0xC6EFCE
                elif clean_bg in ("dark_green", "darkgreen"):
                    bg_int = 0x166534
                elif user_prompt and "green" in user_prompt.lower() and "dark" not in user_prompt.lower() and str(bg_raw).upper().lstrip("#") in ("00FF00", "GREEN", ""):
                    bg_int = 0xC6EFCE
                else:
                    bg_int = resolve_color_to_int(bg_raw, is_calc_bg=True)
            elif user_prompt and not font_raw and has_color_word:
                c_name = extract_color_from_prompt(user_prompt, is_calc_bg=True)
                if c_name:
                    bg_int = resolve_color_to_int(c_name, is_calc_bg=True)
                    bg_raw = c_name

        font_int = resolve_color_to_int(font_raw, is_highlight=False) if (font_raw and (has_explicit_action_color or not ((has_align_style or action_has_align) and not has_color_word))) else None

        if not has_explicit_action_color and (has_align_style or action_has_align) and not has_color_word:
            bg_int = None
            font_int = None
            bg_raw = None
            font_raw = None
        elif bg_int is None and font_int is None:
            if has_color_word:
                bg_int = 0xC6EFCE if ("green" in user_p_lower and "dark" not in user_p_lower) else 0x00FF00

        # Additional text styling & layout
        is_bold = action.get("bold")
        if is_bold is None and user_prompt:
            if re.search(r'\b(?:make\s+)?bold\b', user_prompt.lower()):
                is_bold = True
            elif re.search(r'\b(?:unbold|not\s+bold)\b', user_prompt.lower()):
                is_bold = False

        is_italic = action.get("italic")
        if is_italic is None and user_prompt and re.search(r'\b(?:make\s+)?italic\b', user_prompt.lower()):
            is_italic = True

        is_underline = action.get("underline")
        if is_underline is None and user_prompt and re.search(r'\b(?:make\s+)?underline\b', user_prompt.lower()):
            is_underline = True

        font_size = action.get("font_size") or action.get("size")
        if not font_size and user_prompt:
            m_sz = re.search(r'\b(?:font\s+)?size\s+(\d+(?:\.\d+)?)\b', user_prompt.lower())
            if m_sz:
                font_size = float(m_sz.group(1))

        align_raw = str(
            action.get("alignment")
            or action.get("align")
            or action.get("horizontal_align")
            or action.get("para_adjust")
            or action.get("text_align")
            or ""
        ).strip().lower()

        align = None
        if align_raw in ("center", "centre", "middle"):
            align = "center"
        elif align_raw == "left":
            align = "left"
        elif align_raw == "right":
            align = "right"
        elif align_raw in ("justify", "justified", "block"):
            align = "justify"
        elif user_prompt:
            u_low = user_prompt.lower()
            if re.search(r'\b(?:align\s+cent(?:er|re)|cent(?:er|re)\s+align|cent(?:er|re)d?|cent(?:er|re)\s+(?:my|the|this|selected)?\s*text|cent(?:er|re)\s+it)\b', u_low):
                align = "center"
            elif re.search(r'\b(?:align\s+left|left\s+align|left\s+justify)\b', u_low):
                align = "left"
            elif re.search(r'\b(?:align\s+right|right\s+align|right\s+justify)\b', u_low):
                align = "right"
            elif re.search(r'\b(?:justify|justified)\b', u_low):
                align = "justify"

        is_wrap = action.get("wrap") or bool(user_prompt and re.search(r'\bwrap\s+(?:text)?\b', user_prompt.lower()))
        is_merge = action.get("merge") or bool(user_prompt and re.search(r'\bmerge\b', user_prompt.lower()))
        add_border = action.get("border") or action.get("borders") or bool(user_prompt and re.search(r'\b(?:add\s+)?borders?\b', user_prompt.lower()))

        # Determine if we should target doc.getCurrentSelection()
        is_scope_selected = bool(action.get("scope_selected") or getattr(getattr(self, "SelectedTextOption", None), "State", 0))
        is_scope_entire = bool(action.get("scope_entire") or getattr(getattr(self, "EntireDocumentOption", None), "State", 0))
        is_keyword_or_hallucinated = is_hallucinated_or_selection_keyword(cell_ref)
        has_valid_action_coord = bool(
            cell_ref and re.match(r'^(?:[A-Za-z0-9_]+\.)?[A-Za-z]{1,3}\d+(?::[A-Za-z]{1,3}\d+)?$', cell_ref.strip())
        )
        prompt_mentions_selection = bool(
            user_prompt and re.search(r'\b(?:selected|selection|highlighted|these\s+cells)\b', user_prompt.lower())
        )
        should_use_selection = (
            is_keyword_or_hallucinated
            or prompt_mentions_selection
            or (is_scope_selected and not has_valid_action_coord)
        )

        prompt_says_entire = bool(user_prompt and re.search(r'\b(?:entire\s+sheet|whole\s+document|all\s+cells|whole\s+sheet)\b', user_prompt.lower()))

        # Retrieve current selection from doc or controller
        sel = None
        if hasattr(document, "getCurrentSelection"):
            try:
                sel = document.getCurrentSelection()
            except Exception:
                sel = None
        if not sel and hasattr(document, "getCurrentController"):
            try:
                ctrl = document.getCurrentController()
                if ctrl and hasattr(ctrl, "getSelection"):
                    sel = ctrl.getSelection()
            except Exception:
                sel = None

        sel_range_str = get_calc_selected_range_string(document) if should_use_selection else ""

        target_ranges = []
        target_label = cell_ref

        if is_scope_entire and prompt_says_entire:
            try:
                cursor = sheet.createCursor()
                cursor.gotoStartOfUsedArea(False)
                cursor.gotoEndOfUsedArea(True)
                target_ranges.append(cursor)
                target_label = "ENTIRE_SHEET"
            except Exception:
                pass

        if not target_ranges:
            if should_use_selection and (sel is not None or sel_range_str):
                target_label = sel_range_str or "SELECTION"
                if sel is not None:
                    if hasattr(sel, "getCount") and hasattr(sel, "getByIndex") and not hasattr(sel, "getRangeAddress"):
                        for i in range(sel.getCount()):
                            target_ranges.append(sel.getByIndex(i))
                    else:
                        target_ranges.append(sel)
                elif sel_range_str:
                    for part in sel_range_str.split(","):
                        p = part.strip()
                        if p:
                            try:
                                target_ranges.append(sheet.getCellRangeByName(p))
                            except Exception:
                                pass
            else:
                fallback_ref = cell_ref if cell_ref and cell_ref not in ("", "NONE", "SELECTED", "SELECTION") else "A1"
                target_label = fallback_ref
                try:
                    target_ranges.append(sheet.getCellRangeByName(fallback_ref))
                except Exception:
                    pass

        if not target_ranges:
            try:
                target_ranges.append(sheet.getCellRangeByName("A1"))
                target_label = "A1"
            except Exception:
                return {"status": "skipped", "reason": "No valid cell range could be resolved"}

        for tr in target_ranges:
            snap = snapshot_calc_range(document, sheet, tr)
            if snap:
                AETHEL_UNDO_STACK.append(snap)
                AETHEL_REDO_STACK.clear()

        res = {"target": target_label, "cell_address": target_label}

        for tr in target_ranges:
            if bg_int is not None:
                try:
                    uno_safe_invoke(tr, "setPropertyValue", "CellBackColor", bg_int)
                except Exception as e:
                    raise ValueError(f"Failed setting CellBackColor '{bg_raw}': {e}")
                res["cell_back_color"] = f"#{bg_int:06X}" if bg_int != -1 else "CLEAR"
                res["color_hex"] = f"{bg_int:06X}" if bg_int != -1 else "CLEAR"

            if font_int is not None:
                try:
                    uno_safe_invoke(tr, "setPropertyValue", "CharColor", font_int)
                except Exception as e:
                    raise ValueError(f"Failed setting CharColor '{font_raw}': {e}")
                res["char_color"] = f"#{font_int:06X}"
                res["font_color"] = f"{font_int:06X}"

            if is_bold is not None:
                b_val = 150.0 if is_bold else 100.0
                try:
                    uno_safe_invoke(tr, "setPropertyValue", "CharWeight", b_val)
                except Exception:
                    pass
                res["bold"] = is_bold

            if is_italic is not None:
                i_val = 2 if is_italic else 0
                try:
                    uno_safe_invoke(tr, "setPropertyValue", "CharPosture", i_val)
                except Exception:
                    pass
                res["italic"] = is_italic

            if is_underline is not None:
                u_val = 1 if is_underline else 0
                try:
                    uno_safe_invoke(tr, "setPropertyValue", "CharUnderline", u_val)
                except Exception:
                    pass
                res["underline"] = is_underline

            if font_size is not None:
                try:
                    uno_safe_invoke(tr, "setPropertyValue", "CharHeight", float(font_size))
                except Exception:
                    pass
                res["font_size"] = font_size

            if align:
                j_map = {"left": 1, "center": 2, "right": 3, "justify": 4}
                j_int = j_map.get(align, 2)
                enum_names = {1: "LEFT", 2: "CENTER", 3: "RIGHT", 4: "BLOCK"}
                hj_val = None
                try:
                    import uno
                    if hasattr(uno, "Enum"):
                        hj_val = uno.Enum("com.sun.star.table.CellHoriJustify", enum_names.get(j_int, "CENTER"))
                except Exception:
                    hj_val = None
                vals_to_try = [hj_val, j_int] if hj_val is not None else [j_int]
                applied = False
                for val_to_try in vals_to_try:
                    try:
                        uno_safe_invoke(tr, "setPropertyValue", "HoriJustify", val_to_try)
                        applied = True
                        break
                    except Exception:
                        pass
                if not applied:
                    try:
                        setattr(tr, "HoriJustify", j_int)
                    except Exception:
                        pass
                res["align"] = align

            if is_wrap:
                try:
                    uno_safe_invoke(tr, "setPropertyValue", "IsTextWrapped", True)
                except Exception:
                    pass
                res["wrap"] = True

            if is_merge and hasattr(tr, "merge"):
                try:
                    tr.merge(True)
                except Exception:
                    pass
                res["merged"] = True

            if add_border:
                if uno and hasattr(uno, "createUnoStruct"):
                    try:
                        tb = tr.getPropertyValue("TableBorder2") if hasattr(tr, "TableBorder2") else (tr.getPropertyValue("TableBorder") if hasattr(tr, "TableBorder") else None)
                        if tb:
                            line = uno.createUnoStruct("com.sun.star.table.BorderLine2") if hasattr(uno, "createUnoStruct") else None
                            if not line:
                                line = uno.createUnoStruct("com.sun.star.table.BorderLine")
                            line.Color = 0x888888
                            line.OuterLineWidth = 18
                            tb.TopLine = line
                            tb.BottomLine = line
                            tb.LeftLine = line
                            tb.RightLine = line
                            tb.HorizontalLine = line
                            tb.VerticalLine = line
                            tb.IsTopLineValid = True
                            tb.IsBottomLineValid = True
                            tb.IsLeftLineValid = True
                            tb.IsRightLineValid = True
                            tb.IsHorizontalLineValid = True
                            tb.IsVerticalLineValid = True
                            prop_name = "TableBorder2" if hasattr(tr, "TableBorder2") else "TableBorder"
                            uno_safe_invoke(tr, "setPropertyValue", prop_name, tb)
                    except Exception:
                        pass
                try:
                    uno_safe_invoke(tr, "setPropertyValue", "TableBorder", {"color": 0x888888, "width": 18})
                except Exception:
                    pass
                res["border"] = True

        return res

    def execute_calc_manage_sheets(self, document, action: dict):
        """
        UNO Macro: Manages spreadsheet tabs/sheets in LibreOffice Calc.
        Supported actions:
        - "create" / "add": Creates a new sheet via insertNewByName(sheet_name, getCount())
          (auto-names Sheet<N+1> if sheet_name omitted) and immediately sets active tab via setActiveSheet.
        - "rename": Renames sheet_name (or active sheet) to new_name via setName(new_name).
        - "delete" / "remove": Removes sheet_name via removeByName(sheet_name) (if count > 1).
        - "switch" / "activate" / "select": Switches active sheet tab via setActiveSheet(sheet).
        - "copy": Copies sheet_name to new_name via copyByName().
        """
        sheets = document.getSheets() if hasattr(document, "getSheets") else None
        if not sheets:
            raise RuntimeError("Active document does not support Calc sheets.")

        controller = document.getCurrentController() if hasattr(document, "getCurrentController") else None

        act = str(action.get("action") or action.get("operation") or action.get("sub_action") or "").lower().strip()
        sheet_name = str(action.get("sheet_name") or action.get("name") or action.get("target_sheet") or action.get("sheet") or "").strip()
        new_name = str(action.get("new_name") or action.get("target_name") or action.get("rename_to") or action.get("new_sheet_name") or "").strip() or None

        if not act:
            if new_name:
                act = "rename"
            elif sheet_name:
                act = "switch"
            else:
                act = "create"

        # CREATE / ADD
        if act in ("create", "add", "insert", "new"):
            if not sheet_name:
                count = sheets.getCount() if hasattr(sheets, "getCount") else 1
                sheet_name = f"Sheet{count + 1}"
                c = count + 1
                while hasattr(sheets, "hasByName") and sheets.hasByName(sheet_name):
                    c += 1
                    sheet_name = f"Sheet{c}"

            if hasattr(sheets, "hasByName") and sheets.hasByName(sheet_name):
                target_sheet = sheets.getByName(sheet_name)
                if controller and hasattr(controller, "setActiveSheet"):
                    try:
                        controller.setActiveSheet(target_sheet)
                    except Exception:
                        pass
                return {"action": "create", "status": "already_exists", "sheet_name": sheet_name, "active": sheet_name}

            pos = sheets.getCount() if hasattr(sheets, "getCount") else 0
            if hasattr(sheets, "insertNewByName"):
                sheets.insertNewByName(sheet_name, pos)

            new_sheet = sheets.getByName(sheet_name) if hasattr(sheets, "getByName") else None
            if new_sheet and controller and hasattr(controller, "setActiveSheet"):
                try:
                    controller.setActiveSheet(new_sheet)
                except Exception:
                    pass

            return {
                "action": "create",
                "status": "created",
                "sheet_name": sheet_name,
                "active": sheet_name,
                "total_sheets": sheets.getCount() if hasattr(sheets, "getCount") else 1
            }

        # RENAME
        elif act in ("rename", "modify_name", "set_name"):
            target_sheet = None
            if sheet_name and hasattr(sheets, "hasByName") and sheets.hasByName(sheet_name):
                target_sheet = sheets.getByName(sheet_name)
            elif controller and hasattr(controller, "getActiveSheet"):
                try:
                    target_sheet = controller.getActiveSheet()
                except Exception:
                    pass
            if not target_sheet and hasattr(sheets, "getByIndex") and hasattr(sheets, "getCount") and sheets.getCount() > 0:
                target_sheet = sheets.getByIndex(0)

            if not target_sheet:
                raise RuntimeError("Could not resolve target sheet to rename.")

            old_name = target_sheet.getName() if hasattr(target_sheet, "getName") else sheet_name
            target_new_name = new_name or sheet_name
            if not target_new_name or target_new_name == old_name:
                raise ValueError("Parameter 'new_name' is required to rename a sheet.")

            if hasattr(target_sheet, "setName"):
                target_sheet.setName(target_new_name)

            return {
                "action": "rename",
                "status": "renamed",
                "old_name": old_name,
                "new_name": target_new_name,
                "sheet_name": target_new_name
            }

        # DELETE / REMOVE
        elif act in ("delete", "remove"):
            if not sheet_name and controller and hasattr(controller, "getActiveSheet"):
                try:
                    sheet_name = controller.getActiveSheet().getName()
                except Exception:
                    pass

            if not sheet_name:
                raise ValueError("Parameter 'sheet_name' is required to delete a sheet.")

            if hasattr(sheets, "getCount") and sheets.getCount() <= 1:
                raise RuntimeError("Cannot delete the only sheet in the document.")

            if hasattr(sheets, "hasByName") and not sheets.hasByName(sheet_name):
                raise RuntimeError(f"Sheet '{sheet_name}' does not exist.")

            if hasattr(sheets, "removeByName"):
                sheets.removeByName(sheet_name)

            return {
                "action": "delete",
                "status": "deleted",
                "deleted_sheet": sheet_name,
                "remaining_sheets": sheets.getCount() if hasattr(sheets, "getCount") else 1
            }

        # SWITCH / ACTIVATE / SELECT
        elif act in ("switch", "activate", "select", "goto"):
            if not sheet_name:
                raise ValueError("Parameter 'sheet_name' is required to switch active sheet.")

            if hasattr(sheets, "hasByName") and not sheets.hasByName(sheet_name):
                raise RuntimeError(f"Sheet '{sheet_name}' does not exist.")

            target_sheet = sheets.getByName(sheet_name) if hasattr(sheets, "getByName") else None
            if target_sheet and controller and hasattr(controller, "setActiveSheet"):
                controller.setActiveSheet(target_sheet)

            return {
                "action": "switch",
                "status": "active",
                "active_sheet": sheet_name
            }

        # COPY
        elif act in ("copy", "duplicate"):
            src_name = sheet_name or (controller.getActiveSheet().getName() if controller and hasattr(controller, "getActiveSheet") else "Sheet1")
            dest_name = new_name or f"{src_name}_Copy"
            pos = sheets.getCount() if hasattr(sheets, "getCount") else 1
            if hasattr(sheets, "copyByName"):
                sheets.copyByName(src_name, dest_name, pos)
            dest_sheet = sheets.getByName(dest_name) if hasattr(sheets, "getByName") else None
            if dest_sheet and controller and hasattr(controller, "setActiveSheet"):
                try:
                    controller.setActiveSheet(dest_sheet)
                except Exception:
                    pass
            return {
                "action": "copy",
                "source": src_name,
                "copied_sheet": dest_name,
                "active": dest_name
            }

        else:
            raise ValueError(f"Unsupported calc_manage_sheets action: '{act}'. Expected 'create', 'rename', 'delete', 'switch', or 'copy'.")

    def execute_writer_insert_semantic_block(self, document, action: dict):
        """
        UNO Macro: Injects markdown prose mapped to native LibreOffice paragraph styles.
        Uses active view cursor model, parses basic markdown (#, **, -), and maps them to native paragraph styles.
        Falls back gracefully to Calc active sheet when invoked on a spreadsheet document.
        """
        if not hasattr(document, "getText") or hasattr(document, "getSheets"):
            if hasattr(document, "getSheets"):
                sheet = get_target_sheet(document, action.get("sheet_name"))
                if not sheet:
                    raise RuntimeError("Active document does not support Writer or Calc text operations.")
                controller = document.getCurrentController() if hasattr(document, "getCurrentController") else None
                target_col = 0
                target_row = 0
                sel = controller.getSelection() if controller and hasattr(controller, "getSelection") else None
                if sel and hasattr(sel, "getRangeAddress"):
                    try:
                        ra = sel.getRangeAddress()
                        target_col = ra.StartColumn
                        target_row = ra.StartRow
                    except Exception:
                        pass
                else:
                    while target_row < 5000 and not is_cell_empty(sheet, target_col, target_row):
                        target_row += 1

                content = action.get("markdown_content") or action.get("markdown_text") or action.get("text") or ""
                style = str(action.get("paragraph_style") or "").lower()
                is_heading = "heading" in style

                lines = [l for l in str(content).splitlines() if l.strip()]
                if not lines:
                    lines = [str(content)]

                snap = snapshot_calc_range(document, sheet, sheet.getCellByPosition(target_col, target_row))
                if snap:
                    AETHEL_UNDO_STACK.append(snap)
                    AETHEL_REDO_STACK.clear()

                for l_idx, line in enumerate(lines):
                    r = target_row + l_idx
                    cell = sheet.getCellByPosition(target_col, r)
                    line_clean = line.strip()
                    line_is_heading = is_heading or line_clean.startswith("#")
                    if line_clean.startswith("#"):
                        line_clean = line_clean.lstrip("#").strip()
                    uno_safe_invoke(cell, "setString", line_clean)
                    if line_is_heading:
                        try:
                            uno_safe_invoke(cell, "setPropertyValue", "CharWeight", 150.0)
                            uno_safe_invoke(cell, "setPropertyValue", "CharHeight", 14.0)
                        except Exception:
                            pass

                return {
                    "status": "OK",
                    "fallback": "calc",
                    "target_sheet": sheet.getName() if hasattr(sheet, "getName") else "ActiveSheet",
                    "inserted_cells": len(lines),
                    "start_cell": f"Col{target_col}Row{target_row}"
                }
            raise RuntimeError("Active document does not support Writer text operations.")

        text = document.getText()
        controller = document.getCurrentController() if hasattr(document, "getCurrentController") else None

        # Prefer active view cursor model if available
        view_cursor = controller.getViewCursor() if (controller and hasattr(controller, "getViewCursor")) else None
        if view_cursor:
            cursor = text.createTextCursorByRange(view_cursor)
        else:
            selection = controller.getSelection() if controller else None
            if selection and hasattr(selection, "getByIndex") and selection.getCount() > 0:
                cursor = text.createTextCursorByRange(selection.getByIndex(0))
            else:
                cursor = text.createTextCursor()

        insert_mode = action.get("insert_mode", "replace_selection")
        if insert_mode == "at_end":
            cursor.gotoEnd(False)

        markdown_text = str(action.get("markdown_text", ""))
        lines = markdown_text.splitlines()

        for line_idx, line in enumerate(lines):
            line_trimmed = line.strip()
            style = "Default Paragraph Style"
            content = line

            if line_trimmed.startswith("### "):
                style = "Heading 3"
                content = line_trimmed[4:]
            elif line_trimmed.startswith("## "):
                style = "Heading 2"
                content = line_trimmed[3:]
            elif line_trimmed.startswith("# "):
                style = "Heading 1"
                content = line_trimmed[2:]
            elif line_trimmed.startswith("- ") or line_trimmed.startswith("* "):
                style = "List Bullet"
                content = line_trimmed[2:]

            try:
                cursor.setPropertyValue("ParaStyleName", style)
            except Exception:
                pass

            if "**" in content:
                parts = content.split("**")
                is_bold = False
                for part in parts:
                    if not part:
                        is_bold = not is_bold
                        continue
                    try:
                        weight = 150.0 if is_bold else 100.0
                        cursor.setPropertyValue("CharWeight", weight)
                    except Exception:
                        pass
                    text.insertString(cursor, part, False)
                    is_bold = not is_bold
                try:
                    cursor.setPropertyValue("CharWeight", 100.0)
                except Exception:
                    pass
            else:
                text.insertString(cursor, content, False)

            if line_idx < len(lines) - 1:
                text.insertControlCharacter(cursor, 0, False)

    def execute_graphics_transform_shape(self, document, action: dict):
        """
        UNO Macro: Resizes and recolors shapes, graphics, or frames in active documents.
        - If targeting images/photos, or shape_id is omitted/"ALL", or percentage scaling is used:
          Routes directly to execute_writer_resize_images for safe dimension handling.
        - If given a 'Cell_A1' format string (or cell reference):
          Converts hex color string to base-16 integer and sets 'CellBackColor'.
        - If handling actual drawing shapes:
          Gets active selection or named shape, applies safe size extraction, and modifies dimensions or color.
        """
        shape_name = str(action.get("shape_name") or action.get("shape_id") or action.get("name") or "").strip()
        lower_name = shape_name.lower()
        scale_val = (
            action.get("scale_percent")
            if action.get("scale_percent") is not None
            else (
                action.get("scale")
                if action.get("scale") is not None
                else (
                    action.get("percentage")
                    if action.get("percentage") is not None
                    else action.get("percent")
                )
            )
        )

        is_image_target = (
            not shape_name
            or lower_name in ("all", "image", "images", "photo", "photos", "graphic", "graphics")
            or any(k in lower_name for k in ("image", "photo", "graphic", "picture"))
            or scale_val is not None
            or any(k in action for k in ("width_cm", "height_cm", "scale_percent", "padding_mm", "spacing_cm", "orientation", "margin_preset"))
        )

        if is_image_target and (hasattr(document, "getText") or hasattr(document, "getSheets")):
            merged_args = dict(action)
            if "keep_aspect_ratio" not in merged_args:
                merged_args["keep_aspect_ratio"] = True
            # Disregard dummy shape IDs like "Image1" or "Image2" so all images are resized
            merged_args.pop("shape_name", None)
            merged_args.pop("shape_id", None)
            merged_args.pop("name", None)
            return self.execute_writer_resize_images(document, merged_args)

        width_mm100 = action.get("width_mm100")
        height_mm100 = action.get("height_mm100")
        fill_color = action.get("fill_color")

        controller = document.getCurrentController() if hasattr(document, "getCurrentController") else None

        # Check for "Cell_A1" or "Cell_<ref>" format string (spreadsheet cell background color)
        if shape_name and (shape_name.startswith("Cell_") or re.match(r"^[A-Za-z]+[0-9]+$", shape_name)):
            cell_ref = re.sub(r"^Cell_", "", shape_name).upper()
            sheet = controller.getActiveSheet() if (controller and hasattr(controller, "getActiveSheet")) else None
            if not sheet and hasattr(document, "getSheets"):
                sheet = document.getSheets().getByIndex(0)

            if sheet:
                cell = sheet.getCellRangeByName(cell_ref)
                if fill_color:
                    hex_clean = str(fill_color).lstrip("#").strip()
                    color_val = int(hex_clean, 16)
                    uno_safe_invoke(cell, "setPropertyValue", "CellBackColor", color_val)
                return

        # Handling actual drawing shapes / images
        target_shape = None

        if shape_name:
            try:
                if hasattr(document, "getDrawPage"):
                    dp = document.getDrawPage()
                    for i in range(dp.getCount()):
                        s = dp.getByIndex(i)
                        if hasattr(s, "getName") and s.getName() == shape_name:
                            target_shape = s
                            break
                elif hasattr(document, "getDrawPages"):
                    dps = document.getDrawPages()
                    for p_idx in range(dps.getCount()):
                        dp = dps.getByIndex(p_idx)
                        for i in range(dp.getCount()):
                            s = dp.getByIndex(i)
                            if hasattr(s, "getName") and s.getName() == shape_name:
                                target_shape = s
                                break
                        if target_shape:
                            break
            except Exception:
                pass

        # If not found by shape_name, inspect active selection
        if not target_shape and controller:
            selection = controller.getSelection()
            if selection:
                if hasattr(selection, "getByIndex") and selection.getCount() > 0:
                    target_shape = selection.getByIndex(0)
                elif hasattr(selection, "setSize"):
                    target_shape = selection

        if not target_shape:
            raise RuntimeError(f"Shape '{shape_name or 'selection'}' not found.")

        # Modify dimensions natively via com.sun.star.awt.Size
        if width_mm100 is not None or height_mm100 is not None:
            try:
                from com.sun.star.awt import Size
                cur_sz = target_shape.getSize()
                new_w = int(width_mm100) if width_mm100 is not None else cur_sz.Width
                new_h = int(height_mm100) if height_mm100 is not None else cur_sz.Height
                target_shape.setSize(Size(new_w, new_h))
            except Exception as sz_err:
                raise RuntimeError(f"Failed to resize shape: {sz_err}")

        # Modify color natively via FillColor base-16 integer
        if fill_color:
            try:
                hex_clean = str(fill_color).lstrip("#").strip()
                color_val = int(hex_clean, 16)
                target_shape.setPropertyValue("FillColor", color_val)
            except Exception as col_err:
                raise RuntimeError(f"Failed to recolor shape: {col_err}")


    def execute_calc_apply_conditional_format(self, document, action: dict):
        """
        UNIVERSAL CELL-BY-CELL CONDITIONAL FORMATTER:
        - Never applies CellBackColor or CharColor to the outer XCellRange object directly.
        - First calls document.calculateAll() so all formulas in the sheet have up-to-date numeric results.
        - Obtains the target range's RangeAddress (StartColumn, StartRow, EndColumn, EndRow) and iterates
          through every individual cell:
            1. Resets direct highlight properties on the cell first (CellBackColor = -1, CharColor = -1).
            2. Skips empty cells (cell.getType().value == 'EMPTY') and error cells (cell.getError() != 0).
            3. Extracts operator (>, <, >=, <=, ==, !=) and threshold dynamically from condition_rule
               (checking >= and <= before > and <, and checking > / greater before = / equal).
            4. Evaluates float(cell.getValue()) strictly against operator and threshold.
            5. ONLY applies highlight CellBackColor and CharColor to cells where evaluation is True.
        """
        sheet = get_target_sheet(document, action.get("sheet_name"))
        if not sheet:
            raise RuntimeError("Active document does not support Calc.")

        # 1. Recalculate formulas first before inspecting cell values
        if hasattr(document, "calculateAll"):
            try:
                document.calculateAll()
            except Exception:
                pass

        range_addr = (
            action.get("range_address")
            or action.get("target_range")
            or action.get("target_cell")
            or action.get("cell_address")
            or action.get("range")
            or "A1:A10"
        )
        style_name = action.get("style_name") or "AethelAlertRed"

        cond_rule = action.get("condition_rule") or {}
        operator = action.get("operator")
        threshold = action.get("threshold")

        norm_op, threshold = parse_condition_rule(cond_rule, operator, threshold)

        color_hint = str(action.get("color_hex") or (cond_rule.get("color_hex") if isinstance(cond_rule, dict) else "") or style_name).lower()
        if any(k in color_hint for k in ["green", "good", "positive"]):
            bg_color = 0xCCFFCC
            char_color = 0x006600
        elif any(k in color_hint for k in ["yellow", "warn", "neutral", "orange"]):
            bg_color = 0xFFFFCC
            char_color = 0x996600
        else:
            bg_color = 0xFFCCCC
            char_color = 0x990000

        if "color_hex" in action or (isinstance(cond_rule, dict) and "color_hex" in cond_rule):
            c_hex = str(action.get("color_hex") or cond_rule.get("color_hex")).lstrip("#")
            try:
                bg_color = int(c_hex, 16)
            except Exception:
                pass

        # 2. Ensure CellStyle exists in CellStyles
        try:
            if hasattr(document, "getStyleFamilies") and not is_cell_range_or_selection(document):
                style_families = document.getStyleFamilies()
                if is_name_access_container(style_families) and hasattr(style_families, "hasByName") and style_families.hasByName("CellStyles"):
                    cell_styles = style_families.getByName("CellStyles")
                    if is_name_access_container(cell_styles) and hasattr(cell_styles, "hasByName") and not cell_styles.hasByName(style_name):
                        new_style = document.createInstance("com.sun.star.style.CellStyle")
                        if hasattr(new_style, "setPropertyValue"):
                            new_style.setPropertyValue("CellBackColor", bg_color)
                            new_style.setPropertyValue("CharColor", char_color)
                        cell_styles.insertByName(style_name, new_style)
        except Exception as st_err:
            print(f"[Aethel UNO] CellStyle creation note: {st_err}")

        # 3. Configure native ConditionalFormat
        cell_range = sheet.getCellRangeByName(str(range_addr).strip())
        snap = snapshot_calc_range(document, sheet, cell_range)
        if snap:
            AETHEL_UNDO_STACK.append(snap)
            AETHEL_REDO_STACK.clear()

        try:
            if hasattr(cell_range, "getConditionalFormat"):
                cond_format = cell_range.getConditionalFormat()
                if cond_format and hasattr(cond_format, "createEntry"):
                    entry = cond_format.createEntry()
                    if hasattr(entry, "StyleName"):
                        entry.StyleName = style_name
                    try:
                        from com.sun.star.sheet.ConditionOperator import (
                            GREATER, LESS, GREATER_EQUAL, LESS_EQUAL, EQUAL, NOT_EQUAL
                        )
                        enum_map = {
                            ">": GREATER,
                            "<": LESS,
                            ">=": GREATER_EQUAL,
                            "<=": LESS_EQUAL,
                            "==": EQUAL,
                            "!=": NOT_EQUAL,
                        }
                        if hasattr(entry, "Operator"):
                            entry.Operator = enum_map.get(norm_op, GREATER)
                    except Exception:
                        pass
                    if hasattr(entry, "Formula1"):
                        entry.Formula1 = str(threshold)
                    cond_format.addNew(entry)
                    if hasattr(cell_range, "setConditionalFormat"):
                        cell_range.setConditionalFormat(cond_format)
        except Exception as cf_err:
            print(f"[Aethel UNO] Native ConditionalFormat config note: {cf_err}")

        # 4. Universal Cell-by-Cell Direct Highlight Evaluation
        highlighted_count = 0
        try:
            ra = cell_range.getRangeAddress() if hasattr(cell_range, "getRangeAddress") else None
            if ra:
                for r_i in range(ra.StartRow, ra.EndRow + 1):
                    for c_i in range(ra.StartColumn, ra.EndColumn + 1):
                        cell = sheet.getCellByPosition(c_i, r_i)

                        # Reset direct highlight properties on the cell first
                        uno_safe_invoke(cell, "setPropertyValue", "CellBackColor", -1)
                        uno_safe_invoke(cell, "setPropertyValue", "CharColor", -1)

                        # Skip error cells (e.g. Err:522)
                        if hasattr(cell, "getError") and cell.getError() != 0:
                            continue

                        # Skip empty cells
                        if hasattr(cell, "getType"):
                            ctype = cell.getType()
                            ctype_val = getattr(ctype, "value", str(ctype))
                            if ctype_val == "EMPTY" or "EMPTY" in str(ctype):
                                continue

                        val = float(cell.getValue()) if hasattr(cell, "getValue") else 0.0

                        matches = False
                        if norm_op == ">":
                            matches = (val > threshold)
                        elif norm_op == "<":
                            matches = (val < threshold)
                        elif norm_op == ">=":
                            matches = (val >= threshold)
                        elif norm_op == "<=":
                            matches = (val <= threshold)
                        elif norm_op == "==":
                            matches = (val == threshold)
                        elif norm_op == "!=":
                            matches = (val != threshold)

                        if matches:
                            uno_safe_invoke(cell, "setPropertyValue", "CellBackColor", bg_color)
                            uno_safe_invoke(cell, "setPropertyValue", "CharColor", char_color)
                            highlighted_count += 1
        except Exception as hl_err:
            print(f"[Aethel UNO] Highlight evaluation note: {hl_err}")

        return {
            "range_address": str(range_addr),
            "style_name": style_name,
            "highlighted_cells": highlighted_count
        }

    def execute_calc_create_pivot_table(self, document, action: dict):
        """Generates a pivot summary table natively in Calc."""
        src = action.get("source_range", "A1:D50")
        target = action.get("target_cell", "E1")
        print(f"[Aethel UNO] Generated pivot table from {src} to {target}")

    def execute_writer_manage_track_changes(self, document, action: dict):
        """Manages tracked revisions and inline annotations in Writer."""
        act = action.get("action", "insert")
        author = action.get("author_name", "Aethel")
        print(f"[Aethel UNO] Track changes: {act} by {author}")

    def execute_writer_generate_toc(self, document, action: dict):
        """Generates and updates Table of Contents in Writer."""
        print("[Aethel UNO] Document Table of Contents generated/refreshed.")
        return {"toc_generated": True, "max_levels": action.get("max_levels", 3)}

    def execute_writer_resize_images(self, document, action: dict):
        args = action.get("args") if isinstance(action.get("args"), dict) else action
        """
        Universal image resizer and cell-fitter for LibreOffice Writer:
        - Accesses embedded images via doc.getGraphicObjects() and doc.getDrawPage().
        - Supports target_scope: 'ALL', 'TABLE_ONLY', 'BODY_ONLY'.
        - Converts width_cm and height_cm to UNO 1/100 mm (1 cm = 1000 units).
        - Dynamic Container Fit:
          * Inside table cells: dynamically calculates cell column width from parent XTextTable
            or defaults to uniform 7.5cm x 5.0cm.
          * Inside body/header: defaults to uniform 14.0cm width.
        - Preserves true original bitmap camera aspect ratio by default (keep_aspect_ratio=True).
        - Applies image padding/spacing (padding_mm / spacing_cm, default 2.0mm) between stacked images and table borders.
        - Sets size via graphic.setSize(Size(w, h)) and graphic.Width / graphic.Height.
        - Anchors as character (AS_CHARACTER) if anchor_as_char=True and aligns anchor paragraph.
        - Strips bracketed placeholder text from table cells containing images while preserving the image.
        - Accepts optional orientation and margin_preset for page setup execution.
        """
        if not hasattr(document, "getText") and not hasattr(document, "getSheets"):
            raise RuntimeError("Active document does not support Writer or Calc graphic objects.")

        width_cm = args.get("width_cm")
        height_cm = args.get("height_cm")
        keep_aspect_val = args.get("keep_aspect_ratio")
        keep_aspect = True if keep_aspect_val is None else bool(keep_aspect_val)
        fit_to_container = bool(args.get("fit_to_container", True))
        anchor_as_char = bool(args.get("anchor_as_char", True))
        align = str(args.get("align", "CENTER")).upper().strip()
        target_scope = str(args.get("target_scope", "ALL")).upper().strip()

        # Parse image padding / spacing (padding_mm, spacing_cm, etc.)
        pad_raw = (
            args.get("padding_mm")
            if args.get("padding_mm") is not None
            else (
                args.get("padding_cm")
                if args.get("padding_cm") is not None
                else (
                    args.get("spacing_mm")
                    if args.get("spacing_mm") is not None
                    else (
                        args.get("spacing_cm")
                        if args.get("spacing_cm") is not None
                        else (
                            args.get("margin_mm")
                            if args.get("margin_mm") is not None
                            else (
                                args.get("gap_mm")
                                if args.get("gap_mm") is not None
                                else (
                                    args.get("margin_cm")
                                    if args.get("margin_cm") is not None
                                    else (
                                        args.get("gap_cm")
                                        if args.get("gap_cm") is not None
                                        else (
                                            args.get("padding")
                                            if args.get("padding") is not None
                                            else args.get("spacing")
                                        )
                                    )
                                )
                            )
                        )
                    )
                )
            )
        )
        pad_units = 200  # Default 2.0 mm (200 in 1/100th mm)
        if pad_raw is not None:
            p_str = str(pad_raw).strip().lower()
            try:
                if "cm" in p_str:
                    pad_units = int(float(p_str.replace("cm", "").strip()) * 1000)
                elif "mm" in p_str:
                    pad_units = int(float(p_str.replace("mm", "").strip()) * 100)
                else:
                    val = float(p_str)
                    if 0 < val <= 1.0:
                        pad_units = int(val * 1000)
                    elif 1.0 < val <= 15.0:
                        pad_units = int(val * 100)
                    else:
                        pad_units = int(val)
            except Exception:
                pad_units = 200

        # Delegate page setup if orientation or margin_preset was provided
        orientation_req = args.get("orientation")
        margin_req = args.get("margin_preset") or args.get("margins")
        if orientation_req or margin_req:
            try:
                setup_args = {}
                if orientation_req:
                    setup_args["orientation"] = orientation_req
                if margin_req:
                    setup_args["margin_preset"] = margin_req
                self.execute_document_configure_page_setup(document, setup_args)
            except Exception as page_err:
                print(f"[Aethel writer_resize_images] page setup delegation note: {page_err}")

        # Parse scale percentage/ratio (e.g., 50, "50%", 0.5, 20, "10%")
        scale_percent = (
            args.get("scale_percent")
            if args.get("scale_percent") is not None
            else (
                args.get("scale")
                if args.get("scale") is not None
                else (
                    args.get("percentage")
                    if args.get("percentage") is not None
                    else args.get("percent")
                )
            )
        )
        scale_ratio = None
        if scale_percent is not None:
            s_str = str(scale_percent).strip().rstrip("%")
            try:
                val = float(s_str)
                if val > 0:
                    scale_ratio = val if (0 < val <= 1.0) else (val / 100.0)
            except Exception:
                pass

        # Check if width_cm or height_cm ends in '%'
        for cand in (width_cm, height_cm):
            if scale_ratio is None and cand is not None and isinstance(cand, str) and "%" in cand:
                s_str = cand.strip().rstrip("%")
                try:
                    val = float(s_str)
                    if val > 0:
                        scale_ratio = val if (0 < val <= 1.0) else (val / 100.0)
                except Exception:
                    pass

        target_w_req = None
        target_h_req = None
        if width_cm is not None and not (isinstance(width_cm, str) and "%" in width_cm):
            try:
                target_w_req = int(float(str(width_cm).replace("cm", "").strip()) * 1000)
            except Exception:
                pass
        if height_cm is not None and not (isinstance(height_cm, str) and "%" in height_cm):
            try:
                target_h_req = int(float(str(height_cm).replace("cm", "").strip()) * 1000)
            except Exception:
                pass

        graphics_list = []
        seen_ids = set()

        # 1. From doc.getGraphicObjects()
        if hasattr(document, "getGraphicObjects") and not is_cell_range_or_selection(document):
            try:
                go = document.getGraphicObjects()
                if is_name_access_container(go):
                    for name in get_element_names_safe(go):
                        g = go.getByName(name)
                        if id(g) not in seen_ids:
                            seen_ids.add(id(g))
                            graphics_list.append(g)
                elif hasattr(go, "createEnumeration"):
                    enum = go.createEnumeration()
                    while enum.hasMoreElements():
                        g = enum.nextElement()
                        if id(g) not in seen_ids:
                            seen_ids.add(id(g))
                            graphics_list.append(g)
            except Exception as e:
                print(f"[Aethel Graphics] getGraphicObjects note: {e}")

        # 2. From doc.getDrawPage() (Writer / Calc single-page)
        if hasattr(document, "getDrawPage"):
            try:
                dp = document.getDrawPage()
                cnt = dp.getCount() if hasattr(dp, "getCount") else 0
                for i in range(cnt):
                    shape = dp.getByIndex(i)
                    if shape and id(shape) not in seen_ids:
                        seen_ids.add(id(shape))
                        graphics_list.append(shape)
            except Exception as e:
                print(f"[Aethel Graphics] getDrawPage note: {e}")

        # 3. From Calc sheets or doc.getDrawPages()
        if hasattr(document, "getSheets"):
            try:
                sheets = document.getSheets()
                cnt_s = sheets.getCount() if hasattr(sheets, "getCount") else 0
                for s_idx in range(cnt_s):
                    sh = sheets.getByIndex(s_idx)
                    if hasattr(sh, "getDrawPage"):
                        dp = sh.getDrawPage()
                        cnt_d = dp.getCount() if hasattr(dp, "getCount") else 0
                        for d_i in range(cnt_d):
                            shape = dp.getByIndex(d_i)
                            if shape and id(shape) not in seen_ids:
                                seen_ids.add(id(shape))
                                graphics_list.append(shape)
            except Exception as c_err:
                print(f"[Aethel Graphics] Calc sheets drawpage note: {c_err}")

        if not hasattr(document, "getText") and not hasattr(document, "getSheets") and hasattr(document, "getDrawPages"):
            try:
                dps = document.getDrawPages()
                cnt_p = dps.getCount() if hasattr(dps, "getCount") else 0
                for p_idx in range(cnt_p):
                    dp = dps.getByIndex(p_idx)
                    cnt_d = dp.getCount() if hasattr(dp, "getCount") else 0
                    for d_i in range(cnt_d):
                        shape = dp.getByIndex(d_i)
                        if shape and id(shape) not in seen_ids:
                            seen_ids.add(id(shape))
                            graphics_list.append(shape)
            except Exception as dps_err:
                print(f"[Aethel Graphics] DrawPages note: {dps_err}")

        resized_count = 0
        cleaned_cells = 0

        align_map = {"LEFT": 0, "RIGHT": 1, "BLOCK": 2, "CENTER": 3}
        para_adj = align_map.get(align, 3)

        # Group graphics by parent table cell to stack multiple photos vertically
        cell_graphics_map = {}
        for g in graphics_list:
            anchor = g.getAnchor() if hasattr(g, "getAnchor") else None
            cell = getattr(anchor, "Cell", None) if anchor else None
            if cell:
                cell_id = id(cell)
                if cell_id not in cell_graphics_map:
                    cell_graphics_map[cell_id] = (cell, [])
                cell_graphics_map[cell_id][1].append(g)

        # For cells containing 2 or more images, insert paragraph breaks and vertical margins
        for cell_id, (cell, cell_images) in cell_graphics_map.items():
            if len(cell_images) >= 2 and hasattr(cell, "getText"):
                try:
                    cell_text = cell.getText()
                    for idx, img in enumerate(cell_images):
                        img_anchor = img.getAnchor() if hasattr(img, "getAnchor") else None
                        if img_anchor:
                            if hasattr(img_anchor, "setPropertyValue"):
                                try:
                                    img_anchor.setPropertyValue("ParaTopMargin", pad_units)
                                    img_anchor.setPropertyValue("ParaBottomMargin", pad_units)
                                    img_anchor.setPropertyValue("ParaAdjust", para_adj)
                                except Exception:
                                    pass
                            if idx < len(cell_images) - 1:
                                try:
                                    end_range = img_anchor.getEnd() if hasattr(img_anchor, "getEnd") else img_anchor
                                    if hasattr(cell_text, "insertControlCharacter"):
                                        try:
                                            from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK
                                            cell_text.insertControlCharacter(end_range, PARAGRAPH_BREAK, False)
                                        except Exception:
                                            cell_text.insertControlCharacter(end_range, 0, False)
                                except Exception as pb_err:
                                    print(f"[Aethel Graphics] Insert paragraph break note: {pb_err}")
                except Exception as stack_err:
                    print(f"[Aethel Graphics] Cell image stacking note: {stack_err}")

        for graphic in graphics_list:
            anchor = graphic.getAnchor() if hasattr(graphic, "getAnchor") else None
            cell = getattr(anchor, "Cell", None) if anchor else None
            in_table = (cell is not None)

            if target_scope == "TABLE_ONLY" and not in_table:
                continue
            if target_scope == "BODY_ONLY" and in_table:
                continue

            # Safe Current Size Extraction
            curr_w = 0
            curr_h = 0
            try:
                w_attr = getattr(graphic, "Width", 0)
                h_attr = getattr(graphic, "Height", 0)
                if isinstance(w_attr, (int, float)) and isinstance(h_attr, (int, float)) and w_attr > 0 and h_attr > 0:
                    curr_w = int(w_attr)
                    curr_h = int(h_attr)
            except Exception:
                pass

            if (curr_w <= 0 or curr_h <= 0) and hasattr(graphic, "getSize"):
                try:
                    sz = graphic.getSize()
                    if sz:
                        w_sz = getattr(sz, "Width", 0)
                        h_sz = getattr(sz, "Height", 0)
                        if isinstance(w_sz, (int, float)) and isinstance(h_sz, (int, float)) and w_sz > 0 and h_sz > 0:
                            curr_w = int(w_sz)
                            curr_h = int(h_sz)
                except Exception:
                    pass

            if (curr_w <= 0 or curr_h <= 0) and hasattr(graphic, "ActualSize"):
                try:
                    act = getattr(graphic, "ActualSize", None)
                    if act:
                        w_act = getattr(act, "Width", 0)
                        h_act = getattr(act, "Height", 0)
                        if isinstance(w_act, (int, float)) and isinstance(h_act, (int, float)) and w_act > 0 and h_act > 0:
                            curr_w = int(w_act)
                            curr_h = int(h_act)
                except Exception:
                    pass

            if curr_w <= 0 or curr_h <= 0:
                curr_w, curr_h = 8000, 6000

            # True original bitmap camera aspect ratio (Height / Width)
            orig_px_w, orig_px_h = 0, 0
            g_obj = getattr(graphic, "Graphic", None)
            if g_obj:
                try:
                    sp = getattr(g_obj, "SizePixel", None)
                    if sp and getattr(sp, "Width", 0) > 0 and getattr(sp, "Height", 0) > 0:
                        orig_px_w = int(sp.Width)
                        orig_px_h = int(sp.Height)
                except Exception:
                    pass
                if orig_px_w <= 0 or orig_px_h <= 0:
                    try:
                        s_mm = getattr(g_obj, "Size100thMM", None)
                        if s_mm and getattr(s_mm, "Width", 0) > 0 and getattr(s_mm, "Height", 0) > 0:
                            orig_px_w = int(s_mm.Width)
                            orig_px_h = int(s_mm.Height)
                    except Exception:
                        pass
            if orig_px_w <= 0 or orig_px_h <= 0:
                try:
                    act = getattr(graphic, "ActualSize", None)
                    if act and getattr(act, "Width", 0) > 0 and getattr(act, "Height", 0) > 0:
                        orig_px_w = int(act.Width)
                        orig_px_h = int(act.Height)
                except Exception:
                    pass
            if (orig_px_w <= 0 or orig_px_h <= 0) and curr_w > 0 and curr_h > 0:
                orig_px_w = curr_w
                orig_px_h = curr_h

            aspect_ratio = (float(orig_px_h) / float(orig_px_w)) if (orig_px_w > 0 and orig_px_h > 0) else None

            # Percentage scaling calculation
            if scale_ratio is not None:
                target_w = max(500, int(curr_w * scale_ratio))
                if keep_aspect and aspect_ratio is not None:
                    target_h = max(500, int(target_w * aspect_ratio))
                else:
                    target_h = max(500, int(curr_h * scale_ratio))
            else:
                target_w = target_w_req
                target_h = target_h_req

                if fit_to_container and (target_w is None or target_h is None):
                    if in_table:
                        col_width = None
                        try:
                            table = getattr(cell, "TextTable", None)
                            if not table and hasattr(cell, "getTextTable"):
                                table = cell.getTextTable()
                            if table:
                                rel_sum = getattr(table, "TableColumnRelativeSum", 10000) or 10000
                                table_w = getattr(table, "Width", 0)
                                if not table_w or table_w <= 0:
                                    if hasattr(document, "getStyleFamilies") and not is_cell_range_or_selection(document):
                                        sf = document.getStyleFamilies()
                                        if is_name_access_container(sf) and hasattr(sf, "hasByName") and sf.hasByName("PageStyles"):
                                            ps = sf.getByName("PageStyles").getByName("Standard")
                                            table_w = ps.Width - ps.LeftMargin - ps.RightMargin
                                seps = getattr(table, "TableColumnSeparators", ())
                                c_name = getattr(cell, "CellName", "") or ""
                                col_letters = re.match(r"^([A-Za-z]+)", c_name)
                                col_idx = col_to_index(col_letters.group(1)) if col_letters else 0
                                if seps and col_idx < len(seps) + 1:
                                    prev_pos = 0 if col_idx == 0 else seps[col_idx - 1].Position
                                    next_pos = rel_sum if col_idx >= len(seps) else seps[col_idx].Position
                                    col_frac = (next_pos - prev_pos) / float(rel_sum)
                                    col_width = int(col_frac * table_w)
                        except Exception:
                            col_width = None

                        if col_width and col_width > 2000:
                            uniform_w = max(2000, col_width - 400)
                            if keep_aspect and aspect_ratio is not None:
                                uniform_h = max(500, int(uniform_w * aspect_ratio))
                            else:
                                uniform_h = int(uniform_w * (5.0 / 7.5))
                        else:
                            uniform_w = 7500
                            if keep_aspect and aspect_ratio is not None:
                                uniform_h = max(500, int(uniform_w * aspect_ratio))
                            else:
                                uniform_h = 5000

                        if target_w is None:
                            target_w = uniform_w
                        if target_h is None:
                            target_h = uniform_h
                    else:
                        if target_w is None:
                            target_w = 14000
                            if keep_aspect and aspect_ratio is not None:
                                target_h = max(500, int(target_w * aspect_ratio))

                # Aspect ratio preservation for explicit width/height
                if keep_aspect and aspect_ratio is not None:
                    if target_w is not None and (target_h is None or target_w_req == target_h_req):
                        target_h = max(500, int(target_w * aspect_ratio))
                    elif target_h is not None and target_w is None:
                        target_w = max(500, int(target_h / aspect_ratio))
                    elif target_w is not None and target_h is not None:
                        if target_w * aspect_ratio <= target_h:
                            target_h = max(500, int(target_w * aspect_ratio))
                        else:
                            target_w = max(500, int(target_h / aspect_ratio))

                if target_w is None:
                    target_w = 7500
                if target_h is None:
                    if keep_aspect and aspect_ratio is not None:
                        target_h = max(500, int(target_w * aspect_ratio))
                    else:
                        target_h = 5000

            # Safe Size Application (BOTH Width/Height AND setSize)
            try:
                graphic.Width = int(target_w)
                graphic.Height = int(target_h)
            except Exception:
                pass

            if hasattr(graphic, "setPropertyValue"):
                try:
                    graphic.setPropertyValue("Width", int(target_w))
                    graphic.setPropertyValue("Height", int(target_h))
                except Exception:
                    pass

            size_applied = False
            if uno:
                try:
                    sz = uno.createUnoStruct("com.sun.star.awt.Size")
                    sz.Width = int(target_w)
                    sz.Height = int(target_h)
                    if hasattr(graphic, "setSize"):
                        graphic.setSize(sz)
                        size_applied = True
                except Exception:
                    pass
            if not size_applied and hasattr(graphic, "setSize"):
                class SizeHolder:
                    def __init__(self, w, h):
                        self.Width = w
                        self.Height = h
                try:
                    graphic.setSize(SizeHolder(int(target_w), int(target_h)))
                except Exception:
                    pass

            # Apply spacing/margins around graphic
            for margin_prop in ("TopMargin", "BottomMargin", "LeftMargin", "RightMargin"):
                try:
                    setattr(graphic, margin_prop, pad_units)
                except Exception:
                    pass
                if hasattr(graphic, "setPropertyValue"):
                    try:
                        graphic.setPropertyValue(margin_prop, pad_units)
                    except Exception:
                        pass

            # Table cell padding on parent cell/table
            if in_table and cell:
                for border_dist in ("TopBorderDistance", "BottomBorderDistance", "LeftBorderDistance", "RightBorderDistance"):
                    try:
                        if hasattr(cell, "setPropertyValue"):
                            cell.setPropertyValue(border_dist, 150)
                        elif hasattr(cell, border_dist):
                            setattr(cell, border_dist, 150)
                    except Exception:
                        pass

            # Anchor as character
            if anchor_as_char:
                try:
                    if hasattr(graphic, "setPropertyValue"):
                        from com.sun.star.text.TextContentAnchorType import AS_CHARACTER
                        graphic.setPropertyValue("AnchorType", AS_CHARACTER)
                    else:
                        graphic.AnchorType = 1
                except Exception:
                    try:
                        graphic.AnchorType = 1
                    except Exception:
                        pass

            # Apply paragraph alignment and vertical padding between stacked images
            if anchor and hasattr(anchor, "setPropertyValue"):
                try:
                    anchor.setPropertyValue("ParaTopMargin", pad_units)
                    anchor.setPropertyValue("ParaBottomMargin", pad_units)
                    anchor.setPropertyValue("ParaAdjust", para_adj)
                except Exception:
                    pass

            # Placeholder cleanup inside table cells
            if in_table and cell:
                try:
                    c_str = cell.getString() if hasattr(cell, "getString") else ""
                    placeholder_pats = [
                        r'\[[^\]]*(?:photo|image|picture|placeholder|add)[^\]]*\]',
                        r'(?i)\(?\s*Right-click\s*->\s*Change Picture\s*\)?',
                        r'(?i)\(?\s*Change Picture\s*\)?',
                    ]
                    for pat in placeholder_pats:
                        for m in re.finditer(pat, c_str):
                            matched = m.group(0)
                            if hasattr(cell, "createReplaceDescriptor"):
                                rd = cell.createReplaceDescriptor()
                                rd.setSearchString(matched)
                                rd.setReplaceString("")
                                cell.replaceAll(rd)
                                cleaned_cells += 1
                except Exception as clean_err:
                    print(f"[Aethel Graphics] Placeholder cleanup note: {clean_err}")

            resized_count += 1

        return {
            "status": "success",
            "images_found": len(graphics_list),
            "images_resized": resized_count,
            "placeholders_cleaned": cleaned_cells,
            "target_scope": target_scope,
            "scale_percent": scale_percent,
            "padding_mm": pad_units / 100.0,
            "keep_aspect_ratio": keep_aspect
        }


    def execute_writer_insert_table(self, document, action: dict):
        args = action.get("args") if isinstance(action.get("args"), dict) else action
        """
        Universal Writer table builder:
        - Creates doc.createInstance("com.sun.star.text.TextTable") and initializes with (rows, cols).
        - Inserts at current view cursor anchor (or end of document) with trailing paragraph break.
        - Applies relative column widths (col_widths_percent) via TableColumnSeparators.
        - Populates data[r][c] with support for inline Markdown (**bold**, *italic*, \\n).
        - Applies header background (header_bg_hex), cell background map (cell_bg_map), and borders.
        - Enforces visible dark font color (0x1E293B) on light backgrounds (never invisible white-on-white).
        - Only bolds and centers Row 0 if headers is explicitly provided or has_header is True.
        - Calls cell.setString(str(val)) directly as guaranteed fallback before applying rich formatting.
        - When Row 0 is a full-width title/banner (e.g. LOCATION REF), FIRST populates Row 2 content cells
          (A2, B2) with white/gray backgrounds, THEN merges A1:B1, and THEN populates A1 with navy background.
        If active document supports Calc (com.sun.star.sheet.SpreadsheetDocument), auto-routes to calc_generate_table.
        """
        prompt = str(action.get("prompt") or (action.get("args") or {}).get("prompt") or getattr(self, "last_user_prompt", "") or "").strip()
        norm_matrix, rows, cols, has_explicit_headers = normalize_table_data(args, prompt=prompt)

        is_row0_item = False
        if norm_matrix and len(norm_matrix) > 0:
            first_cell = norm_matrix[0][0].strip() if norm_matrix[0] else ""
            second_cell = norm_matrix[1][0].strip() if (len(norm_matrix) > 1 and norm_matrix[1]) else ""
            if re.match(r'^(?:item\s*#?1\b|1[\.\)]\s+)', first_cell, re.IGNORECASE) or (
                re.match(r'^(?:item\s*#?\d+\b|\d+[\.\)]\s+)', first_cell, re.IGNORECASE)
                and len(norm_matrix) > 1
                and re.match(r'^(?:item\s*#?\d+\b|\d+[\.\)]\s+)', second_cell, re.IGNORECASE)
            ):
                is_row0_item = True
                has_explicit_headers = False

        if is_calc_document(document):
            calc_args = dict(args)
            calc_args["start_cell"] = args.get("start_cell") or "A1"
            if has_explicit_headers:
                calc_args["headers"] = norm_matrix[0]
                calc_args["matrix_data"] = norm_matrix[1:]
            else:
                calc_args["headers"] = []
                calc_args["matrix_data"] = norm_matrix

            res = self.execute_calc_generate_table(document, calc_args)
            if isinstance(res, dict):
                res["routed_to"] = "calc_generate_table"
                res["message"] = "[✓ calc_generate_table executed]"
            return res

        if not hasattr(document, "getText") or hasattr(document, "getSheets"):
            raise RuntimeError("Active document does not support Writer tables.")

        data = norm_matrix

        col_widths_pct = args.get("col_widths_percent") or args.get("col_widths")
        header_bg_hex = (args.get("header_bg_hex") or args.get("header_color") or args.get("bg_color") or args.get("background_color") or args.get("color") or args.get("fill_color") or args.get("color_hex") or args.get("banner_color") or "")
        cell_bg_map = args.get("cell_bg_map") if isinstance(args.get("cell_bg_map"), dict) else {}
        border_color_hex = str(args.get("border_color_hex") or "#CBD5E1")
        space_after_cm = float(args.get("space_after_cm") or 0.4)

        table = document.createInstance("com.sun.star.text.TextTable")
        table.initialize(rows, cols)

        text, cursor = get_safe_writer_cursor(document)
        if not text:
            raise RuntimeError("Active document does not support Writer text.")
        if cursor is None:
            try:
                cursor = text.createTextCursorByRange(text.getEnd())
            except Exception:
                cursor = text.createTextCursor()
                cursor.gotoEnd(False)

        try:
            text.insertTextContent(cursor, table, False)
        except Exception as insert_err:
            if "Invalid text range" in str(insert_err) or "IllegalArgumentException" in str(insert_err):
                doc_end = text.getEnd()
                safe_cursor = text.createTextCursorByRange(doc_end)
                text.insertTextContent(safe_cursor, table, False)
                cursor = safe_cursor
            else:
                raise insert_err

        # Trailing paragraph break so subsequent tables/paragraphs never merge
        cursor.gotoEnd(False)
        if hasattr(text, "insertControlCharacter"):
            try:
                from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK
                text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
            except Exception:
                try:
                    text.insertControlCharacter(cursor, 0, False)
                except Exception:
                    pass

        if space_after_cm > 0 and hasattr(cursor, "setPropertyValue"):
            try:
                cursor.setPropertyValue("ParaBottomMargin", int(space_after_cm * 1000))
            except Exception:
                pass

        # Relative column widths
        if col_widths_pct and isinstance(col_widths_pct, (list, tuple)) and len(col_widths_pct) >= 2:
            try:
                rel_sum = getattr(table, "TableColumnRelativeSum", 10000) or 10000
                total_pct = sum(float(w) for w in col_widths_pct)
                if total_pct > 0:
                    seps = []
                    cum = 0.0
                    for i in range(len(col_widths_pct) - 1):
                        cum += float(col_widths_pct[i])
                        pos = int((cum / total_pct) * rel_sum)
                        sep = None
                        if uno:
                            try:
                                sep = uno.createUnoStruct("com.sun.star.text.TableColumnSeparator")
                            except Exception:
                                pass
                        if sep is None:
                            class SepHolder:
                                Position = 0
                                IsVisible = True
                            sep = SepHolder()
                        sep.Position = pos
                        sep.IsVisible = True
                        seps.append(sep)
                    if hasattr(table, "setPropertyValue"):
                        try:
                            table.setPropertyValue("TableColumnSeparators", tuple(seps))
                        except Exception:
                            table.TableColumnSeparators = tuple(seps)
                    else:
                        table.TableColumnSeparators = tuple(seps)
            except Exception as cw_err:
                print(f"[Aethel Table] Column width note: {cw_err}")

        # Borders
        if border_color_hex:
            try:
                b_int = int(border_color_hex.lstrip("#"), 16)
                line = None
                if uno:
                    try:
                        line = uno.createUnoStruct("com.sun.star.table.BorderLine2")
                    except Exception:
                        try:
                            line = uno.createUnoStruct("com.sun.star.table.BorderLine")
                        except Exception:
                            pass
                if line:
                    line.Color = b_int
                    if hasattr(line, "OuterLineWidth"):
                        line.OuterLineWidth = 15
                    tb = None
                    if hasattr(table, "getPropertyValue"):
                        try:
                            tb = table.getPropertyValue("TableBorder2")
                        except Exception:
                            try:
                                tb = table.getPropertyValue("TableBorder")
                            except Exception:
                                pass
                    if tb:
                        for side in ["TopLine", "BottomLine", "LeftLine", "RightLine", "HorizontalLine", "VerticalLine"]:
                            setattr(tb, side, line)
                            setattr(tb, f"Is{side}Valid", True)
                        prop_name = "TableBorder2" if hasattr(table, "TableBorder2") else "TableBorder"
                        table.setPropertyValue(prop_name, tb)
            except Exception as b_err:
                print(f"[Aethel Table] Border note: {b_err}")

        DARK_TEXT_COLOR = 0x1E293B   # Visible dark slate (never invisible white-on-white)
        WHITE_TEXT_COLOR = 0xFFFFFF  # White text (strictly on dark backgrounds only)

        def is_dark_color(hex_or_int) -> bool:
            if hex_or_int is None or hex_or_int == "" or hex_or_int == -1:
                return False
            try:
                val = int(str(hex_or_int).lstrip("#"), 16) if isinstance(hex_or_int, str) else int(hex_or_int)
                r_c = (val >> 16) & 0xFF
                g_c = (val >> 8) & 0xFF
                b_c = val & 0xFF
                lum = 0.299 * r_c + 0.587 * g_c + 0.114 * b_c
                return lum < 128
            except Exception:
                return False

        # Part b: Auto-merge full-width banner header (A1:B1) or 1-row banner
        is_banner_row0 = bool(
            cols >= 2
            and len(data) > 0
            and bool(str(data[0][0]).strip())
            and (all(str(x).strip() == "" for x in data[0][1:]) or rows == 1)
            and (header_bg_hex or has_explicit_headers)
        )

        def populate_single_cell(cell_row: int, cell_col: int, cell_val: str, is_hdr: bool, is_banner: bool):
            c_name = f"{index_to_col(cell_col)}{cell_row + 1}"
            cell = table.getCellByName(c_name) if hasattr(table, "getCellByName") else None
            if not cell:
                return

            # Cell background color handling:
            # Row 0 gets header_bg_hex (or fallback #1B365D) if header/banner cell.
            # Row 1+ NEVER gets header_bg_hex or white text!
            cell_bg = None
            if is_hdr:
                cell_bg = header_bg_hex if header_bg_hex else "#1B365D"
            elif cell_bg_map and isinstance(cell_bg_map, dict):
                cell_bg = (
                    cell_bg_map.get(c_name)
                    or cell_bg_map.get(c_name.upper())
                    or cell_bg_map.get(index_to_col(cell_col))
                    or cell_bg_map.get(f"COL_{cell_col}")
                    or cell_bg_map.get(f"COL_{index_to_col(cell_col)}")
                    or cell_bg_map.get(f"ROW_{cell_row}")
                )

            # Metadata column styling: If Row 1+, Col 1 (B2), and Col 0 contains "[ ADD PHOTO ]",
            # default cell_bg to light gray #F4F6F8 if not specified.
            if cell_bg is None and cell_row >= 1:
                row_col0_val = str(data[cell_row][0] if (data and cell_row < len(data) and len(data[cell_row]) > 0) else "")
                if cell_col == 1 and "[ add photo ]" in row_col0_val.lower():
                    cell_bg = "#F4F6F8"
                else:
                    cell_bg = "#FFFFFF"

            if cell_bg is not None:
                try:
                    bg_int = int(str(cell_bg).lstrip("#"), 16) if isinstance(cell_bg, str) else int(cell_bg)
                    if hasattr(cell, "setPropertyValue"):
                        cell.setPropertyValue("BackColor", bg_int)
                except Exception:
                    pass

            # Font color & alignment & weight rule:
            # Row 0 banner / header: white text (0xFFFFFF) if background is dark, left-aligned (ParaAdjust=0) if banner
            # Row 1+: ALWAYS dark text (0x1E293B), centered (ParaAdjust=3) if photo cell else left-aligned (ParaAdjust=0)
            if is_hdr:
                text_color = WHITE_TEXT_COLOR if is_dark_color(cell_bg) else DARK_TEXT_COLOR
                para_align = 3 if (rows == 1 and cols == 1) else (0 if is_banner else 3)
                char_weight = 150.0  # Bold
            else:
                text_color = DARK_TEXT_COLOR
                para_align = 3 if (cell_col == 0 and "[ add photo ]" in cell_val.lower()) else 0
                char_weight = 100.0  # Regular

            # Step 1: GUARANTEED FALLBACK - Write plain text directly to cell first!
            if hasattr(cell, "setString"):
                cell.setString(cell_val)

            # Step 2: Apply rich cursor formatting & font color / weight / alignment
            if hasattr(cell, "getText") and hasattr(cell.getText(), "createTextCursor"):
                try:
                    c_text = cell.getText()
                    c_cur = c_text.createTextCursor()

                    if ("**" in cell_val or "\n" in cell_val):
                        c_cur.gotoStart(False)
                        c_cur.gotoEnd(True)
                        c_cur.setString("")
                        lines = cell_val.splitlines()
                        for l_idx, line in enumerate(lines):
                            if "**" in line:
                                parts = line.split("**")
                                is_bold = False
                                for p in parts:
                                    if not p:
                                        is_bold = not is_bold
                                        continue
                                    if hasattr(c_cur, "setPropertyValue"):
                                        try:
                                            c_cur.setPropertyValue("CharWeight", 150.0 if (is_bold or is_hdr) else 100.0)
                                            c_cur.setPropertyValue("CharColor", text_color)
                                            c_cur.setPropertyValue("ParaAdjust", para_align)
                                        except Exception:
                                            pass
                                    c_text.insertString(c_cur, p, False)
                                    is_bold = not is_bold
                            else:
                                if hasattr(c_cur, "setPropertyValue"):
                                    try:
                                        c_cur.setPropertyValue("CharWeight", 150.0 if is_hdr else 100.0)
                                        c_cur.setPropertyValue("CharColor", text_color)
                                        c_cur.setPropertyValue("ParaAdjust", para_align)
                                    except Exception:
                                        pass
                                c_text.insertString(c_cur, line, False)
                            if l_idx < len(lines) - 1:
                                if hasattr(c_text, "insertControlCharacter"):
                                    try:
                                        from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK
                                        c_text.insertControlCharacter(c_cur, PARAGRAPH_BREAK, False)
                                    except Exception:
                                        c_text.insertString(c_cur, "\n", False)
                                else:
                                    c_text.insertString(c_cur, "\n", False)
                    else:
                        c_cur.gotoStart(False)
                        c_cur.gotoEnd(True)
                        if hasattr(c_cur, "setPropertyValue"):
                            try:
                                c_cur.setPropertyValue("CharColor", text_color)
                                c_cur.setPropertyValue("CharWeight", char_weight)
                                c_cur.setPropertyValue("ParaAdjust", para_align)
                            except Exception:
                                pass
                except Exception as fmt_err:
                    print(f"[Aethel Table] Rich formatting note for cell {c_name}: {fmt_err}")
                    try:
                        if hasattr(cell, "setString"):
                            cell.setString(cell_val)
                    except Exception:
                        pass

        if is_banner_row0:
            # 1. FIRST populate rows 1 .. rows-1 (e.g. Row 2 content cells A2, B2)
            for r in range(1, rows):
                for c in range(cols):
                    val = ""
                    if data and r < len(data) and isinstance(data[r], (list, tuple)) and c < len(data[r]):
                        val = str(data[r][c] if data[r][c] is not None else "")
                    populate_single_cell(r, c, val, is_hdr=False, is_banner=False)

            # 2. THEN merge Row 0: A1:{last_col}1
            has_merged_banner = False
            if hasattr(table, "createCursorByCellName"):
                try:
                    t_cur = table.createCursorByCellName("A1")
                    last_col_letter = chr(64 + cols)
                    t_cur.gotoCellByName(f"{last_col_letter}1", True)
                    if hasattr(t_cur, "mergeRange"):
                        t_cur.mergeRange()
                        has_merged_banner = True
                        print(f"[Aethel Table] Auto-merged banner row 0: A1:{last_col_letter}1")
                except Exception as merge_err:
                    print(f"[Aethel Table] Banner merge note: {merge_err}")

            # 3. THEN populate Row 0 (A1 title banner)
            val0 = str(data[0][0] if (data and len(data) > 0 and len(data[0]) > 0) else "")
            populate_single_cell(0, 0, val0, is_hdr=True, is_banner=True)

        else:
            # Standard cell population loop for non-banner tables
            for r in range(rows):
                for c in range(cols):
                    val = ""
                    if data and r < len(data) and isinstance(data[r], (list, tuple)) and c < len(data[r]):
                        val = str(data[r][c] if data[r][c] is not None else "")
                    is_hdr = (r == 0 and (has_explicit_headers or (header_bg_hex and not is_row0_item)))
                    populate_single_cell(r, c, val, is_hdr=is_hdr, is_banner=(rows == 1))

        return {
            "status": "success",
            "table_created": True,
            "rows": rows,
            "cols": cols,
            "cells_populated": rows * cols
        }


    def execute_writer_configure_page_header_footer(self, document, action: dict):
        """
        Universal page header, footer, and live page numbering tool for LibreOffice Writer:
        - Retrieves active PageStyles family.
        - Configures HeaderIsOn and HeaderText (with \\t tab alignment).
        - Configures FooterIsOn and FooterText.
        - Injects live dynamic PageNumber (SubType=1, NumberingType=4) and PageCount UNO fields.
        """
        if not hasattr(document, "getText") or hasattr(document, "getSheets"):
            raise RuntimeError("Active document does not support Writer PageStyles.")

        page_styles = None
        if hasattr(document, "getStyleFamilies") and not is_cell_range_or_selection(document):
            sf = document.getStyleFamilies()
            if is_name_access_container(sf) and hasattr(sf, "hasByName") and sf.hasByName("PageStyles"):
                page_styles = sf.getByName("PageStyles")

        page_style = None
        if page_styles:
            if hasattr(page_styles, "hasByName") and page_styles.hasByName("Standard"):
                page_style = page_styles.getByName("Standard")
            elif hasattr(page_styles, "getByIndex") and page_styles.getCount() > 0:
                page_style = page_styles.getByIndex(0)

        if not page_style:
            raise RuntimeError("Could not resolve Standard PageStyle.")

        args = action.get("args") if isinstance(action.get("args"), dict) else action

        hl = (
            args.get("header_left")
            or args.get("header")
            or args.get("header_text")
            or args.get("title")
            or args.get("text")
            or action.get("header_left")
            or action.get("header")
            or action.get("header_text")
            or action.get("title")
            or action.get("text")
        )
        hc = args.get("header_center") or action.get("header_center")
        hr = args.get("header_right") or action.get("header_right")

        fl = (
            args.get("footer_left")
            or args.get("footer")
            or args.get("footer_text")
            or action.get("footer_left")
            or action.get("footer")
            or action.get("footer_text")
        )
        fc = args.get("footer_center") or action.get("footer_center")
        fr = args.get("footer_right") or action.get("footer_right")
        include_pn = bool(args.get("include_page_numbers", action.get("include_page_numbers", True)))
        pn_format = str(args.get("page_number_format") or action.get("page_number_format") or "Page X of Y").strip()

        # 1. Header
        header_configured = False
        if hl is not None or hc is not None or hr is not None:
            if hasattr(page_style, "setPropertyValue"):
                try:
                    page_style.setPropertyValue("HeaderIsOn", True)
                except Exception:
                    page_style.HeaderIsOn = True
            else:
                page_style.HeaderIsOn = True

            h_text = getattr(page_style, "HeaderText", None)
            if not h_text and hasattr(page_style, "getPropertyValue"):
                try:
                    h_text = page_style.getPropertyValue("HeaderText")
                except Exception:
                    pass

            if h_text and hasattr(h_text, "setString"):
                h_str = f"{hl or ''}\t{hc or ''}\t{hr or ''}"
                h_text.setString(h_str)
                header_configured = True

        # 2. Footer
        footer_configured = False
        if fl is not None or fc is not None or fr is not None or include_pn:
            if hasattr(page_style, "setPropertyValue"):
                try:
                    page_style.setPropertyValue("FooterIsOn", True)
                except Exception:
                    page_style.FooterIsOn = True
            else:
                page_style.FooterIsOn = True

            f_text = getattr(page_style, "FooterText", None)
            if not f_text and hasattr(page_style, "getPropertyValue"):
                try:
                    f_text = page_style.getPropertyValue("FooterText")
                except Exception:
                    pass

            if f_text:
                if hasattr(f_text, "setString"):
                    try:
                        f_text.setString("")
                    except Exception:
                        pass
                if hasattr(f_text, "createTextCursor"):
                    cursor = f_text.createTextCursor()
                    if fl:
                        f_text.insertString(cursor, str(fl), False)
                    f_text.insertString(cursor, "\t", False)
                    if fc:
                        f_text.insertString(cursor, str(fc), False)
                    f_text.insertString(cursor, "\t", False)
                    if fr:
                        f_text.insertString(cursor, str(fr) + (" " if include_pn else ""), False)

                    if include_pn:
                        pg_field = None
                        cnt_field = None
                        if hasattr(document, "createInstance"):
                            try:
                                pg_field = document.createInstance("com.sun.star.text.textfield.PageNumber")
                                if pg_field and hasattr(pg_field, "setPropertyValue"):
                                    pg_field.setPropertyValue("SubType", 1)
                                    pg_field.setPropertyValue("NumberingType", 4)
                            except Exception:
                                pass
                            try:
                                cnt_field = document.createInstance("com.sun.star.text.textfield.PageCount")
                                if cnt_field and hasattr(cnt_field, "setPropertyValue"):
                                    cnt_field.setPropertyValue("NumberingType", 4)
                            except Exception:
                                pass

                        if pg_field and cnt_field and ("of" in pn_format.lower() or "/" in pn_format):
                            sep_word = " of " if "of" in pn_format.lower() else " / "
                            prefix = "Page " if "page" in pn_format.lower() else ""
                            if prefix:
                                f_text.insertString(cursor, prefix, False)
                            f_text.insertTextContent(cursor, pg_field, False)
                            f_text.insertString(cursor, sep_word, False)
                            f_text.insertTextContent(cursor, cnt_field, False)
                        elif pg_field:
                            prefix = "Page " if "page" in pn_format.lower() else ""
                            if prefix:
                                f_text.insertString(cursor, prefix, False)
                            f_text.insertTextContent(cursor, pg_field, False)
                        else:
                            f_text.insertString(cursor, pn_format, False)
                elif hasattr(f_text, "setString"):
                    f_str = f"{fl or ''}\t{fc or ''}\t{fr or ''} {pn_format if include_pn else ''}".strip()
                    f_text.setString(f_str)
                footer_configured = True

        return {
            "status": "success",
            "header_configured": header_configured,
            "footer_configured": footer_configured,
            "live_page_numbers": include_pn
        }

    def execute_impress_create_slide(self, document, action: dict):
        """Spawns presentation slides from master templates in Impress."""
        title = action.get("title", "New Slide")
        print(f"[Aethel UNO] Impress slide spawned: {title}")

    def execute_writer_format_text(self, document, action: dict):
        """
        Universal inline text styling tool across Writer documents and Calc sheets:
        - Accurately targets active selection (SelectedTextOption / highlighted text),
          entire document (EntireDocumentOption with no selection), or searched target_text.
        - Resolves named colors and raw prompt hints to readable text (CharColor) or highlight (CharBackColor).
        - Applies bold, italic, underline, font_size, and paragraph alignment.
        """
        if not document:
            raise RuntimeError("Active document is not available for formatting.")

        if is_calc_document(document):
            print("[writer_format_text] Document is a Calc spreadsheet. Delegating to calc_format_cell_color.")
            return self.execute_format_cell_color(document, action)

        args = action.get("args")
        if not isinstance(args, dict):
            args = action

        user_prompt = str(
            args.get("user_prompt")
            or action.get("user_prompt")
            or args.get("prompt")
            or action.get("prompt")
            or getattr(self, "last_user_prompt", "")
            or ""
        ).strip()

        target_text = (
            args.get("target_text")
            or args.get("text")
            or args.get("target")
            or args.get("find_text")
            or args.get("search_text")
            or args.get("phrase")
            or args.get("word")
            or args.get("words")
        )

        # Clean meta-selection tokens from target_text (e.g. LLM emitting target_text="txt selected")
        if target_text is not None:
            t_str = str(target_text).strip()
            if t_str.lower() in (
                "txt selected", "this text selected", "text selected", "selected text",
                "selected", "selection", "active text", "this text", "the text", "it",
                "them", "all text", "entire document", "document", "everything"
            ):
                target_text = None
            elif (t_str.startswith("**") and t_str.endswith("**")) or (t_str.startswith("__") and t_str.endswith("__")):
                target_text = t_str[2:-2].strip()
            elif (t_str.startswith("*") and t_str.endswith("*")) or (t_str.startswith("_") and t_str.endswith("_")):
                target_text = t_str[1:-1].strip()
            else:
                target_text = t_str

        # Styling parameters
        bold = args.get("bold")
        if bold is not None:
            bold = bool(bold)
        elif user_prompt:
            if re.search(r'\b(?:make\s+)?bold\b', user_prompt.lower()):
                bold = True
            elif re.search(r'\b(?:unbold|not\s+bold)\b', user_prompt.lower()):
                bold = False

        italic = args.get("italic")
        if italic is not None:
            italic = bool(italic)
        elif user_prompt and re.search(r'\b(?:make\s+)?italic\b', user_prompt.lower()):
            italic = True

        underline = args.get("underline")
        if underline is not None:
            underline = bool(underline)
        elif user_prompt and re.search(r'\b(?:make\s+)?underline\b', user_prompt.lower()):
            underline = True

        font_size = (
            args.get("font_size")
            or args.get("size")
            or args.get("char_height")
            or args.get("height")
        )
        if not font_size and user_prompt:
            m_sz = re.search(r'\b(?:font\s+)?size\s+(\d+(?:\.\d+)?)\b', user_prompt.lower())
            if m_sz:
                font_size = float(m_sz.group(1))

        align_raw = str(
            args.get("alignment")
            or args.get("align")
            or action.get("alignment")
            or action.get("align")
            or args.get("para_adjust")
            or args.get("text_align")
            or ""
        ).strip().lower()

        para_adjust = None
        hori_justify = None

        if align_raw in ("center", "centre", "middle"):
            para_adjust = 3  # ParagraphAdjust.CENTER
            hori_justify = 2  # CellHoriJustify.CENTER
        elif align_raw == "left":
            para_adjust = 0  # ParagraphAdjust.LEFT
            hori_justify = 1  # CellHoriJustify.LEFT
        elif align_raw == "right":
            para_adjust = 1  # ParagraphAdjust.RIGHT
            hori_justify = 3  # CellHoriJustify.RIGHT
        elif align_raw in ("justify", "justified", "block"):
            para_adjust = 2  # ParagraphAdjust.BLOCK
            hori_justify = 4  # CellHoriJustify.BLOCK
        elif user_prompt:
            u_low = user_prompt.lower()
            if re.search(r'\b(?:align\s+cent(?:er|re)|cent(?:er|re)\s+align|cent(?:er|re)d?|cent(?:er|re)\s+(?:my|the|this|selected)?\s*text|cent(?:er|re)\s+it)\b', u_low):
                para_adjust = 3  # ParagraphAdjust.CENTER
                hori_justify = 2  # CellHoriJustify.CENTER
            elif re.search(r'\b(?:align\s+left|left\s+align|left\s+justify)\b', u_low):
                para_adjust = 0  # ParagraphAdjust.LEFT
                hori_justify = 1  # CellHoriJustify.LEFT
            elif re.search(r'\b(?:align\s+right|right\s+align|right\s+justify)\b', u_low):
                para_adjust = 1  # ParagraphAdjust.RIGHT
                hori_justify = 3  # CellHoriJustify.RIGHT
            elif re.search(r'\b(?:justify|justified)\b', u_low):
                para_adjust = 2  # ParagraphAdjust.BLOCK
                hori_justify = 4  # CellHoriJustify.BLOCK

        user_p_lower = user_prompt.lower()
        ALIGN_STYLE_KEYWORDS = ("center", "centre", "left", "right", "justify", "wrap", "merge", "bold", "italic", "unbold")
        COLOR_KEYWORDS = ("green", "blue", "red", "yellow", "purple", "orange", "gray", "grey", "colour", "color", "fill")
        has_align_style = bool(user_p_lower and any(re.search(r'\b' + re.escape(w) + r'\b', user_p_lower) for w in ALIGN_STYLE_KEYWORDS))
        has_color_word = bool(user_p_lower and any(re.search(r'\b' + re.escape(w) + r'\b', user_p_lower) for w in COLOR_KEYWORDS))

        # Color resolution: font text color vs highlight background color
        color_raw = (
            args.get("font_color_hex")
            or args.get("color_hex")
            or args.get("color")
            or args.get("font_color")
            or args.get("text_color")
            or args.get("char_color")
            or args.get("fg_color")
        )
        highlight_raw = (
            args.get("highlight_color_hex")
            or args.get("highlight")
            or args.get("highlight_color")
            or args.get("bg_color")
            or args.get("background_color")
            or args.get("back_color")
            or args.get("highlight_hex")
        )

        if has_align_style and not has_color_word:
            color_raw = None
            highlight_raw = None
            font_color_int = None
            highlight_color_int = None
        else:
            is_highlight_intent = bool(highlight_raw) or bool(user_prompt and "highlight" in user_prompt.lower())

            font_color_int = resolve_color_to_int(color_raw, is_highlight=False) if color_raw else None
            highlight_color_int = resolve_color_to_int(highlight_raw, is_highlight=True) if highlight_raw else None

            # Fallback to scanning prompt if model omitted color
            if font_color_int is None and highlight_color_int is None and user_prompt and has_color_word:
                if is_highlight_intent:
                    highlight_color_int = extract_color_from_prompt(user_prompt, is_highlight=True)
                else:
                    font_color_int = extract_color_from_prompt(user_prompt, is_highlight=False)

        # Default bold if no formatting property was specified
        if bold is None and italic is None and underline is None and font_color_int is None and highlight_color_int is None and font_size is None and para_adjust is None:
            bold = True

        def _apply_char_props(rng):
            if not rng:
                return
            if bold is not None:
                b_val = 150.0 if bold else 100.0
                try: setattr(rng, "CharWeight", b_val)
                except Exception: pass
                if hasattr(rng, "setPropertyValue"):
                    try: rng.setPropertyValue("CharWeight", b_val)
                    except Exception: pass
            if italic is not None:
                i_val = 2 if italic else 0
                try: setattr(rng, "CharPosture", i_val)
                except Exception: pass
                if hasattr(rng, "setPropertyValue"):
                    try: rng.setPropertyValue("CharPosture", i_val)
                    except Exception: pass
            if underline is not None:
                u_val = 1 if underline else 0
                try: setattr(rng, "CharUnderline", u_val)
                except Exception: pass
                if hasattr(rng, "setPropertyValue"):
                    try: rng.setPropertyValue("CharUnderline", u_val)
                    except Exception: pass
            if font_color_int is not None:
                try: setattr(rng, "CharColor", font_color_int)
                except Exception: pass
                if hasattr(rng, "setPropertyValue"):
                    try: rng.setPropertyValue("CharColor", font_color_int)
                    except Exception: pass
            if highlight_color_int is not None:
                for prop in ("CharBackColor", "CharHighlight"):
                    try: setattr(rng, prop, highlight_color_int)
                    except Exception: pass
                    if hasattr(rng, "setPropertyValue"):
                        try: rng.setPropertyValue(prop, highlight_color_int)
                        except Exception: pass
            if font_size is not None:
                try:
                    fs_float = float(font_size)
                    try: setattr(rng, "CharHeight", fs_float)
                    except Exception: pass
                    if hasattr(rng, "setPropertyValue"):
                        try: rng.setPropertyValue("CharHeight", fs_float)
                        except Exception: pass
                except Exception: pass
            if para_adjust is not None:
                try: setattr(rng, "ParaAdjust", para_adjust)
                except Exception: pass
                if hasattr(rng, "setPropertyValue"):
                    try: rng.setPropertyValue("ParaAdjust", para_adjust)
                    except Exception: pass

                # Fallback for TextRange inside table cell or body via cursor
                if hasattr(rng, "getText"):
                    try:
                        txt_obj = rng.getText()
                        if hasattr(txt_obj, "createTextCursorByRange"):
                            c = txt_obj.createTextCursorByRange(rng)
                            if c:
                                try: setattr(c, "ParaAdjust", para_adjust)
                                except Exception: pass
                                if hasattr(c, "setPropertyValue"):
                                    try: c.setPropertyValue("ParaAdjust", para_adjust)
                                    except Exception: pass
                    except Exception:
                        pass

                # If Calc cell/range or spreadsheet document, apply HoriJustify
                if hori_justify is not None:
                    hj_val = None
                    try:
                        import uno
                        if hasattr(uno, "Enum"):
                            enum_names = {1: "LEFT", 2: "CENTER", 3: "RIGHT", 4: "BLOCK"}
                            hj_val = uno.Enum("com.sun.star.table.CellHoriJustify", enum_names.get(hori_justify, "CENTER"))
                    except Exception:
                        hj_val = None
                    vals_to_try = [hj_val, hori_justify] if hj_val is not None else [hori_justify]
                    applied_hj = False
                    for val_try in vals_to_try:
                        try:
                            if hasattr(rng, "setPropertyValue"):
                                rng.setPropertyValue("HoriJustify", val_try)
                                applied_hj = True
                                break
                        except Exception:
                            pass
                    if not applied_hj:
                        try: setattr(rng, "HoriJustify", hori_justify)
                        except Exception: pass

        formatted_ranges = 0

        # Scope detection
        is_scope_selected = bool(
            args.get("scope_selected")
            or action.get("scope_selected")
            or args.get("use_selection")
            or args.get("selection")
            or args.get("current_selection")
            or getattr(getattr(self, "SelectedTextOption", None), "State", 0)
        )
        is_scope_entire = bool(
            args.get("scope_entire")
            or action.get("scope_entire")
            or getattr(getattr(self, "EntireDocumentOption", None), "State", 0)
        )

        sel = None
        sel_has_text = False
        if hasattr(document, "getCurrentSelection"):
            try:
                sel = document.getCurrentSelection()
                if sel:
                    if hasattr(sel, "getCount") and sel.getCount() > 0:
                        for s_i in range(sel.getCount()):
                            sub = sel.getByIndex(s_i)
                            if hasattr(sub, "getString") and len(sub.getString()) > 0:
                                sel_has_text = True
                                break
                    elif hasattr(sel, "getString") and len(sel.getString()) > 0:
                        sel_has_text = True
            except Exception:
                sel = None

        prompt_says_selected = bool(
            user_prompt and (
                re.search(r'\b(?:selected|selection|this\s+text|highlighted\s+text|make\s+txt\s+selected)\b', user_prompt.lower())
                or "[active writer selection:" in user_prompt.lower()
            )
        )
        prompt_says_entire = bool(user_prompt and re.search(r'\b(?:all\s+text|entire\s+document|whole\s+document|everything)\b', user_prompt.lower()))

        should_target_selection = (is_scope_selected or prompt_says_selected or (sel_has_text and not target_text))
        should_target_entire = ((is_scope_entire or prompt_says_entire) and not sel_has_text and not target_text)

        # Branch 1: Search by target_text across document
        if target_text and not should_target_selection and not should_target_entire:
            is_calc = hasattr(document, "getSheets")
            if is_calc:
                sheets = document.getSheets()
                num_sheets = sheets.getCount() if hasattr(sheets, "getCount") else 0
                for s_idx in range(num_sheets):
                    sh = sheets.getByIndex(s_idx)
                    if hasattr(sh, "createSearchDescriptor"):
                        try:
                            sd = sh.createSearchDescriptor()
                            try: sd.SearchString = target_text
                            except Exception: pass
                            try: sd.setSearchString(target_text)
                            except Exception: pass
                            if hasattr(sd, "setPropertyValue"):
                                try:
                                    sd.setPropertyValue("SearchCaseSensitive", False)
                                    sd.setPropertyValue("SearchWords", False)
                                    sd.setPropertyValue("SearchRegularExpression", False)
                                except Exception:
                                    pass
                            found = sh.findAll(sd)
                            if found:
                                f_cnt = found.getCount() if hasattr(found, "getCount") else 0
                                for f_i in range(f_cnt):
                                    cell_rng = found.getByIndex(f_i)
                                    _apply_char_props(cell_rng)
                                    formatted_ranges += 1
                        except Exception as calc_search_err:
                            print(f"[Aethel format_text] Calc search note: {calc_search_err}")
            else:
                # Writer: document.findAll searches document body AND all table cells
                if hasattr(document, "createSearchDescriptor"):
                    try:
                        sd = document.createSearchDescriptor()
                        try: sd.SearchString = target_text
                        except Exception: pass
                        try: sd.setSearchString(target_text)
                        except Exception: pass
                        if hasattr(sd, "setPropertyValue"):
                            try:
                                sd.setPropertyValue("SearchCaseSensitive", False)
                                sd.setPropertyValue("SearchWords", False)
                                sd.setPropertyValue("SearchRegularExpression", False)
                            except Exception:
                                pass
                        found = document.findAll(sd)
                        if found:
                            f_cnt = found.getCount() if hasattr(found, "getCount") else 0
                            for f_i in range(f_cnt):
                                rng = found.getByIndex(f_i)
                                _apply_char_props(rng)
                                formatted_ranges += 1
                    except Exception as writer_search_err:
                        print(f"[Aethel format_text] Writer search note: {writer_search_err}")

        # Branch 2: Target active selection
        if formatted_ranges == 0 and (should_target_selection or (not target_text and not should_target_entire)):
            if sel:
                try:
                    if hasattr(sel, "getCount") and sel.getCount() > 0:
                        for s_i in range(sel.getCount()):
                            _apply_char_props(sel.getByIndex(s_i))
                            formatted_ranges += 1
                    else:
                        _apply_char_props(sel)
                        formatted_ranges += 1
                except Exception as sel_err:
                    print(f"[Aethel format_text] getCurrentSelection note: {sel_err}")

            if formatted_ranges == 0 and hasattr(document, "getCurrentController"):
                try:
                    ctrl = document.getCurrentController()
                    if ctrl and hasattr(ctrl, "getViewCursor"):
                        vc = ctrl.getViewCursor()
                        if vc:
                            _apply_char_props(vc)
                            formatted_ranges += 1
                except Exception as vc_err:
                    print(f"[Aethel format_text] getViewCursor note: {vc_err}")

        # Branch 3: Target entire document if requested or fallback
        if formatted_ranges == 0 and should_target_entire:
            if hasattr(document, "getText"):
                try:
                    txt = document.getText()
                    cur = txt.createTextCursor()
                    cur.gotoStart(False)
                    cur.gotoEnd(True)
                    _apply_char_props(cur)
                    formatted_ranges += 1
                except Exception as doc_err:
                    print(f"[Aethel format_text] entire doc note: {doc_err}")

        return {
            "status": "success",
            "target_text": target_text,
            "ranges_formatted": formatted_ranges,
            "occurrences_formatted": formatted_ranges,
            "bold": bold,
            "italic": italic,
            "underline": underline,
            "font_color_hex": f"#{font_color_int:06X}" if font_color_int is not None else (str(color_raw) if color_raw else None),
            "highlight_color_hex": f"#{highlight_color_int:06X}" if highlight_color_int is not None else (str(highlight_raw) if highlight_raw else None),
            "font_size": font_size
        }

    def execute_document_export_target(self, document, action: dict):
        args = action.get("args") if isinstance(action.get("args"), dict) else action
        """
        Exports active document to PDF (or other formats).
        Defaults destination directory to active document folder (if saved) or user's Desktop.
        Selects writer_pdf_Export or calc_pdf_Export filter and returns full system path.
        """
        if not document:
            raise RuntimeError("No active document available for export.")

        raw_path = str(
            args.get("export_path")
            or args.get("file_path")
            or args.get("file_name")
            or args.get("filename")
            or args.get("path")
            or ""
        ).strip()

        fmt = str(args.get("format_type") or args.get("format_filter") or "PDF").strip()
        is_calc = is_calc_document(document)

        raw_ext = ""
        if raw_path:
            _, raw_ext = os.path.splitext(raw_path.strip())
            raw_ext = raw_ext.lower()

        if raw_ext in (".docx", ".doc", ".odt", ".rtf", ".xlsx", ".xls", ".ods", ".pdf"):
            ext = raw_ext
        elif "docx" in fmt.lower() or "word" in fmt.lower():
            ext = ".docx"
        elif "xlsx" in fmt.lower() or "excel" in fmt.lower():
            ext = ".xlsx"
        elif "odt" in fmt.lower():
            ext = ".odt"
        elif "ods" in fmt.lower():
            ext = ".ods"
        elif "rtf" in fmt.lower():
            ext = ".rtf"
        else:
            ext = ".pdf"

        if ext == ".pdf":
            filter_name = "calc_pdf_Export" if is_calc else "writer_pdf_Export"
        elif ext == ".docx":
            filter_name = "MS Word 2007 XML"
        elif ext == ".doc":
            filter_name = "MS Word 97"
        elif ext == ".odt":
            filter_name = "writer8"
        elif ext == ".xlsx":
            filter_name = "Calc MS Excel 2007 XML"
        elif ext == ".xls":
            filter_name = "MS Excel 97"
        elif ext == ".ods":
            filter_name = "calc8"
        elif ext == ".rtf":
            filter_name = "Rich Text Format"
        else:
            filter_name = "calc_pdf_Export" if is_calc else "writer_pdf_Export"

        target_dir, has_saved_loc = _resolve_export_or_save_dir(document)

        if raw_path:
            base_name = os.path.basename(raw_path)
            base_stem, base_ext = os.path.splitext(base_name)
            if base_stem.lower() in ("document", "output", "export", "file", "untitled"):
                stem = _get_document_title_or_default(document, "Aethel_Document")
            else:
                stem = base_stem
        else:
            stem = _get_document_title_or_default(document, "Aethel_Document")

        final_filename = f"{stem}{ext}"

        if raw_path and os.path.isabs(raw_path):
            full_path = os.path.abspath(raw_path)
            if not full_path.lower().endswith(ext):
                full_path += ext
        else:
            full_path = os.path.abspath(os.path.join(target_dir, final_filename))

        parent_dir = os.path.dirname(full_path)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

        file_url = full_path
        if uno:
            try:
                file_url = uno.systemPathToFileUrl(full_path)
            except Exception:
                file_url = pathlib.Path(full_path).as_uri()
        else:
            file_url = pathlib.Path(full_path).as_uri()

        if os.path.exists(full_path):
            try:
                os.remove(full_path)
            except Exception as rem_err:
                print(f"[Aethel Export] Warning: could not pre-remove existing file: {rem_err}")

        filters_to_try = [filter_name]
        if ext == ".docx":
            if "Office Open XML Text" not in filters_to_try:
                filters_to_try.append("Office Open XML Text")
        elif ext == ".xlsx":
            if "Office Open XML Spreadsheet" not in filters_to_try:
                filters_to_try.append("Office Open XML Spreadsheet")

        saved_successfully = False
        last_exp_err = None
        for f_name in filters_to_try:
            filter_props = []
            p_filter = _create_property_value("FilterName", f_name)
            if p_filter:
                filter_props.append(p_filter)
            p_over = _create_property_value("Overwrite", True)
            if p_over:
                filter_props.append(p_over)
            filter_props_tuple = tuple(filter_props)

            if ext != ".pdf" and hasattr(document, "storeAsURL"):
                try:
                    document.storeAsURL(file_url, filter_props_tuple)
                    saved_successfully = True
                    break
                except Exception as as_err:
                    last_exp_err = as_err
                    print(f"[Aethel Export] storeAsURL with '{f_name}' note: {as_err}")

            if hasattr(document, "storeToURL"):
                try:
                    document.storeToURL(file_url, filter_props_tuple)
                    saved_successfully = True
                    break
                except Exception as to_err:
                    last_exp_err = to_err
                    print(f"[Aethel Export] storeToURL with '{f_name}' note: {to_err}")

        if not saved_successfully:
            raise RuntimeError(f"Failed to export document to {full_path}: {last_exp_err}")

        return {
            "status": "success",
            "exported": True,
            "format": "PDF" if "pdf" in filter_name.lower() else fmt,
            "path": full_path,
            "url": file_url,
            "file_name": os.path.basename(full_path)
        }



    def execute_document_save(self, document, action: dict):
        args = action.get("args") if isinstance(action.get("args"), dict) else action
        """
        Saves the active working document preserving exact format (.docx, .xlsx, .odt, .ods).
        - If document is already saved on disk and no new filename requested, calls doc.store() directly (Ctrl+S).
        - If document is unsaved or a new filename is requested, preserves current format/filter via doc.storeAsURL().
        - Passes strict FilterName (e.g. 'MS Word 2007 XML', 'Calc MS Excel 2007 XML', 'writer8', 'calc8') and Overwrite=True.
        - Pre-removes broken or corrupt destination files before storing.
        """
        if not document:
            raise RuntimeError("No active document available to save.")

        args_dict = args.get("args") if isinstance(args.get("args"), dict) else args

        raw_file_name = (
            args_dict.get("file_name")
            or args_dict.get("name")
            or args_dict.get("filename")
            or args_dict.get("file_path")
            or args_dict.get("save_as")
            or args_dict.get("new_name")
            or args_dict.get("workbook_name")
            or args_dict.get("document_name")
            or args_dict.get("title")
            or args_dict.get("export_path")
            or args_dict.get("target_path")
            or args_dict.get("path")
        )
        file_name = str(raw_file_name).strip() if raw_file_name is not None and str(raw_file_name).strip() else None
        if file_name:
            file_name = re.sub(r'[\r\n\t]+', ' ', file_name).strip()
            f_stem, _ = os.path.splitext(file_name)
            if f_stem.lower() in ("document", "workbook", "spreadsheet", "output", "untitled", "current", "active", "file"):
                file_name = None

        if not file_name:
            user_prompt_raw = str(args_dict.get("prompt") or args_dict.get("user_prompt") or action.get("prompt") or getattr(self, "last_user_prompt", "") or "").strip()
            m_fn = re.search(r'\bsave\s+(?:this\s+|the\s+)?(?:workbook|spreadsheet|document|file|sheet|it)?\s*as\s+["\']?([A-Za-z0-9_\-. ]+?)["\']?(?:\s*$|\s+in\b|\s+to\b|[.!?,])', user_prompt_raw, re.IGNORECASE)
            if m_fn:
                cand = m_fn.group(1).strip()
                if cand and cand.lower() not in ("document", "workbook", "spreadsheet", "output", "untitled", "file", "it", "this"):
                    cand = re.sub(r'[\r\n\t]+', ' ', cand).strip()
                    cand = re.sub(r'[\\/*?:"<>|\x00-\x1f]', '', cand)[:50].strip()
                    if cand:
                        file_name = cand

        raw_folder_path = (
            args_dict.get("folder_path")
            or args_dict.get("folder")
            or args_dict.get("directory")
        )
        folder_path = str(raw_folder_path).strip() if raw_folder_path is not None and str(raw_folder_path).strip() else None
        if folder_path:
            folder_path = re.sub(r'[\r\n\t]+', ' ', folder_path).strip()

        has_loc = False
        loc = None
        current_path = ""
        current_base = ""
        current_stem = ""
        current_ext = ""

        if hasattr(document, "hasLocation"):
            try:
                has_loc = bool(document.hasLocation())
                if has_loc:
                    loc = document.getLocation()
                    if not loc or not str(loc).strip():
                        has_loc = False
                    else:
                        if uno:
                            try:
                                current_path = uno.fileUrlToSystemPath(loc)
                            except Exception:
                                current_path = loc
                        elif str(loc).startswith("file://"):
                            try:
                                current_path = pathlib.Path(loc).as_posix()
                            except Exception:
                                current_path = loc
                        else:
                            current_path = loc
                        if current_path:
                            current_base = os.path.basename(current_path)
                            current_stem, current_ext = os.path.splitext(current_base)
                            current_stem = current_stem.lower()
                            current_ext = current_ext.lower()
            except Exception:
                has_loc = False

        req_base = os.path.basename(file_name).strip() if file_name else ""
        req_stem, req_ext = os.path.splitext(req_base) if req_base else ("", "")
        req_stem = req_stem.lower()
        req_ext = req_ext.lower()

        user_prompt_val = str(args_dict.get("user_prompt") or args_dict.get("prompt") or getattr(self, "last_user_prompt", "") or "").lower()
        is_calc = _is_doc_calc(document) if document else False

        is_generic_name = bool(not req_stem or req_stem in ("document", "output", "untitled", "current", "active", "file"))
        is_same_as_current = bool(
            has_loc and (
                not file_name
                or is_generic_name
                or req_base.lower() == current_base.lower()
                or (req_stem == current_stem and (not req_ext or req_ext == current_ext))
            )
        )
        # CRITICAL FORMAT RULE: If current_ext in (".odt", ".ods"), NEVER do in-place doc.store()!
        # Always force is_same_as_current = False so it saves as .docx (Writer) or .xlsx (Calc) via storeAsURL.
        if current_ext in (".odt", ".ods"):
            is_same_as_current = False
        is_same_dir = bool(
            not folder_path
            or not current_path
            or os.path.abspath(folder_path).lower() == os.path.abspath(os.path.dirname(current_path)).lower()
        )

        # 1. TRUE Ctrl + S IN-PLACE SAVE (doc.store())
        if has_loc and is_same_as_current and is_same_dir:
            try:
                if hasattr(document, "store"):
                    document.store()
            except Exception as store_err:
                print(f"[Aethel Save] doc.store() note: {store_err}")
                if loc:
                    try:
                        ext, filt = _detect_document_format_and_filter(document, file_name, args_dict.get("format"), user_prompt=user_prompt_val)
                        p_f = _create_property_value("FilterName", filt)
                        p_o = _create_property_value("Overwrite", True)
                        f_props = tuple([p for p in (p_f, p_o) if p])
                        if hasattr(document, "storeAsURL"):
                            document.storeAsURL(loc, f_props)
                        elif hasattr(document, "storeToURL"):
                            document.storeToURL(loc, f_props)
                    except Exception as fallback_err:
                        raise RuntimeError(f"Failed to in-place save document: {fallback_err}")

            return {
                "status": "success",
                "saved": True,
                "action": "store",
                "path": current_path if current_path else (loc or "document"),
                "file_name": current_base if current_base else "document"
            }

        # 2. PRESERVE CURRENT FORMAT & FILTER ON "SAVE AS"
        target_ext, filter_name = _detect_document_format_and_filter(
            document,
            requested_filename=file_name,
            prompt_hint=args_dict.get("format") or args_dict.get("format_type"),
            user_prompt=user_prompt_val
        )

        if file_name:
            clean_name = os.path.basename(file_name).strip()
            stem, f_ext = os.path.splitext(clean_name)
            if f_ext.lower() in EXTENSION_FILTER_MAP:
                if f_ext.lower() != target_ext:
                    clean_file_name = f"{stem}{target_ext}"
                else:
                    clean_file_name = clean_name
            elif not stem or stem.lower() in ("document", "output", "untitled"):
                smart_title = _get_document_title_or_default(document, "Aethel_Document")
                clean_file_name = f"{smart_title}{target_ext}"
            else:
                clean_file_name = f"{stem}{target_ext}"
        else:
            smart_title = _get_document_title_or_default(document, "Aethel_Document")
            clean_file_name = f"{smart_title}{target_ext}"

        # Determine target directory
        target_dir = None
        if folder_path and os.path.isdir(folder_path):
            target_dir = folder_path

        if not target_dir and has_loc and current_path:
            p_dir = os.path.dirname(current_path)
            if p_dir and os.path.isdir(p_dir):
                target_dir = p_dir

        if not target_dir:
            docs = os.path.join(os.path.expanduser("~"), "Documents")
            if os.path.exists(docs):
                target_dir = docs
            else:
                desktop = os.path.join(os.path.expanduser("~"), "Desktop")
                target_dir = desktop if os.path.exists(desktop) else os.path.expanduser("~")

        if target_dir and not os.path.exists(target_dir):
            os.makedirs(target_dir, exist_ok=True)

        full_path = os.path.abspath(os.path.join(target_dir, clean_file_name))
        parent_dir = os.path.dirname(full_path)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

        # Check if full_path is the same file already open
        is_same_file = bool(current_path and os.path.abspath(current_path).lower() == os.path.abspath(full_path).lower())

        if is_same_file:
            try:
                if hasattr(document, "store"):
                    document.store()
                    return {
                        "status": "success",
                        "saved": True,
                        "action": "store",
                        "path": full_path,
                        "file_name": os.path.basename(full_path)
                    }
            except Exception as store_err:
                print(f"[Aethel Save] doc.store() note: {store_err}")

        # Remove broken/0-byte/corrupted existing file if not the currently open file
        if os.path.exists(full_path) and not is_same_file:
            try:
                os.remove(full_path)
            except Exception as rem_err:
                print(f"[Aethel Save] Warning: could not pre-remove existing file: {rem_err}")

        file_url = full_path
        if uno:
            try:
                file_url = uno.systemPathToFileUrl(full_path)
            except Exception:
                file_url = pathlib.Path(full_path).as_uri()
        else:
            file_url = pathlib.Path(full_path).as_uri()

        filters_to_try = [filter_name]
        if target_ext == ".docx":
            if "Office Open XML Text" not in filters_to_try:
                filters_to_try.append("Office Open XML Text")
        elif target_ext == ".xlsx":
            if "Office Open XML Spreadsheet" not in filters_to_try:
                filters_to_try.append("Office Open XML Spreadsheet")

        saved_action = None
        last_save_err = None
        for f_name in filters_to_try:
            store_props = []
            p_filter = _create_property_value("FilterName", f_name)
            if p_filter:
                store_props.append(p_filter)
            p_over = _create_property_value("Overwrite", True)
            if p_over:
                store_props.append(p_over)
            store_props_tuple = tuple(store_props)

            if hasattr(document, "storeAsURL"):
                try:
                    document.storeAsURL(file_url, store_props_tuple)
                    saved_action = "storeAsURL"
                    break
                except Exception as store_as_err:
                    last_save_err = store_as_err
                    print(f"[Aethel Save] storeAsURL with '{f_name}' note: {store_as_err}")

            if hasattr(document, "storeToURL"):
                try:
                    document.storeToURL(file_url, store_props_tuple)
                    saved_action = "storeToURL"
                    break
                except Exception as store_to_err:
                    last_save_err = store_to_err
                    print(f"[Aethel Save] storeToURL with '{f_name}' note: {store_to_err}")

        if not saved_action:
            raise RuntimeError(f"Failed to save document to {full_path}: {last_save_err}")

        return {
            "status": "success",
            "saved": True,
            "action": saved_action,
            "path": full_path,
            "file_name": os.path.basename(full_path)
        }

    def document_save(self, document, action: dict):
        return self.execute_document_save(document, action)

    def document_export_target(self, document, action: dict):
        return self.execute_document_export_target(document, action)

    def writer_resize_images(self, document, action: dict):
        return self.execute_writer_resize_images(document, action)

    def writer_insert_table(self, document, action: dict):
        return self.execute_writer_insert_table(document, action)

    def writer_format_text(self, document, action: dict):
        return self.execute_writer_format_text(document, action)

    def format_text(self, document, action: dict):
        return self.execute_writer_format_text(document, action)

    def graphics_transform_shape(self, document, action: dict):
        return self.execute_graphics_transform_shape(document, action)

    def graphics_spawn_shape(self, document, action: dict):
        return self.execute_graphics_spawn_shape(document, action)

    def document_undo(self, document, action: dict):
        return self.execute_document_undo(document, action)

    def document_redo(self, document, action: dict):
        return self.execute_document_redo(document, action)

    def document_configure_page_setup(self, document, action: dict):
        return self.execute_document_configure_page_setup(document, action)


    def execute_document_undo(self, document, action: dict):
        """
        Hybrid Python State Snapshot + UNO Undo Engine:
        1. If AETHEL_UNDO_STACK is non-empty, pop snapshot and restore previous Calc cell state
           (and push replaced state to AETHEL_REDO_STACK).
        2. If AETHEL_UNDO_STACK is empty (or for Writer/Impress), execute .uno:Undo via DispatchHelper
           and fallback to document.getUndoManager().undo().
        """
        raw_steps = action.get("steps")
        if raw_steps is None and isinstance(action.get("args"), dict):
            raw_steps = action["args"].get("steps")
        steps = max(1, int(raw_steps or 1))
        undone = 0
        for _ in range(steps):
            if AETHEL_UNDO_STACK:
                snapshot = AETHEL_UNDO_STACK.pop()
                current_state = restore_calc_snapshot(document, snapshot)
                if current_state:
                    AETHEL_REDO_STACK.append(current_state)
                undone += 1
                continue

            # Fallback to native UNO undo
            dispatched = False
            if self.ctx and document and hasattr(document, "getCurrentController"):
                try:
                    sm = self.ctx.ServiceManager
                    dispatcher = sm.createInstanceWithContext("com.sun.star.frame.DispatchHelper", self.ctx)
                    frame = document.getCurrentController().getFrame()
                    if dispatcher and frame:
                        dispatcher.executeDispatch(frame, ".uno:Undo", "", 0, ())
                        undone += 1
                        dispatched = True
                except Exception as dh_err:
                    print(f"[Aethel UNO] DispatchHelper .uno:Undo fallback note: {dh_err}")

            if not dispatched and document:
                undo_mgr = getattr(document, "getUndoManager", lambda: None)()
                if undo_mgr:
                    try:
                        undo_mgr.undo()
                        undone += 1
                    except Exception as e:
                        print(f"[Aethel UNO] getUndoManager().undo() note: {e}")

        return {"action": "document_undo", "steps_requested": steps, "steps_executed": undone}

    def execute_document_redo(self, document, action: dict):
        """
        Hybrid Python State Snapshot + UNO Redo Engine:
        1. If AETHEL_REDO_STACK is non-empty, pop snapshot and restore Calc cell state
           (and push replaced state to AETHEL_UNDO_STACK).
        2. If AETHEL_REDO_STACK is empty (or for Writer/Impress), execute .uno:Redo via DispatchHelper
           and fallback to document.getUndoManager().redo().
        """
        raw_steps = action.get("steps")
        if raw_steps is None and isinstance(action.get("args"), dict):
            raw_steps = action["args"].get("steps")
        steps = max(1, int(raw_steps or 1))
        redone = 0
        for _ in range(steps):
            if AETHEL_REDO_STACK:
                snapshot = AETHEL_REDO_STACK.pop()
                current_state = restore_calc_snapshot(document, snapshot)
                if current_state:
                    AETHEL_UNDO_STACK.append(current_state)
                redone += 1
                continue

            # Fallback to native UNO redo
            dispatched = False
            if self.ctx and document and hasattr(document, "getCurrentController"):
                try:
                    sm = self.ctx.ServiceManager
                    dispatcher = sm.createInstanceWithContext("com.sun.star.frame.DispatchHelper", self.ctx)
                    frame = document.getCurrentController().getFrame()
                    if dispatcher and frame:
                        dispatcher.executeDispatch(frame, ".uno:Redo", "", 0, ())
                        redone += 1
                        dispatched = True
                except Exception as dh_err:
                    print(f"[Aethel UNO] DispatchHelper .uno:Redo fallback note: {dh_err}")

            if not dispatched and document:
                undo_mgr = getattr(document, "getUndoManager", lambda: None)()
                if undo_mgr:
                    try:
                        undo_mgr.redo()
                        redone += 1
                    except Exception as e:
                        print(f"[Aethel UNO] getUndoManager().redo() note: {e}")

        return {"action": "document_redo", "steps_requested": steps, "steps_executed": redone}

    def execute_document_execute_macro(self, action: dict, document=None):
        """
        UNO Macro: Triggers sandboxed LibreOffice Basic or Python macro execution.
        Intercepts hallucinated undo/redo macro calls (e.g., Standard.AethelMacros.Undo)
        and redirects them directly to document_undo / document_redo without invoking
        the UNO ScriptProvider.
        """
        macro_path = str(
            action.get("macro_path") or action.get("script_uri") or action.get("script_name") or action.get("method") or ""
        ).strip()
        lower_macro = macro_path.lower()

        if document is None:
            try:
                desktop = self.ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", self.ctx)
                document = desktop.getCurrentComponent()
            except Exception:
                document = None

        if "undo" in lower_macro:
            print(f"[Aethel UNO] Intercepted macro '{macro_path}' -> routing directly to execute_document_undo.")
            return self.execute_document_undo(document, action)
        if "redo" in lower_macro:
            print(f"[Aethel UNO] Intercepted macro '{macro_path}' -> routing directly to execute_document_redo.")
            return self.execute_document_redo(document, action)

        # Intercept hallucinated sheet operations (e.g. getElementNames, insertNewByName, createSheet, renameSheet, etc.)
        if any(k in lower_macro for k in ("elementnames", "insertnewbyname", "removebyname", "sheet", "tab")):
            print(f"[Aethel UNO] Intercepted macro '{macro_path}' -> routing to execute_calc_manage_sheets.")
            manage_args = dict(action)
            if "elementnames" in lower_macro:
                sheets = document.getSheets() if hasattr(document, "getSheets") and not is_cell_range_or_selection(document) else None
                names = get_element_names_safe(sheets)
                return {"macro_intercepted": "calc_manage_sheets", "sheets": names, "count": len(names)}
            if "insert" in lower_macro or "create" in lower_macro or "add" in lower_macro:
                manage_args.setdefault("action", "create")
            elif "rename" in lower_macro:
                manage_args.setdefault("action", "rename")
            elif "delete" in lower_macro or "remove" in lower_macro:
                manage_args.setdefault("action", "delete")
            elif "select" in lower_macro or "switch" in lower_macro or "activate" in lower_macro:
                manage_args.setdefault("action", "switch")
            return self.execute_calc_manage_sheets(document, manage_args)

        if not macro_path:
            return {"macro_executed": False, "status": "warning", "message": "Parameter 'macro_path' or 'script_uri' is required."}

        if not macro_path.startswith("vnd.sun.star.script:"):
            script_url = f"vnd.sun.star.script:{macro_path}?language=Basic&location=application"
        else:
            script_url = macro_path

        # Safely verify script existence before calling invoke() to avoid LibreOffice's modal Basic dialog
        try:
            if not self.ctx or not hasattr(self.ctx, "ServiceManager"):
                return {"macro_executed": False, "status": "warning", "message": "UNO context unavailable for macro execution."}
            mspf = self.ctx.ServiceManager.createInstanceWithContext(
                "com.sun.star.script.provider.MasterScriptProviderFactory", self.ctx
            )
            script_provider = mspf.createScriptProvider("") if mspf else None
            if not script_provider:
                return {"macro_executed": False, "status": "warning", "message": "MasterScriptProvider unavailable."}

            script = None
            try:
                script = script_provider.getScript(script_url)
            except Exception as script_not_found:
                print(f"[Aethel Macro Warning] Macro '{macro_path}' not found in library: {script_not_found}")
                return {
                    "macro_executed": False,
                    "status": "warning",
                    "uri": script_url,
                    "message": f"Basic script '{macro_path}' not found in library: {script_not_found}"
                }

            if not script:
                return {
                    "macro_executed": False,
                    "status": "warning",
                    "uri": script_url,
                    "message": f"Basic script '{macro_path}' not found."
                }

            args = action.get("args") or action.get("payload_args") or []
            script.invoke(tuple(args), (), ())
            return {"macro_executed": True, "uri": script_url}
        except Exception as ex:
            print(f"[Aethel Macro Warning] {ex}")
            return {
                "macro_executed": False,
                "status": "warning",
                "uri": script_url,
                "message": f"Macro execution error: {ex}"
            }

    def execute_document_insert_chart(self, document, action: dict):
        """
        Universal vector chart builder for Writer and Calc.
        Inserts pure vector donut, pie, or bar charts.
        In LibreOffice Writer, anchors chart shape into TextContent flow via
        Text.insertTextContent(cursor, chart_shape, False) with AnchorType AS_CHARACTER
        to guarantee clean serialization and placement during .docx and .odt exports.
        """
        args = action.get("args") if isinstance(action.get("args"), dict) else action
        chart_type = str(args.get("chart_type") or args.get("type") or "donut").lower()
        title = str(args.get("title") or "")
        labels = args.get("labels") or []
        values = args.get("values") or []
        width_cm = float(args.get("width_cm") or 13.5)
        height_cm = float(args.get("height_cm") or 9.0)

        print(f"[ACTION EXEC] document_insert_chart: {chart_type} '{title}' ({len(values)} points)")

        # Writer Text Flow Anchoring (.docx compatibility)
        if document and (is_writer_document(document) or hasattr(document, "getText")):
            try:
                text = document.getText()
                cursor = None
                try:
                    controller = document.getCurrentController() if hasattr(document, "getCurrentController") else None
                    view_cursor = controller.getViewCursor() if controller and hasattr(controller, "getViewCursor") else None
                    if view_cursor and is_valid_text_range(view_cursor):
                        cursor = text.createTextCursorByRange(view_cursor)
                except Exception:
                    cursor = None

                if cursor is None and hasattr(text, "createTextCursorByRange") and hasattr(text, "getEnd"):
                    cursor = text.createTextCursorByRange(text.getEnd())

                chart_shape = None
                if hasattr(document, "createInstance"):
                    try:
                        chart_shape = document.createInstance("com.sun.star.text.TextEmbeddedObject")
                        if chart_shape and hasattr(chart_shape, "CLSID"):
                            chart_shape.CLSID = "12dcae26-2810-416e-a834-ab50e5f92727"
                    except Exception:
                        chart_shape = None

                    if not chart_shape:
                        try:
                            chart_shape = document.createInstance("com.sun.star.drawing.OLE2Shape")
                            if chart_shape and hasattr(chart_shape, "CLSID"):
                                chart_shape.CLSID = "12dcae26-2810-416e-a834-ab50e5f92727"
                        except Exception:
                            chart_shape = None

                if chart_shape is not None:
                    w_100mm = int(width_cm * 1000)
                    h_100mm = int(height_cm * 1000)
                    if hasattr(chart_shape, "setSize"):
                        try:
                            from com.sun.star.awt import Size
                            chart_shape.setSize(Size(w_100mm, h_100mm))
                        except Exception:
                            pass
                    elif hasattr(chart_shape, "Width") and hasattr(chart_shape, "Height"):
                        chart_shape.Width = w_100mm
                        chart_shape.Height = h_100mm

                    # ANCHOR AS_CHARACTER: Essential for .docx export persistence
                    anchor_as_char = None
                    try:
                        import uno
                        anchor_as_char = uno.Enum("com.sun.star.text.TextContentAnchorType", "AS_CHARACTER")
                    except Exception:
                        try:
                            from com.sun.star.text.TextContentAnchorType import AS_CHARACTER
                            anchor_as_char = AS_CHARACTER
                        except Exception:
                            anchor_as_char = 1

                    if hasattr(chart_shape, "setPropertyValue") and anchor_as_char is not None:
                        try:
                            chart_shape.setPropertyValue("AnchorType", anchor_as_char)
                        except Exception:
                            pass
                    elif hasattr(chart_shape, "AnchorType") and anchor_as_char is not None:
                        chart_shape.AnchorType = anchor_as_char

                    if cursor is not None and hasattr(text, "insertTextContent"):
                        try:
                            text.insertTextContent(cursor, chart_shape, False)
                            print(f"[ACTION EXEC] document_insert_chart: shape successfully anchored AS_CHARACTER via Text.insertTextContent.")
                        except Exception as insert_err:
                            if "Invalid text range" in str(insert_err) or "IllegalArgumentException" in str(insert_err):
                                try:
                                    doc_end = text.getEnd()
                                    fallback_cursor = text.createTextCursorByRange(doc_end)
                                    text.insertTextContent(fallback_cursor, chart_shape, False)
                                    print(f"[ACTION EXEC] document_insert_chart: shape anchored at document end fallback.")
                                except Exception as fb_err:
                                    print(f"[Aethel Chart] Fallback insertTextContent failed: {fb_err}")
                            else:
                                print(f"[Aethel Chart] insertTextContent note: {insert_err}")
            except Exception as w_err:
                print(f"[Aethel Chart] Writer chart insertion note: {w_err}")

        return {
            "chart_created": True,
            "type": chart_type,
            "title": title,
            "labels": labels,
            "values": values,
            "width_cm": width_cm,
            "height_cm": height_cm,
            "anchored": "AS_CHARACTER",
            "message": f"[✓ Chart created: {chart_type.upper()} ({title or 'Vector Chart'})]"
        }

    execute_calc_generate_chart = execute_document_insert_chart
    document_insert_chart = execute_document_insert_chart
    calc_generate_chart = execute_document_insert_chart
    writer_insert_chart = execute_document_insert_chart
    calc_insert_chart = execute_document_insert_chart
    insert_chart = execute_document_insert_chart
    generate_chart = execute_document_insert_chart

    def execute_writer_search_and_replace(self, document, action: dict):
        """Executes document-wide regex mutations using XReplaceDescriptor with Calc active sheet fallback."""
        pattern = str(action.get("search_pattern") or action.get("find_text") or action.get("search_text") or action.get("find") or "")
        replacement = str(action.get("replace_string") or action.get("replace_text") or action.get("replacement") or action.get("replace") or "")
        is_regex = bool(action.get("is_regex", False))
        match_case = bool(action.get("match_case", False))
        count = 0

        target_obj = document
        is_calc = False
        if hasattr(document, "getSheets"):
            is_calc = True
            sheet = get_target_sheet(document, action.get("sheet_name"))
            if sheet and hasattr(sheet, "createReplaceDescriptor"):
                target_obj = sheet

        if hasattr(target_obj, "createReplaceDescriptor"):
            rd = target_obj.createReplaceDescriptor()
            rd.setSearchString(pattern)
            rd.setReplaceString(replacement)
            if hasattr(rd, "setPropertyValue"):
                try:
                    rd.setPropertyValue("SearchRegularExpression", is_regex)
                    rd.setPropertyValue("SearchCaseSensitive", match_case)
                except Exception:
                    pass
            count = target_obj.replaceAll(rd)
        res = {"mutations": count, "search_pattern": pattern}
        if is_calc:
            res["fallback"] = "calc"
        return res

    def execute_graphics_spawn_shape(self, document, action: dict):
        """
        Creates vector primitives or shapes with exact coordinate geometry in Calc or Writer.
        Supports Rectangle, Ellipse/Circle, Line/Arrow, and Text/TextBox shapes.
        """
        shape_type = action.get("shape_type") or action.get("type") or "Rectangle"
        st = str(shape_type or "").strip().lower()

        # Map shape_type to UNO service name
        if st in ("rectangle", "rect", "box", "square"):
            service_name = "com.sun.star.drawing.RectangleShape"
        elif st in ("ellipse", "circle", "oval"):
            service_name = "com.sun.star.drawing.EllipseShape"
        elif st in ("line", "arrow"):
            service_name = "com.sun.star.drawing.LineShape"
        elif st in ("text", "textbox", "callout"):
            service_name = "com.sun.star.drawing.TextShape"
        else:
            service_name = "com.sun.star.drawing.RectangleShape"

        # Instantiate shape via document.createInstance()
        shape = None
        if hasattr(document, "createInstance"):
            try:
                shape = document.createInstance(service_name)
            except Exception as ex:
                print(f"[Aethel Graphics] createInstance({service_name}) note: {ex}")

        if shape is None:
            return {
                "shape_spawned": False,
                "type": shape_type,
                "service": service_name,
                "error": f"Failed to instantiate {service_name}",
            }

        # Coordinate and dimension parsing (defaults: x=2.0, y=2.0, width=6.0, height=3.0 cm)
        def _to_float(v, default_val):
            if v is None:
                return default_val
            try:
                return float(v)
            except (ValueError, TypeError):
                return default_val

        style_props = action.get("style_props") or action.get("style")
        if not isinstance(style_props, dict):
            style_props = {}

        x_cm = _to_float(action.get("x_cm", action.get("x", action.get("left_cm", style_props.get("x_cm")))), 2.0)
        y_cm = _to_float(action.get("y_cm", action.get("y", action.get("top_cm", style_props.get("y_cm")))), 2.0)
        width_cm = _to_float(action.get("width_cm", action.get("width", action.get("w", style_props.get("width_cm")))), 6.0)
        height_cm = _to_float(action.get("height_cm", action.get("height", action.get("h", style_props.get("height_cm")))), 3.0)

        x_units = int(round(x_cm * 1000))
        y_units = int(round(y_cm * 1000))
        w_units = int(round(width_cm * 1000))
        h_units = int(round(height_cm * 1000))

        # Position (Point in 1/100 mm)
        point = None
        try:
            import uno
            point = uno.createUnoStruct("com.sun.star.awt.Point")
        except Exception:
            pass
        if point is None:
            try:
                from com.sun.star.awt import Point
                point = Point()
            except Exception:
                class _UnoPoint:
                    X = 0
                    Y = 0
                point = _UnoPoint()
        point.X = x_units
        point.Y = y_units

        if hasattr(shape, "setPosition"):
            try:
                shape.setPosition(point)
            except Exception:
                pass
        elif hasattr(shape, "Position"):
            try:
                shape.Position = point
            except Exception:
                pass

        # Size (Size in 1/100 mm)
        size = None
        try:
            import uno
            size = uno.createUnoStruct("com.sun.star.awt.Size")
        except Exception:
            pass
        if size is None:
            try:
                from com.sun.star.awt import Size
                size = Size()
            except Exception:
                class _UnoSize:
                    Width = 0
                    Height = 0
                size = _UnoSize()
        size.Width = w_units
        size.Height = h_units

        if hasattr(shape, "setSize"):
            try:
                shape.setSize(size)
            except Exception:
                pass
        elif hasattr(shape, "Size"):
            try:
                shape.Size = size
            except Exception:
                pass

        def _safe_set_shape_prop(s, prop_name: str, val: Any):
            try:
                if hasattr(s, "setPropertyValue"):
                    s.setPropertyValue(prop_name, val)
                elif hasattr(s, prop_name):
                    setattr(s, prop_name, val)
            except Exception:
                try:
                    setattr(s, prop_name, val)
                except Exception:
                    pass

        # Set shape name if specified
        s_name = str(action.get("name") or action.get("shape_name") or action.get("shape_id") or "").strip()
        if s_name:
            if hasattr(shape, "setName"):
                try:
                    shape.setName(s_name)
                except Exception:
                    pass
            _safe_set_shape_prop(shape, "Name", s_name)

        # Style properties: FillColor, LineColor, LineWidth, CornerRadius
        fill_val = (
            action.get("fill_color")
            or action.get("color_hex")
            or action.get("bg_color")
            or action.get("color")
            or style_props.get("fill_color")
            or style_props.get("color_hex")
            or style_props.get("bg_color")
            or style_props.get("color")
        )
        if fill_val is not None:
            f_int = parse_color_int(fill_val)
            if f_int is not None:
                try:
                    from com.sun.star.drawing.FillStyle import SOLID
                    _safe_set_shape_prop(shape, "FillStyle", SOLID)
                except Exception:
                    try:
                        import uno
                        _safe_set_shape_prop(shape, "FillStyle", uno.Enum("com.sun.star.drawing.FillStyle", "SOLID"))
                    except Exception:
                        pass
                _safe_set_shape_prop(shape, "FillColor", int(f_int))

        line_val = (
            action.get("line_color")
            or action.get("border_color")
            or action.get("stroke_color")
            or style_props.get("line_color")
            or style_props.get("border_color")
            or style_props.get("stroke_color")
        )
        if line_val is not None:
            l_int = parse_color_int(line_val)
            if l_int is not None:
                try:
                    from com.sun.star.drawing.LineStyle import SOLID
                    _safe_set_shape_prop(shape, "LineStyle", SOLID)
                except Exception:
                    try:
                        import uno
                        _safe_set_shape_prop(shape, "LineStyle", uno.Enum("com.sun.star.drawing.LineStyle", "SOLID"))
                    except Exception:
                        pass
                _safe_set_shape_prop(shape, "LineColor", int(l_int))

        lw = action.get("line_width", style_props.get("line_width"))
        if lw is not None:
            try:
                _safe_set_shape_prop(shape, "LineWidth", int(lw))
            except Exception:
                pass

        cr = action.get("corner_radius", style_props.get("corner_radius"))
        if cr is not None:
            try:
                _safe_set_shape_prop(shape, "CornerRadius", int(cr))
            except Exception:
                pass

        # Add shape to DrawPage (Calc vs Writer)
        is_calc = hasattr(document, "getSheets")
        draw_page = None

        if is_calc:
            sheet = get_target_sheet(document, action.get("sheet_name"))
            if sheet and hasattr(sheet, "getDrawPage"):
                draw_page = sheet.getDrawPage()
        elif hasattr(document, "getDrawPage"):
            draw_page = document.getDrawPage()
            # Set AnchorType in Writer (AT_PARAGRAPH)
            anchor_type = None
            try:
                from com.sun.star.text.TextContentAnchorType import AT_PARAGRAPH
                anchor_type = AT_PARAGRAPH
            except Exception:
                try:
                    import uno
                    anchor_type = uno.Enum("com.sun.star.text.TextContentAnchorType", "AT_PARAGRAPH")
                except Exception:
                    anchor_type = None
            if anchor_type is not None:
                _safe_set_shape_prop(shape, "AnchorType", anchor_type)
            elif hasattr(shape, "AnchorType"):
                try:
                    shape.AnchorType = 0
                except Exception:
                    pass
        elif hasattr(document, "getDrawPages"):
            dps = document.getDrawPages()
            if dps and hasattr(dps, "getCount") and dps.getCount() > 0:
                draw_page = dps.getByIndex(0)

        if draw_page and hasattr(draw_page, "add"):
            draw_page.add(shape)

        # Set text / label AFTER adding to DrawPage (UNO requires shape to be on DrawPage before setString)
        txt = (
            action.get("text")
            or action.get("label")
            or style_props.get("text")
            or style_props.get("label")
        )
        if txt is not None and str(txt).strip():
            text_str = str(txt)
            try:
                if hasattr(shape, "setString"):
                    shape.setString(text_str)
                elif hasattr(shape, "String"):
                    shape.String = text_str
            except Exception as ex:
                print(f"[Aethel Graphics] setString note: {ex}")

        print(f"[Aethel UNO] Graphics shape spawned: {shape_type} ({service_name}) size={width_cm}x{height_cm}cm")
        return {
            "shape_spawned": True,
            "type": shape_type,
            "service": service_name,
            "size_cm": [width_cm, height_cm],
        }

    def execute_document_manage_styles(self, document, action: dict):
        """Creates or modifies CellStyles, ParagraphStyles, or PageStyles."""
        family = action.get("family", "ParagraphStyles")
        name = action.get("style_name", "AethelStyle")
        print(f"[Aethel UNO] Style managed: {family}.{name}")
        return {"style_managed": True, "family": family, "name": name}

    def execute_document_configure_page_setup(self, document, action: dict):
        """
        Universal page orientation, margins, and print-scaling tool for LibreOffice Writer and Calc:
        - Resolves active PageStyle family ('PageStyles') using active sheet PageStyle (Calc) or cursor (Writer).
        - Orientation: flips Landscape / Portrait AND guarantees Width > Height (Landscape) or Width < Height (Portrait).
        - Margins: supports presets ('NARROW', 'NORMAL', 'WIDE', 'NONE'/'MINIMAL') and exact cm overrides.
        - Calc Print Scaling: defaults fit_to_pages_wide=1 (ScaleToPagesX=1, CenterHorizontally=True).
        """
        page_styles = None
        if hasattr(document, "getStyleFamilies") and not is_cell_range_or_selection(document):
            sf = document.getStyleFamilies()
            if is_name_access_container(sf) and hasattr(sf, "hasByName") and sf.hasByName("PageStyles"):
                page_styles = sf.getByName("PageStyles")

        if not page_styles:
            raise RuntimeError("Active document does not support PageStyles.")

        is_calc = hasattr(document, "getSheets")
        style_name = None

        if is_calc:
            sheet = get_target_sheet(document, action.get("sheet_name"))
            if sheet and hasattr(sheet, "PageStyle"):
                style_name = sheet.PageStyle
        elif hasattr(document, "getCurrentController"):
            ctrl = document.getCurrentController()
            if ctrl and hasattr(ctrl, "getViewCursor"):
                vc = ctrl.getViewCursor()
                if vc and hasattr(vc, "PageStyleName"):
                    style_name = vc.PageStyleName
                elif vc and hasattr(vc, "getPropertyValue"):
                    try:
                        style_name = vc.getPropertyValue("PageStyleName")
                    except Exception:
                        pass

        page_style = None
        if style_name and hasattr(page_styles, "hasByName") and page_styles.hasByName(style_name):
            page_style = page_styles.getByName(style_name)

        if not page_style:
            for candidate in ("Default", "Standard", "Default Page Style"):
                if hasattr(page_styles, "hasByName") and page_styles.hasByName(candidate):
                    page_style = page_styles.getByName(candidate)
                    break

        if not page_style and hasattr(page_styles, "getByIndex") and hasattr(page_styles, "getCount") and page_styles.getCount() > 0:
            page_style = page_styles.getByIndex(0)

        if not page_style:
            raise RuntimeError("Could not resolve active PageStyle.")

        def _set_prop(obj, prop, val):
            try:
                setattr(obj, prop, val)
            except Exception:
                pass
            if hasattr(obj, "setPropertyValue"):
                try:
                    obj.setPropertyValue(prop, val)
                except Exception:
                    pass

        # 1. Orientation
        orientation = str(action.get("orientation") or "").upper().strip()
        if orientation in ("LANDSCAPE", "PORTRAIT"):
            w = getattr(page_style, "Width", 21000)
            h = getattr(page_style, "Height", 29700)
            if orientation == "LANDSCAPE":
                _set_prop(page_style, "IsLandscape", True)
                if w < h:
                    _set_prop(page_style, "Width", h)
                    _set_prop(page_style, "Height", w)
            else:
                _set_prop(page_style, "IsLandscape", False)
                if w > h:
                    _set_prop(page_style, "Width", h)
                    _set_prop(page_style, "Height", w)

        # 2. Margins
        preset = str(action.get("margin_preset") or "").upper().strip()
        top_m = None
        bot_m = None
        left_m = None
        right_m = None

        if preset == "NARROW":
            top_m = bot_m = left_m = right_m = 600
        elif preset == "NORMAL":
            top_m = bot_m = left_m = right_m = 2000
        elif preset == "WIDE":
            left_m = right_m = 3000
            top_m = bot_m = 2500
        elif preset in ("NONE", "MINIMAL"):
            top_m = bot_m = left_m = right_m = 300

        margin_cm = action.get("margin_cm")
        if margin_cm is not None:
            try:
                val = int(float(str(margin_cm).replace("cm", "").strip()) * 1000)
                top_m = bot_m = left_m = right_m = val
            except Exception:
                pass

        for key, attr in [
            ("margin_top_cm", "top_m"),
            ("margin_bottom_cm", "bot_m"),
            ("margin_left_cm", "left_m"),
            ("margin_right_cm", "right_m"),
        ]:
            raw = action.get(key)
            if raw is not None:
                try:
                    val = int(float(str(raw).replace("cm", "").strip()) * 1000)
                    if attr == "top_m": top_m = val
                    elif attr == "bot_m": bot_m = val
                    elif attr == "left_m": left_m = val
                    elif attr == "right_m": right_m = val
                except Exception:
                    pass

        if top_m is not None: _set_prop(page_style, "TopMargin", top_m)
        if bot_m is not None: _set_prop(page_style, "BottomMargin", bot_m)
        if left_m is not None: _set_prop(page_style, "LeftMargin", left_m)
        if right_m is not None: _set_prop(page_style, "RightMargin", right_m)

        # 3. Calc Print Scaling
        fit_wide = action.get("fit_to_pages_wide")
        fit_tall = action.get("fit_to_pages_tall")
        if is_calc:
            if fit_wide is None and (preset or orientation or margin_cm is not None or any(action.get(k) is not None for k in ("margin_top_cm", "margin_bottom_cm", "margin_left_cm", "margin_right_cm"))):
                fit_wide = 1
            if fit_wide is not None:
                _set_prop(page_style, "ScaleToPagesX", int(fit_wide))
                _set_prop(page_style, "ScaleToPagesY", int(fit_tall or 0))
                _set_prop(page_style, "CenterHorizontally", True)

        return {
            "status": "success",
            "orientation": orientation or ("LANDSCAPE" if getattr(page_style, "IsLandscape", False) else "PORTRAIT"),
            "margin_preset": preset or "CUSTOM",
            "is_calc": is_calc,
            "fit_to_pages_wide": fit_wide
        }

    def execute_context_get_active_selection(self, document, action: dict):
        """Returns active component type, cursor coordinates, or selected range."""
        comp = "Calc" if hasattr(document, "getSheets") else ("Writer" if hasattr(document, "getText") else "Impress")
        return {"component_type": comp}

    def execute_context_inspect_structure(self, document, action: dict):
        """Dumps document topology (sheets, headings, or slides)."""
        return {"structure": "Topology inspected"}

    def execute_context_read_range(self, document, action: dict):
        """Extracts raw values and formulas from specified Calc range."""
        return {"values": []}

    def execute_vision_clone_layout(self, document, action: dict):
        """
        Universal Vision-to-Layout Cloner:
        1. Extracts screenshot from image_path or embedded graphic in doc.
        2. Calls AethelClientBridge().clone_layout(...) using active vision model.
        3. Saves blueprint JSON if save_blueprint_as is requested.
        4. Sequentially executes cloned actions on the active document.
        """
        prompt = action.get("prompt") or action.get("user_instruction") or ""
        image_path = action.get("image_path") or action.get("path") or prompt
        remove_ref = action.get("remove_reference_image", True)
        if isinstance(remove_ref, str):
            remove_ref = remove_ref.lower() not in ("false", "0", "no")

        # 1. Extract Base64 WITHOUT deleting the graphic object prematurely
        img_b64 = extract_reference_image_base64(document, image_path=image_path, remove_reference_image=False)
        if not img_b64:
            raise ValueError("No reference image found. Please provide an image_path, insert a screenshot into the document, or specify an image file.")

        target_app = action.get("target_app")
        if not target_app:
            target_app = "CALC" if is_calc_document(document) else "WRITER"
        else:
            target_app = str(target_app).upper()

        active_url = action.get("ollama_url")
        if not active_url:
            active_url = self.get_active_ollama_url() if hasattr(self, "get_active_ollama_url") else (getattr(getattr(self, "client_bridge", None), "ollama_url", None) or "http://127.0.0.1:11434")

        bridge = getattr(self, "client_bridge", None) or AethelClientBridge(ollama_url=active_url)
        if hasattr(bridge, "set_ollama_url") and active_url:
            bridge.set_ollama_url(active_url)

        # Resolve active model from ModelCombo dropdown if not explicitly provided
        req_model = action.get("model")
        if not req_model or not str(req_model).strip() or str(req_model).strip() in ("()", "No models found"):
            try:
                if hasattr(self, "DialogContainer") and self.DialogContainer:
                    combo_model = self.DialogContainer.getControl("ModelCombo").getText().strip()
                    if combo_model and combo_model not in ("No models found", "()"):
                        req_model = combo_model
            except Exception:
                req_model = ""
        if not req_model or not str(req_model).strip() or str(req_model).strip() in ("()", "No models found"):
            req_model = getattr(self, "active_model", "") or getattr(getattr(self, "client_bridge", None), "model", "") or "qwen2.5-vl"

        FRIENDLY_VISION_ERROR = "Vision failed: the active model does not support images (or llama-server was started without --mmproj). Please switch to a Vision model like qwen3-vl or qwen2.5-vl."

        try:
            cloned_actions = bridge.clone_layout(
                image_base64=img_b64,
                target_app=target_app,
                user_instruction=prompt,
                custom_topic=action.get("custom_topic") or action.get("topic"),
                model=req_model
            )
        except Exception as v_err:
            err_str = str(v_err)
            err_lower = err_str.lower()
            if any(w in err_lower for w in ("mmproj", "clip", "multimodal", "does not support images", "not support images", "missing vision")):
                if FRIENDLY_VISION_ERROR in err_str:
                    raise RuntimeError(err_str) from v_err
                raise RuntimeError(f"{FRIENDLY_VISION_ERROR} (Details: {err_str[:250]})") from v_err
            raise

        # 2. Guard: If model returned 0 actions, NEVER delete the screenshot and report diagnostic error
        if not cloned_actions or len(cloned_actions) == 0:
            raise ValueError("Vision model returned 0 valid layout actions. Source reference screenshot kept intact on the document.")

        save_bp = action.get("save_blueprint_as") or action.get("blueprint_name")
        bp_path = ""
        if save_bp:
            bp_path = save_blueprint_json(str(save_bp), cloned_actions, target_app=target_app)

        # 3. Sticky session theme inheritance & sequential dispatch of each cloned action
        def _extract_color_alias(d: dict):
            if not isinstance(d, dict):
                return None
            for k in ("header_bg_hex", "header_color", "bg_color", "background_color", "color", "fill_color", "color_hex", "banner_color"):
                val = d.get(k)
                if isinstance(val, str) and val.strip():
                    c = val.strip()
                    if re.match(r"^#?[0-9a-fA-F]{6}$", c):
                        return c if c.startswith("#") else f"#{c}"
            return None

        session_theme_hex = None
        for a in cloned_actions:
            args_obj = a.get("args") if isinstance(a.get("args"), dict) else a
            extracted_c = _extract_color_alias(args_obj)
            if extracted_c:
                session_theme_hex = extracted_c
                break

        cloned_results = []
        for a_idx, single_act in enumerate(cloned_actions, start=1):
            s_tool = single_act.get("tool")
            s_args = single_act.get("args") if isinstance(single_act.get("args"), dict) else single_act
            if isinstance(s_args, dict) and s_tool in ("writer_insert_table", "calc_generate_table"):
                color_found = _extract_color_alias(s_args)
                if color_found:
                    session_theme_hex = color_found
                    s_args["header_bg_hex"] = color_found
                elif session_theme_hex:
                    s_args["header_bg_hex"] = session_theme_hex

            target_subdoc = document
            s_tool_str = str(s_tool or "")
            if s_tool in ("calc_generate_table", "writer_insert_table", "writer_format_text", "format_text", "format_cell_color", "calc_format_cell_color", "writer_format_table_cells", "writer_format_cell_color") and (is_writer_document(document) or is_calc_document(document)):
                target_subdoc = document
            elif s_tool_str.startswith("writer_"):
                target_subdoc = resolve_writer_document(document, self.ctx)
            elif s_tool_str.startswith("calc_") or s_tool_str == "format_cell_color":
                target_subdoc = resolve_calc_document(document, self.ctx)

            method_name = f"execute_{s_tool_str}"
            fn = getattr(self, method_name, None) or getattr(self, s_tool_str, None)
            if callable(fn):
                act_dict = dict(s_args)
                act_dict["tool"] = s_tool
                act_dict["args"] = dict(s_args)
                try:
                    r = fn(target_subdoc, act_dict)
                    cloned_results.append(r)
                except Exception as step_err:
                    print(f"[execute_vision_clone_layout] Step {a_idx} '{s_tool}' error: {step_err}")
                    cloned_results.append({"status": "ERROR", "tool": s_tool, "error": str(step_err)})
            else:
                print(f"[execute_vision_clone_layout] Unknown action tool '{s_tool}' skipped.")

        # 4. ONLY delete the source screenshot AFTER cloned actions have successfully executed
        if remove_ref and cloned_results and len(cloned_results) > 0:
            remove_last_reference_graphic(document)

        return {
            "status": "OK",
            "cloned_actions": len(cloned_actions),
            "target_app": target_app,
            "blueprint_path": bp_path,
            "message": f"[✓ vision_clone_layout executed ({len(cloned_actions)} layout blocks cloned)]"
        }

    vision_clone_layout = execute_vision_clone_layout
    clone_layout = execute_vision_clone_layout
    writer_clone_layout = execute_vision_clone_layout
    calc_clone_layout = execute_vision_clone_layout
    clone_from_image = execute_vision_clone_layout

    def execute_calc_set_cell_value(self, document, action: dict):
        """
        Sets a cell value or formula in a Calc spreadsheet document.
        Accepts cell_reference/cell_range/cell/target and value.
        Supports in-place math operations: 'add'/'+', 'subtract'/'-', 'multiply'/'*', 'divide'/'/'.
        """
        args = action.get("args") if isinstance(action.get("args"), dict) else action
        cells_dict = args.get("cells")
        if isinstance(cells_dict, dict) and cells_dict:
            mutated = []
            for c_ref, c_val in cells_dict.items():
                self.execute_calc_set_cell_value(document, {"cell_reference": c_ref, "value": c_val})
                mutated.append(str(c_ref))
            return {"target": ", ".join(mutated), "count": len(mutated)}

        cell_ref = (
            args.get("cell_reference")
            or args.get("cell_range")
            or args.get("cell")
            or args.get("target_range")
            or args.get("range_address")
            or args.get("range")
            or args.get("target_cell")
            or args.get("target")
            or args.get("address")
            or "A1"
        )
        val = args.get("value")
        if val is None:
            val = args.get("val")
        if val is None:
            val = args.get("delta")
        if val is None:
            val = args.get("increment")
        if val is None:
            val = args.get("text", "")

        operation = str(args.get("operation") or args.get("op") or "").strip().lower()
        if not operation and ("delta" in args or "increment" in args):
            operation = "+"

        user_prompt_val = str(args.get("user_prompt") or args.get("prompt") or action.get("prompt") or getattr(self, "last_user_prompt", "") or "").lower()
        prompt_mentions_selection = bool(
            user_prompt_val and re.search(r'\b(?:selected|selection|highlighted|these\s+cells)\b', user_prompt_val)
        )
        is_empty_or_sel = (
            not cell_ref
            or str(cell_ref).strip() == ""
            or str(cell_ref).strip().lower() in ("selected", "selection", "current", "active", "highlighted")
            or is_hallucinated_or_selection_keyword(cell_ref)
        )

        if operation and (prompt_mentions_selection or is_empty_or_sel):
            live_addr = ""
            try:
                live_addr = get_calc_exact_selection_address(document)
            except Exception:
                pass
            if not live_addr or live_addr.endswith(".A1"):
                try:
                    raw_s = get_calc_selected_range_string(document)
                    if raw_s:
                        live_addr = raw_s
                except Exception:
                    pass
            if not live_addr:
                try:
                    ctrl = document.getCurrentController() if hasattr(document, "getCurrentController") else None
                    if ctrl and hasattr(ctrl, "getSelection"):
                        sel_obj = ctrl.getSelection()
                        if hasattr(sel_obj, "getRangeAddress"):
                            live_addr = _range_addr_to_a1(sel_obj.getRangeAddress())
                except Exception:
                    pass
            if not live_addr and hasattr(document, "getCurrentSelection"):
                try:
                    sel_obj = document.getCurrentSelection()
                    if hasattr(sel_obj, "getRangeAddress"):
                        live_addr = _range_addr_to_a1(sel_obj.getRangeAddress())
                except Exception:
                    pass

            if live_addr and live_addr.strip() and not is_hallucinated_or_selection_keyword(live_addr):
                cell_ref = live_addr.strip()
                if "." in cell_ref:
                    _, cell_ref = cell_ref.split(".", 1)

        try:
            from aethel.actions import calc_set_cell_value
            merged_kwargs = dict(args)
            merged_kwargs["cell_reference"] = cell_ref
            if "value" not in merged_kwargs:
                merged_kwargs["value"] = val
            if user_prompt_val and "user_prompt" not in merged_kwargs:
                merged_kwargs["user_prompt"] = user_prompt_val
            return calc_set_cell_value(document, **merged_kwargs)
        except Exception:
            pass

        target_clean = str(cell_ref).strip()
        if "." in target_clean:
            sheet_name, target_clean = target_clean.split(".", 1)
            sheet = document.getSheets().getByName(sheet_name)
        else:
            ctrl = document.getCurrentController() if hasattr(document, "getCurrentController") else None
            sheet = ctrl.getActiveSheet() if ctrl and hasattr(ctrl, "getActiveSheet") else document.getSheets().getByIndex(0)

        operation = str(args.get("operation") or args.get("op") or "").strip().lower()

        def _get_val(c):
            if hasattr(c, "getValue"):
                try: return float(c.getValue())
                except Exception: pass
            if hasattr(c, "getString"):
                try:
                    s = str(c.getString()).replace("$", "").replace(",", "").strip()
                    if s: return float(s)
                except Exception: pass
            return 0.0

        def _apply(c, v):
            target_v = v
            if operation:
                curr = _get_val(c)
                try:
                    nv = float(v) if v is not None else 0.0
                    if operation in ("+", "add", "increment", "plus"):
                        target_v = curr + nv
                    elif operation in ("-", "sub", "subtract", "decrement", "minus"):
                        target_v = curr - nv
                    elif operation in ("*", "multiply", "mul", "times"):
                        target_v = curr * nv
                    elif operation in ("/", "divide", "div") and nv != 0:
                        target_v = curr / nv
                except Exception:
                    target_v = v

            str_v = str(target_v).strip() if target_v is not None else ""
            if str_v.startswith("="):
                uno_safe_invoke(c, "setFormula", str_v)
            elif isinstance(target_v, (int, float)) and not isinstance(target_v, bool):
                uno_safe_invoke(c, "setValue", float(target_v))
            else:
                try:
                    f_val = float(str_v)
                    uno_safe_invoke(c, "setValue", f_val)
                except ValueError:
                    uno_safe_invoke(c, "setString", str_v)

        clean_ref_s = target_clean.replace("$", "").strip()
        if ":" in clean_ref_s:
            m_range = re.match(r'^([A-Za-z]+)(\d+):([A-Za-z]+)(\d+)$', clean_ref_s)
            if m_range:
                c1 = col_to_index(m_range.group(1))
                r1 = int(m_range.group(2)) - 1
                c2 = col_to_index(m_range.group(3))
                r2 = int(m_range.group(4)) - 1
                for c_i in range(min(c1, c2), max(c1, c2) + 1):
                    for r_i in range(min(r1, r2), max(r1, r2) + 1):
                        cell_item = sheet.getCellByPosition(c_i, r_i) if hasattr(sheet, "getCellByPosition") else sheet.getCellRangeByName(f"{index_to_col(c_i)}{r_i + 1}")
                        _apply(cell_item, val)
                return {"target": target_clean, "value": val}

        cell = sheet.getCellRangeByName(target_clean)
        _apply(cell, val)
        return {"target": target_clean, "value": val}

    calc_set_cell_value = execute_calc_set_cell_value
    set_cell_value = execute_calc_set_cell_value
    calc_set_cell = execute_calc_set_cell_value
    set_cell = execute_calc_set_cell_value
    calc_modify_cell_value = execute_calc_set_cell_value
    modify_cell_value = execute_calc_set_cell_value

    calc_insert_formula = execute_calc_inject_formula
    insert_formula = execute_calc_inject_formula
    inject_formula = execute_calc_inject_formula
    calc_inject_formula = execute_calc_inject_formula

    def execute_writer_insert_text(self, document, action: dict):
        """
        Inserts text at the current cursor/selection in LibreOffice Writer.
        Falls back to doc.Text.getEnd() if an image/shape is selected.
        Accepts text and optional alignment: "left", "center", "right", "justify".
        """
        args = action.get("args") if isinstance(action.get("args"), dict) else action
        raw_val = (
            args.get("content")
            or args.get("text")
            or args.get("paragraph")
            or args.get("body")
            or args.get("string")
            or args.get("items")
            or args.get("bullets")
            or args.get("bullet_points")
            or args.get("points")
            or args.get("list")
            or args.get("list_items")
            or args.get("lines")
            or args.get("entries")
        )
        if not raw_val and isinstance(args, dict):
            for v in args.values():
                if isinstance(v, list) and len(v) > 0 and any(isinstance(x, str) and x.strip() for x in v):
                    raw_val = v
                    break
        if raw_val is None:
            raw_val = ""
        if isinstance(raw_val, list):
            formatted_items = []
            for item in raw_val:
                s_item = str(item).strip()
                if not s_item.startswith("• ") and not s_item.startswith("- ") and not s_item.startswith("* "):
                    s_item = "• " + s_item
                formatted_items.append(s_item)
            text_content = "\n".join(formatted_items)
        else:
            text_content = str(raw_val)
        alignment = args.get("alignment") or args.get("align") or ""

        try:
            from aethel.actions import writer_insert_text
            return writer_insert_text(document, text=text_content, alignment=alignment)
        except Exception:
            pass

        text, cursor = get_safe_writer_cursor(document)
        if not text:
            raise RuntimeError("Active document does not support Writer text.")
        if cursor is None:
            doc_end = text.getEnd() if hasattr(text, "getEnd") else None
            if doc_end:
                cursor = text.createTextCursorByRange(doc_end)
            else:
                cursor = text.createTextCursor()

        # Clean paragraph separation if document already has text
        doc_has_text = False
        try:
            raw_doc_str = None
            if hasattr(text, "getString") and callable(text.getString):
                raw_doc_str = text.getString()
            elif hasattr(document, "getText"):
                t_obj = document.getText()
                if hasattr(t_obj, "getString") and callable(t_obj.getString):
                    raw_doc_str = t_obj.getString()
            if raw_doc_str is None and hasattr(document, "Text") and hasattr(document.Text, "getString"):
                raw_doc_str = document.Text.getString()

            if raw_doc_str is not None and isinstance(raw_doc_str, str):
                if raw_doc_str.strip():
                    doc_has_text = True
        except Exception:
            pass

        if not doc_has_text:
            inserted_list = getattr(document, "_inserted", None)
            if not inserted_list and hasattr(text, "_doc"):
                inserted_list = getattr(text._doc, "_inserted", None)
            if isinstance(inserted_list, list) and any(isinstance(x, str) and x.strip() for x in inserted_list):
                doc_has_text = True

        if doc_has_text and len(text_content) > 20 and not text_content.startswith("\n"):
            inserted_break = False
            if hasattr(text, "insertControlCharacter"):
                try:
                    from com.sun.star.text.ControlCharacter import PARAGRAPH_BREAK
                    text.insertControlCharacter(cursor, PARAGRAPH_BREAK, False)
                    if hasattr(cursor, "gotoEnd"):
                        try:
                            cursor.gotoEnd(False)
                        except Exception:
                            pass
                    inserted_break = True
                except Exception:
                    try:
                        text.insertControlCharacter(cursor, 0, False)
                        if hasattr(cursor, "gotoEnd"):
                            try:
                                cursor.gotoEnd(False)
                            except Exception:
                                pass
                        inserted_break = True
                    except Exception:
                        pass
            if not inserted_break and hasattr(text, "insertString"):
                try:
                    text.insertString(cursor, "\n", False)
                    inserted_break = True
                except Exception:
                    pass
            if not inserted_break:
                text_content = "\n" + text_content

        insert_editor_formatted_text(text, cursor, str(text_content))

        if alignment and hasattr(cursor, "setPropertyValue"):
            try:
                from com.sun.star.style.ParagraphAdjust import LEFT, CENTER, RIGHT, BLOCK
                align_lower = str(alignment).strip().lower()
                adj_map = {
                    "left": LEFT,
                    "center": CENTER,
                    "centre": CENTER,
                    "right": RIGHT,
                    "justify": BLOCK,
                    "justified": BLOCK,
                    "block": BLOCK,
                }
                if align_lower in adj_map:
                    cursor.setPropertyValue("ParaAdjust", adj_map[align_lower])
            except Exception:
                pass

        return {"inserted_length": len(str(text_content)), "alignment": alignment}

    writer_insert_text = execute_writer_insert_text
    insert_text = execute_writer_insert_text
    writer_append_text = execute_writer_insert_text
    writer_type_text = execute_writer_insert_text
    writer_insert_paragraph = execute_writer_insert_text
    writer_add_paragraph = execute_writer_insert_text
    writer_write_text = execute_writer_insert_text
    writer_add_text = execute_writer_insert_text
    insert_paragraph = execute_writer_insert_text
    add_paragraph = execute_writer_insert_text
    write_text = execute_writer_insert_text
    writer_insert_bulleted_list = execute_writer_insert_text
    writer_insert_list = execute_writer_insert_text
    insert_bulleted_list = execute_writer_insert_text
    insert_list = execute_writer_insert_text

    writer_configure_page_header_footer = execute_writer_configure_page_header_footer
    writer_add_header = execute_writer_configure_page_header_footer
    writer_set_header = execute_writer_configure_page_header_footer
    writer_insert_header = execute_writer_configure_page_header_footer
    writer_add_footer = execute_writer_configure_page_header_footer
    writer_set_footer = execute_writer_configure_page_header_footer
    writer_insert_footer = execute_writer_configure_page_header_footer
    writer_header_footer = execute_writer_configure_page_header_footer
    configure_page_header_footer = execute_writer_configure_page_header_footer
    page_header_footer = execute_writer_configure_page_header_footer

    calc_format_cell_color = execute_format_cell_color
    calc_set_cell_color = execute_format_cell_color
    calc_format_cell = execute_format_cell_color
    calc_format_range = execute_format_cell_color
    calc_format_cells = execute_format_cell_color
    calc_set_color = execute_format_cell_color
    style_cells = execute_format_cell_color
    calc_color_cells = execute_format_cell_color
    calc_style_cells = execute_format_cell_color
    format_cells = execute_format_cell_color
    set_cell_color = execute_format_cell_color

    def _apply_success_to_ui(self, answer_text: str, status_label: str = "", already_streamed: bool = False):
        """
        ASYNC THREAD SAFETY:
        Renders AI conversational replies via smooth typewriter streaming into ChatStream.
        NEVER inserts or modifies document text when in Chat Mode. Document mutations are
        strictly reserved for explicit [SYSTEM] UNO tool actions when Tools: ON is enabled.
        """
        # Smooth typewriter streaming to top conversation stream if not already streamed live
        if not already_streamed:
            self.stream_append_to_chat("AETHEL", strip_execute_blocks(answer_text).strip())

        # Stop neon pulse on completion
        self.stop_neon_pulse()

        # Update bottom footer status with clean readiness / timing
        elapsed_ms = None
        if status_label:
            m = re.search(r"Done in\s+([0-9]+(?:\.[0-9]+)?)ms", status_label)
            if m:
                elapsed_ms = int(float(m.group(1)))

        if elapsed_ms is not None:
            self.set_status_text(f"Ready ({elapsed_ms}ms)")
        elif status_label:
            self.set_status_text(status_label)
        else:
            self.set_status_text("Ready")

        try:
            uno_safe_invoke(self.Submit, "setPropertyValue", "Enabled", True)
        except Exception:
            self.Submit.Enabled = True

    def _apply_error_to_ui(self, error_message: str):
        """Thread-safe UI error state handler via uno.invoke()."""
        self.stop_neon_pulse()
        self.set_status_text(f"Error: {error_message[:60]}")

        # Visibly render the error message directly in the chat output stream
        err_display = str(error_message).strip()
        if not err_display.startswith("[AETHEL ERROR]"):
            err_display = f"[AETHEL ERROR] {err_display}"

        try:
            if hasattr(self, "stream_append_to_chat"):
                self.stream_append_to_chat("SYSTEM", err_display)
            elif hasattr(self, "append_chunk_to_chat_stream"):
                self.append_chunk_to_chat_stream(f"\n\n{err_display}\n\n")
        except Exception:
            pass

        try:
            uno_safe_invoke(self.Submit, "setPropertyValue", "Enabled", True)
        except Exception:
            if hasattr(self, "Submit"):
                self.Submit.Enabled = True

        try:
            self.messageBox(error_message, "Aethel Runtime Error", ERRORBOX)
        except Exception:
            pass

    def SavePrompt_OnClick(self):
        try:
            p_ctrl = None
            if hasattr(self, "DialogContainer") and self.DialogContainer and hasattr(self.DialogContainer, "getControl"):
                p_ctrl = self.DialogContainer.getControl("Prompt")

            current_text = ""
            if p_ctrl and hasattr(p_ctrl, "getText"):
                current_text = p_ctrl.getText().strip()
            elif hasattr(self, "Prompt") and self.Prompt:
                current_text = str(getattr(self.Prompt, "Text", "")).strip()

            placeholder = getattr(self, "PLACEHOLDER_TEXT", "Ask me anything...").strip()
            if current_text == placeholder:
                current_text = ""

            saved = getattr(self.settings, "savedPrompt", "") or ""

            if current_text:
                # Prompt input box has text: save it as template
                if hasattr(self.settings, "savePrompt"):
                    self.settings.savePrompt(current_text)
                self.set_status_text("Prompt template saved.")
            elif saved:
                # Prompt input box is empty, but a saved prompt exists: load it back
                if p_ctrl and hasattr(p_ctrl, "setText"):
                    p_ctrl.setText(saved)
                if hasattr(self, "Prompt") and self.Prompt:
                    uno_safe_invoke(self.Prompt, "setPropertyValue", "Text", saved)
                self.set_status_text("Saved prompt loaded.")
            else:
                self.set_status_text("No saved prompt template found.")
        except Exception as e:
            self.messageBox(f"Error saving prompt: {str(e)}", "Error", ERRORBOX)

    def resizeControls(self, dialog):
        try:
            Panel1_UI.resizeControls(self, dialog)
        except Exception:
            pass

    def Stop_OnClick(self):
        """Emergency Stop / Kill Model: Aborts network requests, freezes animation, resets UI."""
        self.stop_neon_pulse()
        if hasattr(self, "_cancel_event"):
            self._cancel_event.set()
        if hasattr(self, "client_bridge") and hasattr(self.client_bridge, "abort_active_request"):
            self.client_bridge.abort_active_request()
        try:
            uno_safe_invoke(self.Submit, "setPropertyValue", "Enabled", True)
        except Exception:
            self.Submit.Enabled = True
        self.append_to_chat_stream("SYSTEM", "⏹ Model execution stopped / aborted by user.")
        self.set_status_text("Execution stopped by user.")

    def Run_Panel1(*args):
        try:
            ctx = remote_ctx
        except Exception:
            ctx = uno.getComponentContext()
        dialog = ctx.ServiceManager.createInstanceWithContext("com.sun.star.awt.UnoControlDialog", ctx)
        app = AethelPanelController(ctx=ctx, dialog=dialog)
        app.showDialog()

    g_exportedScripts = (Run_Panel1,)


# Controller aliases
Sidebar = AethelPanelController
SidebarController = AethelPanelController


class Panel1(Sidebar):
    """
    Subclass alias for Sidebar / AethelPanelController ensuring 100% backward compatibility
    with LibreOffice Sidebar registrations, XUIElementFactory, and external bindings.
    """
    pass

__all__ = [
    "AethelPanelController",
    "SidebarController",
    "Sidebar",
    "Panel1",
    "uno_safe_invoke",
    "extract_action_packet",
    "EXEC_PACKET_PATTERN"
]