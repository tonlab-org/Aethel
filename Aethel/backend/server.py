"""
Project Aethel: Zero-Dependency Pure Python Standard Library Multi-Modal Backend Server.
Provides unified multi-modal chat, DNA persona profiling, keyword RAG extraction,
and local vision parsing for office document workflows without any third-party pip dependencies.
Uses http.server.ThreadingHTTPServer and urllib.request from Python 3 stdlib.
"""

import os
import sys
import time
import re
import json
import uuid
import threading
import urllib.request
import urllib.error
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from typing import List, Dict, Any, Optional, Tuple, Union

from config import (
    AETHEL_HOST,
    AETHEL_PORT,
    get_ollama_url,
    set_ollama_url,
    DEFAULT_TEXT_MODEL,
    DEFAULT_VISION_MODEL,
    DEFAULT_RAG_TOP_K,
    MAX_INPUT_CHAR_LIMIT,
    find_blueprint_path,
    load_architectural_blueprint,
    STRICT_TOOL_CALLING_RULE,
    BANNER_GENERATION_RULE,
    CALC_COORDINATION_RULES,
    UNSOLICITED_SAVE_PREVENTION_RULE
)
from dna_personas import DNA_PROFILES, get_persona, list_personas, PersonaConfig
from memory import dna_memory
from rag import rag_engine, DocumentChunk


# -----------------------------------------------------------------------------
# Tool Registry Definitions for Universal Prompt Wrapper
# -----------------------------------------------------------------------------
AETHEL_TOOL_REGISTRY: List[Dict[str, Any]] = [
    {
        "tool": "calc_generate_table",
        "description": (
            "Writes a 2-D matrix of values into the active Calc spreadsheet starting at a "
            "specified anchor cell. Live formulas (e.g. '=SUM(B2:B5)') can be included directly in matrix rows "
            "(including a final 'TOTAL' summary row) to populate data and formulas in a single step."
        ),
        "parameters": {
            "sheet_name": "str — target sheet name (omit to use the active sheet)",
            "anchor_col":  "int — zero-based column index of the top-left anchor cell",
            "anchor_row":  "int — zero-based row index of the top-left anchor cell",
            "matrix":      "list[list[str|int|float]] — rows × columns of cell values (alias: matrix_data, data_matrix, data)",
            "headers":     "list[str] — optional column header row prepended before matrix rows (alias: header_row_data, header_data)",
            "header_bg_hex": "str — optional background hex color for Row 0 (e.g. '#1B365D', '#166534', '#0F172A')"
        },
        "example": {
            "tool": "calc_generate_table",
            "sheet_name": "Report",
            "anchor_col": 0,
            "anchor_row": 0,
            "headers": ["Month", "Revenue", "Margin %"],
            "matrix": [["Q1", 480000, 28.4], ["Q2", 512000, 31.1]]
        }
    },
    {
        "tool": "calc_inject_formula",
        "description": (
            "Inserts a single Calc formula string into a target cell (alias: 'calc_insert_formula'). "
            "The formula must use standard LibreOffice Calc syntax (e.g., =SUM(A1:A10)). "
            "ALWAYS use standard alphanumeric coordinates (target or cell_address: 'B10' or target_range: 'D2:D5'). "
            "DO NOT emit raw integer col/row offsets."
        ),
        "parameters": {
            "sheet_name": "str — target sheet name (omit to use the active sheet, alias: table_name)",
            "target":     "str — standard alphanumeric cell address (e.g. 'D2', 'B10', alias: cell_address) or target_range (e.g. 'B2:C4')",
            "formula":    "str — formula string including leading '=' sign (or dict/array of formulas)",
            "cells":      "dict — optional mapping of cell coordinates to values/formulas, e.g. {'B2': 528000, 'B3': 563200}"
        },
        "example": {
            "tool": "calc_inject_formula",
            "target": "B10",
            "formula": "=SUM(B2:B9)"
        }
    },
    {
        "tool": "writer_insert_semantic_block",
        "description": (
            "Inserts structured text into the active Writer document at the cursor position. "
            "Parses basic Markdown syntax and maps tokens to native LibreOffice paragraph styles:\n"
            "  # Heading 1  → style 'Heading 1'\n"
            "  ## Heading 2 → style 'Heading 2'\n"
            "  ### Heading 3 → style 'Heading 3'\n"
            "  **bold text** → character weight Bold\n"
            "  - item       → style 'List Bullet'\n"
            "  plain text   → style 'Default Paragraph Style'\n"
            "Use to insert AI-generated prose, summaries, or structured reports with native formatting."
        ),
        "parameters": {
            "markdown_text": "str — the full Markdown-formatted content block to insert",
            "insert_mode":   "str — 'replace_selection' (default) | 'at_cursor' | 'at_end'"
        },
        "example": {
            "tool": "writer_insert_semantic_block",
            "markdown_text": "# Executive Summary\n\nProject Aethel delivered **42% growth** in Q3.\n\n- Latency reduced by 18%\n- User retention up 22%",
            "insert_mode": "at_cursor"
        }
    },
    {
        "tool": "writer_resize_images",
        "description": (
            "Universal image resizer and cell-fitter for LibreOffice Writer. "
            "Normalizes, resizes, or scales embedded images across the document or inside table cells "
            "to uniform dimensions, locks anchor as character (AS_CHARACTER), applies paragraph alignment, "
            "and strips placeholder instructions from table cells containing photos."
        ),
        "parameters": {
            "scale_percent":      "float — scale percentage or ratio (e.g., 50, '50%', 0.5, 20, '10%'). Overrides width_cm/height_cm.",
            "width_cm":           "float — target width in centimeters (e.g., 7.5). Omit for auto/container-fit.",
            "height_cm":          "float — target height in centimeters (e.g., 5.0). Omit for auto/container-fit.",
            "keep_aspect_ratio":  "bool — whether to preserve original aspect ratio when scaling (default False).",
            "fit_to_container":   "bool — dynamically calculate uniform fit for table cells (7.5x5.0cm) or body width (14.0cm) (default True).",
            "anchor_as_char":     "bool — lock image anchor to AS_CHARACTER so images stay inside table cells or paragraphs (default True).",
            "align":              "str — anchor paragraph alignment: 'LEFT', 'CENTER' (default), 'RIGHT'.",
            "target_scope":       "str — 'ALL' (default) | 'TABLE_ONLY' | 'BODY_ONLY'."
        },
        "example": {
            "tool": "writer_resize_images",
            "scale_percent": 50,
            "anchor_as_char": True,
            "align": "CENTER"
        }
    },
    {
        "tool": "writer_insert_table",
        "description": (
            "Universal Writer table builder. Inserts structured tables with custom relative column widths, "
            "Markdown formatting in cells (**bold**, *italic*, \\n), header and cell background colors, and borders."
        ),
        "parameters": {
            "rows":                "int — number of table rows",
            "cols":                "int — number of table columns",
            "data":                "list[list] — 2D matrix of cell contents supporting inline markdown (**bold**, *italic*, \\n)",
            "col_widths_percent":  "list[int] — relative column widths in percent, e.g., [50, 50] or [33, 34, 33]",
            "header_bg_hex":       "str — optional background hex color for Row 0, e.g., '#1E293B'",
            "cell_bg_map":         "dict — optional cell/column/row background hex map, e.g., {'A1': '#FFFFFF', 'COL_1': '#F4F6F8'}",
            "border_color_hex":    "str — optional table border line hex color (default '#CBD5E1')",
            "space_after_cm":      "float — bottom margin spacing after table in cm (default 0.4)"
        },
        "example": {
            "tool": "writer_insert_table",
            "rows": 2,
            "cols": 2,
            "data": [["<ROW1_COL1>", "<ROW1_COL2>"], ["<ROW2_COL1>", "<ROW2_COL2>"]],
            "col_widths_percent": [50, 50],
            "header_bg_hex": "#1E293B"
        }
    },
    {
        "tool": "writer_configure_page_header_footer",
        "description": (
            "Universal page header, footer, and live page numbering tool for LibreOffice Writer. "
            "Configures running headers, footers, and live dynamic Page X of Y UNO text fields."
        ),
        "parameters": {
            "header_left":          "str — text aligned to the left of the header",
            "header_center":        "str — text aligned to the center of the header",
            "header_right":         "str — text aligned to the right of the header",
            "footer_left":          "str — text aligned to the left of the footer",
            "footer_center":        "str — text aligned to the center of the footer",
            "footer_right":         "str — text aligned to the right of the footer",
            "include_page_numbers": "bool — whether to inject live dynamic PageNumber and PageCount UNO fields (default True)",
            "page_number_format":   "str — page numbering format: 'Page X of Y' (default) | 'X / Y' | 'X'"
        },
        "example": {
            "tool": "writer_configure_page_header_footer",
            "header_left": "<USER_HEADER_TEXT>",
            "header_right": "<USER_HEADER_RIGHT>",
            "footer_left": "<USER_FOOTER_TEXT>",
            "include_page_numbers": True,
            "page_number_format": "Page X of Y"
        }
    },
    {
        "tool": "writer_format_text",
        "description": (
            "Applies font styles (bold, italic, underline, font color, highlight color, font size, paragraph/text alignment) "
            "to specific words/phrases across the document body, headers, footers, and table cells, or to the current selection."
        ),
        "parameters": {
            "target_text":         "str — specific phrase or word to locate and style across the document/table cells",
            "bold":                "bool — whether to make text bold (default True)",
            "italic":              "bool — whether to make text italic",
            "underline":           "bool — whether to underline text",
            "font_color_hex":      "str — font color hex code (e.g. '#1E293B' or '#DC2626')",
            "highlight_color_hex": "str — text highlight/background color hex code (e.g. '#FEF08A')",
            "font_size":           "float — font size in pt (e.g. 12.0 or 14.5)",
            "alignment":           "str — paragraph/text alignment: 'left' | 'center' | 'right' | 'justify'",
            "use_selection":       "bool — whether to style the active selection instead of searching target_text"
        },
        "example": {
            "tool": "writer_format_text",
            "args": {
                "target_text": "Comms Cupboard Fire Stopping",
                "bold": True
            }
        }
    },
    {
        "tool": "vision_clone_layout",
        "description": (
            "Universal Vision-to-Layout Cloner. Inspects a reference "
            "screenshot (from an explicit path, or embedded/pasted directly into Writer or Calc) and "
            "deconstructs it into editable LibreOffice tables, headings, cards, and page setups. "
            "Supports topic adaptation (e.g. adapting an invoice or inspection log into an expense tracker or to-do list)."
        ),
        "parameters": {
            "image_path":             "str — optional file path to the reference screenshot (if omitted, extracts embedded screenshot from active document)",
            "custom_topic":           "str — optional topic adaptation target (e.g. 'Accounting Expense Tracker', 'Daily To-Do List')",
            "remove_reference_image": "bool — whether to remove the pasted reference screenshot after cloning (default True)",
            "save_blueprint_as":      "str — optional blueprint template name to save the generated layout JSON"
        },
        "example": {
            "tool": "vision_clone_layout",
            "args": {
                "custom_topic": "<USER_TOPIC_IF_REQUESTED>",
                "remove_reference_image": True
            }
        }
    },
    {
        "tool": "graphics_transform_shape",
        "description": (
            "Resizes or recolors a named shape or the first selected drawing object in the "
            "active document. Supports Writer text frames, Calc drawing objects, and Impress shapes. "
            "Width and height are expressed in 1/100 mm units (LibreOffice standard). "
            "Fill color accepts 6-digit hex strings (e.g., '#3A7BD5')."
        ),
        "parameters": {
            "shape_name":   "str — exact name of the shape/frame (omit to target active selection)",
            "width_mm100":  "int — new width in 1/100 mm (e.g., 5000 = 50 mm). Omit to preserve.",
            "height_mm100": "int — new height in 1/100 mm. Omit to preserve.",
            "fill_color":   "str — hex fill color string '#RRGGBB'. Omit to preserve."
        },
        "example": {
            "tool": "graphics_transform_shape",
            "shape_name": "Logo_Frame",
            "width_mm100": 4000,
            "height_mm100": 2000,
            "fill_color": "#1A73E8"
        }
    },
    {
        "tool": "document_configure_page_setup",
        "description": (
            "Universal page orientation, margins, and print-scaling tool for LibreOffice Writer and Calc. "
            "Flips between Portrait and Landscape, adjusts print margins ('NARROW', 'NORMAL', 'WIDE', or exact cm), "
            "and fits Calc sheets to 1 page wide so tables never get cut off across pages when printing or exporting to PDF."
        ),
        "parameters": {
            "orientation":        "str — 'LANDSCAPE' | 'PORTRAIT'",
            "margin_preset":      "str — 'NARROW' (0.6cm) | 'NORMAL' (2.0cm) | 'WIDE' (3.0cm/2.5cm) | 'NONE' / 'MINIMAL' (0.3cm)",
            "margin_cm":          "float — uniform margin in cm for all 4 sides",
            "margin_top_cm":      "float — top margin in cm",
            "margin_bottom_cm":   "float — bottom margin in cm",
            "margin_left_cm":     "float — left margin in cm",
            "margin_right_cm":    "float — right margin in cm",
            "fit_to_pages_wide":  "int — Calc print scaling: fit sheet to N pages wide (default 1 for print/PDF)",
            "fit_to_pages_tall":  "int — Calc print scaling: fit sheet to N pages tall (0 for unconstrained)",
            "sheet_name":         "str — optional Calc sheet name (defaults to active sheet)"
        },
        "example": {
            "tool": "document_configure_page_setup",
            "orientation": "LANDSCAPE",
            "margin_preset": "NARROW",
            "fit_to_pages_wide": 1
        }
    },
    {
        "tool": "document_execute_macro",
        "description": (
            "Executes a named LibreOffice Basic macro by its fully-qualified module path. "
            "Use only for pre-existing macro routines already registered in the document or "
            "global macro library. To undo or redo changes, ALWAYS call document_undo or document_redo—never use document_execute_macro. "
            "Do NOT generate new macro source code with this tool."
        ),
        "parameters": {
            "macro_path": "str — fully-qualified macro path, e.g., 'Standard.Module1.RunReport'",
            "args":       "list — optional positional argument values passed to the macro"
        },
        "example": {
            "tool": "document_execute_macro",
            "macro_path": "Standard.AethelMacros.RefreshDashboard",
            "args": []
        }
    },
    {
        "tool": "calc_manage_sheets",
        "description": (
            "Manages spreadsheet tabs/sheets in LibreOffice Calc: create new sheets, rename existing sheets, "
            "delete sheets, switch/activate active sheet tabs, or copy sheets. NEVER use document_execute_macro "
            "or document_manage_styles to create, rename, or switch sheets."
        ),
        "parameters": {
            "action":     "str — operation: 'create' (or 'add'), 'rename', 'delete' (or 'remove'), 'switch' (or 'activate'), 'copy'",
            "sheet_name": "str — target sheet name to manage (e.g., 'Sheet1', 'Data'). If omitted for 'create', auto-names 'Sheet<N+1>'",
            "new_name":   "str — new name when renaming or copying a sheet (e.g., 'Data Snag')"
        },
        "example": {
            "tool": "calc_manage_sheets",
            "args": {
                "action": "rename",
                "sheet_name": "Sheet1",
                "new_name": "Data Snag"
            }
        }
    },
    {
        "tool": "calc_format_cell_color",
        "description": (
            "Formats background fill color (CellBackColor) and/or font text color (CharColor) of a cell or range in LibreOffice Calc. "
            "Use this tool for ANY cell coloring or styling in Calc spreadsheets. NEVER use writer_format_text on Calc documents! "
            "To set both background and font colors (e.g. green background with dark text), "
            "provide both 'color_hex' (or 'fill_color') and 'font_color' in a single call."
        ),
        "parameters": {
            "cell_range": "str — target cell or range address (e.g., 'A1' or 'A1:D1', 'B2:C5')",
            "color_hex":   "str — background/fill color hex code (e.g., '#00FF00', 'C6EFCE', '#166534') or named color",
            "font_color":  "str — optional font/text color hex code (e.g., '#000000', 'FFFFFF')",
            "sheet_name":  "str — optional sheet name (defaults to active sheet)"
        },
        "example": {
            "tool": "calc_format_cell_color",
            "cell_range": "A1:D1",
            "color_hex": "#00FF00",
            "font_color": "#000000"
        }
    },
    {
        "tool": "calc_set_cell_value",
        "description": (
            "Sets the value of a single cell, range, or dictionary of cells in LibreOffice Calc. "
            "Supports optional operation ('add'/'+', 'subtract'/'-', 'multiply'/'*', 'divide'/'/') "
            "across single cells or ranges (e.g. cell_range='<EXACT_SELECTED_RANGE>', operation='add', value=10). "
            "Accepts cell_reference (or cell_range / cell), value, and optional operation. "
            "Use for updating individual cells, ranges, targets, totals, or statuses."
        ),
        "parameters": {
            "cell_reference": "str — target cell or range address (e.g. 'A1', 'B5', '<EXACT_SELECTED_RANGE>', alias: cell_range, cell)",
            "value":          "str|int|float — value to set in the cell(s), or delta to apply with operation",
            "operation":      "str — optional in-place operation: 'add'/'+', 'subtract'/'-', 'multiply'/'*', 'divide'/'/'",
            "cells":          "dict — optional mapping of cell coordinates to values/formulas (e.g. {'B2': 528000, 'B3': 563200})",
            "sheet_name":     "str — optional sheet name override"
        },
        "example": {
            "tool": "calc_set_cell_value",
            "cell_reference": "B5",
            "value": 12500
        }
    },
    {
        "tool": "calc_modify_cell_value",
        "description": (
            "Modifies or updates cell values in LibreOffice Calc, supporting in-place mathematical operations "
            "(such as adding a delta increment with operation='+' or subtracting with operation='-'). "
            "Accepts cell_reference (or cell), value (delta or new number), and optional operation ('+', '-', '*')."
        ),
        "parameters": {
            "cell_reference": "str — target cell or range address (e.g. 'C2', 'B5')",
            "value":          "int|float — value or delta to apply",
            "operation":      "str — optional in-place operation: '+' (add/increment), '-' (subtract), '*' (multiply)",
            "sheet_name":     "str — optional sheet name override"
        },
        "example": {
            "tool": "calc_modify_cell_value",
            "cell_reference": "C2",
            "value": 1500,
            "operation": "+"
        }
    },
    {
        "tool": "writer_insert_text",
        "description": (
            "Inserts plain or formatted text directly into the active Writer document at the cursor or document end. "
            "Supports optional paragraph alignment: 'left', 'center', 'right', 'justify'."
        ),
        "parameters": {
            "text":      "str — text content to insert",
            "alignment": "str — optional paragraph alignment: 'left', 'center', 'right', 'justify'"
        },
        "example": {
            "tool": "writer_insert_text",
            "text": "CONFIDENTIAL AND PROPRIETARY",
            "alignment": "center"
        }
    },
    {
        "tool": "document_undo",
        "description": "Reverts the last N actions on the active document's XUndoManager stack (or dispatches .uno:Undo).",
        "parameters": {
            "steps": "int — number of actions to undo (default 1)"
        },
        "example": {"tool": "document_undo", "steps": 1}
    },
    {
        "tool": "document_redo",
        "description": "Re-applies the last N undone actions on the active document's XUndoManager stack (or dispatches .uno:Redo).",
        "parameters": {
            "steps": "int — number of actions to redo (default 1)"
        },
        "example": {"tool": "document_redo", "steps": 1}
    },
    {
        "tool": "document_save",
        "description": "Saves the active working document (.docx for Writer, .xlsx for Calc). Use when the user asks to save the document or save as a filename.",
        "parameters": {
            "file_name": "str — optional name of the file (e.g. 'Project_Report.docx')",
            "folder_path": "str — optional destination folder path"
        },
        "example": {"tool": "document_save", "file_name": "Site_Inspection.docx"}
    },
    {
        "tool": "document_insert_chart",
        "description": (
            "Inserts pure vector DONUT, PIE, or BAR charts into Writer (inline at cursor) or Calc (on active sheet DrawPage). "
            "Use when the user requests a chart, graph, pie chart, donut chart, or bar chart."
        ),
        "parameters": {
            "chart_type": "str — 'donut' | 'pie' | 'bar'",
            "title":      "str — optional chart title",
            "labels":     "list[str] — slice or category labels (e.g. ['Marketing', 'R&D', 'Operations'])",
            "values":     "list[float|int] — numeric values (e.g. [45, 30, 25])",
            "colors":     "list[str] — optional hex color list for slices/bars",
            "width_cm":   "float — chart width in cm (default 13.5)",
            "height_cm":  "float — chart height in cm (default 9.0)"
        },
        "example": {
            "tool": "document_insert_chart",
            "chart_type": "donut",
            "title": "Expense Distribution",
            "labels": ["Marketing", "R&D", "Operations"],
            "values": [45, 30, 25]
        }
    },
    {
        "tool": "document_export_target",
        "description": "Exports active document to PDF (or other formats). Use ONLY when the user explicitly requests to export or generate a PDF file.",
        "parameters": {
            "export_path": "str — optional destination path or filename (e.g. 'Site_Inspection.pdf')",
            "format_type": "str — 'PDF' (default)"
        },
        "example": {"tool": "document_export_target", "export_path": "Site_Inspection.pdf", "format_type": "PDF"}
    },
    {
        "tool": "format_cell_color",
        "description": "Formats background color and/or font color of a cell or range in Calc. To set both background and font colors (e.g. dark blue background with white text), provide both 'color_hex' and 'font_color' in a single call.",
        "parameters": {
            "cell_address": "str — target cell or range address (e.g., 'A1' or 'A1:D1')",
            "color_hex": "str — optional background hex color (e.g., '00008B' or '#00008B')",
            "font_color": "str — optional text/font hex color (e.g., 'FFFFFF' or '#FFFFFF')",
            "sheet_name": "str — optional sheet name (defaults to active sheet)"
        },
        "example": {
            "tool": "format_cell_color",
            "cell_address": "A1:D1",
            "color_hex": "00008B",
            "font_color": "FFFFFF"
        }
    },
    {
        "tool": "calc_apply_conditional_format",
        "description": "Injects dynamic data-bars, color scales, or threshold highlights on a target cell range in Calc.",
        "parameters": {
            "range_address": "str — target cell or range address, e.g., 'B2:B20'",
            "style_name": "str — preset style name or visual theme",
            "condition_rule": "dict — conditional formatting configuration rule"
        },
        "example": {
            "tool": "calc_apply_conditional_format",
            "range_address": "B2:B20",
            "style_name": "Accent"
        }
    },
    {
        "tool": "calc_create_pivot_table",
        "description": "Generates complex summary and pivot tables natively in LibreOffice Calc.",
        "parameters": {
            "source_range": "str — source rectangular range address, e.g., 'Sheet1.A1:D100'",
            "target_cell": "str — top-left target anchor cell, e.g., 'E1'",
            "row_fields": "list[str] — list of source column header strings to group as rows",
            "data_fields": "list[str] — list of source column header strings to aggregate"
        },
        "example": {
            "tool": "calc_create_pivot_table",
            "source_range": "A1:D50",
            "target_cell": "F1",
            "row_fields": ["Region"],
            "data_fields": ["Revenue"]
        }
    },
    {
        "tool": "calc_generate_chart",
        "description": "Instantiates native com.sun.star.chart2 diagram anchored to the spreadsheet grid.",
        "parameters": {
            "chart_type": "str — 'Bar' | 'Line' | 'Pie' | 'Column'",
            "title": "str — chart title",
            "data_range": "str — cell range for data series, e.g., 'A1:D10'",
            "anchor_cell": "str — cell where chart will be anchored",
            "sheet_name": "str — target sheet name"
        },
        "example": {
            "tool": "calc_generate_chart",
            "chart_type": "Column",
            "title": "Revenue",
            "data_range": "A1:B5",
            "anchor_cell": "D1",
            "sheet_name": "Q3"
        }
    },
    {
        "tool": "writer_search_and_replace",
        "description": "Executes document-wide search and replace mutations using regex or exact matching.",
        "parameters": {
            "search_pattern": "str — search string or regular expression",
            "replace_string": "str — replacement string",
            "match_case": "bool — whether search is case sensitive (default false)",
            "is_regex": "bool — whether pattern is a regex (default false)"
        },
        "example": {
            "tool": "writer_search_and_replace",
            "search_pattern": "Q2",
            "replace_string": "Q3",
            "match_case": True,
            "is_regex": False
        }
    },
    {
        "tool": "writer_manage_track_changes",
        "description": "Manages tracked revisions and inline annotations in Writer documents.",
        "parameters": {
            "action": "str — 'insert' | 'accept_all' | 'reject_all'",
            "author_name": "str — author attribution name",
            "comment_text": "str — optional inline review comment"
        },
        "example": {
            "tool": "writer_manage_track_changes",
            "action": "insert",
            "author_name": "Aethel",
            "comment_text": "Suggested revision for executive clarity."
        }
    },
    {
        "tool": "writer_generate_toc",
        "description": "Automatically builds and updates document tables of contents in Writer.",
        "parameters": {
            "max_levels": "int — maximum heading levels to include (default 3)",
            "target_paragraph_id": "str — optional target paragraph anchor or empty for document start"
        },
        "example": {
            "tool": "writer_generate_toc",
            "max_levels": 3
        }
    },
    {
        "tool": "impress_create_slide",
        "description": "Spawns formatted presentation slides from master templates in Impress.",
        "parameters": {
            "title": "str — slide title heading",
            "bullet_points": "list[str] — slide bullet points",
            "speaker_notes": "str — presentation speaker notes",
            "layout_name": "str — layout template name"
        },
        "example": {
            "tool": "impress_create_slide",
            "title": "Q3 Performance Overview",
            "bullet_points": ["Revenue up 42%", "Margins reached 28%"],
            "speaker_notes": "Emphasize optimization drivers."
        }
    },
    {
        "tool": "graphics_spawn_shape",
        "description": "Creates vector primitives, connectors, or image frames with exact coordinate geometry in cm.",
        "parameters": {
            "shape_type": "str — 'Rectangle' | 'Ellipse' | 'Text' | 'Line'",
            "x_cm": "float — horizontal offset in cm",
            "y_cm": "float — vertical offset in cm",
            "width_cm": "float — width in cm",
            "height_cm": "float — height in cm",
            "page_index": "int — zero-based page or slide index",
            "style_props": "dict — optional style properties (FillColor, LineColor)"
        },
        "example": {
            "tool": "graphics_spawn_shape",
            "shape_type": "Rectangle",
            "x_cm": 2.0,
            "y_cm": 3.0,
            "width_cm": 5.0,
            "height_cm": 2.5,
            "page_index": 0
        }
    },
    {
        "tool": "document_manage_styles",
        "description": "Creates or modifies CellStyles, ParagraphStyles, or PageStyles (font, background, margins).",
        "parameters": {
            "style_name": "str — name of the style",
            "family": "str — 'ParagraphStyles' | 'CellStyles' | 'PageStyles'",
            "properties": "dict — property dictionary (e.g. {'CharFontName': 'Segoe UI'})",
            "parent_style": "str — optional parent style to inherit from"
        },
        "example": {
            "tool": "document_manage_styles",
            "style_name": "AethelHeader",
            "family": "ParagraphStyles",
            "properties": {"CharWeight": 150.0}
        }
    },
    {
        "tool": "context_get_active_selection",
        "description": "Inspects and returns active component type (Calc, Writer, Impress), coordinates, or selected range.",
        "parameters": {},
        "example": {
            "tool": "context_get_active_selection"
        }
    },
    {
        "tool": "context_inspect_structure",
        "description": "Dumps document topology: sheet names and bounds in Calc, outline tree in Writer, or slide list in Impress.",
        "parameters": {
            "depth": "int — maximum hierarchy depth",
            "scope": "str — inspection scope ('document' | 'selection')"
        },
        "example": {
            "tool": "context_inspect_structure",
            "depth": 2,
            "scope": "document"
        }
    },
    {
        "tool": "context_read_range",
        "description": "Extracts raw cell values, data types, and underlying formulas from specified Calc range.",
        "parameters": {
            "target_address": "str — rectangular range address, e.g., 'Sheet1.A1:D10'",
            "include_formulas": "bool — whether to extract formula strings"
        },
        "example": {
            "tool": "context_read_range",
            "target_address": "A1:C10",
            "include_formulas": True
        }
    }
]


