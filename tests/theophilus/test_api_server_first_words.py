"""The agent's first words through the API server, over real HTTP, with
First words and the Chat turn bound to the fakes: when the server starts
it, what GET /api/messages says of it, its stream to one watcher or many,
a message sent while it is being written, its failure and the pause after
it, and exactly one first message whatever the App and the user do: a
reload, two phones, a name confirmed twice, a message sent while it is
being written."""

import http.client
import json
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import partial

import pytest

from api_server_support import parts
from fakes import FakeLog, FakeMemory
from log_support import eventually
from test_api_server import events
from theophilus.adapters.inbound import api_server as module
from theophilus.adapters.inbound.api_server import (
    TOLD,
    TOLD_FIRST,
    ApiServer,
)
from theophilus.first_words_runner import FIRST_WORDS_PAUSE
from theophilus.ports.memory import Message, Parties
from theophilus.ports.provider import (
    CallFailed,
    Reply,
    TimedOut,
    Unavailable,
)
from theophilus.recording import Recorder
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.first_words import FIRST_WORDS, first_words
from theophilus.use_cases.naming import naming

AT = datetime(2026, 12, 12, 18, 5, tzinfo=timezone(timedelta(hours=8)))
LARK_AND_ANA = Parties("Lark", "Ana Lima")
WORDS = ("Good evening, Ana Lima. I am Lark. I keep our conversation in my "
         "memory, and I can search it, work with files and look things up. "
         "How would you like me to be?")
FIRST = Reply(WORDS, 9120, 200000)
ANSWER = Reply("Calm and brief it is.", 9400, 200000)


class Script:
    """The Provider port, scripted: each submission takes the next step, a
    Reply, an exception, or a Gate. The first words' submission, with no
    tools, and a message's are told apart only by the order."""

    def __init__(self, *steps):
        self.steps = list(steps)
        self.submissions = []
        self._lock = threading.Lock()

    def submit(self, submission, on_text=None):
        with self._lock:
            self.submissions.append(submission)
            step = self.steps.pop(0)
        if isinstance(step, Gate):
            return step.run(on_text)
        if isinstance(step, Exception):
            raise step
        if on_text is not None:
            on_text(step.text)
        return step

    def background(self, prompt, schema):
        raise AssertionError("no memory prompt here")


class Gate:
    """A step that writes half of its reply, waits until it is opened, and
    then writes the rest, or raises error."""

    def __init__(self, reply=FIRST, error=None):
        self.reply = reply
        self.error = error
        self.opened = threading.Event()
        self.waiting = threading.Event()

    def run(self, on_text):
        half = len(self.reply.text) // 2
        if on_text is not None:
            on_text(self.reply.text[:half])
        self.waiting.set()
        assert self.opened.wait(10), "the gate was never opened"
        if self.error is not None:
            raise self.error
        if on_text is not None:
            on_text(self.reply.text[half:])
        return self.reply

    def open(self):
        self.opened.set()


class Names:
    def __init__(self, names=None):
        self.names = names

    def save(self, parties):
        self.names = parties


class Seconds:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class World:
    """An API server with First words, the Chat turn and Naming bound to
    the fakes, sharing one memory and one provider."""

    def __init__(self, *steps, names=LARK_AND_ANA, memory=None, log=None):
        self.memory = memory or FakeMemory()
        self.provider = Script(*steps)
        self.saved = Names(names)
        self.seconds = Seconds()
        counter = iter(range(1, 999))
        self.new_session = lambda: f"session-{next(counter)}"
        minutes = iter(range(999))
        self.clock = lambda: AT + timedelta(minutes=next(minutes))
        common = dict(memory=self.memory, provider=self.provider,
                      names=lambda: self.saved.names,
                      new_session=self.new_session, clock=self.clock)
        said = partial(first_words, **common)
        if log is not None:
            said = Recorder(log, clock=lambda: AT).first_words(said)
        self.server = ApiServer(
            chat=partial(chat_turn, **common),
            naming=partial(naming, memory=self.memory,
                           save_names=self.saved.save),
            names=lambda: self.saved.names, default_agent_name="Theo",
            open_session=self.memory.open_session,
            read_messages=self.memory.read_messages, port=0, keep_alive=0.2,
            **parts(first_words=said, seconds=self.seconds,
                    **({} if log is None else {"log": log})))
        self.server.start()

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

    def later(self, method, path, body=None):
        """The request on a thread of its own; gives what joins it and
        gives its answer."""
        answer = []
        thread = threading.Thread(target=lambda: answer.append(
            self.request(method, path, body)))
        thread.start()

        def joined():
            thread.join(20)
            return answer[0]
        return joined

    def names(self, agent="Lark", user="Ana Lima"):
        return self.request("PUT", "/api/names", {"agent": agent,
                                                  "user": user})

    def messages(self):
        return self.request("GET", "/api/messages")[1]

    def ended(self):
        return eventually(lambda: self.server.first.writing() is None, 10)


