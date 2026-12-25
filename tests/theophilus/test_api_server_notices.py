"""The stream of notices, GET /api/notices, and what the API server
announces of its own (the module docstring of
src/theophilus/adapters/inbound/api_server.py).

Proved here for the server alone: the stream's check of the Host and the
Origin; the limit on open streams, past which the oldest is closed; that a
stream holds no lock a message's turn or a wrap-up needs, delays neither,
and never delays the stop; that every read the App makes again on a notice
says the number it holds, and a message's stream the number its turn
began after; and that each change the server makes itself is announced."""

import http.client
import json
import socket
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path

import pytest

from api_server_support import parts
from fakes import FakeLog, FakeMemory, FakeProvider
from test_api_server import events
from theophilus.adapters.inbound.api_server import (
    NOTICE_HEADER,
    NOTICE_POLL,
    ApiServer,
)
from theophilus.agent_photo import AgentPhoto
from theophilus.guardrails import Guardrails, Waiting
from theophilus.notices import NoticeBoard
from theophilus.ports.memory import Parties
from theophilus.ports.provider import Reply
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.naming import naming
from theophilus.use_cases.wrap_up import wrap_up
from theophilus.user_settings import UserSettings

AT = datetime(2026, 12, 12, 21, 0, tzinfo=timezone(timedelta(hours=8)))
NAMES = Parties(agent="Lark", user="Ana Lima")
BASH = {"command": "git add . && npm test", "description": "Stage, test"}
PHOTO = Path(__file__).parent / "photos" / "sips.jpg"


class Asking(FakeProvider):
    """A provider that, for a message that names the tests, asks
    Guardrails first, as Claude Code would, and waits for the answer; and
    that waits on hold before it replies, while hold is set."""

    def __init__(self, guardrails, replies):
        super().__init__(replies)
        self.guardrails = guardrails
        self.hold = threading.Event()
        self.held = threading.Event()

    def submit(self, submission, on_text=None):
        if "tests" in submission.text:
            asked = self.guardrails.request("Bash", BASH, "toolu_1")
            for _ in range(400):
                if asked.wait(0.025) is not None:
                    break
        if self.hold.is_set():
            self.held.set()
            while self.hold.is_set():
                time.sleep(0.01)
        return super().submit(submission, on_text)


class World:
    """An API server given a notice board, with the real Chat turn, Naming,
    Wrap-up and Guardrails over the fakes, each use case bound to the
    board as the composition root binds it."""

    def __init__(self, directory, replies=(), board=None, **server):
        self.board = board if board is not None else NoticeBoard(first=0)
        self.log = FakeLog()
        self.memory = FakeMemory()
        self.settings = UserSettings(directory)
        self.guardrails = Guardrails(
            self.settings, own_tools="mcp__theophilus__",
            unasked=("mcp__theophilus__search_memory",), turn_limit=600,
            clock=time.monotonic, now=lambda: AT)
        self.provider = Asking(self.guardrails, list(replies))
        self.sessions = iter(f"session-{n}" for n in range(1, 99))
        self.minutes = iter(range(999))
        self.names = None
        self.retried = []

        def chat(text, conversation_id, *, on_text, recorded, stop):
            with self.guardrails.turn():
                return chat_turn(
                    text, conversation_id, on_text=on_text,
                    memory=self.memory, provider=self.provider,
                    names=lambda: self.names,
                    new_session=lambda: next(self.sessions),
                    clock=lambda: AT + timedelta(minutes=next(self.minutes)),
                    notices=self.board)

        def save(parties):
            self.names = parties

        def new_session():
            session = self.memory.open_session()
            if session is None:
                return None
            wrap_up(session, memory=self.memory, notices=self.board)
            return session

        def retry(session):
            self.retried.append(session)
            return session == "failed-session"

        self.server = ApiServer(
            chat=chat,
            naming=partial(naming, memory=self.memory, save_names=save,
                           notices=self.board),
            names=lambda: self.names, default_agent_name="Theo",
            open_session=self.memory.open_session,
            read_messages=self.memory.read_messages,
            port=0,
            **parts(new_session=new_session, permissions=self.guardrails,
                    failed_consolidations=self.memory.failed_consolidations,
                    retry_consolidation=retry,
                    consolidation_state=self.memory.consolidation_state,
                    agent_photo=AgentPhoto(directory), log=self.log,
                    notices=self.board, **server))
        self.server.start()

    @property
    def host(self):
        return f"127.0.0.1:{self.server.address[1]}"

    def http(self, method, path, body=None, headers=None, raw=None):
        connection = http.client.HTTPConnection(*self.server.address,
                                                timeout=10)
        sent = raw if raw is not None else \
            None if body is None else json.dumps(body).encode()
        given = {"Content-Type": "application/json"} if body is not None \
            else {}
        given.update(headers or {})
        connection.request(method, path, body=sent, headers=given)
        response = connection.getresponse()
        data = response.read().decode()
        connection.close()
        if response.headers.get("Content-Type", "").startswith(
                "text/event-stream"):
            return response.status, response.headers, events(data)
        return response.status, response.headers, json.loads(data)

    def named(self):
        self.http("PUT", "/api/names", {"agent": "Lark", "user": "Ana Lima"})

    def stop(self):
        self.server.stop()


