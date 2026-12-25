"""The API server over real HTTP, on the loopback address and a port the
system picks, with the Chat turn and Naming bound to the fakes behind it:
each route, each refusal, and the stream's events in order."""

import http.client
import json
import socket
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path

import pytest

from api_server_support import open_session_part, parts
from fakes import FakeLog, FakeMemory, FakeProvider
from log_support import requests_logged
from theophilus.adapters.inbound.api_server import (
    BODY_LIMIT,
    ROUTES,
    TOLD,
    ApiServer,
)
from theophilus.conversation import READ_LIMIT
from theophilus.http_guard import LOOPBACK
from theophilus.ports.memory import Message, Parties
from theophilus.ports.provider import (
    CallFailed,
    Reply,
    TimedOut,
    Unavailable,
)
from theophilus.quotes import WHAT_THEY_ARE, Quote, Quotes, Row
from theophilus.recording import Recorder
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.naming import naming

AT = datetime(2026, 12, 10, 9, 30, tzinfo=timezone(timedelta(hours=8)))
LARK_AND_ANA = Parties("Lark", "Ana Lima")
REPLY = Reply("The 08:12 from Pisa is booked.", 21588, 1000000)

# What an error says, in its own words, which the user is never shown: a
# path, a key and a traceback's first line.
SECRET = ("/home/theo/.claude/.credentials.json 0123456789abcdef"
          "0123456789abcdef Traceback (most recent call last)")


class Names:
    """The names as User settings keeps them: None until saved."""

    def __init__(self, names=None):
        self.names = names

    def save(self, parties):
        self.names = parties


class World:
    """An API server with the Chat turn and Naming bound to the fakes."""

    def __init__(self, replies=(), names=LARK_AND_ANA, memory=None,
                 chat=None, **server):
        self.memory = memory or FakeMemory()
        self.provider = replies if hasattr(replies, "submit") else \
            FakeProvider(list(replies))
        self.saved = Names(names)
        self.sessions = iter(f"session-{number}" for number in range(1, 99))
        self.clock = iter(AT + timedelta(minutes=minute)
                          for minute in range(99))
        self.chat = chat or partial(
            chat_turn, memory=self.memory, provider=self.provider,
            names=lambda: self.saved.names,
            new_session=lambda: next(self.sessions),
            clock=lambda: next(self.clock))
        self.server = ApiServer(
            chat=self.chat,
            naming=partial(naming, memory=self.memory,
                           save_names=self.saved.save),
            names=lambda: self.saved.names, default_agent_name="Theo",
            open_session=self.memory.open_session,
            read_messages=self.memory.read_messages, port=0,
            **parts(**server))
        self.server.start()

    def request(self, method, path, body=None, headers=None, raw=None):
        """Sends a request, and gives its status, its headers and its body
        as JSON, or as text when it is not JSON."""
        connection = http.client.HTTPConnection(*self.server.address,
                                                timeout=10)
        sent = raw if raw is not None else \
            None if body is None else json.dumps(body).encode()
        given = {"Content-Type": "application/json"} \
            if sent is not None else {}
        given.update(headers or {})
        connection.request(method, path, body=sent, headers=given)
        response = connection.getresponse()
        data = response.read()
        connection.close()
        try:
            data = json.loads(data)
        except ValueError:
            data = data.decode()
        return response.status, response.headers, data

    def send(self, text, conversation_id="m-1"):
        """Sends a message, and gives the status and its events."""
        status, headers, data = self.request(
            "POST", "/api/messages", {"id": conversation_id, "text": text})
        if status != 200:
            return status, data
        assert headers["Content-Type"] == "text/event-stream; charset=utf-8"
        return status, events(data)


def events(stream):
    """The server-sent events in stream, as (event, data) pairs, its
    comments left out."""
    found = []
    for block in stream.split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.split("\n")
                     if line and not line.startswith(":"))
        if lines:
            found.append((lines["event"], json.loads(lines["data"])))
    return found


def recorded_at(sender, minute):
    """What a stream says of a message of its turn once it is recorded, with
    the time the World's clock gave at its call of that number, from 0."""
    time = AT + timedelta(minutes=minute)
    return ("recorded", {"sender": sender,
                         "time": time.isoformat(timespec="milliseconds")})


# The stream of a World's first message says this once the message is
# recorded, and then this once its reply is.
RECORDED = recorded_at("user", 0)
REPLY_RECORDED = recorded_at("agent", 1)


@pytest.fixture
def world():
    made = World([REPLY, REPLY])
    yield made
    made.server.stop()


def stopped(world):
    world.server.stop()
    return world


def loopback(server):
    """The Host of a request to server by its loopback address."""
    return f"127.0.0.1:{server.address[1]}"


def raw_request(server, lines):
    """Sends a request written by hand, with its Host unless it names one,
    and gives the status and the body."""
    if not any(line.lower().startswith("host:") for line in lines):
        lines = [lines[0], f"Host: {loopback(server)}", *lines[1:]]
    with socket.create_connection(server.address, timeout=10) as connection:
        connection.sendall("\r\n".join(lines).encode() + b"\r\n\r\n")
        received = b""
        while chunk := connection.recv(65536):
            received += chunk
    head, _, body = received.partition(b"\r\n\r\n")
    return int(head.split()[1]), json.loads(body)


# The names.


def test_before_the_names_are_confirmed_the_default_label_is_given():
    world = World(names=None)
    try:
        assert world.request("GET", "/api/names")[::2] == (200, {
            "confirmed": False, "agent": "Theo", "user": None,
            "photo": None, "paced_bubbles": False})
    finally:
        world.server.stop()


def test_the_names_confirmed_are_saved_given_and_given_to_the_memory():
    world = World(names=None)
    try:
        status, _, data = world.request("PUT", "/api/names",
                                        {"agent": " Lark ",
                                         "user": "Ana Lima"})
        assert (status, data) == (200, {"confirmed": True, "agent": "Lark",
                                        "user": "Ana Lima", "photo": None,
                                        "paced_bubbles": False})
        assert world.saved.names == world.memory.parties == LARK_AND_ANA
        assert world.request("GET", "/api/names")[2] == data
    finally:
        world.server.stop()


