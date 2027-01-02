#!/usr/bin/env python3
"""Manifest-driven, resumable QlikView/Qlik Sense export runner for AegisArchive.

Drives an isolated browser profile via Playwright (lazily imported at runtime)
to execute single-snapshot or period-chunked exports described by a generic JSON
job file, then seals each download once using ``qlik_portal.seal_export_file``.

Credentials are read exclusively from environment variables named in the job
config (never hardcoded or logged). Authentication is fail-closed: if a login
redirect persists or lands on a failure URL, execution stops immediately.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

_CLI_DIR = str(Path(__file__).resolve().parent)
if _CLI_DIR not in sys.path:
    sys.path.insert(0, _CLI_DIR)

import cdp_client
import qlik_portal

_REQUIRED_TOP_KEYS = {"dataset_id", "backend", "source_url", "sealed_dir", "receipt_log"}
_ALLOWED_BACKENDS = {"qlikview", "qliksense"}
_ALLOWED_TRANSPORTS = {"cdp", "playwright"}


def validate_job_config(job: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize a generic export job configuration dict."""
    missing = sorted(k for k in _REQUIRED_TOP_KEYS if not job.get(k))
    if missing:
        raise ValueError(f"Job config missing required field(s): {', '.join(missing)}")

    backend = str(job["backend"]).strip().lower()
    if backend not in _ALLOWED_BACKENDS:
        raise ValueError(f"Unsupported backend {backend!r}; expected one of {sorted(_ALLOWED_BACKENDS)}")

    transport = str(job.get("transport") or "cdp").strip().lower()
    if transport not in _ALLOWED_TRANSPORTS:
        raise ValueError(f"Unsupported transport {transport!r}; expected one of {sorted(_ALLOWED_TRANSPORTS)}")

    normalized = dict(job)
    normalized["backend"] = backend
    normalized["transport"] = transport
    normalized.setdefault("download_dir", "downloads")
    normalized.setdefault("browser_profile_dir", None)
    normalized.setdefault("browser_channel", "msedge")
    normalized.setdefault("cdp_port", 9222)
    normalized.setdefault("headless", False)
    normalized.setdefault("timeout_ms", 120_000)
    normalized.setdefault("settle_ms", 4_000)
    normalized.setdefault("pace_ms", 5_000)
    normalized.setdefault("auth", {})
    normalized.setdefault("steps", {})
    normalized.setdefault("periods_csv", None)
    normalized.setdefault("default_period", "snapshot")
    return normalized


def resolve_credentials(auth_cfg: dict[str, Any], env: dict[str, str] | None = None) -> tuple[str | None, str | None]:
    """Resolve optional username/password from environment variable names only."""
    source = os.environ if env is None else env
    user_var = str(auth_cfg.get("user_env") or "").strip()
    pass_var = str(auth_cfg.get("pass_env") or "").strip()
    user = source.get(user_var) if user_var else None
    password = source.get(pass_var) if pass_var else None
    return user, password


def build_execution_items(
    job: dict[str, Any],
    *,
    run_date: str | None = None,
) -> dict[str, Any]:
    """Build the resumable list of pending/skipped export items for a job."""
    cfg = validate_job_config(job)
    if cfg.get("periods_csv"):
        return qlik_portal.build_period_backfill_plan(
            cfg["dataset_id"],
            cfg["source_url"],
            cfg["periods_csv"],
            receipt_log=cfg["receipt_log"],
            sealed_root=cfg["sealed_dir"],
            browser_profile_dir=cfg.get("browser_profile_dir"),
            run_date=run_date,
        )

    completed = qlik_portal.load_completed_periods(cfg["receipt_log"], cfg["dataset_id"])
    period = str(cfg["default_period"])
    done = period in completed
    return {
        "kind": "portal_single_export_plan",
        "dataset": cfg["dataset_id"],
        "source_url": cfg["source_url"],
        "exact_host_cookies": True,
        "sealed_writes_only": True,
        "total_periods": 1,
        "skipped_count": 1 if done else 0,
        "pending_count": 0 if done else 1,
        "periods": [
            {
                "period": period,
                "qlik_search": "",
                "status": "skipped" if done else "pending",
                "target_file": f"{cfg['dataset_id']}_{period}.xlsx",
            }
        ],
    }


