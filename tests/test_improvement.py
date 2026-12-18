# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Synthetic checks for selected telemetry and reviewed improvement evidence."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('improvement_extensions', ROOT/'extensions.py')
ext = importlib.util.module_from_spec(spec); spec.loader.exec_module(ext)
w = ext.w


class Improvement(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve(); self.data = self.base/'data'

    def report(self, scores):
        rows=[{'recall':score,'reciprocal_rank':score,'elapsed_seconds':1.0} for score in scores]
        return {'schema_version':1,'collection':'fictional','cases_sha256':'a'*64,'corpus_sha256':'b'*64,
                'k':1,'cases':len(rows),'recall_at_k':sum(scores)/len(scores),'mrr_at_k':sum(scores)/len(scores),
                'median_elapsed_seconds':1.0,'per_case':rows}

    def save(self, name, document):
        path=self.base/name; raw=json.dumps(document,sort_keys=True).encode();path.write_bytes(raw)
        return path,hashlib.sha256(raw).hexdigest()

    def test_citation_guard_counts_lost_rationales_once_and_checks_offsets(self):
        def report(complete):
            cases=[dict(id=str(i),score=1,seconds=1,exact_offsets=True,exact_labelled_sentence=True,
                        rationale_available=True,complete_single_sentence_rationale=flag)
                   for i,flag in enumerate(complete)]
            return dict(schema_version=1,task='scifact_cited_sentence',dataset_sha256='a'*64,
                        split_sha256=w.canonical_hash([r['id'] for r in cases]),citation_pairs=3,per_case=cases)
        a,b=report([True,False]),report([False,True])
        result=ext.frozen_compare('evaluation',*self.save('a',a),*self.save('b',b))
        self.assertEqual(result['decision'],'hold')
        self.assertEqual(result['comparison']['regressed_cases'],1)
        self.assertEqual(ext.guard(a,b,1)['decision'],'eligible_for_human_review')
        loss=report([False,False])
        self.assertEqual(ext.guard(a,loss,1)['decision'],'hold')
        self.assertEqual(ext.guard(a,loss)['citation_changes']['complete_single_sentence_rationale'],-1)
        loss['per_case'][0].update(exact_offsets=False,exact_labelled_sentence=False,score=0)
        self.assertEqual(ext.guard(a,loss)['regressed_cases'],1)
        dropped=copy.deepcopy(loss)
        dropped['per_case'][0]['exact_offsets']=True
        self.assertEqual(ext.guard(dropped,loss,1)['decision'],'hold')
        self.assertEqual(ext.guard(a,a)['decision'],'eligible_for_human_review')
        self.assertFalse(ext.guard(a,a)['automatic_promotion'])
        for field,value in [('exact_offsets',False),('score',0),('exact_labelled_sentence',False),
                            ('complete_single_sentence_rationale',1),('rationale_available',False)]:
            bad=copy.deepcopy(a)
            bad['per_case'][0][field]=value
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'invalid_citation'):
                ext.guard(a,bad)
        stale=dict(a,split_sha256='c'*64)
        with self.assertRaisesRegex(ValueError,'invalid_citation_cohort'):ext.guard(stale,stale)
        sources=['d'*64,'e'*64]
        linked=dict(a,beir_sha256=sources[0],original_sha256=sources[1],dataset_sha256=w.canonical_hash(sources))
        self.assertEqual(ext.guard(linked,linked)['decision'],'eligible_for_human_review')
        for field in ('beir_sha256','original_sha256'):
            bad=dict(linked);del bad[field]
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'invalid_citation_cohort'):
                ext.guard(linked,bad)
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'invalid_citation_cohort'):
                ext.guard(linked,dict(linked,**{field:'0'*64}))
        malformed=dict(linked,beir_sha256='x',dataset_sha256=w.canonical_hash(['x',sources[1]]))
        with self.assertRaisesRegex(ValueError,'invalid_citation_cohort'):ext.guard(malformed,malformed)
        with self.assertRaises(ValueError):ext.guard(a,dict(a,citation_pairs=4))
        b['per_case'][0]['rationale_available']=False
        with self.assertRaisesRegex(ValueError,'benchmark_cohort_changed'):ext.guard(a,b)

    def test_case_budget_never_waives_aggregate_recall_or_summary_checks(self):
        before={'schema_version':1,'dataset_sha256':'a'*64,'split_sha256':'b'*64,
                'task':'retrieval_mrr_at_3','provider':'fixture','mean_score':1,'median_seconds':1,
                'recall_at_3':1,'per_case':[{'id':i,'score':1,'seconds':1,'recall':1} for i in ('a','b')]}
        after=copy.deepcopy(before);after['per_case'][1]['recall']=.5;after['recall_at_3']=.75
        result=ext.frozen_compare('evaluation',*self.save('a',before),*self.save('b',after),max_case_regressions=1)
        self.assertEqual(result['decision'],'hold')
        self.assertEqual(result['comparison']['recall_change'],-.25)
        self.assertEqual(ext.evaluation_history([before,after],1)['entries'][0]['decision'],'hold')
        for key,value in [('schema_version',True),('mean_score',True),('mean_score',0),
                          ('median_seconds',200),('recall_at_3',0),('task',' ')]:
            bad={**before,key:value}
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):ext.guard(bad,bad)
        del after['per_case'][0]['recall']
        with self.assertRaises(ValueError):ext.guard(after,after)

    def test_strict_retrieval_reader_and_types(self):
        good=self.report([1]);path,_=self.save('report',good)
        for field in ('schema_version','mrr_at_k','recall_at_k','median_elapsed_seconds'):
            with self.subTest(field=field),self.assertRaises(ValueError):
                w.benchmark_compare_reports(good,{**good,field:True})
        for extra in ('"recall":0, "recall":1','"extra":1e999, "recall":1'):
            path.write_text(json.dumps(good).replace('"recall": 1',extra))
            with self.subTest(extra=extra),self.assertRaises(ValueError):w.benchmark_compare(path,path)

    def telemetry(self,*events):
        body={'schema_version':1,'events':list(events),'external_effects':False,'automatic_collection':False,
              'basis':'explicit_local_selection_redacted_summaries_hashes_are_not_signatures'}
        return {**body,'telemetry_id':w.canonical_hash(body)}

    def test_rehashed_telemetry_must_still_be_possible(self):
        def forge(**changes):
            return ext.telemetry_event('forge','forge.outcome',dict(
                {'evidence_sha256':'a'*64,'status':'failed','execution_attempted':True,
                 'elapsed_seconds':1,'postcondition':'mismatched'},**changes))
        def motion(**changes):
            return ext.telemetry_event('motion','motion.summary',dict(
                {'evidence_sha256':'b'*64,'events':2,'observations':1,'tasks':1,
                 'censored_cases':1,'global_active_seconds':1},**changes))
        def benchmark(**changes):
            return ext.telemetry_event('workbench','benchmark.summary',dict(
                {'evidence_sha256':'c'*64,'kind':'retrieval','cases':1,'mean_score':1,
                 'mean_recall':1,'median_seconds':1},**changes))
        ext.validate_telemetry(self.telemetry(forge(),motion(),benchmark()))
        for events in [[forge(status='succeeded')],[forge(execution_attempted=False)],
                       [forge(status='unverified_effect',postcondition=None)],
                       [forge(status='running_or_interrupted',execution_attempted=False,postcondition=None)],
                       [forge(),forge(status='succeeded',postcondition='matched')],
                       [motion(tasks=2)],[motion(censored_cases=2)],[motion(events=10001)],
                       [benchmark(cases=101)],[benchmark(mean_recall=None)],
                       [benchmark(),benchmark(evidence_sha256='d'*64)],
                       [forge(evidence_sha256=f'{n:064x}') for n in range(21)]]:
            with self.subTest(event=events[-1]['id']),self.assertRaises(ValueError):
                ext.validate_telemetry(self.telemetry(*events))

    def test_motion_checks_snapshot_and_censoring_even_with_fresh_hashes(self):
        motion=w.module_owner('motion')
        recording=json.loads((ROOT/'modules/aegis-motion/fixtures/synthetic.json').read_text())
        recording.update(events=recording['events'][:1],corrections=[],snapshot_at='2026-11-28T09:01:00Z')
        report=motion.analyse(motion.prepare(recording)[0],recording['snapshot_at'])
        run=self.data/'motion'/'example';run.mkdir(parents=True)
        (run/'events.json').write_text(json.dumps(recording))
        (run/'events.ocel.json').write_text('{}');(run/'events.xes').write_text('<log/>')
        def collect(raw):
            (run/'report.json').write_text(raw)
            receipt={'status':'complete','directory':str(run),'sha256':{p.name:w.sha256(p) for p in run.iterdir()}}
            return ext.collect_telemetry(self.data,motion_receipts=[self.save('motion',receipt)[0]])
        self.assertEqual(collect(json.dumps(report))['events'][0]['data']['censored_cases'],1)
        for raw in (json.dumps({**report,'censored_cases':[]}),json.dumps({**report,'snapshot_at':None}),
                    '{"event_count":0,'+json.dumps(report)[1:]):
            with self.subTest(raw=raw[:25]),self.assertRaises(ValueError):collect(raw)

    def test_proposal_keeps_each_failed_receipt_and_checks_revisions_again(self):
        outcomes=[ext.telemetry_event('forge','forge.outcome',{'evidence_sha256':key*64,'status':'failed',
                  'execution_attempted':True,'elapsed_seconds':None,'postcondition':None}) for key in ('a','b')]
        evidence=self.save('telemetry',self.telemetry(*outcomes))
        suite={'ok':True,'mode':'monorepo_trees','revisions':{'archive':'a'*40}}
        with patch.object(w,'verify',return_value=suite),patch.object(w,'git',return_value='a'*40):
            proposals=ext.repair_proposals(*evidence)['proposals']
            self.assertEqual([item['evidence_sha256'] for item in proposals],['a'*64,'b'*64])
        with patch.object(w,'verify',return_value=suite),patch.object(w,'git',side_effect=['a'*40,'b'*40]):
            with self.assertRaises(ValueError):ext.repair_proposals(*evidence)

    def test_exported_revision_map_must_match_inventoried_metadata(self):
        modules={owner:'a'*40 for owner in w.config()['modules']}
        metadata={**w.SOURCE_METADATA,'source_revision':'b'*40,'module_revisions':modules,
                  'build_python':'3.15.3','build_zlib':'fixture'}
        self.save('suite.json',w.config());self.save('release-metadata.json',metadata)
        files={p.name:{'bytes':p.stat().st_size,'sha256':w.sha256(p)} for p in self.base.iterdir()}
        revisions={'workbench':'b'*40,**modules}
        neighbor=self.base/'neighbor'; neighbor.mkdir()
        with patch.object(w,'ROOT',self.base):
            for change in ({},{'forge':'c'*40},{'workbench':'c'*40},{'archive':'/private/SECRET'},{'extra':'a'*40}):
                self.save('release-manifest.json',{**w.SOURCE_FORMAT,'files':files,'revisions':{**revisions,**change}})
                result=w.verify()
                with self.subTest(change=change):
                    self.assertEqual(result['ok'],not change)
                    self.assertEqual(w.verify(export_root=neighbor/'..'),result)
                    self.assertNotIn('SECRET',json.dumps(result))
            for change in ({'revision_kind':'commit'},{'runtime_included':True},{'schema_version':True}):
                self.save('release-manifest.json',{**w.SOURCE_FORMAT,'files':files,'revisions':revisions,**change})
                self.assertFalse(w.verify()['ok'])
            m,_=self.save('release-metadata.json',{**metadata,'publisher_signature':'supplied'})
            files[m.name]={'bytes':m.stat().st_size,'sha256':w.sha256(m)}
            self.save('release-manifest.json',{**w.SOURCE_FORMAT,'files':files,'revisions':revisions})
            self.assertFalse(w.verify()['ok'])

    def test_balanced_average_cannot_hide_a_case_regression(self):
        before,_=self.save('before.json',self.report([1,0]));after,_=self.save('after.json',self.report([0,1]))
        result=w.benchmark_compare(before,after)
        self.assertEqual(result['recall_change'],0);self.assertEqual(result['mrr_change'],0)
        self.assertEqual(result['regressed_cases'],1);self.assertFalse(result['no_relevance_regression'])

    def test_frozen_comparison_checks_exact_bytes_scope_and_per_case_results(self):
        before,bsha=self.save('before.json',self.report([1,0]));after,asha=self.save('after.json',self.report([0,1]))
        result=ext.frozen_compare('retrieval',before,bsha,after,asha)
        self.assertEqual(result['decision'],'hold');self.assertEqual(result['comparison']['regressed_cases'],1)
        self.assertFalse(result['automatic_promotion'])
        with self.assertRaisesRegex(ValueError,'benchmark_file_digest_mismatch'):
            ext.frozen_compare('retrieval',before,'0'*64,after,asha)
        changed=copy.deepcopy(self.report([0,1]));changed['corpus_sha256']='c'*64
        changed_path,changed_sha=self.save('changed.json',changed)
        with self.assertRaisesRegex(ValueError,'benchmark_comparison_scope_changed'):
            ext.frozen_compare('retrieval',before,bsha,changed_path,changed_sha)

    def test_maintenance_reports_linked_knowledge_without_following_it(self):
        outside=self.base/'private-sentinel';outside.mkdir();self.data.mkdir()
        (outside/'state.sqlite3').write_bytes(b'fictional')
        root=self.data/'knowledge'
        root.symlink_to(outside,target_is_directory=True)
        doctor={'suite':{'ok':True,'failures':[]}}
        with patch.object(w,'doctor',return_value=doctor),patch.object(w,'health_json') as inspect:
            for path in (root,root/'private-sentinel'):
                if path!=root:
                    root.unlink();root.mkdir();path.symlink_to(outside,target_is_directory=True)
                result=ext.collect_telemetry(self.data,maintenance=True)
                self.assertNotIn('sentinel',json.dumps(result))
                self.assertEqual(result['events'][0]['data']['knowledge_unhealthy'],1)
            inspect.assert_not_called()

    def test_telemetry_is_selected_sanitized_and_proposals_are_review_only(self):
        report={'schema_version':1,'observed_at':'2026-12-09T00:00:00+00:00',
                'doctor':{'suite':{'ok':True,'failures':[],'revisions':{'archive':'a'*40}},'data_root':'/private/SECRET'},
                'collections':[{'collection':'SECRET','health':{'ok':True,'lexical_index':{'consistent':False}}}],
                'motion_sessions':[],'forge_ledger':{'ok':True,'review_required':1},'findings':[]}
        with patch.object(w,'maintain',return_value=report) as maintain:
            telemetry=ext.collect_telemetry(self.data,maintenance=True)
        maintain.assert_called_once_with(self.data)
        self.assertNotIn('SECRET',json.dumps(telemetry));self.assertFalse(telemetry['external_effects'])
        event,=telemetry['events'];self.assertEqual(event['data']['knowledge_index_inconsistent'],1)
        path,sha=self.save('telemetry.json',telemetry)
        verification={'ok':True,'mode':'monorepo_trees','revisions':{'archive':'a'*40}}
        with patch.object(w,'verify',return_value=verification),patch.object(w,'git',return_value='b'*40):
            proposal=ext.repair_proposals(path,sha)
        codes={item['kind'] for item in proposal['proposals']}
        self.assertEqual(codes,{'knowledge_index_inconsistent','forge_operation_review'})
        self.assertFalse(proposal['execution_authorized']);self.assertFalse(proposal['automatic_promotion'])
        self.assertTrue(all(item['max_repairs']==1 for item in proposal['proposals']))
        with patch.object(w,'verify',return_value=verification),patch.object(w,'git',return_value='b'*40):
            with self.assertRaisesRegex(ValueError,'telemetry_file_digest_mismatch'):
                ext.repair_proposals(path,'0'*64)

    def test_review_queue_holds_a_destination_with_an_unresolved_attempt(self):
        forge=w.module_owner('forge');workspace=self.base/'workspace';workspace.mkdir()
        target=self.base/'fictional.txt';expected=hashlib.sha256(b'fictional').hexdigest()
        original=forge.make_effect_plan(workspace,[sys.executable,'-c','raise SystemExit(7)'],target,expected)
        receipt=forge.execute_plan(original,execute=True,expected=original['plan_id'],data_root=self.data)
        self.assertEqual(receipt['status'],'failed')
        revised=forge.make_effect_plan(workspace,[sys.executable,'-c','pass'],target,expected)
        path,_=self.save('review.json',revised)
        queue=ext.review_queue(self.data,[path])
        self.assertEqual(queue[0]['steps'][0]['status'],'stale_or_unavailable')
        self.assertFalse(queue[0]['execution_authorized']);self.assertFalse(target.exists())
        assessment=forge.inspect_effect(original,data_root=self.data)
        recovery=forge.make_recovery_plan(original,assessment,assessment['assessment_id'],'reviewer','fictional reconciliation',
            [sys.executable,'-c','pass'],data_root=self.data,attest_effects_reconciled=True,attest_no_inflight=True)
        recovery_path,_=self.save('recovery.json',recovery)
        self.assertEqual(ext.review_queue(self.data,[recovery_path])[0]['steps'][0]['status'],'ready_for_review')
        with patch.object(w,'motion_task',return_value={'elapsed_seconds':10}):
            with self.assertRaisesRegex(ValueError,'destination_effect_requires_reconciliation'):
                w.intervention_propose(self.data,'fixture','task',path,1)
        duplicate=self.base/'duplicate.json'
        duplicate.write_text('{"timeout_seconds":1,'+recovery_path.read_text()[1:])
        with self.assertRaisesRegex(ValueError,'duplicate_json_key'):
            ext.review_queue(self.data,[duplicate])
        target.write_text('changed outside the plan')
        self.assertEqual(ext.review_queue(self.data,[recovery_path])[0]['steps'][0]['status'],'stale_or_unavailable')

    def test_frozen_evaluation_comparison_and_tamper_refusal(self):
        def report(scores,seconds):
            return {'schema_version':1,'dataset_sha256':'a'*64,'split_sha256':'b'*64,'task':'retrieval',
                    'provider':'fictional','per_case':[{'id':str(i),'score':score,'recall':score,'seconds':seconds}
                                                      for i,score in enumerate(scores)]}
        before,bsha=self.save('before.json',report([1,0],1));after,asha=self.save('after.json',report([0,1],3))
        result=ext.frozen_compare('evaluation',before,bsha,after,asha)
        self.assertEqual(result['decision'],'hold')
        self.assertEqual(set(result['reasons']),{'quality_regression','latency_budget_exceeded'})
        changed=report([0,1],3);changed['split_sha256']='c'*64
        other,other_sha=self.save('other.json',changed)
        with self.assertRaisesRegex(ValueError,'benchmark_cohort_changed'):
            ext.frozen_compare('evaluation',before,bsha,other,other_sha)
        after.write_bytes(after.read_bytes()+b' ')
        with self.assertRaisesRegex(ValueError,'benchmark_file_digest_mismatch'):
            ext.frozen_compare('evaluation',before,bsha,after,asha)

    def test_benchmark_proposal_binds_sources_and_never_executes(self):
        before,bsha=self.save('before.json',self.report([1,0]));after,asha=self.save('after.json',self.report([0,1]))
        verification={'ok':True,'mode':'monorepo_trees','revisions':{'archive':'a'*40,'knowledge':'b'*40}}
        with patch.object(w,'verify',return_value=verification),patch.object(w,'git',return_value='c'*40),\
                patch.object(w,'module_owner') as owner:
            result=ext.repair_proposals(kind='retrieval',baseline=before,baseline_digest=bsha,candidate=after,candidate_digest=asha)
        owner.assert_not_called()
        self.assertEqual(result['workbench_revision'],'c'*40);self.assertEqual(result['module_revisions'],verification['revisions'])
        self.assertEqual(result['proposals'][0]['kind'],'benchmark_regression')
        self.assertFalse(result['execution_authorized']);self.assertFalse(result['automatic_remediation'])
        with patch.object(w,'verify',return_value={'ok':False}):
            with self.assertRaisesRegex(ValueError,'suite_integrity_failed'):
                ext.repair_proposals(kind='retrieval',baseline=before,baseline_digest=bsha,candidate=after,candidate_digest=asha)

    def test_duplicate_json_keys_are_not_accepted_as_frozen_evidence(self):
        path=self.base/'duplicate.json';raw=b'{"schema_version":1,"schema_version":1}'
        path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError,'duplicate_json_key'):
            ext.frozen_json(path,hashlib.sha256(raw).hexdigest(),'benchmark')

    def test_telemetry_selection_and_forged_event_are_rejected(self):
        with self.assertRaisesRegex(ValueError,'explicit_telemetry_selection_required'):
            ext.collect_telemetry(self.data)
        with self.assertRaisesRegex(ValueError,'complete_benchmark_selection_required'):
            ext.collect_telemetry(self.data,benchmark_kind='retrieval')
        report={'schema_version':1,'observed_at':'2026-12-09T00:00:00+00:00',
                'doctor':{'suite':{'ok':True,'failures':[],'revisions':{}}},'collections':[],
                'motion_sessions':[],'forge_ledger':{'ok':True,'review_required':0},'findings':[]}
        with patch.object(w,'maintain',return_value=report):telemetry=ext.collect_telemetry(self.data,maintenance=True)
        telemetry['events'][0]['data']['forge_review_required']=1
        with self.assertRaisesRegex(ValueError,'invalid_telemetry_document'):
            ext.validate_telemetry(telemetry)

    def test_archive_telemetry_uses_owner_validation_and_redacts_urls(self):
        counts={'captured':0,'excluded':0,'failed':1,'pending':0,'unsupported':0}
        receipt={'schema_version':1,'discovered':1,'counts':counts,'complete':False,'limitations':['fixture'],
                 'resources':[{'url':'https://example.test/private-sentinel','state':'failed'}],
                 'archives':{'warc':{'sha256':'a'*64,'bytes':0},'cdx':{'sha256':'b'*64,'bytes':0}}}
        path,sha=self.save('archive.json',receipt)
        result=ext.collect_telemetry(self.data,archive_receipt=path,archive_digest=sha)
        event,=result['events'];self.assertEqual(event['source'],'urn:aegis:archive')
        self.assertEqual(event['data']['failed'],1);self.assertNotIn('private-sentinel',json.dumps(result))
        receipt['counts']['failed']=0;bad,bad_sha=self.save('bad-archive.json',receipt)
        with self.assertRaises(ValueError):ext.collect_telemetry(self.data,archive_receipt=bad,archive_digest=bad_sha)

    def test_reviewed_case_ordinals_prevent_row_reordering(self):
        before=self.report([1,0]);after=self.report([0,1])
        for report in (before,after):
            for index,row in enumerate(report['per_case'],1):row['case_index']=index
        self.assertEqual(w.benchmark_compare_reports(before,after)['case_identity'],'explicit_ordinal')
        legacy=self.report([1,0])
        self.assertEqual(w.benchmark_compare_reports(legacy,after)['case_identity'],'legacy_frozen_order')
        after['per_case'].reverse()
        with self.assertRaisesRegex(ValueError,'benchmark_case_order_changed'):
            w.benchmark_compare_reports(before,after)

    def test_public_scifact_projection_uses_only_evidence_labelled_cases(self):
        def case(identifier,count,hybrid,reranked):
            metric=lambda score:{'evidence':{'mrr_at_10':score,'recall_at_10':score}}
            return {'id':identifier,'gold_evidence_count':count,'lexical':metric(hybrid),'hybrid':metric(hybrid),
                    'reranked':metric(reranked),'seconds':{'lexical':1,'hybrid':1,'reranked_total':2}}
        report={'schema_version':1,'beir_sha256':'a'*64,'original_sha256':'b'*64,'manifest_sha256':'c'*64,
                'source_commit':'d'*40,'selection':{'corpus_ids_sha256':'e'*64,'input':'fictional truncated abstracts',
                'result_limit':10,'evaluated_queries':3},
                'cases':[case('1',1,1,0),case('2',1,0,1),case('3',0,1,1)]}
        source,sha=self.save('public-report.json',report)
        hybrid=ext.project_scifact(source,sha,'hybrid');reranked=ext.project_scifact(source,sha,'reranked')
        self.assertEqual(len(hybrid['per_case']),2)
        self.assertEqual(hybrid['dataset_sha256'],reranked['dataset_sha256'])
        self.assertEqual(hybrid['split_sha256'],reranked['split_sha256'])
        self.assertEqual(ext.guard(hybrid,reranked)['regressed_cases'],1)
        with self.assertRaisesRegex(ValueError,'benchmark_file_digest_mismatch'):
            ext.project_scifact(source,'0'*64,'hybrid')
        for edit in ('query_hash','aggregate','recall','rank'):
            bad=copy.deepcopy(report)
            if edit=='query_hash':bad['selection']['citation_query_ids_sha256']=w.canonical_hash(['2'])
            if edit=='aggregate':bad['aggregate']={'queries':3,'queries_with_annotated_evidence_in_sample':2,
                'hybrid':{'evidence':{'mrr_at_10':0,'recall_at_10':.5}}}
            if edit=='recall':bad['cases'][0]['hybrid']['evidence']['recall_at_10']=.5
            if edit=='rank':bad['cases'][0]['hybrid']['evidence']['mrr_at_10']=.7
            with self.subTest(edit=edit),self.assertRaises(ValueError):
                ext.project_scifact(*self.save('bad',bad),'hybrid')


if __name__ == '__main__': unittest.main()
