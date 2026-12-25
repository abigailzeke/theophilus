"""The command restore: an earlier version made current again, beside the
service, without it, and at once with an edit; what it refuses, with every
file as it was; and what it prints."""

import json
import signal
import threading
import time
from datetime import UTC, datetime

import pytest

from palace.core.failures import Failure
from palace.core.versions import found, restore
from palace.outbound.sqlite import (
    SqliteDatabase,
    characters,
    driver,
    schema,
)
from palace.ports.db import StorageUnavailable
from support import MEMORY_KEY, added, at_once, record, said
from test_serve import service  # noqa: F401
from test_upgrade import make_older


def _edit(find, replace):
    return [{"find": find, "replace": replace}]


def _clock():
    return datetime.now(UTC)


# The core's own function.

def test_a_restored_version_is_equal_to_the_earlier_and_made_from_it(
        memory, database):
    record(memory, "a", time="2026-12-07T18:15:00.000+08:00")
    memory.edit_instructions(0, added("One."))
    memory.edit_instructions(1, _edit("One", "Two"))
    assert restore(database, _clock, "instructions", 1) == (3, True)
    assert memory.read_instructions()["instructions"] == {
        "version": 3, "text": "One."}
    memory.keep_moment("One", "Why")
    record(memory, "b", time="2026-12-07T18:15:00.000-03:00")
    memory.keep_moment("Two", "Why", "moment:1")
    assert restore(database, _clock, "moment:1", 1) == (3, True)
    [third, second, first] = memory.read_moments("moment:1")["rows"]
    # Kept when it was kept then, and after the same message.
    assert third == {**first, "version": 3}
    assert second["kept_at"].endswith("-03:00")
    held = database._connection.execute(
        "SELECT made_by, made_from, last_message, made_offset "
        "FROM moment_versions ORDER BY version").fetchall()
    assert held == [("keep_moment", None, 1, 480),
                    ("keep_moment", 1, 2, -180), ("restore", 1, 1, -180)]
    held = database._connection.execute(
        "SELECT made_by, made_from, edits FROM instructions_versions "
        "ORDER BY version").fetchall()
    assert held == [
        ("edit_instructions", None, json.dumps(added("One."),
                                               separators=(",", ":"))),
        ("edit_instructions", 1, json.dumps(_edit("One", "Two"),
                                            separators=(",", ":"))),
        ("restore", 1, "[]")]
    # When it was made is now, and not when it was kept.
    [[made, kept]] = database._connection.execute(
        "SELECT made_at, kept_at FROM moment_versions WHERE version = 3")
    assert made > kept


def test_what_is_current_already_is_not_written_again(memory, database):
    """The current version itself, one equal to it, and one restored
    twice."""
    memory.edit_instructions(0, added("One."))
    memory.edit_instructions(1, _edit("One", "Two"))
    for version, current in ((2, (2, False)), (1, (3, True)), (1, (3, False)),
                             (3, (3, False)), (2, (4, True))):
        assert restore(database, _clock, "instructions", version) == current
    memory.keep_moment("One", "Why")
    memory.keep_moment("Two", "Why", "moment:1")
    for version, current in ((2, (2, False)), (1, (3, True)),
                             (1, (3, False))):
        assert restore(database, _clock, "moment:1", version) == current


def test_the_same_words_kept_at_another_time_are_another_version(
        memory, database):
    memory.keep_moment("One", "Why")
    memory.keep_moment("Two", "Why", "moment:1")
    record(memory, "a")
    memory.keep_moment("One", "Why", "moment:1")
    assert restore(database, _clock, "moment:1", 1) == (4, True)
    rows = memory.read_moments("moment:1")["rows"]
    assert rows[0]["kept_at"] == rows[3]["kept_at"]


