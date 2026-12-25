"""The conversation record on the whole path, with nothing faked but the
Model: Theophilus on a temporary directory, with a real memory that holds a
conversation of seven sessions, its record, and every answer over HTTP.
What the App is sent is the same bytes from the memory and from the record;
a start without the memory shows the conversation, and does the rest once
the memory is back; and a record that cannot be used refuses a message and
a file before anything is written."""

import http.client
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import timedelta
from types import SimpleNamespace
from urllib.parse import quote

import pytest
from sqlcipher3 import dbapi2 as sqlcipher

import theophilus.adapters.outbound.mind_palace as mind_palace
import theophilus.adapters.outbound.sqlite_conversation as adapter
import theophilus.composition as composition
from clocks import palace_of, running_from
from conversation_support import AT, NAMES, WORDS, converse
from files_support import MARKDOWN
from log_support import eventually
from test_composition import SOURCE, environment, placed
from test_composition import started  # noqa: F401
from test_composition_files import call, send, upload
from test_composition_notices import Listening, Served
from test_log_whole_path import entries
from test_sqlite_conversation import caught, messages
from test_wrap_up_whole_path import ModelRunner, said
from theophilus.adapters.outbound.key_file import (
    KeyFileSecretStore,
    create_memory_key,
)
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.composition import StartRefused, Theophilus, configuration
from theophilus.conversation_record import KeptMemory
from theophilus.ports.memory import MemoryUnavailable, Message
from theophilus.user_settings import UserSettings

# Two hours after the last message, on the same day.
LATER = AT + timedelta(hours=6)
GONE = {"error": "memory_unavailable", "message": "The memory is unavailable."}
SHUT = {"error": "conversation_unavailable",
        "message": "The conversation cannot be opened."}


def key_of(config):
    return config.memory_key_file


def record_of(config):
    return config.conversation_directory / adapter.FILE_NAME


@pytest.fixture(scope="module")
def _placed(tmp_path_factory):
    """The folders of a version from before the record, with a
    conversation, and a file under uploads/ for each it names."""
    root = tmp_path_factory.mktemp("placed") / "theo"
    config = placed(root)
    for folder in (config.memory_dir, key_of(config).parent,
                   config.settings_dir, config.workspace):
        folder.mkdir(parents=True, mode=0o700)
    create_memory_key(key_of(config),
                      database=config.memory_dir / "palace.db")
    memory = MindPalaceMemory(config.memory_dir,
                              KeyFileSecretStore(key_of(config)))
    converse(memory)
    memory.close()
    UserSettings(config.settings_dir).save_names(NAMES)
    for number in range(1, 7):
        path = config.workspace / f"uploads/2026-12-03/{number:016x}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"bytes of %d" % number)
    (config.workspace / "outputs").mkdir()
    for name in ("3.md", "4.md", "7.png"):
        (config.workspace / "outputs" / name).write_text(name)
    return root


@pytest.fixture
def config(_placed, tmp_path):
    shutil.copytree(_placed, tmp_path / "theo")
    return placed(tmp_path / "theo")


def holding(**given):
    """A Model that answers messages, and holds each prompt of the
    memory's until it is stopped, so that no update moves by itself."""
    return ModelRunner(answer=lambda prompt, schema: {}, hold=True, **given)


@pytest.fixture
def begin(started):  # noqa: F811
    """Starts a Theophilus on config, a few hours after the conversation,
    with a Model that holds every prompt of the memory's."""
    def begin(config, at=LATER, **given):
        given.setdefault("runner", holding())
        return started(config, held=None, clock=running_from(at), **given)
    return begin


def get(theophilus, path):
    status, headers, body = call(theophilus, "GET", path)
    return status, headers["Content-Type"], body


def everything(theophilus):
    """Each answer of the server's that tells of the conversation, as its
    bytes, by its path: the messages and every page before them, every
    file, and how the memory's update stands."""
    answers = {}

    def ask(path):
        answers[path] = get(theophilus, path)
        return json.loads(answers[path][2])

    earlier = ask("/api/messages")["earlier"]
    while earlier["before"] is not None:
        earlier = ask(f"/api/messages?before="
                      f"{quote(earlier['before'], safe='')}")
    ask("/api/memory")
    ask("/api/unsaved-sessions")
    for number in range(1, 9):
        path = f"/api/files/{number:016x}"
        answers[path] = get(theophilus, path)
    [panel] = [panel for panel in ask("/api/dashboard")["panels"]
               if panel["id"] == "memory"]
    answers["panel"] = panel
    del answers["/api/dashboard"]
    return answers


def uploads(config):
    """Every file under uploads/."""
    return sorted(path for path in (config.workspace / "uploads").rglob("*")
                  if path.is_file())


def unfillable(config):
    """Leave the record no folder it may be made in."""
    config.conversation_directory.chmod(0o500)


# The same conversation.


def test_every_answer_is_the_same_bytes_from_the_memory_and_the_record(
        config, begin, tmp_path):
    config = apart(config, tmp_path)
    config.conversation_directory.mkdir()
    unfillable(config)
    first = begin(config)
    before = everything(first)
    first.stop()
    assert not record_of(config).exists()
    config.conversation_directory.chmod(0o700)
    second = begin(config)
    assert everything(second) == before
    assert record_of(config).exists()
    # Every page was read, and every file but the one no memory holds.
    assert len([path for path in before if "before=" in path]) == 2
    assert [answer[0] for path, answer in before.items()
            if path.startswith("/api/files/")] == [200] * 7 + [404]
    texts = str(before)
    assert "Marzipan" in texts and "At once 1." in texts


def apart(config, tmp_path):
    """config with the record in a folder of its own."""
    return configuration(environment(
        tmp_path / "theo",
        THEOPHILUS_CONVERSATION_DIR=str(tmp_path / "theo" / "conversation"),
        THEOPHILUS_CONVERSATION_KEY_FILE=str(
            tmp_path / "theo" / "key" / "record.key")))


