#!/usr/bin/env python3
"""A small composition root for independent Aegis capabilities."""
import argparse
from collections import Counter
from contextlib import ExitStack, contextmanager
import html
import importlib.util
import statistics
import math
import time
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import sqlite3
import tempfile
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent


def config():
    return json.loads((ROOT / 'suite.json').read_text(encoding='utf-8'))


def git(*arguments, cwd=None):
    cwd = ROOT if cwd is None else cwd
    return subprocess.run(['git', '-C', str(cwd), *arguments], check=True,
                          capture_output=True, text=True, timeout=30).stdout.strip()


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def evidence_json(raw):
    """Decode one JSON evidence object without overwrites or non-finite numbers."""
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError('duplicate_json_key')
            value[key] = item
        return value

    def finite(token):
        number = float(token)
        if not math.isfinite(number):
            raise ValueError('non_finite_json_number')
        return number

    try:
        document = json.loads(raw, object_pairs_hook=unique, parse_constant=finite, parse_float=finite)
    except UnicodeDecodeError:
        raise ValueError('invalid_json_evidence_encoding') from None
    if not isinstance(document, dict):
        raise ValueError('object_evidence_required')
    return document


def valid_metric(value, maximum=sys.float_info.max):
    return type(value) in (int, float) and 0 <= value <= maximum


SOURCE_FORMAT = {'schema_version': 1, 'revision_kind': 'git_tree', 'workbench_revision_kind': 'git_commit',
                 'runtime_included': False}
SOURCE_METADATA = {'schema_version': 1, 'product': 'Aegis Workbench', 'version': None,
                   'release_state': 'not_asserted_by_builder', 'project_license': 'Apache-2.0',
                   'runtime_included': False, 'publisher_signature': 'not_supplied',
                   'platform_qualification': 'not_established_by_export'}


def verify(*, export_root=None):
    """Inspect exported files as data using this verifier, or check the current Git trees."""
    root = ROOT if export_root is None else Path(export_root)
    manifest = root / 'release-manifest.json'
    if export_root is not None or manifest.exists():
        if (any(p.is_symlink() or p.is_junction() for p in (root, *root.parents))
                or manifest.is_symlink() or not manifest.is_file()):
            raise ValueError('invalid_export_root')
        root = root.resolve(strict=True)
        expected = evidence_json(manifest.read_bytes())
        failures = []
        if not isinstance(expected.get('files'),dict):
            raise ValueError('invalid_export_inventory')
        if (type(expected.get('schema_version')) is not int or expected.get('runtime_included') is not False or
                any(expected.get(k)!=v for k,v in SOURCE_FORMAT.items())):
            failures.append({'reason':'invalid_export_format'})
        inventory = list(root.rglob('*'))
        failures.extend({'file': path.relative_to(root).as_posix(), 'reason': 'symlink_refused'}
                        for path in inventory if path.is_symlink())
        actual = {path.relative_to(root).as_posix() for path in inventory if path.is_file()}
        listed = set(expected['files']) | {'release-manifest.json'}
        for relative, record in expected['files'].items():
            parts = PurePosixPath(relative)
            if (parts.is_absolute() or '..' in parts.parts or str(parts) != relative
                    or '\\' in relative or ':' in relative):
                failures.append({'file': relative, 'reason': 'invalid_manifest_path'})
                continue
            path = root / relative
            if (not path.resolve().is_relative_to(root) or
                    any(item.is_symlink() for item in (path, *path.parents) if item != root and root in item.parents)
                    or not isinstance(record,dict) or type(record.get('bytes')) is not int
                    or not path.is_file() or path.stat().st_size != record['bytes']
                    or sha256(path) != record.get('sha256')):
                failures.append({'file': relative, 'reason': 'missing_or_changed'})
        failures.extend({'file': relative, 'reason': 'unexpected_file'} for relative in sorted(actual - listed))
        revisions = {}
        if not failures:
            # The manifest cannot hash itself. Cross-check its claims against the inventoried files.
            try:
                metadata = evidence_json((root / 'release-metadata.json').read_bytes())
                if (type(metadata.get('schema_version')) is not int or metadata.get('runtime_included') is not False or
                        any(k not in metadata or metadata[k]!=v for k,v in SOURCE_METADATA.items()) or
                        any(not isinstance(metadata.get(k),str) or not metadata[k] for k in ('build_python','build_zlib'))):
                    raise ValueError('invalid_release_metadata')
                modules = metadata['module_revisions']
                owners = evidence_json((root / 'suite.json').read_bytes())['modules']
                if not isinstance(owners,dict) or not isinstance(modules,dict) or modules.keys()!=owners.keys() or modules.keys()!=config()['modules'].keys():
                    raise ValueError('invalid_module_set')
                recorded = {'workbench': metadata['source_revision'], **modules}
                if (expected['revisions'] != recorded or
                        any(not isinstance(value, str) or not re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}', value)
                            for value in recorded.values())):
                    raise ValueError('invalid_revisions')
                revisions = recorded
            except (KeyError, OSError, TypeError, ValueError):
                failures.append({'reason': 'release_revision_mismatch'})
        return {'ok': not failures, 'mode': 'exported_inventory', 'failures': failures,
                'publisher_signature': 'not_supplied', 'revisions': revisions,
                'revision_kind': expected.get('revision_kind', 'legacy_git_commit')}
    failures, revisions = [], {}
    try:
        if Path(git('rev-parse', '--show-toplevel')).resolve() != ROOT.resolve():
            raise ValueError('not_monorepo_root')
        if git('status', '--porcelain=v1', '--untracked-files=all'):
            raise ValueError('checkout_changes')
        for name, module in config()['modules'].items():
            relative = module['path']
            path = ROOT / relative
            if (path.is_symlink() or not path.is_dir() or not path.resolve().is_relative_to(ROOT)
                    or any(parent.is_symlink() for parent in path.parents if parent != ROOT and ROOT in parent.parents)
                    or (path / '.git').exists() or (path / '.git').is_symlink()):
                raise ValueError('invalid_module_tree:' + name)
            records = git('ls-tree', '-r', 'HEAD', '--', relative).splitlines()
            if not records or any(line.split()[0] not in ('100644', '100755') for line in records):
                raise ValueError('non_regular_module_tree:' + name)
            if git('cat-file', '-t', 'HEAD:' + relative) != 'tree':
                raise ValueError('not_tracked_module_tree:' + name)
            revisions[name] = git('rev-parse', 'HEAD:' + relative)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        failures.append({'reason': str(error) if isinstance(error, ValueError) else 'git_or_checkout_unavailable'})
    return {'ok': not failures, 'mode': 'monorepo_trees', 'failures': failures,
            'revision_kind': 'git_tree', 'revisions': revisions}


def data_root(value):
    path = Path(value).expanduser().resolve()
    portable = ROOT.name.casefold() == 'application' and (ROOT.parent / 'manifest.json').is_file()
    if path.is_relative_to(ROOT.parent if portable else ROOT):
        raise ValueError('data_root_must_be_outside_application')
    return path


def module_command(name, data, arguments):
    modules = config()['modules']
    if name not in modules:
        raise ValueError('unknown_module')
    module = modules[name]
    directory = ROOT / module['path']
    selected_root = data / 'aegisarchive' if name == 'archive' else data
    command = [sys.executable, '-I', '-B', str(directory / module['entrypoint']), '--data-root', str(selected_root)]
    if name == 'knowledge':
        command += ['--archive-root', str(ROOT / modules['archive']['path'])]
    return [*command, *arguments]


def doctor(data):
    verification = verify()
    providers = {'status': 'not_probed_due_to_integrity_failure'}
    if verification['ok']:
        probe = subprocess.run(module_command('forge', data, ['doctor']), capture_output=True,
                               text=True, timeout=15, check=False)
        providers = json.loads(probe.stdout) if probe.returncode == 0 else {'status': 'probe_failed'}
    parent = data
    while not parent.exists() and parent != parent.parent:
        parent = parent.parent
    return {'schema_version': 1, 'platform': platform.system(), 'python': platform.python_version(),
            'suite': verification, 'data_root': str(data),
            'data_parent_writable': os.access(parent, os.W_OK), 'providers': providers,
            'archive_runtime_requirement': config()['archive_runtime_requirement'],
            'native_acceptance': 'not_established_by_this_probe',
            'network_requests': 0, 'admin_rights_requested': False}


def health_json(command):
    """Keep structured owner-module failure evidence, never raw diagnostic text."""
    try:
        process = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
        if process.returncode in (0, 2):
            result = json.loads(process.stdout)
            if isinstance(result, dict) and type(result.get('ok')) is bool:
                if process.returncode == 0 or result['ok'] is False:
                    return result
    except (ValueError, OSError, subprocess.SubprocessError):
        pass
    return {'ok':False,'reason':'health_failed'}


