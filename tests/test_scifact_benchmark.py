"""Small contracts for benchmark metrics and explicit checkpoint resumption."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('scifact_benchmark',ROOT/'scripts/benchmark_scifact.py')
b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)


class SciFactBenchmark(unittest.TestCase):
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
