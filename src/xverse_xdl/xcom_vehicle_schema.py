"""Stdlib interpreter for the JSON Schema keyword subset used by the vehicle profile (026, T021).

The X-COM vehicle Profile schema (``xdl/profiles/xcom-vehicle-v0.1.schema.json``) is written in
Draft 2020-12 and is also validated by the repository's ``jsonschema``-based XDL validator. This
module interprets exactly the keyword subset that schema uses so that the compiler can validate a
payload with the standard library only and report every violation with a JSON pointer.

Integers are strict: a JSON number with a fractional representation (``1.0``) is not an integer
here, which is stricter than Draft 2020-12 and therefore fails closed.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from typing import Any

__all__ = ["SUPPORTED_KEYWORDS", "ANNOTATION_KEYWORDS", "schema_errors", "unsupported_keywords"]

SUPPORTED_KEYWORDS = frozenset({
    "$ref", "type", "const", "enum", "minimum", "maximum", "minLength", "maxLength", "pattern",
    "minItems", "maxItems", "uniqueItems", "items", "required", "properties",
    "additionalProperties", "allOf", "anyOf", "oneOf", "not", "if", "then", "else", "$defs",
})
ANNOTATION_KEYWORDS = frozenset({"$schema", "$id", "title", "description", "$comment", "default"})


def _escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def _is_type(value: Any, name: str) -> bool:
    if name == "object":
        return isinstance(value, Mapping)
    if name == "array":
        return isinstance(value, (list, tuple))
    if name == "string":
        return isinstance(value, str)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "null":
        return value is None
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        return isinstance(value, float) and math.isfinite(value)
    raise ValueError(f"unsupported schema type {name!r}")


def _json_equal(left: Any, right: Any) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    return left == right


def _resolve(root: Mapping[str, Any], reference: str) -> Any:
    if not reference.startswith("#/"):
        raise ValueError(f"only local $ref is supported: {reference!r}")
    node: Any = root
    for token in reference[2:].split("/"):
        node = node[token.replace("~1", "/").replace("~0", "~")]
    return node


def schema_errors(schema: Any, value: Any, *, root: Mapping[str, Any] | None = None,
                  pointer: str = "") -> list[tuple[str, str]]:
    """Return ``(json_pointer, message)`` for every violation, in deterministic order."""

    errors: list[tuple[str, str]] = []
    _check(schema, value, root if root is not None else schema, pointer, errors)
    return sorted(set(errors))


def _check(schema: Any, value: Any, root: Mapping[str, Any], pointer: str,
           out: list[tuple[str, str]]) -> None:
    if schema is True:
        return
    if schema is False:
        out.append((pointer or "/", "member is not permitted for this form"))
        return
    if "$ref" in schema:
        _check(_resolve(root, schema["$ref"]), value, root, pointer, out)
    where = pointer or "/"
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is_type(value, name) for name in names):
            out.append((where, f"expected {' or '.join(names)}"))
            return
    if "const" in schema and not _json_equal(value, schema["const"]):
        out.append((where, f"must equal {json.dumps(schema['const'])}"))
    if "enum" in schema and not any(_json_equal(value, item) for item in schema["enum"]):
        out.append((where, f"must be one of {json.dumps(schema['enum'])}"))
    if _is_type(value, "number"):
        if "minimum" in schema and value < schema["minimum"]:
            out.append((where, f"must be >= {schema['minimum']}"))
        if "maximum" in schema and value > schema["maximum"]:
            out.append((where, f"must be <= {schema['maximum']}"))
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            out.append((where, f"length must be >= {schema['minLength']}"))
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            out.append((where, f"length must be <= {schema['maxLength']}"))
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            out.append((where, f"does not match pattern {schema['pattern']}"))
    if isinstance(value, (list, tuple)):
        if "minItems" in schema and len(value) < schema["minItems"]:
            out.append((where, f"must contain at least {schema['minItems']} item(s)"))
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            out.append((where, f"must contain at most {schema['maxItems']} item(s)"))
        if schema.get("uniqueItems"):
            seen: set[str] = set()
            for item in value:
                key = json.dumps(item, sort_keys=True)
                if key in seen:
                    out.append((where, "items must be unique"))
                    break
                seen.add(key)
        if "items" in schema:
            for index, item in enumerate(value):
                _check(schema["items"], item, root, f"{pointer}/{index}", out)
    if isinstance(value, Mapping):
        for name in schema.get("required", ()):
            if name not in value:
                out.append((where, f"missing required member {name!r}"))
        properties = schema.get("properties", {})
        for name, child in value.items():
            child_pointer = f"{pointer}/{_escape(str(name))}"
            if name in properties:
                _check(properties[name], child, root, child_pointer, out)
            elif "additionalProperties" in schema:
                additional = schema["additionalProperties"]
                if additional is False:
                    out.append((child_pointer, "unknown member"))
                else:
                    _check(additional, child, root, child_pointer, out)
    for child in schema.get("allOf", ()):
        _check(child, value, root, pointer, out)
    if "anyOf" in schema:
        if not any(_matches(child, value, root, pointer) for child in schema["anyOf"]):
            out.append((where, "does not match any permitted form"))
    if "oneOf" in schema:
        count = sum(1 for child in schema["oneOf"] if _matches(child, value, root, pointer))
        if count != 1:
            out.append((where, f"must match exactly one permitted form (matched {count})"))
    if "not" in schema and _matches(schema["not"], value, root, pointer):
        out.append((where, "matches a forbidden form"))
    if "if" in schema:
        branch = "then" if _matches(schema["if"], value, root, pointer) else "else"
        if branch in schema:
            _check(schema[branch], value, root, pointer, out)


def _matches(schema: Any, value: Any, root: Mapping[str, Any], pointer: str) -> bool:
    probe: list[tuple[str, str]] = []
    _check(schema, value, root, pointer, probe)
    return not probe


def unsupported_keywords(schema: Any, path: str = "#") -> list[str]:
    """List schema locations that use a keyword this interpreter does not implement."""

    found: list[str] = []
    if isinstance(schema, bool):
        return found
    if not isinstance(schema, Mapping):
        return [path]
    for key, child in schema.items():
        location = f"{path}/{key}"
        if key in ANNOTATION_KEYWORDS:
            continue
        if key not in SUPPORTED_KEYWORDS:
            found.append(location)
            continue
        if key in ("properties", "$defs"):
            for name, sub in child.items():
                found.extend(unsupported_keywords(sub, f"{location}/{name}"))
        elif key in ("allOf", "anyOf", "oneOf"):
            for index, sub in enumerate(child):
                found.extend(unsupported_keywords(sub, f"{location}/{index}"))
        elif key in ("items", "not", "if", "then", "else", "additionalProperties"):
            found.extend(unsupported_keywords(child, location))
    return found
