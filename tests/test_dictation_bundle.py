# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Profile separation and tamper refusal; fictional files do not qualify a runtime."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dictation_builder', ROOT / 'scripts/dictation_bundle.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class DictationDistribution(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.provider_root = self.root / 'provider'
        self.provider_root.mkdir()
        self.assets = self.provider_root / 'transcribe-assets.json'
        payload = {
            'transcribe/bin/transcribe-cli': b'fictional executable, never launched',
            'transcribe/models/reference.gguf': b'GGUF fictional model, never loaded',
            **{'transcribe/licenses/' + name: b'fictional notice for profile test' for name in builder.LICENSE_FILES},
        }
        self.files = {}
        for name, content in payload.items():
            path = self.provider_root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            self.files[name] = {'sha256': hashlib.sha256(content).hexdigest(), 'bytes': len(content)}
        self.manifest = {
            'schema_version': 1, 'profile': 'transcribe-only', 'target': 'linux-x86_64',
            'engine': {'name': 'transcribe.cpp', 'revision': 'a' * 40,
                       'source': {'url': 'https://example.invalid/reviewed-source', 'sha256': 'c' * 64}},
            'model': {'id': 'fictional-test/reference', 'license': 'MIT', 'revision': 'd' * 40},
            'assets': {
                'transcribe': {'path': 'transcribe/bin/transcribe-cli',
                               'sha256': self.files['transcribe/bin/transcribe-cli']['sha256']},
                'transcription_model': {'path': 'transcribe/models/reference.gguf',
                                        'sha256': self.files['transcribe/models/reference.gguf']['sha256']},
            },
            'files': self.files,
        }
        self.reseal_provider()

    def reseal_provider(self):
        self.assets.write_text(json.dumps(self.manifest, sort_keys=True) + '\n', encoding='utf-8')
        self.expected = builder.portable.digest(self.assets)

    def core_fixture(self, target, archive, licences, destination):
        """Only this pre-existing builder boundary is stubbed, never its verifier."""
        destination = Path(destination)
        for name in (*builder.APP_FILES, 'workbench.py', 'extensions.py',
                     'modules/aegis-forge/forge.py', 'modules/aegisarchive/mcp/server.py',
                     'modules/aegisarchive/portable/intelligence.py', '.agents/skills/example.md'):
            path = destination / 'application' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('fictional source fixture\n', encoding='utf-8')
        runtime = destination / 'runtime' / 'python' / ('python.exe' if target == 'windows-amd64' else 'bin/python3')
        runtime.parent.mkdir(parents=True)
        runtime.write_bytes(b'fictional interpreter, never launched')
        record = {'schema_version': 1, 'format': 'aegis-workbench-portable/1',
                  'target': target, 'runtime': builder.portable.runtime_spec(target),
                  'revisions': {'workbench': 'b' * 40}, 'files': builder.portable.package_files(destination)}
        (destination / 'manifest.json').write_text(json.dumps(record), encoding='utf-8')
        return {'ok': True}

    def build(self, destination=None, target='linux-x86_64'):
        destination = destination or self.root / 'package'
        with patch.object(builder.portable, 'build_package', side_effect=self.core_fixture) as existing:
            result = builder.build_package(target, 'runtime-input', 'licence-input', self.assets,
                                           self.expected, destination)
        self.assertEqual(existing.call_count, 1)
        return destination, result

    def windows_dispatch_fixture(self):
        old = 'transcribe/bin/transcribe-cli'
        new = old + '.exe'
        (self.provider_root / old).rename(self.provider_root / new)
        self.files[new] = self.files.pop(old)
        self.manifest['assets']['transcribe']['path'] = new
        self.manifest['target'] = 'windows-amd64'
        self.manifest['provenance'] = {
            'cpu_profile': 'windows-dispatch',
            'source_patches': builder.transcribe_provider.source_patch_records('windows-dispatch'),
        }
        for name in builder.transcribe_provider.WINDOWS_DISPATCH_DLLS:
            relative = 'transcribe/bin/' + name
            path = self.provider_root / relative
            path.write_bytes(b'fictional native dependency, never loaded')
            self.files[relative] = {'sha256': builder.portable.digest(path), 'bytes': path.stat().st_size}
        self.reseal_provider()

    def test_windows_dispatch_copies_only_complete_hash_bound_cpu_dependencies(self):
        self.windows_dispatch_fixture()
        package, result = self.build(target='windows-amd64')
        self.assertEqual(result['cpu_profile'], 'windows-dispatch')
        native = (package / builder.SPEECH_MANIFEST).parent / 'transcribe/bin'
        self.assertEqual({path.name for path in native.iterdir()},
                         set(builder.transcribe_provider.native_filenames('windows-amd64', 'windows-dispatch')))
        for path in native.iterdir():
            self.assertEqual(builder.portable.digest(path), self.files['transcribe/bin/' + path.name]['sha256'])
        (native / 'ggml-cpu-x64.dll').write_bytes(b'altered dependency')
        with self.assertRaises(ValueError):
            builder.verify_package(package, result['manifest_sha256'])

    def test_windows_dispatch_missing_baseline_or_extra_dll_is_refused_before_assembly(self):
        self.windows_dispatch_fixture()
        baseline = self.files.pop('transcribe/bin/ggml-cpu-x64.dll')
        self.reseal_provider()
        with patch.object(builder.portable, 'build_package') as existing:
            with self.assertRaisesRegex(ValueError, 'native_inventory_missing'):
                builder.build_package('windows-amd64', 'unused', 'unused', self.assets, self.expected,
                                      self.root / 'missing')
            existing.assert_not_called()
        self.files['transcribe/bin/ggml-cpu-x64.dll'] = baseline
        extra = self.provider_root / 'transcribe/bin/unreviewed.dll'
        extra.write_bytes(b'unreviewed')
        self.files['transcribe/bin/unreviewed.dll'] = {'sha256': builder.portable.digest(extra), 'bytes': 10}
        self.reseal_provider()
        with self.assertRaisesRegex(ValueError, 'extra_payload_forbidden'):
            builder.speech_manifest(self.assets, self.expected, 'windows-amd64')

    def test_dispatch_cannot_omit_or_relabel_its_reviewed_source_patch(self):
        self.windows_dispatch_fixture()
        for patches in ([], [{'id': 'unreviewed'}], None):
            with self.subTest(patches=patches):
                self.manifest['provenance']['source_patches'] = patches
                self.reseal_provider()
                with patch.object(builder.portable, 'build_package') as existing:
                    with self.assertRaisesRegex(ValueError, 'native_source_patch_mismatch'):
                        builder.build_package('windows-amd64', 'unused', 'unused', self.assets,
                                              self.expected, self.root / 'unreviewed')
                    existing.assert_not_called()

    def test_dispatch_profile_cannot_be_omitted_or_used_for_another_platform(self):
        self.windows_dispatch_fixture()
        self.manifest.pop('provenance')
        self.reseal_provider()
        with self.assertRaisesRegex(ValueError, 'extra_payload_forbidden'):
            builder.speech_manifest(self.assets, self.expected, 'windows-amd64')
        self.manifest['provenance'] = {'cpu_profile': 'unknown'}
        self.reseal_provider()
        with self.assertRaisesRegex(ValueError, 'Unknown transcription CPU profile'):
            builder.speech_manifest(self.assets, self.expected, 'windows-amd64')
        self.manifest['provenance']['cpu_profile'] = 'windows-dispatch'
        self.manifest['target'] = 'linux-x86_64'
        self.manifest['assets']['transcribe']['path'] = 'transcribe/bin/transcribe-cli'
        self.reseal_provider()
        with self.assertRaisesRegex(ValueError, 'requires windows-amd64'):
            builder.speech_manifest(self.assets, self.expected, 'linux-x86_64')

    def test_builder_rejects_previous_patch_before_reading_inputs(self):
        with patch.object(builder.sys, 'version_info', (3, 15, 2)):
            with self.assertRaisesRegex(ValueError, 'python_3_15_3_required'):
                builder.build_package('windows-amd64', None, None, None, None, None)

    def test_profile_excludes_suite_and_reuses_existing_runtime_builder(self):
        package, result = self.build()
        self.assertTrue(result['ok'])
        self.assertEqual(result['domain_accuracy'], 'not_evaluated')
        actual = {p.relative_to(package / 'application').as_posix()
                  for p in (package / 'application').rglob('*') if p.is_file()}
        self.assertEqual(actual, set(builder.APP_FILES))
        self.assertFalse((package / 'application' / 'workbench.py').exists())
        self.assertFalse((package / 'application' / 'modules/aegisarchive/portable/intelligence.py').exists())
        self.assertEqual((package / builder.SPEECH_MANIFEST).read_bytes(), self.assets.read_bytes())
        launcher = (package / 'START_LINUX.sh').read_text()
        self.assertIn(' -I -B ', launcher)
        self.assertIn('--expect-manifest ' + self.expected, launcher)
        self.assertNotIn('workbench.py', launcher)

    def test_bad_asset_hash_and_target_refuse_before_runtime_preparation(self):
        destination = self.root / 'package'
        with patch.object(builder.portable, 'build_package') as existing:
            with self.assertRaisesRegex(ValueError, 'asset_manifest_digest_mismatch'):
                builder.build_package('linux-x86_64', 'unused', 'unused', self.assets, '0' * 64, destination)
            with self.assertRaisesRegex(ValueError, 'asset_profile_mismatch'):
                builder.build_package('windows-amd64', 'unused', 'unused', self.assets, self.expected, destination)
            existing.assert_not_called()
        self.assertFalse(destination.exists())

    def test_extra_roles_and_executables_refused_even_in_resealed_provider(self):
        self.manifest['assets']['generator'] = self.manifest['assets']['transcribe']
        self.reseal_provider()
        with self.assertRaisesRegex(ValueError, 'only_asr_assets'):
            builder.speech_manifest(self.assets, self.expected, 'linux-x86_64')
        del self.manifest['assets']['generator']
        extra = 'transcribe/bin/unrelated-tool'
        (self.provider_root / extra).write_bytes(b'fictional extra')
        self.files[extra] = {'sha256': builder.portable.digest(self.provider_root / extra), 'bytes': 15}
        self.reseal_provider()
        with self.assertRaisesRegex(ValueError, 'extra_payload_forbidden'):
            builder.speech_manifest(self.assets, self.expected, 'linux-x86_64')

    def test_missing_notice_and_changed_model_are_not_packaged(self):
        missing = 'transcribe/licenses/MODEL-LICENSE'
        self.files.pop(missing)
        self.reseal_provider()
        with self.assertRaisesRegex(ValueError, 'notices_missing'):
            builder.speech_manifest(self.assets, self.expected, 'linux-x86_64')
        self.files[missing] = {'sha256': builder.portable.digest(self.provider_root / missing),
                               'bytes': (self.provider_root / missing).stat().st_size}
        self.reseal_provider()
        (self.provider_root / 'transcribe/models/reference.gguf').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.build()
        self.assertFalse((self.root / 'package').exists())

    def test_relocated_package_and_archive_preserve_identity(self):
        package, result = self.build()
        relocated = self.root / 'relocated with spaces'
        shutil.copytree(package, relocated)
        self.assertEqual(builder.verify_package(relocated, result['manifest_sha256'])['manifest_sha256'],
                         result['manifest_sha256'])
        one, two = self.root / 'one.zip', self.root / 'two.zip'
        builder.portable.deterministic_zip(package, one)
        builder.portable.deterministic_zip(relocated, two)
        self.assertEqual(one.read_bytes(), two.read_bytes())

    def test_tampering_and_resealed_application_expansion_refused(self):
        package, result = self.build()
        app = package / 'application' / 'dictate.py'
        original = app.read_bytes()
        app.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'inventory_mismatch'):
            builder.verify_package(package, result['manifest_sha256'])
        app.write_bytes(original)
        (package / 'application' / 'workbench.py').write_bytes(b'forbidden extra')
        manifest_path = package / 'manifest.json'
        manifest = json.loads(manifest_path.read_text())
        manifest['files'] = builder.portable.package_files(package)
        manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'application_allowlist_mismatch'):
            builder.verify_package(package)
        with self.assertRaisesRegex(ValueError, 'manifest_digest_mismatch'):
            builder.verify_package(package, result['manifest_sha256'])

    def test_existing_destination_is_preserved(self):
        destination = self.root / 'package'
        destination.mkdir()
        (destination / 'keep').write_text('preserve')
        with self.assertRaisesRegex(ValueError, 'choose_new_dictation_destination'):
            self.build(destination)
        self.assertEqual((destination / 'keep').read_text(), 'preserve')

    def test_windows_launcher_binds_only_the_fixed_dictation_entrypoint(self):
        name, raw = builder.launcher('windows-amd64', self.expected)
        self.assertEqual(name, 'START_WINDOWS.cmd')
        self.assertIn(b'\r\n', raw)
        self.assertEqual(raw.count(b'application\\dictate.py'), 2)
        self.assertEqual(raw.count(self.expected.encode()), 2)
        self.assertNotIn(b'workbench.py', raw)


