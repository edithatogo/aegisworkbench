"""Bounded graph context, model regression decisions and selected review queues."""
import importlib.util
import hashlib
from itertools import combinations
import json
from pathlib import Path
import re
import statistics
import time

ROOT=Path(__file__).resolve().parent
_spec=importlib.util.spec_from_file_location('aegis_workbench',ROOT/'workbench.py')
w=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(w)


def validate_query_coverage(value):
    if not w.valid_metric(value,1):
        raise ValueError('invalid_min_query_coverage')


def evidence_passage(row, query, *, allow_context=False, min_query_coverage=0):
    """Pick one sentence window by distinct query terms, using original offsets."""
    validate_query_coverage(min_query_coverage)
    terms = {word.casefold() for word in re.findall(r'\w+', query)}
    best = None
    for field in ('text', 'title'):
        source = row[field]
        left = 0
        for boundary in re.finditer(r'(?<=[.!?])\s+|\n+|\Z', source):
            right = boundary.start()
            # Keep only the last occurrence per term in this 1,200-character window.
            recent = {}
            for match in re.finditer(r'\w+', source[left:right]):
                token = match[0].casefold()
                if token not in terms or len(match[0]) > 1200:
                    continue
                end = left + match.end()
                recent.pop(token, None)
                recent[token] = left + match.start()
                while next(iter(recent.values())) < end - 1200:
                    del recent[next(iter(recent))]
                if best is None or len(recent) > best[0]:
                    start = max(left, end - 1200, min(next(iter(recent.values())) - 200, right - 1200))
                    best = len(recent), field, start, min(right, start + 1200)
                if len(recent) == len(terms):
                    break
            if best and best[0] == len(terms):
                break
            left = boundary.end()
        # A title can repeat every query word without supplying a supporting sentence.
        if best:
            break
    if best is None:
        if not allow_context:
            return None
        field = 'text' if row['text'].strip() else 'title'
        best = 0, field, 0, min(len(row[field]), 1200)
    count, field, start, end = best
    coverage = count / len(terms) if terms else 0
    if not allow_context and coverage < min_query_coverage:
        return None
    quote = row[field][start:end]
    if not quote.strip():
        return None
    return {'quote':quote, 'field':field, 'start':start, 'end':end, 'matched_terms':count, 'query_coverage':coverage,
            'quote_sha256':hashlib.sha256(quote.encode('utf-8')).hexdigest()}


def evaluate_passages(path, expected, *, min_query_coverage=0):
    """Measure containment of a reviewed span or exact abstention, without exporting text."""
    validate_query_coverage(min_query_coverage)
    doc = frozen_json(path, expected, 'passages')
    if (not isinstance(doc, dict) or set(doc) != {'schema_version','cases'} or
            type(doc['schema_version']) is not int or doc['schema_version'] != 1 or
            not isinstance(doc['cases'], list) or not 1 <= len(doc['cases']) <= 1000):
        raise ValueError('invalid_passage_dataset')
    rows = []
    seen = set()
    for case in doc['cases']:
        if (not isinstance(case, dict) or set(case) != {'id','query','title','text','expected'} or
                not isinstance(case['id'], str) or not re.fullmatch('[A-Za-z0-9_.-]{1,80}', case['id']) or
                case['id'] in seen or any(not isinstance(case[key], str) or len(case[key]) > cap
                    for key, cap in (('query',4096),('title',4096),('text',262144))) or not case['query'].strip()):
            raise ValueError('invalid_passage_case')
        seen.add(case['id'])
        label = case['expected']
        if label is not None and (not isinstance(label, dict) or set(label) != {'field','start','end'} or
                label['field'] not in ('text','title') or type(label['start']) is not int or
                type(label['end']) is not int or not 0 <= label['start'] < label['end'] <= len(case[label['field']]) or
                label['end'] - label['start'] > 1200 or not case[label['field']][label['start']:label['end']].strip()):
            raise ValueError('invalid_passage_label')
        start = time.perf_counter()
        passage = evidence_passage(case, case['query'], min_query_coverage=min_query_coverage)
        seconds = time.perf_counter() - start
        hit = passage is None if label is None else (
            passage is not None and passage['field'] == label['field'] and
            passage['start'] <= label['start'] and label['end'] <= passage['end'] and
            passage['quote'] == case[label['field']][passage['start']:passage['end']])
        rows.append({'id':case['id'], 'score':int(hit), 'seconds':seconds, 'abstained':passage is None})
    return {'schema_version':1, 'provider':'extractive_window_v1', 'task':'extractive_span_or_abstain', 'dataset_sha256':expected,
            'min_query_coverage':min_query_coverage,
            'split_sha256':w.canonical_hash(sorted(seen)), 'per_case':rows,
            'mean_score':statistics.mean(row['score'] for row in rows), 'automatic_promotion':False}