def test_a_name_refused_says_why_and_nothing_is_saved():
    world = World(names=None)
    try:
        status, _, data = world.request("PUT", "/api/names",
                                        {"agent": "Lark", "user": "\t"})
        assert (status, data["error"]) == (400, "names_refused")
        assert "user" in data["message"]
        assert world.saved.names is None and world.memory.parties is None
    finally:
        world.server.stop()


def test_a_name_another_entity_holds_is_refused_with_409(world):
    # At the first start, since confirmed names are for good.
    world.saved.names = None
    world.memory.set_parties(LARK_AND_ANA)
    world.memory.entities.append("Orrin")
    status, _, data = world.request("PUT", "/api/names",
                                    {"agent": "Orrin", "user": "Ana Lima"})
    assert (status, data["error"]) == (409, "name_taken")
    assert world.saved.names is None


@pytest.mark.parametrize("method, path, body", [
    ("PUT", "/api/names", {"agent": "Lark", "user": "Ana Lima"}),
    ("GET", "/api/messages", None)], ids=["names", "messages"])
def test_a_memory_unavailable_is_refused_with_503(world, method, path, body):
    world.memory.close()
    status, _, data = world.request(method, path, body)
    assert (status, data) == (503, {"error": "memory_unavailable",
                                    "message": TOLD["memory_unavailable"]})


def test_anything_else_that_fails_is_500_and_says_nothing_of_it():
    def failing():
        raise OSError(SECRET)
    world = World()
    world.server.names = failing
    try:
        status, _, data = world.request("GET", "/api/names")
        assert (status, data["error"]) == (500, "failed")
        assert "/home" not in json.dumps(data)
    finally:
        world.server.stop()


# The open session's messages.


def test_with_no_message_there_is_no_open_session(world):
    status, _, data = world.request("GET", "/api/messages")
    assert (status, open_session_part(data)) == (200, {
        "session": None, "messages": [], "context_tokens": None,
        "context_window": None})


def test_with_no_open_session_no_message_is_read(world):
    def unread(limit, before=None):
        # The page of earlier messages is read; the open session's are not.
        if limit == READ_LIMIT:
            raise AssertionError("no message is read")
        return ()
    world.server.read_messages = unread
    status, _, data = world.request("GET", "/api/messages")
    assert (status, open_session_part(data)) == (200, {
        "session": None, "messages": [], "context_tokens": None,
        "context_window": None})


def test_the_open_sessions_messages_are_given_newest_first(world):
    world.send("Book the train to Florence.")
    status, _, data = world.request("GET", "/api/messages")
    assert (status, open_session_part(data)) == (200, {
        "session": "session-1", "messages": [
        {"id": None, "sender": "agent", "text": REPLY.text,
         "time": "2026-12-10T09:31:00.000+08:00", "files": [], "ended": None},
        {"id": "m-1", "sender": "user", "text": "Book the train to Florence.",
         "time": "2026-12-10T09:30:00.000+08:00", "files": [],
         "ended": None}],
        "context_tokens": 21588, "context_window": 1000000})


def test_only_the_open_sessions_messages_are_given(world):
    world.memory.record_message(Message("s-1", AT, "user", "Good morning."))
    world.memory.begin_consolidation("s-1")
    assert world.request("GET", "/api/messages")[2]["session"] is None
    world.memory.record_message(Message(
        "s-2", AT + timedelta(days=1), "user", "Hello again.", "m-9"))
    assert open_session_part(world.request("GET", "/api/messages")[2]) == {
        "session": "s-2", "messages": [
            {"id": "m-9", "sender": "user", "text": "Hello again.",
             "time": "2026-12-11T09:30:00.000+08:00", "files": [],
             "ended": None}],
        "context_tokens": None, "context_window": None}


# A message sent, and its reply streamed.


def test_a_reply_streams_as_text_events_then_one_reply_event(world):
    status, sent = world.send("Book the train to Florence.")
    assert status == 200
    first, *pieces, answered, last = sent
    assert (first, answered) == (RECORDED, REPLY_RECORDED)
    assert len(pieces) > 1 and {event for event, _ in pieces} == {"text"}
    assert "".join(data["text"] for _, data in pieces) == REPLY.text
    assert last == ("reply", {"text": REPLY.text, "context_tokens": 21588,
                              "context_window": 1000000, "ended": None})
    assert [message.sender for message in world.memory.messages] == \
        ["user", "agent"]


def test_a_reply_the_provider_left_uncounted_has_null_numbers():
    world = World([Reply("Done.")])
    try:
        assert world.send("Good morning.")[1] == [
            RECORDED, ("text", {"text": "Done."}), REPLY_RECORDED,
            ("reply", {"text": "Done.", "context_tokens": None,
                       "context_window": None, "ended": None})]
    finally:
        world.server.stop()


class StreamsThenFails(FakeProvider):
    def submit(self, submission, on_text=None):
        on_text("The 08:12 ")
        raise CallFailed(f"Claude Code's call failed: {SECRET}")


@pytest.mark.parametrize("arranged, before, kind", [
    (dict(names=None), [], "no_names"),
    (dict(replies=[Unavailable(f"Claude Code could not be started: "
                               f"{SECRET}")]), [RECORDED],
     "provider_unavailable"),
    (dict(replies=[CallFailed(f"Claude Code's call failed: {SECRET}")]),
     [RECORDED], "call_failed"),
    (dict(replies=[TimedOut(f"Claude Code was stopped: {SECRET}",
                            timed_out_after=600, exit_code=143)]),
     [RECORDED], "call_failed"),
    (dict(memory="closed"), [], "memory_unavailable"),
], ids=["no names", "provider unavailable", "call failed", "timed out",
        "memory unavailable"])
def test_a_turn_that_fails_ends_with_one_error_event_of_its_kind(
        arranged, before, kind):
    memory = FakeMemory()
    if arranged.pop("memory", None):
        memory.close()
    world = World(memory=memory, **arranged)
    try:
        status, sent = world.send("Good morning.")
        assert (status, sent) == (200, [*before, ("error", {
            "error": kind, "message": TOLD[kind]})])
        assert "/home" not in json.dumps(sent)
    finally:
        world.server.stop()


