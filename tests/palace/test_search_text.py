"""search_text: what it finds, in scripts written with spaces and without,
the part of a text it gives, the days it looks in, the moments, the episodes
and the events among the messages, and its pages."""

import base64
import json
import re
import sys
import threading
import time
import unicodedata
from dataclasses import replace
from datetime import UTC, datetime
from itertools import islice, product, zip_longest
from types import SimpleNamespace

import pytest

from palace.core import cursors, limits
from palace.core.cursors import longest
from palace.core.failures import Failure
from palace.core.matches import KINDS
from palace.core.memory import Memory
from palace.outbound.sqlite import characters, driver, schema, search
from palace.ports.db import OutOfTime
from palace.ports.words import UNSEEN, is_mark
from support import (
    LONG_TEXT,
    MAKING,
    SLOW_WORDS,
    begun,
    joined,
    named,
    person,
    record,
    said,
    size_of,
    told,
)


# The most characters a cursor of a search takes.
LONGEST = longest(KINDS)


def _texts(page):
    return [row["text"] for row in page["rows"]]


def test_a_match_is_a_row_with_the_day_and_who_said_it(memory):
    record(memory, "The harbour at noon", sender="agent")
    assert memory.search_text("harbour") == {
        "rows": [{"id": "message:1", "day": "2026-12-07",
                  "said_by": "agent", "text": "The harbour at noon",
                  "mentions": None, "cut": False, "beginning": False,
                  "stale": False}],
        "next": None}


@pytest.mark.parametrize("words", [
    "harbour", "HARBOURS", "walk", "cafe", "caf\xe9s", "don't", "don\u2019t",
    "well-known", "3.5", "ines@example.com", "nothing harbour", "\u6771\u4eac",
    "\u0939\u093f\u0928\u094d\u0926\u0940", "(harbour)", 'har" OR "bour noon',
    "harbour*", "text:harbour", "NEAR(harbour noon)"])
def test_a_word_is_found_whatever_its_form(memory, words):
    """In other forms, without regard to case or accents, with punctuation
    in it, in other scripts, and with nothing read as a search's syntax."""
    text = ("Walking to the harbour's caf\xe9 at noon, don't be late: 3.5 km "
            "on a well known road, says ines@example.com. \u6771\u4eac "
            "\u0939\u093f\u0928\u094d\u0926\u0940")
    record(memory, text, "Something else said")
    assert _texts(memory.search_text(words)) == [text]


@pytest.mark.parametrize("words", [
    "harb", "known-well", "won't", "5.3", "example.org",
    "\u0928\u093f\u0939"])
def test_what_is_not_there_is_not_found(memory, words):
    """Nor are the parts of a word in another order, or by themselves."""
    record(memory, "The harbour, 3 or 5 km, a well known t: won "
                   "ines@example.com \u6771\u4eac \u0939\u093f\u0928")
    assert memory.search_text(words) == {"rows": [], "next": None}


@pytest.mark.parametrize("words", ["?!", "  ", "\U0001f600", "'-._@", "\x00"])
def test_words_with_no_letter_and_no_digit_are_an_empty_page(memory, words):
    record(memory, "? ! \U0001f600 '-._@ \x00")
    assert memory.search_text(words) == {"rows": [], "next": None}


def test_an_attachments_name_is_not_searched(memory):
    record(memory, "See this", attachments=[
        {"name": "harbour.pdf", "media_type": "application/pdf"}])
    assert memory.search_text("harbour")["rows"] == []


def test_the_best_match_is_first_and_the_newest_among_equals(memory):
    record(memory, "harbour and a boat, a long way down the coast",
           "a harbour", "a harbour", "harbour harbour", "nothing")
    assert [row["id"] for row in memory.search_text("harbour")["rows"]] == \
        ["message:4", "message:3", "message:2", "message:1"]


def test_the_best_match_is_on_the_first_page_however_old_it_is(memory):
    record(memory, "harbour harbour", *["the harbour once"] * 40)
    assert memory.search_text("harbour")["rows"][0]["id"] == "message:1"


@pytest.mark.parametrize("words", [
    "Ines's", "ines\u2019s", "INES'S birthday", "well-known's"])
def test_a_possessive_looks_for_the_plain_word(memory, words):
    """In texts that have no possessive, and in one that has."""
    record(memory, "Ines came by", "a well-known road", "Ines's boat",
           "s and nothing else")
    texts = _texts(memory.search_text(words))
    if "well" in words:
        assert texts == ["a well-known road"]
    else:
        assert sorted(texts) == ["Ines came by", "Ines's boat"]


@pytest.mark.parametrize("word", [
    "2026-12-07", "a.b.c.d@example.com", "a-b-c-d-e-f-g-h",
    "a-b-c-d-e-f-g-h's"])
def test_a_word_may_have_eight_parts(memory, word):
    record(memory, f"There is {word} in it")
    assert len(memory.search_text(word)["rows"]) == 1


@pytest.mark.parametrize("word", [
    "a-b-c-d-e-f-g-h-i", "a.b'c@d_e-f\u2011g\u2010h\u2019i",
    "-".join("a" * 500)])
def test_a_word_of_more_parts_is_refused_and_not_looked_for(memory, word):
    record(memory, word)
    with pytest.raises(Failure, match="more than 8 parts") as failure:
        memory.search_text(f"plain {word}")
    assert failure.value.kind == "invalid_argument"


def test_as_many_words_as_an_argument_can_hold(memory):
    record(memory, "the last is zz")
    assert len(memory.search_text(" ".join(
        chr(97 + place % 26) for place in range(498)) + " zz")["rows"]) == 1


# The part of a text.

def _long(memory, before, after, word="harbour"):
    """The match of a word in a text with this much round it, and the
    text."""
    text = f"{'left ' * before}{word} {'starboard ' * after}"
    record(memory, text)
    [row] = memory.search_text(word)["rows"]
    return row, text


def test_a_text_of_two_hundred_tokens_is_given_whole(memory):
    text = f"harbour {'a ' * 396}"
    assert len(text) == 800
    record(memory, text, text + "b")
    longer, whole = memory.search_text("harbour")["rows"]
    if longer["id"] == "message:1":
        longer, whole = whole, longer
    assert (whole["text"], whole["cut"]) == (text, False)
    assert longer["cut"] is True and len(longer["text"]) <= 800


@pytest.mark.parametrize("before, after", [
    (0, 1000), (1000, 0), (1000, 1000), (100, 100), (150_000, 10_000)])
def test_the_part_given_is_the_one_round_the_word(memory, before, after):
    row, text = _long(memory, before, after)
    part = row["text"]
    # What holds the word is not said to be the beginning, though it is.
    assert row["cut"] is True and row["beginning"] is False
    assert part in text and "harbour" in part
    assert 700 < len(part) <= 800
    # As much on one side as on the other, but at an end of the text.
    left, right = part.split("harbour")
    if before == after:
        assert abs(len(left) - len(right)) < 90
    # And no word of it is cut.
    assert set(part.split()) <= {"left", "harbour", "starboard"}


def test_the_part_given_holds_the_most_of_the_words(memory):
    filler = "nothing here " * 200
    record(memory, f"The harbour. {filler} The harbour and the boat. "
                   f"{filler} A boat.")
    [row] = memory.search_text("boat harbour")["rows"]
    assert "The harbour and the boat." in row["text"]


def test_a_word_found_in_another_form_is_what_the_part_is_round(memory):
    row, _ = _long(memory, 900, 900, "caf\xe9s")
    record(memory, "nothing")
    [row] = memory.search_text("CAFE")["rows"]
    assert "caf\xe9s" in row["text"]


def test_a_text_with_no_white_space_is_cut_all_the_same(memory):
    text = "," * 5_000 + "harbour" + "," * 5_000
    record(memory, text)
    [row] = memory.search_text("harbour")["rows"]
    assert len(row["text"]) == 800 and "harbour" in row["text"]


def test_a_part_with_nul_and_marks_in_the_text_is_still_round_the_word(
        memory):
    record(memory, "\x00\x01\x02 " * 900 + "harbour" + " \x02\x01\x00" * 900)
    [row] = memory.search_text("harbour")["rows"]
    assert "harbour" in row["text"] and "\x00" in row["text"]


def test_a_phrase_longer_than_a_part_still_gives_a_part(memory):
    """No part of the text holds the whole of it, and its beginning is
    given."""
    word = "ab" * 450
    record(memory, f"{'x ' * 600}{word}")
    [row] = memory.search_text(word)["rows"]
    assert row["cut"] and row["beginning"]
    assert row["text"].startswith("x x")


# The days.

def test_the_days_are_both_included_and_begin_at_their_hour(database):
    """By each message's own clock, taken back by the hour a day starts."""
    hour = [4]
    memory = Memory(database, lambda: hour[0])
    for time in ("2026-12-07T03:59:59+08:00", "2026-12-07T04:00:00+08:00",
                 "2026-12-08T03:59:59-05:00", "2026-12-08T04:00:00-05:00"):
        record(memory, f"harbour at {time}", time=time)

    def days(**asked):
        return sorted((row["id"][-1], row["day"][-2:]) for row in
                      memory.search_text("harbour", **asked)["rows"])

    assert days() == [("1", "06"), ("2", "07"), ("3", "07"), ("4", "08")]
    assert days(first_day="2026-12-07", last_day="2026-12-07") == \
        [("2", "07"), ("3", "07")]
    assert days(first_day="2026-12-07") == \
        [("2", "07"), ("3", "07"), ("4", "08")]
    assert days(last_day="2026-12-06") == [("1", "06")]
    # The hour holds from the moment it changes.
    hour[0] = 0
    assert days() == [("1", "07"), ("2", "07"), ("3", "08"), ("4", "08")]
    assert days(last_day="2026-12-07") == [("1", "07"), ("2", "07")]


def test_the_first_day_there_is_and_the_last_can_be_looked_in(memory):
    record(memory, "harbour", time="0001-01-02T03:00:00Z")
    record(memory, "a boat", time="9999-12-31T23:59:59.999Z")
    for words, day in (("harbour", "0001-01-01"), ("boat", "9999-12-31")):
        [row] = memory.search_text(words, first_day=day,
                                   last_day=day)["rows"]
        assert row["day"] == day


# The pages.

# Scripts written without spaces.

# "We met yesterday at Tokyo station", and the names of two towns.
TOKYO = "\u6771\u4eac"
MET_AT_TOKYO = f"\u6628\u65e5\u306f{TOKYO}\u99c5\u3067\u4f1a\u3063\u305f"
KYOTO = "\u4eac\u90fd"

# "In Tokyo, in 2026, I bought an iPhone. J-POP is 3.5 kilometres."
IN_2026_BOUGHT = (TOKYO + "2026\u5e74\u306biPhone\u3092\u8cb7\u3063\u305f"
                  "\u3002J-POP\u304c3.5\u30ad\u30ed")

# "Bring me water at the pier": water has a tone mark that lead has not.
WATER = "\u0e19\u0e49\u0e33"
LEAD = "\u0e19\u0e33"
BRING_WATER = ("\u0e40\u0e2d\u0e32" + WATER +
               "\u0e21\u0e32\u0e17\u0e35\u0e48\u0e17\u0e48\u0e32")


@pytest.mark.parametrize("text, words", [
    # Chinese: "we met yesterday at the train station".
    ("\u6211\u4eec\u6628\u5929\u5728\u706b\u8f66\u7ad9\u89c1\u9762\u4e86"
     "\u3002",
     ["\u706b\u8f66\u7ad9", "\u6628\u5929", "\u6211", "\u4e86",
      "\u706b\u8f66 \u4eca\u5929"]),
    (MET_AT_TOKYO, [TOKYO, "\u4eac", "\u6771\u4eac\u99c5", MET_AT_TOKYO,
                    "\u4f1a\u3063\u305f", "\u306f"]),
    (BRING_WATER, [WATER, "\u0e17\u0e48\u0e32", BRING_WATER]),
    # Lao, Khmer and Myanmar: a word of each inside a longer run.
    ("\u0e82\u0ead\u0e99\u0ec9\u0eb3\u0ec1\u0e94\u0ec8",
     ["\u0e99\u0ec9\u0eb3"]),
    ("\u1781\u17d2\u1789\u17bb\u17c6\u1791\u17c5"
     "\u1795\u17d2\u179f\u17b6\u179a",
     ["\u1795\u17d2\u179f\u17b6\u179a"]),
    ("\u1000\u103b\u103d\u1014\u103a\u1010\u1031\u102c\u103a\u101e\u103d\u102c"
     "\u1038\u1019\u101a\u103a", ["\u101e\u103d\u102c\u1038"]),
    # Two scripts in one run, and punctuation inside a word of the other.
    (IN_2026_BOUGHT, [
        "2026", "iphone", "IPHONES", "2026\u5e74", TOKYO, "j-pop",
        "3.5\u30ad\u30ed", "3.5", "J-POP\u304c", TOKYO + "2026",
        "\u306biPhone\u3092"]),
    (TOKYO + "-\u5927\u962a\u9593", [TOKYO, "\u5927\u962a",
                                   TOKYO + "-\u5927\u962a"]),
    ("T-\u30b7\u30e3\u30c4\u3092\u8cb7\u3046", ["T-\u30b7\u30e3\u30c4"]),
    # A name with a character drawn in a chosen way, and the bar of a long
    # vowel, which no script claims for its own.
    ("\u845b\U000e0100\u57ce\u3055\u3093", ["\u845b\u57ce",
                                           "\u845b\U000e0100\u57ce"]),
    ("\u30e9\u30fc\u30e1\u30f3\u3092\u98df\u3079\u305f",
     ["\u30e9\u30fc\u30e1\u30f3"]),
    # Kana with its voicing mark typed by itself, and composed.
    ("\u304b\u3099\u3063\u3053\u3046\u3078", ["\u304c\u3063\u3053\u3046"]),
    ("\u304c\u3063\u3053\u3046\u3078", ["\u304b\u3099\u3063\u3053\u3046"])])
