"""
Root workspace build_oxt wrapper for Project Aethel.
Performs early XML syntax validation and dispatches to Aethel/build_oxt.py.
"""
import sys
import subprocess
import xml.etree.ElementTree as ET
import xml.sax
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AETHEL_DIR = ROOT / "Aethel"
EXTENSION_DIR = AETHEL_DIR / "extension"
BUILD_SCRIPT = AETHEL_DIR / "build_oxt.py"


def validate_extension_xml():
    """Validates XML configuration files in extension before invoking packaging."""
    xml_extensions = {".xml", ".xcu", ".xdl"}
    errors = []
    if not EXTENSION_DIR.exists():
        return
    for fpath in EXTENSION_DIR.rglob("*"):
        if fpath.is_file() and fpath.suffix.lower() in xml_extensions:
            try:
                ET.parse(fpath)
                xml.sax.make_parser().parse(str(fpath))
            except Exception as e:
                errors.append((fpath.relative_to(ROOT), str(e)))

    if errors:
        print("XML Syntax Validation Error:")
        for p, err in errors:
            print(f"  {p}: {err}")
        sys.exit(1)


if __name__ == "__main__":
    validate_extension_xml()
    ret = subprocess.run([sys.executable, str(BUILD_SCRIPT)], cwd=str(AETHEL_DIR))
    sys.exit(ret.returncode)