@pytest.mark.parametrize("kind", ["file_not_kept", "busy",
                                  "provider_unavailable", "already_sent"])
def test_the_drives_stub_says_of_an_error_what_the_server_does(kind):
    """The App's drives run against a stub of this server, which says of an
    error's kind what its fixtures hold."""
    fixtures = Path(__file__).parents[2] / "web/e2e/fixtures.json"
    told = json.loads(fixtures.read_text(encoding="utf-8"))["told"]
    assert told[kind] == TOLD[kind]


def test_pieces_streamed_before_a_failure_are_followed_by_the_error():
    world = World(StreamsThenFails())
    try:
        assert world.send("Good morning.")[1] == [
            RECORDED, ("text", {"text": "The 08:12 "}),
            ("error", {"error": "call_failed",
                       "message": TOLD["call_failed"]})]
    finally:
        world.server.stop()


def test_a_message_sent_twice_ends_with_already_sent(world):
    world.send("Good morning.", "m-1")
    assert world.send("Good morning.", "m-1")[1] == [("error", {
        "error": "already_sent", "message": TOLD["already_sent"]})]
    assert len(world.provider.submissions) == 1


def test_an_id_another_message_holds_ends_with_id_taken(world):
    world.send("Good morning.", "m-1")
    assert world.send("Book the train.", "m-1")[1] == [("error", {
        "error": "id_taken", "message": TOLD["id_taken"]})]


def test_any_other_failure_ends_with_failed_and_says_nothing_of_it():
    def chat(text, conversation_id, on_text, recorded, stop):
        raise RuntimeError(SECRET)
    log = FakeLog()
    world = World(chat=chat, log=log)
    try:
        assert world.send("Good morning.")[1] == [("error", {
            "error": "failed", "message": TOLD["failed"]})]
    finally:
        world.server.stop()
    [failed] = [entry for entry in log.entries if entry.name == "failed"]
    assert failed.fields["error"] == "RuntimeError"
    entries = repr(log.entries)
    assert "/home" not in entries and "0123456789abcdef" not in entries


@pytest.mark.parametrize("error, logged, code", [
    (Unavailable(f"Claude Code ended with exit code 127 before it started: "
                 f"{SECRET}"), "provider_unavailable", 127),
    (CallFailed(f"Claude Code's call failed: error_max_turns, exit code 1, "
                f"{SECRET}"), "call_failed", 1),
    (Unavailable(f"Claude Code could not be started: {SECRET}"),
     "provider_unavailable", None),
], ids=["unavailable", "call failed", "not started"])
def test_a_providers_failure_is_logged_by_its_kind_and_exit_code_alone(
        error, logged, code):
    log = FakeLog()
    # The provider behind its recording proxy, as the composition root
    # wires it: its entry keeps the exit code, and the API server's the
    # stream's kind.
    world = World(Recorder(log).proxy(FakeProvider([error]), "chat_turn",
                                      "provider"), log=log)
    try:
        world.send("Good morning.")
    finally:
        world.server.stop()
    assert requests_logged(log) == ["POST /api/messages 200"]
    assert log.named("api_server", "request")[0].fields["kind"] == logged
    [submitted] = log.named("chat_turn", "provider.submit")
    assert submitted.fields.get("exit_code") == code
    entries = repr(log.entries)
    assert "/home" not in entries and "Traceback" not in entries


@pytest.mark.parametrize("text, kind", [
    ("", "message_refused"), ("   \n", "message_refused"),
    ("Good \ud800morning.", "invalid_character")],
    ids=["empty", "white space", "half a pair"])
def test_a_message_the_chat_turn_refuses_is_400_and_nothing_is_recorded(
        world, text, kind):
    status, data = world.send(text)
    assert (status, data["error"]) == (400, kind)
    assert world.memory.messages == [] and world.provider.submissions == []


# One message at a time.


class Held(FakeProvider):
    """A provider whose reply waits until released."""

    def __init__(self, replies):
        super().__init__(replies)
        self.entered = threading.Event()
        self.released = threading.Event()

    def submit(self, submission, on_text=None):
        self.entered.set()
        assert self.released.wait(10)
        return super().submit(submission, on_text)


def test_a_message_sent_while_another_is_answered_is_refused_with_409():
    world = World(Held([REPLY, REPLY]))
    try:
        first = []
        sending = threading.Thread(
            target=lambda: first.append(world.send("Good morning.", "m-1")))
        sending.start()
        assert world.provider.entered.wait(10)
        status, data = world.send("Book the train.", "m-2")
        assert (status, data["error"]) == (409, "busy")
        world.provider.released.set()
        sending.join(10)
        assert first[0][1][-1][0] == "reply"
        assert world.send("Book the train.", "m-2")[1][-1][0] == "reply"
        assert len(world.provider.submissions) == 2
    finally:
        world.provider.released.set()
        world.server.stop()


def test_waiting_for_the_turn_waits_for_the_message_being_answered():
    world = World(Held([REPLY]))
    try:
        sending = threading.Thread(target=lambda: world.send("Good morning."))
        sending.start()
        assert world.provider.entered.wait(10)
        assert not world.server.wait_for_turn(0.1)
        world.provider.released.set()
        assert world.server.wait_for_turn(10)
        sending.join(10)
        status, data = world.send("Book the train.", "m-2")
        assert (status, data["error"]) == (409, "busy")
    finally:
        world.provider.released.set()
        world.server.stop()


class Watched(FakeProvider):
    """A provider that streams one piece, waits until released, streams
    the rest, and keeps whatever on_text raised."""

    def __init__(self):
        super().__init__()
        self.first = threading.Event()
        self.released = threading.Event()
        self.raised = []

    def submit(self, submission, on_text=None):
        self.submissions.append(submission)
        on_text("The 08:12 ")
        self.first.set()
        assert self.released.wait(10)
        try:
            for piece in ["from Pisa ", "is booked."] * 50:
                on_text(piece)
        except BaseException as error:
            self.raised.append(error)
            raise
        return Reply("The 08:12 " + "from Pisa is booked." * 50)