def test_a_word_is_found_inside_a_sentence_without_spaces(memory, text,
                                                          words):
    record(memory, text, "\u5225\u306e\u8a71", "Something else said")
    for each in words:
        rows = memory.search_text(each)["rows"]
        assert text in [row["text"] for row in rows], each


@pytest.mark.parametrize("one, other", [
    # Full width and half: digits, letters, kana, some with a voicing mark
    # of their own, and the punctuation inside a word.
    ("\uff12\uff10\uff12\uff16", "2026"),
    ("\uff12\uff10\uff12\uff16\u5e74", "2026\u5e74"),
    ("\uff49\uff30\uff48\uff4f\uff4e\uff45", "iPhone"),
    ("\uff97\uff70\uff92\uff9d", "\u30e9\u30fc\u30e1\u30f3"),
    ("\uff76\uff9e\uff6f\uff7a\uff73", "\u30ac\u30c3\u30b3\u30a6"),
    ("\uff8a\uff9f\uff9d", "\u30d1\u30f3"), ("\uff13\uff0e\uff15", "3.5"),
    ("\uff13\uff0e\uff15\u30ad\u30ed", "3.5\u30ad\u30ed"),
    ("\uff2a\uff0d\uff30\uff2f\uff30", "J-POP"),
    # Kana with its voicing mark typed apart, a Thai vowel in its two
    # pieces, an ideograph kept for old standards, a ligature, and Korean as
    # a Mac writes it in the name of a file.
    ("\u304b\u3099\u3063\u3053\u3046", "\u304c\u3063\u3053\u3046"),
    ("\u0e19\u0e49\u0e4d\u0e32", WATER), ("\uf900", "\u8c48"),
    ("\ufb01nd", "find"),
    # A subscript, and a number of Rome's.
    ("CO\u2082", "CO2"), ("\u2163", "IV"),
    # Hindi with either sign of a nasal, and with the dot below or without:
    # mother and life. The dot in one character with its letter, and a letter
    # that Unicode composes with it.
    ("\u092e\u093e\u0901", "\u092e\u093e\u0902"),
    ("\u091c\u093c\u093f\u0902\u0926\u0917\u0940",
     "\u091c\u093f\u0902\u0926\u0917\u0940"),
    ("\u095b\u093f\u0901\u0926\u0917\u0940",
     "\u091c\u093f\u0902\u0926\u0917\u0940"),
    ("\u0929\u0940", "\u0928\u0940"), ("\u0928\u093c\u0940", "\u0928\u0940"),
    # The sign for a nasal of each row: Hindi, long, a number, five, a bell,
    # and Hindi with the choice of how it is drawn.
    ("\u0939\u093f\u0928\u094d\u0926\u0940", "\u0939\u093f\u0902\u0926\u0940"),
    ("\u0932\u092e\u094d\u092c\u093e", "\u0932\u0902\u092c\u093e"),
    ("\u0905\u0919\u094d\u0915", "\u0905\u0902\u0915"),
    ("\u092a\u091e\u094d\u091a", "\u092a\u0902\u091a"),
    ("\u0918\u0923\u094d\u091f\u093e", "\u0918\u0902\u091f\u093e"),
    ("\u0939\u093f\u0928\u094d\u200c\u0926\u0940",
     "\u0939\u093f\u0902\u0926\u0940"),
    # The sign before a consonant that is of another row, as Hindi has it for
    # human, for the net, for India, and for a dialogue and a name.
    ("\u0907\u0928\u094d\u0938\u093e\u0928", "\u0907\u0902\u0938\u093e\u0928"),
    ("\u0907\u0928\u094d\u091f\u0930\u0928\u0947\u091f",
     "\u0907\u0902\u091f\u0930\u0928\u0947\u091f"),
    ("\u0907\u0928\u094d\u0921\u093f\u092f\u093e",
     "\u0907\u0902\u0921\u093f\u092f\u093e"),
    ("\u0938\u092e\u094d\u0935\u093e\u0926", "\u0938\u0902\u0935\u093e\u0926"),
    ("\u0938\u093f\u092e\u094d\u0939\u093e", "\u0938\u093f\u0902\u0939\u093e"),
    # So in Gujarati, Hindi and France; in Bengali, music, a bank, a colour
    # and a frog; in Assamese, the Ganges and a colour; in Odia, music.
    ("\u0ab9\u0abf\u0aa8\u0acd\u0aa6\u0ac0", "\u0ab9\u0abf\u0a82\u0aa6\u0ac0"),
    ("\u0aab\u0acd\u0ab0\u0abe\u0aa8\u0acd\u0ab8",
     "\u0aab\u0acd\u0ab0\u0abe\u0a82\u0ab8"),
    ("\u09b8\u0999\u09cd\u0997\u09c0\u09a4", "\u09b8\u0982\u0997\u09c0\u09a4"),
    ("\u09ac\u09cd\u09af\u09be\u0999\u09cd\u0995",
     "\u09ac\u09cd\u09af\u09be\u0982\u0995"),
    ("\u09b0\u0999", "\u09b0\u0982"),
    ("\u09ac\u09cd\u09af\u09be\u0999\u09cd", "\u09ac\u09cd\u09af\u09be\u0982"),
    ("\u0997\u0999\u09cd\u0997\u09be", "\u0997\u0982\u0997\u09be"),
    ("\u09f0\u0999", "\u09f0\u0982"),
    ("\u0b38\u0b19\u0b4d\u0b17\u0b40\u0b24", "\u0b38\u0b02\u0b17\u0b40\u0b24"),
    # In Telugu, one of the Jains; in Kannada, fire; in Malayalam, a computer
    # and a riddle; in Sinhala, a district, London and an engineer.
    ("\u0c26\u0c3f\u0c17\u0c2e\u0c4d\u0c2c\u0c30",
     "\u0c26\u0c3f\u0c17\u0c02\u0c2c\u0c30"),
    ("\u0cac\u0cc6\u0c99\u0ccd\u0c95\u0cbf", "\u0cac\u0cc6\u0c82\u0c95\u0cbf"),
    ("\u0d15\u0d2e\u0d4d\u0d2a\u0d4d\u0d2f\u0d42\u0d1f\u0d4d\u0d1f\u0d7c",
     "\u0d15\u0d02\u0d2a\u0d4d\u0d2f\u0d42\u0d1f\u0d4d\u0d1f\u0d7c"),
    ("\u0d15\u0d1f\u0d19\u0d4d\u0d15\u0d25", "\u0d15\u0d1f\u0d02\u0d15\u0d25"),
    ("\u0db8\u0dab\u0dca\u0da9\u0dbd\u0dba", "\u0db8\u0d82\u0da9\u0dbd\u0dba"),
    ("\u0dbd\u0db1\u0dca\u0da9\u0db1\u0dca", "\u0dbd\u0d82\u0da9\u0db1\u0dca"),
    ("\u0d89\u0db1\u0dca\u0da2\u0dd2\u0db1\u0dda\u0dbb\u0dd4",
     "\u0d89\u0d82\u0da2\u0dd2\u0db1\u0dda\u0dbb\u0dd4"),
    # Bengali's last t, in lightning and in a feast, which was written with a
    # joiner once, and without one.
    ("\u09ac\u09bf\u09a6\u09cd\u09af\u09c1\u09ce",
     "\u09ac\u09bf\u09a6\u09cd\u09af\u09c1\u09a4\u09cd"),
    ("\u0989\u09a4\u09cd\u200d\u09b8\u09ac", "\u0989\u09ce\u09b8\u09ac"),
    ("\u0989\u09a4\u09cd\u09b8\u09ac", "\u0989\u09ce\u09b8\u09ac"),
    # Malayalam's last consonants with a joiner, and in one letter: he, I,
    # and his, which is written in two ways more; before a consonant without
    # a joiner too, an order and a girl.
    ("\u0d05\u0d35\u0d28\u0d4d\u200d", "\u0d05\u0d35\u0d7b"),
    ("\u0d1e\u0d3e\u0d28\u0d4d\u200d", "\u0d1e\u0d3e\u0d7b"),
    ("\u0d05\u0d35\u0d28\u0d4d\u200d\u0d31\u0d46",
     "\u0d05\u0d35\u0d28\u0d4d\u0d31\u0d46"),
    ("\u0d05\u0d35\u0d7b\u0d31\u0d46", "\u0d05\u0d35\u0d28\u0d4d\u0d31\u0d46"),
    ("\u0d05\u0d35\u0d7b\u0d4d\u0d31\u0d46",
     "\u0d05\u0d35\u0d28\u0d4d\u0d31\u0d46"),
    ("\u0d15\u0d7d\u0d2a\u0d28", "\u0d15\u0d32\u0d4d\u0d2a\u0d28"),
    ("\u0d2a\u0d46\u0d7a\u0d15\u0d41\u0d1f\u0d4d\u0d1f\u0d3f",
     "\u0d2a\u0d46\u0d23\u0d4d\u200d\u0d15\u0d41\u0d1f\u0d4d\u0d1f\u0d3f"),
    # Either sign of a nasal in Punjabi, a lion's name; in Gujarati, a town;
    # in Telugu, the language itself; and in Tibetan, the end of a mantra.
    ("\u0a38\u0a3f\u0a70\u0a18", "\u0a38\u0a3f\u0a02\u0a18"),
    ("\u0a9d\u0abe\u0a81\u0ab8\u0ac0", "\u0a9d\u0abe\u0a82\u0ab8\u0ac0"),
    ("\u0c24\u0c46\u0c32\u0c41\u0c01\u0c17\u0c41",
     "\u0c24\u0c46\u0c32\u0c41\u0c02\u0c17\u0c41"),
    ("\u0f67\u0f71\u0f74\u0f83", "\u0f67\u0f71\u0f74\u0f7e"),
    # The dot below in Gujarati, English, and in Kannada, the English of.
    ("\u0a85\u0a82\u0a97\u0acd\u0ab0\u0ac7\u0a9c\u0abc\u0ac0",
     "\u0a85\u0a82\u0a97\u0acd\u0ab0\u0ac7\u0a9c\u0ac0"),
    ("\u0c86\u0cab\u0cbc\u0ccd", "\u0c86\u0cab\u0ccd"),
    # In Odia, the language itself, by the letter in one character too, and to
    # read; and a dumpling and a body, which are two words.
    ("\u0b13\u0b21\u0b3c\u0b3f\u0b06", "\u0b13\u0b21\u0b3f\u0b06"),
    ("\u0b13\u0b5c\u0b3f\u0b06", "\u0b13\u0b21\u0b3f\u0b06"),
    ("\u0b2a\u0b5d\u0b3f\u0b2c\u0b3e", "\u0b2a\u0b22\u0b3f\u0b2c\u0b3e"),
    ("\u0b2c\u0b21\u0b3c\u0b3f", "\u0b2c\u0b21\u0b3f"),
    # And in Punjabi: a film, by the letter in one character too; quick and
    # splendour, one who is generous and a friend, which are two words each;
    # and Shiva and a style, with the dot of the sh before its vowel and after
    # it.
    ("\u0a2b\u0a3c\u0a3f\u0a32\u0a2e", "\u0a2b\u0a3f\u0a32\u0a2e"),
    ("\u0a5e\u0a3f\u0a32\u0a2e", "\u0a2b\u0a3f\u0a32\u0a2e"),
    ("\u0a24\u0a47\u0a1c\u0a3c", "\u0a24\u0a47\u0a1c"),
    ("\u0a38\u0a16\u0a3c\u0a40", "\u0a38\u0a16\u0a40"),
    ("\u0a38\u0a3c\u0a3f\u0a35", "\u0a38\u0a3f\u0a3c\u0a35"),
    ("\u0a38\u0a3c\u0a48\u0a32\u0a40", "\u0a38\u0a48\u0a3c\u0a32\u0a40"),
    ("\u0a36\u0a3f\u0a70\u0a17\u0a3e\u0a30",
     "\u0a38\u0a3f\u0a70\u0a3c\u0a17\u0a3e\u0a30"),
    (unicodedata.normalize("NFD", "\uc11c\uc6b8"), "\uc11c\uc6b8")])
