"""The parties, the user and the agent: entities that code makes out of the
log as its messages are recorded, and names by them alone."""

import json
import threading
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from palace.core.failures import Failure
from palace.core.memory import Memory
from palace.ports.db import Source
from palace.ports.names import alike, in_turn
from support import MAKING, Uncommitted, at_once, record, said, told


def parties(database):
    """Each party by its role: its number, its version, its name and its
    other names."""
    with database.reading(60, lambda: False) as unit:
        return {each.role: (each.number, each.version, each.profile.name,
                            list(each.profile.other_names))
                for each in unit.entities()}


def _versions(database):
    return database._connection.execute(
        "SELECT entity, version, made_by, made_from, name, other_names, "
        "line, facts, state, essence FROM entity_profile_versions "
        "ORDER BY rowid").fetchall()


def _relationships(database):
    return database._connection.execute(
        "SELECT first, second, version, made_by, made_from, line, facts, "
        "state, essence, for_each_other FROM relationships "
        "JOIN relationship_profile_versions "
        "ON relationship = relationships.id").fetchall()


def _say(memory, *names, sender="user"):
    """Record a message under each name, one after another."""
    [[count]] = memory._database._connection.execute(
        "SELECT count(*) FROM messages")
    for place, name in enumerate(names, count):
        memory.record_message(**said(f"{sender} {place}", "Hello", name=name,
                                     sender=sender))


# Made.

def test_the_first_message_of_each_makes_it_and_the_second_their_relationship(
        memory, database):
    assert parties(database) == {}
    _say(memory, "Leo", sender="agent")
    assert parties(database) == {"agent": (1, 1, "Leo", [])}
    assert _relationships(database) == []
    _say(memory, "Ines")
    assert parties(database) == {"agent": (1, 1, "Leo", []),
                                 "user": (2, 1, "Ines", [])}
    made = "record_message", None
    assert _versions(database) == [
        (1, 1, *made, "Leo", "[]", "The agent.", "", "", ""),
        (2, 1, *made, "Ines", "[]", "The user.", "", "", "")]
    assert _relationships(database) == [
        (1, 2, 1, *made, "The user and the agent.", "", "", "", "")]
    _say(memory, "Leo", sender="agent")
    _say(memory, "Ines", "Ines")
    assert len(_versions(database)) == 2 and len(_relationships(database)) \
        == 1


def test_a_version_of_a_party_is_made_when_its_message_is_recorded(database):
    """By the core's clock, at the offset of that message."""
    memory = Memory(database, lambda: 4, clock=lambda: datetime(
        2026, 12, 24, 23, 0, tzinfo=UTC))
    memory.record_message(**said("1", "a", time="2026-12-07T12:00:00+05:30"))
    memory.record_message(**said("2", "a", time="2026-12-07T12:00:00-03:00",
                                 name="Zoe"))
    assert database._connection.execute(
        "SELECT made_at, made_offset FROM entity_profile_versions"
        ).fetchall() == [("2026-12-24T23:00:00.000Z", 330),
                         ("2026-12-24T23:00:00.000Z", -180)]


# Named.

@pytest.mark.parametrize("names, name, others, versions", [
    (["Ines", "Zoe"], "Zoe", ["Ines"], 2),
    (["Ines", "Zoe", "Mara"], "Mara", ["Ines", "Zoe"], 3),
    # One that is taken back leaves the others, and the one before joins them.
    (["Ines", "Zoe", "Ines"], "Ines", ["Zoe"], 3),
    (["Ines", "Zoe", "Mara", "Ines"], "Ines", ["Zoe", "Mara"], 4),
    (["Ines", "Zoe", "Mara", "ZOE"], "ZOE", ["Ines", "Mara"], 4),
    # One name in another form, which is no other name.
    (["Ines", "INES"], "INES", [], 2),
    (["Ines  Ro", "ines ro"], "ines ro", [], 2),
    (["Ines Ro", "Zoe", " Ines\tRo "], " Ines\tRo ", ["Zoe"], 3),
    (["In\xeas", "Ine\u0302s"], "Ine\u0302s", [], 2),
    (["Stra\xdfe", "STRASSE"], "STRASSE", [], 2),
    (["Ines", "In\xeas"], "In\xeas", ["Ines"], 2),
    (["Ines", "Ines"], "Ines", [], 1), ([" ", "Ines"], "Ines", [" "], 2),
    (["\x00", "a\x00b", "a\x00c"], "a\x00c", ["\x00", "a\x00b"], 3)])
