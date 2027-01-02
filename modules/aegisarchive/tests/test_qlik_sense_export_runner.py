"""Unit tests for the stdlib-only Qlik Sense QIX ExportData runner."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

MODULE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MODULE_ROOT / "cli"))

import qlik_sense_export_runner  # noqa: E402


class QlikSenseExportRunnerTests(unittest.TestCase):
    def _sample_job(self, root: Path) -> dict:
        return {
            "dataset_id": "ops_sense_snapshot",
            "source_url": "https://qliksense.intranet.local/sense/app/app-123/sheet/s1/state/analysis",
            "app_id": "app-123",
            "object_id": "obj-456",
            "export_format": "CSV_C",
            "sealed_dir": str(root / "sealed"),
            "receipt_log": str(root / "runs.jsonl"),
            "download_dir": str(root / "downloads"),
        }

    def test_validate_and_dry_run_builds_qix_ws_url_and_request(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = qlik_sense_export_runner.run_qliksense_job(self._sample_job(Path(tmp)), dry_run=True)
            self.assertEqual(res["status"], "dry_run")
            self.assertEqual(res["qix_ws_url"], "wss://qliksense.intranet.local/app/app-123")
            self.assertEqual(res["export_request"]["method"], "ExportData")
            self.assertEqual(res["export_request"]["params"][0], "CSV_C")

    def test_validate_rejects_missing_fields_and_bad_format(self) -> None:
        with self.assertRaises(ValueError):
            qlik_sense_export_runner.validate_qliksense_job({"dataset_id": "only"})
        with tempfile.TemporaryDirectory() as tmp:
            bad = self._sample_job(Path(tmp))
            bad["export_format"] = "INVALID"
            with self.assertRaises(ValueError):
                qlik_sense_export_runner.validate_qliksense_job(bad)

    def test_skips_already_sealed_period(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "runs.jsonl").write_text(
                json.dumps({"dataset": "ops_sense_snapshot", "period": "snapshot"}) + "\n",
                encoding="utf-8",
            )
            res = qlik_sense_export_runner.run_qliksense_job(self._sample_job(root), dry_run=False)
            self.assertEqual(res["status"], "nothing_pending")

    def test_build_inpage_export_js_contains_open_get_export(self) -> None:
        js = qlik_sense_export_runner.build_inpage_export_js(
            "wss://qliksense.intranet.local/app/a1", "a1", "o1", "OOXML"
        )
        self.assertIn("OpenDoc", js)
        self.assertIn("GetObject", js)
        self.assertIn("ExportData", js)
        self.assertIn("OOXML", js)

    def test_fails_closed_on_login_redirect(self) -> None:
        class _FakeCDP:
            def __enter__(self) -> _FakeCDP:
                return self

            def __exit__(self, *_: object) -> None:
                return None

            def set_download_dir(self, _: str) -> None:
                return None

            def call(self, *_: object, **__: object) -> dict:
                return {}

            def navigate(self, *_: object, **__: object) -> None:
                return None

            def eval_js(self, expr: str, **__: object) -> str:
                if expr == "location.href":
                    return "https://qliksense.intranet.local/login.htm"
                return ""

        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.object(
                    qlik_sense_export_runner.cdp_client,
                    "find_page_ws_url",
                    return_value="ws://127.0.0.1:9222/x",
                ),
                mock.patch.object(qlik_sense_export_runner.cdp_client, "CDPClient", return_value=_FakeCDP()),
            ):
                with self.assertRaisesRegex(RuntimeError, "login page"):
                    qlik_sense_export_runner.run_qliksense_job(self._sample_job(Path(tmp)), run_date="2027-01-02")


if __name__ == "__main__":
    unittest.main()
