"""The context bar across a restart: GET /api/messages gives the two numbers
of the open session's last reply after Theophilus is started again, read
back from the log, which already keeps them with each reply's
provider · submit; they are the open session's alone, the first words'
reply among them; and where they cannot be had, for a wiring with no log,
a log that cannot be read, a log that dropped the entry, or a reply whose
provider gave none, both are null and nothing fails (the brief of 13 Dec
2026, "context kept").

A restart is a second API server over the same memory and the same log:
the real log adapter, closed and opened again on its file, where the test
is about what a restart keeps, and the log's doubles where it is about a
log that fails. The Chat turn and First words are wired as the composition
root wires them, each behind the Recorder, with the provider behind a
recording proxy for each, so that the entries read back are those a real
reply leaves."""

import http.client
import itertools
import json
import threading
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from functools import partial

import pytest

from api_server_support import parts
from fakes import FakeLog, FakeMemory, FakeProvider
from log_support import eventually
from test_api_server import events
from theophilus import recording
from theophilus.adapters.inbound.api_server import ApiServer, _LastContext
from theophilus.adapters.outbound.sqlite_log import SqliteLog
from theophilus.conversation import Newest
from theophilus.ports.log import Entry, LogUnavailable
from theophilus.ports.memory import Message, Parties
from theophilus.ports.provider import (
    USER_STOPPED,
    Ending,
    Reply,
    Unavailable,
)
from theophilus.recording import Recorder
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.first_words import FIRST_WORDS, first_words
from theophilus.use_cases.naming import naming

AT = datetime(2026, 12, 13, 16, 16, tzinfo=timezone(timedelta(hours=8)))
LARK_AND_ANA = Parties("Lark", "Ana Lima")
FIRST = Reply("The 08:12 from Pisa is booked.", 19174, 1000000)
SECOND = Reply("The hotel is booked too.", 23110, 1000000)
WORDS = Reply("Good evening, Ana Lima. I am Lark.", 9120, 200000)


class Names:
    def __init__(self, names):
        self.names = names

    def save(self, parties):
        self.names = parties


class Shared:
    """What every start of one test shares, as the Mac's files do: the
    memory, the names, the sessions' IDs and the clock."""

    def __init__(self, names=LARK_AND_ANA):
        self.memory = FakeMemory()
        self.saved = Names(names)
        counter = itertools.count(1)
        self.new_session = lambda: f"session-{next(counter)}"
        minutes = itertools.count()
        self.clock = lambda: AT + timedelta(minutes=next(minutes))


class Started:
    """One start of Theophilus's API server, over what is shared and the
    log given: the Chat turn and First words behind the Recorder, as the
    composition root wires them, each with the provider behind a recording
    proxy of its own; log given to the server as well, and read back
    through a Recorder of its own, unless served_log says otherwise."""

    def __init__(self, shared, log, replies=(), *, served_log=None,
                 with_first_words=False):
        self.shared = shared
        served = log if served_log is None else served_log
        self.provider = FakeProvider(list(replies))
        recorder = Recorder(log if log is not None else FakeLog())
        common = dict(memory=shared.memory,
                      names=lambda: shared.saved.names,
                      new_session=shared.new_session, clock=shared.clock)
        chat = recorder.chat(partial(
            chat_turn, provider=recorder.proxy(self.provider, "chat_turn",
                                               "provider"), **common))
        said = recorder.first_words(partial(
            first_words, provider=recorder.proxy(self.provider,
                                                 "first_words", "provider"),
            **common)) if with_first_words else None
        self.server = ApiServer(
            chat=chat,
            naming=partial(naming, memory=shared.memory,
                           save_names=shared.saved.save),
            names=lambda: shared.saved.names, default_agent_name="Theo",
            open_session=shared.memory.open_session,
            read_messages=shared.memory.read_messages, port=0,
            **parts(new_session=self._wrap_up,
                    **({} if said is None else {"first_words": said}),
                    **({} if served is None else
                       {"log": served,
                        "last_reply": Recorder(served).last_reply})))
        self.server.start()

    def _wrap_up(self):
        session = self.shared.memory.open_session()
        if session is not None:
            self.shared.memory.begin_consolidation(session)
        return session

    def request(self, method, path, body=None):
        connection = http.client.HTTPConnection(*self.server.address,
                                                timeout=20)
        connection.request(method, path,
                           body=None if body is None else json.dumps(body),
                           headers={"Content-Type": "application/json"}
                           if body is not None else {})
        response = connection.getresponse()
        data = response.read().decode()
        connection.close()
        if response.headers["Content-Type"].startswith("text/event-stream"):
            return response.status, events(data)
        return response.status, json.loads(data)

    def send(self, text, conversation_id):
        return self.request("POST", "/api/messages",
                            {"id": conversation_id, "text": text})

    def read(self):
        status, data = self.request("GET", "/api/messages")
        assert status == 200
        return data

    def bar(self):
        data = self.read()
        return data["context_tokens"], data["context_window"]


