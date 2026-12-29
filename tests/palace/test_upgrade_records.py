"""The upgrades that bring the records of a run and of the events: the parties
of a log that is there already, from files made by the statements of the
versions before; a run half done, and what it made; and what a process that is
killed on the way leaves."""

import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from itertools import product
from pathlib import Path

import pytest

from palace.core import limits
from palace.core.memory import Memory
from palace.core.segments import set_aside
from palace.outbound import sqlite
from palace.outbound.sqlite import driver, schema
from palace.ports.db import At
from palace.ports.provider import RefusedByModel
from runs import (
    Model,
    Runs,
    answered,
    decision,
    nothing_joined,
    told_in,
    unless,
)
from support import MEMORY_KEY, rows_of, said
from test_parties import _relationships, parties
from test_upgrade import COPY, _opened, _version, make_older

USER, AGENT = "user", "agent"

LOGS = {
    "of nobody": [], "of the user alone": [(USER, "Ines")] * 3,
    "of the agent alone": [(AGENT, "Leo")],
    "of both": [(USER, "Ines"), (AGENT, "Leo"), (USER, "Ines")],
    "begun by the agent": [(AGENT, "Leo"), (USER, "Ines"), (AGENT, "Leo")],
    "of one renamed three times": [
        (USER, "Ines"), (USER, "Ines R"), (AGENT, "Leo"), (USER, "Zoe"),
        (USER, "Zoe"), (USER, "Mara")],
    "of one that went back to its first name": [
        (USER, "Ines"), (AGENT, "Leo"), (USER, "Zoe"), (USER, "Ines")],
    "of names in other forms": [
        (USER, "Ines  Ro"), (AGENT, "LEO"), (USER, "ines ro"),
        (USER, "In\xeas"), (AGENT, "leo"), (USER, "INE\u0302S"),
        (USER, "\u6771\u4eac \"q\""), (USER, "INES RO")],
    "of names that no line shows": [
        (USER, "\x00"), (USER, "a\x00b"), (USER, "\x01"), (USER, " "),
        (USER, "n" * 200), (USER, "a\x00c")]}


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("log", LOGS)
def test_the_parties_of_an_older_log_are_as_recording_it_would_leave_them(
        tmp_path, memory, database, version, log):
    """Their numbers, their names, their relationship, and the one version of
    their profile."""
    folder = tmp_path / "older"
    folder.mkdir()
    make_older(folder, version, *((*each, "a") for each in LOGS[log]))
    upgraded = _opened(folder)
    for place, (sender, name) in enumerate(LOGS[log]):
        memory.record_message(**said(str(place), "a", sender=sender,
                                     name=name))

    held = parties(upgraded)
    assert held == parties(database)
    assert len(held) == len({sender for sender, _ in LOGS[log]})
    assert [row[:3] + row[4:] for row in _relationships(upgraded)] == \
        [row[:3] + row[4:] for row in _relationships(database)]
    assert upgraded._connection.execute(
        "SELECT entity, version, made_by, made_from, line, facts, state, "
        "essence FROM entity_profile_versions ORDER BY entity").fetchall() \
        == sorted((number, 1, "upgrade", None, f"The {role}.", "", "", "")
                  for role, (number, *_) in held.items())
    assert upgraded._connection.execute(
        "PRAGMA foreign_key_check").fetchall() == []
    upgraded.close()


def test_the_log_goes_on_from_the_parties_that_the_upgrade_made(tmp_path):
    make_older(tmp_path, 2, (USER, "Ines", "The harbour"), (USER, "Zoe", "b"))
    began = datetime.now(UTC) - timedelta(milliseconds=1)
    database = _opened(tmp_path)
    [[made, offset]] = database._connection.execute(
        "SELECT made_at, made_offset FROM entity_profile_versions")
    assert began <= datetime.fromisoformat(made) <= datetime.now(UTC)
    # By the clock, at the offset of the newest message.
    assert offset == 480
    memory = Memory(database, lambda: 4)
    # Sent again, a message of before names nobody.
    memory.record_message(**said("k1", "The harbour"))
    assert parties(database) == {USER: (1, 1, "Zoe", ["Ines"])}
    memory.record_message(**said("new", "a", sender=AGENT, name="Leo"))
    memory.record_message(**said("newer", "a", name="Ines"))
    assert parties(database) == {USER: (1, 1, "Ines", ["Zoe"]),
                                 AGENT: (2, 1, "Leo", [])}
    assert len(_relationships(database)) == 1
    database.close()
    # And the next start makes nothing more.
    database = _opened(tmp_path)
    assert len(parties(database)) == 2
    database.close()


def test_what_the_agent_wrote_before_is_there_after(tmp_path):
    """A memory of version 2 that has moments and instructions."""
    make_older(tmp_path, 2, "The harbour")
    connection = driver.connect(tmp_path / "memory.db", MEMORY_KEY)
    at = "'2026-12-07T10:15:00.000Z', 480"
    connection.create_function("by_character", 1, lambda text: "")
    connection.execute(f"INSERT INTO moment_versions VALUES (1, 1, {at}, "
                       f"'keep_moment', NULL, 'The boat', 'Why', {at}, 1)")
    connection.execute(f"INSERT INTO instructions_versions VALUES (1, {at}, "
                       f"'edit_instructions', NULL, 'Be brief.', '[]')")
    connection.close()
    database = _opened(tmp_path)
    memory = Memory(database, lambda: 4)
    assert memory.read_instructions()["instructions"]["text"] == "Be brief."
    assert [row["id"] for row in memory.search_text("boat harbour")["rows"]
            ] == ["message:1", "moment:1"]
    database.close()


def test_an_upgrade_of_many_names_takes_no_longer_for_each(tmp_path):
    """Of a log whose every message came under a name of its own."""
    make_older(tmp_path, 2, *((USER, f"Name {place}", "a")
                              for place in range(20_000)))
    database = _opened(tmp_path)
    number, version, name, others = parties(database)[USER]
    assert (number, version, name) == (1, 1, "Name 19999")
    assert others == [f"Name {place}" for place in range(19_999)]
    database.close()