def _fail_closed_login(page: Any, auth_cfg: dict[str, Any], timeout_ms: int) -> None:
    """Perform at most one login attempt if redirected to a login form."""
    if not qlik_portal.is_login_redirect(page.url, page.content()):
        return

    user, password = resolve_credentials(auth_cfg)
    if not user or not password:
        raise RuntimeError(
            "Session redirected to login page, but credentials are not set in the "
            "configured environment variables. Aborting (fail-closed)."
        )

    user_sel = str(auth_cfg.get("user_selector") or "input[name='username'], input[type='text']")
    pass_sel = str(auth_cfg.get("pass_selector") or "input[name='password'], input[type='password']")
    submit_sel = str(auth_cfg.get("submit_selector") or "button[type='submit'], input[type='submit']")

    page.locator(user_sel).first.fill(user)
    page.locator(pass_sel).first.fill(password)
    page.locator(submit_sel).first.click()
    page.wait_for_load_state("domcontentloaded", timeout=timeout_ms)

    if qlik_portal.is_login_redirect(page.url, page.content()):
        raise RuntimeError("Login attempt failed or stayed on login page. Aborting immediately (fail-closed).")


def _click_qlikview_export(page: Any, steps: dict[str, Any], timeout_ms: int) -> Any:
    """Trigger QlikView Send to Excel and return the Playwright Download object."""
    export_selector = str(steps.get("export_selector") or "[title='Send to Excel']")
    export_index = int(steps.get("export_index", -1))
    use_context_menu = bool(steps.get("use_context_menu", False))

    with page.expect_download(timeout=timeout_ms) as dl_info:
        if use_context_menu:
            table_sel = str(steps.get("table_selector") or ".QvFrame")
            page.locator(table_sel).nth(export_index).click(button="right")
            page.get_by_text("Send to Excel", exact=False).first.click()
        else:
            page.locator(export_selector).nth(export_index).click()
    return dl_info.value


def _wait_for_new_download(
    download_dir: Path,
    before: set[str],
    timeout_s: float,
    *,
    check_abort: Any = None,
) -> Path:
    """Poll ``download_dir`` until a new completed ``.xlsx`` appears."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if callable(check_abort):
            check_abort()
        for p in sorted(download_dir.glob("*.xlsx"), key=lambda x: x.stat().st_mtime, reverse=True):
            if p.name in before or p.name.startswith("~$") or p.name.endswith((".crdownload", ".tmp")):
                continue
            size1 = p.stat().st_size
            time.sleep(1.0)
            if p.exists() and p.stat().st_size == size1 and size1 > 0:
                return p
        time.sleep(1.0)
    raise TimeoutError(f"Timed out waiting for completed .xlsx download in {download_dir}")


def _cdp_click_rect(cdp: Any, find_rect_js: str, *, label: str, button: str = "left") -> None:
    """Resolve an element's viewport center in JS and dispatch a real CDP mouse click."""
    rect = cdp.eval_js(find_rect_js)
    if not isinstance(rect, dict) or "x" not in rect or "y" not in rect:
        raise RuntimeError(f"CDP target not found: {label}")
    cdp.click_at(float(rect["x"]), float(rect["y"]), button=button)


def _search_to_listbox_label(search_val: str) -> str:
    """Convert a Qlik wildcard like ``*Nov*2026*`` into a listbox label ``Nov 2026``."""
    return " ".join(part for part in search_val.split("*") if part.strip())


