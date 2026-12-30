#!/usr/bin/env python3
"""Generic CMS URL normalization and asset-ID extraction for AegisArchive.

Currently supports **Squiz Matrix CMS** conventions:
  - Asset paths: ``/__data/assets/<type>/<bucket>/<asset_id>/<filename>``
  - View/layout query parameters: ``SQ_DESIGN_NAME``, ``SQ_ACTION``,
    ``SQ_PAINT_LAYOUT_NAME``, ``SQ_ASSET_CONTENTS_RAW``, ``SQ_BACKEND_PAGE``
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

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


class _SquizLinkParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__()
        self._base_url = base_url
        self._in_tr = False
        self._tr_text: list[str] = []
        self._tr_links: list[dict[str, Any]] = []
        self._href: str | None = None
        self._a_text: list[str] = []
        self.results: list[dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._in_tr = True
            self._tr_text = []
            self._tr_links = []
        elif tag == "a":
            href = dict(attrs).get("href")
            if href:
                self._href = href
                self._a_text = []

    def handle_data(self, data: str) -> None:
        if self._in_tr:
            self._tr_text.append(data)
        if self._href is not None:
            self._a_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            abs_url = urljoin(self._base_url, self._href.strip())
            parsed = parse_squiz_matrix_asset(abs_url)
            if parsed:
                label = re.sub(r"\s+", " ", "".join(self._a_text)).strip()
                item = {**parsed, "label": label, "row_text": None}
                if self._in_tr:
                    self._tr_links.append(item)
                else:
                    self.results.append(item)
            self._href = None
            self._a_text = []
        elif tag == "tr" and self._in_tr:
            row_txt = re.sub(r"\s+", " ", "".join(self._tr_text)).strip()
            for item in self._tr_links:
                item["row_text"] = row_txt
                self.results.append(item)
            self._in_tr = False
            self._tr_text = []
            self._tr_links = []


def extract_squiz_links_with_metadata(html_text: str, base_url: str) -> list[dict[str, Any]]:
    """Extract deduplicated Squiz Matrix asset links with optional table-row metadata."""
    parser = _SquizLinkParser(base_url)
    parser.feed(html_text)
    deduped: dict[str, dict[str, Any]] = {}
    for item in parser.results:
        aid = item["asset_id"]
        if aid not in deduped:
            deduped[aid] = item
    return list(deduped.values())


def conditional_fetch_headers(state_entry: dict[str, Any] | None) -> dict[str, str]:
    """Return HTTP conditional GET headers from a prior asset ledger entry."""
    if not state_entry:
        return {}
    headers: dict[str, str] = {}
    if state_entry.get("etag"):
        headers["If-None-Match"] = str(state_entry["etag"])
    if state_entry.get("last_modified"):
        headers["If-Modified-Since"] = str(state_entry["last_modified"])
    return headers


def load_asset_state(ledger_path: str | Path) -> dict[str, dict[str, Any]]:
    """Load the latest observation per ``asset_id`` from a JSONL ledger."""
    path = Path(ledger_path)
    if not path.is_file():
        return {}
    state: dict[str, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        aid = rec.get("asset_id")
        if aid:
            prev = state.get(str(aid), {})
            merged = {**prev, **{k: v for k, v in rec.items() if v is not None}}
            state[str(aid)] = merged
    return state


def record_asset_observation(
    ledger_path: str | Path,
    asset_info: dict[str, Any],
    *,
    http_status: int,
    sha256: str | None = None,
    etag: str | None = None,
    last_modified: str | None = None,
    sealed_file: str | None = None,
) -> dict[str, Any]:
    """Append an incremental version observation for a Squiz Matrix asset."""
    aid = str(asset_info["asset_id"])
    prev = load_asset_state(ledger_path).get(aid)
    if http_status == 304:
        change = "unchanged_304"
    elif prev is None or not prev.get("sha256"):
        change = "new_asset" if sha256 else "metadata_only"
    elif sha256 and sha256 == prev.get("sha256"):
        change = "unchanged_hash"
    elif sha256 and sha256 != prev.get("sha256"):
        change = "new_version"
    else:
        change = "observed"

    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "asset_id": aid,
        "canonical_url": asset_info.get("canonical_url"),
        "filename": asset_info.get("filename"),
        "label": asset_info.get("label"),
        "row_text": asset_info.get("row_text"),
        "http_status": http_status,
        "change": change,
        "sha256": sha256,
        "etag": etag,
        "last_modified": last_modified,
        "sealed_file": sealed_file,
    }
    path = Path(ledger_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, separators=(",", ":")) + "\n")
    return entry
