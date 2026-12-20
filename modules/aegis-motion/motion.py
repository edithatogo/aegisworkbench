"""Bounded local task observations, interval accounting and event-log exchange."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
from fractions import Fraction
import hashlib
import http.client
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
import sys
import time
import uuid
from urllib.parse import quote, urlencode

# The CLI and Workbench both run in isolation, without the sibling on sys.path.
_event_spec = importlib.util.spec_from_file_location("aegis_motion_events", Path(__file__).with_name("motion_events.py"))
_events = importlib.util.module_from_spec(_event_spec)
_event_spec.loader.exec_module(_events)
SCHEMA, STATES, KINDS = _events.SCHEMA, _events.STATES, _events.KINDS
FIELDS, LIFECYCLE = _events.FIELDS, _events.LIFECYCLE
digest, token, instant = _events.digest, _events.token, _events.instant
union, difference, seconds = _events.union, _events.difference, _events.seconds
prepare, analyse, exports = _events.prepare, _events.analyse, _events.exports
activitywatch, reference_check = _events.activitywatch, _events.reference_check

VERSION = "0.2.0"
LIMIT = 8 * 1024 * 1024


def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2).encode() + b"\n"


def unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def read_json(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("input exceeds 8 MiB")
    def invalid(_):
        raise ValueError("non-finite JSON number")
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=invalid), digest(raw)


def private_root(root):
    root = Path(root).expanduser().absolute()
    if any(p.is_symlink() for p in (root, *root.parents)):
        raise ValueError("data root must not traverse symlinks")
    root = root.resolve()
    source = Path(__file__).resolve().parent
    app = source.parent.parent if source.parent.name == "modules" and (source.parent.parent / "suite.json").is_file() else source
    if root.is_relative_to(app) or root == app.parent:
        raise ValueError("data root must be separate from application source")
    return root


def output_dir(root, run_id):
    token(run_id)
    module_root = private_root(root) / "motion"
    if module_root.is_symlink():
        raise ValueError("motion output directory must not be a symlink")
    destination = module_root / run_id
    destination.mkdir(parents=True, exist_ok=False)
    return destination


def session_path(root, session):
    path = private_root(root) / "motion-sessions" / (token(session) + ".sqlite3")
    if any(p.is_symlink() for p in (path, path.parent)):
        raise ValueError("session path must not be linked")
    return path


def verified_snapshot(row):
    if row is None or not isinstance(row[1], str) or digest(row[1].encode()) != row[0]:
        raise ValueError("session revision missing or damaged; restore verified backup")
    return json.loads(row[1], object_pairs_hook=unique_pairs)


def record(root, session, expected, document, *, from_poll=False):
    if expected != "none" and not re.fullmatch(r"[a-f0-9]{64}", expected or ""):
        raise ValueError("require expected previous revision or none")
    if not isinstance(document, dict) or "snapshot_at" not in document:
        raise ValueError("recording requires explicit snapshot_at")
    events, _ = prepare(document)
    analyse(events, document["snapshot_at"])
    # Validate raw evidence too, even when a correction hides an invalid original.
    prepare({**document, "corrections": []})
    raw = encoded(document)
    if len(raw) > LIMIT:
        raise ValueError("canonical recording exceeds size limit")
    revision = digest(raw)
    path = session_path(root, session)
    if not path.exists() and expected != "none":
        raise ValueError("session does not exist")
    path.parent.mkdir(parents=True, exist_ok=True)
    # ponytail: full snapshots, bounded to 100 revisions; use a normalized journal only if measured growth warrants it.
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS revisions (seq INTEGER PRIMARY KEY, revision TEXT UNIQUE NOT NULL, predecessor TEXT NOT NULL, document TEXT NOT NULL)")
        last = db.execute("SELECT revision,document,seq FROM revisions ORDER BY seq DESC LIMIT 1").fetchone()
        previous = verified_snapshot(last) if last else None
        replay = db.execute("SELECT revision,document FROM revisions WHERE revision=? AND predecessor=?", (revision,expected)).fetchone()
        if replay:
            verified_snapshot(replay)
            return {"status":"recorded", "session":session, "revision":revision, "replayed":True}
        if last and revision == last[0] == expected:
            return {"status":"recorded", "session":session, "revision":revision, "replayed":True}
        if expected != (last[0] if last else "none"):
            raise ValueError("stale session revision")
        if not from_poll and any("stream" in doc.get("provenance", {}) for doc in (previous or {}, document)):
            if previous is None or any(encoded(previous.get(key)) != encoded(document.get(key))
                                       for key in ("provenance", "snapshot_at", "events", "late_observations")):
                raise ValueError("manual stream revisions may only change reviewed corrections")
        if previous is not None:
            if encoded(document["events"][:len(previous["events"])]) != encoded(previous["events"]):
                raise ValueError("original events are append-only; use reviewed corrections")
            prior_late = previous.get("late_observations", [])
            if encoded(document.get("late_observations", [])[:len(prior_late)]) != encoded(prior_late):
                raise ValueError("late observations are append-only; use reviewed corrections")
            if not {c["event_id"] for c in previous.get("corrections", [])} <= {c["event_id"] for c in document.get("corrections", [])}:
                raise ValueError("existing corrections cannot silently disappear; explicitly restore original evidence with a reviewed replacement")
            cutoff = instant(previous["snapshot_at"])
            if any(instant(event["at"]) < cutoff for event in document["events"][len(previous["events"]):]):
                raise ValueError("new event precedes prior cutoff; use late_observations for late signals")
            if instant(document["snapshot_at"]) < cutoff:
                raise ValueError("snapshot horizon cannot regress")
            if last[2] >= 100:
                raise ValueError("session revision ceiling reached; preserve this session and start a new one")
        db.execute("INSERT INTO revisions(revision,predecessor,document) VALUES (?,?,?)", (revision,expected,raw.decode()))
    return {"status":"recorded", "session":session, "revision":revision, "replayed":False}


def load_session(root, session, revision):
    if not re.fullmatch(r"[a-f0-9]{64}", revision or ""):
        raise ValueError("select an exact session revision")
    path = session_path(root, session)
    if not path.is_file():
        raise ValueError("session unavailable")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        row = db.execute("SELECT revision,document FROM revisions WHERE revision=?", (revision,)).fetchone()
    return verified_snapshot(row)


def session_health(root, session):
    path = session_path(root, session)
    if not path.is_file():
        raise ValueError("session unavailable")
    predecessor, count = "none", 0
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise ValueError("session database integrity failed; restore verified backup")
        for revision, document, parent in db.execute("SELECT revision,document,predecessor FROM revisions ORDER BY seq"):
            verified_snapshot((revision,document))
            if parent != predecessor:
                raise ValueError("session predecessor mismatch; restore verified backup")
            predecessor = revision
            count += 1
    if not 1 <= count <= 100:
        raise ValueError("invalid session revision count")
    return {"ok":True,"session":session,"head":predecessor,"revisions":count,"source_mutated":False}


def collect_activitywatch(selection, actor, provider_version, port=5600, *, allow_empty=False, include_source_events=False, previous_sources=None):
    """One explicitly selected read-only window; no watcher startup or raw-body retention."""
    if not isinstance(selection, dict) or set(selection) != {"buckets", "start", "end"}:
        raise ValueError("select buckets and explicit observation window")
    buckets = selection["buckets"]
    start, end = instant(selection["start"]), instant(selection["end"])
    if not isinstance(buckets, list) or not 1 <= len(buckets) <= 8 or any(not token(b) for b in buckets) or len(set(buckets)) != len(buckets):
        raise ValueError("select distinct bucket IDs")
    if not 0 < (end-start).total_seconds() <= 86400 or type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("observation window must be positive and at most one day")
    token(actor); token(provider_version)
    def get(path):
        # No proxy, redirect, remote host or implicit credential discovery.
        with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=5)) as connection:
            key = os.environ.get("AEGIS_ACTIVITYWATCH_TOKEN")
            connection.request("GET", path, headers={"Authorization":"Bearer "+key} if key else {})
            response = connection.getresponse()
            if response.status != 200:
                raise ValueError("selected ActivityWatch endpoint unavailable")
            raw = response.read(LIMIT+1)
            if len(raw) > LIMIT:
                raise ValueError("ActivityWatch response exceeds bound")
            return json.loads(raw, object_pairs_hook=unique_pairs)
    normalized = {"buckets": {}}
    source_events = {}
    for bucket in buckets:
        base = "/api/0/buckets/" + quote(bucket, safe="")
        meta = get(base)
        if not isinstance(meta,dict) or meta.get("type") not in {"afkstatus","currentwindow"} or meta.get("id", bucket) != bucket:
            raise ValueError("selected ActivityWatch bucket mismatch or unsupported type")
        rows = get(base+"/events?"+urlencode({"start":selection["start"], "end":selection["end"], "limit":10001}))
        if not isinstance(rows,list) or len(rows) > 10000:
            raise ValueError("ActivityWatch window exceeds event limit")
        # Require stable provider IDs; zero-duration heartbeats contribute no interval.
        seen, clipped = set(), []
        case = _events.activitywatch_case(bucket)
        for row in rows:
            if not isinstance(row,dict) or type(row.get("id")) is not int or row["id"] in seen:
                raise ValueError("ActivityWatch requires distinct integer event IDs")
            seen.add(row["id"])
            source_id = case + ":" + str(row["id"])
            old = previous_sources.get(source_id) if previous_sources is not None else None
            if type(row.get("duration")) in {float,int} and row["duration"] == 0:
                if old is not None:
                    raise ValueError("provider event changed or regressed; review source before continuing")
                continue
            item = activitywatch({"buckets":{bucket:{"type":meta["type"],"events":[row]}}},actor,provider_version)["events"][0]
            if old is not None and (old["at"] != item["at"] or old["state"] != item["state"]
                                    or instant(item["until"]) < instant(old["until"])):
                raise ValueError("provider event changed or regressed; review source before continuing")
            a,b=max(start,instant(item["at"])),min(end,instant(item["until"]))
            if a < b:
                source_events[source_id]={key:item[key] for key in ("at","until","state")}
                item.update(id=source_id+":"+digest((a.isoformat()+b.isoformat()).encode())[:16],
                            at=a.isoformat().replace("+00:00","Z"),until=b.isoformat().replace("+00:00","Z"))
                clipped.append(item)
        normalized["buckets"][bucket] = clipped
    events=sorted((e for rows in normalized["buckets"].values() for e in rows),key=lambda e:(instant(e["at"]),e["id"]))
    if (not events and not allow_empty) or len(events)>10000:
        raise ValueError("no usable observations or combined window exceeds event limit")
    provenance={"provider":"ActivityWatch","operator_declared_version":provider_version,"window_start":selection["start"],"window_end":selection["end"],"bucket_count":len(buckets),"coverage":"returned positive intervals only; not proof of complete capture"}
    if include_source_events:provenance["source_events"]=source_events
    return {"schema_version":SCHEMA,"events":events,"snapshot_at":selection["end"],"provenance":provenance}


def observe_activitywatch(root, session, expected, selection, actor, provider_version, port=5600, *,
                          poll_seconds=30, max_polls=60, lookback_seconds=60, clock=None, sleep=None):
    """Poll one explicitly selected loopback scope into revisioned snapshots.

    Source identifiers, intervals and states are retained, never raw window data.
    A changed or shrinking provider event stops for review rather than overwriting
    prior observations. No watcher or background service is started.
    """
    token(session);token(actor);token(provider_version)
    if (not isinstance(selection,dict) or set(selection)!={"buckets","start","end"}
            or not isinstance(selection['buckets'],list) or not 1<=len(selection['buckets'])<=8
            or any(not token(b) for b in selection['buckets'])
            or len(set(selection['buckets']))!=len(selection['buckets'])):
        raise ValueError("select distinct bucket IDs and explicit observation window")
    start,end=instant(selection['start']),instant(selection['end'])
    if (not 0<(end-start).total_seconds()<=86400 or type(port) is not int or not 1<=port<=65535
            or type(poll_seconds) not in (int,float) or not math.isfinite(poll_seconds) or not 0<poll_seconds<=3600
            or type(max_polls) is not int or not 1<=max_polls<=100
            or type(lookback_seconds) is not int or not 0<=lookback_seconds<=3600):
        raise ValueError("invalid bounded continuous observation parameters")
    config={"buckets":selection['buckets'],"start":selection['start'],"end":selection['end'],
            "actor":actor,"provider_version":provider_version,"port":port,"lookback_seconds":lookback_seconds}
    config_hash=digest(encoded(config))
    path=session_path(root,session)
    document=None
    if path.exists():
        if session_health(root,session)['head']!=expected:raise ValueError("stale session revision")
        document=load_session(root,session,expected)
        stream=document.get('provenance',{}).get('stream',{})
        if not isinstance(stream,dict) or stream.get('config_sha256')!=config_hash or not isinstance(stream.get('source_events'),dict):
            raise ValueError("selected stream does not match the recorded session")
        source_events=dict(stream['source_events'])
        if any(not isinstance(value,dict) or set(value)!={'at','until','state'}
               or value['state'] not in STATES for value in source_events.values()):
            raise ValueError("invalid retained source event state")
        watermark=instant(document['snapshot_at'])
    else:
        if expected!='none':raise ValueError("session does not exist")
        source_events={};watermark=start
    now=clock or (lambda:datetime.now(timezone.utc));pause=sleep or time.sleep
    successes=0;new_events=0
    for index in range(max_polls):
        observed=now()
        if not isinstance(observed,datetime) or observed.tzinfo is None:raise ValueError("clock requires a timezone-aware instant")
        horizon=min(end,observed.astimezone(timezone.utc))
        if horizon<watermark:raise ValueError("observation clock regressed")
        lower=max(start,watermark-timedelta(seconds=lookback_seconds))
        if horizon>lower:
            window={'buckets':selection['buckets'],'start':lower.isoformat().replace('+00:00','Z'),
                    'end':horizon.isoformat().replace('+00:00','Z')}
            acquired=collect_activitywatch(window,actor,provider_version,port,allow_empty=True,
                                           include_source_events=True,previous_sources=source_events)
            merged_sources={**source_events,**acquired['provenance']['source_events']}
            if len(merged_sources)>10000:raise ValueError("stream source event limit reached")
            successes+=1
            if acquired['events']:
                if document is None:
                    primary=list(acquired['events']);late=[];corrections=[]
                    additions=len(primary)
                else:
                    primary=list(document['events']);late=list(document.get('late_observations',[]))
                    corrections=list(document.get('corrections',[]))
                    known={event['id']:event for event in primary+late};additions=0
                    coverage=defaultdict(list)
                    for event in primary+late:
                        if event['source']=='activitywatch':
                            coverage[event['id'].rsplit(':',1)[0]].append((instant(event['at']),instant(event['until'])))
                    corrected_sources={entry['event_id'].rsplit(':',1)[0] for entry in corrections
                                       if entry['event_id'] in known and known[entry['event_id']]['source']=='activitywatch'}
                    for event in acquired['events']:
                        source_id=event['id'].rsplit(':',1)[0]
                        uncovered=difference([(instant(event['at']),instant(event['until']))],coverage[source_id])
                        if not uncovered:
                            continue
                        if source_id in corrected_sources:
                            raise ValueError("provider event with reviewed correction requires review")
                        for left,right in uncovered:
                            identifier=source_id+':'+digest((left.isoformat()+right.isoformat()).encode())[:16]
                            piece={**event,'id':identifier,'at':left.isoformat().replace('+00:00','Z'),
                                   'until':right.isoformat().replace('+00:00','Z')}
                            if identifier in known:
                                raise ValueError("provider interval identity collision; review source")
                            if left<instant(document['snapshot_at']) or left<instant(primary[-1]['at']):
                                late.append(piece)
                            else:primary.append(piece)
                            known[identifier]=piece;coverage[source_id].append((left,right));additions+=1
                changed=document is None or additions>0 or merged_sources!=source_events
                if changed:
                    provenance={'provider':'ActivityWatch','operator_declared_version':provider_version,
                                'coverage':'returned intervals only; missing data and watcher coverage remain unknown',
                                'stream':{'config_sha256':config_hash,'source_events':merged_sources}}
                    candidate={'schema_version':SCHEMA,'events':primary,'late_observations':late,
                               'corrections':corrections,'snapshot_at':window['end'],'provenance':provenance}
                    receipt=record(root,session,expected,candidate,from_poll=True)
                    expected=receipt['revision'];document=candidate;source_events=merged_sources;new_events+=additions
            watermark=horizon
            if horizon>=end:break
        if index+1<max_polls:pause(poll_seconds)
    return {'status':'observed' if document is not None else 'no_observations', 'session':session,
            'revision':expected if document is not None else None,'polls_succeeded':successes,'new_events':new_events,
            'coverage':'returned intervals only; no complete capture or task completion inferred'}


def task_label(value):
    if (not isinstance(value,str) or not value.strip() or len(value)>256 or
            any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF or ord(c) in {0xFFFE,0xFFFF} for c in value)):
        raise ValueError("invalid reviewed task identity or label")
    return value


def activity_map(path, expected):
    if path is None and expected is None:
        return None
    if path is None or not isinstance(expected,str) or not re.fullmatch('[0-9a-f]{64}',expected):
        raise ValueError("activity map requires an exact file and digest")
    raw=provider_bytes(path,256*1024)
    if digest(raw)!=expected:
        raise ValueError("activity map digest mismatch")
    mapping=provider_json(raw)
    if (set(mapping)!={'schema_version','source','reviewer','labels'} or
            mapping['schema_version']!='aegis-motion-activity-map/1' or
            not isinstance(mapping['labels'],dict) or not 1<=len(mapping['labels'])<=256):
        raise ValueError("invalid reviewed activity map")
    token(mapping['reviewer'])
    token(mapping['source'])
    for code,label in mapping['labels'].items():
        token(code)
        task_label(label)
    return mapping


def suggest_label(candidate, records, mapping):
    """Require uninterrupted, consistently coded active evidence from one source."""
    if candidate['unobserved_gap_seconds'] or candidate['signal_states']!=['active']:
        return None
    codes=set()
    for key in candidate['event_ids']:
        event=records[key]
        code=event.get('attributes',{}).get('activity_code',{})
        if event['source']!=mapping['source'] or code.get('type')!='string':
            return None
        codes.add(code['value'])
    return mapping['labels'].get(next(iter(codes))) if len(codes)==1 else None


def task_candidate_id(candidate):
    return 'candidate:'+digest(encoded(candidate))


def propose_task_candidates(root, session, revision, actor, *, max_gap_seconds=0, task_map=None, task_map_sha256=None):
    """Temporal episodes with optional reviewed activity-code suggestions."""
    token(actor)
    mapping=activity_map(task_map,task_map_sha256)
    if type(max_gap_seconds) is not int or not 0<=max_gap_seconds<=300:
        raise ValueError("candidate gap must be an integer from 0 to 300 seconds")
    if session_health(root,session)['head']!=revision:raise ValueError("source session changed; refresh proposals")
    document=load_session(root,session,revision)
    events,_=prepare(document)
    analyse(events,document['snapshot_at'])
    selected=[e for e in events if e['kind']=='observation' and e['actor']==actor]
    if len(selected)>3000:raise ValueError("selected observation limit for task candidates")
    records={e['id']:e for e in selected}
    blockers=union([(instant(e['at']),instant(e['until'])) for e in selected if e['state'] in {'idle','unknown','waiting'}])
    if len(blockers)>1000:raise ValueError("candidate blocker limit")
    segments=[]
    for event in selected:
        if event['state'] in {'active','focus'}:
            for a,b in difference([(instant(event['at']),instant(event['until']))],blockers):
                segments.append((a,b,event['id'],event['state']))
    groups=[]
    for a,b,identifier,state in sorted(segments):
        blocked=bool(groups and a>groups[-1]['end'] and
                     any(x<a and y>groups[-1]['end'] for x,y in blockers))
        if not groups or a>groups[-1]['end']+timedelta(seconds=max_gap_seconds) or blocked:
            groups.append({'start':a,'end':b,'intervals':[],'event_ids':set(),'states':set()})
        group=groups[-1];group['end']=max(group['end'],b)
        group['intervals'].append((a,b));group['event_ids'].add(identifier);group['states'].add(state)
    if len(groups)>1000:raise ValueError("candidate count limit")
    candidates=[]
    for group in groups:
        covered=seconds(group['intervals']);span=(group['end']-group['start']).total_seconds()
        candidate={'source_revision':revision,'actor':actor,'start':group['start'].isoformat().replace('+00:00','Z'),
                   'end':group['end'].isoformat().replace('+00:00','Z'),'event_ids':sorted(group['event_ids']),
                   'signal_states':sorted(group['states']),'covered_signal_seconds':covered,
                   'unobserved_gap_seconds':span-covered,'review_required':True,'completion_inferred':False}
        if mapping:
            candidate.update(suggested_label=suggest_label(candidate,records,mapping),
                             activity_map_sha256=task_map_sha256)
        candidate['id']=task_candidate_id(candidate)
        candidates.append(candidate)
    if session_health(root,session)['head']!=revision:raise ValueError("source session changed; refresh proposals")
    value={'schema_version':'aegis-motion-task-candidates/1','session':session,'source_revision':revision,
           'actor':actor,'snapshot_at':document['snapshot_at'],'max_gap_seconds':max_gap_seconds,
           'candidates':candidates,'abstained':not candidates,
           'basis':'temporal signals only; focus does not establish task, activity or completion'}
    if mapping:
        value.update(activity_map_sha256=task_map_sha256, map_reviewer=mapping['reviewer'],
                     basis='reviewed activity codes on uninterrupted active signals only; decisions required')
    return {**value,'proposal_sha256':digest(encoded(value))}


def review_task_candidates(root, session, revision, actor, review, *, max_gap_seconds=0, task_map=None, task_map_sha256=None):
    """Project caller-attested review; never change source events or infer completion."""
    proposal=propose_task_candidates(root,session,revision,actor,max_gap_seconds=max_gap_seconds,
                                     task_map=task_map,task_map_sha256=task_map_sha256)
    if (not isinstance(review,dict) or set(review)!={'schema_version','proposal_sha256','reviewer','decisions'}
            or review['schema_version']!='aegis-motion-task-review/1'
            or review['proposal_sha256']!=proposal['proposal_sha256']):
        raise ValueError("review proposal mismatch")
    token(review['reviewer'])
    decisions=review['decisions'];available={item['id']:item for item in proposal['candidates']}
    if not isinstance(decisions,list) or not 1<=len(decisions)<=1000:
        raise ValueError("review requires bounded decisions")
    accepted=[];rejected=[];seen=set();tasks=set()
    for decision in decisions:
        if not isinstance(decision,dict):raise ValueError("invalid candidate review")
        identifier=decision.get('candidate_id');action=decision.get('decision');reason=decision.get('reason')
        if (not isinstance(identifier,str) or identifier not in available or identifier in seen
                or action not in ('accept','reject') or not isinstance(reason,str) or not reason.strip() or len(reason)>256
                or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in reason)):
            raise ValueError("invalid or repeated candidate review")
        seen.add(identifier)
        if action=='reject':
            if set(decision)!={'candidate_id','decision','reason'}:raise ValueError("invalid rejected candidate review")
            rejected.append({'candidate_id':identifier,'reason':reason});continue
        if set(decision)!={'candidate_id','decision','case','task','label','reason'}:
            raise ValueError("accepted candidate requires reviewed case, task and label")
        case,task=token(decision['case']),token(decision['task'])
        label=task_label(decision['label'])
        if task in tasks:
            raise ValueError("invalid reviewed task identity or label")
        tasks.add(task);candidate=available[identifier]
        accepted.append({'candidate_id':identifier,'case':case,'task':task,'label':label,'reason':reason,
                         **{k:candidate[k] for k in ('actor','start','end','event_ids','signal_states',
                                                     'covered_signal_seconds','unobserved_gap_seconds')},
                         'completion':'not_assessed'})
        if task_map is not None:
            accepted[-1].update(suggested_label=candidate['suggested_label'],activity_map_sha256=task_map_sha256)
    if session_health(root,session)['head']!=revision:raise ValueError("source session changed; refresh proposals")
    return {'schema_version':'aegis-motion-reviewed-tasks/1','session':session,'source_revision':revision,
            'proposal_sha256':proposal['proposal_sha256'],'review_sha256':digest(encoded(review)),
            'reviewer':review['reviewer'],'accepted':accepted,'rejected':rejected,
            'pending':sorted(set(available)-seen),'source_mutated':False,'completion_inferred':False,
            'basis':'caller-attested review; identity and task completion not independently verified'}


def evaluate_task_labels(root,session,revision,actor,*,reference,reference_sha256,task_map,task_map_sha256,
                         max_gap_seconds=0,baseline_map=None,baseline_map_sha256=None):
    """Score suggestions against a complete review of the unlabelled proposal."""
    if not all((revision,reference,reference_sha256,task_map,task_map_sha256)):
        raise ValueError("evaluation requires revision, review and activity map with both digests")
    raw=provider_bytes(reference,LIMIT)
    if digest(raw)!=reference_sha256:
        raise ValueError("task reference digest mismatch")
    selected=(root,session,revision,actor)
    reviewed=review_task_candidates(*selected,provider_json(raw),max_gap_seconds=max_gap_seconds)
    if reviewed['pending']:
        raise ValueError("evaluation requires a decision for every candidate")
    expected={row['candidate_id']:row['label'] for row in reviewed['accepted']}
    expected.update({row['candidate_id']:None for row in reviewed['rejected']})

    def score(path,sha):
        mapped=propose_task_candidates(*selected,max_gap_seconds=max_gap_seconds,
                                       task_map=path,task_map_sha256=sha)
        if reviewed['reviewer'].casefold()==mapped['map_reviewer'].casefold():
            raise ValueError("use distinct reviewer identifiers for labels and activity map")
        # Map keys change proposal IDs. Match by the original unlabelled episode.
        outcomes={}
        for row in mapped['candidates']:
            plain={k:v for k,v in row.items() if k not in ('id','activity_map_sha256','suggested_label')}
            key=task_candidate_id(plain)
            if key not in expected or key in outcomes:
                raise ValueError("evaluation candidate mismatch")
            label=expected[key]
            suggestion=row['suggested_label']
            if label is None:
                outcomes[key]='silent_on_rejected' if suggestion is None else 'suggested_on_rejected'
            elif suggestion is None:
                outcomes[key]='abstained'
            else:
                outcomes[key]='matched' if suggestion==label else 'mismatched'
        if outcomes.keys()!=expected.keys():
            raise ValueError("evaluation candidate mismatch")
        return mapped['proposal_sha256'],outcomes

    mapped_sha,current=score(task_map,task_map_sha256)
    counts=Counter(current.values())
    result={'schema_version':'aegis-motion-task-label-evaluation/1','source_revision':revision,
            'proposal_sha256':reviewed['proposal_sha256'],'mapped_proposal_sha256':mapped_sha,
            'reference_sha256':reference_sha256,'activity_map_sha256':task_map_sha256,
            'accepted':len(reviewed['accepted']),'rejected':len(reviewed['rejected']),
            'matched':counts['matched'],'mismatched':counts['mismatched'],'abstained':counts['abstained'],
            'suggestions_on_rejected':counts['suggested_on_rejected'],
            'independence_verified':False,'completion_inferred':False,'source_mutated':False}
    if baseline_map is not None or baseline_map_sha256 is not None:
        baseline_sha,previous=score(baseline_map,baseline_map_sha256)
        transitions=defaultdict(Counter)
        losses=0
        for key,old in previous.items():
            new=current[key]
            transitions[old][new]+=1
            if old!=new and (old=='matched' or new in ('mismatched','suggested_on_rejected')):
                losses+=1
        result['baseline_comparison']={'activity_map_sha256':baseline_map_sha256,
            'mapped_proposal_sha256':baseline_sha,'transitions':dict(transitions),'regressed_candidates':losses}
    return result


def trusted_executable(executable, expected_hash):
    path = Path(executable)
    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
            or not isinstance(expected_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", expected_hash)):
        raise ValueError("supply an absolute trusted executable and its SHA256")
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected_hash:
            raise ValueError("executable SHA256 mismatch")
    return path


def provider_bytes(path, limit):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError('provider_input_not_regular')
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError('provider_input_size_invalid')
    return raw


def provider_json(raw):
    def invalid(_):
        raise ValueError('non-finite provider JSON number')
    value = json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=invalid)
    if not isinstance(value, dict):
        raise ValueError('provider_JSON_object_required')
    return value


def provider_run(arguments, raw=None):
    # ponytail: explicitly trusted local executable; post-completion stdout bound,
    # no OS sandbox, child-tree/resource confinement or race-resistant binary pin.
    result = subprocess.run(arguments, input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            timeout=30, check=False)
    if result.returncode or len(result.stdout) > LIMIT:
        raise ValueError('provider_failed_or_exceeded_output_bound')
    return result.stdout


def ocel_counts(log):
    """Receiving identity/count checks, not full OCEL semantic validation."""
    if not isinstance(log, dict):
        raise ValueError('invalid_ocel_container')
    counts = {}
    for kind, schema_key in [('event', 'eventTypes'), ('object', 'objectTypes')]:
        rows, types = log.get(kind+'s'), log.get(schema_key)
        if not isinstance(rows, list) or not isinstance(types, list):
            raise ValueError('invalid_ocel_container')
        declared = [row.get('name') for row in types if isinstance(row, dict)]
        if len(declared) != len(types) or any(not isinstance(t, str) or not t for t in declared) or len(set(declared)) != len(declared):
            raise ValueError('invalid_ocel_types')
        seen = set()
        counter = Counter()
        for row in rows:
            if (not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id']
                    or row['id'] in seen or row.get('type') not in declared):
                raise ValueError('invalid_ocel_identity_or_type')
            seen.add(row['id']); counter[row['type']] += 1
        # Mailweft declares optional unused object types. Preserve them as zeros.
        counts[kind+'_type_counts'] = {t:counter[t] for t in declared}
    return counts


def mailweft(executable, expected_hash, raw, envelope):
    executable = trusted_executable(executable, expected_hash)
    source = provider_bytes(raw, 16 * 1024 * 1024)
    metadata = provider_bytes(envelope, 64 * 1024)
    selected = provider_json(metadata)
    if (selected.get('schema_version') != '1.0.0' or selected.get('fidelity') != 'raw_rfc5322'
            or selected.get('source_sha256') != digest(source) or type(selected.get('byte_length')) is not int
            or selected['byte_length'] != len(source)):
        raise ValueError('mailweft_source_envelope_mismatch')
    # Use a private snapshot of exactly the checked bytes, rather than letting a
    # changing source path silently alter the selected evidence during conversion.
    with tempfile.TemporaryDirectory(prefix='aegis-mailweft-') as directory:
        eml, manifest = Path(directory)/'source.eml', Path(directory)/'envelope.json'
        eml.write_bytes(source); manifest.write_bytes(metadata)
        output = provider_json(provider_run([str(executable), 'convert-evidence', str(eml), str(manifest)]))
    conversion, receipt = output.get('conversion'), output.get('receipt')
    if not isinstance(conversion, dict) or not isinstance(receipt, dict):
        raise ValueError('mailweft_conversion_receipt_required')
    log = conversion.get('log')
    ocel_counts(log)
    fields = ('schema_version','source_sha256','byte_length','fidelity','coverage_claim')
    def timestamp(value):
        if not isinstance(value, str): raise ValueError('invalid_mailweft_timestamp')
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if dt.tzinfo is None: raise ValueError('invalid_mailweft_timestamp')
        return dt
    if (any(receipt.get(k) != selected.get(k) for k in fields)
            or type(receipt.get('byte_length')) is not int
            or timestamp(receipt.get('observed_at')) != timestamp(selected.get('observed_at'))
            or receipt.get('assurance') != 'bytes_matched_metadata_caller_asserted'
            or receipt.get('parser_version') != 'mail-parser/1.0.1'
            or not isinstance(receipt.get('converter_version'), str) or not receipt['converter_version']
            or receipt.get('coverage_claim') not in ('unknown','partial','complete_supplied_selection')
            or conversion.get('schema_version') != '1.3.0'
            or conversion.get('source_sha256') != digest(source)):
        raise ValueError('mailweft_receipt_selection_mismatch')
    for key in ('metadata_sha256','producer_sha256','rights_ref_sha256','scope_ref_sha256'):
        if not isinstance(receipt.get(key), str) or not re.fullmatch('[a-f0-9]{64}', receipt[key]):
            raise ValueError('mailweft_receipt_digest_invalid')
    # Exact identity contract from Mailweft's pinned source.rs/lib.rs; do not
    # attempt to reproduce Rust's typed metadata/producer serialization here.
    for key in ('source_id','rights_ref','scope_ref'):
        if not isinstance(selected.get(key), str) or not selected[key].strip():
            raise ValueError('mailweft_selection_reference_required')
    def identity(namespace, value):
        return digest(('mailweft/v1/'+namespace+'\0'+value).encode())
    expected_ids = {
        'source_copy_id':'copy_'+identity('source-copy',selected['source_id']+'\0'+digest(source)),
        'message_candidate_id':'msg_'+identity('message-bytes',digest(source)),
        'rights_ref_sha256':identity('source-rights-ref',selected['rights_ref']),
        'scope_ref_sha256':identity('source-scope-ref',selected['scope_ref']),
    }
    if any(receipt.get(k) != value for k,value in expected_ids.items()):
        raise ValueError('mailweft_receipt_selection_identity_mismatch')
    for key, prefix in [('source_copy_id','copy_'),('message_candidate_id','msg_'),('observation_event_id','event_')]:
        identifier = receipt.get(key)
        if not isinstance(identifier, str) or not re.fullmatch(prefix+'[a-f0-9]{64}', identifier):
            raise ValueError('mailweft_receipt_identity_invalid')
        if key != 'observation_event_id' and (conversion.get(key) != identifier or not any(o['id']==identifier for o in log['objects'])):
            raise ValueError('mailweft_receipt_object_mismatch')
    observed = next((e for e in log['events'] if e['id']==receipt['observation_event_id']), None)
    if (observed is None or timestamp(observed.get('time')) != timestamp(receipt['observed_at'])
            or not isinstance(observed.get('relationships'), list)
            or not {receipt['source_copy_id'],receipt['message_candidate_id']}.issubset(
                {r.get('objectId') for r in observed['relationships'] if isinstance(r, dict)})):
        raise ValueError('mailweft_receipt_event_mismatch')
    return {'provider':'mailweft','executable_sha256':expected_hash,'input_sha256':digest(source),
            'envelope_sha256':digest(metadata),'result':output,
            'qualification':'byte_and_receipt_link_consistency_only; no source_or_platform_attestation'}


LOG_FORMATS = ("xes", "xes.gz", "ocel.json", "ocel.xml", "ocel.sqlite")


def check_log_container(raw, fmt):
    """Check the output container here. Rust4PM owns the semantic comparison."""
    import gzip
    import io
    from xml.etree import ElementTree
    import zlib

    try:
        if fmt == 'ocel.json':
            ocel_counts(provider_json(raw))
            return
        if fmt == 'ocel.sqlite':
            if raw.startswith(b'SQLite format 3\x00'):
                with closing(sqlite3.connect(':memory:')) as db:
                    db.deserialize(raw)
                    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
                    if {'event', 'object', 'event_object', 'object_object'} <= tables:
                        return
        else:
            if fmt == 'xes.gz':
                with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                    raw = stream.read(LIMIT+1)
            if len(raw) <= LIMIT:
                root = ElementTree.fromstring(raw)
                sections = {child.tag.rsplit('}', 1)[-1] for child in root}
                ocel = {'object-types', 'event-types', 'events', 'objects'}
                xes = {'trace', 'global', 'extension', 'classifier', 'string', 'date', 'int',
                       'float', 'boolean', 'id', 'container', 'list'}
                matches = sections == ocel if fmt == 'ocel.xml' else sections <= xes
                if root.tag.rsplit('}', 1)[-1] == 'log' and matches:
                    return
    except (ValueError, ElementTree.ParseError, LookupError, sqlite3.Error, EOFError, OSError, zlib.error):
        pass
    raise ValueError('unexpected Rust4PM output container')


def rust4pm_roundtrip(source, source_hash, src, dst, executable, executable_hash):
    if src not in LOG_FORMATS or dst not in LOG_FORMATS or not executable or not executable_hash or not source_hash:
        raise ValueError('roundtrip requires both formats, --input-sha256, --executable and --sha256')
    if src.startswith('ocel.') != dst.startswith('ocel.'):
        raise ValueError('convert within either XES or OCEL')
    raw = provider_bytes(source, LIMIT)
    if digest(raw) != source_hash:
        raise ValueError('input SHA256 mismatch')
    binary = trusted_executable(executable, executable_hash)
    operation = 'roundtrip-ocel' if src.startswith('ocel.') else 'roundtrip-xes'
    output = provider_run([str(binary), operation, src.removeprefix('ocel.'), dst.removeprefix('ocel.')], raw)
    check_log_container(output, dst)
    name = 'events.' + dst
    receipt = {'schema_version': 'aegis-motion-roundtrip/1', 'provider': 'rust4pm',
               'executable_sha256': executable_hash, 'input_format': src, 'output_format': dst,
               'input_sha256': source_hash, 'output_sha256': digest(output), 'output_file': name}
    return {name: output, 'roundtrip.json': encoded(receipt)}


def rust4pm_stats(executable, expected_hash, source):
    executable = trusted_executable(executable, expected_hash)
    raw = provider_bytes(source, LIMIT)
    expected = ocel_counts(provider_json(raw))
    # r4pm CLI prints help/status to stdout; request its native JSON output file.
    # Pinned source: bindings/mod.rs::ocel_type_stats and r4pm/src/main.rs.
    with tempfile.TemporaryDirectory(prefix='aegis-rust4pm-') as directory:
        input_path, output_path = Path(directory)/'input.json', Path(directory)/'stats.json'
        input_path.write_bytes(raw)
        provider_run([str(executable), 'ocel_type_stats', '--ocel', str(input_path), str(output_path)])
        output = provider_json(provider_bytes(output_path, LIMIT))
    if (set(output) != set(expected) or any(not isinstance(value, dict) or any(type(n) is not int for n in value.values()) for value in output.values())
            or any(set(output[k])-set(expected[k]) or any(output[k].get(t, 0) != n for t,n in expected[k].items()) for k in expected)):
        raise ValueError('rust4pm_type_count_mismatch')
    return {'provider':'rust4pm','executable_sha256':expected_hash,'input_sha256':digest(raw),
            'result':output,'qualification':'type_count_conservation_only; no mining_or_native_attestation'}


def petri_reference(model):
    """Validate the supported bounded, ordinary Petri-net JSON profile."""
    if not isinstance(model, dict) or set(model) != {'places','transitions','arcs','initial_marking','final_markings'}:
        raise ValueError('invalid_petri_net')
    places, transitions, arcs = model['places'], model['transitions'], model['arcs']
    if (not isinstance(places, dict) or not 1 <= len(places) <= 500 or
            not isinstance(transitions, dict) or not 1 <= len(transitions) <= 500 or
            set(places) & set(transitions) or not isinstance(arcs, list) or len(arcs) > 2000):
        raise ValueError('invalid_petri_net')
    for identifier, row in list(places.items()) + list(transitions.items()):
        try:
            valid_id = isinstance(identifier, str) and str(uuid.UUID(identifier)) == identifier
        except ValueError:
            valid_id = False
        if not valid_id or not isinstance(row, dict) or row.get('id') != identifier:
            raise ValueError('invalid_petri_node')
        if identifier in places:
            if set(row) != {'id'}: raise ValueError('invalid_petri_place')
        else:
            label = row.get('label')
            if (set(row) != {'id','label'} or (label is not None and
                    (not isinstance(label,str) or not 1 <= len(label) <= 256 or
                     any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in label)))):
                raise ValueError('invalid_petri_transition')
    incoming, outgoing, seen = defaultdict(dict), defaultdict(dict), set()
    for arc in arcs:
        if not isinstance(arc,dict) or set(arc) != {'from_to','weight'}:
            raise ValueError('invalid_petri_arc')
        edge, weight = arc['from_to'], arc['weight']
        if (not isinstance(edge,dict) or set(edge) != {'type','nodes'} or
                not isinstance(edge['nodes'],list) or len(edge['nodes']) != 2 or
                type(weight) is not int or not 1 <= weight <= 255):
            raise ValueError('invalid_petri_arc')
        source, target = edge['nodes']
        if not isinstance(source,str) or not isinstance(target,str) or (source,target) in seen:
            raise ValueError('invalid_petri_arc')
        seen.add((source,target))
        if edge['type'] == 'PlaceTransition' and source in places and target in transitions:
            incoming[target][source] = weight
        elif edge['type'] == 'TransitionPlace' and source in transitions and target in places:
            outgoing[source][target] = weight
        else:
            raise ValueError('invalid_petri_arc')
    def marking(value):
        if (not isinstance(value,dict) or set(value)-set(places) or
                any(type(n) is not int or not 0 <= n <= 255 for n in value.values())):
            raise ValueError('invalid_petri_marking')
        return {p:n for p,n in value.items() if n}
    initial = marking(model['initial_marking'])
    finals = model['final_markings']
    if not isinstance(finals,list) or not 1 <= len(finals) <= 100:
        raise ValueError('invalid_petri_final_markings')
    return transitions, incoming, outgoing, initial, [marking(row) for row in finals]


def check_alignment(result, activities, reference):
    """Independently replay returned moves; this does not prove global optimality."""
    transitions, incoming, outgoing, initial, finals = reference
    if (not isinstance(result,dict) or set(result) != {'moves','cost','states_visited'} or
            type(result['cost']) is not int or result['cost'] < 0 or
            type(result['states_visited']) is not int or not 1 <= result['states_visited'] <= 100000 or
            not isinstance(result['moves'],list) or len(result['moves']) > 10000):
        raise ValueError('invalid_alignment_result')
    marking, position, cost = dict(initial), 0, 0
    for move in result['moves']:
        if not isinstance(move,dict) or len(move) != 1: raise ValueError('invalid_alignment_move')
        kind, details = next(iter(move.items()))
        if not isinstance(details,dict): raise ValueError('invalid_alignment_move')
        if kind in {'SyncMove','LogMove'}:
            if (details.get('trace_event_index') != position or type(details.get('trace_event_index')) is not int
                    or position >= len(activities)):
                raise ValueError('invalid_alignment_trace_order')
        if kind == 'LogMove' and set(details) == {'trace_event_index'}:
            position += 1; cost += 1; continue
        if kind not in {'SyncMove','ModelMove'} or set(details) != ({'transition','trace_event_index'} if kind == 'SyncMove' else {'transition'}):
            raise ValueError('invalid_alignment_move')
        transition = details['transition']
        if not isinstance(transition,str) or transition not in transitions:
            raise ValueError('invalid_alignment_transition')
        label = transitions[transition]['label']
        if kind == 'SyncMove':
            if label is None or label != activities[position]: raise ValueError('invalid_alignment_activity')
            position += 1
        elif label is not None:
            cost += 1
        for place, n in incoming[transition].items():
            if marking.get(place,0) < n: raise ValueError('invalid_alignment_firing')
        for place, n in incoming[transition].items(): marking[place] -= n
        for place, n in outgoing[transition].items(): marking[place] = marking.get(place,0) + n
        if any(n > 255 for n in marking.values()): raise ValueError('invalid_alignment_marking')
    marking = {p:n for p,n in marking.items() if n}
    if position != len(activities) or marking not in finals or cost != result['cost']:
        raise ValueError('invalid_alignment_completion_or_cost')
    return marking


def rust4pm_conformance(root, session, revision, reference_path, reference_hash, executable, executable_hash):
    """Align selected reviewed completions; keep labels in stdin, not process arguments."""
    if session_health(root,session)['head'] != revision: raise ValueError('stale session revision')
    document = load_session(root,session,revision)
    events,_ = prepare(document)
    report = analyse(events,document.get('snapshot_at'))
    raw = provider_bytes(reference_path,LIMIT)
    if not re.fullmatch(r'[a-f0-9]{64}',reference_hash or '') or digest(raw) != reference_hash:
        raise ValueError('reference SHA256 mismatch')
    reference = provider_json(raw)
    if (set(reference) != {'schema_version','reviewer','cases','model'} or
            reference['schema_version'] != 'aegis-motion-petri-reference/1'):
        raise ValueError('invalid reviewed Petri-net reference')
    reviewer = token(reference['reviewer'])
    cases = reference['cases']
    if (not isinstance(cases,list) or not 1 <= len(cases) <= 100 or
            any(not token(c) for c in cases) or len(set(cases)) != len(cases)):
        raise ValueError('require distinct reviewed case IDs')
    net = petri_reference(reference['model'])
    transitions, _, _, _, finals = net
    coverage = {'aligned_cases':0, 'not_assessable_cases':len(cases), 'zero_cost_cases':0,
                'log_moves':0, 'final_marking_matches':[0] * len(finals),
                'transitions':{t:{'synchronous':0,'model_only':0} for t in transitions}}
    completions = defaultdict(list)
    for event in events:
        if event['kind'] == 'task_complete': completions[event['case']].append(event)
    rows, selected = [], []
    for case in cases:
        observed = completions[case]
        times = [instant(e['at']) for e in observed]
        row = {'case':case,'event_ids':[e['id'] for e in observed]}
        if not observed or case in report.get('censored_cases',[]) or len(times) != len(set(times)):
            row.update(status='not_assessable',reason='missing, open-task or tied completion evidence')
        else:
            activities = [e['label'] for e in observed]
            selected.append({'case':case,'activities':activities})
            row['observed'] = activities
        rows.append(row)
    if sum(len(row['activities']) for row in selected) > 1000:
        raise ValueError('selected traces exceed alignment bound')
    binary = trusted_executable(executable,executable_hash)
    if selected:
        request = encoded({'model':reference['model'],'traces':selected})
        if len(request) > LIMIT: raise ValueError('alignment request exceeds bound')
        response = provider_json(provider_run([str(binary),'align'], request))
        if set(response) != {'cases','max_states'} or response['max_states'] != 100000 or not isinstance(response['cases'],list):
            raise ValueError('invalid_alignment_response')
        received = {}
        for item in response['cases']:
            if (not isinstance(item,dict) or set(item) != {'case','result','error'} or
                    not isinstance(item['case'],str) or item['case'] in received):
                raise ValueError('invalid_alignment_response')
            received[item['case']] = item
        if set(received) != {row['case'] for row in selected}:
            raise ValueError('alignment_case_mismatch')
        for row in rows:
            if row['case'] not in received: continue
            item = received[row['case']]
            if item['result'] is None and isinstance(item['error'],str) and 1 <= len(item['error']) <= 1000:
                row.update(status='not_assessable',reason='provider could not align selected trace',
                           provider_error_sha256=digest(item['error'].encode()))
            elif item['error'] is None:
                path = item['result']
                marking = check_alignment(path,row['observed'],net)
                row.update(status='aligned',alignment=path)
                coverage['aligned_cases'] += 1
                coverage['not_assessable_cases'] -= 1
                if path['cost'] == 0:
                    coverage['zero_cost_cases'] += 1
                for i, final in enumerate(finals):
                    if marking == final:
                        coverage['final_marking_matches'][i] += 1
                for move in path['moves']:
                    kind, details = next(iter(move.items()))
                    if kind == 'LogMove':
                        coverage['log_moves'] += 1
                    else:
                        key = 'synchronous' if kind == 'SyncMove' else 'model_only'
                        coverage['transitions'][details['transition']][key] += 1
            else:
                raise ValueError('invalid_alignment_response')
    if session_health(root,session)['head'] != revision: raise ValueError('session changed during alignment')
    return {'schema_version':'aegis-motion-conformance/1','session':session,'source_revision':revision,
            'reference_sha256':reference_hash,'reviewer':reviewer,'provider':'Rust4PM',
            'executable_sha256':executable_hash,'cases':rows,'model_coverage':coverage,'causal_proof':False,
            'scope':'Caller-attested model and case selection; standard alignment costs; independently replayed moves do not prove optimality, model validity, process closure or causation.'}


def exact_quantity(value):
    """Read Dapane's bounded nonnegative exact quantity without pricing it."""
    if isinstance(value,str) and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',value) and len(value) <= 97:
        return Fraction(value)
    if isinstance(value,dict) and set(value) == {'numerator','denominator'}:
        numerator, denominator = value['numerator'], value['denominator']
        if (isinstance(numerator,str) and isinstance(denominator,str) and
                re.fullmatch(r'[0-9]{1,96}',numerator) and re.fullmatch(r'[0-9]{1,96}',denominator) and int(denominator) > 0):
            return Fraction(int(numerator),int(denominator))
    raise ValueError('invalid explicit exact quantity')


