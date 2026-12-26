import copy
import unittest

from d360_docs_mcp.template_rules import LANGUAGE_CODES, RULES, SOURCES, rule_catalog, validate_template


def body(text, example=None):
    component = {"type": "BODY", "text": text}
    if example is not None:
        component["example"] = example
    return component


def template(*components, **fields):
    payload = {"name": "order_update", "language": "en_US", "category": "UTILITY"}
    payload.update(fields)
    payload["components"] = list(components) or [body("Your order is ready for pickup.")]
    return payload


def buttons(*items):
    return {"type": "BUTTONS", "buttons": list(items)}


QUICK = {"type": "QUICK_REPLY", "text": "Stop"}
URL = {"type": "URL", "text": "Shop", "url": "https://example.com/shop"}
PHONE = {"type": "PHONE_NUMBER", "text": "Call", "phone_number": "15550051310"}
COPY = {"type": "COPY_CODE", "example": "250FF"}

# The three example requests on Meta's "Template components" page.
META_SEASONAL_PROMOTION = {
    "name": "seasonal_promotion",
    "language": "en_US",
    "category": "MARKETING",
    "components": [
        {"type": "HEADER", "format": "TEXT", "text": "Our {{1}} is on!",
         "example": {"header_text": ["Summer Sale"]}},
        {"type": "BODY",
         "text": "Shop now through {{1}} and use code {{2}} to get {{3}} off of all merchandise.",
         "example": {"body_text": [["the end of August", "25OFF", "25%"]]}},
        {"type": "FOOTER", "text": "Use the buttons below to manage your marketing subscriptions"},
        {"type": "BUTTONS", "buttons": [
            {"type": "QUICK_REPLY", "text": "Unsubscribe from Promos"},
            {"type": "QUICK_REPLY", "text": "Unsubscribe from All"},
        ]},
    ],
}
META_ORDER_CONFIRMATION = {
    "name": "order_confirmation",
    "language": "en_US",
    "category": "UTILITY",
    "components": [
        {"type": "HEADER", "format": "DOCUMENT", "example": {"header_handle": ["4::YX..."]}},
        {"type": "BODY",
         "text": "Thank you for your order, {{1}}! Your order number is {{2}}. Tap the PDF linked above "
                 "to view your receipt. If you have any questions, please use the buttons below to "
                 "contact support. Thank you for being a customer!",
         "example": {"body_text": [["Pablo", "860198-230332"]]}},
        {"type": "BUTTONS", "buttons": [
            {"type": "PHONE_NUMBER", "text": "Call", "phone_number": "15550051310"},
            {"type": "URL", "text": "Contact Support", "url": "https://www.luckyshrub.com/support"},
        ]},
    ],
}
META_ORDER_DELIVERY_UPDATE = {
    "name": "order_delivery_update",
    "language": "en_US",
    "category": "UTILITY",
    "components": [
        {"type": "HEADER", "format": "LOCATION"},
        {"type": "BODY",
         "text": "Good news {{1}}! Your order #{{2}} is on its way to the location above. "
                 "Thank you for your order!",
         "example": {"body_text": [["Mark", "566701"]]}},
        {"type": "FOOTER", "text": "To stop receiving delivery updates, tap the button below."},
        {"type": "BUTTONS", "buttons": [{"type": "QUICK_REPLY", "text": "Stop Delivery Updates"}]},
    ],
}
# The named-parameter example on Meta's "Template fundamentals" page.
META_NAMED = {
    "name": "order_confirmation",
    "language": "en_US",
    "category": "utility",
    "parameter_format": "named",
    "components": [
        {"type": "body",
         "text": "Thank you, {{first_name}}! Your order number is {{order_number}}.",
         "example": {"body_text_named_params": [
             {"param_name": "first_name", "example": "Pablo"},
             {"param_name": "order_number", "example": "860198-230332"},
         ]}},
    ],
}

TEXT_HEADER = {"type": "HEADER", "format": "TEXT", "text": "Order update"}

