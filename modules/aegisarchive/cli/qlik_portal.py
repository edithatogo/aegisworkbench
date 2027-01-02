#!/usr/bin/env python3
"""Hybrid QlikView + Qlik Sense portal mapper for AegisArchive.

Parses static wrapper shells containing nested navigation menus, classifies
embedded QlikView and Qlik Sense targets, detects session-timeout redirects,
and emits minimal read-only introspection probes for authenticated browser
contexts without requiring third-party dependencies.
"""

from __future__ import annotations

import csv
import hashlib
import html
import json
import re
import shutil
import sys
from collections.abc import Iterable
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urljoin, urlparse

_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_QS_APP_RE = re.compile(r"/sense/app/([^/?#]+)(?:/sheet/([^/?#]+))?(?:/(overview))?")
_QV_VIEWER_RE = re.compile(r"/QvAJAXZfc/([^/?#]+)", re.IGNORECASE)
_LOGIN_FORM_RE = re.compile(r"action\s*=\s*['\"][^'\"]*Authenticate\.aspx", re.IGNORECASE)


def classify_href(href: str, base_url: str | None = None) -> dict[str, Any]:
    """Classify a portal menu href as qlikview, qliksense, static, or mailto."""
    cleaned = html.unescape(href.strip())
    if cleaned.startswith("mailto:"):
        return {"backend": "mailto", "href": cleaned}

    resolved = urljoin(base_url, cleaned) if base_url else cleaned

    qv_match = _QV_VIEWER_RE.search(cleaned)
    if qv_match:
        parsed = urlparse(cleaned)
        raw_qs = parse_qs(parsed.query, keep_blank_values=True)
        qs_lower = {k.lower(): v for k, v in raw_qs.items() if v}
        entry: dict[str, Any] = {
            "backend": "qlikview",
            "href": cleaned,
            "resolved_url": resolved,
            "viewer": qv_match.group(1),
            "document": unquote(qs_lower["document"][0]) if "document" in qs_lower else None,
            "sheet": unquote(qs_lower["sheet"][0]) if "sheet" in qs_lower else None,
        }
        if "bookmark" in qs_lower:
            entry["bookmark"] = unquote(qs_lower["bookmark"][0])
        if "select" in qs_lower:
            entry["select"] = [unquote(val) for val in qs_lower["select"]]
        return entry

    qs_match = _QS_APP_RE.search(cleaned)
    if qs_match:
        entry = {
            "backend": "qliksense",
            "href": cleaned,
            "resolved_url": resolved,
            "app_id": qs_match.group(1),
            "sheet": qs_match.group(2),
        }
        if qs_match.group(3):
            entry["view"] = qs_match.group(3)
        return entry

    return {"backend": "static", "href": cleaned, "resolved_url": resolved}


