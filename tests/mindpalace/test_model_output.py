"""A model's output read as JSON, alone or inside one code fence, with
what a database could not keep refused; a usage checked and added up; and
the prompt of the attempt that follows a refusal."""

import json
import sys
import time

import pytest

from mindpalace.logic.checking import Reason, rule
from mindpalace.logic.output import (
    DEPTH,
    added_usage,
    checked_usage,
    parsed,
    with_reasons,
)

YORK = {"name": "York"}

shallow_json = pytest.mark.xfail(
    sys.version_info < (3, 12), strict=True, reason="Python 3.11's json "
    "raises RecursionError a little short of 1,000 levels, the depth Mind "
    "Palace takes: an output nested that deep is neither taken nor refused")


def refusal(text):
    """The one reason an output is refused."""
    value, reasons = parsed(text)
    assert value is None and len(reasons) == 1
    assert isinstance(reasons[0], Reason)
    return reasons[0]


# What is taken.

@pytest.mark.parametrize("text", [
    '{"name": "York"}',
    '\n  {"name": "York"}  \n',
    '```json\n{"name": "York"}\n```',
    '```\n{"name": "York"}\n```',
    '  ```JSON\r\n{\r\n  "name": "York"\r\n}\r\n```\n',
    '````json\n{"name": "York"}\n````',
    '~~~json\n{"name": "York"}\n~~~',
    '```json\n{"name": "York"}\n   ```',
    '```json\n{"name": "York"}\n`````',
    '~~~ json `with` ~~~ marks\n{"name": "York"}\n~~~',
], ids=["bare", "spaced", "fenced", "no info string", "crlf",
        "four backticks", "tildes", "indented close", "longer close",
        "tildes with marks in the info string"])
def test_an_output_is_json_alone_or_inside_one_fence(text):
    assert parsed(text) == (YORK, [])


@pytest.mark.parametrize("text, value", [
    ("null", None), ("[]", []), ('"York"', "York"), ("-0", 0),
    ("2.5", 2.5), ("1.7976931348623157e308", 1.7976931348623157e308),
    ("1" + "0" * 300, 10 ** 300), ("1e-400", 0.0),
    ('"\\ud83d\\ude00"', "\U0001F600"),
], ids=["null", "array", "string", "negative zero", "fraction",
        "the largest double", "a whole number within a double's range",
        "a number too small to tell from nought", "an escaped pair"])
def test_any_json_value_is_taken_and_null_is_told_apart_by_no_reason(
        text, value):
    assert parsed(text) == (value, [])


def test_brackets_inside_a_string_are_not_nesting():
    text = json.dumps({"text": "[{" * DEPTH + '\\"[' * DEPTH})
    assert parsed(text) == (json.loads(text), [])


@shallow_json
def test_an_output_nested_exactly_as_deep_as_the_limit_is_taken():
    deepest = "[" * DEPTH + "]" * DEPTH
    value, reasons = parsed(deepest)
    assert reasons == [] and value == json.loads(deepest)


# What is refused.

@pytest.mark.parametrize("text", [
    '```json\n{"name": "York"}\n```\nAnything else?',
    '```json\n{"name": "York"}\n```\n```json\n{"name": "Hull"}\n```',
    '```json\n{"name": "York"}',
    '```json\n{"name": "York"}\n~~~',
    '````json\n{"name": "York"}\n```',
    '```json {"name": "York"} ```',
    '``` json`\n{"name": "York"}\n```',
    '```json\n```\n{"name": "York"}\n```',
], ids=["words after", "two fences", "unclosed", "closed by tildes",
        "closed short", "on one line", "a backtick in the info string",
        "a fence inside"])
def test_a_fence_with_anything_outside_it_is_refused(text):
    assert "nothing outside it" in refusal(text)


@pytest.mark.parametrize("text", [
    'Here it is: {"name": "York"}',
    'Here it is:\n```json\n{"name": "York"}\n```',
    "",
    "```\n```",
    '{"name": "York"',
    '{"name": "York"} {"name": "Hull"}',
], ids=["words before", "words before a fence", "empty", "an empty fence",
        "cut off", "two values"])
def test_what_is_not_json_is_refused_saying_what_to_give(text):
    reason = refusal(text)
    assert reason.startswith("the output is not valid JSON: ")
    assert reason.endswith("with nothing outside it")


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_nan_and_infinity_are_refused(constant):
    reason = refusal('{"weight": %s}' % constant)
    assert reason == (f"the output holds {constant}, which is not JSON; "
                      "give a number")


def test_a_key_given_twice_is_refused_and_its_rule_leaves_the_key_out():
    reason = refusal('{"places": [{"name": "Wexford", "Wexford": 1, '
                     '"Wexford": 2}]}')
    assert reason == ('an object in the output holds the key "Wexford" '
                      'twice; give each key once')
    assert rule(reason) == ("an object in the output holds the key … "
                            "twice; give each key once")