@pytest.fixture
def start():
    """Starts an API server, and stops each one started."""
    made = []

    def started(*args, **given):
        one = Started(*args, **given)
        made.append(one)
        return one
    yield started
    for one in made:
        one.server.stop()


def quiet_log(path):
    return SqliteLog(path, warn=lambda line: None)


def restarted(log, path):
    """The log closed, as Theophilus closes it as it stops, and opened again
    on its file, as the next start opens it."""
    log.close(10)
    return quiet_log(path)


# 1. After a restart, the open session's messages go with the numbers of
# its last reply.


def test_after_a_restart_the_open_session_has_its_last_replys_numbers(
        tmp_path, start):
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    before = start(shared, log, [FIRST, SECOND])
    before.send("Book the train to Florence.", "m-1")
    before.send("And the hotel.", "m-2")
    read = before.read()
    assert (read["context_tokens"], read["context_window"]) == \
        (23110, 1000000)
    before.server.stop()
    log = restarted(log, path)
    try:
        after = start(shared, log)
        # The read is the one before the restart, numbers and all, with no
        # new reply.
        assert after.read() == read
        assert after.provider.submissions == []
    finally:
        log.close(10)


def test_after_a_restart_the_last_reply_is_the_one_recorded_last(
        tmp_path, start):
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    # The clock is an hour fast for the first message, and then put right.
    right, skew = shared.clock, [timedelta(hours=1)]
    shared.clock = lambda: right() + skew[0]
    before = start(shared, log, [FIRST, SECOND])
    before.send("Book the train to Florence.", "m-1")
    skew[0] = timedelta(0)
    before.send("And the hotel.", "m-2")
    assert before.bar() == (23110, 1000000)
    before.server.stop()
    log = restarted(log, path)
    try:
        assert start(shared, log).bar() == (23110, 1000000)
    finally:
        log.close(10)


def test_the_time_of_the_numbers_is_of_the_reply_recorded_next_by_number(
        tmp_path, start):
    """The fake memory gives its messages by their times, as Mind Palace
    does, so the reply is not the newest of those that are read."""
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    # The clock is an hour fast for the first message and its reply alone.
    right, skew = shared.clock, [timedelta(hours=1)]
    shared.clock = lambda: right() + skew[0]
    before = start(shared, log, [FIRST, SECOND])

    def replied_at(world):
        return world.server.read_open_session(
            Newest(world.server)).replied_at
    assert replied_at(before) is None
    before.send("Book the train to Florence.", "m-1")
    skew[0] = timedelta(0)
    first = shared.memory.messages[-1].time
    assert replied_at(before) == first
    before.send("And the hotel.", "m-2")
    second = shared.memory.messages[-1].time
    assert second < first
    assert replied_at(before) == second
    before.server.stop()
    log = restarted(log, path)
    try:
        assert replied_at(start(shared, log)) == second
    finally:
        log.close(10)


def test_after_a_restart_a_turn_that_failed_leaves_the_reply_before_it(
        tmp_path, start):
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    before = start(shared, log,
                   [FIRST, Unavailable("Claude Code could not be started")])
    before.send("Book the train to Florence.", "m-1")
    assert before.send("And the hotel.", "m-2")[1][-1][0] == "error"
    assert before.bar() == (19174, 1000000)
    before.server.stop()
    log = restarted(log, path)
    try:
        assert start(shared, log).bar() == (19174, 1000000)
    finally:
        log.close(10)


