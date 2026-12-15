#!/bin/bash
# Use the same CPython archive as portable/native_platform_probe.py.
set -euo pipefail
curl -fsSL --proto '=https' --max-time 180 -o /tmp/python.tar.gz \
  https://github.com/astral-sh/python-build-standalone/releases/download/20261211/cpython-3.15.3%2B20261211-x86_64-unknown-linux-gnu-install_only.tar.gz
echo '26f40486b03841eb86fe056e5e8d264b6f54d9ce7f6159dd50f81e37b5a7684d  /tmp/python.tar.gz' | sha256sum -c -
tar -xzf /tmp/python.tar.gz -C /opt
rm /tmp/python.tar.gz
/opt/python/bin/python3 -I -m venv .venv
.venv/bin/python -I -c 'import sys; sys.exit(sys.version_info[:3] != (3, 15, 3))'
.venv/bin/python -I -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r .clusterfuzzlite/requirements.txt
# Match the upstream builder's libFuzzer and the candidate tested by Fuzz smoke.
unset CFLAGS CXXFLAGS
archives=(/usr/local/lib/clang/*/lib/x86_64-unknown-linux-gnu/libclang_rt.fuzzer_no_main.a)
test "${#archives[@]}" = 1 && test -f "${archives[0]}" || exit 1
LIBFUZZER_LIB="${archives[0]}" .venv/bin/python -I -m pip install --no-cache-dir \
  --no-build-isolation --require-hashes --no-deps -r tests/requirements-fuzz.txt
.venv/bin/python -I -m pip check
