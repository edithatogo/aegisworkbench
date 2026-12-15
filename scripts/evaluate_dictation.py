#!/usr/bin/env python3
# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Measure one frozen public synthetic cohort; never qualify clinical accuracy.

Preparation is an explicit development download step. Evaluation is offline,
uses the existing Transcriber, and executes the unchanged, hash-bound publisher
scorer. Neither stage accepts patient audio or an arbitrary recording path.
"""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'modules/aegisarchive'
LOCK = ARCHIVE / 'portable/transcribe-lock.json'
TRACK = 'modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215'
sys.path.insert(0, str(ARCHIVE))
sys.dont_write_bytecode = True
from portable.local_assets import digest, run_tool, verify_inventory  # noqa: E402
from portable.transcription import Transcriber, wav_info  # noqa: E402

DATASET = 'modulate/synthetic-medical-dictation'
REVISION = '0afca5e072c2e9d22d1a2f0e7993f3040d0ee7b4'
SERVICE = 'https://datasets-server.huggingface.co/rows'
SOURCE = 'https://huggingface.co/datasets/' + DATASET + '/resolve/' + REVISION + '/'
SCORER = 'third_party/score_benchmark.py'
ARTIFACTS = [
    {'path': SCORER, 'url': SOURCE + 'scripts/score_benchmark.py',
     'sha256': '0c88fe663157b552e19e677b1e106e0586ec89f128a9da27f507479863d4be22', 'bytes': 7310},
    {'path': 'third_party/DATASET-CARD.md', 'url': SOURCE + 'README.md',
     'sha256': 'b0d58238181cdb6df9bbfa6909de02d2886272872e4348194e8015b646461a2e', 'bytes': 12022},
]
OPTIONS = {'language': 'en', 'threads': 2, 'timestamps': 'segment',
           'timeout_seconds': 600, 'retries': 0, 'prompts': False,
           'spoken_punctuation_formatting': False}
PRESETS = ('reference-tiny-en', 'whisper-turbo-q8')
MAX_JSON = 128 * 1024
MAX_TEXT = 4 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def finite(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate_json_key')
        result[key] = value
    return result


def decode(data):
    def invalid_constant(_):
        raise ValueError('nonfinite_json')
    return json.loads(data, object_pairs_hook=unique_object, parse_constant=invalid_constant)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                       allow_nan=False) + '\n').encode('utf-8')


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n',
                    encoding='utf-8')


def regular(path):
    path = Path(path).absolute()
    require(not any(item.is_symlink() for item in (path, *path.parents)) and path.is_file(),
            'regular_nonlink_file_required')
    return path


def check_file(path, pin):
    path = regular(path)
    require(path.stat().st_size == pin['bytes'] and digest(path) == pin['sha256'],
            'file_pin_mismatch')
    return path


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def model_pins(lock):
    models = [lock['model'], lock['models']['whisper-turbo-q8']]
    return [dict(preset=preset, id=model['id'], revision=model['revision'],
                 sha256=model['artifacts']['model']['sha256'], bytes=model['artifacts']['model']['bytes'])
            for preset, model in zip(PRESETS, models)]


def load_plan(path, expected):
    path = regular(path)
    require(sha(expected) and path.stat().st_size <= MAX_JSON and digest(path) == expected,
            'plan_digest_mismatch')
    plan = decode(path.read_bytes())
    lock = decode(LOCK.read_bytes())
    require(isinstance(plan, dict) and plan.get('schema_version') == 1
            and plan.get('kind') == 'bounded-synthetic-dictation-evaluation'
            and plan.get('frozen_before_inference') is True, 'invalid_evaluation_plan')
    dataset = plan.get('dataset', {})
    require(dataset.get('id') == DATASET and dataset.get('revision') == REVISION
            and dataset.get('split') == 'test' and dataset.get('metadata_service') == SERVICE,
            'dataset_source_mismatch')
    require(plan.get('engine') == {'name': lock['engine']['name'],
            'revision': lock['engine']['revision'], 'source_sha256': lock['engine']['source']['sha256'],
            'lock_sha256': digest(LOCK)}, 'engine_source_mismatch')
    require(plan.get('models') == model_pins(lock), 'model_pin_mismatch')
    require(plan.get('target') == 'linux-x86_64' and plan.get('options') == OPTIONS
            and type(plan['options'].get('threads')) is int
            and type(plan['options'].get('retries')) is int
            and type(plan['options'].get('prompts')) is bool
            and type(plan['options'].get('spoken_punctuation_formatting')) is bool,
            'evaluation_settings_mismatch')
    require(plan.get('artifacts') == ARTIFACTS, 'scorer_or_card_pin_mismatch')
    notices = plan.get('local_notices')
    require(isinstance(notices, list) and len(notices) == 2 and
            [(n.get('source'), n.get('path')) for n in notices] == [
                ('LICENSE', 'third_party/APACHE-2.0.txt'),
                (TRACK + '/ci-evaluation-notice.json', 'third_party/NOTICE.json')],
            'notice_source_mismatch')
    for pin in notices:
        check_file(ROOT / pin['source'], pin)
    selection = plan.get('selection', {})
    require(selection.get('condition') == 'clean' and selection.get('excluded_note_ids') == ['n003', 'n007']
            and selection.get('max_records') == 2 and selection.get('max_recording_seconds') == 90
            and selection.get('max_total_seconds') == 120, 'selection_bounds_mismatch')
    records = plan.get('records')
    require(isinstance(records, list) and 1 <= len(records) <= 2, 'record_count_invalid')
    families, ids, total = [], [], 0.0
    for record in records:
        require(isinstance(record, dict) and re.fullmatch(r'n[0-9]{3}', record.get('note_id', ''))
                and record['note_id'] not in ('n003', 'n007')
                and record.get('id') == record['note_id'] + '-clean'
                and record.get('condition') == 'clean' and record.get('split') == 'test'
                and type(record.get('row_index')) is int and 0 <= record['row_index'] <= 1799
                and type(record.get('term_count')) is int and 1 <= record['term_count'] <= 1000
                and sha(record.get('reference_sha256'))
                and type(record.get('reference_bytes')) is int
                and 1 <= record['reference_bytes'] <= MAX_JSON, 'record_metadata_invalid')
        audio = record.get('audio', {})
        require(sha(audio.get('sha256')) and type(audio.get('bytes')) is int
                and 44 <= audio['bytes'] <= 4 * 1024 * 1024
                and type(audio.get('frames')) is int and 1 <= audio['frames'] <= 90 * 16000
                and (audio.get('sample_rate'), audio.get('channels'), audio.get('sample_width')) == (16000, 1, 2)
                and finite(audio.get('duration_seconds'), 0.001, 90)
                and audio['duration_seconds'] == audio['frames'] / 16000, 'audio_bounds_invalid')
        families.append(record['note_id']); ids.append(record['id'])
        total += audio['duration_seconds']
    require(families == sorted(set(families)) and len(set(ids)) == len(ids), 'duplicate_or_unordered_record')
    require(total <= 120 and finite(selection.get('total_seconds'), 0.001, 120)
            and math.isclose(total, selection['total_seconds'], abs_tol=1e-9), 'cohort_duration_mismatch')
    return plan


def new_external(path):
    path = Path(path).absolute()
    require(not path.exists() and not path.is_symlink() and path.parent.is_dir()
            and not any(part.is_symlink() for part in path.parents)
            and not path.resolve().is_relative_to(ROOT), 'choose_new_external_directory')
    path.mkdir(mode=0o700)
    return path


def reference_metadata(row, index):
    value = {key: item for key, item in row.items() if key != 'audio'}
    value.update(split='test', row_index=index)
    return canonical(value)


def check_reference(data, record):
    require(len(data) == record['reference_bytes']
            and hashlib.sha256(data).hexdigest() == record['reference_sha256'], 'reference_digest_mismatch')
    row = decode(data)
    require(all(row.get(key) == record[key] for key in
                ('id', 'note_id', 'condition', 'split', 'row_index', 'note_type', 'specialty', 'voice'))
            and isinstance(row.get('script'), str) and row['script']
            and isinstance(row.get('terms'), list) and len(row['terms']) == record['term_count'],
            'reference_metadata_mismatch')
    for term in row['terms']:
        require(isinstance(term, dict) and isinstance(term.get('kind'), str)
                and isinstance(term.get('accept'), list) and 1 <= len(term['accept']) <= 100
                and all(isinstance(form, str) and 0 < len(form) <= 1000 for form in term['accept']),
                'reference_term_invalid')
    return row


def metadata_audio_url(document, revision, record):
    require(revision == REVISION and isinstance(document, dict)
            and isinstance(document.get('rows'), list) and len(document['rows']) == 1,
            'metadata_revision_or_row_mismatch')
    envelope = document['rows'][0]
    require(envelope.get('row_idx') == record['row_index'] and envelope.get('truncated_cells') == [],
            'metadata_row_truncated_or_substituted')
    row = envelope.get('row')
    require(isinstance(row, dict), 'metadata_row_invalid')
    reference = reference_metadata(row, record['row_index'])
    check_reference(reference, record)
    audio = row.get('audio')
    require(isinstance(audio, list) and len(audio) == 1 and isinstance(audio[0], dict)
            and audio[0].get('type') == 'audio/wav' and isinstance(audio[0].get('src'), str),
            'metadata_audio_missing')
    url = audio[0]['src']
    parts = urllib.parse.urlsplit(url)
    expected = '/cached-assets/' + DATASET + '/--/' + REVISION + '/--/default/test/' + str(record['row_index']) + '/audio/audio.wav'
    require(parts.scheme == 'https' and parts.netloc == 'datasets-server.huggingface.co'
            and parts.path == expected and not parts.fragment, 'metadata_audio_origin_or_revision_mismatch')
    return reference, url


def acquire_metadata(record):
    query = urllib.parse.urlencode({'dataset': DATASET, 'config': 'default', 'split': 'test',
                                   'offset': record['row_index'], 'length': 1})
    request = urllib.request.Request(SERVICE + '?' + query,
                                    headers={'User-Agent': 'AegisWorkbench-dictation-evaluation/1'})
    with urllib.request.urlopen(request, timeout=60) as response:
        data, revision = response.read(MAX_JSON + 1), response.headers.get('X-Revision')
    require(len(data) <= MAX_JSON, 'metadata_response_size_limit')
    return metadata_audio_url(decode(data), revision, record)


def input_files(plan):
    files = {}
    for record in plan['records']:
        files['references/' + record['id'] + '.json'] = {
            'sha256': record['reference_sha256'], 'bytes': record['reference_bytes']}
        files['audio/' + record['id'] + '.wav'] = {
            key: record['audio'][key] for key in ('sha256', 'bytes')}
    for pin in plan['artifacts'] + plan['local_notices']:
        files[pin['path']] = {key: pin[key] for key in ('sha256', 'bytes')}
    return files


def verify_inputs(plan, expected, directory):
    directory = Path(directory).absolute()
    require(directory.is_dir() and not directory.resolve().is_relative_to(ROOT)
            and not any(part.is_symlink() for part in (directory, *directory.parents)),
            'external_input_directory_required')
    files = input_files(plan)
    verify_inventory(directory, files, excluded=('input-receipt.json',))
    receipt_path = regular(directory / 'input-receipt.json')
    require(receipt_path.stat().st_size <= MAX_JSON, 'input_receipt_size_limit')
    receipt = decode(receipt_path.read_bytes())
    require(receipt.get('status') == 'prepared' and receipt.get('plan_sha256') == expected
            and receipt.get('files') == files, 'input_receipt_unbound')
    references = []
    for record in plan['records']:
        references.append(check_reference((directory / 'references' / (record['id'] + '.json')).read_bytes(), record))
        info = wav_info(directory / 'audio' / (record['id'] + '.wav'))
        require(all(info.get(key) == record['audio'][key] for key in info), 'audio_metadata_mismatch')
    return references


def prepare_inputs(plan, expected, directory):
    directory = new_external(directory)
    receipt = {'schema_version': 1, 'status': 'failed', 'plan_sha256': expected,
               'scope': 'public_synthetic_inputs_only', 'files': input_files(plan)}
    stage = 'acquire_public_inputs'
    try:
        for name in ('audio', 'references', 'third_party'):
            (directory / name).mkdir()
        fetcher = load_module('dictation_evaluation_fetch', ROOT / 'scripts/fetch_portable_inputs.py')
        for record in plan['records']:
            reference, url = acquire_metadata(record)
            (directory / 'references' / (record['id'] + '.json')).write_bytes(reference)
            fetcher.fetch(url, record['audio']['sha256'], directory / 'audio' / (record['id'] + '.wav'))
        for pin in plan['artifacts']:
            fetcher.fetch(pin['url'], pin['sha256'], directory / pin['path'])
        for pin in plan['local_notices']:
            shutil.copyfile(check_file(ROOT / pin['source'], pin), directory / pin['path'])
        stage = 'verify_public_inputs'
        receipt['status'] = 'prepared'
        write_json(directory / 'input-receipt.json', receipt)
        verify_inputs(plan, expected, directory)
        return receipt
    except Exception:
        receipt.update(status='failed', failure_stage=stage)
        # Only this new directory's own partial downloads are eligible for removal.
        for partial in directory.rglob('*.part'):
            if partial.is_file() and not partial.is_symlink():
                partial.unlink()
        raise
    finally:
        write_json(directory / 'input-receipt.json', receipt)


def bind_provider(provider, model, plan, expected_manifest):
    config = provider.config
    require(sha(expected_manifest) and provider.manifest_sha256 == expected_manifest,
            'provider_manifest_mismatch')
    require(config.get('target') == plan['target'] and config.get('engine', {}).get('revision') == plan['engine']['revision']
            and config.get('engine', {}).get('name') == 'transcribe.cpp'
            and config.get('engine', {}).get('source', {}).get('sha256') == plan['engine']['source_sha256'],
            'provider_source_mismatch')
    metadata = config.get('model', {})
    require(metadata.get('id') == model['id'] and metadata.get('revision') == model['revision']
            and config.get('provenance', {}).get('model_preset') == model['preset']
            and config.get('assets', {}).get('transcription_model', {}).get('sha256') == model['sha256'],
            'provider_model_mismatch')
    path = config['assets']['transcription_model']['path']
    require(config.get('files', {}).get(path, {}).get('bytes') == model['bytes']
            and config['files'][path].get('sha256') == model['sha256'], 'provider_model_size_mismatch')
    executable_sha = config.get('assets', {}).get('transcribe', {}).get('sha256')
    require(sha(executable_sha), 'provider_executable_digest_missing')
    return {'preset': model['preset'], 'manifest_sha256': expected_manifest,
            'executable_sha256': executable_sha, 'model_sha256': model['sha256'],
            'model': metadata, 'engine_revision': plan['engine']['revision']}


def check_output(value, record, binding):
    require(isinstance(value, dict) and value.get('schema_version') == 1
            and value.get('purpose') == 'documentation-transcription' and value.get('agentic') is False
            and value.get('review_required') is True and value.get('confidence') is None
            and value.get('words') == [], 'invalid_adapter_result')
    engine, source = value.get('engine', {}), value.get('source', {})
    require(engine.get('name') == 'transcribe.cpp' and engine.get('revision') == binding['engine_revision']
            and all(engine.get(key) == binding[key] for key in
                    ('manifest_sha256', 'executable_sha256', 'model_sha256', 'model')),
            'result_engine_binding_mismatch')
    require(source == {key: record['audio'][key] for key in
                       ('sha256', 'bytes', 'duration_seconds', 'sample_rate', 'channels', 'sample_width')},
            'result_audio_binding_mismatch')
    require(value.get('options') == {key: OPTIONS[key] for key in ('language', 'threads', 'timestamps')},
            'result_options_mismatch')
    text = value.get('raw_text')
    require(isinstance(text, str) and len(text.encode('utf-8')) <= MAX_TEXT and '\x00' not in text
            and value.get('text') == text, 'invalid_or_modified_raw_transcript')
    require(isinstance(value.get('warnings'), list)
            and all(isinstance(item, str) for item in value['warnings']), 'invalid_result_warnings')
    segments, previous = value.get('segments'), -1
    require(isinstance(segments, list) and len(segments) <= 100000, 'invalid_result_segments')
    for segment in segments:
        require(isinstance(segment, dict) and isinstance(segment.get('text'), str), 'invalid_result_segment')
        start, end = segment.get('start'), segment.get('end')
        if start is None and end is None:
            continue
        require(finite(start, 0, source['duration_seconds'] + 0.5)
                and finite(end, start, source['duration_seconds'] + 0.5) and start >= previous,
                'invalid_result_timestamps')
        previous = start
    # Reject nonfinite or non-JSON additions as well as the known contract fields.
    canonical(value)
    return text


def validate_rows(rows, records):
    expected = [record['id'] for record in records]
    require(isinstance(rows, list) and len(rows) == len(expected), 'missing_or_extra_result_rows')
    require([row.get('id') for row in rows if isinstance(row, dict)] == expected,
            'duplicate_or_unordered_result_rows')
    for row in rows:
        require(type(row.get('attempt')) is int and row['attempt'] == 1
                and type(row.get('status')) is int and row['status'] in (200, 500)
                and isinstance(row.get('text'), str) and len(row['text'].encode('utf-8')) <= MAX_TEXT
                and finite(row.get('seconds'), 0, OPTIONS['timeout_seconds'] + 120), 'invalid_result_row')
        if row['status'] != 200:
            require(row['text'] == '' and row.get('error') in ('provider_failed', 'invalid_provider_result'),
                    'invalid_failed_result_row')
    return sum(row['status'] != 200 for row in rows)


def score_results(plan, inputs, output, references):
    scorer_path = check_file(inputs / SCORER, ARTIFACTS[0])
    scorer = load_module('dictation_pinned_modulate_scorer', scorer_path)
    summary = {}
    for preset in PRESETS:
        rows = [decode(line) for line in (output / 'results' / (preset + '.jsonl')).read_bytes().splitlines()]
        failures = validate_rows(rows, plan['records'])
        cases = []
        for row, reference in zip(rows, references):
            normalized = scorer.norm(row['text']) if row['status'] == 200 else ' '
            matched = sum(scorer.found(normalized, term['accept']) for term in reference['terms'])
            cases.append({'id': row['id'], 'status': row['status'], 'matched': matched,
                          'terms': len(reference['terms']), 'seconds': row['seconds']})
        summary[preset] = {'failed_recordings': failures, 'cases': cases,
                           'matched': sum(case['matched'] for case in cases),
                           'terms': sum(case['terms'] for case in cases),
                           'inference_seconds': sum(case['seconds'] for case in cases)}
    markdown = run_tool(sys.executable, ['-I', '-B', scorer_path, '--data', output / 'data',
        '--results', output / 'results', '--baseline', PRESETS[0], '--markdown'],
        cwd=output, timeout=60, max_output=1024 * 1024)
    (output / 'term-scores.md').write_text(markdown, encoding='utf-8')
    check_file(scorer_path, ARTIFACTS[0])
    return summary


def source_receipt():
    paths = ['scripts/evaluate_dictation.py', 'scripts/fetch_portable_inputs.py',
             'modules/aegisarchive/portable/__init__.py',
             'modules/aegisarchive/portable/transcription.py',
             'modules/aegisarchive/portable/local_assets.py',
             'modules/aegisarchive/portable/transcribe-lock.json']
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True,
                              text=True, check=True, timeout=10).stdout.strip()
    require(re.fullmatch(r'[0-9a-f]{40}', revision), 'source_revision_invalid')
    tracked = subprocess.run(['git', 'ls-files', '--error-unmatch', '--', *paths], cwd=ROOT,
                             capture_output=True, check=False, timeout=10)
    unchanged = subprocess.run(['git', 'diff', '--quiet', revision, '--', *paths], cwd=ROOT,
                               capture_output=True, check=False, timeout=10)
    require(tracked.returncode == 0 and unchanged.returncode == 0, 'evaluation_source_not_clean_and_tracked')
    return {'revision': revision, 'files': {path: digest(ROOT / path) for path in paths}}


def evaluate(plan, expected, inputs, manifests, output):
    inputs = Path(inputs).absolute()
    output = new_external(output)
    require(not output.is_relative_to(inputs) and not inputs.is_relative_to(output),
            'evaluation_input_output_overlap')
    receipt = {'schema_version': 1, 'status': 'failed', 'evidence_complete': False,
               'scope': plan['scope'], 'plan_sha256': expected, 'dataset': plan['dataset'],
               'options': plan['options'], 'clinical_acceptance': False,
               'audible_reference_adjudication': 'not_established', 'wer': 'not_computed',
               'confidence_interval': 'not_computed', 'accuracy_threshold': None,
               'limitations': plan['limitations'], 'providers': [], 'models': {},
               'expected_attempts': len(plan['records']) * len(PRESETS), 'completed_attempts': 0}
    stage, started = 'input_verification', time.monotonic()
    try:
        references = verify_inputs(plan, expected, inputs)
        receipt['source'] = source_receipt()
        receipt['inputs'] = input_files(plan)
        for folder in ('data', 'results', 'raw', 'scratch'):
            (output / folder).mkdir()
        (output / 'data/manifest.jsonl').write_bytes(b''.join(canonical(row) for row in references))
        stage = 'provider_verification'
        require(set(manifests) == set(PRESETS), 'exact_model_set_required')
        providers = []
        for model in plan['models']:
            manifest, manifest_sha = manifests[model['preset']]
            provider = Transcriber(manifest, expected_sha256=manifest_sha)
            binding = bind_provider(provider, model, plan, manifest_sha)
            providers.append((provider, binding))
            receipt['providers'].append(binding)
        for provider, binding in providers:
            preset = binding['preset']
            (output / 'raw' / preset).mkdir()
            result_file = output / 'results' / (preset + '.jsonl')
            for record in plan['records']:
                stage = 'transcribe_' + preset + '_' + record['id']
                row = {'id': record['id'], 'attempt': 1, 'status': 500, 'text': '', 'error': 'provider_failed'}
                begun = time.monotonic()
                try:
                    value = provider.transcribe(inputs / 'audio' / (record['id'] + '.wav'),
                        language='en', timestamps='segment', threads=2, timeout=600, temp_root=output / 'scratch')
                    row['error'] = 'invalid_provider_result'
                    text = check_output(value, record, binding)
                    write_json(output / 'raw' / preset / (record['id'] + '.json'), value)
                    row.update(status=200, text=text)
                    row.pop('error')
                except Exception:
                    # Retain the failed attempt without raw exceptions, retries or partial success.
                    pass
                row['seconds'] = time.monotonic() - begun
                with result_file.open('ab') as stream:
                    stream.write(canonical(row))
                receipt['completed_attempts'] += 1
                write_json(output / 'evaluation.json', receipt)
        stage = 'score_and_verify_completeness'
        receipt['models'] = score_results(plan, inputs, output, references)
        receipt['provider_failures'] = sum(item['failed_recordings'] for item in receipt['models'].values())
        require(receipt['completed_attempts'] == receipt['expected_attempts'], 'incomplete_attempts')
        verify_inputs(plan, expected, inputs)
        for provider, _ in providers:
            provider.verify_all()
        require(source_receipt() == receipt['source'], 'evaluation_source_changed')
        require(not any((output / 'scratch').iterdir()), 'provider_scratch_not_cleaned')
        receipt['evidence_complete'] = True
        require(receipt['provider_failures'] == 0, 'provider_failures_retained')
        receipt['status'] = 'completed'
        return receipt
    except Exception:
        receipt['failure_stage'] = stage
        raise
    finally:
        receipt['elapsed_seconds'] = time.monotonic() - started
        receipt['files'] = {path.relative_to(output).as_posix(): {'sha256': digest(path), 'bytes': path.stat().st_size}
                            for path in sorted(output.rglob('*')) if path.is_file() and path.name != 'evaluation.json'}
        write_json(output / 'evaluation.json', receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('prepare', 'run'):
        command = commands.add_parser(name)
        command.add_argument('--plan', required=True, type=Path)
        command.add_argument('--expect-plan', required=True)
        command.add_argument('--inputs', required=True, type=Path)
        if name == 'run':
            command.add_argument('--tiny-assets', required=True, type=Path)
            command.add_argument('--tiny-manifest-sha256', required=True)
            command.add_argument('--turbo-assets', required=True, type=Path)
            command.add_argument('--turbo-manifest-sha256', required=True)
            command.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        plan = load_plan(args.plan, args.expect_plan)
        if args.command == 'prepare':
            receipt = prepare_inputs(plan, args.expect_plan, args.inputs)
        else:
            receipt = evaluate(plan, args.expect_plan, args.inputs, {
                PRESETS[0]: (args.tiny_assets, args.tiny_manifest_sha256),
                PRESETS[1]: (args.turbo_assets, args.turbo_manifest_sha256)}, args.output)
        print(json.dumps({'status': receipt['status'], 'plan_sha256': args.expect_plan,
                          'scope': receipt['scope'], 'clinical_acceptance': False}))
        return 0
    except Exception:
        # URLs can contain temporary signatures; provider errors may contain text.
        print(json.dumps({'status': 'failed', 'error': 'evaluation_inputs_or_measurement_failed'}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
