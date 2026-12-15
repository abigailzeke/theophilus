"""A name's key, what shows nothing, and the characters that end a
line."""

import sys
import unicodedata

import pytest

from mindpalace.logic.names import (
    LINE_BREAKS,
    has_line_break,
    name_key,
    shows_nothing,
)


def test_names_that_differ_in_case_form_or_white_space_share_a_key():
    names = ["Élodie Roux", "élodie  roux", "ÉLODIE ROUX",
             "E\u0301lodie Roux", "  Élodie\tRoux\n", "Élodie\u3000Roux"]
    assert {name_key(name) for name in names} == {"élodie roux"}


def test_a_full_width_name_shares_the_key_of_its_plain_form():
    assert name_key("Ｍａｒｔａ") == name_key("marta") == "marta"


def test_accents_count():
    assert name_key("Elodie Roux") != name_key("Élodie Roux")


def test_a_key_is_in_nfkc_after_folding():
    for name in ("\u0390", "Straße", "\ufb03", "\u01c5", "ΣΊΣΥΦΟΣ"):
        key = name_key(name)
        assert unicodedata.is_normalized("NFKC", key)
        assert name_key(key) == key
    assert name_key("Straße") == "strasse"


@pytest.mark.parametrize("name", ["", " ", "\t\n", "\u3000"])
def test_a_blank_name_has_no_key(name):
    with pytest.raises(ValueError):
        name_key(name)


@pytest.mark.parametrize("name", [None, 12, b"Ana"])
def test_a_name_that_is_not_text_has_no_key(name):
    with pytest.raises(TypeError):
        name_key(name)


@pytest.mark.parametrize("name", [
    "", " ", "\u200b", "\u2800", "\u3164", "\ufe0f", "\u0301\u20dd",
    "\u00ad\u200d\u2060", "\U000e0041", "\x00\x7f"])
def test_a_name_of_characters_that_show_nothing_shows_nothing(name):
    assert shows_nothing(name)


@pytest.mark.parametrize("name", ["a", "\u200bA", "·", "⠁", "_"])
def test_a_name_with_one_character_to_show_shows_something(name):
    assert not shows_nothing(name)


def test_the_line_breaks_are_exactly_where_a_line_ends():
    ending = {chr(code) for code in range(sys.maxunicode + 1)
              if len(f"a{chr(code)}b".splitlines()) == 2}
    assert LINE_BREAKS == ending
    assert LINE_BREAKS == set("\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029")


@pytest.mark.parametrize("break_", sorted(LINE_BREAKS))
def test_any_line_break_is_found(break_):
    assert has_line_break(f"Ana{break_}Lima")


def test_white_space_that_ends_no_line_is_no_line_break():
    assert not has_line_break("Ana\tLima\u00a0de\u3000Souza")
