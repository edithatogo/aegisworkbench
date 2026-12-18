#!/usr/bin/env python3
"""Score scoped retrieval and extractive quotes against original SciFact rationales.

The BEIR subset is fixed independently of the annotations. Inputs, derived index,
per-case journal and report are explicit and remain outside the source tree.
"""
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
import tarfile
import time
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import extensions as ext
w=ext.w
BEIR='536e14446a0ba56ed1398ab1055f39fe852686ecad24a6306c80c490fa8e0165'
ORIGINAL='11c621288d41ac144d29b13b0f8503b3820b7d6e8b1f6ff24dff335c196d76be'


def normal(text):return ' '.join(text.split())


def read_journal(path,expected,identity,query_ids):
    if not expected or path.is_symlink() or not path.is_file():
        raise ValueError('reviewed_journal_digest_required')
    content=w.checked_file(path.resolve())
    if hashlib.sha256(content).hexdigest()!=expected:
        raise ValueError('reviewed_journal_digest_required')
    entries=[json.loads(line) for line in content.splitlines()]
    if not entries or entries[0]!={'identity':identity}:raise ValueError('journal_identity_mismatch')
    rows=entries[1:]
    if any(not isinstance(row,dict) or row.get('id') not in query_ids for row in rows) or len({row['id'] for row in rows})!=len(rows):
        raise ValueError('invalid_journal_cases')
    return rows


def checkpoint_digest(path,identity,query_ids,rows):
    digest=w.sha256(path)
    saved=read_journal(path,digest,identity,query_ids)
    if w.canonical_hash(saved)!=w.canonical_hash(rows):
        raise ValueError('journal_results_changed')
    return digest


def scores(hits,gold):
    matches=[identifier in gold for identifier in hits[:10]]
    ideal=sum(1/math.log2(i+1) for i in range(1,min(len(gold),10)+1))
    return {'recall_at_10':sum(matches)/len(gold),
            'mrr_at_10':next((1/i for i,value in enumerate(matches,1) if value),0.0),
            'ndcg_at_10':sum(1/math.log2(i+1) for i,value in enumerate(matches,1) if value)/ideal}


def quote_score(record,query,original,rationales):
    source=normal(record['text'])
    available=any(all(normal(original['abstract'][i]) in source for i in r['sentences']) for r in rationales)
    passage=ext.evidence_passage(record,query)
    if not passage:return {'exact_offsets':False,'exact_labelled_sentence':False,'complete_single_sentence_rationale':False,'rationale_available':available}
    quote=normal(passage['quote'])
    sentences=[normal(original['abstract'][i]) for r in rationales for i in r['sentences']]
    return {'exact_offsets':record[passage['field']][passage['start']:passage['end']]==passage['quote'] and hashlib.sha256(passage['quote'].encode()).hexdigest()==passage['quote_sha256'],
            'exact_labelled_sentence':passage['field']=='text' and quote in sentences,
            'complete_single_sentence_rationale':passage['field']=='text' and any(len(r['sentences'])==1 and quote==normal(original['abstract'][r['sentences'][0]]) for r in rationales),
            'rationale_available':available}