@pytest.fixture
def world(tmp_path):
    made = World(tmp_path, [Reply("Five days, then.", 900, 200000)] * 4)
    yield made
    made.stop()


class Listening:
    """One stream of notices, read as it comes, on a socket of its own;
    each one made is closed once its test is over."""

    made = []

    def __init__(self, world, host=None, headers=None, read_buffer=None):
        Listening.made.append(self)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if read_buffer is not None:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF,
                                 read_buffer)
        self.sock.settimeout(5)
        self.sock.connect(world.server.address)
        lines = ["GET /api/notices HTTP/1.1",
                 f"Host: {host or world.host}",
                 *[f"{name}: {value}" for name, value
                   in (headers or {}).items()], "", ""]
        self.sock.sendall("\r\n".join(lines).encode())
        self.buffer = b""
        self.comments = 0
        self.closed = False

    def head(self):
        """The status and the headers."""
        while b"\r\n\r\n" not in self.buffer:
            self._more()
        head, self.buffer = self.buffer.split(b"\r\n\r\n", 1)
        status, *lines = head.decode().split("\r\n")
        headers = {name.lower(): value for name, value in
                   (line.split(": ", 1) for line in lines)}
        return int(status.split()[1]), headers

    def events(self, count, timeout=5):
        """The next count events, each as (event, data)."""
        found = []
        ends = time.monotonic() + timeout
        while len(found) < count:
            while b"\n\n" not in self.buffer:
                if time.monotonic() > ends:
                    raise AssertionError(f"{found} and no more")
                self._more()
            block, self.buffer = self.buffer.split(b"\n\n", 1)
            lines = block.decode().split("\n")
            if all(line.startswith(":") for line in lines):
                self.comments += 1
                continue
            given = dict(line.split(": ", 1) for line in lines)
            found.append((given["event"], json.loads(given["data"])))
        return found

    def ends(self, timeout=5):
        """Whether the server ends the stream within timeout seconds."""
        ends = time.monotonic() + timeout
        while time.monotonic() < ends:
            try:
                if not self._more():
                    return True
            except socket.timeout:
                continue
            except OSError:
                return True
        return False

    def _more(self):
        chunk = self.sock.recv(65536)
        if not chunk:
            self.closed = True
            if not self.buffer.endswith(b"\n\n"):
                raise ConnectionError("the stream ended")
        self.buffer += chunk
        return bool(chunk)

    def close(self):
        self.sock.close()


@pytest.fixture(autouse=True)
def closed():
    yield
    while Listening.made:
        Listening.made.pop().close()


def kinds(listening, count):
    return [data["kind"] for _, data in listening.events(count)]


def until(condition, timeout=5):
    ends = time.monotonic() + timeout
    while time.monotonic() < ends:
        if condition():
            return True
        time.sleep(0.01)
    return False


# The stream.