def grounded(data,query,collections,limit=10,links=None,expected=None,bundle=None,model_manifest=None,embedding_device='cpu',*,min_query_coverage=0):
    """Build summaries from verbatim evidence in the selected collections."""
    validate_query_coverage(min_query_coverage)
    if not isinstance(query,str) or not query.strip() or len(query)>4096 or type(limit) is not int or not 1<=limit<=20:
        raise ValueError('invalid_grounded_query')
    before=w.graph(data,collections,links=links,expected=expected)
    nodes={n['id']:n for n in before['nodes']};records={};seeds=[]
    if bool(bundle)!=bool(model_manifest):raise ValueError('reviewed_model_bundle_required')
    if embedding_device not in ('cpu','metal') or (embedding_device!='cpu' and not bundle):raise ValueError('reviewed_model_bundle_required')
    model_hits={}
    if bundle:
        model_hits={scope['scope']:scope['hits'] for scope in w.model_search(data,query,collections,bundle,model_manifest,limit,device=embedding_device)['scopes']}
    with w.selected_collections(data,collections) as selected:
        for name,c in selected:
            # Reuse the existing FTS owner and avoid copying an unselected scope.
            for hit in (model_hits['knowledge:'+name] if bundle else c.search(query,limit,graph=False)['hits']):
                key='urn:aegis:knowledge:'+name+':'+hit['id']
                if nodes.get(key,{}).get('revision')!=hit['revision']:raise ValueError('graph_source_changed')
                seeds.append(key)
            for key,row in c.active().items():
                records['urn:aegis:knowledge:'+name+':'+key]=row
    if any(nodes.get(key,{}).get('revision')!=row['revision'] for key,row in records.items()):
        raise ValueError('graph_source_changed')
    chosen=list(dict.fromkeys(seeds));reviewed=[];source_links=[]
    # One-hop expansion only. All evidence is selected current source metadata or reviewed links.
    for link in before['links']:
        if set(seeds).intersection((link['source'],link['target'])):
            for key in (link['source'],link['target'],link['evidence']):
                if key in records and key not in chosen and len(chosen)<len(seeds)+limit:chosen.append(key)
            if all(key in chosen for key in (link['source'],link['target'],link['evidence'])):
                if link['basis']=='explicit_reviewed_manifest':reviewed.append(link)
                else:source_links.append(link)
    evidence=[]
    for key in chosen:
        row=records.get(key)
        if row is None:raise ValueError('missing_grounded_record')
        # Literal bounded passage extraction; no unsupported semantic answer claims.
        passage=evidence_passage(row,query,allow_context=True)
        if passage is None:continue
        evidence.append({'id':key,'revision':row['revision'],'uri':row['uri'],'title':row['title'],**passage,
                         'basis':'retrieval' if key in seeds else 'reviewed_or_source_link'})
    identity=[];mentions=[]
    for a,b in combinations(evidence,2):
        if a['uri']==b['uri'] and len(identity)<100:
            identity.append({'endpoints':[{k:x[k] for k in ('id','revision')} for x in (a,b)],'basis':'identical_uri_candidate_not_identity_proof','automatic_merge':False})
        for x,y in ((a,b),(b,a)):
            if x['uri']!=y['uri'] and y['uri'] in x['quote'] and len(mentions)<100:
                mentions.append({'source':{'id':x['id'],'revision':x['revision']},'target':{'id':y['id'],'revision':y['revision']},'evidence':{'id':x['id'],'revision':x['revision']},'relation':'mentions_uri','quote':x['quote'],'review_required':True})
    after=w.graph(data,collections,links=links,expected=expected)
    if any(before[k]!=after[k] for k in ('nodes','links','unresolved_source_edges')):
        raise ValueError('graph_source_changed')
    summary=[{'text':e['quote'],'citation':{k:e[k] for k in ('id','revision','field','start','end','quote_sha256')}} for e in evidence
             if e['basis']=='retrieval' and e['matched_terms'] and e['query_coverage']>=min_query_coverage]
    return {'evidence':evidence,'summary':summary,'abstained':not summary,'min_query_coverage':min_query_coverage,
            'reviewed_links':reviewed,'source_links':source_links,
            'identity_candidates':identity,'relationship_candidates':mentions,
            'basis':'extractive_current_scoped_evidence_not_generative_answer','retrieval':'shared_model_hybrid' if bundle else 'lexical','automatic_merge':False,'cross_scope_rank_calibration':False}


def reviewed_entities(data,collections,links,expected):
    """Project reviewed same-entity assertions; source records are never merged."""
    if not links or not expected:raise ValueError('reviewed_links_file_required')
    graph=w.graph(data,collections,links=links,expected=expected)
    nodes={node['id']:node for node in graph['nodes']}
    assertions=[edge for edge in graph['links'] if edge['basis']=='explicit_reviewed_manifest' and edge['relation']=='same_entity']
    parent={}
    def find(item):
        parent.setdefault(item,item)
        while parent[item]!=item:
            parent[item]=parent[parent[item]]
            item=parent[item]
        return item
    for edge in assertions:
        a,b=find(edge['source']),find(edge['target'])
        if a!=b:parent[max(a,b)]=min(a,b)
    groups={}
    for item in parent:groups.setdefault(find(item),[]).append(item)
    result=[]
    for members in sorted((sorted(items) for items in groups.values() if len(items)>1)):
        citations=[]
        for edge in assertions:
            if edge['source'] in members and edge['target'] in members:
                citations.append({'source':{k:nodes[edge['source']][k] for k in ('id','revision')},
                                  'target':{k:nodes[edge['target']][k] for k in ('id','revision')},
                                  'evidence':{k:nodes[edge['evidence']][k] for k in ('id','revision')},
                                  'manifest_sha256':edge['manifest_sha256']})
        result.append({'members':[{k:nodes[item][k] for k in ('id','revision','scope','uri','title')} for item in members],
                       'assertions':citations})
    after=w.graph(data,collections,links=links,expected=expected)
    if any(graph[k]!=after[k] for k in ('nodes','links','unresolved_source_edges')):raise ValueError('graph_source_changed')
    return {'groups':result,'basis':'transitive_projection_of_explicit_reviewed_same_entity_links',
            'automatic_merge':False,'external_effects':False}


def _check_passage_labels(reports):
    """A missed span alone cannot tell us whether abstention was required."""
    labels={}
    for report in reports:
        validate_query_coverage(report.get('min_query_coverage',0))
        rows=report['per_case']
        if report['split_sha256']!=w.canonical_hash(sorted(row['id'] for row in rows)):
            raise ValueError('invalid_passage_evidence')
        for row in rows:
            abstained=row.get('abstained')
            if type(abstained) is not bool or row['score'] not in (0,1):
                raise ValueError('invalid_passage_evidence')
            if abstained or row['score']:
                expected_abstention=abstained and row['score']==1
                if labels.setdefault(row['id'],expected_abstention)!=expected_abstention:
                    raise ValueError('invalid_passage_evidence')


def _citation_changes(baseline,candidate,regressions):
    """Check the SciFact passage producer's flags against the frozen case identities."""
    measures=('exact_offsets','exact_labelled_sentence','complete_single_sentence_rationale')

    def citations(report):
        if 'beir_sha256' in report or 'original_sha256' in report:
            sources=[report.get('beir_sha256'),report.get('original_sha256')]
            if (any(not isinstance(h,str) or not re.fullmatch('[0-9a-f]{64}',h) for h in sources)
                    or w.canonical_hash(sources)!=report['dataset_sha256']):
                raise ValueError('invalid_citation_cohort')
        rows={row['id']:row for row in report['per_case']}
        pairs=report.get('citation_pairs')
        if (type(pairs) is not int or pairs<len(rows) or
                report['split_sha256']!=w.canonical_hash(list(rows))):
            raise ValueError('invalid_citation_cohort')
        for row in rows.values():
            if (any(type(row.get(k)) is not bool for k in (*measures,'rationale_available'))
                    or row['score']!=int(row['exact_offsets'] and row['exact_labelled_sentence'])
                    or (row['complete_single_sentence_rationale'] and
                        not (row['exact_labelled_sentence'] and row['rationale_available']))):
                raise ValueError('invalid_citation_evidence')
        return rows

    a,b=citations(baseline),citations(candidate)
    if (baseline['citation_pairs']!=candidate['citation_pairs'] or
            any(a[k]['rationale_available']!=b[k]['rationale_available'] for k in a)):
        raise ValueError('benchmark_cohort_changed')
    regressions.update(k for k in a if any(a[k][m] and not b[k][m] for m in measures))
    return {m:sum(b[k][m]-a[k][m] for k in a) for m in measures}


