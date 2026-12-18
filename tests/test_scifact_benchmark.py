"""Small contracts for benchmark metrics and explicit checkpoint resumption."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('scifact_benchmark',ROOT/'scripts/benchmark_scifact.py')
b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)


class SciFactBenchmark(unittest.TestCase):
    def test_title_cannot_receive_credit_for_an_unavailable_abstract_sentence(self):
        result=b.quote_score({'title':'Water evidence.','text':'Other.'},'water',
                             {'abstract':['Water evidence.']},[{'sentences':[0],'label':'SUPPORT'}])
        self.assertTrue(result['exact_offsets'])
        self.assertFalse(result['rationale_available'])
        self.assertFalse(result['exact_labelled_sentence'])
        self.assertFalse(result['complete_single_sentence_rationale'])

    def test_only_annotated_claim_document_pairs_are_scored(self):
        docs={'a':{'title':'Topic','text':'Water evidence.'},'b':{'title':'Topic','text':'Water none.'}}
        originals={key:{'title':d['title'],'abstract':[d['text']]} for key,d in docs.items()}
        labels={'q':{'evidence':{'a':[{'sentences':[0],'label':'CONTRADICT'}]}}}
        args=({'q':{'a','b'}},docs,originals,{'q':'water'},labels)
        report=b.passage_report(*args)
        self.assertEqual(report['citation_pairs'],2)
        self.assertEqual([row['id'] for row in report['per_case']],['q:a'])
        self.assertEqual(report['mean_score'],1)
        self.assertNotIn('Water evidence',json.dumps(report))
        with patch.object(b.ext,'evidence_passage',return_value=None):
            failed=b.passage_report(*args)
        self.assertTrue(failed['per_case'][0]['rationale_available'])
        self.assertEqual(b.ext.guard(report,failed)['decision'],'hold')

    def test_metrics_and_rationale_selector_use_gold_labels(self):
        result=b.scores(['unjudged','one','two'],{'one','two'})
        self.assertEqual(result['recall_at_10'],1)
        self.assertEqual(result['mrr_at_10'],.5)
        self.assertLess(result['ndcg_at_10'],1)
        original={'abstract':['Water evidence is present.','Another sentence.']}
        record={'title':'Report','text':'Water evidence is present. Another sentence.'}
        out=b.quote_score(record,'water',original,[{'sentences':[0],'label':'SUPPORT'}])
        self.assertTrue(out['exact_offsets']);self.assertTrue(out['exact_labelled_sentence'])
        self.assertTrue(out['complete_single_sentence_rationale'])
        out=b.quote_score(record,'water',original,[{'sentences':[0,1],'label':'SUPPORT'}])
        self.assertFalse(out['complete_single_sentence_rationale'])

    def test_resume_checks_the_bytes_it_parses(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory).resolve()/'journal.jsonl'
            path.write_bytes(b'{"identity":{}}\n{"id":"q1","score":1}\n')
            digest=b.w.sha256(path)
            path.write_bytes(b'{"identity":{}}\n{"id":"q1","score":0}\n')
            # A prior file check succeeded before the contents changed.
            with patch.object(b.w,'sha256',return_value=digest),self.assertRaisesRegex(ValueError,'digest'):
                b.read_journal(path,digest,{},['q1'])

    def test_checkpoint_refuses_changed_saved_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'journal.jsonl'
            rows=[{'id':'q1','score':1}]
            path.write_bytes(b'{"identity":{}}\n{"id":"q1","score":1}\n')
            self.assertEqual(b.checkpoint_digest(path,{},['q1','q2'],rows),b.w.sha256(path))
            path.write_bytes(b'{"identity":{}}\n{"id":"q1","score":0}\n')
            with self.assertRaisesRegex(ValueError,'journal_results_changed'):
                b.checkpoint_digest(path,{},['q1','q2'],rows)

    def test_resume_requires_exact_journal_and_cohort(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'journal.jsonl';identity={'corpus':'fixed'}
            entries=[{'identity':identity},{'id':'q1','score':1}]
            path.write_text(''.join(json.dumps(x)+'\n' for x in entries))
            digest=b.w.sha256(path)
            self.assertEqual(b.read_journal(path,digest,identity,['q1']),entries[1:])
            with self.assertRaisesRegex(ValueError,'digest'):b.read_journal(path,'0'*64,identity,['q1'])
            with self.assertRaisesRegex(ValueError,'identity'):b.read_journal(path,digest,{'corpus':'changed'},['q1'])
            with self.assertRaisesRegex(ValueError,'cases'):b.read_journal(path,digest,identity,['q2'])
            path.write_text(path.read_text()+json.dumps(entries[1])+'\n')
            with self.assertRaisesRegex(ValueError,'cases'):b.read_journal(path,b.w.sha256(path),identity,['q1'])


if __name__=='__main__':unittest.main()
