#!/usr/bin/env python3
"""Hybrid QlikView + Qlik Sense portal mapper for AegisArchive.

Parses static wrapper shells containing nested navigation menus, classifies
embedded QlikView and Qlik Sense targets, detects session-timeout redirects,
and emits minimal read-only introspection probes for authenticated browser
contexts without requiring third-party dependencies.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
from collections.abc import Iterable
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


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    usage = (
        "Usage: qlik_portal.py {parse <shell.htm> [--base-url URL] | "
        "diff <before.json> <after.json> | graph <inventory.json> | "
        "manifest <inventory.json> [--output-dir DIR]}"
    )
    if not args:
        print(usage, file=sys.stderr)
        return 1
    cmd = args[0]
    if cmd == "parse" and len(args) >= 2:
        base_url: str | None = None
        if "--base-url" in args:
            idx = args.index("--base-url")
            if idx + 1 >= len(args):
                print("Missing value for --base-url", file=sys.stderr)
                return 1
            base_url = args[idx + 1]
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
        output_dir = "sealed-exports"
        if "--output-dir" in args:
            idx = args.index("--output-dir")
            if idx + 1 >= len(args):
                print("Missing value for --output-dir", file=sys.stderr)
                return 1
            output_dir = args[idx + 1]
        inventory = json.loads(Path(args[1]).read_text(encoding="utf-8"))
        print(json.dumps(export_manifest_from_inventory(inventory, output_dir=output_dir), indent=2))
        return 0
    print(usage, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
