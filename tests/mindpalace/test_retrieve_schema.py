"""Carried. The tool's own words: the schema of retrieve's arguments, which
the host gives the model, takes what retrieve takes."""

import json

import jsonschema
import pytest

from mindpalace import RETRIEVE_SCHEMA


def test_the_tools_arguments_are_retrieves_keys_and_before():
    jsonschema.Draft202012Validator.check_schema(RETRIEVE_SCHEMA)
    assert RETRIEVE_SCHEMA["type"] == "object"
    assert set(RETRIEVE_SCHEMA["properties"]) == {
        "entity", "date", "words", "of", "before"}
    assert RETRIEVE_SCHEMA["additionalProperties"] is False
    # Plain JSON, as a provider is given it.
    assert json.loads(json.dumps(RETRIEVE_SCHEMA)) == RETRIEVE_SCHEMA


@pytest.mark.parametrize("arguments, valid", [
    ({"entity": "Marta"}, True), ({"date": "2026-12"}, True),
    ({"words": "stomach ache"}, True), ({"of": "week:20261207"}, True),
    ({"entity": "Marta", "before": "event:12"}, True),
    ({"date": "December"}, False), ({"of": "event 12"}, False),
    ({"entity": "Marta", "limit": 5}, False), ({"words": ""}, False),
])
def test_the_tools_schema_takes_what_retrieve_takes(arguments, valid):
    errors = list(jsonschema.Draft202012Validator(
        RETRIEVE_SCHEMA).iter_errors(arguments))
    assert (not errors) == valid
