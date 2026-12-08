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
        with patch.object(w,'physical_memory_gib',return_value=8),patch.object(w,'verified_model_bundle',return_value=(manifest,'a'*64)):
            candidate=lambda:next(row for row in w.model_plan(2,2,self.root,'b'*64)['models'] if row['role']=='embeddings')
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