def test_a_reply_says_itself_whether_it_gives_the_contexts_numbers():
    """One owner of it, for the server that holds them and for the log that
    gives them back: a whole reply gives what it has, none among it."""
    for tokens, window in ((None, None), (7, None), (None, 9), (7, 9)):
        given = Reply("", tokens, window)
        assert given.context == (tokens, window)
        assert replace(given, ended=Ending(USER_STOPPED)).context == (
            (7, 9) if (tokens, window) == (7, 9) else None)


@pytest.mark.parametrize("tokens, window, numbers", [
    (None, None, (19174, 1000000)), (21588, None, (19174, 1000000)),
    (21588, 1000000, (21588, 1000000))],
    ids=["none", "one of the two", "both"])
def test_a_reply_that_was_ended_gives_the_two_numbers_only_where_it_has_both(
        start, tokens, window, numbers):
    """Else those of the reply before it stand, after a restart too."""
    shared, log = Shared(), FakeLog()
    before = start(shared, log, [FIRST, Reply(
        "The 08:12 ", tokens, window, Ending(USER_STOPPED))])
    before.send("Book the train to Florence.", "m-1")
    before.send("And the hotel?", "m-2")
    assert before.bar() == numbers
    assert start(shared, log).bar() == numbers


def test_after_a_restart_the_first_words_reply_gives_its_numbers(
        tmp_path, start):
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    before = start(shared, log, [WORDS], with_first_words=True)
    assert before.read()["first_words"] is True
    assert eventually(lambda: before.server.first.writing() is None, 10)
    assert [(message.sender, message.conversation_id)
            for message in shared.memory.messages] == \
        [("agent", FIRST_WORDS)]
    assert before.bar() == (9120, 200000)
    before.server.stop()
    log = restarted(log, path)
    try:
        after = start(shared, log, with_first_words=True)
        assert after.bar() == (9120, 200000)
        assert after.read()["first_words"] is False
    finally:
        log.close(10)


def test_a_restart_then_a_reply_gives_the_new_replys_numbers(
        tmp_path, start):
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    start(shared, log, [FIRST]).send("Book the train.", "m-1")
    log = restarted(log, path)
    try:
        after = start(shared, log, [SECOND])
        after.send("And the hotel.", "m-2")
        assert after.bar() == (23110, 1000000)
    finally:
        log.close(10)


def test_the_log_is_read_for_them_once_a_start():
    log = Reads(FakeLog())
    shared = Shared()
    recorder = Recorder(log)
    proxied = recorder.proxy(FakeProvider([FIRST]), "chat_turn", "provider")
    recorder.chat(partial(chat_turn, memory=shared.memory, provider=proxied,
                          names=lambda: shared.saved.names,
                          new_session=shared.new_session,
                          clock=shared.clock))("Book the train.", "m-1")
    after = Started(shared, log)
    try:
        assert after.bar() == (19174, 1000000)
        assert after.bar() == (19174, 1000000)
        assert log.reads == ["m-1"]
    finally:
        after.server.stop()


# 2. The numbers are the open session's alone.


def test_after_new_session_and_a_restart_with_no_reply_yet_both_are_null(
        tmp_path, start):
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    before = start(shared, log,
                   [FIRST, Unavailable("Claude Code could not be started")])
    before.send("Book the train to Florence.", "m-1")
    assert before.request("POST", "/api/new-session", {}) == \
        (200, {"wrapped_up": "session-1"})
    # The new session is open, with the user's message and no reply.
    before.send("Good morning.", "m-2")
    assert before.read()["session"] == "session-2"
    assert before.bar() == (None, None)
    before.server.stop()
    log = restarted(log, path)
    try:
        after = start(shared, log)
        assert after.read()["session"] == "session-2"
        assert after.bar() == (None, None)
    finally:
        log.close(10)


