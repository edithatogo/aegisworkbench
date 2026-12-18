# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Check passage containment and abstention offline on the SQuAD 2.0 dev set."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import extensions as ext

DEV_SHA256 = '80a5225e94905956a6446d296ca1093975c4d3b3260f1d6c8f68bc2ab77182d8'


def score(articles):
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
                passage = ext.evidence_passage({'title': '', 'text': text}, question['question'])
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


def evaluate(path):
    raw = ext.w.checked_file(path, limit=5_000_000)
    if hashlib.sha256(raw).hexdigest() != DEV_SHA256:
        raise ValueError('dataset_digest_mismatch')
    return score(ext.w.evidence_json(raw)['data'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path)
    args = parser.parse_args()
    if not ext.w.verify()['ok']:
        parser.error('clean_verified_checkout_required')
    revision = ext.w.git('rev-parse', 'HEAD')
    results = evaluate(args.dataset)
    if revision != ext.w.git('rev-parse', 'HEAD') or not ext.w.verify()['ok']:
        parser.error('checkout_changed_during_evaluation')
    print(json.dumps(dict(schema_version=1, source_commit=revision, dataset_sha256=DEV_SHA256,
                          task='squad_dev_passage_containment', counts=results,
                          automatic_promotion=False), indent=2))
