#!/usr/bin/env python3
"""Standard-user tool preparation and explicit, reviewable command execution."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import time
import zipfile


MANIFEST = Path(__file__).with_name("providers.json")
PLAN_FIELDS = {"schema_version", "workspace", "workspace_identity", "argv",
               "executable_sha256", "inputs", "timeout_seconds"}
MAX_FILE = 512 * 1024 * 1024
MAX_RECOVERY_DEPTH = 4
RECEIPT_STATUSES = {"succeeded", "failed", "timed_out", "launch_failed",
                    "changed_before_execution", "running_or_interrupted", "unverified_effect"}

_effect_spec = importlib.util.spec_from_file_location("aegis_forge_file_effects", Path(__file__).with_name("file_effects.py"))
file_effects = importlib.util.module_from_spec(_effect_spec)
_effect_spec.loader.exec_module(file_effects)


class ForgeError(ValueError):
    """An explicit refusal, never permission to weaken the host policy."""


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ForgeError("duplicate_json_key")
        result[key] = value
    return result


def read_json(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ForgeError("json_too_large")
    return json.loads(raw, object_pairs_hook=unique_pairs)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def file_hash(path):
    if not path.is_file() or path.stat().st_size > MAX_FILE:
        raise ForgeError("file_missing_or_too_large")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def workspace_path(value):
    path = Path(value).resolve(strict=True)
    if not path.is_dir():
        raise ForgeError("workspace_not_directory")
    return path


def workspace_identity(path):
    info = path.stat()
    return digest({"path": str(path), "device": info.st_dev, "inode": info.st_ino})


def input_hashes(workspace, names):
    if len(names) > 1000 or len(set(names)) != len(names):
        raise ForgeError("invalid_input_inventory")
    result = {}
    for name in sorted(names):
        relative = Path(name)
        if not isinstance(name, str) or relative.is_absolute() or ".." in relative.parts:
            raise ForgeError("input_outside_workspace")
        path = workspace
        for part in relative.parts:
            path = path / part
            if path.is_symlink():
                raise ForgeError("symlink_input")
        if not path.resolve(strict=True).is_relative_to(workspace):
            raise ForgeError("input_outside_workspace")
        result[name] = file_hash(path)
    return result


def executable_path(value):
    candidate = shutil.which(value)
    if candidate is None:
        raise ForgeError("executable_unavailable")
    path = Path(candidate).resolve(strict=True)
    if os.name == "nt" and path.suffix.lower() in {".cmd", ".bat"}:
        raise ForgeError("native_executable_required")
    return path


def new_destination(workspace, value):
    destination = Path(value).absolute()
    if (destination.exists() or destination.is_symlink() or destination.parent.resolve(strict=True) != destination.parent
            or destination.resolve().is_relative_to(workspace)):
        raise ForgeError("choose_new_destination_outside_workspace")
    return destination


def make_plan(workspace, argv, inputs=(), timeout=120, *, destination_absent=None):
    workspace = workspace_path(workspace)
    if not argv or not all(isinstance(x, str) and x and "\0" not in x for x in argv):
        raise ForgeError("invalid_argv")
    if type(timeout) is not int or not 1 <= timeout <= 3600:
        raise ForgeError("invalid_timeout")
    executable = executable_path(argv[0])
    body = {"schema_version": 1, "workspace": str(workspace),
            "workspace_identity": workspace_identity(workspace),
            "argv": [str(executable), *argv[1:]],
            "executable_sha256": file_hash(executable),
            "inputs": input_hashes(workspace, inputs), "timeout_seconds": timeout}
    if destination_absent is not None:
        body.update(schema_version=2, destination_absent=str(new_destination(workspace, destination_absent)))
    return {**body, "plan_id": digest(body)}


def make_effect_plan(workspace, argv, destination, expected_after, inputs=(), timeout=120, *, ledger_root=None):
    """Bind a reviewed command to one explicit local-file state transition."""
    workspace = workspace_path(workspace)
    path = file_effects.target_path(destination, workspace)
    parent, before = file_effects.snapshot(path)
    after = file_effects.desired(expected_after)
    file_effects.transition(before, after)
    command = make_plan(workspace, argv, inputs, timeout)
    body = {**{k:v for k,v in command.items() if k != 'plan_id'}, 'schema_version':3,
            'destination':{'kind':'local_file','path':str(path),'parent':parent,'before':before,'after':after},
            'lineage':None}
    if ledger_root is not None:
        body['ledger_path'] = str(ledger_path(ledger_root))
    return {**body,'plan_id':digest(body)}


def validate_plan(plan, expected=None, _depth=0):
    """Validate immutable review identity without consulting mutable workspace state."""
    if _depth > MAX_RECOVERY_DEPTH:
        raise ForgeError('recovery_chain_limit')
    if not isinstance(plan, dict) or type(plan.get("schema_version")) is not int or plan["schema_version"] not in (1, 2, 3):
        raise ForgeError("unsupported_plan_schema")
    fields = PLAN_FIELDS | ({"destination_absent"} if plan["schema_version"] == 2 else
                            {"destination", "lineage"} if plan["schema_version"] == 3 else set())
    if plan['schema_version']==3 and 'ledger_path' in plan:
        if not isinstance(plan['ledger_path'], str) or not Path(plan['ledger_path']).is_absolute():
            raise ForgeError('invalid_ledger_binding')
        fields.add('ledger_path')
    if set(plan) != fields | {"plan_id"}:
        raise ForgeError("invalid_plan")
    body = {key: plan[key] for key in fields}
    if plan["plan_id"] != digest(body) or (expected is not None and expected != plan["plan_id"]):
        raise ForgeError("plan_changed")
    if not isinstance(plan["inputs"], dict):
        raise ForgeError("invalid_inputs")
    if plan["schema_version"] == 3:
        target=plan['destination']
        if (not isinstance(target,dict) or set(target)!={'kind','path','parent','before','after'} or
                target['kind']!='local_file' or not isinstance(target['path'],str) or
                not Path(target['path']).is_absolute() or not isinstance(target['parent'],dict) or
                set(target['parent'])!={'device','inode'} or
                any(type(n) is not int or n < 0 for n in target['parent'].values()) or
                not file_effects.valid_snapshot(target['before']) or not file_effects.valid_desired(target['after'])):
            raise ForgeError('invalid_file_destination')
        file_effects.transition(target['before'],target['after'])
        if plan['lineage'] is not None:
            validate_recovery_lineage(plan, _depth)


def validate_bindings(plan):
    """Require live bindings only for a dry run or a previously unattempted operation."""
    validate_plan(plan)
    actual = make_plan(plan["workspace"], plan["argv"], list(plan["inputs"]), plan["timeout_seconds"],
                       destination_absent=plan.get("destination_absent"))
    if plan['schema_version']==3:
        if any(actual[key] != plan[key] for key in PLAN_FIELDS if key != 'schema_version'):
            raise ForgeError("workspace_executable_or_input_changed")
        workspace=workspace_path(plan['workspace'])
        path=file_effects.target_path(plan['destination']['path'],workspace)
        parent,current=file_effects.snapshot(path)
        if parent!=plan['destination']['parent'] or current!=plan['destination']['before']:
            raise ForgeError('destination_precondition_changed')
        return workspace
    if actual != plan:
        raise ForgeError("workspace_executable_or_input_changed")
    return workspace_path(plan["workspace"])


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def ledger_path(data_root=None):
    root = Path(data_root or os.environ.get("AEGIS_DATA_ROOT", Path.home() / ".aegis-workbench")).expanduser().absolute()
    path = root / "forge" / "operations.sqlite"
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ForgeError("linked_ledger_path")
    return path


def guard_ledger_file(path, data_root):
    ledger = file_effects.path_key(ledger_path(data_root).resolve())
    key = file_effects.path_key(path)
    if Path(ledger).is_relative_to(key) or key in {ledger+suffix for suffix in ('-journal', '-wal', '-shm')}:
        raise ForgeError('ledger_file_reserved')


def write_review(path, document, data_root):
    output = path.resolve()
    guard_ledger_file(output, data_root)
    targets = {document.get('destination_path_sha256')}
    for plan in document.get('steps', [document]):
        if 'destination' in plan:
            targets.add(file_effects.path_digest(plan['destination']['path']))
    if file_effects.path_digest(output) in targets:
        raise ForgeError('review_output_is_effect_destination')
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(document, indent=2)+"\n")


def checked_receipt(plan_id, raw):
    if not isinstance(plan_id, str) or not re.fullmatch(r"[0-9a-f]{64}", plan_id):
        raise ForgeError("invalid_receipt_id")
    receipt = json.loads(raw, object_pairs_hook=unique_pairs)
    required = {"plan_id", "status", "execution_attempted", "returncode"}
    timing = {"started_at", "finished_at", "elapsed_seconds"}
    if (not isinstance(receipt, dict) or not required <= receipt.keys()
            or receipt.keys() - required - timing - {"reserved_at", "destination"}
            or receipt["plan_id"] != plan_id or receipt["status"] not in RECEIPT_STATUSES
            or type(receipt["execution_attempted"]) is not bool):
        raise ForgeError("invalid_receipt")
    status, code = receipt["status"], receipt["returncode"]
    if (receipt["execution_attempted"] != (status in {"succeeded", "failed", "timed_out", "launch_failed", "unverified_effect"})
            or (status == "succeeded" and (type(code) is not int or code != 0))
            or (status == "failed" and (type(code) is not int or code == 0))
            or (status == "unverified_effect" and (type(code) is not int or code != 0))
            or (status not in {"succeeded", "failed", "unverified_effect"} and code is not None)):
        raise ForgeError("invalid_receipt_outcome")
    if 'destination' in receipt:
        observation=receipt['destination']
        if (not isinstance(observation,dict) or set(observation)!={'before','after','expected_after','postcondition',
                'path_sha256','lineage_source','lineage_kind'} or not file_effects.sha256(observation['path_sha256']) or
                not ((observation['lineage_source'] is None and observation['lineage_kind'] is None) or
                     (file_effects.sha256(observation['lineage_source']) and observation['lineage_kind'] in {'compensation','recovery'})) or
                not file_effects.valid_snapshot(observation['before']) or
                not file_effects.valid_desired(observation['expected_after']) or
                (observation['after'] is not None and not file_effects.valid_snapshot(observation['after']))):
            raise ForgeError('invalid_destination_receipt')
        file_effects.transition(observation['before'], observation['expected_after'])
        if not receipt['execution_attempted'] and observation['after'] is not None:
            raise ForgeError('invalid_destination_receipt')
        state=('unknown' if observation['after'] is None else
               'matched' if file_effects.matches(observation['expected_after'],observation['after']) else 'mismatched')
        if (observation['postcondition']!=state or (status=='succeeded' and state!='matched') or
                (status=='unverified_effect' and state=='matched')):
            raise ForgeError('invalid_destination_receipt')
    elif status == 'unverified_effect':
        raise ForgeError('invalid_destination_receipt')
    # Older receipts have no clock evidence. Never invent it during export.
    if timing.intersection(receipt):
        if not timing <= receipt.keys() or not receipt["execution_attempted"]:
            raise ForgeError("invalid_receipt_timing")
        if (type(receipt["elapsed_seconds"]) not in (int, float)
                or not math.isfinite(receipt["elapsed_seconds"]) or receipt["elapsed_seconds"] < 0):
            raise ForgeError("invalid_receipt_elapsed")
    for key in {"started_at", "finished_at", "reserved_at"}.intersection(receipt):
        value = receipt[key]
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z", value):
            raise ForgeError("invalid_receipt_timestamp")
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    return receipt


def require_ledger_schema(db):
    if [(row[1], row[2], row[3], row[5]) for row in db.execute("PRAGMA table_info(operations)")] != [
            ("id", "TEXT", 0, 1), ("receipt", "TEXT", 1, 0)]:
        raise ForgeError("invalid_ledger_schema")


def lookup_receipt(plan_id, data_root=None):
    if not isinstance(plan_id, str) or not re.fullmatch(r"[0-9a-f]{64}", plan_id):
        raise ForgeError("invalid_receipt_id")
    path = ledger_path(data_root)
    if not path.exists():
        return None
    if not path.is_file():
        raise ForgeError("invalid_ledger_path")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        require_ledger_schema(db)
        row = db.execute("SELECT receipt FROM operations WHERE id=?", (plan_id,)).fetchone()
    return checked_receipt(plan_id, row[0]) if row else None


def check_plan_receipt(plan, receipt, data_root):
    """Bind stored evidence to a known plan without requiring live inputs."""
    if receipt is None: return
    if plan['schema_version'] != 3:
        if 'destination' in receipt: raise ForgeError('source_destination_receipt_mismatch')
        return
    target=plan['destination']; recorded=receipt.get('destination')
    lineage=plan['lineage']
    if (not isinstance(recorded,dict) or recorded['path_sha256']!=file_effects.path_digest(target['path']) or
            recorded['before']!=target['before'] or
            recorded['expected_after']!=target['after'] or
            recorded['lineage_source']!=(lineage['source_plan']['plan_id'] if lineage else None) or
            recorded['lineage_kind']!=(lineage['kind'] if lineage else None)):
        raise ForgeError('source_destination_receipt_mismatch')
    # A prior assessment describes a historical state. Recheck each receipt
    # without requiring the live file to match every former snapshot.
    while lineage is not None:
        source = lineage['source_plan']
        prior = lookup_receipt(source['plan_id'], data_root)
        if prior is None or digest(prior) != lineage['assessment']['source_receipt_sha256']:
            raise ForgeError('recovery_evidence_or_destination_changed')
        lineage = source['lineage']


def check_ledger_binding(plan, data_root):
    if 'ledger_path' in plan and plan['ledger_path'] != str(ledger_path(data_root)):
        raise ForgeError('ledger_root_mismatch')


def plan_receipt(plan, data_root=None):
    check_ledger_binding(plan, data_root)
    receipt = lookup_receipt(plan['plan_id'], data_root)
    check_plan_receipt(plan, receipt, data_root)
    return receipt


def inspect_effect(plan, *, data_root=None):
    """Read the recorded attempt and current destination without mutating either."""
    validate_plan(plan)
    if plan['schema_version'] != 3:
        raise ForgeError('file_effect_required')
    receipt = plan_receipt(plan, data_root)
    if receipt is None: raise ForgeError('source_receipt_unavailable')
    target=plan['destination']; recorded=receipt['destination']
    observed=None
    try:
        path=file_effects.target_path(target['path'],workspace_path(plan['workspace']))
        parent,current=file_effects.snapshot(path)
        if parent==target['parent']: observed=current
    except (OSError, ValueError):
        pass
    if observed is None: relation='unavailable'
    elif observed==target['before']: relation='matches_reviewed_before'
    elif file_effects.matches(target['after'],observed): relation='matches_expected_after'
    else: relation='different'
    body={'schema_version':1,'source_plan_id':plan['plan_id'],'source_receipt_sha256':digest(receipt),
          'source_status':receipt['status'],'destination_path_sha256':file_effects.path_digest(target['path']),
          'observed':observed,'recorded_after':recorded['after'],'relation':relation,
          'ownership_verified':False,'no_inflight_verified':False}
    return {**body,'assessment_id':digest(body)}


def validate_recovery_lineage(plan, depth=0):
    lineage=plan['lineage']
    fields={'kind','source_plan','assessment','reviewer','reason','attest_effect_owned',
            'attest_effects_reconciled','attest_no_inflight'}
    if not isinstance(lineage,dict) or set(lineage)!=fields:
        raise ForgeError('invalid_recovery_lineage')
    source=lineage['source_plan']; assessment=lineage['assessment']
    if not isinstance(source,dict) or source.get('schema_version')!=3:
        raise ForgeError('file_effect_required')
    validate_plan(source, _depth=depth+1)
    if plan.get('ledger_path') != source.get('ledger_path'):
        raise ForgeError('ledger_root_mismatch')
    expected_fields={'schema_version','source_plan_id','source_receipt_sha256','source_status',
                     'destination_path_sha256','observed','recorded_after','relation',
                     'ownership_verified','no_inflight_verified','assessment_id'}
    if (not isinstance(assessment,dict) or set(assessment)!=expected_fields or
            type(assessment['schema_version']) is not int or assessment['schema_version']!=1 or
            assessment['assessment_id']!=digest({k:v for k,v in assessment.items() if k!='assessment_id'}) or
            assessment['source_plan_id']!=source['plan_id'] or
            not file_effects.sha256(assessment['source_receipt_sha256']) or
            assessment['destination_path_sha256']!=file_effects.path_digest(source['destination']['path']) or
            not file_effects.valid_snapshot(assessment['observed']) or
            assessment['ownership_verified'] is not False or assessment['no_inflight_verified'] is not False):
        raise ForgeError('invalid_recovery_assessment')
    target=plan['destination']; original=source['destination']
    if lineage['kind']=='compensation':
        if (assessment['source_status'] in {'changed_before_execution','launch_failed'} or
                assessment['relation']!='matches_expected_after' or
                not file_effects.matches(original['after'],assessment['observed']) or
                (assessment['recorded_after'] is not None and assessment['recorded_after']!=assessment['observed']) or
                lineage['attest_effect_owned'] is not True):
            raise ForgeError('invalid_compensation_assessment')
        desired=({'state':'absent'} if original['before']['state']=='absent' else
                 {'state':'file','sha256':original['before']['sha256']})
    elif lineage['kind']=='recovery':
        if (assessment['relation']!='matches_reviewed_before' or assessment['observed']!=original['before'] or
                assessment['source_status']=='succeeded' or lineage['attest_effect_owned'] is not False):
            raise ForgeError('invalid_recovery_assessment')
        desired=original['after']
    else:
        raise ForgeError('invalid_recovery_lineage')
    if (target['path']!=original['path'] or target['parent']!=original['parent'] or
            target['before']!=assessment['observed'] or target['after']!=desired):
        raise ForgeError('compensation_destination_mismatch')
    reviewer,reason=lineage['reviewer'],lineage['reason']
    if (not isinstance(reviewer,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,159}',reviewer) or
            not isinstance(reason,str) or not reason.strip() or len(reason)>256 or
            any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in reason) or
            lineage['attest_effects_reconciled'] is not True or lineage['attest_no_inflight'] is not True):
        raise ForgeError('explicit_recovery_review_required')


def validate_recovery_reference(plan, data_root=None):
    if plan['schema_version']!=3 or plan['lineage'] is None: return
    lineage=plan['lineage'];validate_recovery_lineage(plan)
    if inspect_effect(lineage['source_plan'],data_root=data_root)!=lineage['assessment']:
        raise ForgeError('recovery_evidence_or_destination_changed')


def effect_simulation(plan):
    target=plan['destination']
    return {'plan_id':plan['plan_id'],'destination_kind':'local_file',
            'transition':file_effects.transition(target['before'],target['after']),
            'before':target['before'],'expected_after':target['after'],
            'basis':'declared destination transition; command behavior and other effects are not simulated'}


def reviewed_followup(kind, original, assessment, expected_assessment, reviewer, reason, argv,
                      inputs, timeout, data_root, attest_effect_owned, attest_effects_reconciled, attest_no_inflight):
    if (not isinstance(assessment,dict) or not isinstance(expected_assessment,str) or
            assessment.get('assessment_id')!=expected_assessment or
            attest_effects_reconciled is not True or attest_no_inflight is not True or
            (kind=='compensation' and attest_effect_owned is not True)):
        raise ForgeError('explicit_recovery_review_required')
    if inspect_effect(original,data_root=data_root)!=assessment:
        raise ForgeError('recovery_evidence_or_destination_changed')
    target=original['destination'];prior=target['before']
    if kind=='compensation': expected_after='absent' if prior['state']=='absent' else prior['sha256']
    elif kind=='recovery': expected_after='absent' if target['after']['state']=='absent' else target['after']['sha256']
    else: raise ForgeError('invalid_recovery_lineage')
    plan=make_effect_plan(original['workspace'],argv,target['path'],expected_after,inputs,timeout)
    body={k:v for k,v in plan.items() if k!='plan_id'}
    if 'ledger_path' in original:
        body['ledger_path']=original['ledger_path']
    body['lineage']={'kind':kind,'source_plan':original,'assessment':assessment,'reviewer':reviewer,'reason':reason,
                     'attest_effect_owned':kind=='compensation','attest_effects_reconciled':True,'attest_no_inflight':True}
    result={**body,'plan_id':digest(body)}
    validate_plan(result)
    return result


def make_compensation_plan(original, assessment, expected_assessment, reviewer, reason, argv,
                           inputs=(), timeout=120, *, data_root=None, attest_effect_owned=False,
                           attest_effects_reconciled=False, attest_no_inflight=False):
    """Create a separately reviewed command restoring the original target state."""
    return reviewed_followup('compensation',original,assessment,expected_assessment,reviewer,reason,argv,
                             inputs,timeout,data_root,attest_effect_owned,attest_effects_reconciled,attest_no_inflight)


def make_recovery_plan(original, assessment, expected_assessment, reviewer, reason, argv,
                       inputs=(), timeout=120, *, data_root=None,
                       attest_effects_reconciled=False, attest_no_inflight=False):
    """Create a revised command after an explicit before-state reconciliation."""
    return reviewed_followup('recovery',original,assessment,expected_assessment,reviewer,reason,argv,
                             inputs,timeout,data_root,False,attest_effects_reconciled,attest_no_inflight)


def ledger_health(data_root=None):
    try:
        path = ledger_path(data_root)
        if not path.exists():
            return {"ok": True, "status": "not_initialized", "operations": 0, "review_required": 0}
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            require_ledger_schema(db)
            if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ForgeError("sqlite_integrity_failed")
            counts = {}
            for plan_id, raw in db.execute("SELECT id, receipt FROM operations"):
                status = checked_receipt(plan_id, raw)["status"]
                counts[status] = counts.get(status, 0) + 1
        return {"ok": True, "status": "checked", "operations": sum(counts.values()),
                "counts": counts, "review_required": sum(n for s, n in counts.items() if s != "succeeded")}
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as error:
        return {"ok": False, "status": "invalid_ledger", "reason": type(error).__name__,
                "automatic_repair": False}


def check_destination_holds(plan, data_root=None, db=None):
    """Refuse unreviewed new actions on a destination with an unresolved attempt."""
    if plan['schema_version']!=3: return
    if db is None:
        guard_ledger_file(plan['destination']['path'], data_root)
        path=ledger_path(data_root)
        if not path.exists(): return
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as connection:
            require_ledger_schema(connection)
            return check_destination_holds(plan,data_root,connection)
    identity=file_effects.path_digest(plan['destination']['path'])
    records={}
    for plan_id,raw in db.execute('SELECT id,receipt FROM operations'):
        if plan_id==plan['plan_id']: continue
        receipt=checked_receipt(plan_id,raw);target=receipt.get('destination')
        if not target or target['path_sha256']!=identity: continue
        records[plan_id]=receipt
    holds={key for key,receipt in records.items() if receipt['status']!='succeeded'}
    resolved=set()
    for receipt in records.values():
        if receipt['status']!='succeeded': continue
        cursor=receipt['destination']['lineage_source'];seen=set()
        while cursor is not None:
            if cursor in seen or cursor not in records: raise ForgeError('broken_destination_lineage')
            seen.add(cursor);resolved.add(cursor)
            cursor=records[cursor]['destination']['lineage_source']
    if plan['lineage'] and plan['lineage']['source_plan']['plan_id'] in resolved:
        raise ForgeError('destination_attempt_already_resolved')
    holds-=resolved
    reviewed=set();cursor=plan
    while cursor['lineage'] is not None:
        cursor=cursor['lineage']['source_plan'];reviewed.add(cursor['plan_id'])
    if holds-reviewed:
        raise ForgeError('destination_effect_requires_reconciliation')


def preflight_plan(plan, data_root=None, db=None):
    """Read-only checks shared by simulation, review and execution."""
    workspace = validate_bindings(plan)
    check_ledger_binding(plan, data_root)
    validate_recovery_reference(plan, data_root)
    check_destination_holds(plan, data_root, db)
    return workspace


def execute_plan(plan, *, execute=False, expected=None, interactive=False, data_root=None):
    if execute and not expected:
        raise ForgeError("reviewed_plan_id_required")
    validate_plan(plan, expected)
    check_ledger_binding(plan, data_root)
    if not execute:
        preflight_plan(plan, data_root)
        result = {"status": "dry_run", "execution_attempted": False, "plan": plan}
        if plan['schema_version']==3:
            result['simulation']=effect_simulation(plan)
        return result
    if plan['schema_version']==3:
        guard_ledger_file(plan['destination']['path'], data_root)
    ledger = ledger_path(data_root)
    ledger.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Exclusive initialization: an existing empty/corrupt ledger is never reset.
    try:
        with ledger.open("xb"):
            pass
        created = True
    except FileExistsError:
        created = False
    # ponytail: one local SQLite ledger; a concurrent first initialization may
    # fail closed until the creator commits its schema. No automatic retry.
    with closing(sqlite3.connect(ledger.as_uri() + "?mode=rw", uri=True, timeout=5)) as db, db:
        if created:
            db.execute("CREATE TABLE operations (id TEXT PRIMARY KEY, receipt TEXT NOT NULL)")
            db.commit()
        require_ledger_schema(db)
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT receipt FROM operations WHERE id = ?", (plan["plan_id"],)).fetchone()
        if row:
            recorded = checked_receipt(plan["plan_id"], row[0])
            check_plan_receipt(plan, recorded, data_root)
            return {**recorded, "execution_attempted": False, "duplicate": True}
        preflight_plan(plan, data_root, db)
        receipt = {"plan_id": plan["plan_id"], "status": "running_or_interrupted",
                   "execution_attempted": False, "returncode": None, "reserved_at": utc_now()}
        if plan['schema_version']==3:
            lineage=plan['lineage']
            receipt['destination']={'before':plan['destination']['before'],'after':None,
                'expected_after':plan['destination']['after'],'postcondition':'unknown',
                'path_sha256':file_effects.path_digest(plan['destination']['path']),
                'lineage_source':lineage['source_plan']['plan_id'] if lineage else None,
                'lineage_kind':lineage['kind'] if lineage else None}
        db.execute("INSERT INTO operations VALUES (?, ?)", (plan["plan_id"], json.dumps(receipt)))
        db.commit()
        started = None
        try:
            workspace = preflight_plan(plan, data_root)
            started = time.monotonic()
            receipt["started_at"] = utc_now()
            result = subprocess.run(plan["argv"], cwd=workspace, shell=False,
                                    stdin=None if interactive else subprocess.DEVNULL,
                                    stdout=None if interactive else subprocess.DEVNULL,
                                    stderr=None if interactive else subprocess.DEVNULL,
                                    timeout=plan["timeout_seconds"], check=False)
            receipt.update(status="succeeded" if result.returncode == 0 else "failed",
                           execution_attempted=True, returncode=result.returncode)
        except subprocess.TimeoutExpired:
            receipt.update(status="timed_out", execution_attempted=True)
        except OSError:
            if started is None:
                receipt.update(status="changed_before_execution")
            else:
                receipt.update(status="launch_failed", execution_attempted=True)
        except (ForgeError, file_effects.FileEffectError):
            receipt.update(status="changed_before_execution")
        if started is not None:
            receipt.update(finished_at=utc_now(), elapsed_seconds=time.monotonic() - started)
        if plan['schema_version']==3 and started is not None:
            observed=None
            try:
                parent,after=file_effects.snapshot(plan['destination']['path'])
                if parent==plan['destination']['parent']: observed=after
            except (OSError, ValueError):
                pass
            observation=receipt['destination'];observation['after']=observed
            observation['postcondition']=('unknown' if observed is None else
                'matched' if file_effects.matches(observation['expected_after'],observed) else 'mismatched')
            if receipt['status']=='succeeded' and observation['postcondition']!='matched':
                receipt['status']='unverified_effect'
        db.execute("UPDATE operations SET receipt = ? WHERE id = ?",
                   (json.dumps(receipt), plan["plan_id"]))
    return receipt


def make_workflow(plans):
    if not isinstance(plans, list) or not 1 <= len(plans) <= 20:
        raise ForgeError("workflow_requires_1_to_20_plans")
    for plan in plans:
        validate_plan(plan)
    if len({plan["plan_id"] for plan in plans}) != len(plans):
        raise ForgeError("duplicate_workflow_step")
    destinations=[file_effects.path_digest(plan['destination']['path']) for plan in plans if plan['schema_version']==3]
    if len(set(destinations))!=len(destinations):
        raise ForgeError('workflow_destination_requires_replanning')
    body = {"schema_version": 1, "steps": plans}
    return {**body, "workflow_id": digest(body)}


def execute_workflow(workflow, *, execute=False, expected=None, data_root=None):
    if (not isinstance(workflow, dict) or type(workflow.get("schema_version")) is not int
            or workflow != make_workflow(workflow.get("steps"))
            or (execute and expected != workflow["workflow_id"])):
        raise ForgeError("reviewed_workflow_id_required_or_changed")
    if not execute:
        for plan in workflow["steps"]:
            preflight_plan(plan, data_root)
        result={"status": "dry_run", "workflow": workflow, "execution_attempted": False}
        simulations=[effect_simulation(plan) for plan in workflow['steps'] if plan['schema_version']==3]
        if simulations: result['simulations']=simulations
        return result
    result = {"workflow_id": expected, "status": "blocked", "receipts": []}
    # A workflow orders already reviewed commands. There is deliberately no new
    # scheduler, retry queue, templating language, or second execution ledger.
    pending = []
    for plan in workflow["steps"]:
        receipt = plan_receipt(plan, data_root)
        if receipt:
            result["receipts"].append({**receipt, "execution_attempted": False, "duplicate": True})
            if receipt["status"] != "succeeded":
                return {**result, "blocked_plan_id": plan["plan_id"], "reason": "recorded_outcome_requires_review"}
        else:
            pending.append(plan)
    if pending:
        for plan in workflow['steps']:
            if plan['schema_version'] != 3 or plan in pending: continue
            assessment = inspect_effect(plan, data_root=data_root)
            if (assessment['relation'] != 'matches_expected_after' or
                    assessment['observed'] != assessment['recorded_after']):
                return {**result, 'blocked_plan_id':plan['plan_id'], 'reason':'recorded_destination_changed'}
            check_destination_holds(plan, data_root)
    for plan in pending:
        preflight_plan(plan, data_root)  # reject stale later steps before any new effect
    result["receipts"] = []
    for plan in workflow["steps"]:
        try:
            receipt = execute_plan(plan, execute=True, expected=plan["plan_id"], data_root=data_root)
        except (ForgeError, file_effects.FileEffectError, OSError):
            return {**result, "blocked_plan_id": plan["plan_id"], "reason": "step_precondition_or_receipt_failed"}
        result["receipts"].append(receipt)
        if receipt["status"] != "succeeded":
            return {**result, "blocked_plan_id": plan["plan_id"], "reason": "recorded_outcome_requires_review"}
    return {**result, "status": "succeeded"}


def receipt_event(plan_id, data_root=None):
    receipt = lookup_receipt(plan_id, data_root)
    if receipt is None:
        raise ForgeError("receipt_unavailable")
    # Content identity distinguishes a terminal receipt from a previous reservation.
    event = {"specversion": "1.0", "id": digest(receipt), "source": "urn:aegis:forge",
             "type": "org.aegis.forge.operation.observed", "datacontenttype": "application/json", "data": receipt}
    if "finished_at" in receipt:
        event["time"] = receipt["finished_at"]
    return event


def motion_document(plan_id, data_root=None):
    event = receipt_event(plan_id, data_root)
    receipt = event["data"]
    if (receipt["status"] not in {"succeeded", "failed"} or "finished_at" not in receipt
            or receipt["finished_at"] < receipt["started_at"]):
        raise ForgeError("terminal_timed_attempt_required")
    common = {"actor": "forge-runtime", "case": plan_id, "task": plan_id,
              "label": "Automated command attempt (" + receipt["status"] + ")", "source": "forge-receipt",
              "objects": [{"type": "operation", "id": plan_id, "qualifier": "measured_attempt"}]}
    return {"schema_version": "aegis-motion/1", "events": [
        {**common, "id": plan_id + ":start", "kind": "task_start", "at": receipt["started_at"]},
        {**common, "id": plan_id + ":end", "kind": "task_complete", "at": receipt["finished_at"]}],
        "provenance": {"receipt_sha256": event["id"], "monotonic_elapsed_seconds": receipt["elapsed_seconds"],
                       "basis": "command attempt wall-clock lifecycle; no human active time or business completion inferred"}}


def git_read(workspace, executable, *arguments):
    return subprocess.run([str(executable_path(executable)), "--no-optional-locks", "-C", str(workspace), *arguments],
                          check=True, capture_output=True, text=True, timeout=30).stdout


def worktree_plan(workspace, executable, revision, destination, timeout=120):
    workspace = workspace_path(workspace)
    destination = new_destination(workspace, destination)
    if not isinstance(revision, str) or not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", revision):
        raise ForgeError("full_commit_id_required")
    if (Path(git_read(workspace, executable, "rev-parse", "--show-toplevel").strip()).resolve() != workspace
            or git_read(workspace, executable, "rev-parse", "--verify", revision + "^{commit}").strip() != revision):
        raise ForgeError("repository_root_and_exact_commit_required")
    return make_plan(workspace, [executable, "worktree", "add", "--detach", "--", str(destination), revision],
                     timeout=timeout, destination_absent=destination)


def review_workspace(workspace, executable="git"):
    workspace = workspace_path(workspace)
    if Path(git_read(workspace, executable, "rev-parse", "--show-toplevel").strip()).resolve() != workspace:
        raise ForgeError("repository_root_required")
    head = git_read(workspace, executable, "rev-parse", "HEAD").strip()
    entries = git_read(workspace, executable, "status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all").split("\0")[:-1]
    return {"head": head, "detached": git_read(workspace, executable, "rev-parse", "--abbrev-ref", "HEAD").strip() == "HEAD",
            "changed_entries": len(entries), "untracked_entries": sum(e.startswith("??") for e in entries),
            "diff_stat": git_read(workspace, executable, "diff", "--stat", "--no-ext-diff", "--no-textconv", "HEAD", "--"),
            "published": False}


def environment_plan(workspace, executable, interpreter, inputs=(), timeout=600):
    # uv handles the project lock and prepared wheel cache; no environment copying.
    python = executable_path(interpreter)
    return make_plan(workspace, [executable, "sync", "--offline", "--locked", "--no-python-downloads",
                                  "--no-build", "--no-install-project", "--python", str(python)],
                     sorted(set(inputs) | {"pyproject.toml", "uv.lock"}), timeout)


def script_plan(workspace, provider, executable, script, inputs=(), timeout=120):
    extensions = {"playwright": {".js", ".mjs", ".cjs"}, "playwright-python": {".py"},
                  "pywinauto": {".py"}, "robot": {".robot"}}
    if provider not in extensions or Path(script).suffix.lower() not in extensions[provider]:
        raise ForgeError("unsupported_provider_script")
    if provider == "pywinauto" and os.name != "nt":
        raise ForgeError("native_windows_required")
    prefix = {"playwright": ["--"], "playwright-python": ["-I", "-B", "--"],
              "pywinauto": ["-I", "-B", "--"], "robot": ["-I", "-B", "-m", "robot", "--"]}[provider]
    return make_plan(workspace, [executable, *prefix, script], sorted(set(inputs) | {script}), timeout)


def agent_plan(workspace, executable, prompt, inputs=(), timeout=120):
    argv = [executable, "--sandbox", "workspace-write", "--ask-for-approval", "never",
            "--cd", str(workspace_path(workspace)), "exec", "--", prompt]
    return make_plan(workspace, argv, inputs, timeout)


def doctor(executable="codex"):
    packages = {}
    for name in ("playwright", "robotframework", "rpaframework-windows", "pywinauto"):
        try:
            packages[name] = {"installed": True, "version": importlib.metadata.version(name)}
        except importlib.metadata.PackageNotFoundError:
            packages[name] = {"installed": False, "version": None}
    return {"schema_version": 1, "platform": platform.system(), "machine": platform.machine(),
            "python": platform.python_version(), "agent_executable": shutil.which(executable),
            "tools": {name: shutil.which(name) for name in ("git", "uv", "node", "code", "codex")},
            "optional_packages": packages, "sandbox": "not_probed",
            "managed_policy": "not_probed", "native_bundle_acceptance": "not_qualified",
            "package_presence_is_runtime_qualification": False}


def prepare(archive, artifact, destination, *, execute=False, manifest=MANIFEST):
    catalog = read_json(manifest)
    entry = catalog["artifacts"].get(artifact)
    if entry is None:
        raise ForgeError("unknown_artifact")
    archive = Path(archive).resolve(strict=True)
    if file_hash(archive) != entry["sha256"]:
        raise ForgeError("archive_hash_mismatch")
    destination = Path(destination).absolute()
    if destination.exists() or destination.is_symlink():
        raise ForgeError("destination_exists")
    if destination.parent.resolve(strict=True) != destination.parent:
        raise ForgeError("noncanonical_destination_parent")
    with zipfile.ZipFile(archive) as bundle:
        members = bundle.infolist()
        if len(members) > 5000 or sum(item.file_size for item in members) > 1024 * 1024 * 1024:
            raise ForgeError("archive_limits_exceeded")
        names, files = set(), set()
        for item in members:
            path = PurePosixPath(item.filename)
            mode = item.external_attr >> 16
            name = str(path).casefold()
            if (path.is_absolute() or not path.parts or ".." in path.parts
                    or "\\" in item.filename or ":" in item.filename
                    or any(part.endswith((".", " ")) or part.split(".")[0].upper() in
                           {"CON", "PRN", "AUX", "NUL", *[f"COM{i}" for i in range(1, 10)],
                            *[f"LPT{i}" for i in range(1, 10)]} for part in path.parts)
                    or stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or name in names or path.parts[0].casefold() == "preparation-receipt.json"):
                raise ForgeError("unsafe_archive_member")
            names.add(name)
            if not item.is_dir():
                files.add(name)
        if any(str(parent) in files for name in names for parent in PurePosixPath(name).parents):
            raise ForgeError("archive_path_collision")
        receipt = {"artifact": artifact, "sha256": entry["sha256"], "destination": str(destination),
                   "status": "verified_dry_run", "files": len(files), "executables_launched": False}
        if execute:
            destination.mkdir(mode=0o700)
            # Extraction never invokes an installer, changes PATH, or fetches dependencies.
            for item in members:
                target = destination.joinpath(*PurePosixPath(item.filename).parts)
                if item.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with bundle.open(item) as source, target.open("xb") as output:
                        shutil.copyfileobj(source, output, length=1024 * 1024)
                    target.chmod(0o755 if (item.external_attr >> 16) & 0o111 else 0o644)
            receipt["status"] = "prepared_not_runtime_qualified"
            (destination / "preparation-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, help="Suite data root; defaults to AEGIS_DATA_ROOT or ~/.aegis-workbench")
    commands = parser.add_subparsers(dest="command", required=True)
    diagnose = commands.add_parser("doctor", aliases=["capabilities"])
    diagnose.add_argument("--executable", default="codex")
    stage = commands.add_parser("prepare")
    stage.add_argument("--archive", required=True)
    stage.add_argument("--artifact", required=True)
    stage.add_argument("--destination", required=True)
    stage.add_argument("--execute", action="store_true")
    plan = commands.add_parser("plan")
    agent = commands.add_parser("agent")
    for item in (plan, agent):
        item.add_argument("--workspace", required=True)
        item.add_argument("--input", action="append", default=[])
        item.add_argument("--timeout", type=int, default=120)
        item.add_argument("--output", type=Path)
    plan.add_argument("argv", nargs=argparse.REMAINDER)
    agent.add_argument("--executable", default="codex")
    agent.add_argument("--prompt", required=True)
    agent.add_argument("--execute", action="store_true")
    agent.add_argument("--expect-plan")
    run = commands.add_parser("run")
    run.add_argument("plan", type=Path)
    run.add_argument("--execute", action="store_true")
    run.add_argument("--expect-plan")
    run.add_argument("--interactive", action="store_true", help="Pass the terminal through to the reviewed command")
    for name in ("worktree-plan", "environment-plan", "script-plan"):
        item = commands.add_parser(name)
        item.add_argument("--workspace", required=True)
        item.add_argument("--executable", required=True)
        item.add_argument("--timeout", type=int, default=600 if name == "environment-plan" else 120)
        item.add_argument("--output", type=Path)
        if name == "worktree-plan":
            item.add_argument("--revision", required=True)
            item.add_argument("--destination", required=True)
        else:
            item.add_argument("--input", action="append", default=[])
            if name == "environment-plan":
                item.add_argument("--interpreter", required=True)
            else:
                item.add_argument("--provider", required=True, choices=["playwright", "playwright-python", "pywinauto", "robot"])
                item.add_argument("--script", required=True)
    review = commands.add_parser("review-workspace")
    review.add_argument("--workspace", required=True)
    review.add_argument("--executable", default="git")
    workflow = commands.add_parser("workflow")
    workflow.add_argument("plans", nargs="+", type=Path)
    workflow.add_argument("--output", type=Path)
    run_workflow = commands.add_parser("run-workflow")
    run_workflow.add_argument("workflow", type=Path)
    run_workflow.add_argument("--execute", action="store_true")
    run_workflow.add_argument("--expect-workflow")
    effect = commands.add_parser("effect-plan", help="Plan a reviewed local-file destination transition")
    effect.add_argument("--workspace", required=True)
    effect.add_argument("--destination", required=True)
    effect.add_argument("--expected-after", required=True, help="absent or expected file SHA-256")
    effect.add_argument("--input", action="append", default=[])
    effect.add_argument("--timeout", type=int, default=120)
    effect.add_argument("--output", type=Path)
    effect.add_argument("argv", nargs=argparse.REMAINDER)
    inspect = commands.add_parser("inspect-effect", help="Review a recorded destination and current state")
    inspect.add_argument("plan", type=Path)
    inspect.add_argument("--output", type=Path)
    for name in ('compensation-plan','recovery-plan'):
        followup = commands.add_parser(name, help="Prepare a separately reviewed destination follow-up")
        followup.add_argument("--plan", type=Path, required=True)
        followup.add_argument("--assessment", type=Path, required=True)
        followup.add_argument("--expect-assessment", required=True)
        followup.add_argument("--reviewer", required=True)
        followup.add_argument("--reason", required=True)
        if name=='compensation-plan': followup.add_argument("--attest-effect-owned", action="store_true")
        followup.add_argument("--attest-effects-reconciled", action="store_true")
        followup.add_argument("--attest-no-inflight", action="store_true")
        followup.add_argument("--input", action="append", default=[])
        followup.add_argument("--timeout", type=int, default=120)
        followup.add_argument("--output", type=Path)
        followup.add_argument("argv", nargs=argparse.REMAINDER)
    commands.add_parser("health")
    for name in ("receipt-event", "receipt-motion"):
        item = commands.add_parser(name)
        item.add_argument("plan_id")
    args = parser.parse_args(argv)
    try:
        if args.command in ("doctor", "capabilities"):
            result = doctor(args.executable)
        elif args.command == "prepare":
            result = prepare(args.archive, args.artifact, args.destination, execute=args.execute)
        elif args.command == "run":
            result = execute_plan(read_json(args.plan),
                                  execute=args.execute, expected=args.expect_plan,
                                  interactive=args.interactive, data_root=args.data_root)
        elif args.command == "run-workflow":
            result = execute_workflow(read_json(args.workflow), execute=args.execute,
                                      expected=args.expect_workflow, data_root=args.data_root)
        elif args.command == "inspect-effect":
            result = inspect_effect(read_json(args.plan),data_root=args.data_root)
            if args.output:
                write_review(args.output,result,args.data_root)
        elif args.command == "health":
            result = ledger_health(args.data_root)
        elif args.command == "receipt-event":
            result = receipt_event(args.plan_id, args.data_root)
        elif args.command == "receipt-motion":
            result = motion_document(args.plan_id, args.data_root)
        elif args.command == "review-workspace":
            result = review_workspace(args.workspace, args.executable)
        else:
            if args.command == "plan":
                command = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
                result = make_plan(args.workspace, command, args.input, args.timeout)
            elif args.command == "effect-plan":
                command = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
                guard_ledger_file(args.destination,args.data_root)
                result = make_effect_plan(args.workspace,command,args.destination,args.expected_after,args.input,args.timeout)
            elif args.command in {"compensation-plan", "recovery-plan"}:
                command = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
                kind='compensation' if args.command=='compensation-plan' else 'recovery'
                result = reviewed_followup(kind,read_json(args.plan),read_json(args.assessment),
                    args.expect_assessment,args.reviewer,args.reason,command,args.input,args.timeout,args.data_root,
                    getattr(args,'attest_effect_owned',False),args.attest_effects_reconciled,args.attest_no_inflight)
            elif args.command == "agent":
                result = agent_plan(args.workspace, args.executable, args.prompt, args.input, args.timeout)
            elif args.command == "worktree-plan":
                result = worktree_plan(args.workspace, args.executable, args.revision, args.destination, args.timeout)
            elif args.command == "environment-plan":
                result = environment_plan(args.workspace, args.executable, args.interpreter, args.input, args.timeout)
            elif args.command == "script-plan":
                result = script_plan(args.workspace, args.provider, args.executable, args.script, args.input, args.timeout)
            else:
                result = make_workflow([read_json(path) for path in args.plans])
            if args.output:
                write_review(args.output,result,args.data_root)
            if args.command == "agent" and args.execute:
                result = execute_plan(result, execute=True, expected=args.expect_plan,
                                      interactive=True, data_root=args.data_root)
        print(json.dumps(result, indent=2))
        return 0 if result.get("ok") is not False and result.get("status") not in {"failed", "timed_out", "launch_failed",
                    "running_or_interrupted", "changed_before_execution", "unverified_effect", "blocked"} else 2
    except (ForgeError, file_effects.FileEffectError) as error:
        print(json.dumps({"status": "refused", "reason": str(error), "execution_attempted": False}))
        return 2
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, zipfile.BadZipFile, RuntimeError, subprocess.SubprocessError) as error:
        # A ledger write can fail after execution. Preserve ambiguity; never suggest a retry.
        print(json.dumps({"status": "error", "reason": type(error).__name__,
                          "execution_attempted": None, "automatic_retry": False}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
