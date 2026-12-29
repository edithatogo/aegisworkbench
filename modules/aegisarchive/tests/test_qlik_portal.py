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
