#!/usr/bin/env python3
"""Start the MCP server on stdio: python3 server.py

stdout carries MCP messages only. Set D360_DOCS_MCP_LOG=1 to log to stderr.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from d360_docs_mcp.protocol import serve  # noqa: E402


def main():
    log = None
    if os.environ.get("D360_DOCS_MCP_LOG"):
        def log(text):
            print("[360dialog-docs-mcp] " + text, file=sys.stderr, flush=True)
    try:
        serve(log=log)
    except (KeyboardInterrupt, BrokenPipeError):
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