def test_the_record_and_its_key_lie_where_the_two_variables_say(
        config, begin, tmp_path):
    given = apart(config, tmp_path)
    begin(given)
    assert record_of(given) == tmp_path / "theo/conversation/conversation.db"
    assert record_of(given).exists()
    assert given.conversation_key == tmp_path / "theo/key/record.key"
    assert given.conversation_key.stat().st_mode & 0o777 == 0o600
    assert record_of(given).parent.stat().st_mode & 0o777 == 0o700
    # And with neither set, in the Settings' folder and beside the
    # memory's key.
    assert record_of(config) == config.settings_dir / "conversation.db"
    assert config.conversation_key == key_of(config).with_name(
        "conversation.key")
    assert given.conversation_key.read_text() != key_of(given).read_text()


def test_the_app_reads_the_record_and_the_memory_until_it_is_filled(
        config, begin, tmp_path):
    config = apart(config, tmp_path)
    config.conversation_directory.mkdir()
    unfillable(config)

    def read_as(theophilus):
        get(theophilus, "/api/messages")
        return {kept.entry.name for kept in eventually(lambda: [
            kept for kept in entries(theophilus)
            if kept.entry.component == "api_server" and
            kept.entry.name.endswith(".read_messages")], 60)}

    first = begin(config)
    assert read_as(first) == {"memory.read_messages"}
    # A message is taken as before there was a record.
    said(first, "m-1", "Nougat, then.")
    first.stop()
    config.conversation_directory.chmod(0o700)
    first.log.close(1)
    (config.settings_dir / "log.db").unlink()
    second = begin(config)
    assert read_as(second) == {"conversation.read_messages"}
    assert "Nougat, then." in str(everything(second))


def named(theophilus, *names):
    """The entries of those names the log holds, oldest first."""
    return [kept.entry for kept in entries(theophilus)
            if kept.entry.name in names]


def test_the_record_is_filled_before_anything_else_is_done_with_the_memory(
        config, begin):
    theophilus = begin(config)
    after = {"memory.set_parties", "memory.recover_tasks",
             "memory.request_rollup"}

    def order():
        return [entry.name for entry in named(
            theophilus, "conversation.bring_level", *after)]

    assert eventually(lambda: after <= set(order()), 60)
    assert order()[0] == "conversation.bring_level"


def test_a_key_is_logged_as_made_only_when_it_was(config, begin, tmp_path):
    config = apart(config, tmp_path)
    folder = config.conversation_key.parent
    folder.mkdir(mode=0o500, exist_ok=True)
    folder.chmod(0o500)
    try:
        first = begin(config)
        assert not config.conversation_key.exists()
        first.stop()
    finally:
        folder.chmod(0o700)
    begin(config).stop()
    assert config.conversation_key.exists()
    third = begin(config)
    # By three starts, of which the second made it.
    assert len(named(third, "starting")) == 3
    assert len(named(third, "conversation_key_made")) == 1


# A start without the memory.


def without_its_key(config):
    key_of(config).rename(key_of(config).with_name("away"))

    def back():
        key_of(config).with_name("away").rename(key_of(config))
    return back


def with_a_wrong_key(config):
    right = key_of(config).read_text()
    key_of(config).write_text("ab" * 32)
    return lambda: key_of(config).write_text(right)


def of_another_version(config):
    def version(number):
        db = sqlcipher.connect(config.memory_dir / "palace.db",
                               isolation_level=None)
        db.execute(f"PRAGMA key = \"x'{key_of(config).read_text()}'\"")
        [(was,)] = db.execute("PRAGMA user_version").fetchall()
        db.execute(f"PRAGMA user_version = {number}")
        db.close()
        return was
    was = version(99)
    return lambda: version(was)


def gone(config):
    palace = config.memory_dir / "palace.db"
    palace.rename(palace.with_name("away"))
    return lambda: palace.with_name("away").replace(palace)


def emptied(config):
    back = gone(config)
    (config.memory_dir / "palace.db").touch(0o600)
    return back


DOWN = [without_its_key, with_a_wrong_key, of_another_version]
GONE_FOR_GOOD = [gone, emptied]
each_down = pytest.mark.parametrize("down", DOWN,
                                    ids=[down.__name__ for down in DOWN])


@pytest.fixture
def filled(config, begin):
    """config once a first start has filled its record, with what the App
    then read."""
    theophilus = begin(config)
    config_answers = everything(theophilus)
    theophilus.stop()
    return config, config_answers


@pytest.mark.parametrize("down", DOWN + GONE_FOR_GOOD,
                         ids=lambda down: down.__name__)
def test_with_the_memory_down_the_conversation_is_shown_and_no_message_taken(
        filled, begin, monkeypatch, down):
    config, before = filled
    back = down(config)
    monkeypatch.setattr(composition, "MEMORY_RETRY", 0.05)
    theophilus = begin(config)
    shown = everything(theophilus)
    for path, answer in before.items():
        if path in ("/api/memory", "/api/unsaved-sessions"):
            assert shown[path] == (503, answer[1], json.dumps(
                GONE, separators=(",", ":")).encode()) or \
                json.loads(shown[path][2]) == GONE
        elif path == "panel":
            assert shown[path]["failure"] == "memory_unavailable"
        else:
            assert shown[path] == answer, path
    status, streamed = send(theophilus, {"id": "m-1", "text": "Hello?"})
    assert (status, streamed) == (200, [("error", GONE)])
    held = uploads(config)
    status, _, body = call(theophilus, "POST", "/api/files", MARKDOWN,
                           {"X-File-Name": "plan.md"})
    assert (status, json.loads(body)) == (503, GONE)
    assert uploads(config) == held

    # The memory back, the log and every open App are told, though a message
    # that is being answered holds the turn; and the rest of the start is
    # done, once, what waits for the turn after that.
    listening = Listening(Served(theophilus))
    assert listening.head()[0] == 200
    listening.events(1)
    done, steps = [], theophilus._memory_steps
    for name, step in (("Worker", theophilus.worker.start),
                       ("the look", theophilus._look_for_cut_off),
                       ("Scheduler", theophilus.scheduler.start)):
        steps[steps.index(step)] = lambda name=name, real=step: (
            real(), done.append(name))
    theophilus.turn.acquire()
    back()
    assert listening.events(1)[0][1]["kind"] == "memory"
    assert theophilus.log.idle(10)
    assert len(named(theophilus, "memory_available")) == 1
    assert done == ["Worker"]
    theophilus.turn.release()
    theophilus._memory_thread.join(60)
    assert not theophilus._memory_thread.is_alive()
    assert done == ["Worker", "the look", "Scheduler"]
    assert not theophilus._memory_steps
    listening.close()
    after = everything(theophilus)
    assert after == before
    said(theophilus, "m-2", "And now?")
    read = json.loads(get(theophilus, "/api/messages")[2])
    assert [message["text"] for message in read["messages"]][1] == "And now?"


