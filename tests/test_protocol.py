import json
import os
import subprocess
import sys
import unittest

from d360_docs_mcp import SERVER_NAME, __version__
from d360_docs_mcp.protocol import (
    LEGACY_VERSIONS, META_CLIENT_CAPABILITIES, META_SERVER_INFO, META_VERSION, MODERN_VERSIONS,
    SUPPORTED_VERSIONS, Server,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL_NAMES = ["search_docs", "get_doc", "validate_template"]
VALID_TEMPLATE = {
    "name": "order_update",
    "language": "en_US",
    "category": "UTILITY",
    "components": [{"type": "BODY", "text": "Your order is ready for pickup."}],
}


def modern_meta(version="2026-07-28"):
    return {
        META_VERSION: version,
        "io.modelcontextprotocol/clientInfo": {"name": "test-client", "version": "1.0.0"},
        META_CLIENT_CAPABILITIES: {},
    }


def request(method, params=None, request_id=1, modern=False):
    message = {"jsonrpc": "2.0", "id": request_id, "method": method}
    params = dict(params or {})
    if modern:
        params["_meta"] = modern_meta()
    if params:
        message["params"] = params
    return message


class Base(unittest.TestCase):
    def setUp(self):
        self.server = Server()

    def send(self, message):
        return self.server.handle_line(json.dumps(message))

    def result(self, message):
        response = self.send(message)
        self.assertEqual(response["jsonrpc"], "2.0")
        self.assertEqual(response["id"], message["id"])
        self.assertNotIn("error", response)
        return response["result"]

    def error(self, message, code):
        response = self.send(message)
        self.assertEqual(response["jsonrpc"], "2.0")
        self.assertNotIn("result", response)
        self.assertEqual(response["error"]["code"], code)
        self.assertIsInstance(response["error"]["message"], str)
        return response


class ModernEra(Base):
    """Protocol 2026-07-28: no handshake, metadata on every request."""

    def test_discover(self):
        result = self.result(request("server/discover", request_id="discover-1", modern=True))
        self.assertEqual(result["resultType"], "complete")
        self.assertEqual(result["supportedVersions"], list(SUPPORTED_VERSIONS))
        self.assertIn("2026-07-28", result["supportedVersions"])
        self.assertEqual(result["capabilities"], {"tools": {}})
        self.assertEqual(result["_meta"][META_SERVER_INFO], {"name": SERVER_NAME, "version": __version__})
        self.assertIsInstance(result["instructions"], str)
        self.assertIsInstance(result["ttlMs"], int)
        self.assertGreaterEqual(result["ttlMs"], 0)
        self.assertEqual(result["cacheScope"], "public")

    def test_tools_list_needs_no_handshake(self):
        result = self.result(request("tools/list", modern=True))
        self.assertEqual(result["resultType"], "complete")
        self.assertEqual([tool["name"] for tool in result["tools"]], TOOL_NAMES)
        self.assertGreaterEqual(result["ttlMs"], 0)
        self.assertEqual(result["cacheScope"], "public")
        self.assertNotIn("nextCursor", result)
        self.assertIn(META_SERVER_INFO, result["_meta"])
        for tool in result["tools"]:
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertEqual(tool["outputSchema"]["type"], "object")
            self.assertTrue(tool["description"])
            self.assertTrue(tool["annotations"]["readOnlyHint"])

    def test_tools_list_order_is_stable(self):
        first = self.result(request("tools/list", modern=True))
        second = self.result(request("tools/list", request_id=2, modern=True))
        self.assertEqual(first, second)

    def test_tools_call(self):
        result = self.result(request(
            "tools/call", {"name": "validate_template", "arguments": {"template": VALID_TEMPLATE}}, modern=True))
        self.assertEqual(result["resultType"], "complete")
        self.assertIs(result["isError"], False)
        self.assertTrue(result["structuredContent"]["valid"])
        self.assertEqual(result["content"][0]["type"], "text")
        self.assertEqual(json.loads(result["content"][0]["text"]), result["structuredContent"])
        self.assertIn(META_SERVER_INFO, result["_meta"])

    def test_unsupported_version(self):
        message = request("tools/list", {"_meta": modern_meta("1900-01-01")})
        response = self.error(message, -32022)
        self.assertEqual(response["id"], 1)
        self.assertEqual(response["error"]["data"]["requested"], "1900-01-01")
        self.assertEqual(response["error"]["data"]["supported"], list(SUPPORTED_VERSIONS))

    def test_legacy_version_in_meta_is_unsupported(self):
        response = self.error(request("tools/list", {"_meta": modern_meta("2025-11-25")}), -32022)
        self.assertEqual(response["error"]["data"]["requested"], "2025-11-25")
        self.assertIn("initialize", response["error"]["message"])

    def test_missing_client_capabilities(self):
        meta = modern_meta()
        del meta[META_CLIENT_CAPABILITIES]
        self.error(request("tools/list", {"_meta": meta}), -32602)

    def test_version_must_be_a_string(self):
        meta = modern_meta()
        meta[META_VERSION] = 20260728
        self.error(request("tools/list", {"_meta": meta}), -32602)

    def test_request_with_no_metadata_and_no_handshake(self):
        response = self.error(request("tools/list"), -32602)
        self.assertEqual(response["error"]["data"]["supported"], list(SUPPORTED_VERSIONS))
        self.error(request("server/discover"), -32602)

    def test_removed_and_unknown_methods(self):
        for method in ("ping", "logging/setLevel", "resources/list", "prompts/list", "no/such/method"):
            with self.subTest(method):
                self.error(request(method, modern=True), -32601)

    def test_each_request_stands_alone(self):
        # A modern request works after a legacy handshake on the same process.
        self.result(request("initialize", {"protocolVersion": "2025-11-25", "capabilities": {}}))
        result = self.result(request("tools/list", request_id=2, modern=True))
        self.assertEqual(result["resultType"], "complete")
        # A bad version on one request does not affect the next request.
        self.error(request("tools/list", {"_meta": modern_meta("1900-01-01")}, request_id=3), -32022)
        self.result(request("tools/list", request_id=4, modern=True))


class LegacyEra(Base):
    """Protocol 2025-11-25 and earlier: the initialize handshake."""

    def initialize(self, version="2025-11-25"):
        return self.result(request("initialize", {
            "protocolVersion": version,
            "capabilities": {},
            "clientInfo": {"name": "test-client", "version": "1.0.0"},
        }, request_id=0))

    def test_initialize(self):
        result = self.initialize()
        self.assertEqual(result["protocolVersion"], "2025-11-25")
        self.assertEqual(result["capabilities"], {"tools": {}})
        self.assertEqual(result["serverInfo"], {"name": SERVER_NAME, "version": __version__})
        self.assertIsInstance(result["instructions"], str)
        self.assertNotIn("resultType", result)

    def test_initialize_echoes_each_supported_version(self):
        for version in LEGACY_VERSIONS:
            with self.subTest(version):
                self.assertEqual(self.initialize(version)["protocolVersion"], version)

    def test_initialize_with_unknown_version_offers_latest_legacy_version(self):
        self.assertEqual(self.initialize("2099-01-01")["protocolVersion"], LEGACY_VERSIONS[0])
        # 2026-07-28 has no handshake, so the server cannot agree to it here.
        self.assertEqual(self.initialize(MODERN_VERSIONS[0])["protocolVersion"], LEGACY_VERSIONS[0])

    def test_initialize_without_version(self):
        self.error(request("initialize", {"capabilities": {}}), -32602)

    def test_initialized_notification_gets_no_response(self):
        self.initialize()
        self.assertIsNone(self.send({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_ping(self):
        self.assertEqual(self.result(request("ping")), {})  # allowed before initialize
        self.initialize()
        self.assertEqual(self.result(request("ping", request_id="p")), {})

    def test_tools_list(self):
        self.initialize()
        result = self.result(request("tools/list"))
        self.assertEqual([tool["name"] for tool in result["tools"]], TOOL_NAMES)
        for key in ("resultType", "ttlMs", "cacheScope", "_meta"):
            self.assertNotIn(key, result)
        self.assertIn("outputSchema", result["tools"][0])

    def test_tools_call(self):
        self.initialize()
        result = self.result(request(
            "tools/call", {"name": "validate_template", "arguments": {"template": VALID_TEMPLATE}}))
        self.assertIs(result["isError"], False)
        self.assertTrue(result["structuredContent"]["valid"])
        self.assertNotIn("resultType", result)

    def test_2025_03_26_has_annotations_but_no_structured_output(self):
        self.initialize("2025-03-26")
        tool = self.result(request("tools/list"))["tools"][0]
        self.assertEqual(sorted(tool), ["annotations", "description", "inputSchema", "name"])
        result = self.result(request(
            "tools/call", {"name": "validate_template", "arguments": {"template": VALID_TEMPLATE}}))
        self.assertNotIn("structuredContent", result)
        self.assertTrue(json.loads(result["content"][0]["text"])["valid"])

    def test_2024_11_05_has_the_first_tool_fields_only(self):
        self.initialize("2024-11-05")
        tool = self.result(request("tools/list"))["tools"][0]
        self.assertEqual(sorted(tool), ["description", "inputSchema", "name"])

    def test_unknown_method(self):
        self.initialize()
        self.error(request("resources/list"), -32601)
        self.error(request("server/discover"), -32601)


class JsonRpc(Base):
    def test_parse_error_has_no_id(self):
        response = self.server.handle_line("{not json")
        self.assertEqual(response["error"]["code"], -32700)
        self.assertNotIn("id", response)

    def test_batch_is_rejected(self):
        response = self.error([request("tools/list", modern=True)], -32600)
        self.assertNotIn("id", response)

    def test_wrong_jsonrpc_version(self):
        message = request("tools/list", modern=True)
        message["jsonrpc"] = "1.0"
        self.assertEqual(self.error(message, -32600)["id"], 1)

    def test_id_must_be_a_string_or_an_integer(self):
        for bad in (None, True, 1.5, [1], {"a": 1}):
            with self.subTest(bad):
                response = self.error(request("tools/list", request_id=bad, modern=True), -32600)
                self.assertNotIn("id", response)

    def test_string_id_is_returned(self):
        response = self.send(request("tools/list", request_id="abc", modern=True))
        self.assertEqual(response["id"], "abc")

    def test_method_must_be_a_string(self):
        self.error({"jsonrpc": "2.0", "id": 1, "method": 5}, -32600)
        self.error({"jsonrpc": "2.0", "id": 1}, -32600)

    def test_params_must_be_an_object(self):
        self.error({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": [1, 2]}, -32602)

    def test_notifications_get_no_response(self):
        for method in ("notifications/cancelled", "notifications/initialized", "no/such/notification"):
            with self.subTest(method):
                self.assertIsNone(self.send({"jsonrpc": "2.0", "method": method, "params": {"requestId": 1}}))

    def test_a_response_from_the_client_is_ignored(self):
        self.assertIsNone(self.send({"jsonrpc": "2.0", "id": 9, "result": {}}))
        self.assertIsNone(self.send({"jsonrpc": "2.0", "id": 9, "error": {"code": 1, "message": "x"}}))

    def test_unknown_tool_is_a_protocol_error(self):
        response = self.error(request("tools/call", {"name": "delete_everything"}, modern=True), -32602)
        self.assertIn("Unknown tool: delete_everything", response["error"]["message"])

    def test_tool_call_params_are_checked(self):
        self.error(request("tools/call", {}, modern=True), -32602)
        self.error(request("tools/call", {"name": "search_docs", "arguments": "text"}, modern=True), -32602)

    def test_bad_tool_arguments_are_a_tool_error(self):
        result = self.result(request("tools/call", {"name": "search_docs", "arguments": {}}, modern=True))
        self.assertIs(result["isError"], True)
        self.assertNotIn("structuredContent", result)
        self.assertIn("missing required property 'query'", result["content"][0]["text"])

    def test_cursor_is_rejected(self):
        self.error(request("tools/list", {"cursor": "abc"}, modern=True), -32602)

    def test_a_defect_in_a_tool_is_an_internal_error(self):
        class Broken:
            def call(self, name, arguments):
                raise RuntimeError("secret detail")

        logged = []
        self.server = Server(runner=Broken(), log=logged.append)
        response = self.error(request(
            "tools/call", {"name": "search_docs", "arguments": {"query": "x"}}, modern=True), -32603)
        self.assertNotIn("secret detail", json.dumps(response))
        self.assertIn("secret detail", logged[-1])


class Stdio(unittest.TestCase):
    """Start the real server process and talk to it over stdin and stdout."""

    def run_server(self, lines):
        process = subprocess.run(
            [sys.executable, os.path.join(ROOT, "server.py")],
            input="".join(line + "\n" for line in lines).encode("utf-8"),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
        )
        return process

    def test_session(self):
        lines = [
            json.dumps(request("server/discover", request_id="d", modern=True)),
            "",
            json.dumps({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": "d"}}),
            "this is not json",
            json.dumps(request("initialize", {"protocolVersion": "2025-11-25", "capabilities": {}}, request_id=1)),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps(request("tools/list", request_id=2)),
            json.dumps(request("tools/call", {"name": "search_docs", "arguments": {"query": "Größe ✓ template"}},
                               request_id=3), ensure_ascii=False),
        ]
        process = self.run_server(lines)
        self.assertEqual(process.returncode, 0)
        self.assertEqual(process.stderr, b"")
        output = process.stdout.decode("utf-8")
        self.assertTrue(output.endswith("\n"))
        responses = [json.loads(line) for line in output.splitlines()]  # each line is one JSON message
        self.assertEqual(len(responses), 5)
        self.assertEqual(responses[0]["id"], "d")
        self.assertEqual(responses[0]["result"]["resultType"], "complete")
        self.assertEqual(responses[1]["error"]["code"], -32700)
        self.assertEqual(responses[2]["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(len(responses[3]["result"]["tools"]), 3)
        self.assertEqual(responses[4]["id"], 3)
        self.assertIs(responses[4]["result"]["isError"], False)

    def test_exits_when_stdin_closes(self):
        process = self.run_server([])
        self.assertEqual(process.returncode, 0)
        self.assertEqual(process.stdout, b"")


if __name__ == "__main__":
    unittest.main()
