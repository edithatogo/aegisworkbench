#!/usr/bin/env python3
# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Assemble or check an offline, pinned-Python Workbench candidate package."""
import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import sys
import tarfile
import tempfile
import zipfile
import zlib

ROOT=Path(__file__).resolve().parents[1]


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


source_builder=load('aegis_source_builder',ROOT/'scripts/build_bundle.py')
archive_packaging=load('aegis_archive_packaging',ROOT/'modules/aegisarchive/portable/packaging.py')
native=load('aegis_native_pins',ROOT/'modules/aegisarchive/portable/native_platform_probe.py')
MAX_EXPANDED=2*1024**3
RUNTIME_SCOPE='core_python_only_optional_models_node_and_providers_not_included'


def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def runtime_spec(target):
    choices={'macos-arm64':('Darwin','arm64'),'macos-x86_64':('Darwin','x86_64'),
             'linux-arm64':('Linux','aarch64'),'linux-x86_64':('Linux','x86_64')}
    if target=='windows-amd64':
        pin=json.loads((ROOT/'modules/aegisarchive/portable/windows-python.json').read_text())
        if pin['version']!=native.VERSION or pin['architecture']!='amd64':raise ValueError('runtime_pin_version_mismatch')
        return {'target':target,'version':pin['version'],'source_url':pin['url'],'source_sha256':pin['sha256'],
                'format':'windows-embed-zip','entrypoint':'python.exe'}
    if target not in choices:raise ValueError('unsupported_runtime_target')
    platform,sha=native.ASSETS[choices[target]]
    url=(f'https://github.com/astral-sh/python-build-standalone/releases/download/{native.RELEASE}/'
         f'cpython-{native.VERSION}%2B{native.RELEASE}-{platform}-install_only.tar.gz')
    return {'target':target,'version':native.VERSION,'source_url':url,'source_sha256':sha,
            'format':'python-build-standalone-tar','entrypoint':'bin/python3'}


def licence_pins():
    tree=ast.parse((ROOT/'modules/aegisarchive/portable/provision_native.py').read_text())
    found=[]
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='PYTHON_LICENSES' for x in node.targets):
            found.append(ast.literal_eval(node.value))
    if len(found)!=1 or not isinstance(found[0],dict) or not found[0]:raise ValueError('python_licence_pins_unavailable')
    return found[0]


def licence_source_base():
    tree=ast.parse((ROOT/'modules/aegisarchive/portable/provision_native.py').read_text())
    values=[ast.literal_eval(node.value) for node in tree.body if isinstance(node,ast.Assign) and
            any(isinstance(x,ast.Name) and x.id=='PYTHON_LICENSE_BASE' for x in node.targets)]
    if len(values)!=1 or not isinstance(values[0],str) or not values[0].startswith('https://'):
        raise ValueError('python_licence_source_unavailable')
    return values[0]


def native_target(system=None,machine=None):
    choices={('Darwin','arm64'):'macos-arm64',('Darwin','x86_64'):'macos-x86_64',
             ('Linux','aarch64'):'linux-arm64',('Linux','x86_64'):'linux-x86_64',
             ('Windows','AMD64'):'windows-amd64'}
    try:return choices[(platform.system() if system is None else system,platform.machine() if machine is None else machine)]
    except KeyError:raise ValueError('unsupported_native_platform') from None


