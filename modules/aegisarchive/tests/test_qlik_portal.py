"""Unit tests for the hybrid QlikView + Qlik Sense portal mapper."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MODULE_ROOT / "cli"))

import qlik_portal  # noqa: E402

SAMPLE_HTML = """
<html><body>
<ul id="cm_nav">
  <span>
    <li><a href="#">Operations</a>
      <ul>
        <!-- <li><a class="mylink" href="/QvAJAXZfc/opendoc.htm?document=Ops%2FLegacy.qvw">Legacy</a></li> -->
        <li><a class="mylink" href="https://qliksense.intranet.local/sense/app/00000000-0000-4000-8000-000000000001/sheet/sheetA/state/analysis">Live Snapshot</a></li>
        <li><a class="mylink" href="/QvAJAXZfc/opendoc_tabs.htm?document=Ops%2FDaily_Report.qvw&amp;Sheet=SH01">Daily Report</a></li>
        <li><a class="mylink" href="#">Data Quality - Queue&nbsp;&nbsp;&gt;&gt;</a>
          <ul>
            <li><a class="mylink" href="/QvAJAXZfc/opendoc.htm?document=Queue%2FDaily.qvw&amp;Bookmark=Document\\BM13&amp;sheet=SH04">Aged Items</a></li>
            <li><a class="mylink" href="/QvAJAXZfc/opendoc.htm?document=Queue%2FDaily.qvw&amp;sheet=SH04&amp;select=LB740,&amp;select=LB329,Active%20Queue">Booking List</a></li>
          </ul>
        </li>
      </ul>
    </li>
    <li><a href="#">Flow</a>
      <ul>
        <li><a class="mylink" href="/QvAJAXZfc/opendoc_custom.htm?document=Other%2FFlow.qvw&amp;sheet=Main%20Overview">Flow Overview</a></li>
      </ul>
    </li>
    <li><a href="#">Quality</a>
      <ul>
        <li><a class="mylink" href="https://qliksense.intranet.local/sense/app/00000000-0000-4000-8000-000000000002/overview">Quality Overview</a></li>
        <li><a class="mylink" href="https://qliksense.intranet.local/sense/app/00000000-0000-4000-8000-000000000003">Validation App</a></li>
      </ul>
    </li>
    <li><a href="#">Contact Us</a>
      <ul>
        <li><a class="mylink" href="/Reference_Guide.pdf">Reference Guide</a></li>
        <li><a class="mylink" href="mailto:analytics@intranet.local">Email Us</a></li>
      </ul>
    </li>
  </span>
