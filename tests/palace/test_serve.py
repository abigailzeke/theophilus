"""The service as a user starts it: python -m palace, in a process of its
own, on a folder and a port of its own. It listens on the loopback interface
alone, and each process a test starts is ended with the test."""

import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from conftest import SOURCE
from palace import composition
from palace.folder import Folder
from palace.names import release
from palace.outbound.sqlite import SqliteDatabase, driver
from palace.ports.db import REASONS, DayStart, StorageUnavailable
from palace.settings import PROVIDERS, SettingsReader
from support import MEMORY_KEY, Client, added, message, said, told
from test_upgrade import COPY, TEXTS, make_first


def _free_port():
    with socket.create_server(("127.0.0.1", 0)) as listening:
        return listening.getsockname()[1]


class Service:
    """The service on a folder, with what it is started with."""

    def __init__(self, folder):
        self.folder = folder
        self.port = _free_port()
        self.environ = {"PYTHONPATH": SOURCE, "PALACE_DIR": str(folder),
                        "PALACE_PORT": str(self.port),
                        "PYTHONPYCACHEPREFIX": sys.pycache_prefix or
                        str(folder.parent / "pycache")}
        self.process = None

    def _command(self, *arguments):
        return [sys.executable, "-m", "palace", *arguments]

    def run(self, *arguments, **changed):
        """Run a command to its end."""
        environ = {name: value for name, value in
                   {**self.environ, **changed}.items() if value is not None}
        return subprocess.run(self._command(*arguments), env=environ,
                              capture_output=True, text=True, timeout=30)

    def start(self, wait=True):
        starts = self.log().count("started")
        self.process = subprocess.Popen(
            self._command("serve"), env=self.environ, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.said = self.process.stdout.readline()
        if wait:
            # The first line is said once the endpoint is open, and the
            # log's once the memory is, or is known not to be.
            until = time.monotonic() + 20
            while self.log().count("started") == starts:
                assert time.monotonic() < until
                time.sleep(0.01)
        return self

    def end(self, how=signal.SIGTERM):
        """End the process, and return its exit code and what it wrote to
        standard error."""
        if self.process is None:
            return None
        process = self.process
        process.send_signal(how)
        try:
            written, errors = process.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise
        finally:
            self.process = None
        assert written == ""
        return process.returncode, errors

    def log(self):
        """The kinds of the log's lines."""
        return [line["kind"] for line in self.lines()]

    def lines(self):
        path = self.folder / "log.jsonl"
        return [json.loads(line) for line in
                path.read_text().splitlines()] if path.exists() else []

    def client(self, name):
        key = (self.folder / "clients" / f"{name}.key").read_text()
        return Client(self.port, key)

    @property
    def host(self):
        return self.client("host")

    @property
    def agent(self):
        return self.client("agent")


@pytest.fixture
def service(tmp_path):
    service = Service(tmp_path / "palace")
    yield service
    service.end(signal.SIGKILL)


def test_it_leaves_no_compiled_file_beside_its_source(service):
    """Neither a service that a test starts nor any other command."""
    def compiled():
        return {path: path.stat().st_mtime_ns
                for path in Path(SOURCE, "palace").rglob("*.pyc")}

    before = compiled()
    assert service.run("check").returncode == 1
    service.start()
    assert service.end() == (0, "")
    assert compiled() == before


def test_a_message_is_recorded_found_and_read(service):
    service.start()
    assert service.said == (f"Mind Palace answers at http://127.0.0.1:"
                            f"{service.port}/mcp\n")
    made = service.host.call("record_message", **said("k", "The harbour"))
    assert made.held["created"]
    [row] = service.agent.call("search_text", words="harbour").held["rows"]
    read = service.agent.call("read_message", id=row["id"]).held
    assert read["message"]["text"] == "The harbour"


def test_a_message_whose_result_was_given_is_on_disk(service):
    """Killed outright after each result, the service has the message when
    it is started again, and is the only one on its folder."""
    for count in range(1, 4):
        service.start()
        given = said(f"k{count}", f"The harbour, {count}")
        assert service.host.call("record_message", **given).held == {
            "message_id": f"message:{count}", "created": True,
            "name_refused": False}
        assert service.end(signal.SIGKILL)[0] == -signal.SIGKILL
        service.start()
        read = service.agent.call("read_message", id=f"message:{count}")
        assert read.held["message"]["text"] == given["text"]
        # Sent again after the stop, it is the message there already.
        assert service.host.call("record_message", **given).held == {
            "message_id": f"message:{count}", "created": False,
            "name_refused": False}
        assert service.end() == (0, "")


def test_what_the_agent_writes_is_on_disk_once_its_result_is_given(service):
    """Killed outright after the result of each write, the service has it
    when it is started again, and the call sent again makes no other."""
    writes = [
        ("keep_moment", {"what": "The harbour", "note": "Why"}, 1),
        ("keep_moment", {"what": "The pier", "note": "Why",
                         "replaces": "moment:1"}, 2),
        ("edit_instructions", {"version": 0, "edits": added("Be brief.")},
         1),
        ("edit_instructions", {"version": 1, "edits": added("Be kind.")},
         2)]
    for tool, given, version in writes:
        service.start()
        made = service.agent.call(tool, **given).held
        assert service.end(signal.SIGKILL)[0] == -signal.SIGKILL
        service.start()
        assert made["version"] == version
        assert service.agent.call(tool, **given).held == made
        assert service.end() == (0, "")
    service.start()
    agent = service.agent
    assert [row["what"] for row in agent.call(
        "read_moments", id="moment:1").held["rows"]] == ["The pier",
                                                         "The harbour"]
    assert agent.call("read_instructions").held["instructions"] == {
        "version": 2, "text": "Be brief.\n\nBe kind."}


def test_the_log_tells_of_what_was_written_and_of_nothing_in_it(service):
    """A line for each version, once it is there, and none for a call that
    wrote nothing."""
    service.start()
    agent = service.agent
    given = {"what": "Zelda", "note": "Zelda"}
    for more in ({}, {}, {"replaces": "moment:9"}, {"note": ""}):
        agent.call("keep_moment", **{**given, **more})
    for _ in range(2):
        agent.call("keep_moment", what="Zelda again", note="Zelda",
                   replaces="moment:1")
    for version in (0, 0, 7):
        agent.call("edit_instructions", version=version,
                   edits=added("Zelda"))
    service.end()
    assert [(line["kind"], line["facts"])
            for line in service.lines()[1:-1]] == [
        ("moment_kept", {"moment": "moment:1", "version": 1}),
        ("moment_replaced", {"moment": "moment:1", "version": 2}),
        ("instructions_edited", {"version": 1, "settled": 0})]
    assert "Zelda" not in (service.folder / "log.jsonl").read_text()


def _beside(service):
    """The memory of a service that is not running, opened by this
    process."""
    key = (service.folder / "keys" / "memory.key").read_text()
    database = SqliteDatabase(service.folder / "memory.db", lambda: key)
    database.open()
    return database


def test_the_parties_are_as_they_were_after_a_stop(service):
    """Of messages of both, one of whom took a new name just before the
    service was killed; and the episodes that are written while it is stopped
    are listed, read and found once it runs."""
    service.start()
    for key, sender, name in (("1", "user", "Ines"), ("2", "agent", "Leo"),
                              ("3", "user", "Zoe")):
        assert service.host.call("record_message", **said(
            key, "The harbour", sender=sender, name=name)).held["created"]
    assert service.end(signal.SIGKILL)[0] == -signal.SIGKILL
    database = _beside(service)
    told(database, "The two met at the pier.", messages=(1, 3), about=(1, 2),
         mentions=("the Petrel",), start=lambda: DayStart(4, "default"))
    database.close()
    service.start()
    agent = service.agent
    for name in ("ines", "ZOE", "leo", "entity:1"):
        [row] = agent.call("list_episodes", about=[name]).held["rows"]
        assert row["entities"] == [{"id": "entity:1", "name": "Zoe"},
                                   {"id": "entity:2", "name": "Leo"}]
    [found] = agent.call("search_text", words="petrel").held["rows"]
    read = agent.call("read_episode", id=found["id"]).held
    assert [each["name"] for each in read["messages"]["rows"]] == ["Ines",
                                                                   "Zoe"]
    assert "Zoe" in agent.call("list_episodes", about=["Zo"]).failure


def test_the_hour_that_the_memory_keeps_holds_over_the_settings(service):
    """Over the file, and over the variable, from the first episode on. It is
    the one that the host is given, with what gave it then, and it can no
    longer be changed."""
    service.start()
    service.host.call("record_message", **said(
        "k", "The harbour", time="2026-12-07T03:30:00Z"))

    def days():
        return {row["day"] for row in service.agent.call(
            "search_text", words="harbour").held["rows"]}

    def seen_to_be_kept():
        assert days() == {"2026-12-07"}
        assert service.host.call("read_settings").held["settings"][2] == {
            "name": "day_start_hour", "value": 3, "default": 4,
            "set_by": "file", "changeable": False}
        told = json.loads(service.host.call("change_settings", changes={
            "day_start_hour": 5}).failure)
        assert told["kind"] == "setting_fixed"
        assert "until the memory holds its first episode" in told["message"]

    assert days() == {"2026-12-06"}
    (service.folder / "settings.json").write_text('{"day_start_hour": 3}')
    assert days() == {"2026-12-07"}
    service.end()
    database = _beside(service)
    told(database, "The harbour", start=lambda: DayStart(3, "file"))
    database.close()
    (service.folder / "settings.json").write_text('{"day_start_hour": 9}')
    service.start()
    seen_to_be_kept()
    service.end()
    service.environ["PALACE_DAY_START_HOUR"] = "9"
    service.start()
    seen_to_be_kept()
    assert (service.folder / "settings.json").read_text() == \
        '{"day_start_hour": 9}'


def _an_older_memory(service):
    """A folder with a memory of version 1, and its key."""
    service.folder.mkdir(mode=0o700)
    (service.folder / "keys").mkdir(mode=0o700)
    key = service.folder / "keys" / "memory.key"
    key.write_text(MEMORY_KEY)
    key.chmod(0o600)
    make_first(service.folder, *TEXTS)


def test_an_older_memory_is_upgraded_by_a_start(service):
    _an_older_memory(service)
    service.start()
    for words in ("harbour", "\u6771\u4eac"):
        assert service.agent.call("search_text", words=words).held["rows"]
    assert service.agent.call("keep_moment", what="a", note="b").held
    assert service.end() == (0, "")
    assert (service.folder / COPY).exists()


def test_a_memory_that_cannot_be_upgraded_leaves_an_answer_that_says_so(
        service):
    """Every tool that needs it says why, the endpoint answers all the
    same, and with the cause gone the next start upgrades it."""
    _an_older_memory(service)
    (service.folder / f".{COPY}.new").mkdir()
    before = (service.folder / "memory.db").read_bytes()
    service.start()
    assert len(service.agent.ask("tools/list").result["tools"]) == 11
    told = json.loads(service.host.call("record_message",
                                        **said("k", "a")).failure)
    assert (told["kind"], told["reason"]) == ("storage_unavailable",
                                              "no_access")
    for tool, given in (("read_moments", {}), ("read_instructions", {}),
                        ("search_text", {"words": "a"}),
                        ("read_message", {"id": "message:1"}),
                        ("read_profile", {"names": ["Ines"]}),
                        ("list_what_happened", {}),
                        ("read_event", {"id": "event:1"}),
                        ("list_episodes", {}),
                        ("read_episode", {"id": "episode:1"}),
                        ("keep_moment", {"what": "a", "note": "b"}),
                        ("edit_instructions", {"version": 0,
                                               "edits": added("a")})):
        assert "unavailable" in service.agent.call(tool, **given).failure
    code, errors = service.end()
    assert code == 0 and "the copy that is kept of it" in errors
    assert (service.folder / "memory.db").read_bytes() == before
    (service.folder / f".{COPY}.new").rmdir()
    service.start()
    assert service.agent.call("search_text", words="harbour").held["rows"]


def test_a_driver_that_is_too_old_is_told_and_leaves_the_memory_as_it_was(
        service):
    """By every call, by each command and on standard error. The service is
    started where the library that it finds has an older SQLite built in, and
    with the one it needs it goes on from there."""
    _an_older_memory(service)
    before = (service.folder / "memory.db").read_bytes()
    older = service.folder.parent / "older"
    older.mkdir()
    (older / "sitecustomize.py").write_text(
        "from sqlcipher3 import dbapi2\n"
        "dbapi2.sqlite_version = '3.51.1'\n"
        "dbapi2.sqlite_version_info = (3, 51, 1)\n")
    service.environ["PYTHONPATH"] = f"{older}{os.pathsep}{SOURCE}"
    why = ("its driver, sqlcipher3, has SQLite 3.51.1 built in, and this "
           "release needs 3.53.0 or a later one")
    service.start()
    assert why in service.agent.call("read_moments").failure
    told = json.loads(service.host.call("record_message",
                                        **said("k", "a")).failure)
    assert (told["kind"], told["reason"]) == ("storage_unavailable",
                                              "other_version")
    checked = service.run("check")
    assert (checked.returncode, checked.stdout, checked.stderr) == (
        1, "", f"The memory is unavailable: {why}.\n")
    restored = service.run("restore", "moment:1", "1")
    assert restored.returncode == 1 and why in restored.stderr
    code, errors = service.end()
    assert code == 0 and f"The memory did not open: {why}." in errors
    assert (service.folder / "memory.db").read_bytes() == before
    assert not [*service.folder.glob("memory*-*"),
                *service.folder.glob("*before-upgrade*")]
    service.environ["PYTHONPATH"] = SOURCE
    service.start()
    assert service.agent.call("search_text", words="harbour").held["rows"]
    assert service.run("check").returncode == 0


def test_a_second_service_on_the_folder_ends_at_once(service):
    service.start()
    second = service.run("serve", PALACE_PORT=str(_free_port()))
    assert second.returncode == 1
    assert "another service" in second.stderr and second.stdout == ""
    assert service.agent.send(message("server/discover")).status == 200
    assert service.log() == ["started"]


@pytest.mark.parametrize("command", ["serve", "check"])
def test_a_command_without_its_folder_ends_and_says_so(service, command):
    for given in (None, ""):
        ended = service.run(command, PALACE_DIR=given)
        assert ended.returncode == 2
        assert "PALACE_DIR is not set" in ended.stderr
    assert not service.folder.exists()


@pytest.mark.parametrize("arguments", [[], ["restore"], ["serve", "now"]])
def test_a_command_there_is_not_is_refused(service, arguments):
    assert service.run(*arguments).returncode == 2
    assert not service.folder.exists()


def test_check_says_whether_the_service_answers_the_agents_key(service):
    assert service.run("check").returncode == 1
    service.start()
    assert service.run("check").returncode == 0
    # By the settings it is given, as the service is.
    assert service.run("check", PALACE_PORT=str(_free_port())
                       ).returncode == 1
    path = service.folder / "clients" / "agent.key"
    held = path.read_text()
    path.write_text("0" * 64)
    assert service.run("check").returncode == 1
    path.write_text(held)
    service.end()
    ended = service.run("check")
    assert ended.returncode == 1 and "does not answer" in ended.stderr
    assert held not in ended.stderr


def test_check_reaches_a_service_on_another_address(service):
    service.environ["PALACE_ADDRESS"] = "::1"
    try:
        service.start()
    except AssertionError:
        pytest.skip("this machine has no loopback address of IPv6")
    assert f"http://[::1]:{service.port}/mcp" in service.said
    assert service.run("check").returncode == 0
    # A service that listens on every interface is asked on the loopback
    # one. None is started here, since that would ask the user's leave.
    assert composition._reached("0.0.0.0") == "127.0.0.1"
    assert composition._reached("::") == "::1"
    assert composition._reached("192.0.2.5") == "192.0.2.5"


def test_the_endpoint_answers_within_a_second_while_the_memory_opens(
        service):
    """The file is held by another process, so that opening it waits, as it
    would for a long upgrade."""
    service.folder.mkdir(mode=0o700)
    (service.folder / "keys").mkdir(mode=0o700)
    key = service.folder / "keys" / "memory.key"
    key.write_text(MEMORY_KEY)
    key.chmod(0o600)
    holding = driver.connect(service.folder / "memory.db", MEMORY_KEY)
    (service.folder / "memory.db").chmod(0o600)
    try:
        holding.execute("BEGIN EXCLUSIVE")
        service.start(wait=False)
        given = said("k", "The harbour")
        for _ in range(5):
            for client in (service.agent, service.host):
                for method in ("server/discover", "tools/list"):
                    began = time.monotonic()
                    assert client.ask(method).status == 200
                    assert time.monotonic() - began < 1
            began = time.monotonic()
            told = json.loads(service.host.call(
                "record_message", **given).failure)
            assert time.monotonic() - began < 1
            assert (told["kind"], told["reason"]) == (
                "storage_unavailable", "opening")
            assert set(told) == {"kind", "message", "reason"}
            # What rests on no database is answered all the same.
            assert _hour(service.host) == 4
            assert service.host.call("read_log", after=None, limit=1
                                     ).held["entries"] == []
            time.sleep(0.1)
        assert service.log() == []
        holding.execute("ROLLBACK")
    finally:
        holding.close()
    until = time.monotonic() + 10
    while service.log() != ["started"]:
        assert time.monotonic() < until
        time.sleep(0.01)
    assert service.lines()[0]["facts"]["memory_opened"] is True
    assert service.host.call("record_message", **given).held["created"]


def _hour(host):
    """The hour a day starts, as the host reads it."""
    return host.call("read_settings").held["settings"][2]["value"]


def test_a_choice_is_kept_through_a_restart_and_told_in_the_log(service):
    """The other settings of the file stand as they were."""
    service.folder.mkdir(mode=0o700)
    path = service.folder / "settings.json"
    path.write_text('{"segment_tokens": 1590}')
    service.start()
    changed = service.host.call("change_settings", changes={
        "provider": "claude_code", "model": "haiku", "day_start_hour": 5})
    assert service.end() == (0, "")
    service.start()
    assert service.host.call("read_settings").held == changed.held
    assert [row["value"] for row in changed.held["settings"]] == \
        ["claude_code", "haiku", 5]
    assert json.loads(path.read_text()) == {
        "segment_tokens": 1590, "provider": "claude_code",
        "day_start_hour": 5, "providers": {"claude_code": {
            "model": "haiku"}}}
    page = service.host.call("read_log", after=0, limit=200).held
    assert [(entry["number"], entry["kind"]) for entry in page["entries"]] \
        == [(1, "started"), (2, "settings_changed"), (3, "stopped"),
            (4, "started")]
    assert "haiku" not in (service.folder / "log.jsonl").read_text()


def test_the_most_of_each_profile_reaches_the_runs_of_a_start(tmp_path,
                                                              monkeypatch):
    """From the file and from the variables, as the size of a segment does.
    What the functions are given is seen as they are asked for, before the
    service answers anybody."""
    class Asked(Exception):
        pass

    def functions(*given):
        raise Asked(*given)

    monkeypatch.setattr(composition, "functions", functions)
    (tmp_path / "settings.json").write_text(json.dumps({
        "segment_tokens": 1501, "agent_profile_tokens": 501,
        "user_profile_tokens": 502, "profile_tokens": 503}))
    tmp_path.chmod(0o700)
    with pytest.raises(Asked) as asked:
        composition.main(["serve"], {
            "PALACE_DIR": str(tmp_path), "PALACE_PROFILE_TOKENS": "504"})
    segment, profiles = asked.value.args
    assert (segment, profiles._asdict()) == (1501, {
        "agent": 501, "user": 502, "parties": 6000, "other": 504})


def test_the_hour_that_is_chosen_is_the_memorys_at_once(service):
    service.start()
    service.host.call("record_message", **said(
        "k", "The harbour", time="2026-12-07T03:30:00Z"))
    for hour, day in ((4, "2026-12-06"), (3, "2026-12-07"),
                      (None, "2026-12-06")):
        service.host.call("change_settings", changes={
            "day_start_hour": hour})
        [row] = service.agent.call("search_text", words="harbour"
                                   ).held["rows"]
        assert row["day"] == day


def test_the_settings_and_the_log_answer_while_the_memory_is_shut(service):
    """And the log says that it is. The hour a day starts alone is not
    changed then, since the memory may keep one."""
    service.start()
    service.end()
    (service.folder / "keys" / "memory.key").unlink()
    service.start()
    host = service.host
    assert json.loads(host.call("record_message", **said("k", "a")
                                ).failure)["reason"] == "key_missing"
    assert host.call("change_settings", changes={"model": "haiku"}).held
    refused = json.loads(host.call("change_settings", changes={
        "day_start_hour": 5}).failure)
    assert (refused["kind"], refused["reason"]) == ("storage_unavailable",
                                                    "key_missing")
    assert _hour(host) == 4
    entries = host.call("read_log", after=None, limit=2).held["entries"]
    assert [entry["kind"] for entry in entries] == ["started",
                                                    "settings_changed"]
    assert entries[0]["facts"]["memory_opened"] is False


def test_a_file_damaged_and_mended_by_hand_is_told_through_the_endpoint(
        service):
    service.start()
    host = service.host
    host.call("change_settings", changes={"day_start_hour": 5})
    path = service.folder / "settings.json"
    path.write_text('{\n  "day_start_hour": 5,\n  "zelda": 1\n}')
    told = json.loads(host.call("change_settings", changes={
        "day_start_hour": 6}).failure)
    assert told["kind"] == "settings_unreadable"
    assert "Line 3 " in told["message"]
    assert _hour(host) == 5 and "zelda" in path.read_text()
    path.write_text('{"day_start_hour": 7}')
    assert _hour(host) == 7
    kinds = [entry["kind"] for entry in host.call(
        "read_log", after=1, limit=9).held["entries"]]
    assert kinds == ["settings_changed", "settings_refused",
                     "settings_mended"]


def test_what_a_killed_service_left_of_a_call_is_gone_at_the_next_start(
        service):
    service.folder.mkdir(mode=0o700)
    left = service.folder / "calls" / "tmpabc"
    left.mkdir(parents=True)
    service.start()
    assert not left.exists()


def test_a_memory_whose_key_is_gone_is_given_no_other(service):
    service.start()
    service.host.call("record_message", **said("k", "The harbour"))
    service.end()
    key = service.folder / "keys" / "memory.key"
    held = key.read_text()
    key.unlink()
    before = (service.folder / "memory.db").read_bytes()
    service.start()
    told = json.loads(service.host.call(
        "record_message", **said("k2", "a")).failure)
    assert (told["kind"], told["reason"]) == ("storage_unavailable",
                                              "key_missing")
    assert "key of the memory is missing" in told["message"]
    assert service.agent.send(message("tools/list")).status == 200
    assert service.lines()[-1]["facts"]["memory_opened"] is False
    code, errors = service.end()
    assert code == 0 and "did not open" in errors
    assert not key.exists()
    assert (service.folder / "memory.db").read_bytes() == before
    key.write_text(held)
    key.chmod(0o600)
    service.start()
    assert service.agent.call("search_text", words="harbour").held["rows"]


def test_the_log_tells_of_each_start_and_stop_and_of_nothing_said(service):
    service.start()
    service.host.call("record_message", **said("the-key", "The harbour",
                                               name="Zelda"))
    service.agent.call("search_text", words="harbour")
    assert service.end() == (0, "")
    facts = {"release": release(), "memory_opened": True}
    assert [(line["number"], line["kind"], line["facts"])
            for line in service.lines()] == [
        (1, "started", facts), (2, "stopped", facts)]


def test_an_interrupt_ends_it_as_a_stop_does(service):
    service.start()
    assert service.end(signal.SIGINT) == (0, "")
    assert service.log() == ["started", "stopped"]


def test_a_stop_that_comes_as_the_service_begins_to_wait_ends_it(service):
    """The signal is met by the thread that waits, half-way into its wait,
    when the event it waits for is locked by that thread itself."""
    script = """if True:
        import signal, sys, threading
        from types import SimpleNamespace
        from palace import composition

        class Begun(threading.Event):
            def wait(self, seconds=None):
                with self._cond:
                    signal.raise_signal(signal.SIGTERM)
                return super().wait(seconds)

        composition.threading = SimpleNamespace(Event=Begun,
                                                Thread=threading.Thread)
        sys.exit(composition.main(["serve"]))"""
    ended = subprocess.run([sys.executable, "-c", script],
                           env=service.environ, capture_output=True,
                           text=True, timeout=30)
    assert (ended.returncode, ended.stderr) == (0, "")
    assert service.log() == ["started", "stopped"]


@pytest.mark.parametrize("client, wrong, why", [
    ("agent", "open", "open_to_others"), ("host", "damaged", "not_a_key"),
    ("agent", "same", "same_as_hosts")])
def test_a_clients_key_that_cannot_be_used_ends_the_start(service, client,
                                                          wrong, why):
    """The service's log says which and why, once however often it is
    started, and check says the same."""
    service.start()
    service.end()
    keys = {name: service.folder / "clients" / f"{name}.key"
            for name in ("host", "agent")}
    path, held = keys[client], keys[client].read_text()
    if wrong == "open":
        path.chmod(0o644)
    elif wrong == "damaged":
        path.write_text(held[:-1])
    else:
        path.write_text(keys["host"].read_text())
    for _ in range(2):
        ended = service.run("serve")
        assert ended.returncode == 1 and ended.stdout == ""
        assert str(path) in ended.stderr
        for key in (held, keys["host"].read_text()):
            assert key[:20] not in ended.stderr
    assert [(line["kind"], line["facts"]) for line in service.lines()[2:]] \
        == [("key_refused", {"client": client, "why": why})]
    checked = service.run("check")
    assert checked.returncode == 1 and checked.stderr == ended.stderr
    path.write_text(held)
    path.chmod(0o600)
    service.start()
    assert service.run("check").returncode == 0


def test_a_start_that_fails_again_and_again_adds_no_line_to_the_log(service):
    """A client's key that is refused beside a slip in the settings: each
    has its line once, though the other is written between, and a start and
    check tell of both."""
    service.start()
    service.end()
    (service.folder / "settings.json").write_text('{"day_start_hour": 24}')
    key = service.folder / "clients" / "agent.key"
    held = key.read_text()
    key.write_text("short")
    for command in ("serve", "serve", "serve", "check"):
        ended = service.run(command)
        assert ended.returncode == 1
        [slip, refused] = ended.stderr.splitlines()
        assert "day_start_hour is not" in slip and str(key) in refused
    assert service.log() == ["started", "stopped", "settings_refused",
                             "key_refused"]
    # Another slip has a line of its own, and the key no second one.
    (service.folder / "settings.json").write_text("{")
    for _ in range(2):
        assert service.run("serve").returncode == 1
    assert service.log()[4:] == ["settings_refused"]
    # The slip that is still there is not told again by a start that goes on.
    key.write_text(held)
    service.start()
    assert service.log()[5:] == ["started"]


def test_what_was_mended_and_comes_back_is_in_the_log_again(service):
    """So that the end of the log is why the service does not start. That a
    key is right again is told by its start, and of the settings by a line of
    their own."""
    service.start()
    service.end()
    settings = service.folder / "settings.json"
    key = service.folder / "clients" / "host.key"
    held = key.read_text()
    for _ in range(2):
        before = len(service.lines())
        settings.write_text("{")
        key.write_text("short")
        for _ in range(2):
            assert service.run("serve").returncode == 1
        settings.unlink()
        key.write_text(held)
        for _ in range(2):
            service.start()
            assert service.end() == (0, "")
        added = service.lines()[before:]
        assert [line["kind"] for line in added] == [
            "settings_refused", "key_refused", "settings_mended", "started",
            "stopped", "started", "stopped"]
        assert added[2]["facts"] == {}


def test_a_file_mended_while_the_service_runs_is_told_of_in_the_log(service):
    service.folder.mkdir(mode=0o700)
    path = service.folder / "settings.json"
    path.write_text("{")
    service.start()
    path.write_text("{}")
    for _ in range(2):
        service.agent.call("search_text", words="harbour")
    service.end()
    # And the same slip is then another one.
    path.write_text("{")
    service.start()
    assert service.log() == ["settings_refused", "started",
                             "settings_mended", "stopped",
                             "settings_refused", "started"]


@pytest.mark.parametrize("in_file", [True, False])
@pytest.mark.parametrize("size, refused", [(1590, False), (1591, True)])
def test_a_segment_has_at_most_1590_tokens_wherever_that_is_set(
        service, in_file, size, refused):
    """One of more is told of, and is no setting."""
    service.folder.mkdir(mode=0o700)
    if in_file:
        (service.folder / "settings.json").write_text(
            json.dumps({"segment_tokens": size}))
    else:
        service.environ["PALACE_SEGMENT_TOKENS"] = str(size)
    service.start()
    code, told = service.end()
    assert (code, "is not a whole number from 500 to 1590" in told,
            "settings_refused" in service.log()) == (0, refused, refused)


def test_check_tells_of_a_slip_in_the_settings_beside_its_answer(service):
    service.folder.mkdir(mode=0o700)
    (service.folder / "settings.json").write_text('{"hour": 3}')
    service.start()
    checked = service.run("check")
    assert (checked.returncode, checked.stdout) == (0, "Mind Palace answers."
                                                       "\n")
    assert checked.stderr == 'settings.json, line 1: "hour" is no setting.\n'


def test_a_port_that_is_taken_ends_the_start(service):
    with socket.create_server(("127.0.0.1", 0)) as listening:
        port = listening.getsockname()[1]
        ended = service.run("serve", PALACE_PORT=str(port))
    assert ended.returncode == 1
    assert f"port {port}" in ended.stderr


def test_the_settings_file_is_read_and_a_fault_in_it_is_told(service):
    """The hour a day starts holds as soon as the file is changed, and a slip
    in the file leaves the hour that is running."""
    service.folder.mkdir(mode=0o700)
    path = service.folder / "settings.json"
    del service.environ["PALACE_PORT"]
    path.write_text(json.dumps({"port": service.port, "hour": 3}))
    service.start()
    service.host.call("record_message", **said(
        "k", "The harbour", time="2026-12-07T03:30:00Z"))

    def day():
        return service.agent.call(
            "search_text", words="harbour").held["rows"][0]["day"]

    assert day() == "2026-12-06"
    path.write_text(json.dumps({"port": service.port, "day_start_hour": 3}))
    assert day() == "2026-12-07"
    path.write_text('{"day_start_hour": 3,\n "port": "Zelda" }')
    for _ in range(3):
        assert day() == "2026-12-07"
    # The user changes the file, and the slip is still in it.
    path.write_text('{"day_start_hour": 3,\n "port": "Zelda again" }')
    assert day() == "2026-12-07"
    code, errors = service.end()
    assert code == 0 and '"hour" is no setting' in errors
    assert errors.count("line 2: port is not a whole number") == 2
    # The log says so too, and holds nothing of what the file says.
    assert [line["facts"]["faults"] for line in service.lines()
            if line["kind"] == "settings_refused"] == [
        [{"why": "unknown_name", "line": 1, "setting": None}],
        [{"why": "does_not_fit", "line": 2, "setting": "port"}],
        [{"why": "does_not_fit", "line": 2, "setting": "port"}]]
    assert "Zelda" not in (service.folder / "log.jsonl").read_text()


# The composition root in this process, where no address but the loopback one
# is listened on.

def test_an_address_that_others_can_reach_is_told_of_once(tmp_path, capfd,
                                                          monkeypatch):
    class Server:
        """Stands for the server, so that nothing listens."""
        def __init__(self, memory, **given):
            self.given = given

        def start(self):
            signal.raise_signal(signal.SIGTERM)

        def stop(self):
            pass

    monkeypatch.setattr(composition, "McpServer", Server)
    before = {each: signal.getsignal(each)
              for each in (signal.SIGTERM, signal.SIGINT)}
    warned = "is not a loopback address"
    try:
        for address, times in (("127.0.0.1", 0), ("127.0.0.2", 0),
                               ("::1", 0), ("0.0.0.0", 1), ("::", 1),
                               ("192.0.2.5", 1)):
            assert composition.main(["serve"], {
                "PALACE_DIR": str(tmp_path / "palace"),
                "PALACE_ADDRESS": address}) == 0
            told = capfd.readouterr().err
            assert told.count(warned) == times, address
            assert not times or "unencrypted" in told
    finally:
        for each, handler in before.items():
            signal.signal(each, handler)


def test_a_stop_ends_the_run_the_calls_of_a_model_and_the_server_in_turn(
        tmp_path, monkeypatch):
    """A run hears of it before its call is ended, and is over before the
    database is closed. What the server waits for at a stop may itself wait
    for a model."""
    ended = []

    class Consolidation:
        def __init__(self, *given):
            pass

        def start(self):
            ended.append("the run is begun")

        def stop(self):
            ended.append("the run hears of it")

        def join(self):
            ended.append("the run")

    closing = SqliteDatabase.close

    def close(database):
        ended.append("the database")
        closing(database)

    monkeypatch.setattr(SqliteDatabase, "close", close)
    monkeypatch.setattr(composition, "Consolidation", Consolidation)

    class Server:
        def __init__(self, core, **given):
            pass

        def start(self):
            signal.raise_signal(signal.SIGTERM)

        def stop(self):
            ended.append("the server")

    class Provider:
        def stop(self):
            ended.append("the provider")

    monkeypatch.setattr(composition, "McpServer", Server)
    monkeypatch.setattr(composition, "_providers",
                        lambda *given: {"claude_code": Provider()})
    before = {each: signal.getsignal(each)
              for each in (signal.SIGTERM, signal.SIGINT)}
    try:
        assert composition.main(["serve"], {
            "PALACE_DIR": str(tmp_path / "palace")}) == 0
    finally:
        for each, handler in before.items():
            signal.signal(each, handler)
    # The stop came before the memory was opened, so that no run was begun.
    assert ended == ["the run hears of it", "the provider", "the run",
                     "the server", "the database"]


def test_the_providers_are_those_that_the_settings_name(tmp_path):
    folder = Folder(tmp_path)
    assert list(composition._providers(folder, {}, SettingsReader(
        folder.settings, {}).read())) == list(PROVIDERS)


def test_check_says_why_it_looks_at_another_port_than_the_services(
        service, monkeypatch, capfd):
    """A service goes on with the port it had when a slip takes it from the
    file, and check, which reads the file afresh, looks at the default."""
    service.start()
    service.end()
    (service.folder / "settings.json").write_text('{"port": "9000"}')
    looked = []
    monkeypatch.setattr(composition, "answers",
                        lambda address, port, key: looked.append(port))
    assert composition.main(["check"], {
        "PALACE_DIR": str(service.folder)}) == 1
    assert looked == [8643]
    [slip, silent] = capfd.readouterr().err.splitlines()
    assert slip.startswith("settings.json, line 1: port is not a whole ")
    assert silent == "Mind Palace does not answer at port 8643."


class _Held:
    """A memory that another process holds, for as many tries as given, or
    that then fails for the reason given."""

    def __init__(self, tries, reason=None):
        self.tries, self.reason, self.tried = tries, reason, 0

    def open(self):
        self.tried += 1
        if self.tried <= self.tries:
            raise StorageUnavailable("in_use", "another process holds it")
        if self.reason:
            raise StorageUnavailable(self.reason, "it fails")


def test_a_memory_another_process_holds_is_tried_until_it_opens(monkeypatch,
                                                                capfd):
    monkeypatch.setattr(composition, "_AGAIN", 0.01)
    held = _Held(3)
    assert composition._opened(held, threading.Event()) is True
    assert held.tried == 4
    assert capfd.readouterr().err.count("not open yet") == 1
    for reason in set(REASONS) - {"in_use"}:
        failing = _Held(1, reason)
        assert composition._opened(failing, threading.Event()) is False
        assert failing.tried == 2
        assert "did not open: it fails" in capfd.readouterr().err


def test_a_stop_ends_the_wait_for_a_memory_another_process_holds(
        monkeypatch):
    monkeypatch.setattr(composition, "_AGAIN", 5)
    stopping = threading.Event()
    threading.Timer(0.2, stopping.set).start()
    began = time.monotonic()
    assert composition._opened(_Held(1000), stopping) is False
    assert time.monotonic() - began < 4


def test_the_key_of_the_other_client_opens_nothing_of_its_own(service):
    service.start()
    assert service.agent.call("record_message", **said("k", "a")
                              ).status == 403
    assert service.host.call("search_text", words="a").status == 403
    assert oct(os.stat(service.folder / "clients" / "agent.key").st_mode
               )[-3:] == "600"
