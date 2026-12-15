"""The API server's "New session" over real HTTP, on the loopback address
and a port the system picks, with Wrap-up and the Chat turn bound to the
fakes behind it: it wraps up the open session, through Wrap-up, behind the
same Host and Origin checks as every other route; with a message being
answered it is refused with 409, as a second message is; and the next
message starts a new session (docs/theophilus.md, 5.1 and 5.3)."""

import threading
from datetime import timedelta
from functools import partial

import pytest

from api_server_support import open_session_part, parts
from fakes import FakeLog, FakeMemory, FakeProvider
from log_support import requests_logged
from test_api_server import (
    AT,
    LARK_AND_ANA,
    REPLY,
    Held,
    Names,
    events,
    exchange,
)
from theophilus.adapters.inbound.api_server import TOLD_WRAPPING, ApiServer
from theophilus.ports.memory import Message
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.naming import naming
from theophilus.use_cases.wrap_up import wrap_up

NEW_SESSION = "/api/new-session"


class World:
    """An API server with the Chat turn, Naming and "New session" bound to
    the fakes, and one lock for the turn. "New session" is bound as the
    composition root binds it: the open session, if there is one, wrapped
    up through Wrap-up, and the Worker woken."""

    def __init__(self, provider=None, **server):
        self.memory = FakeMemory()
        self.memory.set_parties(LARK_AND_ANA)
        self.provider = provider or FakeProvider([REPLY] * 4)
        self.saved = Names(LARK_AND_ANA)
        self.turn = threading.Lock()
        self.woken = []
        self.sessions = iter(f"session-{number}" for number in range(1, 99))
        self.clock = iter(AT + timedelta(minutes=minute)
                          for minute in range(99))
        self.server = ApiServer(
            chat=partial(chat_turn, memory=self.memory,
                         provider=self.provider,
                         names=lambda: self.saved.names,
                         new_session=lambda: next(self.sessions),
                         clock=lambda: next(self.clock)),
            naming=partial(naming, memory=self.memory,
                           save_names=self.saved.save),
            names=lambda: self.saved.names, default_agent_name="Theo",
            open_session=self.memory.open_session,
            read_messages=self.memory.read_messages, port=0,
            **parts(new_session=self.new_session, turn=self.turn, **server))
        self.server.start()

    def new_session(self):
        session = self.memory.open_session()
        if session is None:
            return None
        wrap_up(session, memory=self.memory)
        self.woken.append(session)
        return session

    def request(self, method, path, body=None, headers=()):
        """Sends a request by hand, with the loopback Host unless one is
        given, and gives its status and its body."""
        given = list(headers)
        if not any(name == "Host" for name, _ in given):
            given.append(("Host", f"127.0.0.1:{self.server.address[1]}"))
        raw = None if body is None else body.encode()
        return exchange(self.server, method, path, given, raw)

    def press(self, **more):
        return self.request("POST", NEW_SESSION, "{}", **more)

    def send(self, text, conversation_id):
        status, data = self.request(
            "POST", "/api/messages",
            f'{{"id": "{conversation_id}", "text": "{text}"}}')
        return status, events(data) if status == 200 else data


@pytest.fixture
def world():
    made = World()
    yield made
    made.server.stop()


def test_it_wraps_up_the_open_session_and_answers_its_id(world):
    world.send("Book the train to Florence.", "m-1")
    assert world.press() == (200, {"wrapped_up": "session-1"})
    assert world.memory.wrap_ups == ["session-1"]
    assert world.woken == ["session-1"]
    status, data = world.request("GET", "/api/messages")
    assert (status, open_session_part(data)) == \
        (200, {"session": None, "messages": [], "context_tokens": None,
               "context_window": None})


def test_it_answers_once_the_session_is_closed_before_its_consolidation(
        world):
    world.send("Book the train to Florence.", "m-1")
    world.press()
    [task] = world.memory.tasks
    assert task.consolidation and task.state == "pending"
    with pytest.raises(Exception):
        world.memory.record_message(Message("session-1", AT, "user",
                                            "And a hotel."))


def test_with_no_open_session_nothing_is_wrapped_up(world):
    assert world.press() == (200, {"wrapped_up": None})
    assert world.memory.wrap_ups == [] and world.woken == []


def test_pressed_twice_the_second_finds_no_open_session(world):
    world.send("Book the train to Florence.", "m-1")
    world.press()
    assert world.press() == (200, {"wrapped_up": None})
    assert world.memory.wrap_ups == ["session-1"]


def test_the_next_message_starts_a_new_session_with_a_fresh_context(world):
    world.send("Book the train to Florence.", "m-1")
    world.press()
    status, sent = world.send("And a hotel near the Duomo.", "m-2")
    assert sent[-1][0] == "reply"
    first, second = world.provider.submissions
    assert (first.session, second.session) == ("session-1", "session-2")
    assert world.memory.contexts[-1] == "session-2"
    status, read = world.request("GET", "/api/messages")
    assert read["session"] == "session-2"
    assert [message["text"] for message in read["messages"]] == \
        [REPLY.text, "And a hotel near the Duomo."]