class CandidateReceipt(unittest.TestCase):
    """Exercise the wrapper with fictional data and no packaged execution."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.revision = 'a' * 40
        self.profile = 'windows-dispatch'

    def candidate(self, change=None):
        def encode(value):
            return json.dumps(value).encode()

        def digest(name):
            return hashlib.sha256(data[name]).hexdigest()

        def package(contents):
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, 'w') as archive:
                for name, value in contents.items():
                    archive.writestr(name, value)
            return stream.getvalue()

        binding = dict(run_id='15', run_attempt='1', trigger_revision='b' * 40,
                       cpu_profile=self.profile, model='test')
        provenance = dict(cpu_profile=self.profile, model_preset='test')
        speech = encode(dict(provenance=provenance))
        data = {'speech-manifest.json': speech, 'READ-ME-FIRST.txt': b'fixture',
                'source-binding.json': encode(dict(binding, application_revision=self.revision,
                                                   retain_windows_candidate=True))}
        licence = (b'Additional Conditions for this Windows binary build. Microsoft Distributable Code. '
                   b'Redistribution of the Windows binary build of the Python interpreter')
        for kind in ('dictate', 'workbench'):
            manifest = encode(dict(revisions={'workbench': self.revision}, kind=kind,
                                   runtime={'version': '3.15.3', 'entrypoint': 'python.exe'},
                                   files={'runtime/python/python.exe': {'sha256': '8' * 64}}))
            data[kind + '-manifest.json'] = manifest
            contents = {'manifest.json': manifest, 'runtime/python/LICENSE.txt': licence}
            if kind == 'dictate':
                contents[builder.SPEECH_MANIFEST] = speech
            data[kind + '-windows.zip'] = package(contents)
        asset = digest('speech-manifest.json')
        common = dict(status='passed', domain_accuracy='not_evaluated', source_revision=self.revision, target='windows-amd64',
                      asset_manifest_sha256=asset, cpu_profile=self.profile)
        build = dict(archive_sha256=digest('dictate-windows.zip'), manifest_sha256=digest('dictate-manifest.json'))
        data['qualification.json'] = encode(dict(
            common, **build, scope='hosted_public_fixture_software_only',
            physical_microphone='not_evaluated', managed_device_policy='not_evaluated',
            checks=dict(archive_extraction_and_relocation=True, bundled_runtime=True,
                        native_declared_imports_observed=True, qualification_scratch_removed=True,
                        native_launcher_source_bound_unreviewed_transcription=True,
                        rendered_browser_import_review_export_and_synthetic_capture=True,
                        unchanged_inventory_after_execution=True), native_binary_dependencies={
            'declared_import_names_accounted': True}))
        data['workbench-qualification.json'] = encode(dict(
            common, dictation_manifest_sha256=build['manifest_sha256'],
            workbench_manifest_sha256=digest('workbench-manifest.json'),
            workbench_archive_sha256=digest('workbench-windows.zip'),
            scope='paired_workbench_cli_and_existing_fictional_core_software_only', release_qualified=False,
            physical_microphone='not_tested', managed_device_policy='not_tested',
            core_qualification=dict(launcher='passed', archive_help='passed', knowledge_fixture='passed',
                                    motion_fixture='passed', forge_effect_and_nonreplay='passed',
                                    package_inventory_after='passed', relocated_with_spaces=True,
                                    sqlite_fts5=True, target='windows-amd64', python='3.15.3', runtime_sha256='8' * 64,
                                    revisions={'workbench': self.revision},
                                    artifact_sha256=digest('workbench-windows.zip'),
                                    manifest_sha256=digest('workbench-manifest.json')),
            checks=dict(paired_source_target_runtime_and_inventories=True, existing_core_qualification_completed=True,
                        workbench_launcher_shared_assets_unreviewed_transcription=True,
                        dictation_temporary_directories_removed=True, unchanged_core_and_dictation_inventories=True,
                        qualification_scratch_removed=True)))
        data['reproducibility.json'] = encode(dict(identical=True, first=build, second=build))
        data['cpu-comparison.json'] = encode(dict(
            common, package_manifest_sha256=build['manifest_sha256'], candidate_manifest_sha256=asset,
            baseline_manifest_sha256='9' * 64, raw_text_identical=True,
            attempts=[dict(cpu_profile=profile, status='passed', reviewed=False, manifest_sha256=digest,
                           engine={'manifest_sha256': digest}, raw_text_sha256='4' * 64,
                           native_dependencies={'declared_import_names_accounted': True})
                      for profile, digest in [('conservative', '9' * 64), (self.profile, asset)]],
            order=['conservative', self.profile], unchanged_inventories=True))
        record = dict(binding, schema_version=1, status='software_candidate', source_revision=self.revision,
                      windows_runtime_licence=dict(path='runtime/python/LICENSE.txt',
                                                  sha256=hashlib.sha256(licence).hexdigest(),
                                                  pinned_archive_bytes_preserved=True, microsoft_notice_present=True),
                      g2='open', release_qualified=False, physical_microphone='not_tested',
                      managed_device_policy='not_tested', domain_accuracy='not_evaluated',
                      publisher_signature='not_supplied', shared_speech_manifest_sha256=asset)
        if change:
            change(record, data)
        record['files'] = {name: {'sha256': digest(name), 'bytes': len(payload)} for name, payload in data.items()}
        data['candidate.json'] = encode(record)
        out = self.root / 'delivery.zip'
        out.write_bytes(package(data))
        return out, builder.portable.digest(out), self.revision

    def test_receiving_reuses_both_verifiers_without_running_programs(self):
        candidate = self.candidate()
        with (patch.object(builder, 'verify_package', return_value={'target': 'windows-amd64'}) as dictate,
              patch.object(builder.portable, 'verify_package', return_value={'target': 'windows-amd64'}) as core,
              patch('subprocess.run', side_effect=AssertionError('execution forbidden'))):
            result = builder.verify_candidate(*candidate)
        self.assertEqual(result['scope'], 'offline_inventory_only')
        self.assertEqual(result['g2'], 'open')
        self.assertFalse(result['release_qualified'])
        for verifier in (dictate, core):
            verifier.assert_called_once()
            self.assertFalse(verifier.call_args.args[0].exists())

    def test_source_comparison_is_opt_in_and_cannot_close_g2(self):
        counts = {'workbench': 22, 'dictate': len(builder.APP_FILES)}
        with (patch.object(builder, 'verify_package', return_value={'target': 'windows-amd64'}),
              patch.object(builder.portable, 'verify_package', return_value={'target': 'windows-amd64'}),
              patch.object(builder, '_check_candidate_source', return_value=counts) as check):
            result = builder.verify_candidate(*self.candidate(), check_source=True)
        check.assert_called_once()
        self.assertEqual(check.call_args.args[0], self.revision)
        self.assertEqual(result['scope'], 'offline_inventory_and_source')
        self.assertEqual(result['source_files_verified'], counts)
        self.assertEqual(result['g2'], 'open')
        self.assertFalse(result['release_qualified'])

    def test_source_check_uses_original_objects_for_export_and_module_revisions(self):
        release = builder.portable.load('test_original_source', ROOT / 'scripts/release_assets.py')

        def git(*args):
            return subprocess.check_output(['git', '-c', 'user.name=Fixture',
                '-c', 'user.email=fixture@example.invalid', *args], cwd=self.root).decode().strip()

        git('init', '-q', '--object-format=sha1')
        (self.root / 'module').mkdir()
        (self.root / 'module/app').write_bytes(b'original')
        (self.root / 'suite.json').write_text('{"modules":{"archive":{"path":"module"}}}', encoding='utf-8')
        git('add', 'module', 'suite.json')
        git('commit', '-qm', 'Original fixture')
        original, tree = git('rev-parse', 'HEAD'), git('rev-parse', 'HEAD:module')
        (self.root / 'module/app').write_bytes(b'replacement')
        git('commit', '-qam', 'Replacement fixture')
        git('replace', original, 'HEAD')
        self.assertNotEqual(git('rev-parse', original + ':module'), tree)

        app = {'application/suite.json': {'sha256': builder.portable.digest(self.root / 'suite.json')}}
        standalone = {'application/module/app': {'sha256': hashlib.sha256(b'original').hexdigest()}}
        core = app | standalone | {'application/release-manifest.json': {}, 'application/release-metadata.json': {}}
        with (patch.object(builder.portable, 'load', return_value=release),
              patch.object(builder, 'APP_FILES', ('module/app',)), patch.object(release, 'ROOT', self.root),
              patch.object(release, 'git', wraps=release.git) as reads):
            result = builder._check_candidate_source(original,
                {'files': core, 'revisions': {'workbench': original, 'archive': tree}}, {'files': standalone})
        self.assertEqual(result, {'workbench': 2, 'dictate': 1})
        for read in reads.call_args_list:
            self.assertIn('--no-lazy-fetch', read.args)
            self.assertIn('--no-replace-objects', read.args)

    def test_source_check_requires_both_exact_application_trees(self):
        release = builder.portable.load('test_receipt_source', ROOT / 'scripts/release_assets.py')
        revisions = {'workbench': self.revision, 'archive': 'd' * 40}
        files = {name: (0o644, '1' * 64) for name in (*builder.APP_FILES, 'workbench.py')}
        app = {'application/' + name: {'sha256': digest} for name, (_, digest) in files.items()}
        core = app | {'application/release-manifest.json': {}, 'application/release-metadata.json': {}}
        dictate = {k: v for k, v in app.items() if k != 'application/workbench.py'}
        with (patch.object(builder.portable, 'load', return_value=release),
              patch.object(release, 'git', return_value=b'archive') as export,
              patch.object(release, 'archive_files', return_value=files),
              patch.object(release, 'revisions', return_value=revisions)):
            def check(workbench=core, standalone=dictate, selected=revisions):
                return builder._check_candidate_source(self.revision,
                    {'revisions': selected, 'files': workbench}, {'files': standalone})

            self.assertEqual(check(), {'workbench': len(files), 'dictate': len(builder.APP_FILES)})
            self.assertIn('--no-lazy-fetch', export.call_args.args)
            self.assertIn('core.autocrlf=true', export.call_args.args)
            changed = {'application/dictate.py': {'sha256': '2' * 64}}
            cases = [{'workbench': core | changed}, {'standalone': dictate | changed},
                     {'workbench': core | {'application/extra.py': {}}},
                     {'workbench': {k: v for k, v in core.items() if k != 'application/workbench.py'}},
                     {'standalone': {}}, {'selected': revisions | {'archive': 'f' * 40}}]
            for case in cases:
                with self.subTest(field=list(case)), self.assertRaisesRegex(ValueError, 'candidate_source_mismatch'):
                    check(**case)

    def test_external_identity_and_native_inventory_are_mandatory(self):
        path, digest, revision = self.candidate()
        for expected, source, reason in ((digest, revision, 'invalid_portable_manifest'),
                                         ('f' * 64, revision, 'digest_mismatch'),
                                         (digest, 'c' * 40, 'scope_mismatch')):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                builder.verify_candidate(path, expected, source)

    def test_contradictions_cannot_hide_under_a_passed_status(self):
        for name, field, reason in (
            ('qualification', 'unchanged_inventory_after_execution', 'qualification'),
            ('workbench-qualification', 'existing_core_qualification_completed', 'qualification'),
            ('workbench-qualification', 'sqlite_fts5', 'qualification'),
            ('cpu-comparison', 'declared_import_names_accounted', 'comparison'),
            ('cpu-comparison', 'raw_text_identical', 'comparison'),
        ):
            def contradict(record, data):
                key = name + '.json'
                data[key] = data[key].replace(f'"{field}": true'.encode(), f'"{field}": false'.encode(), 1)

            with self.subTest(field=field), self.assertRaisesRegex(ValueError, reason):
                builder.verify_candidate(*self.candidate(contradict))

    def test_internally_rehashed_inconsistent_receipts_are_rejected(self):
        for reason, mutation in (
            ('scope', lambda r, d: r.update(g2='passed')),
            ('binding', lambda r, d: r.update(run_id='other')),
            ('binding', lambda r, d: r.update(run_attempt={'attempt': 1})),
            ('licence', lambda r, d: r['windows_runtime_licence'].update(pinned_archive_bytes_preserved=False)),
            ('inventory', lambda r, d: d.update({'extra.txt': b'undescribed'})),
            ('qualification', lambda r, d: d.update({'workbench-windows.zip': b'other'})),
            ('comparison', lambda r, d: d.update({'cpu-comparison.json': d['cpu-comparison.json'].replace(
                b'"reviewed": false', b'"reviewed": true')})),
            ('duplicate_json_key', lambda r, d: d.update({'source-binding.json': b'{"k":1,"k":2}'})),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                builder.verify_candidate(*self.candidate(mutation))


if __name__ == '__main__':
    unittest.main()