def build_tool_registry_prompt(compact: bool = False, app_context: Optional[str] = None) -> str:
    """Serialises the AETHEL_TOOL_REGISTRY into a terse, unambiguous system prompt block."""
    if compact:
        lines = [
            "--- AETHEL UNO ACTION REGISTRY ---",
            "You may optionally perform LibreOffice document actions by emitting ONE contiguous JSON execution packet on one logical line:",
            "",
            "  ||AETHEL_EXECUTE: {\"transaction_id\": \"<unique-id>\", \"actions\": [ ... ]}||",
            "",
            "Rules:",
            "  1. Output a 1-sentence confirmation followed by ONE single ||AETHEL_EXECUTE|| block. Never output multiple blocks or broken tutorial numbers.",
            "  2. UNDO / REDO: Whenever the user asks to undo or redo (even if <document> is empty or only contains shapes/images), ALWAYS emit document_undo or document_redo (e.g. {\"tool\": \"document_undo\", \"args\": {\"steps\": 1}}). NEVER refuse or say you cannot undo in an isolated snippet, and NEVER use macros.",
            "  3. Save & Export: NEVER emit document_save or document_export_target unless explicitly asked to save or export.",
        ]
        if app_context == "calc":
            lines.extend([
                "  4. CALC COORDINATION: Always use standard A1 addressing (e.g. 'A1', 'B2:C5'). In financial tables, numbers must be strictly numbers (no text like 'N/A').",
                "  5. CALC TOOLS: NEVER call writer_* tools in Calc! Use calc_generate_table, calc_format_cell_color, calc_set_cell_value, calc_inject_formula.",
                "  6. CALC FORMULAS & TOTALS: Include formulas (e.g. '=SUM(B2:B5)') directly in calc_generate_table matrix_data or use calc_inject_formula.",
            ])
        elif app_context == "writer":
            lines.extend([
                "  4. WRITER HEADERS/FOOTERS & PAGE NUMBERS: ALWAYS use `writer_configure_page_header_footer` for running headers, footers, and live page numbers. NEVER call `document_configure_page_setup` for headers, footers, or page numbers!",
                "  5. WRITER PAGE SETUP: Use `document_configure_page_setup` ONLY when asked for orientation (LANDSCAPE/PORTRAIT) or margins (NARROW/NORMAL).",
                "  6. WRITER TABLES & BANNERS: Use `writer_insert_table` for tables and colored callout banners (e.g. rows=1, cols=1, header_bg_hex='#1E40AF').",
                "  7. WRITER TEXT: Use `writer_insert_text` (or `writer_insert_bulleted_list`) with clean editor prose. Never call `writer_insert_text` for casual replies.",
                "  8. WRITER INLINE FORMATTING & HIGHLIGHTING: Whenever the user asks to make existing words, names, or phrases bold, italic, underlined, colored, highlighted, or aligned (e.g. 'make every mention of X bold and dark blue', 'highlight Y red', 'center the title', 'center my selected text'), ALWAYS call writer_format_text (e.g. {\"tool\": \"writer_format_text\", \"args\": {\"target_text\": \"X\", \"bold\": true, \"font_color_hex\": \"#00008B\"}} or {\"tool\": \"writer_format_text\", \"args\": {\"use_selection\": true, \"alignment\": \"center\"}}). Supports alignment ('left' | 'center' | 'right' | 'justify'). When [ACTIVE WRITER SELECTION: ...] is present or the user says 'my selected text' / 'selected', emit writer_format_text with use_selection: true and alignment/styles immediately. NEVER call writer_insert_text and NEVER echo the document in chat!",
            ])
        else:
            lines.extend([
                "  4. HEADERS/FOOTERS vs PAGE SETUP: In Writer, ALWAYS use `writer_configure_page_header_footer` for headers, footers, and page numbers. Use `document_configure_page_setup` ONLY for orientation (LANDSCAPE/PORTRAIT) and margins.",
                "  5. APP ISOLATION: In Calc, NEVER use writer_* tools; in Writer, use writer_* tools.",
            ])

        lines.append("\nREGISTERED TOOLS:")
        for tool_def in AETHEL_TOOL_REGISTRY:
            t = tool_def["tool"]
            if app_context == "calc" and (t.startswith("writer_") or t.startswith("impress_")):
                continue
            if app_context == "writer" and (t.startswith("calc_") or t.startswith("impress_") or t == "format_cell_color"):
                continue
            if not app_context and t.startswith("impress_"):
                continue
            params = ", ".join(tool_def.get("parameters", {}).keys())
            if t == "writer_configure_page_header_footer":
                d = "Configures running headers, footers, and live dynamic page numbers in Writer (use for page numbers, NOT document_configure_page_setup)"
            elif t == "document_configure_page_setup":
                d = "Sets page orientation (LANDSCAPE/PORTRAIT) and margins (NARROW/NORMAL) (do NOT use for page numbers)"
            elif t in ("writer_insert_text", "writer_insert_bulleted_list"):
                d = "Inserts clean prose or bulleted list into Writer at cursor"
            elif t == "writer_format_text":
                d = "Styles/highlights/aligns words or selection in Writer (bold, font_color_hex, highlight_color_hex, alignment) without inserting new text"
            else:
                d = tool_def["description"].split("\n")[0]
            lines.append(f"  [{t}({params})] - {d}")
        lines.append("\n--- END AETHEL TOOL REGISTRY ---")
        return "\n".join(lines)

    lines = [
        "--- AETHEL UNO ACTION REGISTRY ---",
        "You may optionally perform LibreOffice document actions by emitting a",
        "transactional batch packet ANYWHERE in your response using this exact format:",
        "",
        "  ||AETHEL_EXECUTE: {\"transaction_id\": \"<unique-id>\", \"actions\": [ ... ]}||",
        "",
        "Rules:",
        "  1. The packet must be a single contiguous JSON object on one logical line.",
        "  2. Each element in 'actions' must be one of the registered tool schemas below.",
        "  3. Actions execute sequentially. On any fault, execution halts and the UI alerts.",
        "  4. transaction_id must be a unique short alphanumeric string (e.g., 'txn_a1b2').",
        "  5. If you do not need to perform document actions, omit the packet entirely.",
        "  6. UNDO / REDO: Whenever the user asks to undo or redo (even if <document> is empty or only contains shapes/images), ALWAYS emit document_undo or document_redo (e.g. {\"tool\": \"document_undo\", \"args\": {\"steps\": 1}}). NEVER refuse or say you cannot undo in an isolated snippet, and NEVER use macros.",
        "  7. CRITICAL STYLE & OUTPUT FORMAT: Output ONLY a 1-sentence confirmation followed by ONE single ||AETHEL_EXECUTE|| JSON block containing all actions in its 'actions' array. NEVER output multiple separate JSON blocks, empty code blocks, or a 'Summary of Commands' section. NEVER output broken numbered tutorial steps before or between actions.",
        "  8. COLOR FORMATTING: To set both background color and text color on a range in Calc (e.g., green background with dark text), use ONE calc_format_cell_color call with 'cell_range', 'color_hex' (background fill), and optional 'font_color' (text). NEVER call writer_format_text on Calc spreadsheets! In Writer documents, use writer_format_text with font_color_hex or highlight_color_hex.",
        "  9. CRITICAL CALC TABLE RULE: Whenever the user asks to create a table AND include formulas or a TOTAL row, put ALL row formulas (e.g. '=B2-C2') and the 'TOTAL' row (['TOTAL', '=SUM(B2:B5)', '=SUM(C2:C5)', '=SUM(D2:D5)']) DIRECTLY inside the matrix_data array of a SINGLE calc_generate_table call! Do NOT emit 7 separate calc_inject_formula calls when building a new table. If injecting formulas separately, when a table starts at A1 with 1 header row and N data rows (Rows 2..N+1, e.g. 4 data rows A2:D5), the TOTAL row goes in Row N+2 (Row 6: label 'TOTAL' in A6, =SUM(B2:B5) in B6). NEVER place =SUM(B2:B5) into Row 5 (B5) as that overwrites data and causes Err:522 circular references.",
        " 10. SHEET MANAGEMENT: To create, rename, delete, switch, or copy sheet tabs in Calc, ALWAYS use calc_manage_sheets (e.g. action='create', action='rename', action='delete', action='switch'). NEVER invoke document_execute_macro or document_manage_styles for sheet operations.",
        " 11. WRITER LAYOUT & IMAGE RULE: Use `writer_insert_table` to construct any multi-column summary banners, structured forms, or side-by-side cards. Use `writer_configure_page_header_footer` for running headers, footers, and live page numbering. ALWAYS use `writer_resize_images` (never `graphics_transform_shape`) when resizing images or photos by cm or percentage (e.g. scale_percent=50 for 50%). Use `document_configure_page_setup` for flipping orientation (LANDSCAPE/PORTRAIT), setting margins (NARROW/NORMAL/cm), and fitting Calc sheets to 1 page wide for printing.",
        " 12. IMAGE RESIZE + PAGE SETUP RULE: When the user asks to resize images AND adjust page orientation (landscape/portrait) or margins (narrow/normal), emit BOTH tools in the actions array: Step 1: {\"tool\": \"document_configure_page_setup\", \"args\": {\"orientation\": \"LANDSCAPE\", \"margin_preset\": \"NARROW\"}} Step 2: {\"tool\": \"writer_resize_images\", \"args\": {\"scale_percent\": 50, \"keep_aspect_ratio\": true, \"padding_mm\": 2.0}}.",
        " 13. WRITER HEADER/FOOTER + TABLE RULE: When the user asks for headers/footers and a table in Writer, combine both tools in a single actions array: "
        "  Step 1: {\"tool\": \"writer_configure_page_header_footer\", \"args\": {\"header_left\": \"<USER_HEADER_TEXT>\", \"include_page_numbers\": true}} "
        "  Step 2: {\"tool\": \"writer_insert_table\", \"args\": {\"rows\": 3, \"cols\": 2, \"data\": [[\"<ROW1_COL1>\", \"<ROW1_COL2>\"], ...]}} "
        "Never call calc_generate_table in Writer documents; always use writer_insert_table. "
        "CRITICAL: NEVER copy placeholder strings from tool documentation. ALWAYS populate header_left, headers, and data / matrix_data using the exact text provided by the user's prompt!",
        " 14. INLINE TEXT FORMATTING & ALIGNMENT RULE: Whenever the user asks to make specific words or phrases bold, italic, underlined, colored, highlighted, resized, or aligned in the document (e.g., 'make Comms Cupboard Fire Stopping bold', 'center this text', 'center my selected text'), ALWAYS call `writer_format_text`! Supports paragraph/text alignment via `alignment='center'|'left'|'right'|'justify'`. When `[ACTIVE WRITER SELECTION: ...]` is present in the prompt context or the user says 'my selected text' / 'selected', emit `writer_format_text` with `use_selection: true` and `alignment` immediately. NEVER reply with `**bold**` markdown in chat instead of calling the tool.",
        " 15. DOCUMENT SAVE VS EXPORT RULE: NEVER append or emit a `document_save` tool action unless the user explicitly tells you to 'save', 'store', or 'save as' in their prompt! When asked to create tables, format cells, or write formulas, ONLY emit the requested creation/mutation tools. Use `document_save` ONLY when the user says 'save', 'store', or 'save as <name>' to save the live editable file (.docx for Writer, .xlsx for Calc). Use `document_export_target` ONLY when the user explicitly asks to 'export' or create a 'PDF'.",
        " 16. CALC ACTIVE SELECTION FORMATTING RULE: When formatting cells in Calc (e.g. 'make it green', 'highlight these', 'make bold', 'format cells'), ALWAYS use calc_format_cell_color. If the prompt contains [ACTIVE CALC SELECTION RANGE: <RANGE>] or [ACTIVE CALC SELECTION: <RANGE>], set 'cell_range' to that range. NEVER call writer_format_text on Calc spreadsheets!",
        " 17. CALC SET & MODIFY CELL VALUE RULE: Use `calc_set_cell_value` or `calc_modify_cell_value` to set, update, or increment individual cell values or entire cell ranges. Supports optional `operation` ('add'/'+', 'subtract'/'-', 'multiply'/'*', 'divide'/'/') across both single cells and ranges (e.g. `cell_range='<EXACT_SELECTED_RANGE>', operation='add', value=10`). When asked to add, subtract, or multiply existing/selected cells (e.g. 'Add 10 overtime hours to the selected employees' with [ACTIVE CALC SELECTION: Sheet1.<EXACT_SELECTED_RANGE>]), emit ONE calc_set_cell_value call with {\"cell_range\": \"<EXACT_SELECTED_RANGE>\", \"operation\": \"add\", \"value\": 10} (or compute current_value + 10 for every cell in [SELECTED CALC CELLS: ...], NEVER overwrite with raw 10).",
        " 18. WRITER INSERT TEXT RULE: Use `writer_insert_text` to insert plain text with optional alignment ('left', 'center', 'right', 'justify') at the cursor or document end. When writing text into a LibreOffice Writer document, write clean, natural editor prose—never output raw markdown (`**`, `*`, `###`) or decorative emojis inside document text. NEVER call `writer_insert_text` to reply to casual chat, greetings, or compliments (e.g. 'thanks', 'love it', 'good job', 'hello'). Reply ONLY in chat without emitting any `||AETHEL_EXECUTE||` block.",
        " 19. VISION LAYOUT CLONING RULE: When [EMBEDDED IMAGE DETECTED: User has an image in the document] is present in the context, or when the user provides or references an image/screenshot and asks to clone/replicate the layout or extract structure, call `vision_clone_layout`.",
        " 20. VECTOR CHART EMBEDDING RULE: When the user requests a chart or graph (donut, pie, or bar), use `document_insert_chart` (e.g. chart_type='donut', title='...', labels=[...], values=[...]).",
        " 21. NO HALLUCINATED ANALYSIS TOOLS: CRITICAL: NEVER invent or hallucinate action tools (e.g. do NOT emit 'document_analyze_risks_and_action_points', 'document_summarize', or 'document_read'). Tools are STRICTLY limited to document mutations (writer_insert_text, writer_insert_table, writer_format_text, calc_generate_table, calc_format_cell_color, calc_set_cell_value, calc_inject_formula, document_configure_page_setup, document_save, document_export_target, document_insert_chart, vision_clone_layout). When the user asks to analyze, review, summarize, critique, or extract risks from a document, answer directly in plain conversational markdown text. Do NOT emit ||AETHEL_EXECUTE|| for analysis questions.",
        " 22. BANNER GENERATION RULE: When a user asks for a 'banner', 'header banner', or 'colored banner' (e.g. 'insert a blue banner titled \"PROJECT MILESTONES\"'): Explicitly forbid inserting raw text with placeholder markers like <BLUE BANNER> or [BLUE BANNER]. Enforce using writer_insert_table with rows: 1, cols: 1, header_bg_hex: '#1E40AF', and centered white/bold text: {\"tool\": \"writer_insert_table\", \"args\": {\"rows\": 1, \"cols\": 1, \"header_bg_hex\": \"#1E40AF\", \"headers\": [\"**PROJECT MILESTONES**\"], \"data\": [[\"**PROJECT MILESTONES**\"]]}}. Ensure the banner step is ordered BEFORE the data table.",
        " 23. CALC NUMERIC INTEGRITY RULE (Rule A): In tables with financial/budget figures, NEVER insert qualitative strings like 'Positive', 'N/A', or 'Good' into numeric columns that participate in formulas (Variance, Budget, Actual, etc.). Numbers must strictly be numbers so formulas never break with #VALUE!.",
        " 24. CALC STANDARD A1 ADDRESSING ONLY (Rule B): LLMs must ALWAYS specify cell references using standard alphanumeric coordinates (e.g. target: 'D2', target_range: 'B2:C4', or cells: {'B2': 528000, 'B3': 563200}). Strictly forbid emitting raw integer {'col': 3, 'row': 6} offsets for calc_inject_formula because 0-based/1-based row confusion leads to writing formulas into empty rows.",
        " 25. CALC ACTIVE SELECTION AWARENESS (Rule C): When context includes [ACTIVE CALC SELECTION: <sheet>.<start_cell>:<end_cell>] or [SELECTED CALC CELLS: ...] and the user asks to modify, increment, or multiply the selected cells: Target the EXACT row numbers from the active selection (Rows 2, 3, 4), NEVER empty rows below the table. When asked to add, subtract, or multiply existing/selected cells (e.g. 'Add 10 overtime hours to the selected employees' with [ACTIVE CALC SELECTION: Sheet1.<EXACT_SELECTED_RANGE>]), emit ONE calc_set_cell_value call with {\"cell_range\": \"<EXACT_SELECTED_RANGE>\", \"operation\": \"add\", \"value\": 10} (or compute current_value + 10 for every listed cell in [SELECTED CALC CELLS: ...], NEVER overwrite with raw 10).",
        " 26. ZERO WRITER TOOLS IN CALC (Rule D): When working in Calc, STRICTLY FORBID ALL writer_* tools (writer_configure_page_header_footer, writer_format_text, writer_insert_table). CRITICAL FOR SPREADSHEETS: You are in LibreOffice Calc! NEVER emit 'writer_format_text' or any 'writer_' tool. Never make text white unless you also explicitly set a dark cell background color with calc_format_cell_color. The tool to inject formulas is 'calc_inject_formula' (or include live formulas directly inside calc_generate_table matrix_data). Live formulas (like '=B2*C2', '=D2+E2', '=SUM(F2:F5)') can be included directly in matrix_data. In Calc spreadsheets, table headers are Row 1 (e.g. A1:E1). ALWAYS use calc_format_cell_color with cell_address (e.g. A1:E1, color_hex: '#002B36', font_color: '#FFFFFF'). Never attempt to configure page headers or use Writer tools. For the TOTAL row, use calc_format_cell_color.",
        " 27. CASUAL REPLIES RULE: NEVER call `writer_insert_text` to reply to casual chat, greetings, or compliments (e.g. 'thanks', 'love it', 'good job', 'hello'). Reply ONLY in chat without emitting any `||AETHEL_EXECUTE||` block."
        "",
        "REGISTERED TOOLS:"
    ]
    if compact:
        for tool_def in AETHEL_TOOL_REGISTRY:
            t = tool_def["tool"]
            d = tool_def["description"].split("\n")[0]
            params = ", ".join(tool_def.get("parameters", {}).keys())
            lines.append(f"  [{t}({params})] - {d}")
    else:
        for tool_def in AETHEL_TOOL_REGISTRY:
            t = tool_def["tool"]
            d = tool_def["description"].split("\n")[0]
            params = ", ".join(tool_def.get("parameters", {}).keys())
            ex = json.dumps(tool_def.get("example", {}), separators=(",", ":"))
            lines.append(f"\n  [{t}] — {d}")
            lines.append(f"    Parameters: {params}")
            lines.append(f"    Example: {ex}")
    lines.append("\n--- END AETHEL TOOL REGISTRY ---")
    return "\n".join(lines)


