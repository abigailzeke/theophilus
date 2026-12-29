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
from palace.ports.db import Profile, Source
from palace.ports.names import alike, in_turn
from support import MAKING, Uncommitted, at_once, rows_of, said, told


def parties(database):
    """Each party by its role: its number, its version, its name and its
    other names."""
    with database.reading(60, lambda: False) as unit:
        return {each.role: (each.number, each.version, each.name,
                            list(each.other_names))
                for each in unit.entities()}


def _versions(database):
    return database._connection.execute(
        "SELECT * FROM entity_profile_versions ORDER BY rowid").fetchall()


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
    assert database._connection.execute(
        "SELECT entity, version, made_by, made_from, line, facts, state, "
        "essence FROM entity_profile_versions ORDER BY rowid").fetchall() == [
        (1, 1, *made, "The agent.", "", "", ""),
        (2, 1, *made, "The user.", "", "", "")]
    assert _relationships(database) == [
        (1, 2, 1, *made, "The user and the agent.", "", "", "", "")]
    _say(memory, "Leo", sender="agent")
    _say(memory, "Ines", "Ines")
    assert len(_versions(database)) == 2 and len(_relationships(database)) \
        == 1


def test_a_party_is_made_when_its_first_message_is_recorded(database):
    """By the core's clock, at the offset of that message."""
    memory = Memory(database, lambda: 4, clock=lambda: datetime(
        2026, 12, 24, 23, 0, tzinfo=UTC))
    memory.record_message(**said("1", "a", time="2026-12-07T12:00:00+05:30"))
    memory.record_message(**said("2", "a", time="2026-12-07T12:00:00-03:00",
                                 name="Leo", sender="agent"))
    assert database._connection.execute(
        "SELECT made_at, made_offset FROM entity_profile_versions"
        ).fetchall() == [("2026-12-24T23:00:00.000Z", 330),
                         ("2026-12-24T23:00:00.000Z", -180)]


# Named.

@pytest.mark.parametrize("names, name, others", [
    (["Ines", "Zoe"], "Zoe", ["Ines"]),
    (["Ines", "Zoe", "Mara"], "Mara", ["Ines", "Zoe"]),
    # One that is taken back leaves the others, and the one before joins them.
    (["Ines", "Zoe", "Ines"], "Ines", ["Zoe"]),
    (["Ines", "Zoe", "Mara", "Ines"], "Ines", ["Zoe", "Mara"]),
    (["Ines", "Zoe", "Mara", "ZOE"], "ZOE", ["Ines", "Mara"]),
    # One name in another form, which is no other name.
    (["Ines", "INES"], "INES", []),
    (["Ines  Ro", "ines ro"], "ines ro", []),
    (["Ines Ro", "Zoe", " Ines\tRo "], " Ines\tRo ", ["Zoe"]),
    (["In\xeas", "Ine\u0302s"], "Ine\u0302s", []),
    (["Stra\xdfe", "STRASSE"], "STRASSE", []),
    (["Ines", "In\xeas"], "In\xeas", ["Ines"]),
    (["Ines", "Ines"], "Ines", []), ([" ", "Ines"], "Ines", [" "]),
    (["\x00", "a\x00b", "a\x00c"], "a\x00c", ["\x00", "a\x00b"])])
def test_a_party_has_the_name_of_its_newest_message_and_the_others_beside(
        memory, database, names, name, others):
    """And the one version of its profile that it was made with."""
    _say(memory, *names)
    assert parties(database) == {"user": (1, 1, name, others)}


@pytest.mark.parametrize("role, whose", [("user", (2,)), ("agent", (1,))])
def test_a_new_name_changes_the_row_of_the_party_and_nothing_else(
        memory, database, role, whose):
    """No version of its profile is written, none is marked, and each that was
    marked stays so. No text is another one, and what was said is not either:
    the message alone is new, which brought the name."""
    _say(memory, "Leo", sender="agent")
    _say(memory, "Ines")
    for number in (1, 2):
        told(database, "Ines and Leo rowed.", messages=(number,), about=whose)
    with database.writing() as unit:
        unit.add_profile(*whose, 2, Profile(
            "Ines or Leo.", "Ines met Leo.", "Near Ines.", "Leo."), replace(
                MAKING, source=1))
        unit.add_sources(whose, 2, [Source(episode=1)])
        unit.mark(whose, Source(episode=1), 1)
        unit.mark(whose, Source(episode=2), "restore")
    before = rows_of(database._connection)
    [name] = {"Ines", "Leo"} & {parties(database)[role][2]}
    _say(memory, "Zoe", sender=role)
    after = rows_of(database._connection)
    assert after.pop("messages")[:-1] == before.pop("messages")
    named = {number: row for row in after.pop("entities") for number in
             row[:1]}
    assert [row for row in before.pop("entities")
            if named[row[0]] != row] == [(*whose, role, 1, name, "[]")]
    assert named[whose[0]] == (*whose, role, 1, "Zoe", f'["{name}"]')
    assert after == before
    # And whoever gives the name gives the new one.
    with database.reading(60, lambda: False) as unit:
        assert unit.names()[whose[0]] == unit.episode(1).names[whose[0]] == \
            unit.party(role).name == "Zoe"
        assert unit.marked() == [whose]
    row = memory.read_profile([name])["profile"]
    assert (row["version"], row["name"], row["other_names"], row["stale"]
            ) == (2, "Zoe", [name], True)
    assert memory.read_profile(["Zoe"], version=1)["profile"]["name"] == "Zoe"


