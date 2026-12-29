"""The edits of a profile's part, each a passage that a model takes out of its
prompt: how one is made in what is stored, what stays as it was round it, and
why one cannot be made."""

import random

import pytest

from palace.core.passages import edited, out_of_form
from palace.core.quoting import quoted

PART = ("Mara lives in Oslo. She keeps bees. She has a cold.\n\n"
        "She rows on Sundays.\n\n"
        "She is writing a book. It is long.")


def _edit(find, replace, part="state"):
    return {"part": part, "find": find, "replace": replace, "because": []}


def _made(text, *edits):
    """The part with these edits made, each of which can be."""
    made = edited({"facts": "", "state": text},
                  [_edit(*each) for each in edits])
    assert made.wrong == {}
    assert made.parts["facts"] == ""
    return made.parts["state"]


def _why(text, *edits):
    """What is wrong with the edits that cannot be made, by their numbers."""
    return edited({"state": text}, [_edit(*each) for each in edits]).wrong


# What an edit changes.

def test_an_edit_changes_its_passage_and_nothing_else():
    assert _made(PART, ("bees", "geese")) == PART.replace("bees", "geese")
    assert _made(PART, ("It is long.", "It is long. It has a hare in it.")
                 ) == PART + " It has a hare in it."


@pytest.mark.parametrize("find, left", [
    ("Mara lives in Oslo.", "She keeps bees. She has a cold."),
    ("Mara lives in Oslo. ", "She keeps bees. She has a cold."),
    ("She keeps bees.", "Mara lives in Oslo. She has a cold."),
    (" She keeps bees.", "Mara lives in Oslo. She has a cold."),
    ("She keeps bees. ", "Mara lives in Oslo. She has a cold."),
    ("She has a cold.", "Mara lives in Oslo. She keeps bees."),
    (" in Oslo", "Mara lives. She keeps bees. She has a cold."),
    ("in Oslo", "Mara lives . She keeps bees. She has a cold.")])
def test_what_is_taken_out_leaves_no_blank_double(find, left):
    """At the beginning of a paragraph, in it and at its end. Every other
    character stays, though a full stop then stands by itself."""
    first, *rest = PART.split("\n\n")
    assert _made(PART, (find, "")) == "\n\n".join([left, *rest])
    assert _made(PART, (find, "  ")) == "\n\n".join([left, *rest])
    assert _made(first, (find, "")) == left


@pytest.mark.parametrize("which", [0, 1, 2])
def test_a_paragraph_that_is_emptied_goes_with_its_empty_line(which):
    paragraphs = PART.split("\n\n")
    left = "\n\n".join(paragraphs[:which] + paragraphs[which + 1:])
    assert _made(PART, (paragraphs[which], "")) == left
    # Sentence after sentence too.
    sentences = [f"{each.rstrip('.')}." for each in
                 paragraphs[which].split(". ")]
    assert _made(PART, *((each, "") for each in sentences)) == left


def test_the_only_paragraph_that_is_emptied_leaves_nothing():
    assert _made("Mara rows.", ("Mara rows.", "")) == ""


def test_a_paragraph_is_added_at_the_end():
    assert _made(PART, ("", "She swims.")) == f"{PART}\n\nShe swims."
    assert _made("", ("", "She swims.")) == "She swims."
    # Whatever blanks it is given with.
    assert _made(PART, ("", "\n\nShe swims.\n")) == f"{PART}\n\nShe swims."
    assert _made("", ("", "She swims."), ("", "She dives.")) == \
        "She swims.\n\nShe dives."


# The backslashes of a prompt.

MARKED = "[13] is her number, and <episodes> her word.\n\n# is her sign."


def test_a_passage_is_found_as_the_prompt_gave_it_and_no_backslash_is_kept():
    shown = quoted(MARKED)
    assert shown == ("\\[13] is her number, and <\\episodes> her word.\n\n"
                     "\\# is her sign.")
    for find, replace, stands in (
            ("\\[13] is her number", "\\[14] is her number",
             MARKED.replace("13", "14")),
            # With the backslash left out where the passage begins with it.
            ("[13] is her number", "[14] is her number",
             MARKED.replace("13", "14")),
            ("and <\\episodes> her word", "and <\\episodes> his word",
             MARKED.replace("her word", "his word")),
            ("her word", "her <\\episodes>",
             MARKED.replace("her word", "her <episodes>")),
            ("\\# is her sign.", "", MARKED.split("\n\n")[0]),
            ("# is her sign.", "", MARKED.split("\n\n")[0]),
            ("", "\\[event:5] is hers.", f"{MARKED}\n\n[event:5] is hers.")):
        assert _made(MARKED, (find, replace)) == stands, find


def test_what_stands_behind_an_edit_is_found_as_the_prompt_gave_it_still():
    """Though the edit put more, or less, than it found."""
    for put in ("a number of hers, and of her aunt's,", "it"):
        assert _made(MARKED, ("her number", put),
                     ("<\\episodes> her word", "<\\episodes> his word"),
                     ("\\# is her sign", "\\# is his sign")) == MARKED.replace(
            "her number", put).replace("her word", "his word").replace(
            "her sign", "his sign")


def test_a_backslash_that_is_no_prompts_stays():
    assert _made("He writes a\\b.", ("a\\b", "c\\d \\ e")) == \
        "He writes c\\d \\ e."