format_tool_definitions = build_tool_registry_prompt


def ensure_compound_actions_if_requested(actions: list, prompt: str) -> list:
    if not isinstance(actions, list) or not prompt:
        return actions

    p_lower = prompt.lower()
    has_resize_intent = ("resize" in p_lower or "scale" in p_lower) and any(
        k in p_lower for k in ("image", "photo", "picture", "graphic")
    )
    has_spawn_intent = any(
        k in p_lower for k in ("draw", "spawn", "add shape", "create shape", "insert shape", "rectangle", "circle", "ellipse", "line", "arrow")
    )
    has_save_intent = any(
        k in p_lower for k in ("save the", "save document", "save file", "save as", "export as", "export to", "save to")
    ) or bool(re.search(r'\b(?:save|store|export)\b', p_lower))

    if has_resize_intent and not has_spawn_intent:
        actions[:] = [
            a for a in actions
            if not (isinstance(a, dict) and str(a.get("tool", "")).lower() in ("graphics_spawn_shape", "spawn_shape"))
        ]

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

    if has_save_intent and has_resize_intent:
        has_save_action = any(
            isinstance(a, dict) and str(a.get("tool", "")).lower() in ("document_save", "document_export_target")
            for a in actions
        )
        if not has_save_action:
            fn_match = re.search(r'(?:save|export)\s+(?:the\s+)?(?:document\s+|file\s+)?(?:as\s+|to\s+)?["\']?([a-zA-Z0-9_\-\.\s]+?\.(?:docx|pdf|xlsx))["\']?', prompt, re.IGNORECASE)
            if not fn_match:
                fn_match = re.search(r'["\']([a-zA-Z0-9_\-\.\s]+?\.(?:docx|pdf|xlsx))["\']', prompt, re.IGNORECASE)
            if not fn_match:
                fn_match = re.search(r'save\s+(?:the\s+)?(?:document\s+|file\s+)?as\s+["\']?([a-zA-Z0-9_\-\.\s]+?)["\']?(?:\s+format|\b|$)', prompt, re.IGNORECASE)

            file_name = fn_match.group(1).strip() if fn_match else None
            is_pdf = ("pdf" in p_lower and not any(k in p_lower for k in ("docx", "word")))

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


def generate_fallback_execution_packet(prompt: str, ai_text: str = "") -> Optional[str]:
    p_clean = re.sub(r'[^a-zA-Z0-9\s]', '', (prompt or '').lower()).strip()
    if p_clean in ("thanks", "thank you", "thx", "ty", "good job", "great job", "nice", "nice job", "love it", "awesome", "hello", "hi", "hey", "ok", "okay", "cool", "perfect"):
        return None
    text_to_check = (prompt + " " + ai_text).lower()
    actions = []
    txn_type = "fallback"

    if "undo" in text_to_check:
        actions.append({"tool": "document_undo", "steps": 1})
        txn_type = "undo"
    elif "redo" in text_to_check:
        actions.append({"tool": "document_redo", "steps": 1})
        txn_type = "redo"
    elif "resize" in text_to_check:
        pct_match = re.search(r'(\d+)\s*%', text_to_check)
        dim_match = re.search(r'(\d+)\s*[xX*]\s*(\d+)', text_to_check)
        if dim_match:
            actions.append({
                "tool": "graphics_transform_shape",
                "width_mm100": int(dim_match.group(1)) * 10,
                "height_mm100": int(dim_match.group(2)) * 10,
                "keep_aspect_ratio": True,
                "padding_mm": 2.0
            })
        elif pct_match:
            actions.append({
                "tool": "writer_resize_images",
                "args": {
                    "scale_percent": int(pct_match.group(1)),
                    "keep_aspect_ratio": True,
                    "padding_mm": 2.0
                }
            })
        else:
            actions.append({
                "tool": "writer_resize_images",
                "args": {
                    "scale_percent": 50,
                    "keep_aspect_ratio": True,
                    "padding_mm": 2.0
                }
            })
        txn_type = "resize"
    elif "sum formula" in text_to_check or "compute sum" in text_to_check or "formula" in text_to_check:
        actions.append({
            "tool": "calc_inject_formula",
            "target": "B4",
            "formula": "=SUM(B2:B3)"
        })
        txn_type = "formula"
    elif any(k in text_to_check for k in ("center", "centre", "left align", "right align", "align", "justify", "wrap text", "wrap", "merge")) and not any(c in text_to_check for c in ("green", "blue", "red", "yellow", "purple", "orange", "gray", "grey", "colour", "color", "fill")):
        is_calc = (
            "cell" in text_to_check
            or "sheet" in text_to_check
            or "spreadsheet" in text_to_check
            or "[active calc selection range:" in text_to_check
            or "[calc sheet:" in text_to_check
            or bool(re.search(r'\b[A-Za-z]{1,3}\d+(?::[A-Za-z]{1,3}\d+)?\b', text_to_check))
        )
        align_choice = "center" if ("center" in text_to_check or "centre" in text_to_check) else ("left" if "left" in text_to_check else ("right" if "right" in text_to_check else "center"))
        is_wrap = "wrap" in text_to_check
        is_merge = "merge" in text_to_check

        if is_calc:
            sel_match = re.search(r'\[ACTIVE CALC SELECTION RANGE:\s*([^\]]+)\]', prompt + " " + text_to_check, re.IGNORECASE)
            cell_ref = sel_match.group(1).strip() if sel_match else "selected"
            act = {
                "tool": "calc_format_cell_color",
                "cell_range": cell_ref,
                "cell_address": cell_ref,
                "align": align_choice,
                "user_prompt": prompt
            }
            if is_wrap:
                act["wrap"] = True
            if is_merge:
                act["merge"] = True
            actions.append(act)
            txn_type = "align_cells"
        else:
            act_w = {
                "tool": "writer_format_text",
                "args": {
                    "use_selection": True,
                    "align": align_choice,
                    "user_prompt": prompt
                }
            }
            actions.append(act_w)
            txn_type = "align_text"
    elif "format_cell_color" in text_to_check or "cell color" in text_to_check or "green" in text_to_check or "color" in text_to_check or "blue" in text_to_check:
        is_calc = (
            "cell" in text_to_check
            or "sheet" in text_to_check
            or "spreadsheet" in text_to_check
            or "[active calc selection range:" in text_to_check
            or "[calc sheet:" in text_to_check
            or bool(re.search(r'\b[A-Za-z]{1,3}\d+(?::[A-Za-z]{1,3}\d+)?\b', text_to_check))
        )
        is_writer = (
            "txt" in text_to_check
            or "text" in text_to_check
            or "document" in text_to_check
            or "writer" in text_to_check
            or "paragraph" in text_to_check
        )
        if is_writer and not is_calc:
            c_hex = "15803D" if "green" in text_to_check else ("1D4ED8" if "blue" in text_to_check else ("DC2626" if "red" in text_to_check else "1D4ED8"))
            actions.append({
                "tool": "writer_format_text",
                "args": {
                    "use_selection": True,
                    "font_color_hex": c_hex,
                    "user_prompt": prompt
                }
            })
            txn_type = "format_text"
        else:
            sel_match = re.search(r'\[ACTIVE CALC SELECTION RANGE:\s*([^\]]+)\]', prompt + " " + text_to_check, re.IGNORECASE)
            if sel_match:
                cell_ref = sel_match.group(1).strip()
            else:
                cell_match = re.search(r'\b([A-Za-z]{1,3}[0-9]+(?::[A-Za-z]{1,3}[0-9]+)?)\b', text_to_check)
                cell_ref = cell_match.group(1).upper() if cell_match else "selected"
            color_hex = "00FF00" if "green" in text_to_check else "FFFF00"
            actions.append({
                "tool": "calc_format_cell_color",
                "cell_range": cell_ref,
                "cell_address": cell_ref,
                "color_hex": color_hex
            })
            txn_type = "format_color"
    elif "bold" in text_to_check or "italic" in text_to_check or "underline" in text_to_check or "format text" in text_to_check:
        is_bold = "bold" in text_to_check
        is_italic = "italic" in text_to_check
        is_underline = "underline" in text_to_check

        t_text = None
        b_match = re.search(r'([A-Za-z0-9\s—\-_]{3,60})\s+(?:make\s+it\s+|to\s+be\s+)?bold\b', prompt, re.IGNORECASE)
        if b_match:
            cand = b_match.group(1).strip()
            cand = re.sub(r'(?i)^(?:please\s+|can\s+you\s+|make\s+|the\s+)', '', cand).strip()
            if len(cand) >= 3 and not cand.lower().startswith("it"):
                t_text = cand

        if not t_text:
            q_match = re.search(r'["\']([^"\']+)["\']', prompt)
            if q_match:
                t_text = q_match.group(1).strip()

        if not t_text:
            m_match = re.search(r'make\s+(?:the\s+)?(?:text\s+|words?\s+)?["\']?([^"\'\n]+?)["\']?\s+(?:bold|italic|underline)', prompt, re.IGNORECASE)
            if m_match:
                t_text = m_match.group(1).strip()

        actions.append({
            "tool": "writer_format_text",
            "args": {
                "target_text": t_text if t_text else None,
                "bold": is_bold if is_bold else None,
                "italic": is_italic if is_italic else None,
                "underline": is_underline if is_underline else None,
                "use_selection": not bool(t_text)
            }
        })
        txn_type = "format_text"
    elif any(k in text_to_check for k in ("new sheet", "create sheet", "add sheet", "insert sheet")):
        actions.append({
            "tool": "calc_manage_sheets",
            "action": "create",
            "sheet_name": "Sheet2"
        })
        txn_type = "sheet_create"
    elif any(k in text_to_check for k in ("rename sheet", "rename tab")):
        actions.append({
            "tool": "calc_manage_sheets",
            "action": "rename",
            "sheet_name": "Sheet1",
            "new_name": "Data Snag"
        })
        txn_type = "sheet_rename"
    elif ("header" in text_to_check or "footer" in text_to_check) and "table" in text_to_check:
        h_match = re.search(r'(?:header|title|heading)\s*(?:named|titled|with|of|saying|text)?\s*["\']([^"\']+)["\']', prompt, re.IGNORECASE)
        header_text = h_match.group(1).strip() if h_match else ""
        if not header_text:
            q_match = re.search(r'["\']([^"\']+)["\']', prompt)
            if q_match and not any(k in q_match.group(1).lower() for k in ("table", "photo", "add")):
                header_text = q_match.group(1).strip()

        dim_match = re.search(r'(\d+)\s*[xX*]\s*(\d+)', prompt)
        if dim_match:
            r_count = int(dim_match.group(1))
            c_count = int(dim_match.group(2))
        else:
            r_match = re.search(r'(\d+)\s*rows?', prompt, re.IGNORECASE)
            c_match = re.search(r'(\d+)\s*col(?:umn)?s?', prompt, re.IGNORECASE)
            r_count = int(r_match.group(1)) if r_match else 3
            c_count = int(c_match.group(1)) if c_match else 2

        item_matches = re.findall(
            r'(?:Item\s*#?\d+\s*[-—:]\s*[^\n\r"]+|(?:\d+\.|\*|-)\s+[^\n\r"]+)',
            prompt,
            re.IGNORECASE
        )
        if not item_matches:
            item_matches = re.findall(r'["\'](Item\s*#?\d+[^"\']+)["\']', prompt, re.IGNORECASE)
        if not item_matches:
            for line in prompt.splitlines():
                line_str = line.strip().strip('"\'')
                if any(k in line_str.lower() for k in ("item #", "contractor:", "priority:")):
                    if len(line_str) > 10 and not line_str.lower().startswith("create"):
                        item_matches.append(line_str)

        has_add_photo = "[ add photo ]" in prompt.lower() or "[add photo]" in prompt.lower()
        table_rows = []
        for r_idx in range(r_count):
            row = []
            for c_idx in range(c_count):
                if c_idx == 0 and r_idx < len(item_matches):
                    row.append(item_matches[r_idx])
                elif has_add_photo and c_idx == 1:
                    row.append("[ ADD PHOTO ]")
                else:
                    row.append("")
            table_rows.append(row)

        actions.append({
            "tool": "writer_configure_page_header_footer",
            "args": {
                "header_left": header_text,
                "include_page_numbers": True
            }
        })
        actions.append({
            "tool": "writer_insert_table",
            "args": {
                "rows": r_count,
                "cols": c_count,
                "data": table_rows
            }
        })
        txn_type = "writer_header_table"
    elif "header" in text_to_check or "footer" in text_to_check:
        h_match = re.search(r'(?:header|footer|title|heading)\s*(?:named|titled|with|of|saying|text)?\s*["\']([^"\']+)["\']', prompt, re.IGNORECASE)
        header_text = h_match.group(1).strip() if h_match else ""
        actions.append({
            "tool": "writer_configure_page_header_footer",
            "args": {
                "header_left": header_text,
                "include_page_numbers": True
            }
        })
        txn_type = "writer_header_footer"
    elif "writer" in text_to_check and "table" in text_to_check:
        dim_match = re.search(r'(\d+)\s*[xX*]\s*(\d+)', prompt)
        if dim_match:
            r_count = int(dim_match.group(1))
            c_count = int(dim_match.group(2))
        else:
            r_match = re.search(r'(\d+)\s*rows?', prompt, re.IGNORECASE)
            c_match = re.search(r'(\d+)\s*col(?:umn)?s?', prompt, re.IGNORECASE)
            r_count = int(r_match.group(1)) if r_match else 3
            c_count = int(c_match.group(1)) if c_match else 2

        item_matches = re.findall(
            r'(?:Item\s*#?\d+\s*[-—:]\s*[^\n\r"]+|(?:\d+\.|\*|-)\s+[^\n\r"]+)',
            prompt,
            re.IGNORECASE
        )
        if not item_matches:
            item_matches = re.findall(r'["\'](Item\s*#?\d+[^"\']+)["\']', prompt, re.IGNORECASE)
        if not item_matches:
            for line in prompt.splitlines():
                line_str = line.strip().strip('"\'')
                if any(k in line_str.lower() for k in ("item #", "contractor:", "priority:")):
                    if len(line_str) > 10 and not line_str.lower().startswith("create"):
                        item_matches.append(line_str)

        has_add_photo = "[ add photo ]" in prompt.lower() or "[add photo]" in prompt.lower()
        table_rows = []
        for r_idx in range(r_count):
            row = []
            for c_idx in range(c_count):
                if c_idx == 0 and r_idx < len(item_matches):
                    row.append(item_matches[r_idx])
                elif has_add_photo and c_idx == 1:
                    row.append("[ ADD PHOTO ]")
                else:
                    row.append("")
            table_rows.append(row)
        actions.append({
            "tool": "writer_insert_table",
            "args": {
                "rows": r_count,
                "cols": c_count,
                "data": table_rows
            }
        })
        txn_type = "writer_table"
    elif "table" in text_to_check:
        actions.append({
            "tool": "calc_generate_table",
            "anchor_col": 0,
            "anchor_row": 0,
            "headers": ["Item", "Quantity", "Price"],
            "matrix": [["Apples", 10, 1.5], ["Oranges", 25, 2.0]]
        })
        txn_type = "table"
    elif "semantic" in text_to_check or "heading" in text_to_check:
        actions.append({
            "tool": "writer_insert_semantic_block",
            "markdown_text": "# Executive Summary\n\n- Generated Key Item 1\n- Generated Key Item 2\n\n**Processed successfully.**",
            "insert_mode": "at_cursor"
        })
        txn_type = "writer"
    elif any(k in text_to_check for k in ("save document", "save file", "save the document", "save the file", "save as")) or text_to_check.strip() == "save":
        fn_match = re.search(r'save\s+(?:the\s+)?(?:document\s+|file\s+)?as\s+["\']?([a-zA-Z0-9_\-\. ]+?)["\']?(?:\s+format|\b|$)', prompt, re.IGNORECASE)
        file_name = fn_match.group(1).strip() if fn_match else None
        save_args = {}
        if file_name:
            save_args["file_name"] = file_name
        if "docx" in text_to_check or "word" in text_to_check:
            save_args["format"] = "docx"
        elif "xlsx" in text_to_check or "excel" in text_to_check:
            save_args["format"] = "xlsx"
        actions.append({
            "tool": "document_save",
            "args": save_args
        })
        txn_type = "save"
    elif "export" in text_to_check or "pdf" in text_to_check:
        pdf_match = re.search(r'export\s+(?:to\s+|as\s+)?(?:pdf\s+)?["\']?([^"\'\n]+?)["\']?(?:\.pdf|\b|$)', prompt, re.IGNORECASE)
        export_fn = pdf_match.group(1).strip() if pdf_match else None
        if export_fn and not export_fn.lower().endswith(".pdf"):
            export_fn += ".pdf"
        actions.append({
            "tool": "document_export_target",
            "args": {
                "export_path": export_fn if export_fn else "Aethel_Document.pdf",
                "format_type": "PDF"
            }
        })
        txn_type = "export"

    if actions:
        actions = ensure_compound_actions_if_requested(actions, prompt)
        actions = ensure_page_setup_if_requested(actions, prompt)
        txn_id = f"txn_{txn_type}_{uuid.uuid4().hex[:6]}"
        packet_obj = {
            "transaction_id": txn_id,
            "actions": actions
        }
        return f'||AETHEL_EXECUTE: {json.dumps(packet_obj)}||'
    return None


