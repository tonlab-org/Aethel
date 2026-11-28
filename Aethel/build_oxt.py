"""
Build Script for Aethel LibreOffice Extension (.oxt)
Packages the contents of extension/ into a standard, lean LibreOffice OXT package.
Cross-platform: uses Python standard library zipfile.

Lean Architecture:
Enforces zero duplicate files:
- Only src/AethelLibre.py at component root.
- Only src/pythonpath/ui/sidebar_ui.py in ui/.
- Only src/pythonpath/ui_logic/sidebar.py in ui_logic/.
- Bundles backend logic directly into extension/src/pythonpath/backend/.
- Ensures all package directories contain valid __init__.py files.
"""

import os
import sys
import shutil
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
EXTENSION_DIR = ROOT_DIR / "extension"
BACKEND_DIR = ROOT_DIR / "backend"
DIST_DIR = ROOT_DIR / "dist"
OXT_NAME = "Aethel.oxt"

# Source and pythonpath directories
SRC_DIR = EXTENSION_DIR / "src"
PYTHONPATH_DIR = SRC_DIR / "pythonpath"
BUNDLED_BACKEND_DIR = PYTHONPATH_DIR / "backend"

# File patterns to exclude
EXCLUDE_DIRS = {"__pycache__", ".git", ".idea", ".vscode"}
EXCLUDE_EXTENSIONS = {".pyc", ".pyo", ".oxt", ".tmp"}
EXCLUDE_FILES = {".DS_Store", "Thumbs.db"}

# Explicit legacy files to purge if present
LEGACY_DUPLICATES = [
    SRC_DIR / "LibreThinker.py",
    SRC_DIR / "AethelCopilot.py",
    PYTHONPATH_DIR / "LibreThinker.py",
    PYTHONPATH_DIR / "AethelCopilot.py",
    PYTHONPATH_DIR / "AethelLibre.py",
    PYTHONPATH_DIR / "sidebar.py",
    PYTHONPATH_DIR / "sidebar_ui.py",
    PYTHONPATH_DIR / "ui" / "Panel1_UI.py",
    PYTHONPATH_DIR / "ui_logic" / "Panel1.py",
]


def clean_legacy_duplicates():
    """Removes any stale legacy or duplicate files from extension tree."""
    for l_path in LEGACY_DUPLICATES:
        if l_path.is_file():
            try:
                l_path.unlink()
                print(f"  - Purged legacy file: {l_path.relative_to(EXTENSION_DIR)}")
            except Exception as e:
                print(f"  ! Warning: Could not purge {l_path}: {e}")


def ensure_init_files():
    """Ensures every package directory inside src and pythonpath contains __init__.py."""
    pkg_dirs = [
        SRC_DIR,
        PYTHONPATH_DIR,
        PYTHONPATH_DIR / "ui",
        PYTHONPATH_DIR / "ui_logic",
        PYTHONPATH_DIR / "aethel",
        BUNDLED_BACKEND_DIR,
    ]
    for pdir in pkg_dirs:
        pdir.mkdir(parents=True, exist_ok=True)
        init_file = pdir / "__init__.py"
        if not init_file.exists():
            init_file.write_text("# -*- coding: utf-8 -*-\n", encoding="utf-8")
            print(f"  + Created: {init_file.relative_to(EXTENSION_DIR)}")


