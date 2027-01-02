"""Unit tests for the manifest-driven QlikView/Qlik Sense export runner."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

MODULE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MODULE_ROOT / "cli"))

import qlik_export_runner  # noqa: E402


class _FakeCDPClient:
    def __init__(self, responses: list, *, on_click: object | None = None) -> None:
        self._responses = list(responses)
        self.clicks: list[tuple[float, float]] = []
        self.navigated: list[str] = []
        self.inserted: list[str] = []
        self.enter_count = 0
        self._on_click = on_click

    def __enter__(self) -> _FakeCDPClient:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def set_download_dir(self, _: str) -> None:
        return None

    def call(self, *_: object, **__: object) -> dict:
        return {}

    def navigate(self, url: str, *, settle_s: float = 0.0) -> None:
        self.navigated.append(url)

    def eval_js(self, _: str):
        return self._responses.pop(0)

    def click_at(self, x: float, y: float, *, button: str = "left") -> None:
        self.clicks.append((x, y))
        if callable(self._on_click):
            self._on_click(len(self.clicks))

    def insert_text(self, text: str) -> None:
        self.inserted.append(text)

    def press_enter(self) -> None:
        self.enter_count += 1

    def press_escape(self) -> None:
        return None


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

    def test_cdp_job_fails_loudly_when_search_input_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = qlik_export_runner.validate_job_config(self._sample_job(root))
            job["settle_ms"] = 0
            fake = _FakeCDPClient(
                [
                    job["source_url"],  # location.href (already on target sheet -> skip navigate)
                    {"x": 10, "y": 20},  # pre_click "Show All Data"
                    False,  # listbox closed
                    {"x": 30, "y": 40},  # filter button "Appt Date"
                    *([None] * 16),  # listbox row polls miss -> fallback to search
                    {"x": 50, "y": 60},  # search icon
                    False,  # search input missing!
                ]
            )
            with (
                mock.patch.object(qlik_export_runner.cdp_client, "find_page_ws_url", return_value="ws://127.0.0.1:9222/x"),
                mock.patch.object(qlik_export_runner.cdp_client, "CDPClient", return_value=fake),
                mock.patch.object(qlik_export_runner.time, "sleep"),
            ):
                with self.assertRaisesRegex(RuntimeError, "Filter search input not found"):
                    qlik_export_runner._run_cdp_job(
                        job, [{"period": "2026-11", "qlik_search": "*Nov*2026*"}], run_date="2026-12-30"
                    )
            self.assertEqual(fake.navigated, [])
            self.assertEqual(fake.clicks, [(10.0, 20.0), (30.0, 40.0), (50.0, 60.0)])
            self.assertEqual(fake.inserted, [])

    def test_cdp_job_uses_real_clicks_and_insert_text_to_seal_download(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dl_dir = root / "downloads"
            dl_dir.mkdir()
            job = qlik_export_runner.validate_job_config(self._sample_job(root))
            job["settle_ms"] = 0
            job["pace_ms"] = 0

            def _drop_xlsx(click_num: int) -> None:
                if click_num == 4:
                    (dl_dir / "export.xlsx").write_bytes(b"PK\x03\x04fake-xlsx-bytes")

            fake = _FakeCDPClient(
                [
                    job["source_url"],  # location.href (already on target sheet)
                    {"x": 10, "y": 20},  # pre_click
                    False,  # listbox closed
                    {"x": 30, "y": 40},  # filter button
                    *([None] * 16),  # listbox row polls miss -> fallback to search
                    {"x": 50, "y": 60},  # search icon
                    True,  # search input focused
                    ["Nov 2026"],  # active QvSelected matches period
                    False,  # listbox already closed before export
                    {"x": 70, "y": 80},  # export icon
                    False,  # no QlikView export limit dialog
                ],
                on_click=_drop_xlsx,
            )
            with (
                mock.patch.object(qlik_export_runner.cdp_client, "find_page_ws_url", return_value="ws://127.0.0.1:9222/x"),
                mock.patch.object(qlik_export_runner.cdp_client, "CDPClient", return_value=fake),
                mock.patch.object(qlik_export_runner.time, "sleep"),
            ):
                res = qlik_export_runner._run_cdp_job(
                    job, [{"period": "2026-11", "qlik_search": "*Nov*2026*"}], run_date="2026-12-30"
                )
            self.assertEqual(res["sealed_count"], 1)
            self.assertEqual(fake.inserted, ["*Nov*2026*"])
            self.assertEqual(fake.enter_count, 1)
            self.assertEqual(fake.clicks[-1], (70.0, 80.0))

    def test_cdp_job_fails_loudly_on_mismatched_selected_period(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = qlik_export_runner.validate_job_config(self._sample_job(root))
            job["settle_ms"] = 0
            fake = _FakeCDPClient(
                [
                    job["source_url"],  # already on target sheet
                    {"x": 10, "y": 20},  # pre_click
                    False,  # listbox closed
                    {"x": 30, "y": 40},  # filter button
                    {"x": 55, "y": 65},  # matching row rect
                    ["Oct 2025"],  # WRONG sticky selection on server!
                ]
            )
            with (
                mock.patch.object(qlik_export_runner.cdp_client, "find_page_ws_url", return_value="ws://127.0.0.1:9222/x"),
                mock.patch.object(qlik_export_runner.cdp_client, "CDPClient", return_value=fake),
                mock.patch.object(qlik_export_runner.time, "sleep"),
            ):
                with self.assertRaisesRegex(RuntimeError, "refusing to export mislabeled data"):
                    qlik_export_runner._run_cdp_job(
                        job, [{"period": "2026-10", "qlik_search": "*Oct*2026*"}], run_date="2027-01-01"
                    )

    def test_cdp_job_applies_extra_filters_before_period_filter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dl_dir = root / "downloads"
            dl_dir.mkdir()
            job = qlik_export_runner.validate_job_config(self._sample_job(root))
            job["settle_ms"] = 0
            job["pace_ms"] = 0
            job["steps"]["extra_filters"] = [{"button_text": "Facility", "value": "Cairns"}]

            def _drop_xlsx(click_num: int) -> None:
                if click_num == 6:
                    (dl_dir / "export.xlsx").write_bytes(b"PK\x03\x04fake-xlsx-bytes")

            fake = _FakeCDPClient(
                [
                    job["source_url"],  # already on target sheet
                    {"x": 10, "y": 20},  # pre_click
                    False,  # extra filter listbox closed
                    {"x": 15, "y": 25},  # Facility button
                    {"x": 18, "y": 28},  # Cairns row
                    ["Cairns"],  # verified QvSelected
                    False,  # extra filter listbox closed
                    False,  # period listbox closed
                    {"x": 30, "y": 40},  # Appt Date button
                    {"x": 35, "y": 45},  # Oct 2026 row
                    ["Oct 2026"],  # verified QvSelected
                    False,  # period listbox closed
                    {"x": 70, "y": 80},  # export icon
                    False,  # no export limit dialog
                ],
                on_click=_drop_xlsx,
            )
            with (
                mock.patch.object(qlik_export_runner.cdp_client, "find_page_ws_url", return_value="ws://127.0.0.1:9222/x"),
                mock.patch.object(qlik_export_runner.cdp_client, "CDPClient", return_value=fake),
                mock.patch.object(qlik_export_runner.time, "sleep"),
            ):
                res = qlik_export_runner._run_cdp_job(
                    job, [{"period": "2026-10", "qlik_search": "*Oct*2026*"}], run_date="2027-01-02"
                )
            self.assertEqual(res["sealed_count"], 1)
            self.assertEqual(fake.clicks[1], (15.0, 25.0))
            self.assertEqual(fake.clicks[2], (18.0, 28.0))

    def test_run_cdp_job_aborts_on_missing_or_empty_selected_period(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = qlik_export_runner.validate_job_config(self._sample_job(root))
            job["settle_ms"] = 0
            for bad_selection in (None, [], "Oct 2026"):
                with self.subTest(bad_selection=bad_selection):
                    fake = _FakeCDPClient(
                        [
                            job["source_url"],
                            {"x": 10, "y": 20},
                            False,
                            {"x": 30, "y": 40},
                            {"x": 55, "y": 65},
                            bad_selection,
                        ]
                    )
                    with (
                        mock.patch.object(
                            qlik_export_runner.cdp_client,
                            "find_page_ws_url",
                            return_value="ws://127.0.0.1:9222/x",
                        ),
                        mock.patch.object(
                            qlik_export_runner.cdp_client, "CDPClient", return_value=fake
                        ),
                        mock.patch.object(qlik_export_runner.time, "sleep"),
                    ):
                        with self.assertRaisesRegex(RuntimeError, "Could not verify active filter selection"):
                            qlik_export_runner._run_cdp_job(
                                job,
                                [{"period": "2026-10", "qlik_search": "*Oct*2026*"}],
                                run_date="2027-01-01",
                            )


if __name__ == "__main__":
    unittest.main()
