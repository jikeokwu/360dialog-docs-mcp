"""Deterministic checks for a WhatsApp message template.

The input is the template creation payload that Meta's Message Templates API
accepts (name, language, category, parameter_format, components).

Each rule in RULES was read on Meta's public documentation on SOURCES_CHECKED_ON.
A rule that the documentation does not state is not encoded. The checks cover
format and limits only. Meta also reviews content and policy, so a template
that passes can still be rejected.
"""

import re

SOURCES_CHECKED_ON = "2026-12-26"

_META = "https://developers.facebook.com/documentation/business-messaging/whatsapp/templates"

SOURCES = {
    "overview": _META + "/overview",
    "components": _META + "/components",
    "languages": _META + "/supported-languages",
    "review": _META + "/template-review",
    "authentication": _META + "/authentication-templates/authentication-templates",
    "custom_marketing": _META + "/marketing-templates/custom-marketing-templates",
    "d360_templates": "https://docs.360dialog.com/docs/resources/templates",
}

# rule id -> (severity, source key, section on the source page, summary)
RULES = {
    "name.required": ("error", "overview", "Names", "Every template must have a name."),
    "name.charset": ("error", "overview", "Names",
                     "A name has lowercase alphanumeric characters and underscores only."),
    "name.length": ("error", "overview", "Names", "A name has 512 characters at most."),
    "category.valid": ("error", "overview", "Categories",
                       "The category is authentication, marketing or utility."),
    "language.supported": ("error", "languages", "Supported Languages",
                           "The language is a code from Meta's supported languages table."),
    "parameter_format.valid": ("error", "overview", "Parameter formats",
                               "The parameter format is named or positional. The default is positional."),
    "components.body_required": ("error", "components", "Body",
                                 "A template has exactly one body component with text."),
    "body.length": ("error", "components", "Body", "The body text has 1024 characters at most."),
    "param.braces": ("error", "review", "Parameter formatting",
                     "A parameter has matched double curly braces, for example {{1}}."),
    "param.charset": ("error", "overview", "Named parameters",
                      "A parameter is a number, or lowercase characters and underscores. "
                      "Special characters such as #, $ or % are not allowed."),
    "param.format_mismatch": ("error", "overview", "Parameter formats",
                              "All parameters use the declared format, named or positional."),
    "param.positional_sequence": ("error", "overview", "Positional parameters",
                                  "Positional parameters start at {{1}} and are sequential."),
    "param.dangling": ("error", "review", "Parameter formatting",
                       "The body text cannot start or end with a parameter."),
    "param.examples": ("error", "overview", "Parameter formats",
                       "The payload includes an example value for each parameter."),
    "header.single": ("error", "custom_marketing", "Supported components",
                      "A template has one header at most."),
    "header.format": ("error", "components", "Text header, Media header, Location header",
                      "The header format is TEXT, IMAGE, VIDEO, GIF, DOCUMENT or LOCATION."),
    "header.text_length": ("error", "components", "Text header",
                           "The header text has 60 characters at most."),
    "header.text_params": ("error", "components", "Text header",
                           "The header text supports one parameter."),
    "header.location_category": ("error", "components", "Location header",
                                 "A location header is for UTILITY or MARKETING templates only."),
    "header.media_example": ("error", "components", "Media header",
                             "A media header includes an example asset handle (example.header_handle)."),
    "footer.single": ("error", "components", "Footer", "A template has one footer at most."),
    "footer.length": ("error", "components", "Footer", "The footer text has 60 characters at most."),
    "footer.no_params": ("error", "components", "Footer", "A footer does not support variables."),
    "buttons.single_component": ("error", "components", "Buttons",
                                 "All buttons are in one buttons component."),
    "buttons.total": ("error", "components", "Buttons", "A template has 10 buttons at most."),
    "buttons.required_fields": ("error", "components", "Buttons",
                                "A quick reply button has text. A URL button has text and url. "
                                "A phone number button has text and phone_number."),
    "buttons.text_length": ("error", "components", "Buttons",
                            "A button label has 40 characters at most."),
    "buttons.url_count": ("error", "components", "URL buttons", "A template has two URL buttons at most."),
    "buttons.url_length": ("error", "components", "URL buttons",
                           "A button URL has 2000 characters at most."),
    "buttons.url_variable": ("error", "components", "URL buttons",
                             "A button URL supports one variable, at the end of the URL, with an example."),
    "buttons.phone_count": ("error", "components", "Phone number buttons",
                            "A template has one phone number button at most."),
    "buttons.copy_code_count": ("error", "components", "Copy code buttons",
                                "A template has one copy code button at most."),
    "buttons.copy_code_example": ("error", "components", "Copy code buttons",
                                  "A copy code example has 20 characters at most."),
    "buttons.grouping": ("error", "components", "Quick reply buttons",
                         "Quick reply buttons are in one group, before or after the other buttons."),
    "buttons.desktop": ("warning", "components", "Buttons",
                        "WhatsApp desktop clients cannot show a template with four or more buttons, "
                        "or with a quick reply button and a button of another type."),
    "header.gif": ("warning", "components", "Media header",
                   "GIF headers are only available for Marketing Messages API for WhatsApp."),
    "param.single_brace": ("warning", "review", "Parameter formatting",
                           "The correct parameter format uses double curly braces."),
    "param.adjacent": ("warning", "d360_templates", "Template Rejection",
                       "360dialog advises against two parameters next to each other."),
}

