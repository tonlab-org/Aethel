"""
Aethel Client Bridge (Light-Client Python Integration).
Safely connects LibreOffice UNO extensions, desktop UI panels, and python scripts
to the asynchronous Aethel local HTTP daemon service.

Engineered with zero external dependency requirements (utilizes standard library urllib)
while seamlessly adapting to requests/httpx if present.
"""

import os
import time
import re
import json
import base64
import threading
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple, Callable
import urllib.request
import urllib.error


DEFAULT_SERVER_URL = "http://127.0.0.1:8000"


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
        if any(str(k or "").startswith(("header", "footer")) for k in all_keys):
            norm_a["tool"] = "writer_configure_page_header_footer"
        else:
            norm_a["tool"] = "document_configure_page_setup"
    elif tool_name in ("calc_set_cell_value", "set_cell_value", "calc_set_value", "calc_set_cell"):
        norm_a["tool"] = "calc_set_cell_value"
        args_obj = norm_a.get("args") if isinstance(norm_a.get("args"), dict) else norm_a
        c_ref = str(args_obj.get("cell_reference") or args_obj.get("cell_range") or args_obj.get("cell") or args_obj.get("target_cell") or args_obj.get("address") or "").strip()
        if c_ref:
            args_obj["cell_reference"] = c_ref
    elif tool_name in ("writer_insert_text", "insert_text", "writer_add_text", "writer_write_text"):
        norm_a["tool"] = "writer_insert_text"
    elif tool_name in ("calc_page_setup", "set_page_orientation", "set_print_margins", "document_page_setup", "configure_page_setup"):
        norm_a["tool"] = "document_configure_page_setup"
    elif tool_name in (
        "calc_format_cell_color", "calc_set_cell_color", "calc_format_cell",
        "format_cell_color", "calc_format_color", "calc_format_cells",
        "calc_format_range", "format_cells", "calc_set_color",
        "style_cells", "calc_style_cells", "calc_color_cells",
        "set_cell_color"
    ):
        norm_a["tool"] = "calc_format_cell_color"
        args_obj = norm_a.get("args") if isinstance(norm_a.get("args"), dict) else norm_a
        c_addr = str(args_obj.get("cell_range") or args_obj.get("cell_address") or args_obj.get("range") or "").strip()
        if c_addr:
            args_obj["cell_range"] = c_addr
            args_obj["cell_address"] = c_addr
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
        k in p_lower for k in ("save", "export", ".docx", ".pdf", ".xlsx", "word document")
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


