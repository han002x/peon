"""Integration tests for the civilian inventory verifier and existing gates."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
VERIFIER = HERE / 'verify_inventory.py'
COVERAGE = HERE.parent.parent / 'engineering-workflow' / 'scripts' / 'engineering_workflow.py'


class InventoryVerificationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.delivered = self.root / 'delivered'
        self.delivered.mkdir()
        self.source = self.root / 'stock.csv'
        self.source.write_text('item,opening,received,issued\npaper,12,5,4\npens,8,3,2\n', encoding='utf-8')
        self.artifact = self.delivered / 'closing.csv'
        self.artifact.write_text('item,closing\npens,9\npaper,13\n', encoding='utf-8')
        self.basis = self.root / 'basis.json'
        self.basis.write_text(json.dumps({'requirements': [
            {'id': 'INV-SET', 'mandatory': True, 'source': 'Example contract §1',
             'criterion': 'Exactly all source items, uniquely listed',
             'method': 'Compare item sets', 'kind': 'manual'},
            {'id': 'INV-BAL', 'mandatory': True, 'source': 'Example contract §2',
             'criterion': 'Each closing count equals opening + received - issued',
             'method': 'Sum absolute per-item errors', 'kind': 'numeric',
             'operator': '==', 'limit': 0, 'unit': 'count'},
        ]}), encoding='utf-8')
        self.receipt = self.root / 'receipt.json'
        registration = self.run_cli(COVERAGE, 'register', self.basis)
        self.assertEqual(registration.returncode, 0, registration.stderr)
        self.receipt.write_text(registration.stdout, encoding='utf-8')
        self.candidate = self.root / 'candidate.json'

    def run_cli(self, script, *args):
        return subprocess.run([sys.executable, '-B', str(script), *map(str, args)],
                              capture_output=True, text=True, check=False)

    def verify(self, version='example-v1'):
        result = self.run_cli(VERIFIER, '--version', version, self.source, self.artifact)
        self.candidate.write_text(result.stdout, encoding='utf-8')
        return result

    def coverage(self):
        return self.run_cli(COVERAGE, 'coverage', self.basis, self.candidate, self.receipt)

    def artifacts(self):
        manifest = self.root / 'manifest.json'
        manifest.write_text(json.dumps({'files': [{'path': 'closing.csv',
            'columns': ['item', 'closing'], 'rows': 2, 'numeric_columns': ['closing']}]}), encoding='utf-8')
        return self.run_cli(HERE / 'verify_artifacts.py', self.delivered, manifest)

    def test_valid_artifact_passes_both_existing_gates(self):
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stderr)
        candidate = json.loads(result.stdout)
        self.assertEqual(candidate['version'], 'example-v1')
        for role, path in [('input', self.source), ('artifact', self.artifact), ('verifier', VERIFIER)]:
            self.assertEqual(candidate['bindings'][role]['sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual({row['requirement_id']: row.get('observed', row.get('status'))
                          for row in candidate['checks']}, {'INV-SET': 'pass', 'INV-BAL': 0})
        coverage = self.coverage()
        self.assertEqual(coverage.returncode, 0, coverage.stderr)
        self.assertEqual(json.loads(coverage.stdout)['mandatory']['passed'], 2)
        integrity = self.artifacts()
        self.assertEqual(integrity.returncode, 0, integrity.stdout + integrity.stderr)

    def test_corrupted_counts_with_same_total_fail_coverage(self):
        self.artifact.write_text('item,closing\npens,13\npaper,9\n', encoding='utf-8')
        result = self.verify('example-v2')
        self.assertEqual(result.returncode, 1, result.stderr)
        candidate = json.loads(result.stdout)
        self.assertEqual(candidate['checks'][1]['observed'], 8)
        self.assertEqual(candidate['bindings']['artifact']['sha256'],
                         hashlib.sha256(self.artifact.read_bytes()).hexdigest())
        coverage = self.coverage()
        self.assertEqual(coverage.returncode, 1, coverage.stderr)
        self.assertEqual(json.loads(coverage.stdout)['mandatory']['failed'], ['INV-BAL'])
        # A structurally valid artifact can still be semantically wrong.
        integrity = self.artifacts()
        self.assertEqual(integrity.returncode, 0, integrity.stdout + integrity.stderr)

    def test_mismatched_items_fail_without_inventing_numeric_observations(self):
        for label, text in [('missing', 'item,closing\npens,9\n'),
                            ('extra', 'item,closing\npens,9\npaper,13\nclips,1\n')]:
            with self.subTest(label=label):
                self.artifact.write_text(text, encoding='utf-8')
                result = self.verify(label)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertTrue(result.stdout, result.stderr)
                self.assertEqual(json.loads(result.stdout)['checks'][1]['status'], 'unresolved')
                coverage = self.coverage()
                self.assertEqual(coverage.returncode, 1, coverage.stderr)
                mandatory = json.loads(coverage.stdout)['mandatory']
                self.assertEqual(mandatory['failed'], ['INV-SET'])
                self.assertEqual(mandatory['unresolved'], ['INV-BAL'])

    def test_invalid_data_never_produces_a_passing_candidate(self):
        for role, text in [
            ('artifact', 'item,closing\npens,0\npens,9\npaper,13\n'),
            ('artifact', 'item,closing\npens,9,extra\npaper,13\n'),
            ('artifact', 'item,closing\npens,NaN\npaper,13\n'),
            ('artifact', 'item,closing\npens,-1\npaper,13\n'),
            ('artifact', 'item,closing\npens,9\npaper\n'),
            ('source', 'item,opening,received,issued\npaper,0,0,0\npaper,12,5,4\npens,8,3,2\n'),
            ('source', 'item,opening,received,issued\n'),
            ('source', 'item,opening,received,issued\npaper,12,5,18\npens,8,3,2\n'),
            ('source', 'item,opening,received,issued\n,12,5,4\npens,8,3,2\n'),
            ('source', None), ('artifact', None),
        ]:
            with self.subTest(role=role, text=text):
                path = self.source if role == 'source' else self.artifact
                original = path.read_bytes()
                try:
                    if text is None:
                        path.unlink()
                    else:
                        path.write_text(text, encoding='utf-8')
                    result = self.verify('invalid-data')
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertEqual(result.stdout, '')
                    self.assertIn('unresolved', result.stderr)
                    self.assertEqual(self.coverage().returncode, 2)
                finally:
                    path.write_bytes(original)

    def test_blank_candidate_version_is_invalid(self):
        result = self.verify('  ')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(result.stdout, '')


if __name__ == '__main__':
    unittest.main()
