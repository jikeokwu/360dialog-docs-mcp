# 360dialog docs MCP server

An MCP server that lets an AI agent search 360dialog's public documentation and check a WhatsApp message template before the agent submits it.

This project is unofficial. I am not affiliated with 360dialog or Meta.

The server has three tools:

- `search_docs` searches an offline index of [docs.360dialog.com](https://docs.360dialog.com/docs). It returns titles, URLs and short excerpts.
- `get_doc` returns one indexed section by its id or URL.
- `validate_template` checks a template against the format rules and limits in Meta's public documentation. Each finding has the source URL of its rule.

The server is one Python process on stdio. It uses the Python standard library only: no SDK, no packages and no API key. It makes no network requests. I wrote the protocol layer from the [MCP specification](https://modelcontextprotocol.io/specification/2026-07-28).

Built with Claude Code.

## Run it

You need Python 3.9 or later. I ran the tests on Python 3.9.6 and 3.15.2.

Run a scripted session against the server:

```bash
python3 scripts/demo_client.py
```

Run the tests:

```bash
python3 -m unittest
```

Start the server by hand. It reads one JSON-RPC message for each line of stdin:

```bash
python3 server.py
```

## Add it to an MCP client

Claude Code:

```bash
claude mcp add 360dialog-docs -- python3 /absolute/path/to/360dialog-docs-mcp/server.py
```

Other clients: copy the entry in [mcp.example.json](mcp.example.json) into the client's MCP configuration, and set the path.

The server needs no secret. [.env.example](.env.example) lists its two optional settings.

## Tools

| Tool | Arguments | Result |
| --- | --- | --- |
| `search_docs` | `query` (required), `limit` (1 to 10, default 5) | The best sections: id, page title, heading, URL, excerpt, score and matched terms |
| `get_doc` | `id` or `url` (exactly one) | One section, or the section list of a page, with the link to the full text |
| `validate_template` | `template` (the template creation payload) | `valid`, `errors`, `warnings`, `notes` and `stats`. Each finding has `rule`, `path`, `message` and `source` |

All three tools are read-only. Each tool has an `inputSchema` and an `outputSchema`. The tests check each result against its `outputSchema`.

Bad arguments give a tool result with `isError: true` and a message that the model can act on. An unknown tool gives a JSON-RPC error.

## Template rules

`validate_template` has 38 rules. I read each rule on Meta's public documentation on 2026-12-26. One warning, `param.adjacent`, comes from 360dialog's documentation. A rule that I could not find in the documentation is not in the code.

The input is the payload of Meta's template creation request: `name`, `language`, `category`, `parameter_format` and `components`. The tests include the three example requests from Meta's "Template components" page, and all three pass.

| Rule | Level | What it checks | Source |
| --- | --- | --- | --- |
| `name.required` | error | Every template must have a name. | [overview], "Names" |
| `name.charset` | error | A name has lowercase alphanumeric characters and underscores only. | [overview], "Names" |
| `name.length` | error | A name has 512 characters at most. | [overview], "Names" |
| `category.valid` | error | The category is authentication, marketing or utility. | [overview], "Categories" |
| `language.supported` | error | The language is a code from Meta's supported languages table. | [languages], "Supported Languages" |
| `parameter_format.valid` | error | The parameter format is named or positional. The default is positional. | [overview], "Parameter formats" |
| `components.body_required` | error | A template has exactly one body component with text. | [components], "Body" |
| `body.length` | error | The body text has 1024 characters at most. | [components], "Body" |
| `param.braces` | error | A parameter has matched double curly braces, for example {{1}}. | [review], "Parameter formatting" |
| `param.charset` | error | A parameter is a number, or lowercase characters and underscores. Special characters such as #, $ or % are not allowed. | [overview], "Named parameters" |
| `param.format_mismatch` | error | All parameters use the declared format, named or positional. | [overview], "Parameter formats" |
| `param.positional_sequence` | error | Positional parameters start at {{1}} and are sequential. | [overview], "Positional parameters" |
| `param.dangling` | error | The body text cannot start or end with a parameter. | [review], "Parameter formatting" |
| `param.examples` | error | The payload includes an example value for each parameter. | [overview], "Parameter formats" |
| `header.single` | error | A template has one header at most. | [custom_marketing], "Supported components" |
| `header.format` | error | The header format is TEXT, IMAGE, VIDEO, GIF, DOCUMENT or LOCATION. | [components], "Text header, Media header, Location header" |
| `header.text_length` | error | The header text has 60 characters at most. | [components], "Text header" |
| `header.text_params` | error | The header text supports one parameter. | [components], "Text header" |
| `header.location_category` | error | A location header is for UTILITY or MARKETING templates only. | [components], "Location header" |
| `header.media_example` | error | A media header includes an example asset handle (example.header_handle). | [components], "Media header" |
| `footer.single` | error | A template has one footer at most. | [components], "Footer" |
| `footer.length` | error | The footer text has 60 characters at most. | [components], "Footer" |
| `footer.no_params` | error | A footer does not support variables. | [components], "Footer" |
| `buttons.single_component` | error | All buttons are in one buttons component. | [components], "Buttons" |
| `buttons.total` | error | A template has 10 buttons at most. | [components], "Buttons" |
| `buttons.required_fields` | error | A quick reply button has text. A URL button has text and url. A phone number button has text and phone_number. | [components], "Buttons" |
| `buttons.text_length` | error | A button label has 40 characters at most. | [components], "Buttons" |
| `buttons.url_count` | error | A template has two URL buttons at most. | [components], "URL buttons" |
| `buttons.url_length` | error | A button URL has 2000 characters at most. | [components], "URL buttons" |
| `buttons.url_variable` | error | A button URL supports one variable, at the end of the URL, with an example. | [components], "URL buttons" |
| `buttons.phone_count` | error | A template has one phone number button at most. | [components], "Phone number buttons" |
| `buttons.copy_code_count` | error | A template has one copy code button at most. | [components], "Copy code buttons" |
| `buttons.copy_code_example` | error | A copy code example has 20 characters at most. | [components], "Copy code buttons" |
| `buttons.grouping` | error | Quick reply buttons are in one group, before or after the other buttons. | [components], "Quick reply buttons" |
| `buttons.desktop` | warning | WhatsApp desktop clients cannot show a template with four or more buttons, or with a quick reply button and a button of another type. | [components], "Buttons" |
| `header.gif` | warning | GIF headers are only available for Marketing Messages API for WhatsApp. | [components], "Media header" |
| `param.single_brace` | warning | The correct parameter format uses double curly braces. | [review], "Parameter formatting" |
| `param.adjacent` | warning | 360dialog advises against two parameters next to each other. | [d360_templates], "Template Rejection" |

[overview]: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/overview
[components]: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/components
[languages]: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/supported-languages
[review]: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-review
[authentication]: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/authentication-templates/authentication-templates
[custom_marketing]: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/marketing-templates/custom-marketing-templates
[d360_templates]: https://docs.360dialog.com/docs/resources/templates

The validator does not check these things:

- Content and policy. Meta reviews each template, so a valid result does not guarantee approval.
- The rule "too many variable parameters relative to the message length". Meta's page gives no number for it.
- A duplicate of a template that the account already has.
- Authentication templates, beyond the name, language and category. They use Meta's preset text.
- Carousel, limited-time offer, catalog and flow components. The result has a note for each component that has no checks.
- Phone number validity and whether a URL works.

The validator counts characters as Unicode code points. Meta does not say how it counts an emoji.

## Protocol

The current MCP revision, 2026-07-28, has no `initialize` handshake. Each request carries the protocol version and the client capabilities in `params._meta`, and `server/discover` reports what the server supports. Earlier revisions open with `initialize`.

This server supports both, which the specification calls "dual-era":

| Client opens with | Server behavior |
| --- | --- |
| A request that has `_meta["io.modelcontextprotocol/protocolVersion"]` set to `2026-07-28` | Stateless. Methods: `server/discover`, `tools/list`, `tools/call`. Each result has `resultType`, and `server/discover` and `tools/list` have `ttlMs` and `cacheScope` |
| `initialize` with `2025-11-25`, `2025-06-18`, `2025-03-26` or `2024-11-05` | Handshake for this process. Methods: `ping`, `tools/list`, `tools/call`. Tool fields that a revision does not define are left out |
| `initialize` with a version that the server does not know | The server answers with `2025-11-25`, and the client decides |

Errors:

| Code | When |
| --- | --- |
| `-32700` | The line is not JSON |
| `-32600` | The message is not a JSON-RPC 2.0 request, or the id is not a string or an integer |
| `-32601` | The method does not exist in the protocol version of the request |
| `-32602` | Required `_meta` fields are missing, the tool is unknown, or the params have the wrong type |
| `-32603` | A defect in the server. The detail goes to stderr, not to the client |
| `-32022` | The protocol version in `_meta` is not supported. The error data lists the supported versions |

The server does not implement `subscriptions/listen`, resources, prompts or the HTTP transport. The tool list never changes, so the server declares no `listChanged` capability.

Claude Code 2.1.358 used protocol 2026-07-28 with this server. The server log of that run is in [examples/claude-cli-run.md](examples/claude-cli-run.md).

## Scripted client run

This is the output of `python3 scripts/demo_client.py` on 2026-12-26. The file is [examples/demo-client-output.txt](examples/demo-client-output.txt). Add `--raw` to see each JSON-RPC message.

```text
== Part 1: initialize handshake, protocol 2025-11-25 ==
initialize
    protocolVersion: 2025-11-25
    serverInfo: 360dialog-docs-mcp 0.1.0
    capabilities: {"tools": {}}
tools/list
    search_docs: required ["query"]
    get_doc: required []
    validate_template: required ["template"]
tools/call search_docs {"query": "template rejection parameters", "limit": 3}
    132 match(es) in 369 sections of 45 pages, index built 2026-12-26
    - [13.015] Templates > Template Rejection
      https://docs.360dialog.com/docs/resources/templates#template-rejection
    - [6.895] Templates > Appeal Template Rejections
      https://docs.360dialog.com/docs/hub/template-management-ui#appeal-template-rejections
    - [6.88] Template Analytics > Template Analytics Parameters
      https://docs.360dialog.com/docs/resources/templates/template-analytics#template-analytics-parameters-1
tools/call get_doc {"id": "resources/templates#template-rejection"}
    heading: Template Rejection
    url: https://docs.360dialog.com/docs/resources/templates#template-rejection
    excerpt: Submissions are commonly rejected for the following reasons, so make sure you avoid these mistakes. Parameter Formatting. Avoid starting or ending a template with parameters. Avoid having 2 parameters next to each…
    keywords: identifiers, length, threatening, variable, content, sensitive, contains, duplicate
tools/call validate_template (a draft with mistakes, name 'Order-Ready')
    valid: false, 6 error(s), 0 warning(s)
    - name.charset at name: Name 'Order-Ready' must have lowercase alphanumeric characters and underscores only.
      source: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/overview (Names)
    - language.supported at language: Language 'en-US' is not in Meta's supported languages table. Codes are case-sensitive, for example en_US.
      source: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/supported-languages (Supported Languages)
    - param.positional_sequence at components[1].text: Positional parameters must appear in order. Found: {{1}}, {{3}}, {{2}}.
      source: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/overview (Positional parameters)
    - param.dangling at components[1].text: The body text starts or ends with a parameter.
      source: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-review (Parameter formatting)
    - param.examples at components[1].example.body_text: The text has 3 parameter(s), but the payload has 0 example value(s).
      source: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/overview (Parameter formats)
    - header.text_length at components[0].text: The header text has 62 characters. The maximum is 60.
      source: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/components (Text header)
tools/call get_doc {} (bad input)
    isError: true, text: Invalid arguments for tool get_doc: give exactly one of id or url
server exit code after stdin closes: 0

== Part 2: no handshake, protocol 2026-07-28 ==
server/discover
    supportedVersions: 2026-07-28, 2025-11-25, 2025-06-18, 2025-03-26, 2024-11-05
    resultType: complete, ttlMs: 3600000, cacheScope: public
tools/call validate_template (the corrected draft, name 'order_ready')
    resultType: complete
    valid: true, 0 error(s), 0 warning(s)
tools/list with protocol version 1900-01-01
    error -32022: Unsupported protocol version
    supported: 2026-07-28, 2025-11-25, 2025-06-18, 2025-03-26, 2024-11-05
tools/call send_message (no such tool)
    error -32602: Unknown tool: send_message
server exit code after stdin closes: 0
```

## Claude Code run

I gave the local `claude` CLI this server and a broken draft. This is the prompt:

```text
A colleague wrote this WhatsApp template draft for a small bakery. Check it with the validate_template tool, fix every error the tool reports, and check it again until it is valid. Keep the meaning of the message.

{
  "name": "Cake-Ready",
  "language": "en-GB",
  "category": "UTILITY",
  "components": [
    {"type": "HEADER", "format": "TEXT", "text": "Good news from Sweet Crumbs Bakery: your cake order is ready today"},
    {"type": "BODY", "text": "{{1}}, your cake order {{3}} is ready. We close at {{2}}"},
    {"type": "FOOTER", "text": "Thank you, {{1}}"}
  ]
}

Reply with a short list of what was wrong, with the source URL for each rule, and the final template JSON.
```

Claude called `validate_template` two times. The first result had seven errors: `name.charset`, `language.supported`, `param.positional_sequence`, `param.dangling`, `param.examples`, `header.text_length`, `footer.no_params`. The second result was `"valid": true`.

This is the reply, with no edits:

> The draft had 7 errors. I fixed them all, and the second check returned valid with no errors or warnings.
>
> **What was wrong**
>
> 1. **Name:** `Cake-Ready` had capital letters and a hyphen. Only lowercase letters, numbers, and underscores are allowed. It is now `cake_ready`. [Source][overview]
> 2. **Language:** `en-GB` is not a supported code. It is now `en_GB`. [Source][languages]
> 3. **Header length:** The text had 66 characters, and the maximum is 60. I cut "order", so it now has exactly 60. [Source][components]
> 4. **Variable order:** The body used `{{1}}`, `{{3}}`, `{{2}}`. They now run in order. [Source][overview]
> 5. **Variable at the start or end:** The body started and ended with a variable. I added "Hello" at the start and "today." at the end. [Source][review]
> 6. **Missing examples:** The body had 3 variables but no example values. I added placeholder samples. [Source][overview]
> 7. **Footer variable:** A footer cannot contain a variable. It now says "Thank you", and the name stays in the body. [Source][components]
>
> [overview]: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/overview
> [languages]: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/supported-languages
> [components]: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/components
> [review]: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-review
>
> **Final template**
>
> ```json
> {
>   "name": "cake_ready",
>   "language": "en_GB",
>   "category": "UTILITY",
>   "components": [
>     {
>       "type": "HEADER",
>       "format": "TEXT",
>       "text": "Good news from Sweet Crumbs Bakery: your cake is ready today"
>     },
>     {
>       "type": "BODY",
>       "text": "Hello {{1}}, your cake order {{2}} is ready. We close at {{3}} today.",
>       "example": {
>         "body_text": [["Anna", "1042", "18:00"]]
>       }
>     },
>     {
>       "type": "FOOTER",
>       "text": "Thank you"
>     }
>   ]
> }
> ```
>
> **Before you use it**
>
> - **The variable numbers changed.** `{{2}}` is now the order and `{{3}}` is the closing time. If your colleague's sending code uses the old numbers, swap those two values.
> - **I assumed `{{3}}` was an order number.** If it is something else, such as a cake name, change the example `1042`.
> - **Meta can still reject the template.** The tool checks format only, and Meta also reviews content and policy.

The full record of this run and of a second run, with each tool call and each tool result, is in [examples/claude-cli-run.md](examples/claude-cli-run.md).

## The docs index

[data/docs_index.json](data/docs_index.json) holds 45 pages and 369 sections of docs.360dialog.com, read on 2026-12-26. Each entry has the URL, the heading, an excerpt of 220 characters at most, a few keywords, and the numbers in the section, such as error codes. The index does not hold the page text. `get_doc` gives the link to the full text.

[data/pages.txt](data/pages.txt) lists the pages. I chose the pages about channels, templates, messaging and the API reference. The full site has more pages.

Rebuild the index:

```bash
python3 scripts/build_index.py
```

The script reads robots.txt first, fetches the Markdown version of each page, and waits 1.5 seconds between requests.

## Limits

- Unofficial. Not affiliated with 360dialog or Meta. Read the linked page before you rely on an excerpt.
- 360dialog has its own [hosted MCP server](https://docs.360dialog.com/docs/get-started/mcp) to manage an account, and its docs site has an MCP endpoint from GitBook. This project is neither of them. It works offline and it adds the template checks.
- The index is a snapshot from 2026-12-26 of 45 pages. It goes out of date when the docs change.
- The search is a keyword search. It has no embeddings and it does not understand synonyms.
- The template rules are a snapshot of Meta's documentation from 2026-12-26.
- The server does not call the 360dialog API or the Meta API. It cannot create a template or send a message.

## Layout

```text
server.py                       starts the server on stdio
d360_docs_mcp/protocol.py       JSON-RPC and MCP, both eras
d360_docs_mcp/tools.py          tool definitions and handlers
d360_docs_mcp/template_rules.py template checks, with the source of each rule
d360_docs_mcp/docs_index.py     index loader and keyword search
d360_docs_mcp/indexer.py        Markdown page to index entries
d360_docs_mcp/schema.py         small JSON Schema checker for tool arguments
scripts/build_index.py          fetches the pages and writes the index
scripts/demo_client.py          scripted client
scripts/print_rules.py          prints the rule table in this file
data/                           the index and the page list
examples/                       recorded output of the client and of Claude Code
tests/                          unit tests
```

## License

MIT. See [LICENSE](LICENSE).
