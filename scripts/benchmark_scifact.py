#!/usr/bin/env python3
"""Evaluate selected local models against a deterministic sampled BEIR SciFact corpus.

The archive and all model assets are supplied explicitly. No downloads or private
records are used; the output and scratch collection must be outside the source tree.
"""
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import math
import platform
from pathlib import Path
import statistics
import sys
import time
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import extensions as ext
w=ext.w
EXPECTED_ZIP='536e14446a0ba56ed1398ab1055f39fe852686ecad24a6306c80c490fa8e0165'


def read_benchmark(path):
    if w.sha256(path)!=EXPECTED_ZIP:raise ValueError('scifact_archive_digest_mismatch')
    with zipfile.ZipFile(path) as archive:
        def read(name):
            info=archive.getinfo(name)
            if info.file_size>50_000_000:raise ValueError('benchmark_member_limit')
            return archive.read(info).decode('utf-8')
        corpus=[json.loads(line) for line in read('scifact/corpus.jsonl').splitlines()]
        queries={row['_id']:row['text'] for row in map(json.loads,read('scifact/queries.jsonl').splitlines())}
        qrels=list(csv.DictReader(io.StringIO(read('scifact/qrels/test.tsv')),delimiter='\t'))
    if len({d['_id'] for d in corpus})!=len(corpus):raise ValueError('duplicate_corpus_id')
    return corpus,queries,qrels


