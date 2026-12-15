#!/usr/bin/env python3
# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Exercise a real portable Dictate archive with one pinned public recording."""
import argparse
from contextlib import nullcontext
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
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
STANDARD_USER_SCOPE = 'windows_standard_user_public_fixture_software_only'
WINDOWS_SYSTEM_IMPORTS = frozenset({'advapi32.dll', 'kernel32.dll'})
BROWSER_WORKFLOW_CHECKS = frozenset({
    'connected_without_token_in_address', 'browser_conversion_and_real_local_asr',
    'audio_segments_or_explicit_missing_timestamps',
    'formatting_failure_preserves_raw_without_recognition_retry',
    'review_reset_after_edit', 'text_and_provenance_json_export',
    'clear_removes_local_document_and_no_browser_storage',
    'fake_microphone_explicit_start_stop_and_wav_prepare',
    'prepared_wav_export_matches_transcribed_audio',
    'unreviewed_raw_result_export_preserves_source_and_ignores_edits',
    'synthetic_empty_result_export_preserves_review_gate',
})
# The exact one-line error contract emitted by portable.dictation_server.main.
# Unknown output is never copied into an exception or qualification receipt.
CLI_ERROR_CODES = frozenset({
    'audio_requires_16khz_mono_pcm16_wav', 'audio_duration_limit', 'truncated_audio',
    'audio_size_limit', 'audio_is_digital_silence', 'audio_changed_during_read',
    'transcription_timed_out', 'transcription_process_failed',
    'provider_reported_incomplete_transcript', 'invalid_provider_json',
    'unexpected_provider_result', 'invalid_provider_text', 'invalid_provider_segments',
    'invalid_provider_segment', 'invalid_provider_timestamps', 'invalid_provider_speaker',
    'invalid_provider_encoding', 'transcription_refused',
})


def safe_child_error_code(returncode, stdout, stderr):
    if returncode == 2 and stdout == '' and isinstance(stderr, str) and len(stderr) <= 256:
        match = re.fullmatch(r'Transcription failed: ([a-z0-9_]+)(?:\r?\n)?', stderr)
        if match and match[1] in CLI_ERROR_CODES:
            return match[1]
    return 'unclassified_child_failure'


class QualificationChildError(RuntimeError):
    """A failed child invocation with no retained output, command or paths."""

    def __init__(self, stage, exit_code, elapsed_seconds, child_error_code):
        self.exit_code = exit_code
        self.elapsed_seconds = elapsed_seconds
        self.child_error_code = (child_error_code if child_error_code in CLI_ERROR_CODES
                                 else 'unclassified_child_failure')
        safe_stage = stage if re.fullmatch(r'[a-z][a-z0-9_]{0,63}', stage) else 'qualification_child'
        super().__init__(safe_stage + '_failed_exit_' + str(exit_code))

    def observation(self):
        return {'exit_code': self.exit_code, 'elapsed_seconds': self.elapsed_seconds,
                'child_error_code': self.child_error_code}


def require_standard_user(observation, expected_sid):
    if (observation.get('platform') != 'Windows'
            or observation.get('windows_standard_user') != 'candidate_non_admin'
            or observation.get('identity_sid') != expected_sid
            or not re.fullmatch(r'S-\d+(?:-\d+)+', expected_sid or '')
            or observation.get('admin_membership') is not False
            or observation.get('elevated_admin') is not False
            or observation.get('medium_integrity') is not True):
        raise ValueError('windows_standard_user_token_not_established')


