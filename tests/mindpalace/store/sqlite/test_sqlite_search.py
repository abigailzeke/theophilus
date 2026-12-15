"""The SQLite adapter's search: the FTS5 expression it makes of the words,
in which a quote, an operator or a mark of FTS5's own syntax changes
nothing that is searched, and the order BM25 gives a source's rows."""

from datetime import date, datetime, timedelta, timezone

import pytest

from mindpalace.store.port import StatementError
from mindpalace.store.sqlite.search import match_expression

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=timezone(timedelta(hours=8)))
DAY = date(2026, 12, 7)
TODAY = ("day", DAY)

FILLER = ("Moss slept late.", "The kettle boiled twice.",
          "Rain fell on Leith.", "Snow closed the pass.",
          "Bees left the hive.", "Ines painted a door.",
          "Marek fixed the clock.", "Wind shook the shutters.")


def episodes(store, *sentences):
    """An episode of each sentence, each said in a message that holds
    it."""
    with store.write() as unit:
        task = unit.add_task("extract", {}, NOON)
        return [unit.add_episode(
            NOON, NOON, TODAY, sentence, "happening",
            unit.add_message("s", NOON, "user", sentence, None, None), task,
            ()) for sentence in sentences]


def search(store, *words, source="episode"):
    with store.read() as unit:
        return unit.search(source, words)


# The expression.


def test_each_word_is_quoted_and_the_words_are_joined_by_or():
    assert match_expression(("harbour", "lantern")) == \
        '"harbour" OR "lantern"'


def test_a_double_quote_inside_a_word_is_doubled():
    assert match_expression(('say"so', '"')) == '"say""so" OR """"'


def test_a_nul_inside_a_word_is_given_as_a_space():
    assert match_expression(("ada\x00theo",)) == '"ada theo"'


def test_a_word_given_twice_is_quoted_once():
    assert match_expression(("ada", "theo", "ada")) == '"ada" OR "theo"'


def test_no_word_gives_no_expression():
    assert match_expression(()) is None
    assert match_expression([]) is None


@pytest.mark.parametrize("words", ["ada", b"ada", (1,), ("ada", None)],
                         ids=["string", "bytes", "int", "none"])
def test_words_are_a_collection_of_strings(words):
    with pytest.raises(TypeError):
        match_expression(words)


# What is searched.


@pytest.fixture
def rows(store):
    """Five rows, by name, and others that hold none of the words."""
    ids = episodes(store, "Ada and Theo sailed, not far.",
                   "Theo sang near the harbour.", "Adalind arrived.",
                   "The sentence Ada wrote, or read.", "Ada swam.", *FILLER)
    return dict(zip(("sailed", "sang", "adalind", "sentence", "swam"), ids))


# Each word that holds FTS5's own syntax, and the rows it finds, as the
# letters and digits in it alone would find them.
SYNTAX = [
    ("ada*", ["sailed", "sentence", "swam"]),  # not a prefix
    ("^theo", ["sailed", "sang"]),  # not only a row's first word
    ("sentence:ada", ["sentence"]),  # not a column filter
    ("AND", ["sailed"]),
    ("NOT", ["sailed"]),
    ("OR", ["sentence"]),
    ("NEAR", ["sang"]),
    ("NEAR(ada", []),
    ("ada)", ["sailed", "sentence", "swam"]),
    ("(ada", ["sailed", "sentence", "swam"]),
    ("-ada", ["sailed", "sentence", "swam"]),
    ("+theo", ["sailed", "sang"]),
    ("{sentence}", ["sentence"]),
    ('ada"', ["sailed", "sentence", "swam"]),
    ('"theo"', ["sailed", "sang"]),
    ("ada\x00", ["sailed", "sentence", "swam"]),
    ("theo\x00sang", ["sang"]),
    ("(", []),
    ('"', []),
    ('""', []),
    ("*", []),
    ("", []),
]


@pytest.mark.parametrize("word, found", SYNTAX,
                         ids=[repr(word) for word, _ in SYNTAX])
def test_fts5s_own_syntax_in_a_word_changes_nothing_that_is_searched(
        store, rows, word, found):
    assert sorted(match.id for match in search(store, word)) == \
        sorted(rows[name] for name in found)


def test_a_word_that_holds_no_letter_leaves_the_others_to_match(store, rows):
    assert sorted(match.id for match in search(store, "(", '"', "", "swam")) \
        == [rows["swam"]]


def test_a_source_the_adapter_does_not_hold_is_a_fault_of_code(store):
    with pytest.raises(StatementError, match="source"):
        with store.read() as unit:
            unit.search("summary", ("ada",))


# The order BM25 gives.


def test_a_shorter_row_holding_a_word_once_ranks_before_a_longer_one(store):
    longer, shorter = episodes(
        store, "Theo carried a lantern up the long stair at dusk.",
        "Ada lit a lantern.", *FILLER)[:2]
    assert [(m.id, m.rank) for m in search(store, "lantern")] == \
        [(shorter, 1), (longer, 2)]


def test_a_row_holding_a_word_more_often_ranks_before_one_as_long(store):
    once, twice = episodes(store, "lantern moss moss", "lantern lantern moss",
                           *FILLER)[:2]
    assert [(m.id, m.rank) for m in search(store, "lantern")] == \
        [(twice, 1), (once, 2)]


def test_bm25s_scores_take_ranks_with_none_left_out(store):
    rows = episodes(store, "lantern lantern lantern",
                    "lantern lantern lantern", "lantern lantern moss",
                    "lantern moss moss", "lantern moss moss",
                    "Ada sang a long ballad slowly by the fire with a lantern.",
                    *FILLER)[:6]
    assert [(m.id, m.rank) for m in search(store, "lantern")] == [
        (rows[0], 1), (rows[1], 1), (rows[2], 2), (rows[3], 3), (rows[4], 3),
        (rows[5], 4)]


def test_a_rarer_word_weighs_more_than_a_common_one(store):
    common, rare = episodes(
        store, "harbour moss", "lantern moss", "harbour bell",
        "harbour gate", "harbour wall", *FILLER)[:2]
    found = search(store, "harbour", "lantern")
    assert [m.id for m in found][:1] == [rare]
    assert {m.id: m.rank for m in found}[common] == 2