def test_a_caller_that_goes_away_stops_nothing_and_the_reply_is_recorded():
    world = World(Watched())
    try:
        connection = socket.create_connection(world.server.address,
                                              timeout=10)
        body = json.dumps({"id": "m-1", "text": "Good morning."}).encode()
        connection.sendall(
            b"POST /api/messages HTTP/1.0\r\nHost: "
            + loopback(world.server).encode()
            + b"\r\nContent-Type: application/json"
            b"\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n"
            + body)
        assert world.provider.first.wait(10)
        assert connection.recv(65536).startswith(b"HTTP/1.0 200")
        connection.close()
        world.provider.released.set()
        assert world.server.wait_for_turn(10)
        assert world.provider.raised == []
        assert [message.sender for message in world.memory.messages] == \
            ["user", "agent"]
    finally:
        world.provider.released.set()
        world.server.stop()


# Refusals.


@pytest.mark.parametrize("raw", [b"{not json", b"\xff\xfe", b"NaN", b""],
                         ids=["not json", "not utf-8", "a constant",
                              "empty"])
def test_a_body_that_is_not_json_is_400(world, raw):
    status, _, data = world.request("POST", "/api/messages", raw=raw)
    assert (status, data["error"]) == (400, "not_json")


FILE_ID = "0123456789abcdef"


@pytest.mark.parametrize("path, body", [
    ("/api/messages", ["Good morning."]),
    ("/api/messages", {"text": "Good morning."}),
    ("/api/messages", {"id": "m-1", "text": "Good morning.", "x": 1}),
    ("/api/messages", {"id": 1, "text": "Good morning."}),
    ("/api/messages", {"id": "m-1", "text": "", "files": []}),
    ("/api/messages", {"id": "m-1", "text": "",
                       "files": [f"{FILE_ID[:-2]}{n:02d}" for n in
                                 range(11)]}),
    ("/api/messages", {"id": "m-1", "text": "", "files": [FILE_ID, FILE_ID]}),
    ("/api/messages", {"id": "m-1", "text": "", "files": [FILE_ID, 7]}),
    ("/api/messages", {"id": "m-1", "text": "", "files": [None]}),
    ("/api/messages", {"id": "m-1", "text": "", "files": FILE_ID}),
    ("/api/messages", {"id": "m-1", "text": "", "files": {FILE_ID: 1}}),
    ("/api/messages", {"id": "m-1", "files": [FILE_ID]}),
    ("/api/messages", {"id": "m-1", "text": None, "files": [FILE_ID]}),
    ("/api/messages", {"id": "m-1", "text": "", "files": [FILE_ID],
                       "x": 1}),
    ("/api/names", {"agent": "Lark"}),
    ("/api/names", {"agent": "Lark", "user": None}),
], ids=["a list", "no id", "a key more", "an id not a string",
        "files empty", "eleven files", "a file twice", "a file not a string",
        "a file null", "files a string", "files an object",
        "files with no text", "files with a text not a string",
        "files and a key more", "no user", "a name not a string"])
def test_a_body_not_of_the_shape_asked_for_is_400(world, path, body):
    method = "POST" if path == "/api/messages" else "PUT"
    status, _, data = world.request(method, path, body)
    assert (status, data["error"]) == (400, "bad_request")
    assert world.memory.messages == [] and world.saved.names == LARK_AND_ANA


# What a message quotes.

SENT = {"id": "m-1", "text": "> Which night?\nTuesday."}
# Of a panel whose things have a revision, and of one whose things have
# none.
ASKED = {"panel": "asked", "number": 4, "revision": 1}
SHELVED = {"panel": "shelf", "number": 12}


@pytest.fixture
def quoting():
    """A server whose table has a row for each of the two panels, and in
    heard what each is told."""
    heard = []

    def hears(panel):
        return lambda quoted, message, at: heard.append((panel, quoted)) or {
            number: True for number in quoted}

    quotes = Quotes({"asked": Row(hears("asked"), True),
                     "shelf": Row(hears("shelf"), False)},
                    {"asked": "Asked", "shelf": "Shelf"})
    made = World([REPLY, REPLY], read_quotes=quotes.read)
    made.server.chat = partial(made.chat, hear=quotes.hear)
    made.heard = heard
    yield made
    made.server.stop()


@pytest.mark.parametrize("quotes", [
    [], None, {}, "asked", ASKED, [None], ["asked"], [[]], [{}],
    [{"number": 4, "revision": 1}], [{"panel": "asked", "revision": 1}],
    [{**ASKED, "panel": None}], [{**ASKED, "panel": 4}],
    [{**ASKED, "text": "Which night?"}], [ASKED, ASKED],
    [ASKED, {**ASKED, "revision": 2}], [SHELVED, SHELVED],
    [{**SHELVED, "number": number} for number in range(1, 12)],
    # One missing where the panel's things have one.
    [{"panel": "asked", "number": 4}], [SHELVED, {"panel": "asked",
                                                  "number": 4}],
    # Each number, and each revision that is given, of a panel of any kind.
    *([{**quote, member: value}]
      for quote in (ASKED, SHELVED, {**SHELVED, "panel": "nobody"})
      for member in ("number", "revision")
      for value in (0, -1, 1.5, "1", True, None))], ids=repr)
def test_quotes_not_of_the_shape_asked_for_are_400_and_nothing_is_done(
        quoting, quotes):
    status, _, data = quoting.request("POST", "/api/messages",
                                      {**SENT, "quotes": quotes})
    assert (status, data) == (400, {"error": "bad_request",
                                    "message": WHAT_THEY_ARE})
    assert quoting.memory.messages == quoting.heard == []
    assert quoting.provider.submissions == []


@pytest.mark.parametrize("quotes, heard", [
    ([ASKED], [("asked", {4: 1})]), ([SHELVED], [("shelf", {12: None})]),
    ([{**SHELVED, "revision": 7}], [("shelf", {12: None})]),
    ([{"panel": "nobody", "number": 4}], []),
    ([{**SHELVED, "number": number} for number in range(1, 11)],
     [("shelf", {number: None for number in range(1, 11)})])],
    ids=["with a revision", "with none", "with one that is not read",
         "of a panel nobody hears for", "ten"])