def test_a_stream_opens_with_the_last_number_then_gives_each_notice(world):
    world.board.announce("names")
    listening = Listening(world)
    status, headers = listening.head()
    assert status == 200
    assert headers["content-type"] == "text/event-stream; charset=utf-8"
    assert headers["cache-control"] == "no-store"
    assert headers["x-accel-buffering"] == "no"
    assert headers["x-content-type-options"] == "nosniff"
    assert headers[NOTICE_HEADER.lower()] == "1"
    assert listening.events(1) == [("open", {"notice": 1})]
    world.board.announce("settings")
    world.board.announce("memory")
    assert listening.events(2) == [
        ("notice", {"notice": 2, "kind": "settings"}),
        ("notice", {"notice": 3, "kind": "memory"})]
    listening.close()


def test_a_quiet_stream_carries_a_comment_as_a_keep_alive(tmp_path):
    world = World(tmp_path, keep_alive=0.2)
    try:
        listening = Listening(world)
        listening.head()
        listening.events(1)
        time.sleep(0.7)
        world.board.announce("names")
        assert listening.events(1)[0][1]["kind"] == "names"
        assert listening.comments >= 2
        listening.close()
    finally:
        world.stop()


def test_a_host_not_on_the_list_is_refused_and_nothing_is_opened(world):
    listening = Listening(world, host="theophilus.attacker.example")
    assert listening.head()[0] == 421
    assert world.board.open() == 0


@pytest.mark.parametrize("origin, status", [
    ("https://attacker.example", 403), ("null", 403),
    ("http://127.0.0.1:1", 403)])
def test_an_origin_not_on_the_list_is_refused_as_a_write_is(world, origin,
                                                            status):
    listening = Listening(world, headers={"Origin": origin})
    assert listening.head()[0] == status
    assert listening.ends()
    assert json.loads(listening.buffer)["error"] == "origin_refused"
    assert world.board.open() == 0


def test_the_apps_own_origin_and_none_are_taken(world):
    own = Listening(world, headers={"Origin": f"http://{world.host}"})
    none = Listening(world)
    assert own.head()[0] == none.head()[0] == 200
    assert until(lambda: world.board.open() == 2)
    own.close()
    none.close()


def test_any_method_but_get_is_405(world):
    status, headers, data = world.http("POST", "/api/notices", {})
    assert (status, data["error"], headers["Allow"]) == \
        (405, "method_not_allowed", "GET")


# The limit, the caller's going, and the stop.


def test_past_the_limit_the_oldest_stream_is_closed(tmp_path):
    world = World(tmp_path, board=NoticeBoard(first=0, streams=3))
    try:
        streams = [Listening(world) for _ in range(3)]
        for each in streams:
            each.head()
            each.events(1)
        newest = Listening(world)
        newest.head()
        newest.events(1)
        assert streams[0].ends()
        world.board.announce("names")
        for each in [*streams[1:], newest]:
            assert each.events(1)[0][1]["kind"] == "names"
        assert world.board.open() == 3
        assert until(lambda: [entry.fields.get("kind") for entry in
                              world.log.named("api_server", "request")
                              if entry.fields.get("route") ==
                              "/api/notices"] == ["replaced"])
        for each in [*streams[1:], newest]:
            each.close()
    finally:
        world.stop()


def test_a_caller_that_goes_ends_its_stream_within_a_poll(world):
    listening = Listening(world)
    listening.head()
    listening.events(1)
    assert world.board.open() == 1
    listening.close()
    assert until(lambda: world.board.open() == 0, NOTICE_POLL + 2)
    assert until(lambda: [entry.fields for entry in
                          world.log.named("api_server", "request")
                          if entry.fields.get("route") == "/api/notices"]
                 == [{"method": "GET", "route": "/api/notices",
                      "status": 200, "kind": "gone"}])


def test_the_stop_is_not_delayed_and_ends_every_stream(tmp_path):
    world = World(tmp_path)
    streams = [Listening(world) for _ in range(3)]
    for each in streams:
        each.head()
        each.events(1)
    began = time.monotonic()
    world.stop()
    assert time.monotonic() - began < 1.5
    assert all(each.ends(2) for each in streams)
    assert until(lambda: sorted(
        entry.fields.get("kind") for entry in
        world.log.named("api_server", "request")
        if entry.fields.get("route") == "/api/notices") == ["stopping"] * 3)