def maintain(data, repair_derived=False):
    """Read-only by default; explicit repair reconstructs only derived indexes."""
    report = doctor(data)
    findings = [{'kind': 'module_integrity', 'evidence': item, 'action': 'restore_reviewed_pin'}
                for item in report['suite']['failures']]
    collection_root = data / 'knowledge'
    collections = []
    repairs=[]
    if report['suite']['ok'] and collection_root.is_symlink():
        findings.append({'kind':'knowledge_health','action':'review_linked_collection_root'})
        collections.append({'health':{'ok':False,'reason':'linked_collection_root'}})
    elif report['suite']['ok'] and collection_root.is_dir():
        for directory in sorted(collection_root.iterdir()):
            if directory.is_symlink() or (directory / 'state.sqlite3').is_symlink():
                findings.append({'kind':'knowledge_health','collection':directory.name,'action':'review_linked_collection'})
                collections.append({'collection':directory.name,'health':{'ok':False,'reason':'linked_collection'}})
                continue
            if not (directory / 'state.sqlite3').is_file():
                continue
            health = health_json(module_command('knowledge',data,['--collection',directory.name,'health']))
            if health.get('ok') and health.get('lexical_index',{}).get('consistent') is False:
                if repair_derived:
                    repaired=child_json(module_command('knowledge',data,['--collection',directory.name,'rebuild-index']))
                    repairs.append({'collection':directory.name,'derived_only':True,'result':repaired})
                    health=child_json(module_command('knowledge',data,['--collection',directory.name,'health']))
                else:
                    findings.append({'kind':'derived_index_inconsistent','collection':directory.name,'action':'explicit_rebuild_index'})
            collections.append({'collection': directory.name, 'health': health})
            if not health.get('ok') or health.get('stale_embeddings'):
                findings.append({'kind': 'knowledge_health', 'collection': directory.name,
                                 'action': 'verify_backup_or_reimport; explicitly_rebuild_model_derivatives'})
    sessions = []
    session_root = data / 'motion-sessions'
    if report['suite']['ok'] and session_root.is_dir():
        if session_root.is_symlink():
            findings.append({'kind':'motion_session_health','action':'review_linked_session_root'})
            sessions.append({'health':{'ok':False,'reason':'linked_session_root'}})
        else:
            for path in sorted(session_root.glob('*.sqlite3')):
                try:
                    result = subprocess.run(module_command('motion',data,['health-session',path.stem]),
                                            capture_output=True,text=True,timeout=30,check=False)
                    health = json.loads(result.stdout) if result.returncode == 0 else {'ok':False,'reason':'health_failed'}
                except (ValueError, OSError, subprocess.SubprocessError):
                    health = {'ok':False,'reason':'health_failed'}
                sessions.append({'session':path.stem,'health':health})
                if not health.get('ok'):
                    findings.append({'kind':'motion_session_health','session':path.stem,'action':'restore_verified_backup_or_review_source; no automatic reset'})
    forge_health = None
    if report['suite']['ok']:
        try:
            probe = subprocess.run(module_command('forge',data,['health']),capture_output=True,text=True,timeout=30,check=False)
            forge_health = json.loads(probe.stdout)
            if not isinstance(forge_health,dict) or (probe.returncode != 0 and forge_health.get('ok') is not False):
                raise ValueError('invalid_forge_health')
        except (ValueError,OSError,subprocess.SubprocessError):
            forge_health = {'ok':False,'reason':'health_failed'}
        if not forge_health.get('ok'):
            findings.append({'kind':'forge_ledger_health','action':'restore_verified_backup_or_review_ledger; no automatic reset'})
        elif forge_health.get('review_required'):
            findings.append({'kind':'forge_operation_review','count':forge_health['review_required'],'action':'reconcile_recorded_outcomes; no automatic replay'})
    return {'schema_version': 1, 'observed_at': datetime.now(timezone.utc).isoformat(),
            'doctor': report, 'collections': collections, 'motion_sessions':sessions, 'forge_ledger':forge_health, 'findings': findings,
            'autonomous_source_mutations': 0, 'derived_repairs':repairs,
            'heuristics': ['rebuild_query_graph_from_current_records', 'invalidate_changed_embeddings',
                           'reject_stale_checkpoints', 'never_replay_ambiguous_effects',
                           'pin_provider_revisions', 'propose_improvements_against_holdout_evidence']}


def checked_file(path, root=None, limit=32*1024*1024):
    path=Path(path).absolute()
    if (root is not None and not path.resolve().is_relative_to(root.resolve())) or any(p.is_symlink() for p in (path,*path.parents)) or not path.is_file():
        raise ValueError('unapproved_or_linked_evidence_file')
    with path.open('rb') as stream:
        content=stream.read(limit+1)
    if len(content)>limit: raise ValueError('evidence_file_limit')
    return content


def child_json(command):
    process=subprocess.run(command,check=False,capture_output=True,text=True,timeout=90)
    if process.returncode!=0:
        # Do not expose provider responses or private paths in a parent diagnostic.
        raise ValueError('selected_child_failed')
    return json.loads(process.stdout)


def selected_search(data, query, collections, archive_catalogues, limit):
    if not 1<=limit<=50 or not isinstance(query,str) or not query.strip() or len(query)>4096:
        raise ValueError('invalid_search_request')
    if not collections and not archive_catalogues: raise ValueError('explicit_search_scope_required')
    if len(collections)+len(archive_catalogues)>10 or len(set(collections))!=len(collections):
        raise ValueError('search_scope_limit_or_duplicates')
    scopes=[]
    for name in collections:
        if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}',name): raise ValueError('invalid_collection_name')
        database=data/'knowledge'/name/'state.sqlite3'
        if not database.is_file() or any(p.is_symlink() for p in (database,*database.parents)):
            raise ValueError('selected_collection_unavailable')
        result=child_json(module_command('knowledge',data,['--collection',name,'search',query,'--limit',str(limit)]))
        scopes.append({'scope':'knowledge:'+name,**result})
    if archive_catalogues:
        archive=ROOT/config()['modules']['archive']['path']
        archive_root=data/'aegisarchive'
        archive_data=archive_root.resolve()
        if (archive_root.is_symlink() or archive_root.is_junction() or not archive_root.is_dir()
                or not archive_data.is_relative_to(data.resolve())):
            raise ValueError('selected_archive_catalogue_unavailable')
        terms=list(dict.fromkeys(re.findall(r'[^\W_]+',query)))[:64]
        for catalogue in archive_catalogues:
            path=Path(catalogue).absolute()
            resolved=path.resolve()
            if (not resolved.is_relative_to(archive_data) or not path.is_file()
                    or any(p.is_symlink() or p.is_junction() for p in (path,*path.parents))):
                raise ValueError('selected_archive_catalogue_unavailable')
            # Use the Archive owner's current public eligibility rules. Never copy its contents into Knowledge.
            result=child_json([sys.executable,'-I','-B','-c',
                'import sys,json; sys.path.insert(0,sys.argv.pop(1)); from portable.document_search import SearchIndex; from portable.document_catalogue import Catalogue; c=Catalogue(sys.argv[1],read_only=True); hits=SearchIndex(c).search(sys.argv[2],limit=int(sys.argv[3])); print(json.dumps({"mode":"keyword","hits":[{k:v for k,v in h.items() if k not in ("text","locators")} | {"excerpt":h["text"][:1200]} for h in hits]})); c.close()',
                str(archive),str(resolved),' OR '.join('"'+term+'"' for term in terms),str(limit)]) if terms else {'mode':'keyword','hits':[]}
            scopes.append({'scope':'archive:'+resolved.relative_to(archive_data).as_posix(),**result})
    return {'scopes':scopes,'ranking':'per_scope_not_cross_corpus_calibrated','external_effects':False}


def verified_motion(data, motion_receipt):
    raw=checked_file(motion_receipt,limit=65536)
    receipt=evidence_json(raw)
    names={'events.json','report.json','events.ocel.json','events.xes'}
    if not isinstance(receipt,dict) or receipt.get('status')!='complete' or not isinstance(receipt.get('sha256'),dict) or set(receipt['sha256'])!=names:
        raise ValueError('complete_motion_receipt_required')
    run=Path(receipt['directory']).absolute()
    if run.parent!=(data/'motion').absolute() or not run.is_dir() or any(p.is_symlink() for p in (run,*run.parents)):
        raise ValueError('motion_run_outside_selected_data')
    files={name:checked_file(run/name,data/'motion') for name in names}
    if any(hashlib.sha256(content).hexdigest()!=receipt['sha256'][name] for name,content in files.items()):
        raise ValueError('motion_receipt_hash_mismatch')
    report=evidence_json(files['report.json'])
    if report.get('schema_version')!='aegis-motion/1' or not isinstance(report.get('tasks'),list) or len(report['tasks'])>1000:
        raise ValueError('motion_report_schema_or_task_limit')
    return run,receipt,report,evidence_json(files["events.json"]),hashlib.sha256(raw).hexdigest()


def knowledge_dependencies(values):
    if not isinstance(values, (list,tuple)) or len(values) > 100:
        raise ValueError('invalid_knowledge_dependencies')
    result=[]
    for value in values:
        if not isinstance(value,str) or not re.fullmatch(r'[0-9a-f]{64}:[0-9a-f]{64}',value):
            raise ValueError('invalid_knowledge_dependency')
        identifier, revision = value.split(':')
        result.append({'id':identifier,'revision':revision})
    if len({item['id'] for item in result}) != len(result):
        raise ValueError('duplicate_knowledge_dependency')
    return result


