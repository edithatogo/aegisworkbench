#!/usr/bin/env python3
"""Generic CMS URL normalization and asset-ID extraction for AegisArchive.

Currently supports **Squiz Matrix CMS** conventions:
  - Asset paths: ``/__data/assets/<type>/<bucket>/<asset_id>/<filename>``
  - View/layout query parameters: ``SQ_DESIGN_NAME``, ``SQ_ACTION``,
    ``SQ_PAINT_LAYOUT_NAME``, ``SQ_ASSET_CONTENTS_RAW``, ``SQ_BACKEND_PAGE``
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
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


class _MetaParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.meta: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "meta":
            return
        amap = {k.lower(): (v or "") for k, v in attrs}
        name = amap.get("name", "").strip().lower()
        content = amap.get("content", "").strip()
        if name and content and (name.startswith(("dcterms.", "dc.")) or name == "pathlineage"):
            self.meta[name] = content


def extract_dublin_core_meta(html_text: str) -> dict[str, str]:
    """Extract Dublin Core (``DCTERMS.*`` / ``DC.*``) and ``PathLineage`` meta tags."""
    parser = _MetaParser()
    parser.feed(html_text)
    return parser.meta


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


def scan_squiz_directory(
    directory_url: str,
    ledger_path: str | Path,
    sealed_dir: str | Path,
    *,
    dry_run: bool = False,
    max_assets: int | None = None,
    timeout: float = 20.0,
) -> dict[str, Any]:
    """Incrementally scan a Squiz Matrix directory URL using conditional GETs."""
    req = urllib.request.Request(directory_url, headers={"User-Agent": "AegisArchive/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310
        html_text = resp.read(4 * 1024 * 1024).decode("utf-8", errors="replace")

    links = extract_squiz_links_with_metadata(html_text, directory_url)
    if max_assets is not None:
        links = links[: max(0, max_assets)]
    if dry_run:
        return {"status": "dry_run", "directory_url": directory_url, "asset_count": len(links), "assets": links}

    state = load_asset_state(ledger_path)
    out_root = Path(sealed_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    counts: dict[str, int] = {}

    for item in links:
        aid = str(item["asset_id"])
        hdrs = {"User-Agent": "AegisArchive/1.0", **conditional_fetch_headers(state.get(aid))}
        a_req = urllib.request.Request(item["canonical_url"], headers=hdrs)
        try:
            with urllib.request.urlopen(a_req, timeout=timeout) as a_resp:  # nosec B310
                data = a_resp.read(32 * 1024 * 1024)
                sha = hashlib.sha256(data).hexdigest()
                etag = a_resp.headers.get("ETag")
                lm = a_resp.headers.get("Last-Modified")
                prev_sha = (state.get(aid) or {}).get("sha256")
                sealed_path: str | None = None
                if sha != prev_sha:
                    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", str(item["filename"]))
                    dest = out_root / f"{aid}_{stamp}_{safe_name}"
                    if not dest.exists():
                        dest.write_bytes(data)
                    sealed_path = str(dest)
                rec = record_asset_observation(
                    ledger_path, item, http_status=200, sha256=sha, etag=etag, last_modified=lm, sealed_file=sealed_path
                )
        except urllib.error.HTTPError as exc:
            rec = record_asset_observation(ledger_path, item, http_status=exc.code)
        ch = rec["change"]
        counts[ch] = counts.get(ch, 0) + 1

    return {"status": "completed", "directory_url": directory_url, "asset_count": len(links), "changes": counts}


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    usage = "Usage: cms_adapters.py scan <url> --ledger <assets.jsonl> --out-dir <dir> [--dry-run] [--max-assets N]"
    if len(args) < 2 or args[0] != "scan":
        print(usage, file=sys.stderr)
        return 1
    try:
        url = args[1]
        ledger = args[args.index("--ledger") + 1]
        out_dir = args[args.index("--out-dir") + 1]
        max_assets = int(args[args.index("--max-assets") + 1]) if "--max-assets" in args else None
        res = scan_squiz_directory(url, ledger, out_dir, dry_run="--dry-run" in args, max_assets=max_assets)
    except (ValueError, IndexError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