# (label, template, expected error rules, expected warning rules)
CASES = [
    ("Meta example: seasonal promotion", META_SEASONAL_PROMOTION, set(), set()),
    ("Meta example: order confirmation", META_ORDER_CONFIRMATION, set(), set()),
    ("Meta example: order delivery update", META_ORDER_DELIVERY_UPDATE, set(), set()),
    ("Meta example: named parameters", META_NAMED, set(), set()),
    ("body only", template(), set(), set()),
    ("body of exactly 1024 characters", template(body("a" * 1024)), set(), set()),
    ("name of exactly 512 characters", template(name="a" * 512), set(), set()),
    ("lowercase category", template(category="marketing"), set(), set()),

    ("no name", template(name=""), {"name.required"}, set()),
    ("name is not a string", template(name=42), {"name.required"}, set()),
    ("uppercase in name", template(name="Order_Update"), {"name.charset"}, set()),
    ("hyphen in name", template(name="order-update"), {"name.charset"}, set()),
    ("name of 513 characters", template(name="a" * 513), {"name.length"}, set()),
    ("unknown category", template(category="TRANSACTIONAL"), {"category.valid"}, set()),
    ("no category", {"name": "a", "language": "en", "components": [body("Hello there.")]},
     {"category.valid"}, set()),
    ("language with a hyphen", template(language="en-US"), {"language.supported"}, set()),
    ("language name, not a code", template(language="English"), {"language.supported"}, set()),
    ("unknown parameter format", template(parameter_format="indexed"), {"parameter_format.valid"}, set()),

    ("no body", template(TEXT_HEADER), {"components.body_required"}, set()),
    ("two bodies", template(body("One."), body("Two.")), {"components.body_required"}, set()),
    ("body with no text", template({"type": "BODY", "text": "  "}), {"components.body_required"}, set()),
    ("body of 1025 characters", template(body("a" * 1025)), {"body.length"}, set()),

    ("gap in positional parameters",
     template(body("Hi {{1}}, your code is {{3}}.", {"body_text": [["Ada", "123"]]})),
     {"param.positional_sequence"}, set()),
    ("positional parameters do not start at 1",
     template(body("Hi {{2}}, welcome.", {"body_text": [["Ada"]]})),
     {"param.positional_sequence"}, set()),
    ("positional parameters out of order",
     template(body("Code {{2}} is for {{1}}, thanks.", {"body_text": [["Ada", "123"]]})),
     {"param.positional_sequence"}, set()),
    ("repeated positional parameter is allowed",
     template(body("Hi {{1}}. Yes, {{1}}, it shipped.", {"body_text": [["Ada"]]})), set(), set()),
    ("body starts with a parameter",
     template(body("{{1}}, your order shipped.", {"body_text": [["Ada"]]})), {"param.dangling"}, set()),
    ("body ends with a parameter",
     template(body("Your code is {{1}}", {"body_text": [["123"]]})), {"param.dangling"}, set()),
    ("mismatched braces", template(body("Hi {{1}, your order shipped.")), {"param.braces"}, set()),
    ("special character in a parameter",
     template(body("Your total is {{amount$}} today."), parameter_format="named"), {"param.charset"}, set()),
    ("uppercase in a named parameter",
     template(body("Hi {{FirstName}}, welcome."), parameter_format="named"), {"param.charset"}, set()),
    ("named parameter in a positional template",
     template(body("Hi {{first_name}}, welcome.")), {"param.format_mismatch"}, set()),
    ("positional parameter in a named template",
     template(body("Hi {{1}}, welcome."), parameter_format="named"), {"param.format_mismatch"}, set()),
    ("no example values", template(body("Hi {{1}}, welcome.")), {"param.examples"}, set()),
    ("too few example values",
     template(body("Hi {{1}}, code {{2}} is ready.", {"body_text": [["Ada"]]})), {"param.examples"}, set()),
    ("named parameter with no example",
     template(body("Hi {{first_name}}, welcome.", {"body_text_named_params": []}), parameter_format="named"),
     {"param.examples"}, set()),
    ("two parameters next to each other",
     template(body("Hi {{1}}{{2}}, welcome.", {"body_text": [["Ada", "Obi"]]})), set(), {"param.adjacent"}),
    ("single curly braces", template(body("Hi {1}, welcome.")), set(), {"param.single_brace"}),

    ("two headers", template(TEXT_HEADER, TEXT_HEADER, body("Hello there.")), {"header.single"}, set()),
    ("unknown header format",
     template({"type": "HEADER", "format": "AUDIO"}, body("Hello there.")), {"header.format"}, set()),
    ("header of 61 characters",
     template({"type": "HEADER", "format": "TEXT", "text": "a" * 61}, body("Hello there.")),
     {"header.text_length"}, set()),
    ("header with two parameters",
     template({"type": "HEADER", "format": "TEXT", "text": "{{1}} and {{2}} sale",
               "example": {"header_text": ["Summer", "Winter"]}}, body("Hello there.")),
     {"header.text_params"}, set()),
    ("header parameter with no example",
     template({"type": "HEADER", "format": "TEXT", "text": "Our {{1}} is on"}, body("Hello there.")),
     {"param.examples"}, set()),
    ("image header with no asset handle",
     template({"type": "HEADER", "format": "IMAGE"}, body("Hello there.")), {"header.media_example"}, set()),
    ("GIF header",
     template({"type": "HEADER", "format": "GIF", "example": {"header_handle": ["4::aW..."]}},
              body("Hello there."), category="MARKETING"), set(), {"header.gif"}),
    ("location header in an authentication template",
     template({"type": "HEADER", "format": "LOCATION"}, body("Hello there."), category="AUTHENTICATION"),
     {"header.location_category"}, set()),

    ("two footers",
     template(body("Hello there."), {"type": "FOOTER", "text": "One"}, {"type": "FOOTER", "text": "Two"}),
     {"footer.single"}, set()),
    ("footer of 61 characters",
     template(body("Hello there."), {"type": "FOOTER", "text": "a" * 61}), {"footer.length"}, set()),
    ("footer with a variable",
     template(body("Hello there."), {"type": "FOOTER", "text": "Thanks {{1}}"}), {"footer.no_params"}, set()),

    ("two buttons components",
     template(body("Hello there."), buttons(QUICK), buttons(QUICK)), {"buttons.single_component"}, set()),
    ("eleven buttons",
     template(body("Hello there."), buttons(*[QUICK] * 11)), {"buttons.total"}, {"buttons.desktop"}),
    ("ten quick reply buttons",
     template(body("Hello there."), buttons(*[QUICK] * 10)), set(), {"buttons.desktop"}),
    ("quick reply with no text",
     template(body("Hello there."), buttons({"type": "QUICK_REPLY"})), {"buttons.required_fields"}, set()),
    ("URL button with no url",
     template(body("Hello there."), buttons({"type": "URL", "text": "Shop"})),
     {"buttons.required_fields"}, set()),
    ("button label of 41 characters",
     template(body("Hello there."), buttons({"type": "QUICK_REPLY", "text": "a" * 41})),
     {"buttons.text_length"}, set()),
    ("three URL buttons",
     template(body("Hello there."), buttons(URL, URL, URL)), {"buttons.url_count"}, set()),
    ("URL of 2001 characters",
     template(body("Hello there."),
              buttons({"type": "URL", "text": "Shop", "url": "https://example.com/" + "a" * 1981})),
     {"buttons.url_length"}, set()),
    ("URL variable with an example",
     template(body("Hello there."),
              buttons({"type": "URL", "text": "Shop", "url": "https://example.com/?promo={{1}}",
                       "example": ["summer2023"]})), set(), set()),
    ("URL variable not at the end",
     template(body("Hello there."),
              buttons({"type": "URL", "text": "Shop", "url": "https://example.com/{{1}}/shop",
                       "example": ["summer2023"]})), {"buttons.url_variable"}, set()),
    ("URL variable with no example",
     template(body("Hello there."),
              buttons({"type": "URL", "text": "Shop", "url": "https://example.com/?promo={{1}}"})),
     {"buttons.url_variable"}, set()),
    ("two phone number buttons",
     template(body("Hello there."), buttons(PHONE, PHONE)), {"buttons.phone_count"}, set()),
    ("two copy code buttons",
     template(body("Hello there."), buttons(COPY, COPY), category="MARKETING"),
     {"buttons.copy_code_count"}, set()),
    ("copy code example of 21 characters",
     template(body("Hello there."), buttons({"type": "COPY_CODE", "example": "a" * 21}),
              category="MARKETING"), {"buttons.copy_code_example"}, set()),
    ("quick reply between other buttons",
     template(body("Hello there."), buttons(URL, QUICK, PHONE)), {"buttons.grouping"}, {"buttons.desktop"}),
    ("quick replies then other buttons",
     template(body("Hello there."), buttons(QUICK, QUICK, URL, PHONE)), set(), {"buttons.desktop"}),
    ("other buttons then quick replies",
     template(body("Hello there."), buttons(URL, PHONE, QUICK, QUICK)), set(), {"buttons.desktop"}),
]


