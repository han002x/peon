import json
import tempfile
import unittest
from pathlib import Path
from tools import agent_trace_flow as trace


class TraceTest(unittest.TestCase):
    def test_parser_uses_recorded_order_and_suppresses_payload(self):
        log = '''=== Hermes subagent live transcript ===
goal: Second run: independently solve alpha and publish v2
started: 2026-12-09 23:59:58
23:59:58 user     | PRIVATE-USER
23:59:58 start    | PRIVATE-START
23:59:59 tool     | -> terminal(PRIVATE-COMMAND)
23:59:59 tool     | -> read_file(PRIVATE-PATH)
00:00:00 result   | terminal ERROR -0.2s: PRIVATE-RESULT
00:00:00 result   | read_file ok 0.1s: PRIVATE-RESULT
00:00:01 tool     | -> terminal(PRIVATE-COMMAND)
00:00:02 result   | terminal ok 1.0s: PRIVATE-RESULT
00:00:02 think    | PRIVATE-THINK
00:00:02 assistant | PRIVATE-ASSISTANT
00:00:02 final    | PRIVATE-FINAL
00:00:03 final    | end status=completed
'''
        events = trace.parse_log(log, 'alpha', 'deleg_abc/task-0.log', '+08:00')
        self.assertEqual(len(events), 12)
        self.assertEqual([x.state for x in events], ['start','start','call','call','error','result','call','result','message','message','message','end'])
        self.assertEqual(events[4].timestamp, '2026-12-09T16:00:00Z')
        self.assertEqual(events[4].duration_s, -0.2)
        self.assertEqual(events[4].tool, 'terminal')
        self.assertEqual(events[-1].outcome, 'completed')
        self.assertEqual([x.line for x in events], list(range(4, 16)))
        self.assertNotIn('PRIVATE-', json.dumps([x.as_dict() for x in events]))

    def test_transitions_never_create_edges_across_tasks(self):
        a = trace.parse_log('started: 2026-12-09 10:00:00\n10:00:00 start | x\n10:00:01 tool | -> terminal(x)\n10:00:02 result | terminal ok 1s: x\n10:00:03 tool | -> terminal(x)\n10:00:04 result | terminal ERROR 1s: x\n10:00:05 final | end status=completed', 'a', 'deleg_abc/task-0.log', '+08:00')
        b = trace.parse_log('started: 2026-12-09 10:00:00\n10:00:00 start | x\n10:00:01 final | end status=completed', 'b', 'deleg_def/task-0.log', '+08:00')
        edges = trace.transitions({'a': a, 'b': b})
        self.assertEqual(sum(x['count'] for x in edges), len(a)+len(b)-2)
        self.assertIn({'from':'result','to':'call','count':1}, edges)
        self.assertNotIn({'from':'end','to':'start','count':1}, edges)
        groups = trace.runs(a)
        self.assertEqual([r['state'] for r in groups], ['start','call','result','call','error','end'])
        self.assertEqual(sum(len(r['events']) for r in groups), len(a))

    def test_load_only_second_run_and_reject_duplicate_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for batch, goal in [('deleg_a', 'Second run: independently solve alpha, publish v2'), ('deleg_b', 'First run: independently solve alpha')]:
                d = base / batch; d.mkdir()
                (d/'task-0.log').write_text(f'goal: {goal}\nstarted: 2026-12-09 10:00:00\n10:00:00 start | x\n10:00:01 final | end status=completed')
            self.assertEqual(list(trace.load_traces(base, ['alpha'], '+08:00')), ['alpha'])
            d = base/'deleg_c'; d.mkdir()
            (d/'task-0.log').write_bytes((base/'deleg_a/task-0.log').read_bytes())
            with self.assertRaises(ValueError):
                trace.load_traces(base, ['alpha'], '+08:00')
            self.assertEqual(len(trace.load_traces(base, ['alpha'], '+08:00', ['deleg_a'])['alpha']), 2)
            with self.assertRaises(ValueError):
                trace.load_traces(base, ['alpha'], '+08:00', ['../deleg_a'])

    def test_evidence_window_separate_from_trace_edges(self):
        import os
        from datetime import datetime, timezone
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            e = root/'alpha'/'v2_evidence'; e.mkdir(parents=True)
            f=e/'basis.json'; f.write_text('{}')
            moment=int(datetime(2026,12,9,2,0,2,tzinfo=timezone.utc).timestamp())
            os.utime(f,ns=(moment*10**9,moment*10**9))
            worker=trace.parse_log('started: 2026-12-09 10:00:00\n10:00:00 start | x\n10:00:01 final | end status=completed','alpha','deleg_a/task-0.log','+08:00')
            records=trace.evidence_records(root,'v2',{'alpha':worker})
            self.assertEqual(records['alpha'][0]['window'],'after last recorded worker event')
            self.assertEqual(records['alpha'][0]['source_type'],'file mtime')
            self.assertEqual(len(trace.transitions({'alpha':worker})),1)

    def test_event_flow_html_embeds_only_observed_edges_and_safe_records(self):
        from html.parser import HTMLParser
        worker=trace.parse_log('started: 2026-12-09 10:00:00\n10:00:00 start | PRIVATE-START\n10:00:01 tool | -> terminal(PRIVATE-COMMAND)\n10:00:02 result | terminal ok 1s: PRIVATE-RESULT\n10:00:03 tool | -> terminal(PRIVATE-COMMAND)\n10:00:04 final | end status=completed', 'alpha','deleg_a/task-0.log','+08:00')
        page=trace.render_html({'alpha':worker},{'alpha':[]},'+08:00')
        class Page(HTMLParser):
            def __init__(self):
                super().__init__();self.data=None;self.ids=set()
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if a.get('id'):self.ids.add(a['id'])
                if a.get('id')=='trace-data':self.data=json.loads(a['data-json'] or '{}')
        parser=Page();parser.feed(page)
        self.assertTrue({'trace-graph','trace-chain','trace-task','trace-evidence','trace-detail','trace-data',
                         'task-instructions-button','task-inputs-button','task-dialog','guide-steps','guide-prev','guide-next',
                         'detail-readable','task-overview'}<=parser.ids)
        assert parser.data is not None
        self.assertEqual(parser.data['tasks']['alpha']['edges'], trace.transitions({'alpha':worker}))
        self.assertEqual(sum(x['count'] for x in parser.data['tasks']['alpha']['edges']),len(worker)-1)
        self.assertNotIn('PRIVATE-',page)
        self.assertIn('script-src',page)
        self.assertIn('file mtime',page)

    def test_cli_generates_trace_and_does_not_overwrite(self):
        import subprocess, sys
        with tempfile.TemporaryDirectory() as tmp:
            r=Path(tmp); root=r/'tasks'; evidence=root/'alpha'/'v2_evidence'; evidence.mkdir(parents=True); (evidence/'basis.json').write_text('{}')
            logs=r/'logs'/'deleg_a';logs.mkdir(parents=True);(logs/'task-0.log').write_text('goal: Second run: independently solve alpha\nstarted: 2026-12-09 10:00:00\n10:00:00 start | x\n10:00:01 final | end status=completed')
            out=r/'report.html'; cmd=[sys.executable,str(Path(trace.__file__).resolve()),'--tasks-root',str(root),'--trace-root',str(logs.parent),'--log-offset=+08:00','--output',str(out)]
            p=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stderr);self.assertIn('2 recorded log events',p.stdout)
            old=out.read_bytes();self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0);self.assertEqual(out.read_bytes(),old)
            inside=evidence/'bad.html';p=subprocess.run(cmd[:-1]+[str(inside)],capture_output=True,text=True);self.assertNotEqual(p.returncode,0);self.assertFalse(inside.exists())

    def test_task_context_includes_original_brief_and_only_public_input_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'tasks'; task=root/'alpha'; task.mkdir(parents=True)
            (task/'instruction.md').write_text('Original brief <literal>\n')
            for name in ('environment/files/Design/plan.pdf', 'environment/filesystem/project/task.md',
                         'environment/filesystem/project/input/drawing.png', 'environment/filesystem/project/output/result.pdf',
                         'environment/filesystem/project/oracle_client.py', 'environment/files/.env',
                         'environment/filesystem/project/tests/hidden.pdf', 'environment/files/token.txt',
                         'environment/tools/.apps_data/openproject/WorkPackage.csv', 'environment/tools/.apps_data/openproject/User.csv'):
                p=task/name; p.parent.mkdir(parents=True,exist_ok=True);p.write_text('NOT-EMBEDDED')
            (task/'environment/files/alias.pdf').symlink_to(task/'environment/files/token.txt')
            ctx=trace.task_context(root,'alpha',Path(tmp)/'output/report.html')
            self.assertEqual(ctx['instruction']['text'],'Original brief <literal>\n')
            paths={x['path'] for x in ctx['inputs']}
            self.assertEqual(paths,{'environment/files/Design/plan.pdf','environment/filesystem/project/task.md','environment/filesystem/project/input/drawing.png','environment/tools/.apps_data/openproject/WorkPackage.csv'})
            self.assertNotIn('NOT-EMBEDDED',json.dumps(ctx))
            self.assertTrue(all(x['href'].startswith('../tasks/alpha/') for x in ctx['inputs']))

    def test_walkthrough_keeps_each_observed_record_and_separate_provenance(self):
        rows=[{'timestamp':'2026-01-01T00:00:00Z','stage':'setup','kind':'basis','status':'recorded','path':'v2_evidence/basis.json'},
              {'timestamp':'2026-01-01T00:00:01Z','stage':'setup','kind':'freeze','status':'pass','path':'v2_evidence/register-receipt.json'},
              {'timestamp':'2026-01-01T00:00:02Z','stage':'initial','kind':'coverage','status':'fail','path':'v2_evidence/initial/coverage.json'},
              {'timestamp':'2026-01-01T00:00:03Z','stage':'revision 1','kind':'candidate','status':'recorded','path':'v2_evidence/revision1/candidate.json'},
              {'timestamp':'2026-01-01T00:00:04Z','stage':'parent review','kind':'coverage','status':'pass','selected':True,'path':'v2_evidence/parent_review/coverage.json'}]
        steps=trace.walkthrough(rows)
        self.assertEqual([i for s in steps for i in s['records']],list(range(len(rows))))
        self.assertEqual(steps[0]['records'],[0,1])
        self.assertEqual(steps[1]['statuses'],{'fail':1})
        self.assertEqual(steps[-1]['selected'],True)
        self.assertEqual(steps[0]['source_type'],'file mtime')
        self.assertIn('basis',steps[0]['title'].lower())