def test_a_stream_holds_no_lock_and_delays_no_turn_and_no_wrap_up(world):
    # A stream whose caller reads nothing, and fills what the sockets hold.
    stalled = Listening(world, read_buffer=1024)
    world.named()
    assert until(lambda: world.board.open() == 1)
    assert world.server.turn.acquire(blocking=False)
    world.server.turn.release()
    for _ in range(3000):
        world.board.announce("memory")
    began = time.monotonic()
    status, _, sent = world.http("POST", "/api/messages",
                                 {"id": "m-1", "text": "Plan Florence."})
    assert status == 200 and sent[-1][0] == "reply"
    assert world.http("POST", "/api/new-session", {})[2] == \
        {"wrapped_up": "session-1"}
    assert time.monotonic() - began < 2
    # Fallen behind by more than it may hold, it is closed.
    assert until(lambda: world.board.open() == 0)
    stalled.close()


# The reads, and the message's stream.


@pytest.mark.parametrize("path", [
    "/api/names", "/api/messages", "/api/permissions",
    "/api/unsaved-sessions"])
def test_each_read_says_the_last_notice_announced_as_it_began(world, path):
    world.board.announce("names")
    world.board.announce("settings")
    status, headers, _ = world.http("GET", path)
    assert (status, headers[NOTICE_HEADER]) == (200, "2")


def test_a_page_of_earlier_messages_and_a_refusal(world):
    world.named()
    assert world.http("POST", "/api/messages",
                      {"id": "m-1", "text": "Plan."})[0] == 200
    numbered = world.board.number()
    status, headers, data = world.http("GET", "/api/messages?before=0:m-1")
    assert (status, headers[NOTICE_HEADER]) == (200, str(numbered))
    status, headers, _ = world.http("GET", "/api/messages?before=0:nobody")
    assert status == 400 and headers.get(NOTICE_HEADER) is None
    assert world.http("GET", "/api/grants")[1].get(NOTICE_HEADER) is None


def test_the_read_names_the_message_being_answered_while_it_is(world):
    world.named()
    world.provider.hold.set()
    sending = threading.Thread(target=lambda: world.http(
        "POST", "/api/messages", {"id": "m-7", "text": "Plan Florence."}))
    sending.start()
    assert world.provider.held.wait(5)
    read = world.http("GET", "/api/messages")[2]
    assert read["answering"] == "m-7"
    assert [message["id"] for message in read["messages"]] == ["m-7"]
    world.provider.hold.clear()
    sending.join(5)
    read = world.http("GET", "/api/messages")[2]
    assert read["answering"] is None
    assert [message["sender"] for message in read["messages"]] == \
        ["agent", "user"]


def test_a_turns_notices_are_numbered_above_its_streams_number(world):
    world.named()
    listening = Listening(world)
    listening.head()
    listening.events(1)
    before = world.board.number()
    status, headers, sent = world.http(
        "POST", "/api/messages", {"id": "m-1", "text": "Plan Florence."})
    assert (status, headers[NOTICE_HEADER]) == (200, str(before))
    assert sent[-1][0] == "reply"
    given = listening.events(4)
    assert [data["kind"] for _, data in given] == \
        ["message", "reply_begun", "message", "reply_ended"]
    assert all(data["notice"] > before for _, data in given)
    listening.close()


def test_the_reply_is_ended_before_the_streams_last_event_is_written(
        world, monkeypatch):
    from theophilus.adapters.inbound import api_server
    said = []
    announce = world.board.announce
    monkeypatch.setattr(world.board, "announce",
                        lambda kind: said.append(kind) or announce(kind))
    send = api_server._Events.send

    def sending(self, event, data):
        if event in ("reply", "error"):
            said.append(f"the {event} event")
        return send(self, event, data)
    monkeypatch.setattr(api_server._Events, "send", sending)
    world.named()
    world.http("POST", "/api/messages", {"id": "m-1", "text": "Plan."})
    assert said[-2:] == ["reply_ended", "the reply event"]