def test_a_message_that_quotes_is_answered_as_any_other(quoting, quotes,
                                                        heard):
    bare = {**SENT, "id": "m-0"}
    streams = [events(quoting.request("POST", "/api/messages", body)[2])
               for body in (bare, {**SENT, "quotes": quotes})]
    # All but the time of each message is the same.
    said = [[(name, {**data, "time": None}) for name, data in stream]
            for stream in streams]
    assert said[0] == said[1]
    assert [[each for each in stream if each[0] == "recorded"]
            for stream in streams] == [
        [RECORDED, REPLY_RECORDED],
        [recorded_at("user", 2), recorded_at("agent", 3)]]
    assert streams[1][0] == recorded_at("user", 2)
    assert quoting.heard == heard
    # The text is the record, and holds no more than what was sent.
    assert [message.text for message in quoting.memory.messages
            if message.sender == "user"] == [SENT["text"]] * 2


def test_the_quotes_may_come_with_files_and_the_other_refusals_stand(quoting):
    for body, kind in (
            ({**SENT, "files": [FILE_ID]}, "unknown_file"),
            ({**SENT, "files": []}, "bad_request"),
            ({**SENT, "text": " \n"}, "message_refused"),
            ({**SENT, "text": "Good \ud800"}, "invalid_character"),
            ({**SENT, "x": 1}, "bad_request"), ({"id": "m-1"}, "bad_request")):
        for quotes in ({}, {"quotes": [ASKED]}):
            status, _, data = quoting.request("POST", "/api/messages",
                                              {**body, **quotes})
            assert (status, data["error"]) == (400, kind)
    assert quoting.memory.messages == quoting.heard == []


def test_a_chat_turn_is_given_quotes_only_for_a_message_that_has_any():
    calls = []

    def chat(*given, **named):
        calls.append((given, set(named), named.get("quotes")))
        return REPLY
    world = World(chat=chat)
    try:
        world.send("Good morning.")
        assert world.request("POST", "/api/messages", {
            **SENT, "quotes": [SHELVED]})[0] == 200
    finally:
        world.server.stop()
    # A server given no table holds quotes to their form all the same.
    assert calls == [
        (("Good morning.", "m-1"), {"on_text", "recorded", "stop"}, None),
        ((SENT["text"], "m-1"), {"on_text", "recorded", "stop", "quotes"},
         (Quote("shelf", 12),))]


@pytest.mark.parametrize("files", [[FILE_ID], [f"{FILE_ID[:-2]}{n:02d}"
                                               for n in range(10)]],
                         ids=["one file", "ten files"])
def test_a_body_with_one_to_ten_files_is_of_the_shape_asked_for(world,
                                                                files):
    # Past the shape, the memory decides: it holds no such file.
    status, _, data = world.request("POST", "/api/messages",
                                    {"id": "m-1", "text": "", "files": files})
    assert (status, data["error"]) == (400, "unknown_file")


def test_a_body_too_large_is_413_and_is_not_read(world):
    status, data = raw_request(world.server, [
        "POST /api/messages HTTP/1.0", "Content-Type: application/json",
        f"Content-Length: {BODY_LIMIT + 1}"])
    assert (status, data["error"]) == (413, "too_large")


def test_a_body_of_the_limit_is_taken(world):
    body = json.dumps({"id": "m-1", "text": ""}).encode()
    padded = body.replace(b'""', b'"' + b"a" * (BODY_LIMIT - len(body))
                          + b'"')
    assert len(padded) == BODY_LIMIT
    status, _, data = world.request("POST", "/api/messages", raw=padded)
    assert status == 200 and events(data)[-1][0] == "reply"


def test_a_body_with_no_length_is_411(world):
    status, data = raw_request(world.server, [
        "POST /api/messages HTTP/1.0", "Content-Type: application/json"])
    assert (status, data["error"]) == (411, "length_required")


def test_a_length_that_is_not_a_number_is_400(world):
    status, data = raw_request(world.server, [
        "POST /api/messages HTTP/1.0", "Content-Type: application/json",
        "Content-Length: 1e3"])
    assert (status, data["error"]) == (400, "bad_request")


@pytest.mark.parametrize("kind", ["text/plain", None,
                                  "application/x-www-form-urlencoded"],
                         ids=["text", "none", "a form"])
def test_a_body_not_sent_as_json_is_415(world, kind):
    headers = {"Content-Type": kind} if kind else {}
    connection = http.client.HTTPConnection(*world.server.address,
                                            timeout=10)
    connection.request("POST", "/api/messages",
                       body=json.dumps({"id": "m-1", "text": "Hello."}),
                       headers=headers)
    response = connection.getresponse()
    assert (response.status, json.loads(response.read())["error"]) == \
        (415, "unsupported_media_type")
    assert world.memory.messages == []


def test_json_with_a_charset_is_taken(world):
    status, _, _ = world.request(
        "POST", "/api/messages", {"id": "m-1", "text": "Good morning."},
        {"Content-Type": "application/json; charset=utf-8"})
    assert status == 200


@pytest.mark.parametrize("path", ["/", "/api", "/api/names/x", "/messages"])
def test_a_route_that_does_not_exist_is_404(world, path):
    status, _, data = world.request("GET", path)
    assert (status, data["error"]) == (404, "not_found")


@pytest.mark.parametrize("method", ["GET", "POST", "PUT", "DELETE"])
def test_no_route_gives_the_memorys_profile_of_the_agent(world, method):
    assert "/api/agent-profile" not in ROUTES
    status, _, data = world.request(method, "/api/agent-profile")
    assert (status, data) == world.request(method, "/api/no-such-route")[::2]
    assert (status, data["error"]) == (404, "not_found")