def test_a_party_keeps_the_last_ten_of_the_names_it_had(memory, database):
    """In the order each was last given: one that is taken back is none of
    them, and so leaves room for one more."""
    names = [f"Name {place}" for place in range(12)]
    _say(memory, *names[:11])
    assert parties(database)["user"] == (1, 1, "Name 10", names[:10])
    _say(memory, names[11])
    assert parties(database)["user"] == (1, 1, "Name 11", names[1:11])
    _say(memory, names[4])
    assert parties(database)["user"] == (1, 1, "Name 4", [
        *names[1:4], *names[5:12]])
    _say(memory, names[0])
    assert parties(database)["user"] == (1, 1, "Name 0", [
        *names[2:4], *names[5:12], names[4]])


def test_a_party_with_more_names_from_before_keeps_them_until_its_next(
        memory, database):
    """As one that a release before named, which is not changed for it."""
    _say(memory, "Ines")
    names = [f"Name {place}" for place in range(15)]
    database._connection.execute("UPDATE entities SET other_names = ?",
                                 (json.dumps(names),))
    _say(memory, "Ines")
    assert parties(database) == {"user": (1, 1, "Ines", names)}
    _say(memory, "Zoe")
    assert parties(database) == {"user": (1, 1, "Zoe", [*names[6:],
                                                       "Ines"])}


def test_the_newest_name_is_the_one_recorded_last_and_not_said_last(
        memory, database):
    """An older message that comes late, under the name it had."""
    for key, name, time in (("1", "Ines", "2026-12-07T18:00:00Z"),
                            ("2", "Zoe", "2026-12-09T18:00:00Z"),
                            ("3", "Mara", "2026-12-08T18:00:00Z")):
        memory.record_message(**said(key, "a", name=name, time=time))
    assert parties(database) == {"user": (1, 1, "Mara", ["Ines", "Zoe"])}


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
    assert parties(database) == {"user": (1, 1, "Mara", ["Ines"])}


@pytest.mark.parametrize("name", ["\ue2fb", "Ines \ue2fc", "\ue2fb2\ue2fc"])
@pytest.mark.parametrize("role, other", [("user", "agent"),
                                         ("agent", "user")])
def test_a_name_that_no_text_may_hold_is_not_taken_and_the_message_is_kept(
        memory, database, role, other, name):
    """Word for word, with the name that it came under. Who sent it stays
    called as they were: at first by what they are, so that a memory of theirs
    can be about them, and a name that a text may hold is taken as ever."""
    def say(name, text="Hello"):
        return memory.record_message(**said(text, text, name=name,
                                            sender=role))

    assert say(name) == {"message_id": "message:1", "created": True,
                         "name_refused": True}
    assert parties(database) == {role: (1, 1, f"the {role}", [])}
    assert say("Zoe", "a")["name_refused"] is False
    assert parties(database) == {role: (1, 1, "Zoe", [f"the {role}"])}
    before = rows_of(database._connection)
    assert say(name, "b")["name_refused"] is True
    after = rows_of(database._connection)
    assert after.pop("messages")[:-1] == before.pop("messages")
    assert after == before
    # Sent again, it is answered the same of its name.
    assert say(name, "b") == {"message_id": "message:3", "created": False,
                              "name_refused": True}
    for number, text in ((1, "Hello"), (3, "b")):
        read = memory.read_message(f"message:{number}")["message"]
        assert (read["name"], read["text"]) == (name, text)
    _say(memory, "Leo", sender=other)
    assert len(_relationships(database)) == 1


@pytest.mark.parametrize("held", [[], ["Ines"]])
def test_one_message_sent_eight_times_at_once_names_a_party_once(
        memory, database, held):
    _say(memory, *held)
    ended = at_once([lambda: memory.record_message(**said(
        "k", "At once", name="Zoe"))] * 8)
    assert sorted(each["created"] for each in ended) == [False] * 7 + [True]
    assert parties(database) == {"user": (1, 1, "Zoe", held)}


def test_messages_of_both_at_once_beside_searches(memory, database):
    """Every message is there, each party once, their relationship once, and
    each has the name of its last message."""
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
                                    "created": created,
                                    "name_refused": False}
