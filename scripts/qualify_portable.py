#!/usr/bin/env python3
# Copyright 2026 Dylan A. Mordaunt and Aegis Workbench contributors
# SPDX-License-Identifier: Apache-2.0
"""Exercise a relocated portable candidate using only fictional local data."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('portable_builder',ROOT/'scripts/portable_bundle.py')
builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)


def windows_command(interpreter,launcher,*args):
    """Give cmd.exe one /s /c command string, with each batch argument quoted."""
    def quote(value):
        token=str(value)
        # Percent substitution still applies inside double quotes. Delayed
        # expansion is disabled below, and our fixtures need no embedded quotes.
        if any(c in token for c in '"%\0\r\n'):
            raise ValueError('unsafe_windows_command_argument')
        return f'"{token}"'
    batch=' '.join(quote(arg) for arg in (launcher,*args))
    return f'{quote(interpreter)} /d /v:off /s /c "{batch}"'


def run(command,environment,stage,*,parse=True):
    # Windows receives a preformatted command line for batch files. Converting
    # it to argv would escape its quotes a second time for the C runtime.
    result=subprocess.run(command,env=environment,cwd=environment.get('HOME'),capture_output=True,text=True,timeout=60,check=False)
    if result.returncode!=0:raise RuntimeError(stage+'_failed_exit_'+str(result.returncode))
    return json.loads(result.stdout) if parse else result.stdout


def check_knowledge_fixture(receipt,search):
    if (receipt.get('records')!=2 or receipt.get('checkpoint_advanced') is not True or
            receipt.get('external_effects') is not False or
            not any(row.get('uri')=='urn:aegis:graph:synthetic-one' for row in search.get('hits',[]))):
        raise ValueError('knowledge_fixture_receipt_or_search_failed')


def check_runtime(runtime,package,doctor,data):
    if (runtime.get('python')!=package['version'] or runtime.get('sqlite_fts5') is not True or
            builder.native_target(runtime['system'],runtime['machine'])!=package['target']):
        raise ValueError('relocated_runtime_identity_mismatch')
    suite=doctor.get('suite',{})
    if (suite.get('ok') is not True or suite.get('revisions')!=package['revisions'] or
            doctor.get('python')!=package['version'] or doctor.get('data_root')!=str(data)):
        raise ValueError('portable_launcher_doctor_failed')


def check_motion_fixture(motion,data):
    if motion.get('status')!='complete' or motion.get('directory')!=str(data/'motion'/'portable-fixture'):
        raise ValueError('motion_fixture_incomplete')
    path=data/'motion-receipt.json'
    with path.open('x',encoding='utf-8') as stream:json.dump(motion,stream)
    _,_,report,_,_=builder.source_builder.workbench.verified_motion(data,path)
    if {row['task'] for row in report['tasks']}!={'review-1','file-1'}:
        raise ValueError('motion_fixture_incomplete')


def check_archive_help(text):
    if '--profile' not in text or '--data-root' not in text:raise ValueError('archive_help_incomplete')


def qualify(package,expected,output,artifact_sha256=None):
    if sys.version_info[:2]!=(3,15) or sys.version_info[:3]<(3,15,3):raise ValueError('python_3_15_3_required')
    package=Path(package).absolute();output=Path(output).absolute()
    if (output.exists() or output.is_symlink() or output.resolve().is_relative_to(ROOT) or
            output.resolve().is_relative_to(package) or any(p.is_symlink() for p in output.parents)):
        raise ValueError('choose_new_external_receipt')
    before=builder.verify_package(package,expected)
    if before['target']!=builder.native_target():raise ValueError('native_package_target_required')
    scratch=Path(tempfile.mkdtemp(prefix='aegis relocated ')).resolve()
    try:
        moved=scratch/'package with spaces';shutil.copytree(package,moved,symlinks=True)
        if builder.verify_package(moved,expected)!=before:raise ValueError('portable_inventory_changed')
        data=scratch/'fictional-data';workspace=scratch/'workspace';workspace.mkdir()
        dest=scratch/'destination';dest.mkdir();target=dest/'result.txt';plan_path=scratch/'plan.json'
        home=scratch/'home';home.mkdir();tmp=scratch/'temp';tmp.mkdir()
        env={'PATH':os.defpath,'HOME':str(home),'USERPROFILE':str(home),'TMP':str(tmp),'TEMP':str(tmp),
             'TMPDIR':str(tmp),'AEGIS_DATA_ROOT':str(data),'PYTHONDONTWRITEBYTECODE':'1'}
        if os.name=='nt':
            systemroot=os.environ['SystemRoot'];env.update(SystemRoot=systemroot,WINDIR=systemroot,
                COMSPEC=os.environ.get('COMSPEC',str(Path(systemroot)/'System32/cmd.exe')),
                PATH=str(Path(systemroot)/'System32')+';'+systemroot)
            executable=moved/'runtime/python/python.exe';launcher=moved/'aegis.cmd'
            def launch(*args):
                return windows_command(env['COMSPEC'],launcher,*args)
        else:
            executable=moved/'runtime/python/bin/python3';launcher=moved/'aegis.sh'
            def launch(*args):return [str(launcher),*map(str,args)]
        runtime=run([executable,'-I','-B','-c',
            "import json,platform,sqlite3,sys;d=sqlite3.connect(':memory:');d.execute('create virtual table t using fts5(x)');print(json.dumps({'python':platform.python_version(),'system':platform.system(),'machine':platform.machine(),'executable':sys.executable,'sqlite_fts5':True}))"],env,'runtime')
        if Path(runtime['executable']).resolve()!=executable.resolve():
            raise ValueError('relocated_runtime_identity_mismatch')
        inventory=run(launch('--verify-package','--expect-manifest',expected),env,'package_inventory')
        if not inventory.get('ok') or inventory.get('manifest_sha256')!=expected:raise ValueError('portable_inventory_unverified')
        doctor=run(launch('doctor'),env,'launcher_doctor')
        check_runtime(runtime,before,doctor,data)
        application=moved/'application'
        knowledge=run(launch('run','knowledge','--','--collection','portable','import-graph-page',
                             application/'modules/aegis-knowledge/examples/calendar-page.json'),env,'knowledge')
        knowledge_search=run(launch('run','knowledge','--','--collection','portable','search','Draft review'),env,'knowledge_search')
        check_knowledge_fixture(knowledge,knowledge_search)
        motion=run(launch('run','motion','--','analyse',application/'modules/aegis-motion/fixtures/synthetic.json',
                          '--run-id','portable-fixture'),env,'motion')
        check_motion_fixture(motion,data)
        check_archive_help(run(launch('run','archive','--','--help'),env,'archive_help',parse=False))
        fixture=b'fictional portable output\n';(workspace/'step.py').write_text(
            "from pathlib import Path\nimport sys\nPath(sys.argv[1]).write_bytes(b'fictional portable output\\n')\n")
        plan=run(launch('run','forge','--','effect-plan','--workspace',workspace,'--destination',target,
                        '--expected-after',hashlib.sha256(fixture).hexdigest(),'--input','step.py','--output',plan_path,
                        '--',executable,'step.py',target),env,'forge_plan')
        receipt=run(launch('run','forge','--','run',plan_path,'--execute','--expect-plan',plan['plan_id']),env,'forge_execute')
        duplicate=run(launch('run','forge','--','run',plan_path,'--execute','--expect-plan',plan['plan_id']),env,'forge_replay')
        event=run(launch('run','forge','--','receipt-event',plan['plan_id']),env,'forge_receipt')
        if (receipt.get('status')!='succeeded' or not duplicate.get('duplicate') or
                duplicate.get('execution_attempted') is not False or event.get('data')!=receipt or target.read_bytes()!=fixture):
            raise ValueError('forge_fixture_or_nonreplay_failed')
        after=builder.verify_package(moved,expected)
        if before['manifest_sha256']!=after['manifest_sha256']:raise ValueError('portable_inventory_changed')
        result={'schema_version':1,'target':before['target'],'system':runtime['system'],'machine':runtime['machine'],
                'python':runtime['python'],'runtime_sha256':builder.digest(executable),'manifest_sha256':expected,
                'artifact_sha256':artifact_sha256,
                'revisions':before['revisions'],'relocated_with_spaces':True,'sqlite_fts5':True,
                'launcher':'passed','archive_help':'passed','knowledge_fixture':'passed','motion_fixture':'passed',
                'forge_effect_and_nonreplay':'passed','package_inventory_after':'passed',
                'forge_plan':plan,'forge_receipt_event':event,
                'scope':'synthetic_core_runtime_only_no_models_browser_managed_policy_or_external_data',
                'network_isolation':'not_established_by_this_test','publisher_signature':'not_supplied'}
        with output.open('x',encoding='utf-8') as stream:stream.write(json.dumps(result,indent=2)+'\n')
    except Exception:
        print(json.dumps({'status':'qualification_failed','preserved_scratch':str(scratch)}),file=sys.stderr)
        raise
    shutil.rmtree(scratch)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--package');source.add_argument('--archive')
    parser.add_argument('--expect-archive');parser.add_argument('--expect-manifest',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args()
    if args.archive:
        archive=Path(args.archive).absolute()
        if not args.expect_archive or not archive.is_file() or any(p.is_symlink() for p in (archive,*archive.parents)):
            raise ValueError('portable_archive_digest_mismatch')
        with tempfile.TemporaryDirectory(prefix='aegis archive ') as directory:
            staged=Path(directory)/'candidate'
            shutil.copyfile(archive,staged)
            if builder.digest(staged)!=args.expect_archive:raise ValueError('portable_archive_digest_mismatch')
            extracted=Path(directory).resolve()/'extracted';extracted.mkdir()
            builder.archive_packaging.extract(staged,extracted)
            result=qualify(extracted,args.expect_manifest,args.output,artifact_sha256=args.expect_archive)
    else:
        if args.expect_archive:raise ValueError('archive_selection_required')
        result=qualify(args.package,args.expect_manifest,args.output)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