@pytest.mark.parametrize("around", ["{}", "Yesterday, {}, she said",
                                    "\u6628\u65e5{}\u3067\u4f1a\u3063\u305f"])
def test_the_forms_of_one_word_find_each_other(memory, around, one, other):
    """By itself, among the words of another script, and inside a run."""
    texts = [around.format(each) for each in (one, other)]
    record(memory, *texts, "Something else")
    for word in (one, other):
        assert sorted(_texts(memory.search_text(word))) == sorted(texts)


@pytest.mark.parametrize("text, itself, others", [
    # One and a half; three and a quarter; ten and two to a power; a year
    # with the number of a footnote; a half by itself.
    ("1\xbd cups", "1\xbd", ["11", "11/2", "112", "12", "1"]),
    ("3\xbc inches", "3\xbc", ["31", "31/4", "314"]),
    ("10\xb2 metres", "10\xb2", ["102", "10"]), ("2\u2075", "2\u2075", ["25"]),
    ("1945\xb3", "1945\xb3", ["19453"]), ("a \xbd", "\xbd", ["1", "2", "12"]),
    ("Items 1, 2 and 3, 11/2, 11 2, 102, 25 and 19453", "Items", [
        "1\xbd", "10\xb2", "2\u2075", "1945\xb3", "\xbd", "\xb2"]),
    # Beside what is brought to its plain form, and in a run.
    ("\uff11\xbd", "1\xbd", ["11", "11/2"]),
    ("\u5e4510\xb2\u5e73", "\u5e4510\xb2", ["102", "\u5e45102"]),
    # A superscript letter, and a square metre.
    ("5\u1d57\u02b0", "5\u1d57\u02b0", ["5th"]), ("m\xb2", "m\xb2", ["m2"])])
def test_a_number_is_not_joined_to_a_fraction_or_a_power(memory, text, itself,
                                                         others):
    record(memory, text)
    assert _texts(memory.search_text(itself)) == [text]
    for each in others:
        assert memory.search_text(each)["rows"] == [], each


def test_what_is_left_as_it_is_is_what_unicode_says():
    """And every other character has the form that NFKC gives it, but in
    the scripts whose accents are dropped."""
    left = {code for code in range(sys.maxunicode + 1) if
            unicodedata.decomposition(chr(code)).startswith(("<fraction>",
                                                             "<super>"))}
    accented = {code for first, last, _ in characters.MARKED
                for code in range(first, last + 1)}
    for code in {*range(sys.maxunicode + 1)} - accented:
        character = chr(code)
        assert characters.plain(character) == (
            character if code in left else unicodedata.normalize(
                "NFKC", UNSEEN.sub("", character))), hex(code)
    assert len(left) > 200


@pytest.mark.parametrize("word, asked", [
    ("\uff97\uff70\uff92\uff9d", "\u30e9\u30fc\u30e1\u30f3"),
    ("\u30e9\u30fc\u30e1\u30f3", "\uff97\uff70\uff92\uff9d"),
    ("\uff76\uff9e\uff6f\uff7a\uff73", "\u30ac\u30c3\u30b3\u30a6"),
    ("\uff12\uff10\uff12\uff16", "2026"),
    ("\u304b\u3099\u3063\u3053\u3046", "\u304c\u3063\u3053\u3046"),
    ("\u0939\u093f\u0928\u094d\u0926\u0940",
     "\u0939\u093f\u0902\u0926\u0940"),
    ("\u0939\u093f\u0928\u094d\u200c\u0926\u0940",
     "\u0939\u093f\u0902\u0926\u0940"),
    ("\u091c\u093c\u0940", "\u091c\u0940"),
    ("\u091c\u0940\u0901", "\u095b\u0940\u0902")])
def test_the_part_given_is_of_the_text_as_it_was_recorded(memory, database,
                                                          word, asked):
    """Round the word where it stands, though its plain form is shorter, and
    that of what is before it."""
    before, after = "\uff76\uff9e" * 1_000, "\u304b\u3099" * 1_000
    text = f"{before} {word}\u3067 {after}"
    record(memory, text)
    [row] = memory.search_text(asked)["rows"]
    assert row["cut"] is True and row["text"] in text
    left, right = row["text"].split(word)
    assert abs(len(left) - len(right)) < 90
    [[place]] = database.places([text], [asked], 800, 60, lambda: False)
    assert text[slice(*place)] == word


@pytest.mark.parametrize("cut", [
    "\n", "\r\n", "\r", "\x85", "\u2028", "\u200b", "\u200b\n", "\n\u200b",
    "\u2060", "\u00ad", "\ufeff", "\u200d", "\U000e0100\n"])
@pytest.mark.parametrize("word", [
    TOKYO, "\u30e9\u30fc\u30e1\u30f3", "\u0e20\u0e32\u0e29\u0e32\u0e44\u0e17"
    "\u0e22", "\u1797\u17b6\u179f\u17b6\u1781\u17d2\u1798\u17c2\u179a"])
def test_a_word_is_found_that_was_cut_without_meaning_to(memory, database,
                                                         word, cut):
    """By the wrapping of a line, or by what shows nothing, wherever in the
    word it is. Where it stands is counted in the text as it was."""
    held = [f"{word[:place]}{cut}{word[place:]}"
            for place in range(1, len(word))]
    texts = [f"{place} {each}\u3067" for place, each in enumerate(held)]
    record(memory, *texts)
    assert sorted(_texts(memory.search_text(word))) == texts
    for each, [[start, end]] in zip(held, database.places(
            texts, [word], 800, 60, lambda: False), strict=True):
        assert (start, end) == (2, 2 + len(each))


def test_so_is_a_word_typed_with_what_shows_nothing(memory, database):
    """In the search as in the text, and in every script."""
    texts = ["\u0e20\u0e32\u0e29\u0e32\u200b\u0e44\u0e17\u0e22",
             "\u0e20\u0e32\u0e29\u0e32\u0e44\u0e17\u0e22", "har\u00adbour",
             "harbour", "\u0645\u06cc\u200c\u062e", "\u0645\u06cc\u062e",
             "nothing"]
    record(memory, *texts)
    for first in (0, 2, 4):
        for word in texts[first:first + 2]:
            assert sorted(_texts(memory.search_text(word))) == \
                sorted(texts[first:first + 2])
    # The fillers of Korean are letters, and by themselves no word.
    record(memory, "\u3164 \uffa0")
    assert memory.search_text("\u3164 \uffa0")["rows"] == []
    [[place]] = database.places([f"\u3164 {TOKYO}"], [TOKYO], 800, 60,
                                lambda: False)
    assert place == (2, 4)


def test_what_shows_nothing_is_what_unicode_says():
    """Every format character is of its property Default_Ignorable_Code_Point
    but those that show themselves: signs that stand before a number or a
    verse, the marks of an annotation, and the joins of hieroglyphs."""
    held = {code for code in range(sys.maxunicode + 1)
            if UNSEEN.match(chr(code))}
    shown = {*range(0x600, 0x606), 0x6DD, 0x70F, 0x890, 0x891, 0x8E2,
             0x110BD, 0x110CD, *range(0xFFF9, 0xFFFC),
             *range(0x13430, 0x13440)}
    formats = {code for code in range(sys.maxunicode + 1)
               if unicodedata.category(chr(code)) == "Cf"}
    assert formats - held <= shown and not held & shown
    # The rest of them: the selectors of a variant, the fillers of Korean,
    # and what joins, or is kept for more of the same.
    others = {unicodedata.name(chr(code), "").rstrip("-0123456789")
              for code in held - formats}
    assert others == {
        "", "COMBINING GRAPHEME JOINER", "HANGUL CHOSEONG FILLER",
        "HANGUL JUNGSEONG FILLER", "KHMER VOWEL INHERENT AQ",
        "KHMER VOWEL INHERENT AA", "MONGOLIAN FREE VARIATION SELECTOR ONE",
        "MONGOLIAN FREE VARIATION SELECTOR TWO",
        "MONGOLIAN FREE VARIATION SELECTOR THREE",
        "MONGOLIAN FREE VARIATION SELECTOR FOUR", "HANGUL FILLER",
        "HALFWIDTH HANGUL FILLER", "VARIATION SELECTOR"}


def test_where_a_character_stands_is_known_after_any_other():
    """After each letter, digit and mark, alone and composed with the one
    before it: as many as the plain form has, whatever that made of them."""
    held = [chr(code) for code in range(sys.maxunicode + 1)
            if chr(code).isalnum() or is_mark(chr(code))]
    korean = [each for each in held
              if "\u1100" <= characters.plain(each)[:1] <= "\u11ff"]
    for before, others in (("\u304b", held), ("\u1100", korean),
                           ("\uac00", korean)):
        for each in others:
            word = f"{before}{each}\u4eac"
            *_, last, divider = characters.spans(word)
            assert last == (len(word) - 1, len(word)), ascii(word)
            assert divider == (len(word), len(word))


@pytest.mark.parametrize("text, words", [
    # After a word, before it, between two, and one after another.
    ("thanks\U0001f923", ["thanks", "THANK"]),
    ("harbour\U0001f970 again", ["harbour", "again"]),
    ("well done\U0001fae6", ["done"]), ("\U0001fae0 \U0001fae0sorry", [
        "sorry"]), ("yes\U0001f923no", ["yes", "no"]),
    ("boat\U0001f923\U0001f602\U0001f923.", ["boat"]),
    # In a colour of skin, and with a selector before the word.
    ("\U0001f44d\U0001f3fdcheers", ["cheers"]),
    ("\U0001f6fc\ufe0fskates", ["skates"]),
    # Money, punctuation, what turns the order of writing, private use, and
    # what nobody has assigned.
    ("costs 500\u20bd", ["500"]), ("\u20ba40 or \u20bf2", ["40", "2"]),
    ("ship\u2e43shape", ["ship", "shape"]), ("\u2066Ines\u2069", ["ines"]),
    ("Mac\uf8ff", ["mac"]), ("then\U0001fbff", ["then"]),
    # In every script, and with punctuation in the word.
    (f"{TOKYO}\U0001f923", [TOKYO]), ("\uc11c\uc6b8\U0001f923", [
        "\uc11c\uc6b8"]), ("well-known\U0001f923", ["well-known"]),
    # A keycap before a word, after it, after its hyphen, one after another,
    # between two words with no selector, and beside words of other scripts.
    ("1\ufe0f\u20e3thanks\U0001f923", ["thanks"]),
    ("1\ufe0f\u20e3\u0939\u093f\u0902\u0926\u0940", [
        "\u0939\u093f\u0902\u0926\u0940"]),
    ("thanks1\ufe0f\u20e3", ["thanks"]), ("well-1\u20e3", ["well"]),
    ("boat1\ufe0f\u20e32\ufe0f\u20e3", ["boat"]),
    ("yes1\u20e3no", ["yes", "1", "no"]),
    (f"{TOKYO}1\ufe0f\u20e3\u99c5", [TOKYO, "\u99c5"]),
    # A digit of Hindi in a square, a letter in a circle, with its accent, and
    # such a mark after a number, a word and a word of Hindi.
    ("boat\u0967\u20de", ["boat", "\u0967"]),
    ("5E\u0301\u20ddshape", ["5", "e", "shape"]),
    ("yes12\u20e3", ["yes", "12"]), ("boat\u20ddyard", ["boat", "yard"]),
    ("\u0939\u093f\u0902\u0926\u0940\u20dd", [
        "\u0939\u093f\u0902\u0926\u0940"]),
    # A letter that shows nothing, as Korean's fillers do, before a word, and
    # between a digit and what encloses it.
    ("\u3164boat", ["boat"]), ("boat1\u3164\u20e3", ["boat", "1"])])
def test_a_sign_against_a_word_is_no_part_of_it(memory, database, text,
                                                words):
    record(memory, text, "Something else")
    for word in words:
        assert _texts(memory.search_text(word)) == [text]
        # In a long text it is given round it too.
        long = f"{'left ' * 400}{text}"
        [[place]] = database.places([long], [word], 800, 60, lambda: False)
        assert long[slice(*place)].casefold().startswith(word.casefold())