@pytest.mark.parametrize("method, path, allowed", [
    ("POST", "/api/names", "GET, PUT"),
    ("DELETE", "/api/names", "GET, PUT"),
    ("PUT", "/api/messages", "GET, POST"),
    ("PATCH", "/api/messages", "GET, POST"),
    ("OPTIONS", "/api/messages", "GET, POST"),
])
def test_a_method_a_route_does_not_take_is_405(world, method, path, allowed):
    status, headers, data = world.request(method, path)
    assert (status, data["error"], headers["Allow"]) == \
        (405, "method_not_allowed", allowed)


def test_head_is_a_method_no_route_takes_and_gets_no_body(world):
    with socket.create_connection(world.server.address,
                                  timeout=10) as connection:
        connection.sendall(b"HEAD /api/names HTTP/1.0\r\nHost: "
                           + loopback(world.server).encode()
                           + b"\r\n\r\n")
        received = b""
        while chunk := connection.recv(65536):
            received += chunk
    head, _, body = received.partition(b"\r\n\r\n")
    assert head.startswith(b"HTTP/1.0 405 ")
    assert b"\r\nAllow: GET, PUT" in head and body == b""


def test_a_method_http_does_not_know_is_501(world):
    status, _, _ = world.request("BREW", "/api/names")
    assert status == 501


def test_a_query_is_no_part_of_the_route(world):
    assert world.request("GET", "/api/names?x=1")[0] == 200


# Where it listens.


def test_it_listens_on_the_loopback_address_unless_given_another(world):
    assert LOOPBACK == "127.0.0.1"
    assert world.server.address[0] == "127.0.0.1"
    assert world.server.address[1] > 0


def test_once_stopped_it_takes_no_request(world):
    address = world.server.address
    world.server.stop()
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(address, timeout=5)


# Who may speak to it.


def exchange(server, method, path, headers, body=None):
    """Sends a request with exactly the headers given, Host included or
    not, and gives its status and its body as JSON or text."""
    lines = [f"{method} {path} HTTP/1.0"] + \
        [f"{name}: {value}" for name, value in headers]
    if body is not None:
        lines += ["Content-Type: application/json",
                  f"Content-Length: {len(body)}"]
    with socket.create_connection(server.address, timeout=10) as connection:
        connection.sendall("\r\n".join(lines).encode() + b"\r\n\r\n"
                           + (body or b""))
        received = b""
        while chunk := connection.recv(65536):
            received += chunk
    head, _, rest = received.partition(b"\r\n\r\n")
    try:
        return int(head.split()[1]), json.loads(rest)
    except ValueError:
        return int(head.split()[1]), rest.decode()


@pytest.mark.parametrize("name", ["127.0.0.1", "localhost", "[::1]",
                                  "LocalHost"])
def test_each_loopback_name_with_the_servers_port_is_answered(world, name):
    port = world.server.address[1]
    assert exchange(world.server, "GET", "/api/names",
                    [("Host", f"{name}:{port}")])[0] == 200


def test_a_name_given_to_the_server_is_answered_as_it_is_written():
    world = World(hosts=("Theo.tail1234.ts.net", "localhost:8642"))
    try:
        for host, status in [("theo.tail1234.ts.net", 200),
                             ("THEO.tail1234.ts.net", 200),
                             ("localhost:8642", 200),
                             ("theo.tail1234.ts.net:443", 421),
                             ("localhost:8643", 421)]:
            assert exchange(world.server, "GET", "/api/names",
                            [("Host", host)])[0] == status, host
    finally:
        world.server.stop()


@pytest.mark.parametrize("headers", [
    [("Host", "evil.example:{port}")], [("Host", "evil.example")],
    [("Host", "127.0.0.1:1")], [("Host", "localhost")], [],
    [("Host", "127.0.0.1:{port}"), ("Host", "evil.example:{port}")]],
    ids=["a foreign name", "a foreign name with no port",
         "a loopback name on another port", "a loopback name with no port",
         "no host", "two hosts"])
def test_a_host_missing_or_not_on_the_list_is_refused_and_nothing_is_done(
        world, headers):
    port = world.server.address[1]
    given = [(name, value.format(port=port)) for name, value in headers]
    world.saved.names = None
    body = json.dumps({"agent": "Lark", "user": "Ana Lima"}).encode()
    status, data = exchange(world.server, "PUT", "/api/names", given, body)
    assert (status, data["error"]) == (421, "host_refused")
    message = json.dumps({"id": "m-1", "text": "Good morning."}).encode()
    status, data = exchange(world.server, "POST", "/api/messages", given,
                            message)
    assert (status, data["error"]) == (421, "host_refused")
    assert world.saved.names is None and world.memory.parties is None
    assert world.memory.messages == [] and world.provider.submissions == []


@pytest.mark.parametrize("method, path", [
    ("GET", "/no/such/route"), ("BREW", "/api/names"),
    ("DELETE", "/api/names"), ("GET", "/api/messages")])
def test_the_host_is_checked_before_anything_else(world, method, path):
    status, data = exchange(world.server, method, path,
                            [("Host", "evil.example")])
    assert (status, data["error"]) == (421, "host_refused")


@pytest.mark.parametrize("origin", [
    "http://evil.example", "http://evil.example:{port}", "null",
    "http://127.0.0.1:1", "file://", "http://127.0.0.1:{port}/x",
    "ftp://127.0.0.1:{port}"])
@pytest.mark.parametrize("path, body", [
    ("/api/names", {"agent": "Lark", "user": "Ana Lima"}),
    ("/api/messages", {"id": "m-1", "text": "Good morning."})],
    ids=["names", "messages"])
def test_a_write_from_a_foreign_origin_is_refused_and_nothing_is_done(
        world, origin, path, body):
    port = world.server.address[1]
    world.saved.names = None if path == "/api/names" else LARK_AND_ANA
    method = "PUT" if path == "/api/names" else "POST"
    status, data = exchange(
        world.server, method, path,
        [("Host", loopback(world.server)),
         ("Origin", origin.format(port=port))], json.dumps(body).encode())
    assert (status, data["error"]) == (403, "origin_refused")
    assert world.memory.messages == [] and world.provider.submissions == []
    assert world.saved.names == (None if path == "/api/names"
                                 else LARK_AND_ANA)