def scores(hits,gold):
    relevant=[hit in gold for hit in hits[:10]]
    recall=sum(relevant)/len(gold)
    rr=next((1/i for i,value in enumerate(relevant,1) if value),0.0)
    dcg=sum(1/math.log2(i+1) for i,value in enumerate(relevant,1) if value)
    ideal=sum(1/math.log2(i+1) for i in range(1,min(len(gold),10)+1))
    return {'recall_at_10':recall,'mrr_at_10':rr,'ndcg_at_10':dcg/ideal}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',required=True,type=Path);parser.add_argument('--bundle',required=True,type=Path)
    parser.add_argument('--expect-manifest',required=True);parser.add_argument('--data-root',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path);parser.add_argument('--threads',type=int,default=2)
    args=parser.parse_args()
    if not w.verify()['ok']:raise ValueError('clean_verified_checkout_required')
    data=w.data_root(args.data_root)
    output=args.output.absolute()
    if output.resolve().is_relative_to(ROOT) or output.exists():raise ValueError('new_output_outside_application_required')
    if data.exists():raise ValueError('new_empty_data_root_required')
    corpus,queries,qrels=read_benchmark(args.archive)
    # Sampling is independent of labels; the existing vector owner caps each scope at 2,000 records.
    sampled=sorted(corpus,key=lambda row:hashlib.sha256(row['_id'].encode()).hexdigest())[:2000]
    selected_ids={row['_id'] for row in sampled}
    gold=defaultdict(set)
    test_query_ids=set()
    for row in qrels:
        test_query_ids.add(row['query-id'])
        if int(row['score'])>0 and row['corpus-id'] in selected_ids:
            gold[row['query-id']].add(row['corpus-id'])
    query_ids=sorted(gold)
    if not query_ids or any(qid not in queries for qid in query_ids):raise ValueError('benchmark_cohort_invalid')
    manifest,fingerprint=w.verified_model_bundle(args.bundle,args.expect_manifest)
    records=[{'id':doc['_id'],'kind':'note','uri':'urn:beir:scifact:'+doc['_id'],
              'title':doc['title'][:240],'text':doc['text'][:800]} for doc in sampled]
    batch={'schema_version':1,'source':'beir-scifact','observed_at':'2026-01-01T00:00:00Z',
           'cursor_before':None,'cursor_after':None,'records':records,'tombstones':[]}
    batch['batch_id']=w.canonical_hash(batch)
    c=w.module_owner('knowledge').Collection(data,'scifact',w.archive_root())
    try:
        c.ingest(batch)
        active=c.active();ids={key:value['id'] for key,value in active.items()}
        start=time.monotonic()
        with w.open_embedder(manifest,threads=args.threads) as encoder:
            embedding=c.embed(encoder=encoder,model=fingerprint)
            embedding_seconds=time.monotonic()-start
            # Models run simultaneously here, only during this explicit bounded benchmark.
            with w.open_reranker(manifest,threads=args.threads) as reranker:
                rows=[]
                for count,qid in enumerate(query_ids,1):
                    query=queries[qid];expected=gold[qid]
                    start=time.monotonic();lex=c.search(query,10,graph=False)['hits'];lex_time=time.monotonic()-start
                    start=time.monotonic();hybrid=c.search(query,20,graph=False,encoder=encoder,model=fingerprint)['hits'];hybrid_time=time.monotonic()-start
                    start=time.monotonic();reranked=w.rerank_candidates(c,query,hybrid,reranker,limit=10)['hits'];rerank_time=time.monotonic()-start
                    variants={'lexical':lex,'hybrid':hybrid[:10],'reranked':reranked}
                    row={'id':qid,'gold_count_in_sample':len(expected),'seconds':{'lexical':lex_time,'hybrid':hybrid_time,'reranked_total':hybrid_time+rerank_time}}
                    for name,hits in variants.items():row[name]=scores([ids[h['id']] for h in hits],expected)
                    top=reranked[0] if reranked else None
                    passage=ext.evidence_passage(active[top['id']],query) if top else None
                    row['summary']={'top_document_judged_relevant':bool(top and ids[top['id']] in expected),
                                    'exact_source_offsets':bool(passage and active[top['id']][passage['field']][passage['start']:passage['end']]==passage['quote'] and hashlib.sha256(passage['quote'].encode()).hexdigest()==passage['quote_sha256'])}
                    rows.append(row)
                    if count%10==0:print(f'evaluated {count}/{len(query_ids)}',file=sys.stderr,flush=True)
    finally:c.close()
    aggregate={}
    for name in ('lexical','hybrid','reranked'):
        aggregate[name]={metric:statistics.mean(row[name][metric] for row in rows) for metric in ('recall_at_10','mrr_at_10','ndcg_at_10')}
    aggregate['summary']={'exact_source_offsets':sum(row['summary']['exact_source_offsets'] for row in rows),
                          'top_document_judged_relevant':sum(row['summary']['top_document_judged_relevant'] for row in rows),
                          'cases':len(rows)}
    aggregate['reranked_cases_with_lower_recall_than_hybrid']=sum(row['reranked']['recall_at_10']<row['hybrid']['recall_at_10'] for row in rows)
    for key in ('lexical','hybrid','reranked_total'):
        ordered=sorted(row['seconds'][key] for row in rows)
        aggregate.setdefault('seconds',{})[key]={'median':statistics.median(ordered),'p95':ordered[math.ceil(.95*len(ordered))-1]}
    report={'schema_version':1,'created_at':datetime.now(timezone.utc).isoformat(),
            'source':{'name':'BEIR SciFact','archive_sha256':EXPECTED_ZIP,'url':'https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/scifact.zip',
                      'license':'CC-BY-SA-4.0','dataset_card':'https://huggingface.co/datasets/BeIR/scifact'},
            'selection':{'corpus_total':len(corpus),'corpus_sample':len(sampled),'rule':'first 2000 corpus IDs ordered by sha256 of ID; independent of labels',
                         'corpus_ids_sha256':w.canonical_hash(sorted(selected_ids)),'test_queries_total':len(test_query_ids),'queries_with_sampled_positive':len(query_ids),
                         'query_ids_sha256':w.canonical_hash(query_ids),'positive_labels_outside_sample':'excluded',
                         'input':'title first 240 and abstract first 800 Unicode characters','candidate_limit':20,'result_limit':10},
            'runtime':{'machine':platform.machine(),'system':platform.platform(),'python':sys.version.split()[0],
                       'threads_per_model':args.threads,'manifest_sha256':args.expect_manifest,'model_fingerprint':fingerprint,
                       'source_commit':w.git('rev-parse','HEAD'),'embedding_seconds':embedding_seconds,'embedding_result':embedding},
            'aggregate':aggregate,'cases':rows,
            'limitations':['sampled corpus is not a standard full-corpus BEIR run','scientific claim retrieval is not representative of private mail or workplace collections',
                           'unjudged documents are not established irrelevant','summary check measures extract and document-label fidelity, not claim entailment',
                           'no calibrated abstention threshold and no independently labelled no-answer cases',
                           'CPU local evaluation is not portable package, sandbox or target-device qualification','no automatic model promotion']}
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8') as stream:json.dump(report,stream,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps({'report':str(output),'report_sha256':w.sha256(output),'aggregate':aggregate},indent=2))


if __name__=='__main__':main()