def extract_standalone_python(archive,destination,*,linux):
    """Apply the existing tar data filter, then materialize only confined file links."""
    destination=Path(destination)
    if destination.exists() or destination.is_symlink():raise ValueError('runtime_destination_exists')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.runtime-unpack-',dir=destination.parent) as directory:
        temp=Path(directory);seen=set();selected=[];size=0
        with tarfile.open(archive,'r:gz') as bundle:
            for member in bundle:
                name=member.name.rstrip('/')
                if linux and (name=='python/share/terminfo' or name.startswith('python/share/terminfo/')):continue
                relative=archive_packaging.safe_path(name)
                if not relative.parts or relative.parts[0]!='python':raise ValueError('runtime_archive_root_invalid')
                key=relative.as_posix().casefold()
                if key in seen:raise ValueError('runtime_archive_path_collision')
                seen.add(key)
                if not (member.isfile() or member.isdir() or member.issym() or member.islnk()):
                    raise ValueError('runtime_archive_special_file')
                size+=member.size
                if member.size<0 or size>MAX_EXPANDED:raise ValueError('runtime_archive_size_limit')
                selected.append(member)
            bundle.extractall(temp,members=selected,filter='data')
        source=temp/'python'
        if not source.is_dir() or source.is_symlink():raise ValueError('runtime_archive_root_invalid')
        for path in source.rglob('*'):
            if path.is_symlink():
                resolved=path.resolve(strict=True)
                if not resolved.is_relative_to(source.resolve()) or not resolved.is_file():
                    raise ValueError('runtime_link_not_a_confined_file')
                path.unlink();shutil.copy2(resolved,path)
        shutil.copytree(source,destination,symlinks=False)
    if linux:
        (destination/'PRUNED.txt').write_text('Optional share/terminfo omitted because case-distinct aliases are not cross-platform portable.\n')


def extract_windows_python(archive,destination):
    destination=Path(destination)
    if destination.exists() or destination.is_symlink():raise ValueError('runtime_destination_exists')
    destination.mkdir(parents=True)
    archive_packaging.extract(archive,destination)


def package_files(root):
    # Archive excludes its writable data directory. Workbench keeps data external.
    if (Path(root)/'data').exists():raise ValueError('portable_inventory_mismatch')
    # File identity is portable across Windows and POSIX extraction, where mode
    # bits are not necessarily preserved. Native launcher execution is tested separately.
    return {name:{'sha256':record['sha256'],'size':record['size']}
            for name,record in archive_packaging.files(Path(root)).items()}


def _inventory(root,expected):
    root=Path(root).absolute();manifest_path=root/'manifest.json'
    if (root.is_symlink() or not root.is_dir() or manifest_path.is_symlink() or not manifest_path.is_file()
            or any(path.is_symlink() for path in root.parents)):
        raise ValueError('portable_manifest_unavailable')
    raw=source_builder.workbench.checked_file(manifest_path,limit=16*1024*1024)
    actual=hashlib.sha256(raw).hexdigest()
    if expected is not None and actual!=expected:raise ValueError('portable_manifest_digest_mismatch')
    manifest=source_builder.workbench.evidence_json(raw)
    if not isinstance(manifest,dict) or type(manifest.get('schema_version')) is not int or manifest['schema_version']!=1 or not isinstance(manifest.get('files'),dict):
        raise ValueError('invalid_portable_manifest')
    if (any(not isinstance(row,dict) or type(row.get('size')) is not int for row in manifest['files'].values())
            or package_files(root)!=manifest['files']):
        raise ValueError('portable_inventory_mismatch')
    return manifest,{'ok':True,'manifest_sha256':actual,'files':len(manifest['files']),
                     'authentication':'manifest_hash_is_not_a_publisher_signature'}


def check_inventory(root,expected=None):
    return _inventory(root,expected)[1]