# A run that was at work as the service of the release before was stopped.
AT = "'2026-12-07T10:15:00.000Z', 480"
HALF_DONE = (
    "INSERT INTO day_start VALUES (1, 4, 'file')",
    f"INSERT INTO runs VALUES (1, '{'1' * 32}', 'failed', 'user', {AT}, 1, "
    f"NULL, {AT}, {AT}, 'claude_code', NULL, NULL, NULL, 2, 0, 1, 'extract', "
    f"1, NULL, 1, '0.4.0', 'service_fault', 'It ended.', NULL, NULL, 4, "
    f"'file')",
    f"INSERT INTO runs VALUES (2, '{'2' * 32}', 'working', 'clock', {AT}, 3, "
    f"NULL, {AT}, NULL, NULL, 'claude_code', 'a-model', 'small', NULL, 3, 1, "
    f"1, 'extract', 3, NULL, 1, '0.5.0', NULL, NULL, NULL, NULL, 4, 'file')",
    "INSERT INTO steps VALUES (1, 2, 'extract', 1, 1, NULL, NULL, "
    "'{\"new_entities\":[],\"episodes\":[]}')",
    "INSERT INTO steps VALUES (2, 2, 'extract', 2, 2, NULL, NULL, 'null')",
    "INSERT INTO set_aside VALUES (2, NULL, NULL, 2, 1, 'claude_code', "
    "'a-model', 0)",
    "INSERT INTO episode_messages VALUES (1, 1)",
    "INSERT INTO episode_entities VALUES (1, 1, 1)",
    "INSERT INTO episode_mentions VALUES (1, 1, 'the Petrel', 'the petrel', "
    "0)",
    "INSERT INTO episodes (id, run, first_message, day, kind, lasting, "
    "said_by, text) VALUES (1, 2, 1, '2026-12-07', 'asked', 1, 'user', "
    "'Ines asked to be called Nes.')",
    f"INSERT INTO moment_versions VALUES (1, 1, {AT}, 'keep_moment', NULL, "
    f"'The harbour', 'Why', {AT}, 1)",
    f"INSERT INTO instructions_versions VALUES (1, {AT}, "
    f"'edit_instructions', NULL, 'Be brief.', '[]')")


def _named_in_their_rows(before):
    """The entities and the versions of their profiles, by the rows of a
    memory of before version 8, as that has them: each entity with the names
    of its last version, and no version with any."""
    last = {entity: names for entity, *_, names in sorted(
        (row[0], row[1], row[6:8])
        for row in before["entity_profile_versions"])}
    return {"entities": [(*row, *last[row[0]]) for row in before["entities"]],
            "entity_profile_versions": [
                row[:6] + row[8:]
                for row in before["entity_profile_versions"]]}


# The tables that version 7 brings.
OF_7 = ("sources", "stale_marks", "pairs_named", "to_take_in",
        "refused_profiles")


def _as_it_is_after(table, row):
    """A row of a table of version 5 as the upgrade leaves it: that a call was
    answered is no more said by the run, and a name stands at the first
    message of its episode, which is here the one of its number. What else a
    row has more says nothing."""
    if table == "runs":
        return *row[:18], *row[19:], 0, 0, 0, None, None, 0
    if table == "steps":
        return *row, None, None
    if table == "set_aside":
        return *row, int(row[4] > 0)
    return (*row, row[0]) if table in ("episode_entities",
                                       "episode_mentions") else row


def test_a_run_half_done_is_as_it_was_after_the_upgrade(tmp_path):
    """With all that it had made, and all that was there beside it: no row is
    lost, and none has another value, but that a name is in the row of whom it
    names. The run then goes on from there to its
    end, and decides about all that it has made, before the upgrade too."""
    make_older(tmp_path, 3, (USER, "Ines", "Call me Nes."),
               (AGENT, "Leo", "b"), (USER, "Ines", "c"))
    connection = driver.connect(tmp_path / "memory.db", MEMORY_KEY)
    sqlite._configure(connection)
    connection.execute("BEGIN")
    for statement in HALF_DONE:
        connection.execute(statement)
    connection.execute("COMMIT")
    before = rows_of(connection)
    before |= _named_in_their_rows(before)
    connection.close()
    assert all(map(before.get, ("runs", "steps", "set_aside", "episodes",
                                "entities", "relationships", "day_start")))
    database = _opened(tmp_path)
    after = rows_of(database._connection)
    # What is new is empty, but that the run was answered.
    assert {table: after[table] for table in after.keys() - before.keys()
            } == {**dict.fromkeys((
                "event_versions", "event_episodes", "moment_episodes",
                "pending_requests", "moments_given", "refused_episodes",
                "refused_moments", "refused_joins", "episodes_left_out",
                "events_left_out", *OF_7), []),
                "functions_answered": [(2, "extract")]}
    for table, rows in before.items():
        # What versions 4 and 5 gave a row says nothing.
        more = (None,) * (table in ("runs", "steps", "episode_mentions"))
        assert after[table] == [_as_it_is_after(table, (*row, *more))
                                for row in rows], table
    assert database._connection.execute("PRAGMA foreign_key_check"
                                        ).fetchall() == []
    with database.reading(60, lambda: False) as unit:
        assert unit.last_run().at == At("extract", 3)
        assert set_aside(unit, unit.last_run()) == 1
        assert unit.episode(1).text == "Ines asked to be called Nes."
    run = Runs(database, tmp_path / "settings.json", Model(decides=[
        decision((None, 1, 2), moments=[(1, 1)], pending=[1])])).start()
    ended = run.ended({"task_id": "2" * 32})
    run.stop()
    assert (ended["state"], ended["done"], ended["set_aside"]) == (
        "completed", 5, 1)
    assert run.model.asked[0].numbers == [3] and run.read() == [1, 3]
    assert [each.function for each in run.model.calls] == [
        "extract", "decide", "decide_event"]
    assert [each.event for each in run.episodes()] == [1, 1]
    assert run.memory.read_moments()["rows"][0]["episodes"] == ["episode:1"]
    assert [each["id"] for each in run.memory.read_instructions()["pending"][
        "rows"]] == ["episode:1"]
    database.close()