def bundle_backend_logic():
    """
    Copies backend core modules into extension/src/pythonpath/backend/
    to guarantee a 100% self-contained distribution package.
    """
    if not BACKEND_DIR.exists():
        print(f"Warning: Backend directory '{BACKEND_DIR}' not found. Skipping backend bundle.")
        return

    clean_legacy_duplicates()

    BUNDLED_BACKEND_DIR.mkdir(parents=True, exist_ok=True)
    backend_files = [
        "__init__.py",
        "config.py",
        "dna_personas.py",
        "memory.py",
        "rag.py",
        "server.py",
        "actions.py",
        "client_bridge.py",
        "daemon_manager.py",
        "run_server.py",
    ]

    bp_src = ROOT_DIR / "AETHEL.md"
    if bp_src.is_file():
        shutil.copy2(bp_src, BUNDLED_BACKEND_DIR / "AETHEL.md")
        print("  -> Bundled: AETHEL.md")

    print(f"Bundling self-contained backend logic into '{BUNDLED_BACKEND_DIR}'...")
    for fname in backend_files:
        src_file = BACKEND_DIR / fname
        if src_file.is_file():
            dst_file = BUNDLED_BACKEND_DIR / fname
            shutil.copy2(src_file, dst_file)
            print(f"  -> Bundled: {fname}")

    # Keep ui_logic mirrored client bridge and daemon manager updated
    ui_logic_dir = PYTHONPATH_DIR / "ui_logic"
    if ui_logic_dir.is_dir():
        for fname in ["client_bridge.py", "daemon_manager.py"]:
            src_file = BACKEND_DIR / fname
            if src_file.is_file():
                shutil.copy2(src_file, ui_logic_dir / fname)
                print(f"  -> Bundled to ui_logic: {fname}")

    # Keep aethel directory actions updated
    aethel_dir = PYTHONPATH_DIR / "aethel"
    if aethel_dir.is_dir():
        src_file = BACKEND_DIR / "actions.py"
        if src_file.is_file():
            shutil.copy2(src_file, aethel_dir / "actions.py")
            print("  -> Bundled to aethel: actions.py")

    ensure_init_files()


def validate_manifest_uno_components():
    """
    Strictly verifies that META-INF/manifest.xml registers only ONE Python file
    as application/vnd.sun.star.uno-component;type=Python (src/AethelLibre.py).
    Guarantees no duplicate implementation names (org.openoffice.aethel) are registered,
    preventing Linux cppuhelper 'Insert duplicate implementation name org.openoffice.aethel' fatal errors.
    """
    import xml.etree.ElementTree as ET

    manifest_path = EXTENSION_DIR / "META-INF" / "manifest.xml"
    if not manifest_path.is_file():
        print(f"BUILD FAILED: Missing manifest at {manifest_path}")
        sys.exit(1)

    tree = ET.parse(manifest_path)
    root = tree.getroot()

    ns = {"manifest": "http://openoffice.org/2001/manifest"}
    py_components = []
    for entry in root.findall("manifest:file-entry", ns):
        media_type = entry.get(f"{{{ns['manifest']}}}media-type", "")
        full_path = entry.get(f"{{{ns['manifest']}}}full-path", "")
        if "uno-component;type=Python" in media_type:
            py_components.append(full_path)

    print("Verifying UNO component registration in META-INF/manifest.xml...")
    if len(py_components) != 1:
        print(f"BUILD FAILED: Expected exactly 1 Python UNO component, found {len(py_components)}: {py_components}")
        sys.exit(1)

    if py_components[0] != "src/AethelLibre.py":
        print(f"BUILD FAILED: Expected single Python component to be 'src/AethelLibre.py', got '{py_components[0]}'")
        sys.exit(1)

    print(f"  [UNO MANIFEST VALID] Exactly 1 Python UNO component registered: {py_components[0]} (No duplicate implementation names)")


def validate_xml_files():
    """
    Strictly validates every .xml, .xcu, and .xdl file inside EXTENSION_DIR
    using standard library SAX and ElementTree parsers.
    Fails fast with sys.exit(1) if any XML syntax errors or unescaped characters exist.
    """
    import xml.etree.ElementTree as ET
    import xml.sax

    xml_extensions = {".xml", ".xcu", ".xdl"}
    errors = []

    print("Validating XML / XCU / XDL manifests...")
    for fpath in EXTENSION_DIR.rglob("*"):
        if fpath.is_file() and fpath.suffix.lower() in xml_extensions:
            rel_p = fpath.relative_to(EXTENSION_DIR)
            try:
                ET.parse(fpath)
                xml.sax.make_parser().parse(str(fpath))
                print(f"  [XML VALID] {rel_p}")
            except Exception as err:
                errors.append((rel_p, str(err)))
                print(f"  [XML INVALID] {rel_p}: {err}")

    if errors:
        print("\n" + "=" * 60)
        print("BUILD FAILED: Invalid XML detected in extension files!")
        for rel_p, err in errors:
            print(f"  - {rel_p}: {err}")
        print("=" * 60)
        sys.exit(1)