def passage_report(qrel, docs, originals, queries, claims):
    """Score supplied cited documents only. Unlabelled pairs are not abstention labels."""
    rows=[]
    for qid in sorted(qrel):
        for did in sorted(qrel[qid]):
            labels=claims[qid]['evidence'].get(did,[])
            if not labels:
                continue
            doc,original=docs[did],originals[did]
            if doc['title']!=original['title']:
                raise ValueError('document_crosswalk_mismatch')
            record={'title':doc['title'][:240], 'text':doc['text'][:262144]}
            start=time.perf_counter()
            result=quote_score(record,queries[qid],original,labels)
            rows.append({'id':qid+':'+did, 'seconds':time.perf_counter()-start,
                         'score':int(result['exact_offsets'] and result['exact_labelled_sentence']),**result})
    if not rows:
        raise ValueError('no_annotated_pairs')
    return {'schema_version':1, 'provider':'extractive_window_v1', 'task':'scifact_cited_sentence',
            'dataset_sha256':w.canonical_hash([BEIR,ORIGINAL]), 'split_sha256':w.canonical_hash([r['id'] for r in rows]),
            'citation_pairs':sum(map(len,qrel.values())), 'per_case':rows,
            'mean_score':statistics.mean(r['score'] for r in rows), 'automatic_promotion':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True);parser.add_argument('--original',type=Path,required=True)
    parser.add_argument('--passages-only',action='store_true',help='Score all annotated test citations without a model or index')
    parser.add_argument('--data-root',type=Path);parser.add_argument('--bundle',type=Path)
    parser.add_argument('--expect-manifest');parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--journal',type=Path);parser.add_argument('--resume',action='store_true')
    parser.add_argument('--expect-journal');parser.add_argument('--stop-after',type=int)
    parser.add_argument('--threads',type=int,default=2);parser.add_argument('--device',choices=('cpu','metal'),default='cpu')
    parser.add_argument('--embedding-device',choices=('cpu','metal'),default='cpu')
    args=parser.parse_args()
    source,revision=ext.verified_source()
    if w.sha256(args.archive)!=BEIR or w.sha256(args.original)!=ORIGINAL:raise ValueError('dataset_digest_mismatch')
    output=args.output.absolute()
    if output.exists() or output.resolve().is_relative_to(ROOT):raise ValueError('new_output_outside_application_required')
    model_args=(args.data_root,args.bundle,args.expect_manifest,args.journal)
    if args.passages_only:
        if any(value is not None for value in (*model_args,args.expect_journal,args.stop_after)) or args.resume:
            parser.error('passage evaluation does not use a model, data root or journal')
    else:
        if not all(model_args):
            parser.error('retrieval requires --data-root, --bundle, --expect-manifest and --journal')
        journal=args.journal.absolute()
        if journal.resolve().is_relative_to(ROOT) or journal==output or journal.is_symlink():raise ValueError('external_journal_required')
        if args.stop_after is not None and not 1<=args.stop_after<=300:raise ValueError('invalid_stop_after')
        if args.resume:
            if not args.expect_journal or not journal.is_file() or w.sha256(journal)!=args.expect_journal:
                raise ValueError('reviewed_journal_digest_required')
        elif journal.exists() or args.expect_journal:
            raise ValueError('new_journal_required')
        data=w.data_root(args.data_root)
        if data.exists()!=args.resume:raise ValueError('new_data_root_or_explicit_resume_required')
    with zipfile.ZipFile(args.archive) as z:
        def read_zip(name):
            info=z.getinfo(name)
            if info.file_size>50_000_000:raise ValueError('benchmark_member_limit')
            return z.read(info).decode()
        docs=[json.loads(line) for line in read_zip('scifact/corpus.jsonl').splitlines()]
        queries={row['_id']:row['text'] for row in map(json.loads,read_zip('scifact/queries.jsonl').splitlines())}
        qrels=list(csv.DictReader(io.StringIO(read_zip('scifact/qrels/test.tsv')),delimiter='\t'))
    with tarfile.open(args.original,'r:gz') as tar:
        def read_tar(name):
            info=tar.getmember(name)
            if not info.isfile() or info.size>50_000_000:raise ValueError('benchmark_member_limit')
            return list(map(json.loads,tar.extractfile(info)))
        originals={str(row['doc_id']):row for row in read_tar('data/corpus.jsonl')}
        claims={str(row['id']):row for row in read_tar('data/claims_dev.jsonl')}
    sample=docs if args.passages_only else sorted(docs,key=lambda d:hashlib.sha256(d['_id'].encode()).hexdigest())[:2000]
    by_doc={d['_id']:d for d in sample};ids=set(by_doc);qrel=defaultdict(set)
    for item in qrels:
        if item['corpus-id'] in ids and int(item['score'])>0:qrel[item['query-id']].add(item['corpus-id'])
    query_ids=sorted(qrel)
    if any(q not in claims or claims[q]['claim']!=queries[q] for q in query_ids):raise ValueError('claim_crosswalk_mismatch')
    for q in query_ids:
        if not qrel[q].issubset({str(n) for n in claims[q]['cited_doc_ids']}):raise ValueError('citation_crosswalk_mismatch')
    if args.passages_only:
        report=passage_report(qrel,by_doc,originals,queries,claims)
        if ext.verified_source()!=(source,revision):raise ValueError('checkout_changed_during_evaluation')
        report.update(source_commit=revision,beir_sha256=BEIR,original_sha256=ORIGINAL)
        output.parent.mkdir(parents=True,exist_ok=True)
        with output.open('x') as stream:
            json.dump(report,stream,indent=2,allow_nan=False)
            stream.write('\n')
        print(json.dumps({'report_sha256':w.sha256(output),'annotated_pairs':len(report['per_case']),
                          'exact_matches':sum(row['score'] for row in report['per_case'])}))
        return
    manifest,fingerprint=w.verified_model_bundle(args.bundle,args.expect_manifest)
    fingerprint=w.embedding_fingerprint(fingerprint,args.embedding_device)
    identity={'schema_version':1,'beir_sha256':BEIR,'original_sha256':ORIGINAL,'model_fingerprint':fingerprint,
              'manifest_sha256':args.expect_manifest,'source_commit':revision,
              'corpus_ids_sha256':w.canonical_hash(sorted(ids)),'query_ids_sha256':w.canonical_hash(query_ids),
              'threads':args.threads,'device':args.device,'embedding_device':args.embedding_device,'candidate_limit':20,'result_limit':10}
    rows=[]
    c=w.module_owner('knowledge').Collection(data,'scifact',w.archive_root())
    try:
        if not args.resume:
            records=[{'id':doc['_id'],'kind':'note','uri':'urn:beir:scifact:'+doc['_id'],
                      'title':doc['title'][:240],'text':doc['text'][:800]} for doc in sample]
            batch={'schema_version':1,'source':'beir-scifact','observed_at':'2026-01-01T00:00:00Z',
                   'cursor_before':None,'cursor_after':None,'records':records,'tombstones':[]}
            batch['batch_id']=w.canonical_hash(batch);c.ingest(batch)
        active=c.active();key_to_doc={key:r['id'] for key,r in active.items()}
        if len(active)!=len(sample) or set(key_to_doc.values())!=ids:raise ValueError('index_corpus_mismatch')
        for record in active.values():
            doc=by_doc[record['id']]
            expected={'id':doc['_id'],'kind':'note','uri':'urn:beir:scifact:'+doc['_id'],
                      'title':doc['title'][:240],'text':doc['text'][:800]}
            if {k:v for k,v in record.items() if k not in ('record_id','revision')}!=expected:raise ValueError('index_content_mismatch')
        identity['record_revisions_sha256']=w.canonical_hash({key:record['revision'] for key,record in active.items()})
        if args.resume:rows=read_journal(journal,args.expect_journal,identity,query_ids)
        with w.open_embedder(manifest,threads=args.threads,device=args.embedding_device) as encoder:
            started=time.monotonic();embedding=c.embed(encoder=encoder,model=fingerprint);embedding_seconds=time.monotonic()-started
            print('embedding index ready: '+json.dumps(embedding),file=sys.stderr,flush=True)
            journal.parent.mkdir(parents=True,exist_ok=True)
            if not args.resume:
                with journal.open('x',encoding='utf-8') as f:
                    f.write(json.dumps({'identity':identity},sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
            completed={row['id'] for row in rows};new_count=0
            with w.open_reranker(manifest,threads=args.threads,device=args.device) as reranker, journal.open('a',encoding='utf-8') as progress:
                for qid in query_ids:
                    if qid in completed:continue
                    query=queries[qid];gold=set(claims[qid]['evidence'])&ids
                    t=time.monotonic();lex=c.search(query,10,graph=False)['hits'];lex_t=time.monotonic()-t
                    t=time.monotonic();hybrid=c.search(query,20,graph=False,encoder=encoder,model=fingerprint)['hits'];hybrid_t=time.monotonic()-t
                    t=time.monotonic();ranked=w.rerank_candidates(c,query,hybrid,reranker,limit=10)['hits'];rank_t=time.monotonic()-t
                    variants={'lexical':lex,'hybrid':hybrid[:10],'reranked':ranked}
                    row={'id':qid,'gold_evidence_count':len(gold),'seconds':{'lexical':lex_t,'hybrid':hybrid_t,'reranked_total':hybrid_t+rank_t}}
                    for name,hits in variants.items():
                        prediction=[key_to_doc[hit['id']] for hit in hits]
                        row[name]={'top_ids':prediction,'citation':scores(prediction,qrel[qid]),'evidence':scores(prediction,gold) if gold else None}
                    top=ranked[0] if ranked else None
                    did=key_to_doc[top['id']] if top else None
                    rationales=claims[qid]['evidence'].get(did,[])
                    row['summary']=quote_score(active[top['id']],query,originals[did],rationales) if top else None
                    row['summary_document_has_rationale']=bool(rationales)
                    rows.append(row)
                    progress.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n');progress.flush();os.fsync(progress.fileno())
                    new_count+=1
                    if len(rows)%10==0:print(f'evaluated {len(rows)}/{len(query_ids)}',file=sys.stderr,flush=True)
                    if args.stop_after is not None and new_count>=args.stop_after and len(rows)<len(query_ids):
                        print(json.dumps({'status':'paused_at_requested_checkpoint','completed':len(rows),'journal':str(journal),
                                          'journal_sha256':checkpoint_digest(journal,identity,query_ids,rows)}));return
        journal_sha256=checkpoint_digest(journal,identity,query_ids,rows)
        rows.sort(key=lambda row:row['id'])
        oracle=[]
        for qid in query_ids:
            for did in sorted(qrel[qid]):
                doc=by_doc[did];original=originals[did];rationales=claims[qid]['evidence'].get(did,[])
                if doc['title']!=original['title']:raise ValueError('document_crosswalk_mismatch')
                truncated={'title':doc['title'][:240],'text':doc['text'][:800]}
                full={'title':doc['title'][:240],'text':doc['text'][:12000]}
                oracle.append({'id':qid,'document_id':did,'has_annotated_rationale':bool(rationales),
                               'labels':sorted({r['label'] for r in rationales}),
                               'truncated':quote_score(truncated,queries[qid],original,rationales),
                               'full':quote_score(full,queries[qid],original,rationales)})
    finally:c.close()
    labelled=[row for row in rows if row['gold_evidence_count']]
    positive=[row for row in oracle if row['has_annotated_rationale']]
    aggregate={'queries':len(rows),'all_sampled_citation_queries':len(query_ids),'queries_with_annotated_evidence_in_sample':len(labelled),
               'citation_pairs':len(oracle),'citation_pairs_with_annotated_evidence':len(positive),
               'citation_pairs_without_annotated_evidence':len(oracle)-len(positive)}
    for name in ('lexical','hybrid','reranked'):
        aggregate[name]={'citation':{m:statistics.mean(r[name]['citation'][m] for r in rows) for m in ('recall_at_10','mrr_at_10','ndcg_at_10')},
                         'evidence':{m:statistics.mean(r[name]['evidence'][m] for r in labelled) for m in ('recall_at_10','mrr_at_10','ndcg_at_10')}}
    aggregate['reranked_top_summary']={'document_with_rationale':sum(r['summary_document_has_rationale'] for r in rows),
        'exact_labelled_sentence':sum(bool(r['summary'] and r['summary']['exact_labelled_sentence']) for r in rows),
        'complete_single_sentence_rationale':sum(bool(r['summary'] and r['summary']['complete_single_sentence_rationale']) for r in rows),
        'exact_offsets':sum(bool(r['summary'] and r['summary']['exact_offsets']) for r in rows)}
    aggregate['oracle']={scope:{metric:sum(row[scope][metric] for row in positive) for metric in ('exact_offsets','rationale_available','exact_labelled_sentence','complete_single_sentence_rationale')} for scope in ('truncated','full')}
    aggregate['reranked_cases_with_lower_evidence_recall_than_hybrid']=sum(r['reranked']['evidence']['recall_at_10']<r['hybrid']['evidence']['recall_at_10'] for r in labelled)
    aggregate['seconds']={}
    for key in ('lexical','hybrid','reranked_total'):
        ordered=sorted(row['seconds'][key] for row in rows)
        aggregate['seconds'][key]={'median':statistics.median(ordered),'p95':ordered[math.ceil(.95*len(ordered))-1]}
    model_assets=json.loads(manifest.content)
    asset_sha={a['id']:model_assets['files']['runtime/'+a['id']+'/'+a['entrypoint']]['sha256'] for a in model_assets['assets']}
    report={'schema_version':1,'created_at':datetime.now(timezone.utc).isoformat(),'beir_sha256':BEIR,'original_sha256':ORIGINAL,
            'model_fingerprint':fingerprint,'manifest_sha256':args.expect_manifest,'source_commit':identity['source_commit'],
            'journal_sha256':journal_sha256,'asset_sha256':asset_sha,
            'runtime':{'system':platform.platform(),'machine':platform.machine(),'python':sys.version.split()[0],
                       'threads_per_model':args.threads,'embedding_device':args.embedding_device,'reranker_device':args.device,
                       'embedding_result':embedding,'embedding_seconds_this_invocation':embedding_seconds},
            'selection':{'corpus_sample':len(sample),'corpus_ids_sha256':w.canonical_hash(sorted(ids)),
                         'citation_query_ids_sha256':w.canonical_hash(query_ids),'evaluated_queries':len(query_ids),'candidate_limit':20,'result_limit':10,
                         'input':'title first 240 and abstract first 800 characters; oracle also checks up to 12000 abstract characters'},
            'aggregate':aggregate,'cases':rows,'oracle_cases':oracle,
            'limitations':['sampled corpus is not standard full-corpus BEIR or representative of private workloads',
              'BEIR positives here are cited documents; original annotations distinguish evidence from cited no-evidence pairs',
              'evidence labels include SUPPORT and CONTRADICT; the system does not identify stance',
              'oracle passages use supplied cited documents, not retrieved documents',
              'one matching sentence is not a complete multi-sentence rationale',
              'queries without an evidence document in the sample are excluded from evidence retrieval metrics, not labelled no-answer',
              'BEIR dataset card declares CC-BY-SA-4.0; original claims are CC-BY-4.0 and abstracts ODC-By-1.0',
              'no calibrated abstention threshold, model promotion, native package or target-device qualification']}
    if ext.verified_source()!=(source,revision):raise ValueError('checkout_changed_during_evaluation')
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as f:json.dump(report,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({'report':str(output),'report_sha256':w.sha256(output),'aggregate':aggregate},indent=2))


if __name__=='__main__':main()