def test_so_it_is_with_every_sign_that_the_first_index_takes_for_a_letter(
        database):
    """Whatever SQLite's table of characters has it for: a word that one
    stands against is held by the second index. And one with an ordinary
    quote, a dash or the sign of an euro against it is not, since the first
    holds it."""
    signs = [chr(code) for code in range(1, sys.maxunicode + 1)
             if not chr(code).isalnum() and not is_mark(chr(code))
             # Of what is for private use or not assigned one in a hundred.
             and (unicodedata.category(chr(code)) not in ("Cn", "Co", "Cs")
                  or not code % 101 and not 0xD800 <= code < 0xE000)]
    connection = database._connection
    connection.execute(f"CREATE VIRTUAL TABLE temp.each USING fts5 (text, "
                       f"{schema.TOKENIZE})")
    connection.execute("CREATE VIRTUAL TABLE temp.terms USING fts5vocab "
                       "(temp, each, row)")
    connection.execute("BEGIN")
    connection.executemany("INSERT INTO temp.each (rowid, text) VALUES (?, ?)",
                           enumerate(f"boat{sign}" for sign in signs))
    connection.execute("COMMIT")
    alone, = connection.execute("SELECT doc FROM temp.terms WHERE term = "
                                "'boat'").fetchone()
    assert 5_000 < alone < len(signs) - 5_000
    for number, in connection.execute(
            "SELECT rowid FROM temp.each EXCEPT SELECT rowid FROM temp.each "
            "WHERE each MATCH 'boat'"):
        for text in (f"boat{signs[number]}", f"{signs[number]}boat"):
            assert characters.indexed(text) == "boat \ue000", ascii(text)
    assert characters.indexed("\u201cboat\u201d\u2014\u20ac5\u2026") == ""
    assert characters.indexed("A boat \U0001f923 then a harbour\U0001f923"
                              ) == "harbour \ue000"


def test_so_it_is_with_every_mark_that_encloses(memory):
    """By Unicode, and not the keycap's alone. The digit is read as one, and
    what is on either side of it is no part of it, nor of each other."""
    marks = [chr(code) for code in range(sys.maxunicode + 1)
             if unicodedata.category(chr(code)) == "Me"]
    assert len(marks) == 13
    texts = [f"port5{each}{mark}star" for mark in marks
             for each in ("", "\ufe0f")]
    record(memory, *texts)
    for word in ("port", "5", "star"):
        assert sorted(_texts(memory.search_text(word))) == sorted(texts)
    for word in ("port5star", "5star", "portstar"):
        assert memory.search_text(word)["rows"] == []


def test_what_stands_after_a_nul_is_found_in_every_script(memory):
    text = f"a\x00 {TOKYO}\u99c5 harbour\x00\x00{WATER}"
    record(memory, text)
    for word in (TOKYO, "harbour", WATER):
        assert _texts(memory.search_text(word)) == [text]


@pytest.mark.parametrize("text, words", [
    # In another order, with something between, and across what divides.
    (MET_AT_TOKYO, ["\u4eac\u6771", KYOTO, "\u6628\u6771"]),
    ("\u6771\u306e\u4eac", [TOKYO]), ("\u6771 \u4eac", [TOKYO]),
    ("\u6771\u3002\u4eac", [TOKYO]), ("\u6771 boat \u4eac", [TOKYO]),
    ("\u6771-\u4eac", [TOKYO]),
    ("\u6771.\u4eac", [TOKYO]), (TOKYO + "-\u5927\u962a", ["\u4eac\u5927"]),
    # A paragraph's end, a line that ended in a space, and a line break
    # beside a word of another script.
    ("\u6771\n\n\u4eac", [TOKYO]), ("\u6771\r\n\r\n\u4eac", [TOKYO]),
    ("\u6771 \n\u4eac", [TOKYO]), ("\u6771\n\u3000\u4eac", [TOKYO]),
    ("iPhone\n\u3092", ["iphone\u3092"]), ("\u3092\niPhone", ["\u3092iphone"]),
    # The marks of Thai are part of its words.
    (WATER, [LEAD]), (LEAD, [WATER]),
    # The parts of a word of another script are no characters.
    (IN_2026_BOUGHT, ["202", "phone", "po", "2026\u6708", "j-pop\u3092"]),
    # Korean is written with spaces: a word there is found whole.
    ("\uc11c\uc6b8\uc5d0\uc11c \ub9cc\ub0ac\ub2e4", ["\uc11c\uc6b8"])])
def test_characters_that_do_not_stand_side_by_side_are_not_found(
        memory, text, words):
    record(memory, text)
    for each in words:
        assert memory.search_text(each)["rows"] == [], each


@pytest.mark.parametrize("word, others", [
    # Thai: good and to look; wood and not; a tiger, a shirt and a mat.
    ("\u0e14\u0e35", ["\u0e14\u0e39", "\u0e14\u0e39\u0e41\u0e25\u0e15"
                      "\u0e31\u0e27\u0e40\u0e2d\u0e07\u0e14\u0e49\u0e27"
                      "\u0e22"]),
    ("\u0e44\u0e21\u0e49", ["\u0e44\u0e21\u0e48", "\u0e44\u0e21\u0e48"
                            "\u0e40\u0e1b\u0e47\u0e19\u0e44\u0e23"]),
    ("\u0e40\u0e2a\u0e37\u0e2d", ["\u0e40\u0e2a\u0e37\u0e49\u0e2d",
                                  "\u0e40\u0e2a\u0e37\u0e48\u0e2d"]),
    # Lao: a year and a crab. Khmer: a place and a cupboard. Myanmar: fire
    # and dizzy.
    ("\u0e9b\u0eb5", ["\u0e9b\u0eb9"]), ("\u1791\u17b8", ["\u1791\u17bc"]),
    ("\u1019\u102e\u1038", ["\u1019\u1030\u1038"]),
    # Of the scripts with spaces, Hindi: a day and a gift, a waist and a
    # room. Bengali: a day and a gift. Tamil: a fish and a deer.
    ("\u0926\u093f\u0928", ["\u0926\u093e\u0928"]),
    ("\u0915\u092e\u0930", ["\u0915\u092e\u0930\u093e"]),
    # And a book and books, whose ending is another.
    ("\u0915\u093f\u0924\u093e\u092c", ["\u0915\u093f\u0924\u093e\u092c"
                                    "\u0947\u0902"]),
    ("\u09a6\u09bf\u09a8", ["\u09a6\u09be\u09a8"]),
    # The two signs of a nasal in Bengali, a ring and a bundle, and the dot
    # below there: a body and a pill, Canada and a raga. In Assamese, good and
    # molasses. In Odia the two signs of a nasal: yes, and the Hong of Hong
    # Kong. In Punjabi the dot that makes an s a sh: a breath and a king, and
    # a year and a shawl, with the dot after its vowel too.
    ("\u0986\u0982\u099f\u09bf", ["\u0986\u0981\u099f\u09bf"]),
    ("\u09ac\u09a1\u09bf", ["\u09ac\u09a1\u09bc\u09bf"]),
    ("\u0995\u09be\u09a8\u09be\u09a1\u09be",
     ["\u0995\u09be\u09a8\u09be\u09a1\u09bc\u09be"]),
    ("\u0997\u09c1\u09a1", ["\u0997\u09c1\u09a1\u09bc"]),
    ("\u0b39\u0b01", ["\u0b39\u0b02"]),
    ("\u0a38\u0a3e\u0a39", ["\u0a38\u0a3c\u0a3e\u0a39"]),
    ("\u0a38\u0a3e\u0a32", ["\u0a38\u0a3c\u0a3e\u0a32",
                            "\u0a38\u0a3e\u0a3c\u0a32"]),
    ("\u0bae\u0bc0\u0ba9\u0bcd", ["\u0bae\u0bbe\u0ba9\u0bcd"])])
def test_two_words_that_differ_in_their_marks_alone_are_not_one(
        memory, database, word, others):
    """The first index cannot tell them apart, so it is not asked."""
    ids = record(memory, word, *others)
    asked = database._connection.execute(
        "SELECT count(*) FROM messages_text WHERE messages_text MATCH ?",
        (f'"{word}"',)).fetchone()[0]
    assert asked == len(ids)
    assert [row["id"] for row in memory.search_text(word)["rows"]] == ids[:1]
    # Nor beside a word that it is asked for.
    record(memory, "harbour")
    assert sorted(_texts(memory.search_text(f"harbour {word}"))) == sorted(
        ["harbour", word])


def test_no_other_sign_of_these_scripts_is_taken_for_another():
    """By the names that Unicode gives them: in each script the second sign of
    a nasal is the first, or the dot below is none, as its table has it, and
    in none beside, but for Punjabi's sh, which has the dot; and Bengali's ng
    by itself is its sign. Every other character is itself."""
    first = {"BENGALI LETTER NGA": "BENGALI SIGN ANUSVARA",
             "DEVANAGARI SIGN CANDRABINDU": "DEVANAGARI SIGN ANUSVARA",
             "GURMUKHI TIPPI": "GURMUKHI SIGN BINDI",
             "GUJARATI SIGN CANDRABINDU": "GUJARATI SIGN ANUSVARA",
             "TELUGU SIGN CANDRABINDU": "TELUGU SIGN ANUSVARA",
             "TELUGU SIGN COMBINING CANDRABINDU ABOVE":
                 "TELUGU SIGN ANUSVARA",
             "TIBETAN SIGN SNA LDAN": "TIBETAN SIGN RJES SU NGA RO"}
    none = {"DEVANAGARI SIGN NUKTA", "GURMUKHI SIGN NUKTA",
            "GUJARATI SIGN NUKTA", "ORIYA SIGN NUKTA", "KANNADA SIGN NUKTA"}
    met = set()
    for code in (code for start, end, _ in characters.MARKED
                 for code in range(start, end + 1)):
        letters = []
        for each in unicodedata.normalize("NFKD", UNSEEN.sub(
                "", chr(code))).replace("\u09ce", "\u09a4\u09cd"):
            name = unicodedata.name(each, "")
            met.add(name)
            letters.append("" if name in none and code != 0x0A36 else
                           unicodedata.lookup(first[name]) if name in first
                           else each)
        assert characters.plain(chr(code)) == unicodedata.normalize(
            "NFC", "".join(letters)), hex(code)
    assert {*first, *none} <= met


def _marked(first, last):
    """Two words of a script that differ in a mark alone, where it has marks
    that SQLite drops."""
    held = [chr(code) for code in range(first, last + 1)]
    letters = [each for each in held if each.isalpha() and not is_mark(each)]
    marks = [each for each in held if is_mark(each)
             and characters.plain(each) == each]
    return [letters[0] + mark for mark in marks[:2]]


@pytest.mark.parametrize("script", [
    *(script for script in characters.SCRIPTS
      if len(_marked(*script[:2])) > 1),
    # Each block of the others: a block has as many characters.
    *((block, block + 0x7F, hex(block)) for first, last, _ in
      characters.MARKED for block in range(first, last + 1, 0x80))],
    ids=lambda script: script[2])
def test_so_it_is_in_each_script_that_has_marks(memory, script):
    one, other = _marked(*script[:2])
    record(memory, one, other)
    for word in (one, other):
        assert _texts(memory.search_text(word)) == [word]


@pytest.mark.parametrize("word, other", [
    # Hindi, before a nasal: a birth, food, and good sense, which is not
    # consent either; at a word's end; before y, a grain and a bang, and
    # equality; and m before s, games. A nasal that has its vowel.
    ("\u091c\u0928\u094d\u092e", "\u091c\u0902\u092e"),
    ("\u0905\u0928\u094d\u0928", "\u0905\u0902\u0928"),
    ("\u0938\u0928\u094d\u092e\u0924\u093f", "\u0938\u0902\u092e\u0924\u093f"),
    ("\u0938\u0928\u094d\u092e\u0924\u093f",
     "\u0938\u092e\u094d\u092e\u0924\u093f"),
    ("\u0938\u0928\u094d", "\u0938\u0902"),
    ("\u0927\u093e\u0928\u094d\u092f", "\u0927\u093e\u0902\u092f"),
    ("\u0938\u093e\u092e\u094d\u092f", "\u0938\u093e\u0902\u092f"),
    ("\u0917\u0947\u092e\u094d\u0938", "\u0917\u0947\u0902\u0938"),
    ("\u0938\u0928\u0926", "\u0938\u0902\u0926"),
    # Gujarati, equality and evening. Bengali, an aunt and a ring. Telugu,
    # to appear and to tremble. Kannada, a gift.
    ("\u0ab8\u0abe\u0aae\u0acd\u0aaf", "\u0ab8\u0abe\u0a82\u0aaf"),
    ("\u0986\u09a8\u09cd\u099f\u09bf", "\u0986\u0982\u099f\u09bf"),
    ("\u0c15\u0c28\u0c4d\u0c2a\u0c3f\u0c02\u0c1a\u0c41",
     "\u0c15\u0c02\u0c2a\u0c3f\u0c02\u0c1a\u0c41"),
    ("\u0c95\u0cbe\u0ca3\u0ccd\u0c95\u0cc6", "\u0c95\u0cbe\u0c82\u0c95\u0cc6"),
    # Punjabi, them; and Tamil, a guild, which has no such sign.
    ("\u0a09\u0a28\u0a4d\u0a39\u0a3e\u0a02", "\u0a09\u0a02\u0a39\u0a3e\u0a02"),
    ("\u0b9a\u0b99\u0bcd\u0b95\u0bae\u0bcd", "\u0b9a\u0b82\u0b95\u0bae\u0bcd"),
    # Malayalam: he, in either spelling, is not to him.
    ("\u0d05\u0d35\u0d7b", "\u0d05\u0d35\u0d28\u0d4d"),
    ("\u0d05\u0d35\u0d28\u0d4d\u200d", "\u0d05\u0d35\u0d28\u0d4d"),
    ("\u0d06\u0d7c", "\u0d06\u0d30\u0d4d")])
