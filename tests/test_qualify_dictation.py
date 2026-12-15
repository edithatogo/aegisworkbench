import copy
from contextlib import ExitStack, nullcontext
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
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

    def exercise_qualification(self, *, browser_failed=False, cleanup_failed=False,
                               short_cleanup_failed=False, probe_failed=True,
                               full_scope=qualify.BROWSER_ACCEPTANCE_SCOPE):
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
                if cleanup_failed and Path(self.name).name.startswith('dictation qualification '):
                    raise OSError('synthetic_scratch_cleanup_failure')
                if short_cleanup_failed and Path(self.name).name.startswith('ad-'):
                    raise OSError('synthetic_browser_temp_cleanup_failure')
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
        self.browser_calls = []

        def browser(command, **_options):
            probe = '--launch-probe' in command
            failed = probe_failed if probe else browser_failed
            self.browser_calls.append((probe, Path(_options['env']['TMPDIR'])))
            observation = dict(status='failed' if failed else 'passed',
                browser_sandbox=True, fixture_sha256=fixture['sha256'], checks=[],
                manifest_sha256=command[command.index('--expect-manifest') + 1],
                acceptance_scope='browser_launch_only' if probe else full_scope)
            if failed:
                observation.update(stage='browser_launch', failure='browser_temporary_path_too_long'
                                   if probe else 'browser_runtime_unavailable')
            if not probe:
                browser_diagnostic.update(observation)
            path = Path(command[command.index('--receipt') + 1])
            path.write_text(json.dumps(observation), encoding='utf-8')
            return SimpleNamespace(returncode=int(failed), stdout='', stderr='')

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
                if cleanup_failed or short_cleanup_failed:
                    error = 'synthetic_scratch_cleanup_failure' if cleanup_failed else 'synthetic_browser_temp_cleanup_failure'
                    expectation = self.assertRaisesRegex(OSError, error)
                elif browser_failed or full_scope != qualify.BROWSER_ACCEPTANCE_SCOPE:
                    expectation = self.assertRaisesRegex(ValueError, 'browser_receipt_unverified')
                else:
                    expectation = nullcontext()
                with expectation:
                    qualify.qualify(archive, archive_sha, metadata['manifest_sha256'], output, node='synthetic-node')
                linux = sys.platform.startswith('linux')
                self.assertEqual(browser_run.call_count, 2 if linux else 1)
                self.assertEqual([probe for probe, _ in self.browser_calls], [True, False] if linux else [False])
            self.assertEqual(len(scratch_paths), 2 if linux else 1)
            for path in scratch_paths:
                self.assertFalse(path.exists())
            return json.loads(output.read_text(encoding='utf-8')), browser_diagnostic

    def test_scratch_cleanup_failure_never_publishes_passed_receipt(self):
        receipt, _ = self.exercise_qualification(cleanup_failed=True)
        self.assertEqual(receipt['status'], 'failed')
        self.assertEqual(receipt['stage'], 'scratch_cleanup')
        self.assertTrue(receipt['checks']['unchanged_inventory_after_execution'])

    def test_failed_browser_diagnostic_survives_scratch_cleanup(self):
        receipt, diagnostic = self.exercise_qualification(browser_failed=True)
        self.assertEqual(receipt['status'], 'failed')
        self.assertEqual(receipt['stage'], 'browser')
        self.assertEqual(receipt['browser'], diagnostic)
        self.assertEqual(receipt['browser']['failure'], 'browser_runtime_unavailable')
        self.assertNotIn('rendered_browser_import_review_export_and_synthetic_capture', receipt['checks'])
        self.assertNotIn('unchanged_inventory_after_execution', receipt['checks'])

    def test_successful_probe_cannot_replace_full_workflow_scope(self):
        receipt, _ = self.exercise_qualification(probe_failed=False, full_scope='browser_launch_only')
        self.assertEqual(receipt['status'], 'failed')
        self.assertEqual(receipt['stage'], 'browser')
        self.assertEqual(receipt['browser']['status'], 'passed')
        self.assertNotIn('rendered_browser_import_review_export_and_synthetic_capture', receipt['checks'])

    @unittest.skipUnless(sys.platform.startswith('linux'), 'Linux private browser temp strategy')
    def test_long_temp_probe_is_preserved_separately_from_full_acceptance(self):
        receipt, _ = self.exercise_qualification()
        self.assertEqual(receipt['browser_launch_probe']['acceptance_scope'], 'browser_launch_only')
        self.assertEqual(receipt['browser_launch_probe']['status'], 'failed')
        self.assertEqual(receipt['browser_launch_probe']['failure'], 'browser_temporary_path_too_long')
        self.assertEqual(receipt['browser_launch_probe_exit_code'], 1)
        self.assertEqual(receipt['browser']['acceptance_scope'], qualify.BROWSER_ACCEPTANCE_SCOPE)
        self.assertEqual(receipt['browser_exit_code'], 0)
        self.assertEqual(receipt['status'], 'passed')
        self.assertEqual(receipt['browser_temp_strategy'], 'private_short_tmp')
        self.assertGreater(receipt['browser_launch_probe_temp_path_bytes'], receipt['browser_temp_path_bytes'])
        self.assertEqual(self.browser_calls[1][1].parent, Path('/tmp').resolve())
        self.assertTrue(self.browser_calls[1][1].name.startswith('ad-'))
        self.assertTrue(receipt['checks']['private_browser_temporary_directory_removed'])

    @unittest.skipUnless(sys.platform.startswith('linux'), 'Linux private browser temp strategy')
    def test_private_browser_temp_cleanup_failure_is_not_a_pass(self):
        receipt, _ = self.exercise_qualification(short_cleanup_failed=True)
        self.assertEqual(receipt['status'], 'failed')
        self.assertEqual(receipt['stage'], 'browser_temporary_cleanup')
        self.assertNotIn('private_browser_temporary_directory_removed', receipt['checks'])
        self.assertNotIn('unchanged_inventory_after_execution', receipt['checks'])


class BrowserLaunchProbeTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Existing Node development runtime required')
    def test_probe_never_starts_server_or_ui_and_classifies_socket_length(self):
        harness = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const util = require('node:util');
const [script, manifest, digest, audio, mode] = process.argv.slice(1);
let closed = false;
const playwright = {chromium: {async launch(options) {
  assert.equal(options.chromiumSandbox, true);
  assert.equal(options.channel, 'chrome');
  if (mode !== 'passed') throw Error(mode + ': /not_in_receipt');
  return {version: () => 'synthetic', async close() { closed = true; },
    async newContext() { throw Error('application_ui_must_not_start'); }};
}}};
const isolatedRequire = name => {
  if (name === 'node:child_process') return {spawn() { throw Error('server_must_not_start'); }};
  if (name === 'node:module') return {createRequire: () => () => playwright};
  if (name === 'node:util') return {...util, parseArgs: options => util.parseArgs({...options,
    args: ['--manifest', manifest, '--expect-manifest', digest, '--audio', audio, '--channel', 'chrome', '--launch-probe']})};
  return require(name);
};
vm.runInNewContext(fs.readFileSync(script, 'utf8'), {require: isolatedRequire,
  __filename: script, __dirname: path.dirname(script), URL, setTimeout, clearTimeout,
  process: {env: {}, platform: process.platform, arch: process.arch, version: process.version},
  console: {log(text) {
    const receipt = JSON.parse(text);
    if (receipt.status === 'passed') assert.equal(closed, true);
    process.stdout.write(text + '\n');
  }}}, {filename: script});
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest, audio = root / 'manifest.json', root / 'synthetic.wav'
            manifest.write_bytes(b'{}')
            audio.write_bytes(b'RIFF' + b'\0' * 4 + b'WAVE' + b'\0' * 40)
            digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
            for mode in ('passed', 'Socket path too long', 'AF_UNIX path too long', 'singleton ENAMETOOLONG'):
                with self.subTest(mode=mode):
                    result = subprocess.run([shutil.which('node'), '-e', harness,
                        str(ROOT / 'scripts/dictation_browser_acceptance.cjs'), str(manifest), digest, str(audio), mode],
                        capture_output=True, text=True, timeout=15, check=True)
                    receipt = json.loads(result.stdout)
                    self.assertEqual(receipt['acceptance_scope'], 'browser_launch_only')
                    self.assertEqual(receipt['fixture_sha256'], hashlib.sha256(audio.read_bytes()).hexdigest())
                    self.assertEqual(receipt['manifest_sha256'], digest)
                    self.assertNotIn('not_in_receipt', result.stdout)
                    if mode == 'passed':
                        self.assertEqual(receipt['status'], 'passed')
                        self.assertEqual(receipt['checks'], ['browser_launch'])
                    else:
                        self.assertEqual(receipt['status'], 'failed')
                        self.assertEqual(receipt['stage'], 'browser_launch')
                        self.assertEqual(receipt['failure'], 'browser_temporary_path_too_long')
                        self.assertEqual(receipt['checks'], [])


if __name__ == '__main__':
    unittest.main()
