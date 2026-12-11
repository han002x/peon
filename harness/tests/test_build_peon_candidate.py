import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class CandidateTests(unittest.TestCase):
    def test_builder_creates_isolated_clean_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "candidate"
            args = [sys.executable, "-m", "tools.build_peon_candidate", str(dest)]
            result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("name: peon-neon-generation-v1", (dest / "submission.yaml").read_text())
            self.assertIn("model_api: google-cloud/gemini-4-neon", (dest / "submission.yaml").read_text())
            self.assertEqual((dest / "solution_guidance.py").read_bytes(),
                             (ROOT / "tools/solution_guidance.py").read_bytes())
            self.assertIn("query.write_text(make_query(session.instruction))", (dest / "serve.py").read_text())
            self.assertEqual(subprocess.check_output(["git", "-C", str(dest), "status", "--porcelain"], text=True), "")
            changed = subprocess.check_output(["git", "-C", str(dest), "diff", "--name-only", "HEAD^", "HEAD"], text=True)
            self.assertEqual(set(changed.splitlines()), {"serve.py", "submission.yaml", "solution_guidance.py"})
            tracked = subprocess.check_output(["git", "-C", str(dest), "ls-files"], text=True).splitlines()
            self.assertNotIn("tools/engineering_fixture.py", tracked)
            self.assertNotIn("engineering/LOCAL_FIXTURES.md", tracked)
            again = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(again.returncode, 0)
