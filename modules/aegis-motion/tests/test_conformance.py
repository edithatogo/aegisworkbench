"""Fictional reviewed Petri-net cases and untrusted provider responses."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import motion

P1, P2, P3, A, B = [f'00000000-0000-0000-0000-{i:012d}' for i in range(1, 6)]


def model():
    return {'places': {p:{'id':p} for p in (P1,P2,P3)},
            'transitions': {A:{'id':A,'label':'A'}, B:{'id':B,'label':'B'}},
            'arcs': [{'from_to':{'type':kind,'nodes':[a,b]},'weight':1} for kind,a,b in
                     [('PlaceTransition',P1,A),('TransitionPlace',A,P2),
                      ('PlaceTransition',P2,B),('TransitionPlace',B,P3)]],
            'initial_marking':{P1:1},'final_markings':[{P3:1}]}


def document():
    events = []
    for case, labels in [('match',['A','B']),('missing',['A']),('deviate',['A','C']),('tied',['A','B']),('open',['A'])]:
        for index, label in enumerate(labels):
            task = f'{case}-{index}'
            def event(kind, minute):
                return {'id':f'{task}-{kind}','at':f'2026-12-01T09:{minute:02d}:00Z',
                        'kind':kind,'actor':'reviewer','case':case,'task':task,'label':label,'source':'manual'}
            events.append(event('task_start',index*2))
            if case != 'open': events.append(event('task_complete',5 if case == 'tied' else index*2+1))
    events.sort(key=lambda e:e['at'])
    return {'schema_version':motion.SCHEMA,'events':events,'snapshot_at':'2026-12-01T09:10:00Z'}


def response():
    sync = lambda transition, i: {'SyncMove':{'transition':transition,'trace_event_index':i}}
    model_move = {'ModelMove':{'transition':B}}
    log = {'LogMove':{'trace_event_index':1}}
    return {'max_states':100000,'cases':[
        {'case':'match','result':{'cost':0,'states_visited':3,'moves':[sync(A,0),sync(B,1)]},'error':None},
        {'case':'missing','result':{'cost':1,'states_visited':5,'moves':[sync(A,0),model_move]},'error':None},
        {'case':'deviate','result':{'cost':2,'states_visited':9,'moves':[sync(A,0),model_move,log]},'error':None}]}


class Conformance(unittest.TestCase):
    def test_bridge_refusal_requires_a_controlled_exit_and_no_output(self):
        from qualify_rust4pm_bridge import pipe
        for code, output in ((0,b''), (101,b''), (-9,b''), (1,b'partial')):
            with self.subTest(code=code, output=output), patch.object(
                    subprocess, 'run', return_value=subprocess.CompletedProcess([], code, output)):
                with self.assertRaises(ValueError):
                    pipe('bridge', ['roundtrip-ocel','json','xml'], b'{}', accepted=False)
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, b'')):
            self.assertEqual(pipe('bridge', ['roundtrip-ocel','json','xml'], b'{}', accepted=False), b'')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.revision = motion.record(self.root,'study','none',document())['revision']
        self.reference = self.root/'reference.json'
        self.reference.write_bytes(motion.encoded({'schema_version':'aegis-motion-petri-reference/1',
            'reviewer':'alice','cases':['match','missing','deviate','tied','open','unknown'],'model':model()}))
        self.refhash = motion.digest(self.reference.read_bytes())
        self.binary = Path(sys.executable).resolve()
        self.bin_hash = motion.digest(self.binary.read_bytes())

    def call(self):
        return motion.rust4pm_conformance(self.root,'study',self.revision,self.reference,self.refhash,
                                          str(self.binary),self.bin_hash)

    def test_checked_moves_and_selected_censoring(self):
        with patch.object(motion.subprocess,'run',return_value=subprocess.CompletedProcess([],0,motion.encoded(response()))) as run:
            result = self.call()
        rows = {row['case']:row for row in result['cases']}
        self.assertEqual([rows[k]['alignment']['cost'] for k in ('match','missing','deviate')],[0,1,2])
        self.assertTrue(all(rows[k]['status']=='not_assessable' for k in ('tied','open','unknown')))
        self.assertEqual(rows['match']['event_ids'],['match-0-task_complete','match-1-task_complete'])
        self.assertEqual(run.call_args.args[0],[str(self.binary),'align'])
        request = json.loads(run.call_args.kwargs['input'])
        self.assertEqual([x['case'] for x in request['traces']],['match','missing','deviate'])
        self.assertFalse(result['causal_proof'])

    def test_model_coverage_counts_only_checked_paths_and_retains_unused_transitions(self):
        reference = json.loads(self.reference.read_bytes())
        net = reference['model']
        unused = '00000000-0000-0000-0000-000000000006'
        net['transitions'][unused] = {'id':unused,'label':'B'}
        net['final_markings'].append({P2:1})
        self.reference.write_bytes(motion.encoded(reference))
        self.refhash = motion.digest(self.reference.read_bytes())
        data = response()
        short = data['cases'][1]['result']
        short['moves'].pop()
        short['cost'] = 0
        with patch.object(motion.subprocess,'run',return_value=subprocess.CompletedProcess([],0,motion.encoded(data))):
            coverage = self.call()['model_coverage']
        self.assertEqual(coverage, {
            'aligned_cases':3,'not_assessable_cases':3,'zero_cost_cases':2,'log_moves':1,
            'final_marking_matches':[2,1],
            'transitions':{A:{'synchronous':3,'model_only':0},
                           B:{'synchronous':1,'model_only':1},
                           unused:{'synchronous':0,'model_only':0}}})

    def test_silent_model_move_is_not_a_deviation_or_an_observation(self):
        reference = json.loads(self.reference.read_bytes())
        reference['cases'] = ['missing']
        reference['model']['transitions'][B]['label'] = None
        self.reference.write_bytes(motion.encoded(reference))
        self.refhash = motion.digest(self.reference.read_bytes())
        data = response()
        data['cases'] = data['cases'][1:2]
        data['cases'][0]['result']['cost'] = 0
        with patch.object(motion.subprocess,'run',return_value=subprocess.CompletedProcess([],0,motion.encoded(data))):
            coverage = self.call()['model_coverage']
        self.assertEqual(coverage['zero_cost_cases'],1)
        self.assertEqual(coverage['transitions'][B],{'synchronous':0,'model_only':1})

    def test_failed_and_held_cases_never_count_as_fitted(self):
        data = response()
        for row in data['cases']:
            row.update(result=None,error='state budget')
        with patch.object(motion.subprocess,'run',return_value=subprocess.CompletedProcess([],0,motion.encoded(data))):
            coverage = self.call()['model_coverage']
        self.assertEqual(coverage, {
            'aligned_cases':0,'not_assessable_cases':6,'zero_cost_cases':0,'log_moves':0,
            'final_marking_matches':[0],
            'transitions':{t:{'synchronous':0,'model_only':0} for t in (A,B)}})

    def test_simultaneous_completions_have_no_ordered_variant(self):
        events=[e for e in document()['events'] if e['case']=='tied']
        for order in (events,events[:2]+events[:1:-1]):
            report=motion.analyse(order)
            self.assertEqual(report['variants'],[])
            self.assertEqual(report['tied_completion_cases'],['tied'])
            self.assertEqual(len(motion.exports(order)[0]['events']),4)

    def test_bad_provider_paths_and_identities_are_rejected(self):
        for change in ('cost','order','transition','case','missing','status'):
            bad = copy.deepcopy(response())
            if change == 'cost': bad['cases'][0]['result']['cost'] = 9
            elif change == 'order': bad['cases'][0]['result']['moves'].reverse()
            elif change == 'transition': bad['cases'][0]['result']['moves'][0]['SyncMove']['transition'] = B
            elif change == 'case': bad['cases'][0]['case'] = 'unselected'
            elif change == 'missing': bad['cases'].pop()
            else: bad['cases'][0]['error'] = 'both result and error'
            with self.subTest(change=change), patch.object(motion.subprocess,'run',return_value=subprocess.CompletedProcess([],0,motion.encoded(bad))), self.assertRaises(ValueError):
                self.call()

    def test_hash_stale_revision_and_bad_model_fail_before_provider(self):
        with patch.object(motion.subprocess,'run') as run:
            with self.assertRaises(ValueError):
                motion.rust4pm_conformance(self.root,'study','0'*64,self.reference,self.refhash,str(self.binary),self.bin_hash)
            with self.assertRaises(ValueError):
                motion.rust4pm_conformance(self.root,'study',self.revision,self.reference,'0'*64,str(self.binary),self.bin_hash)
            bad = model(); bad['arcs'][0]['weight'] = 0
            with self.assertRaises(ValueError): motion.petri_reference(bad)
            bad = model(); bad['arcs'][0]['from_to']['nodes'][0] = P3
            with self.assertRaises(ValueError): motion.check_alignment(response()['cases'][0]['result'],['A','B'],motion.petri_reference(bad))
            run.assert_not_called()


if __name__ == '__main__': unittest.main()
