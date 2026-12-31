"""Unit tests for generic CMS URL normalization and asset extraction."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MODULE_ROOT / "cli"))

import cms_adapters  # noqa: E402


class CmsAdaptersTests(unittest.TestCase):
    def test_parse_squiz_matrix_asset_with_and_without_bucket(self) -> None:
        url = "https://intranet.local/__data/assets/word_doc/0008/123456/form.dotx?SQ_DESIGN_NAME=print#top"
        parsed = cms_adapters.parse_squiz_matrix_asset(url)
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["cms"], "squiz_matrix")
        self.assertEqual(parsed["asset_type"], "word_doc")
        self.assertEqual(parsed["bucket"], "0008")
        self.assertEqual(parsed["asset_id"], "123456")
        self.assertEqual(parsed["filename"], "form.dotx")
        self.assertEqual(
            parsed["canonical_url"],
            "https://intranet.local/__data/assets/word_doc/0008/123456/form.dotx",
        )

        self.assertTrue(cms_adapters.is_squiz_matrix_asset("https://intranet.local/__data/assets/pdf_file/99/doc.pdf"))
        self.assertFalse(cms_adapters.is_squiz_matrix_asset("https://intranet.local/policies/home"))

    def test_normalize_cms_url_strips_squiz_noise_params(self) -> None:
        url = "https://intranet.local/policies?SQ_DESIGN_NAME=print&page=2&SQ_ACTION=diff#section"
        self.assertEqual(
            cms_adapters.normalize_cms_url(url),
            "https://intranet.local/policies?page=2",
        )

    def test_extract_links_and_incremental_version_ledger(self) -> None:
        import tempfile

        html = """
        <table>
          <tr>
            <td><a href="/__data/assets/pdf_file/0008/12345/policy.pdf?SQ_DESIGN_NAME=print">Clinical Policy</a></td>
            <td>v3.2</td><td>Review 2027-06</td>
          </tr>
          <tr>
            <td><a href="/__data/assets/pdf_file/0008/12345/policy.pdf">Duplicate Alias</a></td>
          </tr>
        </table>
        """
        links = cms_adapters.extract_squiz_links_with_metadata(html, "https://intranet.local/dir/")
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["asset_id"], "12345")
        self.assertIn("v3.2", links[0]["row_text"])

        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "assets.jsonl"
            r1 = cms_adapters.record_asset_observation(
                ledger, links[0], http_status=200, sha256="aaa", etag='"e1"', last_modified="Mon, 01 Jan 2026 00:00:00 GMT"
            )
            self.assertEqual(r1["change"], "new_asset")

            hdrs = cms_adapters.conditional_fetch_headers(cms_adapters.load_asset_state(ledger)["12345"])
            self.assertEqual(hdrs["If-None-Match"], '"e1"')
            self.assertIn("If-Modified-Since", hdrs)

            r2 = cms_adapters.record_asset_observation(ledger, links[0], http_status=304)
            self.assertEqual(r2["change"], "unchanged_304")

            r3 = cms_adapters.record_asset_observation(ledger, links[0], http_status=200, sha256="bbb")
            self.assertEqual(r3["change"], "new_version")

    def test_extract_dublin_core_meta_and_path_lineage(self) -> None:
        html = (
            '<meta name="DCTERMS.modified" content="2026-01-10 09:00:00">'
            '<meta name="PathLineage" content="intranet/region/quality">'
            '<meta name="dcterms.identifier" content="https://intranet.local/quality">'
            '<meta name="viewport" content="width=device-width">'
        )
        meta = cms_adapters.extract_dublin_core_meta(html)
        self.assertEqual(meta["dcterms.modified"], "2026-01-10 09:00:00")
        self.assertEqual(meta["pathlineage"], "intranet/region/quality")
        self.assertEqual(meta["dcterms.identifier"], "https://intranet.local/quality")
        self.assertNotIn("viewport", meta)


if __name__ == "__main__":
    unittest.main()
