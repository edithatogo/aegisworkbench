"""Explicit source-bound costing handoff; synthetic transport only."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import motion
from test_conformance import document


def request():
    source = {'id':'synthetic-source','version':'1','evidence':'synthetic','access':'public','validation':'unvalidated'}
    return {'schema_version':'0.1','run_id':'synthetic-cost','knowledge_cutoff':'2026-12-01',
            'policy':{'id':'synthetic','version':'1','currency':'AUD','price_year':2026,
                      'perspective':'provider','basis':'economic_cost','rounding':{'scale':2,'mode':'half_even'}},
            'quotes':[{'id':'q1','kind':'resource_use','target':'staff_time','unit':'minute',
                       'amount':'2.00','per_quantity':'1','currency':'AUD','price_year':2026,
                       'basis':'economic_cost','components':['salary'],'valid_from':'2026-01-01',
                       'valid_to':'2027-01-01','known_from':'2026-01-01','source':source}],
            'usage':[{'id':'u1','use_id':'use1','kind':'resource_use','target':'staff_time','unit':'minute',
                      'quantity':'5','service_date':'2026-12-01','quote_id':'q1','source':source}]}


def bundle(revision):
    return {'schema_version':'aegis-motion-dapane-bundle/1','session':'study','source_revision':revision,
            'reviewer':'alice','request':request(),
            'bindings':[{'usage_id':'u1','task':'match-0','event_ids':['match-0-task_complete'],
                         'basis':'Fictional explicitly supplied use; no duration inference'}]}


def seal(report):
    report.pop('output_digest',None)
    raw=json.dumps(report,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    report['output_digest']='sha256:'+motion.digest(b'dapane:output:0.1\n'+raw)
    return report


def fake_response():
    req=request(); line={**req['usage'][0],'quantity':{'numerator':'5','denominator':'1'},'components':['salary']}
    zero={'numerator':'0','denominator':'1'}
    return seal({'schema_version':'0.1','run_id':req['run_id'],'status':'complete','engine_version':'0.1.0',
                 'method_version':'dapane-exact-v0.1.0','input_digest':'sha256:'+'1'*64,'policy':req['policy'],
                 'lines':[line],'quote_snapshots':req['quotes'],'context':{},'allocations':[],'object_totals':[],
                 'totals':{'exact':{'numerator':'10','denominator':'1'},'rounded':'10.00','rounding_adjustment':zero,
                           'directly_attributed':'0.00','allocated':'0.00','unattributed':'10.00'}})


class Costing(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.revision=motion.record(self.root,'study','none',document())['revision']
        self.path=self.root/'bundle.json';self.path.write_bytes(motion.encoded(bundle(self.revision)))
        self.sha=motion.digest(self.path.read_bytes());self.binary=Path(sys.executable).resolve()
        self.bin_hash=motion.digest(self.binary.read_bytes())

    def call(self):
        return motion.dapane_evaluate(self.root,'study',self.revision,self.path,self.sha,str(self.binary),self.bin_hash)

    def test_explicit_quantity_evidence_and_stdin(self):
        with patch.object(motion.subprocess,'run',return_value=subprocess.CompletedProcess([],0,motion.encoded(fake_response()))) as run:
            result=self.call()
        self.assertEqual(result['result']['totals']['rounded'],'10.00')
        self.assertEqual(result['bindings'][0]['event_ids'],['match-0-task_complete'])
        self.assertEqual(run.call_args.args[0],[str(self.binary),'evaluate','-'])
        self.assertEqual(json.loads(run.call_args.kwargs['input']),request())
        self.assertIn('completeness unknown',result['coverage'])

    def test_bad_evidence_and_hash_rejected_before_provider(self):
        for field,value in [('task','open-0'),('event_ids',['unknown']),('event_ids',[]),('usage_id','unknown'),('basis','  ')]:
            content=bundle(self.revision);content['bindings'][0][field]=value
            self.path.write_bytes(motion.encoded(content));self.sha=motion.digest(self.path.read_bytes())
            with self.subTest(field=field,value=value),patch.object(motion.subprocess,'run') as run,self.assertRaises(ValueError):
                self.call()
            run.assert_not_called()
        with patch.object(motion.subprocess,'run') as run,self.assertRaises(ValueError):
            motion.dapane_evaluate(self.root,'study',self.revision,self.path,'0'*64,str(self.binary),self.bin_hash)
        run.assert_not_called()

    def test_missing_components_or_unselected_quote_refused_before_provider(self):
        for key,field in [('quotes','components'),('usage','quote_id')]:
            content=bundle(self.revision)
            del content['request'][key][0][field]
            self.path.write_bytes(motion.encoded(content))
            self.sha=motion.digest(self.path.read_bytes())
            with self.subTest(field=field),patch.object(motion.subprocess,'run') as run,self.assertRaises(ValueError):
                self.call()
            run.assert_not_called()

    def test_added_source_locator_refused_even_when_redigested(self):
        for key in ('lines','quote_snapshots'):
            response=fake_response()
            row=response[key][0]
            row['source']={**row['source'],'locator':'unselected'}
            with self.subTest(key=key),patch.object(motion.subprocess,'run',
                    return_value=subprocess.CompletedProcess([],0,motion.encoded(seal(response)))),self.assertRaises(ValueError):
                self.call()

    def test_unrequested_attribution_and_components_are_refused(self):
        for change in ({'event_id':'unselected'},{'object_ids':['other']},{'components':['different']}):
            response=fake_response()
            response['lines'][0].update(change)
            with self.subTest(change=change),patch.object(motion.subprocess,'run',
                    return_value=subprocess.CompletedProcess([],0,motion.encoded(seal(response)))),self.assertRaises(ValueError):
                self.call()

    def test_changed_provider_output_refused_even_when_redigested(self):
        for alteration in ('quantity','quote','policy','digest','missing'):
            response=copy.deepcopy(fake_response())
            if alteration == 'quantity': response['lines'][0]['quantity']['numerator']='6'
            elif alteration == 'quote': response['quote_snapshots'][0]['amount']='3.00'
            elif alteration == 'policy': response['policy']['currency']='USD'
            elif alteration == 'missing': response.pop('totals')
            if alteration != 'digest': seal(response)
            else: response['output_digest']='sha256:'+'0'*64
            with self.subTest(alteration=alteration),patch.object(motion.subprocess,'run',return_value=subprocess.CompletedProcess([],0,motion.encoded(response))),self.assertRaises(ValueError):
                self.call()


if __name__ == '__main__': unittest.main()
