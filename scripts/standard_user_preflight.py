"""Read-only standard-user readiness preflight, not native sandbox qualification."""
import argparse
import csv
import ctypes
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
ADMIN_SID = 'S-1-5-32-544'
MEDIUM_SID = 'S-1-16-8192'


def token_from_whoami(groups, user, elevated):
    """Use exact SID fields; an unelevated administrator is not a standard user."""
    try:
        group_rows = list(csv.reader(io.StringIO(groups), strict=True))
        user_rows = list(csv.reader(io.StringIO(user), strict=True))
        valid = (bool(group_rows) and all(len(row) == 4 for row in group_rows)
                 and len(user_rows) == 1 and len(user_rows[0]) == 2)
        sid_pattern = r'S-\d+(?:-\d+)+'
        valid = valid and all(re.fullmatch(sid_pattern, row[2]) for row in group_rows)
        identity = user_rows[0][1] if valid else None
        valid = valid and bool(re.fullmatch(sid_pattern, identity or ''))
    except csv.Error:
        valid, identity = False, None
    sids = {row[2] for row in group_rows} if valid else set()
    admin = ADMIN_SID in sids if valid else None
    medium = MEDIUM_SID in sids if valid else None
    established = valid and admin is False and medium is True and elevated is False
    return {'identity_sid': identity if valid else None, 'admin_membership': admin,
            'medium_integrity': medium, 'elevated_admin': elevated,
            'windows_standard_user': 'candidate_non_admin' if established else 'not_established'}


def observe_token():
    report = {'platform': platform.system(), 'platform_release': platform.release(),
              'architecture': platform.machine(), 'python': platform.python_version()}
    if os.name != 'nt':
        return {**report, 'windows_standard_user': 'not_run_non_windows'}
    whoami = Path(os.environ['SystemRoot']) / 'System32/whoami.exe'
    outputs = []
    for option in ('/groups', '/user'):
        result = subprocess.run([whoami, option, '/fo', 'csv', '/nh'], capture_output=True,
                                timeout=15, check=False, encoding='utf-8', errors='replace')
        outputs.append(result.stdout if result.returncode == 0 else '')
    # /groups retains membership in Administrators for a filtered admin token.
    elevated = bool(ctypes.windll.shell32.IsUserAnAdmin())
    return {**report, **token_from_whoami(*outputs, elevated)}


def readiness_report(*, token_only=False):
    report = {**observe_token(), 'native_execution_qualified': False,
              'sandbox_qualified': False, 'ui_qualified': False, 'model_bundle_qualified': False}
    if not token_only:
        spec = importlib.util.spec_from_file_location('wb', ROOT / 'workbench.py')
        workbench = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(workbench)
        report['application'] = workbench.verify()
        report['tools'] = {name: bool(shutil.which(name)) for name in (
            'git', 'uv', 'codex', 'llama-cli', 'llama-server', 'chromium',
            'r4pm', 'mailweft', 'dapane', 'kairo-ecs-cli')}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--token-only', action='store_true',
                        help='Inspect the current token without importing or qualifying Workbench')
    args = parser.parse_args()
    report = readiness_report(token_only=args.token_only)
    print(json.dumps(report, indent=2))
    return 0 if args.token_only or report['application']['ok'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