@pytest.mark.parametrize("name", ["127.0.0.1", "localhost"])
def test_a_write_from_an_origin_on_the_list_is_taken(world, name):
    port = world.server.address[1]
    status, data = exchange(
        world.server, "PUT", "/api/names",
        [("Host", f"{name}:{port}"), ("Origin", f"http://{name}:{port}")],
        json.dumps({"agent": "Lark", "user": "Ana Lima"}).encode())
    assert status == 200 and data["confirmed"]


def test_a_read_from_any_origin_is_answered(world):
    assert exchange(world.server, "GET", "/api/names",
                    [("Host", loopback(world.server)),
                     ("Origin", "http://evil.example")])[0] == 200


# The stream, piece by piece.


class Paced(FakeProvider):
    """A provider that streams one piece, waits until released, then
    streams the next."""

    def __init__(self, wait=10):
        super().__init__()
        self.wait = wait
        self.released = threading.Event()

    def submit(self, submission, on_text=None):
        self.submissions.append(submission)
        on_text("The 08:12 ")
        self.released.wait(self.wait)
        on_text("is booked.")
        return Reply("The 08:12 is booked.", 21588, 1000000)


def open_stream(world, conversation_id="m-1", text="Good morning."):
    """Sends a message by hand, and gives the open connection."""
    body = json.dumps({"id": conversation_id, "text": text}).encode()
    connection = socket.create_connection(world.server.address, timeout=10)
    connection.sendall(
        b"POST /api/messages HTTP/1.0\r\nHost: "
        + loopback(world.server).encode()
        + b"\r\nContent-Type: application/json\r\nContent-Length: "
        + str(len(body)).encode() + b"\r\n\r\n" + body)
    return connection


def read_until(connection, wanted, seconds=5):
    """What the connection gives until wanted is in it, or until seconds
    pass."""
    received = b""
    connection.settimeout(0.1)
    end = time.monotonic() + seconds
    while wanted not in received and time.monotonic() < end:
        try:
            chunk = connection.recv(65536)
        except TimeoutError:
            continue
        if not chunk:
            break
        received += chunk
    connection.settimeout(10)
    return received


def test_each_piece_reaches_the_caller_as_it_comes():
    world = World(Paced())
    try:
        connection = open_stream(world)
        early = read_until(connection, b'{"text": "The 08:12 "}')
        assert b'{"text": "The 08:12 "}' in early
        assert b"is booked." not in early
        world.provider.released.set()
        rest = early + read_until(connection, b"event: reply")
        connection.close()
        assert events(rest.partition(b"\r\n\r\n")[2].decode())[-1] == (
            "reply", {"text": "The 08:12 is booked.", "context_tokens": 21588,
                      "context_window": 1000000, "ended": None})
    finally:
        world.provider.released.set()
        world.server.stop()


class Thinking(FakeProvider):
    """A provider that says nothing until released, then its whole reply."""

    def __init__(self):
        super().__init__()
        self.released = threading.Event()

    def submit(self, submission, on_text=None):
        self.submissions.append(submission)
        self.released.wait(10)
        on_text(REPLY.text)
        return REPLY


def test_the_stream_says_that_the_message_is_recorded_before_any_word():
    world = World(Thinking())
    try:
        connection = open_stream(world)
        opened = read_until(connection, b"}\n\n")
        head, _, body = opened.partition(b"\r\n\r\n")
        assert head.startswith(b"HTTP/1.0 200 ")
        assert b"Content-Type: text/event-stream; charset=utf-8" in head
        # Asks a buffering proxy (nginx's header) to pass each event on at
        # once.
        assert b"X-Accel-Buffering: no" in head
        # Nothing of the reply yet, and the memory holds her message.
        assert events(body.decode()) == [RECORDED]
        assert [(message.sender, message.text)
                for message in world.memory.messages] == [
            ("user", "Good morning.")]
        world.provider.released.set()
        rest = read_until(connection, b"event: reply")
        connection.close()
        assert [event for event, _ in events(rest.decode())] == [
            "text", "recorded", "reply"]
    finally:
        world.provider.released.set()
        world.server.stop()


class SlowToRecord(FakeMemory):
    """A memory that takes a while to record a message."""

    def record_message(self, message):
        time.sleep(0.5)
        return super().record_message(message)


def test_a_keep_alive_before_the_message_is_recorded_says_nothing_of_it():
    world = World([REPLY], memory=SlowToRecord(), keep_alive=0.1)
    try:
        connection = open_stream(world)
        early = read_until(connection, b": keep-alive\n\n")
        assert early.partition(b"\r\n\r\n")[2] == b": keep-alive\n\n"
        assert world.memory.messages == []
        rest = early + read_until(connection, b"event: reply")
        connection.close()
        found = events(rest.partition(b"\r\n\r\n")[2].decode())
        assert found[0] == RECORDED
        assert [each for each in found if each[0] == "recorded"] == [
            RECORDED, REPLY_RECORDED]
    finally:
        world.server.stop()


def test_a_message_that_is_not_recorded_is_never_said_to_be(world):
    # One refused for its form is answered with its status, as before; one
    # sent before and answered has its error as the stream's first words.
    assert world.request("POST", "/api/messages",
                         {"id": "m-1", "text": " \n"})[0] == 400
    assert world.send("Good morning.")[0] == 200
    again = world.request("POST", "/api/messages",
                          {"id": "m-1", "text": "Good morning."})
    assert again[0] == 200 and again[2].startswith("event: error")


def test_while_the_run_says_nothing_the_stream_carries_a_comment():
    world = World(Paced(wait=0.5), keep_alive=0.1)
    try:
        status, headers, data = world.request(
            "POST", "/api/messages", {"id": "m-1", "text": "Good morning."})
        assert status == 200
        between = data.split("event: text")[1]
        assert between.count(": keep-alive\n\n") >= 2
        assert [event for event, _ in events(data)] == \
            ["recorded", "text", "text", "recorded", "reply"]
    finally:
        world.server.stop()


