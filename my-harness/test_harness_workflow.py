import asyncio
from pathlib import Path
import shutil
import tempfile
import unittest

import harness


class Session:
    workdir = '/task'

    def __init__(self):
        self.directory = tempfile.mkdtemp(prefix='ple-engineering-', dir='/tmp')
        self.logs = []

    def time_left(self):
        return 3600

    async def exec(self, command):
        return {'exit_code': 0, 'output': self.directory + '\n'}

    async def write_file(self, path, content):
        Path(path).write_bytes(content)

    async def log(self, message):
        self.logs.append(message)


class HarnessWorkflowTests(unittest.TestCase):
    def test_installs_helper_in_task_and_includes_it_in_prompt(self):
        session = Session()
        self.addCleanup(shutil.rmtree, session.directory)
        path = asyncio.run(harness.install_workflow(session))
        self.assertTrue(Path(path).is_file())
        self.assertIn(path, harness.note(session, path))
        self.assertIn('Do not consult', harness.note(session, path))

    def test_falls_back_if_task_temp_directory_cannot_be_created(self):
        session = Session()
        self.addCleanup(shutil.rmtree, session.directory)
        async def fail(command):
            return {'exit_code': 1, 'output': ''}
        session.exec = fail
        self.assertIsNone(asyncio.run(harness.install_workflow(session)))
        self.assertTrue(session.logs)


if __name__ == '__main__':
    unittest.main()