@pytest.fixture
def made():
    worlds = []

    def make(*steps, **given):
        world = World(*steps, **given)
        worlds.append(world)
        return world
    yield make
    for world in worlds:
        world.server.stop()


def recorded(world):
    """The messages the memory holds, in the order they were recorded."""
    return [(message.sender, message.text, message.conversation_id,
             message.job) for message in world.memory.messages]


# When the server starts it.


def test_confirming_the_names_starts_it_and_its_words_are_recorded(made):
    world = made(FIRST, names=None)
    assert world.names()[0] == 200
    assert world.ended()
    assert recorded(world) == [("agent", WORDS, FIRST_WORDS, FIRST_WORDS)]
    [submitted] = world.provider.submissions
    assert submitted.tools is False


def test_the_conversation_found_empty_starts_it(made):
    world = made(FIRST)
    read = world.messages()
    assert read["first_words"] is True
    assert world.ended()
    read = world.messages()
    assert read["first_words"] is False
    assert read["messages"] == [{
        "id": FIRST_WORDS, "sender": "agent", "text": WORDS,
        "time": "2026-12-12T18:06:00.000+08:00", "files": [], "ended": None}]
    assert (read["context_tokens"], read["context_window"]) == \
        (9120, 200000)


def test_with_no_names_confirmed_nothing_starts(made):
    world = made(FIRST, names=None)
    assert world.messages()["first_words"] is False
    assert world.provider.submissions == []


def test_with_a_message_in_the_memory_nothing_starts(made):
    memory = FakeMemory()
    memory.record_message(Message("s-1", AT, "user", "Good morning.", "m-1"))
    memory.begin_consolidation("s-1")
    world = made(FIRST, memory=memory, names=None)
    read = world.messages()
    assert (read["session"], read["messages"], read["first_words"]) == \
        (None, [], False)
    assert world.names(agent="Quill")[0] == 200
    assert world.provider.submissions == []


# Its stream.


