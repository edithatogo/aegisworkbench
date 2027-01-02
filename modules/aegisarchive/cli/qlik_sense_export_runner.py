#!/usr/bin/env python3
"""Minimal stdlib-only Qlik Sense QIX ExportData runner for AegisArchive.

Reuses ``cdp_client`` and ``qlik_portal`` to run inside an already-authenticated
isolated browser profile (preserving exact-host SSO cookies and avoiding HTTP 431).
Calls QIX ``OpenDoc`` -> ``GetObject`` -> ``ExportData`` over the page's own
authenticated WebSocket origin, downloads the resulting file, and seals it once
with a SHA-256 receipt via ``qlik_portal.seal_export_file``.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit

_CLI_DIR = str(Path(__file__).resolve().parent)
if _CLI_DIR not in sys.path:
    sys.path.insert(0, _CLI_DIR)

import cdp_client
import qlik_portal

_REQUIRED_KEYS = {"dataset_id", "source_url", "app_id", "object_id", "sealed_dir", "receipt_log"}
_ALLOWED_FORMATS = {"CSV_C", "CSV_T", "OOXML"}


def validate_qliksense_job(job: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize a generic Qlik Sense export job config."""
    missing = sorted(k for k in _REQUIRED_KEYS if not job.get(k))
    if missing:
        raise ValueError(f"Qlik Sense job missing required field(s): {', '.join(missing)}")

    fmt = str(job.get("export_format") or "OOXML").strip().upper()
    if fmt not in _ALLOWED_FORMATS:
        raise ValueError(f"Unsupported export_format {fmt!r}; expected one of {sorted(_ALLOWED_FORMATS)}")

    normalized = dict(job)
    normalized["export_format"] = fmt
    normalized.setdefault("backend", "qliksense")
    normalized.setdefault("cdp_port", 9222)
    normalized.setdefault("download_dir", "downloads")
    normalized.setdefault("settle_ms", 6_000)
    normalized.setdefault("timeout_ms", 120_000)
    normalized.setdefault("default_period", "snapshot")
    return normalized


def build_qix_ws_url(source_url: str, app_id: str) -> str:
    """Construct the same-host QIX WebSocket URL for ``app_id``."""
    parts = urlsplit(source_url)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError(f"Invalid source_url: {source_url!r}")
    ws_scheme = "wss" if parts.scheme == "https" else "ws"
    return f"{ws_scheme}://{parts.netloc}/app/{app_id}"


def build_inpage_export_js(ws_url: str, app_id: str, object_id: str, fmt: str) -> str:
    """Return an async JS snippet that runs OpenDoc -> GetObject -> ExportData."""
    open_req = {"jsonrpc": "2.0", "id": 1, "method": "OpenDoc", "handle": -1, "params": [app_id]}
    obj_req = {"jsonrpc": "2.0", "id": 2, "method": "GetObject", "handle": 1, "params": [object_id]}
    exp_req = qlik_portal.qliksense_export_data_request(object_handle=2, fmt=fmt)
    exp_req["id"] = 3
    return (
        "new Promise((resolve, reject) => {"
        f"const ws = new WebSocket({json.dumps(ws_url)});"
        f"const openReq = {json.dumps(open_req)};"
        f"const objReq = {json.dumps(obj_req)};"
        f"const expReq = {json.dumps(exp_req)};"
        "let docHandle = null;"
        "let objHandle = null;"
        "ws.onopen = () => ws.send(JSON.stringify(openReq));"
        "ws.onerror = () => reject(new Error('QIX WebSocket error'));"
        "ws.onmessage = (ev) => {"
        "  const msg = JSON.parse(ev.data);"
        "  if (msg.error) { ws.close(); reject(new Error(JSON.stringify(msg.error))); return; }"
        "  if (msg.id === 1) { docHandle = msg.result.qReturn.qHandle; objReq.handle = docHandle; ws.send(JSON.stringify(objReq)); }"
        "  else if (msg.id === 2) { objHandle = msg.result.qReturn.qHandle; expReq.handle = objHandle; ws.send(JSON.stringify(expReq)); }"
        "  else if (msg.id === 3) { ws.close(); resolve((msg.result && msg.result.qUrl) || ''); }"
        "};"
        "})"
    )


