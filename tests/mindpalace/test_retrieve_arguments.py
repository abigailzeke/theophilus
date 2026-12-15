"""retrieve's arguments, checked before the memory is read: exactly one of
entity, date, words and of, and before only with one; limit from 2 to 30,
30 by default; a value of another type a TypeError and the rest a
ValueError, each worded for the model that sent it; an ID of another form
refused, and one that no row has not found. Then each key on an empty
memory, and hostile input of every kind refused or found, never an error
of the store."""

import random
import string

import pytest
from session_fixtures import USER
from retrieval_support import crowd, ids, world  # noqa: F401

from mindpalace import ClosedError, MindPalace, NotFoundError, Row


@pytest.mark.parametrize("arguments", [
    {}, {"before": "event:1"}, {"entity": USER, "words": "apple"},
    {"date": "2026-12-07", "of": "day:20261207"},
    {"entity": USER, "date": "2026-12-07", "words": "apple", "of": "event:1"},
], ids=["none", "before alone", "entity and words", "date and of", "all"])
def test_exactly_one_key_is_given_or_the_call_is_refused(palace, arguments):
    with pytest.raises(ValueError, match="exactly one of entity, date, "
                       "words and of|give it with the same"):
        palace.retrieve(**arguments)


def test_each_refusal_of_the_keys_says_what_to_do(palace):
    with pytest.raises(ValueError, match="^entity and words were given "
                       "together; give exactly one of entity, date, words "
                       "and of$"):
        palace.retrieve(entity=USER, words="apple")
    with pytest.raises(ValueError, match="^before was given alone; give it "
                       "with the same entity, date, words or of as the "
                       "earlier call that returned it$"):
        palace.retrieve(before="event:1")


@pytest.mark.parametrize("arguments", [
    {"entity": 2}, {"date": 20261207}, {"words": ["apple"]}, {"of": 12},
    {"entity": USER, "before": 3}, {"entity": USER, "limit": "30"},
    {"entity": USER, "limit": True}, {"entity": USER, "limit": 2.0},
    {"entity": b"Jonah Price"}, {"entity": USER, "limit": None},
])
def test_an_argument_of_another_type_is_refused(palace, arguments):
    with pytest.raises(TypeError):
        palace.retrieve(**arguments)


@pytest.mark.parametrize("limit", [0, 1, -1, 31, 1000, 10 ** 5000],
                         ids=["0", "1", "-1", "31", "1000", "10 ** 5000"])
def test_a_limit_is_from_2_to_30(palace, limit):
    # A page that leaves rows unread holds a row and its more row.
    with pytest.raises(ValueError, match="from 2 to 30"):
        palace.retrieve(entity=USER, limit=limit)


def test_a_limit_at_its_bounds_gives_that_many_rows_and_30_by_default(
        palace):
    crowd(palace, [f"Jonah Price lifted crate {n}." for n in range(40)],
          events=True)
    assert len(palace.retrieve(entity=USER)) == 30
    assert len(palace.retrieve(entity=USER, limit=30)) == 30
    assert len(palace.retrieve(entity=USER, limit=2)) == 2
    assert len(palace.retrieve(words="crate", limit=7)) == 7
    assert len(palace.retrieve(date="2026-12-09", limit=3)) == 3


@pytest.mark.parametrize("name", ["entity", "date", "words", "of", "before"])
def test_text_that_is_not_text_is_refused(palace, name):
    arguments = {"entity": USER} if name == "before" else {}
    arguments[name] = "Jonah \ud83d Price"
    with pytest.raises(ValueError, match="surrogate"):
        palace.retrieve(**arguments)


@pytest.mark.parametrize("name", ["", " ", "\t\n", "　"])
def test_a_blank_name_is_refused(palace, name):
    with pytest.raises(ValueError, match="entity is a name"):
        palace.retrieve(entity=name)


@pytest.mark.parametrize("date", [
    "2026-13", "2026-02-30", "2026-00", "0000", "26-12-07", "2026/12/07",
    "2026-12-7", "20261207", " 2026", "2026-12-07T12:00", "２０２６", "",
    "2026-12-07\n", "2026-W50", "December"])
