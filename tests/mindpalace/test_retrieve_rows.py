"""The rows a retrieval gives: each with its id, its kind, its time, an aware
datetime for an instant and otherwise none, with its period in words
before its text, and its whole text. A retrieval only reads, and the
database refuses a write meanwhile. The tool's description and schema are
the words the model has been given until now, word for word."""

import hashlib
import json
from datetime import datetime, timedelta, timezone

import pytest
from session_fixtures import USER
from shared_support import files
from retrieval_support import (  # noqa: F401
    at,
    change,
    crowd,
    profile,
    summarised,
    world,
)

import mindpalace
from mindpalace import (
    RETRIEVE_DESCRIPTION,
    RETRIEVE_SCHEMA,
    NotFoundError,
    Row,
    WriteRefusedError,
)
from mindpalace.logic.update import written_out
from mindpalace.store.sqlite import SqliteStore

SGT = timezone(timedelta(hours=8))

KINDS = {"entity", "relationship", "event", "episode", "message", "day",
         "week", "month", "year", "more"}


def test_every_row_has_its_id_kind_time_and_whole_text(world):
    palace = world.palace
    palace.set_settings({"profile_tokens": 1_000_000})
    long = profile(facts=[f"Marta Kovač baked loaf {n}." for n in range(2000)],
                   index_line="Jonah Price's neighbour, a baker.")
    change(palace, "Marta Kovač", "Marta Kovač baked two thousand loaves.",
           long)
    summarised(palace, "year", {"year:2026": "A year."})
    every = []
    for arguments in [{"entity": "Marta"}, {"date": "2026-12-08"},
                      {"date": "2026"}, {"date": "2026-12"},
                      {"words": "Jonah"}, {"of": "week:20261207"},
                      {"of": "relationship:2"}, {"date": "2026-03"},
                      {"of": f"episode:{world.apple}"},
                      {"entity": USER, "limit": 2}]:
        every += palace.retrieve(**arguments)
    assert {row.kind for row in every} == KINDS
    for row in every:
        assert isinstance(row, Row)
        kind, number = row.id.split(":")
        assert kind == row.kind and number.isdigit()
        assert row.time is None or row.time.utcoffset() is not None
        assert row.text.strip()
        # Every ID but a more row's is one of takes, and a message's
        # opens to nothing.
        if kind == "message":
            with pytest.raises(ValueError, match="nothing is finer"):
                palace.retrieve(of=row.id)
        elif kind != "more":
            assert isinstance(palace.retrieve(of=row.id), list)
    # Nothing is cut short.
    assert every[0].text.endswith(written_out(long, False))


def test_a_time_is_its_instant_with_its_own_offset_and_otherwise_none(
        world):
    palace = world.palace
    landed = datetime(2026, 12, 12, 9, 30, tzinfo=SGT)
    crowd(palace, ["Jonah Price landed in Singapore."], start=landed)
    crowd(palace, ["Jonah Price learned to swim."],
          dates=["2026"])
    [abroad] = palace.retrieve(date="2026-12-12")
    assert abroad.time == landed
    assert abroad.time.utcoffset() == timedelta(hours=8)
    # A day, a month or a year is no moment, and such a row has no time.
    assert palace.retrieve(of=f"event:{world.met_event}")[0] == Row(
        f"episode:{world.met}", "episode", None,
        "(Tuesday 8 December 2026) Jonah Price met his neighbour Marta "
        "Kovač.")
    assert palace.retrieve(of=f"event:{world.moved_event}")[0].text == \
        "(March 2026) Jonah Price moved to Fenwick."
    assert palace.retrieve(date="2026")[0].text == \
        "(2026) Jonah Price learned to swim."
    assert palace.retrieve(date="2026-12-07")[0] == Row(
        f"episode:{world.apple}", "episode", at(7, 12, 30),
        "Jonah Price ate an apple at lunch.")


# A retrieval only reads.

RETRIEVALS = [
    {"entity": USER}, {"entity": "Marta"}, {"entity": "Ivo Sand"},
    {"date": "2026-12-08"}, {"date": "2026-12"}, {"date": "2026"},
    {"words": "Marta bakery"}, {"words": "stomach ache"},
    {"of": "entity:2"}, {"of": "relationship:2"}, {"of": "event:1"},
    {"of": "day:20261208"}, {"of": "week:20261207"}, {"of": "month:202612"},
    {"of": "year:2026"}, {"of": "episode:1"}, {"of": "event:99"},
    {"entity": USER, "before": "relationship:2", "limit": 2},
    {"entity": USER, "limit": 2}, {"words": "Jonah", "limit": 2},
    {"words": ""}, {}, {"of": "message:1"},
]