def guard(baseline,candidate,max_case_regressions=0,max_latency_ratio=2.0):
    """Conservative per-case regression guard. Never installs or promotes a model."""
    if type(max_case_regressions) is not int or not 0<=max_case_regressions<=1000 or not w.valid_metric(max_latency_ratio) or max_latency_ratio<1:
        raise ValueError('invalid_regression_budget')
    def rows(report):
        if (not isinstance(report,dict) or type(report.get('schema_version')) is not int or report['schema_version']!=1
                or not isinstance(report.get('task'),str) or not report['task'].strip()
                or any(not isinstance(report.get(k),str) or not re.fullmatch('[0-9a-f]{64}',report[k])
                       for k in ('dataset_sha256','split_sha256'))):
            raise ValueError('invalid_benchmark_identity')
        raw=report['per_case'];result={}
        if not isinstance(raw,list) or not 1<=len(raw)<=1000:raise ValueError('invalid_benchmark_rows')
        require_recall=report['task'] in ('retrieval_mrr_at_3','scifact_evidence_mrr_at_10') or 'recall_at_3' in report
        for item in raw:
            key=item['id'];score=item['score'];seconds=item['seconds']
            if (not isinstance(key,str) or not key.strip() or key in result or
                    not w.valid_metric(score,1) or not w.valid_metric(seconds)):
                raise ValueError('invalid_benchmark_row')
            recall=item.get('recall')
            if (require_recall or recall is not None) and not w.valid_metric(recall,1):
                raise ValueError('invalid_recall')
            result[key]=(score,seconds,recall)
        median=statistics.median(v[1] for v in result.values())
        derived={'mean_score':statistics.mean(v[0] for v in result.values()),'median_seconds':median}
        if 'recall_at_3' in report:
            derived['recall_at_3']=statistics.mean(v[2] for v in result.values())
        if not w.valid_metric(median) or any(k in report and (not w.valid_metric(report[k]) or report[k]!=value)
                                             for k,value in derived.items()):
            raise ValueError('benchmark_summary_mismatch')
        return result,median
    a,base_latency=rows(baseline);b,latency=rows(candidate)
    for key in ('schema_version','dataset_sha256','split_sha256','task'):
        if baseline[key]!=candidate[key]:raise ValueError('benchmark_cohort_changed')
    if a.keys()!=b.keys():raise ValueError('benchmark_cases_changed')
    if any((a[k][2] is None)!=(b[k][2] is None) for k in a):raise ValueError('benchmark_metric_changed')
    passages={}
    if baseline['task']=='extractive_span_or_abstain':
        _check_passage_labels((baseline,candidate))
        for key,abstained in (('span_hits',False),('correct_abstentions',True)):
            before,after=(sum(r['score'] for r in rep['per_case'] if r['abstained']==abstained)
                          for rep in (baseline,candidate))
            passages[key]=after-before
    change=statistics.mean(b[k][0]-a[k][0] for k in a)
    losses={k for k in a if b[k][0]<a[k][0] or (a[k][2] is not None and b[k][2]<a[k][2])}
    citations=_citation_changes(baseline,candidate,losses) if baseline['task']=='scifact_cited_sentence' else {}
    regressed=len(losses)
    recalls=[b[k][2]-a[k][2] for k in a if a[k][2] is not None]
    recall_change=statistics.mean(recalls) if recalls else None
    reasons=[]
    if (change<0 or (recall_change is not None and recall_change<0)
            or any(delta<0 for delta in (*citations.values(),*passages.values())) or regressed>max_case_regressions):
        reasons.append('quality_regression')
    if latency>max_latency_ratio*base_latency:reasons.append('latency_budget_exceeded')
    return {**({'citation_changes':citations} if citations else {}),
            **({'passage_changes':passages} if passages else {}),
            'baseline_sha256':w.canonical_hash(baseline),'candidate_sha256':w.canonical_hash(candidate),'mean_change':change,'recall_change':recall_change,
            'regressed_cases':regressed,'median_latency_seconds':latency,'baseline_median_latency_seconds':base_latency,'reasons':reasons,
            'decision':'hold' if reasons else 'eligible_for_human_review','automatic_promotion':False,
            'remediation':'review_failed_cases_and_restore_last_qualified_pin; no automated replacement' if reasons else 'compare resource cost and review before promotion'}


def evaluation_history(reports,max_case_regressions=0,max_latency_ratio=2.0):
    """Compare explicit ordered report snapshots against the frozen baseline and predecessor."""
    if not 2<=len(reports)<=20:raise ValueError('select_2_to_20_reports')
    entries=[]
    for i,r in enumerate(reports[1:],1):
        baseline=guard(reports[0],r,max_case_regressions,max_latency_ratio)
        predecessor=guard(reports[i-1],r,max_case_regressions,max_latency_ratio)
        entries.append({'sequence':i,'provider':r['provider'],'baseline':baseline,'predecessor':predecessor,
                        'decision':'hold' if 'hold' in (baseline['decision'],predecessor['decision']) else 'eligible_for_human_review'})
    if reports[0]['task']=='extractive_span_or_abstain':_check_passage_labels(reports)
    return {'basis':'explicit_operator_order_same_frozen_cohort','entries':entries,'automatic_promotion':False,'automatic_remediation':False}


def frozen_json(path, expected, kind, *, include_raw=False):
    """Read a selected snapshot once and bind its exact bytes to the review digest."""
    if not isinstance(expected,str) or not re.fullmatch(r'[0-9a-f]{64}',expected):
        raise ValueError(kind+'_digest_required')
    raw=w.checked_file(path,limit=1024*1024)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError(kind+'_file_digest_mismatch')
    document=w.evidence_json(raw)
    return (document,raw) if include_raw else document