def test_every_open_app_is_told_of_what_the_memorys_return_adds(
        filled, begin, monkeypatch):
    """A reply stopped between the two writes, and a start without the
    memory after it."""
    config, _ = filled
    palace = MindPalaceMemory(config.memory_dir,
                              KeyFileSecretStore(key_of(config)))
    palace.record_message(Message("s-open", LATER, "agent",
                                  "Nougat, by all means."))
    palace.close()
    back = without_its_key(config)
    monkeypatch.setattr(composition, "MEMORY_RETRY", 0.05)
    theophilus = begin(config)
    listening = Listening(Served(theophilus))
    assert listening.head()[0] == 200
    listening.events(1)
    assert "Nougat" not in str(get(theophilus, "/api/messages")[2])
    back()
    assert [data["kind"] for _, data in listening.events(3, timeout=60)] == \
        ["message", "session", "memory"]
    listening.close()
    assert "Nougat" in str(get(theophilus, "/api/messages")[2])


def test_the_app_whose_message_brings_the_record_level_is_told_of_it_too(
        filled, begin, monkeypatch):
    """It passes over the messages announced in a turn of its own, by the
    number its stream begins with, and reads for a session's."""
    monkeypatch.setattr(adapter, "BUSY_TIMEOUT", 0.05)
    config, _ = filled
    theophilus = begin(config)
    let_go = writing_elsewhere(config)
    theophilus.memory.record_message(Message(
        "s-open", LATER, "agent", "Nougat, by all means."))
    let_go()
    listening = Listening(Served(theophilus))
    listening.head()
    listening.events(1)
    status, headers, _ = call(theophilus, "POST", "/api/messages", json.dumps(
        {"id": "m-1", "text": "Hello?"}).encode(),
        {"Content-Type": "application/json"})
    assert status == 200
    told = [(data["notice"], data["kind"])
            for _, data in listening.events(3, timeout=60)]
    listening.close()
    assert [kind for _, kind in told] == ["message", "session", "message"]
    assert told[1][0] > int(headers["Theophilus-Notice"])


