"""MCP over JSON-RPC 2.0, written against the specification with no SDK.

The server is "dual-era", as the 2026-07-28 revision names it:

* Modern requests (2026-07-28) carry the protocol version and the client
  capabilities in params._meta on every request. There is no handshake. The
  server answers server/discover, tools/list and tools/call statelessly.
* Legacy clients (2025-11-25 and earlier) open with an initialize request.
  That request selects legacy behavior for the rest of the stdio process.

Specification pages used:
  https://modelcontextprotocol.io/specification/2026-07-28/basic
  https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning
  https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio
  https://modelcontextprotocol.io/specification/2026-07-28/server/discover
  https://modelcontextprotocol.io/specification/2026-07-28/server/tools
  https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/caching
  https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle
"""

import json
import sys
import traceback

from . import SERVER_NAME, __version__
from .tools import TOOLS, TOOLS_BY_NAME, ToolRunner

MODERN_VERSIONS = ("2026-07-28",)
LEGACY_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
SUPPORTED_VERSIONS = MODERN_VERSIONS + LEGACY_VERSIONS

META_VERSION = "io.modelcontextprotocol/protocolVersion"
META_CLIENT_CAPABILITIES = "io.modelcontextprotocol/clientCapabilities"
META_SERVER_INFO = "io.modelcontextprotocol/serverInfo"

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
UNSUPPORTED_PROTOCOL_VERSION = -32022

# The tool list is fixed for the life of the process, so a client can cache it.
CACHE_TTL_MS = 3600000

SERVER_INFO = {"name": SERVER_NAME, "version": __version__}
CAPABILITIES = {"tools": {}}
INSTRUCTIONS = (
    "Unofficial tools for 360dialog's public documentation. Use search_docs to find a "
    "section, get_doc to read its entry, and validate_template to check a WhatsApp message "
    "template against Meta's documented format rules before you submit it."
)

# Tool fields that each legacy revision defines. Later revisions add fields.
_LEGACY_TOOL_FIELDS = {
    "2024-11-05": ("name", "description", "inputSchema"),
    "2025-03-26": ("name", "description", "inputSchema", "annotations"),
}


class RpcError(Exception):
    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data


def _error(request_id, code, message, data=None):
    error = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    response = {"jsonrpc": "2.0", "error": error}
    # The id is absent only when the server could not read it from the request.
    if request_id is not None:
        response["id"] = request_id
    return response


def _valid_id(value):
    return isinstance(value, str) or (isinstance(value, int) and not isinstance(value, bool))


