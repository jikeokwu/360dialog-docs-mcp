import os
import unittest

from d360_docs_mcp.template_rules import RULES, SOURCES
from d360_docs_mcp.tools import TOOLS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return handle.read()


class Readme(unittest.TestCase):
    """The README must not drift from the code and the recorded output."""

    @classmethod
    def setUpClass(cls):
        cls.readme = read("README.md")

    def test_lists_every_rule_and_source(self):
        for rule_id in RULES:
            self.assertIn("| `%s` |" % rule_id, self.readme)
        for url in SOURCES.values():
            self.assertIn(url, self.readme)
        self.assertIn("has %d rules" % len(RULES), self.readme)

    def test_lists_every_tool(self):
        for tool in TOOLS:
            self.assertIn("| `%s` |" % tool["name"], self.readme)

    def test_holds_the_recorded_client_output(self):
        self.assertIn(read("examples", "demo-client-output.txt").rstrip(), self.readme)


if __name__ == "__main__":
    unittest.main()
