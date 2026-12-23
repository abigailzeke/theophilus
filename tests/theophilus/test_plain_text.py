"""One line of plain text (theophilus.plain_text): what is one, and how any
text is made one. Every text is made up."""

import pytest

from theophilus.plain_text import LINE_LENGTH, is_line, one_line


@pytest.mark.parametrize("text, fits", [
    ("Ferry", True), ("x" * LINE_LENGTH, True), ("Café — 9 € 🛳️", True),
    ("<b>Ferry</b> [x](https://example.com)", True),
    ("", False), (" ", False), (" Ferry", False), ("Ferry ", False),
    ("x" * (LINE_LENGTH + 1), False), ("two\nlines", False),
    ("a\ttab", False), ("a\x00nul", False), ("a\u2028b", False),
    ("half \ud83d", False), ("a\x85b", False), (None, False), (3, False),
    # A joiner makes one emoji of three, and is plain.
    ("A family \U0001f468\u200d\U0001f469\u200d\U0001f467", True)])
def test_a_line_is_one_trimmed_line_of_at_most_200_characters(text, fits):
    assert LINE_LENGTH == 200
    assert is_line(text) is fits


@pytest.mark.parametrize("mark", [
    "\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u2066", "\u2067",
    "\u2068", "\u2069"], ids=ascii)
def test_a_mark_that_turns_the_direction_of_text_is_in_no_line(mark):
    # "plan" + mark + "gnp.md" would be drawn as a picture's name.
    assert is_line(f"plan{mark}gnp.md") is False
    assert one_line(f"plan{mark}gnp.md") == "plan gnp.md"


@pytest.mark.parametrize("text, line", [
    ("plan.md", "plan.md"), ("  two\nlines\t here ", "two lines here"),
    ("half \ud83d.md", "half .md"), ("a\u2029b", "a b"), ("\n", ""),
    ("x" * LINE_LENGTH, "x" * LINE_LENGTH),
    ("x" * (LINE_LENGTH + 1), "x" * (LINE_LENGTH - 1) + "…")])
def test_a_text_is_made_a_line(text, line):
    assert one_line(text) == line
    assert is_line(line) or not line


@pytest.mark.parametrize("text, keep, line", [
    ("x" * 300 + ".md", 3, "x" * 196 + "….md"),
    ("x" * 196 + "    " + "y" * 90 + ".md", 3, "x" * 196 + "….md"),
    ("x" * 300, 0, "x" * 199 + "…"), ("plan.md", 3, "plan.md")])
def test_what_is_cut_keeps_as_much_of_its_end_as_is_asked(text, keep, line):
    assert one_line(text, keep) == line and is_line(line)