def frozen_compare(kind, baseline, baseline_digest, candidate, candidate_digest,
                   max_case_regressions=0, max_latency_ratio=2.0):
    if (kind not in ('retrieval','evaluation') or type(max_case_regressions) is not int or
            not 0<=max_case_regressions<=1000 or not w.valid_metric(max_latency_ratio) or max_latency_ratio<1):
        raise ValueError('invalid_frozen_comparison_request')
    a=frozen_json(baseline,baseline_digest,'benchmark');b=frozen_json(candidate,candidate_digest,'benchmark')
    if kind=='evaluation':
        result=guard(a,b,max_case_regressions,max_latency_ratio)
        reasons=result['reasons']
    else:
        result=w.benchmark_compare_reports(a,b);reasons=[]
        if result['recall_change']<0 or result['mrr_change']<0 or result['regressed_cases']>max_case_regressions:
            reasons.append('quality_regression')
        if result['candidate_median_latency_seconds']>max_latency_ratio*result['baseline_median_latency_seconds']:
            reasons.append('latency_budget_exceeded')
    return {'schema_version':1,'kind':kind,'baseline_file_sha256':baseline_digest,'candidate_file_sha256':candidate_digest,
            'max_case_regressions':max_case_regressions,'max_latency_ratio':max_latency_ratio,'comparison':result,
            'reasons':reasons,'decision':'hold' if reasons else 'eligible_for_human_review',
            'automatic_promotion':False,'automatic_remediation':False,
            'basis':'operator_selected_frozen_bytes_and_paired_cases_not_authenticated_or_statistical_proof'}


def project_scifact(report_path, report_digest, provider):
    """Project the existing public SciFact evidence-labelled subset into R8 rows."""
    if provider not in ('lexical','hybrid','reranked'):raise ValueError('unsupported_scifact_provider')
    report=frozen_json(report_path,report_digest,'benchmark');selection=report['selection'];cases=report['cases']
    if (type(report.get('schema_version')) is not int or report['schema_version']!=1 or
            any(not isinstance(report.get(k),str) or not re.fullmatch(r'[0-9a-f]{64}',report[k])
                for k in ('beir_sha256','original_sha256','manifest_sha256')) or
            not isinstance(report.get('source_commit'),str) or not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',report['source_commit']) or
            not isinstance(selection,dict) or not isinstance(selection.get('corpus_ids_sha256'),str) or
            not re.fullmatch(r'[0-9a-f]{64}',selection['corpus_ids_sha256']) or
            not isinstance(selection.get('input'),str) or not 1<=len(selection['input'])<=500 or
            type(selection.get('result_limit')) is not int or selection['result_limit']!=10 or not isinstance(cases,list) or not 1<=len(cases)<=1000 or
            type(selection.get('evaluated_queries')) is not int or selection['evaluated_queries']!=len(cases)):
        raise ValueError('invalid_scifact_report')
    identifiers=set();rows=[];labelled=[]
    for case in cases:
        identifier=case['id'];count=case['gold_evidence_count']
        if (not isinstance(identifier,str) or not re.fullmatch(r'[0-9]{1,20}',identifier) or identifier in identifiers or
                type(count) is not int or not 0<=count<=10000):raise ValueError('invalid_scifact_case')
        identifiers.add(identifier)
        if not count:continue
        metrics=case[provider]['evidence'];seconds=case['seconds']['reranked_total' if provider=='reranked' else provider]
        score=metrics['mrr_at_10'];recall=metrics['recall_at_10']
        # k=10 permits at most ten hits. The first hit leaves room for the remaining hits.
        if not w.valid_metric(score,1) or not w.valid_metric(recall,1) or not w.valid_metric(seconds):
            raise ValueError('invalid_scifact_metrics')
        hits=round(recall*count)
        if (hits>10 or recall!=hits/count or (not hits and score!=0)
                or (hits and score not in (1/rank for rank in range(1,12-hits)))):
            raise ValueError('invalid_scifact_metrics')
        rows.append({'id':identifier,'score':score,'recall':recall,'seconds':seconds})
        labelled.append({'id':identifier,'gold_evidence_count':count})
    if not rows:raise ValueError('scifact_evidence_labels_required')
    if 'citation_query_ids_sha256' in selection and selection['citation_query_ids_sha256']!=w.canonical_hash(sorted(identifiers)):
        raise ValueError('scifact_query_set_mismatch')
    if 'aggregate' in report:
        aggregate=report['aggregate']
        counts={'queries':len(cases),'queries_with_annotated_evidence_in_sample':len(rows)}
        if (not isinstance(aggregate,dict) or not isinstance(aggregate.get(provider),dict)
                or not isinstance(aggregate[provider].get('evidence'),dict)):
            raise ValueError('scifact_summary_mismatch')
        summary=aggregate[provider]['evidence']
        if (any(type(aggregate.get(key)) is not int or aggregate[key]!=value for key,value in counts.items())
                or any(not w.valid_metric(summary.get(key),1) or summary[key]!=statistics.mean(row[field] for row in rows)
                       for key,field in (('mrr_at_10','score'),('recall_at_10','recall')))):
            raise ValueError('scifact_summary_mismatch')
    dataset=w.canonical_hash({'beir_sha256':report['beir_sha256'],'original_sha256':report['original_sha256'],
        'corpus_ids_sha256':selection['corpus_ids_sha256'],'input':selection['input'],'result_limit':10})
    split=w.canonical_hash({'annotated_evidence_cases':sorted(labelled,key=lambda row:row['id'])})
    result={'schema_version':1,'dataset_sha256':dataset,'split_sha256':split,'task':'scifact_evidence_mrr_at_10',
            'provider':'scifact:'+provider,'per_case':rows,'mean_score':statistics.mean(row['score'] for row in rows),
            'median_seconds':statistics.median(row['seconds'] for row in rows),
            'source_report_sha256':report_digest,'source_commit':report.get('source_commit'),
            'manifest_sha256':report['manifest_sha256'],
            'basis':'sampled_public_scifact_annotated_evidence_cases_support_or_contradict_no_stance',
            'qualification':'existing_report_projection_not_independent_reanalysis_or_model_promotion'}
    guard(result,result)
    return result


def telemetry_event(source, event_type, data):
    body={'specversion':'1.0','source':'urn:aegis:'+source,'type':'org.aegis.'+event_type+'.v1','data':data}
    return {**body,'id':w.canonical_hash(body)}


