# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Reviewed file-destination simulation and compensation with fictional data."""
import copy
from contextlib import closing
import hashlib
import json
import os
import sqlite3
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import forge


class ReviewedEffects(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.workspace = self.root/'workspace'; self.workspace.mkdir()
        self.destination = self.root/'destination'; self.destination.mkdir()
        self.target = self.destination/'fictional.txt'
        self.source = self.workspace/'source.txt'; self.source.write_bytes(b'fictional data\n')
        self.data = self.root/'ledger'
        self.sha = hashlib.sha256(self.source.read_bytes()).hexdigest()

    def create_plan(self, code=None):
        if code is None:
            code = "from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(Path('source.txt').read_bytes())"
        return forge.make_effect_plan(self.workspace,[sys.executable,'-c',code,str(self.target)],
                                      self.target,self.sha,inputs=['source.txt'])

    def test_bound_ledger_is_checked_before_any_workflow_action(self):
        first=forge.make_plan(self.workspace,[sys.executable,'-c','pass'])
        bound=forge.make_effect_plan(self.workspace,[sys.executable,'-c','pass'],
                                     self.target,self.sha,ledger_root=self.data)
        workflow=forge.make_workflow([first,bound])
        wrong=self.root/'different'
        for execute in (False,True):
            with self.assertRaisesRegex(forge.ForgeError,'ledger_root_mismatch'):
                forge.execute_workflow(workflow,execute=execute,expected=workflow['workflow_id'],data_root=wrong)
        self.assertFalse(wrong.exists())
        changed={**bound,'ledger_path':str(forge.ledger_path(wrong))}
        with self.assertRaisesRegex(forge.ForgeError,'plan_changed'):
            forge.validate_plan(changed,bound['plan_id'])

    def test_windows_path_and_handle_use_different_change_times(self):
        self.target.write_bytes(self.source.read_bytes())
        effects = forge.file_effects
        info = self.target.stat()
        def handle(change):
            return SimpleNamespace(st_dev=info.st_dev, st_ino=info.st_ino, st_size=info.st_size,
                st_nlink=info.st_nlink, st_mode=info.st_mode, st_mtime_ns=info.st_mtime_ns,
                st_birthtime_ns=info.st_ctime_ns, st_ctime_ns=info.st_ctime_ns+change)
        # Windows path ctime aliases creation time. Handle ctime tracks changes.
        with patch.object(effects.sys, 'platform', 'win32'):
            with patch.object(os, 'fstat', side_effect=[handle(1),handle(1)]):
                self.assertEqual(effects.snapshot(self.target)[1]['ctime_ns'], info.st_ctime_ns+1)
            with patch.object(os, 'fstat', side_effect=[handle(1),handle(2)]):
                with self.assertRaisesRegex(effects.FileEffectError, 'destination_changed_during_read'):
                    effects.snapshot(self.target)

    def test_simulation_is_read_only_and_detects_stale_destination(self):
        plan=self.create_plan()
        with patch.object(forge.subprocess,'run') as run:
            result=forge.execute_plan(plan,data_root=self.data)
        run.assert_not_called()
        self.assertEqual(result['simulation']['transition'],'create')
        self.assertFalse(result['execution_attempted']); self.assertFalse(self.target.exists()); self.assertFalse(self.data.exists())
        self.target.write_text('someone else')
        with patch.object(forge.subprocess,'run') as run,self.assertRaises(forge.ForgeError):
            forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
        run.assert_not_called(); self.assertEqual(self.target.read_text(),'someone else')

    def test_effect_receipt_checks_output_and_replay_is_not_repeated(self):
        plan=self.create_plan()
        receipt=forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
        self.assertEqual(receipt['status'],'succeeded')
        self.assertEqual(receipt['destination']['postcondition'],'matched')
        self.assertEqual(self.target.read_bytes(),self.source.read_bytes())
        self.target.write_text('later change')
        with patch.object(forge.subprocess,'run') as run:
            duplicate=forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
        self.assertTrue(duplicate['duplicate']);run.assert_not_called()
        self.assertEqual(self.target.read_text(),'later change')

    def test_zero_exit_with_missing_postcondition_holds_the_workflow(self):
        first=self.create_plan('pass')
        later=forge.make_plan(self.workspace,[sys.executable,'-c',"from pathlib import Path; Path('unexpected').touch()"])
        workflow=forge.make_workflow([first,later])
        result=forge.execute_workflow(workflow,execute=True,expected=workflow['workflow_id'],data_root=self.data)
        self.assertEqual(result['status'],'blocked'); self.assertEqual(result['receipts'][0]['status'],'unverified_effect')
        self.assertEqual(result['receipts'][0]['destination']['postcondition'],'mismatched')
        self.assertFalse((self.workspace/'unexpected').exists())
        self.assertEqual(forge.ledger_health(self.data)['review_required'],1)

    def test_workflow_simulates_distinct_targets_and_rejects_overlaps(self):
        first=self.create_plan()
        second_target=self.destination/'second.txt'
        code="from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(Path('source.txt').read_bytes())"
        second=forge.make_effect_plan(self.workspace,[sys.executable,'-c',code,str(second_target)],second_target,self.sha,inputs=['source.txt'])
        workflow=forge.make_workflow([first,second])
        with patch.object(forge.subprocess,'run') as run:
            simulation=forge.execute_workflow(workflow,data_root=self.data)
        run.assert_not_called();self.assertFalse(self.data.exists())
        self.assertEqual([row['transition'] for row in simulation['simulations']],['create','create'])
        competing=forge.make_effect_plan(self.workspace,[sys.executable,'-c','pass'],self.target,self.sha)
        with self.assertRaisesRegex(forge.ForgeError,'workflow_destination_requires_replanning'):
            forge.make_workflow([first,competing])

    def test_failed_effect_requires_reviewed_bound_compensation(self):
        code="from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(Path('source.txt').read_bytes()); raise SystemExit(7)"
        original=self.create_plan(code)
        receipt=forge.execute_plan(original,execute=True,expected=original['plan_id'],data_root=self.data)
        self.assertEqual(receipt['status'],'failed');self.assertEqual(receipt['destination']['postcondition'],'matched')
        assessment=forge.inspect_effect(original,data_root=self.data)
        self.assertEqual(assessment['relation'],'matches_expected_after')
        self.assertFalse(assessment['ownership_verified'])
        command=[sys.executable,'-c',"from pathlib import Path; import sys; Path(sys.argv[1]).unlink()",str(self.target)]
        with self.assertRaises(forge.ForgeError):
            forge.make_compensation_plan(original,assessment,assessment['assessment_id'],'reviewer','verified fixture',command,
                                         data_root=self.data)
        compensation=forge.make_compensation_plan(original,assessment,assessment['assessment_id'],'reviewer','verified fixture',command,
            data_root=self.data,attest_effect_owned=True,attest_effects_reconciled=True,attest_no_inflight=True)
        self.assertEqual(forge.execute_plan(compensation,data_root=self.data)['simulation']['transition'],'remove')
        self.assertTrue(self.target.exists())
        with self.assertRaises(forge.ForgeError): forge.execute_plan(compensation,execute=True,data_root=self.data)
        stale=copy.deepcopy(compensation);stale['destination']['path']=str(self.root/'other')
        with self.assertRaises(forge.ForgeError): forge.execute_plan(stale,execute=True,expected=compensation['plan_id'],data_root=self.data)
        result=forge.execute_plan(compensation,execute=True,expected=compensation['plan_id'],data_root=self.data)
        self.assertEqual(result['status'],'succeeded');self.assertFalse(self.target.exists())
        self.assertEqual(forge.lookup_receipt(original['plan_id'],self.data),receipt)
        self.assertTrue(forge.execute_plan(compensation,execute=True,expected=compensation['plan_id'],data_root=self.data)['duplicate'])

    def test_timeout_and_unexpected_content_stay_under_review(self):
        code="from pathlib import Path; import sys,time; Path(sys.argv[1]).write_text('partial'); time.sleep(5)"
        plan=forge.make_effect_plan(self.workspace,[sys.executable,'-c',code,str(self.target)],
                                    self.target,self.sha,inputs=['source.txt'],timeout=1)
        receipt=forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
        self.assertEqual(receipt['status'],'timed_out')
        self.assertEqual(receipt['destination']['postcondition'],'mismatched')
        assessment=forge.inspect_effect(plan,data_root=self.data)
        self.assertEqual(assessment['relation'],'different')
        command=[sys.executable,'-c',"raise RuntimeError('must not execute')"]
        with self.assertRaises(forge.ForgeError):
            forge.make_compensation_plan(plan,assessment,assessment['assessment_id'],'reviewer','reviewed fixture',command,
                data_root=self.data,attest_effect_owned=True,attest_effects_reconciled=True,attest_no_inflight=True)
        self.assertEqual(self.target.read_text(),'partial')
        self.assertTrue(forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)['duplicate'])

    def test_interrupted_reservation_requires_attestation_and_is_not_rewritten(self):
        seed=forge.make_plan(self.workspace,[sys.executable,'-c','pass'])
        forge.execute_plan(seed,execute=True,expected=seed['plan_id'],data_root=self.data)
        plan=self.create_plan();self.target.write_bytes(self.source.read_bytes())
        reservation={'plan_id':plan['plan_id'],'status':'running_or_interrupted','execution_attempted':False,
                     'returncode':None,'destination':{'before':plan['destination']['before'],'after':None,
                     'expected_after':plan['destination']['after'],'postcondition':'unknown',
                     'path_sha256':forge.file_effects.path_digest(str(self.target)),'lineage_source':None,'lineage_kind':None}}
        path=self.data/'forge'/'operations.sqlite'
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('INSERT INTO operations VALUES (?,?)',(plan['plan_id'],json.dumps(reservation)))
        assessment=forge.inspect_effect(plan,data_root=self.data)
        self.assertEqual(assessment['relation'],'matches_expected_after')
        self.assertFalse(assessment['no_inflight_verified']);self.assertFalse(assessment['ownership_verified'])
        command=[sys.executable,'-c',"from pathlib import Path; import sys; Path(sys.argv[1]).unlink()",str(self.target)]
        with self.assertRaises(forge.ForgeError):
            forge.make_compensation_plan(plan,assessment,assessment['assessment_id'],'reviewer','fixture review',command,
                                         data_root=self.data,attest_effect_owned=True)
        compensation=forge.make_compensation_plan(plan,assessment,assessment['assessment_id'],'reviewer','fixture review',command,
            data_root=self.data,attest_effect_owned=True,attest_effects_reconciled=True,attest_no_inflight=True)
        self.assertEqual(forge.execute_plan(compensation,execute=True,expected=compensation['plan_id'],data_root=self.data)['status'],'succeeded')
        self.assertEqual(forge.lookup_receipt(plan['plan_id'],self.data),reservation)
        self.assertEqual(forge.ledger_health(self.data)['review_required'],1)

    def test_failed_destination_requires_reconciled_recovery_before_new_plan(self):
        failed=self.create_plan('raise SystemExit(7)')
        original=forge.execute_plan(failed,execute=True,expected=failed['plan_id'],data_root=self.data)
        self.assertEqual(original['status'],'failed');self.assertFalse(self.target.exists())
        revised=self.create_plan()
        with patch.object(forge.subprocess,'run') as run,self.assertRaises(forge.ForgeError):
            forge.execute_plan(revised,execute=True,expected=revised['plan_id'],data_root=self.data)
        run.assert_not_called();self.assertFalse(self.target.exists())
        alias=self.target.with_name(self.target.name.upper())
        alias_plan=forge.make_effect_plan(self.workspace,[sys.executable,'-c','pass'],alias,self.sha)
        with self.assertRaisesRegex(forge.ForgeError,'destination_effect_requires_reconciliation'):
            forge.execute_plan(alias_plan,data_root=self.data)
        with self.assertRaises(forge.ForgeError): forge.execute_plan(revised,data_root=self.data)
        assessment=forge.inspect_effect(failed,data_root=self.data)
        self.assertEqual(assessment['relation'],'matches_reviewed_before')
        command=[sys.executable,'-c',"from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(Path('source.txt').read_bytes())",str(self.target)]
        with self.assertRaises(forge.ForgeError):
            forge.make_recovery_plan(failed,assessment,assessment['assessment_id'],'reviewer','fixture reconciled',command,
                                     inputs=['source.txt'],data_root=self.data)
        recovery=forge.make_recovery_plan(failed,assessment,assessment['assessment_id'],'reviewer','fixture reconciled',command,
            inputs=['source.txt'],data_root=self.data,attest_effects_reconciled=True,attest_no_inflight=True)
        alternate=forge.make_recovery_plan(failed,assessment,assessment['assessment_id'],'reviewer','alternative',
            command,inputs=['source.txt'],data_root=self.data,attest_effects_reconciled=True,attest_no_inflight=True)
        result=forge.execute_plan(recovery,execute=True,expected=recovery['plan_id'],data_root=self.data)
        self.assertEqual(result['status'],'succeeded');self.assertEqual(self.target.read_bytes(),self.source.read_bytes())
        self.assertEqual(forge.lookup_receipt(failed['plan_id'],self.data),original)
        self.assertEqual(forge.ledger_health(self.data)['review_required'],1)
        later=forge.make_plan(self.workspace,[sys.executable,'-c','pass'])
        workflow=forge.make_workflow([recovery,later])
        ledger=forge.ledger_path(self.data)
        with closing(sqlite3.connect(ledger)) as db,db:
            db.execute('DELETE FROM operations WHERE id=?',(failed['plan_id'],))
        with patch.object(forge.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as run:
            with self.assertRaisesRegex(forge.ForgeError,'recovery_evidence'):
                forge.execute_workflow(workflow,execute=True,expected=workflow['workflow_id'],data_root=self.data)
            run.assert_not_called()
        with closing(sqlite3.connect(ledger)) as db,db:
            db.execute('INSERT INTO operations VALUES (?,?)',(failed['plan_id'],json.dumps(original)))
        cleanup=forge.make_effect_plan(self.workspace,
            [sys.executable,'-c',"from pathlib import Path; import sys; Path(sys.argv[1]).unlink()",str(self.target)],
            self.target,'absent')
        self.assertEqual(forge.execute_plan(cleanup,execute=True,expected=cleanup['plan_id'],data_root=self.data)['status'],'succeeded')
        self.assertFalse(self.target.exists())
        with self.assertRaisesRegex(forge.ForgeError,'already_resolved'):
            forge.execute_plan(alternate,data_root=self.data)

    def test_failed_compensation_can_be_reviewed_without_erasing_earlier_holds(self):
        code="from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(Path('source.txt').read_bytes()); raise SystemExit(7)"
        original=self.create_plan(code)
        first=forge.execute_plan(original,execute=True,expected=original['plan_id'],data_root=self.data)
        assessment=forge.inspect_effect(original,data_root=self.data)
        bad=[sys.executable,'-c','raise SystemExit(8)']
        compensation=forge.make_compensation_plan(original,assessment,assessment['assessment_id'],'reviewer','fixture reconciled',bad,
            data_root=self.data,attest_effect_owned=True,attest_effects_reconciled=True,attest_no_inflight=True)
        second=forge.execute_plan(compensation,execute=True,expected=compensation['plan_id'],data_root=self.data)
        self.assertEqual(second['status'],'failed');self.assertTrue(self.target.exists())
        review=forge.inspect_effect(compensation,data_root=self.data)
        self.assertEqual(review['relation'],'matches_reviewed_before')
        remove=[sys.executable,'-c',"from pathlib import Path; import sys; Path(sys.argv[1]).unlink()",str(self.target)]
        recovery=forge.make_recovery_plan(compensation,review,review['assessment_id'],'reviewer','all fixture effects reconciled',remove,
            data_root=self.data,attest_effects_reconciled=True,attest_no_inflight=True)
        self.assertEqual(forge.execute_plan(recovery,execute=True,expected=recovery['plan_id'],data_root=self.data)['status'],'succeeded')
        self.assertFalse(self.target.exists())
        self.assertEqual(forge.lookup_receipt(original['plan_id'],self.data),first)
        self.assertEqual(forge.lookup_receipt(compensation['plan_id'],self.data),second)
        self.assertEqual(forge.ledger_health(self.data)['review_required'],2)

    def test_replaced_destination_or_stale_recovery_evidence_is_refused(self):
        self.target.write_bytes(b'original data\n')
        backup=self.workspace/'backup.txt';backup.write_bytes(self.target.read_bytes())
        plan=self.create_plan()
        self.assertEqual(forge.execute_plan(plan,data_root=self.data)['simulation']['transition'],'replace')
        receipt=forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
        self.assertEqual(receipt['status'],'succeeded')
        assessment=forge.inspect_effect(plan,data_root=self.data)
        command=[sys.executable,'-c',"from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(Path('backup.txt').read_bytes())",str(self.target)]
        compensation=forge.make_compensation_plan(plan,assessment,assessment['assessment_id'],'reviewer','verified fixture',command,
            inputs=['backup.txt'],data_root=self.data,attest_effect_owned=True,attest_effects_reconciled=True,attest_no_inflight=True)
        self.target.write_text('external modification')
        with patch.object(forge.subprocess,'run') as run,self.assertRaises(forge.ForgeError):
            forge.execute_plan(compensation,execute=True,expected=compensation['plan_id'],data_root=self.data)
        run.assert_not_called(); self.assertEqual(self.target.read_text(),'external modification')
        with self.assertRaises(forge.ForgeError):
            forge.make_compensation_plan(plan,assessment,assessment['assessment_id'],'reviewer','verified fixture',command,
                inputs=['backup.txt'],data_root=self.data,attest_effect_owned=True,attest_effects_reconciled=True,attest_no_inflight=True)

    def test_reviewed_replacement_can_restore_exact_prior_bytes(self):
        original=b'original fictional bytes\n';self.target.write_bytes(original)
        (self.workspace/'backup.txt').write_bytes(original)
        plan=self.create_plan()
        forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
        assessment=forge.inspect_effect(plan,data_root=self.data)
        command=[sys.executable,'-c',"from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(Path('backup.txt').read_bytes())",str(self.target)]
        compensation=forge.make_compensation_plan(plan,assessment,assessment['assessment_id'],'reviewer','verified fixture',command,
            inputs=['backup.txt'],data_root=self.data,attest_effect_owned=True,attest_effects_reconciled=True,attest_no_inflight=True)
        self.assertEqual(forge.execute_plan(compensation,data_root=self.data)['simulation']['transition'],'replace')
        self.assertEqual(forge.execute_plan(compensation,execute=True,expected=compensation['plan_id'],data_root=self.data)['status'],'succeeded')
        self.assertEqual(self.target.read_bytes(),original)

    def test_changed_parent_and_unreadable_postcondition_hold(self):
        plan=self.create_plan()
        self.destination.rename(self.root/'original-destination')
        self.destination.mkdir()
        with patch.object(forge.subprocess,'run') as run,self.assertRaises(forge.ForgeError):
            forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
        run.assert_not_called();self.assertFalse(self.target.exists())
        if not hasattr(os,'symlink'): self.skipTest('symlinks unavailable')
        other=self.root/'other.txt';other.write_text('unrelated')
        code="from pathlib import Path; import sys; Path(sys.argv[1]).symlink_to(sys.argv[2])"
        linked=forge.make_effect_plan(self.workspace,[sys.executable,'-c',code,str(self.target),str(other)],self.target,self.sha)
        receipt=forge.execute_plan(linked,execute=True,expected=linked['plan_id'],data_root=self.data)
        if receipt['status']=='failed' and not self.target.is_symlink(): self.skipTest('symlink creation unavailable on this host')
        self.assertEqual(receipt['status'],'unverified_effect')
        self.assertEqual(receipt['destination']['postcondition'],'unknown')
        self.assertEqual(forge.inspect_effect(linked,data_root=self.data)['relation'],'unavailable')
        self.assertEqual(other.read_text(),'unrelated')

    def test_changed_source_receipt_refuses_a_reviewed_compensation(self):
        plan=self.create_plan()
        forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
        assessment=forge.inspect_effect(plan,data_root=self.data)
        command=[sys.executable,'-c',"from pathlib import Path; import sys; Path(sys.argv[1]).unlink()",str(self.target)]
        compensation=forge.make_compensation_plan(plan,assessment,assessment['assessment_id'],'reviewer','verified fixture',command,
            data_root=self.data,attest_effect_owned=True,attest_effects_reconciled=True,attest_no_inflight=True)
        path=self.data/'forge'/'operations.sqlite'
        with closing(sqlite3.connect(path)) as db, db:
            row=db.execute('SELECT receipt FROM operations WHERE id=?',(plan['plan_id'],)).fetchone()
            receipt=json.loads(row[0]);receipt['reserved_at']='2026-01-01T00:00:00.000000Z'
            db.execute('UPDATE operations SET receipt=? WHERE id=?',(json.dumps(receipt),plan['plan_id']))
        with patch.object(forge.subprocess,'run') as run,self.assertRaises(forge.ForgeError):
            forge.execute_plan(compensation,execute=True,expected=compensation['plan_id'],data_root=self.data)
        run.assert_not_called(); self.assertTrue(self.target.exists())

    def test_linked_destination_is_never_followed(self):
        if not hasattr(os,'symlink'):
            self.skipTest('symlinks unavailable')
        other=self.root/'other.txt';other.write_text('unrelated')
        try: self.target.symlink_to(other)
        except OSError as error: self.skipTest(f'symlink capability unavailable: {type(error).__name__}')
        with self.assertRaises(ValueError): self.create_plan()
        self.assertEqual(other.read_text(),'unrelated')

    def test_case_and_unicode_aliases_stay_outside_protected_roots(self):
        workspace=self.root/'Résumé';workspace.mkdir()
        alias=self.root/'RE\u0301SUME\u0301'/'out'
        with self.assertRaisesRegex(ValueError,'outside_workspace'):
            forge.file_effects.target_path(alias,workspace)
        module=Path(forge.__file__).resolve().parent
        with self.assertRaisesRegex(ValueError,'outside_application'):
            forge.file_effects.target_path(module.with_name(module.name.upper())/'out',workspace)

    def test_compensation_cannot_claim_an_effect_that_never_launched(self):
        plan=self.create_plan()
        with patch.object(forge,'validate_bindings',side_effect=[self.workspace,forge.ForgeError('changed')]):
            receipt=forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
        self.assertEqual(receipt['status'],'changed_before_execution')
        self.target.write_bytes(self.source.read_bytes())
        assessment=forge.inspect_effect(plan,data_root=self.data)
        with self.assertRaisesRegex(forge.ForgeError,'invalid_compensation_assessment'):
            forge.make_compensation_plan(plan,assessment,assessment['assessment_id'],'reviewer','fixture',
                [sys.executable,'-c','pass'],data_root=self.data,attest_effect_owned=True,
                attest_effects_reconciled=True,attest_no_inflight=True)

    def test_output_files_cannot_be_the_effect_or_ledger(self):
        def rejected(*args):
            result=subprocess.run([sys.executable,'-I','-B',forge.__file__,'--data-root',str(self.data),*map(str,args)],
                                  capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,2,result.stdout+result.stderr)
            self.assertEqual(json.loads(result.stdout)['status'],'refused')
        options=['effect-plan','--workspace',self.workspace,'--destination',self.target,'--expected-after',self.sha]
        for output in (self.target,self.target.with_name('FICTIONAL.txt')):
            with self.subTest(name=output.name):
                rejected(*options,'--output',output,'--',sys.executable,'-c','pass')
                self.assertFalse(output.exists())
        original=self.create_plan('raise SystemExit(7)')
        path=self.root/'plan.json';path.write_text(json.dumps(original))
        rejected('workflow',path,'--output',self.target)
        rejected('effect-plan','--workspace',self.workspace,'--destination',self.data,
                 '--expected-after',self.sha,'--',sys.executable,'-c','pass')
        self.assertFalse(self.data.exists())
        failed=forge.execute_plan(original,execute=True,expected=original['plan_id'],data_root=self.data)
        rejected('inspect-effect',path,'--output',self.target)
        self.assertFalse(self.target.exists())
        self.assertEqual(forge.lookup_receipt(original['plan_id'],self.data),failed)
        rejected('workflow',path,'--output',str(forge.ledger_path(self.data))+'-wal')

    def test_ledger_and_sidecars_cannot_be_effect_targets(self):
        ledger=forge.ledger_path(self.data)
        parent_plan=forge.make_effect_plan(self.workspace,[sys.executable,'-c','pass'],self.data,self.sha)
        with self.assertRaisesRegex(forge.ForgeError,'ledger'):
            forge.execute_plan(parent_plan,data_root=self.data)
        ledger.parent.mkdir(parents=True)
        for suffix in ('','-journal','-shm','-wal'):
            plan=forge.make_effect_plan(self.workspace,[sys.executable,'-c','pass'],str(ledger)+suffix,self.sha)
            for execute in (False,True):
                with self.subTest(suffix=suffix,execute=execute),patch.object(forge.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as run:
                    with self.assertRaisesRegex(forge.ForgeError,'ledger'):
                        forge.execute_plan(plan,data_root=self.data,execute=execute,expected=plan['plan_id'])
                    run.assert_not_called()
                    self.assertFalse(ledger.exists())

    def test_workflow_keeps_earlier_receipt_on_late_destination_error(self):
        for action in ('mkdir','rmdir'):
            with self.subTest(action=action):
                folder=self.destination/action;folder.mkdir()
                target=folder/'out'
                code="from pathlib import Path; import sys; Path(sys.argv[1])."+action+"()"
                first=forge.make_plan(self.workspace,[sys.executable,'-c',code,str(target if action=='mkdir' else folder)])
                second=forge.make_effect_plan(self.workspace,[sys.executable,'-c','pass'],target,self.sha)
                workflow=forge.make_workflow([first,second])
                result=forge.execute_workflow(workflow,execute=True,expected=workflow['workflow_id'],data_root=self.data)
                self.assertEqual((result['status'],result['blocked_plan_id']),('blocked',second['plan_id']))
                self.assertEqual(result['receipts'],[forge.lookup_receipt(first['plan_id'],self.data)])
                self.assertIsNone(forge.lookup_receipt(second['plan_id'],self.data))

    def test_replay_and_workflow_require_the_recorded_effect_binding(self):
        plan=self.create_plan()
        receipt=forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
        later=forge.make_plan(self.workspace,[sys.executable,'-c','pass'])
        workflow=forge.make_workflow([plan,later])
        for change in ('missing','path','lineage'):
            altered=copy.deepcopy(receipt)
            if change=='missing': del altered['destination']
            elif change=='path': altered['destination']['path_sha256']='0'*64
            else: altered['destination'].update(lineage_source='1'*64,lineage_kind='recovery')
            with closing(sqlite3.connect(forge.ledger_path(self.data))) as db,db:
                db.execute('UPDATE operations SET receipt=? WHERE id=?',(json.dumps(altered),plan['plan_id']))
            with self.subTest(change=change),patch.object(forge.subprocess,'run') as run:
                with self.assertRaisesRegex(forge.ForgeError,'receipt_mismatch'):
                    forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
                with self.assertRaisesRegex(forge.ForgeError,'receipt_mismatch'):
                    forge.execute_workflow(workflow,execute=True,expected=workflow['workflow_id'],data_root=self.data)
                run.assert_not_called()
                self.assertIsNone(forge.lookup_receipt(later['plan_id'],self.data))

    def test_workflow_does_not_build_on_a_missing_successful_output(self):
        first=self.create_plan()
        forge.execute_plan(first,execute=True,expected=first['plan_id'],data_root=self.data)
        self.target.unlink()
        later=forge.make_plan(self.workspace,[sys.executable,'-c','pass'])
        workflow=forge.make_workflow([first,later])
        with patch.object(forge.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as run:
            result=forge.execute_workflow(workflow,execute=True,expected=workflow['workflow_id'],data_root=self.data)
        run.assert_not_called()
        self.assertEqual(result['status'],'blocked')
        self.assertEqual(result['blocked_plan_id'],first['plan_id'])
        self.assertTrue(result['receipts'][0]['duplicate'])
        self.assertIsNone(forge.lookup_receipt(later['plan_id'],self.data))

    def test_recovery_checks_every_ancestor_and_requires_a_reason(self):
        original=self.create_plan('raise SystemExit(7)')
        def run(plan):
            return forge.execute_plan(plan,execute=True,expected=plan['plan_id'],data_root=self.data)
        failed=run(original)
        def recovery(plan,reason):
            assessment=forge.inspect_effect(plan,data_root=self.data)
            return forge.make_recovery_plan(plan,assessment,assessment['assessment_id'],'reviewer',reason,
                [sys.executable,'-c','raise SystemExit(8)'],data_root=self.data,
                attest_effects_reconciled=True,attest_no_inflight=True)
        first=recovery(original,'first fictional review')
        run(first)
        second=recovery(first,'second fictional review')
        self.assertEqual(forge.execute_plan(second,data_root=self.data)['status'],'dry_run')
        with self.subTest(reason='blank'),self.assertRaisesRegex(forge.ForgeError,'explicit_recovery_review_required'):
            recovery(first,'   ')
        for change in ('timestamp','deleted'):
            with closing(sqlite3.connect(forge.ledger_path(self.data))) as db,db:
                if change=='timestamp':
                    altered={**failed,'reserved_at':'2026-01-01T00:00:00.000000Z'}
                    db.execute('UPDATE operations SET receipt=? WHERE id=?',(json.dumps(altered),original['plan_id']))
                else:
                    db.execute('DELETE FROM operations WHERE id=?',(original['plan_id'],))
            with self.subTest(change=change),patch.object(forge.subprocess,'run') as invoke:
                with self.assertRaises(forge.ForgeError): forge.execute_plan(second,data_root=self.data)
                with self.assertRaises(forge.ForgeError): run(second)
                invoke.assert_not_called()
                self.assertIsNone(forge.lookup_receipt(second['plan_id'],self.data))

    def test_cli_can_prepare_simulate_inspect_and_review(self):
        executable=str(Path(forge.__file__).resolve().parent/'forge.py')
        planfile=self.root/'plan.json'; assessmentfile=self.root/'assessment.json'; compensationfile=self.root/'compensation.json'
        def run(*args, expected=0):
            result=subprocess.run([sys.executable,'-I','-B',executable,'--data-root',str(self.data),*map(str,args)],
                                  capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,expected,result.stdout+result.stderr)
            return json.loads(result.stdout)
        code="from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(Path('source.txt').read_bytes())"
        plan=run('effect-plan','--workspace',self.workspace,'--destination',self.target,'--expected-after',self.sha,
                 '--input','source.txt','--output',planfile,'--',sys.executable,'-c',code,self.target)
        self.assertEqual(run('run',planfile)['simulation']['transition'],'create')
        self.assertEqual(run('run',planfile,'--execute','--expect-plan',plan['plan_id'])['status'],'succeeded')
        assessment=run('inspect-effect',planfile,'--output',assessmentfile)
        remove="from pathlib import Path; import sys; Path(sys.argv[1]).unlink()"
        compensation=run('compensation-plan','--plan',planfile,'--assessment',assessmentfile,'--expect-assessment',assessment['assessment_id'],
            '--reviewer','reviewer','--reason','verified fixture','--attest-effect-owned','--attest-effects-reconciled','--attest-no-inflight',
            '--output',compensationfile,'--',sys.executable,'-c',remove,self.target)
        self.assertEqual(run('run',compensationfile,'--execute','--expect-plan',compensation['plan_id'])['status'],'succeeded')
        self.assertFalse(self.target.exists())

    def test_cli_reviewed_recovery_keeps_original_failed_receipt(self):
        executable=str(Path(forge.__file__).resolve().parent/'forge.py')
        planfile=self.root/'failed.json'; assessmentfile=self.root/'assessment.json'; recoveryfile=self.root/'recovery.json'
        def run(*args, expected=0):
            result=subprocess.run([sys.executable,'-I','-B',executable,'--data-root',str(self.data),*map(str,args)],
                                  capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,expected,result.stdout+result.stderr)
            return json.loads(result.stdout)
        original=run('effect-plan','--workspace',self.workspace,'--destination',self.target,'--expected-after',self.sha,
                     '--input','source.txt','--output',planfile,'--',sys.executable,'-c','raise SystemExit(7)')
        failed=run('run',planfile,'--execute','--expect-plan',original['plan_id'],expected=2)
        self.assertEqual(failed['status'],'failed')
        assessment=run('inspect-effect',planfile,'--output',assessmentfile)
        self.assertEqual(assessment['relation'],'matches_reviewed_before')
        code="from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(Path('source.txt').read_bytes())"
        recovery=run('recovery-plan','--plan',planfile,'--assessment',assessmentfile,'--expect-assessment',assessment['assessment_id'],
            '--reviewer','reviewer','--reason','fixture reconciled','--attest-effects-reconciled','--attest-no-inflight',
            '--input','source.txt','--output',recoveryfile,'--',sys.executable,'-c',code,self.target)
        self.assertEqual(run('run',recoveryfile)['simulation']['transition'],'create')
        self.assertEqual(run('run',recoveryfile,'--execute','--expect-plan',recovery['plan_id'])['status'],'succeeded')
        self.assertEqual(self.target.read_bytes(),self.source.read_bytes())
        self.assertEqual(forge.lookup_receipt(original['plan_id'],self.data),failed)


if __name__=='__main__': unittest.main()
