# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Selected synthetic evidence through the committed Workbench CLI."""
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


class ImprovementCLI(unittest.TestCase):
    def test_owner_evidence_frozen_guard_and_review_only_proposal(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory).resolve();data=base/'data';source=base/'source';source.mkdir()
            (source/'one.txt').write_text('fictional water telemetry sentinel')
            (source/'two.txt').write_text('fictional forest telemetry sentinel')
            def call(*args,expected=0):
                process=subprocess.run([sys.executable,'-I','-B',str(ROOT/'workbench.py'),'--data-root',str(data),*map(str,args)],
                    capture_output=True,text=True,timeout=30)
                self.assertEqual(process.returncode,expected,process.stderr+process.stdout)
                return json.loads(process.stdout) if process.stdout else process.stderr
            def save(name,value):
                path=base/name;raw=(json.dumps(value,sort_keys=True)+'\n').encode();path.write_bytes(raw)
                return path,hashlib.sha256(raw).hexdigest()
            call('run','knowledge','--','--collection','selected','scan',source,'--observed-at','2026-01-01T00:00:00Z')
            labels,digest=save('labels.json',{'schema_version':1,'cases':[
                {'id':'no','query':'water turbine','title':'','text':'Water.', 'expected':None}]})
            result=call('evaluate-passages',labels,'--expect-cases',digest,'--min-query-coverage','1')
            self.assertTrue(result['per_case'][0]['abstained'])
            self.assertEqual(result['min_query_coverage'],1)
            retrieved=call('grounded','water','--collection','selected','--min-query-coverage','1')
            self.assertFalse(retrieved['abstained'])
            self.assertEqual(retrieved['min_query_coverage'],1)
            self.assertIn('invalid_min_query_coverage',str(call('grounded','water','--collection','selected',
                                                                 '--min-query-coverage','nan',expected=2)))
            cases,_=save('cases.json',{'schema_version':1,'cases':[
                {'query':'water','expected_uris':[(source/'one.txt').as_uri()]},
                {'query':'forest','expected_uris':[(source/'two.txt').as_uri()]}]})
            report=call('benchmark','--collection','selected','--cases',cases,'--limit','1')
            self.assertEqual(report['recall_at_k'],1)
            baseline,bsha=save('baseline.json',report)
            candidate=json.loads(json.dumps(report));candidate['per_case'][0]['recall']=0;candidate['per_case'][0]['reciprocal_rank']=0
            candidate['recall_at_k']=statistics.mean(row['recall'] for row in candidate['per_case'])
            candidate['mrr_at_k']=statistics.mean(row['reciprocal_rank'] for row in candidate['per_case'])
            changed,csha=save('candidate.json',candidate)
            workspace=base/'workspace';workspace.mkdir();plan_path=base/'plan.json'
            plan=call('run','forge','--','plan','--workspace',workspace,'--output',plan_path,'--',sys.executable,'-c','raise SystemExit(7)')
            call('run','forge','--','run',plan_path,'--execute','--expect-plan',plan['plan_id'],expected=2)
            motion=call('run','motion','--','analyse',ROOT/'modules/aegis-motion/fixtures/synthetic.json','--run-id','fictional')
            motion_path,_=save('motion.json',motion)
            archive,archive_sha=save('archive.json',{'schema_version':1,'discovered':1,
                'counts':{'captured':0,'excluded':0,'failed':1,'pending':0,'unsupported':0},'complete':False,
                'limitations':['fictional'],'resources':[{'url':'https://example.test/private-sentinel','state':'failed'}],
                'archives':{'warc':{'sha256':'a'*64,'bytes':0},'cdx':{'sha256':'b'*64,'bytes':0}}})
            databases=[data/'knowledge/selected/state.sqlite3',data/'forge/operations.sqlite']
            before=[path.read_bytes() for path in databases]
            telemetry=call('telemetry','--maintenance','--motion-receipt',motion_path,'--forge-plan-id',plan['plan_id'],
                           '--benchmark-kind','retrieval','--benchmark-report',baseline,'--expect-benchmark',bsha,
                           '--archive-receipt',archive,'--expect-archive',archive_sha)
            self.assertEqual({event['source'] for event in telemetry['events']},
                             {'urn:aegis:workbench','urn:aegis:archive','urn:aegis:motion','urn:aegis:forge'})
            self.assertEqual(len(telemetry['events']),5);self.assertFalse(telemetry['external_effects'])
            self.assertNotIn('sentinel',json.dumps(telemetry));self.assertNotIn(str(base),json.dumps(telemetry))
            telemetry_path,tsha=save('telemetry.json',telemetry)
            comparison=call('frozen-compare','--kind','retrieval','--baseline',baseline,'--expect-baseline',bsha,
                            '--candidate',changed,'--expect-candidate',csha,expected=2)
            self.assertEqual(comparison['decision'],'hold');self.assertEqual(comparison['comparison']['regressed_cases'],1)
            proposal=call('repair-propose','--telemetry',telemetry_path,'--expect-telemetry',tsha,'--kind','retrieval',
                          '--baseline',baseline,'--expect-baseline',bsha,'--candidate',changed,'--expect-candidate',csha)
            self.assertEqual({item['kind'] for item in proposal['proposals']},
                             {'archive_capture_review','forge_operation_review','benchmark_regression'})
            self.assertEqual({item['evidence_sha256'] for item in proposal['proposals'] if item['kind']=='forge_operation_review'},
                             {event['data']['evidence_sha256'] for event in telemetry['events']
                              if event['type'] in ('org.aegis.maintenance.summary.v1','org.aegis.forge.outcome.v1')})
            self.assertFalse(proposal['execution_authorized']);self.assertFalse(proposal['automatic_remediation'])
            self.assertEqual(before,[path.read_bytes() for path in databases])
            self.assertIn('benchmark_file_digest_mismatch',call('frozen-compare','--kind','retrieval',
                '--baseline',baseline,'--expect-baseline','0'*64,'--candidate',changed,'--expect-candidate',csha,expected=2))


if __name__=='__main__':unittest.main()
