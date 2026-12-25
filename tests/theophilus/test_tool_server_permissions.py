"""The Tool server's table of tools and its permission tool, over real HTTP
on the loopback address, with Guardrails behind it over User settings in a
directory of the test's: the tool list; a call that waits on the user and
returns one text block; a request sent straight to it during a turn, and
outside one; a call that notices its connection close; a stop that denies
what waits; room for searches beside the calls that wait; and a search
argument of the wrong type, which the Model is told of."""

import http.client
import json
import socket
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog, FakeMemory
from log_support import requests_logged
from theophilus.guardrails import (
    ENDED,
    NO_TURN,
    REFUSED,
    WAITING_LIMIT,
    Guardrails,
    Settled,
    Waiting,
)
from theophilus.ports.memory import Row
from theophilus.tool_server import (
    NOT_TEXT,
    PERMISSION_SCHEMA,
    SEARCH_TOOL,
    ToolServer,
)
from theophilus.user_settings import Grant, UserSettings

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=timezone(timedelta(hours=8)))
PERMISSION = "approve"
ROWS = (Row("event:1", "event", None, "Ana Lima named her boat Wren."),)

# A request as Claude Code 2.1.341 sent it, with its _meta.
WRITE = {"tool_name": "Write",
         "input": {"file_path": "/tmp/s8proof/write-one.txt",
                   "content": "alpha line"},
         "tool_use_id": "toolu_01TfoaQbR2tMEn7aHYyZbKuW"}
META = {"claudecode/toolUseId": "toolu_01TfoaQbR2tMEn7aHYyZbKuW",
        "progressToken": 2}


class Clock:
    def __init__(self):
        self.seconds = 100.0

    def __call__(self):
        return self.seconds


class Served:
    """A Tool server with the permission tool, Guardrails behind it, and
    every event Guardrails gives kept, with an Event set at each wait."""

    def __init__(self, directory, memory=None, **settings):
        self.settings = UserSettings(directory)
        self.clock = Clock()
        self.guardrails = Guardrails(
            self.settings, own_tools="mcp__theophilus__",
            unasked=("mcp__theophilus__search_memory",), turn_limit=600,
            clock=self.clock, now=lambda: NOW)
        self.events = []
        self.waits = threading.Semaphore(0)
        self.settles = threading.Semaphore(0)
        self.unwatch = self.guardrails.watch(self._told)
        self.memory = memory if memory is not None else FakeMemory(rows=ROWS)
        self.tools = ToolServer(self.memory, permission_tool=PERMISSION,
                                permissions=self.guardrails.request,
                                **settings)
        self.tools.start()

    def _told(self, event):
        self.events.append(event)
        (self.waits if isinstance(event, Waiting) else self.settles).release()

    def body(self, name, arguments, ident=2):
        return json.dumps({"method": "tools/call",
                           "params": {"name": name, "arguments": arguments,
                                      "_meta": META},
                           "jsonrpc": "2.0", "id": ident}).encode()

    def call(self, name, arguments):
        """Calls a tool as Claude Code does, and gives the whole result."""
        connection = http.client.HTTPConnection(*self.tools.address,
                                                timeout=10)
        connection.request("POST", "/mcp", body=self.body(name, arguments),
                           headers={"Content-Type": "application/json",
                                    "mcp-protocol-version": "2025-11-25",
                                    "Accept": "application/json, "
                                              "text/event-stream"})
        response = connection.getresponse()
        data = json.loads(response.read())
        connection.close()
        assert response.status == 200
        return data

    def ask(self, arguments=WRITE):
        """The permission tool's answer to a request, as JSON."""
        data = self.call(PERMISSION, arguments)
        [block] = data["result"]["content"]
        assert block["type"] == "text"
        assert data["result"]["isError"] is False
        assert "structuredContent" not in data["result"]
        return json.loads(block["text"])

    def ask_later(self, arguments=WRITE):
        """Asks on a thread of its own; gives the thread and where its
        answer lands."""
        answers = []
        thread = threading.Thread(target=lambda: answers.append(
            self.ask(arguments)))
        thread.start()
        return thread, answers

    def waited(self):
        """Waits for a request to start to wait, and gives it."""
        assert self.waits.acquire(timeout=5)
        return [event for event in self.events
                if isinstance(event, Waiting)][-1]

    def stop(self):
        self.tools.stop()
        self.unwatch(drain=2)


@pytest.fixture
def served(tmp_path):
    made = Served(tmp_path)
    yield made
    made.stop()


