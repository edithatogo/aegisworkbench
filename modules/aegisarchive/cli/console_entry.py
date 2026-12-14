"""Run the installed Archive console using the caller's Python and Node."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True


def console_root():
    parent = Path(__file__).resolve().parent.parent
    packaged = parent / 'aegisarchive_console'
    return packaged if (packaged / 'optional/browser_capture/archive_console.js').is_file() else parent


def main():
    node = shutil.which('node')
    if not node:
        print('AegisArchive console requires Node 24 or later on PATH.', file=sys.stderr)
        return 127
    try:
        probe = subprocess.run([node, '--version'], capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        print('Could not run the selected Node executable.', file=sys.stderr)
        return 127
    version = re.fullmatch(r'v(\d+)\.\d+\.\d+(?:[-+].*)?', probe.stdout.strip())
    if probe.returncode or not version or int(version.group(1)) < 24:
        print('AegisArchive console requires Node 24 or later on PATH.', file=sys.stderr)
        return 1
    adapter = console_root() / 'optional/browser_capture/archive_console.js'
    if not adapter.is_file():
        print('AegisArchive console assets are missing from this installation.', file=sys.stderr)
        return 1
    arguments = sys.argv[1:]
    if not any(arg == '--python' or arg.startswith('--python=') for arg in arguments):
        arguments = ['--python', sys.executable, *arguments]
    command = [node, str(adapter), *arguments]
    if os.name != 'nt':
        os.execv(node, command)
    return subprocess.call(command)


if __name__ == '__main__':
    raise SystemExit(main())