def test_a_restored_moment_is_searched_for_by_its_words(memory, database):
    memory.keep_moment("The harbour \u6771\u4eac", "Why")
    memory.keep_moment("A boat", "Why", "moment:1")
    restore(database, _clock, "moment:1", 1)
    for words, count in (("harbour", 1), ("\u4eac", 1), ("boat", 0)):
        assert len(memory.search_text(words)["rows"]) == count


@pytest.mark.parametrize("name, version, kind", [
    ("instructions", 0, "invalid_argument"),
    ("instructions", 3, "invalid_argument"),
    ("instructions", 10 ** 30, "invalid_argument"),
    ("moment:1", 2, "invalid_argument"), ("moment:2", 1, "unknown_record"),
    (f"moment:{2 ** 63}", 1, "unknown_record")])
def test_a_record_or_a_version_there_is_not_is_refused(memory, database,
                                                       name, version, kind):
    memory.edit_instructions(0, added("One."))
    memory.edit_instructions(1, _edit("One", "Two"))
    memory.keep_moment("One", "Why")
    with pytest.raises(Failure) as failure:
        restore(database, _clock, name, version)
    assert failure.value.kind == kind
    assert memory.read_instructions()["instructions"]["version"] == 2


def test_nothing_is_restored_while_a_run_is_recorded_as_working(
        memory, database, runs):
    """One that a stop cut off among them. It is looked for within the
    restore's own transaction."""
    memory.edit_instructions(0, added("One."))
    memory.edit_instructions(1, _edit("One", "Two"))
    run = runs().start()
    run.model.otherwise = run.model.waits
    run.say("a")
    given = run.ask()
    run.model.begun()
    for _ in range(2):
        with pytest.raises(Failure, match="Nothing was restored"):
            restore(database, _clock, "instructions", 1)
        run.stop()
        assert run.status(given)["state"] == "working"
    assert memory.read_instructions()["instructions"]["version"] == 2
    runs().start().ended(given)
    assert restore(database, _clock, "instructions", 1) == (3, True)


def test_an_edit_sent_again_after_a_restore_is_a_conflict(memory, database):
    """And one that rests on the restored version is made."""
    memory.edit_instructions(0, added("One."))
    memory.edit_instructions(1, _edit("One", "Two"))
    restore(database, _clock, "instructions", 1)
    with pytest.raises(Failure) as failure:
        memory.edit_instructions(1, _edit("One", "Two"))
    assert failure.value.kind == "version_conflict"
    assert memory.edit_instructions(3, _edit("One", "Two"))["version"] == 4


def test_a_file_upgraded_after_the_look_at_it_is_refused(tmp_path,
                                                         monkeypatch):
    """By the service of a later release, which started meanwhile: what the
    look found is looked at once more on the connection that writes."""
    path, looked_at = tmp_path / "memory.db", driver.looked_at
    database = SqliteDatabase(path, lambda: MEMORY_KEY)
    database.open()
    database.close()

    def then_upgraded(*given):
        found = looked_at(*given)
        connection = driver.connect(path, MEMORY_KEY)
        connection.execute(f"PRAGMA user_version = {schema.VERSION + 1}")
        connection.close()
        return found

    monkeypatch.setattr(driver, "looked_at", then_upgraded)
    with pytest.raises(StorageUnavailable) as told:
        database.open_as_it_is(lambda unit: None)
    assert told.value.reason == "other_version"


# The command.

def _two_versions(service):
    """A service with two versions of each record, running."""
    service.start()
    agent = service.agent
    service.host.call("record_message", **said("k", "The harbour"))
    for call, given in (
            ("edit_instructions", {"version": 0, "edits": added("Secret 1")}),
            ("edit_instructions", {"version": 1, "edits": _edit("1", "2")}),
            ("keep_moment", {"what": "Secret 1", "note": "Why"}),
            ("keep_moment", {"what": "Secret 2", "note": "Why",
                             "replaces": "moment:1"})):
        assert agent.call(call, **given).held
    return agent


