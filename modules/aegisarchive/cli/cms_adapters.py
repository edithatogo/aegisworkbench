#!/usr/bin/env python3
"""Generic CMS URL normalization and asset-ID extraction for AegisArchive.

Currently supports **Squiz Matrix CMS** conventions:
  - Asset paths: ``/__data/assets/<type>/<bucket>/<asset_id>/<filename>``
  - View/layout query parameters: ``SQ_DESIGN_NAME``, ``SQ_ACTION``,
    ``SQ_PAINT_LAYOUT_NAME``, ``SQ_ASSET_CONTENTS_RAW``, ``SQ_BACKEND_PAGE``
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

_SQUIZ_ASSET_RE = re.compile(
    r"^/__data/assets/([^/]+)/(?:(\d+)/)?(\d+)/([^/?#]+)$",
    re.IGNORECASE,
)

_SQUIZ_NOISE_PARAMS = {
    "sq_design_name",
    "sq_action",
    "sq_paint_layout_name",
    "sq_asset_contents_raw",
    "sq_backend_page",
}


def parse_squiz_matrix_asset(url: str) -> dict[str, Any] | None:
    """Parse a Squiz Matrix ``/__data/assets/...`` URL, or return ``None``."""
    parsed = urlparse(url)
    match = _SQUIZ_ASSET_RE.match(parsed.path)
    if not match:
        return None
    asset_type, bucket, asset_id, filename = match.groups()
    canonical = urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))
    return {
        "cms": "squiz_matrix",
        "asset_type": asset_type.lower(),
        "bucket": bucket,
        "asset_id": asset_id,
        "filename": filename,
        "canonical_url": canonical,
    }


def is_squiz_matrix_asset(url: str) -> bool:
    """Return True if ``url`` points to a Squiz Matrix asset library file."""
    return parse_squiz_matrix_asset(url) is not None


def normalize_cms_url(url: str) -> str:
    """Strip known CMS print/design/layout query parameters and fragments."""
    parsed = urlparse(url)
    if is_squiz_matrix_asset(url):
        return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))
    kept = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in _SQUIZ_NOISE_PARAMS
    ]
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, urlencode(kept), ""))
