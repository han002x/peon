import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
CLI = [sys.executable, str(HERE / 'engineering_workflow.py')]


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, value):
        path = self.root / name
        path.write_text(json.dumps(value))
        return str(path)

    def evaluate(self, basis, candidate):
        result = subprocess.run(CLI + ['evaluate', self.write('basis.json', basis),
                                      self.write('candidate.json', candidate),
                                      str(self.root / 'ledger.json')],
                                capture_output=True, text=True)
        return result, json.loads(result.stdout) if result.stdout else None

    def test_sizing_failure_then_feasible_candidate_recorded(self):
        basis = {'requirements': [{'id': 'ampacity', 'mandatory': True,
                                  'source': 'rated schedule', 'operator': '>=',
                                  'limit': 100, 'unit': 'A'}]}
        check = {'requirement_id': 'ampacity', 'observed': 90, 'unit': 'A',
                 'evidence': 'independent calculation', 'failure_type': 'design'}
        result, report = self.evaluate(basis, {'version': 1, 'checks': [check]})
        self.assertEqual((result.returncode, report['feasibility'], report['next_stage']), (1, 'fail', 'design'))
        check['observed'] = 110
        result, report = self.evaluate(basis, {'version': 2, 'checks': [check]})
        self.assertEqual((result.returncode, report['feasibility']), (0, 'pass'))
        self.assertEqual(len(json.loads((self.root / 'ledger.json').read_text())['candidates']), 2)

    def test_spatial_missing_evidence_and_wrong_units_are_unresolved(self):
        basis = {'requirements': [{'id': 'clearance', 'mandatory': True, 'source': 'drawing',
                                  'operator': '>=', 'limit': 2, 'unit': 'm'}]}
        result, report = self.evaluate(basis, {'version': 1, 'checks': [
            {'requirement_id': 'clearance', 'observed': 3000, 'unit': 'mm', 'evidence': 'model'}]})
        self.assertEqual((result.returncode, report['feasibility']), (1, 'unresolved'))

    def test_review_manual_finding_requires_evidence(self):
        basis = {'requirements': [{'id': 'record', 'mandatory': True, 'source': 'procedure', 'kind': 'manual'}]}
        result, report = self.evaluate(basis, {'version': 1, 'checks': [
            {'requirement_id': 'record', 'status': 'pass'}]})
        self.assertEqual(report['feasibility'], 'unresolved')
        result, report = self.evaluate(basis, {'version': 2, 'checks': [
            {'requirement_id': 'record', 'status': 'pass', 'evidence': 'record page 2'}]})
        self.assertEqual(report['feasibility'], 'pass')

    def test_package_checks_actual_zip_members(self):
        archive = self.root / 'submission.zip'
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr('output/report.md', 'draft')
        result = subprocess.run(CLI + ['package', str(archive), 'report.md', 'schedule.csv'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)['missing'], ['schedule.csv'])

    def test_snapshots_prefer_feasible_over_cheaper_failure(self):
        artifact = self.root / 'report.csv'
        basis = {'objective_direction': 'minimize', 'requirements': [
            {'id': 'limit', 'mandatory': True, 'source': 'spec', 'operator': '<=', 'limit': 10, 'unit': 'm'}]}
        artifact.write_text('safe')
        check = {'requirement_id': 'limit', 'observed': 9, 'unit': 'm', 'evidence': 'independent check'}
        _, first = self.evaluate(basis, {'version': 1, 'complete': True, 'artifacts': [str(artifact)],
                                         'objective': 100, 'checks': [check]})
        artifact.write_text('unsafe')
        check['observed'] = 11
        _, second = self.evaluate(basis, {'version': 2, 'complete': True, 'artifacts': [str(artifact)],
                                          'objective': 1, 'checks': [check]})
        self.assertEqual(first['best_version'], 1)
        self.assertEqual(second['best_version'], 1)
        self.assertEqual((self.root / 'snapshots/1/report.csv').read_text(), 'safe')

    def test_changed_basis_does_not_promote_stale_snapshot(self):
        artifact = self.root / 'report.csv'
        artifact.write_text('v1')
        req = {'id': 'limit', 'mandatory': True, 'source': 'spec v1', 'operator': '<=', 'limit': 10, 'unit': 'm'}
        check = {'requirement_id': 'limit', 'observed': 9, 'unit': 'm', 'evidence': 'check'}
        self.evaluate({'requirements': [req]}, {'version': 1, 'complete': True, 'artifacts': [str(artifact)], 'checks': [check]})
        req['source'] = 'spec v2'
        _, report = self.evaluate({'requirements': [req]}, {'version': 2, 'checks': [check]})
        self.assertIsNone(report['best_version'])


if __name__ == '__main__':
    unittest.main()