def _retrieve_all(palace):
    for arguments in RETRIEVALS:
        try:
            palace.retrieve(**arguments)
        except (ValueError, TypeError, NotFoundError):
            pass


def test_the_database_is_the_same_byte_for_byte_after_many_retrievals(
        world, directory):
    palace = world.palace
    summarised(palace, "day", {"day:20261208": "Summary."})

    def database():
        # The -shm file is SQLite's shared-memory index of the log, which a
        # reader uses to find its snapshot; it is not the database.
        return {name: content for name, content in files(directory).items()
                if not name.endswith("-shm")}

    before = database()
    for _ in range(3):
        _retrieve_all(palace)
    assert database() == before
    # Writing works again once a read is over.
    palace.record_message("s-9", at(12), "user", "Still here.")
    assert database() != before


def test_a_retrieval_opens_one_unit_that_reads_and_none_that_writes(
        world, monkeypatch):
    store = SqliteStore
    reads = []
    read = store.read

    def counted(self):
        reads.append(1)
        return read(self)

    def refused(self):
        raise AssertionError("a retrieval opened a unit that writes")

    monkeypatch.setattr(store, "read", counted)
    monkeypatch.setattr(store, "write", refused)
    world.palace.retrieve(entity=USER)
    world.palace.retrieve(words="bakery", limit=2)
    assert len(reads) == 2
    _retrieve_all(world.palace)


def test_a_write_inside_the_unit_of_a_retrieval_is_refused(world, key):
    # A retrieval opens one unit that reads, as the test above shows: here
    # one such unit of the adapter, on the palace's own database.
    store = SqliteStore(world.palace.directory, key)
    try:
        with pytest.raises(WriteRefusedError):
            with store.read() as unit:
                unit.add_entity("Ivo Sand", "ivo sand", (), "", None)
    finally:
        store.close()
    assert world.palace.retrieve(entity="Ivo Sand") == []


# The tool's own words.

def test_the_tools_description_and_schema_are_the_words_the_model_has_had():
    assert hashlib.sha256(RETRIEVE_DESCRIPTION.encode()).hexdigest() == (
        "f529965711f6d5f0dead436eabcd33abb9acdcfc6fa22120b52fd110825ff191")
    assert hashlib.sha256(json.dumps(
        RETRIEVE_SCHEMA, sort_keys=True).encode()).hexdigest() == (
        "c4040b38db968ece16a5b6dbf720e8fe674ef53eb17cca39f12a26efc5889278")
    assert {"RETRIEVE_DESCRIPTION", "RETRIEVE_SCHEMA"} <= set(
        mindpalace.__all__)


def test_the_tools_description_says_what_a_model_needs(world):
    text = RETRIEVE_DESCRIPTION
    for words in ("exactly one of entity, date, words or of",
                  "at most 30 rows", "coarse before fine", "- entity:",
                  "- date:", "- words:", "- of:", "- before:",
                  "opened one level finer",
                  "an episode's message",
                  "A month, YYYY-MM: its summary, its own rows, then the "
                  "weeks that start in it",
                  "A year, YYYY: its summary, its own rows, then its months",
                  "a year's, a month's or a week's own rows, then its "
                  "months, weeks or days",
                  "Own rows ran over several days, so no day lists them",
                  "the finest week, month or year that holds them does, or "
                  "the year they start in",
                  "Nothing is finer than a message",
                  "An ID is a kind and a number", "a row of kind more",
                  "a result with no more row is complete",
                  "A result with no rows means nothing is listed under "
                  "that key",
                  "a day's events and its episodes of no event"):
        assert words in text, words
    # Every example ID is one retrieve takes, and every kind has one.
    examples = [word.strip(",.()") for word in text.split()
                if ":" in word and word.strip(",.()")[-1].isdigit()]
    assert {example.split(":")[0] for example in examples} == KINDS - {
        "more"}
    for example in examples:
        try:
            assert isinstance(world.palace.retrieve(of=example), list)
        except NotFoundError:
            pass
    assert "known only" not in text
    assert len(text.split()) <= 300
