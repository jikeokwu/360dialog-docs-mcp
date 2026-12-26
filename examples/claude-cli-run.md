# Claude Code runs

These are two runs of the local `claude` CLI with this server loaded. I ran them on 2026-12-26.
Nothing is edited. The JSON is the JSON that the CLI recorded, printed with indentation.

- Claude Code version: 2.1.358
- Model: claude-opus-5-6
- MCP server status at start: `connected`
- Tools that the session listed: `mcp__360dialog-docs__get_doc`, `mcp__360dialog-docs__search_docs`, `mcp__360dialog-docs__validate_template`

The command, with the folder paths shortened:

```bash
claude -p "$(cat prompt.txt)" \
  --mcp-config mcp.json --strict-mcp-config --tools "" \
  --allowedTools mcp__360dialog-docs__search_docs mcp__360dialog-docs__get_doc mcp__360dialog-docs__validate_template \
  --output-format stream-json --verbose --max-turns 12
```

`mcp.json` is `mcp.example.json` with the real path, and with `D360_DOCS_MCP_LOG=1` so the server logs to stderr.
The server log of run 1 shows that Claude Code used protocol 2026-07-28, with no `initialize` request:

```text
[360dialog-docs-mcp] server/discover (protocol 2026-07-28, per-request metadata)
[360dialog-docs-mcp] tools/list (protocol 2026-07-28, per-request metadata)
[360dialog-docs-mcp] tools/call (protocol 2026-07-28, per-request metadata)
[360dialog-docs-mcp] tools/call validate_template
[360dialog-docs-mcp] tools/call (protocol 2026-07-28, per-request metadata)
[360dialog-docs-mcp] tools/call validate_template
```

## Run 1: fix a draft

Prompt:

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

Tool call 1: `mcp__360dialog-docs__validate_template`

```json
{
  "template": {
    "name": "Cake-Ready",
    "language": "en-GB",
    "category": "UTILITY",
    "components": [
      {
        "type": "HEADER",
        "format": "TEXT",
        "text": "Good news from Sweet Crumbs Bakery: your cake order is ready today"
      },
      {
        "type": "BODY",
        "text": "{{1}}, your cake order {{3}} is ready. We close at {{2}}"
      },
      {
        "type": "FOOTER",
        "text": "Thank you, {{1}}"
      }
    ]
  }
}
```

Tool result 1:

```json
{
  "valid": false,
  "errors": [
    {
      "rule": "name.charset",
      "path": "name",
      "message": "Name 'Cake-Ready' must have lowercase alphanumeric characters and underscores only.",
      "source": "https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/overview",
      "section": "Names"
    },
    {
      "rule": "language.supported",
      "path": "language",
      "message": "Language 'en-GB' is not in Meta's supported languages table. Codes are case-sensitive, for example en_US.",
      "source": "https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/supported-languages",
      "section": "Supported Languages"
    },
    {
      "rule": "param.positional_sequence",
      "path": "components[1].text",
      "message": "Positional parameters must appear in order. Found: {{1}}, {{3}}, {{2}}.",
      "source": "https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/overview",
      "section": "Positional parameters"
    },
    {
      "rule": "param.dangling",
      "path": "components[1].text",
      "message": "The body text starts or ends with a parameter.",
      "source": "https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-review",
      "section": "Parameter formatting"
    },
    {
      "rule": "param.examples",
      "path": "components[1].example.body_text",
      "message": "The text has 3 parameter(s), but the payload has 0 example value(s).",
      "source": "https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/overview",
      "section": "Parameter formats"
    },
    {
      "rule": "header.text_length",
      "path": "components[0].text",
      "message": "The header text has 66 characters. The maximum is 60.",
      "source": "https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/components",
      "section": "Text header"
    },
    {
      "rule": "footer.no_params",
      "path": "components[2].text",
      "message": "The footer text has a variable.",
      "source": "https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/components",
      "section": "Footer"
    }
  ],
  "warnings": [],
  "notes": [],
  "stats": {
    "body_length": 56,
    "body_parameters": [
      "{{1}}",
      "{{3}}",
      "{{2}}"
    ],
    "header_format": "TEXT",
    "buttons": 0
  },
  "checked": {
    "rules": 38,
    "component_checks": true,
    "sources_checked_on": "2026-12-26"
  },
  "disclaimer": "These are format and limit checks from Meta's public documentation. Meta also reviews content and policy, so a valid result does not guarantee approval."
}
```

