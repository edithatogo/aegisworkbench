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


class ChildFailureDiagnosticsTests(unittest.TestCase):
    def test_exact_cli_error_retains_safe_category_exit_and_failed_elapsed(self):
        for code, newline in (('transcription_timed_out', '\n'),
                              ('audio_requires_16khz_mono_pcm16_wav', '\r\n')):
            response = SimpleNamespace(returncode=2, stdout='',
                                       stderr='Transcription failed: ' + code + newline)
            with self.subTest(code=code), \
                    patch.object(qualify.subprocess, 'run', return_value=response) as launch, \
                    patch.object(qualify.time, 'monotonic', side_effect=[5.25, 305.75]), \
                    self.assertRaises(qualify.QualificationChildError) as raised:
                qualify.run(['synthetic-python'], {}, 'paired_cli_transcription')
            self.assertIsInstance(raised.exception, RuntimeError)
            self.assertEqual(raised.exception.observation(), {
                'exit_code': 2, 'elapsed_seconds': 300.5, 'child_error_code': code})
            self.assertEqual(str(raised.exception), 'paired_cli_transcription_failed_exit_2')
            self.assertEqual(launch.call_args.kwargs['timeout'], 600)
            self.assertFalse(launch.call_args.kwargs['check'])

    def test_unknown_private_oversized_or_non_cli_output_is_redacted(self):
        private = 'synthetic-private-marker'
        line = 'Transcription failed: transcription_timed_out\n'
        cases = [
            ('unknown_code', 2, '', 'Transcription failed: ' + private + '\n'),
            ('private_stdout', 2, private, line),
            ('wrong_exit', 3, '', line),
            ('extra_line', 2, '', line + private),
            ('prefix', 2, '', private + '\n' + line),
            ('extra_blank_line', 2, '', line + '\n'),
            ('oversized', 2, '', private * 30),
            ('json_is_not_cli_contract', 2, '', '{"error":"transcription_timed_out"}'),
            ('startup_refusal', 2, '', 'Dictation could not start. Check the package integrity and selected local assets.\n'),
        ]
        for name, exit_code, stdout, stderr in cases:
            response = SimpleNamespace(returncode=exit_code, stdout=stdout, stderr=stderr)
            with self.subTest(case=name), \
                    patch.object(qualify.subprocess, 'run', return_value=response), \
                    patch.object(qualify.time, 'monotonic', side_effect=[1.0, 2.25]), \
                    self.assertRaises(qualify.QualificationChildError) as raised:
                qualify.run([private], {'SYNTHETIC_SECRET': private}, 'paired_cli_transcription')
            self.assertEqual(raised.exception.observation(), {
                'exit_code': exit_code, 'elapsed_seconds': 1.25,
                'child_error_code': 'unclassified_child_failure'})
            self.assertNotIn(private, str(raised.exception) + json.dumps(vars(raised.exception)))
            self.assertFalse(hasattr(raised.exception, 'stdout'))
            self.assertFalse(hasattr(raised.exception, 'stderr'))

    def test_successful_json_and_unparsed_stdout_are_unchanged(self):
        for parse, stdout, expected in ((True, '{"review_required":true}', {'review_required': True}),
                                        (False, 'line one\nline two\n', 'line one\nline two\n')):
            response = SimpleNamespace(returncode=0, stdout=stdout, stderr='ignored synthetic diagnostic')
            with self.subTest(parse=parse), patch.object(qualify.subprocess, 'run', return_value=response):
                self.assertEqual(qualify.run(['synthetic-python'], {}, 'bundled_runtime', parse=parse), expected)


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

    def test_full_browser_evidence_requires_download_checks_and_explicit_synthetic_scope(self):
        complete = {'browser_sandbox': True, 'fixture_sha256': qualify.FIXTURE['sha256'],
                    'manifest_sha256': 'a' * 64, 'acceptance_scope': qualify.BROWSER_ACCEPTANCE_SCOPE,
                    'checks': sorted(qualify.BROWSER_WORKFLOW_CHECKS), 'native_asr_requests': 1,
                    'synthetic_asr_responses': 1, 'external_requests': 0, 'page_errors': 0}
        self.assertTrue(qualify.browser_binding_matches(complete, 'a' * 64, qualify.BROWSER_ACCEPTANCE_SCOPE))
        for mutation in ({'checks': complete['checks'][:-1]}, {'native_asr_requests': 0},
                         {'synthetic_asr_responses': 0}, {'page_errors': 1}):
            with self.subTest(mutation=mutation):
                self.assertFalse(qualify.browser_binding_matches(complete | mutation, 'a' * 64,
                                                                qualify.BROWSER_ACCEPTANCE_SCOPE))


