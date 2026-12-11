import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from tools.engineering_fixture import assess

CASE = {"items": [{"id": "A", "quantity": "3", "rate": "2.50"},
                  {"id": "B", "quantity": "4", "rate": "1.25"}],
        "currency": "USD"}
GOOD = {"status": "complete", "currency": "USD",
        "lines": {"A": "7.50", "B": "5.00"}, "total": "12.50"}

class FixtureTests(unittest.TestCase):
    def test_accepts_independent_reference(self):
        self.assertEqual(assess(CASE, GOOD), [])

    def test_rejects_compensating_line_errors(self):
        bad = {**GOOD, "lines": {"A": "7.00", "B": "5.50"}}
        self.assertEqual(assess(CASE, bad), ["line:A", "line:B"])

    def test_accepts_explicitly_unresolved_missing_rate(self):
        case = {**CASE, "items": [CASE["items"][0], {**CASE["items"][1], "rate": None}]}
        good = {"status": "unresolved", "currency": "USD",
                "lines": {"A": "7.50", "B": None}, "total": None}
        self.assertEqual(assess(case, good), [])

    def test_rejects_invented_missing_rate(self):
        case = {**CASE, "items": [CASE["items"][0], {**CASE["items"][1], "rate": None}]}
        self.assertEqual(assess(case, GOOD), ["status", "line:B", "total"])

    def test_rejects_wrong_unit_and_missing_row(self):
        bad = {**GOOD, "currency": "EUR", "lines": {"A": "7.50"}}
        self.assertEqual(assess(CASE, bad), ["currency", "line_ids", "line:B"])

    def test_rejects_nonfinite_observation(self):
        self.assertEqual(assess(CASE, {**GOOD, "total": "NaN"}), ["total"])

    def test_rejects_nonobject_answer(self):
        self.assertEqual(assess(CASE, []), ["answer_type"])

    def test_cli_scores_deliverable(self):
        with tempfile.TemporaryDirectory() as tmp:
            case, answer = Path(tmp) / "case.json", Path(tmp) / "answer.json"
            case.write_text(json.dumps(CASE))
            for payload, code in [(json.dumps(GOOD), 0),
                                  (json.dumps({**GOOD, "total": "1.00"}), 1),
                                  ('{"status": "complete", "status": "unresolved"}', 2)]:
                answer.write_text(payload)
                run = subprocess.run([sys.executable, "-m", "tools.engineering_fixture",
                                      str(case), str(answer)], capture_output=True, text=True)
                self.assertEqual(run.returncode, code, run.stderr)
                self.assertEqual(json.loads(run.stdout)["accepted"], code == 0)