def test_an_upload_under_way_as_the_memory_comes_back_arrives(
        filled, begin, monkeypatch):
    config, _ = filled
    cut_off = config.workspace / \
        "uploads/2026-12-03/.0000000000000008.k3j2.part"
    cut_off.write_bytes(b"half")
    back = without_its_key(config)
    monkeypatch.setattr(composition, "MEMORY_RETRY", 0.05)
    theophilus = begin(config)
    # What a stop had cut off is cleared before any file is received.
    assert not cut_off.exists()
    plan = MARKDOWN * (1_000_000 // len(MARKDOWN))
    arriving = http.client.HTTPConnection(*theophilus.api.address, timeout=20)
    arriving.putrequest("POST", "/api/files")
    arriving.putheader("X-File-Name", "plan.md")
    arriving.putheader("Content-Length", str(len(plan)))
    arriving.endheaders(plan[:-10])
    assert eventually(lambda: [path for path in uploads(config)
                               if path.name.endswith(".part")], 60)
    back()
    theophilus._memory_thread.join(60)
    assert not theophilus._memory_steps
    arriving.send(plan[-10:])
    answer = arriving.getresponse()
    received = json.loads(answer.read())
    arriving.close()
    assert answer.status == 201, received
    assert get(theophilus, f"/api/files/{received['id']}")[2] == plan


def test_a_start_without_the_memory_says_so_on_standard_error(filled,
                                                              tmp_path):
    config, _ = filled
    without_its_key(config)
    process = subprocess.Popen(
        [sys.executable, "-m", "theophilus"],
        env={**os.environ, **environment(tmp_path / "theo"),
             "PYTHONPATH": str(SOURCE),
             "THEOPHILUS_PROVIDER_COMMAND": str(tmp_path / "no-program")},
        stderr=subprocess.PIPE, text=True)
    try:
        assert "listening" in process.stderr.readline()
        process.send_signal(signal.SIGTERM)
        assert process.wait(60) == 0
        said_aloud = process.stderr.read()
    finally:
        process.kill()
        process.wait()
        process.stderr.close()
    assert "\ntheophilus: started without the memory, which is tried again " \
        "every 30 seconds: " in said_aloud


def test_a_failed_session_with_no_time_is_shown_with_the_memory_down(
        config, begin, monkeypatch):
    """Its time is asked of the memory where the record has none, and the
    page is given without it."""
    monkeypatch.setattr(mind_palace, "TASK_LIMIT", 1)
    begin(config).stop()
    without_its_key(config)
    theophilus = begin(config)
    status, _, body = get(theophilus, "/api/messages")
    assert status == 200
    assert json.loads(body)["earlier"]["sessions"]["s-failed"] == {
        "consolidation": "failed", "wrapped_up_at": None,
        "wrapped_up_by": "schedule"}


@pytest.mark.parametrize("record", ["read", "shut"])
@pytest.mark.parametrize("key", ["kept", "gone"])
@pytest.mark.parametrize("down", GONE_FOR_GOOD,
                         ids=lambda down: down.__name__)
def test_a_memory_that_is_gone_is_not_made_anew_beside_a_conversation(
        filled, begin, down, key, record):
    """Days later, as every file sent is old enough to be swept away."""
    config, _ = filled
    down(config)
    if key == "gone":
        key_of(config).unlink()
    if record == "shut":
        config.conversation_key.unlink()
    sent = uploads(config)
    for path in sent:
        os.utime(path, (AT.timestamp(), AT.timestamp()))
    lay = lying(config)
    if record == "shut":
        # Nobody can tell whether it holds a conversation, and none is shown.
        with pytest.raises(MemoryUnavailable, match="missing"):
            begin(config)
    else:
        theophilus = begin(config)
        assert "Marzipan" in str(everything(theophilus))
        theophilus.stop()
    assert lying(config) == lay
    assert uploads(config) == sent


def lying(config):
    """What lies in the memory's folder, by its size, and the keys."""
    return {path.name: path.stat().st_size for folder in
            (config.memory_dir, key_of(config).parent)
            for path in folder.iterdir() if path.name != "theophilus.lock"}


@pytest.mark.parametrize("record", ["none", "empty"])
def test_a_memory_that_is_gone_is_made_anew_where_nothing_was_said(
        filled, begin, record):
    config, _ = filled
    gone(config)
    key_of(config).unlink()
    without_a_conversation(config, record)
    theophilus = begin(config)
    said(theophilus, "m-1", "Hello?")


def test_a_message_is_answered_as_soon_as_the_memory_is_back(filled, begin):
    config, _ = filled
    back = without_its_key(config)
    theophilus = begin(config)
    assert send(theophilus, {"id": "m-1", "text": "Hello?"})[1] == \
        [("error", GONE)]
    back()
    said(theophilus, "m-1", "Hello?")
    assert "Hello?" in str(get(theophilus, "/api/messages")[2])


@each_down
def test_a_memory_that_stays_down_is_logged_once_and_again_when_it_ends(
        filled, begin, monkeypatch, down):
    config, _ = filled
    back = down(config)
    tried = []
    monkeypatch.setattr(composition, "MEMORY_RETRY", 0.01)
    real = Theophilus._memory_started

    def counted(self, first=False):
        tried.append(1)
        return real(self, first)

    monkeypatch.setattr(Theophilus, "_memory_started", counted)
    theophilus = begin(config)
    since = max(kept.id for kept in entries(theophilus)
                if kept.entry.name == "starting")

    def said_of_it(*names):
        return [kept.entry.name for kept in entries(theophilus)
                if kept.id > since and kept.entry.level == "error" or
                kept.entry.name in names]

    assert eventually(lambda: len(tried) > 8, 60)
    first = said_of_it()
    assert first.count("memory_unavailable") == 1
    # The key, the read, the levelling and the memory, each once.
    assert len(first) == len(set(first)) <= 4
    # Another cause is said, once too. The file is never missing, or the
    # next try would make a memory anew.
    palace = config.memory_dir / "palace.db"
    shutil.copy(palace, config.memory_dir / "held")
    (config.memory_dir / "other").write_bytes(b"no database" * 500)
    os.replace(config.memory_dir / "other", palace)
    if down is without_its_key:
        back()
    count = len(tried)
    assert eventually(lambda: len(tried) > count + 8, 60)
    then = said_of_it()
    assert then.count("memory_unavailable") == \
        (2 if down is not with_a_wrong_key else 1)
    # Its end is said once it is back, though a message holds the turn, and
    # is not said again once the rest of the start is done.
    theophilus.turn.acquire()
    os.replace(config.memory_dir / "held", palace)
    if down is not without_its_key:
        back()
    assert eventually(lambda: "memory_available" in
                      said_of_it("memory_available"), 60)
    assert theophilus.scheduler._thread is None
    theophilus.turn.release()
    theophilus._memory_thread.join(60)
    assert not theophilus._memory_steps
    assert theophilus.log.idle(10)
    assert said_of_it("memory_available").count("memory_available") == 1


def test_a_start_without_the_memory_names_once_a_setting_it_does_not_know(
        filled, begin):
    config, _ = filled
    path = config.settings_dir / "settings.json"
    path.write_text(json.dumps({**json.loads(path.read_text()),
                                "theme": "dark"}))
    back = without_its_key(config)
    theophilus = begin(config)
    assert eventually(lambda: named(theophilus, "memory_unavailable"), 60)
    back()
    said(theophilus, "m-1", "Hello?")
    assert [entry.fields for entry in named(
        theophilus, "setting_unknown")] == [{"setting": "theme"}]


def test_a_stop_while_the_memory_is_waited_for_is_taken_at_once(filled,
                                                                begin):
    config, _ = filled
    without_its_key(config)
    theophilus = begin(config)
    assert theophilus._memory_thread.is_alive()
    began = time.monotonic()
    theophilus.stop()
    assert time.monotonic() - began < composition.MEMORY_RETRY - 5
    assert not theophilus._memory_thread.is_alive()
    with sqlite3.connect(config.settings_dir / "log.db") as db:
        [(fields,)] = db.execute("SELECT fields FROM entries WHERE name = "
                                 "'stopped' ORDER BY id DESC LIMIT 1")
    assert json.loads(fields) == {
        "in_time": True, "scheduler_stopped": True, "worker_stopped": True}


def test_a_start_step_that_fails_for_another_cause_is_told_and_tried_again(
        filled, begin, monkeypatch):
    config, _ = filled
    back = without_its_key(config)
    monkeypatch.setattr(composition, "MEMORY_RETRY", 0.01)
    theophilus = begin(config)
    failing = threading.Event()
    failing.set()

    def broken():
        if failing.is_set():
            raise RuntimeError("SENTINEL")

    theophilus._memory_steps[1:1] = [broken]
    back()

    def named(name):
        return [kept.entry for kept in entries(theophilus)
                if kept.entry.name == name]

    assert eventually(lambda: named("memory_start_failed"), 60)
    time.sleep(0.2)
    [failed] = named("memory_start_failed")
    assert failed.outcome == "RuntimeError"
    assert "SENTINEL" not in repr(failed)
    failing.clear()
    assert eventually(lambda: named("memory_available"), 60)


def test_an_older_memory_put_back_hides_no_message_and_shows_none_twice(
        config, begin, tmp_path):
    """Its open session goes on after another came between, which the memory
    knows nothing of."""
    texts = [f"Said {number}." for number in range(5)]
    theophilus = begin(config)
    said(theophilus, "m-0", texts[0])
    theophilus.stop()
    older = shutil.copytree(config.memory_dir, tmp_path / "older")
    theophilus = begin(config, at=LATER + timedelta(minutes=10))
    said(theophilus, "m-1", texts[1])
    assert call(theophilus, "POST", "/api/new-session", b"{}",
                {"Content-Type": "application/json"})[0] == 200
    said(theophilus, "m-2", texts[2])
    said(theophilus, "m-3", texts[3])
    theophilus.stop()
    shutil.rmtree(config.memory_dir)
    shutil.copytree(older, config.memory_dir)
    theophilus = begin(config, at=LATER + timedelta(minutes=20))
    said(theophilus, "m-4", texts[4])
    read, shown = every_text(theophilus)
    assert [message["text"] for message in read["messages"]][1:] == \
        [texts[4]]
    assert read["context_tokens"] is not None
    assert [text for text in shown if text in texts] == texts[::-1]
    # The session that goes on is not one whose memory is being updated.
    assert read["earlier"]["sessions"][read["session"]][
        "consolidation"] is None


def every_text(theophilus):
    """What GET /api/messages gives, and the text of every message that it
    and the pages before it give, newest first."""
    answers = everything(theophilus)
    read = json.loads(answers["/api/messages"][2])
    pages = [read["earlier"], *(json.loads(answer[2]) for path, answer
                                in answers.items() if "before=" in path)]
    return read, [message["text"] for page in ({"messages": read["messages"]},
                                               *pages)
                  for message in page["messages"]]


def test_a_message_said_under_a_clock_set_back_hides_none_after_it(config,
                                                                   begin):
    """It is of the open session, and has the time of an earlier one."""
    theophilus = begin(config)
    _, before = every_text(theophilus)
    theophilus.stop()
    theophilus = begin(config, at=AT + timedelta(minutes=100))
    said(theophilus, "m-1", "Is it still morning?")
    _, shown = every_text(theophilus)
    for text in before:
        shown.remove(text)
    assert shown[1:] == ["Is it still morning?"]


def test_a_message_dated_ahead_by_a_clock_that_ran_fast_hides_none_after_it(
        config, begin):
    """The clock is set right, the session is wrapped up, and what is said
    then is the newest, and not a day before what was said first."""
    asked = ["Is it that late?", "No, it is not.", "And now?"]
    theophilus = begin(config, at=LATER + timedelta(hours=5))
    said(theophilus, "m-1", asked[0])
    theophilus.stop()
    theophilus = begin(config, at=LATER + timedelta(minutes=10))
    said(theophilus, "m-2", asked[1])
    assert call(theophilus, "POST", "/api/new-session", b"{}",
                {"Content-Type": "application/json"})[0] == 200
    said(theophilus, "m-3", asked[2])
    read, shown = every_text(theophilus)
    assert [message["text"] for message in read["messages"]][1:] == \
        [asked[2]]
    assert [text for text in shown if text in asked] == asked[::-1]


def update_now(theophilus):
    """The session that *Update now* wraps up, or None."""
    status, _, body = call(theophilus, "POST", "/api/new-session", b"{}",
                           {"Content-Type": "application/json"})
    assert status == 200
    return json.loads(body)["wrapped_up"]


def day_starts(theophilus):
    """The session that the next start of a day wraps up, or None."""
    session = theophilus.memory.open_session()
    theophilus.scheduler.at_day_start()
    wrapped = theophilus.memory.consolidation_state(session) is not None
    return session if wrapped else None


@pytest.mark.parametrize("since", ["running on", "started again",
                                   "filled again"])
@pytest.mark.parametrize("ended_by, later", [
    (update_now, timedelta(0)), (day_starts, timedelta(days=1))])
@pytest.mark.parametrize("before, after", [(5, 0), (0, -5)],
                         ids=["fast, and put right", "set back"])
def test_after_a_clock_was_set_messages_are_of_one_session_that_is_wrapped_up(
        config, started, before, after, ended_by, later, since):  # noqa: F811
    skew, at = timedelta(hours=before), running_from(LATER)

    def begun():
        return started(config, held=None, runner=holding(),
                       clock=lambda: at() + skew)
    theophilus = begun()
    asked = [f"What of the {number}:12?" for number in range(4)]
    said(theophilus, "m-0", asked[0])
    skew = timedelta(hours=after)
    assert update_now(theophilus) == "s-open"
    said(theophilus, "m-1", asked[1])
    if since != "running on":
        theophilus.stop()
        if since == "filled again":
            record_of(config).unlink()
        theophilus = begun()
    said(theophilus, "m-2", asked[2])
    said(theophilus, "m-3", asked[3])
    read, shown = every_text(theophilus)
    # The three are of one session, the memory's and the App's.
    assert [message["text"] for message in read["messages"]][1::2] == \
        asked[:0:-1]
    assert read["session"] == theophilus.memory.open_session() != "s-open"
    # And none is missing from the pages, nor in another order.
    assert [text for text in shown if text in asked] == asked[::-1]
    assert len(shown) == len(theophilus.memory.read_messages(1000))
    skew += later
    assert ended_by(theophilus) == read["session"]
    assert theophilus.memory.open_session() is None is \
        json.loads(get(theophilus, "/api/messages")[2])["session"]


@pytest.mark.parametrize("read_from", ["the record", "the memory"])
def test_after_a_restart_the_context_is_the_last_recorded_replys(
        config, begin, tmp_path, read_from):
    """The clock was five hours fast for the first message of the two, and
    their replies give numbers of their own."""
    config = apart(config, tmp_path)
    config.conversation_directory.mkdir()
    if read_from == "the memory":
        unfillable(config)

    def numbers(theophilus):
        read = json.loads(get(theophilus, "/api/messages")[2])
        return read["context_tokens"], read["context_window"]

    theophilus = begin(config, at=LATER + timedelta(hours=5))
    said(theophilus, "m-1", "Is it that late?")
    first = numbers(theophilus)
    theophilus.stop()
    runner = holding()
    runner.started = theophilus.runs._runner.started
    theophilus = begin(config, at=LATER, runner=runner)
    said(theophilus, "m-2", "No, it is not.")
    last = numbers(theophilus)
    theophilus.stop()
    assert None not in last != first
    assert record_of(config).exists() == (read_from == "the record")
    assert numbers(begin(config, at=LATER)) == last


@each_down
@pytest.mark.parametrize("record", ["none", "empty", "shut"])
def test_with_no_conversation_to_show_a_memory_down_refuses_the_start(
        filled, begin, down, record):
    config, _ = filled
    without_a_conversation(config, record)
    down(config)
    with pytest.raises((StartRefused, MemoryUnavailable)):
        begin(config)


def without_a_conversation(config, record):
    """Leave no record, one that holds nothing, or one that is shut."""
    if record == "shut":
        config.conversation_key.unlink()
        return
    record_of(config).unlink()
    if record == "empty":
        made = adapter.SqliteConversation(
            config.conversation_directory,
            KeyFileSecretStore(key_of(config), config.conversation_key))
        made.fill((), (), ())
        made.close()


# A record that cannot be used.


def its_key_missing(config):
    config.conversation_key.rename(config.conversation_key.with_name("lost"))

    def back():
        config.conversation_key.with_name("lost").rename(
            config.conversation_key)
    return back


def its_key_open_to_others(config):
    config.conversation_key.chmod(0o644)
    return lambda: config.conversation_key.chmod(0o600)


def its_file_no_database(config):
    held = record_of(config).read_bytes()
    record_of(config).write_bytes(b"A letter, and no database.\n" * 300)
    return lambda: record_of(config).write_bytes(held)


def its_file_damaged(part):
    """64 bytes of the file inverted, so far into it: a page that no check of
    the newest messages comes to."""
    def damaged(config):
        held = record_of(config).read_bytes()
        at = int(len(held) * part) - 64
        record_of(config).write_bytes(
            held[:at] + bytes(255 - byte for byte in held[at:at + 64]) +
            held[at + 64:])
        return lambda: record_of(config).write_bytes(held)
    damaged.__name__ = f"its_file_damaged_at_{part}"
    return damaged


SHUTTING = [(its_file_damaged(0.5), "key_or_file"),
            (its_file_damaged(1), "key_or_file"),
            (its_key_missing, "key_missing"),
            (its_key_open_to_others, "key_refused"),
            (its_file_no_database, "key_or_file")]


@pytest.mark.parametrize("shut, reason", SHUTTING,
                         ids=[shut.__name__ for shut, _ in SHUTTING])
def test_a_record_that_does_not_open_never_refuses_a_start_and_says_why(
        filled, begin, shut, reason):
    config, before = filled
    back = shut(config)
    theophilus = begin(config)
    palace = theophilus.memory
    messages = len(palace.read_messages(1000))
    session = palace.open_session()
    refused = {**SHUT, "reason": reason}
    for path in before:
        if path in ("panel", "/api/unsaved-sessions") or path.endswith("8"):
            continue
        status, _, body = get(theophilus, path)
        assert (status, json.loads(body)) == (503, refused), path
    panels = {panel["id"]: panel for panel in json.loads(
        get(theophilus, "/api/dashboard")[2])["panels"]}
    for panel in (panels["memory"], panels["context"]):
        assert (panel["failure"], panel["reason"], panel["blocks"]) == \
            ("conversation_unavailable", reason, [])

    asked = eventually(lambda: [
        entry for entry in named(theophilus, "request")
        if (entry.fields["route"], entry.fields["status"]) ==
        ("/api/messages", 503)], 60)
    assert {entry.fields.get("kind") for entry in asked} == \
        {"conversation_unavailable"}

    # A message and a file are refused with nothing written anywhere.
    assert send(theophilus, {"id": "m-1", "text": "Hello?"}) == \
        (200, [("error", refused)])
    held = uploads(config)
    status, _, body = call(theophilus, "POST", "/api/files", MARKDOWN,
                           {"X-File-Name": "plan.md"})
    assert (status, json.loads(body)) == (503, refused)
    assert uploads(config) == held
    assert len(palace.read_messages(1000)) == messages
    assert palace.open_session() == session
    assert len(palace.unattached_attachments(LATER)) == 2

    # Put back, it is read and written with no restart.
    back()
    assert everything(theophilus) == before
    said(theophilus, "m-1", "Hello?")
    upload(theophilus, MARKDOWN, "plan.md")
    assert "Hello?" in str(get(theophilus, "/api/messages")[2])


@pytest.mark.parametrize("down", [None, without_its_key],
                         ids=["with the memory", "without the memory"])
def test_an_older_journal_beside_the_record_takes_no_message_from_it(
        filled, begin, down):
    """As a backup pairs the two. Without the memory, nothing could give back
    what it took."""
    config, _ = filled
    kept = SimpleNamespace(
        record=adapter.SqliteConversation(
            config.conversation_directory,
            KeyFileSecretStore(key_of(config), config.conversation_key)),
        file=record_of(config))
    journal, _ = caught(kept, messages(2))
    for message in messages(20, since=2000):
        kept.record.add_messages((message,))
    kept.record.close()
    record_of(config).with_name("conversation.db-journal").write_bytes(
        journal)
    if down is not None:
        down(config)
    theophilus = begin(config)
    read = json.loads(get(theophilus, "/api/messages")[2])["messages"]
    assert len([message for message in read
                if message["text"].startswith("Bergamot. ")]) == 22
    assert record_of(config).with_name(adapter.SET_ASIDE).read_bytes() == \
        journal
    [entry] = eventually(lambda: named(
        theophilus, "conversation_journal_set_aside"), 60)
    assert (entry.level, entry.fields) == ("warning", {})


def test_an_error_of_the_keepers_own_refuses_no_start_and_is_logged_once(
        filled, begin, monkeypatch):
    """A fault that lasts, in the work between the two files: the App reads
    the conversation, and is told why no message is taken."""
    config, before = filled

    def broken(self):
        raise RuntimeError("SENTINEL")

    monkeypatch.setattr(KeptMemory, "_save_updates", broken)
    theophilus = begin(config)
    assert everything(theophilus) == before
    refused = {**SHUT, "reason": "failed"}
    assert send(theophilus, {"id": "m-1", "text": "Hello?"}) == \
        (200, [("error", refused)])
    status, _, body = call(theophilus, "POST", "/api/files", MARKDOWN,
                           {"X-File-Name": "plan.md"})
    assert (status, json.loads(body)) == (503, refused)
    assert "Hello?" not in str(theophilus.memory.read_messages(3))
    [told] = eventually(lambda: [
        kept.entry for kept in entries(theophilus)
        if kept.entry.name == "conversation_behind"], 60)
    assert (told.level, told.outcome, told.fields["error"]) == \
        ("error", "RuntimeError", "RuntimeError")
    assert "in broken" in told.fields["trace"]
    assert "SENTINEL" not in repr(entries(theophilus))
    monkeypatch.undo()
    said(theophilus, "m-1", "Hello?")
    assert "Hello?" in str(get(theophilus, "/api/messages")[2])


def test_a_read_of_the_memory_that_fails_after_a_write_is_logged(
        filled, begin, monkeypatch):
    config, _ = filled
    theophilus = begin(config)
    palace = theophilus.memory.inner._inner

    def failing(session):
        raise MemoryUnavailable("SENTINEL", reason="database_failed")

    monkeypatch.setattr(palace, "consolidation_state", failing)
    theophilus.memory.begin_consolidation("s-open", "user")
    # And again, once, by the first of the levelling's tries.
    [logged, *_] = eventually(lambda: [
        kept.entry for kept in entries(theophilus)
        if kept.entry.name == "memory.consolidation_state" and
        kept.entry.level == "error"], 60)
    assert (logged.component, logged.outcome, logged.fields["reason"]) == \
        ("memory", "MemoryUnavailable", "database_failed")


def opened_anew(theophilus):
    """Have the record's file opened anew at its next use, once no other
    thread is in the middle of one."""
    record = theophilus.record.inner
    with record._lock:
        record._drop()


def test_a_message_refused_builds_no_context_for_a_new_session(filled,
                                                               begin):
    config, _ = filled
    theophilus = begin(config)
    assert call(theophilus, "POST", "/api/new-session", b"{}",
                {"Content-Type": "application/json"})[0] == 200
    config.conversation_key.unlink()
    opened_anew(theophilus)
    held = built(theophilus)
    assert send(theophilus, {"id": "m-1", "text": "Hello?"})[1][0][1][
        "reason"] == "key_missing"
    assert built(theophilus) == held


def test_update_now_wraps_up_what_the_memory_says_is_open(filled, begin):
    """And asks nothing of the record, which is the App's to read: here it
    cannot be opened."""
    config, _ = filled
    theophilus = begin(config)
    session = theophilus.memory.open_session()
    assert session is not None
    its_key_missing(config)
    opened_anew(theophilus)
    assert get(theophilus, "/api/messages")[0] == 503
    assert update_now(theophilus) == session
    assert theophilus.memory.open_session() is None


def built(theophilus):
    return palace_of(theophilus)._query("SELECT count(*) FROM contexts")


def test_a_reply_under_way_as_the_record_is_shut_is_in_it_once_it_opens(
        filled, begin):
    config, _ = filled
    gate = threading.Event()
    theophilus = begin(config, runner=holding(gate=gate))
    answered = []
    asking = threading.Thread(target=lambda: answered.append(
        send(theophilus, {"id": "m-1", "text": "Hello?"})))
    asking.start()
    assert eventually(lambda: theophilus.memory.read_messages(1)[0]
                      .conversation_id == "m-1", 60)
    back = its_key_missing(config)
    opened_anew(theophilus)
    gate.set()
    asking.join(60)
    assert answered[0][1][-1][0] == "reply"
    reply = theophilus.memory.read_messages(1)[0]
    assert reply.sender == "agent"
    back()
    said(theophilus, "m-2", "And again?")
    texts = [message["text"] for message in json.loads(
        get(theophilus, "/api/messages")[2])["messages"]]
    assert texts[1:4] == ["And again?", reply.text, "Hello?"]


def test_a_message_the_record_took_late_has_the_time_it_was_sent_with(
        filled, begin):
    """The time that the stream of its own turn gave, once every App reads
    it from the record."""
    config, _ = filled
    gate = threading.Event()
    theophilus = begin(config, runner=holding(gate=gate))
    streamed = []
    asking = threading.Thread(target=lambda: streamed.extend(
        send(theophilus, {"id": "m-1", "text": "Hello?"})[1]))
    asking.start()
    assert eventually(lambda: theophilus.memory.read_messages(1)[0]
                      .conversation_id == "m-1", 60)
    back = its_key_missing(config)
    opened_anew(theophilus)
    gate.set()
    asking.join(60)
    assert call(theophilus, "GET", "/api/messages")[0] == 503
    back()
    said(theophilus, "m-2", "And again?")
    reply, message = json.loads(
        get(theophilus, "/api/messages")[2])["messages"][2:4]
    assert [data for name, data in streamed if name == "recorded"] == [
        {"sender": sender, "time": held["time"]}
        for sender, held in (("user", message), ("agent", reply))]


def writing_elsewhere(config):
    """Hold the record as another program does while it writes, and return
    what lets it go."""
    db = sqlcipher.connect(record_of(config), isolation_level=None,
                           check_same_thread=False)
    db.execute(f"PRAGMA key = \"x'{config.conversation_key.read_text()}'\"")
    db.execute("BEGIN IMMEDIATE")
    return db.close


def test_first_words_the_record_did_not_take_are_not_asked_for_again(
        tmp_path, begin, monkeypatch):
    """A new conversation, whose record is held by another program as the
    agent's first words are recorded."""
    quickly(monkeypatch)
    config = placed(tmp_path / "theo")
    config.settings_dir.mkdir(parents=True)
    UserSettings(config.settings_dir).save_names(NAMES)
    theophilus = begin(config)
    let_go = writing_elsewhere(config)

    def read():
        return json.loads(get(theophilus, "/api/messages")[2])

    assert read()["first_words"] is True
    assert eventually(lambda: theophilus.memory.read_messages(1), 60)
    assert eventually(lambda: theophilus.api.first.writing() is None, 60)
    # Until it is let go, the record is read as it is, and says so.
    for _ in range(3):
        given = read()
        assert (given["messages"], given["first_words"], given["behind"]) == \
            ([], False, "in_use")
    let_go()
    [greeting] = theophilus.memory.read_messages(2)
    assert eventually(lambda: not read()["behind"], 60)
    assert [message["text"] for message in read()["messages"]] == \
        [greeting.text]


def quickly(monkeypatch):
    """Have a file that is held waited for no longer than a test need, and
    the levelling try it again soon."""
    monkeypatch.setattr(adapter, "BUSY_TIMEOUT", 0.05)
    monkeypatch.setattr(composition, "LEVEL_RETRY", 0.02)
    monkeypatch.setattr(composition, "LEVEL_RETRY_MOST", 0.1)


def test_a_reply_the_record_did_not_take_comes_to_every_app_by_itself(
        filled, begin, monkeypatch):
    """With no other message sent and no read but those that a notice asks
    for, and why it was missing recorded once."""
    quickly(monkeypatch)
    config, _ = filled
    tries = []
    real = Theophilus._level_again
    monkeypatch.setattr(Theophilus, "_level_again",
                        lambda self: tries.append(1) or real(self))
    theophilus = begin(config)
    apps = [Listening(Served(theophilus)) for _ in range(2)]
    for app in apps:
        assert app.head()[0] == 200
        app.events(1)

    def read_as_told():
        """What each App reads once it has heard of a change."""
        for app in apps:
            assert [data["kind"] for _, data in app.events(2, timeout=60)] \
                == ["message", "session"]
        given = json.loads(get(theophilus, "/api/messages")[2])
        return given["behind"], given["messages"][0]["text"]

    let_go = writing_elsewhere(config)
    theophilus.memory.record_message(Message(
        "s-open", LATER, "agent", "Nougat, by all means."))
    assert read_as_told() == ("in_use", "Reply to: Question 19.")
    # Held for many tries, it is told of once.
    so_far = len(tries)
    assert eventually(lambda: len(tries) > so_far + 5, 60)
    let_go()
    assert read_as_told() == (None, "Nougat, by all means.")
    for app in apps:
        app.close()
    assert eventually(lambda: [
        kept for kept in entries(theophilus)
        if kept.entry.name == "conversation.bring_level" and
        kept.entry.level == "info" and not kept.entry.fields["created"]], 60)
    failed = [kept.entry.name for kept in entries(theophilus)
              if kept.entry.level == "error" and
              kept.entry.name.startswith("conversation.")]
    # As it was recorded, and as the first of the tries met it.
    assert sorted(failed) == ["conversation.add_messages",
                              "conversation.add_messages",
                              "conversation.bring_level"]


def test_a_stop_ends_the_levelling_before_the_files_are_closed(
        filled, begin, monkeypatch):
    quickly(monkeypatch)
    config, _ = filled
    theophilus = begin(config)
    let_go = writing_elsewhere(config)
    theophilus.memory.record_message(Message(
        "s-open", LATER, "agent", "Nougat, by all means."))
    alive = []
    close = theophilus.record.inner.close
    monkeypatch.setattr(theophilus.record.inner, "close", lambda: (
        alive.append(theophilus.levelling._thread.is_alive()), close()))
    theophilus.stop()
    let_go()
    assert alive == [False]


def test_a_read_of_the_messages_waits_for_no_levelling(filled, begin,
                                                       monkeypatch):
    """One that is under way, and does not end, while the memory is slow."""
    quickly(monkeypatch)
    config, _ = filled
    theophilus = begin(config)
    palace = theophilus.memory.inner._inner
    real, under_way, let_go = (palace.unattached_attachments,
                               threading.Event(), threading.Event())

    def slow(older_than):
        under_way.set()
        let_go.wait(60)
        return real(older_than)

    monkeypatch.setattr(palace, "unattached_attachments", slow)
    held = writing_elsewhere(config)
    theophilus.memory.record_message(Message(
        "s-open", LATER, "agent", "Nougat, by all means."))
    held()
    assert under_way.wait(60)
    given = json.loads(get(theophilus, "/api/messages")[2])
    assert given["behind"] == "in_use" and not let_go.is_set()
    let_go.set()
    assert eventually(lambda: not json.loads(
        get(theophilus, "/api/messages")[2])["behind"], 60)


def test_an_older_record_put_back_as_the_server_runs_is_brought_level(
        filled, begin, monkeypatch, tmp_path):
    """Found by the first read that meets it, with no message sent."""
    quickly(monkeypatch)
    config, _ = filled
    older = shutil.copy(record_of(config), tmp_path / "older.db")
    theophilus = begin(config)
    said(theophilus, "m-1", "Nougat, then?")
    shutil.copy(older, record_of(config))
    get(theophilus, "/api/messages")
    assert eventually(lambda: "Nougat, then?" in str(
        get(theophilus, "/api/messages")[2]), 60)


def test_a_damaged_file_that_the_user_moves_away_is_rebuilt_from_the_memory(
        filled, begin, monkeypatch):
    """What the App says to do, with no restart: the conversation is shown
    at once, and the next message is in a file of its own."""
    quickly(monkeypatch)
    config, before = filled
    its_file_damaged(0.5)(config)
    theophilus = begin(config)
    assert json.loads(get(theophilus, "/api/messages")[2])["reason"] == \
        "key_or_file"
    record_of(config).rename(config.settings_dir / "damaged.db")
    assert get(theophilus, "/api/messages") == before["/api/messages"]
    said(theophilus, "m-1", "Nougat, then?")
    assert record_of(config).exists()
    given = json.loads(get(theophilus, "/api/messages")[2])
    assert "Nougat, then?" in str(given) and given["behind"] is None
    was = json.loads(before["/api/messages"][2])["messages"]
    assert given["messages"][-len(was):] == was


def test_a_conversation_that_could_not_be_read_comes_back_by_itself(
        filled, begin, monkeypatch):
    quickly(monkeypatch)
    config, before = filled
    theophilus = begin(config)
    listening = Listening(Served(theophilus))
    assert listening.head()[0] == 200
    listening.events(1)
    back = its_key_missing(config)
    opened_anew(theophilus)
    assert get(theophilus, "/api/messages")[0] == 503
    back()
    assert [data["kind"] for _, data in listening.events(2, timeout=60)] == \
        ["message", "session"]
    listening.close()
    assert get(theophilus, "/api/messages") == before["/api/messages"]


# What the log and an answer hold.


def test_neither_key_nor_a_word_is_in_the_log_or_an_error(filled, begin,
                                                          capfd):
    config, _ = filled
    theophilus = begin(config)
    said(theophilus, "m-1", "Bergamot, please.")
    keys = [key_of(config).read_text(), config.conversation_key.read_text()]
    its_key_missing(config)
    opened_anew(theophilus)
    answers = [get(theophilus, "/api/messages")[2].decode(),
               str(send(theophilus, {"id": "m-2", "text": "Bergamot?"}))]
    theophilus.stop()
    theophilus.log.close(1)
    logged = b"".join(path.read_bytes() for path
                      in config.settings_dir.glob("log.db*"))
    said_aloud = "".join(capfd.readouterr())
    for word in (*keys, *WORDS[:3], str(record_of(config))):
        assert word.encode() not in logged, word
        assert word not in str(answers), word
        assert word not in said_aloud, word