def test_a_consonant_that_is_no_sign_is_not_taken_for_one(memory, word,
                                                          other):
    record(memory, word, other)
    for each in (word, other):
        assert _texts(memory.search_text(each)) == [each]


def test_which_nasal_is_the_sign_of_one_and_before_what():
    """Every nasal of every script before every consonant of it. The scripts
    of India have their consonants in the same places of their blocks: five
    rows of five, whose last is the nasal, y, and eight others."""
    rows = {nasal: {*range(nasal - 4, nasal)}
            for nasal in (0x19, 0x1E, 0x23, 0x28, 0x2E)}
    # n before all but y and a nasal, that with a dot below among them, and m
    # before v and h.
    wide = {**rows, 0x28: {*range(0x15, 0x3A)} - {*rows, 0x29, 0x2F},
            0x2E: rows[0x2E] | {0x35, 0x39}}
    for block, signs in ((0x0900, wide),
                         (0x0980, {0x19: {*range(0x15, 0x3A)}}),
                         (0x0A00, {}), (0x0A80, wide), (0x0B00, rows),
                         (0x0B80, {}), (0x0C00, rows), (0x0C80, rows),
                         (0x0D00, rows)):
        sign, mark = chr(block + 0x02), chr(block + 0x4D)
        for nasal in rows:
            for other in range(0x15, 0x3A):
                letter, after = chr(block + nasal), chr(block + other)
                if "" in (unicodedata.name(letter, ""),
                          unicodedata.name(after, "")):
                    continue
                assert characters.plain(letter + mark + after) == (
                    sign if other in signs.get(nasal, ()) else letter + mark
                    ) + characters.plain(after), ascii(letter + mark + after)
    # Sinhala has them in others.
    rows = {nasal: {*range(nasal - 4, nasal)}
            for nasal in (0x0D9E, 0x0DA4, 0x0DAB, 0x0DB1, 0x0DB8)}
    rows[0x0DB1] = {*range(0x0D9A, 0x0DC7)} - {
        *rows, 0x0D9F, 0x0DA5, 0x0DA6, 0x0DAC, 0x0DB3, 0x0DB9, 0x0DBA}
    for nasal, before in rows.items():
        for other in range(0x0D9A, 0x0DC7):
            if unicodedata.name(chr(other), ""):
                dead = f"{chr(nasal)}\u0dca"
                assert characters.plain(dead + chr(other)) == (
                    "\u0d82" if other in before else dead) + chr(other), \
                    hex(other)


def test_the_plain_form_of_a_plain_form_is_itself():
    """Though one rule makes what another looks for: of every five of these
    characters, with what shows nothing among them."""
    for held in ("\u0999\u09a4\u09cd\u09ce\u0995\u0982\u200d",
                 "\u0d15\u0d19\u0d28\u0d4d\u0d7b\u0d7f\u0d7c\u0d31\u200d",
                 "\u0928\u092e\u094d\u0926\u092c\u0901\u0902\u093c\u200c",
                 "\u0a38\u0a36\u0a16\u0a3f\u0a70\u0a3c\u0a4d\u200d"):
        for word in map("".join, product(held, repeat=5)):
            form = characters.plain(word)
            assert characters.plain(form) == form, ascii(word)
            # And each of its characters has its place in the word.
            assert len(characters._places(word)) == len(form), ascii(word)


def test_the_dot_of_punjabis_sh_is_read_after_any_vowel():
    """And after the sign of a nasal, by itself and behind a vowel's: each is
    the sh with its dot where it belongs, and no s."""
    vowels = [chr(code) for code in range(0x0A00, 0x0A80) if unicodedata.name(
        chr(code), "").startswith("GURMUKHI VOWEL SIGN")]
    assert len(vowels) == 9
    for signs in ("\u0a02", "\u0a70", *vowels, *(
            vowel + nasal for vowel in vowels for nasal in "\u0a02\u0a70")):
        late, right, none = (characters.plain(f"\u0a38{each}\u0a32") for each
                             in (f"{signs}\u0a3c", f"\u0a3c{signs}", signs))
        assert late == right != none, ascii(signs)


def test_a_word_with_marks_for_vowels_is_found_whole(memory, database):
    """Where words have spaces between them one is not found inside another,
    and each letter, digit and mark is a part of its word."""
    record(memory, "\u0915\u092e\u0930\u093e, \u0926\u093f\u0928-\u0930\u093e"
                   "\u0924 2026\u092e\u0947\u0902", "\u0928\u092f\u093e \u0915"
                   "\u092e")
    for word, count in (("\u0915\u092e", 1), ("\u0930\u093e", 0),
                        ("\u0930\u093e\u0924", 1),
                        ("\u0926\u093f\u0928-\u0930\u093e\u0924", 1),
                        ("\u0915\u092e\u0930\u093e", 1),
                        ("2026\u092e\u0947\u0902", 1)):
        assert len(memory.search_text(word)["rows"]) == count, word
    connection = database._connection
    connection.execute(f"CREATE VIRTUAL TABLE temp.each USING fts5 (text, "
                       f"{characters.TOKENIZE})")
    connection.execute("CREATE VIRTUAL TABLE temp.terms USING fts5vocab "
                       "(temp, each, instance)")
    held = [characters.plain(f"\u0915{chr(code)}")
            for first, last, _ in characters.MARKED
            for code in range(first, last + 1)
            if chr(code).isalnum() or is_mark(chr(code))]
    connection.executemany("INSERT INTO temp.each (rowid, text) VALUES (?, "
                           "?)", enumerate(held))
    assert connection.execute("SELECT doc, term FROM temp.terms ORDER BY "
                              "doc").fetchall() == list(enumerate(held))
    assert len(held) > 1_000


def test_the_part_given_holds_the_word_and_not_one_like_it(memory):
    """To look, early in a long text, and good, late in it."""
    filler = "\u0e01" * 2_000
    record(memory, f"{filler}\u0e14\u0e39{filler}\u0e14\u0e35{filler}")
    [row] = memory.search_text("\u0e14\u0e35")["rows"]
    assert "\u0e14\u0e35" in row["text"] and "\u0e14\u0e39" not in row["text"]


def test_a_row_stands_at_the_better_of_its_two_places_and_once(memory):
    """Of a word that is looked for in both indexes: the first finds it by
    itself, and the second inside a run. The two rankings are taken in turn,
    the first index first."""
    alone = ["boat", "boat a", "boat a b"]
    inside = ["boat\u99c5" + "\u3067" * more for more in range(1, 4)]
    # The last of the first index, and the best of the second.
    both = "boat and a long way down the coast to boat\u99c5"
    ids = dict(zip([*alone, *inside, both],
                   record(memory, *alone, *inside, both), strict=True))
    assert [row["id"] for row in memory.search_text("boat")["rows"]] == [
        ids[each] for each in (alone[0], both, alone[1], inside[0], alone[2],
                               inside[1], inside[2])]


def test_a_word_of_such_a_script_is_ranked_by_the_second_index(memory,
                                                               database):
    """And by it alone, though the first holds the word by itself."""
    record(memory, TOKYO, TOKYO + "\u99c5\u3067", TOKYO + " a b", TOKYO * 2,
           "a boat")
    ranked = [f"message:{number}" for number, in database._connection.execute(
        "SELECT rowid FROM messages_characters WHERE messages_characters "
        "MATCH ? ORDER BY rank, rowid DESC", (f'"{" ".join(TOKYO)}"',))]
    assert [row["id"] for row in memory.search_text(TOKYO)["rows"]] == \
        ranked and len(ranked) == 4


@pytest.mark.parametrize("first, second, ranking", [
    ([], [], []), ([3, 1, 2], [], [3, 1, 2]), ([], [3, 1, 2], [3, 1, 2]),
    ([1, 2, 3], [4, 5, 6], [1, 4, 2, 5, 3, 6]),
    ([1, 2, 3], [3, 2, 1], [1, 3, 2]), ([1, 2], [1, 2, 3], [1, 2, 3]),
    ([5, 6, 7, 8], [8], [5, 8, 6, 7]), ([1], [9, 8, 7, 1], [1, 9, 8, 7])])
def test_two_rankings_make_one(first, second, ranking):
    assert search.merged(first, second) == ranking


def test_every_row_of_two_indexes_is_given_once_over_the_pages(memory):
    ids = record(memory, *[TOKYO + " a" * (place % 7) if place % 2 else
                           "\u3067" * (place % 5) + TOKYO + "\u99c5"
                           for place in range(70)])
    rows = [row["id"] for page in _pages(memory, TOKYO)
            for row in page["rows"]]
    assert len(rows) == 70 and set(rows) == set(ids)


def test_an_english_search_is_ranked_as_the_first_index_ranks_it(memory,
                                                                 database):
    """What the second index holds of the memory moves nothing."""
    record(memory, "harbour and a boat, a long way down the coast",
           MET_AT_TOKYO, "a harbour", "harbour harbour boat", BRING_WATER,
           "a harbour", "the boat", "nothing")
    ranked = [f"message:{number}" for number, in database._connection.execute(
        "SELECT rowid FROM messages_text WHERE messages_text MATCH "
        "'harbour OR boat' ORDER BY rank, rowid DESC")]
    assert [row["id"] for row in memory.search_text("harbour boat")["rows"]
            ] == ranked and len(ranked) == 5


@pytest.mark.parametrize("before, after", [
    (0, 3_000), (3_000, 0), (3_000, 3_000), (200_000, 10_000)])
def test_a_long_text_without_one_space_is_given_round_its_word(
        memory, before, after):
    text = "\u3042" * before + TOKYO + "\u3044" * after
    record(memory, text)
    [row] = memory.search_text(TOKYO)["rows"]
    part = row["text"]
    assert row["cut"] is True and len(part) == 800
    assert part in text and TOKYO in part
    if before == after:
        left, right = part.split(TOKYO)
        assert abs(len(left) - len(right)) <= 1


def test_the_part_is_round_the_words_of_both_forms(memory):
    """A word of the first index and one inside a run, near each other: the
    part holds both, though each stands by itself elsewhere."""
    filler = "\u3042" * 1_500
    between = "\u3044" * 300
    text = f"{filler} boat {between}{TOKYO}\u99c5 {filler}"
    record(memory, text)
    [row] = memory.search_text(f"boat {TOKYO}")["rows"]
    assert "boat" in row["text"] and TOKYO in row["text"]


def test_the_words_of_both_forms_are_marked_in_the_part_given(database):
    """Each by the index that finds it, in the one part of the text."""
    text = f"A boat to {TOKYO}\u99c5"
    [places] = database.places([text], ["boat", TOKYO], 800, 60,
                               lambda: False)
    assert places == [(2, 6), (10, 12)]


def test_the_part_given_is_the_first_indexs_best_where_it_has_one(database):
    """Of a text that holds the words far apart, whichever comes first."""
    for order in (1, -1):
        held = ["the boat", f"{TOKYO}\u99c5"][::order]
        text = f"{held[0]} {'left ' * 1_000}{held[1]}"
        [[place]] = database.places([text], [TOKYO, "boat"], 800, 60,
                                    lambda: False)
        assert text[slice(*place)] == "boat"


def test_where_a_word_stands_is_counted_in_the_text_as_it_is(database):
    """And not in its composed form, which is shorter."""
    marks = "\u304b\u3099" * 100
    text = f"{marks}{TOKYO}\u99c5\u306f\u3099{marks}"
    [[place]] = database.places([text], [TOKYO], 800, 60, lambda: False)
    assert place == (200, 202)
    [[place]] = database.places([text], ["\u3070"], 800, 60, lambda: False)
    assert text[slice(*place)] == "\u306f\u3099"
    # Nor from where its own word begins.
    text = f"The boat, {TOKYO}\u99c5"
    [[place]] = database.places([text], [TOKYO], 800, 60, lambda: False)
    assert place == (10, 12)


def test_every_character_of_these_scripts_is_a_token_of_its_own(database):
    """Each letter, digit and mark, by the tokenizer of the second index:
    none is dropped, and none is taken for another."""
    held = [chr(code) for first, last, _ in characters.SCRIPTS
            for code in range(first, last + 1)
            if chr(code).isalnum() or is_mark(chr(code))]
    assert len(held) > 90_000
    for sample in (held[:3_000], held[3_000::97]):
        with database.writing() as unit:
            unit.connection.execute(
                f"CREATE VIRTUAL TABLE temp.each USING fts5 (text, "
                f"{characters.TOKENIZE})")
            unit.connection.execute("CREATE VIRTUAL TABLE temp.terms USING "
                                    "fts5vocab (temp, each, instance)")
            unit.connection.executemany(
                "INSERT INTO temp.each (rowid, text) VALUES (?, ?)",
                enumerate(sample))
            terms = unit.connection.execute(
                "SELECT doc, term FROM temp.terms ORDER BY doc").fetchall()
            unit.connection.execute("DROP TABLE temp.terms")
            unit.connection.execute("DROP TABLE temp.each")
        assert terms == list(enumerate(sample))


