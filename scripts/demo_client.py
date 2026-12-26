#!/usr/bin/env python3
"""Start the server over stdio and run a short session against it.

    python3 scripts/demo_client.py          # readable summary
    python3 scripts/demo_client.py --raw    # every JSON-RPC message

Part 1 uses the initialize handshake (protocol 2025-11-25): initialize,
tools/list, then one call for each tool. Part 2 uses protocol 2026-07-28,
which has no handshake: each request carries its own metadata.
"""

import argparse
import json
import os
import selectors
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIMEOUT_SECONDS = 10

DRAFT_TEMPLATE = {
    "name": "Order-Ready",
    "language": "en-US",
    "category": "UTILITY",
    "components": [
        {"type": "HEADER", "format": "TEXT", "text": "Your order from Mama Ngozi's Kitchen is ready for pickup today"},
        {"type": "BODY", "text": "Hi {{1}}, your order {{3}} is ready. Pick it up before {{2}}"},
        {"type": "FOOTER", "text": "Reply STOP to opt out"},
    ],
}
FIXED_TEMPLATE = {
    "name": "order_ready",
    "language": "en_US",
    "category": "UTILITY",
    "components": [
        {"type": "HEADER", "format": "TEXT", "text": "Your order is ready"},
        {"type": "BODY", "text": "Hi {{1}}, your order {{2}} is ready. Pick it up before {{3}} today.",
         "example": {"body_text": [["Ada", "#1042", "6 pm"]]}},
        {"type": "FOOTER", "text": "Reply STOP to opt out"},
    ],
}
MODERN_META = {
    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
    "io.modelcontextprotocol/clientInfo": {"name": "demo-client", "version": "0.1.0"},
    "io.modelcontextprotocol/clientCapabilities": {},
}


class Client:
    def __init__(self, raw):
        self.raw = raw
        self.next_id = 0
        self.process = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "server.py")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
        )
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)

    def _write(self, message):
        line = json.dumps(message, separators=(",", ":"))
        if self.raw:
            print("--> " + line)
        self.process.stdin.write(line.encode("utf-8") + b"\n")
        self.process.stdin.flush()

    def notify(self, method):
        self._write({"jsonrpc": "2.0", "method": method})

    def request(self, method, params=None, meta=None):
        self.next_id += 1
        message = {"jsonrpc": "2.0", "id": self.next_id, "method": method}
        params = dict(params or {})
        if meta:
            params["_meta"] = meta
        if params:
            message["params"] = params
        self._write(message)
        if not self.selector.select(TIMEOUT_SECONDS):
            raise TimeoutError("no response to %s in %d seconds" % (method, TIMEOUT_SECONDS))
        line = self.process.stdout.readline().decode("utf-8")
        if self.raw:
            print("<-- " + line.rstrip("\n"))
        response = json.loads(line)
        assert response["id"] == message["id"], "response id does not match the request id"
        return response

    def close(self):
        self.process.stdin.close()  # the server exits when stdin closes
        return self.process.wait(timeout=TIMEOUT_SECONDS)


def show_validation(result):
    report = json.loads(result["content"][0]["text"])
    print("    valid: %s, %d error(s), %d warning(s)"
          % (str(report["valid"]).lower(), len(report["errors"]), len(report["warnings"])))
    for finding in report["errors"] + report["warnings"]:
        print("    - %s at %s: %s" % (finding["rule"], finding["path"], finding["message"]))
        print("      source: %s (%s)" % (finding["source"], finding["section"]))


def legacy_session(raw):
    print("== Part 1: initialize handshake, protocol 2025-11-25 ==")
    client = Client(raw)

    result = client.request("initialize", {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {"name": "demo-client", "version": "0.1.0"},
    })["result"]
    print("initialize")
    print("    protocolVersion: %s" % result["protocolVersion"])
    print("    serverInfo: %s %s" % (result["serverInfo"]["name"], result["serverInfo"]["version"]))
    print("    capabilities: %s" % json.dumps(result["capabilities"]))
    client.notify("notifications/initialized")

    tools = client.request("tools/list")["result"]["tools"]
    print("tools/list")
    for tool in tools:
        print("    %s: required %s" % (tool["name"], json.dumps(tool["inputSchema"].get("required", []))))

    arguments = {"query": "template rejection parameters", "limit": 3}
    result = client.request("tools/call", {"name": "search_docs", "arguments": arguments})["result"]
    found = json.loads(result["content"][0]["text"])
    print("tools/call search_docs %s" % json.dumps(arguments))
    print("    %d match(es) in %d sections of %d pages, index built %s"
          % (found["total_matches"], found["index"]["sections"], found["index"]["pages"],
             found["index"]["built_at"]))
    for entry in found["results"]:
        print("    - [%s] %s > %s" % (entry["score"], entry["title"], entry["heading"]))
        print("      %s" % entry["url"])
    top = found["results"][0]

    result = client.request("tools/call", {"name": "get_doc", "arguments": {"id": top["id"]}})["result"]
    entry = json.loads(result["content"][0]["text"])
    print("tools/call get_doc %s" % json.dumps({"id": top["id"]}))
    print("    heading: %s" % entry["heading"])
    print("    url: %s" % entry["url"])
    print("    excerpt: %s" % entry["excerpt"])
    print("    keywords: %s" % ", ".join(entry.get("keywords", [])))

    result = client.request("tools/call", {"name": "validate_template",
                                           "arguments": {"template": DRAFT_TEMPLATE}})["result"]
    print("tools/call validate_template (a draft with mistakes, name %r)" % DRAFT_TEMPLATE["name"])
    show_validation(result)

    result = client.request("tools/call", {"name": "get_doc", "arguments": {}})["result"]
    print("tools/call get_doc {} (bad input)")
    print("    isError: %s, text: %s" % (str(result["isError"]).lower(), result["content"][0]["text"]))

    print("server exit code after stdin closes: %d" % client.close())


def modern_session(raw):
    print("== Part 2: no handshake, protocol 2026-07-28 ==")
    client = Client(raw)

    result = client.request("server/discover", meta=MODERN_META)["result"]
    print("server/discover")
    print("    supportedVersions: %s" % ", ".join(result["supportedVersions"]))
    print("    resultType: %s, ttlMs: %d, cacheScope: %s"
          % (result["resultType"], result["ttlMs"], result["cacheScope"]))

    result = client.request("tools/call", {"name": "validate_template",
                                           "arguments": {"template": FIXED_TEMPLATE}}, meta=MODERN_META)["result"]
    print("tools/call validate_template (the corrected draft, name %r)" % FIXED_TEMPLATE["name"])
    print("    resultType: %s" % result["resultType"])
    show_validation(result)

    error = client.request("tools/list", meta=dict(
        MODERN_META, **{"io.modelcontextprotocol/protocolVersion": "1900-01-01"}))["error"]
    print("tools/list with protocol version 1900-01-01")
    print("    error %d: %s" % (error["code"], error["message"]))
    print("    supported: %s" % ", ".join(error["data"]["supported"]))

    error = client.request("tools/call", {"name": "send_message"}, meta=MODERN_META)["error"]
    print("tools/call send_message (no such tool)")
    print("    error %d: %s" % (error["code"], error["message"]))

    print("server exit code after stdin closes: %d" % client.close())


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--raw", action="store_true", help="print every JSON-RPC message")
    arguments = parser.parse_args()
    legacy_session(arguments.raw)
    print()
    modern_session(arguments.raw)
    return 0


if __name__ == "__main__":
    sys.exit(main())