def _rect_js_for_text(tags: str, text: str) -> str:
    return (
        f"(() => {{const el=[...document.querySelectorAll({json.dumps(tags)})]"
        f".find(e=>(e.innerText||'').trim()==={json.dumps(text)});"
        "if(!el) return null; el.scrollIntoView({block:'center'});"
        "const r=el.getBoundingClientRect();"
        "return {x:r.left+r.width/2,y:r.top+r.height/2};})()"
    )


def _rect_js_for_selector(selector: str, index: int = 0, *, context_body: bool = False) -> str:
    # Right-click in the table body away from left-most ID columns so QlikView opens the full export menu.
    x_expr = "r.left+r.width*0.65" if context_body else "r.left+r.width/2"
    y_expr = "r.top+Math.min(150,r.height/2)" if context_body else "r.top+r.height/2"
    return (
        f"(() => {{const els=[...document.querySelectorAll({json.dumps(selector)})]"
        ".filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;});"
        f"const el=els.at({index}); if(!el) return null;"
        "el.scrollIntoView({block:'center'});"
        "const r=el.getBoundingClientRect();"
        f"return {{x:{x_expr},y:{y_expr}}};}})()"
    )


def _same_portal_sheet(current_url: str, target_url: str) -> bool:
    """Return True when ``current_url`` already points at the same portal document/sheet."""
    from urllib.parse import parse_qs, urlsplit

    cur = urlsplit(current_url or "")
    tgt = urlsplit(target_url or "")
    if not cur.netloc or (cur.scheme, cur.netloc.lower(), cur.path) != (tgt.scheme, tgt.netloc.lower(), tgt.path):
        return False
    cur_q = parse_qs(cur.query)
    tgt_q = parse_qs(tgt.query)
    for key in ("document", "sheet"):
        if cur_q.get(key) != tgt_q.get(key):
            return False
    return True


def _select_qlikview_filter(
    cdp: Any,
    filter_label: str,
    search_val: str,
    *,
    search_sel: str,
    settle_s: float,
    context_label: str,
) -> None:
    """Open a QlikView listbox filter, select a value, verify ``.QvSelected``, and close."""
    lb_open_js = (
        "(() => [...document.querySelectorAll('.QvListbox')]"
        ".some(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;}))()"
    )
    if not cdp.eval_js(lb_open_js):
        _cdp_click_rect(
            cdp,
            _rect_js_for_text("div,button,span", filter_label),
            label=f"filter button {filter_label!r}",
        )
    label_text = _search_to_listbox_label(search_val)
    row_js = (
        "(() => {const target=" + json.dumps(label_text.lower()) + ";"
        "const e=[...document.querySelectorAll('.QvListbox div')]"
        ".find(x=>!x.children.length&&(x.innerText||'').replace(/\\s+/g,' ').trim().toLowerCase()===target);"
        "if(!e) return null; e.scrollIntoView({block:'center'});"
        "const r=e.getBoundingClientRect();"
        "return {x:r.left+r.width/2,y:r.top+r.height/2};})()"
    )
    row_rect = None
    for _ in range(16):
        time.sleep(0.5)
        if not label_text:
            break
        row_rect = cdp.eval_js(row_js)
        if isinstance(row_rect, dict) and "x" in row_rect and "y" in row_rect:
            break
    if isinstance(row_rect, dict) and "x" in row_rect and "y" in row_rect:
        cdp.click_at(float(row_rect["x"]), float(row_rect["y"]))
    else:
        _cdp_click_rect(cdp, _rect_js_for_selector(search_sel, 0), label=f"search icon {search_sel!r}")
        time.sleep(0.6)
        focus_js = (
            "(() => {const inp=[...document.querySelectorAll("
            "'input[type=\"text\"]:focus,input.QvSearchInput,.QvListbox input')]"
            ".find(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;});"
            "if(!inp) return false; inp.focus(); inp.select(); return true;})()"
        )
        if not cdp.eval_js(focus_js):
            raise RuntimeError(
                f"Filter search input not found after opening {filter_label!r} for {context_label}; "
                "refusing to export unfiltered/previous period."
            )
        cdp.insert_text(search_val)
        cdp.press_enter()
    time.sleep(settle_s)
    if label_text:
        selected_js = (
            "(() => [...document.querySelectorAll('.QvListbox .QvSelected')]"
            ".map(e=>(e.innerText||'').replace(/\\s+/g,' ').trim()).filter(Boolean))()"
        )
        selected_vals = cdp.eval_js(selected_js)
        if not isinstance(selected_vals, list) or not selected_vals:
            raise RuntimeError(
                f"Could not verify active filter selection ({selected_vals!r}) for "
                f"{label_text!r} ({context_label}); refusing to export mislabeled data."
            )
        norm_target = " ".join(label_text.lower().split())
        norm_selected = [" ".join(str(v).lower().split()) for v in selected_vals]
        if norm_target not in norm_selected:
            raise RuntimeError(
                f"Active filter selection {selected_vals!r} does not match expected "
                f"{label_text!r} ({context_label}); refusing to export mislabeled data."
            )
    if cdp.eval_js(lb_open_js):
        _cdp_click_rect(
            cdp,
            _rect_js_for_text("div,button,span", filter_label),
            label=f"close filter button {filter_label!r}",
        )
        time.sleep(0.5)