def test_a_date_of_another_form_or_that_does_not_exist_is_refused(
        palace, date):
    with pytest.raises(ValueError, match="^date is"):
        palace.retrieve(date=date)


@pytest.mark.parametrize("words", ["", " ", "*", '"', '""', "()", "-",
                                   "...", "^", ":", "\x00", "—", "‌"])
def test_words_with_no_word_are_refused(palace, words):
    with pytest.raises(ValueError, match="^words holds no word to search "
                       "for"):
        palace.retrieve(words=words)


def test_words_are_at_most_a_thousand_characters(palace):
    [apple], _ = crowd(palace, ["Jonah Price ate an apple."])
    words = ("apple " * 1000)[:1000]
    assert ids(palace.retrieve(words=words)) == [f"episode:{apple}"]
    with pytest.raises(ValueError, match="words is 1,001 characters long, "
                       "and may be at most 1,000"):
        palace.retrieve(words=words + "s")


@pytest.mark.parametrize("of", [
    "session:1", "summary:1", "task:1", "profile:2", "Event:1", "EVENT:1",
    "event:", ":1", "event:-1", "event:1.5", "event: 1", " event:1",
    "event:1 ", "event:１", "event::1", "event:1:2", "event_1", "event 1",
    "day:2026120", "day:202612070", "week:2026120", "month:2026121",
    "year:26", "day:20261332", "day:20260230", "month:202613",
    "month:202600", "year:0000", "week:20261208", "event:1\x00",
    "event:" + "9" * 21, "more:123"])
def test_an_id_of_a_kind_or_form_that_does_not_exist_is_refused(palace, of):
    with pytest.raises(ValueError, match="^of is"):
        palace.retrieve(of=of)


@pytest.mark.parametrize("of, reason", [
    ("summary:1", "of is summary:1, and summary is not a kind of row; the "
     "kinds are entity, relationship, event, episode, message, day, week, "
     "month and year"),
    ("event 1", "of is 'event 1', which is not an ID; an ID is a kind and a "
     "number, such as event:12 or day:20261207"),
    ("month:2026121", "of is month:2026121; the ID of a month is "
     "month:YYYYMM"),
    ("day:20260230", "of is day:20260230, a day that does not exist"),
    ("week:20261208", "of is week:20261208, and Tuesday 8 December 2026 is "
     "not a Monday; the ID of a week names its Monday"),
    ("more:123", "of is the ID of a more row, which opens nothing; give it "
     "as before, with the same arguments as the call that returned it"),
])
def test_each_refusal_of_an_id_says_why(palace, of, reason):
    with pytest.raises(ValueError) as raised:
        palace.retrieve(of=of)
    assert str(raised.value) == reason


def test_an_id_no_row_has_is_not_found(world):
    for of, reason in [
            ("event:999", "no event has the ID event:999"),
            ("episode:999", "no episode has the ID episode:999"),
            ("message:999", "no message has the ID message:999"),
            ("entity:999", "no entity has the ID entity:999"),
            ("relationship:999",
             "no relationship has the ID relationship:999"),
            ("event:0", "no event has the ID event:0"),
            ("entity:00", "no entity has the ID entity:0"),
            ("event:" + "9" * 20, "no event has the ID event:" + "9" * 20),
            ("episode:" + "9" * 19, "no episode has the ID episode:"
             + "9" * 19)]:
        with pytest.raises(NotFoundError) as raised:
            world.palace.retrieve(of=of)
        assert str(raised.value) == reason
        with pytest.raises(NotFoundError):
            world.palace.retrieve(entity=USER, before=of)


def test_an_empty_memory_gives_no_rows_by_any_key(palace):
    for arguments in [{"entity": USER}, {"entity": "Quill"},
                      {"date": "2026-12-08"}, {"date": "2026-12"},
                      {"date": "2026"}, {"words": "apple"},
                      {"of": "day:20261208"}, {"of": "week:20261207"},
                      {"of": "month:202612"}, {"of": "year:2026"}]:
        assert palace.retrieve(**arguments) == [], arguments
    with pytest.raises(NotFoundError, match="no entity has the ID entity:1"):
        palace.retrieve(of="entity:1")


