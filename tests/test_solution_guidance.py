import unittest
from tools.solution_guidance import make_query

class GuidanceTests(unittest.TestCase):
    def test_original_request_preserved(self):
        request = "Task text.\nExact literal: 001-A\n"
        query = make_query(request)
        self.assertTrue(query.startswith(request + "\n"))
        self.assertIn("complete first candidate", query)
        self.assertIn("independent", query)
        self.assertIn("permitted civilian", query)