def test_after_new_session_and_a_restart_with_no_message_both_are_null(
        tmp_path, start):
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    before = start(shared, log, [FIRST])
    before.send("Book the train to Florence.", "m-1")
    before.request("POST", "/api/new-session", {})
    before.server.stop()
    log = restarted(log, path)
    try:
        after = start(shared, log)
        read = after.read()
        assert (read["session"], read["context_tokens"],
                read["context_window"]) == (None, None, None)
    finally:
        log.close(10)


def test_a_reply_of_another_session_under_the_same_id_is_not_taken(start):
    # An earlier memory's first words, under the same conversation ID, in a
    # log that outlived it; the memory's own first words left no entry.
    log = FakeLog()
    log.record(Entry(time=AT, component="first_words",
                     name="provider.submit", message_id=FIRST_WORDS,
                     session="an-earlier-memorys-session", outcome="ok",
                     fields={"context_tokens": 8000,
                             "context_window": 200000}))
    shared = Shared()
    shared.memory.record_message(Message(
        "session-1", AT, "agent", WORDS.text, FIRST_WORDS, FIRST_WORDS))
    assert start(shared, log).bar() == (None, None)


def test_a_reply_of_another_session_is_not_given_once_the_session_is_another(
        tmp_path, start):
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    start(shared, log, [FIRST]).send("Book the train to Florence.", "m-1")
    # Wrapped up by the Scheduler at the hour a day starts, and a message
    # of the next session recorded with no reply, before the restart.
    shared.memory.begin_consolidation("session-1")
    shared.memory.record_message(Message(
        "session-2", shared.clock(), "user", "Good morning.", "m-2"))
    log = restarted(log, path)
    try:
        after = start(shared, log)
        assert after.read()["session"] == "session-2"
        assert after.bar() == (None, None)
    finally:
        log.close(10)


# 3. Where the numbers cannot be had, both are null, and nothing fails.


def test_a_log_that_cannot_be_read_gives_null_and_is_read_again_later(start):
    log = Unreadable(FakeLog())
    shared = Shared()
    start(shared, log, [FIRST]).send("Book the train to Florence.", "m-1")
    log.unreadable = True
    after = start(shared, log)
    assert after.bar() == (None, None)
    assert log.tried == 1
    # Once it can be read, the next read has them.
    log.unreadable = False
    assert after.bar() == (19174, 1000000)


def test_a_log_whose_read_fails_otherwise_gives_null(start):
    class Broken(FakeLog):
        def read_message(self, message_id, limit=1000):
            raise RuntimeError("the log's read went wrong")
    log = Broken()
    shared = Shared()
    start(shared, log, [FIRST]).send("Book the train to Florence.", "m-1")
    after = start(shared, log)
    status, data = after.request("GET", "/api/messages")
    assert status == 200
    assert (data["context_tokens"], data["context_window"]) == (None, None)
    assert [message["id"] for message in data["messages"]] == [None, "m-1"]


def test_a_log_that_dropped_the_entry_gives_null(start):
    log = FakeLog()
    shared = Shared()
    before = start(shared, log, [FIRST])
    log.full = True
    before.send("Book the train to Florence.", "m-1")
    log.full = False
    assert log.named("chat_turn", "provider.submit") == []
    assert start(shared, log).bar() == (None, None)


def test_a_log_with_the_entry_removed_gives_null(tmp_path, start):
    import sqlite3
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    start(shared, log, [FIRST]).send("Book the train to Florence.", "m-1")
    log.close(10)
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM entries WHERE name = 'provider.submit'")
    db.close()
    log = quiet_log(path)
    try:
        assert start(shared, log).bar() == (None, None)
    finally:
        log.close(10)


def test_a_reply_whose_provider_gave_no_numbers_gives_null(tmp_path, start):
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    before = start(shared, log, [FIRST, Reply("Booked.")])
    before.send("Book the train to Florence.", "m-1")
    before.send("And the hotel.", "m-2")
    assert before.bar() == (None, None)
    before.server.stop()
    log = restarted(log, path)
    try:
        # The last reply's, as before the restart: never the reply's before
        # it.
        assert start(shared, log).bar() == (None, None)
    finally:
        log.close(10)


# What holds them.