def test_the_parties_alone_are_found_by_name(palace):
    palace.set_parties("Quill", USER)
    assert ids(palace.retrieve(entity=USER)) == ["entity:2",
                                                 "relationship:1"]
    assert palace.retrieve(of="entity:2") == []
    assert ids(palace.retrieve(words="quill")) == ["entity:1"]


def test_a_closed_palace_refuses_a_retrieval(directory, key):
    with MindPalace(directory, key) as palace:
        pass
    with pytest.raises(ClosedError):
        palace.retrieve(entity=USER)
    # The arguments are checked before the memory is reached.
    with pytest.raises(ValueError, match="exactly one"):
        palace.retrieve()


# Hostile input.

PUNCTUATION = list(string.punctuation) + list(
    "“”‘’«»‹›„‚—–‐…·•‧※¡¿§¶†‡′″〈〉《》「」『』【】〔〕（）［］｛｝！？、。，"
    "：；～＊＂＇©®™°±×÷€£¥ ​﻿")


def outcome(palace, **arguments):
    """What a call gives: its rows' IDs, or the kind of its refusal. Any
    other error, the store's above all, fails the test."""
    try:
        found = palace.retrieve(**arguments)
    except (ValueError, TypeError, NotFoundError) as error:
        assert str(error), arguments
        return type(error).__name__
    assert all(isinstance(row, Row) for row in found)
    return ids(found)


def test_every_punctuation_mark_is_refused_or_finds_nothing(world):
    palace = world.palace
    for mark in PUNCTUATION:
        assert outcome(palace, words=mark) in ("ValueError", []), mark
        assert outcome(palace, entity=mark) in ([], "ValueError"), mark
        assert outcome(palace, date=mark) == "ValueError", mark
        assert outcome(palace, of=mark) == "ValueError", mark
        assert outcome(palace, of=f"event:1{mark}") == "ValueError", mark
        assert outcome(palace, entity=USER, before=mark) == "ValueError", \
            mark
    marks = "".join(PUNCTUATION)
    for name in ("entity", "date", "words", "of"):
        assert outcome(palace, **{name: marks}) in ([], "ValueError")


def test_a_string_of_100000_characters(world):
    for name in ("entity", "date", "words", "of", "before"):
        arguments = {"entity": USER} if name == "before" else {}
        arguments[name] = "Jonah Price " * 8333 + "abcd"
        assert len(arguments[name]) == 100_000
        assert outcome(world.palace, **arguments) == (
            [] if name == "entity" else "ValueError"), name


def test_a_nul_character_finds_nothing_and_is_no_part_of_an_id(world):
    for value in ("event:1\x00", "\x00", "day:\x0020261207"):
        assert outcome(world.palace, of=value) == "ValueError"
    assert outcome(world.palace, entity="Jonah\x00Price") == []
    assert outcome(world.palace, date="2026\x00") == "ValueError"


# Characters a model might send: ASCII, punctuation and white space of
# every kind, letters and marks of other scripts, digits that are not
# ASCII, controls, and halves of surrogate pairs.
FUZZ = ("".join(PUNCTUATION) + string.ascii_letters + string.digits
        + string.whitespace + "\x00\x01\x1b\x7f\x85  ́"
        "ͅ‍﻿eßŁΩЖ東京ك١٢３𝔍🍎𐏿"
        + "event:day:week:month:year:more:entity:-0123456789")


def test_no_input_of_a_thousand_raises_anything_but_a_refusal(world):
    chance = random.Random(20261206)
    for _ in range(1000):
        text = "".join(chance.choice(FUZZ)
                       for _ in range(chance.randint(0, 40)))
        name = chance.choice(["entity", "date", "words", "of", "before"])
        arguments = {"words": "Jonah"} if name == "before" else {}
        arguments[name] = text
        # outcome() fails the test on any error but a refusal.
        outcome(world.palace, **arguments)