def test_a_long_key_given_twice_is_quoted_cut_after_50_characters():
    key = "Wexford " * 1_000
    reason = refusal('{"%s": 1, "%s": 2}' % (key, key))
    assert reason == ('an object in the output holds the key "'
                      + key[:50] + '…" twice; give each key once')
    assert rule(reason) == ("an object in the output holds the key … "
                            "twice; give each key once")


def test_a_key_given_twice_holding_a_lone_surrogate_is_shown_escaped():
    reason = refusal('{"\\ud83d": 1, "\\ud83d": 2}')
    assert '"\\ud83d"' in reason
    reason.encode("utf-8")


@pytest.mark.parametrize("text", [
    "[" * (DEPTH + 1) + "]" * (DEPTH + 1),
    '{"x": %s}' % ("[" * DEPTH + "]" * DEPTH),
    "[" * (DEPTH + 1),
], ids=["arrays", "an object around arrays", "never closed"])
def test_nesting_deeper_than_the_limit_is_refused(text):
    assert refusal(text) == ("the output is nested more than 1,000 deep; "
                             "nest it less deeply")


def test_nesting_a_million_deep_is_refused_without_being_read():
    started = time.monotonic()
    reason = refusal("[" * 10 ** 6 + "]" * 10 ** 6)
    assert "nested more than 1,000 deep" in reason
    assert time.monotonic() - started < 5


@pytest.mark.parametrize("text", [
    '{"x": "half of \\ud83d"}',
    '{"x": ["\\ude00 then"]}',
    '{"\\udc00": 1}',
    '{"x": "half of \ud83d"}',
    '"\\ude00\\ud83d"',
], ids=["escaped high half", "escaped low half", "in a key", "raw",
        "a pair the wrong way round"])
def test_a_string_holding_a_lone_surrogate_is_refused(text):
    reason = refusal(text)
    assert reason == ("a string in the output holds half of a surrogate "
                      "pair, which is not text; give each character whole")


@pytest.mark.parametrize("text, number", [
    ('{"x": 1e400}', "1e400"),
    ('{"x": [-1E999]}', "-1E999"),
    ('{"x": %s}' % ("9" * 400), "9" * 50 + "…"),
    ('[-%s]' % ("1" * 5000), "-" + "1" * 49 + "…"),
    ("1.7976931348623159e308", "1.7976931348623159e308"),
], ids=["large", "large and negative", "a whole number, cut when quoted",
        "a whole number of five thousand digits", "just past the largest"])
def test_a_number_beyond_a_doubles_range_is_refused(text, number):
    reason = refusal(text)
    assert reason == (f"the output holds the number {number}, which is "
                      "beyond the range of a double; give a smaller one")
    assert rule(reason) == ("the output holds the number …, which is "
                            "beyond the range of a double; give a smaller "
                            "one")


# Usage.

def test_no_usage_is_none():
    assert checked_usage(None) is None


@pytest.mark.parametrize("usage", [[1], "tokens", 5])
def test_a_usage_that_is_not_a_dict_is_a_type_error(usage):
    with pytest.raises(TypeError):
        checked_usage(usage)


@pytest.mark.parametrize("usage", [
    {"cost": float("nan")}, {"cost": float("inf")}, {"models": {"a", "b"}},
    {("a", 1): 2},
], ids=["nan", "infinity", "a set", "a tuple as a key"])
def test_a_usage_that_json_cannot_write_is_a_value_error(usage):
    with pytest.raises(ValueError):
        checked_usage(usage)


def test_a_usage_nested_too_deeply_to_write_is_a_value_error():
    usage = {}
    for _ in range(100_000):
        usage = {"a": usage}
    with pytest.raises(ValueError):
        checked_usage(usage)


@pytest.mark.parametrize("usage", [
    {"model": "model-\ud83d"},
    {"\udc00": 1},
    {"cache": [{"model": "\ud83d then"}]},
    {"cost": 10 ** 400},
    {"cache": {"read": -(10 ** 309)}},
], ids=["in a value", "in a key", "deep in a list", "a whole number",
        "a negative whole number, deep"])
def test_a_usage_holding_a_lone_surrogate_or_a_number_past_a_double_is_a_value_error(
        usage):
    with pytest.raises(ValueError):
        checked_usage(usage)


@pytest.mark.parametrize("total, more", [
    ({"cost": 1e308}, {"cost": 1e308}),
    ({"cache": {"read": -1.5e308}}, {"cache": {"read": -1.5e308}}),
    ({"tokens": 10 ** 308}, {"tokens": 9 * 10 ** 308}),
    ({"tokens": 10 ** 308}, {"tokens": 1.7e308}),
], ids=["fractions", "negative, deep", "whole numbers", "mixed"])
def test_usages_whose_sum_passes_a_doubles_range_are_a_value_error(
        total, more):
    with pytest.raises(ValueError, match="beyond the range of a double"):
        added_usage(total, more)


def test_usages_whose_sum_is_within_a_doubles_range_are_added():
    assert added_usage({"cost": 8e307, "tokens": 8 * 10 ** 307},
                       {"cost": 8e307, "tokens": 8 * 10 ** 307}) == {
        "cost": 1.6e308, "tokens": 16 * 10 ** 307}