@pytest.mark.parametrize("character", [
    "\u4e00", "\u3007", "\u3005", "\u3042", "\u30a2", "\u30fc", "\uff71",
    "\u3105", "\ua000", "\u0e01", "\u0e81", "\u1000", "\uaa60", "\u1780",
    "\u1950", "\u1980", "\u1a20", "\uaa80", "\U00011700", "\U00020000",
    "\U00030000", "\U0001b001", "\u31a0", "\u31f0", "\u3400", "\ua9e0"])
def test_each_script_written_without_spaces_is_one_of_the_table(character):
    assert characters.served(character)
    held = characters.plain(character)
    assert characters.indexed(f"a{character}{character}b").split(" ")[:4] == \
        ["a", held, held, "b"]


def test_what_unicode_added_last_is_in_the_table():
    """Whether this Python knows it or not, which Unicode 16 brought."""
    assert characters.served("\U000116d0")


def test_the_second_index_holds_the_words_with_such_a_character_alone():
    """Each such character by itself, every other stretch whole, and a
    divider after each word."""
    divider = "\ue000"
    assert characters.indexed(f"The boat: {IN_2026_BOUGHT}, she said") == (
        f"\u6771 \u4eac 2026 \u5e74 \u306b iPhone \u3092 \u8cb7 \u3063 "
        f"\u305f {divider} J-POP \u304c 3.5 \u30ad \u30ed {divider}")
    assert characters.looked_for("well-known") == "well-known"


@pytest.mark.parametrize("text", [
    "The harbour, 2026", "\uc11c\uc6b8\uc5d0\uc11c",
    "\u05e9\u05dc\u05d5\u05dd", "\u0645\u06cc\u062e",
    "\u041f\u0440\u0438\u0432\u0435\u0442", "\u3001\u3002", "caf\xe9", ""])
def test_the_second_index_holds_nothing_of_the_other_scripts(text):
    assert characters.indexed(text) == ""


def test_but_a_word_in_another_form_than_its_plain_one():
    """Which the first index holds as it is written."""
    assert characters.indexed(
        "An \uff29\uff30 address, cafe\u0301, a har\xadbour") == \
        "IP \ue000 caf\xe9 \ue000 harbour \ue000"
    # A form with a space in it, or a bracket, is as many tokens.
    assert characters.indexed("\ufc5e") == "\u064c\u0651 \ue000"
    assert characters.indexed("\u7b2c\u3220\u7ae0").split(" ")[2] == "\u4e00"


# The episodes, by their text and by the names that they mention.

def test_an_episode_is_a_row_with_its_day_and_what_it_mentions(memory,
                                                               database):
    record(memory, "a", time="2026-12-07T02:00:00.000+08:00")
    told(database, "The user took the ferry.", said_by="agent",
         mentions=("the Petrel",), mentions_only=("Lisbon",))
    told(database, "The user slept.")
    row = {"id": "episode:1", "day": "2026-12-06", "said_by": "agent",
           "text": "The user took the ferry.",
           "mentions": named("the Petrel", "Lisbon"), "cut": False,
           "beginning": False, "stale": False}
    for words in ("ferries", "PETREL", "the-petrel", "lisbon ferry"):
        assert memory.search_text(words) == {"rows": [row], "next": None}
    [slept] = memory.search_text("slept")["rows"]
    assert slept["mentions"] == []


@pytest.mark.parametrize("text, mention, words", [
    ("The user took the ferry.", "the Petrel", ["petrel", "Petrel's"]),
    ("The user read the book.", "Caf\xe9 Lumi\xe8re", ["lumiere", "CAFE"]),
    ("Boku wa hon o yonda.", MET_AT_TOKYO, [TOKYO, "\u99c5"]),
    (BRING_WATER, f"{TOKYO}\u99c5", [TOKYO, f"{TOKYO}\u99c5"]),
    ("\u8239\u306b\u4e57\u3063\u305f", "\u30e9\u30fc\u30e1\u30f3\u4e8c\u90ce",
     ["\u4e8c\u90ce", "\uff97\uff70\uff92\uff9d"])])
def test_an_episode_is_found_by_a_mention_that_its_text_does_not_hold(
        memory, database, text, mention, words):
    """And its match gives the name, so that a reader sees why."""
    record(memory, "a")
    told(database, text, mentions=("Oslo", mention))
    told(database, text, mentions=("Oslo",))
    for word in words:
        [row] = memory.search_text(word)["rows"]
        assert (row["id"], row["mentions"]) == ("episode:1",
                                                named("Oslo", mention))


def test_an_episode_in_a_script_without_spaces_is_found_by_its_words(
        memory, database):
    record(memory, "a")
    told(database, MET_AT_TOKYO)
    told(database, BRING_WATER)
    for word, number in ((TOKYO, 1), ("\u4f1a\u3063\u305f", 1), (WATER, 2)):
        [row] = memory.search_text(word)["rows"]
        assert row["id"] == f"episode:{number}"
    assert memory.search_text(LEAD)["rows"] == []


@pytest.mark.parametrize("text, mentions, across, within", [
    ("They met.", ["Old Petrel", "harbour house"], "petrel-harbour",
     "old-petrel"),
    ("They met.", ["\u6771", "\u4eac\u90fd"], TOKYO, KYOTO),
    ("They met.", ["\u65e5\u6771", "\u4eac"], TOKYO, "\u65e5\u6771"),
    # Nor by one that begins in the text and ends in a name.
    ("They saw the old", ["Petrel"], "old-petrel", "the-old"),
    ("\u6628\u65e5\u306f\u6771", ["\u4eac"], TOKYO, "\u6628\u65e5")])
def test_no_word_is_found_that_begins_in_one_name_and_ends_in_the_next(
        memory, database, text, mentions, across, within):
    record(memory, "a")
    told(database, text, mentions=mentions)
    assert memory.search_text(across)["rows"] == []
    assert len(memory.search_text(within)["rows"]) == 1


def test_an_episode_is_found_by_what_it_said_that_a_thing_is(memory,
                                                             database):
    """And no other is that only names it, though its row says the same. In a
    script without spaces a character of the words finds it."""
    record(memory, "a", "b")
    told(database, "Ines took the Petrel.", mentions=("Oslo", "the Petrel"),
         things={"the Petrel": "an old ferry"})
    told(database, "The Petrel was late.", messages=(2,),
         mentions=("the Petrel", "Rex"), things={"Rex": MET_AT_TOKYO})
    for word, id in (("ferries", "episode:1"), ("OLD ferry", "episode:1"),
                     (TOKYO, "episode:2"), ("\u99c5", "episode:2")):
        [row] = memory.search_text(word)["rows"]
        assert (row["id"], row["beginning"]) == (id, False)
        assert ("the Petrel", "an old ferry") in [
            (each["name"], each["what"]) for each in row["mentions"]]


@pytest.mark.parametrize("mentions, things, across, within", [
    (["the Petrel", "Rex"], {"the Petrel": "ferry line"}, "petrel-ferry",
     "ferry-line"),
    (["the Petrel", "Rex"], {"the Petrel": "ferry"}, "ferry-rex",
     "the-petrel"),
    (["\u6771", "\u5927\u962a"], {"\u6771": "\u4eac\u90fd"}, TOKYO, KYOTO),
    (["\u5927\u962a", "\u4eac"], {"\u5927\u962a": "\u65e5\u6771"}, TOKYO,
     "\u65e5\u6771")])
def test_no_word_begins_in_a_name_and_ends_in_what_it_is_nor_the_other_way(
        memory, database, mentions, things, across, within):
    record(memory, "a")
    told(database, "They met.", mentions=mentions, things=things)
    assert memory.search_text(across)["rows"] == []
    assert len(memory.search_text(within)["rows"]) == 1


def test_an_event_is_found_by_what_its_episodes_said_that_a_thing_is(
        memory, database):
    record(memory, "a", "b")
    told(database, mentions=("the Petrel",),
         things={"the Petrel": "a ferry"})
    told(database, messages=(2,), mentions=("the Petrel",))
    joined(database, "episode:1", "episode:2", text="The Petrel was late.")
    [row] = memory.search_text("ferry")["rows"]
    assert (row["id"], row["beginning"]) == ("event:1", True)
    assert row["mentions"] == named(("the Petrel", "a ferry"))


def test_the_best_episode_is_first_and_the_newest_among_equals(memory,
                                                               database):
    record(memory, "a")
    for text in ("A harbour and a boat, a long way down the coast.",
                 "A harbour.", "A harbour.", "Nothing."):
        told(database, text)
    told(database, "Nothing.", mentions=("harbour",))
    assert [row["id"][-1] for row in memory.search_text("harbour")["rows"]
            ] == ["5", "3", "2", "1"]


def _of_three(memory, database, messages, moments, episodes):
    """As many of each kind that a search for harbour finds, and the ID of
    each in the order that its kind is ranked in."""
    ranked = _both(memory, messages, moments)
    for _ in range(episodes):
        told(database, "harbour")
    return (*ranked, [f"episode:{number}"
                      for number in range(episodes, 0, -1)])


@pytest.mark.parametrize("counts", [(40, 30, 35), (2, 3, 70), (70, 0, 2),
                                    (10, 10, 10), (10, 10, 11)])
def test_a_page_takes_one_of_three_kinds_in_turn(memory, database, counts):
    """Over all the pages, each match once."""
    ranked = _of_three(memory, database, *counts)
    in_turn = [each for turn in zip_longest(*ranked) for each in turn if each]
    pages = _pages(memory, "harbour")
    assert [row["id"] for page in pages for row in page["rows"]] == in_turn
    assert all(len(page["rows"]) == 30 for page in pages[:-1])
    assert {row["id"].split(":")[0]: row["mentions"]
            for page in pages for row in page["rows"]} == {
        kind: value for (kind, value), count in zip(
            (("message", None), ("moment", None), ("episode", [])), counts,
            strict=True) if count}


def test_an_episode_written_between_two_pages_is_not_given(memory, database):
    ranked = _of_three(memory, database, 15, 5, 25)
    first = memory.search_text("harbour")
    told(database, "harbour harbour harbour")
    second = memory.search_text("harbour", cursor=first["next"])
    assert sorted(row["id"] for row in first["rows"] + second["rows"]) == \
        sorted(sum(ranked, []))


def test_the_episodes_move_nothing_of_a_search_of_messages(memory, database):
    """Its order, its rows and its pages are as they were before there was
    one."""
    record(memory, "harbour and a boat, a long way down the coast",
           "a harbour", "harbour harbour boat", "a harbour", "the boat")
    asked = {"words": "harbour boat", "kinds": ["message"]}
    before = memory.search_text(**asked)
    for _ in range(40):
        told(database, "harbour boat", mentions=("harbour", "boat"))
    assert memory.search_text(**asked) == before
    assert [row["id"][-1] for row in before["rows"]] == ["3", "5", "4", "2",
                                                         "1"]


def test_the_kinds_narrow_a_search_to_its_episodes(memory, database):
    ranked = _of_three(memory, database, 3, 3, 3)
    page = memory.search_text("harbour", ["episode"])
    assert [row["id"] for row in page["rows"]] == ranked[2]
    page = memory.search_text("harbour", ["episode", "message"])
    assert [row["id"] for row in page["rows"]] == [
        each for turn in zip(ranked[0], ranked[2], strict=True)
        for each in turn]


def test_the_largest_match_there_can_be_is_given_whole(memory, database):
    """With twelve names of two hundred characters, and beside each what it is
    in a hundred, each written with two."""
    for sender in ("user", "agent"):
        memory.record_message(**said(sender, "a", sender=sender,
                                     name="\x01" * 200))
    person(database, '"' * 200)
    names = [f"{place:02}" + '"' * 198 for place in range(12)]
    things = dict.fromkeys(names, "\\" * 100)
    for _ in range(12):
        told(database, "harbour " + "\\" * 492, about=(), mentions=names,
             things=things)
    pages = _pages(memory, "harbour")
    assert [len(page["rows"]) for page in pages] == [3, 3, 3, 3]
    assert size_of(pages[0]) > 25_000
    for page in pages:
        assert size_of(page) <= limits.RESULT
        for row in page["rows"]:
            assert row["mentions"] == named(*things.items())
            assert row["cut"] is False
            assert len(row["text"]) == 500


# The events, by their own text and by their episodes.

def _found(memory, words, *kinds):
    return [row["id"] for row in memory.search_text(
        words, kinds or ("event", "episode"))["rows"]]