def same_dapane_source(requested, received):
    # Dapane emits null for absent optional fields.
    defaults = {'locator':None,'content_digest':None}
    return (isinstance(requested,dict) and isinstance(received,dict) and
            defaults | requested == defaults | received)


def dapane_evaluate(root, session, revision, bundle_path, bundle_hash, executable, executable_hash):
    """Price explicitly supplied usage; never derive quantities from observations."""
    if session_health(root,session)['head'] != revision: raise ValueError('stale session revision')
    document = load_session(root,session,revision)
    events,_ = prepare(document)
    report = analyse(events,document.get('snapshot_at'))
    raw = provider_bytes(bundle_path,4*1024*1024)
    if not re.fullmatch(r'[a-f0-9]{64}',bundle_hash or '') or digest(raw) != bundle_hash:
        raise ValueError('costing bundle SHA256 mismatch')
    bundle = provider_json(raw)
    if (set(bundle) != {'schema_version','session','source_revision','reviewer','request','bindings'} or
            bundle['schema_version'] != 'aegis-motion-dapane-bundle/1' or
            bundle['session'] != session or bundle['source_revision'] != revision):
        raise ValueError('costing bundle does not bind selected session revision')
    reviewer = token(bundle['reviewer'])
    request, bindings = bundle['request'], bundle['bindings']
    if not isinstance(request,dict) or request.get('schema_version') != '0.1' or not isinstance(bindings,list):
        raise ValueError('require Dapane 0.1 request and evidence bindings')
    usage, quotes = request.get('usage'), request.get('quotes')
    if (not isinstance(usage,list) or not 1 <= len(usage) <= 1000 or
            not isinstance(quotes,list) or not 1 <= len(quotes) <= 1000 or len(bindings) != len(usage)):
        raise ValueError('require bounded explicit usage and quotation lines')
    lines = {}
    for line in usage:
        if not isinstance(line,dict) or not isinstance(line.get('id'),str) or not line['id'] or line['id'] in lines:
            raise ValueError('invalid usage line identity')
        exact_quantity(line.get('quantity'))
        if not isinstance(line.get('unit'),str) or not line['unit']:
            raise ValueError('usage requires explicit units')
        lines[line['id']] = line
    tasks = {row['task']:row for row in report['tasks']}
    by_id = {event['id']:event for event in events}
    selected, uses = {}, {}
    for binding in bindings:
        if not isinstance(binding,dict) or set(binding) != {'usage_id','task','event_ids','basis'}:
            raise ValueError('invalid usage evidence binding')
        identifier, task, ids, basis = binding['usage_id'], binding['task'], binding['event_ids'], binding['basis']
        if (not isinstance(identifier,str) or identifier not in lines or identifier in selected or
                not isinstance(task,str) or task not in tasks or not isinstance(ids,list) or not 1 <= len(ids) <= 1000 or
                any(not isinstance(i,str) or i not in by_id or by_id[i].get('task') != task for i in ids) or
                len(set(ids)) != len(ids) or not isinstance(basis,str) or not basis.strip() or len(basis) > 256 or
                any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in basis)):
            raise ValueError('usage binding does not resolve to selected task evidence')
        use_id = lines[identifier].get('use_id')
        if not isinstance(use_id,str) or not use_id: raise ValueError('usage requires explicit use identity')
        evidence = (task,tuple(sorted(ids)))
        if use_id in uses and uses[use_id] != evidence:
            raise ValueError('same use identity has inconsistent source evidence')
        uses[use_id] = evidence
        selected[identifier] = {**binding,'case':tasks[task]['case'],
            'task_status':tasks[task].get('status','complete')}
    quote_ids = [quote.get('id') for quote in quotes if isinstance(quote,dict)]
    if len(quote_ids) != len(quotes) or any(not isinstance(q,str) or not q for q in quote_ids) or len(set(quote_ids)) != len(quote_ids):
        raise ValueError('invalid quotation identity')
    if any(not isinstance(quote.get('components'),list) or not quote['components']
           or any(not isinstance(c,str) or not c.strip() for c in quote['components']) for quote in quotes):
        raise ValueError('require explicit quotation components')
    quote_map = {quote['id']:quote for quote in quotes}
    for line in usage:
        if not isinstance(line.get('quote_id'),str) or line['quote_id'] not in quote_map:
            raise ValueError('usage references an unknown quotation')
    binary = trusted_executable(executable,executable_hash)
    request_bytes = encoded(request)
    if len(request_bytes) > 4*1024*1024: raise ValueError('Dapane request exceeds bound')
    result = subprocess.run([str(binary),'evaluate','-'],input=request_bytes,stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL,timeout=30,check=False)
    if result.returncode or len(result.stdout) > LIMIT:
        raise ValueError('provider_failed_or_exceeded_output_bound')
    response = provider_json(result.stdout)
    if (set(response) != {'schema_version','run_id','status','engine_version','method_version','input_digest',
                           'output_digest','policy','lines','quote_snapshots','context','totals','allocations','object_totals'} or
            response.get('status') != 'complete' or response.get('schema_version') != '0.1' or
            response.get('engine_version') != '0.1.0' or response.get('method_version') != 'dapane-exact-v0.1.0' or
            response.get('run_id') != request.get('run_id') or response.get('policy') != request.get('policy') or
            not isinstance(response.get('context'),dict) or not isinstance(response.get('totals'),dict) or
            set(response['totals']) != {'exact','rounded','rounding_adjustment','directly_attributed','allocated','unattributed'} or
            not isinstance(response.get('allocations'),list) or not isinstance(response.get('object_totals'),list) or
            not re.fullmatch(r'sha256:[a-f0-9]{64}',str(response.get('input_digest',''))) or
            not re.fullmatch(r'sha256:[a-f0-9]{64}',str(response.get('output_digest','')))):
        raise ValueError('invalid Dapane response identity')
    canonical = json.dumps({k:v for k,v in response.items() if k != 'output_digest'},
                           ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    if response['output_digest'] != 'sha256:'+digest(b'dapane:output:0.1\n'+canonical):
        raise ValueError('Dapane output digest mismatch')
    received = response.get('lines')
    if not isinstance(received,list) or len(received) != len(lines): raise ValueError('Dapane usage identity mismatch')
    seen = set()
    for line in received:
        if not isinstance(line,dict) or line.get('id') not in lines or line['id'] in seen:
            raise ValueError('Dapane usage identity mismatch')
        original = lines[line['id']]; seen.add(line['id'])
        if (any(line.get(k) != original.get(k) for k in ('use_id','kind','target','unit','quote_id','service_date')) or
                exact_quantity(line.get('quantity')) != exact_quantity(original['quantity']) or
                not same_dapane_source(original.get('source'),line.get('source')) or
                not isinstance(line.get('object_ids',[]),list) or not isinstance(original.get('object_ids',[]),list) or
                sorted(line.get('object_ids',[])) != sorted(original.get('object_ids',[])) or
                not isinstance(line.get('components'),list) or
                sorted(line['components']) != sorted(quote_map[original['quote_id']]['components']) or
                any(line.get(k) != original.get(k) for k in ('event_id','process_id','activity_id','attribution_object_id'))):
            raise ValueError('Dapane usage content mismatch')
    snapshots = response.get('quote_snapshots')
    if not isinstance(snapshots,list) or len(snapshots) != len(quotes): raise ValueError('Dapane quotation mismatch')
    seen = set()
    for quote in snapshots:
        if not isinstance(quote,dict) or quote.get('id') not in quote_map or quote['id'] in seen:
            raise ValueError('Dapane quotation mismatch')
        seen.add(quote['id']); original = quote_map[quote['id']]
        for key,value in original.items():
            if key == 'source':
                if not same_dapane_source(value,quote.get(key)):
                    raise ValueError('Dapane quotation source mismatch')
            elif key == 'components':
                if not isinstance(value,list) or sorted(quote.get(key,[])) != sorted(value): raise ValueError('Dapane quotation mismatch')
            elif quote.get(key) != value:
                raise ValueError('Dapane quotation mismatch')
    if session_health(root,session)['head'] != revision: raise ValueError('session changed during costing')
    return {'schema_version':'aegis-motion-costing/1','session':session,'source_revision':revision,
            'reviewer':reviewer,'bundle_sha256':bundle_hash,'request_sha256':digest(request_bytes),
            'executable_sha256':executable_hash,'bindings':[selected[line['id']] for line in usage],
            'result':response,'coverage':'caller-supplied usage only; completeness unknown',
            'scope':'Quantities, prices and attribution are caller-attested; no quantity, rate, completion or cause inferred from Motion observations. Provider output digest is checked, not independent valuation proof.'}


def fifo_tape(rows):
    return ''.join('%d\t%d\t%d\t%d\n' % tuple(row) for row in rows).encode('ascii')


def kairos_fifo(events, queue):
    """Translate reviewed starts to the two-station Kairos track111_queueing tape."""
    if not isinstance(queue,dict) or set(queue) != {e['id'] for e in events}:
        raise ValueError('require queue parameters for exactly the selected events')
    origin = min((e['at'] for e in events), key=instant)
    start = instant(origin)
    rows, last = [], {}
    for event in events:
        params = queue[event['id']]
        if (event['kind'] != 'task_start' or not isinstance(params,dict) or
                set(params) != {'station','service_seconds','patience_seconds'} or
                any(type(n) is not int for n in params.values())):
            raise ValueError('FIFO requires task starts and explicit integer parameters')
        station, service, patience = params['station'], params['service_seconds'], params['patience_seconds']
        tick, fraction = divmod(instant(event['at']) - start, timedelta(seconds=1))
        if (station not in (0,1) or not 0 < service < 2**32 or not 0 < patience < 2**32 or
                fraction or not last.get(station,0) <= tick < 2**32):
            raise ValueError('invalid station, duration, arrival precision or station order')
        rows.append([station,tick,service,patience])
        last[station] = tick
    if len(last) != 2:
        raise ValueError('both FIFO stations require arrivals')
    return {'model':'track111_queueing','origin':origin,
            'columns':['station','arrival_seconds','service_seconds','patience_seconds'],
            'rows':rows,'tape_sha256':digest(fifo_tape(rows))}


def kairos_handoff(root, session, revision, selection_path, selection_hash):
    """Prepare a reviewed source/scenario manifest; do not run or calibrate a model."""
    if session_health(root,session)['head'] != revision: raise ValueError('stale session revision')
    document = load_session(root,session,revision)
    events,_ = prepare(document)
    report = analyse(events,document.get('snapshot_at'))
    raw = provider_bytes(selection_path,LIMIT)
    if not re.fullmatch(r'[a-f0-9]{64}',selection_hash or '') or digest(raw) != selection_hash:
        raise ValueError('simulation selection SHA256 mismatch')
    selection = provider_json(raw)
    fifo = selection.get('schema_version') == 'aegis-motion-kairos-fifo-selection/1'
    files = () if fifo else ('scenario','seed_manifest')
    required = {'schema_version','session','source_revision','reviewer','event_ids','assumptions',*files}
    if fifo:
        required.add('queue')
    if (set(selection) != required or
            (not fifo and selection['schema_version'] != 'aegis-motion-kairos-selection/1') or
            selection['session'] != session or selection['source_revision'] != revision):
        raise ValueError('simulation selection does not bind selected session revision')
    reviewer = token(selection['reviewer'])
    ids, assumptions = selection['event_ids'], selection['assumptions']
    by_id = {event['id']:event for event in events}
    if (not isinstance(ids,list) or not 1 <= len(ids) <= 1000 or
            any(not isinstance(i,str) or i not in by_id for i in ids) or len(set(ids)) != len(ids)):
        raise ValueError('select distinct effective source event IDs')
    if (not isinstance(assumptions,list) or not 1 <= len(assumptions) <= 100 or
            any(not isinstance(a,str) or not a.strip() or len(a) > 500 or
                any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in a) for a in assumptions)):
        raise ValueError('provide explicit model assumptions')
    selected = [by_id[identifier] for identifier in ids]
    artifacts = {'fifo':kairos_fifo(selected,selection['queue'])} if fifo else {}
    for key in files:
        item = selection[key]
        if (not isinstance(item,dict) or set(item) != {'path','sha256'} or
                not isinstance(item['path'],str) or not Path(item['path']).is_absolute() or
                not isinstance(item['sha256'],str) or not re.fullmatch(r'[a-f0-9]{64}',item['sha256'])):
            raise ValueError('scenario and seed require absolute paths and SHA256s')
        artifact = provider_bytes(item['path'],LIMIT)
        if digest(artifact) != item['sha256']: raise ValueError('scenario or seed SHA256 mismatch')
        artifacts[key] = dict(item)
    selected_tasks = {e.get('task') for e in selected if e.get('task')}
    statuses = [{'task':row['task'],'case':row['case'],'status':row.get('status','complete')}
                for row in report['tasks'] if row['task'] in selected_tasks]
    if session_health(root,session)['head'] != revision: raise ValueError('session changed during handoff')
    schema = 'aegis-motion-kairos-fifo-handoff/1' if fifo else 'aegis-motion-kairos-handoff/1'
    return {'schema_version':schema,'session':session,'source_revision':revision,
            'selection_sha256':selection_hash,'reviewer':reviewer,'snapshot_at':document.get('snapshot_at'),
            'source_events':selected,'task_statuses':statuses,**artifacts,'assumptions':assumptions,
            'simulated_results':None,'model_executed':False,'source_mutated':False,
            'scope':'Caller-selected evidence and assumptions only; no automatic calibration, scenario validation, simulation, intervention effect or causal claim. Use Forge for any reviewed external execution.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("command", choices=["analyse", "record", "analyse-session", "health-session", "import-activitywatch", "collect-activitywatch", "observe-activitywatch", "propose-tasks", "review-tasks", "evaluate-task-labels", "mailweft", "rust4pm-stats", "rust4pm-conformance", "rust4pm-roundtrip", "dapane-evaluate", "kairos-handoff"])
    parser.add_argument("input")
    parser.add_argument("--data-root", default=os.environ.get("AEGIS_DATA_ROOT", str(Path.home() / ".aegis-workbench")))
    parser.add_argument("--run-id", default=uuid.uuid4().hex)
    parser.add_argument("--actor", default="local-user")
    parser.add_argument("--provider-version")
    parser.add_argument("--executable")
    parser.add_argument("--sha256")
    parser.add_argument("--input-sha256", help="SHA256 of the selected event log for rust4pm-roundtrip")
    parser.add_argument("--from-format", choices=LOG_FORMATS)
    parser.add_argument("--to-format", choices=LOG_FORMATS)
    parser.add_argument("--envelope")
    parser.add_argument("--session")
    parser.add_argument("--expect-revision")
    parser.add_argument("--reference")
    parser.add_argument("--reference-sha256")
    parser.add_argument("--port", type=int, default=5600)
    parser.add_argument("--poll-seconds", type=float, default=30)
    parser.add_argument("--max-polls", type=int, default=60)
    parser.add_argument("--lookback-seconds", type=int, default=60)
    parser.add_argument("--max-gap-seconds", type=int, default=0)
    parser.add_argument("--task-map")
    parser.add_argument("--task-map-sha256")
    parser.add_argument("--baseline-map")
    parser.add_argument("--baseline-map-sha256")
    args = parser.parse_args(argv)
    try:
        if args.command != "rust4pm-roundtrip" and any(arg is not None for arg in (args.input_sha256, args.from_format, args.to_format)):
            raise ValueError("log formats and input hash only apply to rust4pm-roundtrip")
        if (args.baseline_map is not None or args.baseline_map_sha256 is not None) and args.command!="evaluate-task-labels":
            raise ValueError("baseline maps only apply to task label evaluation")
        if (args.task_map is not None or args.task_map_sha256 is not None) and args.command not in ("propose-tasks","review-tasks","evaluate-task-labels"):
            raise ValueError("activity maps only apply to task proposals, review and evaluation")
        if args.command == "health-session":
            print(json.dumps(session_health(args.data_root,args.input)))
            return 0
        if args.command == "propose-tasks":
            if not args.expect_revision:raise ValueError("task candidates require the expected current revision")
            print(json.dumps(propose_task_candidates(args.data_root,args.input,args.expect_revision,args.actor,
                    max_gap_seconds=args.max_gap_seconds,task_map=args.task_map,task_map_sha256=args.task_map_sha256)))
            return 0
        if args.command == "evaluate-task-labels":
            print(json.dumps(evaluate_task_labels(args.data_root,args.input,args.expect_revision,args.actor,
                    max_gap_seconds=args.max_gap_seconds,reference=args.reference,reference_sha256=args.reference_sha256,
                    baseline_map=args.baseline_map,baseline_map_sha256=args.baseline_map_sha256,
                    task_map=args.task_map,task_map_sha256=args.task_map_sha256)))
            return 0
        if args.command == "review-tasks":
            if not args.session or not args.expect_revision:raise ValueError("review requires session and expected current revision")
            review,_=read_json(args.input)
            print(json.dumps(review_task_candidates(args.data_root,args.session,args.expect_revision,args.actor,review,
                    max_gap_seconds=args.max_gap_seconds,task_map=args.task_map,task_map_sha256=args.task_map_sha256)))
            return 0
        if args.command == "record":
            if not args.session:
                raise ValueError("record requires --session")
            document, _ = read_json(args.input)
            print(json.dumps(record(args.data_root,args.session,args.expect_revision,document)))
            return 0
        if args.command == "observe-activitywatch":
            if not all((args.session,args.expect_revision,args.provider_version)):
                raise ValueError("continuous observation requires session, expected revision and provider version")
            selection,_=read_json(args.input)
            print(json.dumps(observe_activitywatch(args.data_root,args.session,args.expect_revision,selection,
                args.actor,args.provider_version,args.port,poll_seconds=args.poll_seconds,max_polls=args.max_polls,
                lookback_seconds=args.lookback_seconds)))
            return 0
        if args.command == "mailweft":
            if not all((args.executable, args.sha256, args.envelope)):
                raise ValueError("Mailweft requires --executable --sha256 --envelope")
            files = {"mailweft.json": encoded(mailweft(args.executable, args.sha256, args.input, args.envelope))}
        elif args.command == "kairos-handoff":
            if not all((args.expect_revision,args.reference,args.reference_sha256)):
                raise ValueError("simulation handoff requires revision and reviewed selection SHA256")
            handoff = kairos_handoff(args.data_root,args.input,args.expect_revision,args.reference,args.reference_sha256)
            files = {"kairos-handoff.json": encoded(handoff)}
            if 'fifo' in handoff:
                files['queue.tsv'] = fifo_tape(handoff['fifo']['rows'])
        elif args.command == "dapane-evaluate":
            if not all((args.expect_revision,args.reference,args.reference_sha256,args.executable,args.sha256)):
                raise ValueError("costing requires revision, reviewed bundle and both SHA256s")
            files = {"costing.json": encoded(dapane_evaluate(args.data_root,args.input,args.expect_revision,
                args.reference,args.reference_sha256,args.executable,args.sha256))}
        elif args.command == "rust4pm-conformance":
            if not all((args.expect_revision,args.reference,args.reference_sha256,args.executable,args.sha256)):
                raise ValueError("conformance requires revision, reviewed reference and both SHA256s")
            files = {"conformance.json": encoded(rust4pm_conformance(args.data_root,args.input,args.expect_revision,
                args.reference,args.reference_sha256,args.executable,args.sha256))}
        elif args.command == "rust4pm-roundtrip":
            files = rust4pm_roundtrip(args.input, args.input_sha256, args.from_format, args.to_format,
                                      args.executable, args.sha256)
        elif args.command == "rust4pm-stats":
            if not all((args.executable, args.sha256)):
                raise ValueError("Rust4PM requires --executable --sha256")
            files = {"rust4pm-stats.json": encoded(rust4pm_stats(args.executable, args.sha256, args.input))}
        else:
            if args.command == "analyse-session":
                document = load_session(args.data_root,args.input,args.expect_revision)
                source_hash = args.expect_revision
            else:
                document, source_hash = read_json(args.input)
            if args.command in {"import-activitywatch", "collect-activitywatch"}:
                if not args.provider_version:
                    raise ValueError("ActivityWatch requires operator-declared --provider-version")
                document = (collect_activitywatch(document,args.actor,args.provider_version,args.port) if args.command == "collect-activitywatch" else activitywatch(document,args.actor,args.provider_version))
                if args.command == "collect-activitywatch":
                    source_hash = digest(encoded(document))
            events, corrections = prepare(document)
            report = analyse(events, document.get("snapshot_at"))
            if document.get("late_observations"):
                report["late_observation_count"] = len(document["late_observations"])
            if args.reference:
                reference, reference_hash = read_json(args.reference)
                report["reference_check"] = {**reference_check(events,report,reference),"reference_sha256":reference_hash}
            if args.command == "analyse-session":
                report["recording"] = {"session":args.input,"revision":args.expect_revision}
            ocel, xes = exports(events)
            report.update(source_sha256=source_hash, corrections=corrections, provenance=document.get("provenance", {}))
            effective = {"schema_version": SCHEMA, "events": events}
            if "snapshot_at" in document:
                effective["snapshot_at"] = document["snapshot_at"]
            files = {"report.json": encoded(report), "events.json": encoded(effective), "events.ocel.json": encoded(ocel), "events.xes": xes}
        destination = output_dir(args.data_root, args.run_id)
        for name, content in files.items():
            with (destination / name).open("xb") as stream:
                stream.write(content)
        print(json.dumps({"status": "complete", "directory": str(destination), "sha256": {n: digest(v) for n, v in files.items()}}))
        return 0
    except KeyboardInterrupt:
        print(json.dumps({"status":"interrupted","message":"Inspect health-session and its head before resuming."}),file=sys.stderr)
        return 130
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError, sqlite3.Error, http.client.HTTPException) as error:
        print(json.dumps({"status": "error", "error": type(error).__name__, "message": str(error) if isinstance(error, ValueError) else "input, output or optional provider unavailable"}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