def collect_telemetry(data, *, maintenance=False, motion_receipts=(), forge_plan_ids=(),
                      benchmark_kind=None, benchmark_report=None, benchmark_digest=None,
                      archive_receipt=None, archive_digest=None):
    """Project selected owner evidence to bounded, local, content-free summaries."""
    if (type(maintenance) is not bool or len(motion_receipts)>10 or len(forge_plan_ids)>20 or
            len(set(map(str,motion_receipts)))!=len(motion_receipts) or len(set(forge_plan_ids))!=len(forge_plan_ids)):
        raise ValueError('telemetry_selection_limit')
    if (benchmark_kind is None)!=(benchmark_report is None) or (benchmark_kind is None)!=(benchmark_digest is None):
        raise ValueError('complete_benchmark_selection_required')
    if (archive_receipt is None)!=(archive_digest is None):raise ValueError('complete_archive_selection_required')
    if not (maintenance or motion_receipts or forge_plan_ids or benchmark_kind or archive_receipt):
        raise ValueError('explicit_telemetry_selection_required')
    events=[]
    if archive_receipt is not None:
        receipt,raw=frozen_json(archive_receipt,archive_digest,'archive_receipt',include_raw=True)
        path=w.archive_root()/'cli'/'crawl_rules.py'
        spec=importlib.util.spec_from_file_location('aegis_archive_crawl_rules',path)
        archive=importlib.util.module_from_spec(spec);spec.loader.exec_module(archive)
        try:source_text=raw.decode('utf-8')
        except UnicodeDecodeError:raise ValueError('invalid_archive_receipt_encoding') from None
        checked=archive.build_report(receipt,expected_receipt_sha256=archive_digest,receipt_text=source_text)
        summary={'evidence_sha256':archive_digest,'complete':checked['receipt']['complete'],**checked['totals']}
        events.append(telemetry_event('archive','archive.capture',summary))
    if maintenance:
        report=w.maintain(data);collections=report['collections'];sessions=report['motion_sessions'];ledger=report['forge_ledger']
        summary={'evidence_sha256':w.canonical_hash(report),'suite_ok':report['doctor']['suite']['ok'],
                 'knowledge_checked':len(collections),
                 'knowledge_unhealthy':sum(not row['health'].get('ok') or bool(row['health'].get('stale_embeddings')) for row in collections),
                 'knowledge_index_inconsistent':sum(row['health'].get('lexical_index',{}).get('consistent') is False for row in collections),
                 'motion_checked':len(sessions),'motion_unhealthy':sum(not row['health'].get('ok') for row in sessions),
                 'forge_ledger_ok':ledger.get('ok') if isinstance(ledger,dict) else None,
                 'forge_review_required':ledger.get('review_required',0) if isinstance(ledger,dict) and ledger.get('ok') is True else None}
        events.append(telemetry_event('workbench','maintenance.summary',summary))
    if motion_receipts:
        motion=w.module_owner('motion')
        def fingerprint(source):
            keys=('event_count','observation_count','tasks','global_active_seconds','snapshot_at','censored_cases')
            return w.canonical_hash({key:source[key] for key in keys if key in source})
        for path in motion_receipts:
            _,_,report,effective,digest=w.verified_motion(data,path)
            observations,_=motion.prepare(effective);computed=motion.analyse(observations,effective.get('snapshot_at'))
            if fingerprint(computed)!=fingerprint(report):
                raise ValueError('motion_report_metrics_disagree')
            summary={'evidence_sha256':digest,'events':computed['event_count'],'observations':computed['observation_count'],
                     'tasks':len(computed['tasks']),'censored_cases':len(computed.get('censored_cases',[])),
                     'global_active_seconds':computed['global_active_seconds']}
            events.append(telemetry_event('motion','motion.summary',summary))
    if forge_plan_ids:
        forge=w.module_owner('forge')
        for identifier in forge_plan_ids:
            original=forge.receipt_event(identifier,data);receipt=original['data'];destination=receipt.get('destination')
            summary={'evidence_sha256':original['id'],'status':receipt['status'],
                     'execution_attempted':receipt['execution_attempted'],'elapsed_seconds':receipt.get('elapsed_seconds'),
                     'postcondition':destination['postcondition'] if destination else None}
            events.append(telemetry_event('forge','forge.outcome',summary))
    if benchmark_kind is not None:
        report=frozen_json(benchmark_report,benchmark_digest,'benchmark')
        if benchmark_kind=='retrieval':
            checked=w.benchmark_compare_reports(report,report)
            summary={'evidence_sha256':benchmark_digest,'kind':'retrieval','cases':report['cases'],
                     'mean_score':report['mrr_at_k'],'mean_recall':report['recall_at_k'],
                     'median_seconds':checked['baseline_median_latency_seconds']}
        elif benchmark_kind=='evaluation':
            checked=guard(report,report)
            rows=report['per_case'];recalls=[row.get('recall') for row in rows]
            if any(value is None for value in recalls) and not all(value is None for value in recalls):
                raise ValueError('benchmark_metric_changed')
            summary={'evidence_sha256':benchmark_digest,'kind':'evaluation','cases':len(rows),
                     'mean_score':statistics.mean(row['score'] for row in rows),
                     'mean_recall':None if all(value is None for value in recalls) else statistics.mean(recalls),
                     'median_seconds':checked['baseline_median_latency_seconds']}
        else:raise ValueError('unsupported_benchmark_kind')
        events.append(telemetry_event('workbench','benchmark.summary',summary))
    body={'schema_version':1,'events':events,'external_effects':False,'automatic_collection':False,
          'basis':'explicit_local_selection_redacted_summaries_hashes_are_not_signatures'}
    return validate_telemetry({**body,'telemetry_id':w.canonical_hash(body)})


