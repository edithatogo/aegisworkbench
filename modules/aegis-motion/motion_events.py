"""Pure event validation, interval analysis and exchange for Aegis Motion."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET

SCHEMA = "aegis-motion/1"
KINDS = {"task_start", "task_pause", "task_resume", "task_complete", "handoff", "observation", "step"}
STATES = {"active", "waiting", "idle", "unknown", "focus"}
FIELDS = {"id", "at", "kind", "actor", "case", "task", "label", "source", "until", "state", "to_actor", "objects", "attributes"}
XES_TYPES = {"integer":"int", "boolean":"boolean", "string":"string", "float":"float", "time":"date"}
LIFECYCLE = {"task_start": "start", "task_pause": "suspend", "task_resume": "resume", "task_complete": "complete"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def token(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}", value):
        raise ValueError("invalid identifier")
    return value


def instant(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value):
        raise ValueError("canonical timestamps require UTC Z")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def union(intervals):
    result = []
    for start, end in sorted(intervals):
        if start >= end:
            continue
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(end, result[-1][1]))
        else:
            result.append((start, end))
    return result


def difference(intervals, excluded):
    result = union(intervals)
    for left, right in union(excluded):
        result = [(a, b) for start, end in result for a, b in
                  ((start, min(end, left)), (max(start, right), end)) if a < b]
    return result


def seconds(intervals):
    return sum((end - start).total_seconds() for start, end in union(intervals))


def declare_attributes(schema, fields):
    """Check scalar values and one bounded declaration per kind or object type."""
    if not isinstance(fields, dict) or len(fields) > 32:
        raise ValueError("invalid scalar attributes")
    for name, item in fields.items():
        if (not isinstance(name, str) or not re.fullmatch("[a-z][a-z0-9_]{0,39}", name)
                or not isinstance(item, dict) or set(item) != {"type", "value"}):
            raise ValueError("invalid attribute name or structure")
        typ, value = item["type"], item["value"]
        if not isinstance(typ, str) or typ not in XES_TYPES:
            raise ValueError("unknown scalar attribute type")
        if typ == "time":
            instant(value)
        elif not (
            (typ == "boolean" and type(value) is bool)
            or (typ == "integer" and type(value) is int and -(2**63) <= value < 2**63)
            or (typ == "float" and type(value) is float and math.isfinite(value))
            or (typ == "string" and isinstance(value, str) and len(value) <= 256
                and not re.search(r"[\x00-\x1f\ud800-\udfff\ufffe\uffff]", value))
        ):
            raise ValueError("invalid scalar attribute value")
        if schema.setdefault("detail_"+name, typ) != typ or len(schema) > 32:
            raise ValueError("conflicting or excessive scalar attributes")


def attribute_types(events):
    event_types, object_types = defaultdict(dict), defaultdict(dict)
    history, relationships = defaultdict(dict), defaultdict(dict)
    for event in events:
        if not isinstance(event.get("kind"), str):
            raise ValueError("invalid event kind")
        declare_attributes(event_types[event["kind"]], event.get("attributes", {}))
        links = event.get("objects", [])
        if not isinstance(links, list) or len(links) > 32:
            raise ValueError("objects require a bounded list")
        seen = set()
        for link in links:
            if not isinstance(link, dict) or set(link) - {"attributes", "relationships"} != {"type", "id", "qualifier"}:
                raise ValueError("object link requires type, id, qualifier")
            typ = token(link["type"])
            if ":" in typ or typ in {"case", "task", "actor"}:
                raise ValueError("object type is reserved or contains a separator")
            oid = typ + ":" + token(link["id"])
            identity = (oid, token(link["qualifier"]))
            if identity in seen:
                raise ValueError("duplicate object relationship")
            seen.add(identity)
            outgoing = relationships[oid]
            edges = link.get("relationships", [])
            if not isinstance(edges, list) or len(edges) > 32:
                raise ValueError("object relationships require a bounded list")
            declared = set()
            for edge in edges:
                if not isinstance(edge, dict) or set(edge) != {"objectId", "qualifier"}:
                    raise ValueError("object relationship requires objectId and qualifier")
                target = edge["objectId"]
                if not isinstance(target, str) or target == oid:
                    raise ValueError("invalid object relationship target")
                key = (target, token(edge["qualifier"]))
                if key in declared:
                    raise ValueError("duplicate object relationship")
                declared.add(key)
                outgoing[key] = edge
            if len(outgoing) > 32:
                raise ValueError("too many object relationships")
            fields = link.get("attributes", {})
            declare_attributes(object_types[typ], fields)
            if fields:
                when = instant(event.get("at"))
                for name, item in sorted(fields.items()):
                    row = {"name": "detail_"+name, "time": event["at"], "value": item["value"]}
                    # Coalesce identical facts across links at the same instant.
                    prior = history[oid].setdefault((when, name), row)
                    # Equivalent fractional UTC spellings agree. Preserve float signed zero.
                    compare = instant if item["type"] == "time" else repr
                    if prior is not row and compare(prior["value"]) != compare(row["value"]):
                        raise ValueError("conflicting object values at one instant")
    # Forward references are allowed. Only explicit additional objects can be targets.
    for outgoing in relationships.values():
        if any(target not in relationships for target, _ in outgoing):
            raise ValueError("unknown object relationship target")
    return event_types, object_types, history, relationships


def prepare(document):
    if not isinstance(document, dict) or document.get("schema_version") != SCHEMA or set(document) - {"schema_version", "events", "late_observations", "corrections", "provenance", "snapshot_at"}:
        raise ValueError("unsupported document contract")
    if "snapshot_at" in document:
        instant(document["snapshot_at"])
    if not isinstance(document.get("provenance", {}), dict):
        raise ValueError("provenance must be an object")
    events = document.get("events")
    late = document.get("late_observations", [])
    if not isinstance(events, list) or not events or not isinstance(late, list) or len(events)+len(late) > 10000:
        raise ValueError("require 1..10000 explicit events")
    if any(not isinstance(e, dict) for e in events+late):
        raise ValueError("events must be objects")
    base_count=len(events)
    events = [dict(e) for e in events+late]
    if any(not isinstance(e.get("id"), str) for e in events) or len({e["id"] for e in events}) != len(events):
        raise ValueError("event IDs must be unique strings")
    positions = {e["id"]: i for i, e in enumerate(events)}
    audit, corrected = [], set()
    corrections = document.get("corrections", [])
    if not isinstance(corrections, list) or len(corrections) > len(events):
        raise ValueError("invalid corrections")
    if corrections:
        # Replacing an event must not conceal a conflicting original declaration.
        attribute_types(events)
    for edit in corrections:
        if not isinstance(edit, dict) or set(edit) != {"event_id", "replacement", "reviewer", "reason"}:
            raise ValueError("correction requires target, replacement, reviewer and reason")
        target = edit["event_id"]
        token(edit["reviewer"])
        if target not in positions or target in corrected or not isinstance(edit["reason"], str) or not edit["reason"].strip() or len(edit["reason"]) > 256:
            raise ValueError("invalid or repeated correction")
        replacement = edit["replacement"]
        if replacement is not None and (not isinstance(replacement, dict) or replacement.get("id") != target):
            raise ValueError("correction must retain event identity")
        audit.append({**edit, "before": events[positions[target]]})
        events[positions[target]] = replacement
        corrected.add(target)
    tagged = [(i>=base_count,e) for i,e in enumerate(events) if e is not None]
    if not tagged:
        raise ValueError("corrections removed every event")
    previous = None
    for is_late,e in tagged:
        if set(e) - FIELDS or not {"id", "at", "kind", "actor", "case", "label", "source"}.issubset(e):
            raise ValueError("unsupported event fields")
        for name in ("id", "actor", "case", "source"):
            token(e[name])
        if not isinstance(e["label"], str) or not 1 <= len(e["label"]) <= 256 or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF or ord(c) in {0xFFFE, 0xFFFF} for c in e["label"]):
            raise ValueError("invalid event label")
        when = instant(e["at"])
        if not is_late:
            if previous is not None and when < previous:
                raise ValueError("events must be chronological; corrections cannot silently reorder")
            previous = when
        if e["kind"] not in KINDS:
            raise ValueError("unknown event kind")
        if is_late and e["kind"] != "observation":
            raise ValueError("late arrivals must be observations, not inferred lifecycle events")
        if "task" in e:
            token(e["task"])
        if e["kind"] == "observation":
            if e.get("state") not in STATES or instant(e.get("until")) <= when or "to_actor" in e:
                raise ValueError("observation requires a positive explicit interval and known state")
        elif not e.get("task") or {"state", "until"}.intersection(e):
            raise ValueError("lifecycle requires task identity, no interval fields")
        if e["kind"] == "handoff":
            token(e.get("to_actor"))
            if e["actor"] == e["to_actor"]:
                raise ValueError("handoff requires a different actor")
        elif "to_actor" in e:
            raise ValueError("recipient only belongs to handoff")
    attribute_types(e for _,e in tagged)
    return sorted((e for _,e in tagged),key=lambda e:instant(e["at"])), audit


def analyse(events, snapshot_at=None):
    cutoff = instant(snapshot_at) if snapshot_at is not None else None
    if cutoff is not None and any(instant(e.get("until", e["at"])) > cutoff for e in events):
        raise ValueError("event extends beyond explicit snapshot horizon")
    tasks, completed, handoffs, steps = {}, defaultdict(list), [], []
    for e in events:
        if e["kind"] == "observation":
            continue
        task, at, kind = e["task"], instant(e["at"]), e["kind"]
        if kind == "task_start":
            if task in tasks:
                raise ValueError("task instance already started")
            tasks[task] = dict(case=e["case"], label=e["label"], actor=e["actor"], start=at, opened=at, state="active", intervals=[])
            continue
        if task not in tasks:
            raise ValueError("lifecycle without task_start")
        t = tasks[task]
        if kind == "step":
            if (e["case"], e["actor"], t["state"]) != (t["case"], t["actor"], "active"):
                raise ValueError("procedure step requires an active task and matching context")
            steps.append(e)
            continue
        if (e["case"], e["label"], e["actor"]) != (t["case"], t["label"], t["actor"]) or t["state"] == "complete":
            raise ValueError("task context mismatch or event after completion")
        if kind == "task_resume":
            if t["state"] != "paused":
                raise ValueError("resume requires paused task")
            t.update(state="active", opened=at)
            continue
        if kind in {"task_pause", "handoff"} and t["state"] != "active":
            raise ValueError("pause/handoff requires active task")
        if t["state"] == "active":
            t["intervals"].append((t["actor"], t["opened"], at))
        if kind == "handoff":
            handoffs.append({"event_id": e["id"], "task": task, "from": e["actor"], "to": e["to_actor"]})
            t.update(actor=e["to_actor"], opened=at)
        elif kind == "task_pause":
            t["state"] = "paused"
        else:
            t.update(state="complete", end=at)
            completed[e["case"]].append((at, e["label"]))
    censored_cases = set()
    for t in tasks.values():
        if t["state"] == "complete":
            continue
        if cutoff is None:
            raise ValueError("incomplete lifecycle: closed-task profile requires completion")
        censored_cases.add(t["case"])
        if t["state"] == "active":
            t["intervals"].append((t["actor"], t["opened"], cutoff))
        t["end"] = cutoff
    for e in events:
        if e["kind"] == "observation" and e.get("task"):
            if e["task"] not in tasks or e["case"] != tasks[e["task"]]["case"]:
                raise ValueError("observation task/case reference does not resolve")
    rows, global_active = [], defaultdict(list)
    for task, t in tasks.items():
        buckets = defaultdict(list)
        waiting_ids = set()
        for actor, start, end in t["intervals"]:
            states = defaultdict(list)
            waiting_candidates = []
            for e in events:
                if e["kind"] == "observation" and e["actor"] == actor and (not e.get("task") or e["task"] == task):
                    a, b = max(start, instant(e["at"])), min(end, instant(e["until"]))
                    if a < b:
                        states[e["state"]].append((a, b))
                        if e["state"] == "waiting":
                            waiting_candidates.append((e["id"], a, b))
            waiting_ids.update(i for i, a, b in waiting_candidates if difference([(a, b)], states["unknown"] + states["idle"]))
            excluded = states["unknown"]
            for state in ("idle", "waiting", "active"):
                spans = difference(states[state], excluded)
                buckets[state].extend(spans)
                excluded = union(excluded + spans)
                if state == "active":
                    global_active[actor].extend(spans)
            classified = union(buckets["idle"] + buckets["waiting"] + buckets["active"])
            buckets["unknown"].extend(difference([(start, end)], classified))
        elapsed = (t["end"] - t["start"]).total_seconds()
        paused = elapsed - sum((b - a).total_seconds() for _, a, b in t["intervals"])
        rows.append({"task": task, "case": t["case"], "label": t["label"], "elapsed_seconds": elapsed, "paused_seconds": paused, "waiting_event_ids": sorted(waiting_ids), **{s + "_seconds": seconds(buckets[s]) for s in ("active", "waiting", "idle", "unknown")}})
        if cutoff is not None:
            rows[-1].update(status="complete" if t["state"] == "complete" else "right_censored")
            if t["state"] != "complete":
                rows[-1]["state_at_cutoff"] = t["state"]
    tied = {case for case, rows_in_case in completed.items()
            if len({at for at, _ in rows_in_case}) != len(rows_in_case)}
    variants = Counter(tuple(label for _, label in trace) for case, trace in completed.items()
                       if case not in censored_cases and case not in tied)
    hypotheses = [{"task": r["task"], "hypothesis": "Investigate recorded waiting; its cause is unestablished", "basis": "observational", "causal_proof": False, "event_ids": r["waiting_event_ids"]} for r in rows if r["waiting_seconds"] > 0]
    report = {"schema_version": SCHEMA, "event_count": len(events), "observation_count": sum(e["kind"] == "observation" for e in events), "tasks": rows, "global_active_seconds": sum(seconds(v) for v in global_active.values()), "variants": [{"activities": list(k), "cases": v} for k, v in sorted(variants.items())], "handoffs": handoffs, "hypotheses": hypotheses, "scope": "Descriptive explicit observations; focus is not task activity. Per-task overlaps are not additive; global active time is unioned per actor. No causal inference."}

    if tied:
        report["tied_completion_cases"] = sorted(tied)
        report["scope"] += " Cases with simultaneous completions are excluded from ordered variants."
    if steps:
        report["steps"] = steps
    if cutoff is not None:
        report.update(snapshot_at=snapshot_at, censored_cases=sorted(censored_cases))
        report["scope"] += " Right-censored tasks are observed only to the explicit horizon; their cases are excluded from variants. No case-completion inference."
    return report


def reference_check(events, report, reference):
    """Compare explicitly reviewed cases to one reviewed completion sequence."""
    if not isinstance(reference, dict) or set(reference) != {"schema_version", "cases", "activities"} or reference["schema_version"] != "aegis-motion-reference/1":
        raise ValueError("invalid reviewed reference")
    cases, expected = reference["cases"], reference["activities"]
    if not isinstance(cases, list) or not 1 <= len(cases) <= 1000 or any(not token(c) for c in cases) or len(set(cases)) != len(cases):
        raise ValueError("require distinct reviewed case IDs")
    if not isinstance(expected, list) or not 1 <= len(expected) <= 1000 or any(not isinstance(a, str) or not 1 <= len(a) <= 256 for a in expected):
        raise ValueError("require a reviewed activity sequence")
    completions = defaultdict(list)
    for e in events:
        if e["kind"] == "task_complete":
            completions[e["case"]].append(e)
    counts, follows, waits, rows = Counter(), Counter(), defaultdict(list), []
    variants = {}
    tasks_by_case = defaultdict(list)
    for task in report["tasks"]:
        tasks_by_case[task["case"]].append(task)
    for case in cases:
        observed = completions[case]
        times = [instant(e["at"]) for e in observed]
        row = {"case": case, "event_ids": [e["id"] for e in observed]}
        if not observed or case in report.get("censored_cases", []) or len(times) != len(set(times)):
            row.update(status="not_assessable", reason="missing, open-task or tied completion evidence")
        else:
            actual = [e["label"] for e in observed]
            row.update(status="matched" if actual == expected else "deviated", observed=actual)
            if actual != expected:
                row["first_difference"] = next((i for i, (a, b) in enumerate(zip(actual, expected)) if a != b), min(len(actual), len(expected)))
            follows.update(zip(actual, actual[1:]))
            variant = variants.setdefault(tuple(actual), {"activities":actual,"cases":0,"task_waiting_seconds":0,"task_unknown_seconds":0,"task_elapsed_seconds":0})
            variant["cases"] += 1
            for task in tasks_by_case[case]:
                waits[task["label"]].append(task)
                for measure in ("waiting_seconds", "unknown_seconds", "elapsed_seconds"):
                    variant["task_"+measure] += task[measure]
        counts[row["status"]] += 1
        rows.append(row)
    waiting = [{"activity": a, "tasks": len(ts), "waiting_seconds": sum(t["waiting_seconds"] for t in ts),
                "event_ids": sorted({i for t in ts for i in t["waiting_event_ids"]})} for a, ts in waits.items()]
    waiting.sort(key=lambda r: (-r["waiting_seconds"], r["activity"]))
    return {**{k: counts[k] for k in ("matched", "deviated", "not_assessable")}, "cases": rows,
            "expected": expected, "directly_follows": [{"from": a, "to": b, "count": n} for (a,b), n in sorted(follows.items())],
            "waiting_by_activity": waiting, "variant_observations": [variants[k] for k in sorted(variants)], "causal_proof": False,
            "competing_explanations": ["resource availability or queueing", "case complexity or observation coverage"],
            "scope": "Exact reviewed completion-sequence comparison, not Petri-net alignment; task-level waiting can overlap; no inferred case closure or cause."}


def exports(events):
    # Official published XSD has no target namespace; emit its literal shape.
    def node(parent, tag, **attrs):
        return ET.SubElement(parent, tag, attrs)
    log = ET.Element("log", {"xes.version": "2.0", "xes.features": ""})
    for name, prefix in (("Concept", "concept"), ("Time", "time"), ("Lifecycle", "lifecycle"), ("Organizational", "org")):
        node(log, "extension", name=name, prefix=prefix, uri=f"http://www.xes-standard.org/{prefix}.xesext")
    node(log, "classifier", name="Activity", keys="concept:name", scope="event")
    traces, objects, oevents = {}, {}, []
    attributes = {"activity": "string", "source": "string", "kind": "string", "state": "string", "until": "time"}
    extra, object_types, history, relationships = attribute_types(events)
    for e in events:
        if e["case"] not in traces:
            traces[e["case"]] = node(log, "trace")
            node(traces[e["case"]], "string", key="concept:name", value=e["case"])
        event = node(traces[e["case"]], "event")
        for key, value in (("concept:name", e["label"]), ("org:resource", e["actor"]), ("aegis:event_id", e["id"]), ("aegis:kind", e["kind"])):
            node(event, "string", key=key, value=value)
        node(event, "date", key="time:timestamp", value=e["at"])
        if e["kind"] in LIFECYCLE:
            node(event, "string", key="lifecycle:transition", value=LIFECYCLE[e["kind"]])
        for key in ("task", "source", "state", "to_actor"):
            if key in e:
                node(event, "string", key="concept:instance" if key == "task" else "aegis:" + key, value=e[key])
        if "until" in e:
            node(event, "date", key="aegis:until", value=e["until"])
        links = []
        for key, typ, qualifier in (("case", "case", "case"), ("task", "task", "task"), ("actor", "actor", "actor"), ("to_actor", "actor", "recipient")):
            if e.get(key):
                oid = typ + ":" + e[key]
                objects.setdefault(oid, {"id": oid, "type": typ, "attributes": [], "relationships": []})
                links.append({"objectId": oid, "qualifier": qualifier})
        if e.get("objects"):
            node(event, "string", key="aegis:objects", value=json.dumps(e["objects"], separators=(",", ":")))
            for link in e["objects"]:
                oid = link["type"] + ":" + link["id"]
                if oid not in objects:
                    objects[oid] = {"id": oid, "type": link["type"],
                                    "attributes": list(history[oid].values()),
                                    "relationships": list(relationships[oid].values())}
                links.append({"objectId": oid, "qualifier": link["qualifier"]})
        attrs = {"activity": e["label"], "source": e["source"], "kind": e["kind"]}
        attrs.update({k: e[k] for k in ("state", "until") if k in e})
        for name, item in sorted(e.get("attributes", {}).items()):
            key = "detail_" + name
            value = attrs[key] = item["value"]
            literal = str(value).lower() if item["type"] == "boolean" else str(value)
            node(event, XES_TYPES[item["type"]], key="aegis:" + key, value=literal)
        oevents.append({"id": e["id"], "type": e["kind"], "time": e["at"], "attributes": [{"name": k, "value": v} for k, v in attrs.items()], "relationships": links})
    types = []
    for kind in sorted({e["kind"] for e in events}):
        schema = {**attributes, **dict(sorted(extra[kind].items()))}
        types.append({"name":kind, "attributes":[{"name":n, "type":t} for n,t in schema.items()]})
    declarations = [{"name": typ, "attributes": [{"name": k, "type": v} for k,v in sorted(object_types[typ].items())]}
                    for typ in sorted({o["type"] for o in objects.values()})]
    ocel = {"eventTypes": types, "objectTypes": declarations, "objects": list(objects.values()), "events": oevents}
    return ocel, ET.tostring(log, encoding="utf-8", xml_declaration=True)


def activitywatch_case(bucket):
    return "aw:" + digest(str(bucket).encode())[:20]


def activitywatch(document, actor, provider_version):
    token(actor)
    token(provider_version)
    if not isinstance(document, dict):
        raise ValueError("ActivityWatch input must be a bucket object")
    buckets = document.get("buckets", {"selected-bucket": document})
    if not isinstance(buckets, dict):
        raise ValueError("ActivityWatch buckets must be an object mapping")
    events = []
    for bid, bucket in buckets.items():
        if not isinstance(bucket, dict) or not isinstance(bucket.get("events"), list):
            raise ValueError("ActivityWatch bucket requires an events array")
        typ = bucket.get("type")
        if typ not in {"currentwindow", "afkstatus"}:
            raise ValueError("only currentwindow/afkstatus ActivityWatch buckets are supported")
        case = activitywatch_case(bid)
        for index, event in enumerate(bucket.get("events", [])):
            if not isinstance(event, dict) or not isinstance(event.get("timestamp"), str):
                raise ValueError("ActivityWatch event requires an object with a timestamp string")
            if typ == "afkstatus" and not isinstance(event.get("data"), dict):
                raise ValueError("ActivityWatch AFK event requires a data object")
            at = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
            duration = event["duration"]
            if at.tzinfo is None or type(duration) not in {float, int} or not math.isfinite(duration) or not 0 < duration <= 86400:
                raise ValueError("ActivityWatch requires zoned timestamps and intervals in (0, 86400]")
            state = "focus" if typ == "currentwindow" else {"afk": "idle", "not-afk": "active"}.get(event["data"].get("status"))
            if state is None:
                raise ValueError("unknown ActivityWatch AFK state")
            label = "Application focus" if typ == "currentwindow" else "Input activity signal"
            at = at.astimezone(timezone.utc)
            events.append({"id": case + ":" + str(index), "at": at.isoformat().replace("+00:00", "Z"), "until": (at + timedelta(seconds=duration)).isoformat().replace("+00:00", "Z"), "kind": "observation", "actor": actor, "case": case, "label": label, "state": state, "source": "activitywatch"})
    return {"schema_version": SCHEMA, "events": sorted(events, key=lambda e: (instant(e["at"]), e["id"])), "provenance": {"provider": "ActivityWatch", "operator_declared_version": provider_version, "dropped_fields": ["title", "url", "app", "hostname", "file", "project"]}}
