#!/usr/bin/env python3
# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Assemble the transcription-only profile from existing verified portable assets.

Preparation happens on the build machine. The delivered profile contains no
Workbench, agent, MCP, retrieval or text-generation entry point.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dictation_portable', ROOT / 'scripts/portable_bundle.py')
portable = importlib.util.module_from_spec(spec)
spec.loader.exec_module(portable)
transcribe_provider = portable.load('dictation_transcribe_provider',
    ROOT / 'modules/aegisarchive/portable/provision_transcribe.py')

APP_FILES = (
    'LICENSE', 'NOTICE', 'dictate.py',
    'modules/aegisarchive/LICENSE', 'modules/aegisarchive/NOTICE',
    'modules/aegisarchive/portable/__init__.py',
    'modules/aegisarchive/portable/local_assets.py',
    'modules/aegisarchive/portable/local_http.py',
    'modules/aegisarchive/portable/transcription.py',
    'modules/aegisarchive/portable/dictation_server.py',
    'modules/aegisarchive/portable/dictation_web/index.html',
    'modules/aegisarchive/portable/dictation_web/app.js',
)
FORMAT = 'aegis-dictate-portable/1'
SPEECH_MANIFEST = 'runtime/speech/manifest.json'
LICENSE_FILES = (
    'TRANSCRIBE-LICENSE', 'THIRD-PARTY-LICENSES.md', 'GGML-LICENSE',
    'MINIZ-LICENSE', 'SILERO-VAD-LICENSE', 'DR-WAV-LICENSE.txt',
    'TINYBLAS-LICENSE.txt', 'MODEL-LICENSE', 'MODEL-CARD.md',
)


def speech_manifest(path, expected, target):
    """Check the externally bound, complete ASR-only provider inventory."""
    path = Path(path).absolute()
    if (not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{64}', expected) or not path.is_file()
            or any(part.is_symlink() for part in (path, *path.parents))
            or path.stat().st_size > 1024 * 1024 or portable.digest(path) != expected):
        raise ValueError('dictation_asset_manifest_digest_mismatch')
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if (not isinstance(manifest, dict) or type(manifest.get('schema_version')) is not int
            or manifest['schema_version'] != 1 or manifest.get('profile') != 'transcribe-only'
            or manifest.get('target') != target):
        raise ValueError('dictation_asset_profile_mismatch')
    engine, model = manifest.get('engine'), manifest.get('model')
    if (not isinstance(engine, dict) or engine.get('name') != 'transcribe.cpp'
            or not isinstance(engine.get('revision'), str)
            or not re.fullmatch(r'[0-9a-f]{40}', engine['revision'])
            or not isinstance(engine.get('source'), dict)
            or not isinstance(engine['source'].get('url'), str) or not engine['source']['url'].startswith('https://')
            or not isinstance(engine['source'].get('sha256'), str)
            or not re.fullmatch(r'[0-9a-f]{64}', engine['source']['sha256'])
            or not isinstance(model, dict) or not isinstance(model.get('id'), str) or not model['id'].strip()
            or not isinstance(model.get('license'), str) or not model['license'].strip()
            or not isinstance(model.get('revision'), str) or not re.fullmatch(r'[0-9a-f]{40}', model['revision'])):
        raise ValueError('dictation_asset_provenance_missing')
    assets, files = manifest.get('assets'), manifest.get('files')
    if (not isinstance(assets, dict) or set(assets) != {'transcribe', 'transcription_model'}
            or not isinstance(files, dict) or not files):
        raise ValueError('dictation_requires_only_asr_assets')
    executable = 'transcribe/bin/transcribe-cli' + ('.exe' if target == 'windows-amd64' else '')
    model_path = assets['transcription_model'].get('path', '') if isinstance(assets['transcription_model'], dict) else ''
    if (not isinstance(assets['transcribe'], dict) or assets['transcribe'].get('path') != executable
            or not isinstance(model_path, str) or not model_path.startswith('transcribe/models/')
            or not model_path.endswith('.gguf')):
        raise ValueError('dictation_asset_path_mismatch')
    provenance = manifest.get('provenance', {})
    if not isinstance(provenance, dict):
        raise ValueError('dictation_asset_provenance_missing')
    cpu_profile = provenance.get('cpu_profile', 'conservative')
    native = {'transcribe/bin/' + name for name in transcribe_provider.native_filenames(target, cpu_profile)}
    if provenance.get('source_patches', []) != transcribe_provider.source_patch_records(cpu_profile):
        raise ValueError('dictation_native_source_patch_mismatch')
    if not native.issubset(files):
        raise ValueError('dictation_native_inventory_missing')
    allowed = {*native, model_path}
    for name, asset in assets.items():
        record = files.get(asset.get('path'))
        if not isinstance(record, dict) or record.get('sha256') != asset.get('sha256'):
            raise ValueError('dictation_asset_inventory_mismatch:' + name)
    for name in files:
        relative = portable.archive_packaging.safe_path(name)
        if relative.as_posix() != name:
            raise ValueError('dictation_asset_path_not_canonical')
        if name in allowed:
            continue
        if (relative.parent.as_posix() != 'transcribe/licenses'
                or relative.suffix.lower() not in ('', '.txt', '.md')):
            raise ValueError('dictation_extra_payload_forbidden')
    if any('transcribe/licenses/' + name not in files for name in LICENSE_FILES):
        raise ValueError('dictation_asset_notices_missing')
    local = portable.load('dictation_local_assets', ROOT / 'modules/aegisarchive/portable/local_assets.py')
    local.verify_inventory(path.parent, files, excluded=(path.name,))
    return manifest


