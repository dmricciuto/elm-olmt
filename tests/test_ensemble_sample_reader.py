"""Regression tests for OLMT ensemble sample-file delimiter handling."""

import ast
import tempfile
import unittest
from pathlib import Path

import numpy as np


# main.py imports the full plotting/calibration stack; isolate this pure
# reader so these tests do not need those optional runtime dependencies.
main_path = Path(__file__).resolve().parents[1] / 'model_ELM' / 'main.py'
module = ast.parse(main_path.read_text(), filename=str(main_path))
reader_definition = next(
    node for node in module.body
    if isinstance(node, ast.FunctionDef) and node.name == 'smart_loadtxt'
)
namespace = {'np': np}
exec(compile(ast.Module(body=[reader_definition], type_ignores=[]), str(main_path), 'exec'), namespace)
smart_loadtxt = namespace['smart_loadtxt']


class TestEnsembleSampleReader(unittest.TestCase):
    def _read(self, contents):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'samples.txt'
            path.write_text(contents)
            return smart_loadtxt(path)

    def test_comma_separated_with_comment(self):
        actual = self._read('# sample parameters\n\n1, 2\n3, 4\n')
        np.testing.assert_array_equal(actual, [[1, 2], [3, 4]])

    def test_space_separated_with_comment(self):
        actual = self._read('# sample parameters, including a comma here\n\n1 2\n3 4\n')
        np.testing.assert_array_equal(actual, [[1, 2], [3, 4]])

    def test_single_parameter_preserves_sample_axis(self):
        actual = self._read('# b scale\n1.0\n1.25\n1.5\n')
        self.assertEqual(actual.shape, (3, 1))
        np.testing.assert_array_equal(actual[:, 0], [1.0, 1.25, 1.5])

    def test_empty_file(self):
        with self.assertRaisesRegex(ValueError, 'No sample data'):
            self._read('  \n# comment only\n')


if __name__ == '__main__':
    unittest.main()