class Steady(FakeProvider):
    """A provider that streams a piece every tenth of a second, for a
    second."""

    def submit(self, submission, on_text=None):
        self.submissions.append(submission)
        for _ in range(10):
            on_text("word ")
            time.sleep(0.1)
        return Reply("word " * 10)


def test_no_comment_comes_while_pieces_keep_coming():
    world = World(Steady(), keep_alive=0.3)
    try:
        status, headers, data = world.request(
            "POST", "/api/messages", {"id": "m-1", "text": "Good morning."})
        assert status == 200 and ": keep-alive" not in data
    finally:
        world.server.stop()


class RaisingOnText(FakeProvider):
    """A provider whose on_text raises, as the adapter raises it again."""

    def submit(self, submission, on_text=None):
        self.submissions.append(submission)
        on_text("The 08:12 ")
        on_text(object())
        return REPLY


def test_an_exception_on_text_raises_ends_with_failed():
    log = FakeLog()
    world = World(RaisingOnText(), log=log)
    try:
        assert world.send("Good morning.")[1] == [
            RECORDED, ("text", {"text": "The 08:12 "}),
            ("error", {"error": "failed", "message": TOLD["failed"]})]
        assert [message.sender for message in world.memory.messages] == \
            ["user"]
    finally:
        world.server.stop()
    assert [entry.fields["error"] for entry in log.entries
            if entry.name == "failed"] == ["TypeError"]


# Unfinished requests, and the limits.


def test_a_request_whose_head_never_ends_is_let_go():
    world = World(socket_timeout=0.3)
    try:
        with socket.create_connection(world.server.address,
                                      timeout=5) as connection:
            connection.sendall(b"GET /api/names HTTP/1.0\r\n")
            began = time.monotonic()
            assert connection.recv(65536) == b""
            assert time.monotonic() - began < 3
        assert world.request("GET", "/api/names")[0] == 200
    finally:
        world.server.stop()


def test_a_body_that_never_ends_is_let_go_with_408():
    world = World(socket_timeout=0.3)
    try:
        with socket.create_connection(world.server.address,
                                      timeout=5) as connection:
            connection.sendall(
                b"POST /api/messages HTTP/1.0\r\nHost: "
                + loopback(world.server).encode()
                + b"\r\nContent-Type: application/json\r\n"
                  b"Content-Length: 50\r\n\r\n{\"id\": ")
            began = time.monotonic()
            received = b""
            while chunk := connection.recv(65536):
                received += chunk
            assert time.monotonic() - began < 3
        assert received.startswith(b"HTTP/1.0 408 ")
        assert world.memory.messages == []
        assert world.send("Good morning.")[0] == 200
    finally:
        world.server.stop()


def test_a_body_sent_with_a_transfer_encoding_is_411(world):
    body = json.dumps({"id": "m-1", "text": "Good morning."})
    status, data = raw_request(world.server, [
        "POST /api/messages HTTP/1.0", "Content-Type: application/json",
        f"Content-Length: {len(body)}", "Transfer-Encoding: chunked"])
    assert (status, data["error"]) == (411, "length_required")
    assert world.memory.messages == []


def test_the_newest_thousand_messages_are_read(world):
    asked = []
    world.memory.record_message(Message("s-1", AT, "user", "Good morning."))

    def read(limit):
        asked.append(limit)
        return world.memory.read_messages(limit)
    world.server.read_messages = read
    assert len(world.request("GET", "/api/messages")[2]["messages"]) == 1
    assert asked == [1000]


# A message sent again after the provider failed.


def test_a_message_sent_again_after_the_provider_failed_is_answered():
    world = World([Unavailable("the provider is not signed in"), REPLY])
    try:
        assert world.send("Good morning.", "m-1")[1] == [RECORDED, ("error", {
            "error": "provider_unavailable",
            "message": TOLD["provider_unavailable"]})]
        first, *_, answered, last = world.send("Good morning.", "m-1")[1]
        # The message has the time it was first recorded with.
        assert (first, answered) == (RECORDED, recorded_at("agent", 2))
        assert last == ("reply", {
            "text": REPLY.text, "context_tokens": 21588,
            "context_window": 1000000, "ended": None})
        assert [(message.sender, message.conversation_id)
                for message in world.memory.messages] == \
            [("user", "m-1"), ("agent", None)]
        assert len(world.provider.submissions) == 2
    finally:
        world.server.stop()


# What the log holds.


SECRETS = ("Zephyrine Quill", "Orrinwald", "the blue heron sleeps at noon")


def test_no_text_no_name_and_no_client_address_reaches_the_log():
    log = FakeLog()
    world = World([REPLY, CallFailed(f"Claude Code's call failed: exit code "
                                     f"1, {SECRETS[2]}")], names=None,
                  log=log)
    try:
        world.request("PUT", "/api/names", {"agent": SECRETS[1],
                                            "user": SECRETS[0]})
        world.request("PUT", "/api/names", {"agent": SECRETS[1] * 9,
                                            "user": SECRETS[0]})
        world.send(SECRETS[2], "m-1")
        world.send(SECRETS[2], "m-1")
        world.send(SECRETS[2] + "!", "m-1")
        world.send(SECRETS[2] + "?", "m-2")
        world.request("GET", "/api/messages?q=" + SECRETS[1])
        world.request("GET", "/" + SECRETS[1])
        world.request("BREW", "/" + SECRETS[1])
        exchange(world.server, "GET", "/api/names", [("Host", SECRETS[1])])
    finally:
        world.server.stop()
    lines = requests_logged(log, 10)
    entries = repr(log.entries)
    for secret in SECRETS:
        assert secret not in entries
    assert "127.0.0.1" not in entries and "HTTP/1" not in entries
    assert lines[:2] == ["PUT /api/names 200", "PUT /api/names 400"]
    for line in ["GET /api/messages 200", "GET - 404", "- - 501",
                 "GET /api/names 421"]:
        assert line in lines, line
    assert sorted(entry.fields["kind"] for entry in log.entries
                  if entry.fields.get("route") == "/api/messages" and
                  entry.fields["method"] == "POST") == \
        sorted(["reply", "already_sent", "id_taken", "call_failed"])