def summarize_windows_acls(observation, labels, expected_sid):
    """Inspect DACLs without presenting a descriptor snapshot as AccessCheck."""
    paths = observation.get('paths')
    if (observation.get('identity_sid') != expected_sid or not isinstance(paths, list)
            or len(paths) != len(labels) or {item.get('label') for item in paths} != set(labels)):
        raise ValueError('windows_acl_observation_unbound')
    principals = {expected_sid: 'current_user', 'S-1-5-18': 'SYSTEM',
                  'S-1-5-32-544': 'Administrators'}
    result = {'scope': 'tested_private_scratch_roots_and_cli_export', 'private_dacl': True,
              'targets': [], 'transient_audio_file_dacls': 'not_observed',
              'other_windows_locations': 'not_evaluated', 'effective_access_matrix': 'not_evaluated'}
    for item in paths:
        rules = item.get('rules')
        if (not isinstance(rules, list) or not rules or not isinstance(item.get('sddl'), str)
                or type(item.get('protected')) is not bool):
            raise ValueError('windows_acl_observation_incomplete')
        rows = []
        user_access = False
        private = item.get('owner_sid') in principals
        for rule in rules:
            if (rule.get('access') not in ('Allow', 'Deny') or type(rule.get('rights')) is not int
                    or type(rule.get('inherited')) is not bool or type(rule.get('inherit_only')) is not bool
                    or not isinstance(rule.get('sid'), str) or not re.fullmatch(r'S-\d+(?:-\d+)+', rule['sid'])):
                raise ValueError('windows_acl_rule_invalid')
            principal = principals.get(rule.get('sid'), 'other')
            # CPython's Windows 0700 descriptor uses OWNER RIGHTS, not a
            # direct user ACE. Bind this exact trustee to the observed owner;
            # Creator Owner and every other unknown trustee remain refused.
            if rule['sid'] == 'S-1-3-4' and item.get('owner_sid') == expected_sid:
                principal = 'owner_rights'
            if rule['access'] == 'Allow':
                private = private and principal != 'other'
                user_access |= principal in ('current_user', 'owner_rights') and not rule['inherit_only'] and rule['rights'] > 0
            rows.append({key: rule[key] for key in ('access', 'rights', 'inherited', 'inherit_only')} | {
                'principal': principal, 'trustee_sid': rule['sid']})
        private = private and user_access
        result['private_dacl'] = result['private_dacl'] and private
        result['targets'].append({'label': item['label'], 'owner': principals.get(item.get('owner_sid'), 'other'),
            'protected': item['protected'], 'private_dacl': private, 'rules': rows,
            'sddl_sha256': hashlib.sha256(item['sddl'].encode('utf-8')).hexdigest()})
    return result


def observe_windows_acls(targets, environment, expected_sid):
    # Fixed PowerShell; paths are data in JSON, never interpolated into script text.
    script = r"""
$ErrorActionPreference = 'Stop'
$request = $env:AEGIS_DICTATION_ACL_TARGETS | ConvertFrom-Json
$paths = @($request | ForEach-Object {
    $target = $_
    $acl = Get-Acl -LiteralPath $target.path
    $rules = @($acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]) | ForEach-Object {
        @{ sid=$_.IdentityReference.Value; access=$_.AccessControlType.ToString(); rights=[int]$_.FileSystemRights;
           inherited=[bool]$_.IsInherited; inherit_only=[bool]($_.PropagationFlags -band [Security.AccessControl.PropagationFlags]::InheritOnly) }
    })
    @{ label=$target.label; owner_sid=$acl.GetOwner([Security.Principal.SecurityIdentifier]).Value;
       protected=[bool]$acl.AreAccessRulesProtected; sddl=$acl.Sddl; rules=$rules }
})
@{identity_sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value; paths=$paths} | ConvertTo-Json -Depth 8 -Compress
"""
    powershell = Path(environment['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    env = dict(environment, AEGIS_DICTATION_ACL_TARGETS=json.dumps(
        [{'label': label, 'path': str(path)} for label, path in targets.items()]))
    observed = run([powershell, '-NoProfile', '-NonInteractive', '-Command', script],
                   env, 'windows_acl_observation', timeout=60)
    return summarize_windows_acls(observed, targets, expected_sid)


def declared_dll_imports(output):
    if 'Image has the following dependencies:' not in output:
        raise ValueError('dumpbin_dependency_header_missing')
    names = sorted({name.casefold() for name in re.findall(
        r'^[ \t]+([A-Za-z0-9_+.\-]+\.dll)[ \t]*\r?$', output, re.MULTILINE | re.IGNORECASE)})
    if not names:
        raise ValueError('dumpbin_dependencies_missing')
    return names


def observe_native_imports(executable, dumpbin, environment):
    executable, dumpbin = Path(executable).resolve(strict=True), Path(dumpbin).resolve(strict=True)
    before = {label: bundle.portable.digest(path) for label, path in (
        ('executable_sha256', executable), ('tool_sha256', dumpbin))}
    result = subprocess.run([dumpbin, '/NOLOGO', '/DEPENDENTS', executable],
        env=dict(environment, VSLANG='1033'), capture_output=True, timeout=60, check=False)
    if result.returncode:
        raise ValueError('dumpbin_dependency_inspection_failed')
    imports = declared_dll_imports(result.stdout.decode('utf-8', errors='replace'))
    if any(bundle.portable.digest(path) != before[label] for label, path in (
            ('executable_sha256', executable), ('tool_sha256', dumpbin))):
        raise ValueError('dependency_inspection_input_changed')
    return {**before, 'scope': 'msvc_dumpbin_declared_import_names_only', 'tool': 'dumpbin',
            'arguments': ['/NOLOGO', '/DEPENDENTS'], 'declared_dll_imports': imports,
            'stdout_sha256': hashlib.sha256(result.stdout).hexdigest(),
            'dependency_closure': 'not_established', 'loaded_module_paths': 'not_observed',
            'clean_windows_installation': 'not_qualified'}


