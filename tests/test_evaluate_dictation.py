"""Evidence-contract tests only: no network, native ASR or alternative scorer."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import wave

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('evaluate_dictation_test', ROOT / 'scripts/evaluate_dictation.py')
evaluate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluate)
PLAN = ROOT / evaluate.TRACK / 'ci-evaluation-plan.json'
PLAN_SHA = '62f868062ddbb784cef4645f0910583dc26cfa79dc85dd4e6a18576181932e48'


def file_pin(path):
    return {'sha256': evaluate.digest(path), 'bytes': path.stat().st_size}


def provider_config(plan, model):
    return {'target': plan['target'], 'engine': {'name': 'transcribe.cpp',
            'revision': plan['engine']['revision'], 'source': {'sha256': plan['engine']['source_sha256']}},
            'model': {key: model[key] for key in ('id', 'revision')},
            'provenance': {'model_preset': model['preset']},
            'assets': {'transcribe': {'path': 'native', 'sha256': 'c' * 64},
                       'transcription_model': {'path': 'weights', 'sha256': model['sha256']}},
            'files': {'weights': {key: model[key] for key in ('sha256', 'bytes')}}}


def adapter_result(record, binding, text=''):
    return {'schema_version': 1, 'purpose': 'documentation-transcription', 'agentic': False,
            'review_required': True, 'confidence': None, 'words': [], 'warnings': [],
            'engine': {'name': 'transcribe.cpp', 'revision': binding['engine_revision'],
                       **{key: binding[key] for key in ('manifest_sha256', 'executable_sha256', 'model_sha256', 'model')}},
            'source': {key: record['audio'][key] for key in
                       ('sha256', 'bytes', 'duration_seconds', 'sample_rate', 'channels', 'sample_width')},
            'options': {'language': 'en', 'threads': 2, 'timestamps': 'segment'},
            'raw_text': text, 'text': text, 'segments': []}


class FrozenPlanTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(PLAN.read_text())

    def check_changed_plan(self, mutate):
        changed = copy.deepcopy(self.plan)
        mutate(changed)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'changed.json'
            evaluate.write_json(path, changed)
            with self.assertRaises((ValueError, KeyError, TypeError)):
                evaluate.load_plan(path, evaluate.digest(path))

    def test_frozen_protocol_excludes_prior_families_and_is_not_clinical_acceptance(self):
        plan = evaluate.load_plan(PLAN, PLAN_SHA)
        self.assertEqual([record['id'] for record in plan['records']], ['n004-clean', 'n009-clean'])
        self.assertAlmostEqual(plan['selection']['total_seconds'], 90.425)
        self.assertEqual(plan['options'], evaluate.OPTIONS)
        self.assertEqual(plan['artifacts'], evaluate.ARTIFACTS)
        self.assertIn('audible-reference adjudication is not established', ' '.join(plan['limitations']))

    def test_wrong_plan_source_model_scorer_and_notice_hashes_fail(self):
        with self.assertRaisesRegex(ValueError, 'plan_digest'):
            evaluate.load_plan(PLAN, '0' * 64)
        mutations = [
            lambda p: p['dataset'].update(revision='f' * 40),
            lambda p: p['dataset'].update(metadata_service='https://elsewhere.invalid/rows'),
            lambda p: p['engine'].update(source_sha256='f' * 64),
            lambda p: p['engine'].update(lock_sha256='f' * 64),
            lambda p: p['models'][1].update(sha256='f' * 64),
            lambda p: p['artifacts'][0].update(sha256='f' * 64),
            lambda p: p['artifacts'][0].update(url='https://elsewhere.invalid/code.py'),
            lambda p: p['local_notices'][0].update(sha256='f' * 64),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                self.check_changed_plan(mutate)

    def test_duplicate_previously_tested_and_out_of_order_records_fail(self):
        mutations = [
            lambda p: p['records'].__setitem__(1, copy.deepcopy(p['records'][0])),
            lambda p: p['records'][0].update(note_id='n003', id='n003-clean'),
            lambda p: p['records'][0].update(note_id='n007', id='n007-clean'),
            lambda p: p['records'].reverse(),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                self.check_changed_plan(mutate)

    def test_nonfinite_unbounded_and_changed_settings_fail(self):
        mutations = [
            lambda p: p['options'].update(retries=1),
            lambda p: p['options'].update(threads=2.0),
            lambda p: p['options'].update(language='auto'),
            lambda p: p['options'].update(timeout_seconds=3600),
            lambda p: p['options'].update(spoken_punctuation_formatting=True),
            lambda p: p['records'][0]['audio'].update(duration_seconds=91, frames=91 * 16000),
            lambda p: p['records'][0]['audio'].update(bytes=100_000_000),
            lambda p: p['selection'].update(total_seconds=121),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                self.check_changed_plan(mutate)
        for payload in (b'{"seconds":NaN}', b'{"seconds":Infinity}', b'{"id":1,"id":2}'):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                evaluate.decode(payload)

    def test_source_receipt_refuses_modified_or_untracked_components(self):
        paths = ['scripts/evaluate_dictation.py', 'scripts/fetch_portable_inputs.py',
                 'modules/aegisarchive/portable/__init__.py',
                 'modules/aegisarchive/portable/transcription.py',
                 'modules/aegisarchive/portable/local_assets.py',
                 'modules/aegisarchive/portable/transcribe-lock.json']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in paths:
                path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('committed fixture\n')
            def git(*args):
                return subprocess.run(['git', *args], cwd=root, capture_output=True, check=True)
            git('init', '--quiet'); git('add', '.')
            git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                'commit', '--quiet', '-m', 'Local evidence fixture')
            with patch.object(evaluate, 'ROOT', root):
                clean = evaluate.source_receipt()
                self.assertEqual(set(clean['files']), set(paths))
                (root / paths[2]).write_text('edited imported initializer, same HEAD\n')
                with self.assertRaisesRegex(ValueError, 'not_clean_and_tracked'):
                    evaluate.source_receipt()
                (root / paths[2]).write_text('committed fixture\n')
                git('rm', '--cached', '--', paths[0])
                with self.assertRaisesRegex(ValueError, 'not_clean_and_tracked'):
                    evaluate.source_receipt()


class EvidenceContractTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.inputs = self.directory / 'inputs'
        self.inputs.mkdir()
        for name in ('audio', 'references', 'third_party'):
            (self.inputs / name).mkdir()
        self.plan = json.loads(PLAN.read_text())
        self.references = []
        for record in self.plan['records']:
            reference = {key: record[key] for key in
                         ('id', 'note_id', 'condition', 'split', 'row_index', 'note_type', 'specialty', 'voice')}
            reference.update(script='alpha beta', terms=[{'kind': 'fixture', 'accept': ['alpha']},
                                                        {'kind': 'fixture', 'accept': ['beta']}])
            encoded = evaluate.canonical(reference)
            path = self.inputs / 'references' / (record['id'] + '.json')
            path.write_bytes(encoded)
            record.update(reference_sha256=evaluate.digest(path), reference_bytes=len(encoded), term_count=2)
            audio = self.inputs / 'audio' / (record['id'] + '.wav')
            with wave.open(str(audio), 'wb') as stream:
                stream.setparams((1, 2, 16000, 1600, 'NONE', 'not compressed'))
                stream.writeframes(b'\x01\x00' * 1600)
            record['audio'] = file_pin(audio) | {'frames': 1600, 'duration_seconds': 0.1,
                                                'sample_rate': 16000, 'channels': 1, 'sample_width': 2}
            self.references.append(reference)
        self.plan['selection']['total_seconds'] = 0.2
        # Mocked scoring boundary only; this is never substituted into the real plan.
        self.artifacts = []
        for pin in self.plan['artifacts']:
            path = self.inputs / pin['path']
            path.write_text('test bytes: no executable scorer\n', encoding='utf-8')
            self.artifacts.append(pin | file_pin(path))
        self.plan['artifacts'] = self.artifacts
        for pin in self.plan['local_notices']:
            (self.inputs / pin['path']).write_bytes((ROOT / pin['source']).read_bytes())
        self.save_input_receipt()
        self.binding = evaluate.bind_provider(
            SimpleNamespace(config=provider_config(self.plan, self.plan['models'][0]), manifest_sha256='a' * 64),
            self.plan['models'][0], self.plan, 'a' * 64)

    def save_input_receipt(self):
        evaluate.write_json(self.inputs / 'input-receipt.json', {
            'status': 'prepared', 'plan_sha256': PLAN_SHA, 'files': evaluate.input_files(self.plan)})

    def test_reference_and_audio_bytes_are_reverified_without_network(self):
        with patch.object(evaluate.urllib.request, 'urlopen', side_effect=AssertionError('network forbidden')):
            self.assertEqual(evaluate.verify_inputs(self.plan, PLAN_SHA, self.inputs), self.references)
        for name in ('references/n004-clean.json', 'audio/n004-clean.wav'):
            path = self.inputs / name
            original = path.read_bytes()
            path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, 'digest_mismatch'):
                evaluate.verify_inputs(self.plan, PLAN_SHA, self.inputs)
            path.write_bytes(original)

    def test_missing_extra_and_symlinked_inputs_fail(self):
        extra = self.inputs / 'unlisted.txt'
        extra.write_text('extra')
        with self.assertRaisesRegex(ValueError, 'file_set_mismatch'):
            evaluate.verify_inputs(self.plan, PLAN_SHA, self.inputs)
        extra.unlink()
        audio = self.inputs / 'audio/n004-clean.wav'
        data = audio.read_bytes(); audio.unlink()
        with self.assertRaisesRegex(ValueError, 'file_set_mismatch'):
            evaluate.verify_inputs(self.plan, PLAN_SHA, self.inputs)
        try:
            audio.symlink_to(self.inputs / 'audio/n009-clean.wav')
        except OSError:
            audio.write_bytes(data)
            return
        with self.assertRaisesRegex(ValueError, 'link_refused'):
            evaluate.verify_inputs(self.plan, PLAN_SHA, self.inputs)

    def test_metadata_requires_exact_revision_complete_reference_and_audio_origin(self):
        record = self.plan['records'][0]
        row = dict(self.references[0]); row.pop('split'); row.pop('row_index')
        url = ('https://datasets-server.huggingface.co/cached-assets/' + evaluate.DATASET + '/--/' +
               evaluate.REVISION + '/--/default/test/6/audio/audio.wav?temporary_signature=private')
        row['audio'] = [{'src': url, 'type': 'audio/wav'}]
        document = {'rows': [{'row_idx': 6, 'truncated_cells': [], 'row': row}]}
        reference, actual = evaluate.metadata_audio_url(document, evaluate.REVISION, record)
        self.assertEqual(actual, url)
        self.assertNotIn(b'temporary_signature', reference)
        for revision in ('main', None, 'f' * 40):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                evaluate.metadata_audio_url(document, revision, record)
        mutations = [
            lambda d: d['rows'][0].update(truncated_cells=['script']),
            lambda d: d['rows'][0].update(row_idx=18),
            lambda d: d['rows'][0]['row'].update(script='changed'),
            lambda d: d['rows'][0]['row']['audio'][0].update(src=url.replace('datasets-server.huggingface.co', 'elsewhere.invalid')),
            lambda d: d['rows'][0]['row']['audio'][0].update(src=url.replace(evaluate.REVISION, 'main')),
            lambda d: d['rows'].append(copy.deepcopy(d['rows'][0])),
        ]
        for index, mutate in enumerate(mutations):
            changed = copy.deepcopy(document); mutate(changed)
            with self.subTest(index=index), self.assertRaises(ValueError):
                evaluate.metadata_audio_url(changed, evaluate.REVISION, record)

    def test_acquisition_failure_keeps_receipt_without_signed_url_or_retry(self):
        destination = self.directory / 'failed-prepare'
        acquire = Mock(side_effect=OSError('https://private.invalid/?temporary_signature=secret'))
        with patch.object(evaluate, 'acquire_metadata', acquire), \
                patch.object(evaluate, 'load_module', return_value=SimpleNamespace(fetch=Mock())), \
                self.assertRaises(OSError):
            evaluate.prepare_inputs(self.plan, PLAN_SHA, destination)
        acquire.assert_called_once()
        receipt = (destination / 'input-receipt.json').read_text()
        self.assertEqual(json.loads(receipt)['status'], 'failed')
        self.assertNotIn('secret', receipt)
        self.assertNotIn('temporary_signature', receipt)

    def test_provider_manifest_model_source_and_settings_binding(self):
        model = self.plan['models'][0]
        mutations = [
            lambda c: c['engine'].update(revision='f' * 40),
            lambda c: c['engine']['source'].update(sha256='f' * 64),
            lambda c: c['model'].update(revision='f' * 40),
            lambda c: c['provenance'].update(model_preset='whisper-turbo-q8'),
            lambda c: c['assets']['transcription_model'].update(sha256='f' * 64),
            lambda c: c['files']['weights'].update(bytes=1),
            lambda c: c.update(target='windows-x86_64'),
        ]
        for index, mutate in enumerate(mutations):
            config = provider_config(self.plan, model); mutate(config)
            with self.subTest(index=index), self.assertRaises(ValueError):
                evaluate.bind_provider(SimpleNamespace(config=config, manifest_sha256='a' * 64),
                                       model, self.plan, 'a' * 64)
        with self.assertRaisesRegex(ValueError, 'manifest_mismatch'):
            evaluate.bind_provider(SimpleNamespace(config=provider_config(self.plan, model), manifest_sha256='b' * 64),
                                   model, self.plan, 'a' * 64)

    def test_wrong_source_model_mutation_and_malformed_adapter_outputs_fail(self):
        record = self.plan['records'][0]
        value = adapter_result(record, self.binding)
        self.assertEqual(evaluate.check_output(value, record, self.binding), '')
        mutations = [
            lambda v: v['source'].update(sha256='f' * 64),
            lambda v: v['engine'].update(model_sha256='f' * 64),
            lambda v: v['engine'].update(manifest_sha256='f' * 64),
            lambda v: v['options'].update(threads=4),
            lambda v: v.update(text='semantic replacement'),
            lambda v: v.update(raw_text={'unexpected': 'object'}),
            lambda v: v.update(agentic=True),
            lambda v: v.update(review_required=False),
            lambda v: v.update(segments=[{'start': float('nan'), 'end': 0.1, 'text': ''}]),
            lambda v: v.update(segments=[{'start': 0, 'end': float('inf'), 'text': ''}]),
            lambda v: v.update(segments=[{'start': 0, 'end': 2, 'text': ''}]),
            lambda v: v.update(extra=float('nan')),
        ]
        for index, mutate in enumerate(mutations):
            changed = copy.deepcopy(value); mutate(changed)
            with self.subTest(index=index), self.assertRaises((ValueError, TypeError)):
                evaluate.check_output(changed, record, self.binding)

    def test_duplicate_retry_missing_failed_and_nonfinite_result_rows(self):
        rows = [{'id': record['id'], 'attempt': 1, 'status': 200, 'text': '', 'seconds': 1.0}
                for record in self.plan['records']]
        self.assertEqual(evaluate.validate_rows(rows, self.plan['records']), 0)
        failed = copy.deepcopy(rows)
        failed[0].update(status=500, error='provider_failed')
        self.assertEqual(evaluate.validate_rows(failed, self.plan['records']), 1)
        variants = [rows[:1], rows + [rows[0]], [rows[0], rows[0]], list(reversed(rows)),
                    [rows[0] | {'attempt': 2}, rows[1]], [rows[0] | {'seconds': float('nan')}, rows[1]],
                    [rows[0] | {'seconds': float('inf')}, rows[1]], [rows[0] | {'seconds': -1}, rows[1]],
                    [rows[0] | {'status': '200'}, rows[1]], [failed[0] | {'text': 'partial'}, rows[1]]]
        for index, variant in enumerate(variants):
            with self.subTest(index=index), self.assertRaises(ValueError):
                evaluate.validate_rows(variant, self.plan['records'])

    def test_wrong_scorer_bytes_rejected_before_any_code_execution(self):
        path = self.inputs / evaluate.SCORER
        path.write_bytes(path.read_bytes() + b'changed')
        with patch.object(evaluate, 'ARTIFACTS', self.artifacts), \
                patch.object(evaluate, 'load_module') as load, self.assertRaisesRegex(ValueError, 'file_pin'):
            evaluate.score_results(self.plan, self.inputs, self.directory, self.references)
        load.assert_not_called()

    def test_existing_or_source_output_directory_is_refused(self):
        for path in (self.inputs, ROOT / 'evaluation-test-output-must-not-exist'):
            with self.subTest(path=str(path)), self.assertRaisesRegex(ValueError, 'choose_new_external'):
                evaluate.new_external(path)

    def run_mocked_evaluation(self, failure=None):
        calls = []
        artifacts, plan = self.artifacts, self.plan
        source = {'revision': '1' * 40, 'files': {'fixture': '2' * 64}}

        class FakeProvider:
            def __init__(self, manifest, *, expected_sha256):
                self.model = next(item for item in plan['models'] if item['preset'] == str(manifest))
                self.config = provider_config(plan, self.model)
                self.manifest_sha256 = expected_sha256

            def transcribe(self, audio, **options):
                record = next(item for item in plan['records'] if item['id'] == audio.stem)
                calls.append((self.model['preset'], record['id'], options))
                if failure == 'provider' and len(calls) == 1:
                    raise RuntimeError('provider diagnostic must not appear in receipts')
                binding = evaluate.bind_provider(self, self.model, plan, self.manifest_sha256)
                value = adapter_result(record, binding)
                if failure == 'malformed' and len(calls) == 1:
                    value['source']['sha256'] = 'f' * 64
                return value

            def verify_all(self):
                return {'ok': True}

        scorer = SimpleNamespace(norm=Mock(return_value=' '), found=Mock(return_value=False))
        output = self.directory / 'output'
        manifests = {preset: (preset, ('a' if index == 0 else 'b') * 64)
                     for index, preset in enumerate(evaluate.PRESETS)}
        with patch.object(evaluate, 'Transcriber', FakeProvider), \
                patch.object(evaluate, 'source_receipt', return_value=source), \
                patch.object(evaluate, 'ARTIFACTS', artifacts), \
                patch.object(evaluate, 'load_module', return_value=scorer), \
                patch.object(evaluate, 'run_tool', return_value='mocked upstream scorer output\n'), \
                patch.object(evaluate.urllib.request, 'urlopen', side_effect=AssertionError('network forbidden')):
            if failure:
                with self.assertRaisesRegex(ValueError, 'provider_failures_retained'):
                    evaluate.evaluate(plan, PLAN_SHA, self.inputs, manifests, output)
            else:
                evaluate.evaluate(plan, PLAN_SHA, self.inputs, manifests, output)
        return output, calls, scorer

    def test_zero_term_recall_completes_evidence_without_accuracy_pass(self):
        output, calls, scorer = self.run_mocked_evaluation()
        receipt = json.loads((output / 'evaluation.json').read_text())
        self.assertEqual(receipt['status'], 'completed')
        self.assertEqual(receipt['completed_attempts'], 4)
        self.assertIs(receipt['clinical_acceptance'], False)
        self.assertIsNone(receipt['accuracy_threshold'])
        self.assertEqual(receipt['models']['reference-tiny-en']['matched'], 0)
        self.assertEqual(receipt['models']['whisper-turbo-q8']['matched'], 0)
        self.assertEqual(len(calls), len(set((p, i) for p, i, _ in calls)))
        for _, _, settings in calls:
            self.assertEqual({k: settings[k] for k in ('language', 'threads', 'timestamps', 'timeout')},
                             {'language': 'en', 'threads': 2, 'timestamps': 'segment', 'timeout': 600})
        self.assertEqual(scorer.found.call_count, 8)
        self.assertEqual(len(list((output / 'raw').rglob('*.json'))), 4)

    def test_provider_failure_is_retained_once_and_makes_evaluation_fail(self):
        output, calls, _ = self.run_mocked_evaluation('provider')
        receipt = json.loads((output / 'evaluation.json').read_text())
        self.assertEqual(receipt['status'], 'failed')
        self.assertEqual(receipt['provider_failures'], 1)
        self.assertEqual(len(calls), 4)
        rows = [json.loads(line) for line in (output / 'results/reference-tiny-en.jsonl').read_text().splitlines()]
        self.assertEqual(rows[0]['status'], 500)
        self.assertEqual(rows[0]['attempt'], 1)
        self.assertEqual(rows[0]['text'], '')
        self.assertNotIn('provider diagnostic', json.dumps(receipt))
        self.assertEqual(len(list((output / 'raw').rglob('*.json'))), 3)

    def test_malformed_provider_success_remains_a_failed_row(self):
        output, calls, _ = self.run_mocked_evaluation('malformed')
        rows = [json.loads(line) for line in (output / 'results/reference-tiny-en.jsonl').read_text().splitlines()]
        self.assertEqual(rows[0]['error'], 'invalid_provider_result')
        self.assertEqual(rows[0]['status'], 500)
        self.assertEqual(len(calls), 4)

    def test_invalid_audio_preserves_failure_receipt_before_any_inference(self):
        (self.inputs / 'audio/n004-clean.wav').write_bytes(b'wrong recording')
        output = self.directory / 'rejected-output'
        with patch.object(evaluate, 'Transcriber') as provider, self.assertRaises(ValueError):
            evaluate.evaluate(self.plan, PLAN_SHA, self.inputs, {}, output)
        provider.assert_not_called()
        receipt = json.loads((output / 'evaluation.json').read_text())
        self.assertEqual(receipt['completed_attempts'], 0)
        self.assertEqual(receipt['failure_stage'], 'input_verification')
        self.assertIs(receipt['evidence_complete'], False)


if __name__ == '__main__':
    unittest.main()
