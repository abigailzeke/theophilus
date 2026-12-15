"""The reasons an output is refused: named by path, the values they quote
marked so that a rule can leave them out, at most twenty of them; and the
checks the kinds share."""

import pytest

from mindpalace.logic.checking import (
    LIMIT,
    Reason,
    Reasons,
    a_list,
    is_id,
    is_text,
    marked,
    quoted,
    rule,
    same_keys,
    shown,
)


def test_a_reason_shows_the_values_it_quotes_and_its_rule_leaves_them_out():
    reason = Reason(f"episodes[2].sentence is {quoted('Ana moved to York.')}"
                    f", which is not one line; write it on one line")
    assert reason == ('episodes[2].sentence is "Ana moved to York.", which '
                      'is not one line; write it on one line')
    assert reason.rule == ("episodes[2].sentence is …, which is not one "
                           "line; write it on one line")
    assert rule(reason) == reason.rule


def test_a_reason_that_quotes_nothing_is_its_own_rule():
    reason = Reason("entities must be a JSON array of objects")
    assert reason.rule == reason == "entities must be a JSON array of objects"
    assert rule("a plain sentence") == "a plain sentence"


def test_the_rule_of_a_text_marked_in_several_places_leaves_each_out():
    text = f"{marked('a')} and {shown({'b': 1})} then {marked(3)}"
    assert rule(text) == "… and … then …"
    assert Reason(text) == 'a and {"b": 1} then 3'


def test_a_value_cannot_forge_or_break_a_mark():
    sly = "\ue001 escaped \ue000"
    reason = Reason(f"name is {marked(sly)}; give another")
    assert reason == "name is  escaped ; give another"
    assert reason.rule == "name is …; give another"
    assert "\ue000" not in reason + reason.rule
    assert "\ue001" not in reason + reason.rule


def test_a_quoted_text_is_one_line_and_cut_short():
    assert Reason(quoted("Ana\nmoved  to\tYork.")) == '"Ana moved to York."'
    long = Reason(quoted("word " * 30))
    assert long.startswith('"word word') and long.endswith('…"')
    assert len(long) <= 53
    assert Reason(quoted("abc", length=2)) == '"ab…"'


def test_a_json_value_is_shown_as_json():
    assert Reason(shown([1, "two", None])) == '[1, "two", null]'


def test_the_reasons_are_kept_in_the_order_found():
    reasons = Reasons()
    assert not reasons
    reasons.add("first")
    reasons.add(f"second, {marked('x')}")
    assert reasons
    assert reasons.as_list() == ["first", "second, x"]
    assert [found.rule for found in reasons.as_list()] == [
        "first", "second, …"]


def test_at_most_twenty_reasons_are_given_then_one_that_says_how_many_more():
    reasons = Reasons()
    for number in range(LIMIT):
        reasons.add(f"items[{number}] is wrong")
    assert len(reasons.as_list()) == LIMIT == 20
    for number in range(LIMIT, 33):
        reasons.add(f"items[{number}] is wrong")
    given = reasons.as_list()
    assert len(given) == 21
    assert given[:20] == [f"items[{number}] is wrong" for number in range(20)]
    assert given[20] == ("and 13 more reasons like these; correct the "
                         "whole output")
    assert given[20].rule == given[20]


def test_an_object_has_exactly_its_keys_with_a_reason_for_each_way_it_has_not():
    reasons = Reasons()
    assert same_keys({"a": 1, "b": 2}, "output", ("a", "b"), reasons)
    assert not reasons
    assert not same_keys({"a": 1, "c": 3, "d": 4}, "events[0]",
                         ("a", "b"), reasons)
    assert reasons.as_list() == [
        'events[0] is missing "b"',
        'events[0] has "c" and "d", which is not one of its keys, "a" and '
        '"b"; leave it out']
    assert reasons.as_list()[1].rule == (
        'events[0] has …, which is not one of its keys, "a" and "b"; leave '
        'it out')


def test_a_value_that_is_not_an_object_has_a_reason_naming_its_path():
    reasons = Reasons()
    assert not same_keys([1], "output", ("summary", "patterns"), reasons)
    assert reasons.as_list() == [
        'output must be a JSON object with the keys "summary" and '
        '"patterns"']


def test_a_list_is_checked_with_a_reason_naming_its_path():
    reasons = Reasons()
    assert a_list([], "episodes", reasons, "objects")
    assert not a_list({}, "episodes", reasons, "objects")
    assert reasons.as_list() == ["episodes must be a JSON array of objects"]


@pytest.mark.parametrize("value, expected", [
    (3, True), (0, True), (-1, True), (True, False), (3.0, False),
    ("3", False), (None, False)])
def test_an_id_is_an_integer_and_not_true_or_false(value, expected):
    assert is_id(value) is expected


@pytest.mark.parametrize("value, expected", [
    ("Ana", True), (" a ", True), ("", False), (" \n\t", False),
    (None, False), (3, False)])
def test_text_holds_more_than_white_space(value, expected):
    assert is_text(value) is expected
