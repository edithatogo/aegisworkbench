import importlib.util
import re
import subprocess
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('builder',ROOT/'scripts/build_bundle.py')
builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)

class ReproducibleRelease(unittest.TestCase):
    def test_byte_identical_archives_across_relocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);one=root/'one';two=root/'relocated dir'
            for directory in (one,two):
                directory.mkdir();(directory/'entry.py').write_text('print(1)\n');(directory/'entry.py').chmod(0o755)
                (directory/'manifest.json').write_text('{}\n')
            (two/'entry.py').touch()
            a=root/'a.tar.gz';b=root/'b.tar.gz'
            builder.deterministic_archive(one,a);builder.deterministic_archive(two,b)
            self.assertEqual(a.read_bytes(),b.read_bytes())
            with self.assertRaises(FileExistsError):builder.deterministic_archive(one,a)

    def test_public_exports_exclude_private_conductor_records(self):
        # The independent Archive download uses a subtree as its Git root.
        # Portable builds embed the Workbench source export.
        local_path = rb'(?i)(?:/(?:Users|home|Volumes)/|[A-Z]:[\\/]+Users[\\/]+)'
        for revision in ('HEAD', 'HEAD:modules/aegisarchive'):
            with self.subTest(revision=revision), tempfile.TemporaryDirectory() as tmp:
                exported = Path(tmp) / 'export'
                builder.export(ROOT, exported, revision)
                archive = exported / 'modules/aegisarchive' if revision == 'HEAD' else exported
                records = archive / 'conductor'
                # Compare with Git blobs so CRLF conversion in both the checkout
                # and the download cannot conceal a changed digest.
                track = 'conductor/tracks/dictation_transcribe_20261215'
                for name in ('LICENSE', 'portable/transcribe-lock.json',
                             f'{track}/ci-evaluation-plan.json', f'{track}/ci-evaluation-notice.json'):
                    expected = subprocess.check_output(
                        ['git', 'show', f'HEAD:modules/aegisarchive/{name}'], cwd=ROOT)
                    self.assertEqual((archive / name).read_bytes(), expected, name)
                self.assertFalse((records / 'tracks/consolidation_cli_parity_20261129/evidence.jsonl').exists())
                for path in exported.rglob('*'):
                    relative = path.relative_to(exported)
                    if 'conductor' in relative.parts and path.is_file() and re.search(local_path, path.read_bytes()):
                        self.fail(f'Local machine path in {relative}')
