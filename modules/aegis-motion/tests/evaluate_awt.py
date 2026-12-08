"""Evaluate signal-episode boundaries against a public author's own AWT labels.

Only relative times are passed to Motion. App names, titles, labels and cases are
never included in generated observations or output; source data stays outside Git.
"""
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import motion

DATA_SHA256='1bd8b749766db363ff5638e345efda99cafb0faaebd22c4fafdcb65b67171d12'
REVISION='b7331f57bda976cc76b6b71396c2a7002317b7e6'


def match_boundaries(predicted,gold,tolerance=60):
    """One-to-one chronological matching within the stated tolerance."""
    a,b=sorted(predicted),sorted(gold);i=j=matched=0
    while i<len(a) and j<len(b):
        if a[i]<b[j]-tolerance:i+=1
        elif b[j]<a[i]-tolerance:j+=1
        else:matched+=1;i+=1;j+=1
    return matched


def evaluate(path):
    with Path(path).open('rb') as f:raw=f.read(4*1024*1024+1)
    if len(raw)>4*1024*1024 or hashlib.sha256(raw).hexdigest()!=DATA_SHA256:
        raise ValueError('public_awt_dataset_digest_mismatch')
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')),delimiter=';')
    if reader.fieldnames!=['App','Title','Begin','End','Activity','Case']:
        raise ValueError('public_awt_schema_changed')
    days=defaultdict(list);zero=0;cross=0;negative=0;previous=None
    for index,row in enumerate(reader):
        try:
            start=datetime.strptime(row['Begin'],'%d-%m-%Y %H:%M')
            end=datetime.strptime(row['End'],'%d-%m-%Y %H:%M')
        except (ValueError,KeyError):raise ValueError('public_awt_timestamp_invalid') from None
        if previous is not None and start<previous:raise ValueError('public_awt_order_changed')
        previous=start
        if end<start:negative+=1;continue
        if end.date()!=start.date():cross+=1;continue
        if end==start:zero+=1
        # Labels remain in memory solely as the external comparison, not model input.
        days[start.date()].append({'index':index,'start':start,'end':end,
                                   'gold':(row['Activity'],row['Case'])})
    eligible=sorted(day for day,rows in days.items() if any(r['end']>r['start'] for r in rows))
    if len(eligible)<5:raise ValueError('public_awt_holdout_unavailable')
    holdout=eligible[-5:]
    totals={'days':0,'source_rows':0,'positive_duration_rows':0,'zero_duration_rows':0,
            'ambiguous_same_minute_gold_changes':0,'gold_boundaries':0,'proposed_boundaries':0,'matched_boundaries':0}
    synthetic_base=datetime(2000,1,1,tzinfo=timezone.utc)
    with tempfile.TemporaryDirectory(prefix='aegis-awt-eval-') as tmp:
        root=Path(tmp).resolve()
        for day_number,day in enumerate(holdout):
            rows=days[day];midnight=datetime.combine(day,datetime.min.time());events=[];gold=set()
            for previous,current in zip(rows,rows[1:]):
                if previous['gold']!=current['gold']:
                    if previous['start']==current['start']:
                        totals['ambiguous_same_minute_gold_changes']+=1
                    else:gold.add((current['start']-midnight).total_seconds())
            for row in rows:
                if row['end']==row['start']:continue
                a=synthetic_base+(row['start']-midnight);b=synthetic_base+(row['end']-midnight)
                stamp=lambda value:value.isoformat().replace('+00:00','Z')
                events.append({'id':'e'+str(row['index']),'at':stamp(a),'until':stamp(b),'kind':'observation',
                               'actor':'subject','case':'selected','label':'Application focus','state':'focus','source':'public-benchmark'})
            events.sort(key=lambda row:(motion.instant(row['at']),row['id']))
            document={'schema_version':motion.SCHEMA,'events':events,'snapshot_at':stamp(synthetic_base+timedelta(days=1))}
            session='day'+str(day_number);revision=motion.record(root,session,'none',document)['revision']
            output=motion.propose_task_candidates(root,session,revision,'subject',max_gap_seconds=0)
            candidates=output['candidates']
            predicted=[(motion.instant(row['start'])-synthetic_base).total_seconds() for row in candidates[1:]]
            totals['days']+=1;totals['source_rows']+=len(rows);totals['positive_duration_rows']+=len(events)
            totals['zero_duration_rows']+=sum(r['end']==r['start'] for r in rows)
            totals['gold_boundaries']+=len(gold);totals['proposed_boundaries']+=len(predicted)
            totals['matched_boundaries']+=match_boundaries(predicted,gold)
    matched=totals['matched_boundaries']
    return {'schema_version':1,'source':{'url':'https://github.com/project-pivot/labelled-awt-data',
            'revision':REVISION,'sha256':DATA_SHA256,'repository_licence':'GPL-3.0'},
            'selection':{'source_rows':sum(map(len,days.values())),'zero_duration_rows':zero,'cross_day_rows_excluded':cross,
                         'negative_duration_rows_excluded':negative,'eligible_days':len(eligible),'holdout_last_days':len(holdout),
                         'input':'positive-duration focus intervals only; no app, title, activity or case labels',
                         'time':'relative within each local source day, rebased to a synthetic UTC day; not an actual UTC claim',
                         'rule':'default zero-gap temporal grouping; no model fitting','match_tolerance_seconds':60},
            'counts':totals,'precision':matched/totals['proposed_boundaries'] if totals['proposed_boundaries'] else None,
            'recall':matched/totals['gold_boundaries'] if totals['gold_boundaries'] else None,
            'limitations':['one participant, author self-labelled; no independent annotator agreement',
             'minute precision creates zero-duration observations and ambiguous same-minute changes',
             'label changes describe the source annotation, not verified task completion',
             'focus indicates a selected window only, not work, productivity or semantic task identity',
             'boundary matching is an exploratory proxy and not task classification accuracy']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    output=args.output.absolute()
    motion.private_root(output.parent)
    if output.exists() or output.is_symlink():raise ValueError('new_output_required')
    result=evaluate(args.dataset)
    with output.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({'output':str(output),'sha256':motion.digest(output.read_bytes()),'counts':result['counts'],
                      'precision':result['precision'],'recall':result['recall']}))


if __name__=='__main__':main()
