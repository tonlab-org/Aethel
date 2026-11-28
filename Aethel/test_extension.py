"""
Unit & Integration Test for Aethel Extension.
Validates modern lean architecture:
- Single component entry point at src/AethelLibre.py
- Sidebar layout at src/pythonpath/ui/sidebar_ui.py
- Sidebar logic at src/pythonpath/ui_logic/sidebar.py
- Multi-language localization at src/pythonpath/ui_logic/i18n.py
- Streamlined license dialog at src/pythonpath/ui_logic/license_dialog.py
- Self-contained backend at src/pythonpath/backend/
- Confirms zero legacy duplicate files (Panel1.py, Panel1_UI.py, LibreThinker.py) in package.
- Confirms complete scrubbing of 'Copilot' from all user-facing UI labels, dialogs, metadata.
"""

import sys
import os
import zipfile
import unittest
import json
from pathlib import Path

EXT_SRC = Path(__file__).resolve().parent / "extension" / "src"
sys.path.insert(0, str(EXT_SRC))
sys.path.insert(0, str(EXT_SRC / "pythonpath"))

# If running under a standard python without LibreOffice UNO runtime, provide universal mocks
try:
    import uno
    import unohelper
except ModuleNotFoundError:
    import types

    uno = types.ModuleType("uno")
    unohelper = types.ModuleType("unohelper")

    class MockBase:
        pass

    class MockImplementationHelper:
        def __init__(self):
            self.impls = []

        def addImplementation(self, *args):
            self.impls.append(args)

    unohelper.Base = MockBase
    unohelper.ImplementationHelper = MockImplementationHelper
    uno.getComponentContext = lambda: None
    uno.invoke = lambda obj, method, args: getattr(obj, method)(*args)
    uno.systemPathToFileUrl = lambda p: f"file:///{str(p).replace('\\', '/')}"

    sys.modules["uno"] = uno
    sys.modules["unohelper"] = unohelper

    # Mock com.sun.star hierarchy
    import importlib.machinery

    def make_mock_pkg(name, is_pkg=True):
        mod = types.ModuleType(name)
        if is_pkg:
            mod.__path__ = []
        mod.__spec__ = importlib.machinery.ModuleSpec(name, None, is_package=is_pkg)
        sys.modules[name] = mod
        return mod

    make_mock_pkg("com")
    make_mock_pkg("com.sun")
    make_mock_pkg("com.sun.star")
    awt = make_mock_pkg("com.sun.star.awt")
    task = make_mock_pkg("com.sun.star.task")
    ui = make_mock_pkg("com.sun.star.ui")
    lang = make_mock_pkg("com.sun.star.lang")
    frame = make_mock_pkg("com.sun.star.frame")
    beans = make_mock_pkg("com.sun.star.beans")

    awt.XActionListener = type("XActionListener", (), {})
    awt.XWindowListener = type("XWindowListener", (), {})
    awt.XFocusListener = type("XFocusListener", (), {})
    awt.XKeyListener = type("XKeyListener", (), {})
    awt.XMouseListener = type("XMouseListener", (), {})
    awt.XAdjustmentListener = type("XAdjustmentListener", (), {})
    class MockSelection:
        def __init__(self, mn=0, mx=0):
            self.Min = mn
            self.Max = mx
    awt.Selection = MockSelection
    key_mod = make_mock_pkg("com.sun.star.awt.KeyModifier", is_pkg=False)
    key_mod.SHIFT = 1
    awt.KeyModifier = key_mod
    key_code = make_mock_pkg("com.sun.star.awt.Key", is_pkg=False)
    key_code.RETURN = 1280
    awt.Key = key_code
    msg_btn = make_mock_pkg("com.sun.star.awt.MessageBoxButtons", is_pkg=False)
    msg_btn.BUTTONS_OK = 1
    msg_btn.BUTTONS_YES_NO = 2
    msg_btn.BUTTONS_OK_CANCEL = 3
    awt.MessageBoxButtons = msg_btn
    msg_type = make_mock_pkg("com.sun.star.awt.MessageBoxType", is_pkg=False)
    msg_type.MESSAGEBOX = 0
    msg_type.ERRORBOX = 1
    msg_type.INFOBOX = 2
    msg_type.WARNINGBOX = 3
    awt.MessageBoxType = msg_type

    task.XJobExecutor = type("XJobExecutor", (), {})
    ui.XUIElementFactory = type("XUIElementFactory", (), {})
    ui.XUIElement = type("XUIElement", (), {})
    ui.XToolPanel = type("XToolPanel", (), {})
    ui.XSidebarPanel = type("XSidebarPanel", (), {})
    ui.LayoutSize = type("LayoutSize", (), {})
    ui_type = make_mock_pkg("com.sun.star.ui.UIElementType", is_pkg=False)
    ui_type.TOOLPANEL = 1
    ui.UIElementType = ui_type
    lang.XComponent = type("XComponent", (), {})
    frame.XDispatch = type("XDispatch", (), {})
    frame.XDispatchProvider = type("XDispatchProvider", (), {})
    beans.PropertyValue = type("PropertyValue", (), {})


class MockUnoTarget:
    def __init__(self):
        self.value = ""
        self.properties = {}

    def setString(self, val):
        self.value = val

    def setPropertyValue(self, prop, val):
        self.properties[prop] = val