def verify_package(root,expected=None):
    root=Path(root).absolute();manifest,result=_inventory(root,expected)
    if manifest.get('format')!='aegis-workbench-portable/1' or manifest.get('runtime')!=runtime_spec(manifest.get('target')):
        raise ValueError('portable_runtime_pin_mismatch')
    pin=manifest['runtime'];files=manifest['files']
    licence='LICENSE.txt' if pin['format']=='windows-embed-zip' else 'lib/python3.15/LICENSE.txt'
    required={'runtime/python/'+pin['entrypoint'],'runtime/python/'+licence,'aegis.sh','aegis.cmd',
              'application/workbench.py','application/LICENSE','application/NOTICE',
              'application/scripts/portable_bundle.py','application/release-manifest.json'}
    if any(files.get(name,{}).get('size',0)<=0 for name in required):
        raise ValueError('portable_payload_missing')
    if any(files.get('runtime/python/licenses/'+name,{}).get('sha256')!=sha for name,sha in licence_pins().items()):
        raise ValueError('python_licence_digest_mismatch')
    tools=manifest.get('builder')
    if (manifest.get('release_state')!='not_asserted_by_builder' or manifest.get('runtime_scope')!=RUNTIME_SCOPE or
            not isinstance(tools,dict) or any(not isinstance(tools.get(k),str) or not tools[k]
                                             for k in ('python','zlib','system','machine'))):
        raise ValueError('portable_metadata_mismatch')
    app=root/'application'
    verification=source_builder.workbench.verify(export_root=app)
    if not verification['ok'] or verification['revisions']!=manifest['revisions']:
        raise ValueError('portable_application_integrity_failed')
    metadata=source_builder.workbench.evidence_json((app/'release-metadata.json').read_bytes())
    if metadata['build_python']!=tools['python'] or metadata['build_zlib']!=tools['zlib']:
        raise ValueError('portable_metadata_mismatch')
    return {**result,'target':manifest['target'],'version':manifest['runtime']['version'],
            'revisions':manifest['revisions'],'native_qualification':'not_established_by_inventory'}