def launcher(target, speech_sha256):
    if target == 'windows-amd64':
        text = ('@echo off\r\nsetlocal\r\n'
                'set "DICTATE_PYTHON=%~dp0runtime\\python\\python.exe"\r\n'
                'if "%~1"=="" goto serve\r\n'
                '"%DICTATE_PYTHON%" -I -B "%~dp0application\\dictate.py" '
                '--manifest "%~dp0runtime\\speech\\manifest.json" '
                '--expect-manifest ' + speech_sha256 + ' %*\r\nexit /b %errorlevel%\r\n'
                ':serve\r\n"%DICTATE_PYTHON%" -I -B "%~dp0application\\dictate.py" '
                '--manifest "%~dp0runtime\\speech\\manifest.json" '
                '--expect-manifest ' + speech_sha256 + ' serve\r\nexit /b %errorlevel%\r\n')
        return 'START_WINDOWS.cmd', text.encode('utf-8')
    text = ('#!/bin/sh\nset -eu\n'
            'dictate_root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)\n'
            'if [ "$#" -eq 0 ]; then set -- serve; fi\n'
            'exec "$dictate_root/runtime/python/bin/python3" -I -B '
            '"$dictate_root/application/dictate.py" '
            '--manifest "$dictate_root/runtime/speech/manifest.json" '
            '--expect-manifest ' + speech_sha256 + ' "$@"\n')
    return ('START_MAC.command' if target.startswith('macos-') else 'START_LINUX.sh'), text.encode('utf-8')


