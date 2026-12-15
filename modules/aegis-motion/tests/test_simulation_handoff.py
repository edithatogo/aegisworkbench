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
