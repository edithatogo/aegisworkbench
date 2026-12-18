# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Fictional reading passages only."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('squad', Path(__file__).resolve().parents[1]/'scripts/benchmark_squad.py')
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)


class SquadBenchmark(unittest.TestCase):
    def test_any_reference_span_once_and_separate_abstentions(self):
        text = 'Pond. Canal gates.'
        first = dict(answer_start=0, text='Pond')
        other = dict(answer_start=6, text='Canal')
        questions = [
            dict(question='gates', is_impossible=False, answers=[first, other, other]),
            dict(question='canal', is_impossible=True, answers=[], plausible_answers=[other]),
            dict(question='ocean', is_impossible=True, answers=[]),
            dict(question='ocean', is_impossible=False, answers=[other]),
        ]
        result = bench.score([dict(paragraphs=[dict(context=text, qas=questions)])])
        self.assertEqual(result['all'], dict(answerable=2, span_hits=1, unanswerable=2, correct_abstentions=1))
        self.assertNotIn('Canal', json.dumps(result))
        long_text = 'A'*1201 + '. Canal gates.'
        result = bench.score([dict(paragraphs=[dict(context=long_text, qas=questions[2:3])])])
        self.assertEqual(result['long_context'], result['all'])
        self.assertEqual(result['long_context']['correct_abstentions'], 1)

    def test_extra_abstentions_cannot_cancel_a_lost_span(self):
        questions = [
            dict(question='canal gates', is_impossible=False, answers=[dict(answer_start=0, text='Canal')]),
            dict(question='canal bank', is_impossible=True, answers=[]),
        ]
        articles = [dict(paragraphs=[dict(context='Canal.', qas=questions)])]
        result = bench.compare(articles, .6)
        self.assertEqual(result['counts']['all']['correct_abstentions'], 1)
        self.assertEqual(result['comparison']['lost_spans'], 1)
        self.assertEqual(result['comparison']['gained_abstentions'], 1)
        self.assertEqual(result['comparison']['decision'], 'hold')
        self.assertEqual(bench.compare(iter(articles), .5)['comparison']['lost_spans'], 0)
        with self.assertRaisesRegex(ValueError,'no_questions'):
            bench.compare([], .5)
        with self.assertRaisesRegex(ValueError, 'invalid_min_query_coverage'):
            bench.compare(articles, float('nan'))

    def test_official_training_file_is_opt_in_and_split_by_article(self):
        data = [{'title':str(i)} for i in range(20)]
        selected = bench.holdout_articles(data)
        self.assertTrue(selected)
        self.assertLess(len(selected), len(data))
        self.assertEqual(selected, list(reversed(bench.holdout_articles(data[::-1]))))
        for row in selected:
            self.assertEqual(int(bench.hashlib.sha256(row['title'].encode()).hexdigest(),16)%5,0)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp).resolve()/'unverified'
            path.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'dataset_digest_mismatch'):
                bench.evaluate_report(path, training_holdout=True)

    def test_bad_offset_or_inconsistent_label_stops_scoring(self):
        question = dict(question='pond', is_impossible=False, answers=[dict(answer_start=1, text='Pond')])
        data = [dict(paragraphs=[dict(context='Pond.', qas=[question])])]
        with self.assertRaisesRegex(ValueError, 'invalid_reference'):
            bench.score(data)
        question['answers'][0]['answer_start'] = 0
        question['is_impossible'] = True
        with self.assertRaisesRegex(ValueError, 'invalid_reference'):
            bench.score(data)
        question['is_impossible'] = False
        with patch.object(bench.ext, 'evidence_passage', return_value=dict(
                start=0, end=4, field='text', quote='Else', quote_sha256='0'*64)):
            with self.assertRaisesRegex(ValueError, 'invalid_selected_passage'):
                bench.score(data)

    def test_export_uses_its_own_verified_revision_even_in_another_checkout(self):
        suite = dict(ok=True, mode='exported_inventory', revisions={'workbench': 'a'*40})
        with patch.object(bench.ext.w, 'verify', return_value=suite), patch.object(bench.ext.w, 'git') as git:
            self.assertEqual(bench.ext.verified_source(), (suite, 'a'*40))
            suite['revisions'].clear()
            with self.assertRaisesRegex(ValueError, 'verified_workbench_revision_required'):
                bench.ext.verified_source()
            git.assert_not_called()

    def test_unpinned_input_refused_before_decoding(self):
        with tempfile.TemporaryDirectory() as base:
            path = Path(base).resolve()/'fictional.json'
            path.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'dataset_digest_mismatch'):
                bench.evaluate(path)
