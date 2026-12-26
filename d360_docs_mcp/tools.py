"""Tool definitions and handlers.

Each handler returns (structured_content, is_error). The protocol layer turns
that into a tool result. A handler raises nothing for bad input: it returns a
tool execution error that the model can read and correct.
"""

from . import schema
from .docs_index import DocsIndex
from .template_rules import validate_template

_FINDING = {
    "type": "object",
    "properties": {
        "rule": {"type": "string"},
        "path": {"type": "string"},
        "message": {"type": "string"},
        "source": {"type": "string"},
        "section": {"type": "string"},
    },
    "required": ["rule", "path", "message", "source"],
}

_SECTION = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "title": {"type": "string"},
        "heading": {"type": "string"},
        "url": {"type": "string"},
        "excerpt": {"type": "string"},
        "keywords": {"type": "array", "items": {"type": "string"}},
        "endpoint": {"type": "string"},
        "score": {"type": "number"},
        "matched_terms": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["id", "heading", "url", "excerpt"],
}

_READ_ONLY = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}

TOOLS = [
    {
        "name": "search_docs",
        "title": "Search 360dialog docs",
        "description": (
            "Keyword search over an offline index of 360dialog's public documentation "
            "(docs.360dialog.com). Returns section titles, URLs and short excerpts. "
            "Use get_doc with a result id to read one section entry."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 200,
                    "description": "Keywords, for example 'template rejection' or 'webhook url'.",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 10,
                    "description": "Maximum number of results. The default is 5.",
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        "outputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "total_matches": {"type": "integer"},
                "results": {"type": "array", "items": _SECTION},
                "index": {"type": "object"},
            },
            "required": ["query", "total_matches", "results", "index"],
        },
        "annotations": dict(_READ_ONLY, title="Search 360dialog docs"),
    },
    {
        "name": "get_doc",
        "title": "Get a 360dialog docs section",
        "description": (
            "Return one indexed section by its id or URL, or the section list of a page by "
            "the page URL. The entry has the heading, a short excerpt, keywords and the link "
            "to the full text on docs.360dialog.com. Give exactly one of id or url."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 300,
                    "description": "A section id from search_docs, for example "
                                   "'resources/templates#template-rejection'.",
                },
                "url": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 500,
                    "description": "A page or section URL on docs.360dialog.com.",
                },
            },
            "additionalProperties": False,
        },
        "outputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["section", "page"]},
                "title": {"type": "string"},
                "url": {"type": "string"},
                "markdown_url": {"type": "string"},
                "sections": {"type": "array", "items": _SECTION},
            },
            "required": ["kind", "title", "url", "markdown_url"],
        },
        "annotations": dict(_READ_ONLY, title="Get a 360dialog docs section"),
    },
    {
        "name": "validate_template",
        "title": "Validate a WhatsApp message template",
        "description": (
            "Check a WhatsApp message template against the format rules and limits in Meta's "
            "public documentation: name, category, language code, body length, {{n}} "
            "placeholders, header, footer and buttons. The input is the template creation "
            "payload. Each finding has the rule id and the source URL. The checks are "
            "deterministic. They do not cover content or policy review."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "template": {
                    "type": "object",
                    "description": "The template creation payload.",
                    "properties": {
                        "name": {"type": "string", "description": "For example order_update."},
                        "language": {"type": "string", "description": "For example en_US."},
                        "category": {
                            "type": "string",
                            "description": "MARKETING, UTILITY or AUTHENTICATION.",
                        },
                        "parameter_format": {
                            "type": "string",
                            "description": "named or positional. The default is positional.",
                        },
                        "components": {
                            "type": "array",
                            "description": "HEADER, BODY, FOOTER and BUTTONS components.",
                            "items": {"type": "object"},
                        },
                    },
                },
            },
            "required": ["template"],
            "additionalProperties": False,
        },
        "outputSchema": {
            "type": "object",
            "properties": {
                "valid": {"type": "boolean"},
                "errors": {"type": "array", "items": _FINDING},
                "warnings": {"type": "array", "items": _FINDING},
                "notes": {"type": "array", "items": {"type": "string"}},
                "stats": {"type": "object"},
                "checked": {"type": "object"},
                "disclaimer": {"type": "string"},
            },
            "required": ["valid", "errors", "warnings", "notes", "stats", "checked", "disclaimer"],
        },
        "annotations": dict(_READ_ONLY, title="Validate a WhatsApp message template"),
    },
]

TOOLS_BY_NAME = {tool["name"]: tool for tool in TOOLS}


class ToolRunner:
    def __init__(self, index=None):
        self._index = index

    @property
    def index(self):
        if self._index is None:
            self._index = DocsIndex.load()
        return self._index

    def call(self, name, arguments):
        """Run a tool. Return (structured_content_or_message, is_error)."""
        tool = TOOLS_BY_NAME[name]
        problems = schema.validate(arguments, tool["inputSchema"])
        if problems:
            return "Invalid arguments for tool %s: %s" % (name, "; ".join(problems)), True
        return getattr(self, "_" + name)(arguments)

    def _search_docs(self, arguments):
        query = arguments["query"].strip()
        if not query:
            return "Invalid arguments for tool search_docs: query is empty", True
        found = self.index.search(query, arguments.get("limit", 5))
        return {
            "query": query,
            "total_matches": found["total_matches"],
            "results": found["results"],
            "index": self.index.meta,
        }, False

    def _get_doc(self, arguments):
        references = [arguments[key] for key in ("id", "url") if key in arguments]
        if len(references) != 1:
            return "Invalid arguments for tool get_doc: give exactly one of id or url", True
        found = self.index.get(references[0])
        if found is None:
            return (
                "No indexed page or section matches %r. Use search_docs to find a section id. "
                "The index holds %d pages of %s." % (references[0], self.index.meta["pages"],
                                                     self.index.meta["source"])
            ), True
        return found, False

    def _validate_template(self, arguments):
        return validate_template(arguments["template"]), False