CATEGORIES = ("AUTHENTICATION", "MARKETING", "UTILITY")
PARAMETER_FORMATS = ("named", "positional")
HEADER_FORMATS = ("TEXT", "IMAGE", "VIDEO", "GIF", "DOCUMENT", "LOCATION")
MEDIA_FORMATS = ("IMAGE", "VIDEO", "GIF", "DOCUMENT")

# Copied from the table on SOURCES["languages"].
LANGUAGE_CODES = frozenset("""
af sq ar ar_EG ar_AE ar_LB ar_MA ar_QA az be_BY bn bn_IN bg ca zh_CN zh_HK zh_TW hr cs da prs_AF nl
nl_BE en en_GB en_US en_AE en_AU en_CA en_GH en_IE en_IN en_JM en_MY en_NZ en_QA en_SG en_UG en_ZA
et fil fi fr fr_BE fr_CA fr_CH fr_CI fr_MA ka de de_AT de_CH el gu ha he hi hu id ga it ja kn kk
rw_RW ko ky_KG lo lv lt mk ms ml mr nb ps_AF fa pl pt_BR pt_PT pa ro ru sr si_LK sk sl es es_AR
es_CL es_CO es_CR es_DO es_EC es_HN es_MX es_PA es_PE es_ES es_UY sw sv ta te th tr uk ur uz vi zu
""".split())

NAME_MAX = 512
BODY_MAX = 1024
HEADER_TEXT_MAX = 60
FOOTER_MAX = 60
BUTTONS_MAX = 10
BUTTON_TEXT_MAX = 40
URL_BUTTONS_MAX = 2
URL_MAX = 2000
COPY_CODE_EXAMPLE_MAX = 20

_PARAM = re.compile(r"\{\{([^{}]*)\}\}")
_SINGLE_BRACE = re.compile(r"(?<!\{)\{([A-Za-z0-9_]+)\}(?!\})")
_NAME = re.compile(r"[a-z0-9_]+")


def rule_catalog():
    """Return every rule with its severity and source, for documentation."""
    return [
        {
            "rule": rule_id,
            "severity": severity,
            "summary": summary,
            "source": SOURCES[source],
            "section": section,
        }
        for rule_id, (severity, source, section, summary) in RULES.items()
    ]


class _Report:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.notes = []

    def add(self, rule_id, path, message):
        severity, source, section, _ = RULES[rule_id]
        finding = {
            "rule": rule_id,
            "path": path,
            "message": message,
            "source": SOURCES[source],
            "section": section,
        }
        (self.errors if severity == "error" else self.warnings).append(finding)

    def note(self, text):
        if text not in self.notes:
            self.notes.append(text)


def _upper(value):
    return value.upper() if isinstance(value, str) else None


def _kind(content):
    """Classify the text inside {{ }}: 'positional', 'named' or None."""
    if content.isascii() and content.isdigit():
        return "positional"
    if _NAME.fullmatch(content):
        return "named"
    return None