def _wait_for_export_file(download_dir: Path, before: set[str], timeout_s: float) -> Path:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        for p in sorted(download_dir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if not p.is_file() or p.name in before or p.name.startswith("~$"):
                continue
            if p.suffix.lower() not in {".xlsx", ".csv"} or p.name.endswith((".crdownload", ".tmp")):
                continue
            size1 = p.stat().st_size
            time.sleep(1.0)
            if p.exists() and p.stat().st_size == size1 and size1 > 0:
                return p
        time.sleep(1.0)
    raise TimeoutError(f"Timed out waiting for Qlik Sense export in {download_dir}")


def run_qliksense_job(
    job: dict[str, Any],
    *,
    dry_run: bool = False,
    run_date: str | None = None,
) -> dict[str, Any]:
    """Execute (or plan when ``dry_run=True``) a single Qlik Sense QIX ExportData job."""
    cfg = validate_qliksense_job(job)
    period = str(cfg["default_period"])
    completed = qlik_portal.load_completed_periods(cfg["receipt_log"], cfg["dataset_id"])
    ws_url = build_qix_ws_url(cfg["source_url"], cfg["app_id"])
    export_req = qlik_portal.qliksense_export_data_request(object_handle=2, fmt=cfg["export_format"])

    if dry_run or period in completed:
        return {
            "status": "dry_run" if dry_run else "nothing_pending",
            "backend": "qliksense",
            "dataset": cfg["dataset_id"],
            "period": period,
            "qix_ws_url": ws_url,
            "export_request": export_req,
        }

    download_dir = Path(cfg["download_dir"])
    download_dir.mkdir(parents=True, exist_ok=True)
    settle_s = float(cfg["settle_ms"]) / 1000.0
    timeout_s = float(cfg["timeout_ms"]) / 1000.0
    cdp_ws_url = cdp_client.find_page_ws_url(debug_port=int(cfg["cdp_port"]))

    with cdp_client.CDPClient(cdp_ws_url, timeout=max(30.0, timeout_s)) as cdp:
        cdp.set_download_dir(str(download_dir.resolve()))
        cdp.call("Page.enable")
        cdp.navigate(cfg["source_url"], settle_s=settle_s)
        cur_url = str(cdp.eval_js("location.href") or "")
        if qlik_portal.is_login_redirect(cur_url):
            raise RuntimeError(
                "Qlik Sense session is on a login page. Sign in once in the isolated "
                "browser window and re-run (fail-closed)."
            )

        js = build_inpage_export_js(ws_url, cfg["app_id"], cfg["object_id"], cfg["export_format"])
        rel_url = str(cdp.eval_js(js, await_promise=True) or "").strip()
        if not rel_url:
            raise RuntimeError("QIX ExportData returned an empty download URL.")

        before = {p.name for p in download_dir.iterdir() if p.is_file()}
        dl_url = urljoin(cfg["source_url"], rel_url)
        cdp.eval_js(f"location.assign({json.dumps(dl_url)})")
        dl_file = _wait_for_export_file(download_dir, before, timeout_s)

    receipt = qlik_portal.seal_export_file(
        dl_file,
        cfg["sealed_dir"],
        cfg["dataset_id"],
        period,
        receipt_log=cfg["receipt_log"],
        run_date=run_date,
    )
    return {
        "status": "completed",
        "backend": "qliksense",
        "dataset": cfg["dataset_id"],
        "receipts": [receipt],
    }


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    usage = "Usage: qlik_sense_export_runner.py --job <job.json> [--dry-run] [--date YYYY-MM-DD]"
    if "--job" not in args:
        print(usage, file=sys.stderr)
        return 1
    try:
        job_path = Path(args[args.index("--job") + 1])
        job = json.loads(job_path.read_text(encoding="utf-8"))
        run_date = args[args.index("--date") + 1] if "--date" in args else None
        res = run_qliksense_job(job, dry_run="--dry-run" in args, run_date=run_date)
    except (IndexError, ValueError, RuntimeError, FileNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