def _files(service):
    """What each file of the folder holds, but for the index of a log, which
    holds no row."""
    return {str(path.relative_to(service.folder)): path.read_bytes()
            for path in service.folder.rglob("*") if path.is_file()
            and not path.name.endswith("-shm")}


@pytest.mark.parametrize("running", [True, False])
def test_it_restores_beside_the_service_and_without_it(service, running):
    agent = _two_versions(service)
    if not running:
        service.end()
    lines = service.lines()
    for name in ("instructions", "moment:1"):
        ended = service.run("restore", name, "1")
        assert (ended.returncode, ended.stderr) == (0, "")
        assert ended.stdout == (f"{name}: version 3 was written, equal to "
                                f"version 1, and is the current one.\n")
        again = service.run("restore", name, "1")
        assert (again.returncode, again.stderr) == (0, "")
        assert again.stdout == (f"{name}: the current version, 3, is equal "
                                f"to version 1 already. Nothing was "
                                f"written.\n")
    # It leaves no line in the log, and the service's next read gives it.
    assert service.lines() == lines
    if not running:
        service.start()
    assert agent.call("read_instructions").held["instructions"] == {
        "version": 3, "text": "Secret 1"}
    [row] = agent.call("read_moments").held["rows"]
    assert (row["version"], row["what"]) == (3, "Secret 1")
    assert service.end() == (0, "")
    assert sorted(path.name for path in service.folder.iterdir()) == [
        "clients", "keys", "lock", "log.jsonl", "memory.db"]


@pytest.mark.parametrize("arguments, told", [
    (["restore"], "record"), (["restore", "instructions"], "version"),
    (["restore", "message:1", "1"], "a moment's ID"),
    (["restore", "moment", "1"], "a moment's ID"),
    (["restore", "moment:0", "1"], "a moment's ID"),
    (["restore", "Instructions", "1"], "a moment's ID"),
    (["restore", "instructions", "0"], "a whole number"),
    (["restore", "instructions", "one"], "a whole number"),
    (["restore", "instructions", "1.0"], "a whole number"),
    (["restore", "instructions", "\u0661"], "a whole number"),
    (["restore", "instructions", "-1"], "version"),
    (["restore", "instructions", "1", "2"], "unrecognized")])
def test_given_wrong_it_exits_with_2_and_makes_nothing(service, arguments,
                                                       told):
    ended = service.run(*arguments)
    assert ended.returncode == 2 and ended.stdout == ""
    assert told in ended.stderr
    assert not service.folder.exists()


def test_without_its_folder_named_it_exits_with_2(service):
    ended = service.run("restore", "instructions", "1", PALACE_DIR=None)
    assert ended.returncode == 2 and "PALACE_DIR is not set" in ended.stderr


@pytest.mark.parametrize("running", [True, False])
@pytest.mark.parametrize("name, version, told", [
    ("instructions", "3", "instructions has no version 3: the last is 2"),
    ("instructions", "9" * 40, "the last is 2"),
    ("moment:1", "3", "moment:1 has no version 3: the last is 2"),
    ("moment:2", "1", "There is no moment:2."),
    ("moment:" + "9" * 40, "1", "There is no moment:")])
def test_what_is_not_there_exits_with_1_and_changes_no_file(
        service, running, name, version, told):
    _two_versions(service)
    if not running:
        service.end()
    before = _files(service)
    ended = service.run("restore", name, version)
    assert (ended.returncode, ended.stdout) == (1, "")
    assert told in ended.stderr and "Secret" not in ended.stderr
    assert _files(service) == before


def _no_folder(service):
    return "No such file"


def _an_empty_folder(service):
    service.folder.mkdir(mode=0o700)
    return "its file is not there"


def _a_folder_open_to_others(service):
    _two_versions(service)
    service.end()
    service.folder.chmod(0o750)
    return "accounts other than its owner"


def _a_key_open_to_others(service):
    _two_versions(service)
    service.end()
    (service.folder / "keys" / "memory.key").chmod(0o644)
    return "accounts other than its owner"


