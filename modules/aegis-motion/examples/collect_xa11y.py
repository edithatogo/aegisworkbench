#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["xa11y"]
# ///
"""Optional external read-only xa11y collector emitting aegis-motion/1 JSON.

Keeps Motion's stdlib core dependency-free. Strips all element names, values,
and typed text by default; records only allowlisted UI role counts per focus
interval (e.g. button, dialog, tab, text_field, window).
"""

import argparse
import datetime as dt
import json
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ALLOWED_ROLES = frozenset({
    "window", "dialog", "sheet", "alert", "tab", "button", "text_field", "table", "menu",
})


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def summarize_roles(roles: list[str]) -> str:
    counts = Counter(r.lower() for r in roles if r and r.lower() in ALLOWED_ROLES)
    if not counts:
        return "roles:none"
    return "roles:" + ",".join(f"{k}={v}" for k, v in sorted(counts.items()))


def build_event(idx: int, at: str, until: str, actor: str, case: str, app_name: str, roles: list[str]) -> dict:
    label = f"{app_name} ({summarize_roles(roles)})" if app_name else summarize_roles(roles)
    return {
        "id": f"xa11y-{idx}",
        "at": at,
        "until": until,
        "kind": "observation",
        "state": "focus",
        "actor": actor,
        "case": case,
        "label": label,
        "source": "xa11y-roles-only",
    }


def sample_foreground() -> tuple[str, list[str]]:
    import xa11y

    app = None
    try:
        app = xa11y.App.foreground()
    except xa11y.XA11yError:
        pass
    if app is None:
        apps = xa11y.App.list()
        app = next((a for a in apps if callable(getattr(a, "is_foreground", None)) and a.is_foreground()), None)
        if app is None:
            app = next((a for a in apps if getattr(a, "is_foreground", False) is True), None)
        if app is None and apps:
            app = apps[0]
    if app is None:
        raise xa11y.SelectorNotMatchedError("No active application found")
    name = (app.name or "unknown").strip()
    try:
        cap = app.capture(max_depth=4)
        roles = [getattr(node, "role", "") for node in (cap.nodes or [])]
    except xa11y.XA11yError:
        roles = []
    return name, roles


def self_test() -> None:
    ev = build_event(1, "2026-12-23T10:00:00Z", "2026-12-23T10:00:05Z", "operator", "session-1", "Safari",
                     ["window", "button", "button", "dialog", "secret_text"])
    assert ev["kind"] == "observation" and ev["state"] == "focus"
    assert ev["label"] == "Safari (roles:button=2,dialog=1,window=1)"
    assert "secret_text" not in ev["label"]

    doc = {"schema_version": "aegis-motion/1", "snapshot_at": "2026-12-23T10:00:05Z", "events": [ev]}
    motion_py = Path(__file__).resolve().parents[1] / "motion.py"
    if motion_py.is_file():
        tmp_base = "/private/tmp" if Path("/private/tmp").is_dir() else None
        with tempfile.TemporaryDirectory(dir=tmp_base) as td:
            in_path = Path(td) / "obs.json"
            in_path.write_text(json.dumps(doc), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(motion_py), "analyse", str(in_path),
                 "--data-root", str(Path(td) / "data"), "--run-id", "selftest"],
                capture_output=True, text=True,
            )
            assert proc.returncode == 0, f"motion.py analyse failed: {proc.stderr or proc.stdout}"
    print("self-test passed")


def main() -> int:
    p = argparse.ArgumentParser(description="Emit read-only, roles-only aegis-motion/1 JSON via xa11y.")
    p.add_argument("--output", type=Path, help="Output JSON path")
    p.add_argument("--actor", default="operator", help="Actor identifier (default: operator)")
    p.add_argument("--case", default="session-1", help="Case identifier (default: session-1)")
    p.add_argument("--interval", type=int, default=5, help="Sample interval in seconds (default: 5)")
    p.add_argument("--duration", type=int, default=30, help="Total capture duration in seconds (default: 30)")
    p.add_argument("--self-test", action="store_true", help="Validate output schema against motion.py and exit")
    args = p.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.output:
        p.error("--output is required")
    if args.output.exists():
        print(f"Error: refusing to overwrite existing file: {args.output}", file=sys.stderr)
        return 1

    events: list[dict] = []
    end_ts = time.monotonic() + max(args.interval, args.duration)
    idx = 1
    while time.monotonic() < end_ts:
        at = utc_now()
        try:
            app_name, roles = sample_foreground()
        except Exception as exc:
            print(f"Error: xa11y capture failed ({type(exc).__name__}: {exc})", file=sys.stderr)
            return 2
        time.sleep(args.interval)
        until = utc_now()
        if until == at:
            continue
        events.append(build_event(idx, at, until, args.actor, args.case, app_name, roles))
        idx += 1

    snapshot_at = events[-1]["until"] if events else utc_now()
    doc = {"schema_version": "aegis-motion/1", "snapshot_at": snapshot_at, "events": events}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(events)} observation(s) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