def smoke_test_python_modules():
    """
    IMPORT-TIME SMOKE TEST & TYPE ANNOTATION VALIDATION:
    Strictly compiles and executes every .py file inside EXTENSION_DIR / 'src'
    and evaluates all function and class annotations via inspect.get_annotations().
    Guarantees that missing imports or undefined type hints (List, Dict, Any, re, json)
    are caught and fail fast before packaging the .oxt.
    """
    import ast
    import inspect
    import types
    import importlib.machinery

    print("Running import-time smoke test & annotation validation on extension Python modules...")

    # Ensure python paths are available
    sys.path.insert(0, str(SRC_DIR))
    sys.path.insert(0, str(PYTHONPATH_DIR))
    sys.path.insert(0, str(BUNDLED_BACKEND_DIR))

    _type_cache = {}

    def get_mock_type(name):
        if name not in _type_cache:
            _type_cache[name] = type(name, (), {})
        return _type_cache[name]

    class DynamicModule(types.ModuleType):
        def __init__(self, name):
            super().__init__(name)
            self.__path__ = []

        def __getattr__(self, name):
            val = get_mock_type(name)
            setattr(self, name, val)
            return val

    class UnoMockFinder:
        @classmethod
        def find_spec(cls, fullname, path=None, target=None):
            if fullname.startswith("com.") or fullname == "com":
                return importlib.machinery.ModuleSpec(fullname, cls, is_package=True)
            return None

        @classmethod
        def create_module(cls, spec):
            return DynamicModule(spec.name)

        @classmethod
        def exec_module(cls, module):
            pass

    if not any(f is UnoMockFinder for f in sys.meta_path):
        sys.meta_path.insert(0, UnoMockFinder)

    class MockBase:
        pass

    if "uno" not in sys.modules:
        uno = DynamicModule("uno")
        uno.getComponentContext = lambda: DynamicModule("context")
        uno.invoke = lambda obj, method, args: getattr(obj, method)(*args)
        sys.modules["uno"] = uno
    if "unohelper" not in sys.modules:
        unohelper = DynamicModule("unohelper")
        unohelper.Base = MockBase
        unohelper.ImplementationHelper = type("MockImpl", (), {"addImplementation": lambda self, *a: None})
        sys.modules["unohelper"] = unohelper

    errors = []
    py_files = sorted(SRC_DIR.rglob("*.py"))
    for py_file in py_files:
        if "__pycache__" in py_file.parts:
            continue
        rel_p = py_file.relative_to(EXTENSION_DIR)
        try:
            with open(py_file, "r", encoding="utf-8") as f:
                src = f.read()

            # 1. AST check for undefined annotation names
            tree = ast.parse(src, filename=str(py_file))
            defined = set(dir(__builtins__))
            for node in tree.body:
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        defined.add(alias.asname or alias.name)
                elif isinstance(node, ast.ImportFrom):
                    for alias in node.names:
                        defined.add(alias.asname or alias.name)
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    defined.add(node.name)
                elif isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            defined.add(target.id)

            class AnnVisitor(ast.NodeVisitor):
                def __init__(self):
                    self.missing = []

                def visit_FunctionDef(self, node):
                    for arg in node.args.args + node.args.kwonlyargs:
                        if arg.annotation:
                            self._check(arg.annotation, node.lineno)
                    if node.returns:
                        self._check(node.returns, node.lineno)
                    self.generic_visit(node)

                def visit_AnnAssign(self, node):
                    if node.annotation:
                        self._check(node.annotation, node.lineno)
                    self.generic_visit(node)

                def _check(self, ann_node, line):
                    for sub in ast.walk(ann_node):
                        if isinstance(sub, ast.Name):
                            if sub.id not in defined:
                                self.missing.append((sub.id, line))

            visitor = AnnVisitor()
            visitor.visit(tree)
            if visitor.missing:
                for sym, lno in visitor.missing:
                    errors.append((rel_p, f"Line {lno}: Type hint '{sym}' is not defined or imported!"))
                print(f"  [TYPE ERROR] {rel_p}: Undefined annotations {visitor.missing}")
                continue

            # 2. Compile & Exec verification
            code = compile(src, str(py_file), "exec")
            pkg_name = ""
            try:
                rel_pp = py_file.relative_to(PYTHONPATH_DIR)
                pkg_name = str(rel_pp.parent).replace("\\", ".").replace("/", ".")
                if pkg_name == ".":
                    pkg_name = ""
            except ValueError:
                pkg_name = ""

            ns = {
                "__file__": str(py_file),
                "__name__": f"__smoke_test_{py_file.stem}__",
                "__package__": pkg_name
            }
            exec(code, ns)

            # 3. Dynamic evaluation of all function/class annotations
            for k, v in list(ns.items()):
                if inspect.isfunction(v) or inspect.isclass(v):
                    inspect.get_annotations(v)

            print(f"  [PY SMOKE VALID] {rel_p}")

        except Exception as err:
            errors.append((rel_p, str(err)))
            print(f"  [PY SMOKE FAILED] {rel_p}: {err}")

    if errors:
        print("\n" + "=" * 60)
        print("BUILD FAILED: Python smoke test detected errors in extension modules!")
        for rel_p, err in errors:
            print(f"  - {rel_p}: {err}")
        print("=" * 60)
        sys.exit(1)


