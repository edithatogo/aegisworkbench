#!/usr/bin/env python3
# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Fetch separately pinned portable inputs into a new external directory."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('portable_builder',ROOT/'scripts/portable_bundle.py')
builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)


def fetch(url,expected,destination):
    temporary=destination.with_name(destination.name+'.part')
    request=urllib.request.Request(url,headers={'User-Agent':'AegisWorkbench-portable-inputs/1'})
    total=0;hasher=hashlib.sha256()
    with urllib.request.urlopen(request,timeout=180) as response,temporary.open('xb') as output:
        while chunk:=response.read(1024*1024):
            total+=len(chunk)
            if total>builder.MAX_EXPANDED:raise ValueError('portable_download_size_limit')
            hasher.update(chunk);output.write(chunk)
    if hasher.hexdigest()!=expected:raise ValueError('portable_download_digest_mismatch')
    temporary.rename(destination)
    return {'sha256':expected,'bytes':total}


def main():
    if sys.version_info[:2]!=(3,15) or sys.version_info[:3]<(3,15,3):raise ValueError('python_3_15_3_required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target',default='native');parser.add_argument('--destination',required=True,type=Path)
    args=parser.parse_args();target=builder.native_target() if args.target=='native' else args.target
    pin=builder.runtime_spec(target);destination=args.destination.absolute()
    if (destination.exists() or destination.is_symlink() or destination.resolve().is_relative_to(ROOT) or
            any(part.is_symlink() for part in destination.parents)):
        raise ValueError('choose_new_input_directory_outside_source')
    destination.mkdir(mode=0o700,parents=False)
    suffix='.zip' if target.startswith('windows-') else '.tar.gz'
    archive=destination/('python'+suffix);records={'python':fetch(pin['source_url'],pin['source_sha256'],archive)}
    licences=destination/'licenses';licences.mkdir()
    base=builder.licence_source_base()
    for name,sha in sorted(builder.licence_pins().items()):
        records[name]=fetch(base+name,sha,licences/name)
    print(json.dumps({'target':target,'python_archive':str(archive),'licences':str(licences),
                      'records':records,'publisher_signature':'not_supplied'},indent=2))


if __name__=='__main__':main()
