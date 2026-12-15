"""Revision-bound withdrawal of a complete selected producer output."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('knowledge_provenance_test', ROOT / 'knowledge.py')
k = importlib.util.module_from_spec(spec)
spec.loader.exec_module(k)
ARCHIVE = ROOT.parent / 'aegisarchive'
WHEN = '2026-01-01T00:00:00Z'


class SourceProvenance(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.c = k.Collection(Path(self.temp.name).resolve() / 'data', 'test', ARCHIVE)
        self.addCleanup(self.c.close)

    def record(self, identity, value, producer='aegis-motion'):
        return {'id':identity, 'kind':'note', 'uri':'urn:fictional:'+identity,
                'title':identity, 'text':value, 'metadata':{'provenance':{
                    'producer':producer, 'source_revision':'a'*64,
                    'receipt_sha256':'b'*64, 'basis':'operator_selected'}}}

    def test_source_snapshot_withdraws_only_selected_revision_and_preserves_history(self):
        self.c.ingest(k.new_batch(self.c, 'motion:run:a', [self.record('one','saffron'),
            self.record('two','saffron')], WHEN))
        self.c.ingest(k.new_batch(self.c, 'forge:plan', [self.record('three','saffron','aegis-forge')], WHEN))
        snapshot = self.c.source_manifest('motion:run:a')
        self.assertEqual(len(snapshot['records']), 2)
        self.assertEqual(len(self.c.search('saffron')['hits']), 3)
        self.assertEqual(self.c.search('saffron')['hits'][0]['provenance']['basis'], 'operator_selected')
        self.c.withdraw_source(snapshot, snapshot['snapshot_sha256'], WHEN)
        self.assertTrue(self.c.withdraw_source(snapshot, snapshot['snapshot_sha256'], WHEN)['replayed'])
        self.assertEqual([h['uri'] for h in self.c.search('saffron')['hits']], ['urn:fictional:three'])
        self.assertEqual(self.c.db.execute('SELECT count(*) FROM versions').fetchone()[0], 3)
        self.assertEqual(self.c.source_manifest('motion:run:a')['records'], [])

    def test_concurrent_page_cannot_rewind_a_source_withdrawal(self):
        source = 'motion:run:a'
        self.c.ingest(k.new_batch(self.c, source, [self.record('one','before')], WHEN, after='first'))
        snapshot = self.c.source_manifest(source)
        other = k.Collection(self.c.root, 'test', ARCHIVE)
        self.addCleanup(other.close)
        current = self.c.cursor

        def advance_after_read(key):
            before = current(key)
            if before == 'first':
                other.ingest(k.new_batch(other, source, [], WHEN, after='second'))
            return before

        with patch.object(self.c, 'cursor', side_effect=advance_after_read):
            with self.assertRaisesRegex(ValueError, 'checkpoint_conflict'):
                self.c.withdraw_source(snapshot, snapshot['snapshot_sha256'], WHEN)
        self.assertEqual(self.c.cursor(source), 'second')
        self.assertEqual(self.c.source_manifest(source), snapshot)
        receipt = self.c.withdraw_source(snapshot, snapshot['snapshot_sha256'], WHEN)
        self.assertFalse(receipt['checkpoint_advanced'])
        self.assertEqual(self.c.cursor(source), 'second')

    def test_cli_roundtrips_source_manifest_above_one_megabyte(self):
        source = 'motion:long'
        records = [self.record('a'*4000 + str(i), 'fixture') for i in range(260)]
        self.c.ingest(k.new_batch(self.c, source, records, WHEN))
        cli = [sys.executable, '-I', '-B', str(ROOT/'knowledge.py'), '--data-root', str(self.c.root),
               '--archive-root', str(ARCHIVE), '--collection', 'test']
        manifest = self.c.root/'selected.json'
        with manifest.open('xb') as stream:
            subprocess.run(cli + ['source-manifest', source], stdout=stream, check=True, timeout=30)
        self.assertGreater(manifest.stat().st_size, 1024*1024)
        snapshot = json.loads(manifest.read_bytes())
        result = subprocess.run(cli + ['withdraw-source', str(manifest), '--expect-snapshot',
                                snapshot['snapshot_sha256'], '--observed-at', WHEN],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['tombstones'], len(records))
        self.assertEqual(self.c.source_manifest(source)['records'], [])

    def test_stale_snapshot_refuses_whole_withdrawal(self):
        self.c.ingest(k.new_batch(self.c, 'motion:run:a', [self.record('one','before'),
            self.record('two','before')], WHEN))
        snapshot = self.c.source_manifest('motion:run:a')
        self.c.ingest(k.new_batch(self.c, 'motion:run:a', [self.record('one','after')], WHEN))
        with self.assertRaisesRegex(ValueError, 'source_snapshot_conflict'):
            self.c.withdraw_source(snapshot, snapshot['snapshot_sha256'], WHEN)
        self.assertEqual(len(self.c.source_manifest('motion:run:a')['records']), 2)

    def test_source_manifest_is_bound_to_selected_collection(self):
        self.c.ingest(k.new_batch(self.c, 'motion:run:a', [self.record('one','before')], WHEN))
        snapshot = self.c.source_manifest('motion:run:a')
        other = k.Collection(self.c.root, 'other', ARCHIVE)
        self.addCleanup(other.close)
        other.ingest(k.new_batch(other, 'motion:run:a', [self.record('one','before')], WHEN))
        with self.assertRaisesRegex(ValueError, 'invalid_source_manifest'):
            other.withdraw_source(snapshot, snapshot['snapshot_sha256'], WHEN)
        self.assertEqual(len(other.source_manifest('motion:run:a')['records']), 1)

    def test_dependency_revision_change_and_withdrawal_hide_derived_outputs(self):
        self.c.ingest(k.new_batch(self.c, 'documents', [self.record('source','original')], WHEN))
        original = next(iter(self.c.active().values()))
        derived = self.record('derived','orchid')
        derived['metadata']['provenance']['dependencies'] = [
            {'id':original['record_id'], 'revision':original['revision']}]
        self.c.ingest(k.new_batch(self.c, 'motion:derived', [derived], WHEN))
        parent = next(item for item in self.c.active().values() if item['id'] == 'derived')
        descendant = self.record('descendant','violet','aegis-forge')
        descendant['metadata']['provenance']['dependencies'] = [
            {'id':parent['record_id'], 'revision':parent['revision']}]
        self.c.ingest(k.new_batch(self.c, 'forge:derived', [descendant], WHEN))
        self.assertEqual(len(self.c.search('orchid')['hits']), 1)
        update = self.c.ingest(k.new_batch(self.c, 'documents', [self.record('source','revised')], WHEN))
        self.assertEqual(update['dependent_withdrawals'], 2)
        self.assertEqual(self.c.search('orchid')['hits'], [])
        self.assertEqual(self.c.search('violet')['hits'], [])
        with self.assertRaisesRegex(ValueError, 'provenance_dependency_not_current'):
            self.c.ingest(k.new_batch(self.c, 'motion:derived', [derived], '2026-01-02T00:00:00Z'))
        current = self.c.active()[original['record_id']]
        derived['metadata']['provenance']['dependencies'][0]['revision'] = current['revision']
        self.c.ingest(k.new_batch(self.c, 'motion:derived', [derived], '2026-01-03T00:00:00Z'))
        self.c.withdraw(current['record_id'], current['revision'], '2026-01-04T00:00:00Z')
        self.assertEqual(self.c.search('orchid')['hits'], [])
        self.assertGreaterEqual(self.c.db.execute('SELECT count(*) FROM versions').fetchone()[0], 4)


if __name__ == '__main__':
    unittest.main()