def test_the_tool_list_holds_the_search_tool_and_the_permission_tool(served):
    connection = http.client.HTTPConnection(*served.tools.address, timeout=10)
    connection.request("POST", "/mcp", body=json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode(),
        headers={"Content-Type": "application/json"})
    data = json.loads(connection.getresponse().read())
    connection.close()
    search, permission = data["result"]["tools"]
    assert search["name"] == SEARCH_TOOL
    assert permission == {"name": PERMISSION,
                          "description": "Answers Claude Code's permission "
                                         "requests for Theophilus.",
                          "inputSchema": PERMISSION_SCHEMA}
    assert PERMISSION_SCHEMA["required"] == ["tool_name", "input"]


def test_an_unknown_tool_names_both_that_are_served(served):
    data = served.call("search", {})
    assert data["error"] == {"code": -32602, "message": "Unknown tool: this "
                             "server serves search_memory and approve."}


@pytest.mark.parametrize("given", [
    {"permission_tool": PERMISSION},
    {"permissions": lambda *request: None},
    {"permission_tool": SEARCH_TOOL, "permissions": lambda *request: None},
    {"permission_tool": "", "permissions": lambda *request: None},
])
def test_the_permission_tool_comes_with_its_decider_and_a_name_of_its_own(
        given):
    with pytest.raises(ValueError):
        ToolServer(FakeMemory(), **given)


def test_a_request_sent_straight_during_a_turn_is_listed_like_any_other(
        served):
    with served.guardrails.turn():
        thread, answers = served.ask_later()
        waiting = served.waited()
        assert served.guardrails.waiting() == (waiting,)
        assert waiting.tool == "Write"
        assert waiting.input == WRITE["input"]
        assert waiting.offered == (Grant("Write",
                                         "/tmp/s8proof/write-one.txt"),)
        assert answers == []
        served.guardrails.answer(waiting.id, "allow")
        thread.join(5)
    assert answers == [{"behavior": "allow"}]
    assert not served.settings.path.exists()


def test_always_allow_saves_exactly_the_grants_listed(served):
    with served.guardrails.turn():
        thread, answers = served.ask_later(
            {"tool_name": "Bash",
             "input": {"command": "git add . && npm test",
                       "description": "Stage and test"},
             "tool_use_id": "toolu_x"})
        waiting = served.waited()
        served.guardrails.answer(waiting.id, "always")
        thread.join(5)
    assert answers == [{"behavior": "allow"}]
    assert [grant.key for grant in served.settings.read().saved_grants] == \
        [grant.key for grant in waiting.offered] == [("Bash", "git"),
                                                      ("Bash", "npm")]


def test_a_refusal_is_a_deny_with_its_message(served):
    with served.guardrails.turn():
        thread, answers = served.ask_later()
        served.guardrails.answer(served.waited().id, "deny")
        thread.join(5)
    assert answers == [{"behavior": "deny", "message": REFUSED}]


def test_outside_a_turn_a_request_no_grant_covers_is_denied_never_listed(
        served):
    assert served.ask() == {"behavior": "deny", "message": NO_TURN}
    assert served.guardrails.waiting() == ()
    assert served.events == []


def test_outside_a_turn_a_request_a_grant_covers_is_allowed(served):
    served.settings.add_grants([Grant("Write",
                                      "/tmp/s8proof/write-one.txt")])
    assert served.ask() == {"behavior": "allow"}


def test_the_search_tool_asked_of_the_permission_tool_is_allowed(served):
    assert served.ask({"tool_name": "mcp__theophilus__search_memory",
                       "input": {"words": "boat"}}) == {"behavior": "allow"}


def test_a_call_whose_connection_closes_withdraws_its_request(served):
    with served.guardrails.turn():
        connection = socket.create_connection(served.tools.address,
                                              timeout=5)
        body = served.body(PERMISSION, WRITE)
        connection.sendall(
            b"POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n"
            b"Content-Type: application/json\r\nConnection: keep-alive\r\n"
            b"Content-Length: %d\r\n\r\n" % (served.tools.address[1],
                                             len(body)) + body)
        waiting = served.waited()
        connection.close()
        assert served.settles.acquire(timeout=2)
        assert served.events[-1] == Settled(waiting.id,
                                            withdrawn="connection_closed")
        assert served.guardrails.waiting() == ()


def test_bytes_sent_while_a_call_waits_do_not_end_it(served):
    with served.guardrails.turn():
        connection = socket.create_connection(served.tools.address,
                                              timeout=5)
        body = served.body(PERMISSION, WRITE)
        connection.sendall(
            b"POST /mcp HTTP/1.0\r\nHost: 127.0.0.1:%d\r\n"
            b"Content-Type: application/json\r\n"
            b"Content-Length: %d\r\n\r\n" % (served.tools.address[1],
                                             len(body)) + body)
        waiting = served.waited()
        connection.sendall(b"\r\n\r\nmore")
        assert not served.settles.acquire(timeout=0.3)
        served.guardrails.answer(waiting.id, "allow")
        received = b""
        while chunk := connection.recv(65536):
            received += chunk
        connection.close()
    assert received.startswith(b"HTTP/1.0 200 ")
    assert b'{\\"behavior\\": \\"allow\\"}' in received