def _no_key(service):
    _two_versions(service)
    service.end()
    (service.folder / "keys" / "memory.key").unlink()
    return "the key file is missing"


def _another_key(service):
    _two_versions(service)
    service.end()
    (service.folder / "keys" / "memory.key").write_text("d4" * 32)
    return "its key does not open its file"


def _an_empty_file(service):
    service.start()
    service.end()
    (service.folder / "memory.db").write_bytes(b"")
    return "earlier version"


def _version_1(service, version=1):
    service.start()
    service.end()
    (service.folder / "memory.db").unlink()
    (service.folder / "keys" / "memory.key").write_text(MEMORY_KEY)
    make_older(service.folder, version, "The harbour")
    return "earlier version, which the service upgrades as it starts"


def _version_2(service):
    return _version_1(service, 2)


def _version_3(service):
    return _version_1(service, 3)


def _a_later_version(service):
    _two_versions(service)
    service.end()
    key = (service.folder / "keys" / "memory.key").read_text()
    connection = driver.connect(service.folder / "memory.db", key)
    connection.execute(f"PRAGMA user_version = {schema.VERSION + 1}")
    connection.close()
    return "written by a newer release"


def _nothing_kept(service):
    service.start()
    service.end()
    return "There are no instructions yet."


@pytest.mark.parametrize("wrong", [
    _no_folder, _an_empty_folder, _a_folder_open_to_others,
    _a_key_open_to_others, _no_key, _another_key, _an_empty_file, _version_1,
    _version_2, _version_3, _a_later_version, _nothing_kept])
def test_a_memory_it_cannot_use_exits_with_1_and_is_left_as_it_was(service,
                                                                   wrong):
    """It makes no folder, no key and no memory, and upgrades none."""
    told = wrong(service)
    before = _files(service) if service.folder.exists() else None
    ended = service.run("restore", "instructions", "1")
    assert (ended.returncode, ended.stdout) == (1, "")
    assert told in ended.stderr and "Traceback" not in ended.stderr
    assert (_files(service) if service.folder.exists() else None) == before


def _made_by(path, key, rules):
    """Leave a memory as the code of these rules does, or a Python that has
    another Unicode, by which this one would write a moment that is not found
    as the others are. None leaves a file that does not say."""
    connection = driver.connect(path, key)
    connection.execute("DELETE FROM characters_rules")
    if rules:
        connection.execute("INSERT INTO characters_rules VALUES (1, ?, ?)",
                           rules)
    connection.close()


@pytest.mark.parametrize("ended", [signal.SIGTERM, signal.SIGKILL, None])
@pytest.mark.parametrize("rules, told", [
    ((characters.RULES[0], "9.0.0"),
     f"with Unicode 9.0.0 (rules {characters.RULES[0]})"),
    ((characters.RULES[0] - 1, characters.RULES[1]),
     f"with Unicode {characters.RULES[1]} (rules {characters.RULES[0] - 1})"),
    (None, "by rules that its file does not name")])
def test_a_moment_is_restored_by_the_rules_of_its_index_alone(
        service, rules, told, ended):
    """Whichever of the two is another, and where the file names none. It is
    told what to do, which is true of another Python than the service's, and
    of a service that was updated, whether it has not started since, the old
    one still running or not, or has and is still at work on its index; and
    the instructions, which no index holds, are restored whatever made it.
    Refused, it leaves even the log of a service that was killed."""
    _two_versions(service)
    _made_by(service.folder / "memory.db",
             (service.folder / "keys" / "memory.key").read_text(), rules)
    if ended is not None:
        service.end(ended)
    before = _files(service)
    assert ("memory.db-wal" in before) == (ended != signal.SIGTERM)
    refused = service.run("restore", "moment:1", "1")
    assert (refused.returncode, refused.stdout) == (1, "")
    assert refused.stderr == (
        f"The memory is unavailable: its index was made {told}, and this "
        f"Python has Unicode {characters.RULES[1]} (rules "
        f"{characters.RULES[0]}). The service makes its index anew when it "
        f"first starts after an update, which can take a while. If it has "
        f"not started since, stop it if it runs, and start it. Then run "
        f"this again with the service's Python. Nothing was restored.\n")
    assert _files(service) == before
    restored = service.run("restore", "instructions", "1")
    assert (restored.returncode, restored.stderr) == (0, "")
    # What it was told to do is what helps.
    service.end()
    service.start()
    assert service.agent.call("read_instructions").held["instructions"] == {
        "version": 3, "text": "Secret 1"}
    assert service.run("restore", "moment:1", "1").returncode == 0
    [row] = service.agent.call("search_text", words="secret",
                               kinds=["moment"]).held["rows"]
    assert row["text"] == "Secret 1\nWhy"


