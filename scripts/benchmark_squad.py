# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Check passage containment and abstention offline on pinned SQuAD 2.0 data."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import extensions as ext

TRAIN_SHA256 = '68dcfbb971bd3e96d5b46c7177b16c1a4e7d4bdef19fb204502738552dede002'
DEV_SHA256 = '80a5225e94905956a6446d296ca1093975c4d3b3260f1d6c8f68bc2ab77182d8'


def score(articles, min_query_coverage=0):
    totals = {group: dict(answerable=0, span_hits=0, unanswerable=0, correct_abstentions=0)
              for group in ('all', 'long_context')}
    for article in articles:
        for paragraph in article['paragraphs']:
            text = paragraph['context']
            groups = ('all', 'long_context') if len(text) > 1200 else ('all',)
            for question in paragraph['qas']:
                impossible = question['is_impossible']
                answers = question['answers']
                if type(impossible) is not bool or impossible == bool(answers):
                    raise ValueError('invalid_reference')
                spans = []
                for answer in answers:
                    start, value = answer['answer_start'], answer['text']
                    end = start + len(value)
                    if start < 0 or not value or text[start:end] != value:
                        raise ValueError('invalid_reference')
                    spans.append((start, end))

                # Only the paragraph and question reach the production selector.
                passage = ext.evidence_passage({'title': '', 'text': text}, question['question'],
                                               min_query_coverage=min_query_coverage)
                hit = False
                if passage is not None:
                    left, right = passage['start'], passage['end']
                    if (passage['field'] != 'text' or not 0 <= left < right <= len(text) or right - left > 1200
                            or text[left:right] != passage['quote']
                            or hashlib.sha256(passage['quote'].encode()).hexdigest() != passage['quote_sha256']):
                        raise ValueError('invalid_selected_passage')
                    hit = any(left <= start and end <= right for start, end in spans)

                for group in groups:
                    counts = totals[group]
                    if impossible:
                        counts['unanswerable'] += 1
                        counts['correct_abstentions'] += passage is None
                    else:
                        counts['answerable'] += 1
                        counts['span_hits'] += hit
    return totals


def compare(articles, min_query_coverage):
    """A coverage floor can only suppress the original passage, never replace it."""
    ext.validate_query_coverage(min_query_coverage)
    articles = list(articles)
    baseline = score(articles)
    if not (baseline['all']['answerable'] or baseline['all']['unanswerable']):
        raise ValueError('no_questions')
    if not min_query_coverage:
        return dict(counts=baseline)
    counts = score(articles, min_query_coverage)
    lost = baseline['all']['span_hits'] - counts['all']['span_hits']
    gained = counts['all']['correct_abstentions'] - baseline['all']['correct_abstentions']
    return dict(counts=counts, min_query_coverage=min_query_coverage,
                comparison=dict(baseline=baseline, lost_spans=lost, gained_abstentions=gained,
                                decision='hold' if lost else 'eligible_for_human_review'))


def holdout_articles(articles):
    """Split by article title so questions from one article stay together."""
    return [row for row in articles if int(hashlib.sha256(row['title'].encode()).hexdigest(), 16) % 5 == 0]


def evaluate_report(path, *, training_holdout=False, min_query_coverage=0):
    digest = TRAIN_SHA256 if training_holdout else DEV_SHA256
    raw = ext.w.checked_file(path, limit=43_000_000 if training_holdout else 5_000_000)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('dataset_digest_mismatch')
    articles = ext.w.evidence_json(raw)['data']
    if training_holdout:
        articles = holdout_articles(articles)
    return dict(dataset_sha256=digest,
                task='squad_train_holdout_passage_containment' if training_holdout else 'squad_dev_passage_containment',
                **compare(articles, min_query_coverage))


def evaluate(path):
    return evaluate_report(path)['counts']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('--training-holdout', action='store_true', help='Use the reserved training-file articles')
    parser.add_argument('--min-query-coverage', type=float, default=0, help='Fraction of distinct query words required')
    args = parser.parse_args()
    source, revision = ext.verified_source()
    results = evaluate_report(args.dataset, training_holdout=args.training_holdout, min_query_coverage=args.min_query_coverage)
    if ext.verified_source() != (source, revision):
        parser.error('checkout_changed_during_evaluation')
    print(json.dumps(dict(schema_version=1, source_commit=revision, **results, automatic_promotion=False), indent=2))
    if results.get('comparison', {}).get('decision') == 'hold':
        raise SystemExit(2)