class Server:
    def __init__(self, runner=None, log=None):
        self.runner = runner or ToolRunner()
        self.legacy_version = None  # set by initialize, for this process only
        self._log = log

    def log(self, text):
        if self._log:
            self._log(text)

    # -- JSON-RPC layer -----------------------------------------------------

    def handle_line(self, line):
        """Handle one line from stdin. Return a response object or None."""
        try:
            message = json.loads(line)
        except ValueError:
            return _error(None, PARSE_ERROR, "Parse error: the line is not valid JSON")
        return self.handle_message(message)

    def handle_message(self, message):
        if not isinstance(message, dict):
            # JSON-RPC batches are not part of the supported protocol versions.
            return _error(None, INVALID_REQUEST, "Invalid request: a message must be one JSON object")
        if message.get("jsonrpc") != "2.0":
            request_id = message.get("id") if _valid_id(message.get("id")) else None
            return _error(request_id, INVALID_REQUEST, "Invalid request: jsonrpc must be \"2.0\"")

        method = message.get("method")
        if "id" not in message:
            # A notification. The receiver must not send a response.
            self.log("notification %s" % method)
            return None
        request_id = message["id"]
        if method is None and ("result" in message or "error" in message):
            # A response. A client must not send one, so there is nothing to answer.
            return None
        if not _valid_id(request_id):
            return _error(None, INVALID_REQUEST, "Invalid request: id must be a string or an integer")
        if not isinstance(method, str):
            return _error(request_id, INVALID_REQUEST, "Invalid request: method must be a string")
        params = message.get("params", {})
        if not isinstance(params, dict):
            return _error(request_id, INVALID_PARAMS, "Invalid params: params must be an object")

        try:
            result = self.dispatch(method, params)
        except RpcError as error:
            return _error(request_id, error.code, error.message, error.data)
        except Exception:  # a defect in a handler must not stop the server
            self.log(traceback.format_exc())
            return _error(request_id, INTERNAL_ERROR, "Internal error")
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    # -- era selection ------------------------------------------------------

    def dispatch(self, method, params):
        meta = params.get("_meta")
        meta = meta if isinstance(meta, dict) else {}

        if method == "initialize":
            return self.initialize(params)
        if META_VERSION in meta:
            return self.dispatch_modern(method, params, meta)
        if self.legacy_version is not None:
            return self.dispatch_legacy(method, params)
        if method == "ping":
            return {}  # legacy clients may ping before initialize
        raise RpcError(
            INVALID_PARAMS,
            "Invalid params: the request has no _meta[\"%s\"]. Send it on every request "
            "(protocol %s), or send initialize first (protocol %s and earlier)."
            % (META_VERSION, MODERN_VERSIONS[0], LEGACY_VERSIONS[0]),
            {"supported": list(SUPPORTED_VERSIONS)},
        )

    # -- modern era: 2026-07-28 ---------------------------------------------

    def dispatch_modern(self, method, params, meta):
        requested = meta[META_VERSION]
        if not isinstance(requested, str):
            raise RpcError(INVALID_PARAMS, "Invalid params: _meta[\"%s\"] must be a string" % META_VERSION)
        if requested not in MODERN_VERSIONS:
            message = "Unsupported protocol version"
            if requested in LEGACY_VERSIONS:
                message += ": %s uses the initialize handshake, not per-request _meta" % requested
            raise RpcError(
                UNSUPPORTED_PROTOCOL_VERSION, message,
                {"supported": list(SUPPORTED_VERSIONS), "requested": requested},
            )
        if not isinstance(meta.get(META_CLIENT_CAPABILITIES), dict):
            raise RpcError(
                INVALID_PARAMS,
                "Invalid params: _meta[\"%s\"] is required and must be an object" % META_CLIENT_CAPABILITIES,
            )

        self.log("%s (protocol %s, per-request metadata)" % (method, requested))
        if method == "server/discover":
            result = {
                "supportedVersions": list(SUPPORTED_VERSIONS),
                "capabilities": CAPABILITIES,
                "instructions": INSTRUCTIONS,
                "ttlMs": CACHE_TTL_MS,
                "cacheScope": "public",
            }
        elif method == "tools/list":
            self._reject_cursor(params)
            result = {"tools": TOOLS, "ttlMs": CACHE_TTL_MS, "cacheScope": "public"}
        elif method == "tools/call":
            result = self.call_tool(params, structured=True)
        else:
            raise RpcError(METHOD_NOT_FOUND, "Method not found: %s" % method)
        result["resultType"] = "complete"
        result["_meta"] = {META_SERVER_INFO: SERVER_INFO}
        return result

    # -- legacy era: 2025-11-25 and earlier ---------------------------------

    def initialize(self, params):
        requested = params.get("protocolVersion")
        if not isinstance(requested, str):
            raise RpcError(INVALID_PARAMS, "Invalid params: protocolVersion must be a string",
                           {"supported": list(SUPPORTED_VERSIONS)})
        # Answer with the requested version if supported, else with the latest
        # version that uses this handshake. The client decides if it can continue.
        self.legacy_version = requested if requested in LEGACY_VERSIONS else LEGACY_VERSIONS[0]
        self.log("initialize: client asked for %s, using %s" % (requested, self.legacy_version))
        return {
            "protocolVersion": self.legacy_version,
            "capabilities": CAPABILITIES,
            "serverInfo": SERVER_INFO,
            "instructions": INSTRUCTIONS,
        }

    def dispatch_legacy(self, method, params):
        self.log("%s (protocol %s, after initialize)" % (method, self.legacy_version))
        if method == "ping":
            return {}
        if method == "tools/list":
            self._reject_cursor(params)
            fields = _LEGACY_TOOL_FIELDS.get(self.legacy_version)
            if fields is None:
                return {"tools": TOOLS}
            return {"tools": [{key: tool[key] for key in fields if key in tool} for tool in TOOLS]}
        if method == "tools/call":
            # structuredContent was added in 2025-06-18.
            structured = self.legacy_version not in _LEGACY_TOOL_FIELDS
            return self.call_tool(params, structured=structured)
        raise RpcError(METHOD_NOT_FOUND, "Method not found: %s" % method)

    # -- shared -------------------------------------------------------------

    @staticmethod
    def _reject_cursor(params):
        if params.get("cursor") is not None:
            raise RpcError(INVALID_PARAMS, "Invalid params: unknown cursor. The tool list has one page.")

    def call_tool(self, params, structured):
        name = params.get("name")
        if not isinstance(name, str):
            raise RpcError(INVALID_PARAMS, "Invalid params: name must be a string")
        if name not in TOOLS_BY_NAME:
            raise RpcError(INVALID_PARAMS, "Unknown tool: %s" % name)
        arguments = params.get("arguments", {})
        if not isinstance(arguments, dict):
            raise RpcError(INVALID_PARAMS, "Invalid params: arguments must be an object")

        self.log("tools/call %s" % name)
        content, is_error = self.runner.call(name, arguments)
        if is_error:
            # A tool execution error. The model can read it and correct the call.
            return {"content": [{"type": "text", "text": content}], "isError": True}
        result = {
            "content": [{"type": "text", "text": json.dumps(content, indent=2, ensure_ascii=False)}],
            "isError": False,
        }
        if structured:
            result["structuredContent"] = content
        return result


def serve(stdin=None, stdout=None, log=None):
    """Read newline-delimited JSON-RPC from stdin and write responses to stdout."""
    stdin = stdin or sys.stdin.buffer
    stdout = stdout or sys.stdout.buffer
    server = Server(log=log)
    for raw in stdin:
        try:
            line = raw.decode("utf-8").strip()
        except UnicodeDecodeError:
            line = "\x00"  # not JSON, so the server answers with a parse error
        if not line:
            continue
        response = server.handle_line(line)
        if response is None:
            continue
        # ensure_ascii keeps the message on one line and valid in any encoding.
        stdout.write(json.dumps(response, separators=(",", ":")).encode("ascii") + b"\n")
        stdout.flush()
