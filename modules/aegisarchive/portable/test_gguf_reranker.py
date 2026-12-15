"""Local adapter contract; no model weights or network are used here."""
import unittest
from unittest.mock import Mock

from portable.gguf_embeddings import GGUFReranker


class RerankerContract(unittest.TestCase):
    def setUp(self):
        self.reranker = GGUFReranker.__new__(GGUFReranker)

    def test_scores_are_validated_and_ordered_without_model_returned_text(self):
        self.reranker._request = Mock(return_value={'results':[
            {'index':0,'relevance_score':-3.0,'document':{'text':'ignored'}},
            {'index':1,'relevance_score':0.5}]})
        self.assertEqual(self.reranker.rerank('question', ['first','second']),
                         [{'index':1,'score':0.5},{'index':0,'score':-3.0}])
        self.assertEqual(self.reranker._request.call_args.args[1], '/reranking')

    def test_duplicate_missing_invalid_and_nonfinite_scores_fail(self):
        for result in ([{'index':0,'relevance_score':1},{'index':0,'relevance_score':2}],
                       [{'index':1,'relevance_score':float('nan')},{'index':0,'relevance_score':1}],
                       [{'index':0,'relevance_score':1}]):
            self.reranker._request = Mock(return_value={'results':result})
            with self.assertRaises(ValueError):
                self.reranker.rerank('question',['first','second'])

    def test_invalid_inputs_are_refused_before_provider_call(self):
        self.reranker._request = Mock()
        for query,docs in [('', ['a']), ('question', []), ('q',['a']*51), ('q',['x'*16385])]:
            with self.assertRaises(ValueError): self.reranker.rerank(query,docs)
        self.reranker._request.assert_not_called()

    def test_long_candidate_list_uses_bounded_batches_and_global_indices(self):
        self.reranker._request = Mock(side_effect=[
            {'results':[{'index':i,'relevance_score':float(i)} for i in range(4)]},
            {'results':[{'index':i,'relevance_score':float(i+4)} for i in range(3)]}])
        result=self.reranker.rerank('question',[f'document {i}' for i in range(7)])
        self.assertEqual([row['index'] for row in result],list(reversed(range(7))))
        self.assertEqual([len(call.args[2]['documents']) for call in self.reranker._request.call_args_list],[4,3])
        self.assertTrue(all(call.args[2]['return_documents'] is False for call in self.reranker._request.call_args_list))


if __name__ == '__main__':
    unittest.main()
