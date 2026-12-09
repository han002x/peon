import os
import tempfile
import unittest
from pathlib import Path
from tools import evidence_timeline as et


class TimelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'tasks'
        self.root.mkdir()

    def item(self, task, rel, ns, content='{}', run='v2'):
        p = self.root / task / (run + '_evidence') / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        os.utime(p, ns=(ns, ns))
        return p

    def test_sorted_observations(self):
        self.item('zeta', 'initial/candidate.json', 20)
        self.item('alpha', 'revision2/coverage.stdout', 10)
        self.item('alpha', 'initial/coverage-report.json', 20)
        self.item('zeta', 'basis.json', 20)
        events = et.scan(self.root, 'v2')
        self.assertEqual([(e.task, e.path, e.mtime_ns) for e in events], [
            ('alpha', 'v2_evidence/revision2/coverage.stdout', 10),
            ('alpha', 'v2_evidence/initial/coverage-report.json', 20),
            ('zeta', 'v2_evidence/basis.json', 20),
            ('zeta', 'v2_evidence/initial/candidate.json', 20),
        ])


    def test_scoped_discovery(self):
        self.item('a', 'basis.json', 10)
        self.item('a', 'fixture.env', 11, 'PRIVATE-MARKER')
        self.item('a', 'private_api_token', 12, 'PRIVATE-MARKER')
        self.item('a', 'venv/lib/coverage.json', 13, 'PRIVATE-MARKER')
        self.item('a', 'extracted/basis.json', 14)
        self.item('a', '.hidden/candidate.json', 15)
        self.item('a', 'revision1/delivery/coverage.json', 16)
        self.item('b', 'basis.json', 17)
        self.item('a', 'basis.json', 18, run='v3')
        e = self.root / 'a' / 'v2_evidence'
        (e / 'candidate.json').symlink_to(e / 'private_api_token')
        (e / 'parent_alias').symlink_to(self.root / 'b' / 'v2_evidence', target_is_directory=True)
        (self.root / 'alias').symlink_to(self.root / 'a', target_is_directory=True)
        self.assertEqual([x.path for x in et.scan(self.root, 'v2', ['a'])], ['v2_evidence/basis.json'])
        self.assertEqual([x.mtime_ns for x in et.scan(self.root, 'v3', ['a'])], [18])
        with self.assertRaises(ValueError):
            et.scan(self.root, 'v2', ['../a'])
        with self.assertRaises(ValueError):
            et.scan(self.root, 'v2', ['alias'])
        with self.assertRaises(ValueError):
            et.scan(self.root, '../evil')