# A memory of version 4, or of 5, with an event, told by a run that completed,
# and a run that was cut off as it read the last message, or once it had
# decided that this tells of the event too.
_EPISODE = ("INSERT INTO episodes (id, run, first_message, day, kind, "
            "lasting, said_by, text) VALUES ({0}, {1}, {0}, '2026-12-07', "
            "'said', 0, 'user', '{2}')")
_NAMES = ("INSERT INTO episode_messages VALUES ({0}, {0})",
          "INSERT INTO episode_entities VALUES ({0}, 1, 1)",
          "INSERT INTO episode_mentions (episode, place, name, alike, "
          "subject) VALUES ({0}, 1, '{1}', 'the petrel', 0)")
_EXTRACTED = ("INSERT INTO steps VALUES ({0}, {1}, 'extract', {2}, {2}, NULL, "
              "NULL, '{{\"new_entities\":[],\"episodes\":[]}}', NULL)")
CUT_OFF = (
    "INSERT INTO day_start VALUES (1, 4, 'file')",
    f"INSERT INTO runs VALUES (1, '{'1' * 32}', 'completed', 'user', {AT}, "
    f"2, NULL, {AT}, {AT}, 'claude_code', NULL, 'small', NULL, 4, 0, 1, "
    f"NULL, NULL, NULL, 0, '0.5.0', NULL, NULL, NULL, NULL, 4, 'file', NULL)",
    *(each.format(1, "the Petrel") for each in _NAMES),
    _EPISODE.format(1, 1, "The Petrel, a ferry, sank."),
    *(each.format(2, "THE Petrel") for each in _NAMES),
    _EPISODE.format(2, 1, "Ines heard that the Petrel, a ferry, sank."),
    "INSERT INTO event_episodes VALUES (1, 1, 1), (1, 1, 2)",
    f"INSERT INTO event_versions VALUES (1, 1, {AT}, 'decide_event', NULL, "
    f"'The Petrel, a ferry, sank.', NULL, NULL, NULL, NULL)",
    f"INSERT INTO runs VALUES (2, '{'2' * 32}', 'working', 'clock', {AT}, 4, "
    f"NULL, {AT}, NULL, NULL, 'claude_code', NULL, 'small', NULL, 3, 0, 1, "
    f"'extract', 4, NULL, 1, '0.5.0', NULL, NULL, NULL, NULL, 4, 'file', "
    f"NULL)",
    _EXTRACTED.format(1, 2, 3),
    *(each.format(3, "the Petrel") for each in _NAMES),
    _EPISODE.format(3, 2, "The Petrel, a ferry, went down in the night."))
IN_THE_DECIDING = (
    _EXTRACTED.format(2, 2, 4),
    "INSERT INTO steps VALUES (3, 2, 'decide', 3, 3, NULL, NULL, "
    "'{\"batch\":[3],\"episodes\":[3],\"moments\":[],\"answer\":"
    "{\"joins\":[{\"event\":1,\"episodes\":[3]}],\"relationships\":[],"
    "\"moments\":[],\"pending\":[]},\"kept\":{\"joins\":[{\"event\":1,"
    "\"episodes\":[3]}],\"relationships\":[],\"moments\":[],"
    "\"pending\":[]}}', NULL)",
    "UPDATE runs SET function = 'decide_event', at_message = 3, at_call = 1 "
    "WHERE id = 2")


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("cut_off, calls", [
    (CUT_OFF, ["extract", "decide", "decide_event"]),
    ((*CUT_OFF, *IN_THE_DECIDING), ["decide_event"])],
    ids=["in extract", "in the deciding"])
def test_a_memory_of_a_release_before_is_gone_on_with(tmp_path, cut_off,
                                                      calls, version):
    """No row of it is changed, but for where a name is, its episodes keep
    their texts, and of their mentions nothing is said until a message says it.
    It is searched as before, each index is whole, and the run goes on where it
    was."""
    make_older(tmp_path, version, *((USER, "Ines", text) for text in "abcd"))
    connection = driver.connect(tmp_path / "memory.db", MEMORY_KEY)
    sqlite._configure(connection)
    connection.execute("BEGIN")
    for statement in cut_off:
        connection.execute(statement)
    connection.execute("COMMIT")
    before = rows_of(connection)
    before |= _named_in_their_rows(before)
    connection.close()
    database = _opened(tmp_path)
    assert _version(tmp_path / COPY) == version
    connection = database._connection
    assert rows_of(connection) == {
        "moments_given": [], "refused_episodes": [], "refused_moments": [],
        "refused_joins": [], "episodes_left_out": [], "events_left_out": [],
        **dict.fromkeys(OF_7, []),
        "functions_answered": [
            *[(2, "decide")] * ("extract" not in calls), (2, "extract")], **{
            table: [_as_it_is_after(table, (
                *row, *(None,) * (table == "episode_mentions" and
                                  version == 4))) for row in rows]
            for table, rows in before.items()}}

    def whole():
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        for table in ("messages", "moments", "episodes", "events"):
            for index in ("text", "characters"):
                connection.execute(
                    f"INSERT INTO {table}_{index} ({table}_{index}, rank) "
                    f"VALUES ('integrity-check', 1)")

    whole()
    memory = Memory(database, lambda: 4)
    for word, found in (("ferry", ["event:1", "episode:3"]),
                        ("heard", ["event:1"]), ("night", ["episode:3"])):
        assert [row["id"] for row in memory.search_text(
            word, ["event", "episode"])["rows"]] == found
    assert memory.read_event("event:1")["event"]["mentions"] == [
        {"name": "THE Petrel", "what": None}]
    run = Runs(database, tmp_path / "settings.json", Model(
        answered(told_in(4, "The Petrel was raised.", mentions=["the Petrel"],
                         things=[{"name": "the Petrel", "what": "a ferry"}])),
        decides=[decision((1, 3))][:len(calls) - 1])).start()
    ended = run.ended({"task_id": "2" * 32})
    run.stop()
    assert ended["state"] == "completed"
    assert [each.function for each in run.model.calls] == calls
    assert memory.read_event("event:1")["event"]["told"] == 3
    first = run.episodes()[0]
    assert first.text == "The Petrel, a ferry, sank."
    assert first.what == ({"the Petrel": "a ferry"} if len(calls) > 1 else {})
    whole()
    database.close()