def observe_native_inventory(speech, manifest, dumpbin, environment):
    """Inspect every manifest-bound native image, including CPU backend DLLs.

    This accounts for declared import names. It does not establish the paths
    actually loaded by Windows, or qualify a clean/managed installation.
    """
    root = Path(speech).parent
    binaries = {name: record for name, record in manifest['files'].items()
                if Path(name).parent.as_posix() == 'transcribe/bin'}
    executable = manifest['assets']['transcribe']['path']
    if executable not in binaries:
        raise ValueError('native_inventory_executable_missing')
    bundled = {Path(name).name.casefold() for name in binaries if name.endswith('.dll')}
    observations = {}
    unaccounted = set()
    for name, record in sorted(binaries.items()):
        observed = observe_native_imports(root / name, dumpbin, environment)
        if observed['executable_sha256'] != record['sha256']:
            raise ValueError('dependency_observation_not_bound_to_native_inventory')
        unknown = set(observed['declared_dll_imports']) - bundled - WINDOWS_SYSTEM_IMPORTS
        observations[name] = observed | {'unaccounted_import_names': sorted(unknown)}
        unaccounted.update(unknown)
    return {'scope': 'declared_import_names_of_all_manifest_bound_native_images',
            'binaries': observations, 'binary_count': len(observations),
            'allowed_system_dll_names': sorted(WINDOWS_SYSTEM_IMPORTS),
            'unaccounted_import_names': sorted(unaccounted),
            'declared_import_names_accounted': not unaccounted,
            'loaded_module_paths': 'not_observed', 'clean_windows_installation': 'not_qualified'}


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
    started = time.monotonic()
    result = subprocess.run(command, env=environment, capture_output=True, text=True,
                            timeout=timeout, check=False)
    if result.returncode:
        raise QualificationChildError(stage, result.returncode, round(time.monotonic() - started, 3),
            safe_child_error_code(result.returncode, result.stdout, result.stderr))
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
    bound = (isinstance(observation, dict) and observation.get('browser_sandbox') is True
            and observation.get('fixture_sha256') == FIXTURE['sha256']
            and observation.get('manifest_sha256') == manifest_sha256
            and observation.get('acceptance_scope') == scope)
    if not bound or scope != BROWSER_ACCEPTANCE_SCOPE:
        return bound
    checks = observation.get('checks')
    return (isinstance(checks, list) and all(isinstance(item, str) for item in checks)
            and len(checks) == len(BROWSER_WORKFLOW_CHECKS) and set(checks) == BROWSER_WORKFLOW_CHECKS
            and type(observation.get('native_asr_requests')) is int and observation['native_asr_requests'] == 1
            and type(observation.get('synthetic_asr_responses')) is int and observation['synthetic_asr_responses'] == 1
            and observation.get('external_requests') == 0 and observation.get('page_errors') == 0)