def _run_cdp_job(
    cfg: dict[str, Any],
    pending: list[dict[str, Any]],
    *,
    run_date: str | None,
) -> dict[str, Any]:
    """Execute a QlikView job over stdlib localhost CDP with zero installs."""
    download_dir = Path(cfg["download_dir"])
    download_dir.mkdir(parents=True, exist_ok=True)
    steps = cfg["steps"]
    settle_s = float(cfg["settle_ms"]) / 1000.0
    pace_s = float(cfg["pace_ms"]) / 1000.0
    timeout_s = float(cfg["timeout_ms"]) / 1000.0
    ws_url = cdp_client.find_page_ws_url(debug_port=int(cfg["cdp_port"]))
    receipts: list[dict[str, Any]] = []

    with cdp_client.CDPClient(ws_url, timeout=max(30.0, timeout_s)) as cdp:
        cdp.set_download_dir(str(download_dir.resolve()))
        cdp.call("Page.enable")
        cur_url = str(cdp.eval_js("location.href") or "")
        if qlik_portal.is_login_redirect(cur_url):
            raise RuntimeError(
                "Session is on a login page. Sign in once in the isolated browser "
                "window and re-run (fail-closed; no retries)."
            )

        if not _same_portal_sheet(cur_url, cfg["source_url"]):
            shell_url = str(cfg["auth"].get("shell_url") or cfg["source_url"])
            cdp.navigate(shell_url, settle_s=settle_s)
            cur_url = str(cdp.eval_js("location.href") or "")
            if qlik_portal.is_login_redirect(cur_url):
                raise RuntimeError(
                    "Session is on a login page. Sign in once in the isolated browser "
                    "window and re-run (fail-closed; no retries)."
                )
            cdp.navigate(cfg["source_url"], settle_s=settle_s + 2.0)
        for pre_click in steps.get("pre_clicks") or []:
            text = str(pre_click.get("text") or "")
            selector = str(pre_click.get("selector") or "")
            wait_s = float(pre_click.get("wait_ms", cfg["settle_ms"])) / 1000.0
            if text:
                _cdp_click_rect(cdp, _rect_js_for_text("button,a,div,span", text), label=f"pre_click {text!r}")
                time.sleep(wait_s)
            elif selector:
                _cdp_click_rect(cdp, _rect_js_for_selector(selector, 0), label=f"pre_click {selector!r}")
                time.sleep(wait_s)

        filter_label = str(steps.get("filter_button_text") or "")
        search_sel = str(steps.get("filter_search_selector") or ".QvCaptionIcon[title='Search'], [title*='Search'], .QvSearchIcon")
        export_sel = str(steps.get("export_selector") or "[title='Send to Excel']")
        export_idx = int(steps.get("export_index", -1))
        use_context_menu = bool(steps.get("use_context_menu", False))
        table_sel = str(steps.get("table_selector") or ".QvFrame")

        for extra in steps.get("extra_filters") or []:
            btn = str(extra.get("button_text") or "").strip()
            val = str(extra.get("value") or "").strip()
            if btn and val:
                _select_qlikview_filter(
                    cdp,
                    btn,
                    val,
                    search_sel=search_sel,
                    settle_s=settle_s,
                    context_label=f"extra_filter {btn}={val}",
                )

        for i, item in enumerate(pending):
            period = str(item["period"])
            search_val = str(item.get("qlik_search") or "")
            if filter_label and search_val:
                _select_qlikview_filter(
                    cdp,
                    filter_label,
                    search_val,
                    search_sel=search_sel,
                    settle_s=settle_s,
                    context_label=f"period {period!r}",
                )

            before = {p.name for p in download_dir.glob("*.xlsx")}
            if use_context_menu:
                # Dismiss any stray floating toolbar/bookmark menu before opening the table menu.
                cdp.press_escape()
                time.sleep(0.2)
                _cdp_click_rect(
                    cdp,
                    _rect_js_for_selector(table_sel, export_idx, context_body=True),
                    label=f"table {table_sel!r}[{export_idx}]",
                    button="right",
                )
                time.sleep(0.5)
                _cdp_click_rect(
                    cdp,
                    _rect_js_for_text("div,a,li,span", "Send to Excel"),
                    label="context menu 'Send to Excel'",
                )
            else:
                _cdp_click_rect(
                    cdp,
                    _rect_js_for_selector(export_sel, export_idx),
                    label=f"export icon {export_sel!r}[{export_idx}]",
                )

            def _check_export_limit() -> None:
                hit = cdp.eval_js(
                    "(() => (document.body.innerText||'').includes('exceeded the limits imposed by the QlikView Administrator'))()"
                )
                if hit:
                    raise RuntimeError(
                        f"Export for period {period!r} exceeded QlikView Administrator limits; split into smaller batches."
                    )

            dl_file = _wait_for_new_download(
                download_dir,
                before,
                timeout_s,
                check_abort=_check_export_limit,
            )
            receipt = qlik_portal.seal_export_file(
                dl_file,
                cfg["sealed_dir"],
                cfg["dataset_id"],
                period,
                receipt_log=cfg["receipt_log"],
                run_date=run_date,
            )
            receipts.append(receipt)
            if i + 1 < len(pending) and pace_s > 0:
                time.sleep(pace_s)

    return {
        "status": "completed",
        "transport": "cdp",
        "dataset": cfg["dataset_id"],
        "sealed_count": len(receipts),
        "receipts": receipts,
    }


