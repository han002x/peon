"""Synthetic journal tests; no benchmark artifacts are written."""
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'my-harness/trace_journal.py'
SPEC = importlib.util.spec_from_file_location('harness_journal', SCRIPT)
assert SPEC is not None and SPEC.loader is not None
J = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(J)


class JournalTests(unittest.TestCase):
    def test_refs_do_not_follow_symlinks_or_private_files(self):
        with tempfile.TemporaryDirectory() as d:
            r = Path(d)
            (r/'v3_evidence').mkdir()
            (r/'v3_evidence/basis.json').write_bytes(b'{}')
            self.assertEqual(J.refs(r, ['v3_evidence/basis.json']), [dict(
                path='v3_evidence/basis.json', bytes=2, sha256=hashlib.sha256(b'{}').hexdigest())])
            (r/'v3_evidence/token.txt').write_text('SYNTHETIC')
            (r/'v3_evidence/alias.json').symlink_to(r/'v3_evidence/basis.json')
            for p in ('../outside', 'v3_evidence/token.txt', 'v3_evidence/alias.json',
                      'v3_evidence//basis.json', 'v3_evidence/./basis.json', './v3_evidence/basis.json',
                      'v3_evidence\\basis.json', '', '/absolute', None):
                with self.subTest(p=p), self.assertRaises(ValueError):
                    J.refs(r, [p])
            self.assertIsNone(J.refs(r, None))
            self.assertEqual(J.refs(r, []), [])

    def test_start_and_finish_append_without_overwriting(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'worker.jsonl'
            base = dict(run='v3', task='alpha', actor='worker', step_id='worker:freeze',
                        attempt='basis', action='basis', depends_on=[])
            start = J.append_record(p, J.record(**base, event='start', inputs=[]))
            before = p.read_bytes()
            self.assertEqual(start['seq'], 1)
            finish = J.append_record(p, J.record(**base, event='finish', outputs=[],
                status='exited', exit_code=0, gate_status='pass', duration_ms=12))
            self.assertTrue(p.read_bytes().startswith(before))
            self.assertEqual(finish['seq'], 2)
            rows = [json.loads(line) for line in p.read_text().splitlines()]
            self.assertEqual(rows[0]['inputs'], [])
            self.assertIsNone(rows[0]['outputs'])
            self.assertEqual(rows[1]['gate_status'], 'pass')
            self.assertIsNone(rows[1]['inputs'])
            self.assertEqual(rows[1]['outputs'], [])
            with self.assertRaises(ValueError):
                J.append_record(p, J.record(**base, event='finish'))
            self.assertEqual([json.loads(line) for line in p.read_text().splitlines()], rows)

    def test_refs_reject_hardlink_and_windows_absolute_spelling(self):
        with tempfile.TemporaryDirectory() as d:
            r = Path(d)
            (r/'token.json').write_text('SYNTHETIC')
            (r/'alias.json').hardlink_to(r/'token.json')
            (r/'C:').mkdir()
            (r/'C:/basis.json').write_text('{}')
            for path in ('alias.json', 'C:/basis.json'):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    J.refs(r, [path])

    def test_cli_records_actual_file_hash_and_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as d:
            r = Path(d)
            (r/'basis.json').write_text('{}')
            (r/'result.json').write_text('{"status":"fail","details":"synthetic payload"}')
            cmd = [sys.executable, str(SCRIPT), '--root', str(r), '--journal', str(r/'events/worker.jsonl'),
                   '--run', 'v3', '--task', 'alpha', '--actor', 'worker', '--step', 'gate1',
                   '--attempt', 'initial', '--action', 'coverage']
            subprocess.run(cmd+['begin', '--files', 'basis.json'], check=True)
            subprocess.run(cmd+['finish', '--files', 'result.json', '--status', 'exited', '--exit-code', '1',
                                '--gate-report', 'result.json', '--duration-ms', '8'], check=True)
            text = (r/'events/worker.jsonl').read_text()
            rows = [json.loads(s) for s in text.splitlines()]
            self.assertEqual(rows[-1]['gate_status'], 'fail')
            self.assertEqual(rows[-1]['exit_code'], 1)
            self.assertEqual(rows[-1]['outputs'][0]['sha256'], hashlib.sha256((r/'result.json').read_bytes()).hexdigest())
            self.assertNotIn('synthetic payload', text)

    def test_cli_unknown_gate_and_blocked_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            r = Path(d)
            (r/'bad.json').write_text('["pass"]')
            journal = r/'worker.jsonl'
            cmd = [sys.executable, str(SCRIPT), '--root', str(r), '--journal', str(journal), '--run', 'v3',
                   '--task', 'alpha', '--actor', 'worker', '--step', 'gate1', '--attempt', 'initial', '--action', 'coverage']
            subprocess.run(cmd+['begin'], check=True)
            before = journal.read_bytes()
            for output in ([], ['--files', 'bad.json']):
                p = subprocess.run(cmd+['finish', '--status', 'exited', '--exit-code', '0', '--gate-report', 'bad.json']+output,
                                   capture_output=True)
                self.assertNotEqual(p.returncode, 0)
                self.assertEqual(journal.read_bytes(), before)
            subprocess.run(cmd+['finish', '--status', 'blocked'], check=True)
            row = json.loads(journal.read_text().splitlines()[-1])
            self.assertEqual(row['status'], 'blocked')
            self.assertIsNone(row['outputs'])
            self.assertIsNone(row['exit_code'])
            self.assertIsNone(row['gate_status'])

    def test_append_rejects_duplicate_json_fields_and_nonregular_journal(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'worker.jsonl'
            base = dict(run='v3', task='alpha', actor='worker', step_id='worker:freeze',
                        attempt='basis', action='basis', depends_on=[])
            J.append_record(p, J.record(**base, event='start'))
            # Even if the final parsed value matches, duplicate fields are not a strict record.
            p.write_text(p.read_text().replace('"schema":1', '"schema":2,"schema":1'))
            before = p.read_bytes()
            with self.assertRaises(ValueError):
                J.append_record(p, J.record(**base, event='finish'))
            self.assertEqual(p.read_bytes(), before)
            p.unlink()
            outside = Path(d)/'outside.jsonl'
            outside.write_text('')
            p.hardlink_to(outside)
            with self.assertRaises(ValueError):
                J.append_record(p, J.record(**base, event='start'))
            self.assertEqual(outside.read_text(), '')

    def test_strict_scope_lifecycle_and_schema(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'worker.jsonl'
            base = dict(run='v3', task='alpha', actor='worker', step_id='worker:freeze',
                        attempt='basis', action='basis', depends_on=[])
            row = J.append_record(p, J.record(**base, event='start'))
            before = p.read_bytes()
            for invalid in ({'schema': True}, {'seq': True}, {'time_utc': '2026-02-30T01:02:03Z'},
                {'inputs': [{'path': 'basis.json', 'sha256': 123, 'bytes': 1}]},
                {'inputs': [{'path': 'private/credential.json', 'sha256': 'a'*64, 'bytes': 1}]},
                {'outputs': []}, {'raw': 'SYNTHETIC'}, {'depends_on': ['worker:freeze']},
                {'depends_on': ['parent:review', 'parent:review']}, {'status': ''}):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    J.validate_record({**row, **invalid})
            for invalid in ({'task': 'foreign'}, {'run': 'v4'}, {'attempt': 'initial'},
                            {'depends_on': ['parent:review']}):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    J.append_record(p, J.record(**{**base, **invalid}, event='finish'))
            with self.assertRaises(ValueError):
                J.append_record(p, J.record(**base, event='start'))
            self.assertEqual(p.read_bytes(), before)
