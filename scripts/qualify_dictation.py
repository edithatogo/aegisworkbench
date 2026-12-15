#!/usr/bin/env python3
# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Exercise a real portable Dictate archive with one pinned public recording."""
import argparse
from contextlib import nullcontext
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bundle = load('dictation_qualification_bundle', 'scripts/dictation_bundle.py')
core = load('dictation_qualification_core', 'scripts/qualify_portable.py')
inputs = load('dictation_qualification_inputs', 'scripts/fetch_portable_inputs.py')
FIXTURE = {
    'url': 'https://raw.githubusercontent.com/handy-computer/transcribe.cpp/fcdf11ce393741db1bf7a84c9d3b6d74c6684866/samples/jfk.wav',
    'sha256': '59dfb9a4acb36fe2a2affc14bacbee2920ff435cb13cc314a08c13f66ba7860e',
    'bytes': 352078,
}
REFERENCE_PHRASE = 'ask not what your country can do for you'
BROWSER_ACCEPTANCE_SCOPE = 'public_or_synthetic_browser_workflow_not_actual_microphone_or_domain_accuracy'


def check_transcript(document, fixture_sha256, model_sha256):
    """Accept source-bound raw ASR only; a matching phrase alone is insufficient."""
    result = document['transcription']
    if (result.get('agentic') is not False or result.get('review_required') is not True
            or result.get('purpose') != 'documentation-transcription'
            or result.get('source', {}).get('sha256') != fixture_sha256
            or result.get('engine', {}).get('model_sha256') != model_sha256
            or document.get('document', {}).get('reviewed') is not False
            or document['document'].get('text') != result.get('raw_text')
            or not isinstance(result.get('raw_text'), str)
            or REFERENCE_PHRASE not in result['raw_text'].lower()):
        raise ValueError('unverified_transcription_fixture')
    segments = result.get('segments')
    if not isinstance(segments, list) or not segments:
        raise ValueError('reference_timestamps_missing')
    for segment in segments:
        start, end = segment.get('start'), segment.get('end')
        if (type(start) not in (float, int) or type(end) not in (float, int)
                or not 0 <= start <= end <= result['source']['duration_seconds'] + 0.5):
            raise ValueError('reference_timestamps_invalid')
    return len(segments)


def run(command, environment, stage, *, timeout=600, parse=True):
    result = subprocess.run(command, env=environment, capture_output=True, text=True,
                            timeout=timeout, check=False)
    if result.returncode:
        raise RuntimeError(stage + '_failed_exit_' + str(result.returncode))
    return json.loads(result.stdout) if parse else result.stdout


def observe_browser(command, environment, output, *, launch_probe=False):
    arguments = [*command, '--receipt', str(output)]
    if launch_probe:
        arguments.append('--launch-probe')
    process = subprocess.run(arguments, env=environment, capture_output=True, text=True,
                             timeout=120 if launch_probe else 900, check=False)
    observation = json.loads(output.read_text(encoding='utf-8')) if output.is_file() else {}
    return process.returncode, observation


def browser_binding_matches(observation, manifest_sha256, scope):
    return (isinstance(observation, dict) and observation.get('browser_sandbox') is True
            and observation.get('fixture_sha256') == FIXTURE['sha256']
            and observation.get('manifest_sha256') == manifest_sha256
            and observation.get('acceptance_scope') == scope)


