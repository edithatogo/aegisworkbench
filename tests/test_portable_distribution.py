# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Bounded runtime extraction and portable-inventory regressions."""
import hashlib
import importlib.util
import io
import json
import os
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