def validate_telemetry(document):
    fields={'schema_version','events','external_effects','automatic_collection','basis','telemetry_id'}
    types={'org.aegis.maintenance.summary.v1':'urn:aegis:workbench',
           'org.aegis.archive.capture.v1':'urn:aegis:archive',
           'org.aegis.motion.summary.v1':'urn:aegis:motion',
           'org.aegis.forge.outcome.v1':'urn:aegis:forge',
           'org.aegis.benchmark.summary.v1':'urn:aegis:workbench'}
    if (set(document)!=fields or type(document['schema_version']) is not int or document['schema_version']!=1 or
            document['external_effects'] is not False or document['automatic_collection'] is not False or
            document['basis']!='explicit_local_selection_redacted_summaries_hashes_are_not_signatures' or
            document['telemetry_id']!=w.canonical_hash({k:v for k,v in document.items() if k!='telemetry_id'}) or
            not isinstance(document['events'],list) or not 1<=len(document['events'])<=33):
        raise ValueError('invalid_telemetry_document')
    limits={'org.aegis.motion.summary.v1':10,'org.aegis.forge.outcome.v1':20}
    seen={}
    for event in document['events']:
        if (not isinstance(event,dict) or set(event)!={'specversion','source','type','data','id'} or
                event['specversion']!='1.0' or not isinstance(event['type'],str) or event['type'] not in types or event['source']!=types[event['type']] or
                not isinstance(event['data'],dict) or
                event['id']!=w.canonical_hash({k:v for k,v in event.items() if k!='id'})):
            raise ValueError('invalid_telemetry_event')
        summary=event['data']
        selected=seen.setdefault(event['type'],set())
        if (not isinstance(summary.get('evidence_sha256'),str) or
                not re.fullmatch(r'[0-9a-f]{64}',summary['evidence_sha256']) or
                summary['evidence_sha256'] in selected or len(selected)>=limits.get(event['type'],1)):
            raise ValueError('invalid_telemetry_evidence')
        selected.add(summary['evidence_sha256'])
        if event['type']=='org.aegis.maintenance.summary.v1':
            names={'evidence_sha256','suite_ok','knowledge_checked','knowledge_unhealthy','knowledge_index_inconsistent',
                   'motion_checked','motion_unhealthy','forge_ledger_ok','forge_review_required'}
            if (set(summary)!=names or type(summary['suite_ok']) is not bool or
                    (summary['forge_ledger_ok'] is not None and type(summary['forge_ledger_ok']) is not bool) or
                    any(type(summary[k]) is not int or not 0<=summary[k]<=1000000 for k in
                        ('knowledge_checked','knowledge_unhealthy','knowledge_index_inconsistent','motion_checked','motion_unhealthy')) or
                    (summary['forge_review_required'] is not None and
                     (type(summary['forge_review_required']) is not int or not 0<=summary['forge_review_required']<=1000000)) or
                    summary['suite_ok']!=(summary['forge_ledger_ok'] is not None) or
                    (not summary['suite_ok'] and (summary['knowledge_checked'] or summary['motion_checked'])) or
                    (summary['forge_ledger_ok'] is True)!=(summary['forge_review_required'] is not None) or
                    summary['knowledge_unhealthy']>summary['knowledge_checked'] or
                    summary['knowledge_index_inconsistent']>summary['knowledge_checked'] or
                    summary['motion_unhealthy']>summary['motion_checked']):
                raise ValueError('invalid_maintenance_telemetry')
        elif event['type']=='org.aegis.archive.capture.v1':
            names={'evidence_sha256','complete','discovered','captured','excluded','failed','pending','unsupported'}
            if (set(summary)!=names or type(summary['complete']) is not bool or
                    any(type(summary[k]) is not int or not 0<=summary[k]<=10000 for k in names-{'evidence_sha256','complete'}) or
                    summary['discovered']!=sum(summary[k] for k in ('captured','excluded','failed','pending','unsupported')) or
                    (summary['complete'] and (not summary['discovered'] or summary['captured']!=summary['discovered']))):
                raise ValueError('invalid_archive_telemetry')
        elif event['type']=='org.aegis.forge.outcome.v1':
            if (set(summary)!={'evidence_sha256','status','execution_attempted','elapsed_seconds','postcondition'} or
                    summary['status'] not in ('succeeded','failed','timed_out','launch_failed','changed_before_execution',
                                              'running_or_interrupted','unverified_effect') or
                    summary['execution_attempted'] is not (summary['status'] in ('succeeded','failed','timed_out','launch_failed','unverified_effect')) or
                    (summary['elapsed_seconds'] is not None and not w.valid_metric(summary['elapsed_seconds'])) or
                    summary['postcondition'] not in ('matched','mismatched','unknown',None) or
                    (not summary['execution_attempted'] and
                     (summary['elapsed_seconds'] is not None or summary['postcondition'] not in (None,'unknown'))) or
                    (summary['status']=='succeeded' and summary['postcondition'] not in (None,'matched')) or
                    (summary['status']=='unverified_effect' and summary['postcondition'] not in ('unknown','mismatched'))):
                raise ValueError('invalid_forge_telemetry')
        elif event['type']=='org.aegis.motion.summary.v1':
            if (set(summary)!={'evidence_sha256','events','observations','tasks','censored_cases','global_active_seconds'} or
                    any(type(summary[k]) is not int or not 0<=summary[k]<=1000000 for k in ('events','observations','tasks','censored_cases')) or
                    not 1<=summary['events']<=10000 or summary['tasks']>1000 or
                    summary['tasks']+summary['observations']>summary['events'] or summary['censored_cases']>summary['tasks'] or
                    not w.valid_metric(summary['global_active_seconds']) or
                    (summary['global_active_seconds'] and not (summary['tasks'] and summary['observations']))):
                raise ValueError('invalid_motion_telemetry')
        else:
            if (set(summary)!={'evidence_sha256','kind','cases','mean_score','mean_recall','median_seconds'} or
                    summary['kind'] not in ('retrieval','evaluation') or type(summary['cases']) is not int or not 1<=summary['cases']<=1000 or
                    (summary['kind']=='retrieval' and (summary['cases']>100 or summary['mean_recall'] is None)) or
                    not w.valid_metric(summary['mean_score'],1) or
                    (summary['mean_recall'] is not None and not w.valid_metric(summary['mean_recall'],1)) or
                    not w.valid_metric(summary['median_seconds'])):
                raise ValueError('invalid_benchmark_telemetry')
    return document


def verified_source():
    """Use the export inventory when present, even inside an unrelated Git repository."""
    suite=w.verify()
    if not suite.get('ok'):raise ValueError('suite_integrity_failed')
    revision=(w.git('rev-parse','HEAD') if suite['mode']=='monorepo_trees' else suite['revisions'].get('workbench'))
    if not isinstance(revision,str) or not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',revision):
        raise ValueError('verified_workbench_revision_required')
    return suite,revision