class _NavHTMLParser(HTMLParser):
    def __init__(self, nav_id: str, base_url: str | None) -> None:
        super().__init__()
        self._nav_id = nav_id
        self._base_url = base_url
        self._in_nav = False
        self._ul_depth = 0
        self._stack: list[str] = []
        self._current_href: str | None = None
        self._current_text: list[str] = []
        self.items: list[dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "ul":
            if attr_map.get("id") == self._nav_id:
                self._in_nav = True
                self._ul_depth = 1
            elif self._in_nav:
                self._ul_depth += 1
        elif self._in_nav and tag == "a":
            self._current_href = attr_map.get("href")
            self._current_text = []

    def handle_data(self, data: str) -> None:
        if self._in_nav and self._current_href is not None:
            self._current_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if not self._in_nav:
            return
        if tag == "a" and self._current_href is not None:
            text = re.sub(r"\s+", " ", "".join(self._current_text).replace("\xa0", " ")).strip()
            text = re.sub(r"\s*>>$", "", text)
            href = self._current_href.strip()
            if href == "#":
                depth_idx = self._ul_depth - 1
                self._stack = self._stack[:depth_idx]
                self._stack.append(text)
            elif href:
                item: dict[str, Any] = {
                    "category": self._stack[0] if self._stack else None,
                    "submenu": " / ".join(self._stack[1:]) if len(self._stack) > 1 else None,
                    "title": text,
                }
                item.update(classify_href(href, base_url=self._base_url))
                self.items.append(item)
            self._current_href = None
            self._current_text = []
        elif tag == "ul":
            self._ul_depth -= 1
            if self._ul_depth <= 0:
                self._in_nav = False
                self._stack = []
            else:
                self._stack = self._stack[: self._ul_depth - 1]


def parse_portal_nav(
    html_text: str,
    *,
    nav_id: str = "cm_nav",
    base_url: str | None = None,
) -> dict[str, Any]:
    """Parse a Qlik portal shell page into a structured menu inventory."""
    stripped = _COMMENT_RE.sub("", html_text)
    parser = _NavHTMLParser(nav_id=nav_id, base_url=base_url)
    parser.feed(stripped)

    counts: dict[str, int] = {}
    qv_docs: set[str] = set()
    qs_apps: set[str] = set()
    for item in parser.items:
        backend = str(item.get("backend") or "unknown")
        counts[backend] = counts.get(backend, 0) + 1
        if item.get("document"):
            qv_docs.add(str(item["document"]))
        if item.get("app_id"):
            qs_apps.add(str(item["app_id"]))

    return {
        "nav_id": nav_id,
        "base_url": base_url,
        "item_count": len(parser.items),
        "backend_counts": counts,
        "unique_qlikview_docs": sorted(qv_docs),
        "unique_qliksense_apps": sorted(qs_apps),
        "items": parser.items,
    }


def is_login_redirect(url: str, html_text: str = "") -> bool:
    """Return True if a response indicates an expired Qlik session."""
    lowered = url.lower()
    if "login.htm" in lowered or "login_fail.htm" in lowered or "authenticate.aspx" in lowered:
        return True
    return bool(html_text and _LOGIN_FORM_RE.search(html_text))


def header_safe_cookie_filter(
    cookies: Iterable[dict[str, Any]],
    target_host: str,
) -> list[dict[str, Any]]:
    """Keep only cookies explicitly scoped to ``target_host``.

    Avoids forwarding accumulated parent-domain cookies (e.g. ``.intranet.local``)
    that can trigger ``HTTP 431 Request Header Fields Too Large`` on Qlik Sense.
    """
    host = target_host.strip().lower().rstrip(".")
    return [
        cookie
        for cookie in cookies
        if str(cookie.get("domain", "")).strip().lower().lstrip(".") == host
    ]


def qlikview_probe_js(iframe_id: str = "print-iframe") -> str:
    """Return read-only JS verified against QlikView Ajax Client 12.x."""
    return (
        "(() => {"
        f"const f = document.getElementById({json.dumps(iframe_id)});"
        "const w = f ? f.contentWindow : window;"
        "const d = w.document;"
        "const frames = [...d.querySelectorAll('.QvFrame')];"
        "const byType = {};"
        "const objects = [];"
        "for (const el of frames) {"
        "  const m = el.className.match(/Document_([A-Z]{2})\\d+/);"
        "  const kind = m ? m[1] : (el.id.includes('minimized') ? 'minimized' : 'other');"
        "  byType[kind] = (byType[kind] || 0) + 1;"
        "  if (kind !== 'minimized') objects.push({id: el.id, type: kind, text: (el.innerText || '').trim().slice(0, 120)});"
        "}"
        "return JSON.stringify({"
        "  url: w.location.href,"
        "  qvVersion: w.qvVersion || null,"
        "  hasGetCurrentDocument: typeof w.Qv?.GetCurrentDocument === 'function',"
        "  totalFrames: frames.length,"
        "  countsByType: byType,"
        "  objects: objects.slice(0, 200)"
        "});"
        "})()"
    )


def qliksense_qix_probe_requests(app_id: str) -> list[dict[str, Any]]:
    """Return the minimal read-only QIX Engine JSON-RPC 2.0 probe sequence."""
    return [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "OpenDoc",
            "handle": -1,
            "params": [app_id],
        },
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "GetAllInfos",
            "handle": 1,
            "params": [],
        },
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "GetAppLayout",
            "handle": 1,
            "params": [],
        },
    ]