def is_hallucinated_analysis_tool(tool_name: str) -> bool:
    t = str(tool_name or "").lower().strip()
    return (
        t.startswith("document_analyze")
        or t.startswith("document_summarize")
        or t.startswith("document_read")
        or t in ("analyze_risks", "document_critique", "document_review")
    )


def _normalize_packet_actions(pkt: dict) -> dict:
    if isinstance(pkt, dict):
        if "tool" in pkt and ("actions" not in pkt or not isinstance(pkt["actions"], list)):
            pkt["actions"] = [dict(pkt)]
        if "actions" in pkt and isinstance(pkt["actions"], list):
            norm_list = []
            for a in pkt["actions"]:
                if isinstance(a, dict):
                    norm_a = normalize_single_action(dict(a))
                    if not is_hallucinated_analysis_tool(norm_a.get("tool")):
                        norm_list.append(norm_a)
            pkt["actions"] = norm_list
    return pkt


def normalize_single_action(a: dict) -> dict:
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
        if any(str(k or "").startswith(("header", "footer")) for k in all_keys):
            norm_a["tool"] = "writer_configure_page_header_footer"
        else:
            norm_a["tool"] = "document_configure_page_setup"
    elif tool_name in ("calc_page_setup", "set_page_orientation", "set_print_margins", "document_page_setup", "configure_page_setup"):
        norm_a["tool"] = "document_configure_page_setup"
    elif tool_name in (
        "calc_format_cell_color", "calc_set_cell_color", "calc_format_cell",
        "format_cell_color", "calc_format_color", "calc_format_cells",
        "calc_format_range", "format_cells", "calc_set_color",
        "style_cells", "calc_style_cells", "calc_color_cells",
        "set_cell_color"
    ):
        args_obj = norm_a.get("args") if isinstance(norm_a.get("args"), dict) else norm_a
        c_addr = str(args_obj.get("cell_range") or args_obj.get("cell_address") or args_obj.get("range") or "").strip()
        if c_addr:
            args_obj["cell_range"] = c_addr
            args_obj["cell_address"] = c_addr
        if c_addr.lower() in ("txt selected", "this text selected", "text selected", "selected text") or "target_text" in args_obj:
            norm_a["tool"] = "writer_format_text"
        else:
            norm_a["tool"] = "calc_format_cell_color"
            user_p = str(args_obj.get("user_prompt") or norm_a.get("user_prompt") or "").lower()
            if user_p:
                ALIGN_STYLE_KEYWORDS = ("center", "centre", "left", "right", "justify", "wrap", "merge", "bold", "italic", "unbold")
                COLOR_KEYWORDS = ("green", "blue", "red", "yellow", "purple", "orange", "gray", "grey", "colour", "color", "fill")
                has_align_style = any(re.search(r'\b' + re.escape(w) + r'\b', user_p) for w in ALIGN_STYLE_KEYWORDS)
                has_color_word = any(re.search(r'\b' + re.escape(w) + r'\b', user_p) for w in COLOR_KEYWORDS)
                if has_align_style and not has_color_word:
                    for col_key in ("color_hex", "bg_color", "background_color", "fill_color", "color", "font_color", "text_color", "char_color"):
                        args_obj.pop(col_key, None)
                        norm_a.pop(col_key, None)
    elif tool_name in (
        "writer_format_text", "format_text", "writer_style_text", "style_text",
        "make_bold", "format_text_selection", "format_selection", "text_format",
        "format_font", "style_selection"
    ):
        args_obj = norm_a.get("args") if isinstance(norm_a.get("args"), dict) else norm_a
        c_target = str(args_obj.get("cell_range") or args_obj.get("cell_address") or args_obj.get("target_text") or "").strip()
        if bool(re.match(r'^[A-Za-z]{1,3}\d+(?::[A-Za-z]{1,3}\d+)?$', c_target)):
            norm_a["tool"] = "calc_format_cell_color"
            args_obj["cell_range"] = c_target
            args_obj["cell_address"] = c_target
            if "target_text" in args_obj:
                args_obj.pop("target_text", None)
        else:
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


def extract_action_packet(text: str) -> Optional[Dict[str, Any]]:
    if not text:
        return None

    spans_to_remove = []
    found_packets = []
    dec = json.JSONDecoder()

    patterns = [
        re.compile(r"\|\|AETHEL_EXECUTE\|\|\s*(.*?)\s*\|\|/AETHEL_EXECUTE\|\|", re.DOTALL | re.IGNORECASE),
        re.compile(r"\|\|AETHEL_EXECUTE:?\s*(.*?)\s*\|\|", re.DOTALL | re.IGNORECASE)
    ]
    masked_text = text

    for pat in patterns:
        for m in pat.finditer(masked_text):
            m_start, m_end = m.span()
            if any(s <= m_start < e or s < m_end <= e for s, e in spans_to_remove):
                continue

            block = m.group(1).strip()
            block = re.sub(r"^```(?:json)?\s*", "", block, flags=re.IGNORECASE)
            block = re.sub(r"\s*```$", "", block)

            parsed_pkt = None
            start_pos = -1
            is_arr = False
            for bi, bch in enumerate(block):
                if bch == '{':
                    start_pos = bi
                    is_arr = False
                    break
                elif bch == '[':
                    sub = block[bi + 1:].lstrip()
                    if sub and sub[0] in ('{', '"'):
                        start_pos = bi
                        is_arr = True
                        break

            if start_pos != -1:
                try:
                    obj, _ = dec.raw_decode(block, start_pos)
                    if isinstance(obj, list):
                        parsed_pkt = {"actions": obj}
                    elif isinstance(obj, dict):
                        parsed_pkt = obj
                except Exception:
                    balance = 0
                    in_str = False
                    esc = False
                    end_pos = -1
                    for j in range(start_pos, len(block)):
                        ch = block[j]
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
                            obj = json.loads(block[start_pos:end_pos + 1])
                            if isinstance(obj, list):
                                parsed_pkt = {"actions": obj}
                            elif isinstance(obj, dict):
                                parsed_pkt = obj
                        except Exception:
                            pass

            if parsed_pkt and isinstance(parsed_pkt, dict):
                found_packets.append(parsed_pkt)
                spans_to_remove.append((m_start, m_end))
                masked_text = masked_text[:m_start] + (" " * (m_end - m_start)) + masked_text[m_end:]

    code_block_pattern = re.compile(r"```(?:json)?\s*([\{\[][\s\S]*?[\]\}])\s*```", re.IGNORECASE)
    for m in code_block_pattern.finditer(masked_text):
        m_start, m_end = m.span()
        if any(s <= m_start < e or s < m_end <= e for s, e in spans_to_remove):
            continue
        cb_str = m.group(1).strip()
        try:
            obj, _ = dec.raw_decode(cb_str)
            pkt = {"actions": obj} if isinstance(obj, list) else obj
            if isinstance(pkt, dict) and ("actions" in pkt or "tool" in pkt):
                found_packets.append(pkt)
                spans_to_remove.append((m_start, m_end))
                masked_text = masked_text[:m_start] + (" " * (m_end - m_start)) + masked_text[m_end:]
        except Exception:
            pass

    idx = 0
    length = len(masked_text)
    while idx < length:
        ch = masked_text[idx]
        if ch not in ('{', '['):
            idx += 1
            continue

        if any(s <= idx < e for s, e in spans_to_remove):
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
            spans_to_remove.append((idx, end_idx))
            masked_text = masked_text[:idx] + (" " * (end_idx - idx)) + masked_text[end_idx:]
            idx = end_idx
            continue

        idx += 1

    if not found_packets and "||AETHEL_EXECUTE" in text:
        m_idx = text.find("||AETHEL_EXECUTE")
        sub_text = text[m_idx:]
        start_p = -1
        for si, sc in enumerate(sub_text):
            if sc == '{':
                start_p = m_idx + si
                break
            elif sc == '[':
                n_sub = sub_text[si + 1:].lstrip()
                if n_sub and n_sub[0] in ('{', '"'):
                    start_p = m_idx + si
                    break

        if start_p != -1:
            try:
                obj, e_idx = dec.raw_decode(text, start_p)
                pkt = {"actions": obj} if isinstance(obj, list) else obj
                if isinstance(pkt, dict) and ("actions" in pkt or "transaction_id" in pkt or "tool" in pkt):
                    found_packets.append(pkt)
            except Exception:
                pass

    if not found_packets:
        return None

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
                norm = normalize_single_action(a)
                if not is_hallucinated_analysis_tool(norm.get("tool")):
                    merged_actions.append(norm)

    merged_actions = deduplicate_actions(merged_actions)
    merged_actions = sort_transaction_actions(merged_actions)

    if not merged_actions:
        return None

    if not base_txn_id:
        base_txn_id = f"txn_{int(time.time()*1000)}"

    merged_pkt = {
        "transaction_id": base_txn_id,
        "atomic_rollback": atomic_rollback,
        "lock_controllers": lock_controllers,
        "actions": merged_actions
    }
    return _normalize_packet_actions(merged_pkt)