def _check_params(report, text, path, declared_format):
    """Check the parameters in one text. Return the distinct parameters in order."""
    contents = _PARAM.findall(text)
    remainder = _PARAM.sub("", text)
    if "{{" in remainder or "}}" in remainder:
        report.add("param.braces", path, "The text has mismatched curly braces.")
    for match in _SINGLE_BRACE.finditer(remainder):
        report.add(
            "param.single_brace", path,
            "'{%s}' has single curly braces. A parameter needs double curly braces." % match.group(1),
        )

    distinct = []
    for content in contents:
        kind = _kind(content)
        if kind is None:
            report.add(
                "param.charset", path,
                "Parameter '{{%s}}' is not valid. Use a number, or lowercase characters and underscores."
                % content,
            )
            continue
        if kind != declared_format:
            report.add(
                "param.format_mismatch", path,
                "Parameter '{{%s}}' is %s, but parameter_format is %s." % (content, kind, declared_format),
            )
            continue
        if content not in distinct:
            distinct.append(content)

    if declared_format == "positional" and distinct:
        numbers = [int(content) for content in distinct]
        if sorted(numbers) != list(range(1, len(numbers) + 1)):
            report.add(
                "param.positional_sequence", path,
                "Positional parameters must be {{1}} to {{%d}} with no gaps. Found: %s."
                % (len(numbers), ", ".join("{{%s}}" % content for content in distinct)),
            )
        elif numbers != sorted(numbers):
            report.add(
                "param.positional_sequence", path,
                "Positional parameters must appear in order. Found: %s."
                % ", ".join("{{%s}}" % content for content in distinct),
            )

    if re.search(r"\}\}\s*\{\{", text):
        report.add("param.adjacent", path, "Two parameters are next to each other.")
    return distinct


def _flatten(value):
    if not isinstance(value, list):
        return []
    flat = []
    for item in value:
        if isinstance(item, list):
            flat.extend(item)
        else:
            flat.append(item)
    return flat


def _check_examples(report, component, path, params, declared_format, positional_key, named_key):
    if not params:
        return
    example = component.get("example")
    example = example if isinstance(example, dict) else {}
    if declared_format == "positional":
        values = _flatten(example.get(positional_key))
        if len(values) != len(params):
            report.add(
                "param.examples", path + ".example." + positional_key,
                "The text has %d parameter(s), but the payload has %d example value(s)."
                % (len(params), len(values)),
            )
        return
    entries = example.get(named_key)
    entries = entries if isinstance(entries, list) else []
    named = {
        entry.get("param_name")
        for entry in entries
        if isinstance(entry, dict) and isinstance(entry.get("example"), str) and entry.get("example")
    }
    missing = [name for name in params if name not in named]
    if missing:
        report.add(
            "param.examples", path + ".example." + named_key,
            "No example value for: %s." % ", ".join(missing),
        )


def _check_header(report, component, path, declared_format):
    header_format = _upper(component.get("format"))
    if header_format not in HEADER_FORMATS:
        report.add(
            "header.format", path + ".format",
            "Header format %r is not valid. Use one of: %s."
            % (component.get("format"), ", ".join(HEADER_FORMATS)),
        )
        return
    if header_format == "TEXT":
        text = component.get("text")
        if not isinstance(text, str) or not text:
            report.add("header.format", path + ".text", "A text header needs a text string.")
            return
        if len(text) > HEADER_TEXT_MAX:
            report.add(
                "header.text_length", path + ".text",
                "The header text has %d characters. The maximum is %d." % (len(text), HEADER_TEXT_MAX),
            )
        params = _check_params(report, text, path + ".text", declared_format)
        if len(_PARAM.findall(text)) > 1:
            report.add("header.text_params", path + ".text", "The header text has more than one parameter.")
        _check_examples(report, component, path, params, declared_format,
                        "header_text", "header_text_named_params")
    elif header_format == "LOCATION":
        pass  # allowed for UTILITY and MARKETING, which are the only categories that reach here
    else:
        example = component.get("example")
        handles = example.get("header_handle") if isinstance(example, dict) else None
        if not (isinstance(handles, list) and handles and all(isinstance(h, str) and h for h in handles)):
            report.add(
                "header.media_example", path + ".example.header_handle",
                "A %s header needs an uploaded asset handle in example.header_handle." % header_format,
            )
        if header_format == "GIF":
            report.add("header.gif", path + ".format",
                       "GIF headers are only available for Marketing Messages API for WhatsApp.")


def _check_footer(report, component, path):
    text = component.get("text")
    if not isinstance(text, str) or not text:
        report.note("%s: the footer has no text string, so the footer checks did not run." % path)
        return
    if len(text) > FOOTER_MAX:
        report.add(
            "footer.length", path + ".text",
            "The footer text has %d characters. The maximum is %d." % (len(text), FOOTER_MAX),
        )
    if "{{" in text or "}}" in text:
        report.add("footer.no_params", path + ".text", "The footer text has a variable.")


def _check_button_text(report, button, path, required=True):
    text = button.get("text")
    if not isinstance(text, str) or not text:
        if required:
            report.add("buttons.required_fields", path + ".text", "The button has no text.")
        return
    if len(text) > BUTTON_TEXT_MAX:
        report.add(
            "buttons.text_length", path + ".text",
            "The button label has %d characters. The maximum is %d." % (len(text), BUTTON_TEXT_MAX),
        )


