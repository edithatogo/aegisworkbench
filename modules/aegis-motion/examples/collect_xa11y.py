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
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

MAX_EVENTS = 10000
HEX64 = re.compile(r"^[0-9a-f]{64}$")
TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,159}$")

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


def verify_provider_binary(executable: Path, expected_sha256: str) -> Path:
    """Require an operator-selected executable path with a matching SHA-256."""
    if not HEX64.fullmatch((expected_sha256 or "").lower()):
        raise ValueError("expect_provider_sha256_must_be_64_hex_chars")
    if executable.is_symlink() or not executable.is_file():
        raise ValueError("provider_executable_must_be_regular_file")
    actual = hashlib.sha256(executable.read_bytes()).hexdigest()
    if actual != expected_sha256.lower():
        raise ValueError("provider_executable_sha256_mismatch")
    return executable.resolve(strict=True)


def write_exclusive(output: Path, content: str) -> None:
    """Atomically create output without overwriting or truncating an existing file."""
    output.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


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
    if app is None:
        raise xa11y.SelectorNotMatchedError("No active foreground application found")
    name = (app.name or "unknown").strip()
    cap = app.capture(max_depth=4)
    roles = [getattr(node, "role", "") for node in (cap.nodes or [])]
    return name, roles


def self_test() -> None:
    ev = build_event(1, "2026-12-23T10:00:00Z", "2026-12-23T10:00:05Z", "operator", "session-1", "Safari",
                     ["window", "button", "button", "dialog", "secret_text"])
    assert ev["kind"] == "observation" and ev["state"] == "focus"
    assert ev["label"] == "Safari (roles:button=2,dialog=1,window=1)"
    assert "secret_text" not in ev["label"]

    doc = {"schema_version": "aegis-motion/1", "snapshot_at": "2026-12-23T10:00:05Z", "events": [ev]}
    tmp_base = "/private/tmp" if Path("/private/tmp").is_dir() else None
    with tempfile.TemporaryDirectory(dir=tmp_base) as td:
        out_path = Path(td) / "exclusive.json"
        write_exclusive(out_path, "{}\n")
        try:
            write_exclusive(out_path, '{"overwrite": true}\n')
            raise AssertionError("write_exclusive allowed overwrite")
        except FileExistsError:
            pass
        assert out_path.read_text(encoding="utf-8") == "{}\n"
        fake_bin = Path(td) / "provider"
        fake_bin.write_bytes(b"binary")
        good_sha = hashlib.sha256(b"binary").hexdigest()
        verify_provider_binary(fake_bin, good_sha)
        try:
            verify_provider_binary(fake_bin, "0" * 64)
            raise AssertionError("verify_provider_binary accepted wrong hash")
        except ValueError:
            pass
        motion_py = Path(__file__).resolve().parents[1] / "motion.py"
        if motion_py.is_file():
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
    p.add_argument("--provider-exec", type=Path, help="Operator-selected provider executable path")
    p.add_argument("--expect-provider-sha256", help="Expected SHA-256 hex digest of --provider-exec")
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
    if not TOKEN.fullmatch(args.actor) or not TOKEN.fullmatch(args.case):
        p.error("--actor and --case must match [A-Za-z0-9][A-Za-z0-9._:-]{0,159}")
    if args.interval < 1 or args.duration < 1:
        p.error("--interval and --duration must be positive integers")
    if math.ceil(args.duration / args.interval) > MAX_EVENTS:
        p.error(f"requested session exceeds Motion's {MAX_EVENTS} event limit")
    if not args.provider_exec or not args.expect_provider_sha256:
        p.error("--provider-exec and --expect-provider-sha256 are required for native collection")
    try:
        verify_provider_binary(args.provider_exec, args.expect_provider_sha256)
    except ValueError as exc:
        print(f"Error: provider verification failed ({exc})", file=sys.stderr)
        return 1
    if args.output.exists():
        print(f"Error: refusing to overwrite existing file: {args.output}", file=sys.stderr)
        return 1

    events: list[dict] = []
    end_ts = time.monotonic() + args.duration
    idx = 1
    while time.monotonic() < end_ts and len(events) < MAX_EVENTS:
        at = utc_now()
        try:
            app_name, roles = sample_foreground()
        except Exception as exc:
            print(f"Error: xa11y capture failed ({type(exc).__name__}: {exc})", file=sys.stderr)
            return 2
        remaining = end_ts - time.monotonic()
        if remaining > 0:
            time.sleep(min(args.interval, remaining))
        until = utc_now()
        if until == at:
            continue
        events.append(build_event(idx, at, until, args.actor, args.case, app_name, roles))
        idx += 1

    snapshot_at = events[-1]["until"] if events else utc_now()
    doc = {"schema_version": "aegis-motion/1", "snapshot_at": snapshot_at, "events": events}
    try:
        write_exclusive(args.output, json.dumps(doc, indent=2) + "\n")
    except FileExistsError:
        print(f"Error: refusing to overwrite existing file: {args.output}", file=sys.stderr)
        return 1
    print(f"Wrote {len(events)} observation(s) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
