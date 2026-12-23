"""A value held to a JSON Schema, by the keywords the memory's own schemas
use: type, enum, properties, required, additionalProperties set to false,
items, minItems, maxItems, uniqueItems, minLength, maxLength, minimum and
maximum. What a schema cannot say, the function that takes the value checks.

A string that no UTF-8 can hold, one with half of a surrogate pair, is a
fault whatever its schema says, since nothing could store it or send it."""

from typing import Any

_TYPES = {"object": (dict, "an object"), "array": (list, "a list"),
          "string": (str, "a string"), "integer": (int, "a whole number"),
          "boolean": (bool, "true or false"), "null": (type(None), "null")}


def fault(value: Any, schema: dict[str, Any], name: str = "") -> str | None:
    """The first thing about value that schema refuses, as a sentence that
    names where it is, or None. name is what the value is called, and a
    whole that has none is an object, whose fields are called by theirs."""
    called = name or "This"
    type_ = schema.get("type")
    if type_ is not None:
        kinds = [type_] if isinstance(type_, str) else type_
        if not any(_is(value, kind) for kind in kinds):
            return f"{called} is {' or '.join(_TYPES[k][1] for k in kinds)}."
    if "enum" in schema and value not in schema["enum"]:
        return f"{called} is one of: {', '.join(map(str, schema['enum']))}."
    if isinstance(value, str):
        return _string(value, schema, called)
    if isinstance(value, int) and not isinstance(value, bool):
        if value < schema.get("minimum", value):
            return f"{called} is at least {schema['minimum']}."
        if value > schema.get("maximum", value):
            return f"{called} is at most {schema['maximum']}."
    if isinstance(value, list):
        return _list(value, schema, name, called)
    if isinstance(value, dict):
        return _object(value, schema, name)
    return None


def _is(value: Any, kind: str) -> bool:
    if isinstance(value, bool):
        return kind == "boolean"
    return isinstance(value, _TYPES[kind][0])


def _string(value: str, schema: dict[str, Any], called: str) -> str | None:
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return f"{called} holds half of a surrogate pair, which is no text."
    least, most = schema.get("minLength", 0), schema.get("maxLength")
    if len(value) < least or (most is not None and len(value) > most):
        return f"{called} is {_between(least, most, 'character')} long."
    return None


def _list(value: list, schema: dict[str, Any], name: str,
          called: str) -> str | None:
    least, most = schema.get("minItems", 0), schema.get("maxItems")
    if len(value) < least or (most is not None and len(value) > most):
        return f"{called} holds {_between(least, most, 'item')}."
    if schema.get("uniqueItems") and any(
            each in value[:place] for place, each in enumerate(value)):
        return f"{called} holds each item once."
    for place, each in enumerate(value):
        found = fault(each, schema.get("items", {}), f"{name}[{place}]")
        if found:
            return found
    return None


def _object(value: dict, schema: dict[str, Any], name: str) -> str | None:
    known = schema.get("properties", {})
    inside = f"{name}." if name else ""
    for each in schema.get("required", ()):
        if each not in value:
            return f"{inside}{each} is missing."
    if schema.get("additionalProperties") is False and \
            not value.keys() <= known.keys():
        takes = ", ".join(known) or "nothing"
        return (f"{name} takes {takes}, and no other field." if name else
                f"There is an argument that is not known. The arguments "
                f"are: {takes}.")
    for each, held in value.items():
        found = fault(held, known.get(each, {}), f"{inside}{each}")
        if found:
            return found
    return None


def _between(least: int, most: int | None, unit: str) -> str:
    def many(count: int) -> str:
        return f"{count:,} {unit}{'' if count == 1 else 's'}"
    if most is None:
        return f"at least {many(least)}"
    return f"{least:,} to {many(most)}" if least else f"at most {many(most)}"
