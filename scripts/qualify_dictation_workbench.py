#!/usr/bin/env python3
# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Qualify Workbench dictation using a paired standalone package's speech assets."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('paired_dictation', ROOT / 'scripts/qualify_dictation.py')
standalone = importlib.util.module_from_spec(spec)
spec.loader.exec_module(standalone)
core = standalone.core
builder = core.builder


def check_pair(workbench, dictate, runtime, revision):
    if (workbench.get('revisions', {}).get('workbench') != revision
            or dictate.get('source_revision') != revision):
        raise ValueError('paired_source_revision_mismatch')
    if (workbench.get('target') != dictate.get('target')
            or workbench.get('target') != builder.native_target()):
        raise ValueError('paired_native_target_mismatch')
    if runtime != builder.runtime_spec(workbench['target']) or runtime['version'] != workbench.get('version'):
        raise ValueError('paired_runtime_pin_mismatch')


def check_dispatch(document, manifest, manifest_sha256):
    count = standalone.check_transcript(document, standalone.FIXTURE['sha256'],
                                       manifest['assets']['transcription_model']['sha256'])
    result = document['transcription']
    expected = {'name': 'transcribe.cpp', 'revision': manifest['engine']['revision'],
                'manifest_sha256': manifest_sha256,
                'model_sha256': manifest['assets']['transcription_model']['sha256'],
                'executable_sha256': manifest['assets']['transcribe']['sha256'],
                'model': manifest['model']}
    if (result.get('engine') != expected
            or result.get('options') != {'language': 'en', 'timestamps': 'auto', 'threads': 2}):
        raise ValueError('workbench_transcription_identity_mismatch')
    return count