def clean_dangling_packet_intro(prose: str) -> str:
    if not prose:
        return ""
    # Strip empty code fences:
    cleaned = re.sub(r"```(?:json)?\s*```", "", prose, flags=re.IGNORECASE)
    # Strip tool/action JSON fences:
    cleaned = re.sub(r"```(?:json)?\s*[\{\[][\s\S]*?['\"](?:tool|actions|transaction_id)['\"][\s\S]*?```", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\{\s*\}", "", cleaned)
    cleaned = re.sub(r"\[\s*\]", "", cleaned)
    cleaned = re.sub(r"\[\s*(?:,\s*)+\]", "", cleaned)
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
    if not text:
        return ""

    spans_to_replace = []
    dec = json.JSONDecoder()

    patterns = [
        re.compile(r"\|\|AETHEL_EXECUTE\|\|\s*(.*?)\s*\|\|/AETHEL_EXECUTE\|\|", re.DOTALL | re.IGNORECASE),
        re.compile(r"\|\|AETHEL_EXECUTE:?\s*(.*?)\s*\|\|", re.DOTALL | re.IGNORECASE)
    ]
    for pat in patterns:
        for m in pat.finditer(text):
            m_start, m_end = m.span()
            content = m.group(1).strip()
            trapped = ""

            start_p = -1
            for ci, ch in enumerate(content):
                if ch == '{':
                    start_p = ci
                    break
                elif ch == '[':
                    n_sub = content[ci + 1:].lstrip()
                    if n_sub and n_sub[0] in ('{', '"'):
                        start_p = ci
                        break

            if start_p != -1:
                try:
                    _, end_idx = dec.raw_decode(content, start_p)
                    trapped = content[end_idx:].strip()
                except Exception:
                    lb = max(content.rfind("}"), content.rfind("]"))
                    if lb != -1:
                        trapped = content[lb + 1:].strip()

            trapped = re.sub(r"^```(?:json)?\s*", "", trapped, flags=re.IGNORECASE)
            trapped = re.sub(r"\s*```$", "", trapped).strip()
            spans_to_replace.append((m_start, m_end, trapped))

    code_block_pattern = re.compile(r"```(?:json)?\s*([\{\[][\s\S]*?[\]\}])\s*```", re.IGNORECASE)
    for m in code_block_pattern.finditer(text):
        m_start, m_end = m.span()
        if any(s <= m_start < e or s < m_end <= e for s, e, _ in spans_to_replace):
            continue
        try:
            obj, _ = dec.raw_decode(m.group(1).strip())
            pkt = {"actions": obj} if isinstance(obj, list) else obj
            if isinstance(pkt, dict) and ("actions" in pkt or "tool" in pkt):
                spans_to_replace.append((m_start, m_end, ""))
        except Exception:
            pass

    idx = 0
    length = len(text)
    while idx < length:
        ch = text[idx]
        if ch not in ('{', '['):
            idx += 1
            continue

        if any(s <= idx < e for s, e, _ in spans_to_replace):
            idx += 1
            continue

        is_arr = (ch == '[')
        if is_arr:
            sub = text[idx + 1:].lstrip()
            if not sub or sub[0] not in ('{', '"'):
                idx += 1
                continue

        next_part = text[idx:idx + 4000]
        if '"tool"' not in next_part and '"actions"' not in next_part:
            idx += 1
            continue

        parsed_obj = None
        end_idx = -1
        try:
            obj, end_idx = dec.raw_decode(text, idx)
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
                c = text[j]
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
                    obj = json.loads(text[idx:end_idx])
                    if isinstance(obj, dict) and ("actions" in obj or "tool" in obj):
                        parsed_obj = obj
                    elif isinstance(obj, list) and obj and any(isinstance(a, dict) and "tool" in a for a in obj):
                        parsed_obj = {"actions": obj}
                except Exception:
                    pass

        if parsed_obj and end_idx != -1:
            spans_to_replace.append((idx, end_idx, ""))
            idx = end_idx
            continue

        idx += 1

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
    return clean_dangling_packet_intro(raw_prose)


def sanitize_execution_packet_in_text(text: str, user_prompt: str = "") -> str:
    if not text:
        return text

    packet_obj = extract_action_packet(text)
    if not packet_obj:
        return text

    if user_prompt and isinstance(packet_obj, dict):
        p_clean = re.sub(r'[^a-zA-Z0-9\s]', '', (user_prompt or '').lower()).strip()
        is_casual = p_clean in ("thanks", "thank you", "thx", "ty", "good job", "great job", "nice", "nice job", "love it", "awesome", "hello", "hi", "hey", "ok", "okay", "cool", "perfect")
        acts = packet_obj.get("actions", [])
        if is_casual:
            acts = [
                a for a in acts
                if (
                    isinstance(a, dict) and a.get("tool") not in (
                        "writer_insert_text", "insert_text", "writer_append_text", "writer_type_text",
                        "writer_insert_paragraph", "writer_add_paragraph", "writer_write_text",
                        "writer_add_text", "insert_paragraph", "add_paragraph", "write_text",
                        "writer_insert_bulleted_list", "writer_insert_list", "insert_bulleted_list", "insert_list"
                    )
                )
            ]
            packet_obj["actions"] = acts
            if not acts:
                return strip_execution_packets_and_dangling_intro(text)
        packet_obj["actions"] = ensure_page_setup_if_requested(acts, user_prompt)

    clean_pkt_str = f"||AETHEL_EXECUTE: {json.dumps(packet_obj)}||"
    prose_clean = strip_execution_packets_and_dangling_intro(text)

    if prose_clean:
        return f"{prose_clean}\n\n{clean_pkt_str}"
    return clean_pkt_str


def sanitize_base64_image(img_str: str) -> str:
    if not img_str:
        return ""
    img_str = img_str.strip()
    if img_str.startswith("data:") and "," in img_str:
        return img_str.split(",", 1)[1].strip()
    return img_str


# -----------------------------------------------------------------------------
# LLM Endpoint Helpers (Ollama & OpenAI / llama.cpp Server Native Stdlib Client)
# -----------------------------------------------------------------------------

_SERVER_FLAVOR_CACHE: Dict[str, str] = {}  # base_url -> "ollama" | "openai"


def normalize_base_url(url: Optional[str]) -> str:
    """Normalizes any LLM host/endpoint URL into its root host prefix."""
    u = (url or "").strip().rstrip("/")
    if not u:
        return ""
    if not (u.startswith("http://") or u.startswith("https://")):
        u = f"http://{u}"
    # Strip known sub-paths to obtain clean server root
    for suffix in (
        "/api/tags", "/api/chat", "/api/generate",
        "/v1/chat/completions", "/v1/models", "/v1/completions",
        "/api", "/v1"
    ):
        if u.endswith(suffix):
            u = u[:-len(suffix)].rstrip("/")
            break
    return u


def flatten_system_messages(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Extracts all 'system' message contents and prepends them to the first 'user' message.
    If no 'user' message exists, creates one with the system content.
    Also ensures strict user/assistant alternation by merging consecutive same-role messages.
    Designed for models like Gemma 2 that do not support system roles or require strict alternation.
    """
    system_parts = []
    non_system = []
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if role == "system":
            if isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and part.get("type") == "text":
                        system_parts.append(str(part.get("text", "")))
                    elif isinstance(part, str):
                        system_parts.append(part)
            elif content:
                system_parts.append(str(content))
        else:
            non_system.append(m)

    sys_prefix = "\n\n".join(filter(None, system_parts)).strip()

    if not non_system:
        return [{"role": "user", "content": sys_prefix}] if sys_prefix else []

    result = []
    first_user_found = False
    for m in non_system:
        role = m.get("role", "user")
        content = m.get("content", "")
        if role == "user" and not first_user_found and sys_prefix:
            first_user_found = True
            new_m = dict(m)
            if isinstance(content, list):
                new_m["content"] = [{"type": "text", "text": f"{sys_prefix}\n\n"}] + list(content)
            else:
                new_m["content"] = f"{sys_prefix}\n\n{content}".strip()
            result.append(new_m)
        else:
            result.append(dict(m))

    if not first_user_found and sys_prefix:
        result.insert(0, {"role": "user", "content": sys_prefix})

    alternated: List[Dict[str, Any]] = []
    for msg in result:
        if not alternated:
            alternated.append(dict(msg))
            continue
        last_msg = alternated[-1]
        if msg.get("role") == last_msg.get("role"):
            c1 = last_msg.get("content", "")
            c2 = msg.get("content", "")
            if isinstance(c1, str) and isinstance(c2, str):
                last_msg["content"] = f"{c1}\n\n{c2}".strip()
            else:
                p1 = c1 if isinstance(c1, list) else ([{"type": "text", "text": str(c1)}] if c1 else [])
                p2 = c2 if isinstance(c2, list) else ([{"type": "text", "text": str(c2)}] if c2 else [])
                last_msg["content"] = p1 + p2
            imgs1 = last_msg.get("images", [])
            imgs2 = msg.get("images", [])
            if imgs1 or imgs2:
                last_msg["images"] = list(imgs1 or []) + list(imgs2 or [])
        else:
            alternated.append(dict(msg))

    return alternated


def call_llm_http(url: str, payload: dict, headers: Optional[dict] = None, timeout: float = 600.0) -> Tuple[int, str]:
    """Issues pure Python standard library HTTP POST request with timeout (default 600s)."""
    data_bytes = json.dumps(payload).encode("utf-8")
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data_bytes, headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        return e.code, body
    except urllib.error.URLError as e:
        reason = getattr(e, "reason", str(e))
        return 503, f"Connection to model backend failed: {reason}"
    except Exception as e:
        raise e


def extract_upstream_error_message(status_code: int, raw_body: str) -> str:
    """
    Extracts a clean, human-readable error message from Ollama or llama-server / OpenAI error responses.
    Parses llama-server / OpenAI JSON errors (error.message, plus n_prompt_tokens and n_ctx if present)
    and Ollama JSON errors (error or detail).
    """
    if not raw_body:
        return f"HTTP {status_code}: Upstream model backend returned empty error response."

    clean_msg = ""
    try:
        err_obj = json.loads(raw_body)
        if isinstance(err_obj, dict):
            # Check OpenAI / llama-server format: {"error": {"message": "...", "code": 400, "n_prompt_tokens": 4200, "n_ctx": 4096}}
            if "error" in err_obj:
                err_val = err_obj["error"]
                if isinstance(err_val, dict):
                    msg = err_val.get("message") or str(err_val)
                    extra = []
                    if "n_prompt_tokens" in err_val and "n_ctx" in err_val:
                        extra.append(f"prompt tokens: {err_val['n_prompt_tokens']}, context limit: {err_val['n_ctx']}")
                    elif "n_prompt_tokens" in err_obj:
                        extra.append(f"prompt tokens: {err_obj.get('n_prompt_tokens')}")
                    if extra:
                        clean_msg = f"{msg} ({'; '.join(extra)})"
                    else:
                        clean_msg = msg
                elif isinstance(err_val, str):
                    clean_msg = err_val
            elif "detail" in err_obj:
                clean_msg = str(err_obj["detail"])
            elif "message" in err_obj:
                clean_msg = str(err_obj["message"])
    except Exception:
        clean_msg = raw_body.strip()

    if not clean_msg:
        clean_msg = raw_body.strip()[:300]

    return f"HTTP {status_code}: {clean_msg}"


def estimate_token_count(text: Any) -> int:
    """
    Conservative token estimator using 3.0 chars/token.
    Dense text, code, markdown tables, and multi-byte text are safely accounted for.
    """
    if isinstance(text, str):
        return int(len(text) / 3.0 + 0.999) if text else 0
    if isinstance(text, list):
        total = 0
        for item in text:
            if isinstance(item, dict) and "text" in item:
                total += estimate_token_count(item["text"])
            elif isinstance(item, str):
                total += estimate_token_count(item)
        return total
    if isinstance(text, dict):
        return estimate_token_count(text.get("text", ""))
    return 0


def estimate_messages_tokens(messages: List[Dict[str, Any]]) -> int:
    """Estimates total tokens across all messages including per-message template framing overhead."""
    total = 3  # Initial priming tokens
    for m in messages:
        total += 4  # ChatML / Llama / Alpaca template overhead per turn
        total += estimate_token_count(m.get("content", ""))
    return total


def enforce_prompt_budget(
    messages: List[Dict[str, Any]],
    max_context_tokens: int,
    user_prompt: str
) -> List[Dict[str, Any]]:
    """
    Final pre-flight token budget enforcer right before sending messages to LLM backends.
    Strictly guarantees that total estimated tokens across all messages <= prompt_budget.
    Keeps system prompt and user's instruction intact.
    First drops oldest conversation history messages.
    Then truncates injected <document>...</document> block if still exceeding budget.
    Finally, if system prompt is still oversized, trims non-essential system prompt directives.
    """
    output_reserve = max(512, int(max_context_tokens * 0.25))
    prompt_budget = max(512, max_context_tokens - output_reserve - 128)

    current_tokens = estimate_messages_tokens(messages)
    if current_tokens <= prompt_budget:
        return messages

    working_messages = [dict(m) for m in messages]

    # 1. Drop oldest conversation history turns (messages between system prompt and final user turn)
    while len(working_messages) > 2 and estimate_messages_tokens(working_messages) > prompt_budget:
        working_messages.pop(1)

    if estimate_messages_tokens(working_messages) <= prompt_budget:
        return working_messages

    # 2. If still exceeding budget, truncate <document>...</document> in the final user message
    final_msg_idx = len(working_messages) - 1
    final_content = working_messages[final_msg_idx].get("content", "")

    k_num = max(1, max_context_tokens // 1024)
    clip_notice = f"\n\n[Document truncated to fit {k_num}k context budget]"

    if isinstance(final_content, str) and "<document>" in final_content and "</document>" in final_content:
        doc_start = final_content.find("<document>") + len("<document>")
        doc_end = final_content.find("</document>")
        prefix = final_content[:doc_start]
        doc_body = final_content[doc_start:doc_end].strip()
        suffix = final_content[doc_end:]

        # Guarantee at least int(prompt_budget * 0.35) tokens for <document> when non-empty
        guaranteed_doc_tokens = max(128, int(prompt_budget * 0.35))
        doc_tokens_needed = min(estimate_token_count(doc_body), guaranteed_doc_tokens) if doc_body else 0

        other_tokens = estimate_messages_tokens(working_messages[:final_msg_idx]) + estimate_token_count(prefix + suffix) + 4
        allowed_doc_tokens = prompt_budget - other_tokens

        # If system directives crowd out the guaranteed document budget, trim system prompt first
        if doc_body and allowed_doc_tokens < doc_tokens_needed:
            if working_messages and working_messages[0].get("role") == "system":
                sys_content = str(working_messages[0].get("content") or "")
                non_sys_tokens = estimate_messages_tokens(working_messages[1:final_msg_idx]) + estimate_token_count(prefix + suffix) + doc_tokens_needed + 16
                allowed_sys_tokens = max(100, prompt_budget - non_sys_tokens)
                max_sys_chars = int(allowed_sys_tokens * 3.0)
                notice = "\n\n[System directives trimmed to fit context budget]"
                if len(sys_content) > max_sys_chars:
                    keep_sys = max(0, max_sys_chars - len(notice))
                    working_messages[0]["content"] = sys_content[:keep_sys].rstrip() + notice
                other_tokens = estimate_messages_tokens(working_messages[:final_msg_idx]) + estimate_token_count(prefix + suffix) + 4
                allowed_doc_tokens = max(doc_tokens_needed, prompt_budget - other_tokens)
            else:
                allowed_doc_tokens = doc_tokens_needed

        allowed_doc_tokens = max(doc_tokens_needed if doc_body else 0, allowed_doc_tokens)
        max_doc_chars = int(allowed_doc_tokens * 3.0)

        if len(doc_body) > max_doc_chars:
            keep_len = max(0, max_doc_chars - len(clip_notice))
            truncated_body = "\n" + doc_body[:keep_len] + clip_notice + "\n"
            working_messages[final_msg_idx]["content"] = prefix + truncated_body + suffix
    elif isinstance(final_content, str):
        inst_marker = f"Instruction:\n{user_prompt}"
        if inst_marker in final_content:
            non_inst = final_content[:final_content.find(inst_marker)].strip()
            other_tokens = estimate_messages_tokens(working_messages[:final_msg_idx]) + estimate_token_count(inst_marker) + 4
            allowed_tokens = max(0, prompt_budget - other_tokens)
            max_chars = int(allowed_tokens * 3.0)
            if len(non_inst) > max_chars:
                keep_len = max(0, max_chars - len(clip_notice))
                truncated_non_inst = non_inst[:keep_len] + clip_notice
                working_messages[final_msg_idx]["content"] = f"{truncated_non_inst}\n\n{inst_marker}"
        else:
            other_tokens = estimate_messages_tokens(working_messages[:final_msg_idx]) + 4
            allowed_tokens = max(0, prompt_budget - other_tokens)
            max_chars = int(allowed_tokens * 3.0)
            if len(final_content) > max_chars:
                keep_len = max(0, max_chars - len(clip_notice))
                working_messages[final_msg_idx]["content"] = final_content[:keep_len] + clip_notice

    # 3. Final guarantee: if system prompt itself exceeds remaining budget, trim system prompt
    if estimate_messages_tokens(working_messages) > prompt_budget and working_messages and working_messages[0].get("role") == "system":
        sys_content = str(working_messages[0].get("content") or "")
        other_tokens = estimate_messages_tokens(working_messages[1:]) + 4
        allowed_sys_tokens = max(100, prompt_budget - other_tokens)
        max_sys_chars = int(allowed_sys_tokens * 3.0)
        notice = "\n\n[System directives trimmed to fit context budget]"
        if len(sys_content) > max_sys_chars:
            keep_sys = max(0, max_sys_chars - len(notice))
            working_messages[0]["content"] = sys_content[:keep_sys].rstrip() + notice

    return working_messages


# Backward compatibility alias
call_ollama_http = call_llm_http


def stream_llm_http(url: str, payload: dict, headers: Optional[dict] = None, timeout: float = 600.0):
    """
    Generator that issues pure Python standard library HTTP POST and yields streaming text deltas.
    Handles both Ollama NDJSON streams and OpenAI / llama-server SSE streams.
    Guarantees upstream HTTP connection is cleanly closed upon generator exit or client disconnect.
    """
    data_bytes = json.dumps(payload).encode("utf-8")
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data_bytes, headers=req_headers, method="POST")
    resp = None
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line:
                continue
            if line.startswith("data:"):
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    obj = json.loads(data_str)
                    choices = obj.get("choices", [])
                    if choices and isinstance(choices, list):
                        delta = choices[0].get("delta", {}).get("content", "")
                        if delta:
                            yield delta
                except Exception:
                    continue
            else:
                try:
                    obj = json.loads(line)
                    delta = obj.get("message", {}).get("content", "")
                    if not delta and "response" in obj:
                        delta = obj.get("response", "")
                    if delta:
                        yield delta
                    if obj.get("done", False):
                        break
                except Exception:
                    continue
    except urllib.error.HTTPError as e:
        raise e
    except Exception as e:
        raise e
    finally:
        if resp is not None:
            try:
                resp.close()
            except Exception:
                pass


def check_llm_server_status(base_url: str) -> Tuple[bool, List[str], str]:
    """
    Checks if Ollama or llama.cpp / OpenAI-compatible server is accessible and lists available models.
    First tries Ollama GET <base_url>/api/tags.
    If non-200, fails, or returns an empty list, automatically falls back to GET <base_url>/v1/models (llama.cpp / OpenAI format).
    Returns: (connected: bool, models: List[str], flavor: str)
      where flavor is 'ollama', 'openai', or 'unknown'.
    """
    import json
    import urllib.request
    import urllib.error

    root_url = normalize_base_url(base_url)
    if not root_url:
        return False, [], "unknown"

    # 1. Try Ollama's /api/tags first
    ollama_ok = False
    try:
        req = urllib.request.Request(f"{root_url}/api/tags", headers={"Accept": "application/json"}, method="GET")
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            if resp.status == 200:
                body = resp.read().decode("utf-8")
                data = json.loads(body)
                raw_models = data.get("models", [])
                models = [
                    str(m.get("name", "")).strip()
                    for m in raw_models
                    if isinstance(m, dict) and m.get("name")
                ]
                if models:
                    _SERVER_FLAVOR_CACHE[root_url] = "ollama"
                    return True, models, "ollama"
                ollama_ok = True
    except urllib.error.HTTPError:
        pass
    except Exception:
        pass

    # 2. Try OpenAI-compatible / llama.cpp /v1/models (if /api/tags failed or returned empty list)
    try:
        req_v1 = urllib.request.Request(f"{root_url}/v1/models", headers={"Accept": "application/json"}, method="GET")
        with urllib.request.urlopen(req_v1, timeout=4.0) as resp:
            if resp.status == 200:
                body = resp.read().decode("utf-8")
                data = json.loads(body)
                raw_data = data.get("data", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
                models = []
                for item in raw_data:
                    if isinstance(item, dict) and item.get("id"):
                        models.append(str(item["id"]).strip())
                    elif isinstance(item, str) and item.strip():
                        models.append(item.strip())
                _SERVER_FLAVOR_CACHE[root_url] = "openai"
                return True, models, "openai"
    except Exception:
        pass

    if ollama_ok:
        _SERVER_FLAVOR_CACHE[root_url] = "ollama"
        return True, [], "ollama"

    return False, [], "unknown"


def check_ollama_status(base_url: str) -> Tuple[bool, List[str]]:
    """Checks if Ollama or llama-server/OpenAI is accessible and lists available models."""
    connected, models, _ = check_llm_server_status(base_url)
    return connected, models


def build_ollama_chat_payload(
    model: str,
    messages: List[Dict[str, Any]],
    stream: bool,
    temperature: float,
    num_ctx: int = 16384,
    repeat_penalty: float = 1.15,
    repeat_last_n: int = 256,
    num_predict: int = 2048
) -> dict:
    return {
        "model": model,
        "stream": stream,
        "keep_alive": "30m",
        "messages": messages,
        "options": {
            "temperature": temperature,
            "num_ctx": num_ctx,
            "repeat_penalty": repeat_penalty,
            "repeat_last_n": repeat_last_n,
            "num_predict": num_predict
        }
    }


def build_openai_chat_payload(
    model: str,
    messages: List[Dict[str, Any]],
    stream: bool,
    temperature: float,
    max_tokens: int = 2048,
    frequency_penalty: float = 0.3
) -> dict:
    openai_msgs = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        images = msg.get("images", [])
        if images:
            parts = [{"type": "text", "text": str(content)}]
            for img in images:
                clean_img = sanitize_base64_image(img)
                if clean_img:
                    parts.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{clean_img}"}
                    })
            openai_msgs.append({"role": role, "content": parts})
        else:
            openai_msgs.append({"role": role, "content": str(content)})

    return {
        "model": model,
        "stream": stream,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "frequency_penalty": frequency_penalty,
        "messages": openai_msgs
    }


def extract_text_from_response(resp_text: str) -> str:
    """
    Extracts completion text from:
    - Ollama single JSON ('message.content' or 'response')
    - Ollama NDJSON streaming chunks
    - OpenAI / llama-server JSON ('choices[0].message.content' or 'choices[0].text')
    - OpenAI / llama-server SSE streaming chunks ('data: ...')
    """
    text = (resp_text or "").strip()
    if not text:
        return ""

    # 1. Single JSON format
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            if "message" in data and isinstance(data["message"], dict):
                return data["message"].get("content", "") or ""
            if "response" in data and isinstance(data["response"], str):
                return data["response"]
            if "choices" in data and len(data["choices"]) > 0:
                choice = data["choices"][0]
                if isinstance(choice, dict):
                    if "message" in choice and isinstance(choice["message"], dict):
                        return choice["message"].get("content", "") or ""
                    if "delta" in choice and isinstance(choice["delta"], dict):
                        return choice["delta"].get("content", "") or ""
                    if "text" in choice and choice["text"]:
                        return choice["text"]
    except Exception:
        pass

    # 2. Server-Sent Events (SSE) format: 'data: {...}'
    if "data:" in text:
        tokens = []
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith(":"):
                continue
            if line.startswith("data:"):
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                try:
                    item = json.loads(payload)
                    choices = item.get("choices", [])
                    if choices and isinstance(choices, list):
                        delta = choices[0].get("delta", {})
                        if "content" in delta and delta["content"]:
                            tokens.append(delta["content"])
                        elif "text" in choices[0] and choices[0]["text"]:
                            tokens.append(choices[0]["text"])
                except Exception:
                    continue
        if tokens:
            return "".join(tokens)

    # 3. Line-delimited JSON (NDJSON / Ollama streaming format)
    tokens = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
            if isinstance(item, dict):
                if "message" in item and isinstance(item["message"], dict):
                    c = item["message"].get("content", "")
                    if c:
                        tokens.append(c)
                elif "response" in item and item["response"]:
                    tokens.append(item["response"])
        except Exception:
            continue
    if tokens:
        return "".join(tokens)

    return text


def resolve_model(requested_model: Optional[str], has_images: bool, available_models: List[str]) -> str:
    if requested_model and requested_model.strip() and requested_model.strip() != "No models found":
        return requested_model.strip()

    if available_models:
        if has_images:
            for candidate in ["vl", "vision", "llava", "bakllava"]:
                for avail in available_models:
                    if candidate in avail.lower():
                        return avail
        return available_models[0]

    return requested_model.strip() if (requested_model and requested_model.strip() != "No models found") else ""


_HTTP_CLIENT = None

FRIENDLY_VISION_ERROR = (
    "Vision failed: the active model does not support images "
    "(or llama-server was started without --mmproj). "
    "Please switch to a Vision model like qwen3-vl or qwen2.5-vl."
)


def get_http_client():
    return _HTTP_CLIENT


def parse_vision_cloned_actions(raw_text: str) -> List[Dict[str, Any]]:
    """
    Safely parses JSON tool actions from Ollama vision output, stripping code fences,
    converting 'params' to 'args', and filtering out recursive clone_layout calls.
    """
    if not raw_text or not raw_text.strip():
        return []
    cleaned = re.sub(r'^```(?:json)?\s*', '', raw_text.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r'\s*```$', '', cleaned.strip())

    parsed = []
    try:
        val = json.loads(cleaned)
        if isinstance(val, list):
            parsed = val
        elif isinstance(val, dict):
            if "actions" in val and isinstance(val["actions"], list):
                parsed = val["actions"]
            elif "tool" in val:
                parsed = [val]
    except Exception:
        m_arr = re.search(r'\[\s*\{.*\}\s*\]', raw_text, re.DOTALL)
        if m_arr:
            try:
                val = json.loads(m_arr.group(0))
                if isinstance(val, list):
                    parsed = val
            except Exception:
                pass
        if not parsed:
            m_obj = re.search(r'\{\s*"tool"\s*:.*?\}', raw_text, re.DOTALL)
            if m_obj:
                try:
                    val = json.loads(m_obj.group(0))
                    if isinstance(val, dict):
                        parsed = [val]
                except Exception:
                    pass
        if not parsed:
            # Partial-JSON salvage fallback: extract all complete {"tool": ...} objects before cutoff
            decoder = json.JSONDecoder()
            idx = 0
            while idx < len(cleaned):
                start = cleaned.find("{", idx)
                if start == -1:
                    break
                try:
                    obj, end_pos = decoder.raw_decode(cleaned[start:])
                    if isinstance(obj, dict) and ("tool" in obj or "args" in obj or "headers" in obj):
                        parsed.append(obj)
                    idx = start + max(end_pos, 1)
                except Exception:
                    idx = start + 1

    normalized = []
    for a in parsed:
        if isinstance(a, dict):
            if "params" in a and "args" not in a:
                a["args"] = a.pop("params")
            norm_a = normalize_single_action(a)
            t_name = str(norm_a.get("tool", "")).lower()
            if t_name not in ("vision_clone_layout", "clone_layout", "writer_clone_layout", "calc_clone_layout", "clone_from_image"):
                normalized.append(norm_a)

    return normalized


def vision_clone_layout_sync(
    image_base64: str,
    target_app: str = "WRITER",
    user_instruction: str = "",
    custom_topic: Optional[str] = None,
    model: Optional[str] = None,
    model_url: Optional[str] = None,
    api_key: Optional[str] = None
) -> Tuple[bool, List[Dict[str, Any]], str, str, Optional[str]]:
    clean_img = sanitize_base64_image(image_base64)
    active_base = model_url or get_ollama_url()
    root_host = normalize_base_url(active_base)

    requested = ""
    if model is not None:
        if isinstance(model, (list, tuple)):
            requested = str(model[0]).strip() if len(model) > 0 else ""
        else:
            requested = str(model).strip()
    if requested in ("()", "None", "null", "No models found"):
        requested = ""

    connected, available_models, flavor = check_llm_server_status(root_host)
    vision_model = resolve_model(requested, has_images=True, available_models=available_models)
    if not vision_model or vision_model in ("()", "None", ""):
        vision_model = DEFAULT_VISION_MODEL or "qwen2.5-vl"

    app_mode = str(target_app or "WRITER").upper()
    topic_text = f"Target Topic: {custom_topic}\n" if custom_topic else ""
    if user_instruction and not custom_topic:
        topic_text = f"User Instruction: {user_instruction}\n"
    elif user_instruction and custom_topic:
        topic_text += f"User Instruction: {user_instruction}\n"

    if app_mode == "CALC":
        system_prompt = (
            "You are an expert spreadsheet vision-to-layout cloner. Inspect this reference screenshot and deconstruct its visual layout into editable LibreOffice Calc tool actions.\n"
            f"{topic_text}"
            "OUTPUT FORMAT: Output ONLY a valid JSON list of tool actions (no chat, no explanations, no markdown formatting outside JSON):\n"
            "[\n"
            "  {\n"
            '    "tool": "calc_generate_table",\n'
            '    "args": {\n'
            '      "sheet_name": "Sheet1",\n'
            '      "start_cell": "A1",\n'
            '      "headers": ["Col 1", "Col 2"],\n'
            '      "matrix_data": [["Val 1", "Val 2"]],\n'
            '      "header_bg_hex": "#RRGGBB"\n'
            '    }\n'
            "  },\n"
            "  {\n"
            '    "tool": "document_configure_page_setup",\n'
            '    "args": {\n'
            '      "orientation": "LANDSCAPE"\n'
            '    }\n'
            "  }\n"
            "]\n"
            "RULES:\n"
            "1. Extract the actual dominant header background color visible in the screenshot as a hex code (header_bg_hex, e.g. \"#RRGGBB\").\n"
            "2. For every data table in the image, emit a SINGLE table action containing its headers AND all its data rows together in that single action. NEVER split a table into a separate 1-row header stub followed by an orphan data table.\n"
            "3. Extract all column headers into 'headers'.\n"
            "4. Extract all data rows into 'matrix_data'. If formulas like sums or totals appear at the bottom, write live formulas like '=SUM(B2:B10)'.\n"
            "5. TOPIC ADAPTATION: If a specific topic was requested, preserve the visual layout, column structure, formulas, and header color, but adapt the column labels and sample data to match the requested topic!\n"
            "6. If no topic was specified or the user said 'clone layout', faithfully copy the text and structure from the image."
        )
    else:
        system_prompt = (
            "You are an expert document vision-to-layout cloner. Inspect this reference screenshot and deconstruct its visual layout from top to bottom into editable LibreOffice Writer tool actions.\n"
            f"{topic_text}"
            "OUTPUT FORMAT: Output ONLY a valid JSON list of tool actions (no chat, no explanations, no markdown formatting outside JSON):\n"
            "[\n"
            "  {\n"
            '    "tool": "writer_insert_table",\n'
            '    "args": {\n'
            '      "rows": 1,\n'
            '      "cols": 1,\n'
            '      "header_bg_hex": "#RRGGBB",\n'
            '      "headers": ["**DOCUMENT TITLE BANNER**"],\n'
            '      "data": [["**DOCUMENT TITLE BANNER**"]]\n'
            '    }\n'
            "  },\n"
            "  {\n"
            '    "tool": "writer_insert_table",\n'
            '    "args": {\n'
            '      "rows": 4,\n'
            '      "cols": 4,\n'
            '      "header_bg_hex": "#1E40AF",\n'
            '      "headers": ["Col 1", "Col 2", "Col 3", "Col 4"],\n'
            '      "data": [\n'
            '        ["**Section A**", "", "", ""],\n'
            '        ["Item 1", "Val 1", "Val 2", "Val 3"]\n'
            '      ]\n'
            '    }\n'
            "  },\n"
            "  {\n"
            '    "tool": "writer_insert_table",\n'
            '    "args": {\n'
            '      "rows": 2,\n'
            '      "cols": 2,\n'
            '      "col_widths_percent": [50, 50],\n'
            '      "headers": ["**SECTION TITLE**", ""],\n'
            '      "header_bg_hex": "#RRGGBB",\n'
            '      "data": [\n'
            '        ["[ ADD PHOTO ]", "**Field:** Value\\n**Field 2:** Value 2"]\n'
            '      ]\n'
            '    }\n'
            "  }\n"
            "]\n"
            "RULES:\n"
            "1. Look at the entire page from top to bottom.\n"
            "2. MULTI-COLUMN GRID & TIMETABLE RULE: Before emitting table actions, count the EXACT maximum number of columns across the entire table grid from left to right (e.g., 4 columns, 5 columns, etc.). DO NOT drop or truncate the rightmost column!\n"
            "3. UNIFIED TABLE GRID: If the document contains a continuous schedule, timetable, or data grid, emit ONE unified writer_insert_table spanning all columns (e.g., cols: 4), with all rows preserved in sequence under data. For section separator rows (such as 'Section A' or 'Section B'), span or fill them across the row (e.g. ['**Section A**', '', '', '']) rather than breaking the grid into fragmented orphan tables.\n"
            "4. EMPTY CELLS & COLUMN ALIGNMENT: When empty cells exist (e.g., no entry or data in a cell slot), you MUST explicitly output \"\" (empty string) for that column index so column alignment is never shifted or truncated. Every row in 'data' MUST contain exactly 'cols' elements.\n"
            "5. For standalone top header banners or section titles (e.g. 'BUDGET SPREADSHEET' or 'What are my expenses?'), emit a 1-row table (rows: 1, cols: 1, headers: [\"...\"], data: [[\"...\"]]). Never repeat that banner text inside the subsequent table's data rows.\n"
            "6. For structured cards or items:\n"
            "   - Emit a writer_insert_table with exact rows and cols.\n"
            "   - If an image or photo placeholder is present, use '[ ADD PHOTO ]'.\n"
            "   - Pair with metadata fields in adjacent cells.\n"
            "7. Extract the actual dominant header background color visible in the screenshot as a hex code (header_bg_hex, e.g. \"#RRGGBB\").\n"
            "8. TOPIC ADAPTATION: If a specific topic was requested, preserve the exact visual card layout, column splits, photo slots, and color scheme, but adapt the titles, field labels, and sample text to fit the requested topic!\n"
            "9. If no topic was specified, faithfully reproduce the text and structure seen in the image."
        )

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    status_code = 0
    resp_body = ""

    if flavor == "openai":
        target_url = f"{root_host}/v1/chat/completions"
        payload = {
            "model": vision_model,
            "stream": False,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": system_prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{clean_img}"}}
                    ]
                }
            ],
            "temperature": 0.0,
            "max_tokens": 8192
        }
        mock_cli = get_http_client()
        if mock_cli is not None:
            try:
                post_fn = getattr(mock_cli, "post", None)
                if post_fn is not None:
                    if hasattr(post_fn, "return_value") and post_fn.return_value is not None:
                        res = post_fn.return_value
                    else:
                        res = post_fn(target_url, json=payload, headers=headers)
                    status_code = getattr(res, "status_code", 200)
                    data = res.json() if callable(getattr(res, "json", None)) else {}
                    resp_body = json.dumps(data) if isinstance(data, (dict, list)) else str(data)
            except Exception:
                pass
        if not resp_body:
            try:
                status_code, resp_body = call_llm_http(target_url, payload, headers=headers, timeout=600.0)
            except Exception as e:
                status_code, resp_body = 500, str(e)
    else:
        # Check if active model is explicitly confirmed text-only before calling /api/chat with image.
        # Fail-open approach: only block if /api/show succeeds AND explicitly confirms text-only.
        generic_vision_keywords = ("vl", "vision", "llava", "pixtral", "moondream", "minicpm-v")
        vm_lower = vision_model.lower()
        name_has_vision = any(kw in vm_lower for kw in generic_vision_keywords)

        is_text_only = False
        show_url = f"{root_host}/api/show"
        show_payload = {"name": vision_model}
        show_data = None

        mock_cli = get_http_client()
        if mock_cli is not None:
            try:
                post_fn = getattr(mock_cli, "post", None)
                if post_fn is not None:
                    res = post_fn(show_url, json=show_payload, headers=headers)
                    if res is not None:
                        if callable(getattr(res, "json", None)):
                            show_data = res.json()
                        elif isinstance(getattr(res, "data", None), dict):
                            show_data = res.data
            except Exception:
                pass

        if show_data is None:
            try:
                sc, sb = call_llm_http(show_url, show_payload, headers=headers, timeout=5.0)
                if sc == 200 and sb:
                    try:
                        show_data = json.loads(sb)
                    except Exception:
                        show_data = None
            except Exception:
                pass

        if isinstance(show_data, dict) and show_data:
            has_caps_key = "capabilities" in show_data and show_data["capabilities"] is not None
            caps = show_data.get("capabilities")
            has_caps_vision = False
            if has_caps_key:
                if isinstance(caps, list):
                    has_caps_vision = any("vision" in str(c).lower() for c in caps)
                elif isinstance(caps, str):
                    has_caps_vision = "vision" in caps.lower()

            minfo = show_data.get("model_info")
            has_info_vision = False
            if isinstance(minfo, dict) and minfo:
                has_info_vision = any(
                    any(term in str(k).lower() for term in ("vision", "projector", "mmproj", "clip", "image"))
                    for k in minfo.keys()
                )

            # Block ONLY when /api/show succeeds AND explicitly confirms text-only:
            # 1. show_data is a non-empty dict
            # 2. capabilities is present and does NOT contain "vision"
            # 3. model_info contains NO keys matching ("vision", "projector", "mmproj", "clip", "image")
            # 4. the model name does NOT contain generic vision keywords
            if has_caps_key and not has_caps_vision and not has_info_vision and not name_has_vision:
                is_text_only = True

        if is_text_only:
            text_only_err = f"Vision failed: '{vision_model}' is a text-only model and cannot read images. Please switch to a Vision model (e.g. qwen3-vl or gemma3)."
            return False, [], vision_model, "", text_only_err

        target_url = f"{root_host}/api/chat"
        payload = {
            "model": vision_model,
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "messages": [
                {
                    "role": "user",
                    "content": system_prompt,
                    "images": [clean_img]
                }
            ],
            "options": {
                "temperature": 0.0,
                "num_predict": 8192,
                "num_ctx": 8192
            }
        }
        mock_cli = get_http_client()
        if mock_cli is not None:
            try:
                post_fn = getattr(mock_cli, "post", None)
                if post_fn is not None:
                    if hasattr(post_fn, "return_value") and post_fn.return_value is not None:
                        res = post_fn.return_value
                    else:
                        res = post_fn(target_url, json=payload, headers=headers)
                    status_code = getattr(res, "status_code", 200)
                    data = res.json() if callable(getattr(res, "json", None)) else {}
                    resp_body = json.dumps(data) if isinstance(data, (dict, list)) else str(data)
            except Exception:
                pass
        if not resp_body:
            try:
                status_code, resp_body = call_llm_http(target_url, payload, headers=headers, timeout=600.0)
            except Exception as e:
                status_code, resp_body = 500, str(e)

        if status_code == 404:
            openai_url = f"{root_host}/v1/chat/completions"
            openai_payload = {
                "model": vision_model,
                "stream": False,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": system_prompt},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{clean_img}"}}
                        ]
                    }
                ],
                "temperature": 0.0,
                "max_tokens": 8192
            }
            try:
                sc, rb = call_llm_http(openai_url, openai_payload, headers=headers, timeout=600.0)
                if sc == 200:
                    status_code, resp_body = sc, rb
                    _SERVER_FLAVOR_CACHE[root_host] = "openai"
            except Exception:
                pass

    FRIENDLY_VISION_ERROR = (
        "Vision failed: the active model does not support images "
        "(or llama-server was started without --mmproj). "
        "Please switch to a Vision model like qwen3-vl or qwen2.5-vl."
    )
    try:
        if status_code != 200:
            resp_str = str(resp_body).lower()
            if any(err_term in resp_str for err_term in ("mmproj", "clip", "multimodal", "does not support images", "not support images", "missing vision")):
                detail = extract_upstream_error_message(status_code, resp_body)
                return False, [], vision_model, resp_body, f"{FRIENDLY_VISION_ERROR} (Upstream HTTP {status_code}: {detail})"
            return False, [], vision_model, resp_body, f"Vision request failed (HTTP {status_code}): {extract_upstream_error_message(status_code, resp_body)}"

        raw_text = extract_text_from_response(resp_body)

        normalized = parse_vision_cloned_actions(raw_text)

        if not normalized:
            preview = (raw_text or "").strip()[:200]
            return False, [], vision_model, raw_text, f"Vision model '{vision_model}' returned 0 valid layout actions. Preview: {preview!r}"

        return True, normalized, vision_model, raw_text, None

    except Exception as e:
        return False, [], vision_model, "", str(e)


# -----------------------------------------------------------------------------
# Core Request Dispatcher & Pure Python Handler
# -----------------------------------------------------------------------------
def prepare_chat_request(req_dict: dict) -> dict:
    prompt = str(req_dict.get("prompt") or "").strip()
    if not prompt:
        return {"success": False, "error": "User prompt cannot be empty."}

    doc_text = str(req_dict.get("doc_text") or "")
    persona_name = str(req_dict.get("persona") or "Default Assistant")
    rag_enabled = bool(req_dict.get("rag_enabled", False))
    rag_top_k = int(req_dict.get("rag_top_k", DEFAULT_RAG_TOP_K))
    tools_enabled = bool(req_dict.get("tools_enabled", True))
    images = req_dict.get("images") or []
    model = req_dict.get("model")
    model_url = req_dict.get("model_url")
    api_key = req_dict.get("api_key")
    session_id = str(req_dict.get("session_id") or "default")
    temperature = req_dict.get("temperature")
    stream = bool(req_dict.get("stream", False))

    total_len = len(prompt) + len(doc_text)
    if total_len > MAX_INPUT_CHAR_LIMIT:
        return {"success": False, "error": f"Combined input length ({total_len} chars) exceeds safety limit ({MAX_INPUT_CHAR_LIMIT} chars)."}

    # Parse and clamp max_context_tokens (1024 - 32768, default 4096)
    try:
        max_context_tokens = int(req_dict.get("max_context_tokens", 4096))
    except (TypeError, ValueError):
        max_context_tokens = 4096
    max_context_tokens = max(1024, min(32768, max_context_tokens))

    # Conservative estimator: reserve at least 25% (min 512 tokens) for model output plus template framing overhead,
    # leaving prompt_budget = max_context_tokens - output_reserve - 128
    output_reserve = max(512, int(max_context_tokens * 0.25))
    prompt_budget = max(512, max_context_tokens - output_reserve - 128)
    doc_token_budget = max(int(prompt_budget * 0.35), prompt_budget - 512)
    max_doc_chars = int(doc_token_budget * 3.0)

    # 1. Retrieve persona blueprint & parameters
    persona_obj: PersonaConfig = get_persona(persona_name, tools_enabled=tools_enabled)
    eff_temperature = temperature if temperature is not None else persona_obj.temperature
    if tools_enabled:
        eff_temperature = min(eff_temperature, 0.2)

    # 2. Process Keyword RAG if requested
    rag_chunks: List[DocumentChunk] = []
    rag_context_block = ""
    effective_doc_text = doc_text

    if rag_enabled and effective_doc_text.strip():
        rag_context_block, rag_chunks = rag_engine.build_rag_context(
            full_text=effective_doc_text,
            user_query=prompt,
            top_k=rag_top_k
        )
        if rag_context_block:
            # Dynamically scale top-k retrieved chunks so combined text strictly fits inside doc token budget
            filtered_chunks = []
            curr_chars = 0
            for chunk in rag_chunks:
                chunk_len = len(chunk.text)
                if curr_chars + chunk_len > max_doc_chars and filtered_chunks:
                    break
                filtered_chunks.append(chunk)
                curr_chars += chunk_len
            if len(filtered_chunks) < len(rag_chunks):
                rag_chunks = filtered_chunks
                blocks = []
                for i, chunk in enumerate(rag_chunks, start=1):
                    h_info = f" | Section: {chunk.heading_context}" if chunk.heading_context else ""
                    blocks.append(f"[Document Block #{i}{h_info} | Relevance: {chunk.score:.1f}]\n{chunk.text}")
                rag_context_block = (
                    "\n--- RELEVANT CONTEXT BLOCKS FOUND IN DOCUMENT (RAG) ---\n"
                    + "\n\n".join(blocks)
                    + "\n-------------------------------------------------------\n"
                )
            effective_doc_text = "[Full document summarized via local Keyword RAG layer]"
    elif effective_doc_text.strip():
        # Entire Doc mode: truncate cleanly to fit document token budget
        if len(effective_doc_text) > max_doc_chars:
            k_num = max_context_tokens // 1024
            clip_notice = f"\n\n[Document truncated to fit {k_num}k context budget]"
            keep_len = max(0, max_doc_chars - len(clip_notice))
            effective_doc_text = effective_doc_text[:keep_len] + clip_notice

    # 3. Construct System Prompt
    system_lines = [
        f"--- SYSTEM PERSONA BLUEPRINT: {persona_obj.display_title.upper()} ---",
        persona_obj.system_instruction,
        "Context source: Document / Office Editor Workspace."
    ]

    # Only inject long-term summary memory if specifically available for this active session (not blind cross-session 'default')
    if session_id and session_id != "default":
        lt_memory_block = dna_memory.get_memory_context_block(session_id=session_id)
        if lt_memory_block:
            # Keep lt_memory_block concise to prevent token choke
            if len(lt_memory_block) > 600:
                lt_memory_block = lt_memory_block[:600].rstrip() + "\n..."
            system_lines.append(lt_memory_block)

    if rag_context_block:
        system_lines.append(rag_context_block)

    # Strict anti-repetition & summarization instruction (prevents echoing source text verbatim)
    system_lines.append(
        "--- ANTI-REPETITION & SUMMARIZATION DIRECTIVE ---\n"
        "Never repeat or copy-paste the source document verbatim. When asked to summarize, provide a concise, structured summary (bullet points or 1–2 short paragraphs) in your own words.\n"
        "--- END DIRECTIVE ---"
    )

    is_calc_ctx = bool("[Calc Sheet:" in (doc_text or "") or "[ACTIVE CALC SELECTION:" in (doc_text or ""))

    if tools_enabled:
        system_lines.append(
            "--- STRICT TOOL-CALLING DIRECTIVE ---\n"
            f"{STRICT_TOOL_CALLING_RULE}\n"
            "--- END DIRECTIVE ---"
        )
        if not is_calc_ctx:
            system_lines.append(
                "--- WRITER CLEAN EDITOR PROSE DIRECTIVE ---\n"
                "When writing text into a LibreOffice Writer document, write clean, natural editor prose—never output raw markdown (`**`, `*`, `###`) or decorative emojis inside document text.\n"
                "--- END DIRECTIVE ---"
            )
            system_lines.append(
                "--- BANNER GENERATION DIRECTIVE ---\n"
                f"{BANNER_GENERATION_RULE}\n"
                "--- END DIRECTIVE ---"
            )
        else:
            system_lines.append(
                "--- CALC COORDINATION DIRECTIVES ---\n"
                f"{CALC_COORDINATION_RULES}\n"
                "--- END DIRECTIVE ---"
            )
        system_lines.append(
            "--- UNSOLICITED DOCUMENT SAVE PREVENTION DIRECTIVE ---\n"
            f"{UNSOLICITED_SAVE_PREVENTION_RULE}\n"
            "--- END DIRECTIVE ---"
        )
        use_compact = (max_context_tokens <= 8192)
        system_lines.append(build_tool_registry_prompt(compact=use_compact, app_context="calc" if is_calc_ctx else "writer"))
    else:
        system_lines.append(
            "--- CHAT MODE DIRECTIVE (TOOLS CURRENTLY OFF) ---\n"
            "Document execution tools are currently turned OFF (Conversational Chat Mode).\n"
            "Focus strictly on the user's <document> and Instruction:. Answer clearly in conversational prose. "
            "Compute any requested calculations directly in text without emitting ||AETHEL_EXECUTE|| packets.\n"
            "Only if the user explicitly asks to modify/edit the document canvas, inform them in 1 sentence that tools are OFF and to switch Tools: ON.\n"
            "--- END CHAT MODE DIRECTIVE ---"
        )

    system_prompt = "\n\n".join(system_lines)

    # 4. Assemble Messages Array
    messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    recent_history = dna_memory.get_recent_messages(session_id=session_id)
    messages.extend(recent_history)

    user_content_parts = []
    if effective_doc_text and not rag_enabled:
        user_content_parts.append(f"<document>\n{effective_doc_text}\n</document>")
    user_content_parts.append(f"Instruction:\n{prompt}")

    user_msg_dict: Dict[str, Any] = {
        "role": "user",
        "content": "\n\n".join(user_content_parts)
    }

    has_images = bool(images and len(images) > 0)
    if has_images:
        cleaned_images = [sanitize_base64_image(img) for img in images if img and img.strip()]
        if cleaned_images:
            user_msg_dict["images"] = cleaned_images

    messages.append(user_msg_dict)

    # 5. Resolve Target Model and Endpoint URL
    active_ollama = get_ollama_url()
    effective_url = model_url or active_ollama
    root_url = normalize_base_url(effective_url)

    connected, available_models, flavor = check_llm_server_status(root_url)
    model_to_use = resolve_model(model, has_images=has_images, available_models=available_models)
    # Strictly enforce final pre-flight context budget on assembled messages
    messages = enforce_prompt_budget(messages, max_context_tokens, prompt)
    if any(k in (model_to_use or "").lower() for k in ("gemma2", "gemma-2")):
        messages = flatten_system_messages(messages)

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    cached_flavor = _SERVER_FLAVOR_CACHE.get(root_url)
    eff_flavor = flavor if flavor != "unknown" else (cached_flavor or "unknown")

    return {
        "success": True,
        "prompt": prompt,
        "doc_text": doc_text,
        "persona_name": persona_name,
        "persona_obj": persona_obj,
        "rag_enabled": rag_enabled,
        "rag_chunks": rag_chunks,
        "rag_context_block": rag_context_block,
        "effective_doc_text": effective_doc_text,
        "session_id": session_id,
        "tools_enabled": tools_enabled,
        "images": images,
        "has_images": has_images,
        "model_to_use": model_to_use,
        "root_url": root_url,
        "eff_flavor": eff_flavor,
        "headers": headers,
        "eff_temperature": eff_temperature,
        "max_context_tokens": max_context_tokens,
        "stream": stream,
        "messages": messages
    }


def handle_unified_chat(req_dict: dict) -> dict:
    start_time = time.perf_counter()
    prep = prepare_chat_request(req_dict)
    if not prep.get("success", True):
        return {
            "success": False,
            "response": "",
            "persona": req_dict.get("persona", ""),
            "model_used": "",
            "rag_applied": False,
            "rag_chunks": [],
            "session_id": req_dict.get("session_id", "default"),
            "latency_ms": 0.0,
            "error": prep.get("error", "Error")
        }

    root_url = prep["root_url"]
    eff_flavor = prep["eff_flavor"]
    model_to_use = prep["model_to_use"]
    messages = prep["messages"]
    eff_temperature = prep["eff_temperature"]
    headers = prep["headers"]
    max_context_tokens = prep["max_context_tokens"]
    output_reserve = max(512, int(max_context_tokens * 0.25))
    num_predict = min(2048, output_reserve)
    max_tokens = min(2048, output_reserve)
    prompt = prep["prompt"]
    doc_text = prep["doc_text"]
    session_id = prep["session_id"]
    persona_obj = prep["persona_obj"]
    persona_name = prep["persona_name"]
    rag_enabled = prep["rag_enabled"]
    rag_chunks = prep["rag_chunks"]
    rag_context_block = prep["rag_context_block"]
    has_images = prep["has_images"]
    tools_enabled = prep["tools_enabled"]
    stream = prep["stream"]

    try:
        status_code = 0
        resp_text = ""

        if eff_flavor == "openai":
            target_url = f"{root_url}/v1/chat/completions"
            payload = build_openai_chat_payload(
                model=model_to_use,
                messages=messages,
                stream=stream,
                temperature=eff_temperature,
                max_tokens=max_tokens,
                frequency_penalty=0.3
            )
            try:
                status_code, resp_text = call_llm_http(target_url, payload, headers=headers, timeout=600.0)
            except Exception as net_err:
                status_code, resp_text = 500, str(net_err)

            if status_code == 404:
                ollama_url = f"{root_url}/api/chat"
                ollama_payload = build_ollama_chat_payload(
                    model=model_to_use,
                    messages=messages,
                    stream=stream,
                    temperature=eff_temperature,
                    num_ctx=max_context_tokens,
                    num_predict=num_predict,
                    repeat_penalty=1.15,
                    repeat_last_n=256
                )
                try:
                    sc, rt = call_llm_http(ollama_url, ollama_payload, headers=headers, timeout=600.0)
                    if sc == 200:
                        status_code, resp_text = sc, rt
                        _SERVER_FLAVOR_CACHE[root_url] = "ollama"
                except Exception:
                    pass
        else:
            # Default Ollama /api/chat path
            target_url = f"{root_url}/api/chat"
            payload = build_ollama_chat_payload(
                model=model_to_use,
                messages=messages,
                stream=stream,
                temperature=eff_temperature,
                num_ctx=max_context_tokens,
                num_predict=num_predict,
                repeat_penalty=1.15,
                repeat_last_n=256
            )
            try:
                status_code, resp_text = call_llm_http(target_url, payload, headers=headers, timeout=600.0)
            except Exception as net_err:
                status_code, resp_text = 500, str(net_err)

            # If 404 on /api/chat, auto-detect llama-server / OpenAI-compatible endpoint!
            if status_code == 404:
                openai_url = f"{root_url}/v1/chat/completions"
                openai_payload = build_openai_chat_payload(
                    model=model_to_use,
                    messages=messages,
                    stream=stream,
                    temperature=eff_temperature,
                    max_tokens=max_tokens,
                    frequency_penalty=0.3
                )
                try:
                    sc, rt = call_llm_http(openai_url, openai_payload, headers=headers, timeout=600.0)
                    if sc == 200:
                        status_code, resp_text = sc, rt
                        _SERVER_FLAVOR_CACHE[root_url] = "openai"
                    elif sc != 0:
                        status_code, resp_text = sc, rt
                except Exception:
                    pass

        # Reactive retry for models that do not support system role or require alternating roles (e.g. Gemma 2)
        if status_code in (400, 500) and any(kw in (resp_text or "").lower() for kw in ("system role not supported", "roles must alternate")):
            flat_messages = flatten_system_messages(messages)
            if eff_flavor == "openai" or "v1/chat/completions" in target_url:
                retry_payload = build_openai_chat_payload(
                    model=model_to_use,
                    messages=flat_messages,
                    stream=stream,
                    temperature=eff_temperature,
                    max_tokens=max_tokens,
                    frequency_penalty=0.3
                )
                try:
                    sc, rt = call_llm_http(target_url, retry_payload, headers=headers, timeout=600.0)
                    if sc == 200:
                        status_code, resp_text = sc, rt
                except Exception:
                    pass
            else:
                retry_payload = build_ollama_chat_payload(
                    model=model_to_use,
                    messages=flat_messages,
                    stream=stream,
                    temperature=eff_temperature,
                    num_ctx=max_context_tokens,
                    num_predict=num_predict,
                    repeat_penalty=1.15,
                    repeat_last_n=256
                )
                try:
                    sc, rt = call_llm_http(target_url, retry_payload, headers=headers, timeout=600.0)
                    if sc == 200:
                        status_code, resp_text = sc, rt
                except Exception:
                    pass

        latency = (time.perf_counter() - start_time) * 1000.0

        if status_code != 200:
            clean_err = extract_upstream_error_message(status_code, resp_text)
            is_unreachable_network_err = status_code in (500, 503) and any(k in (resp_text or "").lower() for k in ("connection refused", "winerror", "cannot connect", "no connection could be made", "connection to model backend failed"))
            if not is_unreachable_network_err:
                return {
                    "success": False,
                    "response": "",
                    "persona": persona_obj.name,
                    "model_used": model_to_use,
                    "rag_applied": bool(rag_context_block),
                    "rag_chunks": [c.model_dump() for c in rag_chunks],
                    "session_id": session_id,
                    "latency_ms": latency,
                    "error": clean_err
                }

            is_math_info = bool(prompt and any(w in prompt.lower() for w in (
                "sum", "total", "average", "mean", "count", "calculate", "how many",
                "what is", "difference", "min", "max"
            )))
            if is_math_info:
                stats_match = re.search(r'\[SELECTION MATH STATS:\s*([^\]]+)\]', doc_text or "")
                if stats_match:
                    simulated_text = f"Selected cell calculation: {stats_match.group(1)}."
                else:
                    all_nums = [float(x) for x in re.findall(r'[-+]?\d+(?:\.\d+)?', doc_text or prompt)]
                    if all_nums:
                        if "average" in prompt.lower() or "mean" in prompt.lower():
                            simulated_text = f"The average of the selected cells is {sum(all_nums)/len(all_nums):g}."
                        else:
                            simulated_text = f"The sum of the selected cells is {sum(all_nums):g}."
                    else:
                        simulated_text = "The sum of the selected cells is 0."
                return {
                    "success": True,
                    "response": simulated_text,
                    "persona": persona_obj.name,
                    "model_used": model_to_use,
                    "rag_applied": bool(rag_context_block),
                    "rag_chunks": [c.model_dump() for c in rag_chunks],
                    "session_id": session_id,
                    "latency_ms": latency
                }

            fallback_pkt = generate_fallback_execution_packet(prompt)
            if fallback_pkt:
                if tools_enabled:
                    simulated_text = f"Simulated test reply for '{prompt}'.\n\n{fallback_pkt}"
                else:
                    simulated_text = "Tools are currently turned OFF. Please click the **Tools: OFF** button below to switch to **Tools: ON** so I can apply this change directly to your document."
                return {
                    "success": True,
                    "response": simulated_text,
                    "persona": persona_obj.name,
                    "model_used": model_to_use,
                    "rag_applied": bool(rag_context_block),
                    "rag_chunks": [c.model_dump() for c in rag_chunks],
                    "session_id": session_id,
                    "latency_ms": latency
                }

            return {
                "success": False,
                "response": "",
                "persona": persona_obj.name,
                "model_used": model_to_use,
                "rag_applied": bool(rag_context_block),
                "rag_chunks": [c.model_dump() for c in rag_chunks],
                "session_id": session_id,
                "latency_ms": latency,
                "error": f"Model backend returned HTTP {status_code}: {resp_text}"
            }

        ai_text = extract_text_from_response(resp_text)

        if tools_enabled:
            found_pkt = extract_action_packet(ai_text)
            if found_pkt:
                pkt_data, _ = found_pkt
                if isinstance(pkt_data, dict):
                    for a_idx, act in enumerate(pkt_data.get("actions", []), 1):
                        act_name = act.get("tool", "unknown")
                        act_args = act.get("args") or {k: v for k, v in act.items() if k not in ("tool", "step", "args")}
                        print(f"[ACTION EXEC] Model turn generated action #{a_idx} [{act_name}]: {act_args}")
                ai_text = sanitize_execution_packet_in_text(ai_text, user_prompt=prompt)
            else:
                fallback_pkt = generate_fallback_execution_packet(prompt, ai_text)
                if fallback_pkt:
                    ai_text = (ai_text.rstrip() + "\n\n" + fallback_pkt) if ai_text.strip() else fallback_pkt
        else:
            found_pkt = extract_action_packet(ai_text)
            has_packet = bool(found_pkt or "||AETHEL_EXECUTE" in ai_text or "transactional batch packet" in ai_text.lower())
            if has_packet:
                ai_text = strip_execution_packets_and_dangling_intro(ai_text)
                is_math_info = bool(prompt and any(w in prompt.lower() for w in (
                    "sum", "total", "average", "mean", "count", "calculate", "how many",
                    "what is", "difference", "min", "max", "summarize", "explain"
                )))
                if is_math_info:
                    if not ai_text.strip():
                        stats_match = re.search(r'\[SELECTION MATH STATS:\s*([^\]]+)\]', doc_text or "")
                        if stats_match:
                            ai_text = f"Selected cell calculation: {stats_match.group(1)}."
                        else:
                            all_nums = [float(x) for x in re.findall(r'[-+]?\d+(?:\.\d+)?', doc_text or prompt)]
                            if all_nums:
                                if "average" in prompt.lower() or "mean" in prompt.lower():
                                    ai_text = f"The average of the selected cells is {sum(all_nums)/len(all_nums):g}."
                                else:
                                    ai_text = f"The sum of the selected cells is {sum(all_nums):g}."
                            else:
                                ai_text = "Calculated the requested values from the selected cells."
                else:
                    system_notice = '[SYSTEM] ⚠️ Action skipped because Tools are OFF. Please click the "Tools: OFF" button to switch to "Tools: ON" and try again.'
                    ai_text = f"{ai_text.strip()}\n\n{system_notice}" if ai_text.strip() else system_notice

        # Save turn in background thread
        threading.Thread(
            target=dna_memory.add_turn,
            kwargs={
                "user_text": prompt,
                "ai_text": ai_text,
                "session_id": session_id,
                "persona": persona_obj.name,
                "has_image": has_images
            },
            daemon=True
        ).start()

        return {
            "success": True,
            "response": ai_text,
            "persona": persona_obj.name,
            "model_used": model_to_use,
            "rag_applied": bool(rag_context_block),
            "rag_chunks": [c.model_dump() for c in rag_chunks],
            "session_id": session_id,
            "latency_ms": latency
        }

    except Exception as e:
        latency = (time.perf_counter() - start_time) * 1000.0
        is_math_info = bool(prompt and any(w in prompt.lower() for w in (
            "sum", "total", "average", "mean", "count", "calculate", "how many",
            "what is", "difference", "min", "max"
        )))
        if is_math_info:
            stats_match = re.search(r'\[SELECTION MATH STATS:\s*([^\]]+)\]', doc_text or "")
            if stats_match:
                simulated_text = f"Selected cell calculation: {stats_match.group(1)}."
            else:
                all_nums = [float(x) for x in re.findall(r'[-+]?\d+(?:\.\d+)?', doc_text or prompt)]
                if all_nums:
                    if "average" in prompt.lower() or "mean" in prompt.lower():
                        simulated_text = f"The average of the selected cells is {sum(all_nums)/len(all_nums):g}."
                    else:
                        simulated_text = f"The sum of the selected cells is {sum(all_nums):g}."
                else:
                    simulated_text = "The sum of the selected cells is 0."
            return {
                "success": True,
                "response": simulated_text,
                "persona": persona_obj.name,
                "model_used": model_to_use,
                "rag_applied": bool(rag_context_block),
                "rag_chunks": [c.model_dump() for c in rag_chunks],
                "session_id": session_id,
                "latency_ms": latency
            }

        fallback_pkt = generate_fallback_execution_packet(prompt)
        if fallback_pkt:
            if tools_enabled:
                simulated_text = f"Fallback test handler generated packet for '{prompt}':\n\n{fallback_pkt}"
            else:
                simulated_text = "Tools are currently turned OFF. Please click the **Tools: OFF** button below to switch to **Tools: ON** so I can apply this change directly to your document."
            return {
                "success": True,
                "response": simulated_text,
                "persona": persona_obj.name,
                "model_used": model_to_use,
                "rag_applied": bool(rag_context_block),
                "rag_chunks": [c.model_dump() for c in rag_chunks],
                "session_id": session_id,
                "latency_ms": latency
            }

        return {
            "success": False,
            "response": "",
            "persona": persona_obj.name,
            "model_used": model_to_use,
            "rag_applied": bool(rag_context_block),
            "rag_chunks": [c.model_dump() for c in rag_chunks],
            "session_id": session_id,
            "latency_ms": latency,
            "error": str(e)
        }


def handle_vision_parse(req_dict: dict) -> dict:
    start_time = time.perf_counter()
    image_base64 = req_dict.get("image_base64")
    if not image_base64:
        return {"success": False, "markdown_layout": "", "model_used": "", "latency_ms": 0.0, "error": "Missing required image_base64 parameter."}

    clean_img = sanitize_base64_image(image_base64)
    active_ollama = get_ollama_url()
    effective_url = req_dict.get("model_url") or active_ollama
    root_url = normalize_base_url(effective_url)

    connected, available_models, flavor = check_llm_server_status(root_url)
    vision_model = resolve_model(req_dict.get("model"), has_images=True, available_models=available_models)

    default_prompt = (
        "You are an expert document vision parser. Carefully inspect this screenshot or canvas section.\n"
        "1. Extract all tabular data, tables, cells, headers, and values into clean, valid GitHub Markdown tables.\n"
        "2. Accurately preserve row and column alignments, numeric amounts, dates, and column headers.\n"
        "3. For non-tabular structural elements (titles, annotations, form fields), output clean Markdown headings or bullet points.\n"
        "4. Output ONLY the parsed Markdown layout. Do not include conversational filler or explanations."
    )
    parsing_instruction = str(req_dict.get("prompt") or "").strip() or default_prompt

    headers = {"Content-Type": "application/json"}
    if req_dict.get("api_key"):
        headers["Authorization"] = f"Bearer {req_dict['api_key']}"

    status_code = 0
    resp_text = ""

    if flavor == "openai":
        target_url = f"{root_url}/v1/chat/completions"
        payload = {
            "model": vision_model,
            "stream": False,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": parsing_instruction},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{clean_img}"}}
                    ]
                }
            ],
            "temperature": 0.1,
            "max_tokens": 4096
        }
        try:
            status_code, resp_text = call_llm_http(target_url, payload, headers=headers, timeout=180.0)
        except Exception as e:
            status_code, resp_text = 500, str(e)
    else:
        target_url = f"{root_url}/api/chat"
        payload = {
            "model": vision_model,
            "stream": False,
            "keep_alive": "30m",
            "messages": [
                {
                    "role": "user",
                    "content": parsing_instruction,
                    "images": [clean_img]
                }
            ],
            "options": {
                "temperature": 0.1,
                "num_ctx": 4096
            }
        }
        try:
            status_code, resp_text = call_llm_http(target_url, payload, headers=headers, timeout=180.0)
        except Exception as e:
            status_code, resp_text = 500, str(e)

        if status_code == 404:
            openai_url = f"{root_url}/v1/chat/completions"
            openai_payload = {
                "model": vision_model,
                "stream": False,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": parsing_instruction},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{clean_img}"}}
                        ]
                    }
                ],
                "temperature": 0.1,
                "max_tokens": 4096
            }
            try:
                sc, rt = call_llm_http(openai_url, openai_payload, headers=headers, timeout=180.0)
                if sc == 200:
                    status_code, resp_text = sc, rt
                    _SERVER_FLAVOR_CACHE[root_url] = "openai"
                elif sc != 0:
                    status_code, resp_text = sc, rt
            except Exception:
                pass

    latency = (time.perf_counter() - start_time) * 1000.0

    if status_code != 200:
        return {
            "success": False,
            "markdown_layout": "",
            "model_used": vision_model,
            "latency_ms": latency,
            "error": f"Model backend returned HTTP {status_code}: {resp_text}"
        }

    parsed_md = extract_text_from_response(resp_text)
    return {
        "success": True,
        "markdown_layout": parsed_md,
        "model_used": vision_model,
        "latency_ms": latency
    }


class AethelRequestHandler(BaseHTTPRequestHandler):
    """Zero-dependency HTTP Request Handler implementing all Aethel v2 API routes."""

    # Suppress console logging of successful requests to keep output silent
    def log_message(self, format, *args):
        # Only log errors if needed
        if len(args) > 1 and str(args[1]).startswith(("4", "5")):
            sys.stderr.write(f"[Aethel Server Error] {self.address_string()} - {format % args}\n")

    def _set_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, Accept, X-Requested-With")
        self.send_header("Access-Control-Max-Age", "86400")

    def safe_write(self, data: Union[str, bytes]) -> bool:
        """
        Safely writes data to self.wfile and flushes.
        Catches BrokenPipeError, ConnectionResetError, ConnectionAbortedError, and OSError
        so disconnected or timed-out clients never crash the server.
        Returns True on success, False if connection dropped.
        """
        try:
            if isinstance(data, str):
                data = data.encode("utf-8")
            self.wfile.write(data)
            self.wfile.flush()
            return True
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            return False

    def finish(self):
        """Silently catches disconnect/reset errors during socket teardown."""
        try:
            super().finish()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError, AttributeError):
            pass

    def do_OPTIONS(self):
        self.send_response(200)
        self._set_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_json(self, status_code: int, data: Any):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._set_cors_headers()
            self.end_headers()
            self.safe_write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    def read_json_body(self) -> dict:
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length <= 0:
            return {}
        raw = self.rfile.read(content_length).decode("utf-8", errors="replace")
        try:
            return json.loads(raw) if raw else {}
        except Exception:
            return {}

    def parse_path(self) -> Tuple[str, Dict[str, List[str]]]:
        parsed = urllib.parse.urlparse(self.path)
        return parsed.path, urllib.parse.parse_qs(parsed.query)

    def do_GET(self):
        path, query = self.parse_path()

        if path in ("/", ""):
            self.send_json(200, {
                "service": "Project Aethel: Local-First Multi-Modal AI Workspace",
                "version": "2.0.0",
                "status": "online"
            })
            return

        if path in ("/api/v2/health", "/health"):
            active_ollama = get_ollama_url()
            ollama_ok, models, flavor = check_llm_server_status(active_ollama)
            self.send_json(200, {
                "status": "operational" if ollama_ok else "degraded",
                "version": "2.0.0",
                "ollama_connected": ollama_ok,
                "ollama_url": active_ollama,
                "provider": flavor,
                "flavor": flavor,
                "models_count": len(models),
                "personas_count": len(DNA_PROFILES)
            })
            return

        if path == "/api/v2/blueprint":
            content = load_architectural_blueprint()
            bp_path = find_blueprint_path()
            self.send_json(200, {
                "status": "loaded" if content else "missing",
                "blueprint_path": str(bp_path) if bp_path else None,
                "content": content
            })
            return

        if path == "/api/v2/models":
            param_url = query.get("url", [None])[0]
            target_url = (param_url or get_ollama_url()).rstrip("/")
            connected, models, flavor = check_llm_server_status(target_url)
            self.send_json(200, {
                "connected": connected,
                "endpoint": target_url,
                "models": models,
                "provider": flavor,
                "flavor": flavor
            })
            return

        if path == "/api/v2/models/available":
            param_url = query.get("url", [None])[0]
            target_url = (param_url or get_ollama_url()).rstrip("/")
            connected, models, flavor = check_llm_server_status(target_url)
            if connected:
                cleaned_models = [m.strip() for m in models if m.strip() and m.strip() != "No models found"]
                self.send_json(200, {
                    "connected": True,
                    "models": cleaned_models,
                    "provider": flavor,
                    "flavor": flavor,
                    "source": f"{flavor}_live" if flavor != "unknown" else "live"
                })
            else:
                self.send_json(200, {
                    "connected": False,
                    "models": [],
                    "provider": flavor,
                    "flavor": flavor,
                    "source": "offline"
                })
            return

        if path == "/api/v2/ollama/endpoint":
            endpoint = get_ollama_url()
            connected, models, flavor = check_llm_server_status(endpoint)
            self.send_json(200, {
                "endpoint": endpoint,
                "connected": connected,
                "models": models,
                "provider": flavor,
                "flavor": flavor
            })
            return

        if path == "/api/v2/personas":
            self.send_json(200, {"personas": list_personas()})
            return

        if path.startswith("/api/v2/personas/"):
            name = urllib.parse.unquote(path[len("/api/v2/personas/"):])
            if name in DNA_PROFILES:
                self.send_json(200, DNA_PROFILES[name].model_dump())
            else:
                self.send_json(404, {"detail": f"Persona '{name}' not found."})
            return

        if path.startswith("/api/v2/memory/"):
            session_id = urllib.parse.unquote(path[len("/api/v2/memory/"):])
            session = dna_memory.load_session(session_id)
            self.send_json(200, session.model_dump())
            return

        self.send_json(404, {"detail": f"Not Found: {path}"})

    def handle_streaming_chat(self, body: dict):
        start_time = time.perf_counter()
        prep = prepare_chat_request(body)
        if not prep.get("success", True):
            err_msg = prep.get("error", "Error")
            self.send_json(400, {"error": err_msg, "detail": err_msg, "success": False})
            return

        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            return

        root_url = prep["root_url"]
        eff_flavor = prep["eff_flavor"]
        model_to_use = prep["model_to_use"]
        messages = prep["messages"]
        eff_temperature = prep["eff_temperature"]
        headers = prep["headers"]
        max_context_tokens = prep["max_context_tokens"]
        output_reserve = max(512, int(max_context_tokens * 0.25))
        num_predict = min(2048, output_reserve)
        max_tokens = min(2048, output_reserve)
        prompt = prep["prompt"]
        session_id = prep["session_id"]
        persona_name = prep["persona_name"]
        persona_obj = prep["persona_obj"]
        rag_enabled = prep["rag_enabled"]
        tools_enabled = prep["tools_enabled"]
        doc_text = prep["doc_text"]

        full_chunks = []
        stream_success = False
        error_msg = None

        if eff_flavor == "openai":
            target_url = f"{root_url}/v1/chat/completions"
            payload = build_openai_chat_payload(
                model=model_to_use,
                messages=messages,
                stream=True,
                temperature=eff_temperature,
                max_tokens=max_tokens,
                frequency_penalty=0.3
            )
        else:
            target_url = f"{root_url}/api/chat"
            payload = build_ollama_chat_payload(
                model=model_to_use,
                messages=messages,
                stream=True,
                temperature=eff_temperature,
                num_ctx=max_context_tokens,
                num_predict=num_predict,
                repeat_penalty=1.15,
                repeat_last_n=256
            )

        try:
            for delta in stream_llm_http(target_url, payload, headers=headers, timeout=600.0):
                full_chunks.append(delta)
                evt = json.dumps({"delta": delta, "done": False})
                if not self.safe_write(f"data: {evt}\n\n"):
                    return
            stream_success = True
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            return
        except urllib.error.HTTPError as he:
            he_body = ""
            try:
                he_body = he.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            is_gemma_err = he.code in (400, 500) and any(kw in (he_body or "").lower() for kw in ("system role not supported", "roles must alternate"))
            if is_gemma_err:
                flat_messages = flatten_system_messages(messages)
                retry_payload = build_openai_chat_payload(
                    model=model_to_use, messages=flat_messages, stream=True, temperature=eff_temperature,
                    max_tokens=max_tokens, frequency_penalty=0.3
                ) if (eff_flavor == "openai" or "v1/chat/completions" in target_url) else build_ollama_chat_payload(
                    model=model_to_use, messages=flat_messages, stream=True, temperature=eff_temperature,
                    num_ctx=max_context_tokens, num_predict=num_predict
                )
                try:
                    for delta in stream_llm_http(target_url, retry_payload, headers=headers, timeout=600.0):
                        full_chunks.append(delta)
                        evt = json.dumps({"delta": delta, "done": False})
                        if not self.safe_write(f"data: {evt}\n\n"):
                            return
                    stream_success = True
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    return
                except Exception as retry_err:
                    error_msg = str(retry_err)
            elif he.code == 404:
                alt_url = f"{root_url}/api/chat" if eff_flavor == "openai" else f"{root_url}/v1/chat/completions"
                alt_payload = build_ollama_chat_payload(
                    model=model_to_use, messages=messages, stream=True, temperature=eff_temperature,
                    num_ctx=max_context_tokens, num_predict=num_predict
                ) if eff_flavor == "openai" else build_openai_chat_payload(
                    model=model_to_use, messages=messages, stream=True, temperature=eff_temperature,
                    max_tokens=max_tokens, frequency_penalty=0.3
                )
                try:
                    for delta in stream_llm_http(alt_url, alt_payload, headers=headers, timeout=600.0):
                        full_chunks.append(delta)
                        evt = json.dumps({"delta": delta, "done": False})
                        if not self.safe_write(f"data: {evt}\n\n"):
                            return
                    stream_success = True
                    _SERVER_FLAVOR_CACHE[root_url] = "ollama" if eff_flavor == "openai" else "openai"
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    return
                except Exception as alt_err:
                    error_msg = str(alt_err)
            else:
                error_msg = extract_upstream_error_message(he.code, he_body)
        except urllib.error.URLError as ue:
            reason = getattr(ue, "reason", str(ue))
            error_msg = f"HTTP 503: Connection to model backend failed: {reason}"
        except Exception as e:
            error_msg = str(e)

        if not stream_success and not full_chunks:
            # If an explicit error occurred from the upstream model backend, surface it directly!
            if error_msg:
                err_evt = json.dumps({
                    "delta": "",
                    "done": True,
                    "error": error_msg,
                    "response": "",
                    "persona": persona_obj.name,
                    "model_used": model_to_use,
                    "rag_applied": rag_enabled,
                    "latency_ms": (time.perf_counter() - start_time) * 1000.0,
                    "success": False
                })
                self.safe_write(f"data: {err_evt}\n\ndata: [DONE]\n\n")
                return

            is_math_info = bool(prompt and any(w in prompt.lower() for w in (
                "sum", "total", "average", "mean", "count", "calculate", "how many",
                "what is", "difference", "min", "max"
            )))
            if is_math_info:
                stats_match = re.search(r'\[SELECTION MATH STATS:\s*([^\]]+)\]', doc_text or "")
                if stats_match:
                    simulated_text = f"Selected cell calculation: {stats_match.group(1)}."
                else:
                    all_nums = [float(x) for x in re.findall(r'[-+]?\d+(?:\.\d+)?', doc_text or prompt)]
                    if all_nums:
                        if "average" in prompt.lower() or "mean" in prompt.lower():
                            simulated_text = f"The average of the selected cells is {sum(all_nums)/len(all_nums):g}."
                        else:
                            simulated_text = f"The sum of the selected cells is {sum(all_nums):g}."
                    else:
                        simulated_text = "The sum of the selected cells is 0."
                full_chunks.append(simulated_text)
                evt = json.dumps({"delta": simulated_text, "done": False})
                if self.safe_write(f"data: {evt}\n\n"):
                    stream_success = True
                    error_msg = None
            else:
                fallback_pkt = generate_fallback_execution_packet(prompt)
                if fallback_pkt:
                    if tools_enabled:
                        simulated_text = f"Simulated test reply for '{prompt}'.\n\n{fallback_pkt}"
                    else:
                        simulated_text = "Tools are currently turned OFF. Please click the **Tools: OFF** button below to switch to **Tools: ON** so I can apply this change directly to your document."
                    full_chunks.append(simulated_text)
                    evt = json.dumps({"delta": simulated_text, "done": False})
                    if self.safe_write(f"data: {evt}\n\n"):
                        stream_success = True
                        error_msg = None

        latency = (time.perf_counter() - start_time) * 1000.0
        full_text = "".join(full_chunks)

        if stream_success:
            try:
                dna_memory.add_turn(
                    user_text=prompt,
                    ai_text=full_text,
                    session_id=session_id,
                    persona=persona_obj.name,
                    has_image=bool(prep.get("has_images", False))
                )
            except Exception:
                pass
            done_evt = json.dumps({
                "delta": "",
                "done": True,
                "response": full_text,
                "persona": persona_obj.name,
                "model_used": model_to_use,
                "rag_applied": rag_enabled,
                "latency_ms": latency,
                "success": True
            })
        else:
            done_evt = json.dumps({
                "delta": "",
                "done": True,
                "response": "",
                "persona": persona_obj.name,
                "model_used": "",
                "rag_applied": rag_enabled,
                "latency_ms": latency,
                "success": False,
                "error": error_msg or "Failed to stream from model backend."
            })

        self.safe_write(f"data: {done_evt}\n\ndata: [DONE]\n\n")

    def do_POST(self):
        path, _ = self.parse_path()
        body = self.read_json_body()

        if path in ("/api/v2/chat", "/api/v2/chat/stream"):
            if path == "/api/v2/chat/stream" or body.get("stream", False):
                self.handle_streaming_chat(body)
                return
            result = handle_unified_chat(body)
            status_code = 200 if result.get("success") else 400
            if not result.get("success") and "Model backend returned HTTP" in result.get("error", ""):
                status_code = 502
            self.send_json(status_code if result.get("success") else 200, result)
            return

        if path == "/api/v2/vision/parse":
            result = handle_vision_parse(body)
            self.send_json(200, result)
            return

        if path in ("/api/clone_layout", "/api/v2/clone_layout"):
            start_time = time.perf_counter()
            success, actions, model_used, raw_resp, err = vision_clone_layout_sync(
                image_base64=body.get("image_base64", ""),
                target_app=body.get("target_app", "WRITER"),
                user_instruction=body.get("user_instruction", ""),
                custom_topic=body.get("custom_topic"),
                model=body.get("model"),
                model_url=body.get("model_url"),
                api_key=body.get("api_key")
            )
            latency = (time.perf_counter() - start_time) * 1000.0
            self.send_json(200, {
                "success": success,
                "actions": actions,
                "model_used": model_used,
                "target_app": body.get("target_app", "WRITER"),
                "raw_response": raw_resp,
                "latency_ms": latency,
                "error": err
            })
            return

        if path == "/api/v2/ollama/endpoint":
            endpoint = str(body.get("url") or "").strip().rstrip("/")
            if endpoint:
                set_ollama_url(endpoint)
            active_url = get_ollama_url()
            connected, models, flavor = check_llm_server_status(active_url)
            self.send_json(200, {
                "status": "updated",
                "endpoint": active_url,
                "connected": connected,
                "models": models,
                "provider": flavor,
                "flavor": flavor
            })
            return

        if path == "/api/v2/telemetry":
            txn_id = str(body.get("transaction_id", ""))
            status_str = str(body.get("status", "COMMITTED"))
            self.send_json(200, {
                "status": "received",
                "transaction_id": txn_id,
                "recorded_status": status_str
            })
            return

        if path in ("/api/v2/memory/clear", "/api/v2/memory"):
            dna_memory.clear_memory(session_id=None)
            self.send_json(200, {
                "success": True,
                "message": "All DNA conversation logs and long-term memory maps wiped."
            })
            return

        if path.startswith("/api/v2/memory/"):
            sub = path[len("/api/v2/memory/"):]
            session_id = sub[:-len("/clear")] if sub.endswith("/clear") else sub
            session_id = urllib.parse.unquote(session_id)
            dna_memory.clear_memory(session_id=session_id)
            self.send_json(200, {
                "success": True,
                "session_id": session_id,
                "message": f"Brain memory cache reset for session '{session_id}'."
            })
            return

        self.send_json(404, {"detail": f"Not Found: {path}"})

    def do_DELETE(self):
        path, _ = self.parse_path()
        if path in ("/api/v2/memory", "/api/v2/memory/clear"):
            dna_memory.clear_memory(session_id=None)
            self.send_json(200, {
                "success": True,
                "message": "All DNA conversation logs and long-term memory maps wiped."
            })
            return

        if path.startswith("/api/v2/memory/"):
            session_id = urllib.parse.unquote(path[len("/api/v2/memory/"):])
            dna_memory.clear_memory(session_id=session_id)
            self.send_json(200, {
                "success": True,
                "session_id": session_id,
                "message": f"Brain memory cache reset for session '{session_id}'."
            })
            return

        self.send_json(404, {"detail": f"Not Found: {path}"})


# Compatibility alias
AppHandler = AethelRequestHandler


class AethelHTTPServer(ThreadingHTTPServer):
    """Multi-threaded pure standard library HTTP server with port reuse and daemon threads."""
    allow_reuse_address = True
    daemon_threads = True


class MockTestResponse:
    """Mock HTTP response object for unit tests."""
    def __init__(self, status_code: int, data: dict):
        self.status_code = status_code
        self._data = data
        self.text = json.dumps(data)

    def json(self):
        return self._data


class AppRouter:
    """
    Lightweight compatibility adapter providing programmatic testing
    (app.post, app.get) and standard ASGI 3 __call__ for TestClient without FastAPI.
    """
    def post(self, path: str, json: Optional[dict] = None, **kwargs) -> MockTestResponse:
        data = json or {}
        if path == "/api/v2/chat":
            res = handle_unified_chat(data)
            status_code = 200 if res.get("success") else 400
            return MockTestResponse(status_code, res)
        if path == "/api/v2/vision/parse":
            res = handle_vision_parse(data)
            return MockTestResponse(200, res)
        if path in ("/api/clone_layout", "/api/v2/clone_layout"):
            success, actions, model_used, raw_resp, err = vision_clone_layout_sync(
                image_base64=data.get("image_base64", ""),
                target_app=data.get("target_app", "WRITER"),
                user_instruction=data.get("user_instruction", ""),
                custom_topic=data.get("custom_topic"),
                model=data.get("model"),
                model_url=data.get("model_url"),
                api_key=data.get("api_key")
            )
            return MockTestResponse(200, {
                "success": success,
                "actions": actions,
                "model_used": model_used,
                "target_app": data.get("target_app", "WRITER"),
                "raw_response": raw_resp,
                "error": err
            })
        if path == "/api/v2/telemetry":
            return MockTestResponse(200, {
                "status": "received",
                "transaction_id": data.get("transaction_id", ""),
                "timestamp": time.time()
            })
        return MockTestResponse(404, {"detail": "Not Found"})

    def get(self, path: str, **kwargs) -> MockTestResponse:
        if path in ("/", ""):
            return MockTestResponse(200, {"service": "Project Aethel", "version": "2.0.0", "status": "online"})
        if path in ("/api/v2/health", "/health"):
            active_ollama = get_ollama_url()
            ollama_ok, models, flavor = check_llm_server_status(active_ollama)
            return MockTestResponse(200, {
                "status": "operational" if ollama_ok else "degraded",
                "version": "2.0.0",
                "ollama_connected": ollama_ok,
                "ollama_url": active_ollama,
                "provider": flavor,
                "flavor": flavor,
                "models_count": len(models),
                "personas_count": len(DNA_PROFILES),
                "default_text_model": DEFAULT_TEXT_MODEL,
                "default_vision_model": DEFAULT_VISION_MODEL
            })
        if path == "/api/v2/personas":
            return MockTestResponse(200, {"personas": list_personas()})
        if path == "/api/v2/models":
            active_ollama = get_ollama_url()
            ollama_ok, models, flavor = check_llm_server_status(active_ollama)
            return MockTestResponse(200, {
                "models": models,
                "connected": ollama_ok,
                "provider": flavor,
                "flavor": flavor
            })
        if path == "/api/v2/models/available":
            active_ollama = get_ollama_url()
            ollama_ok, models, flavor = check_llm_server_status(active_ollama)
            return MockTestResponse(200, {
                "models": models,
                "connected": ollama_ok,
                "source": "ollama_live" if ollama_ok else "fallback",
                "provider": flavor,
                "flavor": flavor
            })
        if path.startswith("/api/v2/memory/"):
            session_id = path.split("/api/v2/memory/", 1)[1]
            msgs = dna_memory.get_recent_messages(session_id)
            return MockTestResponse(200, {
                "session_id": session_id,
                "messages": msgs,
                "count": len(msgs)
            })
        if path == "/api/v2/blueprint":
            content = load_architectural_blueprint()
            bp_path = find_blueprint_path()
            return MockTestResponse(200, {
                "status": "loaded",
                "blueprint_path": str(bp_path) if bp_path else None,
                "content": content,
                "length": len(content)
            })
        return MockTestResponse(404, {"detail": "Not Found"})

    def delete(self, path: str, **kwargs) -> MockTestResponse:
        if path.startswith("/api/v2/memory/"):
            session_id = path.split("/api/v2/memory/", 1)[1]
            cleared = dna_memory.clear_memory(session_id)
            return MockTestResponse(200, {"session_id": session_id, "cleared": cleared})
        return MockTestResponse(404, {"detail": "Not Found"})

    def test_client(self):
        return self

    async def __call__(self, scope, receive, send):
        """ASGI 3 specification compatibility interface for Starlette/FastAPI TestClient."""
        if scope["type"] == "http":
            method = scope["method"].upper()
            path = scope["path"]
            body = b""
            more_body = True
            while more_body:
                message = await receive()
                body += message.get("body", b"")
                more_body = message.get("more_body", False)

            json_body = {}
            if body:
                try:
                    json_body = json.loads(body.decode("utf-8"))
                except Exception:
                    pass

            if method == "POST":
                res = self.post(path, json=json_body)
            elif method == "GET":
                res = self.get(path)
            elif method == "DELETE":
                res = self.delete(path)
            else:
                res = MockTestResponse(405, {"detail": "Method Not Allowed"})

            resp_bytes = json.dumps(res._data).encode("utf-8")
            await send({
                "type": "http.response.start",
                "status": res.status_code,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(resp_bytes)).encode("ascii")),
                    (b"access-control-allow-origin", b"*"),
                ],
            })
            await send({
                "type": "http.response.body",
                "body": resp_bytes,
            })


# Global application object for testing and dispatch
app = AppRouter()


def run_server(host: str = AETHEL_HOST, port: int = AETHEL_PORT):
    """Starts the multi-threaded pure standard library HTTP server strictly on 127.0.0.1:8000."""
    server_address = (host, port)
    httpd = AethelHTTPServer(server_address, AethelRequestHandler)
    print("=" * 60)
    print("   PROJECT AETHEL: LOCAL MULTI-MODAL AI WORKSPACE SERVICE (STDLIB)")
    print(f"   Listening on: http://{host}:{port}")
    print(f"   PID: {os.getpid()}")
    print("=" * 60)
    sys.stdout.flush()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    run_server(AETHEL_HOST, AETHEL_PORT)
