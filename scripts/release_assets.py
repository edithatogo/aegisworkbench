# SPDX-License-Identifier: Apache-2.0
"""Prepare and verify an offline-signed Workbench release. Never publish a release."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = 'edithatogo/aegisworkbench'
TARGETS = ('linux-arm64', 'linux-x86_64', 'macos-arm64', 'macos-x86_64', 'windows-amd64')
KEY = 'aegis-workbench-release.asc'
SUMS = 'SHA256SUMS'
SIGNATURE = SUMS + '.asc'
STATEMENT = 'UNSIGNED-provenance.json'
# The key beside the archives is untrusted until matched against reviewed source.
PUBLIC_CERTIFICATE_SHA256 = '936ab4d3f2206cb2dc247f7b2f8f3e93d9da562fc19c8d5318e64c3c4b73cd32'
PRIMARY = '829B0BE6096097670981235E4AC4EC173BADC6D6'
SIGNER = '21CC233577C599891F8B6F53951244C051370EE1'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def packages(version):
    require(re.fullmatch(r'v[0-9][a-zA-Z0-9._-]{0,63}', version) and '..' not in version,
            'invalid version')
    names = {'archive': f'aegisarchive-{version}.tar.gz',
             'source': f'aegisworkbench-{version}.tar.gz'}
    for target in TARGETS:
        suffix = 'zip' if target == 'windows-amd64' else 'tar.gz'
        names[target] = f'aegisworkbench-{version}-{target}.{suffix}'
    return names


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, timeout=120)


def revisions(revision, *, git_options=()):
    require(re.fullmatch('[0-9a-f]{40}', revision), 'full commit required')
    modules = json.loads(git(*git_options, 'show', f'{revision}:suite.json'))['modules']
    return {'workbench': revision, **{
        key: git(*git_options, 'rev-parse', revision + ':' + spec['path']).decode().strip()
        for key, spec in modules.items()}}


def archive_files(stream, prefix):
    files = {}
    with tarfile.open(fileobj=stream, mode='r|*') as archive:
        for item in archive:
            if item.isdir():
                continue
            require(item.isfile() and item.name.startswith(prefix) and item.name not in files,
                    'invalid Archive source member')
            with archive.extractfile(item) as src:
                files[item.name] = (item.mode, hashlib.file_digest(src, 'sha256').hexdigest())
    return files


def manifest(path, name):
    if path.suffix == '.zip':
        with zipfile.ZipFile(path) as archive:
            require(archive.namelist().count(name) == 1, 'missing or duplicate manifest')
            return archive.read(name)
    with tarfile.open(path) as archive:
        require(archive.getnames().count(name) == 1, 'missing or duplicate manifest')
        return archive.extractfile(name).read()


def check_receipt(path, target, revs, artifact, raw):
    receipt = json.loads(path.read_bytes())
    data = json.loads(raw)
    runtime = data['runtime']
    entry = data['files']['runtime/python/' + runtime['entrypoint']]
    require(receipt.get('launcher') == 'passed' and receipt.get('python') == runtime['version']
            and receipt.get('runtime_sha256') == entry['sha256']
            and receipt['target'] == target and receipt['revisions'] == revs
            and receipt['artifact_sha256'] == artifact
            and receipt['manifest_sha256'] == hashlib.sha256(raw).hexdigest()
            and receipt['relocated_with_spaces'] is True and receipt['sqlite_fts5'] is True
            and all(receipt[key] == 'passed' for key in (
                'archive_help', 'knowledge_fixture', 'motion_fixture',
                'forge_effect_and_nonreplay', 'package_inventory_after')),
            f'qualification mismatch for {target}')


def verify_signature(folder):
    require(digest(folder / KEY) == PUBLIC_CERTIFICATE_SHA256, 'untrusted public key')
    with tempfile.TemporaryDirectory() as home:
        ring = Path(home) / 'release.gpg'
        subprocess.run(['gpg', '--no-options', '--homedir', home, '--batch', '--dearmor',
                        '--output', str(ring), str(folder / KEY)], check=True, timeout=30)
        status = subprocess.check_output([
            'gpgv', '--homedir', home, '--keyring', str(ring), '--status-fd', '1',
            str(folder / SIGNATURE), str(folder / SUMS)], timeout=30)
        rows = [line.split() for line in status.decode().splitlines()]
        valid = [line for line in rows if line[:2] == ['[GNUPG:]', 'VALIDSIG']]
        require(len(valid) == 1 and valid[0][2] == SIGNER and valid[0][-1] == PRIMARY
                and not any(row[1] in ('EXPKEYSIG', 'REVKEYSIG', 'EXPSIG') for row in rows),
                'invalid release signer')


def check(folder, version, revision, receipts=None, *, unsigned=False):
    names = packages(version)
    expected = set(names.values())
    if unsigned:
        require(receipts is not None, 'qualification receipts required')
    else:
        expected.update((KEY, SUMS, SIGNATURE))
    require(not folder.is_symlink() and {f.name for f in folder.iterdir()} == expected
            and all(not (folder / n).is_symlink() and (folder / n).is_file() for n in expected),
            'unexpected release directory contents')
    if not unsigned:
        verify_signature(folder)
    hashes = {n: digest(folder / n) for n in sorted(names.values())}
    # Derive trusted names ourselves. Never interpret paths from a checksum file.
    canonical = ''.join(f'{h}  {n}\n' for n, h in hashes.items()).encode()
    if not unsigned:
        require((folder / SUMS).read_bytes() == canonical, 'signed inventory mismatch')
    revs = revisions(revision)
    prefix = f'aegisarchive-{version}/'
    reference = git('archive', '--format=tar', '--prefix=' + prefix, revision + ':modules/aegisarchive')
    with (folder / names['archive']).open('rb') as src:
        require(archive_files(src, prefix) == archive_files(io.BytesIO(reference), prefix),
                'Archive source differs from selected revision')
    source_path = folder / names['source']
    with source_path.open('rb') as src:
        exported = archive_files(src, '')
    tracked = archive_files(io.BytesIO(git('archive', '--format=tar', revision)), '')
    for name in ('release-manifest.json', 'release-metadata.json'):
        exported.pop(name)
    require(exported == {n: (0o755 if mode & 0o111 else 0o644, h)
                         for n, (mode, h) in tracked.items()}, 'Workbench source differs from Git')
    source = json.loads(manifest(source_path, 'release-manifest.json'))
    require(source['revisions'] == revs and source['runtime_included'] is False, 'source mismatch')
    for target in TARGETS:
        raw = manifest(folder / names[target], 'manifest.json')
        data = json.loads(raw)
        require(data['format'] == 'aegis-workbench-portable/1' and data['target'] == target
                and data['revisions'] == revs and
                data['runtime_scope'] == 'core_python_only_optional_models_node_and_providers_not_included',
                f'wrong portable package for {target}')
        if receipts is not None:
            check_receipt(receipts / (target + '.json'), target, revs, hashes[names[target]], raw)
    return canonical, hashes


def statement(version, revision, hashes):
    # Selection of existing assets, without claiming a new hosted SLSA build.
    data = {'_type': 'https://in-toto.io/Statement/v1',
            'subject': [{'name': n, 'digest': {'sha256': h}} for n, h in hashes.items()],
            'predicateType': f'https://github.com/{REPO}/release-inventory/v1',
            'predicate': {'version': version, 'revision': revision, 'signer': SIGNER}}
    return (json.dumps(data, indent=2) + '\n').encode()


def api(route, destination=None):
    command = ['gh', 'api', '--hostname', 'github.com', f'repos/{REPO}/releases/{route}']
    if destination is None:
        return json.loads(subprocess.check_output(command, timeout=60))
    with destination.open('xb') as output:
        subprocess.run(command + ['-H', 'Accept: application/octet-stream'],
                       stdout=output, check=True, timeout=300)


def release(release_id, version, revision, draft):
    require(release_id > 0, 'invalid release ID')
    data = api(str(release_id))
    require(data['id'] == release_id and data['draft'] is draft and data['tag_name'] == version,
            'release identity mismatch')
    if draft:
        require(data['target_commitish'] == revision, 'draft must target the exact commit')
    url = f'https://uploads.github.com/repos/{REPO}/releases/{release_id}/assets'
    require(data['upload_url'] == url + '{?name,label}', 'unexpected release endpoint')
    return data['assets'], url


def remote(folder, release_id, version, revision, draft):
    names = set(packages(version).values()) | {KEY, SUMS, SIGNATURE, STATEMENT}
    assets, _ = release(release_id, version, revision, draft)
    require(len(assets) == len(names) and {a['name'] for a in assets} == names,
            'incomplete or unexpected release assets')
    for item in assets:
        require(item['state'] == 'uploaded' and type(item['id']) is int, 'unfinished upload')
        path = (folder.parent if item['name'] == STATEMENT else folder) / item['name']
        api('assets/' + str(item['id']), path)
        require(item['size'] == path.stat().st_size and item['digest'] == 'sha256:' + digest(path),
                'GitHub asset digest mismatch')
    canonical, hashes = check(folder, version, revision)
    require((folder.parent / STATEMENT).read_bytes() == statement(version, revision, hashes),
            'provenance mismatch')
    return canonical


def stage(folder, release_id, version, revision, receipts, expected):
    require(not folder.is_symlink() and receipts is not None, 'missing staging inputs')
    # Only an existing empty draft is eligible. On failure reconcile before retrying.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        snapshot = root / 'snapshot'
        shutil.copytree(folder, snapshot, symlinks=True)
        canonical, hashes = check(snapshot, version, revision, receipts)
        require(hashlib.sha256(canonical).hexdigest() == expected, 'wrong reviewed inventory')
        (snapshot / STATEMENT).write_bytes(statement(version, revision, hashes))
        staged = {}
        for path in sorted(snapshot.iterdir()):
            assets, url = release(release_id, version, revision, True)
            require(len(assets) == len(staged) and
                    {x['name']: x['digest'] for x in assets if x['state'] == 'uploaded'} == staged,
                    'draft already has assets or changed while staging')
            # Use only the validated release-specific endpoint, never a tag lookup.
            result = json.loads(subprocess.check_output([
                'gh', 'api', url + '?name=' + path.name, '--method', 'POST',
                '-H', 'Content-Type: application/octet-stream', '--input', str(path)
            ], timeout=300))
            staged[path.name] = 'sha256:' + digest(path)
            require(result['name'] == path.name and result['state'] == 'uploaded'
                    and result['digest'] == staged[path.name], 'unexpected upload receipt')
        downloaded = root / 'download'
        downloaded.mkdir()
        actual = remote(downloaded, release_id, version, revision, True)
        require(actual == canonical, 'unexpected draft inventory')
        return actual


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--version', required=True)
    args.add_argument('--revision', required=True)
    modes = args.add_subparsers(dest='mode', required=True)
    for name in ('inventory', 'verify', 'stage', 'remote'):
        mode = modes.add_parser(name)
        if name != 'remote':
            mode.add_argument('folder', type=Path)
        if name in ('inventory', 'stage'):
            mode.add_argument('--receipts', type=Path, required=True)
        if name in ('stage', 'remote'):
            mode.add_argument('--release-id', type=int, required=True)
        if name == 'stage':
            mode.add_argument('--expect-inventory', required=True)
        if name == 'remote':
            mode.add_argument('--draft', action='store_true')
    opts = args.parse_args()
    version, revision = opts.version, opts.revision
    if opts.mode == 'remote':
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'download'
            folder.mkdir()
            canonical = remote(folder, opts.release_id, version, revision, opts.draft)
    elif opts.mode == 'stage':
        canonical = stage(opts.folder, opts.release_id, version, revision,
                          opts.receipts, opts.expect_inventory)
    else:
        canonical, _ = check(opts.folder, version, revision, getattr(opts, 'receipts', None),
                             unsigned=opts.mode == 'inventory')
    if opts.mode == 'inventory':
        sys.stdout.buffer.write(canonical)
    else:
        print(json.dumps({'revision': revision, 'version': version, 'packages': 7,
                          'inventory_sha256': hashlib.sha256(canonical).hexdigest()}))


if __name__ == '__main__':
    main()
