"""Synthetic contracts for local intelligence; no native model is simulated as quality evidence."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('intelligence_extensions',ROOT/'extensions.py')
ext=importlib.util.module_from_spec(spec);spec.loader.exec_module(ext)
w=ext.w


class LocalIntelligence(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve();self.data=self.root/'data'
        self.collection=w.module_owner('knowledge').Collection(self.data,'fixture',w.archive_root())
        self.addCleanup(self.collection.close)

    def ingest(self,records=(),removed=()):
        batch={'schema_version':1,'source':'fixture','observed_at':'2026-01-01T00:00:00Z',
               'cursor_before':None,'cursor_after':None,'records':list(records),'tombstones':list(removed)}
        batch['batch_id']=w.canonical_hash(batch);self.collection.ingest(batch)

    def record(self,identifier,text):
        return {'id':identifier,'kind':'note','uri':'urn:test:'+identifier,'title':'Water '+identifier,'text':text}

    def test_invalid_rerank_request_stops_before_model_selection(self):
        with patch.object(w,'verified_model_bundle',side_effect=AssertionError('bundle requested')):
            for query,threshold in [(' ',None),('q'*4097,None),('water',float('nan')),('water',True)]:
                with self.subTest(length=len(query),threshold=threshold),self.assertRaisesRegex(ValueError,'invalid_rerank_request'):
                    w.model_rerank(self.data,query,'fixture',self.root,'b'*64,min_score=threshold)

    def test_inventory_and_provider_use_the_reviewed_manifest(self):
        package=w.archive_import('packaging')
        for folder in ('app','runtime','licenses'):
            (self.root/folder).mkdir()
        directory=self.root/'runtime/bge'
        directory.mkdir()
        weight=directory/'model'
        weight.write_bytes(b'original')
        (directory/'license').write_text('fixture')
        item={'schema_version':1,'assets':[{'id':'bge','entrypoint':'model','license_file':'license'}],
              'files':package.files(self.root)}
        path=self.root/'manifest.json'
        path.write_text(json.dumps(item))
        digest=w.sha256(path)
        verified=w.verified_model_bundle(self.root,digest)
        original_hash=w.sha256
        def changed_loader(source):
            return 'f'*64 if source.name=='local_assets.py' else original_hash(source)
        with patch.object(w,'sha256',side_effect=changed_loader):
            self.assertNotEqual(verified[1],w.verified_model_bundle(self.root,digest)[1])
        weight.write_bytes(b'changed')
        replacement={**item,'files':package.files(self.root)}
        path.write_text(json.dumps(replacement))
        with patch.object(w,'verified_model_bundle',return_value=verified):
            inventory=w.models(self.root,digest)
            self.assertEqual(inventory['available_asset_sha256']['bge'],hashlib.sha256(b'original').hexdigest())
        tools=w.archive_import('intelligence').LocalTools(verified[0])
        with self.assertRaisesRegex(ValueError,'digest mismatch'):
            tools.asset('bge')
        path.write_text(json.dumps(item))
        with patch.object(package,'verify',return_value=replacement),self.assertRaisesRegex(ValueError,'model_manifest_changed'):
            w.verified_model_bundle(self.root,digest)

    def test_all_reviewed_link_endpoints_require_current_nonempty_revisions(self):
        self.ingest([self.record('a','Water.'),self.record('b','Stream.')])
        refs=[{k:n[k] for k in ('id','revision')} for n in w.graph(self.data,['fixture'])['nodes']]
        link={'source':refs[0],'target':refs[1],'relation':'same_entity','evidence':refs[0]}
        path=self.root/'links.json'
        for key in ('source','target','evidence'):
            for ref in ({'id':'missing','revision':None},{'id':[],'revision':'r'},{**refs[0],'revision':''}):
                path.write_text(json.dumps({'schema_version':1,'links':[{**link,key:ref}]}))
                with self.subTest(key=key,ref=ref),self.assertRaisesRegex(ValueError,'reviewed_link_endpoint_not_current'):
                    ext.grounded(self.data,'water',['fixture'],links=path,expected=w.sha256(path))

    def test_metadata_is_distinct_from_reviewed_assertions(self):
        a=self.record('a','Water.')
        a['edges']=[{'source':'a','target':'b','relation':'same_entity'}]
        self.ingest([a,self.record('b','River.')])
        result=ext.grounded(self.data,'water',['fixture'])
        self.assertEqual(result['reviewed_links'],[])
        self.assertEqual([edge['basis'] for edge in result['source_links']],['source_metadata'])
        refs=[{k:n[k] for k in ('id','revision')} for n in w.graph(self.data,['fixture'])['nodes']]
        link={'source':refs[0],'target':refs[1],'relation':'same_entity','evidence':refs[0]}
        path=self.root/'links.json'
        path.write_text(json.dumps({'schema_version':1,'links':[link]}))
        result=ext.grounded(self.data,'water',['fixture'],links=path,expected=w.sha256(path))
        self.assertEqual([edge['manifest_sha256'] for edge in result['reviewed_links']],[w.sha256(path)])
        self.assertEqual(len(result['source_links']),1)

    def test_reviewed_projection_handles_the_full_descending_chain(self):
        self.ingest([self.record(str(i),'Water.') for i in range(1001)])
        nodes=sorted(w.graph(self.data,['fixture'])['nodes'],key=lambda n:n['id'],reverse=True)
        refs=[{k:n[k] for k in ('id','revision')} for n in nodes]
        links=[{'source':a,'target':b,'relation':'same_entity','evidence':a} for a,b in zip(refs,refs[1:])]
        path=self.root/'links.json'
        path.write_text(json.dumps({'schema_version':1,'links':links}))
        groups=ext.reviewed_entities(self.data,['fixture'],path,w.sha256(path))['groups']
        self.assertEqual(len(groups),1)
        self.assertEqual(len(groups[0]['members']),1001)
        self.assertEqual(len(groups[0]['assertions']),1000)

    def test_rerank_is_scoped_and_threshold_is_explicit(self):
        self.ingest([self.record('a','Water in river.'),self.record('b','Water in sea.')])
        hits=self.collection.search('water',10,graph=False)['hits']
        class Reranker:
            def rerank(self,query,documents):
                return [{'index':1,'score':2.0},{'index':0,'score':-1.0}]
        result=w.rerank_candidates(self.collection,'water',hits,Reranker(),limit=2)
        self.assertEqual([x['id'] for x in result['hits']],[hits[1]['id'],hits[0]['id']])
        self.assertEqual(result['threshold_basis'],'none_not_calibrated')
        self.assertTrue(w.rerank_candidates(self.collection,'water',hits,Reranker(),min_score=3)['abstained'])
        with self.assertRaises(ValueError):w.rerank_candidates(self.collection,'water',hits,Reranker(),min_score=float('nan'))
        with self.assertRaises(ValueError):w.rerank_candidates(self.collection,'water',hits+[hits[0]],Reranker())

    def test_changed_source_and_invalid_provider_refused(self):
        self.ingest([self.record('a','Water.')]);hits=self.collection.search('water',10,graph=False)['hits']
        class Bad:
            def rerank(self,query,documents):return [{'index':0,'score':float('nan')}]
        with self.assertRaisesRegex(ValueError,'invalid_reranker_response'):
            w.rerank_candidates(self.collection,'water',hits,Bad())
        class Withdrawing:
            def rerank(inner,query,documents):
                self.ingest(removed=['a'])
                return [{'index':0,'score':1.0}]
        with self.assertRaisesRegex(ValueError,'records_changed_during_reranking'):
            w.rerank_candidates(self.collection,'water',hits,Withdrawing())

    def test_long_sentence_late_unicode_match_and_title_fallback(self):
        text='Water. '+('earlier '*2400)+'Straße water. End.'
        passage = ext.evidence_passage({'title':'Report', 'text':text},'STRASSE water')
        self.assertIn('Straße water.',passage['quote'])
        self.assertLessEqual(len(passage['quote']),1200)
        self.assertEqual(text[passage['start']:passage['end']],passage['quote'])
        title = ext.evidence_passage({'title':'Rare isotope','text':'An unrelated body.'},'rare')
        self.assertEqual(title['field'],'title')
        primary = ext.evidence_passage({'title':'Canal closure time','text':'A canal closed at noon.'},'canal closure')
        self.assertEqual(primary['field'],'text')
        self.assertEqual(primary['quote'],'A canal closed at noon.')
        self.assertIsNone(ext.evidence_passage({'title':'Other','text':'An unrelated body.'},'rare'))

    def test_min_query_coverage_filters_summaries_but_keeps_current_evidence(self):
        self.ingest([self.record('a','Water is available. Canal is closed.')])
        query='water canal'
        default=ext.grounded(self.data,query,['fixture'])
        self.assertEqual(len(default['summary']),1)
        strict=ext.grounded(self.data,query,['fixture'],min_query_coverage=1)
        self.assertTrue(strict['abstained'])
        self.assertEqual(strict['summary'],[])
        self.assertEqual(strict['evidence'],default['evidence'])
        self.assertEqual(strict['evidence'][0]['query_coverage'],.5)
        self.assertEqual(strict['min_query_coverage'],1)
        self.assertFalse(ext.grounded(self.data,query,['fixture'],min_query_coverage=.5)['abstained'])
        with patch.object(w,'graph',side_effect=AssertionError('read before validation')):
            for invalid in (True,None,'0.5',-1,1.01,float('inf'),float('nan')):
                with self.subTest(invalid=invalid),self.assertRaisesRegex(ValueError,'invalid_min_query_coverage'):
                    ext.grounded(self.data,query,['fixture'],min_query_coverage=invalid)

    def test_passage_coverage_uses_distinct_casefolded_terms_and_records_losses(self):
        cases=[dict(id='yes',query='Canal',text='Canal gates.',title='',expected=dict(field='text',start=0,end=5)),
               dict(id='no',query='Canal canal TiDe',text='Canal gates.',title='',expected=None),
               dict(id='lost',query='Canal time',text='Canal gates.',title='',expected=dict(field='text',start=0,end=5))]
        path=self.root/'spans.json'
        path.write_text(json.dumps(dict(schema_version=1,cases=cases)))
        base=ext.evaluate_passages(path,w.sha256(path),min_query_coverage=.5)
        strict=ext.evaluate_passages(path,w.sha256(path),min_query_coverage=.51)
        self.assertEqual([r['score'] for r in base['per_case']],[1,0,1])
        self.assertEqual([r['score'] for r in strict['per_case']],[1,1,0])
        self.assertEqual(strict['min_query_coverage'],.51)
        self.assertEqual(ext.guard(base,strict)['decision'],'hold')
        comparison=ext.guard(base,strict,1)
        self.assertEqual(comparison['passage_changes'],{'span_hits':-1,'correct_abstentions':1})
        self.assertIn('quality_regression',comparison['reasons'])
        self.assertIn('quality_regression',ext.guard(strict,base,1)['reasons'])
        legacy=dict(base)
        del legacy['min_query_coverage']
        self.assertEqual(ext.guard(legacy,base)['regressed_cases'],0)
        self.assertNotIn('Canal',json.dumps(strict))
        with self.assertRaisesRegex(ValueError,'invalid_min_query_coverage'):
            ext.guard(base,dict(strict,min_query_coverage=2))
        with self.assertRaisesRegex(ValueError,'invalid_min_query_coverage'):
            ext.evaluate_passages(path,w.sha256(path),min_query_coverage=True)
        self.assertIsNone(ext.evidence_passage(cases[0],'...',min_query_coverage=1))
        context=ext.evidence_passage(cases[0],'...',allow_context=True)
        self.assertEqual(context['query_coverage'],0)

    def test_history_rejects_conflicting_labels_across_ambiguous_misses(self):
        def snapshot(abstained,score):
            return dict(schema_version=1,task='extractive_span_or_abstain',provider='fixture',
                        dataset_sha256='a'*64,split_sha256=w.canonical_hash(['a']),
                        per_case=[dict(id='a',abstained=abstained,score=score,seconds=1)])
        miss=snapshot(False,0)
        history=[miss,snapshot(True,0),miss]
        self.assertEqual(len(ext.evaluation_history(history+[snapshot(False,1)])['entries']),3)
        with self.assertRaisesRegex(ValueError,'invalid_passage_evidence'):
            ext.evaluation_history(history+[snapshot(True,1)])

    def test_frozen_passage_labels_hold_on_missed_spans_and_preserve_privacy(self):
        path=self.root/'cases.json'
        cases=[{'id':'a','query':'review','title':'','text':'Confidential. Review now.',
                'expected':{'field':'text','start':14,'end':20}},
               {'id':'b','query':'absent','title':'','text':'Confidential.','expected':None}]
        path.write_text(json.dumps({'schema_version':1,'cases':cases}))
        report=ext.evaluate_passages(path,w.sha256(path))
        self.assertEqual([x['score'] for x in report['per_case']],[1,1])
        history=ext.evaluation_history([report,report])
        self.assertEqual(history['entries'][0]['provider'],'extractive_window_v1')
        self.assertNotIn('Confidential',json.dumps(report))
        with patch.object(ext,'evidence_passage',return_value=None):
            worse=ext.evaluate_passages(path,w.sha256(path))
        self.assertEqual(ext.guard(report,worse)['decision'],'hold')
        reversed_rows=dict(report,per_case=report['per_case'][::-1])
        self.assertEqual(ext.guard(report,reversed_rows)['regressed_cases'],0)
        for change in ({'abstained':False},{'abstained':1},{'score':.5},{'score':0}):
            altered=dict(report,per_case=[report['per_case'][0],dict(report['per_case'][1],**change)])
            del altered['mean_score']
            with self.subTest(change=change),self.assertRaisesRegex(ValueError,'invalid_passage_evidence'):
                ext.guard(report,altered)
        miss=dict(report,per_case=[report['per_case'][0],dict(report['per_case'][1],abstained=False,score=0)],mean_score=.5)
        self.assertEqual(ext.guard(report,miss)['decision'],'hold')
        self.assertEqual(ext.guard(miss,report)['decision'],'eligible_for_human_review')
        stale=dict(report,split_sha256='e'*64)
        with self.assertRaisesRegex(ValueError,'invalid_passage_evidence'):ext.guard(stale,stale)
        cases[0]['expected']['end']=200
        path.write_text(json.dumps({'schema_version':1,'cases':cases}))
        with self.assertRaises(ValueError):ext.evaluate_passages(path,report['dataset_sha256'])
        with self.assertRaises(ValueError):ext.evaluate_passages(path,w.sha256(path))

    def test_summary_offsets_and_empty_retrieval(self):
        self.ingest([self.record('a','Before. Water evidence is here. After.')])
        result=ext.grounded(self.data,'water',['fixture'])
        records=self.collection.active()
        for item in result['evidence']:
            source=records[item['id'].rsplit(':',1)[-1]][item['field']]
            self.assertEqual(source[item['start']:item['end']],item['quote'])
            self.assertEqual(item['quote_sha256'],hashlib.sha256(item['quote'].encode()).hexdigest())
        self.assertEqual(result['summary'][0]['text'],result['evidence'][0]['quote'])
        self.assertTrue(ext.grounded(self.data,'zzunmatchedzz',['fixture'])['abstained'])

    def test_only_reviewed_current_identity_links_are_projected(self):
        self.ingest([self.record('a','Water.'),self.record('b','Water.'),self.record('c','Water.')])
        nodes=w.graph(self.data,['fixture'])['nodes']
        refs=[{key:n[key] for key in ('id','revision')} for n in nodes]
        link=lambda a,b:{'source':refs[a],'target':refs[b],'relation':'same_entity','evidence':refs[a]}
        path=self.root/'links.json';path.write_text(json.dumps({'schema_version':1,'links':[link(0,1),link(1,2)]}))
        result=ext.reviewed_entities(self.data,['fixture'],path,w.sha256(path))
        self.assertEqual(len(result['groups']),1);self.assertEqual(len(result['groups'][0]['members']),3)
        self.assertEqual(len(result['groups'][0]['assertions']),2);self.assertFalse(result['automatic_merge'])
        self.ingest(removed=['b'])
        with self.assertRaisesRegex(ValueError,'reviewed_link_endpoint_not_current'):
            ext.reviewed_entities(self.data,['fixture'],path,w.sha256(path))

    def test_budget_is_bounded_and_does_not_start_models(self):
        with patch.object(w,'physical_memory_gib',return_value=8),patch.object(w,'open_embedder') as opened:
            result=w.model_plan(2,2)
            self.assertTrue(all(not m['eligible_for_review'] for m in result['models']))
            self.assertIn('estimate_exceeds_budget',next(m for m in result['models'] if m['role']=='deep')['reasons'])
            with self.assertRaisesRegex(ValueError,'exceeds'):w.model_plan(9,2)
            with self.assertRaises(ValueError):w.model_plan(float('nan'),2)
            opened.assert_not_called()

    def test_budget_planner_requires_the_locked_model_hash(self):
        manifest=self.root/'manifest.json'
        item={'schema_version':1,'assets':[{'id':'bge','entrypoint':'model.gguf'},
                                           {'id':'llama_server','entrypoint':'server'}],
              'files':{'runtime/bge/model.gguf':{'sha256':'0'*64},
                       'runtime/llama_server/server':{'sha256':'1'*64}}}
        manifest.write_text(json.dumps(item))
        with patch.object(w,'physical_memory_gib',return_value=8),patch.object(w.archive_import('packaging'),'verify',return_value=item):
            candidate=lambda:next(row for row in w.model_plan(2,2,self.root,w.sha256(manifest))['models'] if row['role']=='embeddings')
            self.assertIn('model_asset_does_not_match_lock',candidate()['reasons'])
            locked=next(row for row in w.models()['locked_models'] if row['role']=='embeddings')
            item['files']['runtime/bge/model.gguf']['sha256']=next(f['sha256'] for f in locked['files'] if f['path'].endswith('.gguf'))
            manifest.write_text(json.dumps(item))
            self.assertTrue(candidate()['eligible_for_review'])

    def test_embedding_devices_have_distinct_derivative_identities(self):
        self.ingest([self.record('a','Water evidence.')])
        class Encoder:
            def __enter__(self):return self
            def __exit__(self,*_):pass
            def encode(self,text,query=False):return [1,0]
        with patch.object(w,'verified_model_bundle',return_value=(self.root/'manifest.json','a'*64)), \
                patch.object(w,'open_embedder',return_value=Encoder()) as opened:
            result=w.model_embed(self.data,['fixture'],self.root,'b'*64,threads=2,device='metal')
            self.assertNotEqual(result['model_sha256'],'a'*64)
            self.assertEqual(result['embedding_device'],'metal')
            opened.assert_called_with(self.root/'manifest.json',threads=2,device='metal')
            result=w.model_search(self.data,'water',['fixture'],self.root,'b'*64,threads=2,device='metal')
            self.assertTrue(result['scopes'][0]['hits'])
            with self.assertRaisesRegex(ValueError,'embedding_index_incomplete'):
                w.model_search(self.data,'water',['fixture'],self.root,'b'*64,device='cpu')


if __name__=='__main__':unittest.main()