def verify_package(root, expected=None):
    root = Path(root).absolute()
    result = portable.check_inventory(root, expected)
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    target = manifest.get('target')
    if (manifest.get('format') != FORMAT or manifest.get('profile') != 'transcribe-only' or not isinstance(target, str)
            or manifest.get('runtime') != portable.runtime_spec(target)):
        raise ValueError('dictation_package_profile_mismatch')
    speech = manifest.get('speech')
    if not isinstance(speech, dict) or speech.get('manifest') != SPEECH_MANIFEST:
        raise ValueError('dictation_package_speech_manifest_missing')
    provider = speech_manifest(root / SPEECH_MANIFEST, speech.get('manifest_sha256'), target)
    app_names = {name.removeprefix('application/') for name in manifest['files'] if name.startswith('application/')}
    if app_names != set(APP_FILES):
        raise ValueError('dictation_application_allowlist_mismatch')
    name, contents = launcher(target, speech['manifest_sha256'])
    if not (root / name).is_file() or (root / name).read_bytes() != contents:
        raise ValueError('dictation_launcher_mismatch')
    for filename in manifest['files']:
        if filename != name and not filename.startswith(('application/', 'runtime/python/', 'runtime/speech/')):
            raise ValueError('dictation_extra_package_payload')
    revisions = manifest.get('revisions', {})
    if (not isinstance(revisions, dict) or not isinstance(revisions.get('workbench'), str)
            or not re.fullmatch(r'[0-9a-f]{40}', revisions['workbench'])):
        raise ValueError('dictation_source_revision_missing')
    return {**result, 'target': target, 'profile': 'transcribe-only', 'source_revision': revisions['workbench'],
            'engine_revision': provider['engine']['revision'], 'model': provider['model']['id'],
            'cpu_profile': provider.get('provenance', {}).get('cpu_profile', 'conservative'),
            'native_qualification': 'not_established_by_inventory', 'domain_accuracy': 'not_evaluated'}


