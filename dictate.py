#!/usr/bin/env python3
"""Launch Aegis Dictate using only its local transcription components."""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
PORTABLE = ROOT / "modules" / "aegisarchive" / "portable"


def main(argv=None):
    sys.path.insert(0, str(PORTABLE.parent))
    from portable import local_assets
    if not Path(local_assets.__file__).resolve().is_relative_to(PORTABLE):
        raise ValueError("unexpected_dictation_module")
    package_manifest = ROOT.parent / "manifest.json"
    if package_manifest.exists() or ROOT.name == "application":
        document = json.loads(package_manifest.read_text(encoding="utf-8"))
        if not isinstance(document, dict) or document.get("format") not in (
                "aegis-dictate-portable/1", "aegis-workbench-portable/1"):
            raise ValueError("invalid_dictation_package")
        local_assets.verify_inventory(ROOT.parent, document["files"], excluded=("manifest.json",))
    from portable.dictation_server import main as run
    return run(argv)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError, TypeError):
        # Paths, native diagnostics and transcript content are never printed.
        print("Dictation could not start. Check the package integrity and selected local assets.", file=sys.stderr)
        raise SystemExit(2) from None