def deterministic_zip(source,target):
    source=Path(source).resolve();target=Path(target).absolute()
    if target.resolve().is_relative_to(source) or target.resolve().is_relative_to(ROOT) or any(p.is_symlink() for p in (target,*target.parents)):
        raise ValueError('archive_destination_must_be_external')
    paths=sorted(path for path in source.rglob('*') if path.is_file())
    if any(path.is_symlink() for path in source.rglob('*')):raise ValueError('unsupported_archive_member')
    with target.open('xb') as raw,zipfile.ZipFile(raw,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for path in paths:
            item=zipfile.ZipInfo(path.relative_to(source).as_posix(),date_time=(1980,1,1,0,0,0))
            item.create_system=3;item.external_attr=(stat.S_IFREG|0o644)<<16;item.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(item,path.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)


def create_launchers(root):
    posix=('#!/bin/sh\nset -eu\n'
           'root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)\n'
           'python="$root/runtime/python/bin/python3"\n'
           'if [ "${1-}" = "--verify-package" ]; then\n'
           '  shift\n'
           '  if [ "$#" -ne 0 ] && { [ "$#" -ne 2 ] || [ "$1" != "--expect-manifest" ]; }; then exit 2; fi\n'
           '  exec "$python" -I -B "$root/application/scripts/portable_bundle.py" verify --package "$root" "$@"\n'
           'fi\n'
           'if [ "$#" -eq 0 ]; then set -- doctor; fi\n'
           'exec "$python" -I -B "$root/application/workbench.py" "$@"\n')
    (root/'aegis.sh').write_text(posix);(root/'aegis.sh').chmod(0o755)
    windows=('@echo off\r\nsetlocal\r\nset "P=%~dp0runtime\\python\\python.exe"\r\n'
             'if not "%~1"=="--verify-package" goto run\r\n'
             'if "%~2"=="" goto verify\r\n'
             'if not "%~2"=="--expect-manifest" goto usage\r\n'
             'if "%~3"=="" goto usage\r\nif not "%~4"=="" goto usage\r\n'
             '"%P%" -I -B "%~dp0application\\scripts\\portable_bundle.py" verify --package "%~dp0." --expect-manifest "%~3"\r\nexit /b %errorlevel%\r\n'
             ':verify\r\n"%P%" -I -B "%~dp0application\\scripts\\portable_bundle.py" verify --package "%~dp0."\r\nexit /b %errorlevel%\r\n'
             ':usage\r\necho Usage: aegis.cmd --verify-package [--expect-manifest SHA256] 1>&2\r\nexit /b 2\r\n'
             ':run\r\nif "%~1"=="" goto doctor\r\n'
             '"%P%" -I -B "%~dp0application\\workbench.py" %*\r\nexit /b %errorlevel%\r\n'
             ':doctor\r\n"%P%" -I -B "%~dp0application\\workbench.py" doctor\r\nexit /b %errorlevel%\r\n')
    (root/'aegis.cmd').write_bytes(windows.encode('utf-8'))


def build_package(target,archive,licences,destination,output=None):
    if sys.version_info[:2]!=(3,15) or sys.version_info[:3]<(3,15,3):raise ValueError('python_3_15_3_required')
    pin=runtime_spec(target);archive=Path(archive).absolute();destination=Path(destination).absolute()
    if not archive.is_file() or any(part.is_symlink() for part in (archive,*archive.parents)):
        raise ValueError('runtime_archive_digest_mismatch')
    if (destination.exists() or destination.is_symlink() or destination.resolve().is_relative_to(ROOT) or
            any(part.is_symlink() for part in destination.parents)):
        raise ValueError('choose_new_portable_destination')
    if not destination.parent.is_dir():raise ValueError('portable_parent_missing')
    if output is not None:
        output=Path(output).absolute()
        if (output.exists() or output.is_symlink() or output.resolve().is_relative_to(destination) or
                output.resolve().is_relative_to(ROOT) or any(part.is_symlink() for part in output.parents)):
            raise ValueError('choose_new_portable_archive')
    with tempfile.TemporaryDirectory(prefix='.workbench-package-',dir=destination.parent) as directory:
        staged=Path(directory)/'runtime-input'
        shutil.copyfile(archive,staged)
        if digest(staged)!=pin['source_sha256']:raise ValueError('runtime_archive_digest_mismatch')
        if licences is None:raise ValueError('pinned_python_licences_required')
        licences=Path(licences).absolute()
        package=Path(directory)/'package';package.mkdir();app=package/'application'
        source_builder.build_source(app)
        runtime=package/'runtime'/'python'
        if pin['format']=='windows-embed-zip':extract_windows_python(staged,runtime)
        else:extract_standalone_python(staged,runtime,linux=target.startswith('linux-'))
        (runtime/'licenses').mkdir()
        for name,sha in licence_pins().items():
            content=source_builder.workbench.checked_file(licences/name,limit=1024*1024)
            if hashlib.sha256(content).hexdigest()!=sha:raise ValueError('python_licence_digest_mismatch')
            (runtime/'licenses'/name).write_bytes(content)
        create_launchers(package)
        app_manifest=json.loads((app/'release-manifest.json').read_text())
        manifest={'schema_version':1,'format':'aegis-workbench-portable/1','target':target,'runtime':pin,
                  'revisions':app_manifest['revisions'],'release_state':'not_asserted_by_builder',
                  'builder':{'python':platform.python_version(),'zlib':zlib.ZLIB_RUNTIME_VERSION,
                             'system':platform.system(),'machine':platform.machine()},
                  'runtime_scope':RUNTIME_SCOPE,
                  'files':package_files(package)}
        (package/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
        verification=verify_package(package)
        # Reserve the final name atomically; an interrupted copy lacks a complete inventory.
        destination.mkdir(mode=0o700)
        marker=destination/'PACKAGE_INCOMPLETE';marker.write_text('Package assembly has not finished.\n')
        for item in sorted(package.iterdir(),key=lambda p:p.name=='manifest.json'):
            os.rename(item,destination/item.name)
        marker.unlink()
    result={**verification,'destination':str(destination)}
    if output:
        if target.startswith('windows-'):deterministic_zip(destination,output)
        else:source_builder.deterministic_archive(destination,output)
        result.update(archive=str(output),archive_sha256=digest(output))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);commands=parser.add_subparsers(dest='command',required=True)
    build=commands.add_parser('build');build.add_argument('--target',required=True);build.add_argument('--python-archive',required=True)
    build.add_argument('--licences');build.add_argument('--destination',required=True);build.add_argument('--archive')
    check=commands.add_parser('verify');check.add_argument('--package',required=True);check.add_argument('--expect-manifest')
    args=parser.parse_args()
    result=(build_package(args.target,args.python_archive,args.licences,args.destination,args.archive) if args.command=='build'
            else verify_package(args.package,args.expect_manifest))
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
