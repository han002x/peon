import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).with_name('numerical_checks.py')


class NumericalChecksTests(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)

    def run_check(self, *args):
        result = self.invoke(*args)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return result.returncode, json.loads(result.stdout)

    def test_compare_explicit_abs_and_relative_tolerance(self):
        code, out = self.run_check('compare', 100.5, 100, '--atol', .01, '--rtol', .01)
        self.assertEqual(code, 0)
        self.assertAlmostEqual(out['error'], .5)
        self.assertEqual(out['status'], 'pass')
        code, out = self.run_check('compare', 102, 100, '--atol', .01, '--rtol', .01)
        self.assertEqual((code, out['status']), (1, 'fail'))

    def test_balance_signed_terms(self):
        code, out = self.run_check('balance', 20, -15, -4.9, '--scale', 20, '--atol', .01, '--rtol', .01)
        self.assertEqual(code, 0)
        self.assertAlmostEqual(out['residual'], .1)
        self.assertAlmostEqual(out['relative_residual'], .005)

    def test_refinement_second_order_reference(self):
        code, out = self.run_check('refinement', 1.16, 1.04, 1.01, '--ratio', 2)
        self.assertEqual(code, 0)
        self.assertAlmostEqual(out['observed_order'], 2)
        self.assertAlmostEqual(out['extrapolated'], 1)
        self.assertAlmostEqual(out['estimated_fine_error'], .01)

    def test_refinement_oscillatory_unresolved(self):
        code, out = self.run_check('refinement', 1.16, .96, 1.01, '--ratio', 2)
        self.assertEqual((code, out['status']), (1, 'unresolved'))
        self.assertNotIn('extrapolated', out)

    def test_refinement_flat_unresolved(self):
        code, out = self.run_check('refinement', 1, 1, 1, '--ratio', 2)
        self.assertEqual((code, out['status']), (1, 'unresolved'))

    def test_invalid_nonfinite_and_scale_are_rejected(self):
        for args in [('compare', 'nan', 0, '--atol', 0, '--rtol', 0), ('balance', 1, -1, '--scale', 0, '--atol', 0, '--rtol', 0), ('refinement', 3, 2, 1, '--ratio', 1)]:
            with self.subTest(args=args):
                self.assertEqual(self.invoke(*args).returncode, 2)

if __name__ == '__main__':
    unittest.main()
