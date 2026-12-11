import json
import subprocess
import sys
import unittest
from pathlib import Path

CLI = Path(__file__).with_name('physics_checks.py')


def run(case):
    return subprocess.run([sys.executable, '-B', str(CLI)], input=json.dumps(case),
                          text=True, capture_output=True)


class PhysicsChecks(unittest.TestCase):
    def test_mass_balance_detects_missing_storage(self):
        case = {'kind': 'mass_balance', 'case': 'water tank',
                'evidence': 'synthetic water tank fixture', 'unit': 'kg/s',
                'inflows': [3.0], 'outflows': [2.0], 'storage_rate': 1.0,
                'atol': 1e-9, 'rtol': 0.0}
        result = run(case)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['status'], 'PASS')
        case['storage_rate'] = 0.0
        result = run(case)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)['status'], 'FAIL')

    def test_invalid_inputs_never_pass(self):
        base = {'kind': 'mass_balance', 'case': 'tank', 'evidence': 'fixture',
                'unit': 'kg/s', 'inflows': [1], 'outflows': [1],
                'storage_rate': 0, 'atol': 0, 'rtol': 0}
        for key, invalid in [('inflows', [-1]), ('outflows', [True]), ('storage_rate', float('nan')),
                             ('atol', -1), ('rtol', 1), ('evidence', ''), ('unit', 'kg')]:
            with self.subTest(key=key):
                result = run({**base, key: invalid})
                self.assertEqual(result.returncode, 2)
                self.assertEqual(json.loads(result.stdout)['status'], 'UNRESOLVED')
        del base['storage_rate']
        self.assertEqual(run(base).returncode, 2)
        duplicate = subprocess.run([sys.executable, '-B', str(CLI)],
                                   input='{"kind":"mass_balance","kind":"mass_balance"}',
                                   capture_output=True, text=True)
        self.assertIn('duplicate', json.loads(duplicate.stdout)['error'])

    def test_dc_network_checks_local_current_and_voltage(self):
        case = {'kind': 'dc_network', 'case': 'small lamp circuit',
                'evidence': 'synthetic circuit fixture', 'nodes': {'gnd': 0, 'supply': 5},
                'voltage_unit': 'V', 'current_unit': 'A', 'power_unit': 'W',
                'branches': [{'id': 'source', 'from': 'gnd', 'to': 'supply', 'current': 1, 'voltage': -5},
                             {'id': 'lamp', 'from': 'supply', 'to': 'gnd', 'current': 1, 'voltage': 5}],
                'voltage_atol': 1e-9, 'current_atol': 1e-9, 'power_atol': 1e-9, 'rtol': 0.0}
        self.assertEqual(run(case).returncode, 0)
        case['branches'][1]['current'] = 0.5
        result = run(case)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)['checks']['current:supply']['status'], 'FAIL')
        case['branches'][1]['current'] = 1
        case['branches'][1]['voltage'] = 4
        result = run(case)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)['checks']['voltage:lamp']['status'], 'FAIL')
        case['branches'][1]['id'] = 'source'
        self.assertEqual(run(case).returncode, 2)

    def test_static_equilibrium_detects_unbalanced_moment(self):
        case = {'kind': 'static_equilibrium', 'case': 'supported shelf',
                'evidence': 'synthetic shelf fixture', 'origin': 'left support',
                'force_unit': 'N', 'position_unit': 'm', 'moment_unit': 'N*m',
                'forces': [{'position': [0, 0, 0], 'force': [0, 5, 0]},
                           {'position': [2, 0, 0], 'force': [0, 5, 0]},
                           {'position': [1, 0, 0], 'force': [0, -10, 0]}],
                'couples': [], 'force_atol': 1e-9, 'moment_atol': 1e-9, 'rtol': 0.0}
        self.assertEqual(run(case).returncode, 0)
        # A change of origin cannot change equilibrium for a balanced body.
        for item in case['forces']:
            item['position'][0] += 10.0
        self.assertEqual(run(case).returncode, 0)
        case['forces'][2]['position'][0] = 10.5
        result = run(case)
        self.assertEqual(result.returncode, 1)
        checks = json.loads(result.stdout)['checks']
        self.assertEqual(checks['force_y']['status'], 'PASS')
        self.assertEqual(checks['moment_z']['residual'], 5.0)
        self.assertEqual(checks['moment_z']['status'], 'FAIL')
        case['couples'] = [[0, 0, -5]]
        self.assertEqual(run(case).returncode, 0)
        case['position_unit'] = 'mm'
        self.assertEqual(run(case).returncode, 2)

    def test_energy_balance_requires_all_energy_transfers(self):
        case = {'kind': 'energy_balance', 'case': 'water circulation loop',
                'evidence': 'synthetic loop fixture', 'unit': 'W',
                'stream_in': [100.0], 'stream_out': [140.0],
                'heat_in': -10.0, 'work_in': 50.0, 'storage_rate': 0.0,
                'atol': 1e-9, 'rtol': 0.0}
        self.assertEqual(run(case).returncode, 0)
        case['work_in'] = 0.0
        self.assertEqual(run(case).returncode, 1)
        case['unit'] = 'J'
        result = run(case)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)['status'], 'UNRESOLVED')


if __name__ == '__main__':
    unittest.main()
