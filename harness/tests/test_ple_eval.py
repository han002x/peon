import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT.parent / 'ple-kit'


class EvaluationTests(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, '-m', 'tools.ple_eval', *map(str, args)], cwd=ROOT, text=True, capture_output=True)

    def test_baseline_is_exact_committed_official_starter(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'baseline'
            result = self.cli('init-baseline', '--destination', dest)
            self.assertEqual(result.returncode, 0, result.stderr)
            starter = KIT / 'sample_submissions/hermes-opus'
            files = [p.relative_to(starter) for p in starter.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
            for rel in files:
                self.assertEqual((dest / rel).read_bytes(), (starter / rel).read_bytes(), rel)
            self.assertEqual(subprocess.check_output(['git', '-C', str(dest), 'status', '--porcelain'], text=True), '')
            self.assertNotEqual(self.cli('init-baseline', '--destination', dest).returncode, 0)

    def test_neon_baseline_changes_only_entry_name_and_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'neon'
            result = self.cli('init-baseline', '--destination', dest, '--model', 'google-cloud/gemini-4-neon')
            self.assertEqual(result.returncode, 0, result.stderr)
            starter = KIT / 'sample_submissions/hermes-opus'
            expected = (starter / 'submission.yaml').read_text().replace('name: hermes-opus', 'name: hermes-neon').replace('model_api: google-cloud/claude-opus-5-5', 'model_api: google-cloud/gemini-4-neon')
            self.assertEqual((dest / 'submission.yaml').read_text(), expected)
            self.assertEqual((dest / 'serve.py').read_bytes(), (starter / 'serve.py').read_bytes())

    def test_run_plan_uses_official_evaluator_without_starting_or_exporting(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest, out = Path(tmp) / 'entry', Path(tmp) / 'run'
            self.assertEqual(self.cli('init-baseline', '--destination', dest).returncode, 0)
            result = self.cli('run', dest, '--out', out, '--tasks', 'engineers-estimate-check', '--repeat', '2', '--trials', '1')
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(result.stdout)
            self.assertEqual(plan['model'], 'google-cloud/claude-opus-5-5')
            self.assertEqual(len(plan['runs']), 2)
            commands = [r['argv'] for r in plan['runs']]
            for cmd in commands:
                self.assertIn('eval/run.py', cmd)
                self.assertIn('--no-export', cmd)
                self.assertEqual(cmd[cmd.index('--tasks')+1], 'engineers-estimate-check')
            self.assertNotEqual(commands[0], commands[1])
            self.assertFalse(out.exists())

    def write_result(self, path, scores, *, model='google-cloud/claude-opus-5-5', revision='a'*40, measured=None):
        measured = [True] * len(scores) if measured is None else measured
        ids = ['engineers-estimate-check', 'foundation-strategy'][:len(scores)]
        data = dict(submission=path.stem, model=model, judge_model='claude-opus-5-5-judge', tasks_repo='google/physical-engineerings-last-exam', tasks_revision=revision, score=sum(scores)/len(scores), complete=all(measured), unmeasured=[i for i,m in zip(ids, measured) if not m], tasks=[dict(id=i, score=s, measured=m, seconds=20, kind='ok' if m else 'not run') for i,s,m in zip(ids,scores,measured)])
        path.write_text(json.dumps(data))
        return path

    def test_compare_repeated_runs_with_incomplete_task_clearly_marked(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            base = [self.write_result(tmp/'b1.json', [0.4, 0.6]), self.write_result(tmp/'b2.json', [0.6, 0.6])]
            candidate = [self.write_result(tmp/'c1.json', [0.8, 0.8]), self.write_result(tmp/'c2.json', [0.8, 0.0], measured=[True, False])]
            result = self.cli('compare', '--baseline', *base, '--candidate', *candidate)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertAlmostEqual(report['baseline']['mean_score'], 0.55)
            self.assertAlmostEqual(report['candidate']['mean_score'], 0.6)
            self.assertAlmostEqual(report['delta'], 0.05)
            self.assertFalse(report['complete'])
            self.assertEqual(report['candidate']['measured'], 3)
            self.assertEqual(len(report['tasks']), 2)

    def test_compare_rejects_different_dataset_or_model_or_task_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            base = self.write_result(tmp/'base.json', [0.4, 0.6])
            for changes, scores in [({'revision':'b'*40}, [0.4,0.6]), ({'model':'google-cloud/gemini-4-neon'}, [0.4,0.6]), ({}, [0.4])]:
                with self.subTest(changes=changes, scores=scores):
                    candidate = self.write_result(tmp/'candidate.json', scores, **changes)
                    result = self.cli('compare', '--baseline', base, '--candidate', candidate)
                    self.assertNotEqual(result.returncode, 0)
                    expected = 'tasks_revision' if 'revision' in changes else 'model' if 'model' in changes else 'task set'
                    self.assertIn(expected, result.stderr)

    def test_run_rejects_output_inside_entry_and_existing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'entry'
            self.assertEqual(self.cli('init-baseline', '--destination', dest).returncode, 0)
            for out, reason in [(dest / 'runs', 'outside the solving entry'), (Path(tmp), 'already exists')]:
                result = self.cli('run', dest, '--out', out, '--all')
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(reason, result.stderr)

    def test_run_rejects_dirty_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'entry'
            self.assertEqual(self.cli('init-baseline', '--destination', dest).returncode, 0)
            (dest / 'unexpected.txt').write_text('uncommitted change')
            result = self.cli('run', dest, '--out', Path(tmp) / 'run', '--all')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('working-tree changes', result.stderr)