def test_what_there_is_not_is_told_before_the_rules_of_the_index(memory,
                                                                 database,
                                                                 tmp_path):
    """So that nobody starts the service again for a moment, or for a version
    of one, that would be refused after it too."""
    memory.keep_moment("One", "Why")
    _made_by(tmp_path / "memory.db", MEMORY_KEY, (99, "99.0.0"))
    for name, version, told in (("moment:2", 1, "There is no moment:2."),
                                ("moment:1", 2, "has no version 2")):
        with pytest.raises(Failure, match=told):
            restore(database, _clock, name, version)
    with pytest.raises(StorageUnavailable, match="99.0.0"):
        restore(database, _clock, "moment:1", 1)


def test_an_index_made_anew_after_the_look_at_it_takes_no_moment(memory,
                                                                 database,
                                                                 tmp_path):
    """By a service that started meanwhile with another Python: the rules are
    looked at in the transaction that writes."""
    memory.keep_moment("One", "Why")
    memory.keep_moment("Two", "Why", "moment:1")
    beside = SqliteDatabase(tmp_path / "memory.db", lambda: MEMORY_KEY)
    beside.open_as_it_is(lambda unit: found(unit, "moment:1", 1))
    _made_by(tmp_path / "memory.db", MEMORY_KEY, (99, "99.0.0"))
    with pytest.raises(StorageUnavailable, match="99.0.0") as told:
        restore(beside, _clock, "moment:1", 1)
    beside.close()
    assert told.value.reason == "other_version"
    assert memory.read_moments("moment:1")["rows"][0]["version"] == 2


def test_what_a_stop_left_beside_the_file_is_restored_from(service):
    """The log of a service that was killed holds its last writes."""
    _two_versions(service)
    service.end(signal.SIGKILL)
    assert (service.folder / "memory.db-wal").stat().st_size
    before = _files(service)
    # Refused, it leaves even that log as it was.
    assert service.run("restore", "instructions", "3").returncode == 1
    assert _files(service) == before
    assert service.run("restore", "instructions", "1").returncode == 0
    service.start()
    assert service.agent.call("read_instructions").held["instructions"] == {
        "version": 3, "text": "Secret 1"}


def _holding(service):
    """A connection of another process to the service's file, that holds it
    for writing."""
    key = (service.folder / "keys" / "memory.key").read_text()
    holding = driver.connect(service.folder / "memory.db", key)
    holding.execute("BEGIN IMMEDIATE")
    return holding


def test_a_file_that_another_process_holds_is_waited_for(service):
    """For the five seconds, and no longer."""
    _two_versions(service)
    holding = _holding(service)
    try:
        began = time.monotonic()
        ended = service.run("restore", "instructions", "1")
        assert time.monotonic() - began >= 5
        assert ended.returncode == 1
        assert "another process holds its file" in ended.stderr
        timer = threading.Timer(1, holding.execute, ["ROLLBACK"])
        timer.start()
        assert service.run("restore", "instructions", "1").returncode == 0
        timer.join()
    finally:
        holding.close()


# At once with the service.

