import asyncio
import base64
import json
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import harness
import trace_journal as J


class Session:
    workdir = '/task'
    instruction = 'Synthetic fixture'
    final_message = ''

    def __init__(self):
        self.directory = tempfile.mkdtemp(prefix='ple-engineering-', dir='/tmp')
        self.logs = []
        self.cancelled = asyncio.Event()

    def time_left(self):
        return 3600

    async def exec(self, command):
        return {'exit_code': 0, 'output': self.directory + '\n'}

    async def write_file(self, path, content):
        Path(path).write_bytes(content)

    async def read_file(self, path):
        return Path(path).read_bytes()

    async def log(self, message):
        self.logs.append(message)

    async def usage(self, *args, **kwargs):
        pass


class SyntheticRelay:
    def __init__(self, session):
        self.session = session

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    def env(self):
        return {}


class HarnessWorkflowTests(unittest.TestCase):
    def test_installs_helper_in_task_and_includes_it_in_prompt(self):
        session = Session()
        self.addCleanup(shutil.rmtree, session.directory)
        path = asyncio.run(harness.install_workflow(session))
        self.assertTrue(Path(path).is_file())
        self.assertIn(path, harness.note(session, path))
        self.assertIn('Do not consult', harness.note(session, path))

    def test_local_trace_opt_in_installs_journal_and_prompt(self):
        session = Session()
        self.addCleanup(shutil.rmtree, session.directory)
        with patch.dict('os.environ', {'PLE_HARNESS_TRACE': '1'}):
            path = asyncio.run(harness.install_workflow(session))
            self.assertTrue(Path(path).with_name('trace_journal.py').is_file())
            prompt = harness.note(session, path)
            self.assertIn('trace_journal.py', prompt)
            self.assertIn('--run local', prompt)
        with patch.dict('os.environ', {'PLE_HARNESS_TRACE': '0'}):
            self.assertNotIn('trace_journal.py', harness.note(session, path))

    def test_falls_back_if_task_temp_directory_cannot_be_created(self):
        session = Session()
        self.addCleanup(shutil.rmtree, session.directory)
        async def fail(command):
            return {'exit_code': 1, 'output': ''}
        session.exec = fail
        self.assertIsNone(asyncio.run(harness.install_workflow(session)))
        self.assertTrue(session.logs)

    def test_export_workflow_journal_logs_only_valid_records(self):
        session = Session()
        self.addCleanup(shutil.rmtree, session.directory)
        helper = Path(session.directory)/'engineering_workflow.py'
        journal = helper.with_name('worker.jsonl')
        row = J.append_record(journal, J.record(run='local', task='task', actor='worker',
            step_id='worker:basis', attempt='basis', action='basis', depends_on=[], event='start', inputs=[]))
        self.assertTrue(asyncio.run(harness.export_workflow_journal(session, str(helper))))
        self.assertEqual(session.logs, ['HARNESS_STEP_V1 '+json.dumps(row, separators=(',', ':'))])

    def test_export_uses_real_session_log_wire_format(self):
        class Socket:
            def __init__(self):
                self.frames = []

            async def send(self, frame):
                self.frames.append(json.loads(frame))

        class LocalFileSession(harness.taskbridge.Session):
            async def read_result(self, path):
                raw = Path(path).read_bytes()
                return {'ok': True, 'size': len(raw), 'content_b64': base64.b64encode(raw).decode()}

        with tempfile.TemporaryDirectory() as d:
            helper = Path(d)/'engineering_workflow.py'
            journal = helper.with_name('worker.jsonl')
            base = dict(run='local', task='task', actor='worker', step_id='worker:verify',
                        attempt='initial', action='verify', depends_on=[])
            rows = [J.append_record(journal, J.record(**base, event='start', inputs=[])),
                    J.append_record(journal, J.record(**base, event='finish', outputs=[], status='exited', exit_code=0))]
            ws = Socket()
            session = LocalFileSession(ws, {'instruction': 'synthetic'})
            self.assertTrue(asyncio.run(harness.export_workflow_journal(session, str(helper))))
            self.assertEqual(ws.frames, [{'type': 'log', 'text': 'HARNESS_STEP_V1 '+J.encode_record(row).rstrip('\n')}
                                         for row in rows])

    def test_export_rejects_entire_invalid_stream_without_leaking_payload(self):
        session = Session()
        self.addCleanup(shutil.rmtree, session.directory)
        helper = Path(session.directory)/'engineering_workflow.py'
        journal = helper.with_name('worker.jsonl')
        row = J.append_record(journal, J.record(run='local', task='task', actor='worker',
            step_id='worker:basis', attempt='basis', action='basis', depends_on=[], event='start', inputs=[]))
        valid = journal.read_text()
        for invalid in (
            {**row, 'seq': 2},  # duplicate start
            {**row, 'seq': 3},  # missing sequence
            {**row, 'seq': 2, 'raw': 'SYNTHETIC_SECRET'},
            {**row, 'seq': 2, 'step_id': 'worker:next', 'inputs': [
                {'path': '../private.json', 'sha256': 'a'*64, 'bytes': 1}]},
            {**row, 'seq': 2, 'task': 'foreign'},
        ):
            with self.subTest(invalid=invalid):
                session.logs.clear()
                journal.write_text(valid+json.dumps(invalid)+'\n')
                self.assertFalse(asyncio.run(harness.export_workflow_journal(session, str(helper))))
                self.assertEqual(session.logs, ['harness journal unavailable: ValueError'])
        journal.unlink()
        session.logs.clear()
        self.assertFalse(asyncio.run(harness.export_workflow_journal(session, str(helper))))
        self.assertEqual(session.logs, ['harness journal unavailable: FileNotFoundError'])

    def test_solve_exports_only_opt_in_noncancelled_runs(self):
        for enabled, cancelled in ((True, False), (False, False), (True, True)):
            with self.subTest(enabled=enabled, cancelled=cancelled):
                session = Session()
                self.addCleanup(shutil.rmtree, session.directory)

                async def process(argv, s, **kwargs):
                    J.append_record(Path(s.directory)/'worker.jsonl', J.record(run='local', task='task',
                        actor='worker', step_id='worker:work', attempt='initial', action='other',
                        depends_on=[], event='start'))
                    await kwargs['on_line'](b'{"type":"message_end","message":{"role":"assistant","content":[{"type":"text","text":"done"}]}}')
                    if cancelled:
                        s.cancelled.set()
                    return SimpleNamespace(code=0, stderr='')

                with (patch.dict('os.environ', {'PLE_HARNESS_TRACE': '1' if enabled else '0'}),
                      patch.object(harness.taskbridge, 'Relay', SyntheticRelay),
                      patch.object(harness.taskbridge, 'run_process', process),
                      patch.object(harness, 'configure', return_value=('model', 'synthetic'))):
                    self.assertEqual(asyncio.run(harness.solve(session)), 'done')
                markers = [x for x in session.logs if x.startswith('HARNESS_STEP_V1 ')]
                self.assertEqual(len(markers), int(enabled and not cancelled))


if __name__ == '__main__':
    unittest.main()
