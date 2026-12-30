"""Unit tests for the manifest-driven QlikView/Qlik Sense export runner."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MODULE_ROOT / "cli"))

import qlik_export_runner  # noqa: E402


class QlikExportRunnerTests(unittest.TestCase):
    def _sample_job(self, root: Path, periods_csv: Path | None = None) -> dict:
        return {
            "dataset_id": "ops_monthly_detail",
            "backend": "qlikview",
            "source_url": "https://qlikview.intranet.local/QvAJAXZfc/opendoc.htm?document=Ops%2FDetail.qvw&sheet=SH10",
            "sealed_dir": str(root / "sealed"),
            "receipt_log": str(root / "runs.jsonl"),
            "download_dir": str(root / "downloads"),
            "browser_profile_dir": str(root / "isolated-profile"),
            "periods_csv": str(periods_csv) if periods_csv else None,
            "auth": {
                "shell_url": "https://qlikview.intranet.local/portal.htm",
                "user_env": "PORTAL_USER",
                "pass_env": "PORTAL_PASS",
            },
            "steps": {
                "pre_clicks": [{"text": "Show All Data", "wait_ms": 2000}],
                "filter_button_text": "Appt Date",
                "export_selector": "[title='Send to Excel']",
                "export_index": -1,
            },
        }

    def test_validate_job_config_rejects_missing_or_invalid_backend(self) -> None:
        with self.assertRaises(ValueError):
            qlik_export_runner.validate_job_config({"dataset_id": "x"})

        with tempfile.TemporaryDirectory() as tmp:
            bad = self._sample_job(Path(tmp))
            bad["backend"] = "unknown"
            with self.assertRaises(ValueError):
                qlik_export_runner.validate_job_config(bad)

    def test_resolve_credentials_reads_env_only(self) -> None:
        user, pwd = qlik_export_runner.resolve_credentials(
            {"user_env": "PORTAL_USER", "pass_env": "PORTAL_PASS"},
            env={"PORTAL_USER": "demo-user", "PORTAL_PASS": "demo-pass"},
        )
        self.assertEqual(user, "demo-user")
        self.assertEqual(pwd, "demo-pass")

        empty_u, empty_p = qlik_export_runner.resolve_credentials({}, env={})
        self.assertIsNone(empty_u)
        self.assertIsNone(empty_p)

    def test_dry_run_skips_completed_periods_and_honors_max_periods(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            periods_csv = root / "periods.csv"
            periods_csv.write_text(
                "period,qlik_search,status\n"
                "2026-12,*Dec*2026*,pending\n"
                "2026-11,*Nov*2026*,pending\n"
                "2026-10,*Oct*2026*,pending\n",
                encoding="utf-8",
            )
            (root / "runs.jsonl").write_text(
                json.dumps({"dataset": "ops_monthly_detail", "period": "2026-12"}) + "\n",
                encoding="utf-8",
            )
            job = self._sample_job(root, periods_csv=periods_csv)
            result = qlik_export_runner.run_export_job(
                job, dry_run=True, max_periods=1, run_date="2026-12-30"
            )
            self.assertEqual(result["status"], "dry_run")
            self.assertEqual(result["skipped_count"], 1)
            self.assertEqual(result["pending_count"], 1)
            self.assertEqual(result["items"][0]["period"], "2026-11")

    def test_single_snapshot_plan_when_no_periods_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = self._sample_job(root, periods_csv=None)
            plan = qlik_export_runner.build_execution_items(job)
            self.assertEqual(plan["kind"], "portal_single_export_plan")
            self.assertEqual(plan["pending_count"], 1)
            self.assertEqual(plan["periods"][0]["period"], "snapshot")


if __name__ == "__main__":
    unittest.main()
