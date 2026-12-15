import copy
from contextlib import ExitStack
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('qualify_dictation_test', ROOT / 'scripts/qualify_dictation.py')
qualify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qualify)


class QualificationReceiptTests(unittest.TestCase):
    def setUp(self):
        self.document = {'transcription': {'agentic': False, 'review_required': True,
            'purpose': 'documentation-transcription', 'raw_text': qualify.REFERENCE_PHRASE,
            'source': {'sha256': 'a' * 64, 'duration_seconds': 11},
            'engine': {'model_sha256': 'b' * 64}, 'segments': [{'start': 0, 'end': 10}]},
            'document': {'reviewed': False, 'text': qualify.REFERENCE_PHRASE}}

    def test_exact_reference_preserves_unreviewed_source_binding(self):
        self.assertEqual(qualify.check_transcript(self.document, 'a' * 64, 'b' * 64), 1)

    def test_matching_phrase_cannot_hide_wrong_source_model_or_review_state(self):
        mutations = [('source', 'sha256', 'c' * 64), ('engine', 'model_sha256', 'c' * 64)]
        for section, key, value in mutations:
            changed = copy.deepcopy(self.document)
            changed['transcription'][section][key] = value
            with self.subTest(section=section), self.assertRaises(ValueError):
                qualify.check_transcript(changed, 'a' * 64, 'b' * 64)
        self.document['document']['reviewed'] = True
        with self.assertRaises(ValueError):
            qualify.check_transcript(self.document, 'a' * 64, 'b' * 64)

    def test_edit_or_missing_reference_is_not_native_transcription_evidence(self):
        self.document['document']['text'] = 'A generated replacement'
        with self.assertRaises(ValueError):
            qualify.check_transcript(self.document, 'a' * 64, 'b' * 64)
        self.document['document']['text'] = self.document['transcription']['raw_text'] = 'Other words'
        with self.assertRaises(ValueError):
            qualify.check_transcript(self.document, 'a' * 64, 'b' * 64)

    def test_reference_timings_must_exist_and_fit_audio(self):
        for segments in ([], [{'start': None, 'end': None}], [{'start': 5, 'end': 4}], [{'start': 0, 'end': 50}]):
            self.document['transcription']['segments'] = segments
            with self.subTest(segments=segments), self.assertRaises(ValueError):
                qualify.check_transcript(self.document, 'a' * 64, 'b' * 64)


