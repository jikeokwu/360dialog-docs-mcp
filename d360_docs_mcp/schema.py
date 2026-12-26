"""A small JSON Schema checker.

It supports only the keywords that this server's tool schemas use: type,
properties, required, additionalProperties (boolean), items, enum, minimum,
maximum, minLength and maxLength. The server checks tool arguments with it,
and the tests check tool results against each tool's outputSchema.
"""

_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
    "null": type(None),
}


def _is_type(value, name):
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, _TYPES[name])


def validate(value, schema, path="arguments"):
    """Return a list of problems. An empty list means the value conforms."""
    problems = []
    expected = schema.get("type")
    if expected is not None:
        names = expected if isinstance(expected, list) else [expected]
        if not any(_is_type(value, name) for name in names):
            return ["%s must be of type %s" % (path, " or ".join(names))]

    if "enum" in schema and value not in schema["enum"]:
        problems.append("%s must be one of: %s" % (path, ", ".join(map(repr, schema["enum"]))))

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            problems.append("%s must have at least %d character(s)" % (path, schema["minLength"]))
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            problems.append("%s must have at most %d characters" % (path, schema["maxLength"]))

    if _is_type(value, "number"):
        if "minimum" in schema and value < schema["minimum"]:
            problems.append("%s must be %s or more" % (path, schema["minimum"]))
        if "maximum" in schema and value > schema["maximum"]:
            problems.append("%s must be %s or less" % (path, schema["maximum"]))

    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                problems.append("%s is missing required property '%s'" % (path, name))
        for name, item in value.items():
            if name in properties:
                problems.extend(validate(item, properties[name], "%s.%s" % (path, name)))
            elif schema.get("additionalProperties") is False:
                problems.append("%s has unknown property '%s'" % (path, name))

    if isinstance(value, list) and "items" in schema:
        for index, item in enumerate(value):
            problems.extend(validate(item, schema["items"], "%s[%d]" % (path, index)))

    return problems