def index_evidence(data, collection, observed_at, motion_receipt=None, forge_plan_id=None, knowledge_refs=()):
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}',collection): raise ValueError('invalid_collection_name')
    dependencies=knowledge_dependencies(knowledge_refs)
    records=[]
    if motion_receipt:
        run,receipt,report,_,receipt_hash=verified_motion(data,motion_receipt)
        # Copy only selected observational summaries, not raw actor logs or source material.
        source='motion:'+run.name+':'+receipt['sha256']['report.json']
        provenance={'producer':'aegis-motion','source_revision':receipt['sha256']['report.json'],
                    'receipt_sha256':receipt_hash,'basis':'operator_selected_local_hashes_not_signed'}
        if dependencies: provenance['dependencies']=dependencies
        for task in report['tasks']:
            metrics={key:task[key] for key in ('elapsed_seconds','active_seconds','idle_seconds','waiting_seconds','unknown_seconds','paused_seconds')}
            key=hashlib.sha256(json.dumps([source,task['task']],sort_keys=True).encode()).hexdigest()
            records.append({'id':key,'kind':'note','uri':(run/'report.json').as_uri()+'#'+key,
                'title':str(task['label'])[:4096], 'text':json.dumps({'task_label':task['label'],'status':task.get('status','complete'),
                    'metrics':metrics,'basis':'observational_not_causal'},sort_keys=True),
                'metadata':{'producer':'aegis-motion','artifact_sha256':receipt['sha256']['report.json'],'task_id':task['task'],'case_id':task['case'],'provenance':provenance},
                'edges':[{'source':key,'relation':'part_of_run','target':source}]})
        records.append({'id':'summary','kind':'note','uri':(run/'report.json').as_uri(),'title':'Motion run '+run.name,
                        'text':json.dumps({'event_count':report['event_count'],'global_active_seconds':report['global_active_seconds'],'scope':report['scope']},sort_keys=True),
                        'metadata':{'producer':'aegis-motion','artifact_sha256':receipt['sha256']['report.json'],'provenance':provenance},'edges':[{'source':source,'relation':'produced','target':source+':summary'}]})
        if 'reference_check' in report:
            check=report['reference_check']
            counts={key:check[key] for key in ('matched','deviated','not_assessable')}
            if any(type(n) is not int or not 0<=n<=1000 for n in counts.values()) or not re.fullmatch(r'[0-9a-f]{64}',check['reference_sha256']):
                raise ValueError('invalid_motion_reference_summary')
            records.append({'id':'sequence-comparison','kind':'note','uri':(run/'report.json').as_uri()+'#reference_check',
                            'title':'Motion reviewed sequence comparison','text':json.dumps({**counts,'basis':'explicit reviewed sequence comparison, observational not causal'},sort_keys=True),
                            'metadata':{'producer':'aegis-motion','artifact_sha256':receipt['sha256']['report.json'],'reference_sha256':check['reference_sha256'],'provenance':provenance},
                            'edges':[{'source':'sequence-comparison','relation':'part_of_run','target':source}]})
    else:
        if not isinstance(forge_plan_id,str) or not re.fullmatch(r'[0-9a-f]{64}',forge_plan_id): raise ValueError('invalid_forge_plan_id')
        event=child_json(module_command('forge',data,['receipt-event',forge_plan_id]))
        receipt=event['data']
        if event.get('specversion')!='1.0' or receipt.get('plan_id')!=forge_plan_id or not re.fullmatch(r'[0-9a-f]{64}',event['id']):
            raise ValueError('forge_receipt_invalid')
        source='forge:'+forge_plan_id
        summary={key:receipt[key] for key in ('plan_id','status','returncode','execution_attempted','started_at','finished_at','elapsed_seconds') if key in receipt}
        provenance={'producer':'aegis-forge','source_revision':event['id'],'receipt_sha256':event['id'],'basis':'operator_selected_local_hashes_not_signed'}
        if dependencies: provenance['dependencies']=dependencies
        records=[{'id':forge_plan_id,'kind':'note','uri':'urn:aegis:forge:'+forge_plan_id,'title':'Forge operation '+receipt['status'],
                  'text':json.dumps(summary,sort_keys=True),'metadata':{'producer':'aegis-forge','receipt_sha256':event['id'],'receipt_hash_basis':'canonical_receipt',
                      'provenance':provenance},'edges':[]}]
    result=ingest_evidence(data,collection,observed_at,source,records)
    return {**result,'producer':'motion' if motion_receipt else 'forge','source_data_mutated':False,'receipt_authentication':'local_operator_selected_not_signed'}


