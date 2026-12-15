import copy
from contextlib import ExitStack, contextmanager
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('paired_qualification_test', ROOT / 'scripts/qualify_dictation_workbench.py')
qualify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qualify)


class PairQualificationTests(unittest.TestCase):
    """Fictional files and mocked native execution test evidence refusal only."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='paired qualification tests ')
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        self.archive = self.root / 'workbench.zip'
        self.archive.write_bytes(b'fictional archive')
        self.archive_sha = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.output = self.root / 'receipt.json'
        self.dictate = self.root / 'dictate with spaces'
        self.speech = self.dictate / 'runtime/speech/manifest.json'
        self.speech.parent.mkdir(parents=True)
        self.revision = 'a' * 40
        self.package_sha, self.dictate_sha = 'b' * 64, 'c' * 64
        self.runtime = {'version': '3.15.3', 'entrypoint': 'python.exe'}
        self.target = 'windows-amd64'
        self.manifest = {'engine': {'revision': 'd' * 40}, 'model': {'id': 'fictional', 'revision': 'e' * 40},
                         'assets': {'transcribe': {'sha256': 'f' * 64},
                                    'transcription_model': {'sha256': '1' * 64}}}
        self.speech.write_text(json.dumps(self.manifest), encoding='utf-8')
        self.speech_sha = hashlib.sha256(self.speech.read_bytes()).hexdigest()
        (self.dictate / 'manifest.json').write_text(json.dumps({'runtime': self.runtime}), encoding='utf-8')
        self.audio = self.root / 'public-fixture.wav'
        self.audio.write_bytes(b'fictional fixed audio')
        self.fixture = {'url': 'https://example.invalid/fixture.wav', 'bytes': self.audio.stat().st_size,
                        'sha256': hashlib.sha256(self.audio.read_bytes()).hexdigest()}
        self.core_inventory = {'target': self.target, 'version': self.runtime['version'],
                               'manifest_sha256': self.package_sha, 'revisions': {'workbench': self.revision}}
        self.dictate_inventory = {'target': self.target, 'source_revision': self.revision,
                                  'manifest_sha256': self.dictate_sha}
        self.document = {'transcription': {'agentic': False, 'review_required': True,
            'purpose': 'documentation-transcription', 'raw_text': qualify.standalone.REFERENCE_PHRASE,
            'source': {'sha256': self.fixture['sha256'], 'duration_seconds': 11},
            'engine': {'name': 'transcribe.cpp', 'revision': self.manifest['engine']['revision'],
                       'manifest_sha256': self.speech_sha,
                       'model_sha256': self.manifest['assets']['transcription_model']['sha256'],
                       'executable_sha256': self.manifest['assets']['transcribe']['sha256'],
                       'model': self.manifest['model']},
            'options': {'language': 'en', 'timestamps': 'auto', 'threads': 2},
            'segments': [{'start': 0, 'end': 10}]},
            'document': {'reviewed': False, 'text': qualify.standalone.REFERENCE_PHRASE}}
        self.core_result = {'target': self.target, 'python': '3.15.3', 'runtime_sha256': '2' * 64,
            'manifest_sha256': self.package_sha, 'artifact_sha256': self.archive_sha,
            'revisions': {'workbench': self.revision}, 'relocated_with_spaces': True, 'sqlite_fts5': True,
            'launcher': 'passed', 'archive_help': 'passed', 'knowledge_fixture': 'passed',
            'motion_fixture': 'passed', 'forge_effect_and_nonreplay': 'passed',
            'package_inventory_after': 'passed', 'scope': 'fictional_core_test'}
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        for target, name, value in (
                (qualify.builder, 'native_target', lambda: self.target),
                (qualify.builder, 'runtime_spec', lambda target: self.runtime),
                (qualify.standalone, 'FIXTURE', self.fixture)):
            self.stack.enter_context(patch.object(target, name, value))
        self.core_verify = self.stack.enter_context(patch.object(
            qualify.builder, 'verify_package', return_value=self.core_inventory))
        self.dictate_verify = self.stack.enter_context(patch.object(
            qualify.standalone.bundle, 'verify_package', return_value=self.dictate_inventory))
        self.extract = self.stack.enter_context(patch.object(qualify.builder.archive_packaging, 'extract'))
        self.core_qualify = self.stack.enter_context(patch.object(qualify.core, 'qualify', return_value=self.core_result))
        self.stack.enter_context(patch.object(qualify.core, 'windows_command',
            side_effect=lambda interpreter, launcher, *arguments: [str(launcher), *map(str, arguments)]))
        self.run = self.stack.enter_context(patch.object(qualify.standalone, 'run', side_effect=self.fake_run))
        self.fetch = self.stack.enter_context(patch.object(qualify.standalone.inputs, 'fetch',
            side_effect=lambda url, sha, target: target.write_bytes(self.audio.read_bytes())))

    def fake_run(self, command, environment, stage):
        self.assertEqual(stage, 'workbench_dictation_dispatch')
        self.assertEqual(command[1:3], ['dictate', '--manifest'])
        self.assertEqual(command[3], str(self.speech))
        self.assertIn(self.speech_sha, command)
        self.assertEqual(command[6:11], ['--threads', '2', '--timeout', '300', 'transcribe'])
        self.assertEqual(environment['HOME'], environment['USERPROFILE'])
        self.assertNotIn('AEGIS_DATA_ROOT', environment)
        Path(command[command.index('--output') + 1]).write_text(json.dumps(self.document), encoding='utf-8')
        return {'review_required': True}

    def call(self, **kwargs):
        return qualify.qualify(self.archive, self.archive_sha, self.package_sha, self.dictate,
                               self.dictate_sha, self.revision, self.output, **kwargs)

    def test_pair_uses_existing_core_and_actual_dispatch_contract(self):
        result = self.call(audio=self.audio)
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['asset_manifest_sha256'], self.speech_sha)
        self.assertEqual(result['timed_segments'], 1)
        self.assertTrue(all(result['checks'].values()))
        self.assertEqual(result['domain_accuracy'], 'not_evaluated')
        self.assertFalse(result['release_qualified'])
        self.assertEqual(self.core_qualify.call_count, 1)
        self.assertEqual(self.run.call_count, 1)
        self.fetch.assert_not_called()
        self.assertEqual(self.core_verify.call_count, 2)
        self.assertEqual(self.dictate_verify.call_count, 2)
        self.assertNotIn(qualify.standalone.REFERENCE_PHRASE, self.output.read_text(encoding='utf-8'))
        self.assertFalse(any(path.name.startswith('workbench dictation ') for path in self.root.iterdir()))

    def test_source_target_and_runtime_mismatch_precede_execution(self):
        changes = [('source_revision', '0' * 40), ('target', 'linux-x86_64')]
        for key, value in changes:
            with self.subTest(key=key):
                changed = self.dictate_inventory | {key: value}
                with self.assertRaises(ValueError):
                    qualify.check_pair(self.core_inventory, changed, self.runtime, self.revision)
        with self.assertRaisesRegex(ValueError, 'runtime_pin'):
            qualify.check_pair(self.core_inventory, self.dictate_inventory, self.runtime | {'version': '3.15.2'}, self.revision)
        self.dictate_verify.return_value = self.dictate_inventory | {'source_revision': '0' * 40}
        with self.assertRaisesRegex(ValueError, 'source_revision'):
            self.call()
        self.core_qualify.assert_not_called()
        self.run.assert_not_called()
        self.assertEqual(json.loads(self.output.read_text())['status'], 'failed')

    def test_engine_and_settings_binding_cannot_be_replaced_by_matching_words(self):
        for section, key, value in [('engine', 'manifest_sha256', '0' * 64),
                                    ('engine', 'executable_sha256', '0' * 64),
                                    ('engine', 'revision', '0' * 40),
                                    ('engine', 'model', {'id': 'another'}),
                                    ('options', 'threads', 4), ('options', 'language', 'fr')]:
            document = copy.deepcopy(self.document)
            document['transcription'][section][key] = value
            with self.subTest(section=section, key=key), self.assertRaisesRegex(ValueError, 'identity_mismatch'):
                qualify.check_dispatch(document, self.manifest, self.speech_sha)

    def test_wrong_archive_never_reaches_core_or_dispatch(self):
        self.archive.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'archive_digest'):
            self.call()
        self.core_qualify.assert_not_called()
        self.run.assert_not_called()

    def test_only_exact_fixed_fixture_is_accepted(self):
        self.audio.write_bytes(b'another recording')
        with self.assertRaisesRegex(ValueError, 'only_pinned_public_fixture'):
            self.call(audio=self.audio)
        self.run.assert_not_called()

    def test_downloaded_fixture_is_rechecked_before_execution(self):
        self.fetch.side_effect = lambda url, sha, target: target.write_bytes(b'wrong fixture')
        with self.assertRaisesRegex(ValueError, 'only_pinned_public_fixture'):
            self.call()
        self.run.assert_not_called()

    def test_changed_inventory_keeps_completed_dispatch_failed(self):
        self.dictate_verify.side_effect = [self.dictate_inventory, self.dictate_inventory | {'files': 999}]
        with self.assertRaisesRegex(ValueError, 'paired_inventory_changed'):
            self.call(audio=self.audio)
        result = json.loads(self.output.read_text())
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['stage'], 'post_execution_inventory')
        self.assertTrue(result['checks']['workbench_launcher_shared_assets_unreviewed_transcription'])
        self.assertNotIn('qualification_scratch_removed', result['checks'])

    def test_cleanup_failure_cannot_publish_success_or_raw_error(self):
        original = tempfile.TemporaryDirectory

        @contextmanager
        def failing_cleanup(**kwargs):
            with original(**kwargs) as directory:
                yield directory
            raise OSError('private diagnostic text')

        with patch.object(qualify.tempfile, 'TemporaryDirectory', failing_cleanup):
            with self.assertRaises(OSError):
                self.call(audio=self.audio)
        result = json.loads(self.output.read_text())
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['stage'], 'scratch_cleanup')
        self.assertNotIn('private diagnostic text', self.output.read_text())

    def test_existing_receipt_is_never_overwritten(self):
        self.output.write_bytes(b'prior evidence')
        with self.assertRaisesRegex(ValueError, 'choose_new_external_receipt'):
            self.call()
        self.assertEqual(self.output.read_bytes(), b'prior evidence')
        self.dictate_verify.assert_not_called()


if __name__ == '__main__':
    unittest.main()