# A memory of version 5 whose completed run was refused the second of its two
# batches, and whose last run failed with another that was refused; and which
# settled the moments of its steps in these alone: the first as the completed
# run was given it; the second as it then was, and since restored to what it
# was before any run; the third by the failed run; and the fourth by that too,
# to which it was refused.
def _told_by(run, *episodes):
    return [statement for number in episodes for statement in (
        *(each.format(number) for each in _NAMES[:2]),
        _EPISODE.format(number, run, f"Ines told of {number}."))]


def _decided(id, run, first, last, batch, moments, answer):
    kept = {"joins": [], "relationships": [], "moments": [], "pending": []}
    held = json.dumps({"batch": batch, "episodes": batch or [],
                       "moments": moments, "answer": answer and kept,
                       "kept": kept})
    return (f"INSERT INTO steps VALUES ({id}, {run}, 'decide', {first}, "
            f"{last}, NULL, NULL, '{held}', NULL)")


def _kept(moment, version, source, what, last):
    return (f"INSERT INTO moment_versions VALUES ({moment}, {version}, {AT}, "
            f"'keep_moment', {source}, '{what}', 'n', {AT}, {last})")


def _failed(run):
    return (f"INSERT INTO runs VALUES ({run}, '{f'{run}' * 32}', 'failed', "
            f"'clock', {AT}, 6, NULL, {AT}, {AT}, 'claude_code', NULL, "
            f"'small', NULL, 3, 0, 1, 'decide', 5, NULL, 0, '0.5.0', "
            f"'model_unavailable', 'Gone.', NULL, NULL, 4, 'file', NULL)")


REFUSED_5 = (
    "INSERT INTO day_start VALUES (1, 4, 'file')", CUT_OFF[1], _failed(2),
    *_told_by(1, 1, 2), *_told_by(2, 3, 4, 5, 6),
    *(_EXTRACTED.format(id, 1 + (id > 2), id) for id in range(1, 7)),
    _kept(1, 1, "NULL", "After b", 2), _kept(2, 1, "NULL", "After a", 1),
    _kept(2, 2, 1, "After b too", 2), _kept(2, 3, 1, "After a", 1),
    _kept(3, 1, "NULL", "After d", 4), _kept(4, 1, "NULL", "After c", 3),
    _decided(7, 1, 1, 1, [1], [[1, 1], [2, 2]], True),
    _decided(8, 1, 2, 2, [2], [], None),
    _decided(9, 2, 3, 4, [3, 4], [], None),
    _decided(10, 2, "NULL", "NULL", None, [[3, 1]], True),
    _decided(11, 2, "NULL", "NULL", None, [[4, 1]], None))


@pytest.mark.parametrize("since", [
    (), (_failed(3), _decided(12, 3, 3, 4, [3, 4], [], None))],
    ids=["refused once", "refused twice"])
def test_what_was_refused_and_what_was_settled_before_is_so_after(
        tmp_path, monkeypatch, since):
    """What was refused waits, by whichever run it was, and is asked about once
    more, since its steps do not say how often and what for it was; and then
    with another model alone. It is given beside nothing until then. Of the
    moments that is asked about which no run was given, and by itself the one
    that was refused."""
    monkeypatch.setattr(limits, "BATCH", 2)
    make_older(tmp_path, 5, *((USER, "Ines", text) for text in "abcdefg"))
    connection = driver.connect(tmp_path / "memory.db", MEMORY_KEY)
    sqlite._configure(connection)
    connection.execute("BEGIN")
    for statement in (*REFUSED_5, *since):
        connection.execute(statement)
    connection.execute("COMMIT")
    connection.close()
    database = _opened(tmp_path)
    assert database._connection.execute(
        "SELECT * FROM moments_given").fetchall() == [(1, 1), (2, 2), (3, 1)]
    by = 3 if since else 2
    assert database._connection.execute(
        "SELECT * FROM refused_episodes").fetchall() == [
        (2, 2, 1, 1, "claude_code", None, 1, 0),
        *((number, 3, by, 1, "claude_code", None, 1, 0)
          for number in (3, 4))]
    assert database._connection.execute(
        "SELECT * FROM refused_moments").fetchall() == [
        (4, 1, 2, 1, "claude_code", None)]
    run = Runs(database, tmp_path / "settings.json", Model(
        decides_otherwise=unless("told of 3", RefusedByModel("No."),
                                 nothing_joined))).start()

    def asked(*said, model=None):
        """The episodes of each call and its moments, once the run asked for
        after these has completed."""
        before = len(run.model.decided)
        run.say(*said)
        if model:
            run.choices.change_settings({"model": model})
        assert run.run()["state"] == "completed"
        return [(each.episodes, [line.split(": ")[1] for line in
                                 each.part("moments") if line])
                for each in run.model.decided[before:]]

    assert asked() == [
        ([5, 6], []), ([7], []), ([2], []), *[([3, 4], [])] * 4,
        *[([3], [])] * 4, ([4], []), ([1], ["After a (n)"]),
        ([1, 2], ["After c (n)"])]
    assert asked("h") == [([8], [])]
    assert asked(model="large") == [([3], [])] * 4
    run.stop()
    database.close()


def _joined(id, first, episode, joins, answer, run=1):
    held = json.dumps({"episode": episode, "joins": joins, "answer": answer})
    return (f"INSERT INTO steps VALUES ({id}, {run}, 'decide_event', {first}, "
            f"{first}, NULL, NULL, '{held}', {id})")


def _decided_as_joins(*episodes):
    """What a step of decide says of these, of which each two that follow one
    another are one thing."""
    kept = {"joins": [{"event": None, "episodes": [*pair]} for pair in
                      zip(episodes[::2], episodes[1::2], strict=True)],
            "relationships": [], "moments": [], "pending": []}
    return json.dumps({"batch": episodes, "episodes": episodes,
                       "moments": [], "answer": kept, "kept": kept})