def qualify(archive, archive_sha256, manifest_sha256, output, *, audio=None,
            browser_channel='chrome', node=None):
    archive, output = Path(archive).resolve(strict=True), Path(output).absolute()
    if (output.exists() or output.is_symlink() or not output.parent.is_dir()
            or output.resolve().is_relative_to(ROOT)
            or any(parent.is_symlink() for parent in output.parents)):
        raise ValueError('choose_new_external_receipt')
    if bundle.portable.digest(archive) != archive_sha256:
        raise ValueError('dictation_archive_digest_mismatch')
    node = node or shutil.which('node')
    if not node:
        raise ValueError('development_node_required')
    receipt = {'schema_version': 1, 'status': 'failed', 'checks': {},
               'archive_sha256': archive_sha256, 'manifest_sha256': manifest_sha256,
               'fixture': FIXTURE, 'host': {'system': platform.system(), 'machine': platform.machine()},
               'scope': 'hosted_public_fixture_software_only', 'domain_accuracy': 'not_evaluated',
               'physical_microphone': 'not_evaluated', 'managed_device_policy': 'not_evaluated',
               'network_isolation': 'not_established_by_browser_request_filter'}
    stage = 'extract'
    try:
        with tempfile.TemporaryDirectory(prefix='dictation qualification ', dir=output.parent) as temporary:
            scratch = Path(temporary).resolve()
            package = scratch / 'relocated package with spaces'
            package.mkdir()
            bundle.portable.archive_packaging.extract(archive, package)
            before = bundle.verify_package(package, manifest_sha256)
            if before['target'] != bundle.portable.native_target():
                raise ValueError('native_dictation_target_required')
            receipt.update(target=before['target'], source_revision=before['source_revision'],
                           engine_revision=before['engine_revision'], model=before['model'])
            receipt['checks']['archive_extraction_and_relocation'] = True
            stage = 'fixture'
            fixture = scratch / 'public-reference.wav'
            if audio:
                selected = Path(audio).resolve(strict=True)
                if selected.stat().st_size != FIXTURE['bytes'] or bundle.portable.digest(selected) != FIXTURE['sha256']:
                    raise ValueError('only_pinned_public_fixture_accepted')
                shutil.copyfile(selected, fixture)
            else:
                inputs.fetch(FIXTURE['url'], FIXTURE['sha256'], fixture)
            if fixture.stat().st_size != FIXTURE['bytes']:
                raise ValueError('fixture_size_mismatch')
            home, temp = scratch / 'home', scratch / 'temp'
            home.mkdir(); temp.mkdir()
            env = {'PATH': os.defpath, 'HOME': str(home), 'USERPROFILE': str(home),
                   'TMP': str(temp), 'TEMP': str(temp), 'TMPDIR': str(temp), 'PYTHONDONTWRITEBYTECODE': '1'}
            if os.name == 'nt':
                system = os.environ['SystemRoot']
                env.update(SystemRoot=system, WINDIR=system,
                           COMSPEC=os.environ.get('COMSPEC', str(Path(system) / 'System32/cmd.exe')),
                           PATH=str(Path(system) / 'System32') + ';' + system)
                python = package / 'runtime/python/python.exe'
                launcher = package / 'START_WINDOWS.cmd'

                def launch(*args):
                    return core.windows_command(env['COMSPEC'], launcher, *args)
            else:
                python = package / 'runtime/python/bin/python3'
                launcher = package / ('START_MAC.command' if sys.platform == 'darwin' else 'START_LINUX.sh')

                def launch(*args):
                    return [str(launcher), *map(str, args)]
            stage = 'bundled_runtime'
            runtime = run([python, '-I', '-B', '-c',
                           "import json,platform,sys;print(json.dumps({'python':platform.python_version(),'executable':sys.executable}))"],
                          env, stage)
            if (Path(runtime['executable']).resolve() != python.resolve()
                    or runtime['python'] != bundle.portable.runtime_spec(before['target'])['version']):
                raise ValueError('bundled_runtime_identity_mismatch')
            receipt['python_version'] = runtime['python']
            receipt['checks']['bundled_runtime'] = True
            stage = 'launcher_transcription'
            transcript = scratch / 'unreviewed.json'
            started = time.monotonic()
            cli = run(launch('transcribe', fixture, '--output', transcript), env, stage)
            receipt['transcription_seconds'] = round(time.monotonic() - started, 3)
            if cli.get('review_required') is not True:
                raise ValueError('cli_review_state_missing')
            speech = package / bundle.SPEECH_MANIFEST
            manifest = json.loads(speech.read_text(encoding='utf-8'))
            receipt['model_sha256'] = manifest['assets']['transcription_model']['sha256']
            receipt['asset_manifest_sha256'] = bundle.portable.digest(speech)
            receipt['timed_segments'] = check_transcript(json.loads(transcript.read_text(encoding='utf-8')),
                                                        FIXTURE['sha256'], receipt['model_sha256'])
            if os.name != 'nt' and stat.S_IMODE(transcript.stat().st_mode) != 0o600:
                raise ValueError('private_export_mode_failed')
            receipt['export_permissions'] = 'windows_acl_not_evaluated' if os.name == 'nt' else '0600'
            receipt['checks']['native_launcher_source_bound_unreviewed_transcription'] = True
            command = [node, str(ROOT / 'scripts/dictation_browser_acceptance.cjs'),
                       '--manifest', str(speech), '--expect-manifest', receipt['asset_manifest_sha256'],
                       '--audio', str(fixture), '--expect-text', REFERENCE_PHRASE,
                       '--python', str(python), '--entrypoint', str(package / 'application/dictate.py'),
                       '--channel', browser_channel]
            browser_environment = dict(os.environ, TMP=str(temp), TEMP=str(temp), TMPDIR=str(temp),
                                       PYTHONDONTWRITEBYTECODE='1')
            linux = sys.platform.startswith('linux')
            if linux:
                # Preserve the original long-path launch observation before the
                # full workflow. A probe does not execute the application or ASR.
                stage = 'browser_launch_probe'
                probe_code, probe = observe_browser(command, browser_environment,
                    scratch / 'browser-launch-probe.json', launch_probe=True)
                receipt['browser_launch_probe'] = probe
                receipt['browser_launch_probe_exit_code'] = probe_code
                receipt['browser_launch_probe_temp_path_bytes'] = len(os.fsencode(temp))
                if (not browser_binding_matches(probe, receipt['asset_manifest_sha256'], 'browser_launch_only')
                        or probe.get('status') not in ('passed', 'failed')
                        or (probe['status'] == 'passed') != (probe_code == 0)):
                    raise ValueError('browser_probe_receipt_unverified')
            stage = 'browser'
            directory = tempfile.TemporaryDirectory(prefix='ad-', dir='/tmp') if linux else nullcontext(str(temp))
            with directory as selected:
                browser_temp = Path(selected).resolve()
                if linux and stat.S_IMODE(browser_temp.stat().st_mode) != 0o700:
                    raise ValueError('private_browser_temp_mode_failed')
                receipt['browser_temp_path_bytes'] = len(os.fsencode(browser_temp))
                receipt['browser_temp_strategy'] = 'private_short_tmp' if linux else 'qualification_scratch'
                browser_environment.update(TMP=str(browser_temp), TEMP=str(browser_temp), TMPDIR=str(browser_temp))
                browser_code, browser = observe_browser(command, browser_environment, scratch / 'browser-receipt.json')
                # Preserve fixed diagnostics before cleanup, including on failure.
                receipt['browser'] = browser
                receipt['browser_exit_code'] = browser_code
                if (browser_code or not browser_binding_matches(browser, receipt['asset_manifest_sha256'], BROWSER_ACCEPTANCE_SCOPE)
                        or browser.get('status') != 'passed'):
                    raise ValueError('browser_receipt_unverified')
                receipt['checks']['rendered_browser_import_review_export_and_synthetic_capture'] = True
                stage = 'browser_temporary_cleanup'
            if linux:
                receipt['checks']['private_browser_temporary_directory_removed'] = True
            stage = 'post_run_inventory'
            after = bundle.verify_package(package, manifest_sha256)
            if after['manifest_sha256'] != before['manifest_sha256']:
                raise ValueError('dictation_inventory_changed')
            receipt['checks']['unchanged_inventory_after_execution'] = True
            stage = 'scratch_cleanup'
        receipt['status'] = 'passed'
    except Exception:
        receipt['status'] = 'failed'
        receipt['stage'] = stage
        raise
    finally:
        with output.open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--archive', required=True)
    parser.add_argument('--expect-archive', required=True)
    parser.add_argument('--expect-manifest', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--audio', help='Optional local copy of the exact pinned public fixture')
    parser.add_argument('--browser-channel', default='chrome', choices=('chrome', 'msedge'))
    parser.add_argument('--node')
    args = parser.parse_args()
    print(json.dumps(qualify(args.archive, args.expect_archive, args.expect_manifest, args.output,
                            audio=args.audio, browser_channel=args.browser_channel, node=args.node), indent=2))


if __name__ == '__main__':
    main()
