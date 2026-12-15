import copy
import importlib.util
import json
from pathlib import Path
import tempfile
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


if __name__ == '__main__':
    unittest.main()
