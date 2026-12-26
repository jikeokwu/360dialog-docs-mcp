import json
import os
import unittest

from d360_docs_mcp import schema
from d360_docs_mcp.docs_index import DEFAULT_INDEX_PATH, DocsIndex, tokenize
from d360_docs_mcp.indexer import EXCERPT_MAX
from d360_docs_mcp.tools import TOOLS, TOOLS_BY_NAME, ToolRunner

BASE = "https://docs.example.test/docs"

FIXTURE = {
    "source": BASE,
    "built_at": "2026-01-01",
    "pages": [
        {
            "url": BASE + "/resources/templates",
            "title": "Templates",
            "description": "How templates start a conversation.",
            "sections": [
                {"id": "resources/templates", "heading": "Templates",
                 "url": BASE + "/resources/templates",
                 "excerpt": "A business sends a template when no conversation is active.",
                 "keywords": ["approval"]},
                {"id": "resources/templates#template-rejection", "heading": "Template Rejection",
                 "url": BASE + "/resources/templates#template-rejection",
                 "excerpt": "Submissions are commonly rejected for these reasons.",
                 "keywords": ["variable", "duplicate"], "codes": ["1024"]},
                {"id": "resources/templates#create-a-template", "heading": "Create a template",
                 "url": BASE + "/resources/templates#create-a-template",
                 "excerpt": "Submit a new template for approval.",
                 "keywords": [], "endpoint": "POST /v1/configs/templates"},
            ],
        },
        {
            "url": BASE + "/messaging/webhook",
            "title": "Webhooks",
            "description": "Receive events.",
            "sections": [
                {"id": "messaging/webhook", "heading": "Webhooks", "url": BASE + "/messaging/webhook",
                 "excerpt": "Set a webhook URL to receive messages and status events.",
                 "keywords": ["callback"]},
            ],
        },
    ],
}


class ToolCase(unittest.TestCase):
    def setUp(self):
        self.runner = ToolRunner(DocsIndex(FIXTURE))

    def ok(self, name, arguments):
        content, is_error = self.runner.call(name, arguments)
        self.assertFalse(is_error, content)
        # The result must conform to the outputSchema that tools/list advertises.
        self.assertEqual(schema.validate(content, TOOLS_BY_NAME[name]["outputSchema"], "result"), [])
        json.dumps(content)
        return content

    def fails(self, name, arguments, fragment):
        content, is_error = self.runner.call(name, arguments)
        self.assertTrue(is_error)
        self.assertIsInstance(content, str)
        self.assertIn(fragment, content)


class SearchDocs(ToolCase):
    def test_ranks_the_heading_match_first(self):
        found = self.ok("search_docs", {"query": "template rejection"})
        self.assertEqual(found["results"][0]["id"], "resources/templates#template-rejection")
        self.assertEqual(found["results"][0]["matched_terms"], ["template", "rejection"])
        self.assertEqual(found["total_matches"], 3)
        self.assertEqual(found["index"], {"source": BASE, "built_at": "2026-01-01", "pages": 2, "sections": 4})

    def test_result_has_title_url_and_excerpt(self):
        result = self.ok("search_docs", {"query": "webhook"})["results"][0]
        self.assertEqual(result["title"], "Webhooks")
        self.assertEqual(result["url"], BASE + "/messaging/webhook")
        self.assertIn("webhook URL", result["excerpt"])
        self.assertGreater(result["score"], 0)

    def test_finds_plural_keyword_endpoint_and_code(self):
        self.assertEqual(self.ok("search_docs", {"query": "webhooks"})["results"][0]["id"], "messaging/webhook")
        self.assertEqual(self.ok("search_docs", {"query": "callback"})["results"][0]["id"], "messaging/webhook")
        self.assertEqual(self.ok("search_docs", {"query": "configs"})["results"][0]["id"],
                         "resources/templates#create-a-template")
        self.assertEqual(self.ok("search_docs", {"query": "1024"})["results"][0]["id"],
                         "resources/templates#template-rejection")

    def test_limit(self):
        self.assertEqual(len(self.ok("search_docs", {"query": "template", "limit": 2})["results"]), 2)
        self.assertEqual(self.ok("search_docs", {"query": "template", "limit": 2})["total_matches"], 3)

    def test_no_match_is_an_empty_list(self):
        found = self.ok("search_docs", {"query": "kubernetes"})
        self.assertEqual(found["results"], [])
        self.assertEqual(found["total_matches"], 0)

    def test_same_query_gives_the_same_result(self):
        self.assertEqual(self.ok("search_docs", {"query": "template"}), self.ok("search_docs", {"query": "template"}))

    def test_bad_input(self):
        self.fails("search_docs", {}, "missing required property 'query'")
        self.fails("search_docs", {"query": 5}, "arguments.query must be of type string")
        self.fails("search_docs", {"query": ""}, "at least 1 character")
        self.fails("search_docs", {"query": "   "}, "query is empty")
        self.fails("search_docs", {"query": "x" * 201}, "at most 200 characters")
        self.fails("search_docs", {"query": "x", "limit": 0}, "must be 1 or more")
        self.fails("search_docs", {"query": "x", "limit": 11}, "must be 10 or less")
        self.fails("search_docs", {"query": "x", "limit": "3"}, "must be of type integer")
        self.fails("search_docs", {"query": "x", "limit": True}, "must be of type integer")
        self.fails("search_docs", {"query": "x", "page": 2}, "unknown property 'page'")