def test_a_party_has_the_name_of_its_newest_message_and_the_others_beside(
        memory, database, names, name, others, versions):
    _say(memory, *names)
    assert parties(database) == {"user": (1, versions, name, others)}


def test_a_new_name_leaves_all_else_of_the_profile_as_it_was(memory,
                                                             database):
    """What a later release will have written in its parts too, and the
    versions before it."""
    _say(memory, "Leo", sender="agent")
    _say(memory, "Ines")
    database._connection.execute(
        "INSERT INTO entity_profile_versions SELECT entity, 2, made_at, "
        "made_offset, 'update', 1, name, other_names, line, 'A fact.', "
        "'A state.', 'What she is.' FROM entity_profile_versions "
        "WHERE entity = 2")
    before = _versions(database)
    _say(memory, "Zoe")
    assert _versions(database) == [*before, (
        2, 3, "record_message", 2, "Zoe", '["Ines"]', "The user.", "A fact.",
        "A state.", "What she is.")]
    assert len(_relationships(database)) == 1


def test_a_party_keeps_the_last_ten_of_the_names_it_had(memory, database):
    """In the order each was last given: one that is taken back is none of
    them, and so leaves room for one more."""
    names = [f"Name {place}" for place in range(12)]
    _say(memory, *names[:11])
    assert parties(database)["user"] == (1, 11, "Name 10", names[:10])
    _say(memory, names[11])
    assert parties(database)["user"] == (1, 12, "Name 11", names[1:11])
    _say(memory, names[4])
    assert parties(database)["user"] == (1, 13, "Name 4", [
        *names[1:4], *names[5:12]])
    _say(memory, names[0])
    assert parties(database)["user"] == (1, 14, "Name 0", [
        *names[2:4], *names[5:12], names[4]])


def test_a_party_with_more_names_from_before_keeps_them_until_its_next(
        memory, database):
    """As one that a release before named, whose profile is not changed for
    it."""
    _say(memory, "Ines")
    names = [f"Name {place}" for place in range(15)]
    database._connection.execute(
        "INSERT INTO entity_profile_versions SELECT entity, 2, made_at, "
        "made_offset, made_by, 1, name, ?, line, facts, state, essence "
        "FROM entity_profile_versions", (json.dumps(names),))
    _say(memory, "Ines")
    assert parties(database) == {"user": (1, 2, "Ines", names)}
    _say(memory, "Zoe")
    assert parties(database) == {"user": (1, 3, "Zoe", [*names[6:],
                                                       "Ines"])}


def test_a_new_name_leaves_a_profile_as_stale_as_it_was(memory, database):
    """By whatever it was marked by, and whoever did; and one that is not
    stale does not become so."""
    def marks():
        return database._connection.execute(
            "SELECT entity, version, episode, run, command FROM stale_marks "
            "ORDER BY id").fetchall()

    _say(memory, "Leo", sender="agent")
    _say(memory, "Ines")
    for number in (1, 2):
        told(database, messages=(number,))
    with database.writing() as unit:
        unit.mark((2,), Source(episode=2), 1)
        unit.mark((2,), Source(episode=1), "restore")
    _say(memory, "Zoe")
    _say(memory, "Leon", sender="agent")
    held = [(2, 1, 2, 1, None), (2, 1, 1, None, "restore"),
            (2, 2, 2, 1, None), (2, 2, 1, None, "restore")]
    assert marks() == held
    # Another message under the same name writes no version.
    _say(memory, "Zoe")
    with database.writing() as unit:
        assert unit.marked() == [(2,)]
        party = unit.party("user")
        unit.add_profile(2, 3, party.profile, replace(MAKING, source=2))
        assert unit.marked() == []
    _say(memory, "Mara")
    assert marks() == held and parties(database)["user"][1] == 4


def test_the_newest_name_is_the_one_recorded_last_and_not_said_last(
        memory, database):
    """An older message that comes late, under the name it had."""
    for key, name, time in (("1", "Ines", "2026-12-07T18:00:00Z"),
                            ("2", "Zoe", "2026-12-09T18:00:00Z"),
                            ("3", "Mara", "2026-12-08T18:00:00Z")):
        memory.record_message(**said(key, "a", name=name, time=time))
    assert parties(database) == {"user": (1, 3, "Mara", ["Ines", "Zoe"])}


