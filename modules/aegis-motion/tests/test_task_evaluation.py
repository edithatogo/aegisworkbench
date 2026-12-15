"""Metric contract; public activity data is never needed by the unit suite."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

path=Path(__file__).with_name('evaluate_awt.py')
spec=importlib.util.spec_from_file_location('evaluate_awt',path)
benchmark=importlib.util.module_from_spec(spec);spec.loader.exec_module(benchmark)


class BoundaryEvaluation(unittest.TestCase):
    def test_one_to_one_tolerance_and_empty_cases(self):
        self.assertEqual(benchmark.match_boundaries([],[]),0)
        self.assertEqual(benchmark.match_boundaries([10,20],[15],tolerance=5),1)
        self.assertEqual(benchmark.match_boundaries([0,100,200],[50,150],tolerance=50),2)
        self.assertEqual(benchmark.match_boundaries([0],[61],tolerance=60),0)

    def test_unpinned_source_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'source.csv';path.write_text('fixture')
            with self.assertRaisesRegex(ValueError,'digest_mismatch'):benchmark.evaluate(path)


if __name__=='__main__':unittest.main()
