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
spec = importlib.util.spec_from_file_location('cpu_comparison_test', ROOT / 'scripts/compare_dictation_cpu.py')
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)


class ComparisonContract(unittest.TestCase):
    def pair(self):
        baseline = {'target': 'windows-amd64', 'engine': {'revision': 'a' * 40},
                    'model': {'revision': 'b' * 40}, 'provenance': {'cpu_profile': 'conservative'},
                    'assets': {'transcription_model': {'sha256': 'c' * 64}}}
        candidate = copy.deepcopy(baseline)
        candidate['provenance']['cpu_profile'] = 'windows-dispatch'
        candidate['provenance']['source_patches'] = comparison.bundle.transcribe_provider.source_patch_records('windows-dispatch')
        return baseline, candidate

    def test_different_model_source_target_or_profile_cannot_be_a_cpu_comparison(self):
        comparison.require_comparable(*self.pair())
        changes = [('engine', 'revision', 'd' * 40), ('model', 'revision', 'd' * 40),
                   ('provenance', 'cpu_profile', 'conservative')]
        for section, key, value in changes:
            baseline, candidate = self.pair()
            candidate[section][key] = value
            with self.subTest(section=section), self.assertRaises(ValueError):
                comparison.require_comparable(baseline, candidate)
        baseline, candidate = self.pair()
        candidate['assets']['transcription_model']['sha256'] = 'd' * 64
        with self.assertRaises(ValueError):
            comparison.require_comparable(baseline, candidate)
        baseline, candidate = self.pair()
        candidate['target'] = 'linux-x86_64'
        with self.assertRaises(ValueError):
            comparison.require_comparable(baseline, candidate)

    def test_source_patch_declarations_cannot_hide_a_different_prepared_recipe(self):
        for selected, declaration in ((0, [{'id': 'unexpected'}]), (1, []), (1, [{'id': 'unreviewed'}])):
            pair = self.pair()
            pair[selected]['provenance']['source_patches'] = declaration
            with self.subTest(selected=selected, declaration=declaration), self.assertRaisesRegex(ValueError, 'source_patch_mismatch'):
                comparison.require_comparable(*pair)

    def test_non_windows_failure_preserves_receipt_without_starting_inference(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'comparison.json'
            with patch.object(comparison.platform, 'system', return_value='Linux'), \
                    patch.object(comparison.qualification, 'run') as run, \
                    self.assertRaisesRegex(ValueError, 'requires_native_windows'):
                comparison.compare(root / 'package', 'a' * 64, root / 'baseline/manifest.json',
                                   'b' * 64, root / 'dumpbin.exe', output)
            run.assert_not_called()
            receipt = json.loads(output.read_text())
            self.assertEqual(receipt['status'], 'failed')
            self.assertEqual(receipt['failed_stage'], 'inputs')
            self.assertEqual(receipt['attempts'], [])
            self.assertEqual(receipt['domain_accuracy'], 'not_evaluated')

    def test_failed_conservative_child_retains_diagnostic_and_never_starts_second_attempt(self):
        fixture_bytes = b'synthetic public-fixture substitute'
        fixture = {'url': 'https://example.invalid/synthetic.wav', 'bytes': len(fixture_bytes),
                   'sha256': hashlib.sha256(fixture_bytes).hexdigest()}
        baseline, candidate = self.pair()
        response = SimpleNamespace(returncode=2, stdout='',
                                   stderr='Transcription failed: transcription_timed_out\n')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'comparison.json'
            with ExitStack() as mocks:
                mocks.enter_context(patch.object(comparison.platform, 'system', return_value='Windows'))
                mocks.enter_context(patch.object(comparison.platform, 'machine', return_value='AMD64'))
                mocks.enter_context(patch.dict(comparison.os.environ, {'SystemRoot': str(root / 'synthetic-system')}))
                mocks.enter_context(patch.object(comparison.bundle, 'verify_package',
                    return_value={'source_revision': 'c' * 40}))
                mocks.enter_context(patch.object(comparison.bundle.portable, 'digest', return_value='d' * 64))
                mocks.enter_context(patch.object(comparison.bundle, 'speech_manifest', side_effect=[candidate, baseline]))
                mocks.enter_context(patch.object(comparison.qualification, 'FIXTURE', fixture))
                mocks.enter_context(patch.object(comparison.qualification.inputs, 'fetch',
                    side_effect=lambda _url, _sha, path: path.write_bytes(fixture_bytes)))
                imports = mocks.enter_context(patch.object(comparison.qualification, 'observe_native_inventory',
                    return_value={'declared_import_names_accounted': True}))
                launch = mocks.enter_context(patch.object(comparison.qualification.subprocess, 'run', return_value=response))
                mocks.enter_context(patch.object(comparison.time, 'monotonic', side_effect=[10.0, 11.0, 311.125]))
                with self.assertRaisesRegex(comparison.qualification.QualificationChildError,
                                            'paired_cli_transcription_failed_exit_2'):
                    comparison.compare(root / 'package', 'a' * 64, root / 'baseline/manifest.json',
                                       'b' * 64, root / 'dumpbin.exe', output)
            result = json.loads(output.read_text())
            diagnostic = {'exit_code': 2, 'elapsed_seconds': 300.125,
                          'child_error_code': 'transcription_timed_out'}
            self.assertEqual(result['status'], 'failed')
            self.assertEqual(result['failed_stage'], 'conservative_transcription')
            self.assertEqual(result['error_type'], 'QualificationChildError')
            self.assertEqual(result['child_failure'], diagnostic)
            self.assertEqual(len(result['attempts']), 1)
            attempt = result['attempts'][0]
            self.assertEqual(attempt['cpu_profile'], 'conservative')
            self.assertEqual(attempt['status'], 'failed')
            self.assertEqual(attempt['child_failure'], diagnostic)
            self.assertNotIn('full_cli_seconds', attempt)
            self.assertEqual(result['settings']['timeout_seconds'], 300)
            self.assertEqual(launch.call_count, 1)
            self.assertEqual(imports.call_count, 1)
            self.assertEqual(launch.call_args.kwargs['timeout'], 600)
            command = launch.call_args.args[0]
            self.assertEqual(command[command.index('--timeout') + 1], '300')
            self.assertNotIn('observed_seconds_difference', result)
            self.assertEqual(list(root.glob('dictation cpu comparison *')), [])


if __name__ == '__main__':
    unittest.main()