def _check_buttons(report, component, path):
    buttons = component.get("buttons")
    if not isinstance(buttons, list) or not buttons:
        report.add("buttons.required_fields", path + ".buttons", "The buttons component has no buttons array.")
        return 0
    types = []
    for index, button in enumerate(buttons):
        button_path = "%s.buttons[%d]" % (path, index)
        if not isinstance(button, dict):
            report.add("buttons.required_fields", button_path, "A button must be an object.")
            types.append(None)
            continue
        button_type = _upper(button.get("type"))
        types.append(button_type)
        if button_type == "QUICK_REPLY":
            _check_button_text(report, button, button_path)
        elif button_type == "URL":
            _check_button_text(report, button, button_path)
            url = button.get("url")
            if not isinstance(url, str) or not url:
                report.add("buttons.required_fields", button_path + ".url", "The URL button has no url.")
                continue
            if len(url) > URL_MAX:
                report.add(
                    "buttons.url_length", button_path + ".url",
                    "The URL has %d characters. The maximum is %d." % (len(url), URL_MAX),
                )
            variables = _PARAM.findall(url)
            if len(variables) > 1:
                report.add("buttons.url_variable", button_path + ".url", "The URL has more than one variable.")
            elif len(variables) == 1:
                if not _PARAM.search(url).end() == len(url):
                    report.add("buttons.url_variable", button_path + ".url",
                               "The variable must be at the end of the URL.")
                example = button.get("example")
                if not (isinstance(example, list) and example and isinstance(example[0], str) and example[0]):
                    report.add("buttons.url_variable", button_path + ".example",
                               "A URL with a variable needs an example value.")
        elif button_type == "PHONE_NUMBER":
            _check_button_text(report, button, button_path)
            phone = button.get("phone_number")
            if not isinstance(phone, str) or not phone:
                report.add("buttons.required_fields", button_path + ".phone_number",
                           "The phone number button has no phone_number.")
        elif button_type == "COPY_CODE":
            example = button.get("example")
            if isinstance(example, str) and len(example) > COPY_CODE_EXAMPLE_MAX:
                report.add(
                    "buttons.copy_code_example", button_path + ".example",
                    "The copy code example has %d characters. The maximum is %d."
                    % (len(example), COPY_CODE_EXAMPLE_MAX),
                )
        else:
            report.note("%s: no checks exist for button type %r. It counts toward the button total."
                        % (button_path, button.get("type")))

    if len(buttons) > BUTTONS_MAX:
        report.add("buttons.total", path + ".buttons",
                   "The template has %d buttons. The maximum is %d." % (len(buttons), BUTTONS_MAX))
    if types.count("URL") > URL_BUTTONS_MAX:
        report.add("buttons.url_count", path + ".buttons",
                   "The template has %d URL buttons. The maximum is %d." % (types.count("URL"), URL_BUTTONS_MAX))
    if types.count("PHONE_NUMBER") > 1:
        report.add("buttons.phone_count", path + ".buttons",
                   "The template has %d phone number buttons. The maximum is 1." % types.count("PHONE_NUMBER"))
    if types.count("COPY_CODE") > 1:
        report.add("buttons.copy_code_count", path + ".buttons",
                   "The template has %d copy code buttons. The maximum is 1." % types.count("COPY_CODE"))

    quick = [button_type == "QUICK_REPLY" for button_type in types]
    if any(quick) and not all(quick):
        # Quick replies must be one unbroken run at the start or at the end.
        changes = sum(1 for a, b in zip(quick, quick[1:]) if a != b)
        if changes > 1:
            report.add("buttons.grouping", path + ".buttons",
                       "Quick reply buttons are mixed with other buttons. Put them in one group.")
    if len(buttons) >= 4 or (any(quick) and not all(quick)):
        report.add("buttons.desktop", path + ".buttons",
                   "WhatsApp desktop clients cannot show this template. Users see a prompt to use a phone.")
    return len(buttons)


