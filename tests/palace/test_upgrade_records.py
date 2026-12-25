"""The upgrade that brings the records of a run: the parties of a log that is
there already, from files made by the statements of the versions before, and
what a process that is killed on the way leaves."""

import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from palace.core.memory import Memory
from palace.outbound.sqlite import driver, schema
from support import MEMORY_KEY, said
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
    """Their numbers, their names, their relationship: all but how many
    versions there are, of which an upgrade makes one."""
    folder = tmp_path / "older"
    folder.mkdir()
    make_older(folder, version, *((*each, "a") for each in LOGS[log]))
    upgraded = _opened(folder)
    for place, (sender, name) in enumerate(LOGS[log]):
        memory.record_message(**said(str(place), "a", sender=sender,
                                     name=name))

    def held(database):
        return {role: (number, *names) for role, (number, _, *names) in
                parties(database).items()}

    assert held(upgraded) == held(database)
    assert len(held(upgraded)) == len({sender for sender, _ in LOGS[log]})
    assert [row[:3] + row[4:] for row in _relationships(upgraded)] == \
        [row[:3] + row[4:] for row in _relationships(database)]
    assert upgraded._connection.execute(
        "SELECT entity, version, made_by, made_from, line, facts, state, "
        "essence FROM entity_profile_versions ORDER BY entity").fetchall() \
        == sorted((number, 1, "upgrade", None, f"The {role}.", "", "", "")
                  for role, (number, *_) in held(upgraded).items())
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
    assert parties(database) == {USER: (1, 2, "Ines", ["Zoe"]),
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


@pytest.mark.parametrize("where", [
    "CREATE TABLE episodes ", "INSERT INTO entities ",
    "INSERT INTO relationship_profile_versions "])
@pytest.mark.parametrize("version", [1, 2])
def test_a_process_killed_in_the_upgrade_leaves_the_older_memory(
        tmp_path, version, where):
    """At any statement of the step, and the next start makes the whole."""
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