def build_package(target, python_archive, licences, assets, expected_assets, destination, output=None):
    if sys.version_info[:2] != (3, 15) or sys.version_info[:3] < (3, 15, 3):
        raise ValueError('python_3_15_3_required')
    destination = Path(destination).absolute()
    if (destination.exists() or destination.is_symlink() or destination.resolve().is_relative_to(ROOT)
            or any(part.is_symlink() for part in destination.parents) or not destination.parent.is_dir()):
        raise ValueError('choose_new_dictation_destination')
    if output is not None:
        output = Path(output).absolute()
        if (output.exists() or output.is_symlink() or output.resolve().is_relative_to(destination)
                or output.resolve().is_relative_to(ROOT) or any(part.is_symlink() for part in output.parents)):
            raise ValueError('choose_new_dictation_archive')
    provider = speech_manifest(assets, expected_assets, target)
    assets = Path(assets).absolute()
    with tempfile.TemporaryDirectory(prefix='.dictation-package-', dir=destination.parent) as directory:
        stage = Path(directory)
        # Reuse the existing clean-source, pinned-runtime and licence gates in full.
        portable.build_package(target, python_archive, licences, stage / 'workbench')
        base = stage / 'workbench'
        baseline = json.loads((base / 'manifest.json').read_text(encoding='utf-8'))
        package = stage / 'dictate'
        package.mkdir()
        for name in APP_FILES:
            source = base / 'application' / name
            if not source.is_file() or source.is_symlink():
                raise ValueError('dictation_source_not_committed:' + name)
            target_path = package / 'application' / name
            target_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target_path)
        os.rename(base / 'runtime', package / 'runtime')
        speech = package / 'runtime' / 'speech'
        for name in provider['files']:
            path = speech / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(assets.parent / name, path)
            path.chmod(0o755 if name == provider['assets']['transcribe']['path'] else 0o644)
        shutil.copyfile(assets, speech / 'manifest.json')
        name, content = launcher(target, expected_assets)
        (package / name).write_bytes(content)
        (package / name).chmod(0o755)
        manifest = {
            'schema_version': 1, 'format': FORMAT, 'profile': 'transcribe-only', 'target': target,
            'runtime': baseline['runtime'], 'revisions': baseline['revisions'],
            'release_state': 'not_asserted_by_builder', 'publisher_signature': 'not_supplied',
            'qualification': {'native': 'not_established_by_inventory', 'domain_accuracy': 'not_evaluated'},
            'speech': {'manifest': SPEECH_MANIFEST, 'manifest_sha256': expected_assets},
            'files': portable.package_files(package),
        }
        (package / 'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        verified = verify_package(package)
        destination.mkdir(mode=0o700)
        marker = destination / 'PACKAGE_INCOMPLETE'
        marker.write_text('Package assembly has not finished.\n', encoding='utf-8')
        for item in sorted(package.iterdir(), key=lambda p: p.name == 'manifest.json'):
            os.rename(item, destination / item.name)
        marker.unlink()
    result = {**verified, 'destination': str(destination)}
    if output:
        if target.startswith('windows-'):
            portable.deterministic_zip(destination, output)
        else:
            portable.source_builder.deterministic_archive(destination, output)
        result.update(archive=str(output), archive_sha256=portable.digest(output))
    return result


def verify_candidate(archive, expected, revision):
    """Inspect a retained Windows pair offline, without invoking the packaged code."""
    if not re.fullmatch(r'[0-9a-f]{64}', expected) or not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('candidate_identity_required')
    temp = Path(tempfile.gettempdir()).resolve()
    if temp.is_relative_to(ROOT.resolve()):
        raise ValueError('external_temporary_directory_required')
    with tempfile.TemporaryDirectory(dir=temp) as scratch:
        # Check the exact copy we extract, even if the download is being replaced.
        staged = Path(scratch) / 'candidate.zip'
        shutil.copyfile(archive, staged)
        if portable.digest(staged) != expected or not zipfile.is_zipfile(staged):
            raise ValueError('candidate_archive_digest_mismatch')
        root = Path(scratch) / 'delivery'
        portable.archive_packaging.extract(staged, root)
        return _check_delivery(root, revision)


def _check_delivery(root, revision):
    def read(name):
        return portable.source_builder.workbench.evidence_json((root / name).read_bytes())

    info = read('candidate.json')
    profile = info.get('cpu_profile')
    names = {'dictate-windows.zip', 'workbench-windows.zip', 'dictate-manifest.json',
             'workbench-manifest.json', 'speech-manifest.json', 'qualification.json',
             'workbench-qualification.json', 'source-binding.json', 'reproducibility.json',
             'READ-ME-FIRST.txt'}
    if profile == 'windows-dispatch':
        names.add('cpu-comparison.json')
    files = info.get('files')
    if (type(info.get('schema_version')) is not int or info['schema_version'] != 1 or info.get('status') != 'software_candidate'
            or info.get('source_revision') != revision or profile not in ('conservative', 'windows-dispatch')
            or info.get('g2') != 'open' or info.get('release_qualified') is not False
            or info.get('physical_microphone') != 'not_tested' or info.get('managed_device_policy') != 'not_tested'
            or info.get('domain_accuracy') != 'not_evaluated' or info.get('publisher_signature') != 'not_supplied'):
        raise ValueError('candidate_scope_mismatch')
    if (not isinstance(files, dict) or set(files) != names
            or {f.name for f in root.iterdir()} != names | {'candidate.json'}):
        raise ValueError('candidate_inventory_mismatch')
    hashes = {}
    for name in names:
        path = root / name
        if not path.is_file() or path.is_symlink():
            raise ValueError('candidate_regular_file_required')
        hashes[name] = portable.digest(path)
        if files[name] != {'sha256': hashes[name], 'bytes': path.stat().st_size}:
            raise ValueError('candidate_file_mismatch')

    binding, builds = read('source-binding.json'), read('reproducibility.json')
    speech = hashes['speech-manifest.json']
    recipe = read('speech-manifest.json')['provenance']
    if (binding.get('application_revision') != revision or binding.get('retain_windows_candidate') is not True
            or any(not info.get(k) or binding.get(k) != info[k]
                   for k in ('run_id', 'run_attempt', 'trigger_revision', 'model', 'cpu_profile'))
            or recipe.get('cpu_profile') != profile or recipe.get('model_preset') != info['model']
            or info.get('shared_speech_manifest_sha256') != speech):
        raise ValueError('candidate_binding_mismatch')
    standalone, paired = read('qualification.json'), read('workbench-qualification.json')
    manifest = hashes['dictate-manifest.json']
    core = paired['core_qualification']
    if (core.get('revisions') != read('workbench-manifest.json')['revisions']
            or core.get('artifact_sha256') != hashes['workbench-windows.zip']
            or core.get('manifest_sha256') != hashes['workbench-manifest.json']
            or any(r.get('status') != 'passed' or r.get('source_revision') != revision
            or r.get('target') != 'windows-amd64' or r.get('asset_manifest_sha256') != speech
            or r.get('cpu_profile') != profile for r in (standalone, paired))
            or standalone.get('manifest_sha256') != manifest
            or standalone.get('archive_sha256') != hashes['dictate-windows.zip']
            or standalone['native_binary_dependencies'].get('declared_import_names_accounted') is not True
            or paired.get('dictation_manifest_sha256') != manifest
            or paired.get('workbench_manifest_sha256') != hashes['workbench-manifest.json']
            or paired.get('workbench_archive_sha256') != hashes['workbench-windows.zip']
            or paired['checks'].get('workbench_launcher_shared_assets_unreviewed_transcription') is not True
            or builds.get('identical') is not True
            or any(builds[k].get('archive_sha256') != hashes['dictate-windows.zip']
                   or builds[k].get('manifest_sha256') != manifest for k in ('first', 'second'))):
        raise ValueError('candidate_qualification_mismatch')
    if profile == 'windows-dispatch':
        comparison = read('cpu-comparison.json')
        attempts = comparison['attempts']
        if (comparison.get('status') != 'passed' or comparison.get('source_revision') != revision
                or comparison.get('candidate_manifest_sha256') != speech
                or comparison.get('package_manifest_sha256') != manifest
                or comparison.get('order') != ['conservative', 'windows-dispatch']
                or [a['cpu_profile'] for a in attempts] != comparison['order']
                or any(a.get('status') != 'passed' or a.get('reviewed') is not False for a in attempts)
                or attempts[1].get('manifest_sha256') != speech
                or comparison.get('unchanged_inventories') is not True):
            raise ValueError('candidate_comparison_mismatch')

    for kind in ('dictate', 'workbench'):
        folder = root.parent / kind
        portable.archive_packaging.extract(root / (kind + '-windows.zip'), folder)
        verifier = verify_package if kind == 'dictate' else portable.verify_package
        result = verifier(folder, hashes[kind + '-manifest.json'])
        if (result['target'] != 'windows-amd64' or read(kind + '-manifest.json')['revisions']['workbench'] != revision
                or (kind == 'dictate' and portable.digest(folder / SPEECH_MANIFEST) != speech)):
            raise ValueError('candidate_package_mismatch')
    return {'ok': True, 'scope': 'offline_inventory_only', 'source_revision': revision,
            'run_id': info['run_id'], 'run_attempt': info['run_attempt'], 'cpu_profile': profile,
            'shared_speech_manifest_sha256': speech, 'release_qualified': False, 'g2': 'open'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    build = commands.add_parser('build')
    build.add_argument('--target', required=True)
    build.add_argument('--python-archive', required=True)
    build.add_argument('--licences', required=True)
    build.add_argument('--assets', required=True, help='Reviewed transcribe-assets.json from the provisioner')
    build.add_argument('--expect-assets', required=True, help='Independently recorded SHA-256 of that manifest')
    build.add_argument('--destination', required=True)
    build.add_argument('--archive')
    check = commands.add_parser('verify')
    check.add_argument('--package', required=True)
    check.add_argument('--expect-manifest')
    candidate = commands.add_parser('verify-candidate', help='Verify a retained Windows evaluation ZIP offline')
    candidate.add_argument('--archive', required=True)
    candidate.add_argument('--expect-archive', required=True, help='Independently recorded workflow artifact SHA-256')
    candidate.add_argument('--expect-revision', required=True, help='Full application revision')
    args = parser.parse_args()
    if args.command == 'verify-candidate':
        try:
            print(json.dumps(verify_candidate(args.archive, args.expect_archive, args.expect_revision), indent=2))
        except (KeyError, TypeError, AttributeError, ValueError, OSError, zipfile.BadZipFile) as error:
            parser.error('candidate verification failed (' + type(error).__name__ + ')')
        return
    result = (build_package(args.target, args.python_archive, args.licences, args.assets, args.expect_assets,
                            args.destination, args.archive) if args.command == 'build'
              else verify_package(args.package, args.expect_manifest))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