class TemplateCases(unittest.TestCase):
    def test_cases(self):
        for label, payload, errors, warnings in CASES:
            with self.subTest(label):
                report = validate_template(copy.deepcopy(payload))
                self.assertEqual({finding["rule"] for finding in report["errors"]}, errors)
                self.assertEqual({finding["rule"] for finding in report["warnings"]}, warnings)
                self.assertEqual(report["valid"], not errors)

    def test_every_rule_has_a_case(self):
        covered = set()
        for _, _, errors, warnings in CASES:
            covered |= errors | warnings
        self.assertEqual(covered, set(RULES))

    def test_input_is_not_changed(self):
        payload = copy.deepcopy(META_SEASONAL_PROMOTION)
        validate_template(payload)
        self.assertEqual(payload, META_SEASONAL_PROMOTION)

    def test_report_is_deterministic(self):
        payload = template(body("{{1}} {1} {{x}}"), TEXT_HEADER, buttons(URL, QUICK, URL, URL), name="Bad Name")
        self.assertEqual(validate_template(payload), validate_template(payload))


class ReportShape(unittest.TestCase):
    def test_finding_has_rule_path_message_and_source(self):
        report = validate_template(template(body("a" * 1025), name="Bad-Name"))
        self.assertFalse(report["valid"])
        for finding in report["errors"]:
            self.assertIn(finding["rule"], RULES)
            self.assertTrue(finding["source"].startswith("https://"))
            self.assertTrue(finding["message"])
            self.assertTrue(finding["path"])
        paths = {finding["rule"]: finding["path"] for finding in report["errors"]}
        self.assertEqual(paths["name.charset"], "name")
        self.assertEqual(paths["body.length"], "components[0].text")

    def test_stats(self):
        report = validate_template(META_SEASONAL_PROMOTION)
        self.assertEqual(report["stats"]["body_parameters"], ["{{1}}", "{{2}}", "{{3}}"])
        self.assertEqual(report["stats"]["header_format"], "TEXT")
        self.assertEqual(report["stats"]["buttons"], 2)
        self.assertEqual(report["stats"]["body_length"],
                         len(META_SEASONAL_PROMOTION["components"][1]["text"]))

    def test_authentication_template_skips_component_checks(self):
        report = validate_template(template(body("{{1}}"), category="AUTHENTICATION"))
        self.assertTrue(report["valid"])
        self.assertFalse(report["checked"]["component_checks"])
        self.assertIn("Authentication templates", report["notes"][0])

    def test_unknown_component_and_button_types_get_a_note(self):
        report = validate_template(template(
            body("Hello there."), {"type": "CAROUSEL"}, buttons({"type": "VOICE_CALL", "text": "Call"})))
        self.assertTrue(report["valid"])
        notes = " ".join(report["notes"])
        self.assertIn("'CAROUSEL'", notes)
        self.assertIn("'VOICE_CALL'", notes)

    def test_template_must_be_an_object(self):
        with self.assertRaises(TypeError):
            validate_template(["not", "an", "object"])

    def test_components_that_are_not_objects_are_ignored(self):
        report = validate_template(template(body("Hello there."), "oops"))
        self.assertTrue(report["valid"])
        self.assertIn("components[1] is not an object", report["notes"][0])


class RuleCatalog(unittest.TestCase):
    def test_each_rule_cites_a_known_source(self):
        for rule in rule_catalog():
            self.assertIn(rule["severity"], ("error", "warning"))
            self.assertIn(rule["source"], SOURCES.values())
            self.assertTrue(rule["summary"].endswith("."))

    def test_language_codes(self):
        self.assertEqual(len(LANGUAGE_CODES), 111)
        for code in ("en", "en_US", "pt_BR", "ha", "fil", "zh_CN"):
            self.assertIn(code, LANGUAGE_CODES)
        self.assertNotIn("en_us", LANGUAGE_CODES)


if __name__ == "__main__":
    unittest.main()