def test_a_passage_is_told_from_another_by_its_backslash():
    """Of two that are alike as they are stored, the first begins a line."""
    text = "[13] rows. She saw that [13] rows."
    assert _made(text, ("\\[13] rows", "[13] swims")) == \
        "[13] swims. She saw that [13] rows."
    assert list(_why(text, ("[13] rows", ""))) == [1]


def test_a_passage_that_lacks_a_backslash_in_its_midst_is_not_there():
    """It is not word for word what the prompt gave."""
    assert "does not stand" in _why(MARKED, ("and <episodes> her", "a"))[1]


PIECES = ["[13]", "<episodes>", "</joins>", "# ", "Mara", " rows", ". ", "\\",
          "(a part of this message is left out here)", "part 1 of 2 of a "
          "message that begins", "[event:5] ", "\uff3b7\uff3d", "a", " "]


def test_wherever_a_passage_begins_and_ends_it_is_what_it_stands_for():
    """Of parts made at random out of what the prompt breaks: a passage that
    is there once is changed, and nothing beside it."""
    chance, seen = random.Random(5), 0
    for _ in range(1_500):
        text = "\n\n".join("".join(chance.choices(PIECES, k=6)).strip()
                           for _ in range(2))
        shown = quoted(text)
        start = chance.randrange(len(shown))
        find = shown[start:start + chance.randrange(1, 12)]
        if "\n" in find or shown.count(find) != 1 or find == "\\":
            continue
        made = edited({"state": text}, [_edit(find, "XYZ")])
        if made.wrong:
            continue
        seen += 1
        before, after = made.parts["state"].split("XYZ")
        assert text.startswith(before) and text.endswith(after)
        gone = text[len(before):len(text) - len(after)]
        assert gone and gone.replace("\\", "") == find.replace("\\", "")
    assert seen > 700


# Edits in their order.

def test_edits_that_touch_each_other_are_made_one_after_another():
    assert _made(PART, ("Mara lives in Oslo.", ""), ("She keeps bees.", ""),
                 ("She has a cold.", "Mara is well.")) == PART.replace(
        "Mara lives in Oslo. She keeps bees. She has a cold.",
        "Mara is well.")
    # What the one before put, and what it brought together.
    assert _made(PART, ("bees", "geese"), ("keeps geese", "keeps hens")
                 ) == PART.replace("bees", "hens")
    assert _made(PART, (" She keeps bees.", ""),
                 ("Oslo. She has a cold", "Rome. She is well")
                 ) == PART.replace("Oslo. She keeps bees. She has a cold",
                                   "Rome. She is well")


def test_what_an_edit_put_is_found_as_it_was_given():
    """With its backslash, though none is stored; and a line that an edit
    brought to its beginning has none that the prompt did not give."""
    assert _made("Mara rows.", ("Mara rows.", "\\[13] rows."),
                 ("\\[13] rows", "[13] swims")) == "[13] swims."
    assert _made("Mara. [13] rows.", ("Mara. ", ""), ("[13] rows", "[13] is")
                 ) == "[13] is."


# What cannot be made.

@pytest.mark.parametrize("find, replace, says", [
    ("She keeps wasps.", "a", "does not stand in its part"),
    ("mara lives", "a", "does not stand in its part"),
    ("She", "He", "more than once"),
    ("She has a cold.\n\nShe rows", "a", "over the end of a paragraph"),
    ("She has a cold.\n", "a", "over the end of a paragraph"),
    ("", "", "nothing to find and nothing to add"),
    ("", " \n", "nothing to find and nothing to add")])
def test_why_an_edit_cannot_be_made(find, replace, says):
    """Each in a sentence of its own."""
    assert says in _why(PART, (find, replace))[1]


def test_two_places_that_overlap_are_two():
    assert "more than once" in _why("anana", ("ana", "b"))[1]


def test_a_backslash_of_the_prompts_by_itself_is_no_passage():
    assert "does not stand" in _why("[13] rows.", ("\\", "a"))[1]


def test_what_cannot_be_made_is_passed_over_and_the_rest_is_made():
    """So that all that is wrong is told at once."""
    made = edited({"facts": "", "state": PART}, [
        _edit("wasps", "a"), _edit("bees", "hens"), _edit("", ""),
        _edit("bees", "a")])
    assert list(made.wrong) == [1, 3, 4]
    assert made.parts == {"facts": "", "state": PART.replace("bees", "hens")}


# The form of a part.

@pytest.mark.parametrize("part", [
    "", "Mara rows.", PART, "1874 was her year.", "3.5 miles is her walk.",
    "-5 is cold, she says.", "A. Lund is her aunt.", "\u6e2f\u53e3\u3002"])
def test_prose_in_paragraphs_is_of_the_form_of_a_part(part):
    assert out_of_form(part) is None


@pytest.mark.parametrize("part, says", [
    ("a\tb", "character of control"), ("a\r\n\r\nb", "character of control"),
    ("a\u2028b", "character of control"), ("a\x00", "character of control"),
    ("a\nb", "line break"), ("a\n\n\nb", "line break"),
    ("a\n\n\n\nb", "line break"), ("\n\na", "line break"),
    ("a\n\n", "line break"), ("a\n\n \n\nb", "line break"),
    ("- a", "list"), ("a\n\n* b", "list"), ("\u2022 a", "list"),
    ("1. a\n\n2. b", "list"), ("a\n\n(2) b", "list"), ("12) b", "list"),
    ("\u2013 a", "list")])
def test_what_is_no_prose_in_paragraphs_is_out_of_form(part, says):
    assert says in out_of_form(part)