def ingest_evidence(data,collection,observed_at,source,records):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}",collection):raise ValueError("invalid_collection_name")
    batch={'schema_version':1,'source':source,'observed_at':observed_at,'cursor_before':None,'cursor_after':None,'records':records,'tombstones':[],
           'include_source_manifest':True}
    batch['batch_id']=hashlib.sha256(json.dumps(batch,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
    with tempfile.TemporaryDirectory(prefix='aegis-evidence-') as temporary:
        path=Path(temporary)/'tranche.json';path.write_text(json.dumps(batch,ensure_ascii=False),encoding='utf-8')
        result=child_json(module_command('knowledge',data,['--collection',collection,'import-batch',str(path)]))
    return result


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def archive_root():
    return ROOT / config()['modules']['archive']['path']


def archive_import(name):
    # Archive owns the provider and package verifier. No model loading at import.
    path = str(archive_root())
    if path not in sys.path:
        sys.path.insert(0, path)
    module=importlib.import_module('portable.' + name)
    if not Path(module.__file__).resolve().is_relative_to(archive_root()/'portable'):
        raise ValueError('unexpected_archive_provider_origin')
    return module


def verified_model_bundle(bundle, expected):
    """Explicit reviewed manifest + full Archive inventory, no automatic downloads."""
    root = Path(bundle).absolute()
    manifest = root / 'manifest.json'
    content = checked_file(manifest, limit=16*1024*1024)
    if not isinstance(expected, str) or not re.fullmatch('[0-9a-f]{64}', expected) or hashlib.sha256(content).hexdigest() != expected:
        raise ValueError('model_manifest_digest_mismatch')
    if root.resolve().is_relative_to(ROOT):
        raise ValueError('model_bundle_must_be_outside_application')
    package = archive_import('packaging').verify(root)
    if not package.get('files') or not isinstance(package.get('assets'), list) or not package['assets']:
        raise ValueError('complete_model_asset_manifest_required')
    if package != json.loads(content) or checked_file(manifest, limit=16*1024*1024) != content:
        raise ValueError('model_manifest_changed')
    # Include adapter bytes/config in the model identity; relocation does not invalidate it.
    fingerprint = canonical_hash({'manifest_sha256':expected,'adapter':sha256(archive_root()/'portable/gguf_embeddings.py'),
                                  'asset_loader':sha256(archive_root()/'portable/local_assets.py'),
                                  'normalization':sha256(archive_root()/'portable/intelligence.py'), 'profile':'bge_gguf_cls_v1'})
    return archive_import('intelligence').ManifestSnapshot(manifest, content), fingerprint


def models(bundle=None, expected=None):
    lock = archive_root() / 'portable/model-lock.json'
    result = {'schema_version':1, 'lock_sha256':sha256(lock), 'locked_models':json.loads(lock.read_text())['models'],
              'bundle_status':'not_selected','native_inference':'not_run','native_qualification':'not_established',
              'model_downloads':0,'shared_consumers':['archive','knowledge','motion','forge']}
    if bundle is not None:
        snapshot, fingerprint = verified_model_bundle(bundle, expected)
        manifest=json.loads(snapshot.content);assets=manifest['assets']
        if len({a['id'] for a in assets})!=len(assets):raise ValueError('duplicate_model_assets')
        result.update(bundle_status='inventory_verified_not_native_qualified',model_sha256=fingerprint,
                      available_asset_ids=sorted(a['id'] for a in assets),
                      available_asset_sha256={a['id']:manifest['files']['runtime/'+a['id']+'/'+a['entrypoint']]['sha256'] for a in assets})
    elif expected is not None:
        raise ValueError('model_bundle_required')
    return result


def embedding_fingerprint(fingerprint, device):
    if device not in ('cpu','metal'):raise ValueError('unsupported_model_device')
    return fingerprint if device=='cpu' else canonical_hash({'model':fingerprint,'embedding_device':device})


def open_embedder(manifest, *, threads=None, device='cpu'):
    return archive_import('gguf_embeddings').GGUFEmbedder(manifest, threads=threads, device=device)


def open_reranker(manifest, *, threads=None, device='cpu'):
    return archive_import('gguf_embeddings').GGUFReranker(manifest, threads=threads, device=device)


def physical_memory_gib():
    """A capacity observation, not a claim about memory currently available."""
    try:
        return os.sysconf('SC_PHYS_PAGES') * os.sysconf('SC_PAGE_SIZE') / 1024**3
    except (AttributeError, OSError, ValueError):
        return None


def model_plan(memory_budget_gib, threads, bundle=None, expected=None):
    """Compare explicit budgets to the existing engineering estimates; do not start anything."""
    if (type(memory_budget_gib) not in (int, float) or not math.isfinite(memory_budget_gib)
            or memory_budget_gib <= 0 or type(threads) is not int or not 1 <= threads <= 64):
        raise ValueError('invalid_model_resource_budget')
    total = physical_memory_gib()
    if total is not None and memory_budget_gib > total:
        raise ValueError('model_budget_exceeds_observed_physical_memory')
    inventory = models(bundle, expected)
    assets = set(inventory.get('available_asset_ids', []))
    asset_for = {'embeddings':'bge','transcription':'whisper_model', 'scout':'scout', 'general':'general', 'deep':'deep'}
    choices = []
    for model in inventory['locked_models']:
        asset = asset_for.get(model['role'])
        runtime = {'embeddings':'llama_server','transcription':'whisper'}.get(model['role'],'llama')
        reasons = []
        if total is None: reasons.append('physical_memory_unknown')
        if model['recommended_ram_gib'] > memory_budget_gib: reasons.append('estimate_exceeds_budget')
        if bundle is None: reasons.append('no_verified_bundle_selected')
        elif asset not in assets: reasons.append('model_asset_not_in_verified_bundle')
        elif runtime not in assets: reasons.append('model_runtime_not_in_verified_bundle')
        else:
            locked=[entry['sha256'] for entry in model['files'] if entry['path'].endswith(('.gguf','.bin'))]
            if len(locked)!=1 or inventory['available_asset_sha256'][asset]!=locked[0]:
                reasons.append('model_asset_does_not_match_lock')
        choices.append({'role':model['role'],'repo':model['repo'],'asset_id':asset,'runtime_asset_id':runtime,
                        'estimated_ram_gib':model['recommended_ram_gib'],'eligible_for_review':not reasons,'reasons':reasons})
    return {'physical_memory_gib':total,'memory_budget_gib':memory_budget_gib,'threads':threads,
            'models':choices,'basis':'single_model_engineering_estimates_not_free_memory_or_runtime_qualification',
            'accelerator':'not_probed','unprofiled_reranker':'reranker' in assets,
            'automatic_install_or_promotion':False,'external_effects':False}


@contextmanager
def selected_collections(data, names, *, read_only=True):
    if not names or len(names) > 10 or len(set(names)) != len(names):
        raise ValueError('explicit_unique_collection_scope_required')
    owner = module_owner('knowledge')
    with ExitStack() as stack:
        result = []
        for name in names:
            if not isinstance(name,str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}',name):
                raise ValueError('invalid_collection_name')
            db = data/'knowledge'/name/'state.sqlite3'
            if not db.is_file() or any(p.is_symlink() for p in (db,*db.parents)):
                raise ValueError('selected_collection_unavailable')
            probe = owner.Collection(data,name,archive_root(),read_only=True)
            try:
                if not probe.health()['ok']:raise ValueError('selected_collection_health_failed')
            finally:probe.close()
            collection = owner.Collection(data,name,archive_root(),read_only=read_only)
            stack.callback(collection.close)
            if not collection.health()['ok']:
                raise ValueError('selected_collection_health_failed')
            result.append((name,collection))
        yield result



def model_embed(data, collections, bundle, expected, threads=None, device='cpu'):
    manifest, fingerprint = verified_model_bundle(bundle, expected)
    fingerprint=embedding_fingerprint(fingerprint,device)
    with selected_collections(data,collections,read_only=False) as selected:
        options={}
        if threads is not None:options['threads']=threads
        if device!='cpu':options['device']=device
        provider = open_embedder(manifest,**options)
        with provider as encoder:
            # One managed model process per invocation. No shared cross-scope vector cache.
            result = [{'collection':name, **c.embed(encoder=encoder, model=fingerprint)} for name,c in selected]
    return {'collections':result,'model_sha256':fingerprint,'embedding_device':device,'native_qualification':'not_established_by_invocation'}


def model_search(data, query, collections, bundle, expected, limit=10, threads=None, device='cpu'):
    manifest, fingerprint = verified_model_bundle(bundle, expected)
    fingerprint=embedding_fingerprint(fingerprint,device)
    with selected_collections(data,collections) as selected:
        options={}
        if threads is not None:options['threads']=threads
        if device!='cpu':options['device']=device
        provider = open_embedder(manifest,**options)
        with provider as encoder:
            scopes = [{'scope':'knowledge:'+name,**c.search(query,limit,encoder=encoder,model=fingerprint)} for name,c in selected]
    return {'scopes':scopes,'model_sha256':fingerprint,'embedding_device':device,'ranking':'per_scope_not_cross_corpus_calibrated','external_effects':False}


def validate_rerank_request(query, min_score):
    if (not isinstance(query,str) or not query.strip() or len(query)>4096
            or (min_score is not None and (type(min_score) not in (int,float) or not math.isfinite(min_score)))):
        raise ValueError('invalid_rerank_request')


def rerank_candidates(collection, query, hits, reranker, *, limit=10, min_score=None):
    """Reorder current search candidates only, retaining their Knowledge identities."""
    validate_rerank_request(query,min_score)
    if type(limit) is not int or not 1 <= limit <= 50 or not isinstance(hits,list) or len(hits)>50:
        raise ValueError('invalid_rerank_request')
    before = collection.active()
    if len({h['id'] for h in hits}) != len(hits): raise ValueError('duplicate_rerank_candidate')
    documents = []
    for hit in hits:
        record = before.get(hit['id'])
        if record is None or record['revision'] != hit['revision']:
            raise ValueError('rerank_candidate_not_current')
        text = record['title'] + '\n' + record['text']
        documents.append(text[:1600])
    scores = reranker.rerank(query,documents) if documents else []
    if (not isinstance(scores,list) or len(scores)!=len(hits)
            or any(not isinstance(row,dict) or set(row)!={'index','score'} or type(row['index']) is not int
                   or not 0<=row['index']<len(hits) or type(row['score']) not in (int,float)
                   or not math.isfinite(row['score']) for row in scores)
            or len({row['index'] for row in scores})!=len(hits)):
        raise ValueError('invalid_reranker_response')
    ordered = sorted(scores,key=lambda row:(-row['score'],row['index']))
    ranked = []
    for row in ordered:
        if min_score is not None and row['score'] < min_score: continue
        hit = hits[row['index']]
        record = before[hit['id']]
        ranked.append({**hit,'retrieval_score':hit['score'],'score':row['score'],
                       'reranker_input_truncated':len(record['title']+'\n'+record['text'])>1600})
    after = collection.active(metadata_only=True)
    if {key:value['revision'] for key,value in before.items()} != {key:value['revision'] for key,value in after.items()}:
        raise ValueError('records_changed_during_reranking')
    return {'hits':ranked[:limit], 'candidate_count':len(hits), 'abstained':not ranked,
            'threshold':min_score,'threshold_basis':'caller_supplied_uncalibrated' if min_score is not None else 'none_not_calibrated',
            'scores':'model_logits_not_probabilities','external_effects':False}


def model_rerank(data, query, collection, bundle, expected, limit=10, candidate_limit=20, threads=None, min_score=None, device='cpu', embedding_device='cpu'):
    if type(candidate_limit) is not int or not 1 <= candidate_limit <= 50 or type(limit) is not int or not 1 <= limit <= candidate_limit:
        raise ValueError('invalid_rerank_limits')
    validate_rerank_request(query,min_score)
    if device not in ('cpu','metal'):raise ValueError('unsupported_model_device')
    manifest, fingerprint = verified_model_bundle(bundle, expected)
    fingerprint=embedding_fingerprint(fingerprint,embedding_device)
    with selected_collections(data,[collection]) as selected:
        c=selected[0][1]
        options={}
        if threads is not None:options['threads']=threads
        if embedding_device!='cpu':options['device']=embedding_device
        provider=open_embedder(manifest,**options)
        with provider as encoder:
            hits=c.search(query,candidate_limit,graph=False,encoder=encoder,model=fingerprint)['hits']
        options={}
        if threads is not None:options['threads']=threads
        if device!='cpu':options['device']=device
        provider=open_reranker(manifest,**options)
        with provider as reranker:
            result=rerank_candidates(c,query,hits,reranker,limit=limit,min_score=min_score)
    return {'scope':'knowledge:'+collection,'model_sha256':fingerprint,'embedding_device':embedding_device,'reranker_device':device,**result}


def model_generate(bundle, expected, consumer, tier, prompt_file, allow_commandline_prompt):
    # Current Archive adapter uses argv; make the confidentiality limitation explicit.
    if not allow_commandline_prompt:
        raise ValueError('non_sensitive_commandline_prompt_acknowledgement_required')
    prompt = checked_file(prompt_file, limit=8192).decode('utf-8')
    if not prompt.strip() or '\x00' in prompt:
        raise ValueError('invalid_prompt')
    manifest, fingerprint = verified_model_bundle(bundle, expected)
    started = time.monotonic()
    output = archive_import('intelligence').LocalTools(manifest).generate(prompt,tier)
    return {'consumer':consumer,'tier':tier,'bundle_fingerprint':fingerprint,'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),
            'text':output,'elapsed_seconds':time.monotonic()-started,'basis':'unreviewed_model_output_not_execution_authority',
            'native_qualification':'not_established_by_invocation','external_effects':False}


def graph(data, collections, archive_catalogues=(), archive_query=None, links=None, expected=None):
    """Current selected records, not a duplicate graph database or implicit cross-scope join."""
    if len(collections)+len(archive_catalogues)>10 or len(set(map(str,archive_catalogues)))!=len(archive_catalogues):raise ValueError('graph_scope_limit_or_duplicates')
    nodes, relationships, unresolved = {}, [], 0
    if collections:
        with selected_collections(data,collections) as selected:
            for name,c in selected:
                records = c.active(metadata_only=True)
                aliases = {}
                for key,r in records.items():
                    identifier = 'urn:aegis:knowledge:'+name+':'+key
                    meta = r.get('metadata',{})
                    kind = {'file':'document','email':'correspondence','calendar':'meeting','note':'note'}[r['kind']]
                    if meta.get('producer') == 'aegis-motion': kind = 'task' if meta.get('task_id') else 'process_evidence'
                    elif meta.get('producer') == 'aegis-forge': kind = 'execution_receipt'
                    elif meta.get('producer') == 'aegis-workbench' and meta.get('entity_type') == 'repository': kind = 'repository'
                    nodes[identifier] = {'id':identifier,'revision':r['revision'],'scope':'knowledge:'+name,'type':kind,'uri':r['uri'],'title':r['title']}
                    if isinstance(meta.get('provenance'),dict):
                        nodes[identifier]['provenance'] = meta['provenance']
                    for alias in {key,r['id'],r['uri']}:
                        aliases.setdefault(alias,set()).add(identifier)
                # A case identifier is scoped to its producing Motion report, not matched by label.
                for key,r in records.items():
                    identifier = 'urn:aegis:knowledge:'+name+':'+key
                    meta = r.get('metadata',{})
                    if nodes[identifier]['type']=='task' and isinstance(meta.get('case_id'),str) and isinstance(meta.get('artifact_sha256'),str):
                        case = 'urn:aegis:case:'+name+':'+canonical_hash([meta['artifact_sha256'],meta['case_id']])
                        nodes[case] = {'id':case,'revision':meta['artifact_sha256'],'scope':'knowledge:'+name,'type':'process_instance','uri':r['uri'].split('#',1)[0],'title':meta['case_id']}
                        relationships.append({'source':identifier,'target':case,'relation':'part_of_case','evidence':identifier,'basis':'source_metadata'})
                    for edge in r.get('edges',[]):
                        a,b = aliases.get(edge['source'],set()),aliases.get(edge['target'],set())
                        if len(a)==len(b)==1:
                            relationships.append({'source':next(iter(a)),'target':next(iter(b)),'relation':edge['relation'],'evidence':identifier,'basis':'source_metadata'})
                        else: unresolved += 1
    if archive_catalogues:
        if not archive_query:
            raise ValueError('explicit_archive_query_required')
        for scope in selected_search(data,archive_query,[],archive_catalogues,50)['scopes']:
            for hit in scope['hits']:
                identifier = 'urn:aegis:archive:'+canonical_hash([scope['scope'],hit['derivative_id']])
                nodes[identifier] = {'id':identifier,'revision':hit['revision_id'],'scope':scope['scope'],'type':'archived_document',
                                     'uri':hit['original']['url'],'title':hit['original']['url']}
    if not collections and not archive_catalogues:
        raise ValueError('explicit_graph_scope_required')
    if links:
        content = checked_file(links,limit=1024*1024)
        if hashlib.sha256(content).hexdigest()!=expected:
            raise ValueError('reviewed_links_digest_mismatch')
        doc = json.loads(content)
        if not isinstance(doc,dict) or doc.get('schema_version')!=1 or not isinstance(doc.get('links'),list) or len(doc['links'])>1000:
            raise ValueError('invalid_reviewed_links')
        def endpoint(ref):
            if (not isinstance(ref,dict) or set(ref)!={'id','revision'}
                    or any(not isinstance(value,str) or not value.strip() for value in ref.values())
                    or ref['id'] not in nodes or nodes[ref['id']]['revision']!=ref['revision']):
                raise ValueError('reviewed_link_endpoint_not_current')
            return ref['id']
        for link in doc['links']:
            if (not isinstance(link,dict) or set(link)!={'source','target','relation','evidence'}
                    or not isinstance(link['relation'],str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}',link['relation'])):
                raise ValueError('invalid_reviewed_link')
            relationships.append({'source':endpoint(link['source']),'target':endpoint(link['target']),'relation':link['relation'],
                                  'evidence':endpoint(link['evidence']),'basis':'explicit_reviewed_manifest','manifest_sha256':expected})
    elif expected is not None:
        raise ValueError('reviewed_links_file_required')
    if len(nodes)>10000 or len(relationships)>20000:
        raise ValueError('graph_scope_limit')
    # Evidence node contains the exact source revision. Unresolved names are not promoted to entities.
    return {'schema_version':1,'nodes':list(nodes.values()),'links':relationships,'unresolved_source_edges':unresolved,
            'basis':'selected_current_record_revisions_and_explicit_reviewed_links_not_inferred_truth','snapshot_scope':'per_collection_observation_not_global_atomic_snapshot','observed_at':datetime.now(timezone.utc).isoformat(),'external_effects':False}


def graph_jsonld(result):
    # Local context only. The domain vocabulary is Aegis-specific; PROV is used for derivation.
    context={'prov':'http://www.w3.org/ns/prov#','aegis':'urn:aegis:vocab:'}
    nodes=[{'@id':node['id'],'@type':['prov:Entity','aegis:'+node['type']],
            **{'aegis:'+k:v for k,v in node.items() if k not in ('id','type')}} for node in result['nodes']]
    for link in result['links']:
        nodes.append({'@id':'urn:aegis:relation:'+canonical_hash(link),'@type':'prov:Entity',
                      'aegis:source':{'@id':link['source']},'aegis:target':{'@id':link['target']},
                      'aegis:relation':link['relation'],'aegis:basis':link['basis'],
                      'prov:wasDerivedFrom':{'@id':link['evidence']},
                      **({'aegis:manifestSha256':link['manifest_sha256']} if 'manifest_sha256' in link else {})})
    return {'@context':context,'@graph':nodes,'aegis:observedAt':result['observed_at'],'aegis:basis':result['basis']}


def benchmark(data, collection, cases_file, limit, bundle=None, expected=None):
    """Single-scope labelled evaluation, same rank basis for lexical and model paths."""
    content = checked_file(cases_file,limit=1024*1024)
    doc = evidence_json(content)
    if type(doc.get('schema_version')) is not int or doc['schema_version']!=1 or not isinstance(doc.get('cases'),list) or not 1<=len(doc['cases'])<=100 or not 1<=limit<=50:
        raise ValueError('invalid_benchmark_cases')
    if bundle is None and expected is not None: raise ValueError('model_bundle_required')
    with selected_collections(data,[collection]) as selected, ExitStack() as stack:
        c=selected[0][1]
        before = c.active(metadata_only=True)
        corpus = canonical_hash(sorted((k,v['revision']) for k,v in before.items()))
        uri_counts = Counter(v['uri'] for v in before.values())
        encoder, fingerprint = None,None
        if bundle is not None:
            manifest,fingerprint=verified_model_bundle(bundle,expected)
            encoder=stack.enter_context(open_embedder(manifest))
        results=[]
        for case in doc['cases']:
            gold=case.get('expected_uris')
            if (not isinstance(gold,list) or not gold or len(gold)>100 or any(not isinstance(uri,str) or uri_counts[uri]!=1 for uri in gold)
                    or len(gold)!=len(set(gold))): raise ValueError('benchmark_gold_must_be_unique_current_uri')
            start=time.monotonic();hit=c.search(case['query'],limit,graph=False,encoder=encoder,model=fingerprint)
            elapsed=time.monotonic()-start
            ranks=[i for i,row in enumerate(hit['hits'],1) if row['uri'] in gold and row['basis']=='ranked']
            results.append({'case_index':len(results)+1,'recall':len(ranks)/len(gold),
                            'reciprocal_rank':1/ranks[0] if ranks else 0,'elapsed_seconds':elapsed})
        if corpus!=canonical_hash(sorted((k,v['revision']) for k,v in c.active(metadata_only=True).items())):
            raise ValueError('benchmark_corpus_changed')
    return {'schema_version':1,'collection':collection,'cases_sha256':hashlib.sha256(content).hexdigest(),'corpus_sha256':corpus,
            'provider':'archive_gguf_hybrid' if encoder else 'sqlite_fts5','model_sha256':fingerprint,'k':limit,'cases':len(results),
            'recall_at_k':statistics.mean(r['recall'] for r in results),'mrr_at_k':statistics.mean(r['reciprocal_rank'] for r in results),
            'median_elapsed_seconds':statistics.median(r['elapsed_seconds'] for r in results),'per_case':results,
            'retrieval_owner_sha256':sha256(ROOT/config()['modules']['knowledge']['path']/'knowledge.py'),
            'qualification':'operator_labelled_evaluation_not_automatic_promotion'}


def benchmark_compare(baseline_file, candidate_file):
    reports=[evidence_json(checked_file(path,limit=1024*1024)) for path in (baseline_file,candidate_file)]
    return benchmark_compare_reports(*reports)


def benchmark_compare_reports(a, b):
    """Recompute aggregate and paired-case changes for one frozen retrieval scope."""
    keys=('schema_version','collection','cases_sha256','corpus_sha256','k','cases')
    if (not isinstance(a,dict) or not isinstance(b,dict) or any(a[k]!=b[k] for k in keys) or
            any(type(report['schema_version']) is not int for report in (a,b)) or a['schema_version']!=1):
        raise ValueError('benchmark_comparison_scope_changed')
    def metrics(report):
        rows=report['per_case']
        if (type(report['cases']) is not int or not 1<=report['cases']<=100 or not isinstance(rows,list) or
                len(rows)!=report['cases'] or type(report['k']) is not int or not 1<=report['k']<=50 or
                not isinstance(report['collection'],str) or not report['collection'] or
                any(not isinstance(report[k],str) or not re.fullmatch(r'[0-9a-f]{64}',report[k])
                    for k in ('cases_sha256','corpus_sha256'))):
            raise ValueError('invalid_benchmark_report')
        numbered=['case_index' in row for row in rows if isinstance(row,dict)]
        if len(numbered)!=len(rows) or (any(numbered) and not all(numbered)):
            raise ValueError('invalid_benchmark_rows')
        for index,row in enumerate(rows,1):
            if all(numbered) and (type(row['case_index']) is not int or row['case_index']!=index):
                raise ValueError('benchmark_case_order_changed')
            if any(not valid_metric(row[k],1) for k in ('recall','reciprocal_rank')) or not valid_metric(row['elapsed_seconds']):
                raise ValueError('invalid_benchmark_metrics')
        derived=[statistics.mean(row['recall'] for row in rows),statistics.mean(row['reciprocal_rank'] for row in rows),statistics.median(row['elapsed_seconds'] for row in rows)]
        supplied=[report[k] for k in ('recall_at_k','mrr_at_k','median_elapsed_seconds')]
        if not all(map(valid_metric,supplied)) or derived!=supplied:
            raise ValueError('benchmark_summary_mismatch')
        return derived,rows,all(numbered)
    x,ar,an=metrics(a);y,br,bn=metrics(b)
    regressed=sum(after['recall']<before['recall'] or after['reciprocal_rank']<before['reciprocal_rank']
                  for before,after in zip(ar,br,strict=True))
    return {'schema_version':1,'baseline_sha256':canonical_hash(a),'candidate_sha256':canonical_hash(b),
            'recall_change':y[0]-x[0],'mrr_change':y[1]-x[1],'median_latency_change_seconds':y[2]-x[2],
            'baseline_median_latency_seconds':x[2],'candidate_median_latency_seconds':y[2],
            'regressed_cases':regressed,'case_identity':'explicit_ordinal' if an and bn else 'legacy_frozen_order',
            'no_relevance_regression':y[0]>=x[0] and y[1]>=x[1] and regressed==0, 'automatic_promotion':False,
            'basis':'operator_supplied_reports_same_label_set_and_corpus; latency_is_observed_not_a_statistical_test'}


def dashboard(data, output, collections=()):
    """Portable, local, read-only HTML snapshot. No server or action endpoint."""
    path = Path(output).absolute()
    if path.resolve().is_relative_to(ROOT) or any(p.is_symlink() for p in (path,*path.parents)) or path.exists():
        raise ValueError('dashboard_new_output_outside_application_required')
    report = maintain(data)
    selected = graph(data,collections) if collections else {'nodes':[],'links':[]}
    stats = Counter(n['type'] for n in selected['nodes'])
    revisions = report['doctor']['suite']['revisions']
    def card(name,subtitle,detail,commands):
        return '<section><h2>'+html.escape(name)+'</h2><p>'+html.escape(subtitle)+'</p><p class="metric">'+html.escape(detail)+'</p><details><summary>Local commands</summary><pre>'+html.escape(commands)+'</pre></details></section>'
    cards = [card('Archive','Preserve and verify','Pinned '+str(revisions.get('archive','unknown'))[:12],'run archive -- --help'),
             card('Knowledge','Selected information and relationships',f"{len(selected['nodes'])} nodes · {len(selected['links'])} links",'search QUERY --collection NAME\ngraph --collection NAME\nmodels'),
             card('Motion','Observation and process evidence',f"{len(report['motion_sessions'])} recording ledgers checked",'run motion -- --help'),
             card('Forge','Reviewed local execution',f"{(report.get('forge_ledger') or {}).get('operations',0)} operations recorded",'run forge -- doctor\nrun forge -- --help')]
    findings = ''.join('<li>'+html.escape(str(f['kind']))+'</li>' for f in report['findings']) or '<li>No reported maintenance findings</li>'
    counts = ''.join('<li>'+html.escape(k)+': '+str(v)+'</li>' for k,v in sorted(stats.items())) or '<li>No collections selected</li>'
    document = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>AegisWorkbench</title><style>body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f1f5f9;color:#172334}main{max-width:1050px;margin:auto;padding:28px}h1{margin-bottom:0}header p{margin-top:4px;color:#42566b}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:16px}section{background:white;border:1px solid #cbd5e1;border-radius:10px;padding:18px}h2{font-size:1.2rem;margin-top:0}.metric{font-weight:600}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.85rem}summary{cursor:pointer}footer{margin-top:20px;font-size:.9rem;color:#42566b}</style><main><header><h1>AegisWorkbench</h1><p>Local evidence, process intelligence and reviewed execution</p></header><p>Read-only snapshot · '''+html.escape(report['observed_at'])+''' · Native qualification not established</p><div class="grid">'''+''.join(cards)+'''</div><h2>Selected graph coverage</h2><ul>'''+counts+'''</ul><h2>Maintenance</h2><ul>'''+findings+'''</ul><footer>Run commands explicitly in the trusted terminal. This report never runs operations, loads network assets or includes raw document contents. Recreate it to refresh.</footer></main></html>'''
    with path.open('x',encoding='utf-8') as stream:stream.write(document)
    return {'output':str(path),'sha256':sha256(path),'mode':'read_only_snapshot','external_effects':False,'native_qualification':'not_established'}


def module_owner(name):
    entry=config()['modules'][name]
    spec=importlib.util.spec_from_file_location('aegis_'+name+'_owner',ROOT/entry['path']/entry['entrypoint'])
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


VIEW_INPUTS = ('suite.json', 'workbench.py', 'modules/aegis-knowledge/knowledge.py',
               'modules/aegis-forge/forge.py', 'modules/aegis-forge/file_effects.py')
VIEW_WORKER = "import runpy,sys; runpy.run_path('workbench.py')['_view_effect'](*sys.argv[1:])"


def view_path(data, view_id):
    if not isinstance(view_id, str) or not re.fullmatch('[0-9a-f]{64}', view_id):
        raise ValueError('invalid_view_digest')
    return data_root(data) / ('view-' + view_id + '.json')


def view_plan(data, name, view_id):
    forge = module_owner('forge')
    path = view_path(data, view_id)
    with selected_collections(data, [name]) as selected:
        selected[0][1].current_view(view_id)
    # Only the operator's scope and a checked digest cross the command boundary.
    argv = [sys.executable, '-I', '-B', '-c', VIEW_WORKER, str(path.parent), name, view_id]
    plan = forge.make_effect_plan(ROOT, argv, path, view_id, VIEW_INPUTS, ledger_root=data)
    if plan['destination']['before']['state'] != 'absent':
        raise ValueError('saved_view_exists')
    if forge.plan_receipt(plan, data) is not None:
        raise ValueError('view_plan_already_recorded_inspect_original_receipt')
    forge.preflight_plan(plan, data)
    return plan


def _view_effect(root, name, view_id, removal=None):
    """Fixed Forge subprocess. No free-form destination, payload or source action."""
    data = data_root(root)
    if data != Path(root):
        raise ValueError('view_data_root_changed')
    path = view_path(data, view_id)
    if removal is not None:
        # Allow removal after withdrawal without reopening withdrawn records.
        effects = module_owner('forge').file_effects
        parent, current = effects.snapshot(path)
        if current.get('sha256') != view_id or canonical_hash([parent, current]) != removal:
            raise ValueError('saved_view_changed')
        path.unlink()
        return
    with selected_collections(data, [name]) as selected:
        collection = selected[0][1]
        collection.db.execute('BEGIN')
        descriptor = collection.current_view(view_id)
        raw = json.dumps(descriptor, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
        if hashlib.sha256(raw).hexdigest() != view_id:
            raise ValueError('saved_view_changed')
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0)
        with os.fdopen(os.open(path, flags, 0o600), 'wb') as stream:
            stream.write(raw)


def read_view(data, name, view_id):
    path = view_path(data, view_id)
    if module_owner('forge').file_effects.snapshot(path)[1].get('sha256') != view_id:
        raise ValueError('saved_view_missing_or_changed')
    with selected_collections(data, [name]) as selected:
        collection = selected[0][1]
        collection.db.execute('BEGIN')
        view = collection.current_view(view_id)
        records = collection.active(metadata_only=True)
        return {'view_sha256':view_id, 'collection':name, 'items':[
            {k:records[key][k] for k in ('record_id', 'revision', 'uri', 'title')}
            for key in view['revisions']]}


def undo_view_plan(data, original, assessment, expected, reviewer, reason, owned, reconciled, idle):
    forge = module_owner('forge')
    forge.validate_plan(original)
    if original['schema_version'] != 3 or not isinstance(assessment, dict):
        raise ValueError('original_saved_view_plan_required')
    target = original['destination']
    view_id = target['after'].get('sha256')
    path = view_path(data, view_id)
    argv = original['argv']
    if (original['workspace'] != str(ROOT) or target['path'] != str(path)
            or target['before']['state'] != 'absent' or original['lineage'] is not None
            or argv[1:6] != ['-I', '-B', '-c', VIEW_WORKER, str(path.parent)]
            or len(argv) != 8 or argv[-1] != view_id or assessment.get('source_status') != 'succeeded'):
        raise ValueError('original_saved_view_plan_required')
    removal = canonical_hash([target['parent'], assessment['observed']])
    return forge.make_compensation_plan(original, assessment, expected, reviewer, reason,
            [sys.executable, *argv[1:], removal], VIEW_INPUTS, data_root=data,
            attest_effect_owned=owned, attest_effects_reconciled=reconciled, attest_no_inflight=idle)


def index_repository(data, collection, workspace, observed_at, executable='git', knowledge_refs=()):
    path=Path(workspace).absolute()
    if not path.is_dir() or any(p.is_symlink() for p in (path,*path.parents)) or path.resolve().is_relative_to(ROOT):
        raise ValueError('explicit_external_repository_root_required')
    review=child_json(module_command('forge',data,['review-workspace','--workspace',str(path),'--executable',executable]))
    head=review['head']
    if not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})',head): raise ValueError('invalid_repository_revision')
    # Store exact selected checkout revision, not code, remote URLs, diff or file names.
    source='repository:'+canonical_hash(path.as_uri())
    provenance={'producer':'aegis-workbench','source_revision':head,'basis':'operator_selected_local_hashes_not_signed'}
    dependencies=knowledge_dependencies(knowledge_refs)
    if dependencies: provenance['dependencies']=dependencies
    record={'id':'repository','kind':'note','uri':path.as_uri(),'title':'Repository '+path.name,
            'text':json.dumps({'head':head,'changed_entries':review['changed_entries'],'detached':review['detached']},sort_keys=True),
            'metadata':{'producer':'aegis-workbench','entity_type':'repository','commit':head,'basis':'observed_checkout_snapshot',
                        'provenance':provenance},'edges':[]}
    return {**ingest_evidence(data,collection,observed_at,source,[record]),'repository_commit':head,'source_data_mutated':False}


def motion_task(data, receipt_path, task_id):
    run, receipt, report, effective, receipt_hash = verified_motion(data,receipt_path)
    owner=module_owner('motion')
    events,_=owner.prepare(effective)
    checked=owner.analyse(events,effective.get('snapshot_at'))
    if checked['tasks']!=report['tasks']:
        raise ValueError('motion_report_task_metrics_disagree')
    rows=[r for r in checked['tasks'] if r['task']==task_id]
    if len(rows)!=1 or rows[0].get('status','complete')!='complete' or rows[0]['case'] in checked.get('censored_cases',[]):
        raise ValueError('complete_observed_task_and_case_required')
    row=rows[0]
    relevant=[e for e in events if e.get('task')==task_id]
    start=[e['at'] for e in relevant if e['kind']=='task_start'];end=[e['at'] for e in relevant if e['kind']=='task_complete']
    if len(start)!=1 or len(end)!=1 or not any(e['kind']=='observation' for e in relevant):
        raise ValueError('observed_task_lifecycle_required')
    if any(e['source']=='forge-receipt' for e in relevant):raise ValueError('automated_attempt_is_not_business_task')
    return {'receipt_sha256':receipt_hash,'report_sha256':receipt['sha256']['report.json'],'task':task_id,'case':row['case'],'label':row['label'],
            'start':start[0],'end':end[0],**{key:row[key] for key in ('elapsed_seconds','active_seconds','unknown_seconds','waiting_seconds','paused_seconds','idle_seconds')}}


def intervention_propose(data, before_receipt, task, plan_path, minimum):
    if not math.isfinite(minimum) or minimum<0:raise ValueError('invalid_timing_criterion')
    baseline=motion_task(data,before_receipt,task)
    if baseline['elapsed_seconds']<=0 or minimum>baseline['elapsed_seconds']:
        raise ValueError('invalid_baseline_or_timing_criterion')
    forge=module_owner('forge')
    plan=json.loads(checked_file(plan_path,limit=1024*1024),object_pairs_hook=forge.unique_pairs)
    forge.preflight_plan(plan,data)
    # A prospective comparison is not an execution authorization. Reject already attempted plans.
    if forge.lookup_receipt(plan['plan_id'],data) is not None:
        raise ValueError('intervention_plan_already_recorded')
    proposal={'schema_version':1,'baseline':baseline,'before_receipt':str(Path(before_receipt).absolute()),'plan_id':plan['plan_id'],
              'created_at':datetime.now(timezone.utc).isoformat(),'min_reduction_seconds':minimum,
              'execution_authorized':False,'criterion':'elapsed_reduction_and_no_increase_in_unknown_time',
              'basis':'prospective_descriptive_comparison_not_causal'}
    return {**proposal,'proposal_id':canonical_hash(proposal)}


def intervention_evaluate(data, proposal_file, expected, after_receipt, after_task):
    proposal=json.loads(checked_file(proposal_file,limit=1024*1024));identifier=proposal.pop('proposal_id',None)
    if identifier!=expected or canonical_hash(proposal)!=expected or proposal.get('schema_version')!=1 or proposal.get('execution_authorized') is not False:
        raise ValueError('proposal_digest_mismatch')
    before=motion_task(data,proposal['before_receipt'],proposal['baseline']['task'])
    if before!=proposal['baseline']:raise ValueError('baseline_changed_since_proposal')
    event=child_json(module_command('forge',data,['receipt-event',proposal['plan_id']]))
    receipt=event['data']
    if receipt['status']!='succeeded' or not receipt.get('execution_attempted') or 'finished_at' not in receipt:
        raise ValueError('successful_timed_intervention_receipt_required')
    after=motion_task(data,after_receipt,after_task)
    date=lambda value:datetime.fromisoformat(value.replace('Z','+00:00'))
    if (before['case']==after['case'] or before['label']!=after['label'] or before['report_sha256']==after['report_sha256'] or
            not date(before['end'])<=date(proposal['created_at'])<=date(receipt['started_at'])<=date(receipt['finished_at'])<=date(after['start'])):
        raise ValueError('comparison_requires_distinct_ordered_comparable_tasks')
    reduction=before['elapsed_seconds']-after['elapsed_seconds']
    criterion=reduction>=proposal['min_reduction_seconds'] and after['unknown_seconds']<=before['unknown_seconds']
    return {'schema_version':1,'proposal_id':expected,'forge_receipt_sha256':event['id'],'plan_id':proposal['plan_id'],
            'before':before,'after':after,'elapsed_reduction_seconds':reduction,
            'timing_criterion_met':criterion,'quality_outcomes':'not_measured','causal_claim':False,
            'disposition':'review_observational_result_no_automatic_promotion','external_effects':False}


def main(argv=None):
    if sys.version_info[:2] != (3, 15) or sys.version_info[:3] < (3, 15, 3):
        print(json.dumps({'error': 'python_3_15_required', 'minimum': '3.15.3'}), file=sys.stderr)
        return 2
    argv = list(sys.argv[1:] if argv is None else argv)
    # The same Archive-owned fixed workflow is available without suite services.
    # It needs no data-root or collection because transcripts are never indexed.
    if argv[:1] == ['dictate']:
        if not verify()['ok']:
            raise ValueError('suite_integrity_failed')
        return archive_import('dictation_server').main(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', default=os.environ.get('AEGIS_DATA_ROOT', str(Path.home() / '.aegis-workbench')))
    commands = parser.add_subparsers(dest='command', required=True)
    for action in ('view-plan', 'view-show'):
        view = commands.add_parser(action)
        view.add_argument('--collection', required=True)
        view.add_argument('--view-sha256', required=True)
    undo = commands.add_parser('view-undo-plan')
    for field in ('plan', 'assessment', 'expect-assessment', 'reviewer', 'reason'):
        undo.add_argument('--'+field, required=True)
    for field in ('attest-effect-owned', 'attest-effects-reconciled', 'attest-no-inflight'):
        undo.add_argument('--'+field, action='store_true', required=True)
    commands.add_parser('capabilities')
    commands.add_parser('verify')
    commands.add_parser('doctor')
    commands.add_parser('dictate', help='Run attended non-agentic dictation; use dictate --help for options')
    maintenance = commands.add_parser('maintain')
    maintenance.add_argument('--cloud-event', action='store_true')
    maintenance.add_argument('--repair-derived',action='store_true')
    search=commands.add_parser('search');search.add_argument('query');search.add_argument('--collection',action='append',default=[])
    search.add_argument('--archive-catalogue',action='append',default=[]);search.add_argument('--limit',type=int,default=10)
    evidence=commands.add_parser('index-evidence');evidence.add_argument('--collection',required=True);evidence.add_argument('--observed-at',required=True)
    evidence.add_argument('--knowledge-ref',action='append',default=[])
    choice=evidence.add_mutually_exclusive_group(required=True);choice.add_argument('--motion-receipt');choice.add_argument('--forge-plan-id')
    run = commands.add_parser('run'); run.add_argument('module', choices=tuple(config()['modules']))
    run.add_argument('arguments', nargs=argparse.REMAINDER)
    model_inventory = commands.add_parser('models')
    for command in ('model-embed','model-search','model-rerank','model-generate','benchmark'):
        item=commands.add_parser(command)
        if command in ('model-embed','model-search'):
            item.add_argument('--collection',action='append',required=True)
        if command=='model-search': item.add_argument('query');item.add_argument('--limit',type=int,default=10)
        if command in ('model-embed','model-search','model-rerank'):item.add_argument('--threads',type=int)
        if command in ('model-embed','model-search'):item.add_argument('--device',choices=('cpu','metal'),default='cpu')
        if command=='model-rerank':
            item.add_argument('query');item.add_argument('--collection',required=True);item.add_argument('--limit',type=int,default=10)
            item.add_argument('--candidate-limit',type=int,default=20);item.add_argument('--min-score',type=float)
            item.add_argument('--device',choices=('cpu','metal'),default='cpu')
            item.add_argument('--embedding-device',choices=('cpu','metal'),default='cpu')
        if command=='model-generate':
            item.add_argument('--consumer',required=True,choices=tuple(config()['modules']));item.add_argument('--tier',choices=('scout','general','deep'),default='scout')
            item.add_argument('--prompt-file',required=True);item.add_argument('--allow-commandline-prompt',action='store_true')
        if command=='benchmark':
            item.add_argument('--collection',required=True);item.add_argument('--cases',required=True);item.add_argument('--limit',type=int,default=10)
        item.add_argument('--bundle',required=command!='benchmark');item.add_argument('--expect-manifest',required=command!='benchmark')
    model_inventory.add_argument('--bundle');model_inventory.add_argument('--expect-manifest')
    planning=commands.add_parser('model-plan');planning.add_argument('--memory-budget-gib',required=True,type=float);planning.add_argument('--threads',required=True,type=int);planning.add_argument('--bundle');planning.add_argument('--expect-manifest')
    g=commands.add_parser('graph');g.add_argument('--collection',action='append',default=[]);g.add_argument('--archive-catalogue',action='append',default=[])
    g.add_argument('--archive-query');g.add_argument('--links');g.add_argument('--expect-links');g.add_argument('--jsonld',action='store_true')
    comparison=commands.add_parser('benchmark-compare');comparison.add_argument('baseline');comparison.add_argument('candidate')
    ui=commands.add_parser('dashboard');ui.add_argument('--output',required=True);ui.add_argument('--collection',action='append',default=[])
    repo=commands.add_parser('index-repository');repo.add_argument('--collection',required=True);repo.add_argument('--workspace',required=True);repo.add_argument('--observed-at',required=True);repo.add_argument('--git-executable',default='git');repo.add_argument('--knowledge-ref',action='append',default=[])
    proposal=commands.add_parser('intervention-propose');proposal.add_argument('--before-receipt',required=True);proposal.add_argument('--task',required=True);proposal.add_argument('--plan',required=True);proposal.add_argument('--min-reduction-seconds',required=True,type=float)
    evaluate=commands.add_parser('intervention-evaluate');evaluate.add_argument('--proposal',required=True);evaluate.add_argument('--expect-proposal',required=True);evaluate.add_argument('--after-receipt',required=True);evaluate.add_argument('--after-task',required=True)
    grounded_cmd=commands.add_parser('grounded');grounded_cmd.add_argument('query');grounded_cmd.add_argument('--collection',action='append',required=True);grounded_cmd.add_argument('--limit',type=int,default=10);grounded_cmd.add_argument('--links');grounded_cmd.add_argument('--expect-links');grounded_cmd.add_argument('--bundle');grounded_cmd.add_argument('--expect-manifest');grounded_cmd.add_argument('--embedding-device',choices=('cpu','metal'),default='cpu')
    entities=commands.add_parser('reviewed-entities');entities.add_argument('--collection',action='append',required=True);entities.add_argument('--links',required=True);entities.add_argument('--expect-links',required=True)
    passages = commands.add_parser('evaluate-passages', help='Check exact reviewed spans and abstention labels')
    passages.add_argument('cases')
    passages.add_argument('--expect-cases', required=True)
    for command in (grounded_cmd,passages):
        command.add_argument('--min-query-coverage',type=float,default=0,
                             help='Minimum fraction of distinct query words in one extract (0 to 1, default 0).')
    regression=commands.add_parser('regression-guard');regression.add_argument('baseline');regression.add_argument('candidate');regression.add_argument('--max-case-regressions',type=int,default=0);regression.add_argument('--max-latency-ratio',type=float,default=2)
    history=commands.add_parser('evaluation-history');history.add_argument('reports',nargs='+');history.add_argument('--max-case-regressions',type=int,default=0);history.add_argument('--max-latency-ratio',type=float,default=2)
    telemetry=commands.add_parser('telemetry',help='Summarize explicitly selected local evidence')
    telemetry.add_argument('--maintenance',action='store_true');telemetry.add_argument('--motion-receipt',action='append',default=[])
    telemetry.add_argument('--forge-plan-id',action='append',default=[])
    telemetry.add_argument('--archive-receipt');telemetry.add_argument('--expect-archive')
    telemetry.add_argument('--benchmark-kind',choices=('retrieval','evaluation'));telemetry.add_argument('--benchmark-report');telemetry.add_argument('--expect-benchmark')
    frozen=commands.add_parser('frozen-compare',help='Compare two exactly selected benchmark snapshots')
    frozen.add_argument('--kind',choices=('retrieval','evaluation'),required=True)
    frozen.add_argument('--baseline',required=True);frozen.add_argument('--expect-baseline',required=True)
    frozen.add_argument('--candidate',required=True);frozen.add_argument('--expect-candidate',required=True)
    frozen.add_argument('--max-case-regressions',type=int,default=0);frozen.add_argument('--max-latency-ratio',type=float,default=2)
    project=commands.add_parser('project-scifact',help='Project an existing public SciFact report for comparison')
    project.add_argument('--report',required=True);project.add_argument('--expect-report',required=True)
    project.add_argument('--provider',choices=('lexical','hybrid','reranked'),required=True)
    repairs=commands.add_parser('repair-propose',help='Propose bounded reviews from selected frozen evidence')
    repairs.add_argument('--telemetry');repairs.add_argument('--expect-telemetry')
    repairs.add_argument('--kind',choices=('retrieval','evaluation'));repairs.add_argument('--baseline');repairs.add_argument('--expect-baseline')
    repairs.add_argument('--candidate');repairs.add_argument('--expect-candidate')
    repairs.add_argument('--max-case-regressions',type=int,default=0);repairs.add_argument('--max-latency-ratio',type=float,default=2)
    for name, help_text in (('serve', 'Open the selected scopes in the web console'),
                            ('console', 'Run one web-console action and return JSON')):
        console = commands.add_parser(name, help=help_text)
        console.add_argument('--collection', action='append', default=[])
        console.add_argument('--archive-catalogue', action='append', default=[])
        console.add_argument('--session')
        console.add_argument('--review', action='append', default=[])
        console.add_argument('--links')
        console.add_argument('--expect-links')
        if name == 'serve':
            console.add_argument('--port', type=int, default=0)
            console.add_argument('--portal-search-url', help='Open this attended portal search in the browser')
            console.add_argument('--portal-query-param', help='Portal query parameter for direct searches')
        else:
            console.add_argument('--request', required=True, help='A JSON object with an action and its fields')
    args = parser.parse_args(argv)
    data = data_root(args.data_root)
    if args.command in ('view-plan', 'view-show', 'view-undo-plan'):
        if not verify()['ok']:
            raise ValueError('suite_integrity_failed')
        if args.command == 'view-undo-plan':
            forge = module_owner('forge')
            result = undo_view_plan(data, forge.read_json(args.plan), forge.read_json(args.assessment),
                                    args.expect_assessment, args.reviewer, args.reason, args.attest_effect_owned,
                                    args.attest_effects_reconciled, args.attest_no_inflight)
        else:
            action = view_plan if args.command == 'view-plan' else read_view
            result = action(data, args.collection, args.view_sha256)
        print(json.dumps(result, indent=2))
        return 0
    if args.command in ('grounded','reviewed-entities','evaluate-passages','regression-guard','evaluation-history','telemetry','frozen-compare','project-scifact','repair-propose','serve','console'):
        if not verify()['ok']:raise ValueError('suite_integrity_failed')
        spec=importlib.util.spec_from_file_location('aegis_extensions',ROOT/'extensions.py')
        ext=importlib.util.module_from_spec(spec);spec.loader.exec_module(ext)
        if args.command=='grounded':result=ext.grounded(data,args.query,args.collection,args.limit,args.links,args.expect_links,args.bundle,args.expect_manifest,args.embedding_device,min_query_coverage=args.min_query_coverage)
        elif args.command=='reviewed-entities':result=ext.reviewed_entities(data,args.collection,args.links,args.expect_links)
        elif args.command=='evaluate-passages':result=ext.evaluate_passages(args.cases,args.expect_cases,min_query_coverage=args.min_query_coverage)
        elif args.command=='regression-guard':result=ext.guard(evidence_json(checked_file(args.baseline,limit=1024*1024)),evidence_json(checked_file(args.candidate,limit=1024*1024)),args.max_case_regressions,args.max_latency_ratio)
        elif args.command=='evaluation-history':result=ext.evaluation_history([evidence_json(checked_file(path,limit=1024*1024)) for path in args.reports],args.max_case_regressions,args.max_latency_ratio)
        elif args.command=='telemetry':result=ext.collect_telemetry(data,maintenance=args.maintenance,motion_receipts=args.motion_receipt,
            forge_plan_ids=args.forge_plan_id,benchmark_kind=args.benchmark_kind,benchmark_report=args.benchmark_report,benchmark_digest=args.expect_benchmark,
            archive_receipt=args.archive_receipt,archive_digest=args.expect_archive)
        elif args.command=='frozen-compare':result=ext.frozen_compare(args.kind,args.baseline,args.expect_baseline,args.candidate,args.expect_candidate,
            args.max_case_regressions,args.max_latency_ratio)
        elif args.command=='project-scifact':result=ext.project_scifact(args.report,args.expect_report,args.provider)
        elif args.command=='repair-propose':result=ext.repair_proposals(args.telemetry,args.expect_telemetry,kind=args.kind,baseline=args.baseline,
            baseline_digest=args.expect_baseline,candidate=args.candidate,candidate_digest=args.expect_candidate,
            max_case_regressions=args.max_case_regressions,max_latency_ratio=args.max_latency_ratio)
        elif args.command=='console':
            if not 1<=len(args.request.encode('utf-8'))<=65536:raise ValueError('request_size')
            action=ext.console_actions(data,args.collection,archive_catalogues=args.archive_catalogue,
                                       session=args.session,queue=args.review,links=args.links,
                                       expected=args.expect_links,source='manual-cli')
            result=action(json.loads(args.request))
        else:
            with ext.make_server(data,args.collection,archive_catalogues=args.archive_catalogue,
                                 session=args.session,queue=args.review,links=args.links,
                                 expected=args.expect_links,port=args.port,
                                 portal_search_url=args.portal_search_url,
                                 portal_query_param=args.portal_query_param) as httpd:
                print('http://'+httpd.host+'/#'+httpd.token,flush=True)
                try:httpd.serve_forever()
                except KeyboardInterrupt:pass
            return 0
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False))
        return 2 if args.command=='frozen-compare' and result['decision']=='hold' else 0
    if args.command in ('models','model-plan','model-embed','model-search','model-rerank','model-generate','graph','benchmark','benchmark-compare','dashboard','index-repository','intervention-propose','intervention-evaluate'):
        verification=verify()
        if not verification['ok']:
            print(json.dumps(verification,indent=2));return 2
        if args.command=='models': result=models(args.bundle,args.expect_manifest)
        elif args.command=='model-plan':result=model_plan(args.memory_budget_gib,args.threads,args.bundle,args.expect_manifest)
        elif args.command=='model-embed':result=model_embed(data,args.collection,args.bundle,args.expect_manifest,args.threads,args.device)
        elif args.command=='model-search':result=model_search(data,args.query,args.collection,args.bundle,args.expect_manifest,args.limit,args.threads,args.device)
        elif args.command=='model-rerank':result=model_rerank(data,args.query,args.collection,args.bundle,args.expect_manifest,args.limit,args.candidate_limit,args.threads,args.min_score,args.device,args.embedding_device)
        elif args.command=='model-generate':result=model_generate(args.bundle,args.expect_manifest,args.consumer,args.tier,args.prompt_file,args.allow_commandline_prompt)
        elif args.command=='graph':
            result=graph(data,args.collection,args.archive_catalogue,args.archive_query,args.links,args.expect_links)
            if args.jsonld:result=graph_jsonld(result)
        elif args.command=='benchmark':result=benchmark(data,args.collection,args.cases,args.limit,args.bundle,args.expect_manifest)
        elif args.command=='benchmark-compare':result=benchmark_compare(args.baseline,args.candidate)
        elif args.command=='index-repository':result=index_repository(data,args.collection,args.workspace,args.observed_at,args.git_executable,args.knowledge_ref)
        elif args.command=='intervention-propose':result=intervention_propose(data,args.before_receipt,args.task,args.plan,args.min_reduction_seconds)
        elif args.command=='intervention-evaluate':result=intervention_evaluate(data,args.proposal,args.expect_proposal,args.after_receipt,args.after_task)
        else:result=dashboard(data,args.output,args.collection)
        print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False));return 0
    if args.command in ('search','index-evidence'):
        verification=verify()
        if not verification['ok']:
            print(json.dumps(verification,indent=2));return 2
        result=(selected_search(data,args.query,args.collection,args.archive_catalogue,args.limit) if args.command=='search'
                else index_evidence(data,args.collection,args.observed_at,args.motion_receipt,args.forge_plan_id,args.knowledge_ref))
        print(json.dumps(result,indent=2));return 0
    if args.command == 'run':
        result = verify()
        if not result['ok']:
            print(json.dumps(result, indent=2))
            return 2
        arguments = args.arguments[1:] if args.arguments[:1] == ['--'] else args.arguments
        option_arguments = arguments[:arguments.index('--')] if '--' in arguments else arguments
        protected = ['--data-root'] + (['--archive-root'] if args.module == 'knowledge' else [])
        if any(value.startswith('--') and any(option.startswith(value.split('=', 1)[0])
               for option in protected) for value in option_arguments):
            raise ValueError('set_data_root_on_workbench_not_child')
        return subprocess.call(module_command(args.module, data, arguments))
    result = (config() if args.command == 'capabilities' else verify() if args.command == 'verify'
              else doctor(data) if args.command == 'doctor' else maintain(data,args.repair_derived))
    failed = (result.get('ok') is False or result.get('suite', {}).get('ok') is False
              or result.get('doctor', {}).get('suite', {}).get('ok') is False
              or any(not item['health'].get('ok') or item['health'].get('lexical_index',{}).get('consistent') is False for item in result.get('collections', []))
              or any(not item['health'].get('ok') for item in result.get('motion_sessions', []))
              or (result.get('forge_ledger') is not None and not result['forge_ledger'].get('ok')))
    if args.command == 'maintain' and args.cloud_event:
        content = json.dumps(result, sort_keys=True, separators=(',', ':')).encode()
        result = {'specversion': '1.0', 'id': hashlib.sha256(content).hexdigest(),
                  'source': 'urn:aegis:workbench', 'type': 'org.aegis.maintenance.reported',
                  'time': result['observed_at'], 'datacontenttype': 'application/json', 'data': result}
    print(json.dumps(result, indent=2))
    return 2 if failed else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.SubprocessError, RuntimeError, ImportError) as error:
        print(json.dumps({'error': type(error).__name__, 'detail': str(error)[:200]}), file=sys.stderr)
        sys.exit(2)