def test_a_reply_held_while_they_are_read_back_wins():
    held = _LastContext()

    def recall():
        held.hold("m-3", 31000, 1000000)
        return "m-2", 23110, 1000000
    assert held.of({"m-2", "m-3"}, recall) == ("m-3", 31000, 1000000)
    assert held.of({"m-2", "m-3"}) == ("m-3", 31000, 1000000)


def test_new_session_while_they_are_read_back_wins():
    held = _LastContext()

    def recall():
        held.clear()
        return "m-2", 23110, 1000000
    assert held.of({"m-2"}, recall) == (None, None, None)


def test_once_held_or_cleared_the_log_is_not_asked():
    asked = []

    def recall():
        asked.append(True)
        return "m-1", 1, 2
    held = _LastContext()
    held.hold("m-2", 5, 6)
    assert held.of({"m-1", "m-2"}, recall) == ("m-2", 5, 6)
    cleared = _LastContext()
    cleared.clear()
    assert cleared.of({"m-1"}, recall) == (None, None, None)
    assert asked == []


def test_what_was_read_back_is_asked_once_and_held_as_one():
    asked = []

    def recall():
        asked.append(True)
        return "m-1", 19174, 1000000
    held = _LastContext()
    assert held.of({"m-1"}, recall) == ("m-1", 19174, 1000000)
    assert held.of({"m-1"}, recall) == ("m-1", 19174, 1000000)
    assert held.of({"m-9"}, recall) == (None, None, None)
    assert asked == [True]


def test_nothing_read_back_is_held_as_none_and_not_asked_again():
    asked = []

    def recall():
        asked.append(True)
    held = _LastContext()
    assert held.of({"m-1"}, recall) == (None, None, None)
    assert held.of({"m-1"}, recall) == (None, None, None)
    assert asked == [True]


def test_a_reply_that_arrives_during_the_read_back_wins_over_http(
        tmp_path, start):
    path = tmp_path / "log.db"
    shared, log = Shared(), quiet_log(path)
    start(shared, log, [FIRST]).send("Book the train to Florence.", "m-1")
    log = restarted(log, path)
    gated = Gated(log)
    try:
        after = start(shared, gated, [SECOND])
        read = []
        reading = threading.Thread(target=lambda: read.append(after.bar()))
        reading.start()
        assert gated.entered.wait(10)
        # The reply comes, and is held, while the log is being read.
        after.send("And the hotel.", "m-2")
        gated.go.set()
        reading.join(20)
        assert read and read[0] in ((None, None), (23110, 1000000))
        assert after.bar() == (23110, 1000000)
    finally:
        gated.go.set()
        log.close(10)


def test_the_messages_looked_up_are_bounded(start, monkeypatch):
    monkeypatch.setattr(recording, "RECALL_LOOKS", 3)
    log = Reads(FakeLog())
    shared = Shared()
    for number in range(1, 6):
        shared.memory.record_message(Message(
            "session-1", shared.clock(), "user", f"Message {number}.",
            f"m-{number}"))
    assert start(shared, log).bar() == (None, None)
    assert log.reads == ["m-5", "m-4", "m-3"]


# The log's doubles.


class Reads:
    """log, with the IDs read_message was asked for kept, in order."""

    def __init__(self, log):
        self.log = log
        self.reads = []

    def read_message(self, message_id, limit=1000):
        self.reads.append(message_id)
        return self.log.read_message(message_id, limit)

    def __getattr__(self, name):
        return getattr(self.log, name)


class Unreadable:
    """log, whose read_message raises LogUnavailable while unreadable, and
    counts each time it did."""

    def __init__(self, log):
        self.log = log
        self.unreadable = False
        self.tried = 0

    def read_message(self, message_id, limit=1000):
        if self.unreadable:
            self.tried += 1
            raise LogUnavailable("the log cannot be opened")
        return self.log.read_message(message_id, limit)

    def __getattr__(self, name):
        return getattr(self.log, name)


class Gated:
    """log, whose read_message waits for go once it has said it entered."""

    def __init__(self, log):
        self.log = log
        self.entered = threading.Event()
        self.go = threading.Event()

    def read_message(self, message_id, limit=1000):
        self.entered.set()
        self.go.wait(20)
        return self.log.read_message(message_id, limit)

    def __getattr__(self, name):
        return getattr(self.log, name)
