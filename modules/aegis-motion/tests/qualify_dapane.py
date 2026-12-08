"""Opt-in fictional Dapane known answer; no actual rates or operational data."""
import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import motion
from test_conformance import document
from test_costing import bundle


def qualify(executable, expected_hash):
    binary=motion.trusted_executable(executable,expected_hash)
    with tempfile.TemporaryDirectory(prefix='motion-dapane-native-') as directory:
        root=Path(directory).resolve(); revision=motion.record(root,'study','none',document())['revision']
        value=bundle(revision);path=root/'bundle.json';path.write_bytes(motion.encoded(value))
        result=motion.dapane_evaluate(root,'study',revision,path,motion.digest(path.read_bytes()),str(binary),expected_hash)
        if result['result']['totals']['rounded'] != '10.00': raise ValueError('known answer failed')
        command=subprocess.run([sys.executable,'-B',str(ROOT/'motion.py'),'dapane-evaluate','study',
            '--expect-revision',revision,'--reference',str(path),'--reference-sha256',motion.digest(path.read_bytes()),
            '--executable',str(binary),'--sha256',expected_hash,'--data-root',str(root),'--run-id','costing'],
            capture_output=True,timeout=30,check=False)
        if command.returncode or json.loads((root/'motion'/'costing'/'costing.json').read_bytes()) != result:
            raise ValueError('CLI result mismatch')
        duplicate=copy.deepcopy(value); line=copy.deepcopy(duplicate['request']['usage'][0]);line['id']='u2'
        duplicate['request']['usage'].append(line)
        duplicate['bindings'].append({**duplicate['bindings'][0],'usage_id':'u2'})
        path.write_bytes(motion.encoded(duplicate))
        try:
            motion.dapane_evaluate(root,'study',revision,path,motion.digest(path.read_bytes()),str(binary),expected_hash)
        except ValueError:
            pass
        else:
            raise ValueError('duplicate component accepted')
        return {'scope':'fictional provider behavior only; not actual financial rates or source attestation',
                'executable_sha256':expected_hash,'explicit_quantity':'5 minutes',
                'explicit_quote':'2.00 AUD per minute','known_total':'10.00 AUD',
                'cli_matches':True,'duplicate_component_refused':True}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--executable',required=True);parser.add_argument('--sha256',required=True)
    args=parser.parse_args()
    try: print(json.dumps(qualify(args.executable,args.sha256),indent=2))
    except (ValueError,OSError,TypeError,KeyError,subprocess.SubprocessError):
        print(json.dumps({'status':'not_qualified','reason':'native_known_answer_or_provider_unavailable'}),file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__': sys.exit(main())
