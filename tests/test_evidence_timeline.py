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

    def test_stage_precedence(self):
        examples = {
            'v2_evidence/register-receipt.json': 'setup',
            'v2_evidence/snapshot_initial/check/candidate.json': 'initial',
            'v2_evidence/check_revision2/coverage-report.json': 'revision 2',
            'v2_evidence/revision1/comparison.json': 'revision 1',
            'v2_evidence/comparison_revision1.json': 'revision 1',
            'v2_evidence/check_published/coverage.json': 'publication',
            'v2_evidence/parent_review_NEW/coverage.json': 'parent review',
            'v2_evidence/parent-review/coverage.json': 'parent review',
            'v2_evidence/approved_recheck/live_app/summary.json': 'approved continuation',
            'v2_evidence/check_negative_parent/coverage.json': 'negative control',
            'v2_evidence/negative/parent_review/coverage.json': 'negative control',
            'v2_evidence/app_before/summary.json': 'application',
            'v2_evidence/random_dir/summary.json': 'other',
        }
        for path, expected in examples.items():
            with self.subTest(path=path):
                self.assertEqual(et.stage_for(path), expected)

    def test_gate_summaries(self):
        import json
        p = self.item('a', 'revision1/coverage.stdout', 10, json.dumps({
            'status': 'unresolved', 'candidate_version': 'r1',
            'mandatory': {'total': 4, 'passed': 2, 'failed': ['bad'],
                          'unresolved': ['unknown'], 'missing': []},
            'results': [{'secret': 'PRIVATE-MARKER'}],
        }))
        event = et.scan(self.root, 'v2')[0]
        self.assertEqual(et.summarize(self.root, event), ('unresolved', '2/4', 'r1'))
        p.write_text('{not json}', encoding='utf-8')
        self.assertEqual(et.summarize(self.root, event), ('unreadable', '', ''))
        p.write_text(json.dumps({'status': 'pass', 'mandatory': {'total': 1, 'passed': 2}}))
        self.assertEqual(et.summarize(self.root, event)[0], 'unreadable')


    def test_metadata_only_and_size_limit(self):
        p = self.item('a', 'candidate.json', 10, 'PRIVATE-MARKER')
        self.item('a', 'artifact.json', 20, '{"status":"unresolved","results":[]}')
        self.item('a', 'register-receipt.json', 30, '{"status":"pass"}')
        event, artifact, receipt = et.scan(self.root, 'v2')
        p.unlink()  # metadata-only event must not try to open stale/missing file
        self.assertEqual(et.summarize(self.root, event), ('recorded', '', ''))
        self.assertEqual(et.summarize(self.root, artifact), ('unresolved', '', ''))
        self.assertEqual(et.summarize(self.root, receipt), ('pass', '', ''))
        self.assertEqual(et.summarize(self.root, artifact, max_bytes=4)[0], 'unreadable')
        p = self.root / 'a' / artifact.path
        p.unlink()
        p.symlink_to(self.root / 'a' / receipt.path)
        self.assertEqual(et.summarize(self.root, artifact)[0], 'unreadable')

    def test_selected_summary_pointer_is_exact(self):
        import csv
        self.item('a', 'parent-review/coverage-report.json', 10)
        self.item('a', 'published/coverage.json', 20)
        self.item('b', 'parent_review/coverage.json', 30)
        self.item('c', 'parent_review/coverage.json', 40)
        f = self.root.parent / 'v2_run_summary.csv'
        with f.open('w', newline='') as handle:
            writer = csv.writer(handle)
            writer.writerow(['task', 'coverage_report', 'passed', 'total'])
            writer.writerows([
                ['a', 'v2_evidence/parent-review/coverage-report.json', '999', '1'],
                ['b', '../a/v2_evidence/parent-review/coverage-report.json', '1', '1'],
                ['c', 'v3_evidence/parent_review/coverage.json', '1', '1'],
            ])
        events = et.scan(self.root, 'v2')
        self.assertEqual(et.selected_reports(self.root, 'v2', events), {
            ('a', 'v2_evidence/parent-review/coverage-report.json')})
        self.assertEqual(et.selected_reports(self.root, 'v3', events), set())
        f.unlink()
        self.assertEqual(et.selected_reports(self.root, 'v2', events), set())

    def test_html_timeline_escaping_and_order(self):
        import json
        self.item('a<img>', 'initial/coverage.json', 2_000_000_000, json.dumps({
            'status': 'pass', 'candidate_version': 'v2-initial',
            'mandatory': {'total': 1, 'passed': 1, 'failed': [], 'unresolved': [], 'missing': []},
            'results': {'secret': 'PRIVATE-MARKER'},
        }))
        self.item('a<img>', 'basis.json', 1_000_000_000)
        self.item('a<img>', 'fixture.env', 3_000_000_000, 'PRIVATE-MARKER')
        events = et.scan(self.root, 'v2')
        page = et.render_html(self.root, 'v2', events, {('a<img>', 'v2_evidence/initial/coverage.json')})
        self.assertLess(page.index('v2_evidence/basis.json'), page.index('v2_evidence/initial/coverage.json'))
        self.assertIn('1970-01-01T00:00:01.000000000Z', page)
        self.assertIn('1.000 s', page)
        self.assertIn('a&lt;img&gt;', page)
        self.assertNotIn('a<img>', page)
        self.assertNotIn('PRIVATE-MARKER', page)
        self.assertIn('1/1', page)
        self.assertIn('SELECTED', page)
        self.assertIn('filesystem mtime', page)
        self.assertIn('not a benchmark score', page)
        self.assertIn('2 observations', page)

    def cli(self, *args):
        import subprocess, sys
        return subprocess.run([sys.executable, str(Path(et.__file__).resolve()),
                               '--tasks-root', str(self.root), *args],
                              capture_output=True, text=True)

    def test_cli_generates_only_requested_task(self):
        self.item('one', 'basis.json', 10)
        self.item('two', 'basis.json', 20)
        out = self.root.parent / 'report.html'
        result = self.cli('--task', 'one', '--output', str(out))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('1 observations', result.stdout)
        html = out.read_text()
        self.assertIn('<strong>one</strong>', html)
        self.assertNotIn('<strong>two</strong>', html)
        again = self.cli('--task', 'one', '--output', str(out))
        self.assertNotEqual(again.returncode, 0)
        self.assertEqual(out.read_text(), html)


    def test_cli_rejects_bad_scope_and_evidence_output(self):
        self.item('one', 'basis.json', 10)
        out = self.root.parent / 'report.html'
        for options in (['--task', 'missing'], ['--task', '../one'], ['--run', 'v9'], ['--run', '../x']):
            with self.subTest(options=options):
                result = self.cli(*options, '--output', str(out))
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(out.exists())
        inside = self.root / 'one' / 'v2_evidence' / 'report.html'
        self.assertNotEqual(self.cli('--output', str(inside)).returncode, 0)
        self.assertFalse(inside.exists())

    def test_explicit_empty_task_is_not_silently_skipped(self):
        self.item('one', 'basis.json', 10)
        (self.root / 'empty' / 'v2_evidence').mkdir(parents=True)
        out = self.root.parent / 'report.html'
        result = self.cli('--task', 'one', '--task', 'empty', '--output', str(out))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('empty', result.stderr)
        self.assertFalse(out.exists())

    def test_timelines_grouped_with_independent_elapsed_time(self):
        from html.parser import HTMLParser
        self.item('alpha', 'initial/candidate.json', 1_000_000_000)
        self.item('beta', 'basis.json', 2_000_000_000)
        self.item('alpha', 'revision1/candidate.json', 3_000_000_000)
        self.item('beta', 'initial/candidate.json', 4_000_000_000)
        page = et.render_html(self.root, 'v2', et.scan(self.root), set())

        class Groups(HTMLParser):
            def __init__(self):
                super().__init__()
                self.groups = {}
                self.current = None

            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == 'section' and 'task-timeline' in (a.get('class') or '').split():
                    self.current = a['data-task']
                    self.groups[self.current] = []
                if tag == 'time' and self.current:
                    self.groups[self.current].append(a['datetime'])

        parsed = Groups()
        parsed.feed(page)
        self.assertEqual(parsed.groups, {
            'alpha': ['1970-01-01T00:00:01.000000000Z', '1970-01-01T00:00:03.000000000Z'],
            'beta': ['1970-01-01T00:00:02.000000000Z', '1970-01-01T00:00:04.000000000Z'],
        })
        self.assertEqual(page.count('+0.000 s'), 2)
        self.assertEqual(page.count('+2.000 s'), 2)

    def test_filter_controls_and_row_metadata(self):
        from html.parser import HTMLParser
        self.item('alpha', 'initial/coverage.json', 10, '{"status":"fail","mandatory":{"total":1,"passed":0,"failed":["R1"],"unresolved":[],"missing":[]}}')
        self.item('beta', 'basis.json', 20)
        page = et.render_html(self.root, 'v2', et.scan(self.root), {('alpha', 'v2_evidence/initial/coverage.json')})

        class Controls(HTMLParser):
            def __init__(self):
                super().__init__()
                self.ids = set()
                self.rows = []
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if a.get('id'):
                    self.ids.add(a['id'])
                if tag == 'li' and 'event' in (a.get('class') or '').split():
                    self.rows.append(a)

        parser = Controls()
        parser.feed(page)
        self.assertTrue({'filter-task', 'filter-stage', 'filter-kind', 'filter-status', 'filter-query', 'filter-selected', 'filter-reset', 'filter-count'} <= parser.ids)
        self.assertEqual([(r['data-stage'], r['data-kind'], r['data-status'], r['data-selected']) for r in parser.rows], [('initial', 'coverage', 'fail', 'true'), ('setup', 'basis', 'recorded', 'false')])
        self.assertIn('script-src', page)
        self.assertNotIn('script-src \'unsafe-inline\'', page)

    def test_evidence_panel_contains_structured_data_not_private_payload(self):
        import json
        from html.parser import HTMLParser
        self.item('alpha', 'parent_review/coverage.json', 10, json.dumps({
            'status': 'fail', 'candidate_version': 'rev2',
            'mandatory': {'total': 2, 'passed': 1, 'failed': ['R1'], 'unresolved': [], 'missing': []},
            'results': [{'requirement_id': 'R1', 'mandatory': True, 'status': 'fail',
                         'observed': 42, 'observed_unit': 'mm', 'expected': {'kind': 'numeric', 'operator': '<=', 'limit': 40},
                         'method': 'PRIVATE-MARKER', 'evidence': 'PRIVATE-MARKER'}],
            'bindings': {'token': 'PRIVATE-MARKER'},
        }))
        self.item('alpha', 'basis.json', 5, json.dumps({'requirements': [{'id': 'R1', 'mandatory': True, 'kind': 'numeric', 'limit': 40, 'unit': 'mm', 'source': 'PRIVATE-MARKER'}]}))
        self.item('alpha', 'initial/candidate.json', 8, json.dumps({'version': 'rev1', 'checks': [{'requirement_id': 'R1', 'status': 'fail', 'observed': 45, 'method': 'PRIVATE-MARKER'}], 'bindings': {'token': 'PRIVATE-MARKER'}}))
        events = et.scan(self.root)
        page = et.render_html(self.root, 'v2', events, set())

        class Panel(HTMLParser):
            def __init__(self):
                super().__init__()
                self.rows = []
                self.panel = False
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                self.panel |= tag == 'aside' and a.get('id') == 'evidence-panel'
                if 'data-evidence' in a:
                    self.rows.append(json.loads(a['data-evidence'] or '{}'))

        parser = Panel()
        parser.feed(page)
        self.assertTrue(parser.panel)
        self.assertEqual(len(parser.rows), 3)
        basis, candidate, coverage = parser.rows
        self.assertEqual(basis['details']['requirements'][0]['id'], 'R1')
        self.assertEqual(candidate['details']['checks'][0]['observed'], 45)
        self.assertEqual(coverage['details']['mandatory']['failed'], ['R1'])
        self.assertEqual(coverage['details']['results'][0]['observed'], 42)
        self.assertEqual(coverage['details']['results'][0]['expected']['limit'], 40)
        self.assertNotIn('PRIVATE-MARKER', page)
        self.assertIn('id="evidence-data"', page)
        self.assertIn('aria-pressed', page)

    def test_agent_loop_partitions_observations(self):
        examples = {
            'basis.json': 'basis',
            'register-receipt.json': 'basis',
            'initial/candidate.json': 'candidate',
            'revision1/candidate.json': 'candidate',
            'revision1/coverage-report.json': 'verify',
            'revision1/artifact-report.json': 'verify',
            'revision1/comparison.json': 'revise',
            'negative_parent/coverage.json': 'negative',
            'published/candidate.json': 'publish',
            'parent_review/coverage.json': 'parent',
            'approved_recheck/coverage.json': 'continue',
            'app_applied/summary.json': 'continue',
            'misc/summary.json': 'other',
        }
        for index, rel in enumerate(examples):
            self.item('alpha', rel, index + 1)
        events = et.scan(self.root)
        self.assertEqual([et.loop_step(e) for e in events], list(examples.values()))

    def test_agent_loop_diagram_and_filter_match_event_counts(self):
        from html.parser import HTMLParser
        for i, path in enumerate(('basis.json', 'initial/candidate.json', 'initial/coverage.json', 'revision1/comparison.json', 'published/coverage.json', 'parent_review/coverage.json')):
            self.item('alpha', path, i+1)
        self.item('beta', 'initial/candidate.json', 10)
        page = et.render_html(self.root, 'v2', et.scan(self.root), set())

        class Flow(HTMLParser):
            def __init__(self):
                super().__init__()
                self.nodes = {}
                self.rows = []
                self.ids = set()
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if a.get('id'):
                    self.ids.add(a['id'])
                if 'data-flow-node' in a:
                    self.nodes[a['data-flow-node']] = int(a['data-count'] or 0)
                if tag == 'li' and 'event' in (a.get('class') or '').split():
                    self.rows.append(a['data-loop'])
        parser = Flow()
        parser.feed(page)
        self.assertTrue({'agent-loop', 'filter-loop'} <= parser.ids)
        self.assertEqual(sum(parser.nodes.values()), len(parser.rows))
        self.assertEqual(parser.nodes['candidate'], 2)
        self.assertEqual(parser.nodes['revise'], 1)
        self.assertEqual(parser.nodes['negative'], 0)
        self.assertIn('data-flow-edge="revise-candidate"', page)
        self.assertIn('schematic', page.lower())
