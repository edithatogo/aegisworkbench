#!/usr/bin/env python3
"""Compare two pinned Windows CPU profiles on the existing public fixture.

One ordered pair is a software timing observation, not a clinical benchmark or
an estimate of workstation latency. No private recording is accepted.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dictation_cpu_qualification', ROOT / 'scripts/qualify_dictation.py')
qualification = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qualification)
bundle = qualification.bundle
SETTINGS = {'language': 'en', 'timestamps': 'auto', 'threads': 2, 'timeout_seconds': 300}


def require_comparable(baseline, candidate):
    if (baseline.get('target') != 'windows-amd64' or candidate.get('target') != 'windows-amd64'
            or baseline.get('provenance', {}).get('cpu_profile', 'conservative') != 'conservative'
            or candidate.get('provenance', {}).get('cpu_profile') != 'windows-dispatch'):
        raise ValueError('comparison_requires_conservative_and_windows_dispatch')
    if (baseline.get('engine') != candidate.get('engine') or baseline.get('model') != candidate.get('model')
            or baseline['assets']['transcription_model']['sha256'] != candidate['assets']['transcription_model']['sha256']):
        raise ValueError('comparison_requires_identical_upstream_source_and_model')
    for profile, manifest in (('conservative', baseline), ('windows-dispatch', candidate)):
        if manifest.get('provenance', {}).get('source_patches', []) != bundle.transcribe_provider.source_patch_records(profile):
            raise ValueError('comparison_source_patch_mismatch')


def measure(command, environment, output, model_sha256):
    started = time.monotonic()
    response = qualification.run(command, environment, 'paired_cli_transcription', timeout=600)
    elapsed = round(time.monotonic() - started, 3)
    if response.get('review_required') is not True:
        raise ValueError('comparison_cli_review_state_missing')
    document = json.loads(output.read_text(encoding='utf-8'))
    segments = qualification.check_transcript(document, qualification.FIXTURE['sha256'], model_sha256)
    result = document['transcription']
    if result.get('options') != {key: SETTINGS[key] for key in ('language', 'timestamps', 'threads')}:
        raise ValueError('comparison_settings_mismatch')
    return {'full_cli_seconds': elapsed, 'timed_segments': segments,
            'raw_text_sha256': hashlib.sha256(result['raw_text'].encode('utf-8')).hexdigest(),
            'output_sha256': bundle.portable.digest(output), 'engine': result['engine'],
            'source': result['source'], 'options': result['options'], 'reviewed': False}


def compare(package, expected_package, baseline_manifest, expected_baseline, dumpbin, output):
    package, baseline_manifest = Path(package).absolute(), Path(baseline_manifest).absolute()
    output = Path(output).absolute()
    if (output.exists() or output.is_symlink() or not output.parent.is_dir()
            or any(p.is_symlink() for p in output.parents)
            or output.resolve().is_relative_to(ROOT) or output.resolve().is_relative_to(package)
            or output.resolve().is_relative_to(baseline_manifest.parent)):
        raise ValueError('choose_new_external_comparison_receipt')
    receipt = {'schema_version': 1, 'status': 'failed', 'attempts': [], 'settings': SETTINGS,
               'scope': 'one_ordered_hosted_public_fixture_cpu_comparison',
               'fixture': qualification.FIXTURE, 'order': ['conservative', 'windows-dispatch'],
               'timing_scope': 'full_packaged_python_cli_including_inventory_and_model_loading',
               'physical_microphone': 'not_evaluated', 'domain_accuracy': 'not_evaluated',
               'managed_device_policy': 'not_evaluated', 'dedicated_warmup_and_cache_control': 'not_performed',
               'workflow_prior_execution': 'candidate_native_and_browser_qualification_precedes_pair',
               'statistical_generalisation': 'not_established',
               'recipe_scope': 'same_upstream_pin_with_disclosed_dispatch_cli_initialization_patch',
               'script_sha256': bundle.portable.digest(__file__)}
    stage = 'inputs'
    try:
        if platform.system() != 'Windows':
            raise ValueError('comparison_requires_native_windows')
        before = bundle.verify_package(package, expected_package)
        speech = package / bundle.SPEECH_MANIFEST
        candidate_digest = bundle.portable.digest(speech)
        candidate = bundle.speech_manifest(speech, candidate_digest, 'windows-amd64')
        baseline = bundle.speech_manifest(baseline_manifest, expected_baseline, 'windows-amd64')
        require_comparable(baseline, candidate)
        receipt.update(source_revision=before['source_revision'], package_manifest_sha256=expected_package,
                       host={'system': platform.system(), 'machine': platform.machine(),
                             'logical_processors': os.cpu_count()},
                       candidate_manifest_sha256=candidate_digest, baseline_manifest_sha256=expected_baseline)
        with tempfile.TemporaryDirectory(prefix='dictation cpu comparison ', dir=output.parent) as temporary:
            scratch = Path(temporary).resolve()
            fixture = scratch / 'public-reference.wav'
            qualification.inputs.fetch(qualification.FIXTURE['url'], qualification.FIXTURE['sha256'], fixture)
            if fixture.stat().st_size != qualification.FIXTURE['bytes']:
                raise ValueError('comparison_fixture_size_mismatch')
            home, temp = scratch / 'home', scratch / 'temp'
            home.mkdir(); temp.mkdir()
            system = os.environ['SystemRoot']
            environment = {'SystemRoot': system, 'WINDIR': system,
                           'PATH': str(Path(system) / 'System32') + ';' + system,
                           'HOME': str(home), 'USERPROFILE': str(home),
                           'TMP': str(temp), 'TEMP': str(temp), 'TMPDIR': str(temp),
                           'PYTHONDONTWRITEBYTECODE': '1'}
            python = package / 'runtime/python/python.exe'
            for profile, manifest_path, digest, manifest in (
                    ('conservative', baseline_manifest, expected_baseline, baseline),
                    ('windows-dispatch', speech, candidate_digest, candidate)):
                attempt = {'cpu_profile': profile, 'status': 'failed', 'manifest_sha256': digest,
                           'source_patches': manifest.get('provenance', {}).get('source_patches', [])}
                receipt['attempts'].append(attempt)
                stage = profile + '_imports'
                imports = qualification.observe_native_inventory(manifest_path, manifest, dumpbin, environment)
                attempt['native_dependencies'] = imports
                if not imports['declared_import_names_accounted']:
                    raise ValueError('comparison_unaccounted_native_imports')
                stage = profile + '_transcription'
                transcript = scratch / (profile + '.json')
                command = [python, '-I', '-B', package / 'application/dictate.py',
                           '--manifest', manifest_path, '--expect-manifest', digest,
                           '--temp-root', temp, '--threads', '2', '--timeout', '300',
                           'transcribe', fixture, '--output', transcript, '--format', 'json']
                try:
                    observation = measure(command, environment, transcript,
                                          manifest['assets']['transcription_model']['sha256'])
                except qualification.QualificationChildError as error:
                    attempt['child_failure'] = error.observation()
                    receipt['child_failure'] = error.observation()
                    raise
                if (observation['engine']['manifest_sha256'] != digest
                        or observation['engine']['executable_sha256'] != manifest['assets']['transcribe']['sha256']):
                    raise ValueError('comparison_native_identity_mismatch')
                attempt.update(observation, status='passed')
            stage = 'post_run_inventory'
            if bundle.verify_package(package, expected_package) != before:
                raise ValueError('comparison_package_inventory_changed')
            bundle.speech_manifest(baseline_manifest, expected_baseline, 'windows-amd64')
            receipt['unchanged_inventories'] = True
            first, second = receipt['attempts']
            receipt['observed_seconds_difference'] = round(first['full_cli_seconds'] - second['full_cli_seconds'], 3)
            receipt['raw_text_identical'] = first['raw_text_sha256'] == second['raw_text_sha256']
            stage = 'scratch_cleanup'
        receipt['scratch_removed'] = True
        receipt['status'] = 'passed'
    except Exception as error:
        receipt['failed_stage'] = stage
        receipt['error_type'] = type(error).__name__
        raise
    finally:
        with output.open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--package', required=True)
    parser.add_argument('--expect-package', required=True)
    parser.add_argument('--baseline-manifest', required=True)
    parser.add_argument('--expect-baseline', required=True)
    parser.add_argument('--dumpbin', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(json.dumps(compare(args.package, args.expect_package, args.baseline_manifest,
                             args.expect_baseline, args.dumpbin, args.output), indent=2))


if __name__ == '__main__':
    main()
