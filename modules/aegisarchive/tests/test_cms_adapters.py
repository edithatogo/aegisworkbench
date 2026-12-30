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


if __name__ == "__main__":
    unittest.main()
