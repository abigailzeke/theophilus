"""An index line: not blank, on one line, and at most 200 characters once
its ends are trimmed, with one reason, named by its path, when it is
not."""

import pytest

from mindpalace.logic.checking import (
    INDEX_LINE_LENGTH,
    Reasons,
    index_line,
    rule,
)


def checked(value, path="entities[2].index_line"):
    reasons = Reasons()
    taken = index_line(value, path, reasons)
    assert taken is not bool(reasons)
    return reasons.as_list()


def test_the_limit_is_200_characters():
    assert INDEX_LINE_LENGTH == 200


@pytest.mark.parametrize("line", [
    "The deputy head of Westbury Library.",
    "x" * 200,
    "  " + "x" * 200 + " \t",
    "Une biblioth\u00e9caire \u00e0 Westbury, n\u00e9e \u00e0 Lyon.",
], ids=["a sentence", "exactly the limit", "the limit once trimmed",
        "accents"])
def test_a_line_of_at_most_200_characters_is_taken(line):
    assert checked(line) == []


def test_a_line_over_200_characters_is_refused_with_its_length():
    reasons = checked("x" * 201)
    assert reasons == ["entities[2].index_line is 201 characters long, and "
                       "may be at most 200; shorten it"]
    assert rule(reasons[0]) == reasons[0]


def test_the_length_counts_characters_and_not_bytes():
    assert checked("\u00e9" * 200) == []
    assert checked("\U0001F600" * 200) == []


@pytest.mark.parametrize("value", [
    "", "   ", "\t \u3000", "\u200b", " \u200d\ufe0f ", "\u0301\u2800",
    None, 5, ["x"],
], ids=["empty", "spaces", "other white space", "a zero-width space",
        "a joiner and a selector", "a lone mark and blank braille",
        "null", "a number", "a list"])
def test_a_blank_line_or_one_that_is_not_a_string_is_refused(value):
    assert checked(value, "index_line") == [
        "index_line must be one line saying who or what this is, a string "
        "that holds more than white space"]


@pytest.mark.parametrize("line", [
    "A librarian\nin Westbury.", "A librarian\r\nin Westbury.",
    "A librarian\u2028in Westbury.", "A librarian\x85in Westbury.",
    "A librarian in Westbury.\n",
], ids=["line feed", "crlf", "line separator", "next line",
        "a break at the end"])
def test_a_line_break_of_any_kind_is_refused(line):
    assert checked(line) == [
        "entities[2].index_line must be one line, with no line break"]


def test_a_long_line_with_a_break_gives_one_reason():
    assert checked("x" * 300 + "\n" + "x" * 300) == [
        "entities[2].index_line must be one line, with no line break"]