def repair_proposals(telemetry_file=None, telemetry_digest=None, *, kind=None, baseline=None, baseline_digest=None,
                     candidate=None, candidate_digest=None, max_case_regressions=0, max_latency_ratio=2.0):
    """Offer one-at-a-time reviews from exact evidence, without performing a repair."""
    if (telemetry_file is None)!=(telemetry_digest is None):raise ValueError('complete_telemetry_selection_required')
    selected=(kind,baseline,baseline_digest,candidate,candidate_digest)
    if any(value is not None for value in selected) and not all(value is not None for value in selected):
        raise ValueError('complete_benchmark_selection_required')
    if telemetry_file is None and kind is None:raise ValueError('explicit_improvement_evidence_required')
    suite,revision=verified_source()
    proposals=[];evidence=[]
    def add(code,owner,action,criterion,reference):
        proposals.append({'kind':code,'owner':owner,'review_action':action,'acceptance':criterion,
                          'evidence_sha256':reference,'max_repairs':1,
                          'competing_explanations':['source_or_provider_state','measurement_or_environment_variation'],
                          'next_failure':'stop_and_reassess_evidence',
                          'rollback':'preserve_authoritative_records_and_the_last_verified_revision',
                          'execution_authorized':False})
    if telemetry_file is not None:
        telemetry=validate_telemetry(frozen_json(telemetry_file,telemetry_digest,'telemetry'))
        evidence.append({'kind':'telemetry','file_sha256':telemetry_digest,'telemetry_id':telemetry['telemetry_id']})
        for event in telemetry['events']:
            if event['type']=='org.aegis.archive.capture.v1' and not event['data']['complete']:
                add('archive_capture_review','archive','review_recorded_incomplete_capture_and_limits',
                    'reconcile_missing_resources_before_any_authorized_retry',event['data']['evidence_sha256'])
            if event['type']=='org.aegis.forge.outcome.v1' and event['data']['status']!='succeeded':
                add('forge_operation_review','forge','reconcile_recorded_effects_before_any_revised_plan',
                    'reviewed_outcomes_without_automatic_replay',event['data']['evidence_sha256'])
            if event['type']!='org.aegis.maintenance.summary.v1':continue
            item=event['data'];ref=item['evidence_sha256']
            if not item['suite_ok']:add('module_integrity','workbench','review_and_restore_a_verified_revision','clean_integrity_check',ref)
            if item['knowledge_unhealthy']:add('knowledge_health','knowledge','inspect_authoritative_health_and_verified_backup','authoritative_health_verified',ref)
            if item['knowledge_index_inconsistent']:add('knowledge_index_inconsistent','knowledge','review_authoritative_health_before_explicit_derived_rebuild','source_unchanged_and_index_consistent',ref)
            if item['motion_unhealthy']:add('motion_session_health','motion','inspect_history_and_verified_backup','session_history_verified_without_reset',ref)
            if item['forge_ledger_ok'] is False:add('forge_ledger_health','forge','review_ledger_and_verified_backup','ledger_integrity_verified_without_reset',ref)
            if item['forge_review_required']:add('forge_operation_review','forge','reconcile_recorded_effects_before_any_revised_plan','reviewed_outcomes_without_automatic_replay',ref)
    comparison=None
    if kind is not None:
        comparison=frozen_compare(kind,baseline,baseline_digest,candidate,candidate_digest,max_case_regressions,max_latency_ratio)
        evidence.append({'kind':'comparison','baseline_file_sha256':baseline_digest,'candidate_file_sha256':candidate_digest,
                         'comparison_sha256':w.canonical_hash(comparison)})
        if comparison['decision']=='hold':
            add('benchmark_regression','archive_knowledge' if kind=='retrieval' else 'workbench',
                'review_regressed_frozen_cases_and_qualified_baseline','same_frozen_cohort_meets_reviewed_quality_and_latency_budgets',
                w.canonical_hash(comparison))
    if w.verify()!=suite or (suite['mode']=='monorepo_trees' and w.git('rev-parse','HEAD')!=revision):
        raise ValueError('proposal_source_changed')
    body={'schema_version':1,'workbench_revision':revision,'module_revisions':suite['revisions'],
          'evidence':evidence,'proposals':proposals,'comparison':comparison,
          'selection':'review_one_proposal_at_a_time','execution_authorized':False,'automatic_promotion':False,
          'automatic_remediation':False,'external_effects':False,
          'basis':'local_selected_evidence_and_unverified_caller_review_not_execution_authority'}
    return {**body,'proposal_id':w.canonical_hash(body)}


def review_queue(data,paths):
    """Selected plan/workflow files only; no implicit directory scan or approval."""
    if len(paths)>20:raise ValueError('review_queue_limit')
    f=w.module_owner('forge');result=[]
    for path in paths:
        content=w.checked_file(path,limit=1024*1024);doc=json.loads(content,object_pairs_hook=f.unique_pairs)
        if 'steps' in doc:
            if doc!=f.make_workflow(doc['steps']):raise ValueError('workflow_changed')
            plans=doc['steps'];identity=doc['workflow_id']
        else:
            f.validate_plan(doc);plans=[doc];identity=doc['plan_id']
        steps=[]
        for p in plans:
            prior=f.plan_receipt(p,data)
            if prior:status=prior['status']
            else:
                try:
                    f.preflight_plan(p,data)
                    status='ready_for_review'
                except (ValueError,OSError):status='stale_or_unavailable'
            steps.append({'plan_id':p['plan_id'],'status':status,'executable':Path(p['argv'][0]).name,'input_count':len(p['inputs'])})
        result.append({'id':identity,'file_sha256':hashlib.sha256(content).hexdigest(),'steps':steps,'execution_authorized':False})
    return result


