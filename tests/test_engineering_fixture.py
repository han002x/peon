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