def test_a_price_that_was_put_right_finds_its_event_and_is_not_given(
        memory, database):
    """An event is given by its own text alone, whichever of its records holds
    the words, and says by beginning that its text does not."""
    for day, text in ((7, "It cost me 600"), (8, "It was 850 after all")):
        memory.record_message(**said(text, text,
                                     time=f"2026-12-{day:02}T12:00:00Z"))
    told(database, "The boat cost Ines \xa3600.", messages=(1,),
         mentions=("the boat",))
    told(database, "The boat cost Ines \xa3850, and not \xa3600.",
         messages=(2,), mentions=("the Petrel",))
    joined(database, "episode:1", "episode:2",
           text="The boat cost Ines \xa3850.")
    row = {"id": "event:1", "day": "2026-12-08", "said_by": None,
           "text": "The boat cost Ines \xa3850.",
           "mentions": named("the boat", "the Petrel"), "cut": False,
           "beginning": False, "stale": False}
    kinds = ["event", "episode"]
    for words, beginning in (("850", False), ("boats", False), ("600", True),
                             ("petrel", True), ("600 850", False)):
        assert memory.search_text(words, kinds) == {
            "rows": [{**row, "beginning": beginning}], "next": None}


def test_a_word_finds_an_event_once_however_it_is_found(memory, database):
    """In its text alone, in one of its episodes alone, in several, and in
    both: it is one row, and no episode that it holds is another."""
    record(memory, "a")
    for text, first, second in (
            ("The harbour.", "One", "Two"), ("One.", "The harbour", "Two"),
            ("Two.", "The harbour", "A harbour"),
            ("A harbour.", "The harbour", "A harbour"), ("Three.", "a", "b")):
        joined(database, told(database, first), told(database, second),
               text=text)
    told(database, "A harbour.")
    rows = memory.search_text("harbour", ["event", "episode"])["rows"]
    assert sorted(row["id"] for row in rows) == [
        "episode:11", "event:1", "event:2", "event:3", "event:4"]
    assert {row["id"]: row["beginning"] for row in rows} == {
        "event:1": False, "event:2": True, "event:3": True, "event:4": False,
        "episode:11": False}


def test_an_event_stands_at_the_best_of_its_places(memory, database):
    """Among the events found by their own text, and among those found by an
    episode; of equals the text goes first, and then the newest."""
    record(memory, "a")
    padding = "and a boat, a long way down the coast"
    for text, first in (
            ("One.", f"A harbour {padding}."), (f"A harbour {padding}.",
                                                "Harbour, harbour."),
            ("Harbour, harbour.", "Two"), ("A harbour.", "Two"),
            ("Three.", "Harbour."), ("Four.", "Harbour.")):
        joined(database, told(database, first), told(database, "Nothing."),
               text=text)
    # By their text 3, 4, 2, and by an episode 2, 6, 5, 1.
    assert _found(memory, "harbour") == ["event:3", "event:2", "event:4",
                                         "event:6", "event:5", "event:1"]
    # It is the best of an event's episodes that counts, and not the worst.
    joined(database, told(database, "Harbour, harbour, harbour, harbour."),
           told(database, f"A harbour {padding}, and {padding}."),
           text="Five.")
    assert _found(memory, "harbour")[:3] == ["event:3", "event:7", "event:4"]


def test_an_event_is_searched_as_it_is_now(memory, database):
    """By both indexes: neither by the text of the version before, nor by an
    episode that it has let go, which is loose and is found by itself."""
    record(memory, "a")
    joined(database, told(database, "One"), told(database, "Two"),
           text=f"The harbour, {MET_AT_TOKYO}")
    joined(database, told(database, f"A ferry {BRING_WATER}"),
           event="event:1", text=f"A boat {KYOTO}\u3078")
    for gone in ("harbour", TOKYO):
        assert _found(memory, gone) == []
    for there in ("boat", KYOTO, "\u4eac", "ferry", WATER):
        assert _found(memory, there) == ["event:1"]
    with database.writing() as unit:
        unit.add_event(1, 3, replace(unit.event(1), episodes=(1, 2)),
                       replace(MAKING, source=2))
    assert _found(memory, "ferry") == _found(memory, WATER) == ["episode:3"]


def test_the_part_given_of_a_long_event_is_round_the_words(memory, database):
    """And the beginning where an episode alone holds them."""
    record(memory, "a")
    text = f"The {'left ' * 90}harbour {'right ' * 60}"[:-1]
    joined(database, told(database, "A ferry."), told(database), text=text)
    [row] = memory.search_text("harbour", ["event"])["rows"]
    assert "harbour" in row["text"] and row["text"] in text
    assert (row["cut"], row["beginning"]) == (True, False)
    [row] = memory.search_text("ferry", ["event"])["rows"]
    assert text.startswith(row["text"]) and 700 < len(row["text"]) <= 800
    assert (row["cut"], row["beginning"]) == (True, True)


def test_the_kinds_event_and_episode_have_nothing_in_common(memory,
                                                            database):
    record(memory, "harbour")
    memory.keep_moment("harbour", "Why")
    for _ in range(3):
        told(database, "harbour")
    joined(database, "episode:1", "episode:2", text="harbour")
    for kind, found in (("message", ["message:1"]), ("moment", ["moment:1"]),
                        ("event", ["event:1"]), ("episode", ["episode:3"])):
        assert _found(memory, "harbour", kind) == found
    assert _found(memory, "harbour", *KINDS) == ["message:1", "moment:1",
                                                 "event:1", "episode:3"]


@pytest.mark.parametrize("first, last, found", [
    ("2026-12-03", "2026-12-03", True), ("2026-12-09", None, True),
    ("2026-12-04", "2026-12-08", False), (None, "2026-10-31", False),
    ("2026-11-05", "2026-11-05", True), ("2020-01-01", "2020-01-01", False),
    (None, "2026-11-01", True), ("2026-12-10", None, False)])
def test_an_event_is_looked_for_in_its_own_days(memory, database, first,
                                                last, found):
    """Each on which it was told, whichever episode holds the word, and those
    of the time that its text tells of; not those that an episode does."""
    for place, day in enumerate((3, 9)):
        memory.record_message(**said(f"{place}", "a",
                                     time=f"2026-12-{day:02}T12:00:00Z"))
        told(database, "harbour" if day == 3 else "a",
             messages=(place + 1,), told_from="2020")
    joined(database, "episode:1", "episode:2", text="A ferry.",
           told_from="2026-11")
    for words in ("harbour", "ferry"):
        page = memory.search_text(words, ["event"], first, last)
        assert [row["id"] for row in page["rows"]] == ["event:1"] * found


def test_the_events_are_given_once_over_the_pages(memory, database):
    """In turn with the other kinds, whichever way each is found, and none
    that was made after the first page."""
    ranked = _of_three(memory, database, 40, 5, 36)
    for number in range(1, 73, 2):
        in_an_episode = number % 3
        joined(database, *(told(database, "harbour" if in_an_episode else "a")
                           for _ in range(2)),
               text="a" if in_an_episode == 1 else "harbour")
    first = memory.search_text("harbour")
    joined(database, *(told(database, "harbour") for _ in range(2)),
           text="harbour")
    pages = [first]
    while cursor := pages[-1]["next"]:
        pages.append(memory.search_text("harbour", cursor=cursor))
    given = [row["id"] for page in pages for row in page["rows"]]
    assert len(given) == len(set(given)) == 40 + 5 + 36 + 36
    kinds = [id.split(":")[0] for id in given]
    assert kinds[:8] == ["message", "moment", "event", "episode"] * 2
    for kind, each in zip(("message", "moment", "episode"), ranked,
                          strict=True):
        assert [id for id in given if id.startswith(kind)] == each


def test_the_largest_match_of_an_event_is_given_whole(memory, database):
    """With thirty of its names, each of two hundred characters, and what each
    is in a hundred."""
    record(memory, "a")
    names = [[f"{part}{place}" + '"' * 198 for place in range(9)]
             for part in range(4)]
    joined(database, *(told(database, '"' * 500, mentions=each,
                            things=dict.fromkeys(each, '"' * 100))
                       for each in names), text="harbour " + "\\" * 992)
    page = memory.search_text("harbour")
    [row] = page["rows"]
    assert row["mentions"] == named(*(
        (name, '"' * 100) for name in sum(names, [])[-30:]))
    assert 20_000 < size_of(page) <= limits.RESULT
    assert (len(row["text"]), row["cut"]) == (800, True)


# The moments among the messages.

def test_a_moment_is_a_row_with_the_day_it_was_kept(database):
    memory = Memory(database, lambda: 4, clock=lambda: datetime(
        2026, 12, 24, 19, 59, tzinfo=UTC))
    record(memory, "a", time="2026-12-07T18:15:00.000+08:00")
    memory.keep_moment("The harbour at noon", "She laughed")
    row = {"id": "moment:1", "day": "2026-12-24", "said_by": None,
           "text": "The harbour at noon\nShe laughed", "mentions": None,
           "cut": False, "beginning": False, "stale": False}
    for words in ("harbour", "laughing", "noon she"):
        assert memory.search_text(words) == {"rows": [row], "next": None}
    # 03:59 of the 25th by the newest message's clock is of the 24th.
    for days, found in (({"first_day": "2026-12-24"}, [row]),
                        ({"last_day": "2026-12-24"}, [row]),
                        ({"first_day": "2026-12-25"}, []),
                        ({"last_day": "2026-12-23"}, [])):
        assert memory.search_text("harbour", **days)["rows"] == found


def test_the_current_version_of_a_moment_alone_is_searched(memory):
    """By both indexes, and by each word of the one before no more."""
    memory.keep_moment(f"The harbour {MET_AT_TOKYO}", "First")
    memory.keep_moment(f"A boat {BRING_WATER}", f"Second {KYOTO}\u3078",
                       "moment:1")
    for gone in ("harbour", "first", TOKYO, "\u4f1a"):
        assert memory.search_text(gone)["rows"] == []
    for there in ("boat", "second", WATER, KYOTO):
        [row] = memory.search_text(there)["rows"]
        assert row["id"] == "moment:1"
        assert row["text"] == (f"A boat {BRING_WATER}\n"
                               f"Second {KYOTO}\u3078")


def test_no_word_is_found_across_what_and_note(memory):
    """Though they are given on two lines, and a line that is wrapped cuts
    no word."""
    memory.keep_moment("\u6771", "\u4eac")
    memory.keep_moment("\u6771\n\u4eac", "Why")
    assert [row["id"] for row in memory.search_text(TOKYO)["rows"]] == [
        "moment:2"]
    assert len(memory.search_text("\u4eac")["rows"]) == 2


def test_the_kinds_narrow_a_search_to_those_they_name(memory):
    record(memory, "harbour")
    memory.keep_moment("harbour", "Why")

    def found(*kinds):
        return [row["id"] for row in memory.search_text(
            "harbour", kinds)["rows"]]

    assert found("message") == ["message:1"]
    assert found("moment") == ["moment:1"]
    assert found("moment", "message") == found("message", "moment") == \
        ["message:1", "moment:1"]


def _both(memory, messages, moments):
    """As many messages and moments that a search for harbour finds, and the
    ID of each in the order that its kind is ranked in."""
    record(memory, *["harbour"] * messages)
    for place in range(moments):
        memory.keep_moment("harbour", f"{place:03}")
    return ([f"message:{number}" for number in range(messages, 0, -1)],
            [f"moment:{number}" for number in range(moments, 0, -1)])


@pytest.mark.parametrize("messages, moments", [
    (40, 30), (70, 3), (2, 30), (15, 15), (0, 30), (16, 15)])
def test_a_page_takes_one_of_each_kind_in_turn(memory, messages, moments):
    """Over all the pages as if they were one, until one kind has no more,
    and each match is given once."""
    ranked = _both(memory, messages, moments)
    in_turn = [each for pair in zip_longest(*ranked) for each in pair if each]
    pages = _pages(memory, "harbour")
    assert [row["id"] for page in pages for row in page["rows"]] == in_turn
    assert all(len(page["rows"]) == 30 for page in pages[:-1])


def test_a_page_goes_on_with_the_kind_whose_turn_it_is(memory):
    """Though the page before it ended in the middle of a turn, since its
    rows are long."""
    record(memory, *["harbour " + '"' * 720] * 50)
    for place in range(30):
        memory.keep_moment(f"harbour {place:03}", '"' * 299)
    pages = _pages(memory, "harbour")
    kinds = [row["id"].split(":")[0] for page in pages
             for row in page["rows"]]
    assert len(pages[0]["rows"]) == 27
    assert kinds == ["message", "moment"] * 30 + ["message"] * 20


def test_what_is_kept_between_two_pages_is_not_given(memory):
    ranked = _both(memory, 25, 10)
    first = memory.search_text("harbour")
    record(memory, "harbour at last")
    memory.keep_moment("harbour", "at last")
    second = memory.search_text("harbour", cursor=first["next"])
    assert sorted(row["id"] for row in first["rows"] + second["rows"]) == \
        sorted([*ranked[0], *ranked[1]])


def test_the_longest_cursor_of_each_search_has_its_room():
    assert longest(["message"]) == 84 and longest(KINDS) == 288


