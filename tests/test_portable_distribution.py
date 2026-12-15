# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Bounded runtime extraction and portable-inventory regressions."""
import hashlib
import importlib.util
import io
import json
import os
import platform
import subprocess
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('portable_builder',ROOT/'scripts/portable_bundle.py')
builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
spec=importlib.util.spec_from_file_location('portable_qualifier',ROOT/'scripts/qualify_portable.py')
qualifier=importlib.util.module_from_spec(spec);spec.loader.exec_module(qualifier)


class PortableDistribution(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name).resolve()

    def test_windows_command_reaches_createprocess_without_second_quoting(self):
        cmd=r'C:\Windows\System32\cmd.exe'
        launcher=r'C:\Temp\package with spaces\aegis.cmd'
        command=qualifier.windows_command(cmd,launcher,'search','Draft review','A & B')
        with patch.object(qualifier.subprocess,'run') as child:
            child.return_value.returncode=0
            child.return_value.stdout='{"ok":true}'
            self.assertEqual(qualifier.run(command,{},'search'),{'ok':True})
        self.assertEqual(child.call_args.args[0],
            r'"C:\Windows\System32\cmd.exe" /d /v:off /s /c ""C:\Temp\package with spaces\aegis.cmd" "search" "Draft review" "A & B""')
        self.assertFalse(child.call_args.kwargs.get('shell',False))

    def test_windows_command_refuses_unsafe_cmd_expansion(self):
        for value in ('%TEMP%', 'bad"quote', 'bad\rline', 'bad\nline', 'bad\0arg'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError,'unsafe_windows'):
                qualifier.windows_command('cmd.exe','aegis.cmd',value)

    @unittest.skipUnless(os.name=='nt','Requires the Windows command interpreter')
    def test_windows_batch_launch_in_relocated_directory(self):
        directory=self.root/'package with spaces';directory.mkdir()
        script=directory/'aegis.cmd'
        script.write_bytes(b'@echo off\r\necho [%~1] [%~2]\r\n')
        line=qualifier.windows_command(os.environ['COMSPEC'],script,'search','Draft review')
        self.assertEqual(qualifier.run(line,os.environ.copy(),'batch',parse=False).strip(),
                         '[search] [Draft review]')

    def tar(self,name,members):
        path=self.root/name
        with tarfile.open(path,'w:gz') as archive:
            for member,data in members:
                archive.addfile(member,io.BytesIO(data) if member.isfile() else None)
        return path

    def test_source_export_reserves_destination_and_uses_verified_revision(self):
        source=builder.source_builder
        dest=self.root/'source'
        def competing_export(*args,**kwargs):
            if not dest.exists():
                dest.mkdir();(dest/'keep.txt').write_text('original')
            return subprocess.CompletedProcess([],0,self.tar('source.tar.gz',[(tarfile.TarInfo('keep.txt'),b'')]).read_bytes())
        with patch.object(source.subprocess,'run',side_effect=competing_export):
            with self.assertRaises(FileExistsError):source.export(ROOT,dest,'a'*40)
        self.assertEqual((dest/'keep.txt').read_text(),'original')

    def test_source_refuses_a_revision_change(self):
        source=builder.source_builder
        dest=self.root/'changed'
        def revision(*args):
            return '' if args[0]=='status' else ('b' if dest.exists() else 'a')*40
        def export(repo,path,*args):path.mkdir()
        with patch.object(source.workbench,'git',side_effect=revision),patch.object(source,'export',side_effect=export) as emit, \
                patch.object(source.workbench,'verify',return_value={'ok':True,'revisions':{}}):
            with self.assertRaisesRegex(ValueError,'source_revision_changed'):
                source.build_source(dest)
        self.assertEqual(emit.call_args.args[2],'a'*40)
        self.assertFalse((dest/'release-manifest.json').exists())

    def test_portable_inventory_requires_real_payload_and_ignores_candidate_code(self):
        app=self.root/'application';app.mkdir()
        (app/'workbench.py').write_text("raise AssertionError('candidate imported')")
        pin=builder.runtime_spec('windows-amd64')
        manifest={'schema_version':1,'target':pin['target'],'runtime':pin,'revisions':{},
                  'format':'aegis-workbench-portable/1','release_state':'not_asserted_by_builder',
                  'runtime_scope':'core_python_only_optional_models_node_and_providers_not_included',
                  'files':builder.package_files(self.root)}
        path=self.root/'manifest.json';path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError,'portable_payload_missing'):
            builder.verify_package(self.root,builder.digest(path))
        path.write_text('{"schema_version":2,'+json.dumps(manifest)[1:])
        with self.assertRaisesRegex(ValueError,'duplicate_json_key'):
            builder.check_inventory(self.root,builder.digest(path))

    def test_package_data_root_must_be_external(self):
        app=self.root/'application';app.mkdir();(self.root/'manifest.json').write_text('{}')
        wb=builder.source_builder.workbench
        with patch.object(wb,'ROOT',app):
            for where in (self.root,app,self.root/'runtime'/'data',self.root/'writable'):
                with self.subTest(where=where),self.assertRaisesRegex(ValueError,'data_root_must_be_outside'):
                    wb.data_root(where)
            self.assertEqual(wb.data_root(self.root.parent/'sibling'),self.root.parent/'sibling')

    @unittest.skipIf(os.name=='nt','POSIX shell launcher requires /bin/sh')
    def test_verification_cannot_select_a_different_package(self):
        builder.create_launchers(self.root)
        exe=self.root/'runtime/python/bin/python3';exe.parent.mkdir(parents=True)
        exe.write_text('#!/bin/sh\nexit 0\n');exe.chmod(0o755)
        for args in ([],['--expect-manifest','a'*64],['--package','other'],['--expect','a'*64],
                     ['--expect-manifest','a'*64,'--expect-manifest','b'*64]):
            with self.subTest(args=args):
                p=subprocess.run([self.root/'aegis.sh','--verify-package',*args],capture_output=True)
                self.assertEqual(p.returncode,0 if not args or args==['--expect-manifest','a'*64] else 2)

    def test_qualifier_rejects_mismatched_runtime_and_owner_results(self):
        result={'version':'3.15.3','target':builder.native_target(),'revisions':{'workbench':'a'*40}}
        env={'system':platform.system(),'machine':platform.machine(),'python':result['version'],'sqlite_fts5':True}
        doctor={'python':result['version'],'suite':{'ok':True,'revisions':result['revisions']},'data_root':str(self.root)}
        qualifier.check_runtime(env,result,doctor,self.root)
        for bad in ({'system':'other'},{'machine':'other'},{'sqlite_fts5':1}):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                qualifier.check_runtime({**env,**bad},result,doctor,self.root)
        with self.assertRaises(ValueError):
            qualifier.check_runtime(env,result,{**doctor,'data_root':'wrong'},self.root)
        with self.assertRaises(ValueError):qualifier.check_motion_fixture({'status':'complete'},self.root)
        with self.assertRaises(ValueError):qualifier.check_archive_help('')

    def test_runtime_can_only_be_extracted_from_checked_bytes(self):
        original=self.root/'input.zip';original.write_bytes(b'fixture')
        pin={**builder.runtime_spec('windows-amd64'),'source_sha256':builder.digest(original)}
        def swap(app):
            app.mkdir();original.write_bytes(b'changed')
        def inspect(path,dest):
            self.assertEqual(path.read_bytes(),b'fixture')
            raise ValueError('stopped_after_check')
        with patch.object(builder,'runtime_spec',return_value=pin),patch.object(builder,'licence_pins',return_value={}), \
                patch.object(builder.source_builder,'build_source',side_effect=swap), \
                patch.object(builder,'extract_windows_python',side_effect=inspect):
            with self.assertRaisesRegex(ValueError,'stopped_after_check'):
                builder.build_package('windows-amd64',original,self.root,self.root/'output')

    def test_runtime_links_are_materialized_and_escape_is_refused(self):
        file=tarfile.TarInfo('python/bin/python3.15');data=b'fictional executable';file.size=len(data);file.mode=0o755
        link=tarfile.TarInfo('python/bin/python3');link.type=tarfile.SYMTYPE;link.linkname='python3.15'
        archive=self.tar('good.tar.gz',[(file,data),(link,b'')]);destination=self.root/'runtime'
        builder.extract_standalone_python(archive,destination,linux=False)
        self.assertEqual((destination/'bin/python3').read_bytes(),data)
        self.assertFalse((destination/'bin/python3').is_symlink())
        escape=tarfile.TarInfo('python/bin/bad');escape.type=tarfile.SYMTYPE;escape.linkname='../../../outside'
        bad=self.tar('bad.tar.gz',[(escape,b'')])
        with self.assertRaises((ValueError,tarfile.TarError,OSError)):
            builder.extract_standalone_python(bad,self.root/'unsafe',linux=False)

    def test_windows_archive_rejects_traversal_and_existing_destination(self):
        archive=self.root/'runtime.zip'
        with zipfile.ZipFile(archive,'w') as z:z.writestr('../escape',b'not allowed')
        with self.assertRaises(ValueError):builder.extract_windows_python(archive,self.root/'unpacked')
        self.assertFalse((self.root/'escape').exists())
        existing=self.root/'existing';existing.mkdir();(existing/'keep').write_text('preserve')
        with self.assertRaises((ValueError,FileExistsError)):builder.extract_windows_python(archive,existing)
        self.assertEqual((existing/'keep').read_text(),'preserve')

    def test_wrong_runtime_pin_refuses_without_creating_package(self):
        archive=self.root/'untrusted.zip';archive.write_bytes(b'fictional')
        destination=self.root/'package'
        with self.assertRaisesRegex(ValueError,'runtime_archive_digest_mismatch'):
            builder.build_package('windows-amd64',archive,None,destination)
        self.assertFalse(destination.exists())

    def test_runtime_case_collision_is_rejected_before_extraction(self):
        a=tarfile.TarInfo('python/bin/Test');a.size=1
        b=tarfile.TarInfo('python/bin/test');b.size=1
        archive=self.tar('collision.tar.gz',[(a,b'a'),(b,b'b')])
        with self.assertRaisesRegex(ValueError,'runtime_archive_path_collision'):
            builder.extract_standalone_python(archive,self.root/'unpacked',linux=False)
        self.assertFalse((self.root/'unpacked').exists())

    def test_portable_inventory_detects_tampering_and_extra_files(self):
        root=self.root/'package';root.mkdir();(root/'application').mkdir();(root/'application'/'app.py').write_text('fixture')
        manifest={'schema_version':1,'files':builder.package_files(root)}
        raw=(json.dumps(manifest,sort_keys=True)+'\n').encode();(root/'manifest.json').write_bytes(raw)
        expected=hashlib.sha256(raw).hexdigest()
        self.assertTrue(builder.check_inventory(root,expected)['ok'])
        (root/'application'/'app.py').write_text('changed')
        with self.assertRaisesRegex(ValueError,'portable_inventory_mismatch'):builder.check_inventory(root,expected)
        (root/'application'/'app.py').write_text('fixture');(root/'unexpected').write_text('extra')
        with self.assertRaisesRegex(ValueError,'portable_inventory_mismatch'):builder.check_inventory(root,expected)
        with self.assertRaisesRegex(ValueError,'portable_manifest_digest_mismatch'):builder.check_inventory(root,'0'*64)
        (root/'unexpected').unlink()
        (root/'data').mkdir()
        (root/'data'/'extra').write_text('extra')
        with self.assertRaisesRegex(ValueError,'portable_inventory_mismatch'):builder.check_inventory(root,expected)

    def test_zip_archive_is_identical_after_relocation(self):
        one=self.root/'one';two=self.root/'with spaces';one.mkdir();two.mkdir()
        for d in (one,two):(d/'file.txt').write_text('fixture')
        a=self.root/'one.zip';b=self.root/'two.zip'
        builder.deterministic_zip(one,a);builder.deterministic_zip(two,b)
        self.assertEqual(a.read_bytes(),b.read_bytes())
        with self.assertRaises(FileExistsError):builder.deterministic_zip(one,a)

    def test_knowledge_smoke_requires_real_fixture_receipt_and_search(self):
        receipt={'records':2,'checkpoint_advanced':True,'external_effects':False}
        search={'hits':[{'uri':'urn:aegis:graph:synthetic-one'}]}
        qualifier.check_knowledge_fixture(receipt,search)
        for bad in ({**receipt,'records':1},{**receipt,'checkpoint_advanced':False}):
            with self.assertRaisesRegex(ValueError,'knowledge_fixture_receipt_or_search_failed'):
                qualifier.check_knowledge_fixture(bad,search)
        with self.assertRaisesRegex(ValueError,'knowledge_fixture_receipt_or_search_failed'):
            qualifier.check_knowledge_fixture(receipt,{'hits':[]})

    def test_failed_qualification_preserves_scratch_and_reports_its_path(self):
        scratch=self.root/'retained';scratch.mkdir();(scratch/'ledger').write_text('fictional receipt')
        output=self.root/'receipt.json';errors=io.StringIO()
        with (patch.object(qualifier.builder,'verify_package',return_value={'target':'test'}),
              patch.object(qualifier.builder,'native_target',return_value='test'),
              patch.object(qualifier.tempfile,'mkdtemp',return_value=str(scratch)),
              patch.object(qualifier.shutil,'copytree',side_effect=OSError('fictional failure')),
              patch.object(qualifier.sys,'stderr',errors)):
            with self.assertRaisesRegex(OSError,'fictional failure'):
                qualifier.qualify(self.root/'package','0'*64,output)
        self.assertEqual((scratch/'ledger').read_text(),'fictional receipt')
        self.assertFalse(output.exists())
        self.assertEqual(json.loads(errors.getvalue())['preserved_scratch'],str(scratch))


if __name__=='__main__':unittest.main()
