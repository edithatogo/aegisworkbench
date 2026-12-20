"""Fictional transport and file handling. Native qualification uses the selected bridge."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import motion


class Exchange(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.binary = self.root / 'fixture'
        self.binary.write_bytes(b'example binary')
        self.source = self.root / 'source'
        self.raw = b'<log><trace><event/></trace></log>'
        self.source.write_bytes(self.raw)
        self.sha = motion.digest(self.binary.read_bytes())
        self.args = ['rust4pm-roundtrip', str(self.source), '--executable', str(self.binary),
                     '--sha256', self.sha, '--input-sha256', motion.digest(self.raw),
                     '--from-format', 'xes', '--to-format', 'xes',
                     '--data-root', str(self.root), '--run-id', 'test']
        self.destination = self.root / 'motion' / 'test'

    def invoke(self, args, success=False):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = motion.main(args)
        self.assertEqual(code, 0 if success else 2, err.getvalue())
        if success:
            return json.loads(out.getvalue())
        self.assertFalse(out.getvalue())
        self.assertNotIn(str(self.source), err.getvalue())
        self.assertEqual(json.loads(err.getvalue())['status'], 'error')
        self.assertFalse(self.destination.exists())

    def test_executable_and_snapshot_match_receipt(self):
        answer = b'<log><trace><event></event></trace></log>'
        with patch.object(motion.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, answer)) as run:
            result = self.invoke(self.args, success=True)
        self.assertEqual(run.call_args.args[0], [str(self.binary), 'roundtrip-xes', 'xes', 'xes'])
        self.assertEqual(run.call_args.kwargs['input'], self.raw)
        self.assertEqual(run.call_args.kwargs['timeout'], 30)
        self.assertEqual(run.call_args.kwargs['stderr'], subprocess.DEVNULL)
        self.assertEqual((self.destination / 'events.xes').read_bytes(), answer)
        receipt = (self.destination / 'roundtrip.json').read_bytes()
        self.assertEqual(result['sha256'], {'events.xes': motion.digest(answer),
                                            'roundtrip.json': motion.digest(receipt)})
        self.assertEqual(json.loads(receipt), {
            'schema_version': 'aegis-motion-roundtrip/1', 'provider': 'rust4pm',
            'executable_sha256': self.sha, 'input_format': 'xes', 'output_format': 'xes',
            'input_sha256': motion.digest(self.raw), 'output_sha256': motion.digest(answer),
            'output_file': 'events.xes'})
        self.assertEqual(self.source.read_bytes(), self.raw)

    def test_missing_arguments_and_wrong_digests_prevent_launch(self):
        with patch.object(motion.subprocess, 'run') as run:
            for option in ('--from-format', '--to-format', '--sha256', '--input-sha256', '--executable'):
                i = self.args.index(option)
                with self.subTest(option=option):
                    self.invoke(self.args[:i]+self.args[i+2:])
            for option, value in [('--sha256', '0'*64), ('--input-sha256', '0'*64),
                                  ('--to-format', 'ocel.json'), ('--from-format', 'ocel.xml')]:
                args = list(self.args)
                args[args.index(option)+1] = value
                self.invoke(args)
            self.invoke(['analyse'] + self.args[1:])
            self.source.write_bytes(b'changed after selection')
            self.invoke(self.args)
            run.assert_not_called()

    def test_bad_output_or_failure_leaves_no_run(self):
        for code, body in [(1, self.raw), (0, b''), (0, b'bad'), (0, b'<wrong/>'),
                           (0, b' '*(motion.LIMIT+1))]:
            with patch.object(motion.subprocess, 'run', return_value=subprocess.CompletedProcess([], code, body)):
                self.invoke(self.args)
        with patch.object(motion.subprocess, 'run', side_effect=subprocess.TimeoutExpired([], 30)):
            self.invoke(self.args)

    def test_reject_wrong_container(self):
        for fmt, data in [('xes.gz', self.raw), ('ocel.sqlite', b'SQLite format 3\x00'),
                          ('ocel.json', b'{}'), ('ocel.xml', b'<log><trace/></log>'),
                          ('xes', b'<log><objects/></log>')]:
            args = [fmt if a == 'xes' else a for a in self.args]
            with self.subTest(fmt=fmt), patch.object(motion.subprocess, 'run',
                       return_value=subprocess.CompletedProcess([], 0, data)):
                self.invoke(args)