def _made_of_5(folder, texts, statements):
    """A memory of version 5 that holds these messages, and what these
    statements write, each with what it is given."""
    make_older(folder, 5, *((USER, "Ines", text) for text in texts))
    connection = driver.connect(folder / "memory.db", MEMORY_KEY)
    sqlite._configure(connection)
    connection.execute("BEGIN")
    for statement in statements:
        connection.execute(*([statement] if isinstance(statement, str) else
                             statement))
    connection.execute("COMMIT")
    connection.close()


def test_a_join_that_was_refused_before_waits_after(tmp_path):
    """Since nothing had written its event: two of the three of a batch, of
    which the run that completed had left each. It is asked about once more,
    and what was answered is not."""
    joins = [{"event": None, "episodes": [number, number + 3]}
             for number in (1, 2, 3)]
    kept = {"joins": joins, "relationships": [], "moments": [], "pending": []}
    decided = json.dumps({"batch": [*range(1, 7)],
                          "episodes": [*range(1, 7)], "moments": [],
                          "answer": kept, "kept": kept})
    make_older(tmp_path, 5, *((USER, "Ines", text) for text in "abcdef"))
    connection = driver.connect(tmp_path / "memory.db", MEMORY_KEY)
    sqlite._configure(connection)
    connection.execute("BEGIN")
    for statement in (
            REFUSED_5[0], CUT_OFF[1].replace("2, NULL", "6, NULL", 1),
            *_told_by(1, *range(1, 7)),
            *(_EXTRACTED.format(id, 1, id) for id in range(1, 7)),
            f"INSERT INTO steps VALUES (7, 1, 'decide', 1, 6, NULL, NULL, "
            f"'{decided}', NULL)",
            _joined(8, 1, 1, [1], None), _joined(9, 1, 1, [2], {
                "events": [{"join": 2, "one_thing": False}]}),
            _joined(10, 1, 1, [3], None)):
        connection.execute(statement)
    connection.execute("COMMIT")
    connection.close()
    database = _opened(tmp_path)
    assert database._connection.execute(
        "SELECT * FROM refused_joins").fetchall() == [
        (7, number, 1, 1, "claude_code", None) for number in (1, 3)]
    run = Runs(database, tmp_path / "settings.json").start()
    given = run.ask()
    assert run.ended(given)["undecided"] == 0
    assert [each.joins for each in run.model.calls] == [{1: [1, 4],
                                                         3: [3, 6]}]
    assert [each.event for each in run.episodes()] == [1, None, 2] * 2
    run.stop()
    database.close()


def test_a_join_of_a_batch_that_was_refused_before_is_of_its_answer(tmp_path):
    """The batch was refused to a run that failed, and decided about by the
    next, which was refused the event of one of its joins. The step that has
    no answer says of no join, though it stands at the same message and is of
    the same episodes."""
    _made_of_5(tmp_path, "abcdef", [
        REFUSED_5[0], _failed(1), CUT_OFF[1].replace(
            f"1, '{'1' * 32}'", f"2, '{'2' * 32}'").replace(
            "2, NULL", "6, NULL", 1), *_told_by(1, *range(1, 7)),
        *(_EXTRACTED.format(id, 1, id) for id in range(1, 7)),
        _decided(7, 1, 1, 6, [*range(1, 7)], [], None),
        ("INSERT INTO steps VALUES (8, 2, 'decide', 1, 6, NULL, NULL, ?, "
         "NULL)", [_decided_as_joins(*range(1, 7))]),
        _joined(9, 1, 1, [1, 3], {"events": [
            {"join": number, "one_thing": False} for number in (1, 3)]},
            run=2), _joined(10, 1, 1, [2], None, run=2)])
    database = _opened(tmp_path)
    assert database._connection.execute(
        "SELECT * FROM refused_joins").fetchall() == [
        (8, 2, 2, 1, "claude_code", None)]
    run = Runs(database, tmp_path / "settings.json").start()
    assert run.run()["undecided"] == 0
    assert [each.joins for each in run.model.calls] == [{2: [3, 4]}]
    run.stop()
    database.close()


def test_the_joins_that_were_refused_are_found_without_a_look_at_every_step(
        tmp_path, monkeypatch):
    """For each of them: what the upgrade does for that grows with the steps
    there are, and not with these as often as there are joins. It is counted by
    what SQLite does, a hundred for each step at the most, whatever the
    machine is."""
    joins, looks = 500, []
    firsts = range(1, 2 * joins, 2)
    _made_of_5(tmp_path, ["a"] * 2 * joins, [
        REFUSED_5[0], CUT_OFF[1].replace("2, NULL", f"{2 * joins}, NULL", 1),
        *_told_by(1, *range(1, 2 * joins + 1)),
        *(_EXTRACTED.format(id, 1, id) for id in range(1, 2 * joins + 1)),
        *(("INSERT INTO steps VALUES (NULL, 1, 'decide', ?, ?, NULL, NULL, ?, "
           "NULL)", [first, first + 1, _decided_as_joins(first, first + 1)])
          for first in firsts),
        *(_joined("NULL", first, first, [1], None) for first in firsts)])

    class Looked:
        """A connection that says how much SQLite does for the joins."""

        def __init__(self, connection):
            self.held = connection

        def __getattr__(self, name):
            return getattr(self.held, name)

        def execute(self, statement, *given):
            if not statement.startswith("INSERT INTO refused_joins"):
                return self.held.execute(statement, *given)
            self.held.set_progress_handler(lambda: looks.append(1), 1000)
            try:
                return self.held.execute(statement, *given)
            finally:
                self.held.set_progress_handler(None, 0)

    upgrade = schema.upgrade
    monkeypatch.setattr(schema, "upgrade", lambda connection, keep: upgrade(
        Looked(connection), keep))
    database = _opened(tmp_path)
    count = database._connection.execute
    assert count("SELECT count(*) FROM refused_joins").fetchone() == (joins,)
    steps, = count("SELECT count(*) FROM steps").fetchone()
    assert steps == 4 * joins and 1000 * len(looks) < 100 * steps
    database.close()


