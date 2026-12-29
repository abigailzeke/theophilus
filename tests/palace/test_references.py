"""How a stored text names somebody: a reference, what puts one into a text and
what shows it."""

import unicodedata

import pytest

from palace.core.references import CLOSES, OPENS, shown, with_references
from palace.outbound.sqlite import characters, schema

NAMES = {1: "Ines", 2: "Leo", 3: "Mara", 4: "Joan"}


def to(number):
    """A reference to somebody, by the letters that it is of."""
    return f"\ue2fb{number}\ue2fc"


# The form.

def test_the_two_characters_are_for_private_use_and_nobody_elses():
    """Of the first plane, and neither the mark of Apple's nor what divides
    the search's indexes, which take a reference for one word."""
    assert (OPENS, CLOSES) == ("\ue2fb", "\ue2fc")
    for each in (OPENS, CLOSES):
        assert unicodedata.category(each) == "Co" and ord(each) < 0xf8ff
        assert each != characters.DIVIDER


@pytest.mark.parametrize("rules", [schema.TOKENIZE, characters.TOKENIZE])
def test_an_index_of_the_search_takes_a_reference_for_one_word(database,
                                                               rules):
    connection = database._connection
    connection.execute(
        f"CREATE VIRTUAL TABLE temp.seen USING fts5(a, {rules})")
    connection.execute("INSERT INTO temp.seen VALUES (?)",
                       (f"{to(13)}'s boat",))
    for word, found in ((to(13), 1), ("13", 0), (to(1), 0), (to(3), 0),
                        ("boat", 1)):
        assert connection.execute(
            "SELECT count(*) FROM temp.seen WHERE seen MATCH ?",
            (f'"{word}"',)).fetchone() == (found,), word


@pytest.mark.parametrize("text, given", [
    (f"{to(3)} rows.", "Mara rows."), (f"{to(3)}'s boat", "Mara's boat"),
    (f"{to(3)}{to(4)}{to(3)}", "MaraJoanMara"),
    ("Nobody rows.", "Nobody rows."), ("", ""),
    # What only looks like one is nobody's.
    *((each, each) for each in (
        to(9), to(0), to("03"), to(""), to("3 "), to("\u0663"),
        to("9" * 5_000), OPENS, CLOSES, f"{OPENS}3", f"3{CLOSES}",
        f"{CLOSES}3{OPENS}", "3"))])
def test_a_text_is_shown_with_the_names_of_the_day(text, given):
    assert shown(text, NAMES) == given


def test_a_name_that_reads_as_a_reference_is_not_read_again():
    """The user and the agent are called whatever their host says."""
    assert shown(f"{to(1)} rows.", {1: to(2), 2: "Leo"}) == f"{to(2)} rows."


@pytest.mark.parametrize("text, stored", [
    ("Mara rows.", f"{to(3)} rows."), ("Mara's boat", f"{to(3)}'s boat"),
    ("Mara and Joan, and Mara", f"{to(3)} and {to(4)}, and {to(3)}"),
    # A name is whole, and is what is written.
    ("Maranello, Tamara and MARA", "Maranello, Tamara and MARA"),
    ("(Mara)", f"({to(3)})"), ("", ""), ("Nobody rows.", "Nobody rows."),
    # Of two that overlap it is the longer.
    ("Mara Ro and Mara Roe", f"{to(5)} and {to(3)} Roe"),
    ("Ro Mara Ro", f"Ro {to(5)}"),
    # A script written without spaces shows nowhere where a word ends.
    ("\u6e2f\u5b50\u306f", f"{to(6)}\u306f"),
    # A name of digits is none of a reference's.
    ("Mara is 3", f"{to(3)} is {to(7)}")])
def test_a_reference_is_put_in_the_place_of_a_whole_name(text, stored):
    """And shown is the text again, to the letter."""
    names = {**NAMES, 5: "Mara Ro", 6: "\u6e2f\u5b50", 7: "3"}
    assert with_references(text, names) == stored
    assert shown(stored, names) == text
