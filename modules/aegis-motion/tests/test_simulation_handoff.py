"""Fictional evidence and scenario selection; no simulation is run."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import motion
from test_conformance import document


class SimulationHandoff(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.revision=motion.record(self.root,'study','none',document())['revision']
        self.scenario=self.root/'scenario.toml';self.scenario.write_text('scenario_id = "synthetic"\n')
        self.seed=self.root/'seed.toml';self.seed.write_text('base_seed = 1\n')
        self.selection={'schema_version':'aegis-motion-kairos-selection/1','session':'study',
            'source_revision':self.revision,'reviewer':'alice','event_ids':['match-0-task_complete','open-0-task_start'],
            'scenario':{'path':str(self.scenario),'sha256':motion.digest(self.scenario.read_bytes())},
            'seed_manifest':{'path':str(self.seed),'sha256':motion.digest(self.seed.read_bytes())},
            'assumptions':['Fictional service times are assumed, not estimated.']}
        self.path=self.root/'selection.json';self.write_selection()

    def write_selection(self):
        self.path.write_bytes(motion.encoded(self.selection));self.sha=motion.digest(self.path.read_bytes())

    def fifo_selection(self):
        del self.selection['scenario'], self.selection['seed_manifest']
        ids = ['missing-0-task_start','match-0-task_start','open-0-task_start',
               'deviate-0-task_start','match-1-task_start']
        self.selection.update(schema_version='aegis-motion-kairos-fifo-selection/1',event_ids=ids,
            queue={key:dict(station=station,service_seconds=service,patience_seconds=patience)
                   for key,(station,service,patience) in zip(ids,[(0,5,2),(0,3,1),(1,7,4),(0,2,5),(0,8,9)],strict=True)})
        self.write_selection()

    def test_fifo_cli_keeps_ties_and_censoring_and_only_exports_numeric_tape(self):
        self.fifo_selection()
        command=subprocess.run([sys.executable,'-I','-B',str(ROOT/'motion.py'),'kairos-handoff','study',
            '--expect-revision',self.revision,'--reference',str(self.path),'--reference-sha256',self.sha,
            '--data-root',str(self.root),'--run-id','queue'],capture_output=True,text=True)
        self.assertEqual(command.returncode,0,command.stderr)
        out=self.root/'motion'/'queue'
        handoff=json.loads((out/'kairos-handoff.json').read_bytes())
        tape=(out/'queue.tsv').read_bytes()
        self.assertEqual(tape,b'0\t0\t5\t2\n0\t0\t3\t1\n1\t0\t7\t4\n0\t0\t2\t5\n0\t120\t8\t9\n')
        self.assertEqual(handoff['schema_version'],'aegis-motion-kairos-fifo-handoff/1')
        self.assertEqual(motion.digest(tape),handoff['fifo']['tape_sha256'])
        self.assertEqual(handoff['selection_sha256'],self.sha)
        self.assertEqual([e['id'] for e in handoff['source_events']],self.selection['event_ids'])
        self.assertIn('right_censored',[t['status'] for t in handoff['task_statuses']])
        self.assertFalse(handoff['model_executed'])
        self.assertIsNone(handoff['simulated_results'])
        self.assertNotIn('task_start',command.stdout)

    def test_fifo_uses_exact_relative_seconds_without_rounding(self):
        events=[dict(id=k,kind='task_start',at='2026-12-01T09:00:'+s+'Z')
                for k,s in [('a','00.200'),('b','01.200')]]
        params={k:dict(station=i,service_seconds=3,patience_seconds=2) for i,k in enumerate(('a','b'))}
        self.assertEqual(motion.kairos_fifo(events,params)['rows'],[[0,0,3,2],[1,1,3,2]])
        for bad in ('2026-12-01T09:00:01.201Z','2200-12-01T09:00:00.200Z'):
            events[1]['at']=bad
            with self.assertRaises(ValueError):
                motion.kairos_fifo(events,params)

    def test_fifo_selection_follows_reviewed_withdrawals(self):
        self.fifo_selection()
        d=document()
        d['corrections']=[dict(event_id='open-0-task_start',replacement=None,reviewer='alice',reason='test')]
        newer=motion.record(self.root,'study',self.revision,d)['revision']
        with self.assertRaisesRegex(ValueError,'stale session'):
            motion.kairos_handoff(self.root,'study',self.revision,self.path,self.sha)
        self.selection['source_revision']=newer
        self.write_selection()
        with self.assertRaisesRegex(ValueError,'effective source'):
            motion.kairos_handoff(self.root,'study',newer,self.path,self.sha)

    def test_fifo_requires_exact_reviewed_start_parameters(self):
        self.fifo_selection()
        saved=motion.encoded(self.selection)
        for fault in ('missing','extra','boolean','zero','overflow','wrong_station','one_station',
                      'out_of_order','non_start','duplicate','extra_field','stale'):
            with self.subTest(fault=fault):
                self.selection=json.loads(saved)
                ids=self.selection['event_ids']
                queue=self.selection['queue']
                param=queue[ids[0]]
                if fault=='missing': del queue[ids[0]]
                if fault=='extra': queue['unknown']=param
                if fault=='boolean': param['station']=False
                if fault=='zero': param['patience_seconds']=0
                if fault=='overflow': param['service_seconds']=2**32
                if fault=='wrong_station': param['station']=2
                if fault=='one_station': queue[ids[2]]['station']=0
                if fault=='out_of_order': ids.reverse()
                if fault=='non_start':
                    queue['match-0-task_complete']=queue.pop(ids[0])
                    ids[0]='match-0-task_complete'
                if fault=='duplicate': ids.append(ids[0])
                if fault=='extra_field': param['inferred']=True
                if fault=='stale': self.selection['source_revision']='0'*64
                self.write_selection()
                with self.assertRaises(ValueError):
                    motion.kairos_handoff(self.root,'study',self.revision,self.path,self.sha)

    def test_bound_handoff_separates_data_assumptions_and_censoring(self):
        result=motion.kairos_handoff(self.root,'study',self.revision,self.path,self.sha)
        self.assertEqual([e['id'] for e in result['source_events']],self.selection['event_ids'])
        self.assertEqual({row['task']:row['status'] for row in result['task_statuses']},
                         {'match-0':'complete','open-0':'right_censored'})
        self.assertEqual(result['assumptions'],self.selection['assumptions'])
        self.assertIsNone(result['simulated_results']);self.assertFalse(result['model_executed'])
        command=subprocess.run([sys.executable,'-B',str(ROOT/'motion.py'),'kairos-handoff','study',
            '--expect-revision',self.revision,'--reference',str(self.path),'--reference-sha256',self.sha,
            '--data-root',str(self.root),'--run-id','handoff'],capture_output=True,text=True,check=True)
        self.assertEqual(json.loads((self.root/'motion'/'handoff'/'kairos-handoff.json').read_bytes()),result)
        self.assertEqual(json.loads(command.stdout)['status'],'complete')

    def test_a_blank_assumption_is_not_a_review(self):
        self.selection['assumptions']=['  '];self.write_selection()
        with self.assertRaisesRegex(ValueError,'explicit model assumptions'):
            motion.kairos_handoff(self.root,'study',self.revision,self.path,self.sha)

    def test_changed_inputs_and_unselected_ids_are_rejected(self):
        with self.assertRaises(ValueError): motion.kairos_handoff(self.root,'study','0'*64,self.path,self.sha)
        with self.assertRaises(ValueError): motion.kairos_handoff(self.root,'study',self.revision,self.path,'0'*64)
        self.scenario.write_text('changed')
        with self.assertRaises(ValueError): motion.kairos_handoff(self.root,'study',self.revision,self.path,self.sha)
        self.selection['scenario']['sha256']=motion.digest(self.scenario.read_bytes())
        self.selection['event_ids']=['missing'];self.write_selection()
        with self.assertRaises(ValueError): motion.kairos_handoff(self.root,'study',self.revision,self.path,self.sha)
        self.selection['event_ids']=['match-0-task_complete'];self.selection['assumptions']=[];self.write_selection()
        with self.assertRaises(ValueError): motion.kairos_handoff(self.root,'study',self.revision,self.path,self.sha)


if __name__ == '__main__': unittest.main()