def test_a_watcher_gets_what_was_written_then_each_piece_then_the_reply(
        made):
    gate = Gate()
    world = made(gate)
    assert world.messages()["first_words"] is True
    assert gate.waiting.wait(10)
    watching = world.later("GET", "/api/first-words")
    time.sleep(0.3)
    gate.open()
    status, stream = watching()
    assert status == 200
    *pieces, last = stream
    assert {event for event, _ in pieces} == {"text"}
    assert "".join(data["text"] for _, data in pieces) == WORDS
    assert pieces[0][1]["text"] == WORDS[:len(WORDS) // 2]
    assert last == ("reply", {"text": WORDS, "context_tokens": 9120,
                              "context_window": 200000})


def test_two_watchers_a_reload_and_a_second_phone_see_one_message(made):
    gate = Gate()
    world = made(gate)
    assert world.messages()["first_words"] is True
    assert gate.waiting.wait(10)
    first = world.later("GET", "/api/first-words")
    # The page loaded again, and a second phone opened.
    assert world.messages()["first_words"] is True
    second = world.later("GET", "/api/first-words")
    assert world.messages()["first_words"] is True
    time.sleep(0.3)
    gate.open()
    for watching in (first, second):
        _, stream = watching()
        assert stream[-1] == ("reply", {"text": WORDS, "context_tokens": 9120,
                                        "context_window": 200000})
        assert "".join(data["text"] for event, data in stream
                       if event == "text") == WORDS
    assert len(world.provider.submissions) == 1
    assert recorded(world) == [("agent", WORDS, FIRST_WORDS, FIRST_WORDS)]


def test_a_watcher_with_nothing_being_written_gets_none(made):
    world = made()
    assert world.request("GET", "/api/first-words") == (200, [("none", {})])


def test_a_name_confirmed_twice_starts_it_once(made):
    gate = Gate()
    world = made(gate, FIRST, names=None)
    assert world.names()[0] == 200
    assert gate.waiting.wait(10)
    # Confirmed again, the same names start nothing more, and other names
    # are refused, since confirmed names are for good.
    assert world.names()[0] == 200
    assert world.names(agent="Quill")[0] == 409
    gate.open()
    assert world.ended()
    assert world.names(agent="Wren")[0] == 409
    assert world.messages()["first_words"] is False
    assert len(world.provider.submissions) == 1
    assert [each[3] for each in recorded(world)] == [FIRST_WORDS]


def test_new_session_while_it_is_being_written_is_refused_as_busy(made):
    gate = Gate()
    world = made(gate)
    world.messages()
    assert gate.waiting.wait(10)
    status, refused = world.request("POST", "/api/new-session", {})
    gate.open()
    assert (status, refused["error"]) == (409, "busy")


# A message sent while it is being written.


def test_a_message_sent_while_it_is_written_waits_and_is_answered_after_it(
        made):
    gate = Gate()
    world = made(gate, ANSWER)
    world.messages()
    assert gate.waiting.wait(10)
    sending = world.later("POST", "/api/messages",
                          {"id": "m-1", "text": "Calm and brief, please."})
    time.sleep(0.5)
    assert world.memory.messages == []
    gate.open()
    status, stream = sending()
    assert status == 200
    assert stream[-1] == ("reply", {"text": ANSWER.text,
                                    "context_tokens": 9400,
                                    "context_window": 200000,
                                    "ended": None})
    assert recorded(world) == [
        ("agent", WORDS, FIRST_WORDS, FIRST_WORDS),
        ("user", "Calm and brief, please.", "m-1", None),
        ("agent", ANSWER.text, None, None)]
    words, message = world.provider.submissions
    assert message.session == words.session
    assert {each.session for each in world.memory.messages} == \
        {words.session}


def test_a_message_waiting_past_the_wait_ends_as_busy(made, monkeypatch):
    monkeypatch.setattr(module, "FIRST_WORDS_WAIT", 0.3)
    gate = Gate()
    world = made(gate, ANSWER)
    world.messages()
    assert gate.waiting.wait(10)
    status, stream = world.request("POST", "/api/messages",
                                   {"id": "m-1", "text": "Hello?"})
    gate.open()
    assert (status, stream) == (200, [("error", {"error": "busy",
                                                 "message": TOLD["busy"]})])
    assert world.ended()
    assert [each[0] for each in recorded(world)] == ["agent"]


@pytest.mark.parametrize("text, kind", [
    ("   ", "message_refused"), ("Good \ud800morning.", "invalid_character")],
    ids=["white space", "half a pair"])
def test_a_message_refused_for_its_form_after_waiting_is_an_event(made, text,
                                                                  kind):
    gate = Gate()
    world = made(gate)
    world.messages()
    assert gate.waiting.wait(10)
    sending = world.later("POST", "/api/messages", {"id": "m-1",
                                                    "text": text})
    time.sleep(0.5)
    gate.open()
    status, stream = sending()
    assert status == 200
    assert stream[-1][0] == "error"
    assert stream[-1][1]["error"] == kind


# When it fails.


@pytest.mark.parametrize("error, kind", [
    (Unavailable("not started", reason="not_started"),
     "provider_unavailable"),
    (CallFailed("failed", reason="failed"), "call_failed"),
    # The first words have no time limit of their own to tell of.
    (TimedOut("stopped", timed_out_after=600), "call_failed"),
    (RuntimeError("something else"), "failed"),
], ids=["unavailable", "call failed", "timed out", "anything else"])
def test_when_it_fails_the_watcher_is_told_and_nothing_is_recorded(
        made, error, kind):
    gate = Gate(error=error)
    world = made(gate)
    world.messages()
    assert gate.waiting.wait(10)
    watching = world.later("GET", "/api/first-words")
    time.sleep(0.3)
    gate.open()
    _, stream = watching()
    assert stream[-1] == ("error", {"error": kind,
                                    "message": TOLD_FIRST[kind]})
    assert world.memory.messages == []
    read = world.messages()
    assert (read["messages"], read["first_words"]) == ([], False)


def test_an_empty_reply_is_nothing_said(made):
    world = made(Reply("   "))
    world.messages()
    assert world.ended()
    assert world.memory.messages == []
    assert world.request("GET", "/api/first-words") == (200, [("none", {})])


def test_after_a_failure_none_starts_within_the_pause_and_one_after_it(made):
    world = made(Unavailable("not started"), FIRST)
    assert world.messages()["first_words"] is True
    assert world.ended()
    world.seconds.now += FIRST_WORDS_PAUSE - 1
    assert world.messages()["first_words"] is False
    assert world.names()[0] == 200
    assert len(world.provider.submissions) == 1
    world.seconds.now += 1
    assert world.messages()["first_words"] is True
    assert world.ended()
    assert [each[3] for each in recorded(world)] == [FIRST_WORDS]


def test_after_a_failure_the_users_first_message_is_taken_once_and_answered(
        made):
    world = made(Unavailable("not started"), ANSWER)
    world.messages()
    assert world.ended()
    status, stream = world.request("POST", "/api/messages",
                                   {"id": "m-1", "text": "Hello?"})
    assert stream[-1][0] == "reply"
    assert recorded(world) == [("user", "Hello?", "m-1", None),
                               ("agent", ANSWER.text, None, None)]
    # A message exists now: First words is never due again.
    world.seconds.now += FIRST_WORDS_PAUSE * 10
    assert world.messages()["first_words"] is False
    assert len(world.provider.submissions) == 2


def test_a_message_sent_while_it_fails_is_still_taken_and_answered(made):
    gate = Gate(error=CallFailed("failed"))
    world = made(gate, ANSWER)
    world.messages()
    assert gate.waiting.wait(10)
    sending = world.later("POST", "/api/messages",
                          {"id": "m-1", "text": "Hello?"})
    time.sleep(0.3)
    gate.open()
    status, stream = sending()
    assert stream[-1] == ("reply", {"text": ANSWER.text,
                                    "context_tokens": 9400,
                                    "context_window": 200000,
                                    "ended": None})
    assert recorded(world) == [("user", "Hello?", "m-1", None),
                               ("agent", ANSWER.text, None, None)]


# Exactly one first message, after a restart too.


def test_a_server_started_again_on_the_same_memory_says_nothing_again():
    memory = FakeMemory()
    first = World(FIRST, memory=memory)
    try:
        first.messages()
        assert first.ended()
    finally:
        first.server.stop()
    again = World(FIRST, memory=memory)
    try:
        assert again.messages()["first_words"] is False
        assert again.names()[0] == 200
        assert again.provider.submissions == []
    finally:
        again.server.stop()
    assert [message.job for message in memory.messages] == [FIRST_WORDS]


def test_its_run_and_its_watchers_are_logged(made):
    log = FakeLog()
    world = made(FIRST, log=log)
    world.messages()
    assert world.ended()
    assert world.request("GET", "/api/first-words") == (200, [("none", {})])
    ended = eventually(lambda: log.named("first_words", "ended"))
    assert [(entry.outcome, entry.fields["created"]) for entry in ended] == \
        [("ok", True)]
    watched = eventually(lambda: [
        entry for entry in log.named("api_server", "request")
        if entry.fields["route"] == "/api/first-words"])
    assert [entry.fields["kind"] for entry in watched] == ["none"]
    assert log.refused == []
