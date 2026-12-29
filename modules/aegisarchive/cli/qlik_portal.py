#!/usr/bin/env python3
"""Hybrid QlikView + Qlik Sense portal mapper for AegisArchive.

Parses static wrapper shells containing nested navigation menus, classifies
embedded QlikView and Qlik Sense targets, detects session-timeout redirects,
and emits minimal read-only introspection probes for authenticated browser
contexts without requiring third-party dependencies.
"""

from __future__ import annotations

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


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) < 2 or args[0] != "parse":
        print("Usage: qlik_portal.py parse <path-to-shell.htm> [--base-url URL]", file=sys.stderr)
        return 1
    base_url: str | None = None
    if "--base-url" in args:
        idx = args.index("--base-url")
        if idx + 1 >= len(args):
            print("Missing value for --base-url", file=sys.stderr)
            return 1
        base_url = args[idx + 1]
    raw = Path(args[1]).read_text(encoding="utf-8", errors="replace")
    result = parse_portal_nav(raw, base_url=base_url)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
