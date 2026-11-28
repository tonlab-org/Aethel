"""
Aethel Backend Test Suite
Tests DNA Personas, Memory Management, Keyword RAG Engine, FastAPI Endpoints, and Client Bridge.
"""

import os
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

# Ensure backend directory and workspace root are in pythonpath
BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))
if str(BACKEND_DIR.parent.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR.parent.parent))

from dna_personas import list_personas, get_persona, DNA_PROFILES
from rag import rag_engine
from memory import dna_memory
from client_bridge import AethelClientBridge, BridgeResponse
from fastapi.testclient import TestClient
from server import app


class TestAethelBackend(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def test_01_personas(self):
        personas = list_personas()
        self.assertGreaterEqual(len(personas), 5)
        names = [p["name"] for p in personas]
        self.assertIn("Default Assistant", names)
        self.assertIn("Creative Copywriter", names)
        self.assertIn("Technical Editor", names)
        self.assertIn("Corporate Executive", names)
        self.assertIn("Legal Analyst", names)

        # Check persona temperatures
        legal = get_persona("Legal Analyst")
        self.assertEqual(legal.temperature, 0.1)
        creative = get_persona("Creative Copywriter")
        self.assertEqual(creative.temperature, 0.7)

    def test_02_keyword_rag(self):
        doc = """
        Executive Summary
        Project Aethel introduces a multi-modal AI architecture.

        Financial Performance
        Q3 revenue grew by 42% year-over-year, reaching 4.8 million dollars.
        Operational margins widened to 28% following infrastructure optimizations.

        Technical Architecture
        The system integrates an asynchronous FastAPI server with local Ollama endpoints.
        DNA memory preserves contextual interaction maps across sessions.
        """
        chunks = rag_engine.search(doc, "revenue financial performance", top_k=2)
        self.assertTrue(len(chunks) > 0)
        top = chunks[0]
        self.assertTrue(any("revenue" in term or "financial" in term for term in top.matched_terms))

        context_str, matched_chunks = rag_engine.build_rag_context(doc, "Ollama FastAPI server", top_k=1)
        self.assertIn("RELEVANT CONTEXT BLOCKS", context_str)
        self.assertEqual(len(matched_chunks), 1)

    def test_03_dna_memory(self):
        test_session = "unittest_session_01"
        dna_memory.clear_memory(test_session)

        # Add turns
        dna_memory.add_turn(
            user_text="What are our primary KPIs?",
            ai_text="Revenue growth, gross margin, and latency.",
            session_id=test_session,
            persona="Corporate Executive"
        )

        turns = dna_memory.get_recent_messages(test_session)
        self.assertEqual(len(turns), 2)
        self.assertEqual(turns[0]["role"], "user")
        self.assertEqual(turns[0]["content"], "What are our primary KPIs?")
        self.assertEqual(turns[1]["role"], "assistant")

        # Test clear memory
        cleared = dna_memory.clear_memory(test_session)
        self.assertTrue(cleared)
        self.assertEqual(len(dna_memory.get_recent_messages(test_session)), 0)

    def test_04_fastapi_endpoints(self):
        # Health endpoint
        res = self.client.get("/api/v2/health")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("ollama_connected", data)
        self.assertIn("default_text_model", data)
        self.assertIn("default_vision_model", data)

        # Personas endpoint
        res = self.client.get("/api/v2/personas")
        self.assertEqual(res.status_code, 200)
        personas = res.json().get("personas", [])
        self.assertGreaterEqual(len(personas), 5)

        # Models endpoint (legacy)
        res = self.client.get("/api/v2/models")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("models", data)
        self.assertIn("connected", data)

        # NEW: /api/v2/models/available — live Ollama discovery endpoint
        res = self.client.get("/api/v2/models/available")
        self.assertEqual(res.status_code, 200)
        avail_data = res.json()
        self.assertIn("models", avail_data)
        self.assertIn("connected", avail_data)
        self.assertIn("source", avail_data)
        # Models must always be a non-empty list (fallback kicks in if Ollama offline)
        self.assertIsInstance(avail_data["models"], list)
        self.assertGreater(len(avail_data["models"]), 0)
        # Source should be one of the known values
        self.assertIn(avail_data["source"], ("ollama_live", "fallback", "fallback_empty"))

        # Memory endpoints
        res = self.client.get("/api/v2/memory/sample_test")
        self.assertEqual(res.status_code, 200)
        res = self.client.delete("/api/v2/memory/sample_test")
        self.assertEqual(res.status_code, 200)

    def test_05_client_bridge_dropin_compatibility(self):
        bridge = AethelClientBridge(server_url="http://127.0.0.1:8000")
        personas = bridge.get_personas()
        self.assertTrue(len(personas) > 0)

        # Verify drop-in methods exist and signatures match legacy requirements
        self.assertTrue(callable(getattr(bridge, "getAnswer")))
        self.assertTrue(callable(getattr(bridge, "clear_memory")))
        self.assertTrue(callable(getattr(bridge, "chat")))
        self.assertTrue(callable(getattr(bridge, "parse_vision")))
        self.assertTrue(callable(getattr(bridge, "chat_in_background")))

    def test_06_tool_registry_and_prompt_generation(self):
        from server import AETHEL_TOOL_REGISTRY, build_tool_registry_prompt
        tool_names = [t["tool"] for t in AETHEL_TOOL_REGISTRY]
        required_tools = [
            "calc_generate_table",
            "calc_inject_formula",
            "calc_apply_conditional_format",
            "calc_create_pivot_table",
            "calc_generate_chart",
            "writer_insert_semantic_block",
            "writer_search_and_replace",
            "writer_manage_track_changes",
            "writer_generate_toc",
            "impress_create_slide",
            "graphics_spawn_shape",
            "graphics_transform_shape",
            "document_manage_styles",
            "document_execute_macro",
            "document_export_target",
            "document_undo",
            "document_redo",
            "context_get_active_selection",
            "context_inspect_structure",
            "context_read_range",
            "format_cell_color"
        ]
        for rt in required_tools:
            self.assertIn(rt, tool_names)

        prompt_block = build_tool_registry_prompt()
        self.assertIn("AETHEL_EXECUTE", prompt_block)
        self.assertIn("transaction_id", prompt_block)
        for rt in required_tools:
            self.assertIn(rt, prompt_block)

    def test_07_fallback_execution_packet_handler(self):
        from server import generate_fallback_execution_packet
        pkt_green = generate_fallback_execution_packet("Please highlight cell green")
        self.assertIsNotNone(pkt_green)
        self.assertIn("00FF00", pkt_green)

        pkt_resize = generate_fallback_execution_packet("resize image to 200x200")
        self.assertIsNotNone(pkt_resize)
        self.assertIn("width_mm100", pkt_resize)
        self.assertIn("2000", pkt_resize)

        pkt_formula = generate_fallback_execution_packet("compute sum formula")
        self.assertIsNotNone(pkt_formula)
        self.assertIn("calc_inject_formula", pkt_formula)

        pkt_undo = generate_fallback_execution_packet("please undo")
        self.assertIsNotNone(pkt_undo)
        self.assertIn("document_undo", pkt_undo)

        pkt_redo = generate_fallback_execution_packet("redo that")
        self.assertIsNotNone(pkt_redo)
        self.assertIn("document_redo", pkt_redo)

        # Test endpoint fallback handling with tools_enabled=True
        res = self.client.post("/api/v2/chat", json={
            "prompt": "Highlight this row green for review",
            "persona": "Default Assistant",
            "tools_enabled": True
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertIn("||AETHEL_EXECUTE:", data["response"])
        self.assertTrue("00FF00" in data["response"] or "15803D" in data["response"])

        # Test endpoint with tools_enabled=False (standard chat mode)
        res_notools = self.client.post("/api/v2/chat", json={
            "prompt": "Highlight this row green for review",
            "persona": "Default Assistant",
            "tools_enabled": False
        })
        self.assertEqual(res_notools.status_code, 200)
        data_notools = res_notools.json()
        self.assertNotIn("||AETHEL_EXECUTE:", data_notools["response"])

    def test_08_robust_json_packet_extraction(self):
        from server import extract_action_packet, sanitize_execution_packet_in_text

        # 1. Clean packet
        clean_text = 'Sure! ||AETHEL_EXECUTE: {"transaction_id": "t1", "actions": [{"tool": "calc_inject_formula"}]}||'
        pkt1 = extract_action_packet(clean_text)
        self.assertIsNotNone(pkt1)
        self.assertEqual(pkt1["transaction_id"], "t1")
        self.assertEqual(pkt1["actions"][0]["tool"], "calc_inject_formula")

        # 2. Packet with trailing conversational prose after closing brace (the common LLM bug)
        buggy_text = (
            'I have created the requested changes.\n'
            '||AETHEL_EXECUTE: {"transaction_id": "t2", "actions": [{"tool": "graphics_transform_shape"}]} '
            'Please let me know if you would like me to adjust the dimensions further!||'
        )
        pkt2 = extract_action_packet(buggy_text)
        self.assertIsNotNone(pkt2)
        self.assertEqual(pkt2["transaction_id"], "t2")
        self.assertEqual(pkt2["actions"][0]["tool"], "graphics_transform_shape")

        # 3. Sanitizer rescues trailing prose and formats packet cleanly
        sanitized = sanitize_execution_packet_in_text(buggy_text)
        self.assertIn("Please let me know if you would like me to adjust", sanitized)
        self.assertTrue(sanitized.endswith("||"))
        re_extracted = extract_action_packet(sanitized)
        self.assertEqual(re_extracted["transaction_id"], "t2")

        # 4. Text without packet returns None
        self.assertIsNone(extract_action_packet("Just a regular chat message with no tools."))



    def test_09_blueprint_ingestion_and_endpoint(self):
        from config import load_architectural_blueprint, find_blueprint_path
        bp = load_architectural_blueprint()
        self.assertTrue(len(bp) > 0)
        self.assertIn("Universal Tool Ingestion Architecture", bp)
        self.assertIn("AETHEL_EXECUTE", bp)

        res = self.client.get("/api/v2/blueprint")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "loaded")
        self.assertIn("Universal Tool Ingestion Architecture", data["content"])

    def test_10_section_6_execute_block_and_telemetry(self):
        from server import extract_action_packet
        sec6_text = (
            "Here is the report:\n"
            "||AETHEL_EXECUTE||\n"
            "```json\n"
            "{\n"
            '  "transaction_id": "txn_calc_q3_summary_3ab3f9",\n'
            '  "atomic_rollback": true,\n'
            '  "lock_controllers": true,\n'
            '  "actions": [\n'
            '    {\n'
            '      "step": 1,\n'
            '      "tool": "calc_generate_table",\n'
            '      "args": {\n'
            '        "sheet_name": "Q3_Financials",\n'
            '        "start_cell": "A1"\n'
            '      }\n'
            '    }\n'
            '  ]\n'
            "}\n"
            "```\n"
            "||/AETHEL_EXECUTE||\n"
            "Summary complete."
        )
        pkt = extract_action_packet(sec6_text)
        self.assertIsNotNone(pkt)
        self.assertEqual(pkt["transaction_id"], "txn_calc_q3_summary_3ab3f9")
        self.assertTrue(pkt["atomic_rollback"])
        self.assertTrue(pkt["lock_controllers"])
        self.assertEqual(len(pkt["actions"]), 1)

        # Test Telemetry Endpoint
        telemetry_payload = {
            "transaction_id": "txn_calc_q3_summary_3ab3f9",
            "status": "COMMITTED",
            "execution_time_ms": 42,
            "undo_stack_label": "AI Action: txn_calc_q3_summary_3ab3f9",
            "results": [
                {"step": 1, "status": "OK", "mutated_range": "Q3_Financials.A1:D3"}
            ],
            "session_id": "test_session_telemetry"
        }
        res = self.client.post("/api/v2/telemetry", json=telemetry_payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "received")
        self.assertEqual(data["transaction_id"], "txn_calc_q3_summary_3ab3f9")

    def test_10_undo_redo_and_macro_interception(self):
        from actions import UniversalActionRegistry, NON_MUTATING_TOOLS

        self.assertIn("document_undo", NON_MUTATING_TOOLS)
        self.assertIn("document_redo", NON_MUTATING_TOOLS)

        registry = UniversalActionRegistry(ctx=None)

        # Mock document with getUndoManager
        class MockUndoManager:
            def __init__(self):
                self.undo_calls = 0
                self.redo_calls = 0
            def undo(self):
                self.undo_calls += 1
            def redo(self):
                self.redo_calls += 1

        class MockDocument:
            def __init__(self):
                self.undo_mgr = MockUndoManager()
            def getUndoManager(self):
                return self.undo_mgr

        doc = MockDocument()

        # 1. Direct document_undo
        res_undo = registry.document_undo(doc, {"steps": 2})
        self.assertEqual(res_undo["steps_executed"], 2)
        self.assertEqual(doc.undo_mgr.undo_calls, 2)

        # 2. Direct document_redo
        res_redo = registry.document_redo(doc, {"steps": 1})
        self.assertEqual(res_redo["steps_executed"], 1)
        self.assertEqual(doc.undo_mgr.redo_calls, 1)

        # 3. Macro interception: Standard.AethelMacros.Undo routed to document_undo
        res_macro_undo = registry.document_execute_macro(doc, {"macro_path": "Standard.AethelMacros.Undo", "steps": 1})
        self.assertEqual(res_macro_undo["action"], "document_undo")
        self.assertEqual(doc.undo_mgr.undo_calls, 3)

        # 4. Macro interception: Standard.AethelMacros.Redo routed to document_redo
        res_macro_redo = registry.document_execute_macro(doc, {"script_name": "Standard.AethelMacros.Redo", "steps": 1})
        self.assertEqual(res_macro_redo["action"], "document_redo")
        self.assertEqual(doc.undo_mgr.redo_calls, 2)

    def test_11_batch_level_undo_rewrite_and_hybrid_snapshot_engine(self):
        from actions import (
            UniversalActionRegistry,
            AETHEL_UNDO_STACK,
            AETHEL_REDO_STACK,
            snapshot_calc_range,
            restore_calc_snapshot,
        )

        AETHEL_UNDO_STACK.clear()
        AETHEL_REDO_STACK.clear()

        # Mock Calc Cell / Range
        class MockRangeAddress:
            def __init__(self, c=0, r=0):
                self.StartColumn = c
                self.StartRow = r
                self.EndColumn = c
                self.EndRow = r

        class MockCellRange:
            def __init__(self, name="A1"):
                self.name = name
                self.properties = {"CellBackColor": 0xFF0000, "CharColor": 0x000000, "CharWeight": 100.0}
                self.data = (("Original Data",),)
                self.formulas = (("",),)
            def getRangeAddress(self):
                return MockRangeAddress(0, 0)
            def getPropertyValue(self, prop):
                return self.properties.get(prop)
            def setPropertyValue(self, prop, val):
                self.properties[prop] = val
            def setPropertyToDefault(self, prop):
                self.properties[prop] = -1
            def getDataArray(self):
                return self.data
            def setDataArray(self, d):
                self.data = d
            def getFormulas(self):
                return self.formulas
            def setFormulas(self, f):
                self.formulas = f

        class MockSheet:
            def __init__(self):
                self.cell = MockCellRange("A1")
            def getName(self):
                return "Sheet1"
            def getCellRangeByName(self, n):
                return self.cell
            def getCellRangeByPosition(self, sc, sr, ec, er):
                return self.cell
            def getCellByPosition(self, c, r):
                return self.cell

        class MockSheets:
            def __init__(self):
                self.sheet = MockSheet()
            def hasByName(self, n):
                return n == "Sheet1"
            def getByName(self, n):
                return self.sheet
            def getByIndex(self, i):
                return self.sheet

        class MockDoc:
            def __init__(self):
                self.sheets = MockSheets()
                self.controllers_locked = False
                self.undo_context_opened = False
            def getSheets(self):
                return self.sheets
            def getCurrentController(self):
                class MockController:
                    def getActiveSheet(ctrl_self):
                        return self.sheets.sheet
                return MockController()
            def lockControllers(self):
                self.controllers_locked = True
            def unlockControllers(self):
                self.controllers_locked = False
            def getUndoManager(self):
                class MockUM:
                    def enterUndoContext(um_self, tid):
                        self.undo_context_opened = True
                    def leaveUndoContext(um_self):
                        self.undo_context_opened = False
                    def undo(um_self):
                        pass
                    def redo(um_self):
                        pass
                return MockUM()

        doc = MockDoc()
        registry = UniversalActionRegistry(ctx=None)

        # 1. Mutate cell color -> Verify snapshot pushed to AETHEL_UNDO_STACK
        self.assertEqual(len(AETHEL_UNDO_STACK), 0)
        res_mut = registry.format_cell_color(doc, {"cell_address": "A1", "color_hex": "00FF00"})
        self.assertEqual(doc.sheets.sheet.cell.properties["CellBackColor"], 0x00FF00)
        self.assertEqual(len(AETHEL_UNDO_STACK), 1)
        self.assertEqual(AETHEL_UNDO_STACK[0]["cell_back_color"], 0xFF0000)

        # 2. Batch-level rewrite: Pass transaction with document_execute_macro "Undo"
        # Must detect at batch level, rewrite tool to document_undo, and NEVER lock controllers or open undo context
        packet = {
            "transaction_id": "txn_test_undo_batch",
            "actions": [
                {
                    "tool": "document_execute_macro",
                    "macro_path": "Standard.AethelMacros.Undo",
                    "steps": 1
                }
            ]
        }
        res_txn = registry.execute_transaction(packet, document=doc)
        self.assertEqual(res_txn["status"], "COMMITTED")
        # Action rewritten directly to document_undo
        self.assertEqual(packet["actions"][0]["tool"], "document_undo")
        self.assertFalse(doc.controllers_locked)
        self.assertFalse(doc.undo_context_opened)

        # 3. Verify cell color was restored to 0xFF0000 by snapshot restore!
        self.assertEqual(doc.sheets.sheet.cell.properties["CellBackColor"], 0xFF0000)
        self.assertEqual(len(AETHEL_UNDO_STACK), 0)
        self.assertEqual(len(AETHEL_REDO_STACK), 1)
        self.assertEqual(AETHEL_REDO_STACK[0]["cell_back_color"], 0x00FF00)

        # 4. Redo transaction
        packet_redo = {
            "transaction_id": "txn_test_redo_batch",
            "actions": [
                {
                    "tool": "document_redo",
                    "steps": 1
                }
            ]
        }
        res_redo = registry.execute_transaction(packet_redo, document=doc)
        self.assertEqual(res_redo["status"], "COMMITTED")
        self.assertEqual(doc.sheets.sheet.cell.properties["CellBackColor"], 0x00FF00)
        self.assertEqual(len(AETHEL_UNDO_STACK), 1)
        self.assertEqual(len(AETHEL_REDO_STACK), 0)

    def test_12_chat_mode_safety_intercept_and_dangling_intro_cleanup(self):
        from server import clean_dangling_packet_intro, strip_execution_packets_and_dangling_intro

        # 1. Test clean_dangling_packet_intro
        prose_with_intro = "Here is the explanation for your query.\nTo make the text in cell A4 blue in the Calc sheet 'Sheet1', you can use the following transactional batch packet:"
        cleaned = clean_dangling_packet_intro(prose_with_intro)
        self.assertEqual(cleaned, "Here is the explanation for your query.")

        prose2 = "I have reviewed your document.\nYou can use the following transactional batch packet:"
        self.assertEqual(clean_dangling_packet_intro(prose2), "I have reviewed your document.")

        prose3 = "Here is your requested answer."
        self.assertEqual(clean_dangling_packet_intro(prose3), "Here is your requested answer.")

        # 2. Test strip_execution_packets_and_dangling_intro
        full_text_legacy = (
            "To format the cell, you can use the following transactional batch packet:\n"
            '||AETHEL_EXECUTE: {"transaction_id": "txn_123", "actions": [{"tool": "format_cell_color"}]}||'
        )
        stripped = strip_execution_packets_and_dangling_intro(full_text_legacy)
        self.assertNotIn("||AETHEL_EXECUTE", stripped)
        self.assertNotIn("transactional batch packet", stripped)

        full_text_modern = (
            "You can use the following packet:\n"
            "||AETHEL_EXECUTE||\n"
            "```json\n"
            '{"transaction_id": "txn_456", "actions": []}\n'
            "```\n"
            "||/AETHEL_EXECUTE||"
        )
        stripped_mod = strip_execution_packets_and_dangling_intro(full_text_modern)
        self.assertNotIn("||AETHEL_EXECUTE", stripped_mod)
        self.assertNotIn("following packet", stripped_mod)

        # 3. Test Client Bridge chat() when tools_enabled=False
        from client_bridge import AethelClientBridge
        bridge = AethelClientBridge(server_url="http://127.0.0.1:8000")

        # Mocking bridge post to return an execution packet in text
        mock_resp_json = {
            "success": True,
            "response": (
                "To make the cell blue in Calc, you can use the following transactional batch packet:\n"
                '||AETHEL_EXECUTE: {"transaction_id": "txn_chat_off", "actions": [{"tool": "format_cell_color"}]}||'
            ),
            "persona": "Technical Editor",
            "model_used": "test-model",
            "rag_applied": False,
            "rag_chunks": [],
            "session_id": "test_chat_off",
            "latency_ms": 10.0
        }

        orig_send = bridge._send_request
        bridge._send_request = lambda endpoint, payload=None, method="POST", timeout=60: mock_resp_json
        try:
            res_bridge = bridge.chat(
                prompt="make cell blue",
                tools_enabled=False
            )
            self.assertTrue(res_bridge.success)
            self.assertIsNone(res_bridge.execution_packet)
            self.assertNotIn("||AETHEL_EXECUTE", res_bridge.text)
            self.assertNotIn("transactional batch packet", res_bridge.text)
            self.assertIn('[SYSTEM] ⚠️ Action skipped because Tools are OFF', res_bridge.text)
        finally:
            bridge._send_request = orig_send

        # 4. Test FastAPI /api/v2/chat endpoint with tools_enabled=False
        res_endpoint = self.client.post("/api/v2/chat", json={
            "prompt": "Highlight this row green for review",
            "persona": "Default Assistant",
            "tools_enabled": False
        })
        self.assertEqual(res_endpoint.status_code, 200)
        data_ep = res_endpoint.json()
        self.assertTrue(data_ep["success"])
        self.assertNotIn("||AETHEL_EXECUTE", data_ep["response"])

    def test_13_multi_block_parser_and_flexible_args_normalization(self):
        from actions import extract_action_packet, UniversalActionRegistry

        # 1. Multi-block response with two separate AETHEL_EXECUTE blocks (mixed modern and legacy)
        dual_block_text = (
            "Here is the table creation and formatting:\n"
            "||AETHEL_EXECUTE||\n"
            "```json\n"
            "{\n"
            '  "transaction_id": "txn_dual_1",\n'
            '  "actions": [\n'
            '    {"tool": "calc_generate_table", "start_cell": "A1", "headers": ["A", "B"], "matrix_data": [[1, 2]]}\n'
            "  ]\n"
            "}\n"
            "```\n"
            "||/AETHEL_EXECUTE||\n\n"
            "Now coloring the headers:\n"
            '||AETHEL_EXECUTE: {"transaction_id": "txn_dual_2", "actions": [{"tool": "format_cell_color", "cell_address": "A1:B1", "color_hex": "00008B"}]}||'
        )

        res = extract_action_packet(dual_block_text)
        self.assertIsNotNone(res)
        pkt, clean_prose = res
        self.assertEqual(len(pkt["actions"]), 2)
        self.assertEqual(pkt["actions"][0]["tool"], "calc_generate_table")
        self.assertEqual(pkt["actions"][1]["tool"], "format_cell_color")
        # Ensure 100% of execution blocks stripped
        self.assertNotIn("||AETHEL_EXECUTE", clean_prose)
        self.assertNotIn("transaction_id", clean_prose)

        # 2. Flexible args normalization: omission of "args" wrapper
        action_without_args = {
            "tool": "format_cell_color",
            "cell_address": "A1:D1",
            "color_hex": "00008B",
            "font_color": "FFFFFF"
        }
        pkt_direct = {
            "transaction_id": "txn_direct_args",
            "actions": [action_without_args]
        }
        reg = UniversalActionRegistry(ctx=None)

        class CellMock:
            def __init__(self):
                self.props = {}
            def setPropertyValue(self, p, v):
                self.props[p] = v
            def getPropertyValue(self, p):
                return self.props.get(p)
            def getRangeAddress(self):
                class RA:
                    StartColumn = 0; StartRow = 0; EndColumn = 3; EndRow = 0
                return RA()
        class SheetMock:
            def __init__(self):
                self.c = CellMock()
            def getName(self): return "Sheet1"
            def getCellRangeByName(self, n): return self.c
            def getCellByPosition(self, c, r): return self.c
        class SheetsMock:
            def __init__(self): self.s = SheetMock()
            def hasByName(self, n): return True
            def getByName(self, n): return self.s
            def getByIndex(self, i): return self.s
        class DocMock:
            def __init__(self): self.sheets = SheetsMock()
            def getSheets(self): return self.sheets
            def getCurrentController(self):
                class C:
                    def getActiveSheet(ctrl_s): return self.sheets.s
                return C()

        doc = DocMock()
        res_txn = reg.execute_transaction(pkt_direct, document=doc)
        self.assertEqual(res_txn["status"], "COMMITTED")
        self.assertEqual(doc.sheets.s.c.props["CellBackColor"], 0x00008B)
        self.assertEqual(doc.sheets.s.c.props["CharColor"], 0xFFFFFF)

    def test_14_format_cell_color_bg_and_font_color(self):
        from actions import UniversalActionRegistry

        reg = UniversalActionRegistry(ctx=None)

        class CellMock:
            def __init__(self):
                self.props = {"CellBackColor": None, "CharColor": None}
            def setPropertyValue(self, p, v):
                self.props[p] = v
            def getPropertyValue(self, p):
                return self.props.get(p)
            def getRangeAddress(self):
                class RA: StartColumn = 0; StartRow = 0; EndColumn = 0; EndRow = 0
                return RA()
        class SheetMock:
            def __init__(self): self.c = CellMock()
            def getName(self): return "Sheet1"
            def getCellRangeByName(self, n): return self.c
        class SheetsMock:
            def __init__(self): self.s = SheetMock()
            def hasByName(self, n): return True
            def getByName(self, n): return self.s
        class DocMock:
            def __init__(self): self.sheets = SheetsMock()
            def getSheets(self): return self.sheets
            def getCurrentController(self):
                class C:
                    def getActiveSheet(ctrl_s): return self.sheets.s
                return C()

        doc = DocMock()

        # 1. Background color only: CharColor must NOT be modified
        reg.format_cell_color(doc, {"cell_address": "A1", "color_hex": "00FF00"})
        self.assertEqual(doc.sheets.s.c.props["CellBackColor"], 0x00FF00)
        self.assertIsNone(doc.sheets.s.c.props["CharColor"])

        # 2. Font color only: CellBackColor must NOT be overwritten
        reg.format_cell_color(doc, {"cell_address": "A1", "font_color": "FFFFFF"})
        self.assertEqual(doc.sheets.s.c.props["CellBackColor"], 0x00FF00)
        self.assertEqual(doc.sheets.s.c.props["CharColor"], 0xFFFFFF)

        # 3. Both in one call
        reg.format_cell_color(doc, {"range": "A1:D1", "bg_color": "00008B", "text_color": "FFFF00"})
        self.assertEqual(doc.sheets.s.c.props["CellBackColor"], 0x00008B)
        self.assertEqual(doc.sheets.s.c.props["CharColor"], 0xFFFF00)

    def test_15_calc_inject_formula_and_generate_table_enhancements(self):
        from actions import UniversalActionRegistry

        reg = UniversalActionRegistry(ctx=None)

        class CellMock:
            def __init__(self, c=0, r=0):
                self.c = c
                self.r = r
                self.formula = None
                self.string_val = None
                self.val = None
            def setFormula(self, f): self.formula = f
            def setString(self, s): self.string_val = s
            def setValue(self, v): self.val = v
            def getRangeAddress(self):
                class RA:
                    def __init__(ra_self, c, r):
                        ra_self.StartColumn = c
                        ra_self.StartRow = r
                        ra_self.EndColumn = c
                        ra_self.EndRow = r
                return RA(self.c, self.r)

        class RangeMock:
            def __init__(self, sheet, sc, sr, ec, er):
                self.sheet = sheet
                self.sc, self.sr, self.ec, self.er = sc, sr, ec, er
            def getRangeAddress(self):
                class RA:
                    def __init__(ra_self, sc, sr, ec, er):
                        ra_self.StartColumn = sc
                        ra_self.StartRow = sr
                        ra_self.EndColumn = ec
                        ra_self.EndRow = er
                return RA(self.sc, self.sr, self.ec, self.er)
            def setDataArray(self, data):
                for r_idx, row in enumerate(data):
                    for c_idx, val in enumerate(row):
                        cell = self.sheet.getCellByPosition(self.sc + c_idx, self.sr + r_idx)
                        if isinstance(val, (int, float)):
                            cell.setValue(float(val))
                        else:
                            cell.setString(str(val))

        class SheetMock:
            def __init__(self):
                self.grid = {}
            def getName(self): return "Sheet1"
            def getCellByPosition(self, c, r):
                if (c, r) not in self.grid:
                    self.grid[(c, r)] = CellMock(c, r)
                return self.grid[(c, r)]
            def getCellRangeByName(self, n):
                if ":" in n:
                    p1, p2 = n.split(":")
                    c1 = ord(p1[0].upper()) - ord('A')
                    r1 = int(p1[1:]) - 1
                    c2 = ord(p2[0].upper()) - ord('A')
                    r2 = int(p2[1:]) - 1
                    return RangeMock(self, c1, r1, c2, r2)
                c = ord(n[0].upper()) - ord('A')
                r = int(n[1:]) - 1
                return self.getCellByPosition(c, r)
            def getCellRangeByPosition(self, sc, sr, ec, er):
                return RangeMock(self, sc, sr, ec, er)

        class SheetsMock:
            def __init__(self): self.s = SheetMock()
            def hasByName(self, n): return True
            def getByName(self, n): return self.s
            def getByIndex(self, i): return self.s

        class DocMock:
            def __init__(self): self.sheets = SheetsMock()
            def getSheets(self): return self.sheets
            def getCurrentController(self):
                class C:
                    def getActiveSheet(ctrl_s): return self.sheets.s
                return C()

        doc = DocMock()

        # 1. calc_generate_table with live formulas and padding
        table_args = {
            "start_cell": "A1",
            "headers": ["Item", "Cost", "Tax", "Total"],
            "matrix_data": [
                ["Widgets", 100, 10, "=B2+C2"],
                ["Gadgets", 200]  # Missing 2 columns -> must be padded with ""
            ]
        }
        res_tbl = reg.calc_generate_table(doc, table_args)
        self.assertEqual(res_tbl["cols"], 4)
        # Check formula evaluated live on cell (3, 1) = D2
        d2 = doc.sheets.s.getCellByPosition(3, 1)
        self.assertEqual(d2.formula, "=B2+C2")
        # Check cell (2, 2) and (3, 2) in Gadgets row padded with empty string
        self.assertEqual(doc.sheets.s.getCellByPosition(2, 2).string_val, "")
        self.assertEqual(doc.sheets.s.getCellByPosition(3, 2).string_val, "")

        # 2. calc_inject_formula for plain text label (e.g. "TOTAL")
        reg.calc_inject_formula(doc, {"target_cell": "A6", "formula_string": "TOTAL"})
        a6 = doc.sheets.s.getCellByPosition(0, 5)
        self.assertEqual(a6.string_val, "TOTAL")
        self.assertIsNone(a6.formula)

        # 3. calc_inject_formula across multi-cell range D2:D5
        reg.calc_inject_formula(doc, {"target_range": "D2:D5", "formula_string": "=C2-B2"})
        self.assertEqual(doc.sheets.s.getCellByPosition(3, 1).formula, "=C2-B2")
        self.assertEqual(doc.sheets.s.getCellByPosition(3, 2).formula, "=C3-B3")
        self.assertEqual(doc.sheets.s.getCellByPosition(3, 3).formula, "=C4-B4")
        self.assertEqual(doc.sheets.s.getCellByPosition(3, 4).formula, "=C5-B5")

    def test_16_calc_apply_conditional_format_and_active_sheet_targeting(self):
        from actions import UniversalActionRegistry

        reg = UniversalActionRegistry(ctx=None)

        class MockCellStyle:
            def __init__(self):
                self.props = {}
            def setPropertyValue(self, p, v): self.props[p] = v

        class MockCellStyles:
            def __init__(self):
                self.styles = {}
            def hasByName(self, n): return n in self.styles
            def getByName(self, n): return self.styles[n]
            def insertByName(self, n, s): self.styles[n] = s

        class MockStyleFamilies:
            def __init__(self):
                self.cell_styles = MockCellStyles()
            def hasByName(self, n): return n == "CellStyles"
            def getByName(self, n): return self.cell_styles

        class CellMock:
            def __init__(self, val=0.0):
                self.val = val
                self.props = {}
            def getValue(self): return self.val
            def setPropertyValue(self, p, v): self.props[p] = v
            def getPropertyValue(self, p): return self.props.get(p)
            def getRangeAddress(self):
                class RA: StartColumn = 0; StartRow = 0; EndColumn = 0; EndRow = 1
                return RA()

        class SheetMock:
            def __init__(self, name="ActiveSheet"):
                self.name = name
                self.cells = [CellMock(50.0), CellMock(-15.0)]
            def getName(self): return self.name
            def getCellRangeByName(self, n): return self.cells[0]
            def getCellByPosition(self, c, r): return self.cells[r]

        class SheetsMock:
            def __init__(self):
                self.sheets_dict = {"ActiveSheet": SheetMock("ActiveSheet")}
            def hasByName(self, n): return n in self.sheets_dict
            def getByName(self, n): return self.sheets_dict[n]
            def getByIndex(self, i): return list(self.sheets_dict.values())[i]
            def getCount(self): return len(self.sheets_dict)
            def insertNewByName(self, n, idx):
                self.sheets_dict[n] = SheetMock(n)

        class DocMock:
            def __init__(self):
                self.sheets = SheetsMock()
                self.style_families = MockStyleFamilies()
            def getSheets(self): return self.sheets
            def getStyleFamilies(self): return self.style_families
            def createInstance(self, s):
                if "CellStyle" in s: return MockCellStyle()
                return None
            def getCurrentController(self):
                class C:
                    def getActiveSheet(ctrl_s): return self.sheets.sheets_dict["ActiveSheet"]
                return C()

        doc = DocMock()

        # 1. Universal Active Sheet targeting: sheet_name omitted -> uses ActiveSheet
        res_cf = reg.calc_apply_conditional_format(doc, {
            "range_address": "A1:A2",
            "operator": "LESS",
            "threshold": 0,
            "style_name": "NegativeAlertRed"
        })
        self.assertEqual(res_cf["style_name"], "NegativeAlertRed")
        # CellStyle dynamically created with red background
        cell_styles = doc.style_families.cell_styles
        self.assertTrue(cell_styles.hasByName("NegativeAlertRed"))
        self.assertEqual(cell_styles.getByName("NegativeAlertRed").props["CellBackColor"], 0xFFCCCC)
        # Direct highlight evaluated: cell with -15.0 colored immediately
        self.assertEqual(doc.sheets.sheets_dict["ActiveSheet"].cells[1].props["CellBackColor"], 0xFFCCCC)
        # Non-matching cell has background reset (-1) and is not highlighted
        self.assertEqual(doc.sheets.sheets_dict["ActiveSheet"].cells[0].props.get("CellBackColor"), -1)

        # 2. Universal Active Sheet targeting: nonexistent sheet_name created via insertNewByName
        reg.format_cell_color(doc, {"sheet_name": "NewCreatedSheet", "cell_address": "A1", "color_hex": "00FF00"})
        self.assertTrue(doc.sheets.hasByName("NewCreatedSheet"))

    def test_18_universal_json_tool_extractor_and_persona_enforcement(self):
        """
        Verifies:
        1. Universal extraction across markdown code blocks and raw JSON.
        2. Root 'tool' wrapped into actions array and missing 'args' inferred.
        3. 100% stripped from chat text.
        4. Temperature <= 0.2 across all personas when tools_enabled is True.
        5. Strict execution directive appended to all personas.
        """
        from actions import extract_action_packet
        from dna_personas import get_persona, DNA_PROFILES

        # 1. Markdown code block without any AETHEL_EXECUTE tags
        md_text = (
            "I will format the cells for you:\n"
            "```json\n"
            "{\n"
            '  "tool": "format_cell_color",\n'
            '  "cell_address": "A1:D1",\n'
            '  "color_hex": "00008B",\n'
            '  "font_color": "FFFFFF"\n'
            "}\n"
            "```\n"
            "Let me know if you would like any other changes!"
        )
        res_md = extract_action_packet(md_text)
        self.assertIsNotNone(res_md)
        pkt_md, prose_md = res_md
        self.assertEqual(len(pkt_md["actions"]), 1)
        self.assertEqual(pkt_md["actions"][0]["tool"], "format_cell_color")
        self.assertEqual(pkt_md["actions"][0]["args"]["color_hex"], "00008B")
        self.assertEqual(pkt_md["actions"][0]["args"]["font_color"], "FFFFFF")
        self.assertNotIn("```", prose_md)
        self.assertNotIn("format_cell_color", prose_md)
        self.assertIn("I will format the cells for you", prose_md)
        self.assertIn("Let me know if you would like any other changes!", prose_md)

        # 2. Raw JSON object without code fences
        raw_text = (
            "Here is the formula:\n"
            '{"tool": "calc_inject_formula", "cell_address": "B6", "formula": "=SUM(B2:B5)"}\n'
            "Formula injected."
        )
        res_raw = extract_action_packet(raw_text)
        self.assertIsNotNone(res_raw)
        pkt_raw, prose_raw = res_raw
        self.assertEqual(len(pkt_raw["actions"]), 1)
        self.assertEqual(pkt_raw["actions"][0]["tool"], "calc_inject_formula")
        self.assertEqual(pkt_raw["actions"][0]["args"]["formula"], "=SUM(B2:B5)")
        self.assertNotIn("calc_inject_formula", prose_raw)
        self.assertIn("Here is the formula", prose_raw)

        # 3. Persona temperature <= 0.2 and strict rule enforcement
        test_personas = ["Creative Copywriter", "Corporate Executive", "Technical Editor", "Legal Analyst", "Default Assistant"]
        for p_name in test_personas:
            p_tools = get_persona(p_name, tools_enabled=True)
            self.assertLessEqual(p_tools.temperature, 0.2)
            self.assertIn("NEVER give the user manual instructions", p_tools.system_instruction)
            self.assertIn("Always execute the requested changes directly", p_tools.system_instruction)
            self.assertIn("VISION-TO-LAYOUT CLONER RULE", p_tools.system_instruction)
            self.assertIn("vision_clone_layout", p_tools.system_instruction)

            # Confirm without tools_enabled, original configuration is preserved
            p_normal = get_persona(p_name, tools_enabled=False)
            if p_name == "Creative Copywriter":
                self.assertGreater(p_normal.temperature, 0.5)
                self.assertNotIn("NEVER give the user manual instructions", p_normal.system_instruction)

    def test_19_targeted_calc_and_error_isolation(self):
        from unittest.mock import MagicMock
        from actions import UniversalActionRegistry, clean_dangling_packet_intro

        registry = UniversalActionRegistry()
        doc = MagicMock()
        sheet = MagicMock()
        doc.getSheets.return_value.hasByName.return_value = True
        doc.getSheets.return_value.getByName.return_value = sheet
        doc.getCurrentController.return_value.getActiveSheet.return_value = sheet
        doc.getStyleFamilies.return_value.hasByName.return_value = False

        # 1. calc_apply_conditional_format with string condition rule (no 'str' has no get)
        res_cf1 = registry.calc_apply_conditional_format(doc, {
            "sheet_name": "Sheet1",
            "range_address": "A1:A10",
            "condition_rule": "> 0"
        })
        self.assertEqual(res_cf1["range_address"], "A1:A10")

        res_cf2 = registry.calc_apply_conditional_format(doc, {
            "sheet_name": "Sheet1",
            "range_address": "B1:B5",
            "condition_rule": "greater than 100"
        })
        self.assertEqual(res_cf2["range_address"], "B1:B5")

        # 2. calc_generate_table with formulas, aliases, and headers-only
        cell_range = MagicMock()
        ra = MagicMock()
        ra.StartColumn, ra.StartRow, ra.EndColumn, ra.EndRow = 0, 0, 0, 0
        cell_range.getRangeAddress.return_value = ra
        sheet.getCellRangeByPosition.return_value = cell_range
        c_mock = MagicMock()
        sheet.getCellByPosition.return_value = c_mock

        res_tbl = registry.calc_generate_table(doc, {
            "sheet_name": "Sheet1",
            "start_cell": "A1",
            "headers": ["Name", "Amount", "Total"],
            "rows": [["Widget", 10, "=B2*2"]]
        })
        self.assertEqual(res_tbl["rows"], 2)
        c_mock.setFormula.assert_called_with("=B2*2")

        res_tbl_hdr = registry.calc_generate_table(doc, {
            "sheet_name": "Sheet1",
            "start_cell": "A6",
            "headers": ["TOTAL", "=SUM(B2:B5)"]
        })
        self.assertEqual(res_tbl_hdr["rows"], 1)
        c_mock.setFormula.assert_called_with("=SUM(B2:B5)")

        # 3. calc_inject_formula batch dictionary
        cell_mock = MagicMock()
        cell_mock.getRangeAddress.return_value = ra
        sheet.getCellRangeByName.return_value = cell_mock
        res_f = registry.calc_inject_formula(doc, {
            "sheet_name": "Sheet1",
            "formulas": {"A6": "TOTAL", "B6": "=SUM(B2:B5)"}
        })
        self.assertEqual(res_f["count"], 2)
        cell_mock.setString.assert_called_with("TOTAL")
        cell_mock.setFormula.assert_called_with("=SUM(B2:B5)")

        # 4. clean_dangling_packet_intro with leftover brackets and headers
        cleaned = clean_dangling_packet_intro(
            "I have updated your spreadsheet.\n\n### Summary of Commands\n```json\n```\n[ , ]\n\nYou can use the following transactional batch packet:"
        )
        self.assertEqual(cleaned, "I have updated your spreadsheet.")

        # 5. Isolate step failure in transaction
        packet = {
            "transaction_id": "test_txn_iso",
            "atomic_rollback": False,
            "actions": [
                {"tool": "calc_inject_formula", "args": {"target_cell": "A1", "formula": "=SUM(1,2)"}},
                {"tool": "invalid_unknown_action", "args": {}}
            ]
        }
        res_txn = registry.execute_transaction(packet, document=doc)
        self.assertEqual(len(res_txn["results"]), 2)
        self.assertEqual(res_txn["results"][0]["status"], "OK")
        self.assertEqual(res_txn["results"][1]["status"], "FAILED")

    def test_20_calc_fixes_and_parser_deduplication(self):
        """
        Verifies the 4 Calc bug fixes:
        1. Action deduplication in parser & transaction execution
        2. Circular reference Err:522 guard (shifts row 5 to row 6 for =SUM(B2:B5))
        3. Conditional formatting recalculation & strict evaluation logic
        4. Compression of tutorial text when tools execute
        """
        from unittest.mock import MagicMock
        from actions import (
            deduplicate_actions,
            guard_circular_sum_references,
            compress_tool_prose,
            extract_action_packet,
            UniversalActionRegistry
        )

        # 1. Action deduplication
        raw_actions = [
            {"tool": "calc_inject_formula", "args": {"cell": "B6", "formula": "=SUM(B2:B5)"}},
            {"tool": "calc_inject_formula", "args": {"cell": "B6", "formula": "=SUM(B2:B5)"}},
            {"tool": "calc_apply_conditional_format", "args": {"range_address": "D2:D5", "rule": ">0"}},
            {"tool": "calc_inject_formula", "args": {"cell": "B6", "formula": "=SUM(B2:B5)"}},
        ]
        deduped = deduplicate_actions(raw_actions)
        self.assertEqual(len(deduped), 2)
        self.assertEqual(deduped[0]["tool"], "calc_inject_formula")
        self.assertEqual(deduped[1]["tool"], "calc_apply_conditional_format")

        # Duplicate extraction test with ||AETHEL_EXECUTE|| and ```json
        multi_pass_text = (
            "Here is the execution:\n"
            "||AETHEL_EXECUTE||\n"
            "```json\n"
            '{"actions": [{"tool": "calc_generate_table", "args": {"start_cell": "A1"}}]}\n'
            "```\n"
            "||/AETHEL_EXECUTE||\n"
            "```json\n"
            '{"actions": [{"tool": "calc_generate_table", "args": {"start_cell": "A1"}}]}\n'
            "```\n"
        )
        res = extract_action_packet(multi_pass_text)
        self.assertIsNotNone(res)
        pkt, prose = res
        self.assertEqual(len(pkt["actions"]), 1)

        # 2. Circular reference guard
        # When target cell is B5 and formula is =SUM(B2:B5), shift to B6
        shifted_dict = guard_circular_sum_references({"A5": "TOTAL", "B5": "=SUM(B2:B5)"})
        self.assertIn("B6", shifted_dict)
        self.assertIn("A6", shifted_dict)
        self.assertEqual(shifted_dict["B6"], "=SUM(B2:B5)")
        self.assertEqual(shifted_dict["A6"], "TOTAL")

        # When target cell is B6 and formula is =SUM(B2:B5), row does not match end row -> no shift
        unshifted_dict = guard_circular_sum_references({"A6": "TOTAL", "B6": "=SUM(B2:B5)"})
        self.assertIn("B6", unshifted_dict)
        self.assertIn("A6", unshifted_dict)

        # List variant
        shifted_list = guard_circular_sum_references([
            {"cell": "A5", "formula": "TOTAL"},
            {"cell": "B5", "formula": "=SUM(B2:B5)"}
        ])
        self.assertEqual(shifted_list[0]["cell"], "A6")
        self.assertEqual(shifted_list[1]["cell"], "B6")

        # 3. Compress tool prose
        tutorial_text = (
            "1. Create the table:\n\n"
            "2. Add a TOTAL row:\n\n"
            "3. Format cells:\n"
        )
        compressed = compress_tool_prose(tutorial_text, [{"tool": "calc_generate_table"}])
        self.assertNotIn("1.", compressed)
        self.assertNotIn("2.", compressed)
        self.assertIn("calc_generate_table", compressed)

        # 4. Conditional formatting execution logic
        doc = MagicMock()
        sheet = MagicMock()
        doc.getSheets.return_value.getByName.return_value = sheet
        cell_range = MagicMock()
        ra = MagicMock()
        ra.StartColumn, ra.StartRow, ra.EndColumn, ra.EndRow = 3, 1, 3, 4
        cell_range.getRangeAddress.return_value = ra
        sheet.getCellRangeByName.return_value = cell_range

        # Cells: D2 (0.0), D3 (6.0), D4 (2.0), D5 (Error)
        c_d2 = MagicMock()
        c_d2.getError.return_value = 0
        c_d2.getType.return_value.value = "VALUE"
        c_d2.getValue.return_value = 0.0

        c_d3 = MagicMock()
        c_d3.getError.return_value = 0
        c_d3.getType.return_value.value = "VALUE"
        c_d3.getValue.return_value = 6.0

        c_d4 = MagicMock()
        c_d4.getError.return_value = 0
        c_d4.getType.return_value.value = "VALUE"
        c_d4.getValue.return_value = 2.0

        c_d5 = MagicMock()
        c_d5.getError.return_value = 522  # Err:522

        def get_cell(col, row):
            if row == 1: return c_d2
            if row == 2: return c_d3
            if row == 3: return c_d4
            return c_d5

        sheet.getCellByPosition.side_effect = get_cell

        registry = UniversalActionRegistry()
        cf_res = registry.calc_apply_conditional_format(doc, {
            "sheet_name": "Sheet1",
            "range_address": "D2:D5",
            "condition_rule": "> 0"
        })
        self.assertEqual(cf_res["range_address"], "D2:D5")
        doc.calculateAll.assert_called()  # document.calculateAll() was called

        # Verify D2 (0 > 0 is False) did NOT get highlight CellBackColor set (only reset -1)
        import unittest.mock as mock
        self.assertNotIn(mock.call("CellBackColor", 0xFFCCCC), c_d2.setPropertyValue.call_args_list)
        # Verify D5 (Error) was skipped from highlight (only reset -1, never highlighted)
        self.assertNotIn(mock.call("CellBackColor", 0xFFCCCC), c_d5.setPropertyValue.call_args_list)
        # Verify D3 (6 > 0 is True) got CellBackColor 0xFFCCCC
        c_d3.setPropertyValue.assert_any_call("CellBackColor", 0xFFCCCC)
        # Verify D4 (2 > 0 is True) got CellBackColor 0xFFCCCC
        c_d4.setPropertyValue.assert_any_call("CellBackColor", 0xFFCCCC)

    def test_21_universal_algorithmic_fixes(self):
        """
        Verifies the 4 Universal Algorithmic Requirements:
        1. Action deduplicator (canonical JSON args + tool name).
        2. Formula syntax normalization (commas to semicolons outside quotes).
        3. Universal self-reference circular guard (any column/row, no shifting when non-colliding).
        4. 1D & 2D range iteration in calc_inject_formula.
        5. Universal dynamic condition rule parsing.
        """
        from actions import (
            deduplicate_actions,
            normalize_calc_formula,
            check_and_guard_circular_reference,
            col_to_index,
            index_to_col,
            parse_condition_rule,
            UniversalActionRegistry,
        )
        import unittest.mock as mock

        # 1. Action Deduplicator
        actions_with_diff_args = [
            {"tool": "calc_inject_formula", "args": {"cell": "B5", "formula": "=SUM(B2:B4)"}},
            {"tool": "calc_inject_formula", "args": {"cell": "C5", "formula": "=SUM(C2:C4)"}},
            {"tool": "format_cell_color", "args": {"cell": "A1", "color": "red"}},
            {"tool": "format_cell_color", "args": {"cell": "A2", "color": "red"}},
            {"tool": "calc_inject_formula", "args": {"cell": "B5", "formula": "=SUM(B2:B4)"}},  # duplicate of first
        ]
        deduped = deduplicate_actions(actions_with_diff_args)
        self.assertEqual(len(deduped), 4)
        # Same tool, different args are preserved
        self.assertEqual(deduped[0]["args"]["cell"], "B5")
        self.assertEqual(deduped[1]["args"]["cell"], "C5")
        self.assertEqual(deduped[2]["args"]["cell"], "A1")
        self.assertEqual(deduped[3]["args"]["cell"], "A2")

        # 2. Formula Syntax Normalization (Comma to Semicolon)
        f1 = "=SUM(K2,K5,K8)"
        self.assertEqual(normalize_calc_formula(f1), "=SUM(K2;K5;K8)")

        f2 = '=IF(A1>0,"Yes, sir","No, sir")'
        self.assertEqual(normalize_calc_formula(f2), '=IF(A1>0;"Yes, sir";"No, sir")')

        f3 = '=COUNTIF(A1:A10, ">10")'
        self.assertEqual(normalize_calc_formula(f3), '=COUNTIF(A1:A10; ">10")')

        # 3. Universal Self-Reference Circular Guard
        # Case A: Same column collision (target B5, range B2:B5) -> shifted to B6
        c, r, shifted = check_and_guard_circular_reference(col_to_index("B"), 4, "=SUM(B2:B5)")
        self.assertTrue(shifted)
        self.assertEqual(c, col_to_index("B"))
        self.assertEqual(r, 5)  # 0-based index 5 = row 6

        # Case B: Different column (target C5, range B2:B5) -> NOT shifted!
        c, r, shifted = check_and_guard_circular_reference(col_to_index("C"), 4, "=SUM(B2:B5)")
        self.assertFalse(shifted)
        self.assertEqual(c, col_to_index("C"))
        self.assertEqual(r, 4)

        # Case C: Same column non-colliding (target B6, range B2:B5) -> NOT shifted!
        c, r, shifted = check_and_guard_circular_reference(col_to_index("B"), 5, "=SUM(B2:B5)")
        self.assertFalse(shifted)
        self.assertEqual(r, 5)

        # Case D: Discrete collision (target K4, formula =K2+K4) -> shifted to K5
        c, r, shifted = check_and_guard_circular_reference(col_to_index("K"), 3, "=K2+K4")
        self.assertTrue(shifted)
        self.assertEqual(r, 4)  # 0-based 4 = row 5

        # 4. Universal Dynamic Condition Rule Parsing
        self.assertEqual(parse_condition_rule(">= 50"), (">=", 50.0))
        self.assertEqual(parse_condition_rule("<= 10.5"), ("<=", 10.5))
        self.assertEqual(parse_condition_rule("!= 0"), ("!=", 0.0))
        self.assertEqual(parse_condition_rule("> 100"), (">", 100.0))
        self.assertEqual(parse_condition_rule("< -5"), ("<", -5.0))
        self.assertEqual(parse_condition_rule("== 42"), ("==", 42.0))
        self.assertEqual(parse_condition_rule({"operator": "GREATER_EQUAL", "value": 25}), (">=", 25.0))
        self.assertEqual(parse_condition_rule({"rule": "greater than 15"}), (">", 15.0))

        # 5. 1D & 2D Range Iteration in calc_inject_formula
        doc = mock.MagicMock()
        sheet = mock.MagicMock()
        doc.getSheets.return_value.getByName.return_value = sheet
        cell_range = mock.MagicMock()
        ra = mock.MagicMock()
        ra.StartColumn, ra.StartRow, ra.EndColumn, ra.EndRow = 1, 1, 2, 2  # B2:C3
        cell_range.getRangeAddress.return_value = ra
        sheet.getCellRangeByName.return_value = cell_range

        cells = {}
        for r_i in range(1, 3):
            for c_i in range(1, 3):
                m = mock.MagicMock()
                cells[(c_i, r_i)] = m

        def get_pos(c, r):
            return cells[(c, r)]

        sheet.getCellByPosition.side_effect = get_pos

        registry = UniversalActionRegistry()
        res_inject = registry.calc_inject_formula(doc, {
            "sheet_name": "Sheet1",
            "target_range": "B2:C3",
            "formula_array": [
                ["=SUM(A2,A3)", 42],
                ["TextVal", "=IF(B2>0, 1, 0)"]
            ]
        })
        self.assertEqual(res_inject["target"], "B2:C3")
        # Check B2: formula with comma converted to semicolon
        cells[(1, 1)].setFormula.assert_called_with("=SUM(A2;A3)")
        # Check C2: numeric value
        cells[(2, 1)].setValue.assert_called_with(42)
        # Check B3: text string
        cells[(1, 2)].setString.assert_called_with("TextVal")
        # Check C3: formula with comma converted to semicolon
        cells[(2, 2)].setFormula.assert_called_with("=IF(B2>0; 1; 0)")

    def test_22_four_exact_calc_fixes(self):
        """
        Verifies the 4 exact bug fixes:
        1. Flat action normalization before deduplication: 4 separate calc_inject_formula calls targeting A6..D6 all execute.
        2. 0-based vs 1-based row index in self-reference guard: B6 referencing B2:B5 stays at B6 and NEVER shifts to B7.
        3. calc_apply_conditional_format threshold extraction from string with range address ('D2:D5 > 0') gives 0.0,
           and cells D3 (6), D4 (2), D5 (7) all turn red, while D2 (0) remains unhighlighted.
        4. compress_tool_prose strips markdown fences (```json) and defaults to 'Executing requested document actions.'
        """
        from actions import (
            deduplicate_actions,
            normalize_single_action,
            sort_transaction_actions,
            check_and_guard_circular_reference,
            col_to_index,
            parse_condition_rule,
            UniversalActionRegistry,
        )
        from client_bridge import compress_tool_prose
        import unittest.mock as mock

        # 1. Flat action keys normalized into args before deduplication
        flat_inject_calls = [
            {"tool": "calc_inject_formula", "cell": "A6", "formula": "TOTAL"},
            {"tool": "calc_inject_formula", "cell": "B6", "formula": "=SUM(B2:B5)"},
            {"tool": "calc_inject_formula", "cell": "C6", "formula": "=SUM(C2:C5)"},
            {"tool": "calc_inject_formula", "cell": "D6", "formula": "=SUM(D2:D5)"},
        ]
        deduped = deduplicate_actions(flat_inject_calls)
        self.assertEqual(len(deduped), 4)
        self.assertEqual(deduped[0]["args"]["cell"], "A6")
        self.assertEqual(deduped[1]["args"]["cell"], "B6")
        self.assertEqual(deduped[2]["args"]["cell"], "C6")
        self.assertEqual(deduped[3]["args"]["cell"], "D6")

        # Also test with empty args dict in input
        empty_args_calls = [
            {"tool": "calc_inject_formula", "args": {}, "target_cell": "B6", "formula": "=SUM(B2:B5)"},
            {"tool": "calc_inject_formula", "args": {}, "target_cell": "C6", "formula": "=SUM(C2:C5)"},
        ]
        deduped_empty = deduplicate_actions(empty_args_calls)
        self.assertEqual(len(deduped_empty), 2)

        # 2. 0-based vs 1-based row index mixup in self-reference guard
        # B6 (row 6, 0-based index 5) referencing B2:B5 (0-based rows 1..4): 5 is NOT in 1..4 -> stays at B6
        c, r, shifted = check_and_guard_circular_reference(col_to_index("B"), 5, "=SUM(B2:B5)")
        self.assertFalse(shifted)
        self.assertEqual(r, 5)

        # B5 (row 5, 0-based index 4) referencing B2:B5 (0-based rows 1..4): 4 IS in 1..4 -> shifts to row 6 (index 5)
        c, r, shifted = check_and_guard_circular_reference(col_to_index("B"), 4, "=SUM(B2:B5)")
        self.assertTrue(shifted)
        self.assertEqual(r, 5)

        # 3. calc_apply_conditional_format threshold extraction from range string
        # Never grab '2' or '5' from 'D2:D5 > 0'
        op, thresh = parse_condition_rule("D2:D5 > 0")
        self.assertEqual(op, ">")
        self.assertEqual(thresh, 0.0)

        op, thresh = parse_condition_rule("Highlight cells in D2:D5 if > 0")
        self.assertEqual(op, ">")
        self.assertEqual(thresh, 0.0)

        # Verify D3 (6), D4 (2), D5 (7) all evaluate to True against '> 0'
        doc = mock.MagicMock()
        sheet = mock.MagicMock()
        doc.getSheets.return_value.getByName.return_value = sheet
        cell_range = mock.MagicMock()
        ra = mock.MagicMock()
        ra.StartColumn, ra.StartRow, ra.EndColumn, ra.EndRow = 3, 1, 3, 4  # D2:D5
        cell_range.getRangeAddress.return_value = ra
        sheet.getCellRangeByName.return_value = cell_range

        c_d2 = mock.MagicMock()
        c_d2.getError.return_value = 0
        c_d2.getType.return_value.value = "VALUE"
        c_d2.getValue.return_value = 0.0

        c_d3 = mock.MagicMock()
        c_d3.getError.return_value = 0
        c_d3.getType.return_value.value = "VALUE"
        c_d3.getValue.return_value = 6.0

        c_d4 = mock.MagicMock()
        c_d4.getError.return_value = 0
        c_d4.getType.return_value.value = "VALUE"
        c_d4.getValue.return_value = 2.0

        c_d5 = mock.MagicMock()
        c_d5.getError.return_value = 0
        c_d5.getType.return_value.value = "VALUE"
        c_d5.getValue.return_value = 7.0

        def get_d_cell(col, row):
            if row == 1: return c_d2
            if row == 2: return c_d3
            if row == 3: return c_d4
            return c_d5

        sheet.getCellByPosition.side_effect = get_d_cell

        registry = UniversalActionRegistry()
        cf_res = registry.calc_apply_conditional_format(doc, {
            "sheet_name": "Sheet1",
            "range_address": "D2:D5",
            "condition_rule": "D2:D5 > 0"
        })
        self.assertEqual(cf_res["highlighted_cells"], 3)
        # D2 (0 > 0 is False) did NOT get highlight color
        self.assertNotIn(mock.call("CellBackColor", 0xFFCCCC), c_d2.setPropertyValue.call_args_list)
        # D3 (6 > 0 is True) got highlight color
        c_d3.setPropertyValue.assert_any_call("CellBackColor", 0xFFCCCC)
        # D4 (2 > 0 is True) got highlight color (NOT skipped!)
        c_d4.setPropertyValue.assert_any_call("CellBackColor", 0xFFCCCC)
        # D5 (7 > 0 is True) got highlight color
        c_d5.setPropertyValue.assert_any_call("CellBackColor", 0xFFCCCC)

        # Batch sorting: conditional formatting always runs AFTER generate_table and inject_formula
        batch = [
            {"tool": "calc_apply_conditional_format", "args": {}},
            {"tool": "calc_generate_table", "args": {}},
            {"tool": "calc_inject_formula", "args": {}},
        ]
        sorted_batch = sort_transaction_actions(batch)
        self.assertEqual(sorted_batch[0]["tool"], "calc_generate_table")
        self.assertEqual(sorted_batch[1]["tool"], "calc_inject_formula")
        self.assertEqual(sorted_batch[2]["tool"], "calc_apply_conditional_format")

        # 4. compress_tool_prose strips markdown fences and defaults to clean summary
        summary1 = compress_tool_prose("```json\n", [{"tool": "calc_inject_formula"}])
        self.assertNotIn("```", summary1)
        self.assertNotIn("json", summary1)
        self.assertEqual(summary1, "Executing requested document actions.")

        summary2 = compress_tool_prose("```json\n{\"actions\": []}\n```", [{"tool": "calc_inject_formula"}])
        self.assertNotIn("```", summary2)
        self.assertEqual(summary2, "Executing requested document actions.")

    def test_23_calc_auto_alignment_defenses(self):
        """
        Verifies the 3 architectural defenses:
        1. System prompt rules in dna_personas.py and server.py mandate single-shot calc_generate_table for tables with totals/formulas.
        2. Auto-align row coordinates: =B2-C2 targeting D3 snaps to D2 when D2 is empty.
        3. Auto-align column coordinates: =SUM(B2:B5) targeting C7 snaps to B6, C2:C5 -> C6, D2:D5 -> D6,
           and writes 'TOTAL' into Column A (A6) if empty.
        """
        from actions import (
            UniversalActionRegistry,
            check_row_level_formula_alignment,
            check_vertical_aggregation_alignment,
            is_cell_empty,
        )
        from dna_personas import DNA_PROFILES
        from unittest import mock
        import server

        # 1. System Prompt Rules check
        rule_phrase = "CRITICAL CALC TABLE RULE: Whenever the user asks to create a table AND include formulas or a TOTAL row"
        sp_instr = DNA_PROFILES["Spreadsheet Architect"].system_instruction
        self.assertIn(rule_phrase, sp_instr)

        srv_prompt = server.build_tool_registry_prompt()
        self.assertIn(rule_phrase, srv_prompt)

        # 2. Row-Level Arithmetic Alignment
        # =B2-C2 targeting D3 (col 3, row 2) snaps to D2 (col 3, row 1) when sheet is None or D2 empty
        c, r = check_row_level_formula_alignment(3, 2, "=B2-C2", sheet=None)
        self.assertEqual((c, r), (3, 1))

        # =C2*B2 targeting D3 snaps to D2
        c, r = check_row_level_formula_alignment(3, 2, "=C2*B2", sheet=None)
        self.assertEqual((c, r), (3, 1))

        # =B2-C2 targeting D2 stays D2
        c, r = check_row_level_formula_alignment(3, 1, "=B2-C2", sheet=None)
        self.assertEqual((c, r), (3, 1))

        # Multi-row arithmetic =B2-C3 should NOT snap
        c, r = check_row_level_formula_alignment(3, 2, "=B2-C3", sheet=None)
        self.assertEqual((c, r), (3, 2))

        # Single-cell formula =B2*1.1 should NOT snap
        c, r = check_row_level_formula_alignment(3, 2, "=B2*1.1", sheet=None)
        self.assertEqual((c, r), (3, 2))

        # 3. Column-Level SUM Alignment
        # =SUM(B2:B5) targeting C7 (col 2, row 6) snaps to B6 (col 1, row 5)
        c, r = check_vertical_aggregation_alignment(2, 6, "=SUM(B2:B5)", sheet=None)
        self.assertEqual((c, r), (1, 5))

        # =SUM(C2:C5) targeting D7 (col 3, row 6) snaps to C6 (col 2, row 5)
        c, r = check_vertical_aggregation_alignment(3, 6, "=SUM(C2:C5)", sheet=None)
        self.assertEqual((c, r), (2, 5))

        # =SUM(D2:D5) targeting E7 (col 4, row 6) snaps to D6 (col 3, row 5)
        c, r = check_vertical_aggregation_alignment(4, 6, "=SUM(D2:D5)", sheet=None)
        self.assertEqual((c, r), (3, 5))

        # =AVERAGE(B2:B5) targeting B7 (col 1, row 6) snaps to B6 (col 1, row 5)
        c, r = check_vertical_aggregation_alignment(1, 6, "=AVERAGE(B2:B5)", sheet=None)
        self.assertEqual((c, r), (1, 5))

        # Horizontal range =SUM(B2:D2) targeting E2 (col 4, row 1) should NOT snap
        c, r = check_vertical_aggregation_alignment(4, 1, "=SUM(B2:D2)", sheet=None)
        self.assertEqual((c, r), (4, 1))

        # 4. Live execution through calc_inject_formula with mock sheet
        class CellSlot:
            def __init__(self, c, r):
                self.c = c
                self.r = r
                self.formula = None
                self.string_val = None
                self.val = None
            def setFormula(self, f): self.formula = f
            def setString(self, s): self.string_val = s
            def setValue(self, v): self.val = v
            def getString(self): return self.string_val or ""
            def getFormula(self): return self.formula or ""
            def getValue(self): return self.val if self.val is not None else 0.0

        grid = {}
        def get_mock_cell(c, r):
            if (c, r) not in grid:
                grid[(c, r)] = CellSlot(c, r)
            return grid[(c, r)]

        sheet_mock = mock.MagicMock()
        sheet_mock.getName.return_value = "Sheet1"
        sheet_mock.getCellByPosition.side_effect = get_mock_cell
        sheet_mock.getCellRangeByName.side_effect = lambda n: get_mock_cell(0, 0)

        doc_mock = mock.MagicMock()
        doc_mock.getSheets.return_value.hasByName.return_value = True
        doc_mock.getSheets.return_value.getByName.return_value = sheet_mock
        doc_mock.getCurrentController.return_value.getActiveSheet.return_value = sheet_mock

        reg = UniversalActionRegistry()

        # (a) Row snap test: LLM targets D3 with =B2-C2 -> snaps to D2
        res_row = reg.calc_inject_formula(doc_mock, {"target_cell": "D3", "formula": "=B2-C2"})
        self.assertEqual(res_row["target"], "D2")
        self.assertEqual(grid[(3, 1)].formula, "=B2-C2")

        # (b) Column & Row SUM snap test: LLM targets C7 with =SUM(B2:B5) -> snaps to B6
        # and automatically injects 'TOTAL' into A6 (0, 5)
        res_sum_b = reg.calc_inject_formula(doc_mock, {"target_cell": "C7", "formula": "=SUM(B2:B5)"})
        self.assertEqual(res_sum_b["target"], "B6")
        self.assertEqual(grid[(1, 5)].formula, "=SUM(B2:B5)")
        self.assertEqual(grid[(0, 5)].string_val, "TOTAL")

        # (c) Column C SUM snap: targets D7 with =SUM(C2:C5) -> snaps to C6
        res_sum_c = reg.calc_inject_formula(doc_mock, {"target_cell": "D7", "formula": "=SUM(C2:C5)"})
        self.assertEqual(res_sum_c["target"], "C6")
        self.assertEqual(grid[(2, 5)].formula, "=SUM(C2:C5)")
        # A6 remains "TOTAL"
        self.assertEqual(grid[(0, 5)].string_val, "TOTAL")

        # (d) Column D SUM snap: targets E7 with =SUM(D2:D5) -> snaps to D6
        res_sum_d = reg.calc_inject_formula(doc_mock, {"target_cell": "E7", "formula": "=SUM(D2:D5)"})
        self.assertEqual(res_sum_d["target"], "D6")
        self.assertEqual(grid[(3, 5)].formula, "=SUM(D2:D5)")
        self.assertEqual(grid[(0, 5)].string_val, "TOTAL")

    def test_24_calc_manage_sheets_and_cross_app_fallback(self):
        """
        Verifies:
        1. calc_manage_sheets tool: create, rename, delete, switch, copy, and alias mapping.
        2. Cross-app fallback: writer tools running on Calc documents degrade gracefully.
        3. document_execute_macro sheet-operation interception and safe fallback.
        """
        from actions import UniversalActionRegistry, resolve_calc_document, resolve_writer_document
        from client_bridge import normalize_single_action
        from unittest import mock

        # 1. Alias mapping in normalize_single_action
        a1 = normalize_single_action({"tool": "calc_create_sheet", "sheet_name": "Q1 Report"})
        self.assertEqual(a1["tool"], "calc_manage_sheets")
        self.assertEqual(a1["args"]["action"], "create")
        self.assertEqual(a1["args"]["sheet_name"], "Q1 Report")

        a2 = normalize_single_action({"tool": "rename_sheet", "new_name": "Summary"})
        self.assertEqual(a2["tool"], "calc_manage_sheets")
        self.assertEqual(a2["args"]["action"], "rename")
        self.assertEqual(a2["args"]["new_name"], "Summary")

        a3 = normalize_single_action({"tool": "delete_sheet", "sheet_name": "Temp"})
        self.assertEqual(a3["tool"], "calc_manage_sheets")
        self.assertEqual(a3["args"]["action"], "delete")
        self.assertEqual(a3["args"]["sheet_name"], "Temp")

        a4 = normalize_single_action({"tool": "document_execute_macro", "macro_path": "vnd.sun.star.script:getElementNames"})
        self.assertEqual(a4["tool"], "calc_manage_sheets")

        # 2. calc_manage_sheets operations on mock Calc document
        class MockSheets:
            def __init__(self):
                self._sheets = {}
                self._add_sheet("Sheet1")
            def _add_sheet(self, name):
                s = mock.MagicMock(name=name)
                s.getName.return_value = name
                s.setName.side_effect = lambda new_n, cur_n=name: self._rename(cur_n, new_n)
                self._sheets[name] = s
                return s
            def _rename(self, old_n, new_n):
                if old_n in self._sheets:
                    s = self._sheets.pop(old_n)
                    s.getName.return_value = new_n
                    s.setName.side_effect = lambda n2, cur_n=new_n: self._rename(cur_n, n2)
                    self._sheets[new_n] = s
            def getCount(self):
                return len(self._sheets)
            def getElementNames(self):
                return tuple(self._sheets.keys())
            def hasByName(self, name):
                return name in self._sheets
            def getByName(self, name):
                return self._sheets[name]
            def insertNewByName(self, name, pos):
                self._add_sheet(name)
            def removeByName(self, name):
                del self._sheets[name]
            def copyByName(self, src, dst, pos):
                self._add_sheet(dst)

        mock_sheets = MockSheets()
        doc_calc = mock.MagicMock()
        doc_calc.getSheets.return_value = mock_sheets
        ctrl = mock.MagicMock()
        ctrl.getActiveSheet.return_value = mock_sheets.getByName("Sheet1")
        doc_calc.getCurrentController.return_value = ctrl

        reg = UniversalActionRegistry()

        # (a) Create named sheet
        res_cr = reg.calc_manage_sheets(doc_calc, {"action": "create", "sheet_name": "Sales"})
        self.assertEqual(res_cr["status"], "created")
        self.assertEqual(res_cr["sheet_name"], "Sales")
        self.assertIn("Sales", mock_sheets.getElementNames())
        ctrl.setActiveSheet.assert_called_with(mock_sheets.getByName("Sales"))

        # (b) Create auto-named sheet (no name passed)
        res_auto = reg.calc_manage_sheets(doc_calc, {"action": "create"})
        self.assertEqual(res_auto["status"], "created")
        self.assertEqual(res_auto["sheet_name"], "Sheet3")
        self.assertIn("Sheet3", mock_sheets.getElementNames())

        # (c) Rename sheet
        res_rn = reg.calc_manage_sheets(doc_calc, {"action": "rename", "sheet_name": "Sales", "new_name": "AnnualSales"})
        self.assertEqual(res_rn["status"], "renamed")
        self.assertEqual(res_rn["new_name"], "AnnualSales")
        mock_sheets.getByName("AnnualSales").setName.assert_called_with("AnnualSales")

        # (d) Switch sheet
        res_sw = reg.calc_manage_sheets(doc_calc, {"action": "switch", "sheet_name": "AnnualSales"})
        self.assertEqual(res_sw["status"], "active")
        self.assertEqual(res_sw["active_sheet"], "AnnualSales")
        ctrl.setActiveSheet.assert_called_with(mock_sheets.getByName("AnnualSales"))

        # (e) Delete sheet
        res_del = reg.calc_manage_sheets(doc_calc, {"action": "delete", "sheet_name": "Sheet3"})
        self.assertEqual(res_del["status"], "deleted")
        self.assertEqual(res_del["deleted_sheet"], "Sheet3")
        self.assertNotIn("Sheet3", mock_sheets.getElementNames())

        # (f) Guard delete if only 1 sheet left
        del mock_sheets._sheets["AnnualSales"]
        self.assertEqual(mock_sheets.getCount(), 1)
        with self.assertRaises((RuntimeError, ValueError)):
            reg.calc_manage_sheets(doc_calc, {"action": "delete", "sheet_name": "Sheet1"})

        # 3. Cross-app fallback: writer tools on Calc document
        calc_active_sheet = mock.MagicMock()
        mock_cells = {}
        def get_c(c, r):
            if (c, r) not in mock_cells:
                cell = mock.MagicMock()
                cell.setString = mock.MagicMock()
                cell.setPropertyValue = mock.MagicMock()
                mock_cells[(c, r)] = cell
            return mock_cells[(c, r)]
        calc_active_sheet.getCellByPosition.side_effect = get_c
        ctrl.getActiveSheet.return_value = calc_active_sheet

        mock_sel = mock.MagicMock()
        mock_ra = mock.MagicMock()
        mock_ra.StartColumn = 0
        mock_ra.StartRow = 0
        mock_sel.getRangeAddress.return_value = mock_ra
        ctrl.getSelection.return_value = mock_sel

        # (a) writer_insert_semantic_block fallback in Calc
        markdown_text = "# Executive Summary\nRevenue increased by 15%.\n## Next Steps"
        res_wb = reg.writer_insert_semantic_block(doc_calc, {"text": markdown_text})
        self.assertEqual(res_wb["status"], "OK")
        self.assertEqual(res_wb["fallback"], "calc")
        self.assertEqual(mock_cells[(0, 0)].setString.call_args[0][0], "Executive Summary")
        mock_cells[(0, 0)].setPropertyValue.assert_any_call("CharWeight", 150.0)
        self.assertEqual(mock_cells[(0, 1)].setString.call_args[0][0], "Revenue increased by 15%.")
        self.assertEqual(mock_cells[(0, 2)].setString.call_args[0][0], "Next Steps")

        # (b) writer_search_and_replace fallback in Calc
        replace_desc = mock.MagicMock()
        calc_active_sheet.createReplaceDescriptor.return_value = replace_desc
        calc_active_sheet.replaceAll.return_value = 2
        res_sr = reg.writer_search_and_replace(doc_calc, {"find_text": "foo", "replace_text": "bar"})
        self.assertEqual(res_sr["mutations"], 2)
        self.assertEqual(res_sr["fallback"], "calc")
        replace_desc.setSearchString.assert_called_with("foo")
        replace_desc.setReplaceString.assert_called_with("bar")
        calc_active_sheet.replaceAll.assert_called_with(replace_desc)

        # 4. document_execute_macro interception and safe fallback
        res_macro_sheets = reg.document_execute_macro(doc_calc, {"macro_path": "vnd.sun.star.script:Standard.Module1.getElementNames"})
        self.assertEqual(res_macro_sheets["macro_intercepted"], "calc_manage_sheets")
        self.assertIn("sheets", res_macro_sheets)

        # Non-existent script URI gracefully caught
        doc_calc.getScriptProvider.side_effect = Exception("No script provider")
        res_macro_fail = reg.document_execute_macro(doc_calc, {"macro_path": "vnd.sun.star.script:Standard.Module1.UnknownMacro?language=Basic&location=document"})
        self.assertEqual(res_macro_fail["status"], "warning")
        self.assertFalse(res_macro_fail["macro_executed"])

    def test_25_universal_writer_tools(self):
        """
        Verifies:
        1. Alias mapping for writer_resize_images, writer_insert_table, writer_configure_page_header_footer.
        2. System prompt rule in server.py and dna_personas.py.
        3. writer_resize_images container fitting, aspect ratio, anchor locking, alignment, and placeholder cleanup.
        4. writer_insert_table table creation, relative column widths, Markdown cell formatting, backgrounds, and borders.
        5. writer_configure_page_header_footer running headers, footers, and live dynamic PageNumber/PageCount text fields.
        """
        from actions import UniversalActionRegistry
        from client_bridge import normalize_single_action
        from dna_personas import DNA_PROFILES
        import server
        from unittest import mock

        # 1. Alias normalization in client_bridge & sidebar
        a_img = normalize_single_action({"tool": "resize_images", "width_cm": 7.5})
        self.assertEqual(a_img["tool"], "writer_resize_images")
        self.assertEqual(a_img["args"]["width_cm"], 7.5)

        a_fmt = normalize_single_action({"tool": "normalize_images", "target_scope": "TABLE_ONLY"})
        self.assertEqual(a_fmt["tool"], "writer_resize_images")

        a_tbl = normalize_single_action({"tool": "insert_table", "rows": 3, "cols": 2, "data": []})
        self.assertEqual(a_tbl["tool"], "writer_insert_table")

        a_cr_tbl = normalize_single_action({"tool": "writer_create_table", "rows": 2, "cols": 2, "data": []})
        self.assertEqual(a_cr_tbl["tool"], "writer_insert_table")

        a_ps = normalize_single_action({"tool": "writer_page_setup", "header_left": "Report"})
        self.assertEqual(a_ps["tool"], "writer_configure_page_header_footer")

        a_hf = normalize_single_action({"tool": "writer_header_footer", "footer_center": "Page 1"})
        self.assertEqual(a_hf["tool"], "writer_configure_page_header_footer")

        # 2. System prompt rule check
        prompt_rule = "WRITER LAYOUT & IMAGE RULE: Use `writer_insert_table` to construct any multi-column summary banners"
        self.assertIn(prompt_rule, server.build_tool_registry_prompt())

        # 3. writer_resize_images test
        doc_writer = mock.MagicMock()
        del doc_writer.getSheets  # Mark as Writer document

        # Setup mock graphics
        class MockGraphic:
            def __init__(self, in_table=False, actual_w=3000, actual_h=2000):
                self.ActualSize = mock.MagicMock()
                self.ActualSize.Width = actual_w
                self.ActualSize.Height = actual_h
                self.Width = 0
                self.Height = 0
                self.AnchorType = 0
                self.setSize = mock.MagicMock()
                self.setPropertyValue = mock.MagicMock()
                self._in_table = in_table
                self._anchor = mock.MagicMock()
                if in_table:
                    self._cell = mock.MagicMock()
                    self._cell.getString.return_value = "Inspection: [...ADD PHOTO HERE...]\nRight-click -> Change Picture"
                    self._cell.createReplaceDescriptor = mock.MagicMock()
                    self._cell.replaceAll = mock.MagicMock()
                    self._anchor.Cell = self._cell
                else:
                    self._anchor.Cell = None
            def getAnchor(self):
                return self._anchor
            def supportsService(self, s):
                return "Graphic" in s

        g_table = MockGraphic(in_table=True, actual_w=3000, actual_h=2000)
        g_body = MockGraphic(in_table=False, actual_w=4000, actual_h=3000)

        mock_go = mock.MagicMock()
        mock_go.getElementNames.return_value = ("Image_Table", "Image_Body")
        mock_go.getByName.side_effect = lambda n: g_table if "Table" in n else g_body
        doc_writer.getGraphicObjects.return_value = mock_go
        doc_writer.getDrawPage.return_value.getCount.return_value = 0

        reg = UniversalActionRegistry()

        # Resize ALL images with container fit and aspect ratio
        res_res = reg.writer_resize_images(doc_writer, {
            "target_scope": "ALL",
            "fit_to_container": True,
            "keep_aspect_ratio": True,
            "anchor_as_char": True,
            "align": "CENTER"
        })
        self.assertEqual(res_res["status"], "success")
        self.assertEqual(res_res["images_resized"], 2)
        self.assertEqual(res_res["placeholders_cleaned"], 2)

        # Check g_table dimensions (fitted to uniform 7.5cm x 5.0cm -> 7500 x 5000)
        self.assertEqual(g_table.Width, 7500)
        self.assertEqual(g_table.Height, 5000)
        self.assertEqual(g_table.AnchorType, 1)  # AS_CHARACTER
        g_table._anchor.setPropertyValue.assert_called_with("ParaAdjust", 3)  # CENTER
        g_table._cell.createReplaceDescriptor.assert_called()
        g_table._cell.replaceAll.assert_called()

        # Check g_body dimensions (fitted to uniform 14.0cm width -> 14000 x 10500)
        self.assertEqual(g_body.Width, 14000)
        self.assertEqual(g_body.Height, 10500)

        # 4. writer_insert_table test
        mock_table = mock.MagicMock()
        mock_cells = {}
        def get_tbl_cell(name):
            if name not in mock_cells:
                c = mock.MagicMock()
                c.setString = mock.MagicMock()
                c.setPropertyValue = mock.MagicMock()
                c.getText.return_value = mock.MagicMock()
                mock_cells[name] = c
            return mock_cells[name]
        mock_table.getCellByName.side_effect = get_tbl_cell

        def create_inst(inst_type):
            if "TextTable" in inst_type:
                return mock_table
            f = mock.MagicMock()
            f.setPropertyValue = mock.MagicMock()
            return f
        doc_writer.createInstance.side_effect = create_inst

        mock_text = mock.MagicMock()
        mock_cursor = mock.MagicMock()
        mock_text.createTextCursor.return_value = mock_cursor
        mock_text.createTextCursorByRange.return_value = mock_cursor
        doc_writer.getText.return_value = mock_text

        tbl_data = [
            ["**Finding**", "**Severity**"],
            ["Roof leak on north wall\nNeeds immediate sealing", "High"]
        ]
        res_tbl = reg.writer_insert_table(doc_writer, {
            "rows": 2,
            "cols": 2,
            "data": tbl_data,
            "col_widths_percent": [60, 40],
            "header_bg_hex": "#1E293B",
            "cell_bg_map": {"B2": "#F4F6F8"},
            "border_color_hex": "#CBD5E1",
            "space_after_cm": 0.5
        })
        self.assertEqual(res_tbl["status"], "success")
        self.assertEqual(res_tbl["rows"], 2)
        self.assertEqual(res_tbl["cols"], 2)
        mock_table.initialize.assert_called_with(2, 2)
        mock_text.insertTextContent.assert_called_with(mock_cursor, mock_table, False)
        # Header background applied to A1 and B1
        mock_cells["A1"].setPropertyValue.assert_any_call("BackColor", int("1E293B", 16))
        mock_cells["B1"].setPropertyValue.assert_any_call("BackColor", int("1E293B", 16))
        # Custom cell background applied to B2
        mock_cells["B2"].setPropertyValue.assert_any_call("BackColor", int("F4F6F8", 16))

        # 5. writer_configure_page_header_footer test
        mock_page_style = mock.MagicMock()
        mock_header_text = mock.MagicMock()
        mock_footer_text = mock.MagicMock()
        mock_footer_cursor = mock.MagicMock()
        mock_footer_text.createTextCursor.return_value = mock_footer_cursor
        mock_page_style.HeaderText = mock_header_text
        mock_page_style.FooterText = mock_footer_text

        mock_ps_family = mock.MagicMock()
        mock_ps_family.hasByName.return_value = True
        mock_ps_family.getByName.return_value = mock_page_style

        mock_sf = mock.MagicMock()
        mock_sf.hasByName.return_value = True
        mock_sf.getByName.return_value = mock_ps_family
        doc_writer.getStyleFamilies.return_value = mock_sf

        res_phf = reg.writer_configure_page_header_footer(doc_writer, {
            "header_left": "Acme Corp Inspection",
            "header_right": "CONFIDENTIAL",
            "footer_left": "Inspection Report #42",
            "include_page_numbers": True,
            "page_number_format": "Page X of Y"
        })
        self.assertEqual(res_phf["status"], "success")
        self.assertTrue(res_phf["header_configured"])
        self.assertTrue(res_phf["footer_configured"])
        self.assertTrue(res_phf["live_page_numbers"])
        self.assertTrue(mock_page_style.HeaderIsOn)
        self.assertTrue(mock_page_style.FooterIsOn)
        mock_header_text.setString.assert_called_with("Acme Corp Inspection\t\tCONFIDENTIAL")
        mock_footer_text.insertString.assert_any_call(mock_footer_cursor, "Inspection Report #42", False)
        # Verified dynamic PageNumber and PageCount textfields were inserted into footer
        self.assertEqual(mock_footer_text.insertTextContent.call_count, 2)

    def test_26_page_setup_and_image_percentage_scaling(self):
        """
        Verifies:
        1. Alias mapping for document_configure_page_setup (calc_page_setup, writer_page_setup, set_page_orientation, set_print_margins).
        2. Percentage scaling in writer_resize_images (scale_percent=50, "50%", 0.5, and width_cm="20%").
        3. Safe size extraction fallback chain and graphics_transform_shape routing.
        4. document_configure_page_setup in Writer (Landscape flip, width/height swapping, margin presets).
        5. document_configure_page_setup in Calc (fit_to_pages_wide=1 scaling, centering).
        """
        from actions import UniversalActionRegistry
        from client_bridge import normalize_single_action
        from unittest import mock

        # 1. Alias normalization
        a1 = normalize_single_action({"tool": "writer_page_setup", "orientation": "LANDSCAPE"})
        self.assertEqual(a1["tool"], "document_configure_page_setup")
        self.assertEqual(a1["args"]["orientation"], "LANDSCAPE")

        a2 = normalize_single_action({"tool": "calc_page_setup", "margin_preset": "NARROW"})
        self.assertEqual(a2["tool"], "document_configure_page_setup")

        a3 = normalize_single_action({"tool": "set_page_orientation", "orientation": "PORTRAIT"})
        self.assertEqual(a3["tool"], "document_configure_page_setup")

        a4 = normalize_single_action({"tool": "set_print_margins", "margin_cm": 1.5})
        self.assertEqual(a4["tool"], "document_configure_page_setup")

        a5 = normalize_single_action({"tool": "writer_header_footer", "header_left": "Title"})
        self.assertEqual(a5["tool"], "writer_configure_page_header_footer")

        reg = UniversalActionRegistry()

        # 2. Percentage scaling & fallback chain in writer_resize_images
        doc_writer = mock.MagicMock()
        del doc_writer.getSheets
        del doc_writer.getDrawPages

        class MockImg:
            def __init__(self, w=10000, h=6000):
                self.Width = w
                self.Height = h
                self.ActualSize = mock.MagicMock(Width=w, Height=h)
                self.setSize = mock.MagicMock()
                self.setPropertyValue = mock.MagicMock()
                self._anchor = mock.MagicMock(Cell=None)
            def getAnchor(self):
                return self._anchor
            def getSize(self):
                return mock.MagicMock(Width=self.Width, Height=self.Height)

        img1 = MockImg(10000, 6000)
        img_go = mock.MagicMock()
        img_go.getElementNames.return_value = ("Img1",)
        img_go.getByName.return_value = img1
        doc_writer.getGraphicObjects.return_value = img_go
        doc_writer.getDrawPage.return_value.getCount.return_value = 0

        # Scale by 50%
        res_scale = reg.writer_resize_images(doc_writer, {"scale_percent": 50})
        self.assertEqual(res_scale["status"], "success")
        self.assertEqual(img1.Width, 5000)
        self.assertEqual(img1.Height, 3000)

        # Scale by string "20%" inside width_cm
        res_pct_str = reg.writer_resize_images(doc_writer, {"width_cm": "20%"})
        self.assertEqual(res_pct_str["status"], "success")
        self.assertEqual(img1.Width, 1000)
        self.assertEqual(img1.Height, 600)

        # 3. graphics_transform_shape routes image / percentage scaling directly to writer_resize_images
        res_gt = reg.graphics_transform_shape(doc_writer, {"scale_percent": 50, "shape_name": "ALL"})
        self.assertEqual(res_gt["status"], "success")
        self.assertEqual(res_gt["images_resized"], 1)

        # 4. document_configure_page_setup in Writer
        mock_ps = mock.MagicMock()
        mock_ps.Width = 21000
        mock_ps.Height = 29700
        mock_ps.IsLandscape = False

        mock_ps_fam = mock.MagicMock()
        mock_ps_fam.hasByName.return_value = True
        mock_ps_fam.getByName.return_value = mock_ps

        mock_sf = mock.MagicMock()
        mock_sf.hasByName.return_value = True
        mock_sf.getByName.return_value = mock_ps_fam
        doc_writer.getStyleFamilies.return_value = mock_sf

        # Configure Landscape and Narrow margins
        res_setup_w = reg.document_configure_page_setup(doc_writer, {
            "orientation": "LANDSCAPE",
            "margin_preset": "NARROW",
            "margin_top_cm": 1.2
        })
        self.assertEqual(res_setup_w["status"], "success")
        self.assertEqual(res_setup_w["orientation"], "LANDSCAPE")
        self.assertTrue(mock_ps.IsLandscape)
        # Width and height were swapped so Width > Height
        self.assertEqual(mock_ps.Width, 29700)
        self.assertEqual(mock_ps.Height, 21000)
        # NARROW is 600, overridden top margin is 1200
        self.assertEqual(mock_ps.TopMargin, 1200)
        self.assertEqual(mock_ps.BottomMargin, 600)
        self.assertEqual(mock_ps.LeftMargin, 600)
        self.assertEqual(mock_ps.RightMargin, 600)

        # 5. document_configure_page_setup in Calc
        doc_calc = mock.MagicMock()
        mock_sheet = mock.MagicMock()
        mock_sheet.PageStyle = "Default"
        doc_calc.getSheets.return_value.getCount.return_value = 1
        doc_calc.getSheets.return_value.getByIndex.return_value = mock_sheet
        doc_calc.getCurrentController.return_value.getActiveSheet.return_value = mock_sheet

        mock_calc_ps = mock.MagicMock()
        mock_calc_ps.Width = 21000
        mock_calc_ps.Height = 29700
        mock_calc_ps.IsLandscape = False

        mock_calc_fam = mock.MagicMock()
        mock_calc_fam.hasByName.return_value = True
        mock_calc_fam.getByName.return_value = mock_calc_ps

        mock_calc_sf = mock.MagicMock()
        mock_calc_sf.hasByName.return_value = True
        mock_calc_sf.getByName.return_value = mock_calc_fam
        doc_calc.getStyleFamilies.return_value = mock_calc_sf

        res_setup_c = reg.document_configure_page_setup(doc_calc, {
            "orientation": "LANDSCAPE",
            "margin_preset": "NORMAL"
        })
        self.assertEqual(res_setup_c["status"], "success")
        self.assertTrue(res_setup_c["is_calc"])
        # Calc default fit to 1 page wide and horizontally centered
        self.assertEqual(mock_calc_ps.ScaleToPagesX, 1)
        self.assertTrue(mock_calc_ps.CenterHorizontally)
        self.assertEqual(mock_calc_ps.LeftMargin, 2000)

    def test_calc_generate_table_autoroutes_to_writer_and_vice_versa(self):
        """
        Validates Issue 1:
        - When calc_generate_table is invoked on a Writer document, it auto-routes to writer_insert_table
          with headers prepended to data, without raising 'Active document does not support Calc sheets.'
        - When writer_insert_table is invoked on a Calc document, it auto-routes to calc_generate_table.
        """
        from unittest.mock import MagicMock
        from actions import UniversalActionRegistry
        reg = UniversalActionRegistry(None)

        # 1. Writer Document Mock
        doc_writer = MagicMock()
        doc_writer.supportsService.side_effect = lambda s: s == "com.sun.star.text.TextDocument"
        # Mock Text & Table creation
        mock_text = MagicMock()
        doc_writer.getText.return_value = mock_text
        del doc_writer.getSheets  # Writer document does not have getSheets

        mock_table = MagicMock()
        doc_writer.createInstance.return_value = mock_table
        mock_cell = MagicMock()
        mock_cell.getText.return_value.createTextCursor.return_value = MagicMock()
        mock_table.getCellByName.return_value = mock_cell

        # Invoke calc_generate_table on Writer doc
        calc_args = {
            "headers": ["Photo", "Caption"],
            "matrix_data": [["[ ADD PHOTO ]", "Image 1"]]
        }
        res_writer = reg.calc_generate_table(doc_writer, calc_args)
        self.assertEqual(res_writer["status"], "success")
        self.assertEqual(res_writer["routed_to"], "writer_insert_table")
        self.assertIn("writer_insert_table", res_writer["message"])
        self.assertEqual(res_writer["rows"], 2)
        self.assertEqual(res_writer["cols"], 2)
        mock_table.initialize.assert_called_with(2, 2)

        # 2. Calc Document Mock
        doc_calc = MagicMock()
        doc_calc.supportsService.side_effect = lambda s: s == "com.sun.star.sheet.SpreadsheetDocument"
        mock_sheet = MagicMock()
        mock_sheets = MagicMock()
        mock_sheets.getCount.return_value = 1
        mock_sheets.getByIndex.return_value = mock_sheet
        doc_calc.getSheets.return_value = mock_sheets
        mock_sheet.getName.return_value = "Sheet1"
        mock_cell_calc = MagicMock()
        mock_sheet.getCellByPosition.return_value = mock_cell_calc

        # Invoke writer_insert_table on Calc doc
        writer_args = {
            "rows": 2,
            "cols": 2,
            "data": [["Col1", "Col2"], ["Val1", "Val2"]]
        }
        res_calc = reg.writer_insert_table(doc_calc, writer_args)
        self.assertEqual(res_calc["routed_to"], "calc_generate_table")
        self.assertIn("calc_generate_table", res_calc["message"])
        self.assertEqual(res_calc["rows"], 2)

    def test_json_action_extractor_with_square_brackets(self):
        """
        Validates Issue 2:
        - Ensures '[ ADD PHOTO ]' inside strings does NOT break the JSON extractor.
        - Ensures raw array format '[{"tool": ...}]' is properly extracted.
        - Ensures display text cleaner does NOT strip words like '[ ADD PHOTO ]'.
        """
        from actions import extract_action_packet, compress_tool_prose
        prompt_with_photo = (
            "Here is the plan for [ ADD PHOTO ] in your document:\n"
            "||\n"
            "[\n"
            "  {\n"
            "    \"tool\": \"writer_configure_page_header_footer\",\n"
            "    \"args\": {\"header_left\": \"Report\", \"include_page_numbers\": true}\n"
            "  },\n"
            "  {\n"
            "    \"tool\": \"writer_insert_table\",\n"
            "    \"args\": {\"rows\": 3, \"cols\": 2, \"data\": [[\"Col1\", \"Col2\"], [\"[ ADD PHOTO ]\", \"Notes\"]]}\n"
            "  }\n"
            "]\n"
            "||"
        )
        res = extract_action_packet(prompt_with_photo)
        self.assertIsNotNone(res)
        pkt, clean_text = res
        actions = pkt.get("actions", [])
        self.assertEqual(len(actions), 2)
        self.assertEqual(actions[0]["tool"], "writer_configure_page_header_footer")
        self.assertEqual(actions[1]["tool"], "writer_insert_table")
        self.assertEqual(actions[1]["args"]["data"][1][0], "[ ADD PHOTO ]")

        # Test prose cleaning: clean_text preserves [ ADD PHOTO ]
        self.assertIn("[ ADD PHOTO ]", clean_text)
        # When len(actions) > 0, candidate with [ ADD PHOTO ] returns 'Executing requested document actions.'
        comp = compress_tool_prose("Please check [ ADD PHOTO ] and verify [ , , ] and [  ] table.", actions)
        self.assertEqual(comp, "Executing requested document actions.")

        # Test bracket shell stripping on normal prose without [ ADD PHOTO ]
        comp_clean = compress_tool_prose("Configured document header and inserted table [ , , ].", actions)
        self.assertEqual(comp_clean, "Configured document header and inserted table.")
        self.assertNotIn("[ , , ]", comp_clean)

    def test_system_prompt_writer_header_footer_table_reinforcement(self):
        """
        Validates Issue 3:
        - Confirms server tool definitions Rule 12 contains writer_configure_page_header_footer
          and writer_insert_table.
        - Confirms Default Assistant DNA persona contains the explicit example.
        - Confirms schema placeholders <USER_HEADER_TEXT> and no dummy strings.
        """
        from dna_personas import get_persona
        from server import format_tool_definitions

        defs = format_tool_definitions()
        self.assertIn("writer_configure_page_header_footer", defs)
        self.assertIn("writer_insert_table", defs)
        self.assertIn("WRITER HEADER/FOOTER + TABLE RULE", defs)
        self.assertIn("<USER_HEADER_TEXT>", defs)
        self.assertIn("<ROW1_COL1>", defs)
        self.assertIn("NEVER copy placeholder strings from tool documentation", defs)
        self.assertNotIn("Confidential Report", defs)
        self.assertNotIn("Pending verification", defs)
        self.assertNotIn("Image description", defs)

        p = get_persona("Default Assistant")
        self.assertNotIn("Comms Cupboard Fire Stopping", p.system_instruction)
        self.assertNotIn("Site_Inspection.pdf", p.system_instruction)
        self.assertNotIn("Confidential Report", p.system_instruction)
        self.assertNotIn("Pending verification", p.system_instruction)
        self.assertNotIn("Image description", p.system_instruction)

        sa = get_persona("Spreadsheet Architect")
        self.assertIn("Q4_Summary", sa.system_instruction)
        self.assertNotIn("Data Snag", sa.system_instruction)

    def test_writer_table_aliases_and_prompt_echo_suppression(self):
        """
        Validates:
        - writer_insert_table accepts data aliases (matrix_data, cells, content) and prepends headers.
        - writer_configure_page_header_footer accepts aliases (header_text, header, title).
        - compress_tool_prose suppresses prompt echoing ('And Column 2 in all 3 rows says "[ ADD PHOTO ]".').
        """
        from unittest.mock import MagicMock
        from actions import UniversalActionRegistry, compress_tool_prose
        reg = UniversalActionRegistry(None)

        doc_writer = MagicMock()
        doc_writer.supportsService.side_effect = lambda s: s == "com.sun.star.text.TextDocument"
        doc_writer.getText.return_value = MagicMock()
        del doc_writer.getSheets
        mock_table = MagicMock()
        doc_writer.createInstance.return_value = mock_table
        mock_table.getCellByName.return_value = MagicMock()

        # 1. Parameter aliases in writer_insert_table: matrix_data + column_headers
        res = reg.writer_insert_table(doc_writer, {
            "column_headers": ["Photo", "Caption"],
            "matrix_data": [["[ ADD PHOTO ]", "Sample caption"]],
            "header_bg_hex": "#1E293B"
        })
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["rows"], 2)
        self.assertEqual(res["cols"], 2)
        mock_table.initialize.assert_called_with(2, 2)

        # 2. Dynamic row/col calculation when omitted
        res2 = reg.writer_insert_table(doc_writer, {
            "cells": [["A", "B", "C"], ["D", "E", "F"]]
        })
        self.assertEqual(res2["rows"], 2)
        self.assertEqual(res2["cols"], 3)

        # 3. Parameter aliases in writer_configure_page_header_footer
        ps = MagicMock()
        sf = MagicMock()
        sf.hasByName.return_value = True
        sf.getByName.return_value.hasByName.return_value = True
        sf.getByName.return_value.getByName.return_value = ps
        doc_writer.getStyleFamilies.return_value = sf
        h_text_mock = MagicMock()
        ps.HeaderText = h_text_mock

        res_hf = reg.writer_configure_page_header_footer(doc_writer, {
            "header_text": "Executive Summary"
        })
        self.assertTrue(res_hf["header_configured"])
        h_text_mock.setString.assert_called_with("Executive Summary\t\t")

        # 4. Prompt echo suppression
        user_prompt = "Create a 3x2 table. And Column 2 in all 3 rows says \"[ ADD PHOTO ]\"."
        echo_prose = "And Column 2 in all 3 rows says \"[ ADD PHOTO ]\"."
        summary = compress_tool_prose(echo_prose, [{"tool": "writer_insert_table"}], user_prompt=user_prompt)
        self.assertEqual(summary, "Executing requested document actions.")

    def test_writer_insert_table_shapes_colors_and_pipe_emdash_preservation(self):
        """
        Validates:
        1. All 5 LLM data shapes (2D, list of dicts, separate cols, columns array, 1D list) normalize correctly.
        2. Pipe '|' and em-dash '—' strings are preserved with 100% fidelity.
        3. Dark text color (0x1E293B) is explicitly set on cells with light backgrounds.
        4. Row 0 is NOT bolded or centered unless headers is explicitly provided.
        5. generate_fallback_execution_packet populates Column 1 from prompt items.
        """
        from unittest.mock import MagicMock
        from actions import UniversalActionRegistry, normalize_table_data
        from server import generate_fallback_execution_packet, extract_action_packet
        reg = UniversalActionRegistry(None)

        # 1. Test normalize_table_data shapes
        # Shape A: List of dicts
        s_dicts = [{"col1": "Item #1 — Flat Front Doors (BUJOR | High)", "col2": "[ ADD PHOTO ]"},
                   {"col1": "Item #2 — Window Seals | Med", "col2": "[ ADD PHOTO ]"}]
        mat_a, r_a, c_a, h_a = normalize_table_data({"data": s_dicts})
        self.assertEqual(r_a, 2)
        self.assertEqual(c_a, 2)
        self.assertFalse(h_a)
        self.assertEqual(mat_a[0][0], "Item #1 — Flat Front Doors (BUJOR | High)")
        self.assertEqual(mat_a[0][1], "[ ADD PHOTO ]")

        # Shape B: Separate columns
        mat_b, r_b, c_b, h_b = normalize_table_data({
            "column_1": ["Item #1 — Doors", "Item #2 — Windows"],
            "column_2": ["[ ADD PHOTO ]", "[ ADD PHOTO ]"]
        })
        self.assertEqual(r_b, 2)
        self.assertEqual(c_b, 2)
        self.assertEqual(mat_b[1][0], "Item #2 — Windows")

        # Shape C: 1D list with rows=3, cols=2
        mat_c, r_c, c_c, h_c = normalize_table_data({
            "data": ["Item 1", "Item 2", "Item 3"],
            "rows": 3,
            "cols": 2,
            "column_2": "[ ADD PHOTO ]"
        })
        self.assertEqual(r_c, 3)
        self.assertEqual(c_c, 2)
        self.assertEqual(mat_c[0][1], "[ ADD PHOTO ]")

        # 2. Test UNO execution & dark font color + no bold/center when headers is False
        doc_writer = MagicMock()
        doc_writer.supportsService.side_effect = lambda s: s == "com.sun.star.text.TextDocument"
        doc_writer.getText.return_value = MagicMock()
        del doc_writer.getSheets
        mock_table = MagicMock()
        doc_writer.createInstance.return_value = mock_table

        cells_dict = {}
        def get_cell(name):
            if name not in cells_dict:
                c = MagicMock()
                cur = MagicMock()
                c.getText.return_value.createTextCursor.return_value = cur
                cells_dict[name] = (c, cur)
            return cells_dict[name][0]
        mock_table.getCellByName.side_effect = get_cell

        res = reg.writer_insert_table(doc_writer, {
            "data": s_dicts
        })
        self.assertEqual(res["status"], "success")

        # Verify cell A1
        cell_a1, cur_a1 = cells_dict["A1"]
        cell_a1.setString.assert_called_with("Item #1 — Flat Front Doors (BUJOR | High)")
        cur_a1.setPropertyValue.assert_any_call("CharColor", 0x1E293B)
        cur_a1.setPropertyValue.assert_any_call("CharWeight", 100.0)
        cur_a1.setPropertyValue.assert_any_call("ParaAdjust", 0)

        # 3. Test generate_fallback_execution_packet extracts item descriptions into Column 1
        test_prompt = (
            "Create a header with 'PROJECT AETHEL — SITE INSPECTION' and insert a 3x2 table.\n"
            "Item #1 — Flat Front Doors (Contractor: BUJOR | Priority: High)\n"
            "Item #2 — Balcony Railing (Contractor: ACME | Priority: Low)\n"
            "Item #3 — Kitchen Splashback (Contractor: BUJOR | Priority: Urgent)\n"
            "And Column 2 in all 3 rows says \"[ ADD PHOTO ]\"."
        )
        fb_raw = generate_fallback_execution_packet(test_prompt)
        self.assertIsNotNone(fb_raw)
        fb_res = extract_action_packet(fb_raw)
        fb_pkt = fb_res[0] if isinstance(fb_res, tuple) else fb_res
        fb_actions = fb_pkt["actions"]
        self.assertEqual(len(fb_actions), 2)
        tbl_action = fb_actions[1]
        self.assertEqual(tbl_action["tool"], "writer_insert_table")
        tbl_data = tbl_action["args"]["data"]
        self.assertEqual(len(tbl_data), 3)
        self.assertIn("Item #1", tbl_data[0][0])
        self.assertIn("BUJOR", tbl_data[0][0])
        self.assertEqual(tbl_data[0][1], "[ ADD PHOTO ]")
        self.assertIn("Item #2", tbl_data[1][0])
        self.assertEqual(tbl_data[1][1], "[ ADD PHOTO ]")

    def test_image_resize_aspect_ratio_padding_page_setup_and_row0_header_guard(self):
        """
        Validates:
        1. writer_resize_images preserves true portrait bitmap aspect ratio by default (keep_aspect_ratio=True).
        2. writer_resize_images applies padding/spacing (padding_mm=2.0 -> 200 units, cell padding 150).
        3. writer_resize_images delegates page setup and ensure_page_setup_if_requested appends page setup.
        4. writer_insert_table treats Row 0 as normal data row if it matches "Item #1" / "1.".
        """
        from actions import UniversalActionRegistry, ensure_page_setup_if_requested
        from unittest.mock import MagicMock

        registry = UniversalActionRegistry()

        # 1. Test image resize with portrait graphic
        mock_doc = MagicMock()
        mock_doc.getText.return_value = MagicMock()
        del mock_doc.getSheets
        mock_doc.getDrawPage.return_value.getCount.return_value = 0

        mock_style = MagicMock()
        mock_style.Width = 21000
        mock_style.Height = 29700
        mock_sf = MagicMock()
        mock_sf.hasByName.return_value = True
        mock_sf.getByName.return_value.hasByName.return_value = True
        mock_sf.getByName.return_value.getByName.return_value = mock_style
        mock_doc.getStyleFamilies.return_value = mock_sf

        # Mock Graphic object with true portrait pixel size (3000x4000, 3:4 portrait)
        mock_graphic_obj = MagicMock()
        mock_graphic_obj.SizePixel.Width = 3000
        mock_graphic_obj.SizePixel.Height = 4000

        mock_image = MagicMock()
        mock_image.Graphic = mock_graphic_obj
        mock_image.Width = 8000
        mock_image.Height = 8000  # Previously distorted/square
        mock_image.ActualSize.Width = 3000
        mock_image.ActualSize.Height = 4000

        mock_anchor = MagicMock()
        mock_cell = MagicMock()
        mock_anchor.Cell = mock_cell
        mock_image.getAnchor.return_value = mock_anchor

        mock_go = MagicMock()
        mock_go.getElementNames.return_value = ["Image1"]
        mock_go.getByName.return_value = mock_image
        mock_doc.getGraphicObjects.return_value = mock_go

        # Run 50% resize with orientation and margins
        res = registry.writer_resize_images(mock_doc, {
            "scale_percent": 50,
            "orientation": "LANDSCAPE",
            "margin_preset": "NARROW"
        })
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["images_resized"], 1)
        self.assertTrue(res["keep_aspect_ratio"])
        self.assertEqual(res["padding_mm"], 2.0)

        # Width was 8000 * 0.5 = 4000; Height should be derived from 4/3 aspect ratio = 5333
        self.assertEqual(mock_image.Width, 4000)
        self.assertEqual(mock_image.Height, 5333)

        # Check padding applied to graphic
        self.assertEqual(mock_image.TopMargin, 200)
        self.assertEqual(mock_image.BottomMargin, 200)
        self.assertEqual(mock_image.LeftMargin, 200)
        self.assertEqual(mock_image.RightMargin, 200)

        # Check cell padding applied
        mock_cell.setPropertyValue.assert_any_call("TopBorderDistance", 150)
        mock_cell.setPropertyValue.assert_any_call("BottomBorderDistance", 150)

        # Check paragraph spacing applied
        mock_anchor.setPropertyValue.assert_any_call("ParaTopMargin", 200)
        mock_anchor.setPropertyValue.assert_any_call("ParaBottomMargin", 200)

        # 2. Test ensure_page_setup_if_requested
        actions_list = [{"tool": "writer_resize_images", "args": {"scale_percent": 50}}]
        prompt = "Resize all images to 50%, flip the page orientation to landscape, and set narrow print margins"
        updated_actions = ensure_page_setup_if_requested(actions_list, prompt)
        self.assertEqual(len(updated_actions), 2)
        self.assertEqual(updated_actions[1]["tool"], "document_configure_page_setup")
        self.assertEqual(updated_actions[1]["args"]["orientation"], "LANDSCAPE")
        self.assertEqual(updated_actions[1]["args"]["margin_preset"], "NARROW")

        # 3. Test Row 0 header guard in writer_insert_table
        table_doc = MagicMock()
        mock_tbl = MagicMock()
        table_doc.createInstance.return_value = mock_tbl
        del table_doc.getSheets

        cells = {}
        for row_idx in range(1, 4):
            for col_idx in ("A", "B"):
                c_key = f"{col_idx}{row_idx}"
                c_m = MagicMock()
                cur_m = MagicMock()
                t_m = MagicMock()
                t_m.createTextCursor.return_value = cur_m
                c_m.getText.return_value = t_m
                cells[c_key] = (c_m, cur_m)

        mock_tbl.getCellByName.side_effect = lambda name: cells.get(name, (MagicMock(), MagicMock()))[0]

        tbl_res = registry.writer_insert_table(table_doc, {
            "rows": 3,
            "cols": 2,
            "headers": ["Item #1 — Doors", "[ ADD PHOTO ]"],
            "data": [
                ["Item #2 — Balcony", "[ ADD PHOTO ]"],
                ["Item #3 — Kitchen", "[ ADD PHOTO ]"]
            ],
            "header_bg_hex": "#1E293B"
        })
        self.assertEqual(tbl_res["status"], "success")

        # Cell A1 must be styled as a regular data row (not bold, not centered, no dark header background)
        c_a1, cur_a1 = cells["A1"]
        c_a1.setString.assert_called_with("Item #1 — Doors")
        cur_a1.setPropertyValue.assert_any_call("CharWeight", 100.0)
        cur_a1.setPropertyValue.assert_any_call("ParaAdjust", 0)

        # Cell B1 must also be left-aligned with regular weight
        c_b1, cur_b1 = cells["B1"]
        c_b1.setString.assert_called_with("[ ADD PHOTO ]")
        cur_b1.setPropertyValue.assert_any_call("CharWeight", 100.0)
        cur_b1.setPropertyValue.assert_any_call("ParaAdjust", 0)

    def test_33_writer_format_text_and_fallbacks(self):
        from unittest.mock import MagicMock
        from actions import UniversalActionRegistry
        from server import generate_fallback_execution_packet

        registry = UniversalActionRegistry()

        # 1. Test writer_format_text with target_text in Writer
        writer_doc = MagicMock()
        del writer_doc.getSheets  # Mark as Writer doc
        mock_search = MagicMock()
        writer_doc.createSearchDescriptor.return_value = mock_search

        mock_match = MagicMock()
        mock_matches = MagicMock()
        mock_matches.getCount.return_value = 1
        mock_matches.getByIndex.return_value = mock_match
        writer_doc.findAll.return_value = mock_matches

        res = registry.writer_format_text(writer_doc, {
            "target_text": "**Comms Cupboard Fire Stopping**",
            "bold": True,
            "italic": True,
            "font_color_hex": "#1E293B"
        })
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["occurrences_formatted"], 1)
        mock_search.setSearchString.assert_called_with("Comms Cupboard Fire Stopping")
        mock_match.setPropertyValue.assert_any_call("CharWeight", 150.0)
        mock_match.setPropertyValue.assert_any_call("CharPosture", 2)
        mock_match.setPropertyValue.assert_any_call("CharColor", 0x1E293B)

        # 2. Test writer_format_text with selection
        sel_doc = MagicMock()
        del sel_doc.getSheets
        mock_sel = MagicMock()
        mock_sel.getCount.return_value = 1
        mock_range = MagicMock()
        mock_sel.getByIndex.return_value = mock_range
        sel_doc.getCurrentSelection.return_value = mock_sel

        sel_res = registry.writer_format_text(sel_doc, {
            "bold": True,
            "underline": True,
            "font_size": 14.0
        })
        self.assertEqual(sel_res["status"], "success")
        mock_range.setPropertyValue.assert_any_call("CharWeight", 150.0)
        mock_range.setPropertyValue.assert_any_call("CharUnderline", 1)
        mock_range.setPropertyValue.assert_any_call("CharHeight", 14.0)

        # 3. Test writer_search_and_replace with **bold** markdown stripping
        sr_doc = MagicMock()
        del sr_doc.getSheets
        sr_desc = MagicMock()
        sr_doc.createReplaceDescriptor.return_value = sr_desc
        sr_doc.replaceAll.return_value = 1

        # Configure search descriptor for post-replacement formatting
        sr_search = MagicMock()
        sr_doc.createSearchDescriptor.return_value = sr_search
        sr_found = MagicMock()
        sr_found.getCount.return_value = 1
        sr_match = MagicMock()
        sr_found.getByIndex.return_value = sr_match
        sr_doc.findAll.return_value = sr_found

        sr_res = registry.writer_search_and_replace(sr_doc, {
            "search_string": "Old Text",
            "replace_string": "**New Important Text**"
        })
        self.assertEqual(sr_res["status"], "success")
        # Ensure literal asterisks were stripped before replacing in document
        sr_desc.setReplaceString.assert_called_with("New Important Text")
        sr_match.setPropertyValue.assert_any_call("CharWeight", 150.0)

        # 4. Test generate_fallback_execution_packet for bold prompt
        bold_prompt = "Comms Cupboard Fire Stopping make it bold"
        packet = generate_fallback_execution_packet(bold_prompt)
        self.assertIsNotNone(packet)
        self.assertIn("writer_format_text", packet)
        self.assertIn("Comms Cupboard Fire Stopping", packet)
        self.assertIn('"bold": true', packet)

    def test_34_named_colors_document_save_and_export(self):
        from unittest.mock import MagicMock
        from actions import UniversalActionRegistry, parse_color_int
        from server import generate_fallback_execution_packet
        import os

        registry = UniversalActionRegistry()

        # 1. Test named color parsing
        self.assertEqual(parse_color_int("red"), 0xDC2626)
        self.assertEqual(parse_color_int("orange"), 0xEA580C)
        self.assertEqual(parse_color_int("blue"), 0x1D4ED8)
        self.assertEqual(parse_color_int("green"), 0x16A34A)
        self.assertEqual(parse_color_int("black"), 0x000000)
        self.assertEqual(parse_color_int("white"), 0xFFFFFF)
        self.assertEqual(parse_color_int("#1E293B"), 0x1E293B)

        # 2. Test writer_format_text with color="orange"
        writer_doc = MagicMock()
        del writer_doc.getSheets
        mock_search = MagicMock()
        writer_doc.createSearchDescriptor.return_value = mock_search
        mock_match = MagicMock()
        mock_matches = MagicMock()
        mock_matches.getCount.return_value = 1
        mock_matches.getByIndex.return_value = mock_match
        writer_doc.findAll.return_value = mock_matches

        res = registry.writer_format_text(writer_doc, {
            "text": "Priority: High",
            "color": "orange",
            "bold": True
        })
        self.assertEqual(res["status"], "success")
        mock_match.setPropertyValue.assert_any_call("CharColor", 0xEA580C)
        mock_match.setPropertyValue.assert_any_call("CharWeight", 150.0)

        # 3. Test document_export_target on unsaved Writer document
        unsaved_doc = MagicMock()
        del unsaved_doc.getSheets
        unsaved_doc.hasLocation.return_value = False
        unsaved_doc.supportsService.side_effect = lambda s: "TextDocument" in s

        exp_res = registry.document_export_target(unsaved_doc, {
            "export_path": "Inspection_Report.pdf",
            "format_type": "PDF"
        })
        self.assertEqual(exp_res["status"], "success")
        self.assertTrue(exp_res["exported"])
        self.assertTrue(exp_res["path"].endswith("Inspection_Report.pdf"))
        unsaved_doc.storeToURL.assert_called_once()
        exp_props = unsaved_doc.storeToURL.call_args[0][1]
        exp_dict = {getattr(p, "Name", None): getattr(p, "Value", None) for p in exp_props}
        self.assertEqual(exp_dict.get("FilterName"), "writer_pdf_Export")
        self.assertEqual(exp_dict.get("Overwrite"), True)

        # 4. Test document_save on saved document (calls doc.store() directly as in Ctrl+S)
        saved_doc = MagicMock()
        del saved_doc.getSheets
        saved_doc.hasLocation.return_value = True
        saved_doc.getLocation.return_value = "file:///C:/Users/Test/Docs/Report.docx"

        save_res = registry.document_save(saved_doc, {})
        self.assertEqual(save_res["status"], "success")
        self.assertEqual(save_res["action"], "store")
        saved_doc.store.assert_called_once()

        # In-place save with generic name "document" or empty folder_path
        saved_doc.store.reset_mock()
        save_gen_res = registry.document_save(saved_doc, {"file_name": "document", "folder_path": ""})
        self.assertEqual(save_gen_res["status"], "success")
        self.assertEqual(save_gen_res["action"], "store")
        saved_doc.store.assert_called_once()

        # 5. Test document_save on unsaved document (calls doc.storeAsURL() with FilterName and Overwrite=True)
        new_doc = MagicMock()
        del new_doc.getSheets
        new_doc.hasLocation.return_value = False
        new_doc.supportsService.side_effect = lambda s: "TextDocument" in s

        new_save_res = registry.document_save(new_doc, {"file_name": "NewReport"})
        self.assertEqual(new_save_res["status"], "success")
        self.assertEqual(new_save_res["action"], "storeAsURL")
        self.assertTrue(new_save_res["path"].endswith("NewReport.docx"))
        new_doc.storeAsURL.assert_called_once()
        save_props = new_doc.storeAsURL.call_args[0][1]
        save_dict = {getattr(p, "Name", None): getattr(p, "Value", None) for p in save_props}
        self.assertEqual(save_dict.get("FilterName"), "MS Word 2007 XML")
        self.assertEqual(save_dict.get("Overwrite"), True)

        # 5b. Test document_save on Calc document
        calc_doc = MagicMock()
        calc_doc.getSheets.return_value = MagicMock()
        calc_doc.hasLocation.return_value = False
        calc_doc.supportsService.side_effect = lambda s: "SpreadsheetDocument" in s

        calc_save_res = registry.document_save(calc_doc, {"file_name": "Budget"})
        self.assertEqual(calc_save_res["status"], "success")
        self.assertTrue(calc_save_res["path"].endswith("Budget.xlsx"))
        calc_doc.storeAsURL.assert_called_once()
        c_props = calc_doc.storeAsURL.call_args[0][1]
        c_dict = {getattr(p, "Name", None): getattr(p, "Value", None) for p in c_props}
        self.assertEqual(c_dict.get("FilterName"), "Calc MS Excel 2007 XML")
        self.assertEqual(c_dict.get("Overwrite"), True)

        # 5c. Test fallback to storeToURL if storeAsURL raises an exception
        fail_as_url_doc = MagicMock()
        del fail_as_url_doc.getSheets
        fail_as_url_doc.hasLocation.return_value = False
        fail_as_url_doc.supportsService.side_effect = lambda s: "TextDocument" in s
        fail_as_url_doc.storeAsURL.side_effect = Exception("Access denied or locked")

        fallback_res = registry.document_save(fail_as_url_doc, {"file_name": "FallbackReport"})
        self.assertEqual(fallback_res["status"], "success")
        self.assertEqual(fallback_res["action"], "storeToURL")
        fail_as_url_doc.storeToURL.assert_called_once()

        # 5d. Test open .docx document in-place save (doc.store())
        docx_doc = MagicMock()
        del docx_doc.getSheets
        docx_doc.hasLocation.return_value = True
        docx_doc.getLocation.return_value = "file:///C:/Users/Test/Docs/Site_Inspection.docx"

        # In-place save with same name or no name
        docx_res = registry.document_save(docx_doc, {})
        self.assertEqual(docx_res["action"], "store")
        docx_doc.store.assert_called_once()

        docx_doc.store.reset_mock()
        docx_same_res = registry.document_save(docx_doc, {"file_name": "Site_Inspection.docx"})
        self.assertEqual(docx_same_res["action"], "store")
        docx_doc.store.assert_called_once()

        # In-place save with stem only
        docx_doc.store.reset_mock()
        docx_stem_res = registry.document_save(docx_doc, {"file_name": "Site_Inspection"})
        self.assertEqual(docx_stem_res["action"], "store")
        docx_doc.store.assert_called_once()

        # 5e. Test open .docx document saved under new name preserves .docx and "MS Word 2007 XML"
        docx_saveas_res = registry.document_save(docx_doc, {"file_name": "Site_Inspection_Final"})
        self.assertEqual(docx_saveas_res["action"], "storeAsURL")
        self.assertTrue(docx_saveas_res["path"].endswith("Site_Inspection_Final.docx"))
        docx_doc.storeAsURL.assert_called_once()
        docx_props = docx_doc.storeAsURL.call_args[0][1]
        docx_dict = {getattr(p, "Name", None): getattr(p, "Value", None) for p in docx_props}
        self.assertEqual(docx_dict.get("FilterName"), "MS Word 2007 XML")
        self.assertEqual(docx_dict.get("Overwrite"), True)

        # 5f. Test open .xlsx document in-place and save as
        xlsx_doc = MagicMock()
        xlsx_doc.getSheets.return_value = MagicMock()
        xlsx_doc.hasLocation.return_value = True
        xlsx_doc.getLocation.return_value = "file:///C:/Users/Test/Docs/Budget_2026.xlsx"

        xlsx_res = registry.document_save(xlsx_doc, {"file_name": "Budget_2026"})
        self.assertEqual(xlsx_res["action"], "store")
        xlsx_doc.store.assert_called_once()

        xlsx_saveas_res = registry.document_save(xlsx_doc, {"file_name": "Budget_2026_Revised"})
        self.assertEqual(xlsx_saveas_res["action"], "storeAsURL")
        self.assertTrue(xlsx_saveas_res["path"].endswith("Budget_2026_Revised.xlsx"))
        xlsx_doc.storeAsURL.assert_called_once()
        xlsx_props = xlsx_doc.storeAsURL.call_args[0][1]
        xlsx_dict = {getattr(p, "Name", None): getattr(p, "Value", None) for p in xlsx_props}
        self.assertEqual(xlsx_dict.get("FilterName"), "Calc MS Excel 2007 XML")
        self.assertEqual(xlsx_dict.get("Overwrite"), True)

        # 5g. Test explicit extension overrides
        doc_explicit = MagicMock()
        del doc_explicit.getSheets
        doc_explicit.hasLocation.return_value = False
        doc_save_doc = registry.document_save(doc_explicit, {"file_name": "Legacy.doc"})
        self.assertTrue(doc_save_doc["path"].endswith("Legacy.doc"))
        doc_props = doc_explicit.storeAsURL.call_args[0][1]
        doc_dict = {getattr(p, "Name", None): getattr(p, "Value", None) for p in doc_props}
        self.assertEqual(doc_dict.get("FilterName"), "MS Word 97")
        self.assertEqual(doc_dict.get("Overwrite"), True)

        # 6. Test fallback packet generation for save and export
        save_pkt = generate_fallback_execution_packet("please save document as Project_Plan")
        self.assertIsNotNone(save_pkt)
        self.assertIn("document_save", save_pkt)
        self.assertIn("Project_Plan", save_pkt)

        exp_pkt = generate_fallback_execution_packet("export to pdf Project_Plan")
        self.assertIsNotNone(exp_pkt)
        self.assertIn("document_export_target", exp_pkt)
        self.assertIn("Project_Plan.pdf", exp_pkt)

    def test_35_compound_actions_banner_merge_and_docx_safeguards(self):
        """
        Tests the 4 exact bugfixes:
        1. writer_insert_table prepending headers, row1/row2 support, auto-merge banner row 0 (A1:B1), and Row 1+ metadata styling.
        2. Image vertical stacking in table cells with >= 2 images (paragraph break + margins).
        3. DOCX export/save filter fallback loop and normalize_single_action routing .docx to document_save.
        4. Bidirectional compound action protection (resize + save).
        """
        from unittest.mock import MagicMock
        from Aethel.backend.actions import (
            normalize_table_data,
            ensure_compound_actions_if_requested,
            UniversalActionRegistry,
            normalize_single_action
        )

        registry = UniversalActionRegistry(None)

        # 1a. Test normalize_table_data with row1 and row2
        args_rows = {
            "row1": ["**LOCATION REF: L.11**", ""],
            "row2": ["[ ADD PHOTO ]", "**Location Mark:** L.11-01"]
        }
        matrix, r_cnt, c_cnt, has_h = normalize_table_data(args_rows)
        self.assertEqual(r_cnt, 2)
        self.assertEqual(c_cnt, 2)
        self.assertEqual(matrix[0], ["**LOCATION REF: L.11**", ""])
        self.assertEqual(matrix[1], ["[ ADD PHOTO ]", "**Location Mark:** L.11-01"])

        # 1b. Test normalize_table_data prepending headers when data[0] is body data
        args_headers = {
            "headers": ["**LOCATION REF: L.11**", ""],
            "data": [["[ ADD PHOTO ]", "**Location Mark:** L.11-01"]]
        }
        matrix2, r2, c2, has_h2 = normalize_table_data(args_headers)
        self.assertEqual(r2, 2)
        self.assertEqual(c2, 2)
        self.assertTrue(has_h2)
        self.assertEqual(matrix2[0], ["**LOCATION REF: L.11**", ""])
        self.assertEqual(matrix2[1], ["[ ADD PHOTO ]", "**Location Mark:** L.11-01"])

        # 1c. Test writer_insert_table auto-merge banner row 0
        mock_doc = MagicMock()
        del mock_doc.getSheets
        mock_table = MagicMock()
        mock_table_cur = MagicMock()
        mock_table.createCursorByCellName.return_value = mock_table_cur
        mock_cell_a1 = MagicMock()
        mock_cell_b2 = MagicMock()
        mock_cell_a2 = MagicMock()
        cell_map = {"A1": mock_cell_a1, "A2": mock_cell_a2, "B2": mock_cell_b2}
        mock_table.getCellByName.side_effect = lambda name: cell_map.get(name, MagicMock())
        mock_doc.createInstance.return_value = mock_table

        tbl_res = registry.writer_insert_table(mock_doc, {
            "headers": ["**LOCATION REF: L.11**", ""],
            "data": [["[ ADD PHOTO ]", "**Location Mark:** L.11-01"]],
            "header_bg_hex": "#1B365D"
        })
        self.assertEqual(tbl_res["status"], "success")
        mock_table.createCursorByCellName.assert_called_with("A1")
        mock_table_cur.gotoCellByName.assert_called_with("B1", True)
        mock_table_cur.mergeRange.assert_called_once()
        # Banner cell A1 has BackColor set to navy #1B365D
        mock_cell_a1.setPropertyValue.assert_any_call("BackColor", 0x1B365D)
        # Row 1+ metadata cell B2 has BackColor set to light gray #F4F6F8
        mock_cell_b2.setPropertyValue.assert_any_call("BackColor", 0xF4F6F8)

        # 2. Test Image vertical stacking in table cells
        mock_writer = MagicMock()
        del mock_writer.getSheets
        shared_cell = MagicMock()
        img1 = MagicMock()
        anchor1 = MagicMock()
        anchor1.Cell = shared_cell
        img1.getAnchor.return_value = anchor1
        img1.Width = 6000
        img1.Height = 4000
        img1.getSize.return_value = MagicMock(Width=6000, Height=4000)

        img2 = MagicMock()
        anchor2 = MagicMock()
        anchor2.Cell = shared_cell
        img2.getAnchor.return_value = anchor2
        img2.Width = 6000
        img2.Height = 4000
        img2.getSize.return_value = MagicMock(Width=6000, Height=4000)

        mock_writer.getGraphicObjects.return_value.getElementNames.return_value = ["img1", "img2"]
        mock_writer.getGraphicObjects.return_value.getByName.side_effect = lambda n: img1 if n == "img1" else img2
        mock_writer.getDrawPage.return_value.getCount.return_value = 0

        resize_res = registry.writer_resize_images(mock_writer, {
            "scale_percent": 50,
            "padding_mm": 3.0
        })
        self.assertEqual(resize_res["status"], "success")
        self.assertEqual(resize_res["images_resized"], 2)
        # Pad units = 300 (3.0mm)
        anchor1.setPropertyValue.assert_any_call("ParaTopMargin", 300)
        anchor1.setPropertyValue.assert_any_call("ParaBottomMargin", 300)
        shared_cell.getText.return_value.insertControlCharacter.assert_called_once()

        # 3. Test normalize_single_action routes .docx export to document_save
        export_docx_action = {
            "tool": "document_export_target",
            "export_path": "C:/Users/Test/Report.docx"
        }
        norm_export = normalize_single_action(export_docx_action)
        self.assertEqual(norm_export["tool"], "document_save")
        self.assertEqual(norm_export["args"]["export_path"], "C:/Users/Test/Report.docx")

        # 4. Test ensure_compound_actions_if_requested
        # Case A: User asks to resize and save, but packet only contains document_save
        actions_save_only = [{"tool": "document_save", "args": {"file_name": "Report.docx"}}]
        compound_a = ensure_compound_actions_if_requested(
            actions_save_only,
            "Resize photos to 50% with 2mm padding and save as Report.docx"
        )
        self.assertEqual(len(compound_a), 2)
        self.assertEqual(compound_a[0]["tool"], "writer_resize_images")
        self.assertEqual(compound_a[0]["args"]["scale_percent"], 50)
        self.assertEqual(compound_a[0]["args"]["padding_mm"], 2.0)
        self.assertEqual(compound_a[1]["tool"], "document_save")

        # Case B: User asks to resize and save, but packet only contains writer_resize_images
        actions_resize_only = [{"tool": "writer_resize_images", "args": {"scale_percent": 50}}]
        compound_b = ensure_compound_actions_if_requested(
            actions_resize_only,
            "Resize images to 50% and save as Site_Inspection.docx"
        )
        self.assertEqual(len(compound_b), 2)
        self.assertEqual(compound_b[0]["tool"], "writer_resize_images")
        self.assertEqual(compound_b[1]["tool"], "document_save")
        self.assertEqual(compound_b[1]["args"]["file_name"], "Site_Inspection.docx")
        self.assertEqual(compound_b[1]["args"]["format"], "docx")

        # 5. Test DOCX fallback in document_save
        doc_docx_fallback = MagicMock()
        del doc_docx_fallback.getSheets
        doc_docx_fallback.hasLocation.return_value = False
        # First call with MS Word 2007 XML fails with 0x81a
        def mock_store(url, props):
            p_dict = {getattr(p, "Name", None): getattr(p, "Value", None) for p in props}
            if p_dict.get("FilterName") == "MS Word 2007 XML":
                raise RuntimeError("com.sun.star.task.ErrorCodeIOException: 0x81a")
            return None
        doc_docx_fallback.storeAsURL.side_effect = mock_store
        doc_docx_fallback.storeToURL.side_effect = mock_store

        save_fallback_res = registry.document_save(doc_docx_fallback, {"file_name": "FallbackTest.docx"})
        self.assertEqual(save_fallback_res["status"], "success")
        # Ensure it retried and called storeAsURL with "Office Open XML Text"
        second_call_props = doc_docx_fallback.storeAsURL.call_args_list[1][0][1]
        second_dict = {getattr(p, "Name", None): getattr(p, "Value", None) for p in second_call_props}
        self.assertEqual(second_dict.get("FilterName"), "Office Open XML Text")

    def test_36_execute_document_save_and_resize_shape_hallucination_filter(self):
        """
        Tests:
        1. Blocking hallucinated graphics_spawn_shape when user asks to resize images.
        2. Converting graphics_transform_shape to writer_resize_images and deduplicating.
        3. Preserving graphics_spawn_shape when drawing or adding shapes is explicitly requested.
        4. Verifying execute_document_save and document_save in registry and controller.
        """
        from Aethel.backend.actions import (
            ensure_compound_actions_if_requested,
            UniversalActionRegistry
        )

        # 1. Image resize prompt with hallucinated graphics_spawn_shape and redundant transform
        prompt_resize = (
            "Resize all images in the document to 7 cm wide with 3mm padding and save as AV1_Fire_Stopping_Log.docx"
        )
        hallucinated_actions = [
            {"tool": "graphics_spawn_shape", "args": {"shape_type": "rectangle"}},
            {"tool": "graphics_transform_shape", "args": {"width_cm": 7.0}},
            {"tool": "writer_resize_images", "args": {"width_cm": 7.0}},
            {"tool": "document_save", "args": {"file_name": "AV1_Fire_Stopping_Log.docx"}}
        ]
        cleaned_actions = ensure_compound_actions_if_requested(hallucinated_actions, prompt_resize)

        # Ensure graphics_spawn_shape was stripped and resize actions deduplicated to exactly one
        self.assertEqual(len(cleaned_actions), 2)
        self.assertEqual(cleaned_actions[0]["tool"], "writer_resize_images")
        self.assertEqual(cleaned_actions[0]["args"]["width_cm"], 7.0)
        self.assertEqual(cleaned_actions[0]["args"]["padding_mm"], 3.0)
        self.assertTrue(cleaned_actions[0]["args"]["keep_aspect_ratio"])
        self.assertEqual(cleaned_actions[1]["tool"], "document_save")
        self.assertEqual(cleaned_actions[1]["args"]["file_name"], "AV1_Fire_Stopping_Log.docx")

        # 2. When drawing/shapes ARE requested, graphics_spawn_shape must NOT be stripped
        prompt_draw = "Draw a rectangle around the diagram and resize images to 5cm"
        draw_actions = [
            {"tool": "graphics_spawn_shape", "args": {"shape_type": "rectangle"}},
            {"tool": "writer_resize_images", "args": {"width_cm": 5.0}}
        ]
        kept_draw = ensure_compound_actions_if_requested(draw_actions, prompt_draw)
        self.assertEqual(len(kept_draw), 2)
        self.assertEqual(kept_draw[0]["tool"], "graphics_spawn_shape")
        self.assertEqual(kept_draw[1]["tool"], "writer_resize_images")

        # 3. Converting lone graphics_transform_shape to writer_resize_images
        prompt_scale = "Scale all photos to 60% with 2.5mm margin"
        transform_actions = [{"tool": "graphics_transform_shape", "args": {"scale": 60}}]
        converted = ensure_compound_actions_if_requested(transform_actions, prompt_scale)
        self.assertEqual(len(converted), 1)
        self.assertEqual(converted[0]["tool"], "writer_resize_images")
        self.assertEqual(converted[0]["args"]["scale_percent"], 60)
        self.assertEqual(converted[0]["args"]["padding_mm"], 2.5)

        # 4. Registry execute_document_save and document_save aliases
        registry = UniversalActionRegistry(None)
        self.assertTrue(hasattr(registry, "document_save"))
        self.assertTrue(callable(getattr(registry, "document_save")))

    def test_37_vision_clone_layout_and_header_bg_hex(self):
        """
        Verify Universal Vision-to-Layout Cloner:
        1. header_bg_hex applied to Row 0 in calc_generate_table (CellBackColor, CharColor, CharWeight).
        2. extract_reference_image_base64 and save_blueprint_json helpers.
        3. AethelClientBridge clone_layout and clone_layout_from_vision.
        4. FastAPI /api/clone_layout endpoint mocking vision model extraction.
        """
        from actions import UniversalActionRegistry, extract_reference_image_base64, save_blueprint_json
        from client_bridge import AethelClientBridge, normalize_single_action
        import os
        import json
        import base64
        import tempfile

        # 1. Test header_bg_hex in calc_generate_table
        class HeaderCellRange:
            def __init__(self):
                self.CellBackColor = None
                self.CharColor = None
                self.CharWeight = None
            def setDataArray(self, data):
                self.data = data

        class TestCalcSheet:
            def __init__(self):
                self.header_range = HeaderCellRange()
                self.body_range = HeaderCellRange()
                self.name = "Sheet1"
            def getName(self):
                return self.name
            def getCellRangeByPosition(self, sc, sr, ec, er):
                if sr == 0:
                    return self.header_range
                return self.body_range
            def getCellByPosition(self, c, r):
                class DummyCell:
                    def setString(self, s): pass
                    def setValue(self, v): pass
                    def setFormula(self, f): pass
                return DummyCell()

        class TestCalcDoc:
            def __init__(self):
                self.sheet = TestCalcSheet()
            def getSheets(self):
                class Sheets:
                    def hasByName(self, n): return True
                    def getByName(self, n): return self.sheet
                    def getByIndex(self, i): return self.sheet
                s = Sheets()
                s.sheet = self.sheet
                return s
            def getCurrentController(self):
                class Controller:
                    def getActiveSheet(ctrl_self):
                        return self.sheet
                c = Controller()
                c.sheet = self.sheet
                return c

        reg = UniversalActionRegistry(None)
        doc = TestCalcDoc()
        res = reg.calc_generate_table(doc, {
            "headers": ["Task", "Status", "Owner"],
            "matrix_data": [["Audit", "Done", "ED"]],
            "header_bg_hex": "#1B365D"
        })
        self.assertIn("mutated_range", res)
        self.assertEqual(doc.sheet.header_range.CellBackColor, 0x1B365D)
        self.assertEqual(doc.sheet.header_range.CharColor, 0xFFFFFF)
        self.assertEqual(doc.sheet.header_range.CharWeight, 150.0)
        self.assertEqual(doc.sheet.body_range.CellBackColor, -1)
        self.assertEqual(doc.sheet.body_range.CharWeight, 100.0)

        # 2. Test extract_reference_image_base64 from file
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tf.write(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRtest")
            temp_img_name = tf.name

        try:
            extracted_b64 = extract_reference_image_base64(None, image_path=temp_img_name)
            self.assertIsNotNone(extracted_b64)
            decoded_bytes = base64.b64decode(extracted_b64.encode("utf-8"))
            self.assertTrue(decoded_bytes.startswith(b"\x89PNG"))
        finally:
            if os.path.exists(temp_img_name):
                os.remove(temp_img_name)

        # Test save_blueprint_json
        test_actions = [{"tool": "writer_insert_table", "args": {"rows": 2, "cols": 2}}]
        saved_path = save_blueprint_json("test_vision_blueprint", test_actions, target_app="WRITER")
        self.assertTrue(os.path.isfile(saved_path))
        with open(saved_path, "r", encoding="utf-8") as f:
            bp_content = json.load(f)
        self.assertEqual(bp_content["blueprint_name"], "test_vision_blueprint")
        self.assertEqual(bp_content["target_app"], "WRITER")
        self.assertEqual(len(bp_content["actions"]), 1)
        if os.path.exists(saved_path):
            os.remove(saved_path)

        # 3. Test alias normalization
        norm_v1 = normalize_single_action({"tool": "clone_layout", "image_path": "test.png"})
        self.assertEqual(norm_v1["tool"], "vision_clone_layout")
        norm_v2 = normalize_single_action({"tool": "writer_clone_layout", "target_app": "WRITER"})
        self.assertEqual(norm_v2["tool"], "vision_clone_layout")

        # 4. Test FastAPI /api/clone_layout endpoint
        mock_client = unittest.mock.AsyncMock()
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "message": {
                "content": (
                    "```json\n"
                    "[\n"
                    "  {\n"
                    '    "tool": "calc_generate_table",\n'
                    '    "args": {\n'
                    '      "headers": ["ColA", "ColB"],\n'
                    '      "matrix_data": [["1", "2"]],\n'
                    '      "header_bg_hex": "#0F172A"\n'
                    '    }\n'
                    "  }\n"
                    "]\n"
                    "```"
                )
            }
        }
        mock_client.post.return_value = mock_resp

        with unittest.mock.patch("server.get_http_client", return_value=mock_client):
            post_resp = self.client.post("/api/clone_layout", json={
                "image_base64": "dGVzdA==",
                "target_app": "CALC",
                "user_instruction": "Clone this financial sheet"
            })
            self.assertEqual(post_resp.status_code, 200)
            res_json = post_resp.json()
            self.assertTrue(res_json["success"])
            self.assertGreater(len(res_json["actions"]), 0)
            self.assertEqual(res_json["actions"][0]["tool"], "calc_generate_table")

        # 5. Test direct call_ollama_clone_layout fallback
        from client_bridge import call_ollama_clone_layout
        with unittest.mock.patch("client_bridge.urllib.request.urlopen") as mock_ollama_url:
            mock_ollama_resp = unittest.mock.MagicMock()
            mock_ollama_resp.read.return_value = json.dumps({
                "message": {
                    "content": (
                        "```json\n"
                        "[\n"
                        "  {\n"
                        '    "tool": "writer_insert_table",\n'
                        '    "params": {\n'
                        '      "rows": 2,\n'
                        '      "cols": 2,\n'
                        '      "data": [["Header", ""], ["[ ADD PHOTO ]", "Notes"]]\n'
                        '    }\n'
                        "  }\n"
                        "]\n"
                        "```"
                    )
                }
            }).encode("utf-8")
            mock_ollama_url.return_value.__enter__.return_value = mock_ollama_resp

            direct_actions = call_ollama_clone_layout(
                image_base64="dGVzdA==",
                target_app="WRITER",
                user_instruction="Clone layout"
            )
            self.assertEqual(len(direct_actions), 1)
            self.assertEqual(direct_actions[0]["tool"], "writer_insert_table")
            self.assertIn("data", direct_actions[0]["args"])

        # 6. Test partial-JSON salvage fallback on truncated vision streams
        from client_bridge import parse_vision_cloned_actions
        truncated_json_str = (
            '[\n'
            '  {"tool": "writer_insert_table", "args": {"rows": 1, "cols": 1, "headers": ["BUDGET"], "header_bg_hex": "#5F7464"}},\n'
            '  {"tool": "writer_insert_table", "args": {"rows": 4, "cols": 4, "headers": ["A", "B", "C", "D"]}},\n'
            '  {"tool": "writer_insert_table", "args": {"rows": 16, "cols": 2, "headers": ["Desc", "Amt"], "data": [["House Rent", "$1200'
        )
        salvaged = parse_vision_cloned_actions(truncated_json_str)
        self.assertEqual(len(salvaged), 2)
        self.assertEqual(salvaged[0]["tool"], "writer_insert_table")
        self.assertEqual(salvaged[1]["tool"], "writer_insert_table")

        # 7. Test 1-row banner preservation in normalize_table_data
        from actions import normalize_table_data
        banner_args = {
            "rows": 1,
            "cols": 1,
            "headers": ["**BUDGET SPREADSHEET**"],
            "data": [["**BUDGET SPREADSHEET**"]]
        }
        b_matrix, b_rows, b_cols, b_has_h = normalize_table_data(banner_args)
        self.assertEqual(b_rows, 1)
        self.assertEqual(len(b_matrix), 1)
        self.assertEqual(b_matrix[0][0], "**BUDGET SPREADSHEET**")

        # 8. Test sticky session theme inheritance in vision_clone_layout
        mock_doc = unittest.mock.MagicMock()
        mock_doc.getText.return_value = unittest.mock.MagicMock()
        mock_reg = UniversalActionRegistry()
        with unittest.mock.patch.object(UniversalActionRegistry, "writer_insert_table") as mock_wit:
            mock_wit.return_value = {"status": "OK"}
            fake_cloned = [
                {"tool": "writer_insert_table", "args": {"rows": 1, "cols": 1, "headers": ["BANNER"], "header_bg_hex": "#5F7464"}},
                {"tool": "writer_insert_table", "args": {"rows": 4, "cols": 4, "headers": ["A", "B", "C", "D"]}}
            ]
            with unittest.mock.patch("actions.extract_reference_image_base64", return_value="fake_b64"), \
                 unittest.mock.patch.object(AethelClientBridge, "clone_layout", return_value=fake_cloned), \
                 unittest.mock.patch("actions.remove_last_reference_graphic"):
                reg_res = mock_reg.vision_clone_layout(mock_doc, {"target_app": "WRITER"})
                self.assertEqual(reg_res["status"], "OK")
                self.assertEqual(mock_wit.call_count, 2)
                second_call_args = mock_wit.call_args_list[1][0][1]
                self.assertEqual(second_call_args.get("header_bg_hex"), "#5F7464")

        # 9. Test null values resilience across writer_insert_table & normalize_table_data
        null_args = {
            "rows": 1,
            "cols": 2,
            "header_bg_hex": None,
            "start_cell": None,
            "headers": [None, None],
            "data": [[None, None]],
            "prompt": None
        }
        n_matrix, n_rows, n_cols, _ = normalize_table_data(null_args)
        self.assertEqual(n_rows, 1)
        self.assertEqual(n_cols, 2)
        # Should execute without raising 'NoneType' object has no attribute 'startswith'
        with unittest.mock.patch.object(UniversalActionRegistry, "writer_insert_table", return_value={"status": "OK"}):
            dispatch_res = mock_reg.dispatch_tool("writer_insert_table", null_args, mock_doc)
            self.assertEqual(dispatch_res["status"], "OK")

        # 10. Test Calc table non-overlapping auto-stacking at last_used_row + 3
        class UsedAreaAddress:
            def __init__(self, end_row):
                self.EndRow = end_row
        class SheetCursor:
            def __init__(self, end_row):
                self.RangeAddress = UsedAreaAddress(end_row)
            def gotoEndOfUsedArea(self, expand): pass

        class StackCalcSheet(TestCalcSheet):
            def __init__(self, end_row):
                super().__init__()
                self.cursor_obj = SheetCursor(end_row)
                self.cols_obj = unittest.mock.MagicMock()
                self.col_instance = unittest.mock.MagicMock()
                self.col_instance.Width = 1000
                self.cols_obj.getByIndex.return_value = self.col_instance
            def createCursor(self):
                return self.cursor_obj
            def getColumns(self):
                return self.cols_obj

        class StackCalcDoc:
            def __init__(self, end_row=8):
                self.sheet = StackCalcSheet(end_row)
            def getSheets(self):
                s = unittest.mock.MagicMock()
                s.hasByName.return_value = True
                s.getByName.return_value = self.sheet
                s.getByIndex.return_value = self.sheet
                return s
            def getCurrentController(self):
                c = unittest.mock.MagicMock()
                c.getActiveSheet.return_value = self.sheet
                return c

        stack_doc = StackCalcDoc(end_row=8)
        # Attempt to insert at A1 (anchor_row=0) when rows 0-8 are used
        stack_res = reg.calc_generate_table(stack_doc, {
            "start_cell": "A1",
            "headers": ["Custom Expense 2", "Budget", "Amount"],
            "matrix_data": [["Entertainment", 100, 50]]
        })
        # Should be placed at row 11 (8 + 3 = 11), leaving 2 empty rows (9 and 10)
        self.assertIn("Row11", stack_res["mutated_range"])
        # Column width should be updated to at least guaranteed minimum (>= 2500)
        self.assertGreaterEqual(stack_doc.sheet.col_instance.Width, 2500)

    def test_44_single_body_row_no_duplication(self):
        """
        Verify that normalize_table_data and writer_insert_table:
        1. Keep exactly 1 body row when 1 header + 1 body row is passed (total 2 rows).
        2. Deduplicate accidental identical consecutive body rows without padding extra rows.
        3. Do not expand a 2-row (1 header + 1 data) table when target_rows is 3.
        """
        from actions import normalize_table_data

        # 1. Standard single body row table
        single_row_args = {
            "headers": ["Total Expenses", "Available to Budget"],
            "data": [["$5,750.00", "$2,850.00"]]
        }
        m1, r1, c1, h1 = normalize_table_data(single_row_args)
        self.assertEqual(r1, 2)
        self.assertEqual(c1, 2)
        self.assertTrue(h1)
        self.assertEqual(m1, [["Total Expenses", "Available to Budget"], ["$5,750.00", "$2,850.00"]])

        # 2. Duplicate body row from LLM loop
        dup_row_args = {
            "headers": ["Total Expenses", "Available to Budget"],
            "data": [
                ["$5,750.00", "$2,850.00"],
                ["$5,750.00", "$2,850.00"]
            ]
        }
        m2, r2, c2, h2 = normalize_table_data(dup_row_args)
        self.assertEqual(r2, 2)
        self.assertEqual(c2, 2)
        self.assertEqual(m2, [["Total Expenses", "Available to Budget"], ["$5,750.00", "$2,850.00"]])

        # 3. rows=3 requested on a 1-body-row table (header + 1 body row) -> must stay 2 rows
        r3_args = {
            "rows": 3,
            "cols": 2,
            "headers": ["Total Expenses", "Available to Budget"],
            "data": [["$5,750.00", "$2,850.00"]]
        }
        m3, r3, c3, h3 = normalize_table_data(r3_args)
        self.assertEqual(r3, 2)
        self.assertEqual(len(m3), 2)
        self.assertEqual(m3, [["Total Expenses", "Available to Budget"], ["$5,750.00", "$2,850.00"]])

    def test_39_document_save_export_path_and_no_hallucinated_analysis_tools(self):
        from actions import _get_document_title_or_default, UniversalActionRegistry
        from server import extract_action_packet, build_tool_registry_prompt, is_hallucinated_analysis_tool
        from config import STRICT_TOOL_CALLING_RULE

        # 1. Test _get_document_title_or_default sanitization
        class MockDocWithDirtyTitle:
            def hasLocation(self): return False
            def getDocumentProperties(self):
                mock_dp = unittest.mock.MagicMock()
                mock_dp.Title = "\n\nRisk Assessment\t\rReport: 2026<?>\n"
                return mock_dp

        clean_title = _get_document_title_or_default(MockDocWithDirtyTitle())
        self.assertNotIn("\n", clean_title)
        self.assertNotIn("\r", clean_title)
        self.assertNotIn("\t", clean_title)
        self.assertNotIn(":", clean_title)
        self.assertNotIn("<", clean_title)
        self.assertNotIn(">", clean_title)
        self.assertIn("Risk Assessment Report 2026", clean_title)

        # 2. Test document_save with export_path (always enforces .docx for Writer even if .odt passed)
        reg = UniversalActionRegistry(ctx=None)
        mock_doc = unittest.mock.MagicMock()
        del mock_doc.getSheets
        mock_doc.hasLocation.return_value = False
        res = reg.dispatch_tool("document_save", {"export_path": "Audit_Summary.odt"}, mock_doc)
        self.assertEqual(res["status"], "success")
        self.assertIn("Audit_Summary.docx", res["path"])

        # 3. Test hallucinated analysis tool rejection
        self.assertTrue(is_hallucinated_analysis_tool("document_analyze_risks_and_action_points"))
        self.assertTrue(is_hallucinated_analysis_tool("document_summarize"))
        self.assertTrue(is_hallucinated_analysis_tool("document_read"))
        self.assertFalse(is_hallucinated_analysis_tool("document_save"))
        self.assertFalse(is_hallucinated_analysis_tool("writer_insert_table"))

        hallucinated_text = (
            "Here is my analysis of the document risks:\n"
            "||AETHEL_EXECUTE: {\"transaction_id\": \"t_err\", \"actions\": [{\"tool\": \"document_analyze_risks_and_action_points\", \"args\": {}}]}||"
        )
        pkt = extract_action_packet(hallucinated_text)
        self.assertIsNone(pkt)

        # 4. Test strict rule in prompt block
        prompt_block = build_tool_registry_prompt()
        self.assertIn("NEVER invent or hallucinate action tools", prompt_block)
        self.assertIn("document_analyze_risks_and_action_points", prompt_block)
        self.assertIn("CRITICAL", STRICT_TOOL_CALLING_RULE)

    def test_40_banner_rule_ordering_and_chart_as_character(self):
        from actions import sort_transaction_actions, UniversalActionRegistry
        from server import build_tool_registry_prompt
        from config import BANNER_GENERATION_RULE

        # 1. Test banner ordering before data table
        actions = [
            {"tool": "writer_insert_table", "args": {"rows": 4, "cols": 3, "data": [["A", "B", "C"]]}},
            {"tool": "writer_insert_table", "args": {"rows": 1, "cols": 1, "header_bg_hex": "#1E40AF", "headers": ["**BANNER**"]}},
            {"tool": "document_save", "args": {"file_name": "Report.docx"}},
            {"tool": "document_configure_page_setup", "args": {"orientation": "PORTRAIT"}}
        ]
        sorted_acts = sort_transaction_actions(actions)
        self.assertEqual(sorted_acts[0]["tool"], "document_configure_page_setup")
        self.assertEqual(sorted_acts[1]["args"]["rows"], 1)
        self.assertEqual(sorted_acts[2]["args"]["rows"], 4)
        self.assertEqual(sorted_acts[3]["tool"], "document_save")

        # 2. Test chart AS_CHARACTER anchoring
        reg = UniversalActionRegistry(ctx=None)
        mock_doc = unittest.mock.MagicMock()
        mock_text = unittest.mock.MagicMock()
        mock_doc.getText.return_value = mock_text
        mock_shape = unittest.mock.MagicMock()
        mock_doc.createInstance.return_value = mock_shape
        mock_cursor = unittest.mock.MagicMock()
        mock_text.createTextCursorByRange.return_value = mock_cursor

        chart_res = reg.dispatch_tool("document_insert_chart", {"chart_type": "donut", "title": "Milestones"}, mock_doc)
        self.assertTrue(chart_res["chart_created"])
        self.assertEqual(chart_res["anchored"], "AS_CHARACTER")
        mock_text.insertTextContent.assert_called_with(mock_cursor, mock_shape, False)

        # 3. Test banner prompt rule
        self.assertIn("BANNER GENERATION RULE", BANNER_GENERATION_RULE)
        prompt_block = build_tool_registry_prompt()
        self.assertIn("BANNER GENERATION RULE", prompt_block)
        self.assertIn("#1E40AF", prompt_block)

    def test_41_calc_prompt_rules_and_formula_guards(self):
        from actions import UniversalActionRegistry, check_formula_evaluates_against_empty_cell
        from server import build_tool_registry_prompt
        from config import CALC_COORDINATION_RULES

        # 1. Test Calc Coordination Prompt Rules in config & server
        self.assertIn("RULE A (Numeric columns must remain numeric)", CALC_COORDINATION_RULES)
        self.assertIn("RULE B (Standard A1 Cell Addressing Only)", CALC_COORDINATION_RULES)
        self.assertIn("RULE C (Active Selection Awareness)", CALC_COORDINATION_RULES)
        self.assertIn("RULE D (Zero Writer Tools in Calc)", CALC_COORDINATION_RULES)

        prompt_block = build_tool_registry_prompt()
        self.assertIn("CALC NUMERIC INTEGRITY RULE", prompt_block)
        self.assertIn("CALC STANDARD A1 ADDRESSING ONLY", prompt_block)
        self.assertIn("CALC ACTIVE SELECTION AWARENESS", prompt_block)
        self.assertIn("ZERO WRITER TOOLS IN CALC", prompt_block)

        # 2. Test cell mock & sheet setup
        class MockCell:
            def __init__(self, c=0, r=0, val=None):
                self.c = c
                self.r = r
                self.formula = None
                self.string_val = None
                self.val = val
                self.props = {}
            def setFormula(self, f): self.formula = f
            def getFormula(self): return self.formula or ""
            def setString(self, s): self.string_val = s
            def getString(self): return self.string_val or ""
            def setValue(self, v): self.val = float(v)
            def getValue(self): return float(self.val) if self.val is not None else 0.0
            def setPropertyValue(self, k, v): self.props[k] = v
            def getRangeAddress(self):
                class RA:
                    def __init__(ra_self, c, r):
                        ra_self.StartColumn, ra_self.StartRow = c, r
                        ra_self.EndColumn, ra_self.EndRow = c, r
                return RA(self.c, self.r)

        class MockSheet:
            def __init__(self):
                self.grid = {}
                self.name = "Sheet1"
            def getName(self): return self.name
            def getCellByPosition(self, c, r):
                if (c, r) not in self.grid:
                    self.grid[(c, r)] = MockCell(c, r)
                return self.grid[(c, r)]
            def getCellRangeByName(self, n):
                n = n.replace("$", "").strip()
                if ":" in n:
                    p1, p2 = n.split(":")
                    c1 = ord(p1[0].upper()) - ord('A')
                    r1 = int(p1[1:]) - 1
                    c2 = ord(p2[0].upper()) - ord('A')
                    r2 = int(p2[1:]) - 1
                    class RangeMock:
                        def __init__(rm_self, sc, sr, ec, er):
                            rm_self.StartColumn, rm_self.StartRow = sc, sr
                            rm_self.EndColumn, rm_self.EndRow = ec, er
                        def getRangeAddress(rm_self):
                            return rm_self
                    return RangeMock(c1, r1, c2, r2)
                c = ord(n[0].upper()) - ord('A')
                r = int(n[1:]) - 1
                return self.getCellByPosition(c, r)
            def createCursor(self):
                class CursorMock:
                    def __init__(cm_self, sheet): cm_self.sheet = sheet
                    def gotoEndOfUsedArea(cm_self, b): pass
                    def getRangeAddress(cm_self):
                        class RA:
                            def __init__(ra_self, sheet):
                                if sheet.grid:
                                    ra_self.EndRow = max(r for (c, r) in sheet.grid.keys())
                                    ra_self.EndColumn = max(c for (c, r) in sheet.grid.keys())
                                else:
                                    ra_self.EndRow = -1
                                    ra_self.EndColumn = -1
                        return RA(cm_self.sheet)
                return CursorMock(self)

        class MockSheets:
            def __init__(self, s): self.s = s
            def hasByName(self, n): return True
            def getByName(self, n): return self.s
            def getByIndex(self, i): return self.s

        sheet = MockSheet()
        # Populate table B2:C4 (rows 1..3 in 0-based)
        sheet.getCellByPosition(1, 1).setValue(100) # B2
        sheet.getCellByPosition(2, 1).setValue(20)  # C2
        sheet.getCellByPosition(1, 2).setValue(200) # B3
        sheet.getCellByPosition(2, 2).setValue(40)  # C3
        sheet.getCellByPosition(1, 3).setValue(300) # B4
        sheet.getCellByPosition(2, 3).setValue(60)  # C4

        class MockDoc:
            def __init__(self, s):
                self.sheets = MockSheets(s)
                self.s = s
            def getSheets(self): return self.sheets
            def getCurrentSelection(self):
                # Active selection Sheet1.B2:C4 (StartCol=1, StartRow=1, EndCol=2, EndRow=3)
                class SelRA:
                    StartColumn = 1
                    StartRow = 1
                    EndColumn = 2
                    EndRow = 3
                class SelObj:
                    def getRangeAddress(self): return SelRA()
                return SelObj()
            def getCurrentController(self):
                class Ctrl:
                    def __init__(c_self, sh): c_self.sh = sh
                    def getActiveSheet(c_self): return c_self.sh
                return Ctrl(self.s)

        doc = MockDoc(sheet)
        reg = UniversalActionRegistry(ctx=None)

        # 3. Test row offset translation relative to active selection for aggregation formula
        # LLM passed col: 1, row: 8 (out-of-bounds) for =SUM(B2:B4) -> must clamp to summary row B5 (row index 4, i.e. sel_er + 1)
        res_agg = reg.calc_inject_formula(doc, {"col": 1, "row": 8, "formula": "=SUM(B2:B4)"})
        self.assertEqual(res_agg["target"], "B5")
        self.assertEqual(sheet.getCellByPosition(1, 4).formula, "=SUM(B2:B4)")

        # 4. Test empty cell evaluation guard
        # LLM targets empty row 10 with =B10-C10 -> should log warning and skip injection (never write formula that yields 0)
        res_empty = reg.calc_inject_formula(doc, {"target": "D10", "formula": "=B10-C10"})
        self.assertTrue(res_empty.get("skipped"))
        self.assertIn("evaluates against empty cell", res_empty.get("warning", ""))
        self.assertIsNone(sheet.getCellByPosition(3, 9).formula)

        # 5. Test valid populated formula injection
        res_valid = reg.calc_inject_formula(doc, {"target": "D2", "formula": "=B2+C2"})
        self.assertFalse(res_valid.get("skipped", False))
        self.assertEqual(sheet.getCellByPosition(3, 1).formula, "=B2+C2")

        # 6. Test calc_set_cell_value with 'cells' dictionary
        res_cells = reg.calc_set_cell_value(doc, {"cells": {"B2": 528000, "B3": 563200}})
        self.assertEqual(res_cells["count"], 2)
        self.assertEqual(sheet.getCellByPosition(1, 1).getValue(), 528000.0)
        self.assertEqual(sheet.getCellByPosition(1, 2).getValue(), 563200.0)

        # 7. Test writer_format_text graceful delegation on Calc documents
        res_w_fmt = reg.writer_format_text(doc, {"cell_range": "B2:C4", "color_hex": "#1E40AF"})
        self.assertIsNotNone(res_w_fmt)

    def test_42_calc_generate_table_collision_and_unsolicited_save_rule(self):
        from actions import UniversalActionRegistry
        from server import build_tool_registry_prompt
        from config import UNSOLICITED_SAVE_PREVENTION_RULE

        # 1. Test unsolicited save prompt rule
        self.assertIn("NEVER append or emit a document_save tool action unless the user explicitly tells you", UNSOLICITED_SAVE_PREVENTION_RULE)
        prompt_block = build_tool_registry_prompt()
        self.assertIn("NEVER append or emit a `document_save` tool action", prompt_block)

        # 2. Test calc_generate_table with integer rows/cols shadowing data
        class MockCell:
            def __init__(self, c=0, r=0):
                self.c = c
                self.r = r
                self.string_val = ""
                self.val = 0.0
                self.formula = ""
            def setString(self, s): self.string_val = str(s)
            def getString(self): return self.string_val
            def setValue(self, v): self.val = float(v)
            def getValue(self): return self.val
            def setFormula(self, f): self.formula = str(f)
            def getFormula(self): return self.formula

        class MockSheet:
            def __init__(self):
                self.grid = {}
            def getName(self): return "Sheet1"
            def getCellByPosition(self, c, r):
                if (c, r) not in self.grid:
                    self.grid[(c, r)] = MockCell(c, r)
                return self.grid[(c, r)]
            def getCellRangeByPosition(self, sc, sr, ec, er):
                class RangeMock:
                    def __init__(rm_self, sheet, sc, sr, ec, er):
                        rm_self.sheet, rm_self.sc, rm_self.sr, rm_self.ec, rm_self.er = sheet, sc, sr, ec, er
                    def getRangeAddress(rm_self):
                        class RA:
                            StartColumn, StartRow, EndColumn, EndRow = rm_self.sc, rm_self.sr, rm_self.ec, rm_self.er
                        return RA()
                    def setDataArray(rm_self, data_tuples):
                        for r_i, r_data in enumerate(data_tuples):
                            for c_i, val in enumerate(r_data):
                                cell = rm_self.sheet.getCellByPosition(rm_self.sc + c_i, rm_self.sr + r_i)
                                if isinstance(val, (int, float)):
                                    cell.setValue(float(val))
                                else:
                                    cell.setString(str(val))
                return RangeMock(self, sc, sr, ec, er)

        class MockDoc:
            def __init__(self, s): self.s = s
            def getSheets(self):
                class Sheets:
                    def __init__(sh_self, s): sh_self.s = s
                    def hasByName(sh_self, n): return True
                    def getByName(sh_self, n): return sh_self.s
                    def getByIndex(sh_self, i): return sh_self.s
                return Sheets(self.s)
            def getCurrentController(self):
                class Ctrl:
                    def __init__(c_self, s): c_self.s = s
                    def getActiveSheet(c_self): return c_self.s
                return Ctrl(self.s)

        sheet = MockSheet()
        doc = MockDoc(sheet)
        reg = UniversalActionRegistry(ctx=None)

        # Payload sends integer rows/cols and data without explicit headers
        # Must extract headers from first row and not be shadowed by integer rows: 3
        res = reg.calc_generate_table(doc, {
            "start_cell": "A1",
            "rows": 3,
            "cols": 2,
            "data": [
                ["Item", "Price"],
                ["Apple", 1.5],
                ["Banana", 0.75]
            ]
        })
        self.assertEqual(res["rows"], 3)
        self.assertEqual(res["cols"], 2)
        self.assertEqual(sheet.getCellByPosition(0, 0).getString(), "Item")
        self.assertEqual(sheet.getCellByPosition(1, 0).getString(), "Price")
        self.assertEqual(sheet.getCellByPosition(0, 1).getString(), "Apple")
        self.assertEqual(sheet.getCellByPosition(1, 1).getValue(), 1.5)
        self.assertEqual(sheet.getCellByPosition(0, 2).getString(), "Banana")
        self.assertEqual(sheet.getCellByPosition(1, 2).getValue(), 0.75)

    def test_43_calc_ux_tool_boundaries_and_formats(self):
        """
        Verifies:
        1. strip_execute_blocks robustly strips markdown fenced JSON blocks,
           standalone JSON blocks, and ||AETHEL_EXECUTE|| packets from chat output.
        2. _detect_document_format_and_filter defaults to .xlsx for Calc and .docx for Writer,
           unless .ods or .odt is explicitly requested.
        3. calc_modify_cell_value and calc_set_cell_value support in-place operations ('+', '-', '*').
        4. Strict Calc tool boundaries (no writer tools, row 1 header, exact cell addresses).
        """
        import sys, os
        ext_pythonpath = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "extension", "src", "pythonpath"))
        if ext_pythonpath not in sys.path:
            sys.path.insert(0, ext_pythonpath)
        from ui_logic.sidebar import strip_execute_blocks
        from actions import (
            UniversalActionRegistry,
            _detect_document_format_and_filter,
            calc_modify_cell_value
        )
        from config import CALC_COORDINATION_RULES
        from server import build_tool_registry_prompt, AETHEL_TOOL_REGISTRY

        # 1. strip_execute_blocks tests
        # A: Standard execute block
        s1 = "Here is your update:\n||AETHEL_EXECUTE: {\"actions\": [{\"tool\": \"test\"}]}||"
        self.assertEqual(strip_execute_blocks(s1), "Here is your update:")

        # B: Markdown fenced JSON with "tool":
        s2 = "Here is the plan:\n```json\n{\n  \"tool\": \"calc_set_cell_value\",\n  \"args\": {\"target\": \"C2\", \"value\": 100}\n}\n```\nAll done!"
        cleaned_s2 = strip_execute_blocks(s2)
        self.assertNotIn("calc_set_cell_value", cleaned_s2)
        self.assertNotIn("```", cleaned_s2)
        self.assertIn("Here is the plan:", cleaned_s2)
        self.assertIn("All done!", cleaned_s2)

        # C: Standalone trailing JSON block with "actions":
        s3 = "Applying updates.\n{\n  \"actions\": [\n    {\"tool\": \"writer_insert_text\", \"args\": {\"text\": \"test\"}}\n  ]\n}"
        cleaned_s3 = strip_execute_blocks(s3)
        self.assertEqual(cleaned_s3, "Applying updates.")

        # D: Unclosed code fence with "tool":
        s4 = "Working...\n```json\n{\n  \"tool\": \"calc_modify_cell_value\""
        cleaned_s4 = strip_execute_blocks(s4)
        self.assertEqual(cleaned_s4, "Working...")

        # E: Dangling/trailing JSON arrays/objects with tool definitions
        s5 = "Calculating results...\n[{\"tool\": \"calc_set_cell_value\", \"args\": {\"cell\": \"C2\"}}]"
        self.assertEqual(strip_execute_blocks(s5), "Calculating results...")

        s6 = "Here is the table update:\n{\"tool\": \"calc_set_cell_value\", \"args\": {\"cell\": \"B2\"}}"
        self.assertEqual(strip_execute_blocks(s6), "Here is the table update:")

        # 2. _detect_document_format_and_filter tests
        class MockDocCalc:
            def __init__(self, loc=""):
                self._loc = loc
            def supportsService(self, s):
                return s == "com.sun.star.sheet.SpreadsheetDocument"
            def hasLocation(self):
                return bool(self._loc)
            def getLocation(self):
                return self._loc

        class MockDocWriter:
            def __init__(self, loc=""):
                self._loc = loc
            def supportsService(self, s):
                return s == "com.sun.star.text.TextDocument"
            def hasLocation(self):
                return bool(self._loc)
            def getLocation(self):
                return self._loc

        doc_calc = MockDocCalc()
        doc_writer = MockDocWriter()

        # Unsaved documents default to Microsoft formats (.xlsx / .docx)
        calc_ext, calc_filt = _detect_document_format_and_filter(doc_calc, requested_filename="Budget_Report")
        self.assertEqual(calc_ext, ".xlsx")
        self.assertEqual(calc_filt, "Calc MS Excel 2007 XML")

        writer_ext, writer_filt = _detect_document_format_and_filter(doc_writer, requested_filename="Project_Plan")
        self.assertEqual(writer_ext, ".docx")
        self.assertEqual(writer_filt, "MS Word 2007 XML")

        # Calc document with existing .ods location: MUST NOT keep .ods when saving without explicit extension!
        doc_calc_existing_ods = MockDocCalc("file:///C:/Users/Test/Documents/OldBudget.ods")
        calc_ods_save_ext, calc_ods_save_filt = _detect_document_format_and_filter(doc_calc_existing_ods, requested_filename="NewBudget")
        self.assertEqual(calc_ods_save_ext, ".xlsx")
        self.assertEqual(calc_ods_save_filt, "Calc MS Excel 2007 XML")

        # .ods on Calc is permanently eliminated and replaced with .xlsx
        ods_ext, ods_filt = _detect_document_format_and_filter(doc_calc, requested_filename="Budget.ods")
        self.assertEqual(ods_ext, ".xlsx")
        self.assertEqual(ods_filt, "Calc MS Excel 2007 XML")

        # Explicit .csv on Calc is honored
        csv_ext, csv_filt = _detect_document_format_and_filter(doc_calc, requested_filename="Budget.csv", prompt_hint="save as csv")
        self.assertEqual(csv_ext, ".csv")

        # .odt on Writer is permanently eliminated and replaced with .docx
        odt_ext, odt_filt = _detect_document_format_and_filter(doc_writer, requested_filename="Report.odt", prompt_hint="save as odt format")
        self.assertEqual(odt_ext, ".docx")
        self.assertEqual(odt_filt, "MS Word 2007 XML")

        # Explicit .rtf on Writer is honored
        rtf_ext, rtf_filt = _detect_document_format_and_filter(doc_writer, requested_filename="Report.rtf", prompt_hint="save as rtf")
        self.assertEqual(rtf_ext, ".rtf")

        # 3. calc_modify_cell_value / calc_set_cell_value in-place operation test
        class MockCell:
            def __init__(self, val=0.0):
                self.val = float(val)
                self.string_val = str(val)
            def setValue(self, v):
                self.val = float(v)
            def getValue(self):
                return self.val
            def setString(self, s):
                self.string_val = str(s)
            def getString(self):
                return self.string_val

        class MockSheet:
            def __init__(self):
                self.cells = {"C2": MockCell(1000.0), "C3": MockCell(500.0)}
            def getName(self):
                return "Sheet1"
            def getCellRangeByName(self, ref):
                clean = ref.replace("$", "").strip()
                if clean not in self.cells:
                    self.cells[clean] = MockCell(0.0)
                return self.cells[clean]

        class MockSpreadsheetDoc:
            def __init__(self, s):
                self.s = s
            def supportsService(self, s):
                return s == "com.sun.star.sheet.SpreadsheetDocument"
            def getSheets(self):
                class Sheets:
                    def __init__(sh_self, s): sh_self.s = s
                    def hasByName(sh_self, n): return True
                    def getByName(sh_self, n): return sh_self.s
                    def getByIndex(sh_self, i): return sh_self.s
                    def getCount(sh_self): return 1
                return Sheets(self.s)
            def getCurrentController(self):
                class Ctrl:
                    def __init__(c_self, s): c_self.s = s
                    def getActiveSheet(c_self): return c_self.s
                return Ctrl(self.s)

        mock_sheet = MockSheet()
        ss_doc = MockSpreadsheetDoc(mock_sheet)
        reg = UniversalActionRegistry(ctx=None)

        # Increment with operation="+"
        reg.calc_modify_cell_value(ss_doc, {"cell_reference": "C2", "value": 500, "operation": "+"})
        self.assertEqual(mock_sheet.cells["C2"].getValue(), 1500.0)

        # Decrement with operation="-" via dispatch_tool
        reg.dispatch_tool("calc_modify_cell_value", {"cell_reference": "C2", "value": 200, "operation": "-"}, ss_doc)
        self.assertEqual(mock_sheet.cells["C2"].getValue(), 1300.0)

        # Multiply with operation="*"
        reg.calc_set_cell_value(ss_doc, {"cell_reference": "C3", "value": 2, "operation": "*"})
        self.assertEqual(mock_sheet.cells["C3"].getValue(), 1000.0)

        # 4. Prompt directives & tool registry checks
        self.assertIn("STRICTLY FORBID ALL writer_* tools", CALC_COORDINATION_RULES)
        self.assertIn("In Calc spreadsheets, table headers are Row 1", CALC_COORDINATION_RULES)
        self.assertIn("[SELECTED CALC CELLS: ...]", CALC_COORDINATION_RULES)
        self.assertIn("For the TOTAL row, use calc_format_cell_color", CALC_COORDINATION_RULES)

        reg_prompt = build_tool_registry_prompt()
        self.assertIn("calc_modify_cell_value", reg_prompt)
        self.assertIn("ZERO WRITER TOOLS IN CALC (Rule D)", reg_prompt)
        self.assertIn("[SELECTED CALC CELLS: ...]", reg_prompt)
        self.assertTrue(any(t["tool"] == "calc_modify_cell_value" for t in AETHEL_TOOL_REGISTRY))

    def test_45_calc_payroll_aliases_and_prompt_bans(self):
        """
        Verifies:
        1. calc_generate_table accepts 'header_row_data' (and header_data, header_row)
           and 'data_matrix' (and table_data, rows_data) robustly.
        2. calc_insert_formula alias functions identically to calc_inject_formula
           and correctly resolves 'cell_address' and 'table_name'.
        3. System prompt Calc rules strictly ban writer_format_text and writer tools,
           forbid white text without dark cell background, and emphasize embedding formulas directly in matrix_data.
        4. UniversalActionRegistry dispatch_tool routes 'calc_insert_formula'.
        """
        import sys, os
        ext_pythonpath = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "extension", "src", "pythonpath"))
        if ext_pythonpath not in sys.path:
            sys.path.insert(0, ext_pythonpath)
        from actions import UniversalActionRegistry, calc_insert_formula
        from config import CALC_COORDINATION_RULES
        from server import build_tool_registry_prompt, AETHEL_TOOL_REGISTRY

        # Mock classes for Calc document
        class MockCell:
            def __init__(self, val=0.0):
                self.val = float(val) if isinstance(val, (int, float)) and not isinstance(val, bool) else 0.0
                self.string_val = str(val)
                self.formula_val = str(val) if str(val).startswith("=") else ""
            def setValue(self, v):
                self.val = float(v)
                self.string_val = str(v)
            def getValue(self):
                return self.val
            def setString(self, s):
                self.string_val = str(s)
            def getString(self):
                return self.string_val
            def setFormula(self, f):
                self.formula_val = str(f)
            def getFormula(self):
                return self.formula_val

        class MockSheet:
            def __init__(self, name="Payroll"):
                self.name = name
                self.cells = {}
                self.data_array = []
            def getName(self):
                return self.name
            def getCellRangeByName(self, ref):
                clean = ref.replace("$", "").strip()
                if clean not in self.cells:
                    self.cells[clean] = MockCell()
                return self.cells[clean]
            def getCellByPosition(self, c, r):
                col_letter = chr(ord('A') + c) if c < 26 else f"A{chr(ord('A') + c - 26)}"
                ref = f"{col_letter}{r + 1}"
                return self.getCellRangeByName(ref)
            def getCellRangeByPosition(self, c1, r1, c2, r2):
                class RangeObj:
                    def __init__(r_self, sheet, c1, r1, c2, r2):
                        r_self.sheet = sheet
                        r_self.c1, r_self.r1, r_self.c2, r_self.r2 = c1, r1, c2, r2
                    def setDataArray(r_self, arr):
                        r_self.sheet.data_array = [list(r) for r in arr]
                    def getRangeAddress(r_self):
                        class Addr:
                            StartColumn = r_self.c1
                            StartRow = r_self.r1
                            EndColumn = r_self.c2
                            EndRow = r_self.r2
                        return Addr()
                return RangeObj(self, c1, r1, c2, r2)
            def createCursor(self):
                class Cursor:
                    def gotoEndOfUsedArea(c_self, b): pass
                    RangeAddress = type("Addr", (), {"EndRow": -1})()
                return Cursor()
            def getColumns(self):
                class Cols:
                    def getByIndex(c_self, idx):
                        return type("Col", (), {"Width": 0})()
                return Cols()

        class MockSpreadsheetDoc:
            def __init__(self, sheet):
                self.sheet = sheet
            def supportsService(self, s):
                return s == "com.sun.star.sheet.SpreadsheetDocument"
            def getSheets(self):
                class Sheets:
                    def __init__(sh_self, sheet): sh_self.sheet = sheet
                    def hasByName(sh_self, n): return n == sh_self.sheet.getName()
                    def getByName(sh_self, n): return sh_self.sheet
                    def getByIndex(sh_self, i): return sh_self.sheet
                    def getCount(sh_self): return 1
                    def insertNewByName(sh_self, n, idx): pass
                return Sheets(self.sheet)
            def getCurrentController(self):
                class Ctrl:
                    def __init__(c_self, sheet): c_self.sheet = sheet
                    def getActiveSheet(c_self): return c_self.sheet
                return Ctrl(self.sheet)

        mock_sheet = MockSheet(name="Payroll")
        doc = MockSpreadsheetDoc(mock_sheet)
        reg = UniversalActionRegistry(ctx=None)

        # 1. calc_generate_table with header_row_data and data_matrix
        table_args = {
            "table_name": "Payroll",
            "anchor_col": 0,
            "anchor_row": 0,
            "header_row_data": ["Employee", "Hours", "Rate", "Gross Pay"],
            "data_matrix": [
                ["Alice", 40, 25, "=B2*C2"],
                ["Bob", 35, 30, "=B3*C3"],
                ["TOTAL", "=SUM(B2:B3)", "", "=SUM(D2:D3)"]
            ]
        }
        res_table = reg.calc_generate_table(doc, table_args)
        self.assertEqual(res_table["rows"], 4)
        self.assertEqual(res_table["cols"], 4)
        self.assertEqual(len(mock_sheet.data_array), 4)
        self.assertEqual(mock_sheet.data_array[0], ["Employee", "Hours", "Rate", "Gross Pay"])
        self.assertEqual(mock_sheet.data_array[1][0], "Alice")

        # 2. calc_insert_formula alias via dispatch_tool with cell_address and table_name
        formula_args = {
            "table_name": "Payroll",
            "cell_address": "D5",
            "formula": "=SUM(D2:D4)"
        }
        res_formula = reg.dispatch_tool("calc_insert_formula", formula_args, doc)
        self.assertEqual(res_formula["target"], "D5")
        self.assertEqual(mock_sheet.cells["D5"].getFormula(), "=SUM(D2:D4)")

        # 3. calc_insert_formula module-level wrapper
        calc_insert_formula(doc, cell_address="B5", formula="=SUM(B2:B4)", sheet_name="Payroll")
        self.assertEqual(mock_sheet.cells["B5"].getFormula(), "=SUM(B2:B4)")

        # 4. Prompt directives & bans verification
        self.assertIn("NEVER emit 'writer_format_text' or any 'writer_' tool", CALC_COORDINATION_RULES)
        self.assertIn("Never make text white unless you also explicitly set a dark cell background color", CALC_COORDINATION_RULES)
        self.assertIn("The tool to inject formulas is 'calc_inject_formula'", CALC_COORDINATION_RULES)
        self.assertIn("Live formulas (like '=B2*C2', '=D2+E2', '=SUM(F2:F5)') can be included directly in matrix_data", CALC_COORDINATION_RULES)

        prompt = build_tool_registry_prompt()
        self.assertIn("NEVER emit 'writer_format_text' or any 'writer_' tool", prompt)
        self.assertIn("calc_insert_formula", prompt)

    def test_46_sidebar_save_format_and_range_math_operations(self):
        """
        Verifies:
        1. sidebar._detect_document_format_and_filter defaults to .xlsx for Calc
           even if doc had existing .ods location, and .docx for Writer.
        2. Range math operations in calc_set_cell_value (e.g. C2:C5 + 10).
        3. Format cell color explicit range preservation when Selected mode is True.
        4. Descending hold-back logic for stream markers.
        """
        import sys, os, re
        ext_pythonpath = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "extension", "src", "pythonpath"))
        if ext_pythonpath not in sys.path:
            sys.path.insert(0, ext_pythonpath)
        from ui_logic.sidebar import _detect_document_format_and_filter as sidebar_detect_fmt
        from actions import UniversalActionRegistry, _detect_document_format_and_filter as actions_detect_fmt

        class MockDoc:
            def __init__(self, is_calc=True, loc=""):
                self._is_calc = is_calc
                self._loc = loc
            def supportsService(self, s):
                if self._is_calc:
                    return s == "com.sun.star.sheet.SpreadsheetDocument"
                return s == "com.sun.star.text.TextDocument"
            def getSheets(self):
                return [1] if self._is_calc else None
            def hasLocation(self):
                return bool(self._loc)
            def getLocation(self):
                return self._loc
            def getArgs(self):
                return ()

        # 1. Format detection in sidebar.py
        calc_unsaved = MockDoc(is_calc=True, loc="")
        calc_with_ods = MockDoc(is_calc=True, loc="file:///C:/Users/Test/OldBudget.ods")
        writer_unsaved = MockDoc(is_calc=False, loc="")

        # Both sidebar and actions must default to .xlsx for Calc (never keep .ods)
        ext, filt = sidebar_detect_fmt(calc_unsaved, "New_Payroll")
        self.assertEqual(ext, ".xlsx")
        self.assertEqual(filt, "Calc MS Excel 2007 XML")

        ext_ods, filt_ods = sidebar_detect_fmt(calc_with_ods, "New_Payroll")
        self.assertEqual(ext_ods, ".xlsx")
        self.assertEqual(filt_ods, "Calc MS Excel 2007 XML")

        # .ods on Calc is permanently eliminated and replaced with .xlsx
        ext_exp_ods, filt_exp_ods = sidebar_detect_fmt(calc_unsaved, "New_Payroll.ods")
        self.assertEqual(ext_exp_ods, ".xlsx")
        self.assertEqual(filt_exp_ods, "Calc MS Excel 2007 XML")

        # Writer defaults to .docx
        w_ext, w_filt = sidebar_detect_fmt(writer_unsaved, "New_Report")
        self.assertEqual(w_ext, ".docx")
        self.assertEqual(w_filt, "MS Word 2007 XML")

        # 2. Range math operations in calc_set_cell_value
        class MockCell:
            def __init__(self, val=0.0):
                self.val = float(val)
                self.string_val = str(val)
            def setValue(self, v):
                self.val = float(v)
                self.string_val = str(v)
            def getValue(self):
                return self.val
            def setString(self, s):
                self.string_val = str(s)
            def getString(self):
                return self.string_val

        class MockSheet:
            def __init__(self):
                self.cells = {
                    "C2": MockCell(10.0),
                    "C3": MockCell(20.0),
                    "C4": MockCell(30.0),
                    "C5": MockCell(40.0),
                }
            def getName(self):
                return "Sheet1"
            def getCellRangeByName(self, ref):
                clean = ref.replace("$", "").strip()
                if clean not in self.cells:
                    self.cells[clean] = MockCell(0.0)
                return self.cells[clean]
            def getCellByPosition(self, c, r):
                col_letter = chr(ord('A') + c) if c < 26 else f"A{chr(ord('A') + c - 26)}"
                ref = f"{col_letter}{r + 1}"
                return self.getCellRangeByName(ref)

        class MockSpreadsheetDoc:
            def __init__(self, sheet):
                self.sheet = sheet
            def supportsService(self, s):
                return s == "com.sun.star.sheet.SpreadsheetDocument"
            def getSheets(self):
                class Sheets:
                    def __init__(sh_self, s): sh_self.s = s
                    def hasByName(sh_self, n): return True
                    def getByName(sh_self, n): return sh_self.s
                    def getByIndex(sh_self, i): return sh_self.s
                    def getCount(sh_self): return 1
                return Sheets(self.sheet)
            def getCurrentController(self):
                class Ctrl:
                    def __init__(c_self, s): c_self.s = s
                    def getActiveSheet(c_self): return c_self.s
                return Ctrl(self.sheet)

        mock_sheet = MockSheet()
        doc = MockSpreadsheetDoc(mock_sheet)
        reg = UniversalActionRegistry(ctx=None)

        # Range add: C2:C5 += 10
        res = reg.calc_set_cell_value(doc, {"cell_range": "C2:C5", "operation": "add", "value": 10})
        self.assertEqual(res["count"], 4)
        self.assertEqual(mock_sheet.cells["C2"].getValue(), 20.0)
        self.assertEqual(mock_sheet.cells["C3"].getValue(), 30.0)
        self.assertEqual(mock_sheet.cells["C4"].getValue(), 40.0)
        self.assertEqual(mock_sheet.cells["C5"].getValue(), 50.0)

        # Single cell multiply: C2 *= 2
        reg.calc_set_cell_value(doc, {"cell_reference": "C2", "operation": "*", "value": 2})
        self.assertEqual(mock_sheet.cells["C2"].getValue(), 40.0)

        # 3. Explicit range vs selection formatting check
        cell_ref = "A1:F1"
        is_scope_selected = True
        user_prompt = "format row 1 from column A to column F as navy blue"
        has_valid_action_coord = bool(
            cell_ref and re.match(r'^(?:[A-Za-z0-9_]+\.)?[A-Za-z]{1,3}\d+(?::[A-Za-z]{1,3}\d+)?$', cell_ref.strip())
        )
        prompt_mentions_selection = bool(
            user_prompt and re.search(r'\b(?:selected|selection|highlighted|these\s+cells)\b', user_prompt.lower())
        )
        is_keyword_or_hallucinated = False
        should_use_selection = (
            is_keyword_or_hallucinated
            or prompt_mentions_selection
            or (is_scope_selected and not has_valid_action_coord)
        )
        # MUST BE False: Explicit A1:F1 is respected even when is_scope_selected is True!
        self.assertFalse(should_use_selection)

        # When prompt explicitly asks for selection:
        user_prompt_sel = "highlight these selected cells"
        prompt_mentions_sel = bool(
            user_prompt_sel and re.search(r'\b(?:selected|selection|highlighted|these\s+cells)\b', user_prompt_sel.lower())
        )
        should_use_sel_true = (
            is_keyword_or_hallucinated
            or prompt_mentions_sel
            or (is_scope_selected and not has_valid_action_coord)
        )
        self.assertTrue(should_use_sel_true)

        # 4. Descending hold-back logic check
        buffered_str = "Calculating payroll... ||"
        marker_sig = "||AETHEL_EXECUTE"
        hold_back = 0
        for i in range(len(marker_sig) - 1, 0, -1):
            if buffered_str.endswith(marker_sig[:i]):
                hold_back = i
                break
        # Longest match for "||" is 2 (not 1)
        self.assertEqual(hold_back, 2)
        to_flush = buffered_str[:-hold_back]
        self.assertEqual(to_flush, "Calculating payroll... ")

    def test_47_hex_color_preservation_and_microsoft_format_enforcement(self):
        """
        Verifies:
        1. format_cell_color with explicit color_hex="#0F766E", font_color="#FFFFFF" and bold=True
           preserves the explicit hex colors instead of wiping them out.
        2. _detect_document_format_and_filter enforces .xlsx (Calc) and .docx (Writer)
           against hallucinated .ods / .odt extensions or cross-app extension mistakes.
        3. Streaming markdown suppression in strip_execute_blocks suppresses code fences and JSON blocks.
        """
        from actions import UniversalActionRegistry, _detect_document_format_and_filter, EXTENSION_FILTER_MAP
        from ui_logic.sidebar import strip_execute_blocks

        reg = UniversalActionRegistry(ctx=None)

        class CellMock:
            def __init__(self):
                self.props = {"CellBackColor": None, "CharColor": None, "CharWeight": None}
            def setPropertyValue(self, p, v):
                self.props[p] = v
            def getPropertyValue(self, p):
                return self.props.get(p)
            def getRangeAddress(self):
                class RA: StartColumn = 0; StartRow = 0; EndColumn = 0; EndRow = 0
                return RA()
        class SheetMock:
            def __init__(self): self.c = CellMock()
            def getName(self): return "Sheet1"
            def getCellRangeByName(self, n): return self.c
        class SheetsMock:
            def __init__(self): self.s = SheetMock()
            def hasByName(self, n): return True
            def getByName(self, n): return self.s
        class DocMock:
            def __init__(self, is_calc=True):
                self._is_calc = is_calc
                if is_calc:
                    self.sheets = SheetsMock()
            def getSheets(self):
                if self._is_calc:
                    return self.sheets
                return None
            def getCurrentController(self):
                class C:
                    def getActiveSheet(ctrl_s): return self.sheets.s
                return C()

        doc_calc = DocMock(is_calc=True)

        # 1. Test explicit hex color + bold styling
        reg.format_cell_color(doc_calc, {
            "cell_address": "A1",
            "color_hex": "#0F766E",
            "font_color": "#FFFFFF",
            "bold": True,
            "user_prompt": "make headers bold and teal"
        })
        self.assertEqual(doc_calc.sheets.s.c.props["CellBackColor"], 0x0F766E)
        self.assertEqual(doc_calc.sheets.s.c.props["CharColor"], 0xFFFFFF)

        # Test alignment/styling alone without color words or explicit color correctly sets no color
        doc_calc.sheets.s.c.props = {"CellBackColor": None, "CharColor": None}
        reg.format_cell_color(doc_calc, {
            "cell_address": "A1",
            "bold": True,
            "user_prompt": "make it bold"
        })
        self.assertIsNone(doc_calc.sheets.s.c.props["CellBackColor"])
        self.assertIsNone(doc_calc.sheets.s.c.props["CharColor"])

        # 2. Test format enforcement in _detect_document_format_and_filter
        # Calc document:
        ext, filt = _detect_document_format_and_filter(doc_calc, requested_filename="Report.ods", user_prompt="")
        self.assertEqual(ext, ".xlsx")
        self.assertEqual(filt, EXTENSION_FILTER_MAP[".xlsx"])

        ext, filt = _detect_document_format_and_filter(doc_calc, requested_filename="Report.docx", user_prompt="")
        self.assertEqual(ext, ".xlsx")
        self.assertEqual(filt, EXTENSION_FILTER_MAP[".xlsx"])

        # Even if user prompt says ods, Calc permanently eliminates .ods and returns .xlsx
        ext, filt = _detect_document_format_and_filter(doc_calc, requested_filename="Report.ods", user_prompt="save as ods please")
        self.assertEqual(ext, ".xlsx")
        self.assertEqual(filt, EXTENSION_FILTER_MAP[".xlsx"])

        # Explicit .csv on Calc is honored:
        ext, filt = _detect_document_format_and_filter(doc_calc, requested_filename="Report.csv", user_prompt="save as csv")
        self.assertEqual(ext, ".csv")

        # Writer document:
        doc_writer = DocMock(is_calc=False)
        ext, filt = _detect_document_format_and_filter(doc_writer, requested_filename="Doc.odt", user_prompt="")
        self.assertEqual(ext, ".docx")
        self.assertEqual(filt, EXTENSION_FILTER_MAP[".docx"])

        ext, filt = _detect_document_format_and_filter(doc_writer, requested_filename="Doc.xlsx", user_prompt="")
        self.assertEqual(ext, ".docx")
        self.assertEqual(filt, EXTENSION_FILTER_MAP[".docx"])

        # Even if user prompt says odt, Writer permanently eliminates .odt and returns .docx
        ext, filt = _detect_document_format_and_filter(doc_writer, requested_filename="Doc.odt", user_prompt="please save in odt format")
        self.assertEqual(ext, ".docx")
        self.assertEqual(filt, EXTENSION_FILTER_MAP[".docx"])

        # Explicit .rtf on Writer is honored:
        ext, filt = _detect_document_format_and_filter(doc_writer, requested_filename="Doc.rtf", user_prompt="save as rtf")
        self.assertEqual(ext, ".rtf")

        # 3. Test strip_execute_blocks suppresses all variations of execute blocks and raw JSON
        msg_with_json = "Here is the summary table:\n```json\n{\"transaction_id\": \"txn_1\", \"actions\": [{\"tool\": \"calc_generate_table\"}]}\n```\nAll done!"
        stripped = strip_execute_blocks(msg_with_json)
        self.assertNotIn("```json", stripped)
        self.assertNotIn("calc_generate_table", stripped)
        self.assertIn("Here is the summary table:", stripped)
        self.assertIn("All done!", stripped)



    def test_48_selection_math_override_and_document_save_filename_capture(self):
        """
        Verifies:
        1. calc_set_cell_value overrides stale LLM cell_reference coordinates with live UNO selection
           when operation is present and user prompt mentions 'selected' / 'selection'.
        2. document_save resolves filename from workbook_name/document_name.
        3. document_save extracts filename via regex fallback from user_prompt
           when file_name is generic ('workbook', 'document') or missing.
        """
        from actions import UniversalActionRegistry

        reg = UniversalActionRegistry(ctx=None)

        class MockRangeAddr:
            StartColumn = 1
            EndColumn = 1
            StartRow = 1
            EndRow = 4

        class MockSelection:
            def getRangeAddress(self):
                return MockRangeAddr()

        class MockCell:
            def __init__(self, val=0.0):
                self.val = float(val)
            def setValue(self, v):
                self.val = float(v)
            def getValue(self):
                return self.val
            def setString(self, s):
                self.val = float(s) if s.replace('.', '', 1).isdigit() else 0.0
            def getString(self):
                return str(self.val)

        class MockSheet:
            def __init__(self):
                self.cells = {
                    "B2": MockCell(5.0),
                    "B3": MockCell(15.0),
                    "B4": MockCell(25.0),
                    "B5": MockCell(35.0),
                    "C2": MockCell(100.0),
                    "C3": MockCell(200.0),
                    "C4": MockCell(300.0),
                    "C5": MockCell(400.0),
                }
            def getName(self):
                return "Sheet1"
            def getCellRangeByName(self, ref):
                clean = ref.replace("$", "").strip()
                if clean not in self.cells:
                    self.cells[clean] = MockCell(0.0)
                return self.cells[clean]
            def getCellByPosition(self, c, r):
                col_letter = chr(ord('A') + c) if c < 26 else "AA"
                ref = f"{col_letter}{r + 1}"
                return self.getCellRangeByName(ref)

        class MockController:
            def __init__(self, sheet, sel):
                self._sheet = sheet
                self._sel = sel
            def getActiveSheet(self):
                return self._sheet
            def getSelection(self):
                return self._sel

        class MockDoc:
            def __init__(self):
                self.sheet = MockSheet()
                self.sel = MockSelection()
                self.ctrl = MockController(self.sheet, self.sel)
                self.saved_urls = []
            def supportsService(self, s):
                return s == "com.sun.star.sheet.SpreadsheetDocument"
            def getCurrentController(self):
                return self.ctrl
            def getCurrentSelection(self):
                return self.sel
            def getSheets(self):
                class Sheets:
                    def __init__(sh_self, s): sh_self.s = s
                    def hasByName(sh_self, n): return True
                    def getByName(sh_self, n): return sh_self.s
                    def getByIndex(sh_self, idx): return sh_self.s
                return Sheets(self.sheet)
            def hasLocation(self):
                return False
            def getLocation(self):
                return ""
            def storeAsURL(self, url, props):
                self.saved_urls.append(url)

        doc = MockDoc()

        # 1. LLM passes cell_reference: 'C2:C5', but prompt mentions selected cells:
        res = reg.calc_set_cell_value(doc, {
            "cell_reference": "C2:C5",
            "operation": "add",
            "value": 10,
            "user_prompt": "Add 10 to selected cells"
        })
        self.assertEqual(res.get("status"), "OK")
        self.assertEqual([doc.sheet.cells[f"B{r}"].val for r in range(2, 6)], [15.0, 25.0, 35.0, 45.0])
        self.assertEqual([doc.sheet.cells[f"C{r}"].val for r in range(2, 6)], [100.0, 200.0, 300.0, 400.0])

        # 2. document_save with workbook_name
        res_save1 = reg.document_save(doc, {"workbook_name": "EV_Fleet_Nov_2026"})
        self.assertEqual(res_save1.get("status"), "success")
        self.assertTrue(any("EV_Fleet_Nov_2026.xlsx" in url for url in doc.saved_urls))

        # 3. document_save with generic file_name='workbook' and prompt fallback
        res_save2 = reg.document_save(doc, {"file_name": "workbook", "user_prompt": "save this workbook as EV_Fleet_Nov_2026"})
        self.assertEqual(res_save2.get("status"), "success")
        self.assertTrue(any("EV_Fleet_Nov_2026.xlsx" in url for url in doc.saved_urls))

    def test_48_vision_text_only_model_blocking(self):
        """
        Verify that text-only models (e.g. llama3.3-70b-turbo, qwen2.5-coder)
        are blocked immediately in vision_clone_layout_sync from silently hallucinating.
        """
        from server import vision_clone_layout_sync
        import unittest.mock

        # 1. Direct text-only model call (llama3.3-70b-turbo)
        mock_cli = unittest.mock.MagicMock()
        mock_show_text = unittest.mock.MagicMock()
        mock_show_text.status_code = 200
        mock_show_text.json.return_value = {
            "capabilities": ["tools"],
            "model_info": {"general.architecture": "llama"}
        }
        mock_cli.post.return_value = mock_show_text

        with unittest.mock.patch("server.get_http_client", return_value=mock_cli):
            succ, acts, m_used, raw, err = vision_clone_layout_sync(
                image_base64="dGVzdA==",
                target_app="WRITER",
                model="llama3.3-70b-turbo"
            )
            self.assertFalse(succ)
            self.assertEqual(acts, [])
            self.assertEqual(m_used, "llama3.3-70b-turbo")
            self.assertEqual(raw, "")
            self.assertEqual(
                err,
                "Vision failed: 'llama3.3-70b-turbo' is a text-only model and cannot read images. Please switch to a Vision model (e.g. qwen3-vl or gemma3)."
            )

        # 2. Direct text-only model call (qwen2.5-coder)
        with unittest.mock.patch("server.get_http_client", return_value=mock_cli):
            succ2, acts2, m_used2, raw2, err2 = vision_clone_layout_sync(
                image_base64="dGVzdA==",
                target_app="CALC",
                model="qwen2.5-coder"
            )
            self.assertFalse(succ2)
            self.assertEqual(acts2, [])
            self.assertEqual(m_used2, "qwen2.5-coder")
            self.assertEqual(raw2, "")
            self.assertEqual(
                err2,
                "Vision failed: 'qwen2.5-coder' is a text-only model and cannot read images. Please switch to a Vision model (e.g. qwen3-vl or gemma3)."
            )

        # 3. Via /api/clone_layout endpoint
        with unittest.mock.patch("server.get_http_client", return_value=mock_cli):
            resp = self.client.post("/api/clone_layout", json={
                "image_base64": "dGVzdA==",
                "target_app": "WRITER",
                "model": "llama3.3-70b-turbo"
            })
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertFalse(data["success"])
            self.assertEqual(data["actions"], [])
            self.assertEqual(
                data["error"],
                "Vision failed: 'llama3.3-70b-turbo' is a text-only model and cannot read images. Please switch to a Vision model (e.g. qwen3-vl or gemma3)."
            )

    def test_49_writer_table_cell_coloring_and_casual_reply_prevention(self):
        """
        Verify:
        1. calc_format_cell_color formats XTextTable in Writer documents without error.
        2. writer_format_table_cells and writer_format_cell_color aliases route cleanly.
        3. Casual replies ("thanks", "good job", "love it") never emit writer_insert_text actions.
        """
        from actions import UniversalActionRegistry
        from server import (
            build_tool_registry_prompt,
            sanitize_execution_packet_in_text,
            generate_fallback_execution_packet
        )
        import unittest.mock

        # 1. Test Writer table cell formatting in UniversalActionRegistry
        class MockCur:
            def __init__(self):
                self.CharColor = None
                self.CharWeight = None
            def gotoStart(self, b): pass
            def gotoEnd(self, b): pass

        class MockCell:
            def __init__(self):
                self.BackColor = None
                self.BackTransparent = True
                self.cur = MockCur()
            def createTextCursor(self):
                return self.cur
            def setPropertyValue(self, p, v):
                setattr(self, p, v)

        cells = {"A1": MockCell(), "B1": MockCell(), "A2": MockCell(), "B2": MockCell()}

        class MockTable:
            def getCellNames(self): return ("A1", "B1", "A2", "B2")
            def getCellByName(self, n): return cells.get(n)

        tbl = MockTable()

        class MockTables:
            def getCount(self): return 1
            def getByIndex(self, i): return tbl

        class MockWriterDoc:
            def supportsService(self, s): return s == "com.sun.star.text.TextDocument"
            def getText(self): return unittest.mock.MagicMock()
            def getTextTables(self): return MockTables()
            def getCurrentController(self):
                class C:
                    def getViewCursor(self):
                        class VC:
                            TextTable = tbl
                        return VC()
                return C()

        doc = MockWriterDoc()
        reg = UniversalActionRegistry(ctx=None)

        res = reg.calc_format_cell_color(doc, {
            "cell_range": "A1:B1",
            "color_hex": "#1B365D",
            "font_color": "#FFFFFF",
            "bold": True
        })
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["target"], "Writer Table (A1:B1)")
        self.assertEqual(res["cells_updated"], 2)
        self.assertEqual(cells["A1"].BackColor, 0x1B365D)
        self.assertFalse(cells["A1"].BackTransparent)
        self.assertEqual(cells["A1"].cur.CharColor, 0xFFFFFF)
        self.assertEqual(cells["A1"].cur.CharWeight, 150.0)

        # 2. Test aliases
        res2 = reg.dispatch_tool("writer_format_table_cells", {
            "cell_range": "A1:B1",
            "color_hex": "#00FF00"
        }, doc)
        self.assertEqual(res2["status"], "success")
        self.assertEqual(cells["A1"].BackColor, 0x00FF00)

        # 3. System prompt rule check
        prompt = build_tool_registry_prompt()
        self.assertIn("CASUAL REPLIES RULE", prompt)
        self.assertIn("NEVER call `writer_insert_text` to reply to casual chat", prompt)

        # 4. Casual response packet suppression
        raw_casual = "Thanks! ||AETHEL_EXECUTE: {\"actions\": [{\"tool\": \"writer_insert_text\", \"args\": {\"text\": \"Happy to help!\"}}]}||"
        cleaned = sanitize_execution_packet_in_text(raw_casual, user_prompt="thanks!")
        self.assertNotIn("||AETHEL_EXECUTE", cleaned)
        self.assertIn("Thanks!", cleaned)

        # 5. Fallback packet suppression
        self.assertIsNone(generate_fallback_execution_packet("thanks"))
        self.assertIsNone(generate_fallback_execution_packet("love it"))
        self.assertIsNone(generate_fallback_execution_packet("good job"))

    def test_50_newer_vision_models_and_error_surfacing(self):
        """
        Verify:
        1. Newer vision models (gemma4:31b, qwen3.5:27b, llama4:16b, internvl) are recognized as vision models.
        2. Real upstream 400/500 errors (OOM, context limit, timeouts) are surfaced cleanly and not masked with FRIENDLY_VISION_ERROR.
        3. Multimodal/image incompatibility errors still cleanly return FRIENDLY_VISION_ERROR.
        4. AethelClientBridge raises RuntimeError with real error messages from the daemon instead of masking them.
        """
        from server import vision_clone_layout_sync
        from client_bridge import AethelClientBridge, FRIENDLY_VISION_ERROR
        import unittest.mock

        # 1. Newer vision models proceed to inference and are not blocked as text-only
        mock_cli_gemma = unittest.mock.MagicMock()
        mock_resp_gemma = unittest.mock.MagicMock()
        mock_resp_gemma.status_code = 200
        mock_resp_gemma.json.return_value = {
            "message": {
                "content": '[{"tool": "writer_insert_text", "args": {"text": "Cloned with Gemma4"}}]'
            }
        }
        mock_cli_gemma.post.return_value = mock_resp_gemma

        with unittest.mock.patch("server.get_http_client", return_value=mock_cli_gemma):
            succ, acts, m_used, raw, err = vision_clone_layout_sync(
                image_base64="dGVzdA==",
                target_app="WRITER",
                model="gemma4:31b"
            )
            self.assertTrue(succ)
            self.assertEqual(m_used, "gemma4:31b")
            self.assertEqual(len(acts), 1)
            self.assertIsNone(err)

        # 2. OOM error on HTTP 500 is surfaced cleanly, NOT masked as FRIENDLY_VISION_ERROR
        mock_cli_oom = unittest.mock.MagicMock()
        mock_resp_oom = unittest.mock.MagicMock()
        mock_resp_oom.status_code = 500
        mock_resp_oom.json.return_value = {"error": "CUDA out of memory"}
        mock_cli_oom.post.return_value = mock_resp_oom

        with unittest.mock.patch("server.get_http_client", return_value=mock_cli_oom):
            succ, acts, m_used, raw, err = vision_clone_layout_sync(
                image_base64="dGVzdA==",
                target_app="WRITER",
                model="qwen3.5:27b"
            )
            self.assertFalse(succ)
            self.assertNotEqual(err, FRIENDLY_VISION_ERROR)
            self.assertIn("Vision request failed (HTTP 500):", err)
            self.assertIn("CUDA out of memory", err)

        # 3. Upstream error mentioning "does not support images" returns FRIENDLY_VISION_ERROR
        mock_cli_mm = unittest.mock.MagicMock()
        mock_resp_mm = unittest.mock.MagicMock()
        mock_resp_mm.status_code = 400
        mock_resp_mm.json.return_value = {"error": "model does not support images (missing mmproj)"}
        mock_cli_mm.post.return_value = mock_resp_mm

        with unittest.mock.patch("server.get_http_client", return_value=mock_cli_mm):
            succ, acts, m_used, raw, err = vision_clone_layout_sync(
                image_base64="dGVzdA==",
                target_app="WRITER",
                model="qwen3.5:27b"
            )
            self.assertFalse(succ)
            self.assertIn(FRIENDLY_VISION_ERROR, err)
            self.assertIn("Upstream HTTP 400:", err)
            self.assertIn("missing mmproj", err)

        # 4. AethelClientBridge does not overwrite real error messages with FRIENDLY_VISION_ERROR
        bridge = AethelClientBridge(server_url="http://127.0.0.1:8000")
        with unittest.mock.patch.object(bridge, "_send_request", return_value={
            "success": False,
            "actions": [],
            "error": "Vision request failed (HTTP 500): HTTP 500: CUDA out of memory"
        }):
            with self.assertRaises(RuntimeError) as cm:
                bridge.clone_layout(image_base64="dGVzdA==")
            self.assertIn("CUDA out of memory", str(cm.exception))
            self.assertNotIn(FRIENDLY_VISION_ERROR, str(cm.exception))

        with unittest.mock.patch.object(bridge, "_send_request", return_value={
            "success": False,
            "actions": [],
            "error": FRIENDLY_VISION_ERROR
        }):
            with self.assertRaises(RuntimeError) as cm:
                bridge.clone_layout(image_base64="dGVzdA==")
            self.assertEqual(str(cm.exception), FRIENDLY_VISION_ERROR)



        # 5. Future models (e.g. gemma5:latest, qwen4:32b) without keyword whitelist
        # fail-open dynamically when /api/show omits capabilities or succeeds with vision
        mock_cli_future = unittest.mock.MagicMock()
        mock_resp_future = unittest.mock.MagicMock()
        mock_resp_future.status_code = 200
        mock_resp_future.json.return_value = {
            "message": {
                "content": '[{"tool": "writer_insert_text", "args": {"text": "Cloned with Gemma5"}}]'
            }
        }
        mock_cli_future.post.return_value = mock_resp_future

        with unittest.mock.patch("server.get_http_client", return_value=mock_cli_future):
            succ_f, acts_f, m_f, raw_f, err_f = vision_clone_layout_sync(
                image_base64="dGVzdA==",
                target_app="WRITER",
                model="gemma5:latest"
            )
            self.assertTrue(succ_f)
            self.assertEqual(m_f, "gemma5:latest")
            self.assertEqual(len(acts_f), 1)
            self.assertIsNone(err_f)

        # 6. OpenAI / llama.cpp / LM Studio / vLLM flavor routes straight to /v1/chat/completions without model filtering
        mock_cli_openai = unittest.mock.MagicMock()
        mock_resp_openai = unittest.mock.MagicMock()
        mock_resp_openai.status_code = 200
        mock_resp_openai.json.return_value = {
            "choices": [{
                "message": {
                    "content": '[{"tool": "writer_insert_text", "args": {"text": "Cloned via OpenAI/llama-server"}}]'
                }
            }]
        }
        mock_cli_openai.post.return_value = mock_resp_openai

        with unittest.mock.patch("server.get_http_client", return_value=mock_cli_openai), \
             unittest.mock.patch("server.check_llm_server_status", return_value=(True, ["custom-vllm-vision:latest"], "openai")):
            succ_o, acts_o, m_o, raw_o, err_o = vision_clone_layout_sync(
                image_base64="dGVzdA==",
                target_app="WRITER",
                model="custom-vllm-vision:latest",
                model_url="http://127.0.0.1:8000/v1"
            )
            self.assertTrue(succ_o)
            self.assertEqual(m_o, "custom-vllm-vision:latest")
            self.assertEqual(len(acts_o), 1)
            self.assertIn("Cloned via OpenAI/llama-server", acts_o[0]["args"]["text"])
            self.assertIsNone(err_o)

        # 7. Verify bridge.clone_layout calls _send_request with timeout=600.0
        with unittest.mock.patch.object(bridge, "_send_request", return_value={
            "success": True,
            "actions": [{"tool": "writer_insert_text", "args": {"text": "Ok"}}]
        }) as mock_send:
            res_actions = bridge.clone_layout(image_base64="dGVzdA==")
            self.assertEqual(len(res_actions), 1)
            self.assertEqual(mock_send.call_args[1].get("timeout"), 600.0)



if __name__ == "__main__":
    unittest.main()
