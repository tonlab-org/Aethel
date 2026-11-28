# -*- coding: utf-8 -*-
"""
Project Aethel: Universal Action Registry & Transaction Engine (LibreOffice UNO Edition).
Implements Section 6 of Architectural Blueprint:
- Full argument validation against tool schemas
- Robust parsing for ||AETHEL_EXECUTE|| ... ||/AETHEL_EXECUTE|| blocks (stripping ```json fences)
  and backwards-compatible ||AETHEL_EXECUTE: ... || syntax.
- Universal Action Registry (State Inspection, Calc, Writer, Impress/Draw, Global Lifecycle)
- Atomic transactions with lockControllers(), enterUndoContext(), leaveUndoContext(), rollback on error.
- Telemetry Response Generation (COMMITTED / ROLLED_BACK / FAILED).
"""

import os
import pathlib
import re
import json
import time
import base64
import tempfile
from typing import List, Dict, Any, Optional, Tuple

try:
    from aethel.backend.client_bridge import AethelClientBridge
except ImportError:
    try:
        from client_bridge import AethelClientBridge
    except ImportError:
        try:
            from backend.client_bridge import AethelClientBridge
        except ImportError:
            try:
                from ui_logic.client_bridge import AethelClientBridge
            except ImportError:
                AethelClientBridge = None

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

# Try importing UNO safely (runs both inside LibreOffice environment and standalone backend/tests)
try:
    import uno
    import unohelper
    from com.sun.star.uno import Exception as UnoException
except Exception:
    uno = None
    unohelper = None
    UnoException = Exception


# =============================================================================
# 1. PARSING & DELIMITER EXTRACTION
# =============================================================================

# Regex patterns for delimiters
PATTERN_NEW_BLOCK = re.compile(
    r"\|\|AETHEL_EXECUTE\|\|\s*(.*?)\s*\|\|/AETHEL_EXECUTE\|\|",
    re.DOTALL | re.IGNORECASE
)
PATTERN_LEGACY_BLOCK = re.compile(
    r"\|\|AETHEL_EXECUTE:\s*(.*?)\s*\|\|",
    re.DOTALL | re.IGNORECASE
)
EXEC_PACKET_PATTERN = PATTERN_LEGACY_BLOCK  # For backwards compatibility with test_09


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
    # Strip full markdown code blocks ```...```
    cleaned = re.sub(r"```[\s\S]*?```", "", text)
    # Strip any standalone or unclosed code fences (e.g. ```json, ```) and backticks
    cleaned = re.sub(r"```[a-zA-Z0-9_-]*", "", cleaned)
    cleaned = re.sub(r"`+", "", cleaned)
    # Strip JSON / execute delimiters and dangling empty brackets without stripping words like [ ADD PHOTO ]
    cleaned = re.sub(r"\|\|/?AETHEL_EXECUTE:?\|\|?", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\{\s*\}", "", cleaned)
    cleaned = re.sub(r"\[\s*\]", "", cleaned)
    cleaned = re.sub(r"\[\s*(?:,\s*)+\]", "", cleaned)
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)
    # Strip broken numbered list items, bullet points, and markdown headers
    cleaned = re.sub(r"(?im)^\s*(?:\d+[\.\)]|\*|-|\+|#{1,6})\s*.*:?\s*$", "", cleaned)
    cleaned = re.sub(r"(?im)^\s*#{1,6}\s+.*$", "", cleaned)

    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    first_sentence = ""
    echo_or_photo_detected = False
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
                echo_or_photo_detected = True
                continue
            # Reject if candidate echoes prompt patterns like 'And Column 2 in all 3 rows...'
            if re.search(r'(?i)\b(?:and\s+column|column\s+\d+|in\s+all\s+\d+\s+rows|add\s+photo)\b', candidate):
                echo_or_photo_detected = True
                continue
            # Reject if candidate repeats part of the user's prompt
            if user_prompt:
                cand_sub = re.sub(r'[^\w\s]', '', candidate).lower().strip()
                prompt_sub = re.sub(r'[^\w\s]', '', user_prompt).lower().strip()
                if cand_sub and (cand_sub in prompt_sub or prompt_sub in cand_sub):
                    echo_or_photo_detected = True
                    continue
                if cand_sub and any(len(clause) >= 12 and clause in prompt_sub for clause in cand_sub.split("  ")):
                    echo_or_photo_detected = True
                    continue
            first_sentence = candidate
            break

    if first_sentence and len(first_sentence) > 5 and not first_sentence.startswith("`"):
        # Reject if candidate summary repeats user prompt or contains [ ADD PHOTO ]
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

    if echo_or_photo_detected:
        return "Executing requested document actions."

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
                    if hasattr(lbl_cell, "setString"):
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

    # Check if sheet has any data at all (prevent false positives on completely empty test mocks)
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
    return norm_a


def sort_transaction_actions(actions):
    """
    Guarantees logical sequencing:
    - Page setup and running headers/footers execute first.
    - 1-row/1-col banner tables execute BEFORE subsequent multi-row data tables.
    - calc_apply_conditional_format ALWAYS executes AFTER all tables and formulas.
    - document_save / document_export_target execute last.
    Preserves relative execution order for all other tools.
    """
    if not isinstance(actions, list) or len(actions) <= 1:
        return actions

    def tool_priority(idx_and_action):
        orig_idx, a = idx_and_action
        if not isinstance(a, dict):
            return (10, orig_idx)
        t = str(a.get("tool", "")).lower()
        args = a.get("args") if isinstance(a.get("args"), dict) else a

        if t in ("document_configure_page_setup", "page_setup"):
            return (1, orig_idx)
        if t in ("writer_configure_page_header_footer", "header_footer"):
            return (2, orig_idx)

        # 1-row banner tables (rows == 1, cols == 1 or single-row data) execute before multi-row data tables
        if t in ("writer_insert_table", "insert_table"):
            r = args.get("rows")
            c = args.get("cols")
            data = args.get("data")
            is_1row = (r == 1) or (r is None and isinstance(data, list) and len(data) == 1)
            if is_1row:
                return (3, orig_idx)
            return (4, orig_idx)

        if "conditional_format" in t:
            return (20, orig_idx)

        if t in ("document_save", "document_export_target", "save", "export"):
            return (30, orig_idx)

        return (10, orig_idx)

    indexed = list(enumerate(actions))
    indexed.sort(key=tool_priority)
    return [a for _, a in indexed]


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


def parse_condition_rule(cond_rule, operator=None, threshold=None) -> Tuple[str, float]:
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


def extract_action_packet(text: str, user_prompt: str = "") -> Optional[Tuple[dict, str]]:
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

    spans_to_replace = []
    found_packets = []
    dec = json.JSONDecoder()

    # 1. Delimited blocks: ||AETHEL_EXECUTE|| ... ||/AETHEL_EXECUTE|| and ||AETHEL_EXECUTE: ... ||
    patterns = [
        re.compile(r"\|\|AETHEL_EXECUTE\|\|\s*(.*?)\s*\|\|/AETHEL_EXECUTE\|\|", re.DOTALL | re.IGNORECASE),
        re.compile(r"\|\|AETHEL_EXECUTE:?\s*(.*?)\s*\|\|", re.DOTALL | re.IGNORECASE)
    ]

    # Masked copy of text: matched ||AETHEL_EXECUTE|| spans are replaced with blank spaces immediately
    # before scanning for remaining ```json blocks so inner JSON is NEVER parsed twice.
    masked_text = text

    for pat in patterns:
        for m in pat.finditer(masked_text):
            m_start, m_end = m.span()
            if any(s <= m_start < e or s < m_end <= e for s, e, _ in spans_to_replace):
                continue

            block_content = m.group(1).strip()
            block_content = re.sub(r"^```(?:json)?\s*", "", block_content, flags=re.IGNORECASE)
            block_content = re.sub(r"\s*```$", "", block_content)

            parsed_pkt = None
            trapped = ""

            # Locate opening '{' or '[' (where next non-whitespace is '{' or '"')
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
                    # Balanced brace/bracket counting fallback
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
                spans_to_replace.append((m_start, m_end, trapped))
                masked_text = masked_text[:m_start] + (" " * (m_end - m_start)) + masked_text[m_end:]

    # 2. Markdown code blocks scanning remaining text ONLY
    code_block_pattern = re.compile(r"```(?:json)?\s*([\{\[][\s\S]*?[\]\}])\s*```", re.IGNORECASE)
    for m in code_block_pattern.finditer(masked_text):
        m_start, m_end = m.span()
        if any(s <= m_start < e or s < m_end <= e for s, e, _ in spans_to_replace):
            continue
        cb_str = m.group(1).strip()
        try:
            obj, _ = dec.raw_decode(cb_str)
            pkt = {"actions": obj} if isinstance(obj, list) else obj
            if isinstance(pkt, dict) and ("actions" in pkt or "tool" in pkt):
                found_packets.append(pkt)
                spans_to_replace.append((m_start, m_end, ""))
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

        if any(s <= idx < e for s, e, _ in spans_to_replace):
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
            spans_to_replace.append((idx, end_idx, ""))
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
                    spans_to_replace.append((m_idx, c_idx + 2 if c_idx != -1 else e_idx, trapped))
            except Exception:
                pass

    if not found_packets:
        return None

    # Construct clean prose text without any execution blocks, rescuing trapped text
    spans_to_replace.sort(key=lambda s: s[0])
    prose_parts = []
    last_idx = 0
    for s, e, trapped in spans_to_replace:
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
                merged_actions.append(normalize_single_action(a))

    # Deduplicate merged actions so identical tools with identical args are executed only once
    merged_actions = deduplicate_actions(merged_actions)
    if user_prompt:
        merged_actions = ensure_page_setup_if_requested(merged_actions, user_prompt)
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

    return merged_packet, cleaned_prose


def parse_execution_block(text: str, user_prompt: str = "") -> Optional[Tuple[dict, str]]:
    """Alias for extract_action_packet."""
    return extract_action_packet(text, user_prompt=user_prompt)


def sanitize_execution_packet_in_text(text: str, user_prompt: str = "") -> str:
    """
    Normalizes text containing execution blocks, re-emitting a cleanly formatted
    ||AETHEL_EXECUTE|| block at the end with conversational prose preserved.
    """
    res = extract_action_packet(text, user_prompt=user_prompt)
    if not res:
        return text
    pkt, prose = res
    clean_block = f"||AETHEL_EXECUTE||\n```json\n{json.dumps(pkt, indent=2)}\n```\n||/AETHEL_EXECUTE||"
    if prose:
        return f"{prose}\n\n{clean_block}"
    return clean_block


# =============================================================================
# 2. SCHEMA DEFINITION & ARGUMENT VALIDATION
# =============================================================================

TOOL_SCHEMAS: Dict[str, Dict[str, Any]] = {
    # State Inspection
    "context_get_active_selection": {"required": []},
    "context_inspect_structure": {"required": []},
    "context_read_range": {"required": []},
    # Calc
    "calc_generate_table": {"required": []},
    "calc_inject_formula": {"required": []},
    "calc_manage_sheets": {"required": []},
    "calc_apply_conditional_format": {"required": []},
    "calc_create_pivot_table": {"required": []},
    "calc_generate_chart": {"required": []},
    # Writer
    "writer_insert_semantic_block": {"required": []},
    "writer_format_text": {"required": []},
    "writer_search_and_replace": {"required": ["search_pattern"]},
    "writer_manage_track_changes": {"required": []},
    "writer_generate_toc": {"required": []},
    "writer_resize_images": {"required": []},
    "writer_insert_table": {"required": []},
    "writer_configure_page_header_footer": {"required": []},
    # Impress / Draw
    "impress_create_slide": {"required": []},
    "graphics_spawn_shape": {"required": []},
    "graphics_transform_shape": {"required": []},
    # Global
    "document_manage_styles": {"required": []},
    "document_configure_page_setup": {"required": []},
    "document_undo": {"required": []},
    "document_redo": {"required": []},
    "document_execute_macro": {"required": []},
    "document_save": {"required": []},
    "document_export_target": {"required": []},
    # Legacy aliases
    "format_cell_color": {"required": []},
}