# A memory of version 6, by SQL alone: four messages that a completed run took
# in, and the rest, of which a second run made an episode of each and decided
# about most of them.
def _run_of_6(number, state, through):
    ended = ("NULL, NULL" if state == "working" else AT)
    failure = "'model_unavailable', 'Gone.'" if state == "failed" else \
        "NULL, NULL"
    return (f"INSERT INTO runs (id, task, state, requested_by, requested_at, "
            f"requested_offset, through, started_at, started_offset, "
            f"ended_at, ended_offset, provider, count, counted_by, failure, "
            f"failure_message, day_start_hour, day_start_set_by) VALUES "
            f"({number}, '{f'{number}' * 32}', '{state}', 'user', {AT}, "
            f"{through}, {AT}, {ended}, 'claude_code', 0, '0.5.0', "
            f"{failure}, 4, 'file')")


def _episode_of_6(number, run, *about, kind="said", lasting=1, thing=None):
    """An episode of the message of its number, which names Ines beside those
    it is about."""
    return [f"INSERT INTO episode_messages VALUES ({number}, {number})",
            *(f"INSERT INTO episode_entities VALUES ({number}, {each}, "
              f"{int(each in about)}, {number})" for each in {1, *about}),
            *([f"INSERT INTO episode_mentions VALUES ({number}, 1, '{thing}', "
               f"'{thing}', 1, NULL, {number})"] if thing else []),
            f"INSERT INTO episodes (id, run, first_message, day, kind, "
            f"lasting, said_by, text) VALUES ({number}, {run}, {number}, "
            f"'2026-12-07', '{kind}', {lasting}, 'user', 'Of {number}.')"]


def _event_of_6(number, version, *episodes):
    return [*(f"INSERT INTO event_episodes VALUES ({number}, {version}, "
              f"{each})" for each in episodes),
            f"INSERT INTO event_versions VALUES ({number}, {version}, {AT}, "
            f"'decide_event', {version - 1 or 'NULL'}, 'Known.', NULL, NULL, "
            f"NULL, NULL)"]


def _decided_of_6(id, run, episodes, joins=(), pairs=(), answered=True):
    kept = {"joins": [{"event": event, "episodes": list(each)}
                      for event, *each in joins], "relationships": [
        {"first": first, "second": second, "because": [
            f"episode:{each}" for each in because]}
        for first, second, *because in pairs], "moments": [], "pending": []}
    return ("INSERT INTO steps VALUES (?, ?, 'decide', ?, ?, NULL, NULL, ?, "
            "NULL)", (id, run, episodes[0], episodes[-1], json.dumps({
                "batch": episodes, "episodes": episodes,
                "answer": kept if answered else None, "kept": kept,
                "again": False})))


def _written_of_6(id, run, episode, answers):
    """A step of decide_event, by the first episode of the decision, with
    whether each of its joins is one thing; or with no answer."""
    return ("INSERT INTO steps VALUES (?, ?, 'decide_event', ?, ?, NULL, "
            "NULL, ?, ?)", (id, run, episode, episode, json.dumps({
                "episode": episode, "joins": [*answers],
                "answer": None if None in answers.values() else {"events": [
                    {"join": number, "one_thing": one, "text": "Known.",
                     "from": None, "to": None}
                    for number, one in answers.items()]}}), id))


def _of_6(state):
    """The statements of that memory, whose second run is as state says."""
    since = [
        *_episode_of_6(5, 2, 3), *_episode_of_6(6, 2, 3, kind="asked"),
        *_episode_of_6(7, 2, 3, lasting=0),
        *_episode_of_6(8, 2, thing="Rex"),
        *_episode_of_6(9, 2, 3, thing="Rex"), *_episode_of_6(10, 2, 3),
        *_episode_of_6(11, 2, 1), *_episode_of_6(12, 2, 3),
        *_episode_of_6(13, 2, 3), *_episode_of_6(14, 2, 3),
        *_episode_of_6(15, 2, 3, kind="asked"),
        *_episode_of_6(16, 2, 3, lasting=0),
        *_episode_of_6(17, 2, 3, lasting=0),
        *_episode_of_6(18, 2, thing="Rex"),
        *_episode_of_6(19, 2, 3, lasting=0), *_episode_of_6(20, 2, 3),
        *_episode_of_6(21, 2, 3)]
    return [
        "INSERT INTO day_start VALUES (1, 4, 'file')",
        "INSERT INTO entities (id) VALUES (3)",
        f"INSERT INTO entity_profile_versions VALUES (3, 1, {AT}, 'extract', "
        f"NULL, 'Mara', '[]', 'Somebody.', '', '', '')",
        _run_of_6(1, "completed", 4), _run_of_6(2, state, 21),
        *(each for number in range(1, 5)
          for each in _episode_of_6(number, 1, 3)),
        *since,
        ("INSERT INTO steps VALUES (100, 2, 'extract', 5, 21, NULL, NULL, "
         "'{\"new_entities\":[],\"episodes\":[]}', NULL)", ()),
        # By the completed run: an event, and a join that was refused to it.
        *_event_of_6(1, 1, 1, 2),
        _decided_of_6(1, 1, [1, 2, 3, 4], [(None, 1, 2), (None, 3, 4)],
                      [(3, 1, 2, 4)]),
        _written_of_6(2, 1, 1, {1: True}), _written_of_6(3, 1, 1, {2: None}),
        # By the second: that join is written, and of its own one joins the
        # event there was, two are not one thing, of two the event was
        # refused, and an event with a request, one of a day alone and one that
        # is of a thing alone by what of it lasts are written. A batch of one
        # was refused.
        *_event_of_6(2, 1, 3, 4), *_event_of_6(1, 2, 1, 2, 5),
        *_event_of_6(3, 1, 14, 15), *_event_of_6(4, 1, 16, 17),
        *_event_of_6(5, 1, 18, 19),
        _written_of_6(4, 2, 1, {2: True}),
        _decided_of_6(5, 2, [*range(5, 20)], [
            (1, 5), (None, 9, 10), (None, 11, 12), (None, 14, 15),
            (None, 16, 17), (None, 18, 19)],
            [(1, 2, 13), (1, 3, 9, 8)]),
        _written_of_6(6, 2, 5, {1: True, 2: False, 4: True, 5: True,
                                6: True}),
        _written_of_6(7, 2, 5, {3: None}),
        "INSERT INTO refused_joins VALUES (5, 3, 2, 1, 'claude_code', NULL)",
        _decided_of_6(8, 2, [20], answered=False),
        "INSERT INTO refused_episodes VALUES (20, 20, 2, 1, 'claude_code', "
        "NULL, 0, 0)",
        *([] if state == "working" else [_decided_of_6(9, 2, [21])])]