def _pages(memory, words, **asked):
    pages = [memory.search_text(words, **asked)]
    while pages[-1]["next"]:
        assert len(pages) < 20
        assert len(pages[-1]["next"]) <= LONGEST
        pages.append(memory.search_text(words, cursor=pages[-1]["next"],
                                        **asked))
    return pages


def test_every_match_is_given_once_thirty_a_page(memory):
    ids = record(memory, *["harbour"] * 61)
    pages = _pages(memory, "harbour")
    assert [len(page["rows"]) for page in pages] == [30, 30, 1]
    assert [row["id"] for page in pages for row in page["rows"]] == ids[::-1]


def test_a_page_that_is_just_full_has_none_after_it(memory):
    record(memory, *["harbour"] * 30)
    assert len(_pages(memory, "harbour")) == 1


def test_what_is_recorded_between_two_pages_is_not_given(memory):
    ids = record(memory, *["harbour"] * 40)
    first = memory.search_text("harbour")
    memory.record_message(**said("late", "harbour harbour harbour"))
    second = memory.search_text("harbour", cursor=first["next"])
    assert [row["id"] for row in first["rows"] + second["rows"]] == ids[::-1]
    assert second["next"] is None


@pytest.mark.parametrize("character", ["a ", '"', "\n", "\x01"])
def test_a_page_ends_before_the_row_that_would_pass_the_limit(memory,
                                                              character):
    """Measured as its JSON is written, with what that escapes."""
    count = 40
    record(memory, *["harbour " + character * 1_000] * count)
    pages = _pages(memory, "harbour")
    for page in pages:
        size = len(json.dumps(page, ensure_ascii=False,
                              separators=(",", ":")))
        assert size <= limits.RESULT == 32_000
        # One more of its rows would have passed it.
        assert page["next"] is None or len(page["rows"]) == 30 or \
            size + size // len(page["rows"]) > limits.RESULT - LONGEST
    ids = [row["id"] for page in pages for row in page["rows"]]
    assert len(set(ids)) == len(ids) == count


def test_a_cursor_goes_on_with_its_own_search_alone(memory):
    record(memory, *["harbour boat"] * 31)
    asked = {"words": "harbour", "first_day": "2026-12-01"}
    cursor = memory.search_text(**asked)["next"]
    assert len(memory.search_text(**asked, cursor=cursor)["rows"]) == 1
    for other in ({"words": "boat"}, {"first_day": "2026-12-02"},
                  {"last_day": "2026-12-30"}):
        with pytest.raises(Failure, match="cursor"):
            memory.search_text(**{**asked, **other}, cursor=cursor)


def test_a_damaged_cursor_is_an_invalid_argument(memory):
    record(memory, *["harbour"] * 31)
    cursor = memory.search_text("harbour")["next"]
    damaged = [cursor[:-4], cursor + "AAAA", cursor[4:], cursor.lower(), "a",
               "====", "caf\xe9", cursor + "\n"]
    damaged += [cursor[:place] + ("A" if cursor[place] != "A" else "B") +
                cursor[place + 1:] for place in range(len(cursor.rstrip("="))
                                                      - 1)]
    for each in damaged:
        with pytest.raises(Failure) as failure:
            memory.search_text("harbour", cursor=each)
        assert failure.value.kind == "invalid_argument"


def _forged(held, kinds):
    """A cursor that holds this, for a search for harbour in these kinds."""
    written = json.dumps(held, separators=(",", ":"))
    digest = cursors._digest(["harbour", kinds, None, None], written)
    return base64.urlsafe_b64encode(digest + written.encode()).decode()


@pytest.mark.parametrize("held", [
    [["episode", 1, 1]], [], [["message", 1, 1], ["episode", 1, 1]],
    [["message", -1, 0]], [["message", 1, 2 ** 63]], [["message", 1]],
    [[["message"], 1, 1]], {"message": [1, 1]}, 5, [["moment", 1, 1]],
    [["message", 1, 1], ["moment", 1, 1]]])
def test_a_forged_cursor_is_an_invalid_argument(memory, held):
    """Its digest is no secret, so what it holds is checked as well."""
    record(memory, "harbour")
    with pytest.raises(Failure) as failure:
        memory.search_text("harbour", ["message"],
                           cursor=_forged(held, ["message"]))
    assert failure.value.kind == "invalid_argument"


@pytest.mark.parametrize("held", [
    [["message", 1, 0]], [["moment", 1, 0]],
    [["message", 1, 0], ["moment", 1, 0]],
    [["message", 1, 0], ["moment", 1, 0], ["event", 1, 0]],
    [["message", 1, 0], ["moment", 1, 0], ["episode", 1, 0]],
    [["message", 1, 0], ["moment", 1, 0], ["event", 1, 0],
     ["episode", 1, -1]]])
def test_a_forged_cursor_of_every_kind_holds_each_of_them(memory, held):
    record(memory, "harbour")
    with pytest.raises(Failure) as failure:
        memory.search_text("harbour", cursor=_forged(held, sorted(KINDS)))
    assert failure.value.kind == "invalid_argument"


def test_a_forged_cursor_that_fits_gives_nothing_that_is_not_there(memory):
    record(memory, "harbour")
    most = 2 ** 63 - 1
    for given, count in ((0, 1), (1, 0), (most, 0)):
        page = memory.search_text("harbour", cursor=_forged(
            [[kind, most, given] for kind in KINDS], sorted(KINDS)))
        assert len(page["rows"]) == count and page["next"] is None


# The time it takes. Each bound is far below what a search takes that is not
# ended, and far above what one takes that is, on a machine that is busy too.

def test_a_read_that_takes_too_long_is_ended(memory, monkeypatch):
    record(memory, *[LONG_TEXT] * 4, "nothing")
    with monkeypatch.context() as patched:
        patched.setattr(limits, "READING", 0.2)
        began = time.monotonic()
        with pytest.raises(Failure, match="took too long") as failure:
            memory.search_text(SLOW_WORDS)
    assert failure.value.kind == "out_of_time"
    assert "Give fewer words" in failure.value.message
    assert time.monotonic() - began < 8
    # And the next is answered.
    assert _texts(memory.search_text("nothing")) == ["nothing"]


def test_with_no_time_for_the_parts_each_text_is_given_by_its_beginning(
        memory, database, monkeypatch):
    """Nothing that was found is lost for it, and what is short is given
    whole. The time is as long as that of the read before it, and its own: it
    alone is hurried here."""
    long = [f"{place} {'left ' * 20_000}harbour" for place in range(3)]
    record(memory, *long, "The harbour")
    monkeypatch.setattr(limits, "READING", 60)
    assert all("harbour" in text for text in _texts(
        memory.search_text("harbour")))
    places, looked = database.places, []

    def hurried(texts, words, most, seconds, gone):
        looked.append((len(texts), seconds, gone()))
        return places(texts, words, most, 0, gone)

    monkeypatch.setattr(database, "places", hurried)
    page = memory.search_text("harbour")
    assert looked == [(3, 60, False)] and page["next"] is None
    given = sorted(_texts(page))
    assert given[3] == "The harbour"
    for text, whole in zip(given, long, strict=False):
        assert whole.startswith(text) and 700 < len(text) <= 800
    for row in page["rows"]:
        assert row["cut"] is row["beginning"] is (row["text"] != given[3])


def test_what_was_placed_when_the_time_ran_out_is_given_round_its_words(
        memory, database, monkeypatch):
    """The best matches are, since they are looked in first, and the rest are
    given by their beginning."""
    long = [f"{'left ' * 1_000}{'harbour ' * times}" for times in (4, 3, 2, 1)]
    record(memory, *long)
    places = database.places

    def ended(texts, words, most, seconds, gone):
        yield from islice(places(texts, words, most, 60, gone), 2)
        raise OutOfTime

    monkeypatch.setattr(database, "places", ended)
    rows = memory.search_text("harbour")["rows"]
    assert [row["id"][-1] for row in rows] == ["1", "2", "3", "4"]
    assert ["harbour" in row["text"] for row in rows] == [
        not row["beginning"] for row in rows] == [True, True, False, False]
    assert all(row["cut"] for row in rows)


def test_the_places_in_each_text_are_given_as_they_are_found(database,
                                                             monkeypatch):
    """What ends the looking takes nothing back."""
    monkeypatch.setattr(driver, "_ASKED_EVERY", 0)
    gone = threading.Event()
    found = database.places(
        ["The harbour", "A harbour", f"{'left ' * 20_000}harbour"],
        ["harbour"], 800, 60, gone.is_set)
    assert next(found) == [(4, 11)] and next(found) == [(2, 9)]
    gone.set()
    with pytest.raises(OutOfTime):
        next(found)


def test_but_whoever_has_gone_meanwhile_is_given_nothing(memory, database,
                                                         monkeypatch):
    """Looking for the parts ends with its caller too. A slow machine is
    given a minute, and a fast one is asked at every look."""
    monkeypatch.setattr(limits, "READING", 60)
    monkeypatch.setattr(driver, "_ASKED_EVERY", 0)
    record(memory, *[f"{'left ' * 20_000}harbour"] * 3)
    places, gone = database.places, threading.Event()

    def leaving(*given):
        gone.set()
        return places(*given)

    monkeypatch.setattr(database, "places", leaving)
    with pytest.raises(Failure) as failure:
        memory.search_text("harbour", gone=gone.is_set)
    assert failure.value.kind == "out_of_time"


def test_a_read_has_three_seconds():
    assert limits.READING == 3


def test_looking_for_the_parts_has_three_seconds_of_its_own(memory, database,
                                                            monkeypatch):
    """Whatever the read before it took, and for all the texts of a page
    together."""
    record(memory, *["harbour " * 200] * 2)
    places, asked = database.places, []

    def told(texts, words, most, seconds, gone):
        asked.append((len(texts), seconds))
        return places(texts, words, most, seconds, gone)

    monkeypatch.setattr(database, "places", told)
    memory.search_text("harbour")
    assert asked == [(2, 3)]


def test_the_time_that_is_given_is_the_time_the_parts_take(database,
                                                           monkeypatch):
    """By the clock that is asked at every look, which is moved here."""
    late = [0]
    monkeypatch.setattr(driver, "time", SimpleNamespace(
        monotonic=lambda: late[0]))
    found = database.places([f"{'left ' * 20_000}harbour"] * 3, ["harbour"],
                            800, 3, lambda: False)
    for late[0] in (0, 2.9):
        assert next(found) == [(100_000, 100_007)]
    late[0] = 3
    with pytest.raises(OutOfTime):
        next(found)


def test_a_read_ends_once_its_caller_has_gone(memory, monkeypatch):
    record(memory, *[LONG_TEXT] * 4)
    monkeypatch.setattr(limits, "READING", 60)
    gone = threading.Event()
    threading.Timer(0.2, gone.set).start()
    began = time.monotonic()
    with pytest.raises(Failure) as failure:
        memory.search_text(SLOW_WORDS, gone=gone.is_set)
    assert failure.value.kind == "out_of_time"
    assert 0.1 < time.monotonic() - began < 8


@pytest.mark.parametrize("count", [1, 10])
def test_slow_searches_at_once_end_together_and_a_record_waits_for_one(
        memory, database, monkeypatch, count):
    """Each has its time from when it asked, so that the last waits no
    longer than the first, and what is recorded behind them goes before
    those that have not begun. One after another, ten would take ten times
    as long as one."""
    record(memory, *[LONG_TEXT] * 4)
    monkeypatch.setattr(limits, "READING", 0.5)
    under_way, ended = begun(database, monkeypatch), []

    def search():
        try:
            memory.search_text(SLOW_WORDS)
        except Failure as failure:
            ended.append(failure.kind)

    began = time.monotonic()
    searching = [threading.Thread(target=search) for _ in range(count)]
    for each in searching:
        each.start()
    assert under_way.wait(20)
    assert memory.record_message(**said("k", "Meanwhile"))["created"]
    recorded = time.monotonic() - began
    for each in searching:
        each.join()
    assert ended == ["out_of_time"] * count
    assert recorded < 4 and time.monotonic() - began < 4


def test_nothing_waits_while_the_parts_to_give_are_looked_for(
        memory, database, monkeypatch):
    record(memory, "harbour " * 200)
    looking, go_on, pages = threading.Event(), threading.Event(), []
    places = database.places

    def slow(*given):
        looking.set()
        assert go_on.wait(5)
        return places(*given)

    monkeypatch.setattr(database, "places", slow)
    searching = threading.Thread(
        target=lambda: pages.append(memory.search_text("harbour")))
    searching.start()
    assert looking.wait(5)
    assert memory.record_message(**said("k", "Meanwhile"))["created"]
    assert memory.read_message("message:2")["message"]["text"] == "Meanwhile"
    go_on.set()
    searching.join()
    assert pages[0]["rows"][0]["cut"] is True


def test_a_cursor_holds_nothing_of_what_was_searched_for(memory):
    record(memory, *["harbour"] * 31)
    held = base64.urlsafe_b64decode(memory.search_text("harbour")["next"])
    assert re.search(rb"harbour", held) is None