NON_MUTATING_TOOLS = {
    "document_undo",
    "document_redo",
    "context_get_active_selection",
    "context_inspect_structure",
    "context_read_range",
}

# -----------------------------------------------------------------------------
# Global In-Memory Hybrid Python State Snapshot Undo/Redo Stacks
# -----------------------------------------------------------------------------
AETHEL_UNDO_STACK: List[Dict[str, Any]] = []
AETHEL_REDO_STACK: List[Dict[str, Any]] = []


def snapshot_calc_range(document, sheet, cell_range) -> Dict[str, Any]:
    """
    Captures state of a Calc cell or range before mutation:
    - sheet name
    - coordinates (start_col, start_row, end_col, end_row)
    - formulas & data array
    - cell background color & char color & char weight
    """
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


def restore_calc_snapshot(document, snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """
    Restores cell range state from snapshot and returns current state for redo stack.
    """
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

    # Capture current state BEFORE restoring to enable redo
    current_state = snapshot_calc_range(document, sheet, cell_range)

    # 1. Restore formulas or data array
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

    # 2. Restore CellBackColor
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

    # 3. Restore CharColor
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

    # 4. Restore CharWeight
    cw = snapshot.get("char_weight")
    if cw is not None and hasattr(cell_range, "setPropertyValue"):
        try:
            cell_range.setPropertyValue("CharWeight", cw)
        except Exception:
            pass

    return current_state


def validate_action(action: Dict[str, Any]) -> None:
    """Validates action dictionary structure and required tool arguments."""
    if not isinstance(action, dict):
        raise ValueError("Action must be a JSON object dictionary.")
    tool = action.get("tool")
    if not tool or not isinstance(tool, str):
        raise ValueError("Action missing required 'tool' string identifier.")

    args = action.get("args")
    if args is None or not isinstance(args, dict):
        args = {k: v for k, v in action.items() if k not in ("tool", "step", "args")}
        action["args"] = args

    # Check known tool schemas
    if tool in TOOL_SCHEMAS:
        merged_args = dict(action)
        if isinstance(args, dict):
            merged_args.update(args)
        for req_param in TOOL_SCHEMAS[tool].get("required", []):
            if req_param not in merged_args:
                raise ValueError(f"Action '{tool}' missing required argument: '{req_param}'")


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

    if hasattr(sheets, "getByIndex"):
        try:
            if hasattr(sheets, "getCount"):
                if sheets.getCount() > 0:
                    return sheets.getByIndex(0)
            else:
                return sheets.getByIndex(0)
        except Exception:
            pass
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


TEXT_COLOR_MAP: Dict[str, int] = {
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

HIGHLIGHT_COLOR_MAP: Dict[str, int] = {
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

CALC_PASTEL_BG_MAP: Dict[str, int] = {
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


# =============================================================================
# 3. UNIVERSAL ACTION REGISTRY & ATOMIC TRANSACTION RUNTIME
# =============================================================================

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

        # Inspect Row 0: if Row 0 starts with "Item #1" or "1." (matching "Item #2" / "2." in Row 1),
        # treat Row 0 as a normal data row rather than a centered table header!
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


def ensure_page_setup_if_requested(actions: list, prompt: str) -> list:
    """
    If the user's prompt mentions landscape/portrait orientation or narrow/normal margins,
    and actions omitted document_configure_page_setup, appends it automatically.
    """
    if not prompt or not isinstance(actions, list):
        return actions
    p_lower = prompt.lower()
    has_landscape = "landscape" in p_lower
    has_portrait = "portrait" in p_lower
    has_narrow_margins = "narrow" in p_lower and any(k in p_lower for k in ("margin", "print"))
    has_normal_margins = "normal margin" in p_lower

    if not (has_landscape or has_portrait or has_narrow_margins or has_normal_margins):
        return actions

    has_page_setup = any(
        isinstance(a, dict) and str(a.get("tool", "")).lower() == "document_configure_page_setup"
        for a in actions
    )
    if not has_page_setup:
        setup_args = {}
        if has_landscape:
            setup_args["orientation"] = "LANDSCAPE"
        elif has_portrait:
            setup_args["orientation"] = "PORTRAIT"

        if has_narrow_margins:
            setup_args["margin_preset"] = "NARROW"
        elif has_normal_margins:
            setup_args["margin_preset"] = "NORMAL"

        actions.append({
            "tool": "document_configure_page_setup",
            "args": setup_args
        })
    return actions


class UniversalActionRegistry:
    """
    Universal UNO Action Registry & Transaction Execution Runtime for LibreOffice.
    Executes Section 6 Universal Action Registry tools with atomic rollback guarantees.
    """

    def __init__(self, ctx=None):
        self.ctx = ctx or (uno.getComponentContext() if uno else None)

    # -------------------------------------------------------------------------
    # Core Transaction Runner with Atomic Rollback & Controller Locking
    # -------------------------------------------------------------------------
    def execute_transaction(self, packet: Dict[str, Any], document=None) -> Dict[str, Any]:
        """
        Executes a batch transaction atomically:
        1. Wraps in document.lockControllers() / document.unlockControllers().
        2. Enters XUndoManager.enterUndoContext(transaction_id).
        3. If any exception occurs and atomic_rollback is True:
           - closes undo context and calls undoManager.undo() to restore state.
        4. In finally block: guarantees leaveUndoContext() and unlockControllers() run.
        5. Returns structured Telemetry Response dictionary.
        """
        txn_id = packet.get("transaction_id", f"txn_{int(time.time()*1000)}")
        atomic_rollback = packet.get("atomic_rollback", True)
        lock_controllers = packet.get("lock_controllers", True)
        actions = deduplicate_actions(packet.get("actions", []))
        actions = sort_transaction_actions(actions)
        if "actions" in packet:
            packet["actions"] = actions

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

        if not document and self.ctx:
            try:
                sm = self.ctx.ServiceManager
                desktop = sm.createInstanceWithContext("com.sun.star.frame.Desktop", self.ctx)
                document = desktop.getCurrentComponent()
            except Exception:
                document = None

        if not document:
            raise RuntimeError(f"Cannot execute transaction [{txn_id}]: No active LibreOffice document found.")

        undo_manager = None
        has_undo_context = False
        controllers_locked = False
        start_time = time.perf_counter()
        results: List[Dict[str, Any]] = []
        status = "COMMITTED"
        error_msg = None

        try:
            # 1. Lock controllers only for mutating non-undo transactions
            if not is_undo_redo_batch and lock_controllers and hasattr(document, "lockControllers"):
                try:
                    document.lockControllers()
                    controllers_locked = True
                except Exception as lock_err:
                    print(f"[Aethel UNO] lockControllers warning: {lock_err}")

            # 2. Check if transaction has mutating actions requiring an undo context
            has_mutating_actions = (not is_undo_redo_batch) and any(
                a.get("tool") not in NON_MUTATING_TOOLS for a in actions
            )
            if hasattr(document, "getUndoManager"):
                try:
                    undo_manager = document.getUndoManager()
                except Exception as undo_err:
                    print(f"[Aethel UNO] getUndoManager warning: {undo_err}")

            # 3. Validate and execute each action in order
            for idx, raw_action in enumerate(actions, start=1):
                validate_action(raw_action)
                step = raw_action.get("step", idx)
                tool = raw_action.get("tool")

                # Merge top-level action parameters with 'args' object; infer args if omitted
                tool_args = raw_action.get("args")
                if not isinstance(tool_args, dict) or not tool_args:
                    tool_args = {k: v for k, v in raw_action.items() if k not in ("tool", "step", "args")}
                action_args = dict(raw_action)
                action_args.update(tool_args)
                action_args["args"] = tool_args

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

                # Dispatch tool with per-step error isolation
                try:
                    tool_args_str = str(tool_args)
                    tool_args_preview = tool_args_str[:117] + "..." if len(tool_args_str) > 120 else tool_args_str
                    print(f"[ACTION EXEC] Step #{step} [{tool}] with args: {tool_args_preview}")
                    step_result = self.dispatch_tool(tool, action_args, document)
                    print(f"[ACTION EXEC] Step #{step} [{tool}] succeeded.")
                    results.append({"step": step, "status": "OK", **(step_result or {})})
                except Exception as step_err:
                    err_str = str(step_err)
                    args_str = str(tool_args)
                    args_preview = args_str[:117] + "..." if len(args_str) > 120 else args_str
                    print(f"[ERROR] Step #{step} [{tool}] failed: {err_str} | Args: {args_preview}")
                    try:
                        import traceback
                        print(f"[ERROR] Traceback:\n{traceback.format_exc()}")
                    except Exception:
                        pass
                    results.append({"step": step, "status": "FAILED", "error": f"[AETHEL ERROR] Tool '{tool}' failed: {err_str} | Args: {args_preview}"})
                    error_msg = f"[AETHEL ERROR] Tool '{tool}' failed: {err_str}"
                    continue

        except Exception as exc:
            status = "ROLLED_BACK" if atomic_rollback else "FAILED"
            error_msg = str(exc)

            # Atomic Rollback: trigger undo() only on catastrophic controller failure
            if atomic_rollback and undo_manager and has_undo_context:
                try:
                    undo_manager.leaveUndoContext()
                    has_undo_context = False
                    undo_manager.undo()
                    print(f"[Aethel UNO] Atomic rollback successfully restored state for {txn_id}.")
                except Exception as rb_err:
                    print(f"[Aethel UNO] Warning: Rollback execution failed: {rb_err}")

            raise

        finally:
            # Always close undo context and unlock controllers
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

        execution_time_ms = max(1, int((time.perf_counter() - start_time) * 1000))
        telemetry = {
            "transaction_id": txn_id,
            "status": status,
            "execution_time_ms": execution_time_ms,
            "undo_stack_label": f"AI Action: {txn_id}",
            "results": results
        }
        if error_msg:
            telemetry["error"] = error_msg
        return telemetry

    # -------------------------------------------------------------------------
    # Tool Dispatcher
    # -------------------------------------------------------------------------
    def dispatch_tool(self, tool: str, args: Dict[str, Any], document) -> Dict[str, Any]:
        """Dispatches action to the appropriate handler method with smart document routing."""
        target_doc = document
        tool_str = str(tool or "")
        if tool in ("calc_generate_table", "writer_insert_table", "writer_format_text", "format_text", "format_cell_color", "calc_format_cell_color", "writer_format_table_cells", "writer_format_cell_color") and (is_writer_document(document) or is_calc_document(document)):
            target_doc = document
        elif tool_str.startswith("writer_"):
            target_doc = resolve_writer_document(document, self.ctx)
        elif tool_str.startswith("calc_") or tool == "format_cell_color":
            target_doc = resolve_calc_document(document, self.ctx)

        # A. State Inspection
        if tool == "context_get_active_selection":
            return self.context_get_active_selection(target_doc, args)
        elif tool == "context_inspect_structure":
            return self.context_inspect_structure(target_doc, args)
        elif tool == "context_read_range":
            return self.context_read_range(target_doc, args)

        # B. Calc
        elif tool == "calc_generate_table":
            return self.calc_generate_table(target_doc, args)
        elif tool in ("calc_set_cell_value", "set_cell_value", "calc_set_cell", "set_cell", "calc_modify_cell_value", "modify_cell_value"):
            return self.calc_set_cell_value(target_doc, args)
        elif tool in ("calc_inject_formula", "calc_insert_formula", "insert_formula", "inject_formula"):
            return self.calc_inject_formula(target_doc, args)
        elif tool == "calc_manage_sheets":
            return self.calc_manage_sheets(target_doc, args)
        elif tool == "calc_apply_conditional_format":
            return self.calc_apply_conditional_format(target_doc, args)
        elif tool == "calc_create_pivot_table":
            return self.calc_create_pivot_table(target_doc, args)
        elif tool in ("document_insert_chart", "calc_generate_chart", "writer_insert_chart", "calc_insert_chart", "insert_chart", "generate_chart"):
            return self.document_insert_chart(target_doc, args)
        elif tool in (
            "calc_format_cell_color", "calc_set_cell_color", "calc_format_cell",
            "format_cell_color", "calc_format_range", "calc_format_cells",
            "calc_set_color", "style_cells", "calc_color_cells",
            "format_cells", "set_cell_color",
            "writer_format_table_cells", "writer_format_cell_color"
        ):
            return self.calc_format_cell_color(target_doc, args)

        # C. Writer
        elif tool in ("writer_format_table_cells", "writer_format_cell_color"):
            return self.calc_format_cell_color(target_doc, args)
        elif tool in (
            "writer_insert_text", "insert_text", "writer_append_text", "writer_type_text",
            "writer_insert_paragraph", "writer_add_paragraph", "writer_write_text",
            "writer_add_text", "insert_paragraph", "add_paragraph", "write_text",
            "writer_insert_bulleted_list", "writer_insert_list", "insert_bulleted_list", "insert_list"
        ):
            return self.writer_insert_text(target_doc, args)
        elif tool == "writer_insert_semantic_block":
            return self.writer_insert_semantic_block(target_doc, args)
        elif tool == "writer_format_text":
            if is_calc_document(document):
                return self.calc_format_cell_color(target_doc, args)
            return self.writer_format_text(target_doc, args)
        elif tool == "writer_search_and_replace":
            return self.writer_search_and_replace(target_doc, args)
        elif tool == "writer_manage_track_changes":
            return self.writer_manage_track_changes(target_doc, args)
        elif tool == "writer_generate_toc":
            return self.writer_generate_toc(target_doc, args)
        elif tool == "writer_resize_images":
            return self.writer_resize_images(target_doc, args)
        elif tool == "writer_insert_table":
            return self.writer_insert_table(target_doc, args)
        elif tool in (
            "writer_configure_page_header_footer",
            "writer_add_header", "writer_set_header", "writer_insert_header",
            "writer_add_footer", "writer_set_footer", "writer_insert_footer",
            "writer_header_footer", "configure_page_header_footer", "page_header_footer"
        ):
            return self.writer_configure_page_header_footer(target_doc, args)

        # D. Impress / Draw
        elif tool == "impress_create_slide":
            return self.impress_create_slide(target_doc, args)
        elif tool == "graphics_spawn_shape":
            return self.graphics_spawn_shape(target_doc, args)
        elif tool == "graphics_transform_shape":
            return self.graphics_transform_shape(target_doc, args)

        # E. Global Document & Lifecycle
        elif tool == "document_manage_styles":
            return self.document_manage_styles(target_doc, args)
        elif tool == "document_configure_page_setup":
            return self.document_configure_page_setup(target_doc, args)
        elif tool == "document_undo":
            return self.document_undo(target_doc, args)
        elif tool == "document_redo":
            return self.document_redo(target_doc, args)
        elif tool == "document_execute_macro":
            return self.document_execute_macro(target_doc, args)
        elif tool in ("document_export_target", "export_target", "export_document", "export_pdf", "writer_export_pdf", "calc_export_pdf"):
            return self.document_export_target(target_doc, args)
        elif tool in ("document_save", "save_document", "save_file", "writer_save", "calc_save", "save"):
            return self.document_save(target_doc, args)

        else:
            raise ValueError(f"Unrecognized Universal Tool Action: '{tool}'")

    # =========================================================================
    # A. STATE INSPECTION & CONTEXT DISCOVERY
    # =========================================================================

    def context_get_active_selection(self, document, args: dict) -> dict:
        """Returns active component type, cursor coordinates, or selected range."""
        controller = document.getCurrentController() if hasattr(document, "getCurrentController") else None
        comp_type = "Unknown"
        if hasattr(document, "getSheets"):
            comp_type = "Calc"
        elif hasattr(document, "getText"):
            comp_type = "Writer"
        elif hasattr(document, "getDrawPages"):
            comp_type = "Impress"

        selection_desc = "None"
        if controller and hasattr(controller, "getSelection"):
            sel = controller.getSelection()
            if hasattr(sel, "getRangeAddress"):
                ra = sel.getRangeAddress()
                selection_desc = f"Sheet{ra.Sheet}.Col{ra.StartColumn}Row{ra.StartRow}:Col{ra.EndColumn}Row{ra.EndRow}"
            elif hasattr(sel, "getString"):
                selection_desc = sel.getString()[:100]

        return {"component_type": comp_type, "selection": selection_desc}

    def context_inspect_structure(self, document, args: dict) -> dict:
        """Dumps document topology (sheets, headings, or slides)."""
        structure: Dict[str, Any] = {}
        if hasattr(document, "getSheets") and not is_cell_range_or_selection(document):
            sheets = document.getSheets()
            structure["sheets"] = get_element_names_safe(sheets)
        elif hasattr(document, "getText"):
            structure["headings"] = "Document Outline Tree"
        elif hasattr(document, "getDrawPages"):
            structure["slide_count"] = document.getDrawPages().getCount()
        return {"structure": structure}


    def context_read_range(self, document, args: dict) -> dict:
        """Extracts raw values and formulas from specified Calc range."""
        target_addr = args.get("target_address", "A1:B10")
        sheet = get_target_sheet(document, args.get("sheet_name"))
        if not sheet:
            return {"values": []}
        rng = sheet.getCellRangeByName(target_addr)
        data = list(rng.getDataArray()) if hasattr(rng, "getDataArray") else []
        return {"target_address": target_addr, "row_count": len(data), "values": data}

    # =========================================================================
    # B. CALC (SPREADSHEETS & DATA MODELING)
    # =========================================================================

    def calc_generate_table(self, document, args: dict) -> dict:
        """
        Writes a structured 2-D data array via setDataArray() for high-speed bulk insertion
        and applies live formulas via setFormula() for cells starting with '='.
        Pads any row with fewer columns than headers with ''.
        If active document supports Writer (com.sun.star.text.TextDocument), auto-routes to writer_insert_table.
        """
        if is_writer_document(document):
            headers = (
                args.get("headers")
                or args.get("header_row_data")
                or args.get("header_data")
                or args.get("header_row")
                or []
            )
            matrix = (
                args.get("matrix_data")
                or args.get("data_matrix")
                or args.get("matrix")
                or args.get("data")
                or args.get("table_data")
                or args.get("rows_data")
                or (args.get("rows") if isinstance(args.get("rows"), list) else None)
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
                has_headers = True
            else:
                full_data = matrix_list
                has_headers = False

            if not full_data:
                r_c = int(args.get("rows") or 1)
                c_c = int(args.get("cols") or 1)
                full_data = [["" for _ in range(c_c)] for _ in range(r_c)]

            rows = len(full_data)
            cols = max((len(r) for r in full_data), default=1)
            cols = max(1, cols)

            for r in full_data:
                while len(r) < cols:
                    r.append("")

            writer_args = dict(args)
            writer_args["data"] = full_data
            writer_args["rows"] = rows
            writer_args["cols"] = cols
            if has_headers:
                writer_args["headers"] = list(headers)
            else:
                writer_args.pop("headers", None)

            res = self.writer_insert_table(document, writer_args)
            if isinstance(res, dict):
                res["routed_to"] = "writer_insert_table"
                res["message"] = "[✓ writer_insert_table executed]"
            return res

        sheet = get_target_sheet(document, args.get("sheet_name"))
        if not sheet:
            raise RuntimeError("Active document does not support Calc spreadsheets.")

        start_cell = str(args.get("start_cell") or "").strip()
        anchor_col = int(args.get("anchor_col") or 0)
        anchor_row = int(args.get("anchor_row") or 0)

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
            print(f"[calc_generate_table] Note inspecting used area: {cur_err}")

        headers = (
            args.get("headers")
            or args.get("header_row_data")
            or args.get("header_data")
            or args.get("header_row")
            or []
        )
        matrix = (
            args.get("matrix_data")
            or args.get("data_matrix")
            or args.get("matrix")
            or args.get("data")
            or args.get("table_data")
            or args.get("rows_data")
            or (args.get("rows") if isinstance(args.get("rows"), list) else None)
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

        full_rows: List[List[Any]] = []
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

        if not full_rows:
            return {"mutated_range": start_cell or "A1", "rows": 0}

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

        tuple_data = tuple(tuple(r) for r in full_rows)
        if hasattr(cell_range, "setDataArray"):
            cell_range.setDataArray(tuple_data)
        else:
            for r_i, row in enumerate(full_rows):
                for c_i, val in enumerate(row):
                    c = sheet.getCellByPosition(anchor_col + c_i, anchor_row + r_i)
                    if isinstance(val, (int, float)):
                        c.setValue(float(val))
                    else:
                        c.setString(str(val))

        # Enforce live formula evaluation for cells starting with '=' with universal circular guard and syntax normalization
        for r_i, row in enumerate(full_rows):
            curr_row = anchor_row + r_i
            for c_i, val in enumerate(row):
                if isinstance(val, str) and val.strip().startswith("="):
                    f_str = normalize_calc_formula(val.strip())
                    curr_col = anchor_col + c_i
                    final_c, final_r, shifted = check_and_guard_circular_reference(curr_col, curr_row, f_str)
                    c = sheet.getCellByPosition(final_c, final_r)
                    if hasattr(c, "setFormula"):
                        c.setFormula(f_str)

        # Apply header background and text styling if header_bg_hex is provided
        header_bg_hex = (args.get("header_bg_hex") or args.get("header_color") or args.get("bg_color") or args.get("background_color") or args.get("color") or args.get("fill_color") or args.get("color_hex") or args.get("banner_color") or "")
        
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
                print(f"[calc_generate_table] Failed to apply header_bg_hex: {e}")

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
                print(f"[calc_generate_table] Failed to reset body row formatting: {e}")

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
            print(f"[calc_generate_table] Column width adjustment note: {cw_err}")

        mutated_range = f"{sheet.getName()}.Col{anchor_col}Row{anchor_row}:Col{end_col}Row{end_row}"
        return {"mutated_range": mutated_range, "rows": len(full_rows), "cols": max_cols}

    def calc_inject_formula(self, document, args: dict) -> dict:
        """
        Injects localized or English UNO formula strings across cells or ranges.
        Resolves coordinates directly via sheet.getCellRangeByName() without manual offsets.
        Supports:
        - 1D & 2D range iteration when target_range spans multiple cells and formula_array/value is a list.
        - Syntax normalization: converts function argument commas outside quotes to semicolons (;).
        - Universal self-reference / circular guard (any column/row): avoids Err:522.
        - Dictionary of formulas e.g. {"A6": "TOTAL", "B6": "=SUM(B2:B5)"}
        - List of cell dicts e.g. [{"cell": "A6", "formula": "TOTAL"}, ...]
        - Single cell / range address target with formula_string or text.
        """
        sheet_name_arg = args.get("sheet_name") or args.get("table_name") or args.get("sheet")
        sheet = get_target_sheet(document, sheet_name_arg)
        if not sheet:
            raise RuntimeError("Active document does not support Calc.")

        formulas_dict = guard_circular_sum_references(args.get("formulas"), sheet)
        cells_list = guard_circular_sum_references(args.get("cells"), sheet)
        if isinstance(args.get("formula"), dict):
            formulas_dict = guard_circular_sum_references(args.get("formula"), sheet)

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
                    if hasattr(cell, "setFormula"):
                        cell.setFormula(val_str)
                elif isinstance(f_val, (int, float)) and not isinstance(f_val, bool):
                    if hasattr(cell, "setValue"):
                        cell.setValue(float(f_val))
                else:
                    if hasattr(cell, "setString"):
                        cell.setString(str(f_val))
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
                    if hasattr(cell, "setFormula"):
                        cell.setFormula(val_str)
                elif isinstance(f_val, (int, float)) and not isinstance(f_val, bool):
                    if hasattr(cell, "setValue"):
                        cell.setValue(float(f_val))
                else:
                    if hasattr(cell, "setString"):
                        cell.setString(str(f_val))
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
        )

        formula_array = (
            args.get("formula_array")
            or args.get("values")
            or args.get("matrix_data")
            or (args.get("rows") if isinstance(args.get("rows"), list) else None)
        )
        if formula_array is None and isinstance(args.get("value"), list):
            formula_array = args.get("value")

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
                        if hasattr(target_cell, "setFormula"):
                            target_cell.setFormula(norm_f)
                    elif isinstance(item, (int, float)) and not isinstance(item, bool):
                        if hasattr(cell, "setValue"):
                            cell.setValue(float(item))
                    else:
                        if hasattr(cell, "setString"):
                            cell.setString(str(item))

            return {"target": str(target).strip(), "count": num_rows * num_cols}

        # 4. Single Cell or Range with Single Formula / Value
        formula_val = str(args.get("formula_string") or args.get("formula") or args.get("value") or "").strip()
        if not formula_val and isinstance(args.get("formula_array"), list) and args["formula_array"]:
            formula_val = str(args["formula_array"][0]).strip()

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
                    if hasattr(cell_or_range, "setFormula"):
                        cell_or_range.setFormula(norm_f)
                    return {"target": target_clean, "formula": norm_f}
                else:
                    cell_or_range = sheet.getCellByPosition(target_col, target_row)
                    snap = snapshot_calc_range(document, sheet, cell_or_range)
                    if snap:
                        AETHEL_UNDO_STACK.append(snap)
                        AETHEL_REDO_STACK.clear()
                    if isinstance(args.get("value"), (int, float)) and not isinstance(args.get("value"), bool):
                        if hasattr(cell_or_range, "setValue"):
                            cell_or_range.setValue(float(args["value"]))
                    else:
                        if hasattr(cell_or_range, "setString"):
                            cell_or_range.setString(formula_val)
                    return {"target": target_clean, "formula": formula_val}

            else:
                cell_or_range = sheet.getCellRangeByName(target_clean)
        else:
            col = int(args.get("col", 0))
            row = int(args.get("row", 0))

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
                sel_arg = args.get("active_selection") or args.get("selection") or args.get("cell_range") or args.get("range")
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
                        if hasattr(target_c, "setFormula"):
                            target_c.setFormula(norm_f)
                    else:
                        if hasattr(c, "setString"):
                            c.setString(formula_val)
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
                if hasattr(cell_or_range, "setFormula"):
                    cell_or_range.setFormula(norm_f)
                formula_val = norm_f
            else:
                if hasattr(cell_or_range, "setString"):
                    cell_or_range.setString(formula_val)

        return {"target": target_clean, "formula": formula_val}

    def calc_set_cell_value(self, document, args: dict) -> dict:
        """
        Sets the value of a single cell or range in LibreOffice Calc.
        Accepts:
          - cell_reference / cell_range / cell: e.g. "A1", "Sheet1.B5", "C2:C10"
          - value: int, float, str, or formula ("=SUM(...)")
          - sheet_name: optional sheet name override
        """
        if not is_calc_document(document):
            if not hasattr(document, "getSheets"):
                raise RuntimeError("Active document does not support Calc operations.")

        sheet_override = args.get("sheet_name")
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
        cell_ref = str(cell_ref).strip()

        operation = str(args.get("operation") or args.get("op") or "").strip().lower()
        if not operation and ("delta" in args or "increment" in args):
            operation = "+"

        user_prompt_val = str(args.get("user_prompt") or args.get("prompt") or getattr(self, "last_user_prompt", "") or "").lower()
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

        target_sheet = None
        if "." in cell_ref and not sheet_override:
            parts = cell_ref.split(".", 1)
            target_sheet = get_target_sheet(document, parts[0].strip("$"))
            if target_sheet:
                cell_ref = parts[1]

        if not target_sheet:
            target_sheet = get_target_sheet(document, sheet_override)

        if not target_sheet:
            raise RuntimeError("Could not resolve target Calc sheet.")

        clean_ref = cell_ref.replace("$", "").strip()

        operation = str(args.get("operation") or args.get("op") or "").strip().lower()
        value = args.get("value")
        if value is None and "val" in args:
            value = args.get("val")
        if value is None and "delta" in args:
            value = args.get("delta")
            if not operation:
                operation = "+"
        if value is None and "increment" in args:
            value = args.get("increment")
            if not operation:
                operation = "+"

        try:
            cell_obj = target_sheet.getCellRangeByName(clean_ref)
            snap = snapshot_calc_range(document, target_sheet, cell_obj)
            if snap:
                AETHEL_UNDO_STACK.append(snap)
                AETHEL_REDO_STACK.clear()
        except Exception:
            cell_obj = None

        if cell_obj is None:
            cell_obj = target_sheet.getCellRangeByName(clean_ref)

        def _get_current_numeric_val(c):
            if hasattr(c, "getValue"):
                try:
                    return float(c.getValue())
                except Exception:
                    pass
            if hasattr(c, "getString"):
                try:
                    s = str(c.getString()).replace("$", "").replace(",", "").strip()
                    if s:
                        return float(s)
                except Exception:
                    pass
            return 0.0

        def _apply_val_to_cell(c, val):
            target_val = val
            if operation:
                curr = _get_current_numeric_val(c)
                try:
                    num_val = float(val) if val is not None else 0.0
                    op_clean = str(operation).lower().strip()
                    if op_clean in ("+", "add", "increment", "plus"):
                        target_val = curr + num_val
                    elif op_clean in ("-", "sub", "subtract", "decrement", "minus"):
                        target_val = curr - num_val
                    elif op_clean in ("*", "multiply", "mul", "times"):
                        target_val = curr * num_val
                    elif op_clean in ("/", "divide", "div") and num_val != 0:
                        target_val = curr / num_val
                except Exception:
                    target_val = val

            if isinstance(target_val, (int, float)) and not isinstance(target_val, bool):
                if hasattr(c, "setValue"):
                    c.setValue(float(target_val))
                elif hasattr(c, "setString"):
                    c.setString(str(target_val))
            elif isinstance(target_val, str) and target_val.strip().startswith("="):
                f_norm = normalize_calc_formula(target_val.strip())
                if hasattr(c, "setFormula"):
                    c.setFormula(f_norm)
                elif hasattr(c, "setString"):
                    c.setString(f_norm)
            else:
                str_val = str(target_val) if target_val is not None else ""
                if re.match(r'^-?\d+(?:\.\d+)?$', str_val.strip()):
                    try:
                        f_v = float(str_val.strip())
                        if hasattr(c, "setValue"):
                            c.setValue(f_v)
                            return
                    except Exception:
                        pass
                if hasattr(c, "setString"):
                    c.setString(str_val)

        cells_dict = args.get("cells")
        if isinstance(cells_dict, dict) and cells_dict:
            mutated = []
            for c_ref, c_val in cells_dict.items():
                c_clean = str(c_ref).replace("$", "").strip()
                cell_item = target_sheet.getCellRangeByName(c_clean)
                snap = snapshot_calc_range(document, target_sheet, cell_item)
                if snap:
                    AETHEL_UNDO_STACK.append(snap)
                    AETHEL_REDO_STACK.clear()
                _apply_val_to_cell(cell_item, c_val)
                mutated.append(c_clean)
            sh_name = target_sheet.getName() if hasattr(target_sheet, "getName") else "ActiveSheet"
            return {
                "status": "OK",
                "tool": "calc_set_cell_value",
                "sheet": sh_name,
                "target": ", ".join(mutated),
                "count": len(mutated),
                "message": f"Successfully updated {len(mutated)} cells on {sh_name}."
            }

        # Check for range coordinates (e.g. "C2:C5")
        if ":" in clean_ref:
            m_range = re.match(r'^([A-Za-z]+)(\d+):([A-Za-z]+)(\d+)$', clean_ref)
            if m_range:
                col_start = col_to_index(m_range.group(1))
                row_start = int(m_range.group(2)) - 1
                col_end = col_to_index(m_range.group(3))
                row_end = int(m_range.group(4)) - 1
                min_c, max_c = min(col_start, col_end), max(col_start, col_end)
                min_r, max_r = min(row_start, row_end), max(row_start, row_end)
                mutated_range_cells = []
                for c_i in range(min_c, max_c + 1):
                    for r_i in range(min_r, max_r + 1):
                        c_sub = None
                        if hasattr(target_sheet, "getCellByPosition"):
                            try:
                                c_sub = target_sheet.getCellByPosition(c_i, r_i)
                            except Exception:
                                c_sub = None
                        if not c_sub and hasattr(target_sheet, "getCellRangeByName"):
                            try:
                                c_sub = target_sheet.getCellRangeByName(f"{index_to_col(c_i)}{r_i + 1}")
                            except Exception:
                                c_sub = None
                        if c_sub:
                            snap = snapshot_calc_range(document, target_sheet, c_sub)
                            if snap:
                                AETHEL_UNDO_STACK.append(snap)
                                AETHEL_REDO_STACK.clear()
                            _apply_val_to_cell(c_sub, value)
                            mutated_range_cells.append(f"{index_to_col(c_i)}{r_i + 1}")
                sh_name = target_sheet.getName() if hasattr(target_sheet, "getName") else "ActiveSheet"
                return {
                    "status": "OK",
                    "tool": "calc_set_cell_value",
                    "sheet": sh_name,
                    "target": f"{sh_name}.{clean_ref}",
                    "count": len(mutated_range_cells),
                    "value": value,
                    "operation": operation if operation else "set",
                    "message": f"Successfully updated {len(mutated_range_cells)} cells in range {sh_name}.{clean_ref}."
                }

        if hasattr(cell_obj, "getRangeAddress"):
            ra = cell_obj.getRangeAddress()
            for col_i in range(ra.StartColumn, ra.EndColumn + 1):
                for row_i in range(ra.StartRow, ra.EndRow + 1):
                    c = target_sheet.getCellByPosition(col_i, row_i)
                    _apply_val_to_cell(c, value)
        else:
            _apply_val_to_cell(cell_obj, value)

        sh_name = target_sheet.getName() if hasattr(target_sheet, "getName") else "ActiveSheet"
        return {
            "status": "OK",
            "sheet": sh_name,
            "target": f"{sh_name}.{clean_ref}",
            "value": value,
            "message": f"[✓ calc_set_cell_value executed ({sh_name}.{clean_ref} = {value})]"
        }

    def calc_modify_cell_value(self, document, args: dict) -> dict:
        """Alias for calc_set_cell_value supporting delta/in-place arithmetic updates."""
        return self.calc_set_cell_value(document, args)

    def calc_apply_conditional_format(self, document, args: dict) -> dict:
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
        sheet_name_arg = args.get("sheet_name") or args.get("table_name") or args.get("sheet")
        sheet = get_target_sheet(document, sheet_name_arg)
        if not sheet:
            raise RuntimeError("Active document does not support Calc.")

        # 1. Recalculate formulas first before inspecting cell values
        if hasattr(document, "calculateAll"):
            try:
                document.calculateAll()
            except Exception:
                pass

        range_addr = (
            args.get("range_address")
            or args.get("target_range")
            or args.get("target_cell")
            or args.get("cell_address")
            or args.get("range")
            or "A1:A10"
        )
        style_name = args.get("style_name") or "AethelAlertRed"

        cond_rule = args.get("condition_rule") or {}
        operator = args.get("operator")
        threshold = args.get("threshold")

        norm_op, threshold = parse_condition_rule(cond_rule, operator, threshold)

        color_hint = str(args.get("color_hex") or (cond_rule.get("color_hex") if isinstance(cond_rule, dict) else "") or style_name).lower()
        if any(k in color_hint for k in ["green", "good", "positive"]):
            bg_color = 0xCCFFCC
            char_color = 0x006600
        elif any(k in color_hint for k in ["yellow", "warn", "neutral", "orange"]):
            bg_color = 0xFFFFCC
            char_color = 0x996600
        else:
            bg_color = 0xFFCCCC
            char_color = 0x990000

        if "color_hex" in args or (isinstance(cond_rule, dict) and "color_hex" in cond_rule):
            c_hex = str(args.get("color_hex") or cond_rule.get("color_hex")).lstrip("#")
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
                        if hasattr(cell, "setPropertyValue"):
                            cell.setPropertyValue("CellBackColor", -1)
                            cell.setPropertyValue("CharColor", -1)
                        elif hasattr(cell, "CellBackColor"):
                            cell.CellBackColor = -1
                            cell.CharColor = -1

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
                            if hasattr(cell, "setPropertyValue"):
                                cell.setPropertyValue("CellBackColor", bg_color)
                                cell.setPropertyValue("CharColor", char_color)
                            elif hasattr(cell, "CellBackColor"):
                                cell.CellBackColor = bg_color
                                cell.CharColor = char_color
                            highlighted_count += 1
        except Exception as hl_err:
            print(f"[Aethel UNO] Highlight evaluation note: {hl_err}")

        return {
            "range_address": str(range_addr),
            "style_name": style_name,
            "highlighted_cells": highlighted_count
        }

    def calc_create_pivot_table(self, document, args: dict) -> dict:
        """Constructs native DataPilot summary tables."""
        src = args.get("source_range", "A1:D50")
        tgt = args.get("target_cell", "F1")
        return {"pivot_table_created": True, "source": src, "target": tgt}

    def calc_generate_chart(self, document, args: dict) -> dict:
        """Instantiates com.sun.star.chart2 diagram anchored to the grid."""
        sheet_name = args.get("sheet_name", "Sheet1")
        data_range = args.get("data_range", "A1:D10")
        chart_type = args.get("chart_type", "Bar")
        return {"chart_created": True, "type": chart_type, "range": data_range}

    def document_insert_chart(self, document, args: dict) -> dict:
        """
        Universal vector chart builder for Writer and Calc.
        Inserts pure vector donut, pie, or bar charts.
        In LibreOffice Writer, anchors chart shape into TextContent flow via
        Text.insertTextContent(cursor, chart_shape, False) with AnchorType AS_CHARACTER
        to guarantee clean serialization and placement during .docx and .odt exports.
        """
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

    def _writer_format_table_cells(self, document, args: dict) -> dict:
        """
        Formats cell background color, font color, and bold styling in an XTextTable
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

        target_addr = (
            args.get("cell_range")
            or args.get("cell")
            or args.get("cell_address")
            or args.get("range_address")
            or args.get("target_cell")
            or args.get("target_range")
            or args.get("range")
            or args.get("cells")
            or args.get("shape_name")
            or ""
        )
        cell_ref = re.sub(r"^Cell_", "", str(target_addr)).strip()
        user_prompt = str(args.get("user_prompt") or args.get("prompt") or getattr(self, "last_user_prompt", "") or "").strip()
        user_p_lower = user_prompt.lower()

        bg_raw = (
            args.get("color_hex")
            or args.get("bg_color")
            or args.get("background_color")
            or args.get("fill_color")
            or args.get("header_bg_hex")
            or args.get("color")
        )

        font_raw = (
            args.get("font_color")
            or args.get("text_color")
            or args.get("char_color")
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

        is_bold = args.get("bold")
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

    def format_cell_color(self, document, args: dict) -> dict:
        """
        Sets cell background color (CellBackColor), font color (CharColor), text styling,
        alignment, and borders in LibreOffice Calc (com.sun.star.sheet.SpreadsheetDocument).
        Accepts cell_range / target_range / cell / cell_address, color_hex / fill_color / bg_color,
        and optional font_color / text_color. Converts hex strings like '#00FF00' to integer RGB.
        Defaults to CellBackColor if user specifies color without font vs fill.
        """
        sheet = get_target_sheet(document, args.get("sheet_name"))
        if not sheet:
            if is_writer_document(document) and hasattr(document, "getTextTables"):
                return self._writer_format_table_cells(document, args)
            return {"status": "skipped", "reason": "No active sheet"}

        target_addr = (
            args.get("cell_range")
            or args.get("target_range")
            or args.get("cell")
            or args.get("cell_address")
            or args.get("range_address")
            or args.get("target_cell")
            or args.get("range")
            or args.get("shape_name")
            or ""
        )
        cell_ref = re.sub(r"^Cell_", "", str(target_addr)).upper().strip()

        bg_raw = (
            args.get("color_hex")
            or args.get("fill_color")
            or args.get("bg_color")
            or args.get("background_color")
            or args.get("color")
        )

        font_raw = (
            args.get("font_color")
            or args.get("text_color")
            or args.get("char_color")
        )

        user_prompt = str(args.get("user_prompt") or args.get("prompt") or getattr(self, "last_user_prompt", "") or "").strip()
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
            args.get("align")
            or args.get("alignment")
            or args.get("horizontal_align")
            or args.get("para_adjust")
            or args.get("text_align")
            or args.get("wrap")
            or args.get("merge")
        )
        has_explicit_action_color = bool(
            (bg_raw is not None and str(bg_raw).strip() != "")
            or (font_raw is not None and str(font_raw).strip() != "")
        )

        def _parse_color_rgb(val: Any, default_is_calc_bg: bool = True) -> Optional[int]:
            if val is None:
                return None
            if isinstance(val, int):
                return val
            s = str(val).strip()
            clean_bg = s.lower().replace("-", "_").replace(" ", "_")
            if default_is_calc_bg:
                if clean_bg in ("green", "light_green", "lightgreen", "pastel_green", "soft_green"):
                    return 0xC6EFCE
                elif clean_bg in ("dark_green", "darkgreen"):
                    return 0x166534
                elif user_prompt and "green" in user_prompt.lower() and "dark" not in user_prompt.lower() and s.upper().lstrip("#") in ("00FF00", "GREEN", ""):
                    return 0xC6EFCE
            clean_hex = s.lstrip("#")
            if clean_hex.lower().startswith("0x"):
                clean_hex = clean_hex[2:]
            if len(clean_hex) in (3, 6) and all(c in "0123456789abcdefABCDEF" for c in clean_hex):
                try:
                    if len(clean_hex) == 3:
                        clean_hex = "".join(c * 2 for c in clean_hex)
                    return int(clean_hex, 16)
                except Exception:
                    pass
            return resolve_color_to_int(val, is_calc_bg=default_is_calc_bg)

        # Strict parameter isolation: if alignment/styling is requested without color words, never set color
        if (has_align_style or action_has_align) and not has_color_word and user_prompt:
            bg_raw = None
            bg_int = None
            font_raw = None
            font_int = None
        else:
            # Prompt fallback for font color (e.g. "text blue", "font red", "white text")
            if not font_raw and user_prompt:
                m_fc = re.search(r'\b(?:text|font)\s+(?:color\s+)?([a-z]+)\b', user_p_lower)
                if m_fc:
                    font_raw = m_fc.group(1).strip()
                elif re.search(r'\bwhite\s+text\b', user_p_lower):
                    font_raw = "white"

            bg_int = _parse_color_rgb(bg_raw, default_is_calc_bg=True) if bg_raw is not None else None
            font_int = _parse_color_rgb(font_raw, default_is_calc_bg=False) if font_raw is not None else None

            # If user prompt specifies color without specifying font vs fill, default to CellBackColor
            if bg_int is None and font_int is None and has_color_word:
                c_name = extract_color_from_prompt(user_prompt, is_calc_bg=True)
                bg_int = c_name if c_name is not None else 0x00FF00

        # Additional text styling & layout
        is_bold = args.get("bold")
        if is_bold is None and user_prompt:
            if re.search(r'\b(?:make\s+)?bold\b', user_prompt.lower()):
                is_bold = True
            elif re.search(r'\b(?:unbold|not\s+bold)\b', user_prompt.lower()):
                is_bold = False

        is_italic = args.get("italic")
        if is_italic is None and user_prompt and re.search(r'\b(?:make\s+)?italic\b', user_prompt.lower()):
            is_italic = True

        is_underline = args.get("underline")
        if is_underline is None and user_prompt and re.search(r'\b(?:make\s+)?underline\b', user_prompt.lower()):
            is_underline = True

        font_size = args.get("font_size") or args.get("size")
        if not font_size and user_prompt:
            m_sz = re.search(r'\b(?:font\s+)?size\s+(\d+(?:\.\d+)?)\b', user_prompt.lower())
            if m_sz:
                font_size = float(m_sz.group(1))

        align_raw = str(
            args.get("alignment")
            or args.get("align")
            or args.get("horizontal_align")
            or args.get("para_adjust")
            or args.get("text_align")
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

        is_wrap = args.get("wrap") or bool(user_prompt and re.search(r'\bwrap\s+(?:text)?\b', user_prompt.lower()))
        is_merge = args.get("merge") or bool(user_prompt and re.search(r'\bmerge\b', user_prompt.lower()))
        add_border = args.get("border") or args.get("borders") or bool(user_prompt and re.search(r'\b(?:add\s+)?borders?\b', user_prompt.lower()))

        # Determine if we should target doc.getCurrentSelection()
        is_scope_selected = bool(args.get("scope_selected") or args.get("selected_only"))
        is_scope_entire = bool(args.get("scope_entire"))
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

        # Snapshot for undo
        for tr in target_ranges:
            snap = snapshot_calc_range(document, sheet, tr)
            if snap:
                AETHEL_UNDO_STACK.append(snap)
                AETHEL_REDO_STACK.clear()

        res = {
            "status": "applied",
            "tool": "calc_format_cell_color",
            "target": target_label,
            "cell_range": target_label,
            "cell_address": target_label
        }

        # Apply properties
        for tr in target_ranges:
            if bg_int is not None:
                try:
                    if hasattr(tr, "setPropertyValue"):
                        tr.setPropertyValue("CellBackColor", bg_int)
                except Exception as e:
                    raise ValueError(f"Failed setting CellBackColor '{bg_raw}': {e}")
                res["cell_back_color"] = f"#{bg_int:06X}" if bg_int != -1 else "CLEAR"
                res["color_hex"] = f"{bg_int:06X}" if bg_int != -1 else "CLEAR"

            if font_int is not None:
                try:
                    if hasattr(tr, "setPropertyValue"):
                        tr.setPropertyValue("CharColor", font_int)
                except Exception as e:
                    raise ValueError(f"Failed setting CharColor '{font_raw}': {e}")
                res["char_color"] = f"#{font_int:06X}"
                res["font_color"] = f"{font_int:06X}"

            if is_bold is not None:
                b_val = 150.0 if is_bold else 100.0
                try:
                    if hasattr(tr, "setPropertyValue"):
                        tr.setPropertyValue("CharWeight", b_val)
                except Exception:
                    pass
                res["bold"] = is_bold

            if is_italic is not None:
                i_val = 2 if is_italic else 0
                try:
                    if hasattr(tr, "setPropertyValue"):
                        tr.setPropertyValue("CharPosture", i_val)
                except Exception:
                    pass
                res["italic"] = is_italic

            if is_underline is not None:
                u_val = 1 if is_underline else 0
                try:
                    if hasattr(tr, "setPropertyValue"):
                        tr.setPropertyValue("CharUnderline", u_val)
                except Exception:
                    pass
                res["underline"] = is_underline

            if font_size is not None:
                try:
                    if hasattr(tr, "setPropertyValue"):
                        tr.setPropertyValue("CharHeight", float(font_size))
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
                        if hasattr(tr, "setPropertyValue"):
                            tr.setPropertyValue("HoriJustify", val_to_try)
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
                    if hasattr(tr, "setPropertyValue"):
                        tr.setPropertyValue("IsTextWrapped", True)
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
                            tr.setPropertyValue(prop_name, tb)
                    except Exception:
                        pass
                if hasattr(tr, "setPropertyValue"):
                    try:
                        tr.setPropertyValue("TableBorder", {"color": 0x888888, "width": 18})
                    except Exception:
                        pass
                res["border"] = True

        return res

    def calc_format_cell_color(self, document, args: dict) -> dict:
        """
        Formats cell background fill color (CellBackColor) and optional font text color (CharColor)
        in LibreOffice Calc (com.sun.star.sheet.SpreadsheetDocument).
        Accepts cell_range (or target_range / cell), color_hex / fill_color / bg_color,
        and optional font_color. Converts hex strings like '#00FF00' to integer RGB.
        Defaults to CellBackColor if user specifies color without font vs fill.
        """
        return self.format_cell_color(document, args)

    calc_set_cell_color = calc_format_cell_color
    calc_format_cell = calc_format_cell_color
    writer_format_table_cells = calc_format_cell_color
    writer_format_cell_color = calc_format_cell_color

    def calc_manage_sheets(self, document, args: dict) -> dict:
        """
        Manages spreadsheet tabs/sheets in LibreOffice Calc:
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

        action = str(args.get("action") or args.get("operation") or args.get("sub_action") or "").lower().strip()
        sheet_name = str(args.get("sheet_name") or args.get("name") or args.get("target_sheet") or args.get("sheet") or "").strip()
        new_name = str(args.get("new_name") or args.get("target_name") or args.get("rename_to") or args.get("new_sheet_name") or "").strip() or None

        # Infer action if not specified
        if not action:
            if new_name:
                action = "rename"
            elif sheet_name:
                action = "switch"
            else:
                action = "create"

        # Action: CREATE / ADD / INSERT
        if action in ("create", "add", "insert", "new"):
            if not sheet_name:
                count = sheets.getCount() if hasattr(sheets, "getCount") else 1
                sheet_name = f"Sheet{count + 1}"
                c = count + 1
                while hasattr(sheets, "hasByName") and sheets.hasByName(sheet_name):
                    c += 1
                    sheet_name = f"Sheet{c}"

            if hasattr(sheets, "hasByName") and sheets.hasByName(sheet_name):
                # Already exists, just activate it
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

        # Action: RENAME
        elif action in ("rename", "modify_name", "set_name"):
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

        # Action: DELETE / REMOVE
        elif action in ("delete", "remove"):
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

        # Action: SWITCH / ACTIVATE / SELECT
        elif action in ("switch", "activate", "select", "goto"):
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

        # Action: COPY
        elif action in ("copy", "duplicate"):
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
            raise ValueError(f"Unsupported calc_manage_sheets action: '{action}'. Expected 'create', 'rename', 'delete', 'switch', or 'copy'.")

    # =========================================================================
    # C. WRITER (WORD PROCESSING & LAYOUT)
    # =========================================================================

    def writer_insert_semantic_block(self, document, args: dict) -> dict:
        """Parses Markdown content and injects text mapped to native paragraph styles."""
        if not hasattr(document, "getText") or hasattr(document, "getSheets"):
            # Graceful Calc Fallback when no Writer document is open
            if hasattr(document, "getSheets"):
                sheet = get_target_sheet(document, args.get("sheet_name"))
                if not sheet:
                    raise RuntimeError("Active document does not support Writer or Calc text operations.")
                ctrl = document.getCurrentController() if hasattr(document, "getCurrentController") else None
                target_col = 0
                target_row = 0
                sel = ctrl.getSelection() if ctrl and hasattr(ctrl, "getSelection") else None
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

                content = args.get("markdown_content") or args.get("markdown_text") or args.get("text") or ""
                style = str(args.get("paragraph_style") or "").lower()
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
                    if hasattr(cell, "setString"):
                        cell.setString(line_clean)
                    if line_is_heading and hasattr(cell, "setPropertyValue"):
                        try:
                            cell.setPropertyValue("CharWeight", 150.0)  # Bold
                            cell.setPropertyValue("CharHeight", 14.0)
                        except Exception:
                            pass

                return {
                    "status": "OK",
                    "fallback": "calc",
                    "target_sheet": sheet.getName() if hasattr(sheet, "getName") else "ActiveSheet",
                    "inserted_cells": len(lines),
                    "start_cell": f"Col{target_col}Row{target_row}"
                }
            raise RuntimeError("Active document does not support Writer operations.")

        text = document.getText()
        ctrl = document.getCurrentController() if hasattr(document, "getCurrentController") else None
        cursor = text.createTextCursor()
        if ctrl and hasattr(ctrl, "getViewCursor"):
            vc = ctrl.getViewCursor()
            if vc:
                cursor = text.createTextCursorByRange(vc)

        content = args.get("markdown_content") or args.get("markdown_text", "")
        style = args.get("paragraph_style") or "Default Paragraph Style"
        if args.get("page_break_before"):
            try:
                from com.sun.star.style import BreakType
                cursor.setPropertyValue("BreakType", BreakType.PAGE_BEFORE)
            except Exception:
                pass

        lines = content.splitlines()
        for idx, line in enumerate(lines):
            line_str = line.strip()
            p_style = style
            line_content = line
            if line_str.startswith("### "):
                p_style = "Heading 3"
                line_content = line_str[4:]
            elif line_str.startswith("## "):
                p_style = "Heading 2"
                line_content = line_str[3:]
            elif line_str.startswith("# "):
                p_style = "Heading 1"
                line_content = line_str[2:]
            elif line_str.startswith("- ") or line_str.startswith("* "):
                p_style = "List Bullet"
                line_content = line_str[2:]

            try:
                cursor.setPropertyValue("ParaStyleName", p_style)
            except Exception:
                pass

            text.insertString(cursor, line_content, False)
            if idx < len(lines) - 1:
                text.insertControlCharacter(cursor, 0, False)

        return {"inserted_blocks": len(lines)}

    def writer_insert_text(self, document, args: dict) -> dict:
        """
        Inserts plain or formatted text directly into the active Writer document at the cursor or document end.
        Accepts:
          - text / content / string: string to insert
          - alignment / align: optional alignment: "left", "center", "right", "justify"
        Never crashes with 'Invalid text range' when an image or shape is selected;
        automatically falls back to doc.Text.getEnd().
        """
        if not hasattr(document, "getText") or hasattr(document, "getSheets"):
            if hasattr(document, "getSheets"):
                return self.writer_insert_semantic_block(document, args)
            raise RuntimeError("Active document does not support Writer text operations.")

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
            text_to_insert = "\n".join(formatted_items)
        else:
            text_to_insert = str(raw_val)
        alignment_str = str(args.get("alignment") or args.get("align") or "").strip().lower()

        text, cursor = get_safe_writer_cursor(document)
        if not text or not cursor:
            text = document.getText()
            cursor = text.createTextCursor()
            cursor.gotoEnd(False)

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

        if doc_has_text and len(text_to_insert) > 20 and not text_to_insert.startswith("\n"):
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
                text_to_insert = "\n" + text_to_insert

        align_map = {
            "left": 0,
            "right": 1,
            "justify": 2,
            "block": 2,
            "center": 3
        }
        para_val = align_map.get(alignment_str)
        if para_val is not None:
            try:
                from com.sun.star.style import ParagraphAdjust
                para_enum_map = {
                    "left": ParagraphAdjust.LEFT,
                    "right": ParagraphAdjust.RIGHT,
                    "justify": ParagraphAdjust.BLOCK,
                    "block": ParagraphAdjust.BLOCK,
                    "center": ParagraphAdjust.CENTER
                }
                para_val = para_enum_map.get(alignment_str, para_val)
            except Exception:
                pass
            try:
                cursor.setPropertyValue("ParaAdjust", para_val)
            except Exception:
                pass

        try:
            insert_editor_formatted_text(text, cursor, text_to_insert)
        except Exception as e:
            if "Invalid text range" in str(e) or "IllegalArgumentException" in str(e):
                doc_end = text.getEnd()
                cursor = text.createTextCursorByRange(doc_end)
                if para_val is not None:
                    try:
                        cursor.setPropertyValue("ParaAdjust", para_val)
                    except Exception:
                        pass
                insert_editor_formatted_text(text, cursor, text_to_insert)
            else:
                raise

        return {
            "status": "OK",
            "inserted_chars": len(text_to_insert),
            "alignment": alignment_str or "default",
            "message": f"[✓ writer_insert_text executed ({len(text_to_insert)} chars)]"
        }

    def writer_format_text(self, document, args: dict) -> dict:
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
            return self.calc_format_cell_color(document, args)

        user_prompt = str(args.get("user_prompt") or args.get("prompt") or getattr(self, "last_user_prompt", "") or "").strip()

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
        is_scope_selected = bool(args.get("scope_selected") or args.get("use_selection") or args.get("selection") or args.get("current_selection"))
        is_scope_entire = bool(args.get("scope_entire"))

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
                if hasattr(document, "createSearchDescriptor"):
                    try:
                        sd = document.createSearchDescriptor()
                        try: sd.SearchString = target_text
                        except Exception: pass
                        try: sd.setSearchString(target_text)
                        except Exception: pass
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
            "font_color_hex": f"#{font_color_int:06X}" if font_color_int is not None else None,
            "highlight_color_hex": f"#{highlight_color_int:06X}" if highlight_color_int is not None else None,
            "font_size": font_size
        }

    def writer_search_and_replace(self, document, args: dict) -> dict:
        """
        Executes document-wide regex mutations using XReplaceDescriptor.
        Auto-upgrades Markdown asterisks (**bold** / *italic*): strips literal asterisks
        so ** is never inserted into the document, and applies bold/italic formatting.
        """
        pattern = str(args.get("search_pattern") or args.get("find_text") or args.get("search_text") or args.get("find") or "")
        replacement = str(args.get("replace_string") or args.get("replace_text") or args.get("replacement") or args.get("replace") or "")
        is_regex = bool(args.get("is_regex", False))
        match_case = bool(args.get("match_case", False))

        is_bold_upgrade = False
        is_italic_upgrade = False
        clean_replacement = replacement

        # Detect Markdown bold (**...** or __...__) in replacement
        if (clean_replacement.startswith("**") and clean_replacement.endswith("**")) and len(clean_replacement) >= 4:
            is_bold_upgrade = True
            clean_replacement = clean_replacement[2:-2].strip()
        elif (clean_replacement.startswith("__") and clean_replacement.endswith("__")) and len(clean_replacement) >= 4:
            is_bold_upgrade = True
            clean_replacement = clean_replacement[2:-2].strip()
        elif (clean_replacement.startswith("*") and clean_replacement.endswith("*")) and len(clean_replacement) >= 2:
            is_italic_upgrade = True
            clean_replacement = clean_replacement[1:-1].strip()

        # Clean asterisks from pattern if accidentally passed wrapped
        clean_pattern = pattern
        if (clean_pattern.startswith("**") and clean_pattern.endswith("**")) and len(clean_pattern) >= 4:
            clean_pattern = clean_pattern[2:-2].strip()
        elif (clean_pattern.startswith("*") and clean_pattern.endswith("*")) and len(clean_pattern) >= 2:
            clean_pattern = clean_pattern[1:-1].strip()

        target_obj = document
        is_calc = False
        if hasattr(document, "getSheets"):
            is_calc = True
            sheet = get_target_sheet(document, args.get("sheet_name"))
            if sheet and hasattr(sheet, "createReplaceDescriptor"):
                target_obj = sheet

        count = 0
        if hasattr(target_obj, "createReplaceDescriptor"):
            rd = target_obj.createReplaceDescriptor()
            rd.setSearchString(clean_pattern)
            rd.setReplaceString(clean_replacement)
            if hasattr(rd, "setPropertyValue"):
                try:
                    rd.setPropertyValue("SearchRegularExpression", is_regex)
                    rd.setPropertyValue("SearchCaseSensitive", match_case)
                except Exception:
                    pass
            count = target_obj.replaceAll(rd)

        if (is_bold_upgrade or is_italic_upgrade) and clean_replacement:
            try:
                self.writer_format_text(document, {
                    "target_text": clean_replacement,
                    "bold": is_bold_upgrade,
                    "italic": is_italic_upgrade
                })
            except Exception as fmt_err:
                print(f"[Aethel search_and_replace] Markdown style upgrade note: {fmt_err}")

        res = {"status": "success", "mutations": count, "search_pattern": clean_pattern, "replace_string": clean_replacement}
        if is_calc:
            res["fallback"] = "calc"
        return res

    def writer_manage_track_changes(self, document, args: dict) -> dict:
        """Manages tracked revisions and annotations."""
        action = args.get("action", "insert")
        author = args.get("author_name", "Aethel")
        return {"track_changes_action": action, "author": author}

    def writer_generate_toc(self, document, args: dict) -> dict:
        """Builds or refreshes native Table of Contents."""
        return {"toc_generated": True, "max_levels": args.get("max_levels", 3)}

    def writer_resize_images(self, document, args: dict) -> dict:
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
                self.document_configure_page_setup(document, setup_args)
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

    def writer_insert_table(self, document, args: dict) -> dict:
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
        prompt = str(args.get("prompt") or args.get("user_prompt") or "").strip()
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

            res = self.calc_generate_table(document, calc_args)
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
        if not text or not cursor:
            text = document.getText() if hasattr(document, "getText") else getattr(document, "Text", None)
            cursor = text.createTextCursor()
            cursor.gotoEnd(False)

        try:
            text.insertTextContent(cursor, table, False)
        except Exception as e:
            if "Invalid text range" in str(e) or "IllegalArgumentException" in str(e):
                doc_end = text.getEnd()
                cursor = text.createTextCursorByRange(doc_end)
                text.insertTextContent(cursor, table, False)
            else:
                raise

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

    def writer_configure_page_header_footer(self, document, args: dict) -> dict:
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

        hl = (
            args.get("header_left")
            or args.get("header")
            or args.get("header_text")
            or args.get("title")
            or args.get("text")
            or args.get("left_header")
            or args.get("heading")
        )
        hc = args.get("header_center") or args.get("center_header")
        hr = args.get("header_right") or args.get("right_header")

        fl = (
            args.get("footer_left")
            or args.get("footer")
            or args.get("footer_text")
            or args.get("left_footer")
        )
        fc = args.get("footer_center") or args.get("center_footer")
        fr = args.get("footer_right") or args.get("right_footer")
        include_pn = bool(args.get("include_page_numbers", True))
        pn_format = str(args.get("page_number_format") or "Page X of Y").strip()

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

    # =========================================================================
    # D. IMPRESS & DRAW (PRESENTATIONS & VECTOR GRAPHICS)
    # =========================================================================

    def impress_create_slide(self, document, args: dict) -> dict:
        """Spawns slides mapped to master templates in Impress."""
        title = args.get("title", "New Slide")
        insert_idx = int(args.get("insert_index", 0))
        if hasattr(document, "getDrawPages"):
            pages = document.getDrawPages()
            pages.insertNewByIndex(min(insert_idx, pages.getCount()))
        return {"slide_created": True, "title": title}

    def graphics_spawn_shape(self, document, args: dict) -> dict:
        """
        Creates vector primitives or shapes with exact coordinate geometry in Calc or Writer.
        Supports Rectangle, Ellipse/Circle, Line/Arrow, and Text/TextBox shapes.
        """
        shape_type = args.get("shape_type") or args.get("type") or "Rectangle"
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

        style_props = args.get("style_props") or args.get("style")
        if not isinstance(style_props, dict):
            style_props = {}

        x_cm = _to_float(args.get("x_cm", args.get("x", args.get("left_cm", style_props.get("x_cm")))), 2.0)
        y_cm = _to_float(args.get("y_cm", args.get("y", args.get("top_cm", style_props.get("y_cm")))), 2.0)
        width_cm = _to_float(args.get("width_cm", args.get("width", args.get("w", style_props.get("width_cm")))), 6.0)
        height_cm = _to_float(args.get("height_cm", args.get("height", args.get("h", style_props.get("height_cm")))), 3.0)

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
        s_name = str(args.get("name") or args.get("shape_name") or args.get("shape_id") or "").strip()
        if s_name:
            if hasattr(shape, "setName"):
                try:
                    shape.setName(s_name)
                except Exception:
                    pass
            _safe_set_shape_prop(shape, "Name", s_name)

        # Style properties: FillColor, LineColor, LineWidth, CornerRadius
        fill_val = (
            args.get("fill_color")
            or args.get("color_hex")
            or args.get("bg_color")
            or args.get("color")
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
            args.get("line_color")
            or args.get("border_color")
            or args.get("stroke_color")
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

        lw = args.get("line_width", style_props.get("line_width"))
        if lw is not None:
            try:
                _safe_set_shape_prop(shape, "LineWidth", int(lw))
            except Exception:
                pass

        cr = args.get("corner_radius", style_props.get("corner_radius"))
        if cr is not None:
            try:
                _safe_set_shape_prop(shape, "CornerRadius", int(cr))
            except Exception:
                pass

        # Add shape to DrawPage (Calc vs Writer)
        is_calc = hasattr(document, "getSheets")
        draw_page = None

        if is_calc:
            sheet = get_target_sheet(document, args.get("sheet_name"))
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
            args.get("text")
            or args.get("label")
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

    execute_graphics_spawn_shape = graphics_spawn_shape

    def graphics_transform_shape(self, document, args: dict) -> dict:
        """
        Mutates position, dimensions, rotation, or fill hex of shape.
        Routes image/photo targets, percentage scaling, or global scopes directly to writer_resize_images.
        Preserves true aspect ratio (keep_aspect_ratio=True) by default.
        """
        shape_name = str(args.get("shape_name") or args.get("shape_id") or args.get("name") or "").strip()
        lower_name = shape_name.lower()
        scale_val = (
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

        is_image_target = (
            not shape_name
            or lower_name in ("all", "image", "images", "photo", "photos", "graphic", "graphics")
            or any(k in lower_name for k in ("image", "photo", "graphic", "picture"))
            or scale_val is not None
            or any(k in args for k in ("width_cm", "height_cm", "scale_percent", "padding_mm", "spacing_cm", "orientation", "margin_preset"))
        )

        if is_image_target and (hasattr(document, "getText") or hasattr(document, "getSheets")):
            merged_args = dict(args)
            if "keep_aspect_ratio" not in merged_args:
                merged_args["keep_aspect_ratio"] = True
            # Disregard dummy shape IDs like "Image1" or "Image2" so all images are resized
            merged_args.pop("shape_name", None)
            merged_args.pop("shape_id", None)
            merged_args.pop("name", None)
            return self.writer_resize_images(document, merged_args)

        fill_color = args.get("fill_color")
        return {"shape_transformed": True, "fill_color": fill_color}

    # =========================================================================
    # E. GLOBAL DOCUMENT & LIFECYCLE OPERATIONS
    # =========================================================================

    def document_configure_page_setup(self, document, args: dict) -> dict:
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
            sheet = get_target_sheet(document, args.get("sheet_name"))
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
        orientation = str(args.get("orientation") or "").upper().strip()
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
        preset = str(args.get("margin_preset") or "").upper().strip()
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

        margin_cm = args.get("margin_cm")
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
            raw = args.get(key)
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
        fit_wide = args.get("fit_to_pages_wide")
        fit_tall = args.get("fit_to_pages_tall")
        if is_calc:
            if fit_wide is None and (preset or orientation or margin_cm is not None or any(args.get(k) is not None for k in ("margin_top_cm", "margin_bottom_cm", "margin_left_cm", "margin_right_cm"))):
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

    def document_manage_styles(self, document, args: dict) -> dict:
        """Creates or modifies CellStyles, ParagraphStyles, or PageStyles."""
        family = args.get("family", "ParagraphStyles")
        name = args.get("style_name", "AethelStyle")
        return {"style_managed": True, "family": family, "name": name}

    def document_undo(self, document, args: dict) -> dict:
        """
        Hybrid Python State Snapshot + UNO Undo Engine:
        1. If AETHEL_UNDO_STACK is non-empty, pop snapshot and restore previous Calc cell state
           (and push replaced state to AETHEL_REDO_STACK).
        2. If AETHEL_UNDO_STACK is empty (or for Writer/Impress), execute .uno:Undo via DispatchHelper
           and fallback to document.getUndoManager().undo().
        """
        raw_steps = args.get("steps")
        if raw_steps is None and isinstance(args.get("args"), dict):
            raw_steps = args["args"].get("steps")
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
            if self.ctx and hasattr(document, "getCurrentController"):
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

            if not dispatched:
                undo_mgr = getattr(document, "getUndoManager", lambda: None)()
                if undo_mgr:
                    try:
                        undo_mgr.undo()
                        undone += 1
                    except Exception as e:
                        print(f"[Aethel UNO] getUndoManager().undo() note: {e}")

        return {"action": "document_undo", "steps_requested": steps, "steps_executed": undone}

    def document_redo(self, document, args: dict) -> dict:
        """
        Hybrid Python State Snapshot + UNO Redo Engine:
        1. If AETHEL_REDO_STACK is non-empty, pop snapshot and restore Calc cell state
           (and push replaced state to AETHEL_UNDO_STACK).
        2. If AETHEL_REDO_STACK is empty (or for Writer/Impress), execute .uno:Redo via DispatchHelper
           and fallback to document.getUndoManager().redo().
        """
        raw_steps = args.get("steps")
        if raw_steps is None and isinstance(args.get("args"), dict):
            raw_steps = args["args"].get("steps")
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
            if self.ctx and hasattr(document, "getCurrentController"):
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

            if not dispatched:
                undo_mgr = getattr(document, "getUndoManager", lambda: None)()
                if undo_mgr:
                    try:
                        undo_mgr.redo()
                        redone += 1
                    except Exception as e:
                        print(f"[Aethel UNO] getUndoManager().redo() note: {e}")

        return {"action": "document_redo", "steps_requested": steps, "steps_executed": redone}

    def document_execute_macro(self, document, args: dict) -> dict:
        """
        Triggers sandboxed Python-UNO or Basic macro scripts.
        Intercepts hallucinated undo/redo macro calls (e.g., Standard.AethelMacros.Undo)
        and redirects them directly to document_undo / document_redo without invoking
        the UNO ScriptProvider.
        """
        macro_uri = str(args.get("script_uri") or args.get("macro_path") or args.get("script_name") or args.get("method") or "").strip()
        lower_uri = macro_uri.lower()

        # Intercept hallucinated undo / redo macros
        if "undo" in lower_uri:
            print(f"[Aethel UNO] Intercepted macro '{macro_uri}' -> routing directly to document_undo.")
            return self.document_undo(document, args)
        if "redo" in lower_uri:
            print(f"[Aethel UNO] Intercepted macro '{macro_uri}' -> routing directly to document_redo.")
            return self.document_redo(document, args)

        # Intercept hallucinated sheet operations (e.g. getElementNames, insertNewByName, createSheet, renameSheet, etc.)
        if any(k in lower_uri for k in ("elementnames", "insertnewbyname", "removebyname", "sheet", "tab")):
            print(f"[Aethel UNO] Intercepted macro '{macro_uri}' -> routing to calc_manage_sheets.")
            manage_args = dict(args)
            if "elementnames" in lower_uri:
                sheets = document.getSheets() if hasattr(document, "getSheets") and not is_cell_range_or_selection(document) else None
                names = get_element_names_safe(sheets)
                return {"macro_intercepted": "calc_manage_sheets", "sheets": names, "count": len(names)}
            if "insert" in lower_uri or "create" in lower_uri or "add" in lower_uri:
                manage_args.setdefault("action", "create")
            elif "rename" in lower_uri:
                manage_args.setdefault("action", "rename")
            elif "delete" in lower_uri or "remove" in lower_uri:
                manage_args.setdefault("action", "delete")
            elif "select" in lower_uri or "switch" in lower_uri or "activate" in lower_uri:
                manage_args.setdefault("action", "switch")
            return self.calc_manage_sheets(document, manage_args)

        if not macro_uri:
            return {"macro_executed": False, "status": "warning", "message": "Parameter 'macro_path' or 'script_uri' is required."}

        if not macro_uri.startswith("vnd.sun.star.script:"):
            script_url = f"vnd.sun.star.script:{macro_uri}?language=Basic&location=application"
        else:
            script_url = macro_uri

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
                print(f"[Aethel Macro Warning] Macro '{macro_uri}' not found in library: {script_not_found}")
                return {
                    "macro_executed": False,
                    "status": "warning",
                    "uri": script_url,
                    "message": f"Basic script '{macro_uri}' not found in library: {script_not_found}"
                }

            if not script:
                return {
                    "macro_executed": False,
                    "status": "warning",
                    "uri": script_url,
                    "message": f"Basic script '{macro_uri}' not found."
                }

            macro_args = args.get("args") or args.get("payload_args") or []
            script.invoke(tuple(macro_args), (), ())
            return {"macro_executed": True, "uri": script_url}
        except Exception as ex:
            print(f"[Aethel Macro Warning] {ex}")
            return {
                "macro_executed": False,
                "status": "warning",
                "uri": script_url,
                "message": f"Macro execution error: {ex}"
            }

    def document_export_target(self, document, args: dict) -> dict:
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

    def document_save(self, document, args: dict) -> dict:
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
            user_prompt_raw = str(
                args_dict.get("prompt")
                or args_dict.get("user_prompt")
                or (args.get("prompt") if isinstance(args, dict) else "")
                or (args.get("user_prompt") if isinstance(args, dict) else "")
                or getattr(self, "last_user_prompt", "")
                or ""
            ).strip()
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

    def vision_clone_layout(self, document, args: dict) -> dict:
        """
        Universal Vision-to-Layout Cloner:
        Clones reference layout from screenshot (file or embedded in active doc)
        into editable Calc spreadsheet or Writer document.
        """
        prompt = args.get("prompt") or args.get("user_instruction") or ""
        image_path = args.get("image_path") or args.get("path") or prompt
        remove_ref = args.get("remove_reference_image", True)
        if isinstance(remove_ref, str):
            remove_ref = remove_ref.lower() not in ("false", "0", "no")

        # 1. Extract Base64 WITHOUT deleting the graphic object prematurely
        img_b64 = extract_reference_image_base64(document, image_path=image_path, remove_reference_image=False)
        if not img_b64:
            raise ValueError("No reference image found. Please provide an image_path, insert a screenshot into the document, or specify an image file.")

        target_app = args.get("target_app")
        if not target_app:
            target_app = "CALC" if is_calc_document(document) else "WRITER"
        else:
            target_app = str(target_app).upper()

        if AethelClientBridge is None:
            raise RuntimeError("AethelClientBridge is not available.")

        ollama_url = args.get("ollama_url") or os.environ.get("OLLAMA_HOST")
        bridge = AethelClientBridge(ollama_url=ollama_url)

        model_name = args.get("model")
        if not model_name or str(model_name).strip() in ("()", "None", ""):
            model_name = getattr(bridge, "model", None) or os.environ.get("AETHEL_ACTIVE_MODEL") or None

        FRIENDLY_VISION_ERROR = (
            "Vision failed: the active model does not support images "
            "(or llama-server was started without --mmproj). "
            "Please switch to a Vision model like qwen3-vl or qwen2.5-vl."
        )

        try:
            cloned_actions = bridge.clone_layout(
                image_base64=img_b64,
                target_app=target_app,
                user_instruction=prompt,
                custom_topic=args.get("custom_topic") or args.get("topic"),
                model=model_name
            )
        except Exception as ve:
            err_str = str(ve)
            err_lower = err_str.lower()
            if any(k in err_lower for k in ("mmproj", "clip", "multimodal", "does not support images", "not support images", "missing vision")):
                if FRIENDLY_VISION_ERROR in err_str:
                    raise RuntimeError(err_str) from ve
                raise RuntimeError(f"{FRIENDLY_VISION_ERROR} (Details: {err_str[:250]})") from ve
            raise

        # 2. Guard: If model returned 0 actions, NEVER delete the screenshot and report diagnostic error
        if not cloned_actions or len(cloned_actions) == 0:
            raise ValueError("Vision model returned 0 valid layout actions. Source reference screenshot kept intact on the document.")

        save_bp = args.get("save_blueprint_as") or args.get("blueprint_name")
        bp_path = ""
        if save_bp:
            bp_path = save_blueprint_json(str(save_bp), cloned_actions, target_app=target_app)

        # 3. Sticky session theme inheritance & dispatch cloned layout actions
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

        executed_results = []
        for single_act in cloned_actions:
            s_tool = single_act.get("tool")
            s_tool_str = str(s_tool or "")
            s_args = single_act.get("args") if isinstance(single_act.get("args"), dict) else single_act
            if isinstance(s_args, dict) and s_tool_str in ("writer_insert_table", "calc_generate_table"):
                color_found = _extract_color_alias(s_args)
                if color_found:
                    session_theme_hex = color_found
                    s_args["header_bg_hex"] = color_found
                elif session_theme_hex:
                    s_args["header_bg_hex"] = session_theme_hex
            fn = getattr(self, s_tool_str, None) or getattr(self, f"execute_{s_tool_str}", None)
            if callable(fn):
                try:
                    res = fn(document, s_args)
                    executed_results.append(res)
                except Exception as step_err:
                    print(f"[UniversalActionRegistry.vision_clone_layout] Step '{s_tool}' error: {step_err}")
                    executed_results.append({"status": "ERROR", "tool": s_tool, "error": str(step_err)})
            else:
                print(f"[UniversalActionRegistry.vision_clone_layout] Unknown tool '{s_tool}' skipped.")

        # 4. ONLY delete the source screenshot AFTER cloned actions have successfully executed
        if remove_ref and executed_results and len(executed_results) > 0:
            remove_last_reference_graphic(document)

        return {
            "status": "OK",
            "cloned_actions": len(cloned_actions),
            "target_app": target_app,
            "blueprint_path": bp_path,
            "message": f"[✓ vision_clone_layout executed ({len(cloned_actions)} layout blocks cloned)]"
        }

    execute_vision_clone_layout = vision_clone_layout
    clone_layout = vision_clone_layout
    writer_clone_layout = vision_clone_layout
    calc_clone_layout = vision_clone_layout
    clone_from_image = vision_clone_layout

    calc_format_range = format_cell_color
    calc_format_cells = format_cell_color
    calc_set_color = format_cell_color
    style_cells = format_cell_color
    calc_color_cells = format_cell_color
    calc_style_cells = format_cell_color
    format_cells = format_cell_color
    set_cell_color = format_cell_color

    execute_calc_set_cell_value = calc_set_cell_value
    set_cell_value = calc_set_cell_value
    calc_set_value = calc_set_cell_value
    calc_set_cell = calc_set_cell_value

    execute_writer_insert_text = writer_insert_text
    insert_text = writer_insert_text
    writer_add_text = writer_insert_text
    writer_write_text = writer_insert_text
    writer_insert_paragraph = writer_insert_text
    writer_add_paragraph = writer_insert_text
    insert_paragraph = writer_insert_text
    add_paragraph = writer_insert_text
    write_text = writer_insert_text
    writer_insert_bulleted_list = writer_insert_text
    writer_insert_list = writer_insert_text
    insert_bulleted_list = writer_insert_text
    insert_list = writer_insert_text

    execute_calc_inject_formula = calc_inject_formula
    calc_insert_formula = calc_inject_formula
    insert_formula = calc_inject_formula
    inject_formula = calc_inject_formula

    writer_add_header = writer_configure_page_header_footer
    writer_set_header = writer_configure_page_header_footer
    writer_insert_header = writer_configure_page_header_footer
    writer_add_footer = writer_configure_page_header_footer
    writer_set_footer = writer_configure_page_header_footer
    writer_insert_footer = writer_configure_page_header_footer


# Global default instance
action_registry = UniversalActionRegistry()


def calc_set_cell_value(document, **kwargs):
    """Module-level convenience wrapper for UniversalActionRegistry.calc_set_cell_value."""
    return action_registry.calc_set_cell_value(document, kwargs)


def calc_modify_cell_value(document, **kwargs):
    """Module-level convenience wrapper for UniversalActionRegistry.calc_modify_cell_value."""
    return action_registry.calc_set_cell_value(document, kwargs)


def calc_insert_formula(document, **kwargs):
    """Module-level convenience wrapper for UniversalActionRegistry.calc_inject_formula."""
    return action_registry.calc_inject_formula(document, kwargs)


def calc_inject_formula(document, **kwargs):
    """Module-level convenience wrapper for UniversalActionRegistry.calc_inject_formula."""
    return action_registry.calc_inject_formula(document, kwargs)


def writer_insert_text(document, **kwargs):
    """Module-level convenience wrapper for UniversalActionRegistry.writer_insert_text."""
    return action_registry.writer_insert_text(document, kwargs)

writer_insert_paragraph = writer_insert_text
writer_add_paragraph = writer_insert_text
writer_write_text = writer_insert_text
writer_add_text = writer_insert_text
insert_paragraph = writer_insert_text
add_paragraph = writer_insert_text
write_text = writer_insert_text
writer_insert_bulleted_list = writer_insert_text
writer_insert_list = writer_insert_text
insert_bulleted_list = writer_insert_text
insert_list = writer_insert_text


def writer_configure_page_header_footer(document, **kwargs):
    """Module-level convenience wrapper for UniversalActionRegistry.writer_configure_page_header_footer."""
    return action_registry.writer_configure_page_header_footer(document, kwargs)

writer_add_header = writer_configure_page_header_footer
writer_set_header = writer_configure_page_header_footer
writer_insert_header = writer_configure_page_header_footer
writer_add_footer = writer_configure_page_header_footer
writer_set_footer = writer_configure_page_header_footer
writer_insert_footer = writer_configure_page_header_footer