def _upgraded_from_6(folder, state, before=None):
    """That memory, opened by this release. before is given its rows as they
    were."""
    make_older(folder, 6, *((USER, "Ines", f"{number}")
                            for number in range(20)), (AGENT, "Leo", "b"))
    connection = driver.connect(folder / "memory.db", MEMORY_KEY)
    sqlite._configure(connection)
    connection.execute("BEGIN")
    for statement in _of_6(state):
        connection.execute(*([statement] if isinstance(statement, str) else
                             statement))
    connection.execute("COMMIT")
    if before is not None:
        before.update(rows_of(connection))
    connection.close()
    return _opened(folder)


@pytest.mark.parametrize("state, waits", [
    ("working", [(1, None), (2, None), (None, 9), (None, 10), (None, 11),
                 (None, 12), (None, 13)]),
    ("failed", [(1, None), (2, None), (None, 9), (None, 10), (None, 11),
                (None, 12), (None, 13), (None, 21)]), ("completed", [])])
def test_what_was_decided_since_the_last_that_completed_waits_for_a_profile(
        tmp_path, state, waits):
    """Of a memory of version 6: each thing that lasts and that is about
    somebody, but for requests, and so also an event whose join a completed
    run was refused; and none that a completed run had decided about. The
    pairs are those of every decision there was, whichever run made it."""
    before = {}
    database = _upgraded_from_6(tmp_path, state, before)
    after = rows_of(database._connection)
    assert database._connection.execute(
        "SELECT event, episode FROM to_take_in WHERE run IS NULL "
        "ORDER BY event IS NULL, event, episode").fetchall() == waits
    assert len(after["to_take_in"]) == len(waits)
    assert after["pairs_named"] == [
        (1, 2, 1, 3), (2, 4, 1, 3), (3, 13, 1, 2), (4, 9, 1, 3),
        (5, 8, 1, 3)]
    # Nothing else is changed, but for where a name is, and nothing says that
    # a profile is stale.
    before |= _named_in_their_rows(before)
    empty = (None, None)
    more = {"steps": empty, "runs": (*empty, 0)}
    assert {table: after[table] for table in before} == {
        table: [(*row, *more.get(table, ())) for row in rows]
        for table, rows in before.items()}
    assert after["sources"] == after["stale_marks"] == after[
        "refused_profiles"] == []
    assert database._connection.execute(
        "PRAGMA foreign_key_check").fetchall() == []
    database.close()


@pytest.mark.parametrize("state, since", [("working", [21]), ("failed", [])])
def test_a_run_gone_on_with_has_what_was_decided_before_the_upgrade_too(
        tmp_path, state, since):
    """And what it decides about itself beside it: what is left, and what was
    refused before and has an answer by now. The profiles are told of each of
    it once."""
    _upgraded_from_6(tmp_path, state).close()
    database = _opened(tmp_path)
    run = Runs(database, tmp_path / "settings.json").start()
    if state == "working":
        # What was refused to it is for the next to ask about.
        assert run.ended({"task_id": "2" * 32})["undecided"] == 3
    ended = run.run()
    assert (ended["state"], ended["undecided"]) == ("completed", 0)
    assert [each.function for each in run.model.decided] == [
        *["decide"] * len(since), "decide", "decide_event"]
    assert sorted(id for each in run.model.updated for id in each.told) == [
        "episode:10", "episode:13", "episode:20", "episode:21", "episode:9",
        "event:1", "event:2", "event:6"]
    with database.reading(60, lambda: False) as unit:
        assert unit.waiting() == []
    assert run.memory.read_event("event:6")["event"]["episodes"] == [
        "episode:11", "episode:12"]
    run.stop()
    database.close()


def _profile_of_7(entity, version, by, name, others, line, facts=""):
    """A version of a person's profile as version 7 has one, with its
    names."""
    return (f"INSERT INTO entity_profile_versions VALUES ({entity}, "
            f"{version}, {AT}, '{by}', {version - 1 or 'NULL'}, '{name}', "
            f"'{json.dumps(others)}', '{line}', '{facts}', '', '')")


def _rename_of_7(version, name, others):
    """What version 7 wrote as the user's message came under a new name, with
    the mark that the version before had."""
    return [
        f"INSERT INTO messages (key, time, utc_offset, sender, name, text, "
        f"attachments) VALUES ('{name}', {AT}, 'user', '{name}', 'a', '[]')",
        _profile_of_7(1, version, "record_message", name, others,
                      "The user.", "She rows."),
        f"INSERT INTO stale_marks VALUES ({version}, 1, NULL, {version}, "
        f"NULL, NULL, 2, 1, NULL)"]


# A memory of version 7, whose user was renamed twice after an update of their
# profile, which is marked, and in which an update gave Mara, who is entity 3,
# her name in the place of the one that she had.
NAMED_IN_7 = [
    "INSERT INTO day_start VALUES (1, 4, 'file')",
    "INSERT INTO entities (id) VALUES (3)",
    _profile_of_7(3, 1, "extract", "Mum", ["Mummy"], "Her mother."),
    _run_of_6(1, "completed", 3), *_episode_of_6(1, 1, 3),
    *_episode_of_6(2, 1, 1),
    _profile_of_7(1, 2, "update_entity_profile", "Ines", [], "The user.",
                  "She rows."),
    "INSERT INTO sources VALUES (1, 1, NULL, 2, NULL, NULL, 2)",
    "INSERT INTO stale_marks VALUES (2, 1, NULL, 2, NULL, NULL, 2, 1, NULL)",
    *_rename_of_7(3, "Zoe", ["Ines"]),
    *_rename_of_7(4, "Nes", ["Ines", "Zoe"]),
    _profile_of_7(3, 2, "update_entity_profile", "Mara", ["Mummy", "Mum"],
                  "Her mother.", "She bakes."),
    "INSERT INTO sources VALUES (2, 3, NULL, 2, NULL, NULL, 1)"]


