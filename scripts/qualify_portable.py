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
    result=subprocess.run(command,env=environment,capture_output=True,text=True,timeout=60,check=False)
    if result.returncode!=0:raise RuntimeError(stage+'_failed_exit_'+str(result.returncode))
    return json.loads(result.stdout) if parse else result.stdout


def check_knowledge_fixture(receipt,search):
    if (receipt.get('records')!=2 or receipt.get('checkpoint_advanced') is not True or
            receipt.get('external_effects') is not False or
            not any(row.get('uri')=='urn:aegis:graph:synthetic-one' for row in search.get('hits',[]))):
        raise ValueError('knowledge_fixture_receipt_or_search_failed')


def qualify(package,expected,output,artifact_sha256=None):
    if sys.version_info[:2]!=(3,15) or sys.version_info[:3]<(3,15,2):raise ValueError('python_3_15_2_required')
    package=Path(package).absolute();output=Path(output).absolute()
    if (output.exists() or output.is_symlink() or output.resolve().is_relative_to(ROOT) or
            output.resolve().is_relative_to(package) or any(p.is_symlink() for p in output.parents)):
        raise ValueError('choose_new_external_receipt')
    before=builder.verify_package(package,expected)
    if before['target']!=builder.native_target():raise ValueError('native_package_target_required')
    scratch=Path(tempfile.mkdtemp(prefix='aegis relocated ')).resolve()
    try:
        moved=scratch/'package with spaces';shutil.copytree(package,moved)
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
        if (runtime['python']!=before['version'] or Path(runtime['executable']).resolve()!=executable.resolve() or
                not runtime['sqlite_fts5']):raise ValueError('relocated_runtime_identity_mismatch')
        inventory=run(launch('--verify-package','--expect-manifest',expected),env,'package_inventory')
        if not inventory.get('ok') or inventory.get('manifest_sha256')!=expected:raise ValueError('portable_inventory_unverified')
        doctor=run(launch('doctor'),env,'launcher_doctor')
        if not doctor.get('suite',{}).get('ok') or doctor.get('python')!=before['version']:
            raise ValueError('portable_launcher_doctor_failed')
        application=moved/'application'
        knowledge=run(launch('run','knowledge','--','--collection','portable','import-graph-page',
                             application/'modules/aegis-knowledge/examples/calendar-page.json'),env,'knowledge')
        knowledge_search=run(launch('run','knowledge','--','--collection','portable','search','Draft review'),env,'knowledge_search')
        check_knowledge_fixture(knowledge,knowledge_search)
        motion=run(launch('run','motion','--','analyse',application/'modules/aegis-motion/fixtures/synthetic.json',
                          '--run-id','portable-fixture'),env,'motion')
        if motion.get('status')!='complete':raise ValueError('motion_fixture_incomplete')
        run(launch('run','archive','--','--help'),env,'archive_help',parse=False)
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
        if (not args.expect_archive or not archive.is_file() or any(p.is_symlink() for p in (archive,*archive.parents)) or
                builder.digest(archive)!=args.expect_archive):raise ValueError('portable_archive_digest_mismatch')
        with tempfile.TemporaryDirectory(prefix='aegis archive ') as directory:
            extracted=Path(directory).resolve()/'extracted';extracted.mkdir()
            builder.archive_packaging.extract(archive,extracted)
            result=qualify(extracted,args.expect_manifest,args.output,artifact_sha256=args.expect_archive)
    else:
        if args.expect_archive:raise ValueError('archive_selection_required')
        result=qualify(args.package,args.expect_manifest,args.output)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