def test_pressed_while_a_reply_is_coming_it_is_refused_with_409():
    world = World(Held([REPLY, REPLY]))
    try:
        answered = []
        sending = threading.Thread(target=lambda: answered.append(
            world.send("Book the train to Florence.", "m-1")))
        sending.start()
        assert world.provider.entered.wait(10)
        status, data = world.press()
        assert (status, data["error"]) == (409, "busy")
        assert data["message"] == \
            "A reply is in progress. Use Update now after it finishes."
        assert world.memory.wrap_ups == []
        world.provider.released.set()
        sending.join(10)
        assert answered[0][1][-1][0] == "reply"
        # The reply was recorded in its message's session, not alone in a
        # new one.
        assert {message.session for message in world.memory.messages} == \
            {"session-1"}
        assert world.press() == (200, {"wrapped_up": "session-1"})
    finally:
        world.provider.released.set()
        world.server.stop()


def test_a_message_sent_while_it_wraps_up_is_refused_with_409():
    world = World()
    entered, release = threading.Event(), threading.Event()
    inner = world.new_session

    def held():
        entered.set()
        assert release.wait(10)
        return inner()

    world.server.new_session = held
    try:
        world.send("Book the train to Florence.", "m-1")
        pressing = threading.Thread(target=world.press)
        pressing.start()
        assert entered.wait(10)
        status, data = world.send("And a hotel.", "m-2")
        assert (status, data) == (409, {"error": "wrapping_up",
                                        "message": TOLD_WRAPPING})
        status, data = world.press()
        assert (status, data["error"]) == (409, "wrapping_up")
        release.set()
        pressing.join(10)
        assert not world.turn.locked()
        assert not world.server.renewing.is_set()
    finally:
        release.set()
        world.server.stop()


@pytest.mark.parametrize("body", ['{"session": "session-1"}', "[]", "null",
                                  '""'])
def test_a_body_other_than_an_empty_object_is_400(world, body):
    world.send("Book the train to Florence.", "m-1")
    status, data = world.request("POST", NEW_SESSION, body)
    assert (status, data["error"]) == (400, "bad_request")
    assert world.memory.wrap_ups == []


@pytest.mark.parametrize("method, path", [
    ("PUT", "/api/names"), ("POST", "/api/messages")])
def test_a_body_of_json_null_is_answered_with_400_on_every_write(
        world, method, path):
    status, data = world.request(method, path, "null")
    assert (status, data["error"]) == (400, "bad_request")


def test_a_body_that_is_not_json_is_400(world):
    status, data = world.request("POST", NEW_SESSION, "{")
    assert (status, data["error"]) == (400, "not_json")


def test_it_takes_post_alone(world):
    status, data = world.request("GET", NEW_SESSION)
    assert (status, data["error"]) == (405, "method_not_allowed")


def test_a_foreign_host_is_refused_and_nothing_is_wrapped_up(world):
    world.send("Book the train to Florence.", "m-1")
    status, data = world.press(headers=[("Host", "evil.example")])
    assert (status, data["error"]) == (421, "host_refused")
    assert world.memory.wrap_ups == []


def test_a_foreign_origin_is_refused_and_nothing_is_wrapped_up(world):
    world.send("Book the train to Florence.", "m-1")
    port = world.server.address[1]
    status, data = world.press(headers=[
        ("Host", f"127.0.0.1:{port}"), ("Origin", "https://evil.example")])
    assert (status, data["error"]) == (403, "origin_refused")
    assert world.memory.wrap_ups == []
    status, data = world.press(headers=[
        ("Host", f"localhost:{port}"), ("Origin", f"http://localhost:{port}")])
    assert (status, data) == (200, {"wrapped_up": "session-1"})


def test_a_memory_unavailable_is_503(world):
    world.memory.close()
    status, data = world.press()
    assert (status, data["error"]) == (503, "memory_unavailable")
    assert not world.turn.locked()


def test_the_route_is_logged_by_its_method_route_and_status(world):
    world.server.log = FakeLog()
    world.press()
    assert requests_logged(world.server.log) == ["POST /api/new-session 200"]


def test_the_turn_given_is_the_one_a_message_holds(world):
    world.turn.acquire()
    try:
        assert world.send("Book the train.", "m-1")[0] == 409
        assert world.press()[0] == 409
    finally:
        world.turn.release()


def test_while_another_holds_the_turn_to_wrap_up_the_refusal_says_so():
    wrapping = threading.Event()
    world = World(wrapping_up=wrapping.is_set)
    try:
        world.send("Book the train to Florence.", "m-1")
        world.turn.acquire()
        wrapping.set()
        assert world.send("And a hotel.", "m-2") == \
            (409, {"error": "wrapping_up", "message": TOLD_WRAPPING})
        assert world.press()[1]["error"] == "wrapping_up"
        wrapping.clear()
        assert world.send("And a hotel.", "m-2")[1]["error"] == "busy"
        assert world.press()[1]["error"] == "busy"
    finally:
        world.turn.release()
        world.server.stop()