def compress_tool_prose(prose: str, actions: list, user_prompt: str = "") -> str:
    """
    Compresses assistant text to the first non-empty summary sentence or default summary.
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
    # Strip broken numbered list items and markdown headers
    cleaned = re.sub(r"(?im)^\s*(?:\d+[\.\)]|\*|-|\+|#{1,6})\s*.*:?\s*$", "", cleaned)
    cleaned = re.sub(r"(?im)^\s*#{1,6}\s+.*$", "", cleaned)

    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    first_sentence = ""
    for line in lines:
        line_clean = line.strip()
        if re.search(r'(?i)(?:following|packet|execute|aethel_execute|here\s+is|step\s+\d+|use\s+the)\b', line_clean):
            continue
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

    return "Executing requested document actions."


@dataclass
class BridgeResponse:
    success: bool
    text: str = ""
    error: str = ""
    persona: str = "Default Assistant"
    model_used: str = ""
    rag_applied: bool = False
    rag_chunks: List[Dict[str, Any]] = field(default_factory=list)
    session_id: str = "default"
    latency_ms: float = 0.0
    execution_packet: Optional[Dict[str, Any]] = None
    telemetry: Optional[Dict[str, Any]] = None
    user_prompt: str = ""

    # Backwards compatibility properties for legacy LibreThinker Panel1 references
    @property
    def answer(self) -> str:
        return self.text

    @property
    def message(self) -> str:
        return self.error

    @property
    def label(self) -> str:
        if not self.success:
            return f"Error: {self.error[:60]}"
        rag_info = " [RAG Active]" if self.rag_applied else ""
        return f"Completed in {self.latency_ms:.0f}ms ({self.persona}){rag_info}"


@dataclass
class VisionResponse:
    success: bool
    markdown_layout: str = ""
    error: str = ""
    model_used: str = ""
    latency_ms: float = 0.0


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


FRIENDLY_VISION_ERROR = (
    "Vision failed: the active model does not support images "
    "(or llama-server was started without --mmproj). "
    "Please switch to a Vision model like qwen3-vl or qwen2.5-vl."
)


def probe_local_llm_servers() -> Optional[Tuple[str, List[str], str]]:
    """
    Probes local servers: http://127.0.0.1:11434 (Ollama) and http://127.0.0.1:8080 (llama-server).
    Returns (url, models_list, provider) if one responds, or None.
    """
    targets = [
        ("http://127.0.0.1:11434", "ollama"),
        ("http://127.0.0.1:8080", "openai")
    ]
    for url, prov in targets:
        # 1. Try /api/tags (Ollama)
        try:
            req = urllib.request.Request(f"{url}/api/tags", headers={"Accept": "application/json"}, method="GET")
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                    models = []
                    for m in data.get("models", []):
                        m_name = m.get("name", "").strip() if isinstance(m, dict) else str(m).strip()
                        if m_name and m_name not in models:
                            models.append(m_name)
                    if models:
                        return url, models, "ollama"
        except Exception:
            pass

        # 2. Try /v1/models (llama-server / OpenAI)
        try:
            req = urllib.request.Request(f"{url}/v1/models", headers={"Accept": "application/json"}, method="GET")
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                    raw_data = data.get("data", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
                    models = []
                    for item in raw_data:
                        m_id = item.get("id", "").strip() if isinstance(item, dict) else str(item).strip()
                        if m_id and m_id not in models:
                            models.append(m_id)
                    if models:
                        return url, models, "openai"
        except Exception:
            pass

    return None


def call_ollama_clone_layout(
    image_base64: str,
    target_app: str = "WRITER",
    user_instruction: str = "",
    custom_topic: Optional[str] = None,
    model: Optional[str] = None,
    ollama_url: Optional[str] = None,
    timeout: float = 600.0
) -> List[Dict[str, Any]]:
    """
    Calls Ollama or OpenAI/llama-server directly with a 600-second timeout,
    bypassing daemon dependencies for zero-daemon resilience.
    """
    endpoint = (ollama_url or os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434").strip().rstrip("/")
    if not endpoint.startswith("http://") and not endpoint.startswith("https://"):
        endpoint = f"http://{endpoint}"
    ollama_url = endpoint
    clean_img = str(image_base64 or "").strip()
    if clean_img.startswith("data:image"):
        clean_img = clean_img.split(",", 1)[-1].strip()

    clean_m = ""
    if model is not None:
        if isinstance(model, (list, tuple)):
            clean_m = str(model[0]).strip() if len(model) > 0 else ""
        else:
            clean_m = str(model).strip()
    if clean_m in ("()", "None", "null", "No models found"):
        clean_m = ""

    vision_model = clean_m
    if not vision_model:
        try:
            req_m = urllib.request.Request(f"{ollama_url}/api/tags", headers={"Accept": "application/json"}, method="GET")
            with urllib.request.urlopen(req_m, timeout=2.0) as resp_m:
                data_m = json.loads(resp_m.read().decode("utf-8"))
                for m in data_m.get("models", []):
                    m_name = m.get("name", "") if isinstance(m, dict) else str(m)
                    m_lower = m_name.lower()
                    if any(v in m_lower for v in ("vl", "vision", "llava", "gemma3", "gemma4", "gemma-4", "qwen3.5", "qwen35", "qwen2.5vl", "qwen3-vl", "minicpm-v", "pixtral", "moondream", "bakllava", "llama4", "internvl")):
                        vision_model = m_name
                        break
                if not vision_model and data_m.get("models"):
                    m0 = data_m["models"][0]
                    vision_model = m0.get("name", "") if isinstance(m0, dict) else str(m0)
        except Exception:
            pass
        if not vision_model:
            probed = probe_local_llm_servers()
            if probed:
                _, p_models, _ = probed
                for pm in p_models:
                    pm_lower = pm.lower()
                    if any(v in pm_lower for v in ("vl", "vision", "llava", "gemma3", "gemma4", "gemma-4", "qwen3.5", "qwen35", "qwen2.5vl", "qwen3-vl", "minicpm-v", "pixtral", "moondream", "bakllava", "llama4", "internvl")):
                        vision_model = pm
                        break
                if not vision_model and p_models:
                    vision_model = p_models[0]

    if not vision_model or vision_model in ("()", "None", ""):
        vision_model = "qwen2.5-vl"

    target_app_upper = str(target_app).upper() if target_app else "WRITER"
    topic_str = f"REQUESTED TOPIC: {custom_topic}\n" if custom_topic else ""

    if "CALC" in target_app_upper:
        system_prompt = (
            "You are an expert spreadsheet vision-to-layout cloner. Inspect this reference screenshot and deconstruct its visual layout into editable LibreOffice Calc tool actions.\n"
            f"{topic_str}"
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
            f"{topic_str}"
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

    user_text = user_instruction or f"Clone this layout into {target_app_upper} document structure."

    chat_payload = {
        "model": vision_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text, "images": [clean_img]}
        ],
        "stream": False,
        "think": False,
        "keep_alive": "30m",
        "options": {
            "temperature": 0.0,
            "num_predict": 8192,
            "num_ctx": 8192
        }
    }

    raw_output = ""
    req = urllib.request.Request(
        f"{ollama_url}/api/chat",
        data=json.dumps(chat_payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            msg = data.get("message", {}) if isinstance(data, dict) else {}
            raw_output = msg.get("content", "")
            if not raw_output and isinstance(msg, dict):
                raw_output = msg.get("thinking", "")
    except Exception as e:
        print(f"[call_ollama_clone_layout] /api/chat error: {e}. Trying /api/generate fallback...")
        gen_payload = {
            "model": vision_model,
            "system": system_prompt,
            "prompt": user_text,
            "images": [clean_img],
            "stream": False,
            "keep_alive": "30m",
            "options": {
                "temperature": 0.0,
                "num_predict": 8192,
                "num_ctx": 8192
            }
        }
        req_gen = urllib.request.Request(
            f"{ollama_url}/api/generate",
            data=json.dumps(gen_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req_gen, timeout=timeout) as resp_gen:
                data_gen = json.loads(resp_gen.read().decode("utf-8"))
                raw_output = data_gen.get("response", "")
        except Exception as e_gen:
            print(f"[call_ollama_clone_layout] /api/generate error: {e_gen}. Trying /v1/chat/completions (llama-server / OpenAI) fallback...")
            root_u = ollama_url
            for suffix in ("/api/chat", "/api/generate", "/api", "/v1"):
                if root_u.endswith(suffix):
                    root_u = root_u[:-len(suffix)].rstrip("/")
                    break
            v1_payload = {
                "model": vision_model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user_text},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{clean_img}"}}
                        ]
                    }
                ],
                "stream": False,
                "temperature": 0.0,
                "max_tokens": 8192
            }
            req_v1 = urllib.request.Request(
                f"{root_u}/v1/chat/completions",
                data=json.dumps(v1_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            try:
                with urllib.request.urlopen(req_v1, timeout=timeout) as resp_v1:
                    data_v1 = json.loads(resp_v1.read().decode("utf-8"))
                    choices = data_v1.get("choices", [])
                    if choices:
                        raw_output = choices[0].get("message", {}).get("content", "")
            except Exception as e_v1:
                comb_err = f"{e_v1} {e_gen}".lower()
                if any(k in comb_err for k in ("mmproj", "clip", "multimodal", "does not support images", "not support images", "missing vision")):
                    err_detail = f"{e_v1}; {e_gen}"
                    raise RuntimeError(f"{FRIENDLY_VISION_ERROR} (Details: {err_detail[:250]})") from e_v1
                raise RuntimeError(f"Vision inference failed on {ollama_url} ({vision_model}): Ollama error: {e_gen}; OpenAI/llama-server error: {e_v1}") from e_v1

    actions = parse_vision_cloned_actions(raw_output)
    if not actions:
        raise ValueError(f"Vision model '{vision_model}' returned 0 valid layout actions. Raw preview: {(raw_output or '')[:200]!r}")

    return actions


class AethelClientBridge:
    """
    Lightweight, robust client bridge for communicating with Aethel backend service.
    Designed for LibreOffice UNO sidebar panels, macro scripts, and webviews.
    """

    def __init__(
        self,
        server_url: str = DEFAULT_SERVER_URL,
        session_id: str = "default",
        timeout: float = 600.0,
        ollama_url: str = "http://localhost:11434",
        base_url: Optional[str] = None
    ):
        effective_url = base_url or server_url
        self.server_url = effective_url.rstrip("/")
        self.base_url = self.server_url
        self.session_id = session_id
        self.timeout = timeout
        self.ollama_url = ollama_url.rstrip("/") if ollama_url else "http://localhost:11434"

    def set_ollama_url(self, ollama_url: str):
        """Sets the active Ollama host endpoint and notifies the Aethel daemon."""
        if not ollama_url:
            return
        u = ollama_url.strip().rstrip("/")
        if not u.startswith("http://") and not u.startswith("https://"):
            u = f"http://{u}"
        self.ollama_url = u
        try:
            self._send_request(
                "/api/v2/ollama/endpoint",
                method="POST",
                payload={"url": self.ollama_url}
            )
        except Exception:
            pass

    def ensure_backend_running(self, wait_up_to: float = 4.0) -> bool:
        """
        Performs a fast health check (GET http://127.0.0.1:8000/health, timeout ~0.5s).
        If unreachable, silently spawns the bundled backend server in the background
        and polls until responsive or wait_up_to seconds elapse.
        """
        for probe_path in ("/health", "/api/v2/health", "/"):
            try:
                req = urllib.request.Request(f"{self.server_url}{probe_path}", headers={"Accept": "application/json"}, method="GET")
                with urllib.request.urlopen(req, timeout=0.5) as resp:
                    if resp.status in (200, 204):
                        return True
            except Exception:
                pass

        try:
            try:
                from daemon_manager import start_server_daemon
            except Exception:
                from .daemon_manager import start_server_daemon
            return bool(start_server_daemon(wait_up_to=wait_up_to))
        except Exception as ex:
            print(f"[AethelClientBridge] Auto-start daemon notice: {ex}")
            return False

    # -------------------------------------------------------------------------
    # Internal HTTP Dispatcher (Zero external dependencies)
    # -------------------------------------------------------------------------
    def _send_request(
        self,
        endpoint: str,
        method: str = "GET",
        payload: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None
    ) -> Dict[str, Any]:
        url = f"{self.server_url}{endpoint}"
        req_headers = {"Content-Type": "application/json"}
        if headers:
            req_headers.update(headers)

        data_bytes = None
        if payload is not None:
            data_bytes = json.dumps(payload).encode("utf-8")

        req = urllib.request.Request(url, data=data_bytes, headers=req_headers, method=method)
        req_timeout = timeout if timeout is not None else self.timeout

        last_exc = None
        for attempt in range(2):
            try:
                self._active_resp = urllib.request.urlopen(req, timeout=req_timeout)
                with self._active_resp as resp:
                    resp_bytes = resp.read()
                    return json.loads(resp_bytes.decode("utf-8"))
            except urllib.error.HTTPError as e:
                try:
                    body = e.read().decode("utf-8", errors="replace")
                    err_json = json.loads(body)
                    if isinstance(err_json, dict):
                        detail = err_json.get("error") or err_json.get("detail") or body
                        if isinstance(detail, dict):
                            detail = detail.get("message", str(detail))
                    else:
                        detail = body
                except Exception:
                    detail = str(e)
                raise ConnectionError(f"Aethel Server Error (HTTP {e.code}): {detail}") from e
            except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
                last_exc = e
                if attempt == 0:
                    self.ensure_backend_running(wait_up_to=4.0)
                else:
                    log_tail = ""
                    try:
                        from daemon_manager import get_server_log_tail
                        log_tail = get_server_log_tail(3)
                    except Exception:
                        try:
                            import tempfile
                            lp = os.path.join(tempfile.gettempdir(), "aethel_server.log")
                            if os.path.isfile(lp):
                                with open(lp, "r", encoding="utf-8", errors="replace") as lf:
                                    ll = [line.strip() for line in lf.readlines() if line.strip()]
                                    if ll:
                                        log_tail = "\n".join(ll[-3:])
                        except Exception:
                            pass

                    err_msg = f"Cannot connect to Aethel backend service at '{self.server_url}'."
                    if log_tail:
                        err_msg += f"\n\nServer Log (last 3 lines):\n{log_tail}"
                    else:
                        err_msg += "\nEnsure the backend daemon is running ('python server.py')."
                    raise ConnectionError(err_msg) from last_exc
            finally:
                self._active_resp = None

    def abort_active_request(self):
        """Immediately aborts any active HTTP connection in flight."""
        self._cancelled = True
        try:
            resp = getattr(self, "_active_resp", None)
            if resp:
                resp.close()
        except Exception:
            pass
        self._active_resp = None

    # -------------------------------------------------------------------------
    # Core Synchronous API Methods
    # -------------------------------------------------------------------------
    def check_health(self) -> Dict[str, Any]:
        """Queries backend diagnostic health status with a fast 2.0s probe."""
        try:
            return self._send_request("/api/v2/health", method="GET", timeout=2.0)
        except Exception as e:
            return {"status": "offline", "error": str(e), "ollama_connected": False, "provider": "unknown"}

    def get_personas(self) -> List[Dict[str, Any]]:
        """Retrieves registered DNA Persona blueprints from backend."""
        try:
            data = self._send_request("/api/v2/personas", method="GET")
            return data.get("personas", [])
        except Exception:
            # Fallback list if server temporarily unavailable
            return [
                {"name": "Default Assistant", "display_title": "Document Assistant"},
                {"name": "Creative Copywriter", "display_title": "Creative Copywriter"},
                {"name": "Technical Editor", "display_title": "Technical Editor"},
                {"name": "Corporate Executive", "display_title": "Corporate Executive"},
                {"name": "Legal Analyst", "display_title": "Legal Analyst"}
            ]

    def chat(
        self,
        prompt: str,
        doc_text: Optional[str] = "",
        persona: str = "Default Assistant",
        rag_enabled: bool = False,
        rag_top_k: int = 3,
        tools_enabled: bool = True,
        images: Optional[List[str]] = None,
        model: Optional[str] = None,
        model_url: Optional[str] = None,
        api_key: Optional[str] = None,
        session_id: Optional[str] = None,
        temperature: Optional[float] = None,
        max_context_tokens: int = 4096,
        stream: bool = False
    ) -> BridgeResponse:
        """
        Submits chat instruction to the unified multi-modal endpoint.
        Safely captures exceptions and returns a structured BridgeResponse.
        """
        active_session = session_id or self.session_id
        effective_model_url = model_url or getattr(self, "ollama_url", None)
        payload = {
            "prompt": prompt,
            "doc_text": doc_text or "",
            "persona": persona,
            "rag_enabled": rag_enabled,
            "rag_top_k": rag_top_k,
            "tools_enabled": tools_enabled,
            "images": images or [],
            "model": model or None,
            "model_url": effective_model_url,
            "api_key": api_key or None,
            "session_id": active_session,
            "temperature": temperature,
            "max_context_tokens": max_context_tokens,
            "stream": stream
        }

        try:
            data = self._send_request("/api/v2/chat", method="POST", payload=payload)
            resp_text = data.get("response", "")
            parsed_pkt = None

            # Universal JSON tool extraction & execution handoff
            extract_fn = None
            try:
                from aethel.actions import extract_action_packet
                extract_fn = extract_action_packet
            except Exception:
                try:
                    from actions import extract_action_packet
                    extract_fn = extract_action_packet
                except Exception:
                    pass

            if extract_fn:
                res = extract_fn(resp_text)
                if res:
                    extracted_pkt, clean_prose = res if isinstance(res, tuple) else (res, "")
                    if isinstance(extracted_pkt, dict):
                        acts = deduplicate_actions(extracted_pkt.get("actions", []))
                        acts = ensure_compound_actions_if_requested(acts, prompt)
                        acts = ensure_page_setup_if_requested(acts, prompt)
                        extracted_pkt["actions"] = acts
                    if tools_enabled:
                        parsed_pkt = extracted_pkt
                        if clean_prose is not None:
                            acts = parsed_pkt.get("actions", []) if parsed_pkt else []
                            resp_text = compress_tool_prose(clean_prose, acts, user_prompt=prompt)
                    else:
                        parsed_pkt = None
                        notice = '[SYSTEM] ⚠️ Action skipped because Tools are OFF. Please click the "Tools: OFF" button to switch to "Tools: ON" and try again.'
                        resp_text = f"{clean_prose}\n\n{notice}" if clean_prose else notice

            # Ensure 100% of execution blocks are stripped from user-visible text
            if parsed_pkt or "||AETHEL_EXECUTE" in resp_text:
                resp_text = re.sub(r"\|\|AETHEL_EXECUTE\|\|\s*(.*?)\s*\|\|/AETHEL_EXECUTE\|\|", "", resp_text, flags=re.DOTALL | re.IGNORECASE)
                resp_text = re.sub(r"\|\|AETHEL_EXECUTE:?.*?(?:\|\||$)", "", resp_text, flags=re.DOTALL | re.IGNORECASE)
                resp_text = re.sub(r"\|\|/?AETHEL_EXECUTE:?\|\|?", "", resp_text, flags=re.IGNORECASE).strip()

            return BridgeResponse(
                success=data.get("success", False),
                text=resp_text,
                error=data.get("error") or "",
                persona=data.get("persona", persona),
                model_used=data.get("model_used", ""),
                rag_applied=data.get("rag_applied", False),
                rag_chunks=data.get("rag_chunks", []),
                session_id=data.get("session_id", active_session),
                latency_ms=data.get("latency_ms", 0.0),
                execution_packet=parsed_pkt,
                user_prompt=prompt
            )
        except Exception as e:
            is_cancelled = getattr(self, "_cancelled", False) or "closed" in str(e).lower() or "aborted" in str(e).lower() or "stopped" in str(e).lower()
            if is_cancelled:
                self._cancelled = False
                return BridgeResponse(
                    success=False,
                    text="",
                    error="Model execution stopped / aborted by user.",
                    persona=persona,
                    session_id=active_session
                )
            return BridgeResponse(
                success=False,
                text="",
                error=str(e),
                persona=persona,
                session_id=active_session
            )

    def chat_stream(
        self,
        prompt: str,
        doc_text: Optional[str] = "",
        persona: str = "Default Assistant",
        rag_enabled: bool = False,
        rag_top_k: int = 3,
        tools_enabled: bool = True,
        images: Optional[List[str]] = None,
        model: Optional[str] = None,
        model_url: Optional[str] = None,
        api_key: Optional[str] = None,
        session_id: Optional[str] = None,
        temperature: Optional[float] = None,
        max_context_tokens: int = 4096,
        on_chunk: Optional[Callable[[str], None]] = None
    ) -> BridgeResponse:
        """
        Submits chat instruction to the streaming endpoint (/api/v2/chat with stream: True).
        Reads SSE chunks incrementally, calling on_chunk(delta_text) for each token delta.
        Returns the finalized BridgeResponse when generation completes.
        """
        active_session = session_id or self.session_id
        effective_model_url = model_url or getattr(self, "ollama_url", None)
        payload = {
            "prompt": prompt,
            "doc_text": doc_text or "",
            "persona": persona,
            "rag_enabled": rag_enabled,
            "rag_top_k": rag_top_k,
            "tools_enabled": tools_enabled,
            "images": images or [],
            "model": model or None,
            "model_url": effective_model_url,
            "api_key": api_key or None,
            "session_id": active_session,
            "temperature": temperature,
            "max_context_tokens": max_context_tokens,
            "stream": True
        }

        self._cancelled = False
        start_time = time.perf_counter()
        data_bytes = json.dumps(payload).encode("utf-8")
        url = f"{self.base_url}/api/v2/chat"
        req = urllib.request.Request(url, data=data_bytes, headers={"Content-Type": "application/json"}, method="POST")

        accumulated_text = []
        final_meta = {}

        try:
            resp = urllib.request.urlopen(req, timeout=self.timeout)
            self._active_resp = resp

            for raw_line in resp:
                if getattr(self, "_cancelled", False):
                    break
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    event = json.loads(data_str)
                except Exception:
                    continue

                delta = event.get("delta", "")
                if delta:
                    accumulated_text.append(delta)
                    if on_chunk:
                        try:
                            on_chunk(delta)
                        except Exception:
                            pass

                err_text = event.get("error", "")
                if err_text:
                    clean_err = f"[AETHEL ERROR] {err_text}" if not err_text.startswith("[AETHEL ERROR]") else err_text
                    if on_chunk:
                        try:
                            on_chunk(f"\n{clean_err}\n")
                        except Exception:
                            pass
                    return BridgeResponse(
                        success=False,
                        text="".join(accumulated_text),
                        error=err_text,
                        persona=persona,
                        session_id=active_session,
                        latency_ms=(time.perf_counter() - start_time) * 1000.0,
                        user_prompt=prompt
                    )

                if event.get("done", False):
                    final_meta = event
                    if not delta and event.get("response"):
                        accumulated_text = [event["response"]]
                    break
        except urllib.error.HTTPError as he:
            err_body = ""
            try:
                err_body = he.read().decode("utf-8", errors="replace")
                parsed_err = json.loads(err_body)
                if isinstance(parsed_err, dict):
                    err_msg = parsed_err.get("error") or parsed_err.get("detail") or err_body
                    if isinstance(err_msg, dict):
                        err_msg = err_msg.get("message", str(err_msg))
                else:
                    err_msg = err_body
            except Exception:
                err_msg = err_body or str(he)
            clean_err = f"HTTP {he.code}: {err_msg}"
            display_err = f"[AETHEL ERROR] {clean_err}"
            if on_chunk:
                try:
                    on_chunk(f"\n{display_err}\n")
                except Exception:
                    pass
            return BridgeResponse(
                success=False,
                text="".join(accumulated_text),
                error=clean_err,
                persona=persona,
                session_id=active_session,
                latency_ms=(time.perf_counter() - start_time) * 1000.0,
                user_prompt=prompt
            )
        except Exception as e:
            is_cancelled = getattr(self, "_cancelled", False) or "closed" in str(e).lower() or "aborted" in str(e).lower() or "stopped" in str(e).lower()
            if is_cancelled:
                self._cancelled = False
                return BridgeResponse(
                    success=False,
                    text="".join(accumulated_text),
                    error="Model execution stopped / aborted by user.",
                    persona=persona,
                    session_id=active_session,
                    latency_ms=(time.perf_counter() - start_time) * 1000.0,
                    user_prompt=prompt
                )
            clean_err = f"Bridge Error: {str(e)}"
            display_err = f"[AETHEL ERROR] {clean_err}"
            if on_chunk:
                try:
                    on_chunk(f"\n{display_err}\n")
                except Exception:
                    pass
            return BridgeResponse(
                success=False,
                text="".join(accumulated_text),
                error=clean_err,
                persona=persona,
                session_id=active_session,
                latency_ms=(time.perf_counter() - start_time) * 1000.0,
                user_prompt=prompt
            )
        finally:
            self._active_resp = None

        full_text = final_meta.get("response") or "".join(accumulated_text)
        success = final_meta.get("success", True)
        error = final_meta.get("error", "")
        if not success and error:
            display_err = f"[AETHEL ERROR] {error}" if not error.startswith("[AETHEL ERROR]") else error
            if on_chunk and not accumulated_text:
                try:
                    on_chunk(f"\n{display_err}\n")
                except Exception:
                    pass
        latency = final_meta.get("latency_ms", (time.perf_counter() - start_time) * 1000.0)
        persona_ret = final_meta.get("persona", persona)
        model_used = final_meta.get("model_used", "")
        rag_applied = final_meta.get("rag_applied", rag_enabled)
        rag_chunks = final_meta.get("rag_chunks", [])

        parsed_pkt = None
        extract_fn = None
        try:
            from aethel.actions import extract_action_packet
            extract_fn = extract_action_packet
        except Exception:
            try:
                from actions import extract_action_packet
                extract_fn = extract_action_packet
            except Exception:
                pass

        if extract_fn:
            res = extract_fn(full_text)
            if res:
                extracted_pkt, clean_prose = res if isinstance(res, tuple) else (res, "")
                if isinstance(extracted_pkt, dict):
                    acts = deduplicate_actions(extracted_pkt.get("actions", []))
                    acts = ensure_compound_actions_if_requested(acts, prompt)
                    acts = ensure_page_setup_if_requested(acts, prompt)
                    extracted_pkt["actions"] = acts
                if tools_enabled:
                    parsed_pkt = extracted_pkt
                    if clean_prose is not None:
                        full_text = clean_prose

        if not tools_enabled:
            full_text = re.sub(r"\|\|AETHEL_EXECUTE:?.*?(?:\|\||$)", "", full_text, flags=re.DOTALL | re.IGNORECASE)
            full_text = re.sub(r"\|\|/?AETHEL_EXECUTE:?\|\|?", "", full_text, flags=re.IGNORECASE).strip()

        return BridgeResponse(
            success=success,
            text=full_text,
            error=error,
            persona=persona_ret,
            model_used=model_used,
            rag_applied=rag_applied,
            rag_chunks=rag_chunks,
            session_id=active_session,
            latency_ms=latency,
            execution_packet=parsed_pkt,
            user_prompt=prompt
        )

    def parse_vision(
        self,
        image_base64: str,
        prompt: Optional[str] = None,
        model: Optional[str] = None
    ) -> VisionResponse:
        """
        Sends screenshot or canvas slice to the vision parser worker
        to extract structured Markdown table representations.
        """
        payload = {
            "image_base64": image_base64,
            "prompt": prompt,
            "model": model
        }
        try:
            data = self._send_request("/api/v2/vision/parse", method="POST", payload=payload)
            return VisionResponse(
                success=data.get("success", False),
                markdown_layout=data.get("markdown_layout", ""),
                error=data.get("error") or "",
                model_used=data.get("model_used", ""),
                latency_ms=data.get("latency_ms", 0.0)
            )
        except Exception as e:
            return VisionResponse(success=False, error=str(e))

    def parse_vision_file(self, file_path: str, prompt: Optional[str] = None) -> VisionResponse:
        """Helper to read a local image file, encode as Base64, and trigger vision parsing."""
        if not os.path.exists(file_path):
            return VisionResponse(success=False, error=f"File not found: {file_path}")

        try:
            with open(file_path, "rb") as f:
                img_data = base64.b64encode(f.read()).decode("utf-8")
            return self.parse_vision(img_data, prompt=prompt)
        except Exception as e:
            return VisionResponse(success=False, error=f"Error reading image: {e}")

    def clone_layout(
        self,
        image_base64: str,
        target_app: str = "WRITER",
        user_instruction: str = "",
        custom_topic: Optional[str] = None,
        model: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Clones layout structure using active vision model.
        Tries Aethel daemon endpoint (/api/clone_layout) first, but if daemon is
        offline or returns empty/error, seamlessly falls back to direct Ollama HTTP call
        at http://127.0.0.1:11434 with zero daemon 404 dependency.
        """
        payload = {
            "image_base64": image_base64,
            "target_app": target_app,
            "user_instruction": user_instruction,
            "custom_topic": custom_topic,
            "model": model,
            "model_url": getattr(self, "ollama_url", None)
        }
        # 1. Try Aethel backend daemon if running
        try:
            data = self._send_request("/api/clone_layout", method="POST", payload=payload, timeout=600.0)
            if data and data.get("success"):
                raw_actions = data.get("actions", [])
                actions = [normalize_single_action(a) for a in raw_actions if isinstance(a, dict)]
                actions = [a for a in actions if str(a.get("tool", "")).lower() not in ("vision_clone_layout", "clone_layout")]
                if actions:
                    return actions
            elif data and not data.get("success"):
                err_str = str(data.get("error") or "")
                if err_str:
                    err_lower = err_str.lower()
                    if any(k in err_lower for k in ("mmproj", "clip", "multimodal", "does not support images", "not support images", "missing vision")):
                        if FRIENDLY_VISION_ERROR in err_str:
                            raise RuntimeError(err_str)
                        raise RuntimeError(f"{FRIENDLY_VISION_ERROR} (Details: {err_str[:250]})")
                    raise RuntimeError(err_str)
        except RuntimeError:
            raise
        except Exception as daemon_err:
            if "Vision failed:" in str(daemon_err) or "Vision request failed" in str(daemon_err):
                raise
            print(f"[AethelClientBridge] Fast-path /api/clone_layout unavailable ({daemon_err}), falling back to direct Ollama...")

        # 2. Direct Ollama fallback (zero daemon dependency, 600s timeout)
        return call_ollama_clone_layout(
            image_base64=image_base64,
            target_app=target_app,
            user_instruction=user_instruction,
            custom_topic=custom_topic,
            model=model,
            ollama_url=getattr(self, "ollama_url", "http://127.0.0.1:11434"),
            timeout=600.0
        )

    def clone_layout_from_vision(
        self,
        image_base64: str,
        target_app: str = "WRITER",
        user_instruction: str = "",
        custom_topic: Optional[str] = None,
        model: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Drop-in alias for clone_layout."""
        return self.clone_layout(
            image_base64=image_base64,
            target_app=target_app,
            user_instruction=user_instruction,
            custom_topic=custom_topic,
            model=model
        )

    def clear_brain(self, session_id: Optional[str] = None) -> bool:
        """Wipes persistent DNA memory cache for the active session ('Clear Brain') via POST."""
        active_session = session_id or self.session_id
        try:
            data = self._send_request(f"/api/v2/memory/{active_session}/clear", method="POST")
            return data.get("success", True)
        except Exception:
            try:
                data = self._send_request(f"/api/v2/memory/{active_session}", method="DELETE")
                return data.get("success", True)
            except Exception:
                return False

    def send_telemetry(self, telemetry: Dict[str, Any]) -> Dict[str, Any]:
        """Submits structured Telemetry Response back to backend audit endpoint."""
        try:
            return self._send_request("/api/v2/telemetry", method="POST", payload=telemetry)
        except Exception as e:
            return {"status": "offline", "error": str(e)}

    # -------------------------------------------------------------------------
    # Non-Blocking Thread Execution (For LibreOffice UNO UI buttons)
    # -------------------------------------------------------------------------
    def chat_in_background(
        self,
        on_complete: Callable[[BridgeResponse], None],
        prompt: str,
        doc_text: Optional[str] = "",
        persona: str = "Default Assistant",
        rag_enabled: bool = False,
        images: Optional[List[str]] = None,
        model: Optional[str] = None,
        model_url: Optional[str] = None,
        api_key: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> threading.Thread:
        """
        Executes chat request in a background daemon thread so the LibreOffice
        GUI / Sidebar never blocks or stutters during inference.
        """
        def _worker():
            resp = self.chat(
                prompt=prompt,
                doc_text=doc_text,
                persona=persona,
                rag_enabled=rag_enabled,
                images=images,
                model=model,
                model_url=model_url,
                api_key=api_key,
                session_id=session_id
            )
            try:
                on_complete(resp)
            except Exception as cb_err:
                print(f"[AethelClientBridge] Error in callback handler: {cb_err}")

        worker_thread = threading.Thread(target=_worker, daemon=True)
        worker_thread.start()
        return worker_thread

    # -------------------------------------------------------------------------
    # Drop-In Compatibility Wrapper for Legacy LibreThinker Panel1.py
    # -------------------------------------------------------------------------
    def getAnswer(
        self,
        userPrompt: str,
        text: str,
        model: str = "",
        modelUrl: str = "",
        apiKey: str = "",
        persona: str = "Default Assistant",
        rag_enabled: bool = False
    ) -> BridgeResponse:
        """
        Drop-in replacement for legacy OllamaClient.getAnswer().
        Preserves exact method signature so Panel1 can seamlessly invoke it.
        """
        return self.chat(
            prompt=userPrompt,
            doc_text=text,
            persona=persona,
            rag_enabled=rag_enabled,
            model=model if model else None,
            model_url=modelUrl if modelUrl else None,
            api_key=apiKey if apiKey else None
        )

    def clear_memory(self) -> bool:
        """Drop-in alias for legacy OllamaClient.clear_memory()."""
        return self.clear_brain()