def test_the_names_of_version_7_stand_in_the_rows_of_whom_they_name(
        tmp_path):
    """With every version of each profile, and what marks it. No text is
    changed, the next start changes nothing, and a name that comes then is
    taken as before."""
    make_older(tmp_path, 7, (USER, "Ines", "a"), (AGENT, "Leo", "b"),
               (USER, "Ines", "c"))
    connection = driver.connect(tmp_path / "memory.db", MEMORY_KEY)
    sqlite._configure(connection)
    connection.execute("BEGIN")
    for statement in NAMED_IN_7:
        connection.execute(statement)
    connection.execute("COMMIT")
    before = rows_of(connection)
    connection.close()
    database = _opened(tmp_path)
    after = rows_of(database._connection)
    assert after == before | _named_in_their_rows(before)
    assert after["entities"] == [
        (1, USER, 1, "Nes", '["Ines", "Zoe"]'), (2, AGENT, 1, "Leo", "[]"),
        (3, None, 1, "Mara", '["Mummy", "Mum"]')]
    assert _version(tmp_path / COPY) == 7
    database.close()
    copied = (tmp_path / COPY).stat()
    database = _opened(tmp_path)
    assert rows_of(database._connection) == after
    assert (tmp_path / COPY).stat() == copied
    memory = Memory(database, lambda: 4)
    for asked, version, says in (
            ("Mum", None, (2, "Mara", ["Mummy", "Mum"], "She bakes.")),
            ("Mara", 1, (1, "Mara", ["Mummy", "Mum"], "")),
            ("Zoe", None, (4, "Nes", ["Ines", "Zoe"], "She rows.")),
            ("Ines", 1, (1, "Nes", ["Ines", "Zoe"], ""))):
        row = memory.read_profile([asked], version)["profile"]
        assert (row["version"], row["name"], row["other_names"],
                row["facts"]) == says
        assert row["stale"] == (asked == "Zoe")
    memory.record_message(**said("later", "a", name="Ines"))
    assert parties(database)[USER] == (1, 4, "Ines", ["Zoe", "Nes"])
    assert database._connection.execute(
        "PRAGMA foreign_key_check").fetchall() == []
    database.close()


@pytest.mark.parametrize("version, where", [
    *product((1, 2), ("CREATE TABLE episodes ", "INSERT INTO entities ",
                      "INSERT INTO relationship_profile_versions ")),
    *product((1, 2, 3), ("CREATE TABLE event_versions ",
                         "DROP TRIGGER runs_not_changed_once_ended",
                         "CREATE INDEX episodes_of_a_day ")),
    *product((1, 3, 4), ("ALTER TABLE episode_mentions ",
                         "DROP VIEW episode_texts",
                         "CREATE VIEW episode_texts AS\n    SELECT id, text, ("
                         "\n        SELECT coalesce(group_concat(\n")),
    *product((1, 4, 5), ("ALTER TABLE runs ADD COLUMN leaves_aside ",
                         "ALTER TABLE runs DROP COLUMN answered",
                         "UPDATE set_aside SET not_taken ",
                         "INSERT INTO refused_episodes ",
                         "INSERT INTO moments_given ",
                         "INSERT INTO refused_joins ",
                         "UPDATE episode_mentions SET message ",
                         "CREATE TRIGGER episodes_where_their_mentions_are",
                         "DROP INDEX episode_entities_by_entity",
                         "DROP INDEX episode_mentions_said_to_be")),
    *product((1, 6), ("CREATE TABLE sources ", "INSERT INTO pairs_named ",
                      "INSERT INTO to_take_in (episode)",
                      "INSERT INTO to_take_in (event)",
                      "ALTER TABLE steps ADD COLUMN entity ",
                      "ALTER TABLE runs ADD COLUMN left_stale ",
                      "CREATE TRIGGER runs_not_changed_once_ended ",
                      "CREATE INDEX relationships_by_the_second")),
    *product((1, 7), ("DROP VIEW entity_profiles",
                      "ALTER TABLE entities ADD COLUMN name ",
                      "UPDATE entities ",
                      "ALTER TABLE entities ALTER COLUMN other_names ",
                      "ALTER TABLE entity_profile_versions DROP COLUMN name",
                      "ALTER TABLE entity_profile_versions DROP COLUMN other_",
                      "CREATE TRIGGER entities_renamed ",
                      "CREATE VIEW entity_profiles "))])
def test_a_process_killed_in_the_upgrade_leaves_the_older_memory(
        tmp_path, version, where):
    """At any statement of a step, and the next start makes the whole."""
    make_older(tmp_path, version, (USER, "Ines", "a"), (AGENT, "Leo", "b"))
    path = tmp_path / "memory.db"
    script = f"""if True:
        import os, sys
        from pathlib import Path
        sys.path[:0] = {[str(Path(driver.__file__).parents[3])]!r}
        from palace.outbound.sqlite import SqliteDatabase, driver, schema
        class Killed:
            def __init__(self, connection):
                self.held = connection
            def __getattr__(self, name):
                return getattr(self.held, name)
            def execute(self, statement, *given):
                if statement.startswith({where!r}):
                    self.held.execute(statement, *given)
                    os._exit(9)
                return self.held.execute(statement, *given)
        upgrade = schema.upgrade
        schema.upgrade = lambda connection, keep: upgrade(
            Killed(connection), keep)
        SqliteDatabase(Path({str(path)!r}), lambda: {MEMORY_KEY!r}).open()"""
    assert subprocess.run([sys.executable, "-c", script], timeout=60,
                          env=os.environ).returncode == 9
    assert _version(path) == _version(tmp_path / COPY) == version
    database = _opened(tmp_path)
    assert parties(database) == {USER: (1, 1, "Ines", []),
                                 AGENT: (2, 1, "Leo", [])}
    assert len(_relationships(database)) == 1
    database.close()
    assert _version(path) == schema.VERSION