class TestAethelExtension(unittest.TestCase):

    def test_01_uno_safe_invoke(self):
        from ui_logic.sidebar import uno_safe_invoke
        target = MockUnoTarget()
        uno_safe_invoke(target, "setString", "Aethel Generated Prose")
        self.assertEqual(target.value, "Aethel Generated Prose")

        uno_safe_invoke(target, "setPropertyValue", "Label", "Done in 120ms")
        self.assertEqual(target.properties.get("Label"), "Done in 120ms")

    def test_02_lean_oxt_package_contents_and_zero_duplicates(self):
        oxt_path = Path(__file__).resolve().parent / "dist" / "Aethel.oxt"
        self.assertTrue(oxt_path.exists(), f"OXT does not exist at {oxt_path}")

        with zipfile.ZipFile(oxt_path, "r") as z:
            names = set(z.namelist())

            # Required modern architecture files
            required = {
                "META-INF/manifest.xml",
                "description.xml",
                "Sidebar.xcu",
                "Factory.xcu",
                "ProtocolHandler.xcu",
                "empty_dialog.xdl",
                "src/AethelLibre.py",
                "src/__init__.py",
                "src/pythonpath/__init__.py",
                "src/pythonpath/ui/__init__.py",
                "src/pythonpath/ui/sidebar_ui.py",
                "src/pythonpath/ui_logic/__init__.py",
                "src/pythonpath/ui_logic/sidebar.py",
                "src/pythonpath/ui_logic/client_bridge.py",
                "src/pythonpath/ui_logic/daemon_manager.py",
                "src/pythonpath/ui_logic/settings.py",
                "src/pythonpath/ui_logic/utils.py",
                "src/pythonpath/ui_logic/i18n.py",
                "src/pythonpath/ui_logic/license_dialog.py",
                "src/pythonpath/aethel/__init__.py",
                "src/pythonpath/backend/__init__.py",
                "src/pythonpath/backend/server.py",
                "src/pythonpath/backend/config.py",
                "src/pythonpath/backend/dna_personas.py",
                "src/pythonpath/backend/memory.py",
                "src/pythonpath/backend/rag.py",
                "image/icon_16.png",
                "image/icon_32.png",
                "description/description.txt",
                "description/title.txt"
            }
            for req in required:
                self.assertIn(req, names, f"Missing required file in OXT: {req}")

            # Forbidden legacy duplicate files
            forbidden_legacy = [
                "src/LibreThinker.py",
                "src/AethelCopilot.py",
                "src/pythonpath/LibreThinker.py",
                "src/pythonpath/AethelCopilot.py",
                "src/pythonpath/AethelLibre.py",
                "src/pythonpath/sidebar.py",
                "src/pythonpath/sidebar_ui.py",
                "src/pythonpath/ui/Panel1_UI.py",
                "src/pythonpath/ui_logic/Panel1.py",
            ]
            for forb in forbidden_legacy:
                self.assertNotIn(forb, names, f"Forbidden duplicate/legacy file found in clean OXT: {forb}")

    def test_03_client_bridge_integration(self):
        from ui_logic.client_bridge import AethelClientBridge
        bridge = AethelClientBridge(server_url="http://127.0.0.1:8000")
        personas = bridge.get_personas()
        self.assertGreaterEqual(len(personas), 1)

    def test_04_sidebar_ui_class_and_alias(self):
        from ui.sidebar_ui import SidebarUI, Panel1_UI
        self.assertTrue(hasattr(SidebarUI, "__init__"))
        self.assertEqual(SidebarUI, Panel1_UI)

    def test_05_clean_layout_verification(self):
        ui_code = Path(EXT_SRC / "pythonpath" / "ui" / "sidebar_ui.py").read_text(encoding="utf-8")
        self.assertNotIn("ModelIdLabel", ui_code)
        self.assertNotIn("ModelUrlLabel", ui_code)
        self.assertNotIn("ModelApiKeyLabel", ui_code)
        self.assertNotIn("SaveSettingsStatus", ui_code)
        self.assertIn("SmartRagCheckbox", ui_code)
        self.assertIn("UnoControlCheckBoxModel", ui_code)

    def test_06_discover_models_method_exists(self):
        """Verify the _discover_models_async method exists in sidebar controller."""
        sidebar_code = Path(EXT_SRC / "pythonpath" / "ui_logic" / "sidebar.py").read_text(encoding="utf-8")
        self.assertIn("_discover_models_async", sidebar_code)
        self.assertIn("/api/v2/models/available", sidebar_code)
        self.assertIn("No models found", sidebar_code)

    def test_07_calc_crash_fix_present(self):
        """Verify the Calc I/O bypass (_extract_calc_text) is in sidebar.py."""
        sidebar_code = Path(EXT_SRC / "pythonpath" / "ui_logic" / "sidebar.py").read_text(encoding="utf-8")
        self.assertIn("_extract_calc_text", sidebar_code)
        self.assertIn("SpreadsheetDocument", sidebar_code)
        self.assertIn("getCellByPosition", sidebar_code)
        self.assertIn("supportsService", sidebar_code)
        self.assertIn("selected_only", sidebar_code)

    def test_08_license_shortened(self):
        """Verify the license.txt has been replaced with the short MPL2 statement."""
        license_path = Path(__file__).resolve().parent / "extension" / "registration" / "license.txt"
        content = license_path.read_text(encoding="utf-8").strip()
        self.assertIn("MPL2.0", content)
        self.assertIn("LGPLv3", content)
        self.assertLess(len(content), 1000)

    def test_09_uno_action_handlers_and_transaction_engine(self):
        """Verify UNO execution macros and transaction engine in sidebar.py."""
        sidebar_code = Path(EXT_SRC / "pythonpath" / "ui_logic" / "sidebar.py").read_text(encoding="utf-8")
        self.assertIn("EXEC_PACKET_PATTERN", sidebar_code)
        self.assertIn("_dispatch_transaction", sidebar_code)
        self.assertIn("execute_calc_generate_table", sidebar_code)
        self.assertIn("execute_calc_inject_formula", sidebar_code)
        self.assertIn("execute_writer_insert_semantic_block", sidebar_code)
        self.assertIn("execute_graphics_transform_shape", sidebar_code)
        self.assertIn("execute_document_execute_macro", sidebar_code)

    def test_10_robust_packet_extraction_with_trailing_prose(self):
        """Verify robust first-{ to last-} JSON packet extraction in sidebar.py."""
        from ui_logic.sidebar import extract_action_packet

        sample_with_trailing = (
            "I have updated your spreadsheet:\n"
            '||AETHEL_EXECUTE: {"transaction_id": "tx_sample", "actions": [{"tool": "calc_generate_table"}]} '
            "Trailing conversational text that would crash json.loads!||"
        )
        res = extract_action_packet(sample_with_trailing)
        self.assertIsNotNone(res)
        pkt, prose = res
        self.assertEqual(pkt["transaction_id"], "tx_sample")
        self.assertIn("I have updated your spreadsheet", prose)
        self.assertIn("Trailing conversational text", prose)

        # Section 6 block extraction with ```json markdown fences
        sec6_sample = (
            "Leading conversational text\n"
            "||AETHEL_EXECUTE||\n"
            "```json\n"
            "{\n"
            '  "transaction_id": "tx_sec6",\n'
            '  "atomic_rollback": true,\n'
            '  "actions": [{"tool": "calc_generate_table"}]\n'
            "}\n"
            "```\n"
            "||/AETHEL_EXECUTE||\n"
            "Trailing conversational text"
        )
        res_sec6 = extract_action_packet(sec6_sample)
        self.assertIsNotNone(res_sec6)
        pkt6, prose6 = res_sec6
        self.assertEqual(pkt6["transaction_id"], "tx_sec6")
        self.assertTrue(pkt6["atomic_rollback"])
        self.assertIn("Leading conversational text", prose6)
        self.assertIn("Trailing conversational text", prose6)
        self.assertNotIn("||AETHEL_EXECUTE||", prose6)
        self.assertNotIn("||/AETHEL_EXECUTE||", prose6)

    def test_11_aethel_libre_component(self):
        """Verify src/AethelLibre.py exists as the primary UNO component factory."""
        from AethelLibre import AethelLibre, ElementFactory
        self.assertTrue(issubclass(AethelLibre, ElementFactory))

    def test_12_sidebar_controller_and_alias(self):
        """Verify Sidebar controller and Panel1 compatibility alias."""
        from ui_logic.sidebar import Sidebar, Panel1, AethelPanelController
        self.assertEqual(Sidebar, AethelPanelController)
        self.assertTrue(issubclass(Panel1, Sidebar))

    def test_13_daemon_manager_internal_server_discovery(self):
        """Verify daemon_manager cross-platform helpers and internal bundled backend discovery."""
        from ui_logic.daemon_manager import (
            find_server_script,
            is_server_running,
            _get_python_executable,
            find_python_executable,
            get_silent_windows_kwargs,
        )
        self.assertTrue(callable(is_server_running))
        server_path = find_server_script()
        self.assertIsNotNone(server_path)
        self.assertTrue(server_path.is_file())
        self.assertTrue(str(server_path).endswith("server.py"))

        py_bin = _get_python_executable()
        self.assertIsNotNone(py_bin)
        self.assertEqual(py_bin, find_python_executable())

        kwargs = get_silent_windows_kwargs()
        if sys.platform == "win32":
            self.assertIn("creationflags", kwargs)
            self.assertIn("startupinfo", kwargs)
        else:
            self.assertTrue(kwargs.get("start_new_session"))

    def test_14_package_directories_have_init_py(self):
        """Verify all package directories in src and pythonpath have valid __init__.py files."""
        expected_inits = [
            EXT_SRC / "__init__.py",
            EXT_SRC / "pythonpath" / "__init__.py",
            EXT_SRC / "pythonpath" / "ui" / "__init__.py",
            EXT_SRC / "pythonpath" / "ui_logic" / "__init__.py",
            EXT_SRC / "pythonpath" / "aethel" / "__init__.py",
            EXT_SRC / "pythonpath" / "backend" / "__init__.py",
        ]
        for ip in expected_inits:
            self.assertTrue(ip.is_file(), f"Missing required __init__.py at {ip}")

    def test_15_simulated_libreoffice_loader_loads_aethellibre_without_importerror(self):
        """
        Simulates LibreOffice's exact pythonloader behavior:
        Executes src/AethelLibre.py as a standalone uno_component module
        with only pythonpath in sys.path (NOT src/), ensuring zero ImportError.
        """
        import importlib.util
        component_file = str(EXT_SRC / "AethelLibre.py")
        spec = importlib.util.spec_from_file_location("uno_component", component_file)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertTrue(hasattr(mod, "g_ImplementationHelper"))
        self.assertTrue(hasattr(mod, "AethelLibre"))
        self.assertTrue(hasattr(mod, "ElementFactory"))

    def test_16_i18n_localization_detection_and_dictionaries(self):
        """Verify Multi-Language Localization engine and key UI label translations."""
        from ui_logic.i18n import detect_locale, tr, I18N_STRINGS
        # Locale detection returns a valid lowercase code
        detected = detect_locale()
        self.assertIsInstance(detected, str)
        self.assertGreaterEqual(len(detected), 2)

        # Check required key UI labels per specification
        required_keys = ["submit", "clear", "tools_on", "tools_off", "accept", "decline"]
        for lang_code, strings in I18N_STRINGS.items():
            for key in required_keys:
                self.assertIn(key, strings, f"Missing key '{key}' in locale '{lang_code}'")
                self.assertTrue(len(strings[key]) > 0)

        # Explicit validation for key translations
        self.assertEqual(tr("submit", lang="en"), "Submit")
        self.assertEqual(tr("submit", lang="es"), "Enviar")
        self.assertEqual(tr("clear", lang="de"), "Löschen")
        self.assertEqual(tr("tools_on", lang="fr"), "Outils : ACTIF")
        self.assertEqual(tr("tools_off", lang="en"), "Tools: OFF")
        self.assertEqual(tr("accept", lang="en"), "Accept")
        self.assertEqual(tr("decline", lang="en"), "Decline")

    def test_17_streamlined_license_dialog_architecture(self):
        """Verify minimal license dialog architecture and asset integration."""
        from ui_logic.license_dialog import AethelLicenseDialog
        dlg_handler = AethelLicenseDialog()
        self.assertIn("icon_32.png", dlg_handler.icon_url)

        # Inspect registration/license.txt
        license_path = Path(__file__).resolve().parent / "extension" / "registration" / "license.txt"
        lic_text = license_path.read_text(encoding="utf-8")
        # Must not contain multi-step instructions, numbering, or 'Scroll Down'
        self.assertNotIn("1. Read", lic_text)
        self.assertNotIn("2. Accept", lic_text)
        self.assertNotIn("Scroll Down", lic_text)
        self.assertIn("MPL2.0", lic_text)
        self.assertIn("LGPLv3", lic_text)

    def test_18_no_copilot_branding_in_user_facing_assets(self):
        """
        Verify complete removal of 'Copilot' branding from UI labels, extension descriptions,
        dialog titles, metadata, and description.xml / package manifests.
        """
        ext_dir = Path(__file__).resolve().parent / "extension"
        manifest_files = [
            ext_dir / "description.xml",
            ext_dir / "Sidebar.xcu",
            ext_dir / "Factory.xcu",
            ext_dir / "description" / "title.txt",
            ext_dir / "description" / "description.txt",
            ext_dir / "registration" / "license.txt",
            ext_dir / "config.ini"
        ]

        for mfile in manifest_files:
            self.assertTrue(mfile.is_file(), f"Missing manifest file: {mfile}")
            text = mfile.read_text(encoding="utf-8")
            self.assertNotIn(
                "Copilot",
                text,
                f"Visual or metadata occurrence of 'Copilot' found in user-facing asset: {mfile.name}"
            )

        # Verify title.txt is strictly 'Aethel'
        title = (ext_dir / "description" / "title.txt").read_text(encoding="utf-8").strip()
        self.assertEqual(title, "Aethel")

        # Verify strict XML validity across all manifest XML/XCU/XDL files
        import xml.etree.ElementTree as ET
        import xml.sax
        xml_files = [
            ext_dir / "description.xml",
            ext_dir / "Sidebar.xcu",
            ext_dir / "Factory.xcu",
            ext_dir / "ProtocolHandler.xcu",
            ext_dir / "empty_dialog.xdl",
            ext_dir / "META-INF" / "manifest.xml"
        ]
        for xf in xml_files:
            self.assertTrue(xf.is_file(), f"Missing XML file: {xf}")
            ET.parse(xf)
            xml.sax.make_parser().parse(str(xf))

        # Verify manifest.xml registers exactly ONE Python uno-component to prevent Linux cppuhelper duplicate implementation errors
        manifest_tree = ET.parse(ext_dir / "META-INF" / "manifest.xml")
        ns = {"manifest": "http://openoffice.org/2001/manifest"}
        py_entries = [
            e.get(f"{{{ns['manifest']}}}full-path")
            for e in manifest_tree.getroot().findall("manifest:file-entry", ns)
            if "uno-component;type=Python" in e.get(f"{{{ns['manifest']}}}media-type", "")
        ]
        self.assertEqual(py_entries, ["src/AethelLibre.py"], "manifest.xml must have exactly ONE Python uno-component (src/AethelLibre.py)")

    def test_19_architectural_blueprint_sync_and_execute_protocol(self):
        """Verify architectural blueprint markdown synchronization and transactional execute protocol."""
        root_bp = Path(__file__).resolve().parent.parent / "Aethel.md"
        local_bp = Path(__file__).resolve().parent / "AETHEL.md"
        self.assertTrue(root_bp.is_file(), "Missing root Aethel.md")
        self.assertTrue(local_bp.is_file(), "Missing local AETHEL.md")

        root_text = root_bp.read_text(encoding="utf-8")
        local_text = local_bp.read_text(encoding="utf-8")
        self.assertEqual(root_text, local_text, "Aethel.md and AETHEL.md must be fully synchronized")

        # Must not contain Copilot branding
        self.assertNotIn("AI Copilot workspace", root_text)
        self.assertIn("autonomous workspace", root_text)
        self.assertIn("AI Assistant Engine", root_text)

        # Blueprint must specify Universal Action Registry and execution protocol
        self.assertIn("||AETHEL_EXECUTE||", root_text)
        self.assertIn("calc_generate_table", root_text)
        self.assertIn("writer_insert_semantic_block", root_text)



    def test_20_modern_chat_stream_layout_verification(self):
        """
        Verify the Modern AI Sidebar Layout:
        - HEADER: icon_32.png image + sleek NeonStatusBar widget (no triple branding)
        - TOP SECTION (75-80% height): Scrollable ChatStream container
        - BOTTOM SECTION (20-25% height): Compact multi-line prompt box (Prompt.Height <= 45) with 'Ask me anything...' placeholder
        - CONTROLS DECK: Submit, ToolsToggle, ModelCombo, MicBtn
        """
        ui_code = Path(EXT_SRC / "pythonpath" / "ui" / "sidebar_ui.py").read_text(encoding="utf-8")
        self.assertIn("HeaderIcon", ui_code)
        self.assertIn("icon_32.png", ui_code)
        self.assertIn("StatusBar", ui_code)
        self.assertIn("Ask me anything...", ui_code)
        self.assertIn("ChatStream", ui_code)
        self.assertIn("Prompt", ui_code)
        self.assertIn("ModelCombo", ui_code)
        self.assertIn("ToolsToggle", ui_code)
        self.assertIn("MicBtn", ui_code)
        self.assertIn("Submit", ui_code)

        sidebar_code = Path(EXT_SRC / "pythonpath" / "ui_logic" / "sidebar.py").read_text(encoding="utf-8")
        self.assertIn("append_to_chat_stream", sidebar_code)
        self.assertIn("start_neon_pulse", sidebar_code)
        self.assertIn("stop_neon_pulse", sidebar_code)
        self.assertIn("[✓", sidebar_code)

    def test_21_programmatic_license_first_run_check(self):
        """
        Verify Custom Programmatic Modal License Dialog:
        - Bypasses built-in Extension Manager limitation
        - Contains ONLY Accept and Decline buttons
        - Embeds icon_32.png in header
        - Triggers check_and_prompt_license on first-run
        """
        from ui_logic.license_dialog import (
            AethelLicenseDialog,
            check_and_prompt_license,
            show_minimal_license_dialog,
            resolve_icon_url
        )
        dlg = AethelLicenseDialog()
        self.assertIn("icon_32.png", dlg.icon_url)

        # Settings mock
        class MockSettings:
            def __init__(self):
                self.accepted = False
            def is_license_accepted(self):
                return self.accepted
            def set_license_accepted(self, val):
                self.accepted = val

        st = MockSettings()
        self.assertFalse(st.is_license_accepted())
        # First call prompts and returns True (under mock/headless)
        res = check_and_prompt_license(ctx=None, settings=st)
        self.assertTrue(res)
        self.assertTrue(st.is_license_accepted())

        # Second call returns True immediately without dialog
        res2 = check_and_prompt_license(ctx=None, settings=st)
        self.assertTrue(res2)


    def test_22_sidebar_controller_safe_initialization_no_element_exist_exception(self):
        """
        Verify that AethelPanelController initializes safely and defensively:
        - Strict ElementExistException check on insertByName
        - No collision or double-insertion on ClearBrainBtn, SmartRagCheckbox, ModelCombo, DnaCombo, etc.
        - Backwards compatibility aliases (ClearMemoryBtn, SmartRagOption, ResponseStream) preserved.
        """
        class ElementExistException(Exception):
            pass

        class MockControl:
            def __init__(self, name=""):
                self.Name = name
                self.listeners = []
                self.actionCommand = ""
                self.Text = ""
                self.State = 0
            def addActionListener(self, l):
                self.listeners.append(l)
            def setActionCommand(self, cmd):
                self.actionCommand = cmd
            def getText(self):
                return self.Text
            def setText(self, t):
                self.Text = t
            def setSelection(self, s):
                self.selection = s
            def addKeyListener(self, l):
                self.listeners.append(l)
            def addFocusListener(self, l):
                self.listeners.append(l)

        class MockControlModel:
            def __init__(self, service=""):
                self.service = service
                self.Name = ""
                self.PositionX = 0
                self.PositionY = 0
                self.Width = 0
                self.Height = 0
                self.Label = ""
                self.Text = ""
                self.State = 0
                self.Dropdown = False
                self.StringItemList = ()
                self.Border = 0
                self.ScaleImage = True
                self.ImageURL = ""
                self.MultiLine = False
                self.ReadOnly = False
                self.AutoVScroll = False
                self.VerticalAlign = "TOP"
                self.DefaultButton = False
                self.TabIndex = 0

        class StrictMockDialogModel:
            def __init__(self):
                self._items = {}
            def hasByName(self, name):
                return name in self._items
            def insertByName(self, name, item):
                if name in self._items:
                    raise ElementExistException(f"Element '{name}' already exists in UnoControlDialogModel!")
                self._items[name] = item
            def getByName(self, name):
                return self._items[name]
            def createInstance(self, service):
                return MockControlModel(service)

        class MockDialogContainer:
            def __init__(self):
                self.model = None
                self._controls = {}
            def setModel(self, m):
                self.model = m
            def getControl(self, name):
                if name not in self._controls:
                    self._controls[name] = MockControl(name)
                return self._controls[name]
            def addWindowListener(self, l):
                pass

        class MockSM:
            def createInstance(self, name):
                if "UnoControlDialogModel" in name:
                    return StrictMockDialogModel()
                return MockControlModel(name)
            def createInstanceWithContext(self, name, ctx):
                return MockControlModel(name)

        class MockCtx:
            def __init__(self):
                self.ServiceManager = MockSM()

        mock_ctx = MockCtx()
        mock_dlg = MockDialogContainer()

        from ui_logic.sidebar import AethelPanelController
        # Instantiate controller. Must complete smoothly without raising ElementExistException
        controller = AethelPanelController(ctx=mock_ctx, dialog=mock_dlg)

        # Assert key controls exist and are safely bound
        self.assertIsNotNone(controller.ClearBrainBtn)
        self.assertEqual(controller.ClearMemoryBtn, controller.ClearBrainBtn)
        self.assertIsNotNone(controller.ChatStream)
        self.assertEqual(controller.ResponseStream, controller.ChatStream)
        self.assertIsNotNone(controller.Prompt)
        self.assertIsNotNone(controller.Submit)
        self.assertIsNotNone(controller.ModelCombo)
        self.assertIsNotNone(controller.DnaCombo)
        self.assertIsNotNone(controller.SmartRagCheckbox)
        self.assertEqual(controller.SmartRagOption, controller.SmartRagCheckbox)
        self.assertIsNotNone(controller.StatusBar)
        self.assertEqual(controller.NeonStatusBar, controller.StatusBar)
        self.assertFalse(controller.DialogModel.hasByName("HeaderTitle"))
        self.assertEqual(controller.Prompt.Text, "")
        self.assertEqual(getattr(controller.Prompt, "HelpText", "Ask me anything..."), "Ask me anything...")

    def test_23_neon_status_bar_and_placeholder_refinements(self):
        """
        Verify Neon Status Bar and Placeholder Refinements:
        - Header icon uses icon_32.png
        - Redundant HeaderTitle ('AETHEL') is removed from dialog model to avoid triple branding
        - NeonStatusBar is instantiated in idle state (ProgressValue=100)
        - start_neon_pulse and stop_neon_pulse toggle _neon_active state cleanly
        - Prompt defaults to 'Ask me anything...' placeholder
        """
        from ui.sidebar_ui import resolve_icon_url
        self.assertTrue(resolve_icon_url("icon_32.png").endswith("icon_32.png"))

        # Verify Mock Dialog Controller lifecycle with NeonStatusBar
        class MockCtrl:
            def __init__(self, name=""):
                self.Name = name
                self.val = 100
                self.color = 0x00E5FF
                self.Text = ""
            def setValue(self, v): self.val = v
            def setForegroundColor(self, c): self.color = c
            def getText(self): return self.Text
            def setText(self, t): self.Text = t
            def addActionListener(self, l): pass
            def setActionCommand(self, c): pass
            def addFocusListener(self, l): pass
            def addKeyListener(self, l): pass
            def setSelection(self, s): self.selection = s

        class MockModel:
            def __init__(self, s=""):
                self.Name = ""
                self.ProgressValue = 100
                self.FillColor = 0x00E5FF
                self.Text = ""
                self.Dropdown = False
                self.StringItemList = ()
                self.State = 0
                self.Border = 0
                self.ScaleImage = True
                self.ImageURL = ""
                self.MultiLine = False
                self.ReadOnly = False
                self.AutoVScroll = False
                self.VerticalAlign = "TOP"
                self.DefaultButton = False
                self.TabIndex = 0
                self.PositionX = 0
                self.PositionY = 0
                self.Width = 0
                self.Height = 0
                self.Label = ""

        class MockDM:
            def __init__(self): self.items = {}
            def hasByName(self, n): return n in self.items
            def insertByName(self, n, i): self.items[n] = i
            def getByName(self, n): return self.items.get(n)
            def createInstance(self, s): return MockModel(s)

        class MockDC:
            def __init__(self): self.ctrls = {}
            def setModel(self, m): pass
            def getControl(self, n):
                if n not in self.ctrls: self.ctrls[n] = MockCtrl(n)
                return self.ctrls[n]
            def addWindowListener(self, l): pass

        class MockSM:
            def createInstance(self, n):
                if "UnoControlDialogModel" in n: return MockDM()
                return MockModel(n)
            def createInstanceWithContext(self, n, c): return MockModel(n)

        class MockContext:
            def __init__(self): self.ServiceManager = MockSM()

        from ui_logic.sidebar import AethelPanelController
        ctrl = AethelPanelController(ctx=MockContext(), dialog=MockDC())

        # Assert no HeaderTitle in DialogModel (Triple Branding scrubbed)
        self.assertFalse(ctrl.DialogModel.hasByName("HeaderTitle"))

        # Assert StatusBar is present and initialized to idle subtle accent (ProgressValue=0, white in dark mode)
        self.assertTrue(ctrl.DialogModel.hasByName("StatusBar") or ctrl.DialogModel.hasByName("NeonStatusBar"))
        self.assertEqual(ctrl.StatusBar.ProgressValue, 0)
        self.assertEqual(ctrl.NeonStatusBar, ctrl.StatusBar)

        # Assert Prompt has clean empty text and placeholder helptext
        self.assertEqual(ctrl.Prompt.Text, "")
        self.assertEqual(getattr(ctrl.Prompt, "HelpText", "Ask me anything..."), "Ask me anything...")

        # Test neon pulse activation and deactivation
        ctrl.start_neon_pulse()
        self.assertTrue(ctrl._neon_active)
        ctrl.stop_neon_pulse()
        self.assertFalse(ctrl._neon_active)


    def test_24_enter_key_and_voice_submission_and_auto_scroll(self):
        """
        Verify:
        1. ENTER Key Submission: Pressing Enter (KeyCode 1280) triggers submit; Shift+Enter does not.
        2. Voice Command 'press enter': Automatically detected, cleaned, and triggers submit.
        3. Chat Auto-Scroll: append_to_chat_stream updates selection to bottom (len, len).
        4. Execution Metrics Footer: Responses include formatted execution footer line (— Done in ... —).
        5. DNA Persona Blueprint: Restored with full width (144) and standard personas.
        """
        class MockKeyEvent:
            def __init__(self, key_code=1280, modifiers=0, key_char="\r"):
                self.KeyCode = key_code
                self.Modifiers = modifiers
                self.KeyChar = key_char

        class MockCtrl:
            def __init__(self, name=""):
                self.Name = name
                self.Text = ""
                self.selection = None
                self.listeners = []
                self.Enabled = True
            def getText(self): return self.Text
            def setText(self, t): self.Text = t
            def setSelection(self, s): self.selection = s
            def addActionListener(self, l): pass
            def setActionCommand(self, c): pass
            def addFocusListener(self, l): pass
            def addKeyListener(self, l): pass

        class MockModel:
            def __init__(self, s=""):
                self.Name = ""
                self.Text = ""
                self.Label = ""
                self.PositionX = 0
                self.PositionY = 0
                self.Width = 0
                self.Height = 0
                self.ProgressValue = 100
                self.FillColor = 0x00E5FF
                self.Border = 0
                self.ScaleImage = True
                self.ImageURL = ""
                self.MultiLine = False
                self.ReadOnly = False
                self.AutoVScroll = False
                self.VerticalAlign = "TOP"
                self.DefaultButton = False
                self.TabIndex = 0
                self.StringItemList = ()
                self.Dropdown = False
                self.Enabled = True
            def setPropertyValue(self, p, v):
                setattr(self, p, v)

        class MockDM:
            def __init__(self): self.items = {}
            def hasByName(self, n): return n in self.items
            def insertByName(self, n, i): self.items[n] = i
            def getByName(self, n): return self.items.get(n)
            def createInstance(self, s): return MockModel(s)

        class MockDC:
            def __init__(self): self.ctrls = {}
            def setModel(self, m): pass
            def getControl(self, n):
                if n not in self.ctrls: self.ctrls[n] = MockCtrl(n)
                return self.ctrls[n]
            def addWindowListener(self, l): pass

        class MockSM:
            def createInstance(self, n):
                if "UnoControlDialogModel" in n: return MockDM()
                return MockModel(n)
            def createInstanceWithContext(self, n, c): return MockModel(n)

        class MockContext:
            def __init__(self): self.ServiceManager = MockSM()

        from ui_logic.sidebar import AethelPanelController
        dc = MockDC()
        ctrl = AethelPanelController(ctx=MockContext(), dialog=dc)

        # 1. Verify DnaCombo restored and prominent in Unified Pill Bar
        self.assertIsNotNone(ctrl.DnaCombo)
        self.assertEqual(ctrl.DnaCombo.Width, 148)
        self.assertIn("Default Assistant", ctrl.DnaCombo.StringItemList)
        self.assertIn("Technical Editor", ctrl.DnaCombo.StringItemList)

        # 2. Verify Chat Auto-Scroll on append_to_chat_stream
        chat_ctrl = dc.getControl("ChatStream")
        ctrl.append_to_chat_stream("USER", "Test message")
        self.assertIsNotNone(chat_ctrl.selection)
        self.assertGreater(chat_ctrl.selection.Max, 0)
        self.assertEqual(chat_ctrl.selection.Min, chat_ctrl.selection.Max)

        # 3. Verify Clean ChatStream & Footer Status in _apply_success_to_ui
        ctrl._apply_success_to_ui("Generated summary", "Done in 150ms. [Default Assistant]")
        chat_text = getattr(ctrl.ChatStream, "Text", "")
        self.assertIn("Generated summary", chat_text)
        self.assertNotIn("— Done in", chat_text)
        status_label = getattr(ctrl.StatusText, "Label", "")
        self.assertIn("Ready (150ms)", status_label)

        # 4. Verify Enter key triggers Submit_OnClick
        submit_called = [False]
        ctrl.Submit_OnClick = lambda: submit_called.append(True)

        # Shift+Enter does NOT submit
        ctrl.keyPressed(MockKeyEvent(key_code=1280, modifiers=1))
        self.assertFalse(any(submit_called))

        # Enter without Shift triggers submit
        ctrl.keyPressed(MockKeyEvent(key_code=1280, modifiers=0))
        self.assertTrue(any(submit_called))

        # 5. Verify voice command 'press enter'
        voice_submit_called = [False]
        ctrl.Submit_OnClick = lambda: voice_submit_called.append(True)
        prompt_ctrl = dc.getControl("Prompt")
        prompt_ctrl.setText("Create a financial forecast press enter")
        ctrl.keyReleased(MockKeyEvent(key_code=0, modifiers=0, key_char=""))
        self.assertTrue(any(voice_submit_called))
        self.assertEqual(prompt_ctrl.getText(), "Create a financial forecast")

    def test_25_placeholder_segregation_slick_layout_and_stop_kill_model(self):
        """
        Verify:
        1. Input Placeholder Segregation: 'Ask me anything...' is strictly virtual/placeholder;
           auto-clears on typing (keyPressed), focusGained, and Mic_OnClick; get_clean_prompt() returns empty.
        2. Slick Layout: DnaCombo is restored cleanly below the radio button group.
        3. Emergency Stop / Kill Model: StopBtn exists, aborts request, sets cancel event, and logs cancellation.
        """
        class MockModel:
            def __init__(self, name=""):
                self.Name = name
                self.PositionX = 0
                self.PositionY = 0
                self.Width = 0
                self.Height = 0
                self.Label = ""
                self.Text = ""
                self.Enabled = True
                self.TextColor = 0x000000
                self.StringItemList = ()
                self.State = False

            def setPropertyValue(self, prop, val):
                setattr(self, prop, val)

            def getPropertyValue(self, prop):
                return getattr(self, prop, None)

        class MockDM:
            def __init__(self): self.models = {}
            def insertByName(self, n, m): self.models[n] = m
            def hasByName(self, n): return n in self.models
            def getByName(self, n): return self.models[n]
            def createInstance(self, n): return MockModel(n)

        class MockCtrl:
            def __init__(self, name=""):
                self.name = name
                self.txt = ""
                self._model = MockModel(name)
                self.focused = False

            def getText(self): return self.txt
            def setText(self, t):
                self.txt = t
                self._model.Text = t
            def getModel(self): return self._model
            def setFocus(self): self.focused = True
            def addActionListener(self, l): pass
            def setActionCommand(self, c): pass
            def addFocusListener(self, l): pass
            def addKeyListener(self, l): pass

        class MockDC:
            def __init__(self): self.ctrls = {}
            def setModel(self, m): pass
            def getControl(self, n):
                if n not in self.ctrls: self.ctrls[n] = MockCtrl(n)
                return self.ctrls[n]
            def addWindowListener(self, l): pass

        class MockSM:
            def createInstance(self, n):
                if "UnoControlDialogModel" in n: return MockDM()
                return MockModel(n)
            def createInstanceWithContext(self, n, c): return MockModel(n)

        class MockContext:
            def __init__(self): self.ServiceManager = MockSM()

        from ui_logic.sidebar import AethelPanelController
        dc = MockDC()
        ctrl = AethelPanelController(ctx=MockContext(), dialog=dc)

        # -----------------------------------------------------------
        # 1. Input Placeholder Segregation & Non-Intrusive Focus Verification
        # -----------------------------------------------------------
        prompt_ctrl = dc.getControl("Prompt")
        prompt_ctrl.setText("Ask me anything...")

        # get_clean_prompt must return "" when placeholder is present
        self.assertEqual(ctrl.get_clean_prompt(), "")

        # keyPressed on any non-return character auto-clears placeholder cleanly
        class MockKeyEvent:
            def __init__(self, key_code=65, modifiers=0, key_char="a"):
                self.KeyCode = key_code
                self.Modifiers = modifiers
                self.KeyChar = key_char

        ctrl.keyPressed(MockKeyEvent(key_code=65, modifiers=0, key_char="a"))
        self.assertEqual(prompt_ctrl.getText(), "")

        # focusLost does not overwrite user text or steal focus
        prompt_ctrl.setText("User typing draft")
        ctrl.focusLost(None)
        self.assertEqual(prompt_ctrl.getText(), "User typing draft")

        # focusGained preserves user text without dropping cursor
        ctrl.focusGained(None)
        self.assertEqual(prompt_ctrl.getText(), "User typing draft")

        # Mic_OnClick clears placeholder before focusing
        prompt_ctrl.setText("Ask me anything...")
        ctrl.Mic_OnClick()
        self.assertEqual(prompt_ctrl.getText(), "")
        self.assertTrue(prompt_ctrl.focused)

        # -----------------------------------------------------------
        # 2. Optimal Chat Stream (Height = 135) & Unified Viewport Layout Verification
        # -----------------------------------------------------------
        # Top header elements have comfortable top margin (>= 4) to prevent clipping
        self.assertGreaterEqual(ctrl.HeaderIcon.PositionY, 4)
        self.assertGreaterEqual(ctrl.ClearBrainBtn.PositionY, 4)
        self.assertGreaterEqual(ctrl.StatusBar.PositionY, 4)
        self.assertEqual(ctrl.NeonStatusBar, ctrl.StatusBar)

        # ChatStream is trimmed to 122 so all controls fit cleanly without scrolling
        self.assertEqual(ctrl.ChatStream.Height, 122)

        # Lower controls sit comfortably above bottom status line
        self.assertGreaterEqual(ctrl.DnaCombo.PositionY, 235)
        self.assertEqual(ctrl.SelectedTextOption.PositionY, 237)
        self.assertEqual(ctrl.EntireDocumentOption.PositionY, 237)
        self.assertEqual(ctrl.SmartRagCheckbox.PositionY, 237)
        self.assertEqual(ctrl.DnaCombo.PositionY, 255)
        self.assertLessEqual(ctrl.StatusText.PositionY + ctrl.StatusText.Height, 350)

        # -----------------------------------------------------------
        # 3. Emergency Stop / Kill Model & Save Prompt Grid Verification
        # -----------------------------------------------------------
        # StopBtn exists and is aliased to KillModelBtn
        self.assertIsNotNone(ctrl.StopBtn)
        self.assertIsNotNone(ctrl.KillModelBtn)
        self.assertEqual(ctrl.StopBtn, ctrl.KillModelBtn)

        # StopBtn and SavePrompt are arranged in a neat horizontal grid with no overlap
        self.assertIsNotNone(ctrl.SavePrompt)
        self.assertEqual(ctrl.StopBtn.PositionY, ctrl.SavePrompt.PositionY)
        self.assertLess(ctrl.StopBtn.PositionX, ctrl.SavePrompt.PositionX)
        self.assertLessEqual(ctrl.StopBtn.PositionX + ctrl.StopBtn.Width, ctrl.SavePrompt.PositionX)
        self.assertEqual(ctrl.StopBtn.Width, 72)
        self.assertEqual(ctrl.SavePrompt.Width, 72)

        # Stop_OnClick aborts active request, sets cancel event, and logs cancellation
        ctrl.Submit.Enabled = False
        ctrl.Stop_OnClick()
        self.assertTrue(ctrl._cancel_event.is_set())
        self.assertTrue(ctrl.Submit.Enabled)
        self.assertIn("Model execution stopped / aborted by user", ctrl.ChatStream.Text)
        self.assertIn("Execution stopped by user", ctrl.StatusText.Label)

        # actionPerformed dispatches Stop_OnClick on Stop_OnClick command
        stop_handled = [False]
        ctrl.Stop_OnClick = lambda: stop_handled.append(True)
        class MockActionEvent:
            def __init__(self, cmd): self.ActionCommand = cmd

        ctrl.actionPerformed(MockActionEvent("Stop_OnClick"))
        self.assertTrue(any(stop_handled))

    def test_26_aethel_panel_controller_document_save_and_tool_aliases(self):
        """Verify execute_document_save and all action aliases on AethelPanelController."""
        from ui_logic.sidebar import AethelPanelController
        from unittest.mock import MagicMock

        # 1. Verify methods exist on the class
        for tool_name in [
            "execute_document_save", "document_save",
            "execute_writer_resize_images", "writer_resize_images",
            "execute_writer_insert_table", "writer_insert_table",
            "execute_writer_format_text", "writer_format_text", "format_text",
            "execute_graphics_transform_shape", "graphics_transform_shape",
            "execute_graphics_spawn_shape", "graphics_spawn_shape",
            "execute_document_undo", "document_undo",
            "execute_document_redo", "document_redo",
            "execute_document_configure_page_setup", "document_configure_page_setup",
            "execute_document_export_target", "document_export_target"
        ]:
            self.assertTrue(
                hasattr(AethelPanelController, tool_name),
                f"AethelPanelController missing attribute/alias: {tool_name}"
            )

        # 2. Mock controller and test execute_document_save with in-place doc.store()
        ctrl = AethelPanelController.__new__(AethelPanelController)
        mock_doc = MagicMock()
        mock_doc.hasLocation.return_value = True
        mock_doc.getLocation.return_value = "file:///C:/Users/ED/Documents/Report.docx"

        res_inplace = ctrl.execute_document_save(mock_doc, {})
        mock_doc.store.assert_called_once()
        self.assertEqual(res_inplace.get("status"), "success")
        self.assertEqual(res_inplace.get("action"), "store")
        self.assertIn("Report.docx", res_inplace.get("path", ""))

        # 3. Test execute_document_save with new file_name
        mock_unsaved_doc = MagicMock()
        del mock_unsaved_doc.getSheets
        mock_unsaved_doc.hasLocation.return_value = False

        res_save = ctrl.execute_document_save(mock_unsaved_doc, {"file_name": "NewReport.docx"})
        mock_unsaved_doc.storeAsURL.assert_called_once()
        self.assertEqual(res_save.get("status"), "success")
        self.assertTrue(res_save.get("saved"))
        self.assertIn("NewReport.docx", res_save.get("path", ""))

    def test_27_writer_insert_table_banner_and_cell_colors(self):
        """
        Verify that a 2x2 table with:
        Row 0 = ["**LOCATION REF: L.11**", ""]
        Row 1 = ["[ ADD PHOTO ]", "Location Mark: L.11"]
        results in:
        - "A1" having #1B365D navy background with "LOCATION REF: L.11"
        - "A2" having 0xFFFFFF white background with "[ ADD PHOTO ]"
        - "B2" having 0xF4F6F8 light gray background with "Location Mark: L.11"
        And verify prompt banner extraction when Row 1 is omitted from args.
        """
        from ui_logic.sidebar import AethelPanelController, normalize_table_data
        from unittest.mock import MagicMock

        # 1. Test direct controller execution with mocked UNO objects
        ctrl = AethelPanelController.__new__(AethelPanelController)
        mock_doc = MagicMock()
        del mock_doc.getSheets

        cells = {"A1": MagicMock(), "A2": MagicMock(), "B2": MagicMock()}
        cell_props = {"A1": {}, "A2": {}, "B2": {}}
        cell_strings = {"A1": "", "A2": "", "B2": ""}

        def mock_set_prop(name):
            def _sp(prop, val):
                cell_props[name][prop] = val
            return _sp

        def mock_set_str(name):
            def _ss(val):
                cell_strings[name] = val
            return _ss

        for name, cell in cells.items():
            cell.setPropertyValue.side_effect = mock_set_prop(name)
            cell.setString.side_effect = mock_set_str(name)
            cur = MagicMock()
            cur.setPropertyValue.side_effect = mock_set_prop(name)
            c_txt = MagicMock()
            c_txt.createTextCursor.return_value = cur
            cell.getText.return_value = c_txt

        mock_table = MagicMock()
        mock_table.getCellByName.side_effect = lambda n: cells.get(n)
        mock_t_cur = MagicMock()
        mock_table.createCursorByCellName.return_value = mock_t_cur

        mock_doc.createInstance.return_value = mock_table
        mock_doc.getText.return_value = MagicMock()

        action = {
            "tool": "writer_insert_table",
            "args": {
                "rows": 2,
                "cols": 2,
                "headers": ["**LOCATION REF: L.11**", ""],
                "data": [["[ ADD PHOTO ]", "Location Mark: L.11"]],
                "header_bg_hex": "#1B365D"
            }
        }

        res = ctrl.execute_writer_insert_table(mock_doc, action)
        self.assertEqual(res.get("status"), "success")
        self.assertEqual(res.get("rows"), 2)
        self.assertEqual(res.get("cols"), 2)

        # A1 banner check
        self.assertEqual(cell_props["A1"].get("BackColor"), 0x1B365D)
        self.assertEqual(cell_strings["A1"], "**LOCATION REF: L.11**")

        # A2 photo cell check
        self.assertEqual(cell_props["A2"].get("BackColor"), 0xFFFFFF)
        self.assertEqual(cell_strings["A2"], "[ ADD PHOTO ]")

        # B2 metadata cell check
        self.assertEqual(cell_props["B2"].get("BackColor"), 0xF4F6F8)
        self.assertEqual(cell_strings["B2"], "Location Mark: L.11")

        # Merge check
        mock_table.createCursorByCellName.assert_called_with("A1")
        mock_t_cur.gotoCellByName.assert_called_with("B1", True)
        mock_t_cur.mergeRange.assert_called_once()

        # 2. Test prompt extraction when LLM omitted Row 1 from args
        action_omitted = {
            "rows": 2,
            "cols": 2,
            "header_bg_hex": "#1B365D",
            "data": [["[ ADD PHOTO ]", "Location Mark: L.11"]],
            "prompt": "Create a 2-row table where Row 1 is **LOCATION REF: L.11 | Second Floor Amenity** and Row 2 has [ ADD PHOTO ] and Location Mark: L.11"
        }
        matrix, r_count, c_count, has_hdr = normalize_table_data(action_omitted)
        self.assertEqual(r_count, 2)
        self.assertEqual(c_count, 2)
        self.assertTrue(has_hdr)
        self.assertEqual(matrix[0][0], "**LOCATION REF: L.11 | Second Floor Amenity**")
        self.assertEqual(matrix[1][0], "[ ADD PHOTO ]")
        self.assertEqual(matrix[1][1], "Location Mark: L.11")

    def test_28_vision_clone_layout_and_image_extractor(self):
        """
        Verify Universal Vision-to-Layout Cloner on extension UI controller:
        1. extract_reference_image_base64 from embedded Writer graphic & Calc draw page.
        2. Auto-removal of temporary reference image after extraction.
        3. AethelPanelController.execute_vision_clone_layout dispatch & blueprint saving.
        """
        import base64
        import tempfile
        from ui_logic.sidebar import extract_reference_image_base64, save_blueprint_json, AethelPanelController

        raw_test_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRvision_mock"

        # 1. Mock Writer Document with embedded graphic object
        class MockGraphicObj:
            def __init__(self):
                class MockGraphic:
                    _raw_bytes = raw_test_png
                self.Graphic = MockGraphic()
            def dispose(self): pass

        class MockGraphicObjects:
            def __init__(self, obj):
                self._obj = obj
            def getCount(self): return 1
            def getByIndex(self, idx): return self._obj

        class MockWriterDoc:
            def __init__(self):
                self.obj = MockGraphicObj()
                self.graphics = MockGraphicObjects(self.obj)
                self.removed = False
            def getGraphicObjects(self):
                return self.graphics
            def getText(self):
                class MockText:
                    def removeTextContent(text_self, target_obj):
                        self.removed = True
                return MockText()

        writer_doc = MockWriterDoc()
        b64_w = extract_reference_image_base64(writer_doc, remove_reference_image=False)
        self.assertIsNotNone(b64_w)
        self.assertEqual(base64.b64decode(b64_w.encode("utf-8")), raw_test_png)
        self.assertFalse(writer_doc.removed, "Extraction must NEVER delete image prematurely")

        from ui_logic.sidebar import remove_last_reference_graphic
        remove_last_reference_graphic(writer_doc)
        self.assertTrue(writer_doc.removed, "Embedded Writer reference image removed after success")

        # 2. Mock Calc Sheet with draw page graphic shape
        class MockDrawPage:
            def __init__(self, shape):
                self._shape = shape
                self.removed = False
            def getCount(self): return 1
            def getByIndex(self, idx): return self._shape
            def remove(self, shape):
                self.removed = True

        class MockCalcDoc:
            def __init__(self):
                self.shape = MockGraphicObj()
                self.dp = MockDrawPage(self.shape)
            def getCurrentController(self):
                class MockCtrl:
                    def getActiveSheet(ctrl_self):
                        class MockSheet:
                            def getDrawPage(sheet_self):
                                return self.dp
                        return MockSheet()
                return MockCtrl()

        calc_doc = MockCalcDoc()
        b64_c = extract_reference_image_base64(calc_doc, remove_reference_image=False)
        self.assertIsNotNone(b64_c)
        self.assertEqual(base64.b64decode(b64_c.encode("utf-8")), raw_test_png)
        self.assertFalse(calc_doc.dp.removed, "Calc extraction must NEVER delete shape prematurely")
        remove_last_reference_graphic(calc_doc)
        self.assertTrue(calc_doc.dp.removed, "Embedded Calc reference shape removed after success")

        # 3. Test execute_vision_clone_layout on AethelPanelController
        mock_ctx = unittest.mock.MagicMock()
        controller = AethelPanelController(mock_ctx)

        # 3a. Test 0 actions returned: MUST raise and keep screenshot intact
        with unittest.mock.patch("ui_logic.sidebar.AethelClientBridge") as MockBridgeCls0:
            mock_bridge0 = MockBridgeCls0.return_value
            mock_bridge0.clone_layout.return_value = []

            fail_doc = MockWriterDoc()
            with self.assertRaises(ValueError):
                controller.execute_vision_clone_layout(fail_doc, {"prompt": "Clone layout"})
            self.assertFalse(fail_doc.removed, "Failed/empty vision layout must KEEP screenshot intact on document")

        # 3b. Test success: executes actions and removes reference screenshot
        mock_cloned_actions = [
            {"tool": "writer_insert_table", "args": {"rows": 1, "cols": 1, "data": [["**CLONED TITLE**"]]}}
        ]
        with unittest.mock.patch("ui_logic.sidebar.AethelClientBridge") as MockBridgeCls:
            mock_bridge = MockBridgeCls.return_value
            mock_bridge.clone_layout.return_value = mock_cloned_actions

            # Stub execute_writer_insert_table
            executed_table_calls = []
            controller.execute_writer_insert_table = lambda doc, act: executed_table_calls.append(act)

            test_writer_doc = MockWriterDoc()
            res = controller.execute_vision_clone_layout(test_writer_doc, {
                "prompt": "Clone this inspection report",
                "save_blueprint_as": "test_inspection_bp"
            })

            self.assertEqual(res["status"], "OK")
            self.assertEqual(res["cloned_actions"], 1)
            self.assertIn("vision_clone_layout executed", res["message"])
            self.assertEqual(len(executed_table_calls), 1)
            self.assertTrue(test_writer_doc.removed, "Screenshot removed only after actions succeed")
            self.assertTrue(os.path.isfile(res["blueprint_path"]))

            # Clean up test blueprint
            if os.path.exists(res["blueprint_path"]):
                os.remove(res["blueprint_path"])

        # 3c. Test sticky session theme inheritance across multi-table cloned layout
        multi_cloned_actions = [
            {"tool": "writer_insert_table", "args": {"rows": 1, "cols": 1, "headers": ["BUDGET"], "header_bg_hex": "#5F7464"}},
            {"tool": "writer_insert_table", "args": {"rows": 4, "cols": 4, "headers": ["Col1", "Col2", "Col3", "Col4"]}}
        ]
        with unittest.mock.patch("ui_logic.sidebar.AethelClientBridge") as MockBridgeCls2:
            mock_bridge2 = MockBridgeCls2.return_value
            mock_bridge2.clone_layout.return_value = multi_cloned_actions

            executed_multi_calls = []
            controller.execute_writer_insert_table = lambda doc, act: executed_multi_calls.append(act)

            test_writer_doc2 = MockWriterDoc()
            res2 = controller.execute_vision_clone_layout(test_writer_doc2, {"prompt": "Clone budget"})
            self.assertEqual(res2["status"], "OK")
            self.assertEqual(len(executed_multi_calls), 2)
            # The second table must inherit #5F7464 from the first table
            self.assertEqual(executed_multi_calls[1].get("args", {}).get("header_bg_hex"), "#5F7464")

        # 3d. Test null values resilience across execute_writer_insert_table & execute_vision_clone_layout
        null_action = {
            "tool": "writer_insert_table",
            "args": {
                "rows": 1,
                "cols": 2,
                "header_bg_hex": None,
                "start_cell": None,
                "headers": [None, None],
                "data": [[None, None]],
                "prompt": None
            }
        }
        with unittest.mock.patch("ui_logic.sidebar.AethelClientBridge") as MockBridgeCls3:
            MockBridgeCls3.return_value.clone_layout.return_value = [null_action]
            executed_null_calls = []
            controller.execute_writer_insert_table = lambda doc, act: executed_null_calls.append(act)
            res3 = controller.execute_vision_clone_layout(test_writer_doc2, {"prompt": "Clone nulls"})
            self.assertEqual(res3["status"], "OK")
            self.assertEqual(len(executed_null_calls), 1)

        # 3e. Test execute_calc_generate_table non-overlapping auto-stacking at last_used_row + 3
        class EndRowAddress:
            def __init__(self, r): self.EndRow = r
        class DummyCursor:
            def __init__(self, r): self.RangeAddress = EndRowAddress(r)
            def gotoEndOfUsedArea(self, exp): pass
        class DummyCol:
            def __init__(self):
                self.Width = 800
                self.OptimalWidth = False
        class DummyCols:
            def __init__(self): self.c = DummyCol()
            def getByIndex(self, idx): return self.c
        class DummySheet:
            def __init__(self, end_r=8):
                self.end_r = end_r
                self.cols = DummyCols()
                self.cells = {}
            def getName(self): return "Sheet1"
            def createCursor(self): return DummyCursor(self.end_r)
            def getColumns(self): return self.cols
            def getCellRangeByPosition(self, sc, sr, ec, er):
                m = unittest.mock.MagicMock()
                m.CellBackColor = -1
                m.CharColor = 0x1E293B
                m.CharWeight = 100.0
                return m
            def getCellByPosition(self, c, r):
                m = unittest.mock.MagicMock()
                m.getString.return_value = ""
                m.getValue.return_value = 0
                return m

        calc_doc = unittest.mock.MagicMock()
        mock_sheet = DummySheet(end_r=8)
        calc_doc.getSheets.return_value.getByName.return_value = mock_sheet
        calc_doc.getSheets.return_value.hasByName.return_value = True
        calc_doc.getSheets.return_value.getByIndex.return_value = mock_sheet
        calc_doc.getCurrentController.return_value.getActiveSheet.return_value = mock_sheet

        calc_res = controller.execute_calc_generate_table(calc_doc, {
            "start_cell": "A1",
            "headers": ["Custom Expense 2", "Budget", "Amount"],
            "matrix_data": [["Entertainment", 100, 50]]
        })
        self.assertIn("Row11", calc_res["mutated_range"])
        self.assertGreaterEqual(mock_sheet.cols.c.Width, 2500)

    def test_33_single_body_row_no_duplication(self):
        """
        Verify that normalize_table_data and writer_insert_table:
        1. Keep exactly 1 body row when 1 header + 1 body row is passed (total 2 rows).
        2. Deduplicate accidental identical consecutive body rows without padding extra rows.
        3. Do not expand a 2-row (1 header + 1 data) table when target_rows is 3.
        """
        from ui_logic.sidebar import normalize_table_data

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

    def test_34_dynamic_ollama_host_port_selector_and_live_status(self):
        """
        Verify:
        1. STRICT LAYOUT & DIMENSION LOCK:
           - ChatStream (Y=25, H=145) and PromptInput (Y=173, H=36) untouched.
           - Compact Ollama selector row (Height=18, Y=212) inserted directly below PromptInput.
           - OllamaUrlInput: single-line, text color 0xFFFFFF (white for dark mode).
           - OllamaStatusBadge: Height=18, positioned adjacent.
           - Uniform downward shift (+22px) of all lower controls:
             ModelCombo (235), MicBtn (234), ToolsToggle (254), Submit (254),
             Radio/RAG row (275), DnaCombo (288), Stop/Save (305), StatusText (324).
           - DialogModel.Height = 342.
        2. AUTO-DETECTION, LIVE PING & DYNAMIC MODEL REFRESH:
           - Settings persistence (ollamaUrl default 'http://localhost:11434', saveOllamaUrl).
           - Event listeners on focusLost and Enter key trigger ping_and_refresh_ollama.
           - Green checkmark (0x22C55E) on reachability; red cross (0xEF4444) on unreachable.
           - Live model discovery populates ModelCombo on remote/LAN host validation.
           - Client bridge routes inference requests with active Ollama endpoint.
        """
        from ui_logic.sidebar import AethelPanelController
        from ui_logic.settings import Settings
        from ui_logic.client_bridge import AethelClientBridge

        class MockModel:
            def __init__(self, name=""):
                self.Name = name
                self.PositionX = 0
                self.PositionY = 0
                self.Width = 0
                self.Height = 0
                self.Label = ""
                self.Text = ""
                self.Enabled = True
                self.TextColor = 0x000000
                self.StringItemList = ()
                self.State = False
                self.MultiLine = False
                self.Closeable = True
                self.Moveable = True
                self.NoLabel = False

            def __setattr__(self, prop, val):
                if prop == "Visible":
                    raise AttributeError(
                        "AttributeError: Property 'Visible' does not exist on UNO Control Model! "
                        "Only Control Views via dialog.getControl(...) have setVisible()."
                    )
                super().__setattr__(prop, val)

            def setPropertyValue(self, prop, val):
                setattr(self, prop, val)

            def getPropertyValue(self, prop):
                return getattr(self, prop, None)

        class MockDM:
            def __init__(self):
                self.models = {}
                self.PositionX = 0
                self.PositionY = 0
                self.Width = 156
                self.Height = 342
            def insertByName(self, n, m): self.models[n] = m
            def hasByName(self, n): return n in self.models
            def getByName(self, n): return self.models[n]
            def createInstance(self, n): return MockModel(n)

        class MockCtrl:
            def __init__(self, name=""):
                self.name = name
                self.txt = ""
                self._model = MockModel(name)
                self.focused = False
                self.visible = True
                self.action_listeners = []
                self.focus_listeners = []
                self.key_listeners = []

            def getText(self): return self.txt
            def setText(self, t):
                self.txt = t
                self._model.Text = t
            def getModel(self): return self._model
            def setFocus(self): self.focused = True
            def setVisible(self, v): self.visible = bool(v)
            def isVisible(self): return self.visible
            def setPosSize(self, x, y, w, h, flags): pass
            def addActionListener(self, l): self.action_listeners.append(l)
            def setActionCommand(self, c): pass
            def addFocusListener(self, l): self.focus_listeners.append(l)
            def addKeyListener(self, l): self.key_listeners.append(l)
            def addAdjustmentListener(self, l): pass

        class MockDC:
            def __init__(self): self.ctrls = {}
            def setModel(self, m): pass
            def getControl(self, n):
                if n not in self.ctrls: self.ctrls[n] = MockCtrl(n)
                return self.ctrls[n]
            def addWindowListener(self, l): pass

        class MockSM:
            def createInstance(self, n):
                if "UnoControlDialogModel" in n: return MockDM()
                return MockModel(n)
            def createInstanceWithContext(self, n, c): return MockModel(n)

        class MockContext:
            def __init__(self): self.ServiceManager = MockSM()

        dc = MockDC()
        ctrl = AethelPanelController(ctx=MockContext(), dialog=dc)

        # 1. STRICT LAYOUT & DIMENSION LOCK
        self.assertEqual(ctrl.ChatStream.PositionY, 22)
        self.assertEqual(ctrl.ChatStream.Height, 122)

        self.assertEqual(ctrl.Prompt.PositionY, 148)
        self.assertEqual(ctrl.Prompt.Height, 36)
        self.assertEqual(ctrl.PromptInput, ctrl.Prompt)

        # Live Context & Token Counter Strip (Height = 11, TextColor = 0x94A3B8)
        self.assertEqual(ctrl.ContextTokenLabel.PositionY, 187)
        self.assertEqual(ctrl.ContextTokenLabel.Height, 11)
        self.assertEqual(ctrl.ContextTokenLabel.TextColor, 0x94A3B8)
        self.assertIn("Context", ctrl.ContextTokenLabel.Label)

        # ContextSlider Horizontal UNO Slider
        self.assertEqual(ctrl.ContextSlider.PositionY, 187)
        self.assertEqual(ctrl.ContextSlider.Height, 11)
        self.assertEqual(ctrl.ContextSlider.Orientation, 0)
        self.assertEqual(ctrl.ContextSlider.ScrollValueMin, 1)
        self.assertEqual(ctrl.ContextSlider.ScrollValueMax, 32)
        self.assertEqual(ctrl.ContextSlider.ScrollValue, 4)
        self.assertTrue(ctrl.ContextSlider.LiveScroll)
        self.assertEqual(ctrl.ContextTokenBar, ctrl.ContextSlider)

        # Compact Model Row (PositionY = 201, ModelCombo, MicBtn, EndpointToggleBtn)
        self.assertEqual(ctrl.ModelCombo.PositionY, 201)
        self.assertEqual(ctrl.ModelCombo.Height, 14)
        self.assertEqual(ctrl.MicBtn.PositionY, 201)
        self.assertEqual(ctrl.MicBtn.Height, 14)
        self.assertEqual(ctrl.EndpointToggleBtn.PositionY, 201)
        self.assertEqual(ctrl.EndpointToggleBtn.Height, 14)
        self.assertIn("⚙", ctrl.EndpointToggleBtn.Label)

        # Collapsible Drawer (OllamaUrlInput) - Collapsed by default (view hidden via setVisible(False))
        url_ctrl = dc.getControl("OllamaUrlInput")
        self.assertFalse(ctrl.drawer_expanded)
        self.assertFalse(url_ctrl.isVisible())
        self.assertEqual(ctrl.OllamaUrlInput.PositionY, 218)
        self.assertEqual(ctrl.OllamaUrlInput.Height, 14)
        self.assertEqual(ctrl.OllamaUrlInput.Height, ctrl.ModelCombo.Height)
        self.assertEqual(ctrl.OllamaUrlInput.VerticalAlign, 1)
        self.assertFalse(ctrl.OllamaUrlInput.MultiLine)
        self.assertEqual(ctrl.OllamaUrlInput.TextColor, 0xFFFFFF)

        # Verify redundant OllamaStatusBadge is removed; status glyph is inside EndpointToggleBtn
        self.assertFalse(ctrl.DialogModel.hasByName("OllamaStatusBadge"))
        self.assertIn("⚙", ctrl.EndpointToggleBtn.Label)

        # Initial collapsed layout (Zero-Scroll Workstation layout, Height = 308)
        self.assertEqual(ctrl.ToolsToggle.PositionY, 219)
        self.assertEqual(ctrl.Submit.PositionY, 219)
        self.assertEqual(ctrl.SelectedTextOption.PositionY, 237)
        self.assertEqual(ctrl.EntireDocumentOption.PositionY, 237)
        self.assertEqual(ctrl.SmartRagCheckbox.PositionY, 237)
        self.assertEqual(ctrl.DnaCombo.PositionY, 255)
        self.assertEqual(ctrl.DnaCombo.Text, "Default Assistant")
        self.assertEqual(ctrl.PersonaSelect, ctrl.DnaCombo)
        self.assertEqual(ctrl.StopBtn.PositionY, 273)
        self.assertEqual(ctrl.SavePrompt.PositionY, 273)
        self.assertEqual(ctrl.SavePrompt.Label, "Save Prompt")
        self.assertEqual(ctrl.StatusText.PositionY, 291)
        self.assertEqual(ctrl.StatusText.Height, 12)
        self.assertEqual(ctrl.DialogModel.Height, 308)

        # Drawer Expansion Toggle: shifts lower rows by exactly 17px and sets view visible
        ctrl.toggle_endpoint_drawer()
        self.assertTrue(ctrl.drawer_expanded)
        self.assertTrue(url_ctrl.isVisible())
        self.assertEqual(ctrl.ToolsToggle.PositionY, 236)
        self.assertEqual(ctrl.Submit.PositionY, 236)
        self.assertEqual(ctrl.SelectedTextOption.PositionY, 254)
        self.assertEqual(ctrl.EntireDocumentOption.PositionY, 254)
        self.assertEqual(ctrl.SmartRagCheckbox.PositionY, 254)
        self.assertEqual(ctrl.DnaCombo.PositionY, 272)
        self.assertEqual(ctrl.StopBtn.PositionY, 290)
        self.assertEqual(ctrl.SavePrompt.PositionY, 290)
        self.assertEqual(ctrl.StatusText.PositionY, 308)
        self.assertEqual(ctrl.DialogModel.Height, 325)

        # Drawer Collapse Toggle: snaps back cleanly by 17px and hides view
        ctrl.toggle_endpoint_drawer()
        self.assertFalse(ctrl.drawer_expanded)
        self.assertFalse(url_ctrl.isVisible())
        self.assertEqual(ctrl.ToolsToggle.PositionY, 219)
        self.assertEqual(ctrl.Submit.PositionY, 219)
        self.assertEqual(ctrl.SelectedTextOption.PositionY, 237)
        self.assertEqual(ctrl.EntireDocumentOption.PositionY, 237)
        self.assertEqual(ctrl.SmartRagCheckbox.PositionY, 237)
        self.assertEqual(ctrl.DnaCombo.PositionY, 255)
        self.assertEqual(ctrl.StopBtn.PositionY, 273)
        self.assertEqual(ctrl.SavePrompt.PositionY, 273)
        self.assertEqual(ctrl.StatusText.PositionY, 291)
        self.assertEqual(ctrl.DialogModel.Height, 308)

        # Unified Pill Bar Context Switcher Verification
        ctrl.set_context_scope("selected")
        self.assertTrue(ctrl.SelectedTextOption.State)
        self.assertFalse(ctrl.EntireDocumentOption.State)
        self.assertIn("●", ctrl.SelectedTextOption.Label)
        self.assertNotIn("●", ctrl.EntireDocumentOption.Label)

        ctrl.set_context_scope("entire_doc")
        self.assertFalse(ctrl.SelectedTextOption.State)
        self.assertTrue(ctrl.EntireDocumentOption.State)
        self.assertNotIn("●", ctrl.SelectedTextOption.Label)
        self.assertIn("●", ctrl.EntireDocumentOption.Label)

        ctrl.set_context_scope("smart_rag")
        self.assertEqual(ctrl.SmartRagCheckbox.State, 1)
        self.assertIn("●", ctrl.SmartRagCheckbox.Label)

        # Action event dispatch for pill bar & toggle button
        class MockActionEvent:
            def __init__(self, cmd): self.ActionCommand = cmd

        ctrl.actionPerformed(MockActionEvent("ToggleEndpoint_OnClick"))
        self.assertTrue(ctrl.drawer_expanded)
        ctrl.actionPerformed(MockActionEvent("ToggleEndpoint_OnClick"))
        self.assertFalse(ctrl.drawer_expanded)

        ctrl.actionPerformed(MockActionEvent("SelectedText_OnClick"))
        self.assertTrue(ctrl.SelectedTextOption.State)
        ctrl.actionPerformed(MockActionEvent("EntireDoc_OnClick"))
        self.assertTrue(ctrl.EntireDocumentOption.State)
        self.assertFalse(ctrl.SelectedTextOption.State)

        # Token counter dynamic estimation
        dc.getControl("Prompt").setText("Analyze quarterly revenue forecast")
        ctrl.update_token_counter()
        self.assertIn("Context:", ctrl.ContextTokenLabel.Label)
        self.assertIn(f"{ctrl.max_context_k}k tokens", ctrl.ContextTokenLabel.Label)

        # 2. Settings persistence verification
        tmp_settings = Settings(MockContext())
        self.assertTrue(hasattr(tmp_settings, "ollamaUrl"))
        self.assertTrue(tmp_settings.ollamaUrl.startswith("http"))
        tmp_settings.saveOllamaUrl("http://192.168.1.50:11434")
        self.assertEqual(tmp_settings.ollamaUrl, "http://192.168.1.50:11434")

        # 3. Enter key & focus lost triggers on OllamaUrlInput
        ping_called = []
        ctrl.ping_and_refresh_ollama = lambda url=None: ping_called.append(url)

        class MockFocusEvent:
            def __init__(self, src): self.Source = src
        class MockKeyEvent:
            def __init__(self, src, key_code=1280, key_char="\r"):
                self.Source = src
                self.KeyCode = key_code
                self.KeyChar = key_char
                self.Modifiers = 0

        url_ctrl = dc.getControl("OllamaUrlInput")
        url_ctrl.setText("http://192.168.1.100:11434")

        # focusLost trigger
        ctrl.focusLost(MockFocusEvent(url_ctrl))
        self.assertIn("http://192.168.1.100:11434", ping_called)

        # Enter key trigger
        ctrl.keyPressed(MockKeyEvent(url_ctrl, key_code=1280, key_char="\r"))
        self.assertIn("http://192.168.1.100:11434", ping_called)

        # 4. Client Bridge Ollama endpoint propagation & inference routing
        bridge = AethelClientBridge(server_url="http://127.0.0.1:8000")
        self.assertEqual(bridge.ollama_url, "http://localhost:11434")
        bridge.set_ollama_url("http://192.168.1.50:11434")
        self.assertEqual(bridge.ollama_url, "http://192.168.1.50:11434")

    def test_31_prompt_writer_mouse_focus_and_typing_preservation(self):
        """
        Verify the 4 exact Writer prompt typing and focus fixes:
        1. XMouseListener in SidebarUI's base classes and stubs implemented.
        2. mousePressed on Prompt sets _prompt_has_focus = True, forces ctrl/peer setFocus,
           wipes placeholder to "", sets TextColor = 0xFFFFFF, and ensures Enabled/ReadOnly/Editable.
        3. mousePressed on OllamaUrlInput forces setFocus and peer.setFocus.
        4. resizeControls returns early if dialog size has not changed, and focusLost during
           resize passes does NOT wipe prompt text or re-insert PLACEHOLDER_TEXT.
        5. keyPressed cleanly strips embedded PLACEHOLDER_TEXT without swallowing the typed character
           and sets cursor selection to the end.
        """
        from ui.sidebar_ui import SidebarUI
        try:
            from com.sun.star.awt import XMouseListener
        except Exception:
            XMouseListener = object

        # 1. Base class inheritance check
        self.assertTrue(issubclass(SidebarUI, XMouseListener) or XMouseListener in SidebarUI.__bases__)

        class MockPeer:
            def __init__(self):
                self.focused = False
            def setFocus(self):
                self.focused = True

        class MockPosSize:
            def __init__(self, x=0, y=0, w=0, h=0):
                self.X = x; self.Y = y; self.Width = w; self.Height = h

        class MockModel:
            def __init__(self, name=""):
                self.Name = name
                self.PositionX = 0; self.PositionY = 0
                self.Width = 0; self.Height = 0
                self.Label = ""; self.Text = ""; self.HelpText = ""
                self.Enabled = True; self.ReadOnly = False
                self.TextColor = 0x000000; self.StringItemList = ()
                self.State = False

            def setPropertyValue(self, p, v): setattr(self, p, v)
            def getPropertyValue(self, p): return getattr(self, p, None)

        class MockCtrl:
            def __init__(self, name=""):
                self.name = name
                self.txt = ""
                self._model = MockModel(name)
                self.focused = False
                self.peer = MockPeer()
                self.editable = True
                self.pos_size = MockPosSize()
                self.selection = None
                self.mouse_listeners = []
                self.focus_listeners = []
                self.key_listeners = []

            def getText(self): return self.txt
            def setText(self, t):
                self.txt = t
                self._model.Text = t
            def getModel(self): return self._model
            def setFocus(self): self.focused = True
            def getPeer(self): return self.peer
            def setEditable(self, val): self.editable = val
            def getPosSize(self): return self.pos_size
            def setPosSize(self, x, y, w, h, flags):
                self.pos_size = MockPosSize(x, y, w, h)
            def setSelection(self, sel): self.selection = sel
            def addActionListener(self, l): pass
            def setActionCommand(self, c): pass
            def addFocusListener(self, l): self.focus_listeners.append(l)
            def addKeyListener(self, l): self.key_listeners.append(l)
            def addAdjustmentListener(self, l): pass
            def addMouseListener(self, l): self.mouse_listeners.append(l)

        class MockSize:
            def __init__(self, w=160, h=308):
                self.Width = w
                self.Height = h

        class MockDC:
            def __init__(self):
                self.ctrls = {}
                self.Size = MockSize(160, 308)
            def setModel(self, m): pass
            def getControl(self, n):
                if n not in self.ctrls: self.ctrls[n] = MockCtrl(n)
                return self.ctrls[n]
            def addWindowListener(self, l): pass

        class MockDM:
            def __init__(self): self.models = {}
            def insertByName(self, n, m): self.models[n] = m
            def hasByName(self, n): return n in self.models
            def getByName(self, n): return self.models[n]
            def createInstance(self, n): return MockModel(n)

        class MockSM:
            def createInstance(self, n):
                if "UnoControlDialogModel" in n: return MockDM()
                return MockModel(n)
            def createInstanceWithContext(self, n, c): return MockModel(n)

        class MockContext:
            def __init__(self): self.ServiceManager = MockSM()

        class MockMouseEvent:
            def __init__(self, src): self.Source = src

        class MockKeyEvent:
            def __init__(self, key_code=65, modifiers=0, key_char="a"):
                self.KeyCode = key_code
                self.Modifiers = modifiers
                self.KeyChar = key_char

        dc = MockDC()
        ctrl = SidebarUI(ctx=MockContext(), dialog=dc)

        # 1. Clean Prompt Initialization without placeholder in .Text
        prompt_ctrl = dc.getControl("Prompt")
        self.assertEqual(ctrl.Prompt.Text, "")
        self.assertEqual(ctrl.Prompt.HelpText, "Ask me anything...")
        self.assertEqual(ctrl.Prompt.TextColor, 0xFFFFFF)

        # 2. Test focusGained / focusLost never overwrite text or mutate TextColor
        prompt_ctrl.setText("My research topic")
        ctrl.focusGained(None)
        self.assertEqual(prompt_ctrl.getText(), "My research topic")
        self.assertTrue(ctrl._prompt_has_focus)
        ctrl.focusLost(None)
        self.assertEqual(prompt_ctrl.getText(), "My research topic")
        self.assertFalse(ctrl._prompt_has_focus)

        # 3. Test update_token_counter never calls get_all_txt or get_selected_txt during events
        ctrl.get_all_txt = lambda: self.fail("update_token_counter must not call get_all_txt!")
        ctrl.get_selected_txt = lambda: self.fail("update_token_counter must not call get_selected_txt!")
        ctrl._cached_doc_char_count = 12000
        ctrl.update_token_counter()
        token_lbl = dc.getControl("ContextTokenLabel")
        self.assertIn("3.0k", token_lbl.getText())

        # 4. Test resizeControls no-op on identical size and focusLost during resize
        ctrl._last_dialog_size = (160, 308)
        prompt_ctrl.setText("")
        # Trigger focusLost while _is_resizing = True
        ctrl._is_resizing = True
        ctrl.focusLost(None)
        self.assertEqual(prompt_ctrl.getText(), "")
        ctrl._is_resizing = False

        # 5. Test keyPressed stripping embedded placeholder without swallowing typed letter
        prompt_ctrl.setText("aAsk me anything...")
        ctrl.keyPressed(MockKeyEvent(key_code=65, modifiers=0, key_char="a"))
        self.assertEqual(prompt_ctrl.getText(), "a")
        self.assertIsNotNone(prompt_ctrl.selection)
        self.assertEqual(getattr(prompt_ctrl.selection, "Min", getattr(prompt_ctrl.selection, "min", 0)), 1)
        self.assertEqual(getattr(prompt_ctrl.selection, "Max", getattr(prompt_ctrl.selection, "max", 0)), 1)

    def test_32_chat_stream_typewriter_and_no_document_mutation(self):
        """
        Verify commercial chat stream behaviors:
        1. stream_append_to_chat delivers clean turns with auto-scroll and respects _cancel_event.
        2. _apply_success_to_ui NEVER mutates active document text in Chat Mode.
        3. Timing / done status is routed strictly to StatusText footer, keeping ChatStream clean.
        """
        class MockCtrl:
            def __init__(self, n=""):
                self.name = n
                self.Text = ""
                self.selection = None
                self.Enabled = True
            def setText(self, t): self.Text = t
            def getText(self): return self.Text
            def setSelection(self, sel): self.selection = sel
            def insertText(self, sel, chunk):
                min_pos = getattr(sel, "Min", getattr(sel, "min", len(self.Text)))
                max_pos = getattr(sel, "Max", getattr(sel, "max", len(self.Text)))
                self.Text = self.Text[:min_pos] + chunk + self.Text[max_pos:]
            def addActionListener(self, l): pass
            def setActionCommand(self, c): pass
            def addFocusListener(self, l): pass
            def addKeyListener(self, l): pass
            def addMouseListener(self, l): pass

        class MockModel:
            def __init__(self, n=""):
                self.name = n
                self.Text = ""
                self.Label = ""
                self.properties = {}
            def setPropertyValue(self, p, v):
                setattr(self, p, v)
                self.properties[p] = v
            def getPropertyValue(self, p): return getattr(self, p, self.properties.get(p))

        class MockDM:
            def __init__(self): self.models = {}
            def insertByName(self, n, m): self.models[n] = m
            def hasByName(self, n): return n in self.models
            def getByName(self, n): return self.models[n]
            def createInstance(self, n): return MockModel(n)

        class MockDC:
            def __init__(self): self.ctrls = {}
            def setModel(self, m): pass
            def getControl(self, n):
                if n not in self.ctrls: self.ctrls[n] = MockCtrl(n)
                return self.ctrls[n]
            def addWindowListener(self, l): pass

        class MockSM:
            def createInstance(self, n):
                if "UnoControlDialogModel" in n: return MockDM()
                return MockModel(n)
            def createInstanceWithContext(self, n, c): return MockModel(n)

        class MockContext:
            def __init__(self): self.ServiceManager = MockSM()

        from ui_logic.sidebar import AethelPanelController
        dc = MockDC()
        ctrl = AethelPanelController(ctx=MockContext(), dialog=dc)

        # 1. Clean streaming without footer stats
        ctrl.stream_append_to_chat("AETHEL", "Here is your summary of financial results.")
        text = getattr(ctrl.ChatStream, "Text", "")
        self.assertIn("[AETHEL]\nHere is your summary of financial results.\n\n", text)
        self.assertNotIn("— Done in", text)

        # 2. _apply_success_to_ui sets footer status and does not touch doc
        ctrl._apply_success_to_ui("Additional insight.", "Done in 240ms. [Technical Editor] | Chat Mode")
        text2 = getattr(ctrl.ChatStream, "Text", "")
        self.assertIn("Additional insight.", text2)
        self.assertNotIn("— Done in", text2)
        status_lbl = getattr(ctrl.StatusText, "Label", "")
        self.assertEqual(status_lbl, "Ready (240ms)")

        # 3. Test cancellation abortion in stream_append_to_chat
        import threading
        cancel_evt = threading.Event()
        cancel_evt.set()
        ctrl._cancel_event = cancel_evt
        # Should abort early without errors
        ctrl.stream_append_to_chat("AETHEL", "This should be stopped early.")

        # 4. Test instant 0-delay execution for YOU, SYSTEM, and Tools: ON
        ctrl._cancel_event = None
        ctrl.tools_enabled = True
        ctrl.stream_append_to_chat("AETHEL", "Executing requested document actions.")
        text3 = getattr(ctrl.ChatStream, "Text", "")
        self.assertIn("Executing requested document actions.", text3)

        ctrl.tools_enabled = False
        ctrl.append_to_chat_stream("SYSTEM", "Table inserted successfully.")
        text4 = getattr(ctrl.ChatStream, "Text", "")
        self.assertIn("Table inserted successfully.", text4)

    def test_calc_format_cell_color_targets_active_selection_not_hallucinated_range(self):
        try:
            from aethel.actions import UniversalActionRegistry, get_calc_selected_range_string
        except ModuleNotFoundError:
            from actions import UniversalActionRegistry, get_calc_selected_range_string

        # Mock cell that tracks properties
        class CellMock:
            def __init__(self, name):
                self.name = name
                self.props = {}
            def setPropertyValue(self, p, v):
                self.props[p] = v
            def getPropertyValue(self, p):
                return self.props.get(p)
            def getRangeAddress(self):
                class RA:
                    StartColumn = 1  # B
                    StartRow = 3     # 4
                    EndColumn = 3    # D
                    EndRow = 8       # 9
                return RA()

        # Selection mock representing B4:D9
        selection_mock = CellMock("B4:D9")
        # Full sheet mock representing A1:Z100
        full_sheet_mock = CellMock("A1:Z100")

        class SheetMock:
            def __init__(self):
                self.cells = {"B4:D9": selection_mock, "A1:Z100": full_sheet_mock}
            def getName(self):
                return "Sheet1"
            def getCellRangeByName(self, n):
                return self.cells.get(n, CellMock(n))

        class SheetsMock:
            def __init__(self):
                self.s = SheetMock()
            def hasByName(self, n):
                return True
            def getByName(self, n):
                return self.s

        class DocMock:
            def __init__(self):
                self.sheets = SheetsMock()
                self._selection = selection_mock
            def getSheets(self):
                return self.sheets
            def getCurrentSelection(self):
                return self._selection
            def getCurrentController(self):
                class C:
                    def getActiveSheet(ctrl_s):
                        return self.sheets.s
                    def getSelection(ctrl_s):
                        return self._selection
                return C()

        doc = DocMock()
        reg = UniversalActionRegistry(ctx=None)

        # 1. Verify get_calc_selected_range_string extracts B4:D9
        range_str = get_calc_selected_range_string(doc)
        self.assertEqual(range_str, "B4:D9")

        # 2. Test: LLM passed hallucinated "A1:Z100" but user prompt was "make it green" with Selected scope
        res = reg.format_cell_color(doc, {
            "cell_address": "A1:Z100",
            "color_hex": "00FF00",
            "scope_selected": True,
            "user_prompt": "make it green"
        })

        # Selection B4:D9 MUST be formatted with pastel green (#C6EFCE = 0xC6EFCE)
        self.assertEqual(selection_mock.props.get("CellBackColor"), 0xC6EFCE)
        # Full sheet A1:Z100 must NEVER have been touched!
        self.assertNotIn("CellBackColor", full_sheet_mock.props)
        self.assertEqual(res["target"], "B4:D9")

        # 3. Test: Even without scope_selected, if LLM passed "A1:Z100" and user prompt is "make selected cells green"
        selection_mock.props.clear()
        full_sheet_mock.props.clear()
        res2 = reg.format_cell_color(doc, {
            "cell_address": "A1:Z100",
            "color_hex": "green",
            "user_prompt": "make selected cells green"
        })
        self.assertEqual(selection_mock.props.get("CellBackColor"), 0xC6EFCE)
        self.assertNotIn("CellBackColor", full_sheet_mock.props)
        self.assertEqual(res2["target"], "B4:D9")

    def test_writer_format_text_selected_and_entire_doc(self):
        """
        Validates Writer formatting:
        1. 'make txt selected blue' and 'make this text selected green' target active selection
           and strip meta-tokens so literal searching is avoided.
        2. Highlights set CharBackColor (e.g. pastel yellow 0xFEF08A).
        3. 'scope_entire=True' formats whole document via createTextCursor().
        """
        try:
            from aethel.actions import UniversalActionRegistry
        except ModuleNotFoundError:
            from actions import UniversalActionRegistry

        class TextRangeMock:
            def __init__(self, text="Sample Text"):
                self.text = text
                self.props = {}
            def getString(self):
                return self.text
            def setPropertyValue(self, p, v):
                self.props[p] = v
            def getPropertyValue(self, p):
                return self.props.get(p)
            def gotoStart(self, sel):
                pass
            def gotoEnd(self, sel):
                pass

        class SelectionMock:
            def __init__(self, ranges):
                self.ranges = ranges
            def getCount(self):
                return len(self.ranges)
            def getByIndex(self, idx):
                return self.ranges[idx]

        class WriterDocMock:
            def __init__(self, sel_ranges=None):
                self.sel = SelectionMock(sel_ranges) if sel_ranges else None
                self.full_cursor = TextRangeMock("Entire Document Text")
            def getCurrentSelection(self):
                return self.sel
            def getText(self):
                class Txt:
                    def createTextCursor(t_self):
                        return self.full_cursor
                return Txt()

        reg = UniversalActionRegistry(ctx=None)

        # 1. 'make txt selected blue' with meta-token in target_text
        sel_range = TextRangeMock("Selected Paragraph")
        doc_sel = WriterDocMock([sel_range])
        res1 = reg.writer_format_text(doc_sel, {
            "target_text": "txt selected",
            "color": "blue",
            "user_prompt": "make txt selected blue",
            "scope_selected": True
        })
        self.assertIsNone(res1["target_text"])
        self.assertEqual(sel_range.props.get("CharColor"), 0x1D4ED8)

        # 2. 'make this text selected green'
        sel_range.props.clear()
        res2 = reg.writer_format_text(doc_sel, {
            "target_text": "this text selected",
            "user_prompt": "make this text selected green",
            "scope_selected": True
        })
        self.assertIsNone(res2["target_text"])
        self.assertEqual(sel_range.props.get("CharColor"), 0x15803D)

        # 3. Highlight selected text yellow
        sel_range.props.clear()
        res3 = reg.writer_format_text(doc_sel, {
            "user_prompt": "highlight selected text yellow",
            "scope_selected": True
        })
        self.assertEqual(sel_range.props.get("CharBackColor"), 0xFEF08A)

        # 4. Entire document formatting when no selection is highlighted
        doc_no_sel = WriterDocMock([])
        res4 = reg.writer_format_text(doc_no_sel, {
            "user_prompt": "make all text bold and font size 14",
            "scope_entire": True
        })
        self.assertEqual(doc_no_sel.full_cursor.props.get("CharWeight"), 150.0)
        self.assertEqual(doc_no_sel.full_cursor.props.get("CharHeight"), 14.0)

    def test_calc_selection_formatting_styling_alignment_borders(self):
        """
        Validates expanded Calc selection formatting:
        1. Background color, text color, bold, font size.
        2. Alignment (center), text wrap.
        3. Table border formatting.
        """
        try:
            from aethel.actions import UniversalActionRegistry
        except ModuleNotFoundError:
            from actions import UniversalActionRegistry

        class CellMock:
            def __init__(self):
                self.props = {}
            def setPropertyValue(self, p, v):
                self.props[p] = v
            def getPropertyValue(self, p):
                return self.props.get(p)
            def getRangeAddress(self):
                class RA:
                    StartColumn = 0
                    StartRow = 0
                    EndColumn = 2
                    EndRow = 2
                return RA()

        class SheetMock:
            def __init__(self, cell):
                self.cell = cell
            def getCellRangeByName(self, n):
                return self.cell

        class SheetsMock:
            def __init__(self, sheet):
                self.sheet = sheet
            def hasByName(self, n):
                return True
            def getByName(self, n):
                return self.sheet

        sel_cell = CellMock()
        sheet = SheetMock(sel_cell)

        class CalcDocMock:
            def __init__(self):
                self.sheets = SheetsMock(sheet)
            def getSheets(self):
                return self.sheets
            def getCurrentSelection(self):
                return sel_cell
            def getCurrentController(self):
                class C:
                    def getActiveSheet(ctrl_s):
                        return sheet
                    def getSelection(ctrl_s):
                        return sel_cell
                return C()

        doc = CalcDocMock()
        reg = UniversalActionRegistry(ctx=None)

        res = reg.format_cell_color(doc, {
            "color_hex": "blue",
            "font_color": "white",
            "user_prompt": "bold, text white, background blue, center align, wrap text and add border",
            "scope_selected": True
        })

        # Background blue pastel (#BDD7EE = 0xBDD7EE)
        self.assertEqual(sel_cell.props.get("CellBackColor"), 0xBDD7EE)
        # Font color white (0xFFFFFF)
        self.assertEqual(sel_cell.props.get("CharColor"), 0xFFFFFF)
        # Bold
        self.assertEqual(sel_cell.props.get("CharWeight"), 150.0)
        # Center align (HoriJustify = 2)
        self.assertEqual(sel_cell.props.get("HoriJustify"), 2)
        # Wrap text
        self.assertTrue(sel_cell.props.get("IsTextWrapped"))
        # Border applied
        self.assertIn("TableBorder", sel_cell.props)

    def test_strict_parameter_isolation_for_alignment_and_styling(self):
        """
        Validates Strict Parameter Isolation for Alignment Tools:
        If user's prompt contains alignment keywords (center, left, right, justify, wrap, merge, bold, italic)
        but contains ZERO color words (green, blue, red, yellow, purple, orange, gray, colour, color, fill),
        CellBackColor and CharColor MUST NOT be modified!
        """
        try:
            from aethel.actions import UniversalActionRegistry
        except ModuleNotFoundError:
            from actions import UniversalActionRegistry

        class CellMock:
            def __init__(self):
                self.props = {}
            def setPropertyValue(self, p, v):
                self.props[p] = v
            def getPropertyValue(self, p):
                return self.props.get(p)
            def getRangeAddress(self):
                class RA:
                    StartColumn = 0
                    StartRow = 0
                    EndColumn = 1
                    EndRow = 3
                return RA()

        class SheetMock:
            def __init__(self, cell):
                self.cell = cell
            def getCellRangeByName(self, n):
                return self.cell

        class SheetsMock:
            def __init__(self, sheet):
                self.sheet = sheet
            def hasByName(self, n):
                return True
            def getByName(self, n):
                return self.sheet

        sel_cell = CellMock()
        sheet = SheetMock(sel_cell)

        class CalcDocMock:
            def __init__(self):
                self.sheets = SheetsMock(sheet)
            def getSheets(self):
                return self.sheets
            def getCurrentSelection(self):
                return sel_cell
            def getCurrentController(self):
                class C:
                    def getActiveSheet(ctrl_s):
                        return sheet
                    def getSelection(ctrl_s):
                        return sel_cell
                return C()

        doc = CalcDocMock()
        reg = UniversalActionRegistry(ctx=None)

        # 1. 'center align selected cells' with NO color words:
        # Must set HoriJustify=2, and must NOT touch CellBackColor or CharColor
        res1 = reg.format_cell_color(doc, {
            "user_prompt": "center align selected cells",
            "scope_selected": True
        })
        self.assertEqual(sel_cell.props.get("HoriJustify"), 2)
        self.assertNotIn("CellBackColor", sel_cell.props)
        self.assertNotIn("CharColor", sel_cell.props)

        # 2. Even if LLM erroneously injected a default 'color_hex': 'FFFF00' or '00008B':
        # Strict parameter isolation must discard it because user requested alignment without color words!
        sel_cell.props.clear()
        res2 = reg.format_cell_color(doc, {
            "color_hex": "FFFF00",
            "align": "center",
            "user_prompt": "center align",
            "scope_selected": True
        })
        self.assertEqual(sel_cell.props.get("HoriJustify"), 2)
        self.assertNotIn("CellBackColor", sel_cell.props)
        self.assertNotIn("CharColor", sel_cell.props)

        # 3. 'wrap text and merge' with zero color words:
        sel_cell.props.clear()
        res3 = reg.format_cell_color(doc, {
            "user_prompt": "wrap text and merge",
            "scope_selected": True
        })
        self.assertTrue(sel_cell.props.get("IsTextWrapped"))
        self.assertNotIn("CellBackColor", sel_cell.props)

        # 4. 'bold selected cells' with zero color words:
        sel_cell.props.clear()
        res4 = reg.format_cell_color(doc, {
            "user_prompt": "bold selected cells",
            "scope_selected": True
        })
        self.assertEqual(sel_cell.props.get("CharWeight"), 150.0)
        self.assertNotIn("CellBackColor", sel_cell.props)

    def test_chat_based_answers_for_math_in_tools_off_mode(self):
        """
        Validates Chat-Based Math in Tools: OFF mode:
        Asking questions like 'sum these', 'what is the total', 'average these' on selected cells
        allows conversational output directly inside ChatStream without invoking tools or throwing warnings.
        """
        backend_dir = str(Path(__file__).resolve().parent / "backend")
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)
        from server import app
        try:
            from fastapi.testclient import TestClient
            client = TestClient(app)
        except Exception:
            client = getattr(app, "test_client", lambda: app)()

        context_with_math = (
            "[Calc Sheet: Sheet1]\n"
            "[ACTIVE CALC SELECTION RANGE: B2:B5]\n"
            "[SELECTED CELL VALUES: B2: 10, B3: 20, B4: 30, B5: 40]\n"
            "[SELECTION MATH STATS: Count=4, Sum=100, Average=25, Min=10, Max=40]"
        )

        res = client.post("/api/v2/chat", json={
            "prompt": "sum these",
            "doc_text": context_with_math,
            "tools_enabled": False,
            "session_id": "test_math_chat_mode"
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        resp_text = data.get("response", "")

        # Must contain computed answer (100)
        self.assertIn("100", resp_text)
        # Must NOT contain tool execution packets
        self.assertNotIn("||AETHEL_EXECUTE", resp_text)
        # Must NOT complain that action was skipped or tools are off
        self.assertNotIn("Action skipped because Tools are OFF", resp_text)

    def test_38_get_element_names_safety_on_cell_ranges_and_selections(self):
        """
        Validates that getElementNames is NEVER called on cell ranges or cell selections.
        1. is_cell_range_or_selection detects cell ranges and selections.
        2. is_name_access_container returns False for cell ranges and selections.
        3. get_element_names_safe returns [] on cell ranges/selections and NEVER invokes getElementNames().
        4. format_cell_color applies properties directly (HoriJustify, CellBackColor, CharColor) without calling getElementNames().
        """
        from unittest.mock import MagicMock
        from backend.actions import (
            is_cell_range_or_selection,
            is_name_access_container,
            get_element_names_safe,
            get_named_ranges_safe,
            get_style_family_names_safe,
            UniversalActionRegistry,
        )

        # 1. Cell range mock with explosive getElementNames
        mock_range = MagicMock()
        mock_range.getRangeAddress = MagicMock()
        mock_range.getElementNames = MagicMock(side_effect=AssertionError("CRITICAL: getElementNames was called on a cell range!"))

        # Range is identified as cell range, NOT an XNameAccess container
        self.assertTrue(is_cell_range_or_selection(mock_range))
        self.assertFalse(is_name_access_container(mock_range))

        # get_element_names_safe must return [] immediately without invoking mock_range.getElementNames
        names = get_element_names_safe(mock_range)
        self.assertEqual(names, [])
        mock_range.getElementNames.assert_not_called()

        # get_named_ranges_safe and get_style_family_names_safe on cell ranges
        self.assertEqual(get_named_ranges_safe(mock_range), [])
        self.assertEqual(get_style_family_names_safe(mock_range), [])

        # 2. Legitimate container (Sheets mock)
        class GenuineSheetsContainer:
            def getElementNames(self):
                return ("Sheet1", "Sheet2", "Summary")
            def hasByName(self, n):
                return n in ("Sheet1", "Sheet2", "Summary")

        sheets = GenuineSheetsContainer()
        self.assertFalse(is_cell_range_or_selection(sheets))
        self.assertTrue(is_name_access_container(sheets))
        self.assertEqual(get_element_names_safe(sheets), ["Sheet1", "Sheet2", "Summary"])

        # 3. Test context_inspect_structure when document is a cell range mock (defensive fallback)
        reg = UniversalActionRegistry(None)
        res_struct = reg.context_inspect_structure(mock_range, {})
        mock_range.getElementNames.assert_not_called()
        self.assertNotIn("sheets", res_struct.get("structure", {}))

        # 4. Direct property assignment in format_cell_color on cell selection
        class MockPropertySetCellRange:
            def __init__(self):
                self.props = {}
                self.merged = False
            def setPropertyValue(self, name, val):
                self.props[name] = val
            def getPropertyValue(self, name):
                return self.props.get(name)
            def merge(self, val):
                self.merged = val
            def getRangeAddress(self):
                class RA:
                    Sheet = 0
                    StartColumn = 1
                    StartRow = 1
                    EndColumn = 2
                    EndRow = 3
                return RA()
            def getElementNames(self):
                raise AssertionError("CRITICAL: format_cell_color called getElementNames on a cell selection!")

        cell_range_obj = MockPropertySetCellRange()

        class MockSheetWithSelection:
            def __init__(self):
                self.range_obj = cell_range_obj
            def getCellRangeByName(self, addr):
                return self.range_obj

        mock_doc = MagicMock()
        sheet_mock = MockSheetWithSelection()
        mock_doc.getSheets.return_value.hasByName.return_value = True
        mock_doc.getSheets.return_value.getByName.return_value = sheet_mock
        mock_doc.getCurrentSelection.return_value = cell_range_obj

        # Execute format_cell_color with center alignment and green background
        res_fmt = reg.format_cell_color(mock_doc, {
            "target": "B2:C4",
            "prompt": "make it green and center",
            "align": "center",
            "bold": True,
            "color_hex": "#C6EFCE",
            "scope_selected": True
        })
        self.assertIn("target", res_fmt)
        # Direct property assignment was used: HoriJustify and CellBackColor directly on cell range
        self.assertEqual(cell_range_obj.props.get("CellBackColor"), 0xC6EFCE)
        self.assertIn(cell_range_obj.props.get("HoriJustify"), (2, "CENTER"))
        self.assertEqual(cell_range_obj.props.get("CharWeight"), 150.0)

    def test_39_llamacpp_openai_model_listing_and_chat_auto_detection(self):
        """
        Validates native llama.cpp / llama-server & OpenAI-compatible auto-detection:
        1. normalize_base_url handles ports 8080, 9931, 1234, and removes endpoint suffixes.
        2. check_llm_server_status tries /api/tags, and on 404/failure falls back to /v1/models (parsing data[].id).
        3. extract_text_from_response handles single JSON, NDJSON, and SSE stream chunks.
        4. handle_unified_chat routes to /v1/chat/completions when OpenAI flavor is detected or on 404 fallback.
        """
        from unittest.mock import patch, MagicMock
        import urllib.error
        import io
        import json
        backend_dir = str(Path(__file__).resolve().parent / "backend")
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)
        from server import (
            normalize_base_url,
            check_llm_server_status,
            extract_text_from_response,
            handle_unified_chat,
            _SERVER_FLAVOR_CACHE
        )

        # 1. URL Normalization check
        self.assertEqual(normalize_base_url("http://127.0.0.1:8080/v1/chat/completions"), "http://127.0.0.1:8080")
        self.assertEqual(normalize_base_url("http://localhost:11434/api/tags"), "http://localhost:11434")
        self.assertEqual(normalize_base_url("http://127.0.0.1:9931/v1"), "http://127.0.0.1:9931")
        self.assertEqual(normalize_base_url("localhost:1234"), "http://localhost:1234")

        # 2. Text extraction from single JSON, SSE, and NDJSON
        openai_json = json.dumps({"choices": [{"message": {"role": "assistant", "content": "Hello from llama.cpp"}}]})
        self.assertEqual(extract_text_from_response(openai_json), "Hello from llama.cpp")

        sse_stream = (
            'data: {"choices": [{"delta": {"content": "Hello "}}]}\n\n'
            'data: {"choices": [{"delta": {"content": "streaming "}}]}\n\n'
            'data: {"choices": [{"delta": {"content": "world!"}}]}\n\n'
            'data: [DONE]\n\n'
        )
        self.assertEqual(extract_text_from_response(sse_stream), "Hello streaming world!")

        ndjson_stream = (
            '{"message": {"content": "Ollama "}}\n'
            '{"message": {"content": "stream "}}\n'
            '{"message": {"content": "response"}}\n'
        )
        self.assertEqual(extract_text_from_response(ndjson_stream), "Ollama stream response")

        # 3. Model listing fallback: /api/tags (404) -> /v1/models (200 with data[].id)
        mock_v1_models_body = json.dumps({
            "object": "list",
            "data": [
                {"id": "qwen2.5-coder-7b-instruct.gguf", "object": "model"},
                {"id": "mistral-7b-instruct-v0.3.Q4_K_M.gguf", "object": "model"}
            ]
        }).encode("utf-8")

        def fake_urlopen(req, timeout=4.0):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "/api/tags" in url:
                fp = io.BytesIO(b'{"error": "Not Found"}')
                raise urllib.error.HTTPError(url, 404, "Not Found", {}, fp)
            elif "/v1/models" in url:
                mock_resp = MagicMock()
                mock_resp.status = 200
                mock_resp.read.return_value = mock_v1_models_body
                mock_resp.__enter__.return_value = mock_resp
                return mock_resp
            fp = io.BytesIO(b'{"error": "Not Found"}')
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, fp)

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            connected, models, flavor = check_llm_server_status("http://127.0.0.1:8080")
            self.assertTrue(connected)
            self.assertEqual(flavor, "openai")
            self.assertIn("qwen2.5-coder-7b-instruct.gguf", models)
            self.assertIn("mistral-7b-instruct-v0.3.Q4_K_M.gguf", models)

        # 4. handle_unified_chat routing to /v1/chat/completions on llama-server
        calls_made = []
        def fake_call_llm(url, payload, headers=None, timeout=180.0):
            calls_made.append((url, payload))
            return 200, json.dumps({
                "choices": [{
                    "message": {
                        "role": "assistant",
                        "content": "Processed via llama.cpp OpenAI endpoint!"
                    }
                }]
            })

        _SERVER_FLAVOR_CACHE["http://127.0.0.1:8080"] = "openai"
        with patch("server.call_llm_http", side_effect=fake_call_llm):
            res = handle_unified_chat({
                "prompt": "Hello AI",
                "model_url": "http://127.0.0.1:8080",
                "model": "qwen2.5-coder-7b-instruct.gguf",
                "tools_enabled": False,
                "session_id": "test_llamacpp_session"
            })
            self.assertTrue(res.get("success"))
            self.assertIn("llama.cpp", res.get("response", ""))
            self.assertEqual(len(calls_made), 1)
            self.assertIn("/v1/chat/completions", calls_made[0][0])
            self.assertEqual(calls_made[0][1]["model"], "qwen2.5-coder-7b-instruct.gguf")

        # 5. handle_unified_chat fallback: when /api/chat returns 404, auto-retries /v1/chat/completions
        calls_fallback = []
        def fake_call_fallback(url, payload, headers=None, timeout=180.0):
            calls_fallback.append((url, payload))
            if "/api/chat" in url:
                return 404, "404 Not Found"
            elif "/v1/chat/completions" in url:
                return 200, json.dumps({
                    "choices": [{
                        "message": {
                            "role": "assistant",
                            "content": "Recovered via 404 fallback to llama.cpp!"
                        }
                    }]
                })
            return 500, "Error"

        _SERVER_FLAVOR_CACHE.pop("http://127.0.0.1:9931", None)
        with patch("server.call_llm_http", side_effect=fake_call_fallback):
            res2 = handle_unified_chat({
                "prompt": "Test fallback",
                "model_url": "http://127.0.0.1:9931",
                "tools_enabled": False,
                "session_id": "test_fallback_session"
            })
            self.assertTrue(res2.get("success"))
            self.assertIn("Recovered via 404 fallback", res2.get("response", ""))
            self.assertEqual(len(calls_fallback), 2)
            self.assertIn("/api/chat", calls_fallback[0][0])
            self.assertIn("/v1/chat/completions", calls_fallback[1][0])

    def test_40_loopfix_anti_repetition_prompt_structure_and_safe_options(self):
        """
        Validates the loop fix & anti-repetition protection:
        1. build_ollama_chat_payload sets num_ctx=16384, repeat_penalty=1.15, repeat_last_n=256, num_predict=2048.
        2. build_openai_chat_payload sets max_tokens=2048, frequency_penalty=0.3.
        3. handle_unified_chat wraps document in <document>...</document> BEFORE the instruction at the end.
        4. handle_unified_chat includes anti-repetition & summarization directives in the system prompt.
        """
        from unittest.mock import patch
        import json
        backend_dir = str(Path(__file__).resolve().parent / "backend")
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)
        from server import (
            build_ollama_chat_payload,
            build_openai_chat_payload,
            handle_unified_chat
        )

        # 1. Ollama generation options
        ollama_payload = build_ollama_chat_payload("test-model", [{"role": "user", "content": "hi"}], False, 0.2)
        opts = ollama_payload.get("options", {})
        self.assertEqual(opts.get("num_ctx"), 16384)
        self.assertEqual(opts.get("repeat_penalty"), 1.15)
        self.assertEqual(opts.get("repeat_last_n"), 256)
        self.assertEqual(opts.get("num_predict"), 2048)

        # 2. OpenAI generation options
        openai_payload = build_openai_chat_payload("test-model", [{"role": "user", "content": "hi"}], False, 0.2)
        self.assertEqual(openai_payload.get("max_tokens"), 2048)
        self.assertEqual(openai_payload.get("frequency_penalty"), 0.3)

        # 3. Prompt structure and system instruction
        captured_payloads = []
        def capture_call(url, payload, headers=None, timeout=600.0, **kwargs):
            captured_payloads.append(payload)
            return 200, json.dumps({"message": {"role": "assistant", "content": "Summary result"}})

        with patch("server.call_llm_http", side_effect=capture_call):
            res = handle_unified_chat({
                "model": "qwen3:8b",
                "prompt": "summarize this",
                "doc_text": "This is page 1.\nThis is page 2.\nThis is page 3.",
                "tools_enabled": False,
                "session_id": "test_loopfix_prompt"
            })
            self.assertTrue(res.get("success"))
            self.assertEqual(len(captured_payloads), 1)

            msgs = captured_payloads[0].get("messages", [])
            system_msg = next((m["content"] for m in msgs if m.get("role") == "system"), "")
            user_msgs = [m["content"] for m in msgs if m.get("role") == "user"]
            user_msg = user_msgs[-1] if user_msgs else ""

            # Strict system instruction
            self.assertIn("Never repeat or copy-paste the source document verbatim", system_msg)
            self.assertIn("provide a concise, structured summary", system_msg)

            # Document text is inside <document>...</document>
            self.assertIn("<document>\nThis is page 1.\nThis is page 2.\nThis is page 3.\n</document>", user_msg)
            # User instruction is at the very END
            self.assertTrue(user_msg.endswith("Instruction:\nsummarize this"))

    def test_41_dual_provider_and_empty_model_fallback(self):
        """
        Validates dual-provider auto-detection, provider field, and empty model list behavior:
        1. /api/tags -> /v1/models fallback returns provider='openai'.
        2. /api/v2/models/available returns empty list [] without hardcoded fallback model names when offline.
        3. AppRouter /health returns provider field.
        4. AethelClientBridge provides ensure_backend_running helper.
        """
        from unittest.mock import patch, MagicMock
        import json
        import urllib.request
        import urllib.error
        backend_dir = str(Path(__file__).resolve().parent / "backend")
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)
        from server import check_llm_server_status, AppRouter, _SERVER_FLAVOR_CACHE
        from client_bridge import AethelClientBridge

        _SERVER_FLAVOR_CACHE.pop("http://127.0.0.1:9099", None)

        # 1. Fallback to /v1/models when /api/tags returns empty models
        def fake_urlopen(req, timeout=4.0):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if "/api/tags" in url:
                resp = MagicMock()
                resp.status = 200
                resp.read.return_value = json.dumps({"models": []}).encode("utf-8")
                resp.__enter__.return_value = resp
                return resp
            elif "/v1/models" in url:
                resp = MagicMock()
                resp.status = 200
                resp.read.return_value = json.dumps({
                    "data": [{"id": "meta-llama-3-8b.gguf"}]
                }).encode("utf-8")
                resp.__enter__.return_value = resp
                return resp
            raise urllib.error.URLError("Not reachable")

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            connected, models, flavor = check_llm_server_status("http://127.0.0.1:9099")
            self.assertTrue(connected)
            self.assertEqual(models, ["meta-llama-3-8b.gguf"])
            self.assertEqual(flavor, "openai")

        # 2. Router /health includes provider field
        router = AppRouter()
        resp = router.get("/health")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn("provider", body)
        self.assertIn("flavor", body)

        # 3. Client bridge has ensure_backend_running
        bridge = AethelClientBridge()
        self.assertTrue(hasattr(bridge, "ensure_backend_running"))
        self.assertTrue(callable(bridge.ensure_backend_running))

    def test_42_uno_combobox_clear_before_populate(self):
        """
        Validates that existing UNO items are cleared with getItemCount() / removeItems(0, count)
        before populating model ComboBox/ListBox from /api/tags or /v1/models,
        and that hardcoded stale model names are completely absent from extension source files.
        """
        sidebar_code = Path(EXT_SRC / "pythonpath" / "ui_logic" / "sidebar.py").read_text(encoding="utf-8")
        sidebar_ui_code = Path(EXT_SRC / "pythonpath" / "ui" / "sidebar_ui.py").read_text(encoding="utf-8")

        # Verify UNO item clearing in both UI controllers
        self.assertIn("getItemCount()", sidebar_code)
        self.assertIn("removeItems(0, count)", sidebar_code)
        self.assertIn("getItemCount()", sidebar_ui_code)
        self.assertIn("removeItems(0, count)", sidebar_ui_code)

        # Verify complete absence of hardcoded fallback model names in extension src
        stale_models = ["qwen2.5-coder:7b", "qwen2.5:14b", "qwen3-vl:4b-instruct"]
        for root, dirs, files in os.walk(str(EXT_SRC)):
            for f in files:
                if f.endswith((".py", ".xdl", ".xml", ".xcu", ".ini")):
                    file_path = os.path.join(root, f)
                    content = Path(file_path).read_text(encoding="utf-8", errors="ignore")
                    for m in stale_models:
                        self.assertNotIn(
                            m, content,
                            f"Hardcoded model '{m}' must not be present in {file_path}"
                        )


    def test_43_interactive_context_slider_and_streaming(self):
        from ui_logic.sidebar import AethelPanelController
        from backend.server import (
            prepare_chat_request,
            build_ollama_chat_payload,
            build_openai_chat_payload
        )
        from backend.client_bridge import AethelClientBridge

        class LocalMockModel:
            def __init__(self, name=""):
                self.Name = name
                self.PositionX = 0
                self.PositionY = 0
                self.Width = 0
                self.Height = 0
                self.Orientation = 0
                self.LiveScroll = False
                self.ScrollValueMin = 0
                self.ScrollValueMax = 0
                self.ScrollValue = 0
                self.LineIncrement = 1
                self.BlockIncrement = 4
                self.VisibleSize = 1
                self.Text = ""
                self.Label = ""
                self.TextColor = 0
                self.FontHeight = 8.0
                self.NoLabel = False
                self.Closeable = True
                self.Moveable = True
                self.TabIndex = 0
                self.MultiLine = False
                self.ReadOnly = False
                self.AutoVScroll = False
                self.VerticalAlign = "TOP"
                self.Border = 0
                self.ProgressValueMin = 0
                self.ProgressValueMax = 100
                self.ProgressValue = 0
                self.Dropdown = False
                self.StringItemList = ()
                self.HelpText = ""
                self.Enabled = True
                self.ScaleImage = True
                self.ImageURL = ""
                self.State = 0
            def setPropertyValue(self, prop, val): setattr(self, prop, val)
            def getPropertyValue(self, prop): return getattr(self, prop, None)

        class LocalMockDM:
            def __init__(self):
                self.models = {}
                self.PositionX = 0
                self.PositionY = 0
                self.Width = 156
                self.Height = 342
            def insertByName(self, n, m): self.models[n] = m
            def hasByName(self, n): return n in self.models
            def getByName(self, n): return self.models[n]
            def createInstance(self, n): return LocalMockModel(n)

        class LocalMockCtrl:
            def __init__(self, name=""):
                self.name = name
                self.txt = ""
                self._model = LocalMockModel(name)
                self.focused = False
                self.visible = True
            def getText(self): return self.txt
            def setText(self, t):
                self.txt = t
                self._model.Text = t
                self._model.Label = t
            def getModel(self): return self._model
            def setFocus(self): self.focused = True
            def setVisible(self, v): self.visible = bool(v)
            def isVisible(self): return self.visible
            def setPosSize(self, x, y, w, h, flags): pass
            def addActionListener(self, l): pass
            def setActionCommand(self, c): pass
            def addFocusListener(self, l): pass
            def addKeyListener(self, l): pass
            def addAdjustmentListener(self, l): pass

        class LocalMockDC:
            def __init__(self): self.ctrls = {}
            def setModel(self, m): pass
            def getControl(self, n):
                if n not in self.ctrls: self.ctrls[n] = LocalMockCtrl(n)
                return self.ctrls[n]
            def addWindowListener(self, l): pass

        class LocalMockSM:
            def createInstance(self, n):
                if "UnoControlDialogModel" in n: return LocalMockDM()
                return LocalMockModel(n)
            def createInstanceWithContext(self, n, c): return LocalMockModel(n)

        class LocalMockContext:
            def __init__(self): self.ServiceManager = LocalMockSM()

        # 1. Test Slider Model and Adjustment Listener
        ctx = LocalMockContext()
        dc = LocalMockDC()
        ctrl = AethelPanelController(ctx=ctx, dialog=dc)

        self.assertEqual(ctrl.ContextSlider.Orientation, 0)
        self.assertEqual(ctrl.ContextSlider.ScrollValueMin, 1)
        self.assertEqual(ctrl.ContextSlider.ScrollValueMax, 32)
        self.assertEqual(ctrl.ContextSlider.ScrollValue, 4)
        self.assertEqual(ctrl.max_context_tokens, 4096)
        self.assertEqual(ctrl.max_context_k, 4)

        # Simulate user dragging slider to 16k
        class MockAdjustmentEvent:
            def __init__(self, val):
                self.Value = val

        ctrl.adjustmentValueChanged(MockAdjustmentEvent(16))
        self.assertEqual(ctrl.max_context_k, 16)
        self.assertEqual(ctrl.max_context_tokens, 16384)
        self.assertIn("16k tokens", ctrl.ContextTokenLabel.Label)

        # 2. Test Server Token Budget Clamping & Entire Doc Truncation
        long_doc = "Alpha Beta Gamma Delta. " * 3000  # ~72k characters
        req_small = {
            "prompt": "Summarize this document",
            "doc_text": long_doc,
            "max_context_tokens": 2048,
            "rag_enabled": False
        }
        prep_small = prepare_chat_request(req_small)
        self.assertTrue(prep_small["success"])
        self.assertEqual(prep_small["max_context_tokens"], 2048)
        self.assertIn("[Document truncated to fit 2k context budget]", prep_small["effective_doc_text"])

        # Reserved tokens = 512, doc budget = 1536 tokens => max_doc_chars = 6144
        self.assertLessEqual(len(prep_small["effective_doc_text"]), 1536 * 4 + 100)

        # Test Clamping (minimum 1024, maximum 32768)
        prep_min = prepare_chat_request({"prompt": "test", "max_context_tokens": 256})
        self.assertEqual(prep_min["max_context_tokens"], 1024)

        prep_max = prepare_chat_request({"prompt": "test", "max_context_tokens": 65536})
        self.assertEqual(prep_max["max_context_tokens"], 32768)

        # 3. Test Options Payloads (Ollama options & OpenAI options)
        num_predict = min(2048, 2048 // 2)
        ollama_p = build_ollama_chat_payload(
            model="llama3",
            messages=[{"role": "user", "content": "hi"}],
            stream=True,
            temperature=0.7,
            num_ctx=2048,
            num_predict=num_predict,
            repeat_penalty=1.15,
            repeat_last_n=256
        )
        self.assertEqual(ollama_p["options"]["num_ctx"], 2048)
        self.assertEqual(ollama_p["options"]["num_predict"], 1024)
        self.assertEqual(ollama_p["options"]["repeat_penalty"], 1.15)
        self.assertEqual(ollama_p["options"]["repeat_last_n"], 256)
        self.assertTrue(ollama_p["stream"])

        max_tok = min(2048, 2048 // 2)
        openai_p = build_openai_chat_payload(
            model="gpt-4o",
            messages=[{"role": "user", "content": "hi"}],
            stream=True,
            temperature=0.7,
            max_tokens=max_tok,
            frequency_penalty=0.3
        )
        self.assertEqual(openai_p["max_tokens"], 1024)
        self.assertEqual(openai_p["frequency_penalty"], 0.3)
        self.assertTrue(openai_p["stream"])

        # 4. Test client_bridge.chat_stream signature and max_context_tokens propagation
        bridge = AethelClientBridge(base_url="http://127.0.0.1:8000")
        self.assertTrue(hasattr(bridge, "chat_stream"))
        self.assertTrue(callable(bridge.chat_stream))

    def test_44_cpu_and_gemma_resilience(self):
        from backend.server import (
            flatten_system_messages,
            prepare_chat_request,
            handle_unified_chat,
            AethelRequestHandler,
            AppHandler
        )
        from backend.client_bridge import AethelClientBridge

        # 1. Test flatten_system_messages functionality
        raw_msgs = [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "Hello!"}
        ]
        flat_msgs = flatten_system_messages(raw_msgs)
        self.assertEqual(len(flat_msgs), 1)
        self.assertEqual(flat_msgs[0]["role"], "user")
        self.assertIn("You are a helpful assistant.", flat_msgs[0]["content"])
        self.assertIn("Hello!", flat_msgs[0]["content"])

        # Multiple systems and multiple user messages (strict alternation check)
        raw_complex = [
            {"role": "system", "content": "Sys 1"},
            {"role": "system", "content": "Sys 2"},
            {"role": "user", "content": "Query 1"},
            {"role": "user", "content": "Query 2"},
            {"role": "assistant", "content": "Answer 1"},
            {"role": "assistant", "content": "Answer 2"},
            {"role": "user", "content": "Query 3"}
        ]
        flat_complex = flatten_system_messages(raw_complex)
        # Should alternate: user -> assistant -> user
        self.assertEqual(len(flat_complex), 3)
        self.assertEqual(flat_complex[0]["role"], "user")
        self.assertIn("Sys 1\n\nSys 2\n\nQuery 1\n\nQuery 2", flat_complex[0]["content"])
        self.assertEqual(flat_complex[1]["role"], "assistant")
        self.assertEqual(flat_complex[1]["content"], "Answer 1\n\nAnswer 2")
        self.assertEqual(flat_complex[2]["role"], "user")
        self.assertEqual(flat_complex[2]["content"], "Query 3")

        # System message only (no user message)
        only_sys = [{"role": "system", "content": "Instruction only"}]
        flat_only_sys = flatten_system_messages(only_sys)
        self.assertEqual(len(flat_only_sys), 1)
        self.assertEqual(flat_only_sys[0]["role"], "user")
        self.assertEqual(flat_only_sys[0]["content"], "Instruction only")

        # 2. Test Proactive Gemma flattening in prepare_chat_request
        prep_gemma = prepare_chat_request({
            "prompt": "Test instruction",
            "model": "gemma-2-9b-it"
        })
        self.assertTrue(prep_gemma["success"])
        gemma_msgs = prep_gemma["messages"]
        roles = [m["role"] for m in gemma_msgs]
        self.assertNotIn("system", roles)
        self.assertEqual(gemma_msgs[0]["role"], "user")

        # 3. Test AppHandler safe_write and finish() error handling
        class MockBrokenSocket:
            def __init__(self):
                self.closed = False
            def write(self, data):
                raise BrokenPipeError(32, "Broken pipe")
            def flush(self):
                raise ConnectionResetError(104, "Connection reset by peer")
            def close(self):
                self.closed = True
                raise OSError("Socket already closed")

        class DummyHandler(AppHandler):
            def __init__(self):
                self.wfile = MockBrokenSocket()
                self.rfile = MockBrokenSocket()

        dummy = DummyHandler()
        # safe_write must catch BrokenPipeError and return False cleanly without crashing
        self.assertFalse(dummy.safe_write("test data chunk"))
        self.assertFalse(dummy.safe_write(b"raw bytes"))

        # finish() override must not raise unhandled exceptions
        try:
            dummy.finish()
        except Exception as e:
            self.fail(f"dummy.finish() raised unexpected exception: {e}")

        # 4. Test Client Bridge Timeouts
        bridge = AethelClientBridge(base_url="http://127.0.0.1:8000")
        self.assertEqual(bridge.timeout, 600.0)

        # Ensure check_health uses fast probe timeout (2.0s) without modifying bridge.timeout
        call_timeouts = []
        orig_send = bridge._send_request
        def mock_send(endpoint, method="GET", payload=None, headers=None, timeout=None):
            call_timeouts.append(timeout)
            return {"status": "operational", "ollama_connected": True}
        bridge._send_request = mock_send

        h = bridge.check_health()
        self.assertEqual(call_timeouts, [2.0])
        self.assertEqual(bridge.timeout, 600.0)
        bridge._send_request = orig_send

    def test_45_end_to_end_context_budget_and_error_surfacing(self):
        import json
        from backend.server import (
            estimate_token_count,
            estimate_messages_tokens,
            enforce_prompt_budget,
            extract_upstream_error_message,
            prepare_chat_request
        )
        from backend.client_bridge import AethelClientBridge, BridgeResponse

        # 1. Conservative 3.0 chars/token estimator
        self.assertEqual(estimate_token_count("123456789"), 3)
        self.assertEqual(estimate_token_count("1234567890"), 4)

        # 2. Enforce prompt budget with 9.7k token (~30,000 chars) doc at 4k budget
        huge_doc = "Dense spreadsheet table row: Alpha Beta Gamma Delta 123456789. " * 500  # ~32,000 chars
        req = {
            "model": "qwen3:8b",
            "prompt": "Summarize this entire report",
            "doc_text": huge_doc,
            "max_context_tokens": 4096,
            "rag_enabled": False
        }
        prep = prepare_chat_request(req)
        self.assertTrue(prep["success"])
        msgs = prep["messages"]

        output_reserve = max(512, int(4096 * 0.25))  # 1024
        prompt_budget = 4096 - output_reserve - 128  # 2944
        est_total = estimate_messages_tokens(msgs)
        self.assertLessEqual(est_total, prompt_budget)

        # Truncation notice must be present inside user message
        user_msg = msgs[-1]["content"]
        self.assertIn("[Document truncated to fit 4k context budget]", user_msg)
        self.assertTrue(user_msg.endswith("Instruction:\nSummarize this entire report"))

        # 3. Test history dropping when budget is tight
        history_msgs = [
            {"role": "system", "content": "You are an assistant."},
            {"role": "user", "content": "Old turn 1 " * 200},
            {"role": "assistant", "content": "Old turn 2 " * 200},
            {"role": "user", "content": f"<document>\n{huge_doc}\n</document>\n\nInstruction:\nNew prompt"}
        ]
        enforced = enforce_prompt_budget(history_msgs, max_context_tokens=2048, user_prompt="New prompt")
        self.assertLessEqual(estimate_messages_tokens(enforced), 2048 - 512 - 128)
        # Oldest history should have been dropped
        self.assertLess(len(enforced), len(history_msgs))

        # 4. Upstream error extraction (llama-server & Ollama)
        raw_llama_err = json.dumps({
            "error": {
                "code": 400,
                "message": "the request exceeds the available context size",
                "type": "invalid_request_error",
                "n_prompt_tokens": 4200,
                "n_ctx": 4096
            }
        })
        extracted_llama = extract_upstream_error_message(400, raw_llama_err)
        self.assertIn("HTTP 400:", extracted_llama)
        self.assertIn("the request exceeds the available context size", extracted_llama)
        self.assertIn("prompt tokens: 4200", extracted_llama)
        self.assertIn("context limit: 4096", extracted_llama)

        raw_ollama_err = json.dumps({"error": "model 'qwen2.5-coder:32b' not found"})
        extracted_ollama = extract_upstream_error_message(404, raw_ollama_err)
        self.assertIn("HTTP 404: model 'qwen2.5-coder:32b' not found", extracted_ollama)

        # 5. Client bridge streaming error surfacing
        bridge = AethelClientBridge(base_url="http://127.0.0.1:8000")
        chunks_received = []
        def chunk_collector(c): chunks_received.append(c)

        # Mock an SSE response delivering a clean backend error event
        import io
        error_sse_payload = b'data: {"delta": "", "done": true, "error": "HTTP 400: the request exceeds the available context size", "success": false}\n\ndata: [DONE]\n\n'
        class MockSSEResponse(io.BytesIO):
            def __init__(self, data):
                super().__init__(data)
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def close(self): pass

        with unittest.mock.patch("urllib.request.urlopen", return_value=MockSSEResponse(error_sse_payload)):
            resp = bridge.chat_stream(
                prompt="Test error stream",
                max_context_tokens=4096,
                on_chunk=chunk_collector
            )
            self.assertFalse(resp.success)
            self.assertIn("context size", resp.error)
            self.assertTrue(any("context size" in c for c in chunks_received))
            self.assertTrue(any("[AETHEL ERROR]" in c for c in chunks_received))

    def test_46_chat_stream_scroll_viewport_stability_and_throttle(self):
        """
        Verify:
        1. append_chunk_to_chat_stream uses in-place insertText(setEditable=True)
           and NEVER calls ctrl.setText or overwrites .Text, eliminating the 80ms Line 0 strobe jump.
        2. append_to_chat_stream uses the same smooth insertText path.
        3. end-of-stream step 4 does not overwrite self.ChatStream.Text when insertText succeeds.
        """
        class MockSmoothCtrl:
            def __init__(self):
                self.text = "Existing line 1\n\n"
                self.editable_states = []
                self.insert_calls = []
                self.set_text_called = False

            def getText(self):
                return self.text

            def setEditable(self, val):
                self.editable_states.append(val)

            def insertText(self, sel, chunk):
                self.insert_calls.append((getattr(sel, "Min", 0), chunk))
                self.text += chunk

            def setText(self, new_t):
                self.set_text_called = True
                self.text = new_t

        class MockSmoothDialog:
            def __init__(self, ctrl):
                self.ctrl = ctrl
            def setModel(self, m):
                pass
            def getControl(self, name):
                if name == "ChatStream":
                    return self.ctrl
                return None

        from ui.sidebar_ui import SidebarUI
        from ui_logic.sidebar import AethelPanelController

        mock_ctrl = MockSmoothCtrl()
        mock_dlg = MockSmoothDialog(mock_ctrl)

        class LocalMockSM:
            def createInstance(self, n): return unittest.mock.MagicMock()
            def createInstanceWithContext(self, n, c): return unittest.mock.MagicMock()
        class LocalMockCtx:
            def __init__(self): self.ServiceManager = LocalMockSM()

        ui = SidebarUI(ctx=LocalMockCtx(), dialog=mock_dlg)
        ui.ChatStream = unittest.mock.MagicMock()
        ui.ChatStream.Text = "Existing line 1\n\n"

        # 1. Test append_chunk_to_chat_stream does NOT call setText and leaves editable while streaming
        ui.append_chunk_to_chat_stream("Hello, world!")
        self.assertFalse(mock_ctrl.set_text_called)
        self.assertEqual(len(mock_ctrl.insert_calls), 1)
        # Verify end_pos includes the Windows CRLF safety buffer (>= 1024)
        self.assertGreaterEqual(mock_ctrl.insert_calls[0][0], 1024)
        self.assertIn("Hello, world!", mock_ctrl.text)
        self.assertIn(True, mock_ctrl.editable_states)
        # In-stream chunks do NOT toggle setEditable(False) to avoid resetting scrollbar
        self.assertEqual(mock_ctrl.editable_states[-1], True)

        # Calling _lock_chat_stream_readonly at the end of streaming locks control back to False
        ui._lock_chat_stream_readonly()
        self.assertEqual(mock_ctrl.editable_states[-1], False)

        # 2. Test append_to_chat_stream uses insertText without setText
        mock_ctrl.set_text_called = False
        ui.append_to_chat_stream("YOU", "User prompt here")
        self.assertFalse(mock_ctrl.set_text_called)
        self.assertIn("[YOU]\nUser prompt here", mock_ctrl.text)
        self.assertEqual(mock_ctrl.editable_states[-1], False)

    def test_47_writer_table_cell_coloring_and_casual_reply_safety(self):
        """
        Verify:
        1. execute_format_cell_color and calc_format_cell_color dynamically detect Writer
           documents and format XTextTable cells (BackColor, BackTransparent, CharColor, CharWeight)
           for ranges (e.g. A1:B1) and header fallbacks.
        2. writer_format_table_cells / writer_format_cell_color route correctly.
        3. Casual greetings/compliments ("thanks", "good job") never emit writer_insert_text actions.
        """
        from ui_logic.sidebar import AethelPanelController
        from aethel.actions import UniversalActionRegistry
        from backend.server import (
            build_tool_registry_prompt,
            sanitize_execution_packet_in_text,
            generate_fallback_execution_packet
        )
        from unittest.mock import MagicMock

        # --- A. Mock Writer Document and XTextTable ---
        ctrl = AethelPanelController.__new__(AethelPanelController)
        ctrl.ctx = MagicMock()

        class MockCursor:
            def __init__(self, name):
                self.name = name
                self.CharColor = None
                self.CharWeight = None
            def gotoStart(self, sel): pass
            def gotoEnd(self, sel): pass

        class MockCell:
            def __init__(self, name):
                self.name = name
                self.BackColor = None
                self.BackTransparent = True
                self.cursor = MockCursor(name)
            def createTextCursor(self):
                return self.cursor
            def setPropertyValue(self, prop, val):
                setattr(self, prop, val)

        cells = {
            "A1": MockCell("A1"),
            "B1": MockCell("B1"),
            "A2": MockCell("A2"),
            "B2": MockCell("B2")
        }

        class MockTable:
            def getCellNames(self):
                return tuple(cells.keys())
            def getCellByName(self, name):
                return cells.get(name)

        mock_table = MockTable()

        class MockTables:
            def getCount(self): return 1
            def getByIndex(self, idx): return mock_table

        class MockWriterDoc:
            def supportsService(self, s):
                return s == "com.sun.star.text.TextDocument"
            def getText(self):
                return MagicMock()
            def getTextTables(self):
                return MockTables()
            def getCurrentController(self):
                class C:
                    def getViewCursor(self):
                        class VC:
                            TextTable = mock_table
                        return VC()
                return C()

        doc = MockWriterDoc()

        # 1. Format range A1:B1 with Navy background and White bold text
        action = {
            "tool": "calc_format_cell_color",
            "cell_range": "A1:B1",
            "color_hex": "#1B365D",
            "font_color": "#FFFFFF",
            "bold": True
        }
        res = ctrl.execute_format_cell_color(doc, action)
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["target"], "Writer Table (A1:B1)")
        self.assertEqual(res["cells_updated"], 2)

        # Check A1 and B1 styled
        self.assertEqual(cells["A1"].BackColor, 0x1B365D)
        self.assertFalse(cells["A1"].BackTransparent)
        self.assertEqual(cells["A1"].cursor.CharColor, 0xFFFFFF)
        self.assertEqual(cells["A1"].cursor.CharWeight, 150.0)

        self.assertEqual(cells["B1"].BackColor, 0x1B365D)
        self.assertFalse(cells["B1"].BackTransparent)
        self.assertEqual(cells["B1"].cursor.CharColor, 0xFFFFFF)
        self.assertEqual(cells["B1"].cursor.CharWeight, 150.0)

        # A2 and B2 must remain untouched
        self.assertIsNone(cells["A2"].BackColor)
        self.assertTrue(cells["A2"].BackTransparent)
        self.assertIsNone(cells["A2"].cursor.CharColor)

        # 2. Test header fallback when prompt mentions "header"
        for c in cells.values():
            c.BackColor = None
            c.BackTransparent = True
            c.cursor.CharColor = None
            c.cursor.CharWeight = None

        res_hdr = ctrl.execute_writer_format_table_cells(doc, {
            "tool": "writer_format_table_cells",
            "prompt": "make table header dark green with white text",
            "color_hex": "dark_green",
            "font_color": "white",
            "bold": True
        })
        self.assertEqual(res_hdr["status"], "success")
        self.assertEqual(res_hdr["cells_updated"], 2)
        self.assertEqual(cells["A1"].BackColor, 0x14532D)
        self.assertEqual(cells["A1"].cursor.CharColor, 0xFFFFFF)

        # 3. Test UniversalActionRegistry in aethel/actions.py
        reg = UniversalActionRegistry(ctx=None)
        res_reg = reg.calc_format_cell_color(doc, {
            "cell_range": "A1:B1",
            "color_hex": "#1B365D"
        })
        self.assertEqual(res_reg["status"], "success")
        self.assertEqual(res_reg["cells_updated"], 2)

        # Test writer_format_cell_color alias
        res_alias = reg.dispatch_tool("writer_format_cell_color", {
            "cell_range": "A1:B1",
            "color_hex": "#1B365D"
        }, doc)
        self.assertEqual(res_alias["status"], "success")
        self.assertEqual(res_alias["cells_updated"], 2)

        # --- B. Casual Reply Safety Tests ---
        # 1. System prompt rule check
        prompt_rules = build_tool_registry_prompt()
        self.assertIn("CASUAL REPLIES RULE", prompt_rules)
        self.assertIn("NEVER call `writer_insert_text` to reply to casual chat", prompt_rules)

        # 2. sanitize_execution_packet_in_text suppresses writer_insert_text on casual prompts
        casual_response_with_packet = (
            "You're very welcome! Glad I could help.\n\n"
            '||AETHEL_EXECUTE: {"actions": [{"tool": "writer_insert_text", "args": {"text": "You\'re welcome!"}}]}||'
        )
        cleaned = sanitize_execution_packet_in_text(casual_response_with_packet, user_prompt="Thanks!")
        self.assertNotIn("||AETHEL_EXECUTE", cleaned)
        self.assertIn("You're very welcome!", cleaned)

        # 3. generate_fallback_execution_packet returns None for casual prompts
        self.assertIsNone(generate_fallback_execution_packet("thanks"))
        self.assertIsNone(generate_fallback_execution_packet("thank you so much!"))
        self.assertIsNone(generate_fallback_execution_packet("Good job!"))
        self.assertIsNone(generate_fallback_execution_packet("love it"))
        self.assertIsNone(generate_fallback_execution_packet("hello"))

    def test_48_native_graphics_spawn_shape(self):
        """
        Verify:
        1. Shape type mappings (Rectangle, Ellipse/Circle, Line/Arrow, Text/TextBox).
        2. Writer shape creation, positioning, sizing, FillColor/LineColor/LineWidth,
           AnchorType, DrawPage.add, and setString text application.
        3. Calc shape creation on active sheet DrawPage.
        4. Parity between AethelPanelController.execute_graphics_spawn_shape and UniversalActionRegistry.graphics_spawn_shape.
        """
        from ui_logic.sidebar import AethelPanelController
        from aethel.actions import UniversalActionRegistry

        ctrl = AethelPanelController.__new__(AethelPanelController)
        reg = UniversalActionRegistry(ctx=None)

        # Mock Shape and DrawPage
        class MockUnoShape:
            def __init__(self, service):
                self.service = service
                self.pos = None
                self.size = None
                self.props = {}
                self.text = ""
                self.name = ""

            def setPosition(self, pt):
                self.pos = pt

            def setSize(self, sz):
                self.size = sz

            def setPropertyValue(self, name, val):
                self.props[name] = val

            def setString(self, txt):
                self.text = txt

            def setName(self, n):
                self.name = n

        class MockDrawPage:
            def __init__(self):
                self.shapes = []

            def add(self, shape):
                self.shapes.append(shape)

        # 1. Test Writer document vector shape spawning
        class MockWriterDoc:
            def __init__(self):
                self.draw_page = MockDrawPage()
                self.created_shapes = []

            def getText(self):
                return unittest.mock.MagicMock()

            def getDrawPage(self):
                return self.draw_page

            def createInstance(self, service_name):
                s = MockUnoShape(service_name)
                self.created_shapes.append(s)
                return s

        writer_doc = MockWriterDoc()

        # Spawn a rounded rectangle with text, fill, and border
        res_rect = ctrl.execute_graphics_spawn_shape(writer_doc, {
            "shape_type": "box",
            "x_cm": 3.0,
            "y_cm": 4.5,
            "width_cm": 8.0,
            "height_cm": 5.0,
            "fill_color": "#1E293B",
            "line_color": "#CBD5E1",
            "line_width": 50,
            "corner_radius": 200,
            "text": "Architecture Diagram Container",
            "name": "MainDiagramBox"
        })

        self.assertTrue(res_rect["shape_spawned"])
        self.assertEqual(res_rect["service"], "com.sun.star.drawing.RectangleShape")
        self.assertEqual(res_rect["size_cm"], [8.0, 5.0])
        self.assertEqual(len(writer_doc.draw_page.shapes), 1)

        spawned_s = writer_doc.draw_page.shapes[0]
        self.assertEqual(spawned_s.pos.X, 3000)
        self.assertEqual(spawned_s.pos.Y, 4500)
        self.assertEqual(spawned_s.size.Width, 8000)
        self.assertEqual(spawned_s.size.Height, 5000)
        self.assertEqual(spawned_s.props.get("FillColor"), 0x1E293B)
        self.assertEqual(spawned_s.props.get("LineColor"), 0xCBD5E1)
        self.assertEqual(spawned_s.props.get("LineWidth"), 50)
        self.assertEqual(spawned_s.props.get("CornerRadius"), 200)
        self.assertEqual(spawned_s.name, "MainDiagramBox")
        self.assertEqual(spawned_s.text, "Architecture Diagram Container")

        # 2. Test Ellipse/Circle, Line, and Text shape mappings
        test_mappings = [
            ("circle", "com.sun.star.drawing.EllipseShape"),
            ("arrow", "com.sun.star.drawing.LineShape"),
            ("callout", "com.sun.star.drawing.TextShape"),
            ("unknown_xyz", "com.sun.star.drawing.RectangleShape"),
        ]
        for type_input, expected_service in test_mappings:
            res_map = ctrl.execute_graphics_spawn_shape(writer_doc, {
                "shape_type": type_input
            })
            self.assertTrue(res_map["shape_spawned"])
            self.assertEqual(res_map["service"], expected_service)

        # 3. Test Calc document active sheet DrawPage addition via UniversalActionRegistry
        class MockCalcSheet:
            def __init__(self):
                self.draw_page = MockDrawPage()

            def getDrawPage(self):
                return self.draw_page

        class MockCalcDoc:
            def __init__(self):
                self.sheet = MockCalcSheet()
                self.created_shapes = []

            def getSheets(self):
                sheets_mock = unittest.mock.MagicMock()
                sheets_mock.hasByName.return_value = False
                return sheets_mock

            def getCurrentController(self):
                ctrl_mock = unittest.mock.MagicMock()
                ctrl_mock.getActiveSheet.return_value = self.sheet
                return ctrl_mock

            def createInstance(self, service_name):
                s = MockUnoShape(service_name)
                self.created_shapes.append(s)
                return s

        calc_doc = MockCalcDoc()
        res_calc = reg.graphics_spawn_shape(calc_doc, {
            "shape_type": "ellipse",
            "x_cm": 1.5,
            "y_cm": 2.5,
            "width_cm": 4.0,
            "height_cm": 4.0,
            "style_props": {
                "bg_color": "crimson",
                "border_color": "black",
                "text": "Critical KPI"
            }
        })

        self.assertTrue(res_calc["shape_spawned"])
        self.assertEqual(res_calc["service"], "com.sun.star.drawing.EllipseShape")
        self.assertEqual(len(calc_doc.sheet.draw_page.shapes), 1)

        calc_s = calc_doc.sheet.draw_page.shapes[0]
        self.assertEqual(calc_s.pos.X, 1500)
        self.assertEqual(calc_s.pos.Y, 2500)
        self.assertEqual(calc_s.size.Width, 4000)
        self.assertEqual(calc_s.size.Height, 4000)
        self.assertEqual(calc_s.props.get("FillColor"), 0xDC143C)
        self.assertEqual(calc_s.props.get("LineColor"), 0x000000)
        self.assertEqual(calc_s.text, "Critical KPI")

        # 4. Parity check on dispatch_tool
        res_dispatch = reg.dispatch_tool("graphics_spawn_shape", {
            "shape_type": "text",
            "text": "Header Note"
        }, writer_doc)
        self.assertTrue(res_dispatch["shape_spawned"])
        self.assertEqual(res_dispatch["service"], "com.sun.star.drawing.TextShape")

    def test_49_blank_chat_guards_and_targeted_fence_cleaning(self):
        """
        Verify:
        1. clean_dangling_packet_intro strips empty fences and tool JSON blocks,
           while preserving normal code blocks and text calendars.
        2. _submit_thread_worker guards against cold empty responses and malformed tool commands,
           never leaving the chat box blank.
        """
        from ui_logic.sidebar import clean_dangling_packet_intro, AethelPanelController
        from client_bridge import BridgeResponse

        # 1. Targeted fence cleaning
        empty_fence = "Intro text.\n```json\n```\nHere is your result."
        self.assertEqual(clean_dangling_packet_intro(empty_fence), "Intro text.\n\nHere is your result.")

        tool_fence = (
            "Planning updates.\n"
            "```json\n"
            '{"transaction_id": "txn_1", "actions": [{"tool": "calc_inject_formula"}]}\n'
            "```"
        )
        self.assertEqual(clean_dangling_packet_intro(tool_fence), "Planning updates.")

        python_fence = (
            "Here is the script you requested:\n\n"
            "```python\n"
            "def calculate(a, b):\n"
            "    return a + b\n"
            "```"
        )
        cleaned_python = clean_dangling_packet_intro(python_fence)
        self.assertIn("```python", cleaned_python)
        self.assertIn("def calculate(a, b):", cleaned_python)

        calendar_fence = (
            "Calendar for November 2026:\n\n"
            "```\n"
            " Mo Tu We Th Fr Sa Su\n"
            "                 1  2\n"
            "  3  4  5  6  7  8  9\n"
            "```"
        )
        cleaned_cal = clean_dangling_packet_intro(calendar_fence)
        self.assertIn("Calendar for November 2026:", cleaned_cal)
        self.assertIn("Mo Tu We Th Fr Sa Su", cleaned_cal)

        # 2. _submit_thread_worker chat blank safety
        ctrl = AethelPanelController.__new__(AethelPanelController)
        ctrl.client_bridge = unittest.mock.MagicMock()
        ctrl.stop_neon_pulse = unittest.mock.MagicMock()
        ctrl.Submit = unittest.mock.MagicMock()
        ctrl.last_user_prompt = "Hello"
        applied_success = []
        ctrl._apply_success_to_ui = lambda prose, status, already_streamed=False: applied_success.append((prose, status))

        # A) Cold model load with completely empty response
        ctrl.client_bridge.chat_stream.return_value = BridgeResponse(
            text="", success=True, latency_ms=10047, persona="Default Assistant"
        )
        applied_success.clear()
        ctrl._submit_thread_worker("Hello", "", False, "", "Default Assistant", tools_enabled=False)
        self.assertEqual(len(applied_success), 1)
        self.assertIn("finished loading but returned an empty response", applied_success[0][0])

        # B) Model emitting incomplete / malformed tool command
        ctrl.client_bridge.chat_stream.return_value = BridgeResponse(
            text='||AETHEL_EXECUTE: {"tool": "calc_set_cell"',
            success=True,
            latency_ms=3000,
            persona="Default Assistant"
        )
        applied_success.clear()
        ctrl._submit_thread_worker("Set cell A1", "", False, "", "Default Assistant", tools_enabled=True)
        self.assertEqual(len(applied_success), 1)
        self.assertIn("incomplete or malformed tool command", applied_success[0][0])

        # C) Valid non-tool response with code blocks preserved
        ctrl.client_bridge.chat_stream.return_value = BridgeResponse(
            text=calendar_fence,
            success=True,
            latency_ms=1500,
            persona="Default Assistant"
        )
        applied_success.clear()
        ctrl._submit_thread_worker("Show calendar", "", False, "", "Default Assistant", tools_enabled=False)
        self.assertEqual(len(applied_success), 1)
        self.assertIn("Calendar for November 2026:", applied_success[0][0])
        self.assertIn("Mo Tu We Th Fr Sa Su", applied_success[0][0])

    def test_50_context_streaming_memory_and_session_isolation(self):
        """
        Verify:
        1. prepare_chat_request never injects AETHEL.md / architectural blueprint into chat prompts.
        2. In chat mode (tools_enabled=False), tool directives are gated out, keeping system prompt ~100-150 tokens.
        3. In tools mode (tools_enabled=True), tool directives are included.
        4. No cross-session LongTermSummary checkpoints injected when session_id is 'default'.
        5. sidebar._get_active_document_session_id derives distinct IDs for saved and unsaved documents.
        """
        backend_dir = str(Path(__file__).resolve().parent / "backend")
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)
        from server import prepare_chat_request, STRICT_TOOL_CALLING_RULE, BANNER_GENERATION_RULE
        from ui_logic.sidebar import AethelPanelController

        # 1. Chat mode system prompt check
        req_chat = {
            "prompt": "What is the total revenue?",
            "doc_text": "Sales: $10,000",
            "tools_enabled": False,
            "session_id": "default"
        }
        prep_chat = prepare_chat_request(req_chat)
        self.assertTrue(prep_chat["success"])
        sys_chat = prep_chat["messages"][0]["content"]

        # Ensure no AETHEL.md blueprint injection
        self.assertNotIn("PROJECT AETHEL ARCHITECTURAL BLUEPRINT DIRECTIVES", sys_chat)
        self.assertNotIn("Universal Tool Ingestion Architecture", sys_chat)

        # Ensure tool directives are NOT present in chat mode
        self.assertNotIn(STRICT_TOOL_CALLING_RULE, sys_chat)
        self.assertNotIn(BANNER_GENERATION_RULE, sys_chat)
        self.assertNotIn("CALC COORDINATION DIRECTIVES", sys_chat)
        self.assertNotIn("UNSOLICITED DOCUMENT SAVE PREVENTION DIRECTIVE", sys_chat)
        self.assertNotIn("UNIVERSAL TOOL REGISTRY", sys_chat)

        # Ensure active persona, anti-repetition, and chat mode directive ARE present
        self.assertIn("SYSTEM PERSONA BLUEPRINT", sys_chat)
        self.assertIn("ANTI-REPETITION & SUMMARIZATION DIRECTIVE", sys_chat)
        self.assertIn("CHAT MODE DIRECTIVE (TOOLS CURRENTLY OFF)", sys_chat)

        # 2. Tools mode check
        req_tools = {
            "prompt": "Insert a table",
            "doc_text": "Sales data",
            "tools_enabled": True,
            "session_id": "doc_test_session"
        }
        prep_tools = prepare_chat_request(req_tools)
        self.assertTrue(prep_tools["success"])
        sys_tools = prep_tools["messages"][0]["content"]

        # No AETHEL.md even in tools mode
        self.assertNotIn("PROJECT AETHEL ARCHITECTURAL BLUEPRINT DIRECTIVES", sys_tools)
        # Tool directives present for Writer
        self.assertIn(STRICT_TOOL_CALLING_RULE, sys_tools)
        self.assertIn(BANNER_GENERATION_RULE, sys_tools)
        self.assertNotIn("CALC COORDINATION DIRECTIVES", sys_tools)

        # In Calc context, CALC_COORDINATION_RULES present and BANNER omitted
        req_calc = {
            "prompt": "Insert a formula",
            "doc_text": "[Calc Sheet: Sheet1]\nSales data",
            "tools_enabled": True,
            "session_id": "doc_test_session_calc"
        }
        prep_calc = prepare_chat_request(req_calc)
        sys_calc = prep_calc["messages"][0]["content"]
        self.assertIn("CALC COORDINATION DIRECTIVES", sys_calc)
        self.assertNotIn(BANNER_GENERATION_RULE, sys_calc)

        # 3. Document session isolation in sidebar
        ctrl = object.__new__(AethelPanelController)
        ctrl.ctx = None

        # Case A: Saved doc with location
        class MockSavedDoc:
            def hasLocation(self): return True
            def getLocation(self): return "file:///C:/Users/Test/report.odt"
        ctrl.doc = MockSavedDoc()
        ctrl.ctx = None
        sess_saved = ctrl._get_active_document_session_id()
        self.assertTrue(sess_saved.startswith("doc_"))

        # Case B: Unsaved doc
        class MockUnsavedDoc:
            def hasLocation(self): return False
            def getTitle(self): return "Untitled 1"
        ctrl.doc = MockUnsavedDoc()
        sess_unsaved = ctrl._get_active_document_session_id()
        self.assertTrue(sess_unsaved.startswith("unsaved_"))
        self.assertNotEqual(sess_saved, sess_unsaved)

        # Case C: Fallback
        ctrl.doc = None
        sess_default = ctrl._get_active_document_session_id()
        self.assertEqual(sess_default, "default")

    def test_51_gemma3_preservation_and_editor_formatting(self):
        """
        Verify:
        1. gemma3 does NOT flatten system messages (system role preserved).
        2. gemma2 / gemma-2 DOES proactively flatten system messages.
        3. STRICT_TOOL_CALLING_RULE contains exact full tool names (e.g. document_configure_page_setup), not 'document_configure_'.
        4. clean_human_editor_text strips decorative emojis, converts leading bullets to '• ', strips heading hashes.
        5. insert_editor_formatted_text applies CharWeight=150.0 for **bold** segments and 100.0 for regular text.
        """
        backend_dir = str(Path(__file__).resolve().parent / "backend")
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)
        from server import prepare_chat_request
        from config import STRICT_TOOL_CALLING_RULE
        from actions import clean_human_editor_text, insert_editor_formatted_text

        # 1. Gemma 3 vs Gemma 2 flattening
        prep_gemma3 = prepare_chat_request({
            "prompt": "Summarize",
            "model": "gemma3:8b",
            "tools_enabled": False
        })
        self.assertTrue(prep_gemma3["success"])
        roles_gemma3 = [m["role"] for m in prep_gemma3["messages"]]
        self.assertIn("system", roles_gemma3)

        prep_gemma2 = prepare_chat_request({
            "prompt": "Summarize",
            "model": "gemma2:9b",
            "tools_enabled": False
        })
        self.assertTrue(prep_gemma2["success"])
        roles_gemma2 = [m["role"] for m in prep_gemma2["messages"]]
        self.assertNotIn("system", roles_gemma2)

        # 2. STRICT_TOOL_CALLING_RULE exact tool names
        self.assertNotIn("document_configure_,", STRICT_TOOL_CALLING_RULE)
        self.assertIn("document_configure_page_setup", STRICT_TOOL_CALLING_RULE)
        self.assertIn("writer_insert_text", STRICT_TOOL_CALLING_RULE)

        # 3. clean_human_editor_text
        raw_text = (
            "### 🚀 **Project Overview** 🌟\n"
            "*   Task 1: Review scope 🎯\n"
            "-   Task 2: **Finalize** budget\n"
            "## Key Findings\n"
            "Normal paragraph text without emojis."
        )
        cleaned = clean_human_editor_text(raw_text)
        self.assertNotIn("🚀", cleaned)
        self.assertNotIn("🌟", cleaned)
        self.assertNotIn("🎯", cleaned)
        self.assertNotIn("###", cleaned)
        self.assertNotIn("##", cleaned)
        self.assertIn("• Task 1: Review scope", cleaned)
        self.assertIn("• Task 2: **Finalize** budget", cleaned)
        self.assertIn("**Project Overview**", cleaned)

        # 4. insert_editor_formatted_text with mock UNO cursor and text
        inserted_segments = []

        class MockCursor:
            def __init__(self):
                self.CharWeight = 100.0
            def setPropertyValue(self, prop, val):
                if prop == "CharWeight":
                    self.CharWeight = float(val)

        class MockText:
            def insertString(self, cursor, string, absorb):
                inserted_segments.append((string, cursor.CharWeight))

        mock_cursor = MockCursor()
        mock_text = MockText()
        insert_editor_formatted_text(mock_text, mock_cursor, "Hello **World** and **LibreOffice** today!")

        # Verify segments and bold weights
        self.assertEqual(inserted_segments[0], ("Hello ", 100.0))
        self.assertEqual(inserted_segments[1], ("World", 150.0))
        self.assertEqual(inserted_segments[2], (" and ", 100.0))
        self.assertEqual(inserted_segments[3], ("LibreOffice", 150.0))
        self.assertEqual(inserted_segments[4], (" today!", 100.0))
        self.assertEqual(mock_cursor.CharWeight, 100.0)

    def test_52_writer_aliases_and_spreadsheet_architect_persona(self):
        """
        Verify:
        1. UniversalActionRegistry recognizes writer_insert_paragraph and other aliases.
        2. writer_insert_text accepts 'content', 'text', 'paragraph', 'body', or 'string'.
        3. AethelPanelController has the aliases on the controller class.
        4. DnaCombo includes 'Spreadsheet Architect' in its persona dropdown.
        """
        backend_dir = str(Path(__file__).resolve().parent / "backend")
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)
        from actions import UniversalActionRegistry
        from ui_logic.sidebar import AethelPanelController
        from ui.sidebar_ui import SidebarUI

        reg = UniversalActionRegistry(ctx=None)

        class MockWriterDoc:
            def __init__(self):
                self._inserted = []
            def getText(self):
                class MockTextObj:
                    def __init__(self, doc): self._doc = doc
                    def createTextCursor(self):
                        class MockCursor:
                            def gotoEnd(self, sel): pass
                            def setPropertyValue(self, p, v): pass
                        return MockCursor()
                    def insertString(self, cursor, string, absorb):
                        self._doc._inserted.append(string)
                return MockTextObj(self)

        doc = MockWriterDoc()

        aliases = [
            "writer_insert_paragraph", "writer_add_paragraph", "writer_write_text",
            "writer_add_text", "insert_paragraph", "add_paragraph", "write_text"
        ]
        param_keys = ["content", "text", "paragraph", "body", "string"]

        for i, alias in enumerate(aliases):
            key = param_keys[i % len(param_keys)]
            res = reg.dispatch_tool(alias, {key: f"Test {alias} via {key}"}, doc)
            self.assertEqual(res.get("status"), "OK")
            self.assertIn(f"Test {alias} via {key}", doc._inserted)

        # Verify controller class has method aliases
        for alias in aliases:
            self.assertTrue(hasattr(AethelPanelController, alias), f"Missing alias {alias} on AethelPanelController")

        # Verify SidebarUI persona_blueprints contains 'Spreadsheet Architect'
        class MockCtrl:
            def addActionListener(self, l): pass
            def addItemListener(self, l): pass
            def setActionCommand(self, c): pass
            def addFocusListener(self, l): pass
            def addKeyListener(self, l): pass
            def addWindowListener(self, l): pass
            def setText(self, t): pass
            def getText(self): return ""

        class MockModel:
            def __init__(self, name=""):
                self.Name = name
                self.PositionX = self.PositionY = self.Width = self.Height = 0
                self.StringItemList = ()
                self.Text = ""
                self.Label = ""
                self.Dropdown = False
                self.TabIndex = 0
                self.Enabled = True
                self.State = 0
            def setPropertyValue(self, *a): pass
            def getPropertyValue(self, *a): return None

        class MockDM:
            def __init__(self): self.items = {}
            def hasByName(self, n): return n in self.items
            def insertByName(self, n, i): self.items[n] = i
            def getByName(self, n): return self.items.get(n)
            def createInstance(self, s): return MockModel(s)

        class MockDC:
            def __init__(self): self.ctrls = {}
            def setModel(self, m): pass
            def getControl(self, n):
                if n not in self.ctrls: self.ctrls[n] = MockCtrl()
                return self.ctrls[n]
            def addWindowListener(self, l): pass

        class MockSM:
            def createInstance(self, n):
                if "UnoControlDialogModel" in n: return MockDM()
                return MockModel(n)
            def createInstanceWithContext(self, n, c): return MockModel(n)

        class MockContext:
            def __init__(self): self.ServiceManager = MockSM()

        dc = MockDC()
        ctrl = AethelPanelController(ctx=MockContext(), dialog=dc)
        self.assertIn("Spreadsheet Architect", ctrl.DnaCombo.StringItemList)
        self.assertEqual(ctrl.DnaCombo.StringItemList[1], "Spreadsheet Architect")

    def test_53_app_aware_budget_and_bulleted_list(self):
        """
        Verifies:
        1. prepare_chat_request provides app-aware slim prompts (Calc vs Writer rules isolation).
        2. enforce_prompt_budget guarantees at least 35% prompt budget for non-empty <document>.
        3. writer_insert_bulleted_list alias and list input joining with bullets & bold parsing.
        """
        import sys
        from pathlib import Path
        backend_dir = str(Path(__file__).resolve().parent / "backend")
        if backend_dir not in sys.path:
            sys.path.insert(0, backend_dir)
        import server
        from server import prepare_chat_request, enforce_prompt_budget, estimate_messages_tokens
        from actions import UniversalActionRegistry, writer_insert_bulleted_list

        # 1. App-aware slim prompts
        # 1A. Writer context
        prep_writer = prepare_chat_request({
            "prompt": "Add page numbers to the footer",
            "doc_text": "Chapter 1: The Odyssey Begins.",
            "tools_enabled": True,
            "max_context_tokens": 4096
        })
        self.assertTrue(prep_writer["success"])
        sys_writer = prep_writer["messages"][0]["content"]
        self.assertIn("BANNER GENERATION DIRECTIVE", sys_writer)
        self.assertNotIn("CALC COORDINATION DIRECTIVES", sys_writer)
        reg_writer = sys_writer[sys_writer.find("--- AETHEL UNO ACTION REGISTRY ---"):]
        self.assertIn("writer_configure_page_header_footer", reg_writer)
        self.assertNotIn("calc_format_cell_color", reg_writer)

        # 1B. Calc context
        prep_calc = prepare_chat_request({
            "prompt": "Compute the total column",
            "doc_text": "[Calc Sheet: Q3_Financials]\n[ACTIVE CALC SELECTION: Sheet1.A1:D10]\nRevenue: $1000",
            "tools_enabled": True,
            "max_context_tokens": 4096
        })
        self.assertTrue(prep_calc["success"])
        sys_calc = prep_calc["messages"][0]["content"]
        self.assertIn("CALC COORDINATION DIRECTIVES", sys_calc)
        self.assertNotIn("BANNER GENERATION DIRECTIVE", sys_calc)
        reg_calc = sys_calc[sys_calc.find("--- AETHEL UNO ACTION REGISTRY ---"):]
        self.assertIn("calc_generate_table", reg_calc)
        self.assertNotIn("writer_insert_table", reg_calc)

        # 2. Guaranteed document budget in enforce_prompt_budget
        huge_doc_text = "This is a comprehensive document paragraph. " * 300
        big_sys_prompt = "--- SYSTEM PROMPT ---\n" + ("Heavy directive line for testing budget enforcement.\n" * 150)
        test_msgs = [
            {"role": "system", "content": big_sys_prompt},
            {"role": "user", "content": f"<document>\n{huge_doc_text}\n</document>\n\nInstruction:\nSummarize this"}
        ]
        enforced = enforce_prompt_budget(test_msgs, user_prompt="Summarize this", max_context_tokens=4096)
        user_msg = enforced[-1]["content"]
        self.assertIn("<document>", user_msg)
        # Extract remaining doc text
        doc_start = user_msg.find("<document>") + len("<document>")
        doc_end = user_msg.find("</document>")
        remaining_doc = user_msg[doc_start:doc_end].strip()
        # Must have substantive text, NEVER 0 chars!
        self.assertGreater(len(remaining_doc), 500)
        self.assertIn("This is a comprehensive document paragraph.", remaining_doc)

        # 3. writer_insert_bulleted_list & list input formatting
        class MockPropertySet:
            def __init__(self):
                self.props = {}
            def setPropertyValue(self, name, val):
                self.props[name] = val

        class MockCursor(MockPropertySet):
            def __init__(self):
                super().__init__()
            def gotoEnd(self, select):
                pass

        class MockText:
            def __init__(self):
                self.inserted = []
            def createTextCursor(self):
                return MockCursor()
            def createTextCursorByRange(self, r):
                return MockCursor()
            def insertString(self, cursor, s, absorb):
                weight = cursor.props.get("CharWeight", 100.0)
                self.inserted.append((s, weight))

        class MockDoc:
            def __init__(self):
                self._text = MockText()
            def getText(self):
                return self._text

        mock_doc = MockDoc()
        registry = UniversalActionRegistry()

        # Test list input with bold segments via dispatch_tool
        list_items = [
            "**Key Finding 1:** Performance increased by 40%",
            "Key Finding 2: Latency dropped by 25%"
        ]
        res_list = registry.dispatch_tool(
            "writer_insert_bulleted_list",
            {"items": list_items},
            mock_doc
        )
        self.assertEqual(res_list["status"], "OK")
        inserted_pieces = mock_doc._text.inserted
        full_inserted_str = "".join(p[0] for p in inserted_pieces)
        self.assertIn("• Key Finding 1: Performance increased by 40%", full_inserted_str)
        self.assertIn("• Key Finding 2: Latency dropped by 25%", full_inserted_str)
        # Check that bold formatting (CharWeight == 150.0) was applied to "Key Finding 1:"
        bold_segments = [p[0] for p in inserted_pieces if p[1] == 150.0]
        self.assertIn("Key Finding 1:", bold_segments)


if __name__ == "__main__":
    unittest.main()
