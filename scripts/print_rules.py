#!/usr/bin/env python3
"""Print the template rules as a Markdown table. The README holds this output."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from d360_docs_mcp.template_rules import SOURCES, rule_catalog  # noqa: E402

LABELS = {url: "[%s]" % key for key, url in SOURCES.items()}

print("| Rule | Level | What it checks | Source |")
print("| --- | --- | --- | --- |")
for rule in rule_catalog():
    print("| `%s` | %s | %s | %s, \"%s\" |"
          % (rule["rule"], rule["severity"], rule["summary"], LABELS[rule["source"]], rule["section"]))
print()
for key, url in SOURCES.items():
    print("[%s]: %s" % (key, url))