def diff_portal_inventories(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compare two portal inventories and report added, removed, moved, and migrated items."""
    def _index(inv: dict[str, Any]) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for item in inv.get("items") or []:
            title = str(item.get("title") or "").strip()
            if title:
                out[title] = item
        return out

    old = _index(before)
    new = _index(after)

    added = [new[t] for t in sorted(new.keys() - old.keys())]
    removed = [old[t] for t in sorted(old.keys() - new.keys())]
    moved: list[dict[str, Any]] = []
    migrated: list[dict[str, Any]] = []

    for title in sorted(old.keys() & new.keys()):
        prev = old[title]
        curr = new[title]
        prev_loc = (prev.get("category"), prev.get("submenu"))
        curr_loc = (curr.get("category"), curr.get("submenu"))
        if prev_loc != curr_loc:
            moved.append({"title": title, "from": list(prev_loc), "to": list(curr_loc)})
        if prev.get("backend") != curr.get("backend"):
            migrated.append(
                {
                    "title": title,
                    "from_backend": prev.get("backend"),
                    "to_backend": curr.get("backend"),
                    "from_href": prev.get("href"),
                    "to_href": curr.get("href"),
                }
            )

    return {
        "added_count": len(added),
        "removed_count": len(removed),
        "moved_count": len(moved),
        "migrated_count": len(migrated),
        "added": added,
        "removed": removed,
        "moved": moved,
        "migrated": migrated,
    }


def portal_to_graph_records(inventory: dict[str, Any]) -> dict[str, Any]:
    """Convert a parsed portal inventory into source-linked graph nodes and edges."""
    portal_id = str(inventory.get("base_url") or inventory.get("nav_id") or "portal")
    nodes: dict[str, dict[str, Any]] = {
        f"portal:{portal_id}": {"id": f"portal:{portal_id}", "type": "portal", "label": portal_id}
    }
    edges: list[dict[str, str]] = []

    def _add_node(node_id: str, node_type: str, label: str, **meta: Any) -> None:
        if node_id not in nodes:
            nodes[node_id] = {"id": node_id, "type": node_type, "label": label, **meta}

    for item in inventory.get("items") or []:
        category = str(item.get("category") or "Uncategorized")
        submenu = item.get("submenu")
        title = str(item.get("title") or "Untitled")
        backend = str(item.get("backend") or "unknown")
        href = str(item.get("href") or "")

        cat_id = f"category:{category}"
        _add_node(cat_id, "category", category)
        edges.append({"from": f"portal:{portal_id}", "to": cat_id, "relation": "has_category"})

        parent_id = cat_id
        if submenu:
            sub_id = f"submenu:{category}/{submenu}"
            _add_node(sub_id, "submenu", str(submenu))
            edges.append({"from": cat_id, "to": sub_id, "relation": "has_submenu"})
            parent_id = sub_id

        item_id = f"item:{backend}:{href}"
        _add_node(
            item_id,
            "portal_item",
            title,
            backend=backend,
            href=href,
            source=inventory.get("base_url"),
        )
        edges.append({"from": parent_id, "to": item_id, "relation": "links_to"})

    unique_edges = list({(e["from"], e["to"], e["relation"]): e for e in edges}.values())
    return {
        "kind": "portal_graph",
        "source": inventory.get("base_url"),
        "node_count": len(nodes),
        "edge_count": len(unique_edges),
        "nodes": list(nodes.values()),
        "edges": unique_edges,
    }


def write_metadata_attachment(
    output_dir: str | Path,
    source_url: str,
    payload: dict[str, Any],
    *,
    kind: str = "portal_metadata",
) -> dict[str, Any]:
    """Persist a canonical JSON metadata attachment with a SHA-256 receipt."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    filename = f"{kind}_{digest[:12]}.json"
    dest = out_dir / filename
    dest.write_bytes(raw)
    return {
        "kind": kind,
        "source_url": source_url,
        "path": str(dest),
        "bytes": len(raw),
        "sha256": digest,
    }


def build_isolated_probe_plan(inventory: dict[str, Any]) -> dict[str, Any]:
    """Build per-origin read-only probe jobs using isolated cookie scopes.

    Groups QlikView and Qlik Sense targets by origin so browser adapters can
    create one minimal cookie context per host (avoiding ``HTTP 431`` header
    overflow from accumulated parent-domain SSO cookies).
    """
    origins: dict[str, list[dict[str, Any]]] = {}
    for item in inventory.get("items") or []:
        backend = item.get("backend")
        if backend not in ("qlikview", "qliksense"):
            continue
        url = str(item.get("resolved_url") or item.get("href") or "")
        parsed = urlparse(url)
        origin = parsed.hostname or backend
        job: dict[str, Any] = {
            "title": item.get("title"),
            "backend": backend,
            "url": url,
            "exact_host_cookies": True,
        }
        if backend == "qlikview":
            job["probe"] = {"kind": "dom_js", "script": qlikview_probe_js()}
        else:
            app_id = item.get("app_id")
            job["probe"] = {
                "kind": "qix_ws",
                "requests": qliksense_qix_probe_requests(str(app_id)) if app_id else [],
            }
        origins.setdefault(origin, []).append(job)

    return {
        "origin_count": len(origins),
        "job_count": sum(len(jobs) for jobs in origins.values()),
        "origins": {host: jobs for host, jobs in sorted(origins.items())},
    }


def qliksense_export_data_request(object_handle: int, *, fmt: str = "OOXML") -> dict[str, Any]:
    """Return a read-only QIX Engine ExportData JSON-RPC 2.0 request."""
    allowed = {"OOXML", "CSV_C", "CSV_T"}
    if fmt not in allowed:
        raise ValueError(f"Unsupported export format {fmt!r}; expected one of {sorted(allowed)}")
    return {
        "jsonrpc": "2.0",
        "id": 10,
        "method": "ExportData",
        "handle": object_handle,
        "params": [fmt, "/qHyperCubeDef"],
    }


def export_manifest_from_inventory(
    inventory: dict[str, Any],
    *,
    output_dir: str = "sealed-exports",
) -> dict[str, Any]:
    """Build a grouped, cookie-safe bulk-export manifest from a portal inventory.

    Groups QlikView targets by unique ``.qvw`` document and Qlik Sense targets
    by unique ``app_id``, separating static downloads and flagging Qlik Sense
    jobs with ``exact_host_cookies: true`` to prevent ``HTTP 431`` header bloat.
    """
    static_downloads: list[dict[str, Any]] = []
    qv_groups: dict[str, list[dict[str, Any]]] = {}
    qs_groups: dict[str, list[dict[str, Any]]] = {}

    for item in inventory.get("items") or []:
        backend = item.get("backend")
        url = str(item.get("resolved_url") or item.get("href") or "")
        entry = {
            "category": item.get("category"),
            "submenu": item.get("submenu"),
            "title": item.get("title"),
            "url": url,
        }
        if backend == "static":
            static_downloads.append(entry)
        elif backend == "qlikview":
            doc = str(item.get("document") or url)
            sheet_entry = {
                **entry,
                "viewer": item.get("viewer"),
                "sheet": item.get("sheet"),
                "bookmark": item.get("bookmark"),
                "select": item.get("select"),
            }
            qv_groups.setdefault(doc, []).append(sheet_entry)
        elif backend == "qliksense":
            app_id = str(item.get("app_id") or url)
            app_entry = {
                **entry,
                "sheet": item.get("sheet"),
                "view": item.get("view"),
            }
            qs_groups.setdefault(app_id, []).append(app_entry)

    qlikview_exports = [
        {
            "document": doc,
            "sheet_count": len(entries),
            "export_method": "ajax_dom_or_send_to_excel",
            "probe_js": qlikview_probe_js(),
            "targets": entries,
        }
        for doc, entries in sorted(qv_groups.items())
    ]
    qliksense_exports = [
        {
            "app_id": app_id,
            "target_count": len(entries),
            "exact_host_cookies": True,
            "export_method": "qix_engine_export_data",
            "probe_requests": qliksense_qix_probe_requests(app_id),
            "export_template": qliksense_export_data_request(object_handle=2, fmt="OOXML"),
            "targets": entries,
        }
        for app_id, entries in sorted(qs_groups.items())
    ]

    return {
        "kind": "portal_export_manifest",
        "source": inventory.get("base_url"),
        "output_dir": output_dir,
        "sealed_writes_only": True,
        "summary": {
            "static_count": len(static_downloads),
            "qlikview_doc_count": len(qlikview_exports),
            "qliksense_app_count": len(qliksense_exports),
        },
        "static_downloads": static_downloads,
        "qlikview_exports": qlikview_exports,
        "qliksense_exports": qliksense_exports,
    }


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_token(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip()).strip("._-")
    return cleaned or "item"


def load_completed_periods(receipt_log: str | Path, dataset_id: str) -> set[str]:
    """Return period tokens already sealed for ``dataset_id`` in a JSONL receipt log."""
    path = Path(receipt_log)
    if not path.is_file():
        return set()
    done: set[str] = set()
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("dataset") == dataset_id and rec.get("period"):
            done.add(str(rec["period"]))
    return done


def seal_export_file(
    src_path: str | Path,
    sealed_root: str | Path,
    dataset_id: str,
    period: str,
    *,
    receipt_log: str | Path,
    run_date: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Copy a staged export once to an immutable dated path and append a SHA-256 receipt.

    Prevents in-place overwrites inside versioned cloud sync folders (e.g.
    OneDrive/SharePoint) and skips identical duplicates safely.
    """
    src = Path(src_path)
    if not src.is_file():
        raise FileNotFoundError(f"Export file not found: {src}")

    safe_dataset = _safe_token(dataset_id)
    safe_period = _safe_token(period)
    stamp = run_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ext = src.suffix.lower() or ".xlsx"
    sha256 = _sha256_file(src)
    size = src.stat().st_size

    dest_dir = Path(sealed_root) / safe_dataset
    dest = dest_dir / f"{safe_dataset}_{safe_period}_{stamp}{ext}"
    if dest.exists():
        if _sha256_file(dest) == sha256:
            return {
                "status": "skipped_duplicate",
                "dataset": safe_dataset,
                "period": safe_period,
                "file": str(dest),
                "sha256": sha256,
                "bytes": size,
            }
        dest = dest_dir / f"{safe_dataset}_{safe_period}_{stamp}_{sha256[:8]}{ext}"

    receipt = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "status": "dry_run" if dry_run else "sealed",
        "dataset": safe_dataset,
        "period": safe_period,
        "file": str(dest),
        "sha256": sha256,
        "bytes": size,
    }
    if not dry_run:
        dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        log_path = Path(receipt_log)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(receipt, separators=(",", ":")) + "\n")
    return receipt


def latest_sealed_date(receipt_log: str | Path, dataset_id: str) -> str | None:
    """Return the latest ISO ``YYYY-MM-DD`` end date sealed for ``dataset_id``."""
    latest: str | None = None
    for token in load_completed_periods(receipt_log, dataset_id):
        matches = re.findall(r"\d{4}-\d{2}-\d{2}", token)
        if not matches:
            continue
        candidate = max(matches)
        if latest is None or candidate > latest:
            latest = candidate
    return latest


def build_adaptive_catchup_windows(
    last_date: str | None,
    today: str | None = None,
    *,
    max_chunk_days: int = 7,
) -> list[dict[str, str]]:
    """Build daily or weekly-chunked catch-up windows from ``last_date`` to ``today``.

    When the gap is ``<= max_chunk_days``, emits one ``daily`` window. When the
    machine has been off longer (gap ``> max_chunk_days``), chunks the backfill
    into contiguous ``weekly_catchup`` windows of at most ``max_chunk_days`` days
    so no single export exceeds server-side limits.
    """
    from datetime import date, timedelta

    if max_chunk_days < 1:
        raise ValueError("max_chunk_days must be >= 1")
    end = date.fromisoformat(today) if today else datetime.now(timezone.utc).date()
    start = (date.fromisoformat(last_date) + timedelta(days=1)) if last_date else end
    if start > end:
        return []

    total_days = (end - start).days + 1
    mode = "daily" if total_days <= max_chunk_days else "weekly_catchup"
    windows: list[dict[str, str]] = []
    cur = start
    while cur <= end:
        chunk_end = min(end, cur + timedelta(days=max_chunk_days - 1))
        if cur == chunk_end:
            period = cur.isoformat()
            qlik_search = cur.strftime("%d-%b-%Y")
        else:
            period = f"{cur.isoformat()}_to_{chunk_end.isoformat()}"
            qlik_search = f">={cur.strftime('%d-%b-%Y')}<={chunk_end.strftime('%d-%b-%Y')}"
        windows.append(
            {
                "period": period,
                "start_date": cur.isoformat(),
                "end_date": chunk_end.isoformat(),
                "mode": mode,
                "qlik_search": qlik_search,
                "status": "pending",
            }
        )
        cur = chunk_end + timedelta(days=1)
    return windows


def build_period_backfill_plan(
    dataset_id: str,
    source_url: str,
    periods_csv_path: str | Path,
    *,
    receipt_log: str | Path | None = None,
    sealed_root: str | Path | None = None,
    browser_profile_dir: str | None = None,
    run_date: str | None = None,
) -> dict[str, Any]:
    """Build a resumable per-period export plan for browser or PAD runners."""
    safe_dataset = _safe_token(dataset_id)
    stamp = run_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    completed = load_completed_periods(receipt_log, safe_dataset) if receipt_log else set()
    rows: list[dict[str, Any]] = []
    skipped = 0

    with Path(periods_csv_path).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            period = str(raw.get("period") or "").strip()
            if not period:
                continue
            search_filter = str(raw.get("qlik_search") or raw.get("search_filter") or "").strip()
            csv_status = str(raw.get("status") or "").strip().lower()
            already_done = (period in completed) or (csv_status == "done")
            if already_done:
                skipped += 1
            safe_period = _safe_token(period)
            target_name = f"{safe_dataset}_{safe_period}_{stamp}.xlsx"
            target_path = (
                str(Path(sealed_root) / safe_dataset / target_name) if sealed_root else target_name
            )
            rows.append(
                {
                    "period": period,
                    "qlik_search": search_filter,
                    "status": "skipped" if already_done else "pending",
                    "target_file": target_path,
                }
            )

    browser_args = ["--no-first-run"]
    if browser_profile_dir:
        browser_args.append(f"--user-data-dir={browser_profile_dir}")

    return {
        "kind": "portal_period_backfill_plan",
        "dataset": safe_dataset,
        "source_url": source_url,
        "exact_host_cookies": True,
        "sealed_writes_only": True,
        "browser_launch_args": browser_args,
        "total_periods": len(rows),
        "skipped_count": skipped,
        "pending_count": len(rows) - skipped,
        "periods": rows,
    }


def _flag_value(args: list[str], flag: str, default: str | None = None) -> str | None:
    if flag not in args:
        return default
    idx = args.index(flag)
    if idx + 1 >= len(args):
        raise ValueError(f"Missing value for {flag}")
    return args[idx + 1]


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    usage = (
        "Usage: qlik_portal.py {parse <shell.htm> [--base-url URL] | "
        "diff <before.json> <after.json> | graph <inventory.json> | "
        "manifest <inventory.json> [--output-dir DIR] | "
        "backfill-plan --dataset-id ID --url URL --periods FILE.csv "
        "[--receipt-log runs.jsonl] [--sealed-dir DIR] [--profile-dir DIR] [--date YYYY-MM-DD] | "
        "seal --src FILE --sealed-dir DIR --dataset-id ID --period PERIOD "
        "--receipt-log runs.jsonl [--date YYYY-MM-DD] [--dry-run]}"
    )
    if not args:
        print(usage, file=sys.stderr)
        return 1
    cmd = args[0]
    try:
        if cmd == "parse" and len(args) >= 2:
            base_url = _flag_value(args, "--base-url")
            raw = Path(args[1]).read_text(encoding="utf-8", errors="replace")
            print(json.dumps(parse_portal_nav(raw, base_url=base_url), indent=2))
            return 0
        if cmd == "diff" and len(args) == 3:
            before = json.loads(Path(args[1]).read_text(encoding="utf-8"))
            after = json.loads(Path(args[2]).read_text(encoding="utf-8"))
            print(json.dumps(diff_portal_inventories(before, after), indent=2))
            return 0
        if cmd == "graph" and len(args) == 2:
            inventory = json.loads(Path(args[1]).read_text(encoding="utf-8"))
            print(json.dumps(portal_to_graph_records(inventory), indent=2))
            return 0
        if cmd == "manifest" and len(args) >= 2:
            output_dir = _flag_value(args, "--output-dir", "sealed-exports") or "sealed-exports"
            inventory = json.loads(Path(args[1]).read_text(encoding="utf-8"))
            print(json.dumps(export_manifest_from_inventory(inventory, output_dir=output_dir), indent=2))
            return 0
        if cmd == "catchup-plan":
            dataset_id = _flag_value(args, "--dataset-id")
            if not dataset_id:
                print(usage, file=sys.stderr)
                return 1
            last_date = _flag_value(args, "--last-date")
            receipt_log = _flag_value(args, "--receipt-log")
            if not last_date and receipt_log:
                last_date = latest_sealed_date(receipt_log, dataset_id)
            max_days = int(_flag_value(args, "--max-chunk-days", "7") or "7")
            windows = build_adaptive_catchup_windows(
                last_date,
                _flag_value(args, "--today"),
                max_chunk_days=max_days,
            )
            out_csv = _flag_value(args, "--output-csv")
            if out_csv:
                out_path = Path(out_csv)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                with out_path.open("w", encoding="utf-8", newline="") as handle:
                    writer = csv.DictWriter(
                        handle,
                        fieldnames=["period", "qlik_search", "status", "start_date", "end_date", "mode"],
                    )
                    writer.writeheader()
                    writer.writerows(windows)
            print(
                json.dumps(
                    {
                        "kind": "adaptive_catchup_plan",
                        "dataset": _safe_token(dataset_id),
                        "last_date": last_date,
                        "max_chunk_days": max_days,
                        "window_count": len(windows),
                        "mode": windows[0]["mode"] if windows else "up_to_date",
                        "windows": windows,
                    },
                    indent=2,
                )
            )
            return 0
        if cmd == "backfill-plan":
            dataset_id = _flag_value(args, "--dataset-id")
            url = _flag_value(args, "--url")
            periods_csv = _flag_value(args, "--periods")
            if not dataset_id or not url or not periods_csv:
                print(usage, file=sys.stderr)
                return 1
            plan = build_period_backfill_plan(
                dataset_id,
                url,
                periods_csv,
                receipt_log=_flag_value(args, "--receipt-log"),
                sealed_root=_flag_value(args, "--sealed-dir"),
                browser_profile_dir=_flag_value(args, "--profile-dir"),
                run_date=_flag_value(args, "--date"),
            )
            print(json.dumps(plan, indent=2))
            return 0
        if cmd == "seal":
            src = _flag_value(args, "--src")
            sealed_dir = _flag_value(args, "--sealed-dir")
            dataset_id = _flag_value(args, "--dataset-id")
            period = _flag_value(args, "--period")
            receipt_log = _flag_value(args, "--receipt-log")
            if not src or not sealed_dir or not dataset_id or not period or not receipt_log:
                print(usage, file=sys.stderr)
                return 1
            receipt = seal_export_file(
                src,
                sealed_dir,
                dataset_id,
                period,
                receipt_log=receipt_log,
                run_date=_flag_value(args, "--date"),
                dry_run="--dry-run" in args,
            )
            print(json.dumps(receipt, indent=2))
            return 0
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(usage, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