</ul>
</body></html>
"""


class QlikPortalTests(unittest.TestCase):
    def test_parse_portal_nav_strips_comments_and_classifies_all_variants(self) -> None:
        result = qlik_portal.parse_portal_nav(
            SAMPLE_HTML,
            base_url="https://qlikview.intranet.local/portal.htm",
        )
        self.assertEqual(result["item_count"], 9)
        self.assertEqual(
            result["backend_counts"],
            {"qliksense": 3, "qlikview": 4, "static": 1, "mailto": 1},
        )
        by_title = {item["title"]: item for item in result["items"]}
        self.assertNotIn("Legacy", by_title)

        snap = by_title["Live Snapshot"]
        self.assertEqual(snap["backend"], "qliksense")
        self.assertEqual(snap["app_id"], "00000000-0000-4000-8000-000000000001")
        self.assertEqual(snap["sheet"], "sheetA")

        daily = by_title["Daily Report"]
        self.assertEqual(daily["viewer"], "opendoc_tabs.htm")
        self.assertEqual(daily["document"], "Ops/Daily_Report.qvw")
        self.assertEqual(daily["sheet"], "SH01")
        self.assertEqual(
            daily["resolved_url"],
            "https://qlikview.intranet.local/QvAJAXZfc/opendoc_tabs.htm?document=Ops%2FDaily_Report.qvw&Sheet=SH01",
        )

        bm = by_title["Aged Items"]
        self.assertEqual(bm["submenu"], "Data Quality - Queue")
        self.assertEqual(bm["bookmark"], r"Document\BM13")

        sel = by_title["Booking List"]
        self.assertEqual(sel["select"], ["LB740,", "LB329,Active Queue"])

        flow = by_title["Flow Overview"]
        self.assertEqual(flow["viewer"], "opendoc_custom.htm")
        self.assertEqual(flow["sheet"], "Main Overview")

        overview = by_title["Quality Overview"]
        self.assertEqual(overview["view"], "overview")
        self.assertIsNone(overview["sheet"])

        bare_qs = by_title["Validation App"]
        self.assertEqual(bare_qs["app_id"], "00000000-0000-4000-8000-000000000003")
        self.assertIsNone(bare_qs["sheet"])

        self.assertEqual(by_title["Reference Guide"]["backend"], "static")
        self.assertEqual(by_title["Email Us"]["backend"], "mailto")

    def test_is_login_redirect(self) -> None:
        self.assertTrue(qlik_portal.is_login_redirect("https://qlikview.intranet.local/portal_login.htm"))
        self.assertTrue(qlik_portal.is_login_redirect("https://example.local/", '<form action="/QvAjaxZfc/Authenticate.aspx">'))
        self.assertFalse(qlik_portal.is_login_redirect("https://qlikview.intranet.local/portal.htm", "<html>ok</html>"))

    def test_header_safe_cookie_filter_prevents_parent_domain_bloat(self) -> None:
        cookies = [
            {"name": "session", "domain": "qliksense.intranet.local"},
            {"name": "big_sso", "domain": ".intranet.local"},
            {"name": "qv", "domain": "qlikview.intranet.local"},
        ]
        filtered = qlik_portal.header_safe_cookie_filter(cookies, "qliksense.intranet.local")
        self.assertEqual([c["name"] for c in filtered], ["session"])

    def test_probe_helpers(self) -> None:
        js = qlik_portal.qlikview_probe_js()
        self.assertIn(".QvFrame", js)
        self.assertIn("GetCurrentDocument", js)

        reqs = qlik_portal.qliksense_qix_probe_requests("00000000-0000-4000-8000-000000000001")
        self.assertEqual([r["method"] for r in reqs], ["OpenDoc", "GetAllInfos", "GetAppLayout"])

    def test_diff_portal_inventories_tracks_added_removed_moved_and_migrated(self) -> None:
        before = {
            "items": [
                {"category": "Ops", "submenu": None, "title": "Summary", "backend": "qlikview", "href": "/old"},
                {"category": "Ops", "submenu": None, "title": "Retired", "backend": "qlikview", "href": "/gone"},
                {"category": "Finance", "submenu": None, "title": "Billing", "backend": "qliksense", "href": "/bill"},
            ]
        }
        after = {
            "items": [
                {"category": "Ops", "submenu": None, "title": "Summary", "backend": "qliksense", "href": "/new"},
                {"category": "Ops", "submenu": None, "title": "New View", "backend": "qliksense", "href": "/added"},
                {"category": "Revenue", "submenu": "Core", "title": "Billing", "backend": "qliksense", "href": "/bill"},
            ]
        }
        diff = qlik_portal.diff_portal_inventories(before, after)
        self.assertEqual(diff["added_count"], 1)
        self.assertEqual(diff["removed_count"], 1)
        self.assertEqual(diff["moved_count"], 1)
        self.assertEqual(diff["migrated_count"], 1)
        self.assertEqual(diff["migrated"][0]["title"], "Summary")
        self.assertEqual(diff["moved"][0]["to"], ["Revenue", "Core"])

    def test_portal_to_graph_records_builds_source_linked_hierarchy(self) -> None:
        inv = qlik_portal.parse_portal_nav(
            SAMPLE_HTML,
            base_url="https://qlikview.intranet.local/portal.htm",
        )
        graph = qlik_portal.portal_to_graph_records(inv)
        self.assertEqual(graph["kind"], "portal_graph")
        self.assertEqual(graph["source"], "https://qlikview.intranet.local/portal.htm")
        self.assertGreater(graph["node_count"], 10)
        self.assertGreater(graph["edge_count"], 10)
        relations = {edge["relation"] for edge in graph["edges"]}
        self.assertEqual(relations, {"has_category", "has_submenu", "links_to"})

    def test_auth_exact_host_cookies_excludes_parent_domain_cookies(self) -> None:
        import auth  # noqa: E402

        storage_state = json.dumps(
            {
                "cookies": [
                    {"name": "host_tok", "value": "1", "domain": "qliksense.intranet.local", "path": "/", "secure": True},
                    {"name": "parent_tok", "value": "2", "domain": ".intranet.local", "path": "/", "secure": True},
                ]
            }
        )
        default_headers = auth.request_headers(
            {
                "mode": "browser_session",
                "source": storage_state,
                "allowed_domains": ["qliksense.intranet.local"],
            },
            "https://qliksense.intranet.local/sense/app/x",
            now=100.0,
        )
        self.assertIn("host_tok=1", default_headers["Cookie"])
        self.assertIn("parent_tok=2", default_headers["Cookie"])

        strict_headers = auth.request_headers(
            {
                "mode": "browser_session",
                "source": storage_state,
                "allowed_domains": ["qliksense.intranet.local"],
                "exact_host_cookies": True,
            },
            "https://qliksense.intranet.local/sense/app/x",
            now=100.0,
        )
        self.assertEqual(strict_headers["Cookie"], "host_tok=1")

    def test_write_metadata_attachment_and_isolated_probe_plan(self) -> None:
        import tempfile

        inv = qlik_portal.parse_portal_nav(
            SAMPLE_HTML,
            base_url="https://qlikview.intranet.local/portal.htm",
        )
        plan = qlik_portal.build_isolated_probe_plan(inv)
        self.assertEqual(plan["origin_count"], 2)
        self.assertEqual(plan["job_count"], 7)
        self.assertTrue(
            all(
                job["exact_host_cookies"]
                for jobs in plan["origins"].values()
                for job in jobs
            )
        )
        self.assertTrue(
            all(j["probe"]["kind"] == "dom_js" for j in plan["origins"]["qlikview.intranet.local"])
        )
        self.assertTrue(
            all(j["probe"]["kind"] == "qix_ws" for j in plan["origins"]["qliksense.intranet.local"])
        )

        with tempfile.TemporaryDirectory() as tmp:
            receipt = qlik_portal.write_metadata_attachment(
                tmp,
                "https://qlikview.intranet.local/portal.htm",
                plan,
                kind="probe_plan",
            )
            self.assertEqual(len(receipt["sha256"]), 64)
            self.assertTrue(Path(receipt["path"]).is_file())
            self.assertGreater(receipt["bytes"], 100)

    def test_knowledge_snapshot_motion_ocel_and_forge_recipe(self) -> None:
        repo_root = MODULE_ROOT.parent.parent
        sys.path.insert(0, str(repo_root / "modules" / "aegis-knowledge"))
        sys.path.insert(0, str(repo_root / "modules" / "aegis-motion"))
        import portal_import  # noqa: E402
        import portal_telemetry  # noqa: E402

        inv = qlik_portal.parse_portal_nav(
            SAMPLE_HTML,
            base_url="https://qlikview.intranet.local/portal.htm",
        )
        graph = qlik_portal.portal_to_graph_records(inv)
        snap1 = portal_import.build_portal_snapshot(graph, snapshot_id="snap-1")
        snap2 = portal_import.build_portal_snapshot(
            {**graph, "nodes": graph["nodes"][:-1]},
            snapshot_id="snap-2",
            previous_snapshot=snap1,
        )
        self.assertEqual(len(snap1["sha256"]), 64)
        self.assertEqual(len(snap2["removed_node_ids"]), 1)
        self.assertEqual(snap2["previous_snapshot_id"], "snap-1")

        ocel = portal_telemetry.crawl_events_to_ocel(
            [
                {"event": "captured", "url": "https://qlikview.intranet.local/portal.htm", "status": 200, "elapsed_ms": 120},
                {"event": "failed", "url": "https://qliksense.intranet.local/app/x", "status": 431, "elapsed_ms": 50},
                {"event": "auth_handoff_required", "url": "https://qlikview.intranet.local/a", "reason": "login_redirect"},
            ]
        )
        self.assertEqual(ocel["ocel_version"], "2.0")
        self.assertEqual(ocel["summary"]["http_431"], 1)
        self.assertEqual(ocel["summary"]["auth_handoff_required"], 1)
        self.assertEqual(ocel["summary"]["failed"], 1)

        recipe = json.loads(
            (repo_root / "modules" / "aegis-forge" / "examples" / "portal_mapping_recipe.json").read_text(encoding="utf-8")
        )
        self.assertEqual(recipe["mode"], "read_only")
        self.assertFalse(recipe["secret_brokerage"]["persist_secrets_on_edge_device"])
        self.assertTrue(recipe["secret_brokerage"]["exact_host_cookies"])

    def test_export_manifest_from_inventory_groups_and_flags_cookie_isolation(self) -> None:
        inv = qlik_portal.parse_portal_nav(
            SAMPLE_HTML,
            base_url="https://qlikview.intranet.local/portal.htm",
        )
        manifest = qlik_portal.export_manifest_from_inventory(inv, output_dir="sealed-out")
        self.assertEqual(manifest["kind"], "portal_export_manifest")
        self.assertTrue(manifest["sealed_writes_only"])
        self.assertEqual(manifest["summary"]["static_count"], 1)
        self.assertEqual(manifest["summary"]["qlikview_doc_count"], 3)
        self.assertEqual(manifest["summary"]["qliksense_app_count"], 3)
        self.assertTrue(all(a["exact_host_cookies"] for a in manifest["qliksense_exports"]))

        req = qlik_portal.qliksense_export_data_request(object_handle=7, fmt="CSV_C")
        self.assertEqual(req["method"], "ExportData")
        self.assertEqual(req["handle"], 7)
        self.assertEqual(req["params"], ["CSV_C", "/qHyperCubeDef"])
        with self.assertRaises(ValueError):
            qlik_portal.qliksense_export_data_request(object_handle=7, fmt="BAD")

    def test_seal_export_file_and_resumable_backfill_plan(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "raw.xlsx"
            src.write_bytes(b"sample-xlsx-v1")
            sealed_dir = root / "sealed"
            receipt_log = root / "runs.jsonl"

            r1 = qlik_portal.seal_export_file(
                src, sealed_dir, "demo_dataset", "2026-12", receipt_log=receipt_log, run_date="2026-12-30"
            )
            self.assertEqual(r1["status"], "sealed")
            self.assertTrue(Path(r1["file"]).is_file())
            self.assertEqual(len(r1["sha256"]), 64)

            # Identical file is skipped cleanly (no overwrite)
            r2 = qlik_portal.seal_export_file(
                src, sealed_dir, "demo_dataset", "2026-12", receipt_log=receipt_log, run_date="2026-12-30"
            )
            self.assertEqual(r2["status"], "skipped_duplicate")

            # Different content for same period/date gets a hash suffix (immutable write)
            src2 = root / "raw2.xlsx"
            src2.write_bytes(b"sample-xlsx-v2")
            r3 = qlik_portal.seal_export_file(
                src2, sealed_dir, "demo_dataset", "2026-12", receipt_log=receipt_log, run_date="2026-12-30"
            )
            self.assertEqual(r3["status"], "sealed")
            self.assertNotEqual(r3["file"], r1["file"])
            self.assertIn(r3["sha256"][:8], r3["file"])

            # Resumable backfill plan skips sealed period and CSV-done period
            periods_csv = root / "periods.csv"
            periods_csv.write_text(
                "period,qlik_search,status\n"
                "2026-12,*Dec*2026*,pending\n"
                "2026-11,*Nov*2026*,done\n"
                "2026-10,*Oct*2026*,pending\n",
                encoding="utf-8",
            )
            plan = qlik_portal.build_period_backfill_plan(
                "demo_dataset",
                "https://qlikview.intranet.local/QvAJAXZfc/opendoc.htm?document=Ops%2FDemo.qvw",
                periods_csv,
                receipt_log=receipt_log,
                sealed_root=sealed_dir,
                browser_profile_dir="isolated-profile",
                run_date="2026-12-30",
            )
            self.assertEqual(plan["total_periods"], 3)
            self.assertEqual(plan["skipped_count"], 2)
            self.assertEqual(plan["pending_count"], 1)
            self.assertEqual(plan["periods"][2]["period"], "2026-10")
            self.assertEqual(plan["periods"][2]["status"], "pending")
            self.assertIn("--user-data-dir=isolated-profile", plan["browser_launch_args"])

    def test_adaptive_catchup_windows_daily_and_weekly(self) -> None:
        import tempfile

        # Up to date -> no windows
        self.assertEqual(qlik_portal.build_adaptive_catchup_windows("2027-01-02", "2027-01-02"), [])

        # Gap <= 7 days -> single daily window
        daily = qlik_portal.build_adaptive_catchup_windows("2026-12-30", "2027-01-02")
        self.assertEqual(len(daily), 1)
        self.assertEqual(daily[0]["mode"], "daily")
        self.assertEqual(daily[0]["start_date"], "2026-12-31")
        self.assertEqual(daily[0]["end_date"], "2027-01-02")
        self.assertEqual(daily[0]["qlik_search"], ">=31-Dec-2026<=02-Jan-2027")

        # Gap > 7 days (18 days) -> 3 weekly_catchup chunks (7, 7, 4)
        weekly = qlik_portal.build_adaptive_catchup_windows("2026-12-15", "2027-01-02")
        self.assertEqual(len(weekly), 3)
        self.assertTrue(all(w["mode"] == "weekly_catchup" for w in weekly))
        self.assertEqual(weekly[0]["period"], "2026-12-16_to_2026-12-22")
        self.assertEqual(weekly[1]["period"], "2026-12-23_to_2026-12-29")
        self.assertEqual(weekly[2]["period"], "2026-12-30_to_2027-01-02")

        # latest_sealed_date reads the newest ISO date token from runs.jsonl
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "runs.jsonl"
            log.write_text(
                '{"dataset":"ops_daily","period":"2026-12-16_to_2026-12-22"}\n'
                '{"dataset":"ops_daily","period":"2026-12-28"}\n'
                '{"dataset":"other","period":"2027-01-01"}\n',
                encoding="utf-8",
            )
            self.assertEqual(qlik_portal.latest_sealed_date(log, "ops_daily"), "2026-12-28")

    def test_qlik_portal_profile_matches_schema_contract(self) -> None:
        schema = json.loads((MODULE_ROOT / "profiles" / "schema.json").read_text(encoding="utf-8"))
        profile = json.loads((MODULE_ROOT / "profiles" / "qlik_portal_example.json").read_text(encoding="utf-8"))

        for req in schema["required"]:
            self.assertIn(req, profile)
        allowed_top = set(schema["properties"].keys())
        self.assertTrue(set(profile.keys()).issubset(allowed_top))
        self.assertIn(
            profile["authentication"]["mode"],
            schema["properties"]["authentication"]["properties"]["mode"]["enum"],
        )
        self.assertIn("qlikview.intranet.local", profile["target"]["allowed_domains"])
        self.assertIn("qliksense.intranet.local", profile["target"]["allowed_domains"])


if __name__ == "__main__":
    unittest.main()