class WindowsObservationTests(unittest.TestCase):
    sid = 'S-1-5-21-1-2-3-1001'

    def token(self):
        return {'platform': 'Windows', 'identity_sid': self.sid,
                'windows_standard_user': 'candidate_non_admin', 'admin_membership': False,
                'elevated_admin': False, 'medium_integrity': True}

    def acl(self):
        rule = {'sid': self.sid, 'access': 'Allow', 'rights': 197055,
                'inherited': True, 'inherit_only': False}
        return {'identity_sid': self.sid, 'paths': [{'label': 'cli_export', 'owner_sid': self.sid,
                'protected': False, 'sddl': 'synthetic descriptor', 'rules': [rule]}]}

    def test_standard_user_check_binds_identity_and_all_token_observations(self):
        qualify.require_standard_user(self.token(), self.sid)
        for key, value in [('identity_sid', self.sid + '0'), ('platform', 'Linux'),
                           ('admin_membership', True), ('admin_membership', None),
                           ('elevated_admin', True), ('medium_integrity', False),
                           ('windows_standard_user', 'not_established')]:
            with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, 'token_not_established'):
                qualify.require_standard_user(self.token() | {key: value}, self.sid)

    def test_private_inherited_acl_observation_keeps_its_limits(self):
        result = qualify.summarize_windows_acls(self.acl(), ['cli_export'], self.sid)
        self.assertIs(result['private_dacl'], True)
        self.assertIs(result['targets'][0]['protected'], False)
        self.assertEqual(result['targets'][0]['rules'][0]['principal'], 'current_user')
        self.assertEqual(result['transient_audio_file_dacls'], 'not_observed')
        self.assertEqual(result['effective_access_matrix'], 'not_evaluated')
        self.assertEqual(result['targets'][0]['rules'][0]['trustee_sid'], self.sid)

    def test_owner_rights_is_bound_to_current_owner_for_direct_and_inherited_aces(self):
        for inherited in (False, True):
            observed = self.acl()
            observed['paths'][0]['rules'][0].update(sid='S-1-3-4', inherited=inherited)
            with self.subTest(inherited=inherited):
                result = qualify.summarize_windows_acls(observed, ['cli_export'], self.sid)
                self.assertIs(result['private_dacl'], True)
                rule = result['targets'][0]['rules'][0]
                self.assertEqual(rule['principal'], 'owner_rights')
                self.assertEqual(rule['trustee_sid'], 'S-1-3-4')
                self.assertEqual(result['targets'][0]['owner'], 'current_user')

    def test_owner_rights_never_grants_unbound_owner_or_inapplicable_access(self):
        for owner in ('S-1-5-18', 'S-1-5-32-544', self.sid + '0', None):
            observed = self.acl()
            observed['paths'][0]['owner_sid'] = owner
            observed['paths'][0]['rules'][0]['sid'] = 'S-1-3-4'
            with self.subTest(owner=owner):
                self.assertIs(qualify.summarize_windows_acls(observed, ['cli_export'], self.sid)['private_dacl'], False)
        for mutation in ({'inherit_only': True}, {'access': 'Deny'}, {'rights': 0},
                         {'sid': 'S-1-3-0'}, {'sid': 'S-1-1-0'}):
            observed = self.acl()
            observed['paths'][0]['rules'][0].update(sid='S-1-3-4')
            observed['paths'][0]['rules'][0].update(mutation)
            with self.subTest(mutation=mutation):
                self.assertIs(qualify.summarize_windows_acls(observed, ['cli_export'], self.sid)['private_dacl'], False)

    def test_owner_rights_cannot_hide_additional_broad_or_unknown_allow(self):
        for additional in ('S-1-1-0', 'S-1-3-0', 'S-1-5-32-545', self.sid + '0'):
            observed = self.acl()
            rule = observed['paths'][0]['rules'][0]
            rule['sid'] = 'S-1-3-4'
            observed['paths'][0]['rules'].append(rule | {'sid': additional})
            with self.subTest(additional=additional):
                result = qualify.summarize_windows_acls(observed, ['cli_export'], self.sid)
                self.assertIs(result['private_dacl'], False)
                self.assertEqual(result['targets'][0]['rules'][1]['trustee_sid'], additional)

    def test_broad_allow_acl_or_unknown_owner_is_not_private(self):
        for mutation in ('allow_everyone', 'owner', 'no_user_access'):
            observed = self.acl()
            path = observed['paths'][0]
            if mutation == 'allow_everyone':
                path['rules'].append(path['rules'][0] | {'sid': 'S-1-1-0'})
            elif mutation == 'owner':
                path['owner_sid'] = 'S-1-1-0'
            else:
                path['rules'][0]['inherit_only'] = True
            with self.subTest(mutation=mutation):
                self.assertIs(qualify.summarize_windows_acls(observed, ['cli_export'], self.sid)['private_dacl'], False)

    def test_acl_receipt_cannot_substitute_identity_missing_target_or_empty_dacl(self):
        for mutation in ('identity', 'target', 'empty', 'duplicate'):
            observed = self.acl()
            if mutation == 'identity':
                observed['identity_sid'] = self.sid + '0'
            elif mutation == 'target':
                observed['paths'][0]['label'] = 'other_file'
            elif mutation == 'empty':
                observed['paths'][0]['rules'] = []
            else:
                observed['paths'].append(copy.deepcopy(observed['paths'][0]))
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                qualify.summarize_windows_acls(observed, ['cli_export'], self.sid)

    def test_dumpbin_requires_actual_dependency_section_and_does_not_parse_paths(self):
        output = ('Dump of file C:\\not_an_import.dll\r\n\r\n'
                  '  Image has the following dependencies:\r\n\r\n'
                  '    KERNEL32.dll\r\n    api-ms-win-crt-runtime-l1-1-0.dll\r\n'
                  '    kernel32.DLL\r\n\r\n  Summary\r\n')
        self.assertEqual(qualify.declared_dll_imports(output),
                         ['api-ms-win-crt-runtime-l1-1-0.dll', 'kernel32.dll'])
        for invalid in ('KERNEL32.dll', 'error: missing image',
                        'Image has the following dependencies:\n  not_a_library'):
            with self.subTest(output=invalid), self.assertRaises(ValueError):
                qualify.declared_dll_imports(invalid)

    def test_import_observation_binds_actual_tool_and_native_bytes_without_claiming_closure(self):
        stdout = b'  Image has the following dependencies:\r\n    KERNEL32.dll\r\n'
        with tempfile.TemporaryDirectory() as directory:
            native, tool = Path(directory) / 'native.exe', Path(directory) / 'dumpbin.exe'
            native.write_bytes(b'synthetic native'); tool.write_bytes(b'synthetic inspection tool')
            process = SimpleNamespace(returncode=0, stdout=stdout)
            with patch.object(qualify.subprocess, 'run', return_value=process) as launch:
                result = qualify.observe_native_imports(native, tool, {})
            self.assertEqual(result['executable_sha256'], hashlib.sha256(native.read_bytes()).hexdigest())
            self.assertEqual(result['tool_sha256'], hashlib.sha256(tool.read_bytes()).hexdigest())
            self.assertEqual(result['stdout_sha256'], hashlib.sha256(stdout).hexdigest())
            self.assertEqual(result['dependency_closure'], 'not_established')
            self.assertEqual(launch.call_args.kwargs['env']['VSLANG'], '1033')

            def mutate(*_args, **_kwargs):
                native.write_bytes(b'changed during observation')
                return process

            with patch.object(qualify.subprocess, 'run', side_effect=mutate), \
                    self.assertRaisesRegex(ValueError, 'input_changed'):
                qualify.observe_native_imports(native, tool, {})

    def test_explicit_windows_profile_refuses_non_windows_and_retains_failed_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            archive, output = Path(directory) / 'synthetic.zip', Path(directory) / 'receipt.json'
            archive.write_bytes(b'synthetic archive')
            with patch.object(qualify, 'os', SimpleNamespace(name='posix')), \
                    patch.object(qualify.bundle.portable.archive_packaging, 'extract') as extract, \
                    self.assertRaisesRegex(ValueError, 'profile_inputs_required'):
                qualify.qualify(archive, hashlib.sha256(archive.read_bytes()).hexdigest(), 'a' * 64, output,
                    node='synthetic-node', windows_standard_user=True, expected_user_sid=self.sid,
                    source_revision='b' * 40, dumpbin='unused', audio='unused')
            extract.assert_not_called()
            result = json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(result['scope'], qualify.STANDARD_USER_SCOPE)
            self.assertEqual(result['status'], 'failed')
            self.assertEqual(result['stage'], 'windows_standard_user_token')
            self.assertEqual(result['physical_microphone'], 'not_evaluated')

    def test_native_inventory_observes_each_library_and_keeps_unaccounted_imports(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            names = ('transcribe-cli.exe', 'transcribe.dll', 'ggml-cpu-x64.dll')
            files = {}
            for name in names:
                relative = 'transcribe/bin/' + name
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(name.encode())
                files[relative] = {'sha256': hashlib.sha256(target.read_bytes()).hexdigest()}
            manifest = {'files': files, 'assets': {'transcribe': {'path': 'transcribe/bin/transcribe-cli.exe'}}}

            def observe(path, *_args):
                imports = ['kernel32.dll']
                if path.name == 'transcribe-cli.exe':
                    imports.append('transcribe.dll')
                if path.name == 'ggml-cpu-x64.dll':
                    imports.append('unprepared-runtime.dll')
                return {'executable_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                        'declared_dll_imports': imports}

            with patch.object(qualify, 'observe_native_imports', side_effect=observe) as inspect:
                result = qualify.observe_native_inventory(root / 'manifest.json', manifest, 'unused', {})
            self.assertEqual(inspect.call_count, 3)
            self.assertEqual(result['binary_count'], 3)
            self.assertIs(result['declared_import_names_accounted'], False)
            self.assertEqual(result['unaccounted_import_names'], ['unprepared-runtime.dll'])
            self.assertEqual(result['loaded_module_paths'], 'not_observed')
            self.assertEqual(result['clean_windows_installation'], 'not_qualified')

            files['transcribe/bin/transcribe.dll']['sha256'] = 'a' * 64
            with patch.object(qualify, 'observe_native_imports', side_effect=observe), \
                    self.assertRaisesRegex(ValueError, 'not_bound_to_native_inventory'):
                qualify.observe_native_inventory(root / 'manifest.json', manifest, 'unused', {})

    def test_import_inspection_alone_does_not_request_a_standard_user_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            archive, output = Path(directory) / 'fixture.zip', Path(directory) / 'receipt.json'
            archive.write_bytes(b'synthetic archive')
            with patch.object(qualify, 'os', SimpleNamespace(name='posix')), \
                    self.assertRaisesRegex(ValueError, 'native_import_observation_requires_windows'):
                qualify.qualify(archive, hashlib.sha256(archive.read_bytes()).hexdigest(), 'a' * 64,
                                output, node='synthetic-node', dumpbin='unused')
            result = json.loads(output.read_text())
            self.assertEqual(result['scope'], 'hosted_public_fixture_software_only')
            self.assertNotIn('standard_user', result)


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
                browser_sandbox=True, fixture_sha256=fixture['sha256'],
                checks=[] if probe else sorted(qualify.BROWSER_WORKFLOW_CHECKS),
                native_asr_requests=1, synthetic_asr_responses=1, external_requests=0, page_errors=0,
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
