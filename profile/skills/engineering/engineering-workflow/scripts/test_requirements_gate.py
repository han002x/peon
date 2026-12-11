"""CLI regression tests for the requirements register and coverage gate."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = [sys.executable, str(Path(__file__).resolve().with_name('engineering_workflow.py'))]


class RequirementsGateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.basis = {'requirements': [
            {'id': 'R1', 'mandatory': True, 'source': 'spec rev A §2',
             'criterion': 'Maximum deflection', 'method': 'Independent calculation',
             'kind': 'numeric', 'operator': '<=', 'limit': 10, 'unit': 'mm'},
            {'id': 'R2', 'mandatory': True, 'source': 'request §3',
             'criterion': 'Report contains drawing revision', 'method': 'Inspect report',
             'kind': 'manual'},
        ]}
        self.candidate = {'checks': [
            {'requirement_id': 'R1', 'observed': 8.2, 'unit': 'mm',
             'method': 'Recompute from load data', 'evidence': 'calculation table row 4'},
            {'requirement_id': 'R2', 'status': 'pass',
             'method': 'Open final report', 'evidence': 'report page 2'},
        ]}

    def write(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data), encoding='utf-8')
        return str(path)

    def run_cli(self, *args):
        proc = subprocess.run(CLI + list(args), capture_output=True, text=True)
        return proc, json.loads(proc.stdout) if proc.stdout else None

    def freeze(self):
        proc, receipt = self.run_cli('register', self.write('basis.json', self.basis))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(receipt['status'], 'pass')
        return self.write('receipt.json', receipt)

    def coverage(self, receipt=None):
        if receipt is None:
            receipt = self.freeze()
        return self.run_cli('coverage', self.write('basis.json', self.basis),
                            self.write('candidate.json', self.candidate), receipt)

    def test_complete_register_and_evidence_pass(self):
        proc, report = self.coverage()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(report['status'], 'pass')
        self.assertEqual(report['mandatory']['total'], 2)
        self.assertEqual(report['mandatory']['passed'], 2)
        self.assertEqual(report['mandatory']['missing'], [])
        self.assertEqual([r['status'] for r in report['results']], ['pass', 'pass'])

    def test_missing_mandatory_check_blocks_coverage(self):
        self.candidate['checks'].pop()
        proc, report = self.coverage()
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(report['status'], 'unresolved')
        self.assertEqual(report['mandatory']['missing'], ['R2'])
        self.assertEqual(report['mandatory']['passed'], 1)

    def test_missing_optional_check_reported_without_blocking(self):
        self.basis['requirements'][1]['mandatory'] = False
        self.candidate['checks'].pop()
        proc, report = self.coverage()
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(report['optional']['missing'], ['R2'])

    def test_frozen_requirement_edits_rejected(self):
        for change in ('delete', 'downgrade', 'relax', 'source'):
            with self.subTest(change=change):
                original = json.loads(json.dumps(self.basis))
                receipt = self.freeze()
                if change == 'delete':
                    self.basis['requirements'].pop()
                elif change == 'downgrade':
                    self.basis['requirements'][1]['mandatory'] = False
                elif change == 'relax':
                    self.basis['requirements'][0]['limit'] = 100
                else:
                    self.basis['requirements'][0]['source'] = 'another revision'
                proc, _ = self.coverage(receipt)
                self.assertEqual(proc.returncode, 2)
                self.assertIn('frozen receipt', proc.stderr)
                self.basis = original

    def test_numeric_failure_cannot_be_overridden_by_claimed_pass(self):
        self.candidate['checks'][0].update(observed=11, status='pass')
        proc, report = self.coverage()
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(report['status'], 'fail')
        self.assertEqual(report['mandatory']['failed'], ['R1'])

    def test_invalid_or_missing_evidence_blocks_coverage(self):
        for patch in ({'evidence': '  '}, {'method': None}, {'unit': 'cm'},
                      {'observed': True}, {'observed': '8.2'}, {'status': 'unresolved'}):
            with self.subTest(patch=patch):
                original = self.candidate['checks'][0].copy()
                self.candidate['checks'][0].update(patch)
                proc, report = self.coverage()
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(report['mandatory']['unresolved'], ['R1'])
                self.candidate['checks'][0] = original

    def test_manual_unknown_or_failure_blocks_coverage(self):
        for state, expected in [('not_applicable', 'unresolved'), ('fail', 'fail')]:
            with self.subTest(state=state):
                self.candidate['checks'][1]['status'] = state
                proc, report = self.coverage()
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(report['status'], expected)

    def test_unresolved_requirement_cannot_be_claimed_pass(self):
        self.basis['requirements'][1]['kind'] = 'unresolved'
        proc, report = self.coverage()
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(report['results'][1]['reason'], 'unresolved_requirement')

    def test_duplicate_unknown_or_malformed_checks_rejected(self):
        for extra in (self.candidate['checks'][0], {'requirement_id': 'R999'}, None):
            with self.subTest(extra=extra):
                self.candidate['checks'].append(extra)
                proc, _ = self.coverage()
                self.assertEqual(proc.returncode, 2)
                self.candidate['checks'].pop()

    def test_invalid_register_rejected(self):
        for patch in ({'source': ''}, {'criterion': None}, {'method': ' '},
                      {'limit': True}, {'unit': ''}, {'operator': '!='},
                      {'kind': 'manual'}, {'id': 'R2'}, {'mandatory': 1}):
            with self.subTest(patch=patch):
                original = self.basis['requirements'][0].copy()
                self.basis['requirements'][0].update(patch)
                proc, _ = self.run_cli('register', self.write('basis.json', self.basis))
                self.assertEqual(proc.returncode, 2)
                self.basis['requirements'][0] = original

    def test_no_mandatory_requirements_rejected(self):
        for req in self.basis['requirements']:
            req['mandatory'] = False
        proc, _ = self.run_cli('register', self.write('basis.json', self.basis))
        self.assertEqual(proc.returncode, 2)

    def test_duplicate_json_keys_rejected(self):
        raw = self.root / 'duplicate.json'
        raw.write_text(json.dumps(self.basis).replace('"mandatory": true',
                       '"mandatory": false, "mandatory": true', 1))
        proc, _ = self.run_cli('register', str(raw))
        self.assertEqual(proc.returncode, 2)
        self.assertIn('duplicate JSON key', proc.stderr)

    def test_nonfinite_json_rejected(self):
        self.candidate['checks'][0]['observed'] = float('nan')
        proc, report = self.coverage()
        self.assertEqual(proc.returncode, 2)
        self.assertIsNone(report)


if __name__ == '__main__':
    unittest.main()