def test_a_message_sent_twice_renames_nobody_and_makes_nobody(memory,
                                                              database):
    """Whatever its name is the second time, and though the party has
    another by then."""
    first = said("k", "The harbour")
    memory.record_message(**first)
    memory.record_message(**{**first, "name": "Zoe"})
    assert parties(database) == {"user": (1, 1, "Ines", [])}
    _say(memory, "Mara")
    assert memory.record_message(**first)["created"] is False
    with pytest.raises(Failure):
        memory.record_message(**{**first, "sender": "agent"})
    assert parties(database) == {"user": (1, 2, "Mara", ["Ines"])}


@pytest.mark.parametrize("held", [[], ["Ines"]])
def test_one_message_sent_eight_times_at_once_names_a_party_once(
        memory, database, held):
    _say(memory, *held)
    ended = at_once([lambda: memory.record_message(**said(
        "k", "At once", name="Zoe"))] * 8)
    assert sorted(each["created"] for each in ended) == [False] * 7 + [True]
    assert parties(database) == {"user": (1, 1 + len(held), "Zoe", held)}


def test_messages_of_both_at_once_beside_searches(memory, database):
    """Every message is there, each party once, their relationship once, and
    each has the name of its last message, whose versions are in order."""
    calls = [lambda place=place, sender=sender: memory.record_message(
        **said(f"{sender} {place}", "harbour", sender=sender,
               name=f"{sender} {place % 3}"))
        for place in range(12) for sender in ("user", "agent")]
    ended = at_once(calls + [lambda: memory.search_text("harbour")] * 6)
    assert [each for each in ended if isinstance(each, Exception)] == []
    assert len(_relationships(database)) == 1
    names = database._connection.execute(
        "SELECT sender, name FROM messages ORDER BY id").fetchall()
    held = parties(database)
    assert len(names) == 24 and len(held) == 2
    for role, (_, _, name, others) in held.items():
        given = [each for sender, each in names if sender == role]
        assert [*others, name] == in_turn(given) and len(set(given)) == 3


def test_a_message_that_is_not_kept_names_nobody(memory, database,
                                                 monkeypatch):
    """The party is made and named in the transaction of its message."""
    _say(memory, "Ines")
    monkeypatch.setattr(database, "_connection",
                        Uncommitted(database._connection))
    for sender in ("user", "agent"):
        with pytest.raises(Failure):
            memory.record_message(**said("k", "a", name="Zoe",
                                         sender=sender))
    monkeypatch.undo()
    assert parties(database) == {"user": (1, 1, "Ines", [])}
    assert _relationships(database) == []


def test_a_party_that_cannot_be_named_keeps_no_message(memory, database,
                                                       monkeypatch):
    _say(memory, "Ines")
    monkeypatch.setattr("palace.core.memory.named", lambda *given: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        memory.record_message(**said("k", "harbour", name="Zoe"))
    assert memory.search_text("harbour")["rows"] == []


# When two names are one.

def test_names_that_are_alike_are_one_name_and_others_are_not():
    assert len({alike(name) for name in (
        "the Petrel", "The  petrel", "THE\nPETREL ", "\u3000the\xa0Petrel")}
        ) == 1
    assert len({alike(name) for name in (
        "the Petrel", "Petrel", "the Petrels", "thePetrel", "the-Petrel",
        "the P\xe9trel")}) == 6


def test_names_given_in_turn_are_the_same_all_at_once_and_one_by_one():
    given = ["a", "b", "A", "c", "b", "B ", "a", "d", "C"]
    held = []
    for name in given:
        held = in_turn([*held, name])
    assert held == in_turn(given) == ["B ", "a", "d", "C"]
    assert in_turn([]) == []


def test_what_a_message_is_answered_waits_for_no_search(memory, database):
    """A record goes before the reads that wait, and names its party in its
    own turn."""
    under_way, go_on = threading.Event(), threading.Event()

    def reading():
        with database.reading(60, lambda: False):
            under_way.set()
            go_on.wait(20)

    def writing():
        made.held = memory.record_message(**said("k", "a"))

    made = SimpleNamespace(held=None)
    threads = [threading.Thread(target=reading),
               threading.Thread(target=writing)]
    threads[0].start()
    assert under_way.wait(20)
    threads[1].start()
    go_on.set()
    for thread in threads:
        thread.join(20)
    assert made.held["created"] and parties(database) == {
        "user": (1, 1, "Ines", [])}


def test_a_record_returns_what_it_did(host):
    """Nothing of the party it named."""
    for key, name, created in (("1", "Ines", True), ("2", "Zoe", True),
                               ("2", "Mara", False)):
        assert host.call("record_message", **said(key, "a", name=name)
                         ).held == {"message_id": f"message:{key}",
                                    "created": created}