def test_at_once_with_edits_every_version_is_there_and_none_is_lost(service):
    """Many times over, the edit sent a little later each time. Whoever
    comes second rests on the first: a restore goes on, and an edit is told
    that its version is no longer current."""
    service.start()
    agent = service.agent
    agent.call("edit_instructions", version=0, edits=added("Line 0"))
    met = []
    for turn in range(1, 13):
        version = agent.call("read_instructions").held["instructions"][
            "version"]
        restored, tried = at_once([
            lambda: service.run("restore", "instructions", "1"),
            lambda: time.sleep(turn / 50) or _tried(
                agent, version, added(f"Line {turn}"))])
        assert restored.returncode == 0, restored.stderr
        met.append(tried)
    assert set(met) <= {"made", "conflict"}
    service.end()
    key = (service.folder / "keys" / "memory.key").read_text()
    connection = driver.connect(service.folder / "memory.db", key)
    rows = connection.execute(
        "SELECT version, made_by, made_from, text FROM "
        "instructions_versions ORDER BY version").fetchall()
    connection.close()
    # Numbered without a gap, each edit of the version just before it, and
    # each that was made there once.
    assert [row[0] for row in rows] == list(range(1, len(rows) + 1))
    edits = [(version, source, text) for version, by, source, text in rows
             if by == "edit_instructions"][1:]
    assert all(source == version - 1 for version, source, _ in edits)
    assert [text.split("\n\n")[-1] for _, _, text in edits] == [
        f"Line {turn}" for turn, tried in enumerate(met, 1)
        if tried == "made"]
    # Each restored version says what the first does.
    assert {text for _, by, _, text in rows if by == "restore"} <= {"Line 0"}


def _tried(agent, version, edits):
    """Whether an edit of a version was made, or met a conflict."""
    answer = agent.call("edit_instructions", version=version, edits=edits)
    if not answer.result["isError"]:
        return "made"
    return "conflict" if "not the current one" in answer.failure else \
        answer.failure


def test_an_edit_that_comes_behind_a_restore_is_a_conflict(service):
    """The restore is held once it has the file, until the edit waits for
    it: the edit then finds what the restore wrote."""
    _two_versions(service)
    agent, answers, held = service.agent, [], threading.Event()
    key = (service.folder / "keys" / "memory.key").read_text()
    database = SqliteDatabase(service.folder / "memory.db", lambda: key)
    database.open_as_it_is(lambda unit: None)
    edit = threading.Thread(target=lambda: answers.append(
        _tried(agent, 2, _edit("2", "3"))))

    def clock():
        """Is asked for the time in the middle of the restore."""
        edit.start()
        time.sleep(0.5)
        assert answers == []
        held.set()
        return _clock()

    assert restore(database, clock, "instructions", 1) == (3, True)
    edit.join(20)
    assert held.is_set() and answers == ["conflict"]
    database.close()
    assert agent.call("read_instructions").held["instructions"] == {
        "version": 3, "text": "Secret 1"}


def test_while_the_service_starts_and_while_it_stops(service):
    """Again and again: each start opens the memory, each stop ends well,
    and each restore is made, whichever of them has the file first."""
    _two_versions(service)
    service.end()
    done, versions = threading.Event(), []

    def restoring():
        while not done.is_set():
            ended = service.run("restore", "instructions",
                                str(1 + len(versions) % 2))
            versions.append((ended.returncode, ended.stderr))

    restores = threading.Thread(target=restoring)
    restores.start()
    try:
        for _ in range(8):
            service.start()
            assert service.lines()[-1]["facts"]["memory_opened"] is True
            code, errors = service.end()
            assert code == 0 and "did not open" not in errors
    finally:
        done.set()
        restores.join()
    assert len(versions) > 4 and set(versions) == {(0, "")}
    service.start()
    held = service.agent.call("read_instructions").held["instructions"]
    assert held["version"] == 2 + len(versions)
