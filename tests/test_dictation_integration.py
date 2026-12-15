"""Workbench composes the same fixed dictation interface; no parallel engine."""
import importlib.util
from pathlib import Path
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dictation_workbench', ROOT / 'workbench.py')
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)


class DictationIntegration(unittest.TestCase):
    def test_workbench_forwards_exact_arguments_without_loading_suite_services(self):
        main = Mock(return_value=0)
        args = ['--manifest', '/selected/manifest.json', '--expect-manifest', 'a' * 64, 'serve']
        with patch.object(w, 'verify', return_value={'ok': True}), \
                patch.object(w, 'archive_import', return_value=types.SimpleNamespace(main=main)) as imported, \
                patch.object(w, 'data_root') as data, patch.object(w, 'module_owner') as owner:
            self.assertEqual(w.main(['dictate', *args]), 0)
        main.assert_called_once_with(args)
        imported.assert_called_once_with('dictation_server')
        data.assert_not_called()
        owner.assert_not_called()

    def test_integrity_failure_prevents_transcriber_import(self):
        with patch.object(w, 'verify', return_value={'ok': False}), \
                patch.object(w, 'archive_import') as imported:
            with self.assertRaisesRegex(ValueError, 'suite_integrity_failed'):
                w.main(['dictate', 'serve'])
        imported.assert_not_called()


if __name__ == '__main__':
    unittest.main()
