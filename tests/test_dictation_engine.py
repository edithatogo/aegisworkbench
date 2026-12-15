"""Run the Archive-owned dictation contracts in the existing suite CI job."""
import importlib
from pathlib import Path
import sys

ARCHIVE = Path(__file__).resolve().parents[1] / "modules" / "aegisarchive"
sys.path.insert(0, str(ARCHIVE))


def load_tests(loader, tests, pattern):
    for name in ("portable.test_transcription", "portable.test_provision_transcribe"):
        tests.addTests(loader.loadTestsFromModule(importlib.import_module(name)))
    return tests