def console_actions(data,collections,*,archive_catalogues=(),session=None,queue=(),links=None,expected=None,
                    source='manual-ui',portal_search=None):
    """Share selected scopes and manual actions between the CLI and web console."""
    import uuid
    from datetime import datetime,timezone
    if collections or archive_catalogues:w.graph(data,collections,archive_catalogues,archive_query='aegis' if archive_catalogues else None,links=links,expected=expected)
    if queue:review_queue(data,queue)
    motion=w.module_owner('motion')
    if session:motion.session_path(data,session)
    def current_session():
        if session is None:raise ValueError('no_session_selected')
        path=motion.session_path(data,session)
        if not path.exists():return {'session':session,'revision':'none','document':None}
        health=motion.session_health(data,session);head=health['head']
        return {'session':session,'revision':head,'document':motion.load_session(data,session,head)}
    def manual_record(args):
        if args['kind'] not in {'task_start','task_pause','task_resume','task_complete','step'}:raise ValueError('unsupported_manual_event')
        state=current_session()
        if state['revision']!=args['expected']:raise ValueError('stale_session_revision')
        now=datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00','Z')
        doc=state['document'] or {'schema_version':motion.SCHEMA,'events':[]}
        event={key:args[key] for key in ('kind','actor','case','task','label')};event.update(id=uuid.uuid4().hex,at=now,source=source)
        doc={**doc,'events':[*doc['events'],event],'snapshot_at':now}
        return motion.record(data,session,args['expected'],doc)
    # One catalogue defines the exact argument names accepted by both interfaces.
    catalogue = {
        'actions': ((), 'workbench', 'read_only', 'none', True),
        'status': ((), 'workbench', 'read_only', 'none', True),
        'search': (('query',), 'archive / knowledge', 'read_only', 'collection or archive catalogue', bool(collections or archive_catalogues)),
        'archive-search': (('query',), 'archive', 'read_only', 'archive catalogue', bool(archive_catalogues)),
        'knowledge-search': (('query',), 'knowledge', 'read_only', 'collection', bool(collections)),
        'proposals': (('collection',), 'knowledge', 'read_only', 'collection', bool(collections)),
        'calendar-window': (('collection', 'start', 'end', 'buffer_minutes'), 'knowledge', 'read_only', 'collection', bool(collections)),
        'motion-summary': ((), 'motion', 'read_only', 'session', bool(session)),
        'grounded': (('query',), 'knowledge', 'read_only', 'collection', bool(collections)),
        'graph': ((), 'knowledge', 'read_only', 'collection', bool(collections)),
        'session': ((), 'motion', 'read_only', 'session', bool(session)),
        'record': (('expected', 'kind', 'actor', 'case', 'task', 'label'), 'motion', 'manual_observation', 'session', bool(session)),
        'queue': ((), 'forge', 'read_only', 'review plan', bool(queue)),
    }
    def action(doc):
        if not isinstance(doc,dict):raise ValueError('object_required')
        name=doc.get('action');args={k:v for k,v in doc.items() if k!='action'}
        if not isinstance(name,str) or name not in catalogue or args.keys()!=set(catalogue[name][0]):raise ValueError('unsupported_action_or_fields')
        if not w.verify()['ok']:raise ValueError('suite_integrity_failed')
        if name=='actions':
            return {'schema_version':1,'execution_enabled':False,'actions':[
                {'name':key,'fields':list(fields),'module':module,'effect':effect,'scope':scope,'scope_selected':selected}
                for key,(fields,module,effect,scope,selected) in catalogue.items()]}
        if name=='status':
            status = {'collections':list(collections),'archive_catalogues':len(archive_catalogues),
                      'session':session,'queue_files':len(queue),'modules':list(w.config()['modules']),
                      'execution_enabled':False}
            if portal_search is not None:
                status['portal_search'] = portal_search
            return status
        if name=='search':return w.selected_search(data,args['query'],collections,archive_catalogues,10)
        if name in ('archive-search', 'knowledge-search'):
            if not catalogue[name][4]:raise ValueError('scope_not_selected')
            return w.selected_search(data,args['query'],collections if name=='knowledge-search' else [],
                                     archive_catalogues if name=='archive-search' else [],10)
        if name in ('proposals', 'calendar-window'):
            collection=args['collection']
            if not isinstance(collection,str) or collection not in collections:raise ValueError('collection_not_selected')
            with w.selected_collections(data,[collection]) as selected:
                owner=selected[0][1]
                report=owner.proposals() if name=='proposals' else owner.calendar_window(args['start'],args['end'],args['buffer_minutes'])
            return {'collection':collection,'report':report,'external_effects':False}
        if name=='motion-summary':
            state=current_session()
            doc=state['document']
            report=None
            if doc is not None:
                events,_=motion.prepare(doc)
                report=motion.analyse(events,doc.get('snapshot_at'))
            return {'session':state['session'],'revision':state['revision'],'report':report,'external_effects':False}
        if name=='grounded':return grounded(data,args['query'],collections,links=links,expected=expected)
        if name=='graph':return w.graph(data,collections,links=links,expected=expected)
        if name=='session':return current_session()
        if name=='record':return manual_record(args)
        return review_queue(data,queue)
    return action


def make_server(data,collections,*,archive_catalogues=(),session=None,queue=(),links=None,expected=None,
                port=0,portal_search_url=None,portal_query_param=None):
    """Loopback interface. Fixed scopes, explicit manual event entry, no execution route."""
    local_http = w.archive_import('local_http')

    if type(port) is not int or not 0<=port<=65535:raise ValueError('invalid_port')
    portal_search = None
    if portal_query_param is not None:
        if portal_search_url is None:
            raise ValueError('portal_search_url_required')
        if (not isinstance(portal_query_param, str) or not 1 <= len(portal_query_param) <= 128
                or not portal_query_param.isprintable() or any(c.isspace() for c in portal_query_param)):
            raise ValueError('invalid_portal_query_param')
    if portal_search_url is not None:
        w.module_owner('knowledge').check_browser_source_url(portal_search_url)
        portal_search = {'url': portal_search_url, 'query_param': portal_query_param}
    action=console_actions(data,collections,archive_catalogues=archive_catalogues,session=session,
                           queue=queue,links=links,expected=expected,portal_search=portal_search)
    class Handler(local_http.LocalHandler):
        def do_GET(self):
            if not self.host_ok():return self.json_response(403,{'error':'invalid_host'})
            routes={'/':('ui/index.html','text/html; charset=utf-8'),'/app.js':('ui/app.js','text/javascript; charset=utf-8')}
            if self.path not in routes:return self.json_response(404,{'error':'not_found'})
            path,kind=routes[self.path];self.send_data(200,(ROOT/path).read_bytes(),kind)
        def do_POST(self):
            if not self.authorized():
                return self.json_response(403,{'error':'scope_or_token_refused'})
            if self.path!='/api' or self.headers.get('Content-Type')!='application/json' or self.headers.get('Transfer-Encoding'):
                return self.json_response(400,{'error':'invalid_request'})
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 1<=n<=65536:raise ValueError('request_size')
                value=json.loads(self.rfile.read(n));result=action(value);self.json_response(200,result)
            except (ValueError,KeyError,TypeError,OSError,RuntimeError) as error:
                self.json_response(400,{'error':type(error).__name__,'detail':str(error)[:160] if isinstance(error,ValueError) else 'request refused'})
    return local_http.new_server(Handler, port)