@pytest.mark.parametrize("usage", [
    {1: 10, "1": 20},
    {"cache": {True: 1, "true": 2}},
    {None: 1, "null": 2},
], ids=["a number and its text", "true, deep", "none"])
def test_a_usage_whose_keys_are_one_once_written_as_json_is_a_value_error(
        usage):
    with pytest.raises(ValueError, match="twice"):
        checked_usage(usage)


def nested_usage(depth):
    """A usage of objects nested depth deep, the outermost counted as one,
    with one count at the bottom."""
    usage = {"tokens": 1}
    for _ in range(depth - 1):
        usage = {"a": usage}
    return usage


@shallow_json
def test_a_usage_nested_deeper_than_the_limit_is_a_value_error():
    with pytest.raises(ValueError, match="nested more than 1,000 deep"):
        checked_usage(nested_usage(DEPTH + 1))


@shallow_json
def test_a_usage_nested_as_deep_as_the_limit_is_checked_and_added():
    checked = checked_usage(nested_usage(DEPTH))
    total = added_usage(checked, checked)
    for _ in range(DEPTH - 1):
        total = total["a"]
    assert total == {"tokens": 2}


def test_a_usage_is_given_back_as_json_reads_it():
    usage = {"input_tokens": 5, 7: [1, (2, 3)], "cache": {"read": 1}}
    checked = checked_usage(usage)
    assert checked == {"input_tokens": 5, "7": [1, [2, 3]],
                       "cache": {"read": 1}}
    checked["cache"]["read"] = 9
    assert usage["cache"] == {"read": 1}


@pytest.mark.parametrize("total, more, added", [
    ({}, {"a": 1}, {"a": 1}),
    ({"a": 1}, {"a": 2.5}, {"a": 3.5}),
    ({"a": 1}, {"b": 2}, {"a": 1, "b": 2}),
    ({"a": True}, {"a": True}, {"a": True}),
    ({"a": 1}, {"a": True}, {"a": True}),
    ({"a": 1}, {"a": "x"}, {"a": "x"}),
    ({"a": {"b": 1}}, {"a": 2}, {"a": 2}),
    ({"a": 2}, {"a": {"b": 1}}, {"a": {"b": 1}}),
    ({"a": [1]}, {"a": [2]}, {"a": [2]}),
    ({"a": 1}, {"a": None}, {"a": None}),
    ({"a": {"b": {"c": 1}}}, {"a": {"b": {"c": 2, "d": 3}}},
     {"a": {"b": {"c": 3, "d": 3}}}),
], ids=["into nothing", "numbers summed", "a new key", "true is no number",
        "a number then true", "a name", "an object then a number",
        "a number then an object", "lists", "null", "objects added"])
def test_usages_sum_numbers_add_objects_and_take_the_later_of_the_rest(
        total, more, added):
    assert added_usage(total, more) == added


def test_usages_add_up_across_attempts_as_a_task_keeps_them():
    total = None
    for usage in ({"input_tokens": 1200, "output_tokens": 40,
                   "model": "model-a", "cache": {"read": 1000,
                                                 "written": 200},
                   "cost": 0.25},
                  None,
                  {"input_tokens": 1300, "output_tokens": 35,
                   "model": "model-b", "cache": {"read": 1100},
                   "cost": 0.5, "tier": "standard"}):
        total = added_usage(total, usage)
    assert total == {"input_tokens": 2500, "output_tokens": 75,
                     "model": "model-b",
                     "cache": {"read": 2100, "written": 200},
                     "cost": 0.75, "tier": "standard"}


def test_no_usage_adds_nothing_and_two_nones_are_none():
    assert added_usage(None, None) is None
    assert added_usage({"a": 1}, None) == {"a": 1}
    assert added_usage(None, {"a": 1}) == {"a": 1}


def test_adding_usages_changes_neither():
    total, more = {"a": 1, "b": {"c": 1}}, {"a": 2, "b": {"c": 2}}
    added_usage(total, more)
    assert (total, more) == ({"a": 1, "b": {"c": 1}}, {"a": 2, "b": {"c": 2}})


# The next attempt's prompt.

def test_the_next_prompt_is_the_kinds_own_then_the_reasons_then_the_request():
    reasons = [Reason("name must be a string"),
               "the output is not valid JSON: Expecting value: line 1 "
               "column 1 (char 0); give one JSON value"]
    assert with_reasons("Name a city.", reasons) == (
        "Name a city.\n"
        "\n"
        "The previous output was refused, for these reasons:\n"
        "- name must be a string\n"
        "- the output is not valid JSON: Expecting value: line 1 column 1 "
        "(char 0); give one JSON value\n"
        "Return the whole output again, corrected.")


def test_the_next_prompt_shows_the_values_a_reason_quotes():
    reason = refusal('{"Wexford": 1, "Wexford": 2}')
    prompt = with_reasons("Name a city.", [reason])
    assert '- an object in the output holds the key "Wexford" twice' in prompt


def test_a_next_prompt_with_no_reason_is_a_value_error():
    with pytest.raises(ValueError):
        with_reasons("Name a city.", [])
