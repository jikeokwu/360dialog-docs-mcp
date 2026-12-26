import unittest

from d360_docs_mcp import indexer, schema

URL = "https://docs.360dialog.com/docs/resources/sample"

PAGE = """> For the complete documentation index, see [llms.txt](https://docs.360dialog.com/docs/llms.txt).

# Sample Page

A short description of the page

Intro paragraph with a [link](https://example.com/x) and **bold** text.

## Create a template&#x20;

<mark style="color:green;">`POST`</mark> `https://waba-v2.360dialog.io/v1/configs/templates`&#x20;

#### Headers

| Name         | Type   |
| ------------ | ------ |
| D360-API-KEY | string |

```json
{"not": "in the excerpt"}
```

## Category Validation <a href="#category-validation" id="cat-check"></a>

{% hint style="warning" %}
Error code 131026 can occur here.
{% endhint %}

### Headers

Second headers section.

## List Message Templates

> Retrieve message templates.

```json
{"openapi":"3.1.0","paths":{"/message_templates":{"get":{"summary":"List"}}}}
```

## 200 OK

Starts with a digit.

## Copied Heading <a href="#category-validation" id="cat-check"></a>

The page repeats an explicit id.

# Agent Instructions

Do something else entirely.
"""


class ParsePage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = indexer.parse_page(PAGE, URL)
        cls.sections = {section["id"]: section for section in cls.page["sections"]}

    def test_title_and_description(self):
        self.assertEqual(self.page["title"], "Sample Page")
        self.assertEqual(self.page["description"], "A short description of the page.")
        self.assertEqual(self.page["url"], URL)

    def test_section_ids_and_anchors(self):
        self.assertEqual(list(self.sections), [
            "resources/sample",
            "resources/sample#create-a-template",
            "resources/sample#cat-check",       # the explicit id in the heading wins
            "resources/sample#headers-1",       # second "Headers" heading on the page
            "resources/sample#list-message-templates",
            "resources/sample#id-200-ok",       # an anchor cannot start with a digit
            "resources/sample#cat-check-1",     # a repeated explicit id gets a suffix
        ])
        self.assertEqual(self.sections["resources/sample#cat-check"]["url"], URL + "#cat-check")
        self.assertEqual(self.sections["resources/sample#cat-check"]["heading"], "Category Validation")

    def test_markup_is_removed(self):
        intro = self.sections["resources/sample"]["text"]
        self.assertEqual(intro, "A short description of the page. Intro paragraph with a link and bold text.")
        hint = self.sections["resources/sample#cat-check"]["text"]
        self.assertEqual(hint, "Error code 131026 can occur here.")

    def test_gitbook_preamble_and_agent_instructions_are_dropped(self):
        text = " ".join(section["text"] for section in self.page["sections"])
        self.assertNotIn("llms.txt", text)
        self.assertNotIn("something else entirely", text)

    def test_deep_heading_is_merged_and_code_is_skipped(self):
        section = self.sections["resources/sample#create-a-template"]
        self.assertIn("Headers.", section["text"])
        self.assertIn("D360-API-KEY string", section["text"])
        self.assertNotIn("in the excerpt", section["text"])

    def test_endpoints(self):
        self.assertEqual(self.sections["resources/sample#create-a-template"]["endpoint"],
                         "POST https://waba-v2.360dialog.io/v1/configs/templates")
        self.assertEqual(self.sections["resources/sample#list-message-templates"]["endpoint"],
                         "GET /message_templates")
        self.assertEqual(self.sections["resources/sample"]["endpoint"], "")


class Finish(unittest.TestCase):
    def test_text_becomes_excerpt_keywords_and_codes(self):
        long_text = "Templates need approval. " + "The quality rating changes the messaging limit. " * 10
        pages = [{"url": URL, "title": "T", "description": "", "sections": [
            {"id": "a", "heading": "Approval", "url": URL, "text": long_text + "See error 131026.", "endpoint": ""},
            {"id": "b", "heading": "Other", "url": URL + "#b", "text": "Webhook events arrive here.",
             "endpoint": "GET /x"},
        ]}]
        indexer.finish(pages)
        first, second = pages[0]["sections"]
        self.assertNotIn("text", first)
        self.assertLessEqual(len(first["excerpt"]), indexer.EXCERPT_MAX + 1)
        self.assertTrue(first["excerpt"].endswith("…"))
        self.assertEqual(first["codes"], ["131026"])
        self.assertLessEqual(len(first["keywords"]), indexer.KEYWORDS_MAX)
        self.assertNotIn("endpoint", first)
        self.assertEqual(second["excerpt"], "Webhook events arrive here.")
        self.assertEqual(second["endpoint"], "GET /x")
        self.assertNotIn("codes", second)


class Helpers(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(indexer.slugify("Create and Manage your Template Messages"),
                         "create-and-manage-your-template-messages")
        self.assertEqual(indexer.slugify("Edit  WABA template"), "edit-waba-template")
        self.assertEqual(indexer.slugify("200"), "id-200")

    def test_excerpt(self):
        self.assertEqual(indexer.excerpt("short"), "short")
        self.assertEqual(indexer.excerpt("one two three four", 9), "one two…")


class Schema(unittest.TestCase):
    def test_validate(self):
        spec = {
            "type": "object",
            "properties": {
                "name": {"type": "string", "minLength": 1, "maxLength": 3},
                "count": {"type": "integer", "minimum": 1, "maximum": 5},
                "tags": {"type": "array", "items": {"type": "string"}},
                "mode": {"type": "string", "enum": ["a", "b"]},
            },
            "required": ["name"],
            "additionalProperties": False,
        }
        self.assertEqual(schema.validate({"name": "ab", "count": 2, "tags": ["x"], "mode": "a"}, spec), [])
        self.assertEqual(schema.validate([], spec), ["arguments must be of type object"])
        self.assertEqual(schema.validate({}, spec), ["arguments is missing required property 'name'"])
        self.assertEqual(schema.validate({"name": "abcd"}, spec), ["arguments.name must have at most 3 characters"])
        self.assertEqual(schema.validate({"name": "a", "count": 9}, spec), ["arguments.count must be 5 or less"])
        self.assertEqual(schema.validate({"name": "a", "count": 1.0}, spec),
                         ["arguments.count must be of type integer"])
        self.assertEqual(schema.validate({"name": "a", "tags": ["x", 1]}, spec),
                         ["arguments.tags[1] must be of type string"])
        self.assertEqual(schema.validate({"name": "a", "mode": "c"}, spec),
                         ["arguments.mode must be one of: 'a', 'b'"])
        self.assertEqual(schema.validate({"name": "a", "x": 1}, spec), ["arguments has unknown property 'x'"])


if __name__ == "__main__":
    unittest.main()
