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

import qlik_portal

_REQUIRED_TOP_KEYS = {"dataset_id", "backend", "source_url", "sealed_dir", "receipt_log"}
_ALLOWED_BACKENDS = {"qlikview", "qliksense"}


def validate_job_config(job: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize a generic export job configuration dict."""
    missing = sorted(k for k in _REQUIRED_TOP_KEYS if not job.get(k))
    if missing:
        raise ValueError(f"Job config missing required field(s): {', '.join(missing)}")

    backend = str(job["backend"]).strip().lower()
    if backend not in _ALLOWED_BACKENDS:
        raise ValueError(f"Unsupported backend {backend!r}; expected one of {sorted(_ALLOWED_BACKENDS)}")

    normalized = dict(job)
    normalized["backend"] = backend
    normalized.setdefault("download_dir", "downloads")
    normalized.setdefault("browser_profile_dir", None)
    normalized.setdefault("browser_channel", "msedge")
    normalized.setdefault("headless", False)
    normalized.setdefault("timeout_ms", 120_000)
    normalized.setdefault("settle_ms", 4_000)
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
            "dataset": cfg["dataset_id"],
            "skipped_count": plan["skipped_count"],
            "pending_count": len(pending),
            "items": pending,
        }

    if cfg["backend"] == "qliksense":
        raise NotImplementedError(
            "Qlik Sense automated browser export uses QIX ExportData via an authenticated "
            "WebSocket session; use qlik_portal.qliksense_export_data_request() with your adapter."
        )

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