def restart_background_daemon():
    """
    Terminates any running Aethel background daemon server so newly built code
    and blueprints take effect immediately on LibreOffice launch.
    """
    try:
        sys.path.insert(0, str(BACKEND_DIR))
        from daemon_manager import stop_server_daemon
        print("Stopping any running background server daemon for clean rebuild...")
        stopped = stop_server_daemon(timeout=2.0)
        if stopped:
            print("  [✓] Background server daemon stopped.")
    except Exception as e:
        print(f"  [!] Daemon termination note: {e}")


def build_oxt():
    if not EXTENSION_DIR.exists():
        print(f"Error: Extension directory '{EXTENSION_DIR}' does not exist.")
        sys.exit(1)

    # 0. Restart background daemon to ensure fresh code reload
    restart_background_daemon()

    # 1. Clean legacy duplicates and bundle backend logic
    bundle_backend_logic()

    # 2. Strict XML syntax validation & single UNO component verification
    validate_xml_files()
    validate_manifest_uno_components()

    # 3. Import-time smoke test & type annotation validation
    smoke_test_python_modules()

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    output_path = DIST_DIR / OXT_NAME
    root_output_path = ROOT_DIR / OXT_NAME
    workspace_root_output = ROOT_DIR.parent / OXT_NAME

    print(f"Building {OXT_NAME} from '{EXTENSION_DIR}'...")

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as oxt_zip:
        for root, dirs, files in os.walk(EXTENSION_DIR):
            # Prune excluded directories in-place
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]

            for file in sorted(files):
                file_path = Path(root) / file
                if file in EXCLUDE_FILES:
                    continue
                if file_path.suffix.lower() in EXCLUDE_EXTENSIONS:
                    continue
                if file_path in LEGACY_DUPLICATES:
                    continue

                # Relative path inside the OXT root
                rel_path = file_path.relative_to(EXTENSION_DIR)
                # Store with forward slashes for zip spec compliance
                arcname = str(rel_path).replace("\\", "/")
                oxt_zip.write(file_path, arcname)
                print(f"  + Added: {arcname}")

    # Copy to Aethel root directory
    shutil.copy2(output_path, root_output_path)

    # Copy to workspace root if distinct
    if workspace_root_output.parent.exists() and workspace_root_output != root_output_path:
        shutil.copy2(output_path, workspace_root_output)

    file_size_kb = output_path.stat().st_size / 1024.0
    print("=" * 60)
    print("SUCCESS: Lean package created successfully!")
    print(f"  -> {output_path} ({file_size_kb:.1f} KB)")
    print(f"  -> {root_output_path} ({file_size_kb:.1f} KB)")
    if workspace_root_output.exists():
        print(f"  -> {workspace_root_output} ({file_size_kb:.1f} KB)")
    print("=" * 60)


if __name__ == "__main__":
    build_oxt()
