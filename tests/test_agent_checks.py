import unittest

from scripts.agent_checks import check


class AgentChecks(unittest.TestCase):
    def test_double(self):
        self.assertEqual(check("generation", "def double(x): return x*2", 0), (True, 4))
        self.assertEqual(check("generation", "reasoning</think>\ndef double(x): return x*2", 0), (True, 4))
        self.assertFalse(check("generation", "def double(x): return x*2</think>", 0)[0])
        self.assertFalse(check("correction", "def double(x): return x+2", 0)[0])

    def test_no_execution(self):
        for text in ("def double(x): return print(x)", "import os", "def double(x): return x ** 100"):
            self.assertFalse(check("generation", text, 0)[0])

    def test_read_requires_tool(self):
        self.assertFalse(check("lecture", "double ajoute +2", 0)[0])
        self.assertTrue(check("lecture", "double ajoute +2", 1)[0])
