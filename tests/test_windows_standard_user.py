"""Token and dependency boundaries; actual Windows execution is a separate Actions check."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('standard_user_preflight_test', ROOT / 'scripts/standard_user_preflight.py')
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)

USER = '"disposable","S-1-5-21-1-2-3-1001"\n'
GROUPS = ('"Users","Alias","S-1-5-32-545","Enabled group"\n'
          '"Medium Mandatory Level","Label","S-1-16-8192","Mandatory group"\n')


class StandardUserPreflightTests(unittest.TestCase):
    def test_medium_user_requires_both_real_identity_and_non_admin_membership(self):
        result = preflight.token_from_whoami(GROUPS, USER, False)
        self.assertEqual(result['windows_standard_user'], 'candidate_non_admin')
        self.assertEqual(result['identity_sid'], 'S-1-5-21-1-2-3-1001')
        self.assertIs(result['medium_integrity'], True)
        self.assertIs(result['admin_membership'], False)

    def test_filtered_administrator_is_refused_despite_unelevated_token(self):
        groups = GROUPS + '"Administrators","Alias","S-1-5-32-544","Group used for deny only"\n'
        result = preflight.token_from_whoami(groups, USER, False)
        self.assertIs(result['admin_membership'], True)
        self.assertEqual(result['windows_standard_user'], 'not_established')

    def test_missing_failed_or_ambiguous_observation_is_never_a_pass(self):
        cases = [(GROUPS, USER, True), (GROUPS, USER, None), ('', USER, False),
                 (GROUPS.replace('S-1-16-8192', 'S-1-16-12288'), USER, False),
                 (GROUPS, '', False), (GROUPS, USER + USER, False),
                 ('Access denied', USER, False), ('"unterminated', USER, False)]
        for groups, user, elevated in cases:
            with self.subTest(groups=groups, user=user, elevated=elevated):
                self.assertEqual(preflight.token_from_whoami(groups, user, elevated)['windows_standard_user'],
                                 'not_established')

    def test_names_or_attributes_cannot_spoof_sid_fields(self):
        spoofed = GROUPS.replace('"Users"', '"S-1-5-32-544"')
        self.assertIs(preflight.token_from_whoami(spoofed, USER, False)['admin_membership'], False)
        malformed = GROUPS.replace('"S-1-5-32-545"', '"description S-1-5-32-545"')
        self.assertIsNone(preflight.token_from_whoami(malformed, USER, False)['admin_membership'])

    def test_token_only_does_not_load_workbench_or_search_agent_tools(self):
        with patch.object(preflight, 'observe_token', return_value={'platform': 'Windows'}), \
                patch.object(preflight.importlib.util, 'spec_from_file_location', side_effect=AssertionError('Workbench import')), \
                patch.object(preflight.shutil, 'which', side_effect=AssertionError('Tool discovery')):
            result = preflight.readiness_report(token_only=True)
        self.assertNotIn('application', result)
        self.assertNotIn('tools', result)
        self.assertIs(result['sandbox_qualified'], False)

    def test_default_workbench_report_keeps_application_and_tool_checks(self):
        verification = {'ok': True, 'revisions': {'workbench': 'a' * 40}}
        workbench = SimpleNamespace(verify=lambda: verification)
        specification = SimpleNamespace(loader=SimpleNamespace(exec_module=lambda _module: None))
        with patch.object(preflight, 'observe_token', return_value={'platform': 'Windows'}), \
                patch.object(preflight.importlib.util, 'spec_from_file_location', return_value=specification), \
                patch.object(preflight.importlib.util, 'module_from_spec', return_value=workbench), \
                patch.object(preflight.shutil, 'which', return_value=None):
            result = preflight.readiness_report()
        self.assertEqual(result['application'], verification)
        self.assertIn('git', result['tools'])
        self.assertIn('llama-cli', result['tools'])
        self.assertIs(result['native_execution_qualified'], False)


if __name__ == '__main__':
    unittest.main()