def test_a_stop_denies_every_request_that_waits(served):
    with served.guardrails.turn():
        threads = [served.ask_later({**WRITE, "input": {
            "file_path": f"/tmp/{number}", "content": ""}})
            for number in range(3)]
        for _ in threads:
            served.waited()
        began = time.monotonic()
        served.tools.stop()
        assert time.monotonic() - began < 2
        for thread, answers in threads:
            thread.join(5)
            assert answers == [{"behavior": "deny", "message": ENDED}]
        assert served.guardrails.waiting() == ()
        assert {event.withdrawn for event in served.events
                if isinstance(event, Settled)} == {"stopping"}


@pytest.mark.xfail(
    sys.platform == "linux", strict=False, reason="the Tool server's socket "
    "queues 5 connections that it has not taken yet, the standard library's "
    "own number, and Linux resets those beyond them: at times some of 32 "
    "calls made at once are lost")
def test_as_many_calls_as_may_wait_leave_room_for_a_search(served):
    with served.guardrails.turn():
        threads = [served.ask_later({**WRITE, "input": {
            "file_path": f"/tmp/{number}", "content": ""}})
            for number in range(WAITING_LIMIT)]
        for _ in threads:
            served.waited()
        data = served.call(SEARCH_TOOL, {"words": "boat"})
        assert json.loads(data["result"]["content"][0]["text"])[0]["id"] == \
            "event:1"
        for waiting in served.guardrails.waiting():
            served.guardrails.answer(waiting.id, "deny")
        for thread, answers in threads:
            thread.join(5)
            assert answers == [{"behavior": "deny", "message": REFUSED}]


def test_a_permission_call_is_logged_by_its_outcome_alone(served):
    served.tools.log = FakeLog()
    served.settings.add_grants([Grant("Write",
                                      "/tmp/s8proof/write-one.txt")])
    served.ask()
    served.ask({"tool_name": "mcp__bank__transfer",
                "input": {"to": "Ana Lima"}})
    log = requests_logged(served.tools.log, 2, "tool_server")
    assert "POST tools/call 200 allow" in log
    assert "POST tools/call 200 deny" in log
    entries = repr(served.tools.log.entries)
    for said in ("Write", "s8proof", "bank", "Ana Lima"):
        assert said not in entries


def test_a_call_with_arguments_that_are_not_an_object_is_invalid_params(
        served):
    data = served.call(PERMISSION, ["Bash"])
    assert data["error"]["code"] == -32602
    assert served.events == []


def test_a_request_with_no_tool_name_or_input_is_denied(served):
    for arguments in ({}, {"tool_name": "Bash"}, {"input": {}},
                      {"tool_name": "Bash", "input": "ls"}):
        answer = served.ask(arguments)
        assert answer["behavior"] == "deny" and answer["message"]


# A search argument of the wrong type.


class Strict(FakeMemory):
    """A memory that fails, not as a refusal, on an argument that is not a
    string, as a memory behind the port may."""

    def retrieve(self, search):
        self.searches.append(search)
        for value in (search.entity, search.date, search.words, search.of,
                      search.before):
            if value is not None and not isinstance(value, str):
                raise TypeError("unhashable or not text")
        return self.rows


@pytest.mark.parametrize("arguments, name, kind", [
    ({"words": 7}, "words", "a number"),
    ({"words": 1.5}, "words", "a number"),
    ({"entity": True}, "entity", "true or false"),
    ({"of": ["event:1"]}, "of", "an array"),
    ({"date": {"day": 3}}, "date", "an object"),
    ({"words": "boat", "before": 812}, "before", "a number"),
])
def test_a_search_argument_of_the_wrong_type_is_told_to_the_model(
        tmp_path, arguments, name, kind):
    served = Served(tmp_path, memory=Strict(rows=ROWS))
    try:
        data = served.call(SEARCH_TOOL, arguments)
    finally:
        served.stop()
    assert data["result"] == {"content": [{
        "type": "text", "text": NOT_TEXT.format(name=name, kind=kind)}],
        "isError": True}
    assert f"{name} is a string" in data["result"]["content"][0]["text"]
    assert served.memory.searches == []


def test_a_null_search_argument_is_absent(tmp_path):
    served = Served(tmp_path, memory=Strict(rows=ROWS))
    try:
        data = served.call(SEARCH_TOOL, {"words": "boat", "date": None})
    finally:
        served.stop()
    assert data["result"]["isError"] is False