def test_a_permission_request_is_announced_as_raised_and_as_answered(world):
    world.named()
    listening = Listening(world)
    listening.head()
    listening.events(1)
    waiting = threading.Event()
    unwatch = world.guardrails.watch(
        lambda event: waiting.set() if isinstance(event, Waiting) else None)
    sent = []
    sending = threading.Thread(target=lambda: sent.append(world.http(
        "POST", "/api/messages", {"id": "m-1", "text": "Run the tests."})))
    sending.start()
    assert waiting.wait(5)
    assert kinds(listening, 3) == ["message", "reply_begun", "permission"]
    [request] = world.http("GET", "/api/permissions")[2]["permissions"]
    assert world.http("POST", f"/api/permissions/{request['id']}",
                      {"answer": "allow"})[0] == 200
    sending.join(5)
    # The answered request and the reply are announced from two threads,
    # the watcher's and the turn's, so the request's answer may come before
    # the reply's message, between it and the reply's end, or after. All
    # three are announced, and the reply's end follows its message.
    told = kinds(listening, 3)
    assert sorted(told) == ["message", "permission", "reply_ended"]
    assert told.index("message") < told.index("reply_ended")
    unwatch(drain=2)
    listening.close()


# What the server announces of its own.


def test_always_allow_that_saves_a_grant_is_announced_as_settings(world):
    world.named()
    listening = Listening(world)
    listening.head()
    listening.events(1)
    waiting = threading.Event()
    unwatch = world.guardrails.watch(
        lambda event: waiting.set() if isinstance(event, Waiting) else None)
    sending = threading.Thread(target=lambda: world.http(
        "POST", "/api/messages", {"id": "m-1", "text": "Run the tests."}))
    sending.start()
    assert waiting.wait(5)
    [request] = world.http("GET", "/api/permissions")[2]["permissions"]
    world.http("POST", f"/api/permissions/{request['id']}",
               {"answer": "always"})
    sending.join(5)
    told = kinds(listening, 7)
    assert told.count("settings") == 1
    assert told.index("settings") < told.index("reply_ended")
    unwatch(drain=2)
    listening.close()


@pytest.mark.parametrize("method, path, body, kind", [
    ("PUT", "/api/every-shell-command", {"on": True}, "settings"),
    ("PUT", "/api/names", {"agent": "Lark", "user": "Ana Lima"}, "names"),
    ("POST", "/api/unsaved-sessions/failed-session/retry", {}, "memory")])
def test_each_change_the_server_makes_is_announced(world, method, path, body,
                                                   kind):
    listening = Listening(world)
    listening.head()
    listening.events(1)
    assert world.http(method, path, body)[0] == 200
    assert kinds(listening, 1) == [kind]
    listening.close()


def test_a_grant_removed_and_a_photo_set_and_removed_are_announced(world):
    listening = Listening(world)
    listening.head()
    listening.events(1)
    world.settings.add_grants([])
    status, _, _ = world.http("PUT", "/api/agent-photo",
                              raw=PHOTO.read_bytes(),
                              headers={"Content-Type": "image/jpeg"})
    assert status == 200
    assert world.http("DELETE", "/api/agent-photo")[2]["removed"] is True
    assert world.http("DELETE", "/api/agent-photo")[2]["removed"] is False
    assert kinds(listening, 2) == ["names", "names"]
    world.board.announce("memory")
    assert kinds(listening, 1) == ["memory"]
    listening.close()


def test_a_refused_change_announces_nothing(world):
    listening = Listening(world)
    listening.head()
    listening.events(1)
    assert world.http("POST", "/api/unsaved-sessions/other/retry", {})[0] == \
        404
    assert world.http("DELETE", "/api/grants/nothing")[0] == 404
    assert world.http("PUT", "/api/names", {"agent": "Lark",
                                            "user": " "})[0] == 400
    world.board.announce("memory")
    assert kinds(listening, 1) == ["memory"]
    listening.close()


def test_new_session_is_announced_once_the_session_is_closed(world):
    world.named()
    world.http("POST", "/api/messages", {"id": "m-1", "text": "Plan."})
    listening = Listening(world)
    listening.head()
    listening.events(1)
    assert world.http("POST", "/api/new-session", {})[2] == \
        {"wrapped_up": "session-1"}
    assert kinds(listening, 1) == ["session"]
    assert world.http("GET", "/api/messages")[2]["session"] is None
    listening.close()