class QualificationFailureReceiptTests(unittest.TestCase):
    """Exercise failure bookkeeping with synthetic providers, never browser acceptance."""

    def exercise_failure(self, *, browser_failed=False, cleanup_failed=False):
        target = qualify.bundle.portable.native_target()
        version = qualify.bundle.portable.runtime_spec(target)['version']
        metadata = {'target': target, 'source_revision': 'c' * 40,
                    'engine_revision': 'd' * 40, 'model': 'synthetic-test-model',
                    'manifest_sha256': 'e' * 64}
        fixture_bytes = b'synthetic qualification fixture'
        fixture = {'url': 'https://example.invalid/synthetic.wav',
                   'sha256': hashlib.sha256(fixture_bytes).hexdigest(), 'bytes': len(fixture_bytes)}
        scratch_paths = []

        class ScratchProbe(tempfile.TemporaryDirectory):
            def __enter__(self):
                directory = super().__enter__()
                scratch_paths.append(Path(directory))
                return directory

            def __exit__(self, *args):
                result = super().__exit__(*args)
                if cleanup_failed:
                    raise OSError('synthetic_scratch_cleanup_failure')
                return result

        def extract(_archive, package):
            speech = package / qualify.bundle.SPEECH_MANIFEST
            speech.parent.mkdir(parents=True)
            speech.write_text(json.dumps({'assets': {'transcription_model': {'sha256': 'b' * 64}}}),
                              encoding='utf-8')

        def native(command, environment, stage, **_options):
            if stage == 'bundled_runtime':
                return {'python': version, 'executable': str(command[0])}
            self.assertEqual(stage, 'launcher_transcription')
            document = {'transcription': {'agentic': False, 'review_required': True,
                'purpose': 'documentation-transcription', 'raw_text': qualify.REFERENCE_PHRASE,
                'source': {'sha256': fixture['sha256'], 'duration_seconds': 11},
                'engine': {'model_sha256': 'b' * 64}, 'segments': [{'start': 0, 'end': 10}]},
                'document': {'reviewed': False, 'text': qualify.REFERENCE_PHRASE}}
            output = Path(environment['TMP']).parent / 'unreviewed.json'
            output.write_text(json.dumps(document), encoding='utf-8')
            output.chmod(0o600)
            return {'review_required': True}

        browser_diagnostic = {}

        def browser(command, **_options):
            browser_diagnostic.update(status='failed' if browser_failed else 'passed',
                browser_sandbox=True, fixture_sha256=fixture['sha256'], checks=[],
                manifest_sha256=command[command.index('--expect-manifest') + 1])
            if browser_failed:
                browser_diagnostic.update(stage='browser_launch', failure='browser_runtime_unavailable')
            path = Path(command[command.index('--receipt') + 1])
            path.write_text(json.dumps(browser_diagnostic), encoding='utf-8')
            return SimpleNamespace(returncode=int(browser_failed), stdout='', stderr='')

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            archive, output = root / 'synthetic.archive', root / 'receipt.json'
            archive.write_bytes(b'synthetic archive')
            archive_sha = qualify.bundle.portable.digest(archive)
            with ExitStack() as mocks:
                mocks.enter_context(patch.object(qualify, 'FIXTURE', fixture))
                mocks.enter_context(patch.object(qualify.tempfile, 'TemporaryDirectory', ScratchProbe))
                mocks.enter_context(patch.object(qualify.bundle.portable.archive_packaging, 'extract', side_effect=extract))
                mocks.enter_context(patch.object(qualify.bundle, 'verify_package', return_value=metadata))
                mocks.enter_context(patch.object(qualify.inputs, 'fetch',
                    side_effect=lambda _url, _sha, path: path.write_bytes(fixture_bytes)))
                mocks.enter_context(patch.object(qualify, 'run', side_effect=native))
                browser_run = mocks.enter_context(patch.object(qualify.subprocess, 'run', side_effect=browser))
                error = OSError if cleanup_failed else ValueError
                message = 'synthetic_scratch_cleanup_failure' if cleanup_failed else 'browser_receipt_unverified'
                with self.assertRaisesRegex(error, message):
                    qualify.qualify(archive, archive_sha, metadata['manifest_sha256'], output, node='synthetic-node')
                browser_run.assert_called_once()
            self.assertEqual(len(scratch_paths), 1)
            self.assertFalse(scratch_paths[0].exists())
            return json.loads(output.read_text(encoding='utf-8')), browser_diagnostic

    def test_scratch_cleanup_failure_never_publishes_passed_receipt(self):
        receipt, _ = self.exercise_failure(cleanup_failed=True)
        self.assertEqual(receipt['status'], 'failed')
        self.assertEqual(receipt['stage'], 'scratch_cleanup')
        self.assertTrue(receipt['checks']['unchanged_inventory_after_execution'])

    def test_failed_browser_diagnostic_survives_scratch_cleanup(self):
        receipt, diagnostic = self.exercise_failure(browser_failed=True)
        self.assertEqual(receipt['status'], 'failed')
        self.assertEqual(receipt['stage'], 'browser')
        self.assertEqual(receipt['browser'], diagnostic)
        self.assertEqual(receipt['browser']['failure'], 'browser_runtime_unavailable')
        self.assertNotIn('rendered_browser_import_review_export_and_synthetic_capture', receipt['checks'])
        self.assertNotIn('unchanged_inventory_after_execution', receipt['checks'])


if __name__ == '__main__':
    unittest.main()
