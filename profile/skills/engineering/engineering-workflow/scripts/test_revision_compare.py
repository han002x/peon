"""Exercise the revision comparison CLI using coverage and artifact reports."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from engineering_workflow import coverage, register

SCRIPT = Path(__file__).with_name('revision_compare.py')


class RevisionCompareTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.basis = {'requirements': [
            {'id': rid, 'mandatory': mandatory, 'source': 'request',
             'criterion': rid, 'method': 'independent check', 'kind': 'manual'}
            for rid, mandatory in [('A', True), ('B', True), ('C', True), ('D', False)]
        ]}
        self.receipt = register(self.basis)
        self.basis_path = self.write('basis', self.basis)
        self.receipt_path = self.write('receipt', self.receipt)

    def write(self, name, obj):
        path = self.root / (name + '.json')
        path.write_text(json.dumps(obj), encoding='utf-8')
        return str(path)

    def candidate_report(self, version, statuses):
        return coverage(self.basis, {'version': version, 'checks': [
            {'requirement_id': rid, 'method': 'review', 'evidence': version + '.txt',
             'status': status} for rid, status in statuses.items()
        ]}, self.receipt)

    def run_compare(self, reports, manifest=None):
        command = [sys.executable, '-B', str(SCRIPT), self.basis_path, self.receipt_path]
        if manifest is None:
            command.append('--no-artifacts')
        else:
            command += ['--manifest', self.write('manifest', manifest)]
        for n, (req, artifact) in enumerate(reports):
            command += ['--attempt', self.write(f'coverage{n}', req),
                        '-' if artifact is None else self.write(f'artifact{n}', artifact)]
        return subprocess.run(command, capture_output=True, text=True)

    def test_requirement_transitions(self):
        before = self.candidate_report('v1', {'A': 'fail', 'B': 'pass', 'D': 'pass'})
        after = self.candidate_report('v2', {'A': 'pass', 'B': 'fail', 'D': 'fail'})
        result = self.run_compare([(before, None), (after, None)])
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['mandatory']['resolved'], ['A'])
        self.assertEqual(report['mandatory']['remaining'], ['C'])
        self.assertEqual(report['mandatory']['newly_failing'], ['B'])
        self.assertEqual(report['optional']['newly_failing'], ['D'])
        self.assertEqual(report['mandatory']['current_unresolved'], ['C'])
        self.assertEqual(report['status'], 'fail')
        self.assertFalse(report['certification'])

    def test_artifact_transitions_include_unreported_zip_members(self):
        manifest = {'files': [{'path': 'results.csv'}, {'path': 'report.pdf'},
                              {'path': 'package.zip', 'members': [{'path': 'data.json'}]}]}
        before = self.candidate_report('v1', {'A': 'pass', 'B': 'pass', 'C': 'pass'})
        after = self.candidate_report('v2', {'A': 'pass', 'B': 'pass', 'C': 'pass'})
        # Gate rows for a broken CSV and unsupported native file, then a missing ZIP.
        previous = {'status': 'fail', 'results': [
            {'path': 'results.csv', 'status': 'fail', 'message': 'CSV row width mismatch'},
            {'path': 'report.pdf', 'status': 'unresolved', 'message': 'native parser required for .pdf'},
            {'path': 'package.zip', 'status': 'pass', 'message': 'exact ZIP membership'},
            {'path': 'package.zip!data.json', 'status': 'pass', 'message': 'payload readable'}]}
        current = {'status': 'fail', 'results': [
            {'path': 'results.csv', 'status': 'pass', 'message': 'payload readable'},
            {'path': 'report.pdf', 'status': 'unresolved', 'message': 'native parser required for .pdf'},
            {'path': 'package.zip', 'status': 'fail', 'message': 'required exact file path missing'}]}
        result = self.run_compare([(before, previous), (after, current)], manifest)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['artifacts']['resolved'], ['results.csv'])
        self.assertEqual(report['artifacts']['remaining'], ['report.pdf'])
        self.assertEqual(report['artifacts']['newly_failing'], ['package.zip', 'package.zip!data.json'])
        self.assertEqual(report['artifacts']['current_unresolved'], ['package.zip!data.json', 'report.pdf'])
        self.assertEqual(report['artifacts']['current_unreported'], ['package.zip!data.json'])
        self.assertEqual(report['status'], 'fail')

    def test_incomplete_coverage_report_is_rejected(self):
        before = self.candidate_report('v1', {'A': 'fail'})
        after = self.candidate_report('v2', {'A': 'pass', 'B': 'pass', 'C': 'pass'})
        after['results'] = [r for r in after['results'] if r['requirement_id'] != 'C']
        result = self.run_compare([(before, None), (after, None)])
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn('coverage', result.stderr)

    def test_changed_criterion_is_rejected_even_with_original_hash(self):
        before = self.candidate_report('v1', {'A': 'fail'})
        after = self.candidate_report('v2', {'A': 'pass', 'B': 'pass', 'C': 'pass'})
        after['results'][0]['criterion'] = 'different criterion'
        result = self.run_compare([(before, None), (after, None)])
        self.assertEqual(result.returncode, 2, result.stdout)

    def test_inconsistent_coverage_summary_is_rejected(self):
        before = self.candidate_report('v1', {'A': 'fail'})
        after = self.candidate_report('v2', {'A': 'pass', 'B': 'pass', 'C': 'pass'})
        after['mandatory']['passed'] = 2
        result = self.run_compare([(before, None), (after, None)])
        self.assertEqual(result.returncode, 2, result.stdout)

    def test_replayed_version_alias_is_rejected(self):
        attempts = [(self.candidate_report(v, {}), None) for v in ['v1', 'v2', ' v1 ']]
        result = self.run_compare(attempts)
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn('version', result.stderr)

    def test_nonadjacent_version_replay_is_rejected(self):
        result = self.run_compare([(self.candidate_report(v, {}), None)
                                   for v in ['v1', 'v2', 'v1']])
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn('version', result.stderr)

    def test_changed_basis_report_is_rejected(self):
        before = self.candidate_report('v1', {})
        after = self.candidate_report('v2', {})
        changed = dict(self.basis, revision='changed')
        after['basis_sha256'] = register(changed)['basis_sha256']
        result = self.run_compare([(before, None), (after, None)])
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn('basis', result.stderr)

    def test_changed_basis_file_is_rejected(self):
        before = self.candidate_report('v1', {})
        after = self.candidate_report('v2', {})
        self.basis_path = self.write('basis', dict(self.basis, revision='changed'))
        result = self.run_compare([(before, None), (after, None)])
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn('receipt', result.stderr)

    def test_clean_automatic_result_is_not_certification(self):
        before = self.candidate_report('v1', {'A': 'fail'})
        after = self.candidate_report('v2', {'A': 'pass', 'B': 'pass', 'C': 'pass'})
        manifest = {'files': [{'path': 'report.txt'}]}
        bad = {'status': 'fail', 'results': [
            {'path': 'report.txt', 'status': 'fail', 'message': 'missing'}]}
        good = {'status': 'pass', 'results': [
            {'path': 'report.txt', 'status': 'pass', 'message': 'payload readable'}]}
        result = self.run_compare([(before, bad), (after, good)], manifest)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['artifacts']['resolved'], ['report.txt'])
        self.assertEqual(report['status'], 'pass')
        self.assertFalse(report['certification'])

    def test_native_parser_finding_stays_unresolved(self):
        before, after = (self.candidate_report(v, {'A': 'pass', 'B': 'pass', 'C': 'pass'})
                         for v in ('v1', 'v2'))
        manifest = {'files': [{'path': 'report.pdf'}]}
        native = {'status': 'unresolved', 'results': [
            {'path': 'report.pdf', 'status': 'unresolved', 'message': 'native parser required for .pdf'}]}
        result = self.run_compare([(before, native), (after, native)], manifest)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['status'], 'unresolved')
        self.assertEqual(report['artifacts']['remaining'], ['report.pdf'])


if __name__ == '__main__':
    unittest.main()