Tool call 2: `mcp__360dialog-docs__validate_template`

```json
{
  "template": {
    "name": "cake_ready",
    "language": "en_GB",
    "category": "UTILITY",
    "components": [
      {
        "type": "HEADER",
        "format": "TEXT",
        "text": "Good news from Sweet Crumbs Bakery: your cake is ready today"
      },
      {
        "type": "BODY",
        "text": "Hello {{1}}, your cake order {{2}} is ready. We close at {{3}} today.",
        "example": {
          "body_text": [
            [
              "Anna",
              "1042",
              "18:00"
            ]
          ]
        }
      },
      {
        "type": "FOOTER",
        "text": "Thank you"
      }
    ]
  }
}
```

Tool result 2:

```json
{
  "valid": true,
  "errors": [],
  "warnings": [],
  "notes": [],
  "stats": {
    "body_length": 69,
    "body_parameters": [
      "{{1}}",
      "{{2}}",
      "{{3}}"
    ],
    "header_format": "TEXT",
    "buttons": 0
  },
  "checked": {
    "rules": 38,
    "component_checks": true,
    "sources_checked_on": "2026-12-26"
  },
  "disclaimer": "These are format and limit checks from Meta's public documentation. Meta also reviews content and policy, so a valid result does not guarantee approval."
}
```

Reply:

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

Run result: `success`, 3 turns.

## Run 2: draft from a brief, then search the docs

Prompt:

```text
A small bakery wants a WhatsApp message template that tells a customer their cake order is ready for pickup. It has the customer's first name, the order number and the closing time as variables.

1. Draft the template as a Meta template creation payload.
2. Check it with the validate_template tool. If the tool reports errors, fix them and check again.
3. Use search_docs to find the 360dialog docs section that explains how to create a template through the API.

Reply with the final template JSON, the validation result, and the docs URL. Keep the reply short.
```

Tool call 1: `mcp__360dialog-docs__validate_template`

```json
{
  "template": {
    "name": "cake_order_ready_for_pickup",
    "language": "en_US",
    "category": "UTILITY",
    "parameter_format": "positional",
    "components": [
      {
        "type": "BODY",
        "text": "Hi {{1}}, your cake order {{2}} is ready for pickup. We are open until {{3}} today. Please bring your order number with you.",
        "example": {
          "body_text": [
            [
              "Maria",
              "10482",
              "6:00 PM"
            ]
          ]
        }
      }
    ]
  }
}
```

Tool result 1:

```json
{
  "valid": true,
  "errors": [],
  "warnings": [],
  "notes": [],
  "stats": {
    "body_length": 124,
    "body_parameters": [
      "{{1}}",
      "{{2}}",
      "{{3}}"
    ],
    "header_format": null,
    "buttons": 0
  },
  "checked": {
    "rules": 38,
    "component_checks": true,
    "sources_checked_on": "2026-12-26"
  },
  "disclaimer": "These are format and limit checks from Meta's public documentation. Meta also reviews content and policy, so a valid result does not guarantee approval."
}
```

Tool call 2: `mcp__360dialog-docs__search_docs`

```json
{
  "query": "create template API"
}
```

Tool result 2:

```json
{
  "query": "create template API",
  "total_matches": 189,
  "results": [
    {
      "id": "resources/templates#create-a-template",
      "title": "Templates",
      "heading": "Create a template",
      "url": "https://docs.360dialog.com/docs/resources/templates#create-a-template",
      "excerpt": "POST https://waba-v2.360dialog.io/v1/configs/templates Headers. Name Type Description D360-API-KEY string",
      "endpoint": "POST https://waba-v2.360dialog.io/v1/configs/templates",
      "score": 9.449,
      "matched_terms": [
        "create",
        "template",
        "api"
      ]
    },
    {
      "id": "resources/authentication-messages/copy-code-authentication-templates#template-creation",
      "title": "Copy Code Authentication Templates",
      "heading": "Template Creation",
      "url": "https://docs.360dialog.com/docs/resources/authentication-messages/copy-code-authentication-templates#template-creation",
      "excerpt": "You can use the WABA API to create copy code authentication templates. Alternatively, users can also create it using WhatsApp Manager. Use the create template endpoint and assemble the components in the request: The…",
      "keywords": [
        "string",
        "optional",
        "button",
        "characters",
        "minutes",
        "name",
        "language",
        "message"
      ],
      "endpoint": "POST [base-url]/v1/configs/templates",
      "score": 7.59,
      "matched_terms": [
        "create",
        "template",
        "api"
      ]
    },
    {
      "id": "messaging-api/api-reference/templates#create-message-template",
      "title": "Templates",
      "heading": "Create Message Template",
      "url": "https://docs.360dialog.com/docs/messaging-api/api-reference/templates#create-message-template",
      "excerpt": "Create a new message template. Templates must be approved before they can be used to send messages. Supports cloning from the Meta Template Library.",
      "endpoint": "POST /message_templates",
      "score": 6.993,
      "matched_terms": [
        "create",
        "template"
      ]
    },
    {
      "id": "messaging-api/api-reference/templates#create-template",
      "title": "Templates",
      "heading": "Create Template",
      "url": "https://docs.360dialog.com/docs/messaging-api/api-reference/templates#create-template",
      "excerpt": "Deprecated: use POST /message_templates instead.",
      "endpoint": "POST /v1/configs/templates",
      "score": 5.911,
      "matched_terms": [
        "create",
        "template"
      ]
    },
    {
      "id": "resources/templates#in-the-api",
      "title": "Templates",
      "heading": "In the API",
      "url": "https://docs.360dialog.com/docs/resources/templates#in-the-api",
      "excerpt": "There are multiple ways to submit a Template Message for approval and manage your approved templates. Use the Create new WABA template endpoint to submit new template for approval. You can also retrieve or delete…",
      "keywords": [
        "allows",
        "edit",
        "elements",
        "translations",
        "facebook",
        "unavailable",
        "call",
        "structure"
      ],
      "score": 5.554,
      "matched_terms": [
        "create",
        "template",
        "api"
      ]
    }
  ],
  "index": {
    "source": "https://docs.360dialog.com/docs",
    "built_at": "2026-12-26",
    "pages": 45,
    "sections": 369
  }
}
```

Reply:

> **Template JSON**
>
> ```json
> {
>   "name": "cake_order_ready_for_pickup",
>   "language": "en_US",
>   "category": "UTILITY",
>   "parameter_format": "positional",
>   "components": [
>     {
>       "type": "BODY",
>       "text": "Hi {{1}}, your cake order {{2}} is ready for pickup. We are open until {{3}} today. Please bring your order number with you.",
>       "example": {
>         "body_text": [["Maria", "10482", "6:00 PM"]]
>       }
>     }
>   ]
> }
> ```
>
> Variables: `{{1}}` is the first name, `{{2}}` is the order number, and `{{3}}` is the closing time.
>
> **Validation result:** Valid on the first check, with 0 errors and 0 warnings. The tool checks format only. Meta still reviews the content and the category.
>
> **Docs URL:** https://docs.360dialog.com/docs/messaging-api/api-reference/templates#create-message-template
>
> This section covers `POST /message_templates`. The [older guide](https://docs.360dialog.com/docs/resources/templates#create-a-template) uses `POST /v1/configs/templates`, which the API reference marks as deprecated.

Run result: `success`, 3 turns.