def qualify(workbench_archive, archive_sha256, workbench_sha256, dictation_package,
            dictation_sha256, revision, output, *, audio=None):
    """Use existing package/core checks and one actual, fixed-fixture dispatch."""
    if sys.version_info[:2] != (3, 15) or sys.version_info[:3] < (3, 15, 3):
        raise ValueError('python_3_15_3_required')
    archive, dictate, output = map(lambda value: Path(value).absolute(),
                                   (workbench_archive, dictation_package, output))
    if (output.exists() or output.is_symlink() or not output.parent.is_dir()
            or any(path.is_symlink() for path in output.parents)
            or output.resolve().is_relative_to(ROOT) or output.resolve().is_relative_to(dictate)
            or output.resolve() == archive.resolve()):
        raise ValueError('choose_new_external_receipt')
    if (not re.fullmatch(r'[0-9a-f]{40}', revision or '')
            or any(not re.fullmatch(r'[0-9a-f]{64}', value or '')
                   for value in (archive_sha256, workbench_sha256, dictation_sha256))):
        raise ValueError('expected_source_and_package_digests_required')
    receipt = {'schema_version': 1, 'status': 'running', 'source_revision': revision,
               'scope': 'paired_workbench_cli_and_existing_fictional_core_software_only',
               'workbench_archive_sha256': archive_sha256,
               'workbench_manifest_sha256': workbench_sha256,
               'dictation_manifest_sha256': dictation_sha256,
               'fixture': standalone.FIXTURE, 'checks': {},
               'settings': {'language': 'en', 'timestamps': 'auto', 'threads': 2, 'timeout_seconds': 300},
               'physical_microphone': 'not_tested', 'managed_device_policy': 'not_tested',
               'domain_accuracy': 'not_evaluated', 'publisher_signature': 'not_supplied',
               'network_isolation': 'not_established_by_this_test', 'release_qualified': False}
    stage = 'input_inventory'
    try:
        if (not archive.is_file() or any(path.is_symlink() for path in (archive, *archive.parents))
                or any(path.is_symlink() for path in (dictate, *dictate.parents))):
            raise ValueError('paired_package_input_invalid')
        before_dictate = standalone.bundle.verify_package(dictate, dictation_sha256)
        dictate_manifest = json.loads((dictate / 'manifest.json').read_text(encoding='utf-8'))
        speech = dictate / standalone.bundle.SPEECH_MANIFEST
        manifest = json.loads(speech.read_text(encoding='utf-8'))
        speech_sha256 = builder.digest(speech)
        receipt.update(asset_manifest_sha256=speech_sha256, model=manifest['model']['id'],
                       model_sha256=manifest['assets']['transcription_model']['sha256'],
                       executable_sha256=manifest['assets']['transcribe']['sha256'],
                       engine_revision=manifest['engine']['revision'],
                       cpu_profile=manifest.get('provenance', {}).get('cpu_profile', 'conservative'),
                       source_patches=manifest.get('provenance', {}).get('source_patches', []))
        with tempfile.TemporaryDirectory(prefix='workbench dictation ', dir=output.parent) as directory:
            scratch = Path(directory).resolve()
            stage = 'archive_extraction'
            staged = scratch / 'candidate'
            shutil.copyfile(archive, staged)
            if builder.digest(staged) != archive_sha256:
                raise ValueError('workbench_archive_digest_mismatch')
            package = scratch / 'paired core with spaces'
            package.mkdir()
            builder.archive_packaging.extract(staged, package)
            before_core = builder.verify_package(package, workbench_sha256)
            check_pair(before_core, before_dictate, dictate_manifest['runtime'], revision)
            receipt['target'] = before_core['target']
            receipt['checks']['paired_source_target_runtime_and_inventories'] = True
            stage = 'existing_core_qualification'
            qualified = core.qualify(package, workbench_sha256, scratch / 'core.json', archive_sha256)
            receipt['core_qualification'] = {key: qualified[key] for key in (
                'target', 'python', 'runtime_sha256', 'manifest_sha256', 'artifact_sha256', 'revisions',
                'relocated_with_spaces', 'sqlite_fts5', 'launcher', 'archive_help', 'knowledge_fixture',
                'motion_fixture', 'forge_effect_and_nonreplay', 'package_inventory_after', 'scope')}
            receipt['checks']['existing_core_qualification_completed'] = True
            stage = 'public_fixture'
            fixture = scratch / 'public-reference.wav'
            if audio:
                selected = Path(audio).resolve(strict=True)
                if selected.stat().st_size != standalone.FIXTURE['bytes'] or builder.digest(selected) != standalone.FIXTURE['sha256']:
                    raise ValueError('only_pinned_public_fixture_accepted')
                shutil.copyfile(selected, fixture)
            else:
                standalone.inputs.fetch(standalone.FIXTURE['url'], standalone.FIXTURE['sha256'], fixture)
            if fixture.stat().st_size != standalone.FIXTURE['bytes'] or builder.digest(fixture) != standalone.FIXTURE['sha256']:
                raise ValueError('only_pinned_public_fixture_accepted')
            home, temp = scratch / 'home', scratch / 'temp'
            home.mkdir(); temp.mkdir()
            environment = {'PATH': os.defpath, 'HOME': str(home), 'USERPROFILE': str(home),
                           'TMP': str(temp), 'TEMP': str(temp), 'TMPDIR': str(temp), 'PYTHONDONTWRITEBYTECODE': '1'}
            arguments = ('dictate', '--manifest', speech, '--expect-manifest', speech_sha256,
                         '--threads', '2', '--timeout', '300', 'transcribe', fixture,
                         '--output', scratch / 'unreviewed.json', '--format', 'json')
            if os.name == 'nt':
                system = os.environ['SystemRoot']
                environment.update(SystemRoot=system, WINDIR=system,
                    COMSPEC=os.environ.get('COMSPEC', str(Path(system) / 'System32/cmd.exe')),
                    PATH=str(Path(system) / 'System32') + ';' + system)
                command = core.windows_command(environment['COMSPEC'], package / 'aegis.cmd', *arguments)
            else:
                command = [str(package / 'aegis.sh'), *map(str, arguments)]
            stage = 'workbench_dictation_dispatch'
            started = time.monotonic()
            cli = standalone.run(command, environment, stage)
            receipt['transcription_seconds'] = round(time.monotonic() - started, 3)
            if cli.get('review_required') is not True:
                raise ValueError('workbench_cli_review_state_missing')
            document = json.loads((scratch / 'unreviewed.json').read_text(encoding='utf-8'))
            receipt['timed_segments'] = check_dispatch(document, manifest, speech_sha256)
            receipt['checks']['workbench_launcher_shared_assets_unreviewed_transcription'] = True
            if list(temp.glob('aegis-dictation-*')):
                raise ValueError('workbench_dictation_temporary_directory_remains')
            receipt['checks']['dictation_temporary_directories_removed'] = True
            stage = 'post_execution_inventory'
            if (builder.verify_package(package, workbench_sha256) != before_core
                    or standalone.bundle.verify_package(dictate, dictation_sha256) != before_dictate
                    or builder.digest(archive) != archive_sha256):
                raise ValueError('paired_inventory_changed')
            receipt['checks']['unchanged_core_and_dictation_inventories'] = True
            stage = 'scratch_cleanup'
        receipt['checks']['qualification_scratch_removed'] = True
        receipt['status'] = 'passed'
    except Exception:
        receipt.update(status='failed', stage=stage)
        raise
    finally:
        with output.open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--workbench-archive', required=True)
    parser.add_argument('--expect-workbench-archive', required=True)
    parser.add_argument('--expect-workbench-manifest', required=True)
    parser.add_argument('--dictation-package', required=True)
    parser.add_argument('--expect-dictation-manifest', required=True)
    parser.add_argument('--expected-revision', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--audio', help='Optional local copy of the exact pinned public fixture')
    args = parser.parse_args()
    print(json.dumps(qualify(args.workbench_archive, args.expect_workbench_archive,
        args.expect_workbench_manifest, args.dictation_package, args.expect_dictation_manifest,
        args.expected_revision, args.output, audio=args.audio), indent=2))


if __name__ == '__main__':
    main()
