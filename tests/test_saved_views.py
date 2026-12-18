"""End-to-end reviewed organisation with fictional records and a real Forge ledger."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('view_workbench', Path(__file__).resolve().parents[1]/'workbench.py')
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)


class SavedViews(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.data = Path(root.name).resolve()
        self.forge = w.module_owner('forge')
        self.collection = w.module_owner('knowledge').Collection(self.data, 'case', w.archive_root())
        self.addCleanup(self.collection.close)
        self.ingest([self.record(n) for n in range(3)])
        self.group = next(p for p in self.collection.proposals()['proposals'] if p['kind'] == 'file_group')
        self.view = self.group['view_sha256']
        self.plan = w.view_plan(self.data, 'case', self.view)
        self.path = Path(self.plan['destination']['path'])

    def record(self, n, text='private fictional source'):
        return {'id':str(n), 'kind':'file', 'title':'draft', 'uri':'urn:file:'+str(n), 'text':text,
                'metadata':{'suffix':'.txt'}}

    def ingest(self, records=(), removed=()):
        batch = {'schema_version':1, 'source':'fixture', 'observed_at':'2026-01-01T00:00:00Z',
                 'cursor_before':None, 'cursor_after':None, 'records':list(records), 'tombstones':list(removed)}
        batch['batch_id'] = w.canonical_hash(batch)
        self.collection.ingest(batch)

    def run_plan(self, plan):
        return self.forge.execute_plan(plan, execute=True, expected=plan['plan_id'], data_root=self.data)

    def undo(self, assessment, owned=True):
        return w.undo_view_plan(self.data, self.plan, assessment, assessment['assessment_id'], 'reader',
                                'Remove reviewed fixture view', owned, True, True)

    def test_review_read_withdraw_and_compensate(self):
        simulation = self.forge.execute_plan(self.plan, data_root=self.data)
        self.assertEqual(simulation['simulation']['transition'], 'create')
        self.assertFalse(self.path.exists())
        self.assertNotIn('private fictional source', json.dumps(self.plan))
        self.assertEqual(self.run_plan(self.plan)['status'], 'succeeded')
        self.assertTrue(self.run_plan(self.plan)['duplicate'])
        self.assertNotIn('private fictional source', self.path.read_text())
        self.assertEqual(len(w.read_view(self.data, 'case', self.view)['items']), 3)
        self.ingest(removed=['0'])
        with self.assertRaises(ValueError):
            w.read_view(self.data, 'case', self.view)
        assessment = self.forge.inspect_effect(self.plan, data_root=self.data)
        with self.assertRaises(ValueError):
            self.undo(assessment, False)
        undo = self.undo(assessment)
        self.assertEqual(self.forge.execute_plan(undo, data_root=self.data)['simulation']['transition'], 'remove')
        self.assertEqual(self.run_plan(undo)['status'], 'succeeded')
        self.assertFalse(self.path.exists())
        self.assertEqual(len(self.collection.active()), 2)

    def test_stale_selection_never_creates_a_view(self):
        self.ingest([self.record(0, 'replacement')])
        with self.assertRaises(ValueError):
            w.view_plan(self.data, 'case', self.view)
        self.assertNotEqual(self.run_plan(self.plan)['status'], 'succeeded')
        self.assertFalse(self.path.exists())

    def test_changed_file_and_collisions_are_preserved(self):
        self.assertEqual(self.run_plan(self.plan)['status'], 'succeeded')
        assessment = self.forge.inspect_effect(self.plan, data_root=self.data)
        undo = self.undo(assessment)
        self.path.write_text('unrelated')
        for check in (lambda: self.undo(assessment), lambda: self.run_plan(undo),
                      lambda: w.view_plan(self.data, 'case', self.view),
                      lambda: w.read_view(self.data, 'case', self.view)):
            with self.assertRaises(ValueError):
                check()
        self.assertEqual(self.path.read_text(), 'unrelated')

    def test_wrong_ledger_is_refused_before_reservation_for_create_and_removal(self):
        other = self.data/'other'
        for execute in (False, True):
            with self.assertRaisesRegex(ValueError, 'ledger_root_mismatch'):
                self.forge.execute_plan(self.plan, execute=execute, expected=self.plan['plan_id'], data_root=other)
        self.assertFalse(other.exists())
        self.assertFalse(self.path.exists())
        self.run_plan(self.plan)
        undo = self.undo(self.forge.inspect_effect(self.plan, data_root=self.data))
        with self.assertRaisesRegex(ValueError, 'ledger_root_mismatch'):
            self.forge.execute_plan(undo, execute=True, expected=undo['plan_id'], data_root=other)
        self.assertTrue(self.path.exists())
        self.assertFalse(other.exists())
        self.run_plan(undo)
        with self.assertRaisesRegex(ValueError, 'already_recorded'):
            w.view_plan(self.data, 'case', self.view)
        self.assertFalse(self.path.exists())
