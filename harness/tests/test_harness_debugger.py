"""Synthetic fixtures for the read-only debugger data model and CLI."""
import hashlib
import json
from pathlib import Path
from html.parser import HTMLParser
import subprocess
import sys
import tempfile
import unittest

from tools import harness_debugger as H
from tools import agent_trace_flow as T

ROOT = Path(__file__).resolve().parents[1]


def evidence(path, stamp='2026-01-01T00:00:00Z', stage='initial', kind='coverage', **kw):
    return dict(source_type='file mtime', path=path, timestamp=stamp, stage=stage,
                kind=kind, status='pass', coverage='1/1', version='', selected=False,
                details={}, **kw)


def row(seq, event, step, *, actor='worker', task='a', run='v3', deps=(), **kw):
    base = dict(schema=1, run=run, task=task, actor=actor, seq=seq,
                time_utc=f'2026-01-01T00:00:{seq:02}Z', event=event,
                step_id=f'{actor}:{step}', attempt='initial', action='verify',
                depends_on=list(deps), inputs=None, outputs=None,
                status='running' if event == 'start' else 'exited',
                exit_code=0 if event == 'finish' else None, gate_status=None, duration_ms=None)
    base.update(kw)
    return base


class GraphTests(unittest.TestCase):
    def test_explicit_dependencies_and_missing_finish_are_separate(self):
        streams = {'worker': [row(1, 'start', 'one', inputs=[]), row(2, 'finish', 'one', outputs=[]),
                              row(3, 'start', 'two', deps=('worker:one', 'parent:missing'))],
                   'parent': [row(1, 'start', 'check', actor='parent', deps=('worker:one',))]}
        g = H.journal_graph('a', 'v3', streams)
        nodes = {n['id']: n for n in g['steps']}
        self.assertEqual(nodes['worker:one']['source'], 'worker journal stream')
        self.assertEqual([(r['line'],r['role']) for r in nodes['worker:one']['log_refs']], [(1,'start'),(2,'finish')])
        self.assertEqual(nodes['worker:one']['inputs'], [])
        self.assertEqual(nodes['worker:one']['outputs'], [])
        self.assertEqual(nodes['worker:two']['status'], 'running')
        self.assertIsNone(nodes['worker:two']['outputs'])
        self.assertIn('Finish not recorded', nodes['worker:two']['missing'])
        self.assertIn('Dependency not recorded: parent:missing', nodes['worker:two']['missing'])
        self.assertIn({'from': 'worker:one', 'to': 'worker:two', 'kind': 'dependency', 'label': 'Recorded dependency'}, g['edges'])
        self.assertIn({'from': 'worker:one', 'to': 'parent:check', 'kind': 'dependency', 'label': 'Recorded dependency'}, g['edges'])
        self.assertEqual([e for e in g['edges'] if e['kind'] == 'order'],
                         [{'from': 'worker:one', 'to': 'worker:two', 'kind': 'order', 'label': 'Observed actor order'}])
        self.assertTrue(all(e['from'] in nodes and e['to'] in nodes for e in g['edges']))


    def test_dependency_cycles_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'cycle'):
            H.journal_graph('a', 'v3', {'worker': [row(1, 'start', 'one', deps=('parent:two',))],
                                       'parent': [row(1, 'start', 'two', actor='parent', deps=('worker:one',))]})

    def test_malformed_journal_rows_are_rejected(self):
        for changes in ({'raw_command': 'private'}, {'schema': True}, {'status': 'pass'},
                        {'time_utc': '2026-01-01'}, {'depends_on': ['bad']},
                        {'inputs': [{'path':'token.txt','sha256':'0'*64,'bytes':2}]},
                        {'task':'other'}, {'actor':'parent'}, {'seq':2}, {'outputs':[]}):
            invalid = {**row(1, 'start', 'one'), **changes}
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                H.journal_graph('a', 'v3', {'worker': [invalid]})
        for rows in ([row(1, 'finish', 'one')], [row(1, 'start', 'one'), row(2, 'start', 'one')],
                     [row(1, 'start', 'one'), row(2, 'finish', 'one'), row(3, 'finish', 'one')],
                     [row(1, 'start', 'one'), row(2, 'finish', 'one', deps=('worker:two',))]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                H.journal_graph('a', 'v3', {'worker': rows})

    def test_information_recorded_references_match_exact_earlier_file_identity(self):
        ref = dict(path='v3_evidence/coverage.json', sha256='a'*64, bytes=10)
        changed = {**ref, 'sha256': 'b'*64}
        wrong_size = {**ref, 'bytes': 11}
        wrong_path = {**ref, 'path': 'v3_evidence/other/coverage.json'}
        streams = {'worker': [row(1, 'start', 'produce'), row(2, 'finish', 'produce', outputs=[ref]),
                              row(3, 'start', 'later', inputs=[ref, changed, wrong_size, wrong_path]),
                              row(4, 'finish', 'later', outputs=[changed]), row(5, 'start', 'final', inputs=[changed])],
                   'parent': [row(1, 'start', 'early', actor='parent', inputs=[ref]),
                              row(2, 'finish', 'early', actor='parent', outputs=[]),
                              row(3, 'start', 'review', actor='parent', inputs=[ref])]}
        graph = H.journal_graph('a', 'v3', streams)
        edges = list(graph['edges'])
        H.attach_records(graph, [], {})
        nodes = {n['id']: n for n in graph['steps']}
        def related(step, field, reference):
            items = nodes[step]['information'][field]
            return next(x['related_steps'] for x in items if x['provenance'] == 'recorded-reference' and reference in x['refs'])
        self.assertEqual(set(related('worker:produce', 'outputs', ref)), {'worker:later', 'parent:review'})
        self.assertEqual(related('worker:later', 'inputs', ref), ['worker:produce'])
        for unmatched in (changed, wrong_size, wrong_path):
            self.assertEqual(related('worker:later', 'inputs', unmatched), [])
        self.assertEqual(related('parent:early', 'inputs', ref), [])
        self.assertEqual(related('worker:final', 'inputs', changed), ['worker:later'])
        self.assertEqual(related('worker:later', 'outputs', changed), ['worker:final'])
        self.assertEqual(graph['edges'], edges)
        self.assertIsNone(nodes['worker:final']['outputs'])
        self.assertEqual(nodes['worker:final']['information']['outputs'], [])
        self.assertEqual(nodes['parent:early']['outputs'], [])

    def test_evidence_binding_requires_current_hash_and_preserves_leftovers(self):
        with tempfile.TemporaryDirectory() as d:
            task_root = Path(d)
            (task_root / 'v3_evidence').mkdir()
            path = 'v3_evidence/coverage.json'
            (task_root / path).write_bytes(b'{}')
            ref = dict(path=path, sha256=hashlib.sha256(b'{}').hexdigest(), bytes=2)
            streams = {'worker': [row(1, 'start', 'one'), row(2, 'finish', 'one', outputs=[ref])]}
            records = [evidence(path), evidence('v3_evidence/basis.json', kind='basis')]
            records[0]['selected'] = True
            g = H.attach_records(H.journal_graph('a', 'v3', streams), records, {}, task_root)
            self.assertTrue(g['steps'][0]['outputs'][0]['current_match'])
            self.assertEqual(g['steps'][0]['evidence'], [records[0]])
            self.assertEqual(g['steps'][1]['id'], 'gap:unlinked')
            self.assertEqual(g['steps'][1]['evidence'], [records[1]])
            self.assertEqual(g['selected_coverage'], path)
            self.assertEqual(g['steps'][0]['information']['outputs'][0]['kind'], 'selected-coverage')
            self.assertEqual(g['steps'][0]['information']['outputs'][0]['provenance'], 'recorded-reference')
            self.assertNotIn('current_match', ref)
            (task_root / path).write_bytes(b'[]')
            g = H.attach_records(H.journal_graph('a', 'v3', streams), records, {}, task_root)
            self.assertFalse(g['steps'][0]['outputs'][0]['current_match'])
            self.assertEqual(g['steps'][0]['evidence'], [])
            self.assertIn('File changed since recorded: '+path, g['steps'][0]['missing'])
            self.assertEqual(g['steps'][1]['evidence'], records)
            gap = g['steps'][1]
            self.assertIsNone(gap['inputs']); self.assertIsNone(gap['outputs'])
            self.assertEqual(gap['information']['outputs'], [])
            self.assertEqual({ref['path'] for item in gap['information']['inputs'] for ref in item['refs']},
                             {str(r['path']) for r in records})
            self.assertTrue(all(item['provenance'] == 'observed-evidence' and item['related_steps'] == []
                                for item in gap['information']['inputs']))
            self.assertEqual(g['steps'][0]['information']['outputs'][0]['kind'], 'file-reference')


class PayloadParser(HTMLParser):
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('id') == 'payload':
            self.payload = json.loads(attrs['data-json'])


class CLITests(unittest.TestCase):
    def test_journal_only_cli_and_output_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'tasks'
            task = root / 'a'
            events = task / 'v3_evidence/events'
            events.mkdir(parents=True)
            brief = 'Original & <example> __SCRIPT__'
            (task / 'instruction.md').write_text(brief)
            original = json.dumps(row(1, 'start', 'one', inputs=[])) + '\n'
            stream = events / 'worker.jsonl'
            stream.write_text(original)
            output = Path(d) / 'report.html'
            cmd = [sys.executable, str(ROOT / 'tools/harness_debugger.py'), '--tasks-root', str(root), '--run', 'v3', '--task', 'a']
            result = subprocess.run(cmd + ['--output', str(output)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('1 task', result.stdout)
            contents = output.read_text()
            p = PayloadParser(); p.feed(contents)
            graph = p.payload['tasks']['a']
            self.assertEqual(graph['context']['instruction']['text'], brief)
            self.assertEqual(graph['steps'][0]['status'], 'running')
            self.assertEqual(stream.read_text(), original)
            for f in (output, task / 'report.html'):
                res = subprocess.run(cmd + ['--output', str(f)], capture_output=True, text=True)
                self.assertNotEqual(res.returncode, 0)
            self.assertEqual(output.read_text(), contents)
            self.assertFalse((task / 'report.html').exists())


    def test_shared_journal_cli_records_bound_gate_and_parent_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp); root = d/'tasks'; task = root/'a'; ev = task/'v3_evidence'
            ev.mkdir(parents=True)
            (ev/'basis.json').write_text('{}')
            report = ev/'coverage.json'
            report.write_text(json.dumps({'status':'fail','mandatory':{'passed':0,'total':1,'failed':['check'],'unresolved':[],'missing':[]}}))
            def call(actor, step, action, phase, args, deps=()):
                cmd = [sys.executable,str(ROOT/'tools/trace_journal.py'), '--root',str(task),
                       '--journal',str(ev/'events'/f'{actor}.jsonl'),'--run','v3','--task','a',
                       '--actor',actor,'--step',step,'--action',action,'--attempt','initial']
                for dep in deps: cmd += ['--depends-on',dep]
                r = subprocess.run(cmd+[phase]+args,capture_output=True,text=True)
                self.assertEqual(r.returncode,0,r.stderr)
            call('worker','gate','coverage','begin',['--files','v3_evidence/basis.json'])
            call('worker','gate','coverage','finish',['--files','v3_evidence/coverage.json','--status','exited','--exit-code','0','--gate-report','v3_evidence/coverage.json'])
            call('parent','review','parent','begin',['--files','v3_evidence/coverage.json'],['worker:gate'])
            g = H.build_graphs(root,'v3',['a'],d/'report.html')['a']
            nodes = {n['id']:n for n in g['steps']}
            gate = nodes['worker:gate']
            self.assertEqual(gate['exit_code'],0)
            self.assertEqual(gate['gate_status'],'fail')
            self.assertEqual(gate['evidence'][-1]['coverage'],'0/1')
            self.assertTrue(gate['outputs'][0]['current_match'])
            self.assertIn({'from':'worker:gate','to':'parent:review','kind':'dependency','label':'Recorded dependency'},g['edges'])
            self.assertIsNone(g['selected_coverage'])

    def test_cli_exposes_only_current_trace_sources(self):
        import re
        result = subprocess.run([sys.executable, str(ROOT/'tools/harness_debugger.py'),
                                 '--help'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        flags = set(re.findall(r'--[a-z][a-z-]*', result.stdout))
        self.assertEqual(flags, {'--help', '--tasks-root', '--run', '--task',
                                 '--trace-root', '--log-offset', '--output'})

    def test_historical_29_synthetic_tasks_preserve_observations_and_scopes(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); root = d/'tasks'; logs = d/'logs/deleg_a'; logs.mkdir(parents=True)
            # The real corpus is not opened; every fixture has the same step ID/path shape.
            summary = ['task,coverage_report']
            for i in range(29):
                name = f'task-{i:02}'
                task = root/name
                for rel in ('v2_evidence/initial', 'v2_evidence/revision1'):
                    (task/rel).mkdir(parents=True)
                    (task/rel/'coverage.json').write_text(json.dumps({'status':'pass','mandatory':{'passed':1,'total':1,'failed':[],'unresolved':[],'missing':[]}}))
                (task/'instruction.md').write_text(name)
                summary.append(f'{name},v2_evidence/initial/coverage.json')
                (logs/f'task-{i}.log').write_text(f'goal: Second run: independently solve {name}\nstarted: 2026-01-01 08:00:00\n08:00:01 tool | -> terminal PRIVATE\n')
            (d/'v2_run_summary.csv').write_text('\n'.join(summary))
            graphs = H.build_graphs(root,'v2',None,d/'report.html',logs.parent)
            self.assertEqual(len(graphs),29)
            self.assertEqual(sum(len(n['evidence']) for g in graphs.values() for n in g['steps']),58)
            for name,g in graphs.items():
                self.assertEqual(g['context']['instruction']['text'],name)
                self.assertEqual(g['selected_coverage'],'v2_evidence/initial/coverage.json')
                self.assertEqual({e['kind'] for e in g['edges']},{'approximate'})
                self.assertTrue(all(r['task']==name for n in g['steps'] for r in n['log_refs']))
            self.assertNotIn('PRIVATE',json.dumps(graphs))
            (logs/'task-0.log').unlink()
            with self.assertRaisesRegex(ValueError,'Missing second-run transcripts'):
                H.build_graphs(root,'v2',None,d/'report.html',logs.parent)
            self.assertEqual(len(H.build_graphs(root,'v2',None,d/'report.html')),29)


class ImportTests(unittest.TestCase):
    def test_load_journals_rejects_unsafe_scope_and_nonmatching_stream(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'tasks'; folder = root / 'a/v3_evidence/events'
            folder.mkdir(parents=True)
            stream = folder / 'worker.jsonl'
            stream.write_text(json.dumps(row(1, 'start', 'one', actor='parent'))+'\n')
            for run, task in (('v3', 'a'), ('v3', '../tasks/a'), ('../v3', 'a')):
                with self.subTest(run=run, task=task), self.assertRaises(ValueError):
                    H.load_journals(root, run, task)
            stream.unlink()
            other = Path(d) / 'other.jsonl'
            other.write_text(json.dumps(row(1, 'start', 'one'))+'\n')
            stream.symlink_to(other)
            with self.assertRaises(ValueError): H.load_journals(root, 'v3', 'a')

    def test_hardlinked_trace_sources_are_not_read(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)/'tasks'; folder = root/'a/v3_evidence/events'
            folder.mkdir(parents=True)
            original = Path(d)/'original.jsonl'
            original.write_text(json.dumps(row(1,'start','one'))+'\n')
            (folder/'worker.jsonl').hardlink_to(original)
            with self.assertRaises(ValueError): H.load_journals(root, 'v3', 'a')


class HistoricalTests(unittest.TestCase):
    def test_information_context_is_available_not_recorded_input(self):
        rows = [evidence('v2_evidence/basis.json', stage='setup', kind='basis')]
        context = {'instruction': {'path': 'instruction.md', 'text': 'UNEMBEDDED-TEXT'},
                   'inputs': [{'path': 'environment/files/data.csv', 'bytes': 24, 'href': 'local'}]}
        graph = H.attach_records(H.historical_graph('a', 'v2', rows, []), rows, context)
        node = graph['steps'][0]
        self.assertIsNone(node['inputs'])
        available = [x for x in node['information']['inputs'] if x['provenance'] == 'available-context']
        self.assertEqual(len(available), 2)
        self.assertEqual([r for x in available for r in x['refs']],
                         [{'path': 'instruction.md'}, {'path': 'environment/files/data.csv', 'bytes': 24}])
        self.assertTrue(all('not' in x['description'].lower() and x['related_steps'] == [] for x in available))
        self.assertNotIn('UNEMBEDDED-TEXT', json.dumps(node['information']))

    def test_information_groups_retained_reports_without_claiming_outputs(self):
        prefix = 'v2_evidence/publication/'
        rows = [evidence(prefix + path, stage='publication', kind=kind) for path, kind in (
            ('candidate.json', 'candidate'), ('coverage.json', 'coverage'), ('artifact.json', 'artifact'),
            ('native.json', 'native'), ('app_comparison.json', 'app-readback'))]
        rows[1]['selected'] = True
        events = T.parse_log('started: 2026-01-01 08:00:00\n08:00:04 tool | -> terminal SECRET', 'a', 'task-1.log', '+08:00')
        graph = H.attach_records(H.historical_graph('a', 'v2', rows, events), rows, {})
        node = graph['steps'][0]
        self.assertIsNone(node['outputs'])
        out = node['information']['outputs']
        self.assertEqual({x['kind'] for x in out}, {'solution-version', 'selected-coverage', 'check-results', 'application-observation'})
        self.assertEqual({r['path'] for x in out for r in x['refs']}, {str(r['path']) for r in rows})
        self.assertTrue(all(x['provenance'] == 'observed-evidence' and 'not' in x['description'].lower() for x in out))
        log = next(x for x in node['information']['inputs'] if x['kind'] == 'log-observations')
        self.assertEqual(log['provenance'], 'observed-evidence')
        self.assertIn('±60 s', log['description'])
        self.assertNotIn('SECRET', json.dumps(node['information']))

    def test_information_possible_workflow_reuse_is_attempt_scoped_and_not_an_edge(self):
        rows = [evidence(f'v2_evidence/{path}', f'2026-01-01T00:00:{i:02}Z', stage, kind)
                for i, (path, stage, kind) in enumerate((
                    ('basis.json', 'setup', 'basis'), ('initial/candidate.json', 'initial', 'candidate'),
                    ('initial/coverage.json', 'initial', 'coverage'), ('negative/candidate.json', 'negative control', 'candidate'),
                    ('negative/coverage.json', 'negative control', 'coverage'), ('revision1/candidate.json', 'revision 1', 'candidate'),
                    ('revision1/coverage.json', 'revision 1', 'coverage'), ('revision1/comparison.json', 'revision 1', 'comparison'),
                    ('revision2/candidate.json', 'revision 2', 'candidate'), ('revision2/coverage.json', 'revision 2', 'coverage'),
                    ('published/candidate.json', 'publication', 'candidate'), ('parent/coverage.json', 'parent review', 'coverage')))]
        graph = H.historical_graph('a', 'v2', rows, [])
        original_edges = list(graph['edges'])
        H.attach_records(graph, rows, {})
        nodes = {r['path']: n for n in graph['steps'] for r in n['evidence']}
        def paths(path):
            node = nodes['v2_evidence/' + path]
            return {r['path'].removeprefix('v2_evidence/') for x in node['information']['inputs']
                    if x['provenance'] == 'expected-workflow' for r in x['refs']}
        self.assertIn('initial/candidate.json', paths('initial/coverage.json'))
        self.assertIn('initial/coverage.json', paths('revision1/candidate.json'))
        self.assertIn('revision1/comparison.json', paths('revision2/candidate.json'))
        self.assertIn('revision2/candidate.json', paths('revision2/coverage.json'))
        self.assertIn('published/candidate.json', paths('parent/coverage.json'))
        for n in graph['steps']:
            for x in n['information']['inputs']:
                if x['provenance'] == 'expected-workflow':
                    self.assertTrue(x['related_steps'])
                    self.assertTrue(all('negative/' not in r['path'] for r in x['refs']))
                    self.assertTrue(all(next(m for m in graph['steps'] if m['id'] == s)['order'] < n['order'] for s in x['related_steps']))
            self.assertIsNone(n['inputs']); self.assertIsNone(n['outputs'])
        self.assertEqual(graph['edges'], original_edges)

    def test_information_never_uses_equal_time_or_different_publication_version(self):
        rows = [evidence('v2_evidence/initial/candidate.json', '2026-01-01T00:00:00Z', 'initial', 'candidate'),
                evidence('v2_evidence/initial/coverage.json', '2026-01-01T00:00:00Z', 'initial', 'coverage'),
                evidence('v2_evidence/publication/candidate.json', '2026-01-01T00:00:02Z', 'publication', 'candidate')]
        rows[0]['details'] = {'version': 'v1'}
        rows[1]['details'] = {'candidate_version': 'v1'}
        rows[2]['details'] = {'version': 'v2'}
        graph = H.attach_records(H.historical_graph('a', 'v2', rows, []), rows, {})
        self.assertTrue(all(not n['information']['inputs'] for n in graph['steps']))
        self.assertTrue(all(not item['related_steps'] for n in graph['steps'] for item in n['information']['outputs']))

    def test_historical_preserves_unassociated_log_metadata_without_causal_link(self):
        events = T.parse_log('started: 2026-01-01 08:00:00\n08:00:04 tool | -> terminal x\n08:15:00 result | terminal ok 1s: x', 'a', 'task-1.log', '+08:00')
        g = H.historical_graph('a', 'v2', [evidence('v2_evidence/initial/coverage.json')], events)
        refs = [r for n in g['steps'] for r in n['log_refs']]
        self.assertEqual({r['line'] for r in refs}, {2,3})
        gap = g['steps'][-1]
        self.assertEqual(gap['provenance'], 'gap')
        self.assertEqual(gap['log_refs'][0]['association'], 'unassociated retained log record')
        self.assertFalse(any(e['from'] == gap['id'] or e['to'] == gap['id'] for e in g['edges']))
        with self.assertRaises(ValueError): H.historical_graph('b', 'v2', [], events)

    def test_historical_never_claims_io_or_exact_dependencies(self):
        rows = [evidence('v2_evidence/initial/coverage.json'),
                evidence('v2_evidence/revision1/candidate.json', '2026-01-01T00:05:00Z', 'revision 1', 'candidate')]
        events = T.parse_log('started: 2026-01-01 08:00:00\n08:00:04 tool | -> terminal SECRET', 'a', 'task-1.log', '+08:00')
        graph = H.historical_graph('a', 'v2', rows, events)
        self.assertEqual([r for n in graph['steps'] for r in n['evidence']], rows)
        self.assertEqual(len(graph['steps']), 2)
        for n in graph['steps']:
            self.assertIsNone(n['inputs']); self.assertIsNone(n['outputs'])
            self.assertEqual(n['provenance'], 'historical-mtime')
            self.assertIn('Causal dependencies not recorded', n['missing'])
        self.assertEqual({e['kind'] for e in graph['edges']}, {'approximate'})
        self.assertIn('approximate', graph['steps'][0]['log_refs'][0]['association'])
        self.assertNotIn('SECRET', json.dumps(graph))
        self.assertIn('No timestamp-near worker log record', graph['steps'][1]['missing'])
        self.assertIsNone(graph['selected_coverage'])
        self.assertEqual(H.historical_graph('a', 'v2', [], [])['steps'], [])