def qualify(archive, archive_sha256, manifest_sha256, output, *, audio=None,
            browser_channel='chrome', node=None, windows_standard_user=False,
            expected_user_sid=None, source_revision=None, dumpbin=None):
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
               'scope': STANDARD_USER_SCOPE if windows_standard_user else 'hosted_public_fixture_software_only',
               'domain_accuracy': 'not_evaluated',
               'physical_microphone': 'not_evaluated', 'managed_device_policy': 'not_evaluated',
               'network_isolation': 'not_established_by_browser_request_filter'}
    stage = 'windows_standard_user_token' if windows_standard_user else 'extract'
    try:
        if windows_standard_user:
            if (os.name != 'nt' or not audio or not dumpbin
                    or not re.fullmatch(r'[0-9a-f]{40}', source_revision or '')):
                raise ValueError('windows_standard_user_profile_inputs_required')
            preflight = load('dictation_standard_user_preflight', 'scripts/standard_user_preflight.py')
            observation = preflight.readiness_report(token_only=True)
            receipt['standard_user'] = observation
            receipt['scope'] = STANDARD_USER_SCOPE
            require_standard_user(observation, expected_user_sid)
            receipt['checks']['standard_non_admin_medium_integrity_token'] = True
        elif any(value is not None for value in (expected_user_sid, source_revision)):
            raise ValueError('standard_user_arguments_require_explicit_profile')
        if dumpbin is not None and os.name != 'nt':
            raise ValueError('native_import_observation_requires_windows')
        stage = 'extract'
        with tempfile.TemporaryDirectory(prefix='dictation qualification ', dir=output.parent) as temporary:
            scratch = Path(temporary).resolve()
            package = scratch / 'relocated package with spaces'
            package.mkdir()
            bundle.portable.archive_packaging.extract(archive, package)
            before = bundle.verify_package(package, manifest_sha256)
            if before['target'] != bundle.portable.native_target():
                raise ValueError('native_dictation_target_required')
            if windows_standard_user and before['source_revision'] != source_revision:
                raise ValueError('standard_user_source_revision_mismatch')
            receipt.update(target=before['target'], source_revision=before['source_revision'],
                           engine_revision=before['engine_revision'], model=before['model'])
            receipt['checks']['archive_extraction_and_relocation'] = True
            speech = package / bundle.SPEECH_MANIFEST
            manifest = json.loads(speech.read_text(encoding='utf-8'))
            receipt['cpu_profile'] = manifest.get('provenance', {}).get('cpu_profile', 'conservative')
            receipt['source_patches'] = manifest.get('provenance', {}).get('source_patches', [])
            if receipt['cpu_profile'] == 'windows-dispatch' and dumpbin is None:
                raise ValueError('dispatch_profile_requires_native_import_observation')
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
            if dumpbin is not None:
                stage = 'native_dependency_observation'
                dependencies = observe_native_inventory(speech, manifest, dumpbin, env)
                receipt['native_binary_dependencies'] = dependencies
                receipt['native_dependencies'] = dependencies['binaries'][manifest['assets']['transcribe']['path']]
                if receipt['native_dependencies']['executable_sha256'] != manifest['assets']['transcribe']['sha256']:
                    raise ValueError('dependency_observation_not_bound_to_native_asset')
                if not dependencies['declared_import_names_accounted']:
                    raise ValueError('unaccounted_native_dependency_imports')
                receipt['runtime_sha256'] = bundle.portable.digest(python)
                receipt['checks']['native_declared_imports_observed'] = True
            stage = 'launcher_transcription'
            transcript = scratch / 'unreviewed.json'
            started = time.monotonic()
            cli = run(launch('transcribe', fixture, '--output', transcript), env, stage)
            receipt['transcription_seconds'] = round(time.monotonic() - started, 3)
            if cli.get('review_required') is not True:
                raise ValueError('cli_review_state_missing')
            receipt['model_sha256'] = manifest['assets']['transcription_model']['sha256']
            receipt['asset_manifest_sha256'] = bundle.portable.digest(speech)
            receipt['timed_segments'] = check_transcript(json.loads(transcript.read_text(encoding='utf-8')),
                                                        FIXTURE['sha256'], receipt['model_sha256'])
            if os.name != 'nt' and stat.S_IMODE(transcript.stat().st_mode) != 0o600:
                raise ValueError('private_export_mode_failed')
            receipt['export_permissions'] = 'windows_acl_not_evaluated' if os.name == 'nt' else '0600'
            receipt['checks']['native_launcher_source_bound_unreviewed_transcription'] = True
            if windows_standard_user:
                stage = 'windows_acl_observation'
                receipt['windows_permissions'] = observe_windows_acls(
                    {'qualification_scratch': scratch, 'application_temp_root': temp, 'cli_export': transcript},
                    env, expected_user_sid)
                if not receipt['windows_permissions']['private_dacl']:
                    raise ValueError('windows_scratch_or_export_dacl_not_private')
                receipt['export_permissions'] = 'private_dacl_observed_in_tested_scratch'
                receipt['checks']['private_windows_scratch_and_export_dacls'] = True
                receipt['dictation_temp_directories_after_cli'] = len(list(temp.glob('aegis-dictation-*')))
                if receipt['dictation_temp_directories_after_cli']:
                    raise ValueError('dictation_temporary_directory_remains_after_cli')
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
            if windows_standard_user:
                receipt['dictation_temp_directories_after_browser'] = len(list(temp.glob('aegis-dictation-*')))
                if receipt['dictation_temp_directories_after_browser']:
                    raise ValueError('dictation_temporary_directory_remains_after_browser')
            stage = 'post_run_inventory'
            after = bundle.verify_package(package, manifest_sha256)
            if after['manifest_sha256'] != before['manifest_sha256']:
                raise ValueError('dictation_inventory_changed')
            receipt['checks']['unchanged_inventory_after_execution'] = True
            stage = 'scratch_cleanup'
        receipt['checks']['qualification_scratch_removed'] = True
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
    parser.add_argument('--windows-standard-user', action='store_true',
                        help='Require actual Windows non-admin token, private scratch DACL and import observations')
    parser.add_argument('--expected-user-sid')
    parser.add_argument('--expect-source', help='Exact package source commit for the explicit standard-user profile')
    parser.add_argument('--dumpbin', help='Existing MSVC inspection tool; required for Windows dispatch and standard-user qualification')
    args = parser.parse_args()
    print(json.dumps(qualify(args.archive, args.expect_archive, args.expect_manifest, args.output,
                            audio=args.audio, browser_channel=args.browser_channel, node=args.node,
                            windows_standard_user=args.windows_standard_user, expected_user_sid=args.expected_user_sid,
                            source_revision=args.expect_source, dumpbin=args.dumpbin), indent=2))


if __name__ == '__main__':
    main()