def validate_template(template):
    """Check a template creation payload. Return a JSON-serializable report."""
    report = _Report()
    stats = {"body_length": None, "body_parameters": [], "header_format": None, "buttons": 0}

    if not isinstance(template, dict):
        raise TypeError("template must be an object")

    name = template.get("name")
    if not isinstance(name, str) or not name:
        report.add("name.required", "name", "The template has no name.")
    else:
        if not _NAME.fullmatch(name):
            report.add("name.charset", "name",
                       "Name %r must have lowercase alphanumeric characters and underscores only." % name[:80])
        if len(name) > NAME_MAX:
            report.add("name.length", "name",
                       "The name has %d characters. The maximum is %d." % (len(name), NAME_MAX))

    category = _upper(template.get("category"))
    if category not in CATEGORIES:
        report.add("category.valid", "category",
                   "Category %r is not valid. Use one of: %s." % (template.get("category"), ", ".join(CATEGORIES)))

    language = template.get("language")
    if language not in LANGUAGE_CODES:
        report.add("language.supported", "language",
                   "Language %r is not in Meta's supported languages table. Codes are case-sensitive, "
                   "for example en_US." % (language,))

    declared_format = template.get("parameter_format", "positional")
    if isinstance(declared_format, str) and declared_format.lower() in PARAMETER_FORMATS:
        declared_format = declared_format.lower()
    else:
        report.add("parameter_format.valid", "parameter_format",
                   "parameter_format %r is not valid. Use named or positional." % (declared_format,))
        declared_format = "positional"

    components = template.get("components")
    if category == "AUTHENTICATION":
        for index, component in enumerate(components if isinstance(components, list) else []):
            if (isinstance(component, dict) and _upper(component.get("type")) == "HEADER"
                    and _upper(component.get("format")) == "LOCATION"):
                report.add("header.location_category", "components[%d].format" % index,
                           "A location header cannot be used in a template with category AUTHENTICATION.")
        report.note(
            "Authentication templates use Meta's preset text and one-time password buttons. "
            "This tool checked the name, language and category only. See " + SOURCES["authentication"]
        )
        return _result(report, stats, component_checks=False)

    if not isinstance(components, list):
        components = []
    by_type = {}
    for index, component in enumerate(components):
        if not isinstance(component, dict):
            report.note("components[%d] is not an object and was ignored." % index)
            continue
        by_type.setdefault(_upper(component.get("type")), []).append((index, component))

    bodies = by_type.get("BODY", [])
    if len(bodies) != 1:
        report.add("components.body_required", "components",
                   "The template has %d body components. It must have exactly one." % len(bodies))
    for index, body in bodies[:1]:
        path = "components[%d]" % index
        text = body.get("text")
        if not isinstance(text, str) or not text.strip():
            report.add("components.body_required", path + ".text", "The body has no text.")
            continue
        stats["body_length"] = len(text)
        if len(text) > BODY_MAX:
            report.add("body.length", path + ".text",
                       "The body text has %d characters. The maximum is %d." % (len(text), BODY_MAX))
        params = _check_params(report, text, path + ".text", declared_format)
        stats["body_parameters"] = ["{{%s}}" % param for param in params]
        if re.match(r"\s*\{\{[^{}]*\}\}", text) or re.search(r"\{\{[^{}]*\}\}\s*$", text):
            report.add("param.dangling", path + ".text", "The body text starts or ends with a parameter.")
        _check_examples(report, body, path, params, declared_format, "body_text", "body_text_named_params")

    headers = by_type.get("HEADER", [])
    if len(headers) > 1:
        report.add("header.single", "components",
                   "The template has %d header components. The maximum is 1." % len(headers))
    for index, header in headers[:1]:
        stats["header_format"] = _upper(header.get("format"))
        _check_header(report, header, "components[%d]" % index, declared_format)

    footers = by_type.get("FOOTER", [])
    if len(footers) > 1:
        report.add("footer.single", "components",
                   "The template has %d footer components. The maximum is 1." % len(footers))
    for index, footer in footers[:1]:
        _check_footer(report, footer, "components[%d]" % index)

    button_components = by_type.get("BUTTONS", [])
    if len(button_components) > 1:
        report.add("buttons.single_component", "components",
                   "The template has %d buttons components. Put all buttons in one." % len(button_components))
    for index, buttons in button_components[:1]:
        stats["buttons"] = _check_buttons(report, buttons, "components[%d]" % index)

    for component_type, items in by_type.items():
        if component_type not in ("BODY", "HEADER", "FOOTER", "BUTTONS"):
            for index, component in items:
                report.note("components[%d]: no checks exist for component type %r."
                            % (index, component.get("type")))

    return _result(report, stats, component_checks=True)


def _result(report, stats, component_checks):
    return {
        "valid": not report.errors,
        "errors": report.errors,
        "warnings": report.warnings,
        "notes": report.notes,
        "stats": stats,
        "checked": {
            "rules": len(RULES),
            "component_checks": component_checks,
            "sources_checked_on": SOURCES_CHECKED_ON,
        },
        "disclaimer": (
            "These are format and limit checks from Meta's public documentation. "
            "Meta also reviews content and policy, so a valid result does not guarantee approval."
        ),
    }