class GetDoc(ToolCase):
    def test_section_by_id(self):
        found = self.ok("get_doc", {"id": "resources/templates#template-rejection"})
        self.assertEqual(found["kind"], "section")
        self.assertEqual(found["heading"], "Template Rejection")
        self.assertEqual(found["url"], BASE + "/resources/templates#template-rejection")
        self.assertEqual(found["markdown_url"], BASE + "/resources/templates.md")

    def test_section_by_url(self):
        found = self.ok("get_doc", {"url": BASE + "/resources/templates#create-a-template"})
        self.assertEqual(found["kind"], "section")
        self.assertEqual(found["endpoint"], "POST /v1/configs/templates")

    def test_page_by_url(self):
        for url in (BASE + "/resources/templates", BASE + "/resources/templates.md",
                    BASE + "/resources/templates/", BASE + "/resources/templates#no-such-anchor"):
            with self.subTest(url):
                # The page URL is also the URL of the page's first section.
                found = self.ok("get_doc", {"url": url})
                self.assertEqual(found["title"], "Templates")
        page = self.ok("get_doc", {"url": BASE + "/resources/templates.md"})
        self.assertEqual(page["kind"], "page")
        self.assertEqual([section["id"] for section in page["sections"]],
                         ["resources/templates", "resources/templates#template-rejection",
                          "resources/templates#create-a-template"])

    def test_not_found(self):
        self.fails("get_doc", {"id": "no/such#section"}, "No indexed page or section matches")
        self.fails("get_doc", {"url": "https://example.com/elsewhere"}, "Use search_docs")

    def test_bad_input(self):
        self.fails("get_doc", {}, "exactly one of id or url")
        self.fails("get_doc", {"id": "a", "url": "b"}, "exactly one of id or url")
        self.fails("get_doc", {"id": 7}, "must be of type string")
        self.fails("get_doc", {"path": "x"}, "unknown property 'path'")


class ValidateTemplate(ToolCase):
    def test_valid_template(self):
        report = self.ok("validate_template", {"template": {
            "name": "order_update", "language": "en_US", "category": "UTILITY",
            "components": [{"type": "BODY", "text": "Your order is ready for pickup."}],
        }})
        self.assertTrue(report["valid"])
        self.assertEqual(report["errors"], [])

    def test_invalid_template_is_a_result_not_an_error(self):
        report = self.ok("validate_template", {"template": {"name": "Bad Name"}})
        self.assertFalse(report["valid"])
        rules = {finding["rule"] for finding in report["errors"]}
        self.assertEqual(rules, {"name.charset", "category.valid", "language.supported",
                                 "components.body_required"})

    def test_bad_input(self):
        self.fails("validate_template", {}, "missing required property 'template'")
        self.fails("validate_template", {"template": "hello {{1}}"}, "must be of type object")
        self.fails("validate_template", {"template": {"components": {}}}, "components must be of type array")
        self.fails("validate_template", {"template": {}, "strict": True}, "unknown property 'strict'")


class ToolDefinitions(unittest.TestCase):
    def test_names_follow_the_specification(self):
        for tool in TOOLS:
            self.assertRegex(tool["name"], r"^[A-Za-z0-9_.-]{1,128}$")
        self.assertEqual(len({tool["name"] for tool in TOOLS}), len(TOOLS))

    def test_definitions_are_json(self):
        json.dumps(TOOLS)


class Tokenizer(unittest.TestCase):
    def test_tokenize(self):
        self.assertEqual(tokenize("How do I create Templates?"), ["create", "template"])
        self.assertEqual(tokenize("Categories, status, business"), ["category", "status", "business"])
        self.assertEqual(tokenize("error 131026"), ["error", "131026"])


class CommittedIndex(unittest.TestCase):
    """The index file in data/ is what users get, so check its shape."""

    @classmethod
    def setUpClass(cls):
        with open(DEFAULT_INDEX_PATH, encoding="utf-8") as handle:
            cls.data = json.load(handle)

    def test_shape(self):
        self.assertEqual(self.data["source"], "https://docs.360dialog.com/docs")
        self.assertRegex(self.data["built_at"], r"^\d{4}-\d{2}-\d{2}$")
        ids = []
        for page in self.data["pages"]:
            self.assertTrue(page["url"].startswith(self.data["source"] + "/"))
            self.assertTrue(page["title"])
            for section in page["sections"]:
                ids.append(section["id"])
                self.assertTrue(section["url"].startswith(page["url"]))
                self.assertTrue(section["heading"])
                # Excerpts only. The index must not hold the page text.
                self.assertLessEqual(len(section["excerpt"]), EXCERPT_MAX + 1)
                self.assertEqual(sorted(set(section) - {"id", "heading", "url", "excerpt", "keywords",
                                                        "endpoint", "codes"}), [])
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreater(len(ids), 100)

    def test_is_small(self):
        self.assertLess(os.path.getsize(DEFAULT_INDEX_PATH), 300 * 1024)

    def test_search_finds_real_pages(self):
        runner = ToolRunner()
        content, is_error = runner.call("search_docs", {"query": "template rejection"})
        self.assertFalse(is_error)
        self.assertEqual(content["results"][0]["title"], "Templates")
        content, is_error = runner.call("get_doc", {"id": content["results"][0]["id"]})
        self.assertFalse(is_error)
        self.assertEqual(content["kind"], "section")


if __name__ == "__main__":
    unittest.main()