def run_export_job(
    job: dict[str, Any],
    *,
    dry_run: bool = False,
    max_periods: int | None = None,
    run_date: str | None = None,
) -> dict[str, Any]:
    """Execute a validated export job (or return the plan when ``dry_run=True``)."""
    cfg = validate_job_config(job)
    plan = build_execution_items(cfg, run_date=run_date)
    pending = [item for item in plan["periods"] if item["status"] == "pending"]
    if max_periods is not None:
        pending = pending[: max(0, max_periods)]

    if dry_run or not pending:
        return {
            "status": "dry_run" if dry_run else "nothing_pending",
            "transport": cfg["transport"],
            "dataset": cfg["dataset_id"],
            "skipped_count": plan["skipped_count"],
            "pending_count": len(pending),
            "pace_ms": cfg["pace_ms"],
            "items": pending,
        }

    if cfg["backend"] == "qliksense":
        raise NotImplementedError(
            "Qlik Sense automated browser export uses QIX ExportData via an authenticated "
            "WebSocket session; use qlik_portal.qliksense_export_data_request() with your adapter."
        )

    if cfg["transport"] == "cdp":
        return _run_cdp_job(cfg, pending, run_date=run_date)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is required for live browser execution. Install with "
            "'pip install playwright' or run with --dry-run."
        ) from exc

    download_dir = Path(cfg["download_dir"])
    download_dir.mkdir(parents=True, exist_ok=True)
    receipts: list[dict[str, Any]] = []
    steps = cfg["steps"]
    timeout_ms = int(cfg["timeout_ms"])
    settle_ms = int(cfg["settle_ms"])
    profile_dir = str(cfg["browser_profile_dir"] or download_dir / "_browser_profile")

    with sync_playwright() as pw:
        context = pw.chromium.launch_persistent_context(
            user_data_dir=profile_dir,
            channel=cfg["browser_channel"],
            headless=bool(cfg["headless"]),
            accept_downloads=True,
            downloads_path=str(download_dir),
        )
        try:
            page = context.pages[0] if context.pages else context.new_page()
            shell_url = str(cfg["auth"].get("shell_url") or cfg["source_url"])
            page.goto(shell_url, wait_until="domcontentloaded", timeout=timeout_ms)
            _fail_closed_login(page, cfg["auth"], timeout_ms)

            page.goto(cfg["source_url"], wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_timeout(settle_ms)
            _fail_closed_login(page, cfg["auth"], timeout_ms)

            for pre_click in steps.get("pre_clicks") or []:
                text = pre_click.get("text")
                selector = pre_click.get("selector")
                wait_ms = int(pre_click.get("wait_ms", settle_ms))
                if text:
                    page.get_by_text(str(text), exact=False).first.click(timeout=timeout_ms)
                elif selector:
                    page.locator(str(selector)).first.click(timeout=timeout_ms)
                page.wait_for_timeout(wait_ms)

            filter_label = steps.get("filter_button_text")
            search_sel = str(steps.get("filter_search_selector") or ".QvSearchIcon, [title*='Search']")

            for item in pending:
                period = str(item["period"])
                search_value = str(item.get("qlik_search") or "")
                if filter_label and search_value:
                    page.get_by_text(str(filter_label), exact=True).first.click(timeout=timeout_ms)
                    page.wait_for_timeout(800)
                    page.locator(search_sel).first.click(timeout=timeout_ms)
                    page.wait_for_timeout(400)
                    page.keyboard.press("Control+a")
                    page.keyboard.type(search_value)
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(settle_ms)

                download = _click_qlikview_export(page, steps, timeout_ms)
                raw_dest = download_dir / f"{cfg['dataset_id']}_{period}_{int(time.time())}.xlsx"
                download.save_as(str(raw_dest))

                receipt = qlik_portal.seal_export_file(
                    raw_dest,
                    cfg["sealed_dir"],
                    cfg["dataset_id"],
                    period,
                    receipt_log=cfg["receipt_log"],
                    run_date=run_date,
                )
                receipts.append(receipt)
        finally:
            context.close()

    return {
        "status": "completed",
        "dataset": cfg["dataset_id"],
        "sealed_count": len(receipts),
        "receipts": receipts,
    }


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    usage = "Usage: qlik_export_runner.py --job <job.json> [--dry-run] [--max-periods N] [--date YYYY-MM-DD]"
    if "--job" not in args:
        print(usage, file=sys.stderr)
        return 1
    try:
        idx = args.index("--job")
        job_path = Path(args[idx + 1])
        job = json.loads(job_path.read_text(encoding="utf-8"))
        max_periods: int | None = None
        if "--max-periods" in args:
            max_periods = int(args[args.index("--max-periods") + 1])
        run_date: str | None = None
        if "--date" in args:
            run_date = args[args.index("--date") + 1]
        result = run_export_job(
            job,
            dry_run="--dry-run" in args,
            max_periods=max_periods,
            run_date=run_date,
        )
    except (IndexError, ValueError, RuntimeError, FileNotFoundError, NotImplementedError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
