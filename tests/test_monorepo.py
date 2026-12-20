"""Regression for one repository, four normal tracked module trees."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('workbench', ROOT / 'workbench.py')
w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)


class MonorepoTests(unittest.TestCase):
    def test_required_security_jobs_execute_scans(self):
        workflow = (ROOT / '.github/workflows/security.yml').read_text(encoding='utf-8')
        secrets, rest = workflow.split('\n  gitleaks:\n', 1)[1].split('\n  codeql:\n', 1)
        self.assertIn('fetch-depth: 0', secrets)
        self.assertIn('scripts/install_gitleaks.py --destination', secrets)
        self.assertIn('gitleaks" git --log-opts=\'--full-history -m HEAD\'', secrets)
        self.assertIn('--redact=100', secrets)
        self.assertIn('--config=.gitleaks.toml', secrets)
        codeql = rest.split('\n  opengrep:\n', 1)[0]
        self.assertIn('language: [python, javascript-typescript]', codeql)
        self.assertIn('github/codeql-action/analyze@', codeql)
        self.assertIn('upload: never', codeql)
        self.assertIn('scripts/sarif_gate.py sarif-results/*.sarif', codeql)
        self.assertNotIn('github/codeql-action/upload-sarif@', codeql)
        self.assertNotIn('continue-on-error', secrets + codeql)

    def test_tree_identity_and_dirty_checkout_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp).resolve()
            def git(*args):
                return subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()
            git('init', '-q')
            git('config', 'user.name', 'Synthetic test')
            git('config', 'user.email', 'synthetic@example.invalid')
            suite = w.config()
            (repo/'suite.json').write_text(json.dumps(suite))
            for module in suite['modules'].values():
                path = repo/module['path']; path.mkdir(parents=True)
                (path/'source.py').write_text('print(1)\n')
            git('add', '.'); git('commit', '-qm', 'Fixture')
            with patch.object(w, 'ROOT', repo):
                result = w.verify()
                self.assertTrue(result['ok'], result)
                self.assertEqual(result['mode'], 'monorepo_trees')
                for name, module in suite['modules'].items():
                    self.assertEqual(result['revisions'][name], git('rev-parse', 'HEAD:'+module['path']))
                code = repo/suite['modules']['forge']['path']/'source.py'
                code.write_text('print(2)\n')
                self.assertFalse(w.verify()['ok'])
                git('add', str(code))
                self.assertFalse(w.verify()['ok'])
                git('commit', '-qm', 'Reviewed update')
                self.assertTrue(w.verify()['ok'])
                (code.parent/'unexpected.py').write_text('print(3)\n')
                self.assertFalse(w.verify()['ok'])


if __name__ == '__main__': unittest.main()
