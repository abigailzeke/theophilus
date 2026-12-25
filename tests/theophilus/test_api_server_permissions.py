"""The API server's routes and events for permission requests and grants,
over real HTTP, with Guardrails over User settings in a directory of the
test's behind them: the events on the stream of the message being
answered, the requests waiting, an answer and each of its refusals, the
saved grants, their removal, and the setting that allows every shell
command; all behind the Host and Origin checks, and no ID ever in the log.
The Chat turn is a stand-in that opens Guardrails' window and sends one
request, as Claude Code's would arrive through the Tool server."""

import http.client
import json
import re
import socket
import threading
from datetime import datetime, timedelta, timezone

import pytest

from api_server_support import parts
from fakes import FakeLog
from log_support import requests_logged
from test_api_server import events
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.guardrails import ENDED, REFUSED, Guardrails, Waiting
from theophilus.ports.provider import Reply
from theophilus.user_settings import Grant, UserSettings

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=timezone(timedelta(hours=8)))
BASH = {"command": "git add . && npm test", "description": "Stage, test"}


class Clock:
    def __init__(self):
        self.seconds = 100.0

    def __call__(self):
        return self.seconds


class World:
    """An API server with Guardrails behind it, and a Chat turn that opens
    Guardrails' window and sends the request it is given."""

    def __init__(self, directory, request=("Bash", BASH)):
        self.settings = UserSettings(directory)
        self.clock = Clock()
        self.guardrails = Guardrails(
            self.settings, own_tools="mcp__theophilus__",
            unasked=("mcp__theophilus__search_memory",), turn_limit=600,
            clock=self.clock, now=lambda: NOW)
        self.request_sent = request
        self.answers = []
        self.answered = threading.Event()
        self.waiting = threading.Event()
        self.unwatch = self.guardrails.watch(
            lambda event: self.waiting.set()
            if isinstance(event, Waiting) else None)
        self.server = ApiServer(
            chat=self.chat, naming=lambda parties: None, names=lambda: None,
            default_agent_name="Theo", open_session=lambda: None,
            read_messages=lambda limit, before=None: (), port=0,
            **parts(permissions=self.guardrails))
        self.server.start()

    def chat(self, text, conversation_id, *, on_text, recorded, stop):
        with self.guardrails.turn():
            on_text("Checking.")
            asked = self.guardrails.request(*self.request_sent, "toolu_1")
            for _ in range(400):
                answer = asked.wait(0.025)
                if answer is not None:
                    break
            self.answers.append(answer)
            self.answered.set()
            if text == "end the turn":
                return Reply("Ended.")
        return Reply(json.dumps(answer))

    def http(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(*self.server.address,
                                                timeout=10)
        sent = None if body is None else json.dumps(body).encode()
        given = {"Content-Type": "application/json"} if sent else {}
        given.update(headers or {})
        connection.request(method, path, body=sent, headers=given)
        response = connection.getresponse()
        data = response.read().decode()
        connection.close()
        if response.headers["Content-Type"].startswith("text/event-stream"):
            return response.status, events(data)
        return response.status, json.loads(data)

    def send_later(self, text="Stage and test it."):
        """Sends a message on a thread of its own; gives the thread and
        where its status and events land."""
        sent = []
        thread = threading.Thread(target=lambda: sent.append(self.http(
            "POST", "/api/messages", {"id": "m-1", "text": text})))
        thread.start()
        assert self.waiting.wait(5)
        return thread, sent

    def stop(self):
        self.server.stop()
        self.unwatch(drain=2)


@pytest.fixture
def world(tmp_path):
    made = World(tmp_path)
    yield made
    made.stop()


def test_no_request_waits_before_a_turn(world):
    assert world.http("GET", "/api/permissions") == (
        200, {"permissions": [], "photo": None})


def test_a_waiting_request_is_listed_with_all_it_lists(world):
    thread, sent = world.send_later()
    status, listed = world.http("GET", "/api/permissions")
    [waiting] = listed["permissions"]
    assert status == 200
    assert set(waiting) == {"id", "tool", "input", "grants", "withdrawn_at",
                            "seconds_left", "run_under_setting"}
    assert waiting["run_under_setting"] is False
    assert re.fullmatch(r"[0-9a-f]{32}", waiting["id"])
    assert waiting["tool"] == "Bash"
    assert waiting["input"] == BASH
    assert waiting["grants"] == [{"tool": "Bash", "family": "git"},
                                 {"tool": "Bash", "family": "npm"}]
    assert waiting["withdrawn_at"] == "2026-12-11T09:08:00+08:00"
    assert waiting["seconds_left"] == 480
    world.http("POST", f"/api/permissions/{waiting['id']}",
               {"answer": "deny"})
    thread.join(5)


def test_the_stream_carries_the_request_its_settling_and_then_the_reply(
        world):
    thread, sent = world.send_later()
    [waiting] = world.http("GET", "/api/permissions")[1]["permissions"]
    assert world.http("POST", f"/api/permissions/{waiting['id']}",
                      {"answer": "allow"}) == \
        (200, {"id": waiting["id"], "answer": "allow", "saved": []})
    thread.join(5)
    [(status, stream)] = sent
    assert status == 200
    assert [name for name, _ in stream] == ["text", "permission",
                                            "permission_settled", "reply"]
    assert stream[1][1] == waiting
    assert stream[2][1] == {"id": waiting["id"], "answer": "allow",
                            "by": "user", "withdrawn": None}
    assert world.answers == [{"behavior": "allow"}]
    assert not world.settings.path.exists()


def test_always_answers_with_the_grants_it_saved(world):
    thread, sent = world.send_later()
    [waiting] = world.http("GET", "/api/permissions")[1]["permissions"]
    status, answered = world.http("POST", f"/api/permissions/{waiting['id']}",
                                  {"answer": "always"})
    thread.join(5)
    assert status == 200 and answered["answer"] == "always"
    saved = world.settings.read().saved_grants
    assert answered["saved"] == [grant.shape() for grant in saved]
    assert [grant.key for grant in saved] == [("Bash", "git"),
                                              ("Bash", "npm")]
    assert world.answers == [{"behavior": "allow"}]


def test_deny_refuses_the_call(world):
    thread, _ = world.send_later()
    [waiting] = world.http("GET", "/api/permissions")[1]["permissions"]
    world.http("POST", f"/api/permissions/{waiting['id']}",
               {"answer": "deny"})
    thread.join(5)
    assert world.answers == [{"behavior": "deny", "message": REFUSED}]


def test_a_request_denied_at_once_puts_nothing_on_the_stream(world):
    world.guardrails.stop()
    world.waiting.set()
    thread, sent = world.send_later("end the turn")
    thread.join(5)
    [(status, stream)] = sent
    assert [name for name, _ in stream] == ["text", "reply"]
    assert world.answers == [{"behavior": "deny", "message": ENDED}]


def test_a_request_withdrawn_at_its_time_limit_is_told_so_on_the_stream(
        tmp_path):
    world = World(tmp_path)
    try:
        thread, sent = world.send_later("end the turn")
        [waiting] = world.http("GET", "/api/permissions")[1]["permissions"]
        world.clock.seconds += 480
        thread.join(5)
        [(_, stream)] = sent
        assert stream[2] == ("permission_settled", {
            "id": waiting["id"], "answer": None, "by": None,
            "withdrawn": "timed_out"})
        assert world.http("POST", f"/api/permissions/{waiting['id']}",
                          {"answer": "allow"}) == (410, {
                              "error": "withdrawn",
                              "message": "This permission request was "
                                         "withdrawn before it was answered."})
    finally:
        world.stop()


def test_a_stream_that_has_gone_withdraws_nothing(world):
    with socket.create_connection(world.server.address,
                                  timeout=5) as connection:
        body = json.dumps({"id": "m-1", "text": "Stage it."}).encode()
        connection.sendall(
            b"POST /api/messages HTTP/1.0\r\nHost: 127.0.0.1:%d\r\n"
            b"Content-Type: application/json\r\nContent-Length: %d\r\n\r\n"
            % (world.server.address[1], len(body)) + body)
        received = b""
        while b"event: permission\n" not in received:
            received += connection.recv(65536)
    # Another device answers.
    [waiting] = world.http("GET", "/api/permissions")[1]["permissions"]
    assert world.http("POST", f"/api/permissions/{waiting['id']}",
                      {"answer": "allow"})[0] == 200
    # The message's own thread has it a moment after the route has answered.
    assert world.answered.wait(5)
    assert world.answers == [{"behavior": "allow"}]


@pytest.mark.parametrize("answer, then, status, kind", [
    ("allow", "allow", 409, "already_answered"),
    ("deny", "always", 409, "already_answered"),
])
def test_a_second_answer_is_refused_and_saves_nothing(world, answer, then,
                                                      status, kind):
    thread, _ = world.send_later()
    [waiting] = world.http("GET", "/api/permissions")[1]["permissions"]
    world.http("POST", f"/api/permissions/{waiting['id']}",
               {"answer": answer})
    thread.join(5)
    refused = world.http("POST", f"/api/permissions/{waiting['id']}",
                         {"answer": then})
    assert refused == (status, {"error": kind, "message": "This permission "
                                "request was answered already."})
    assert not world.settings.path.exists()


@pytest.mark.parametrize("ident", ["0" * 32, "not-an-id", ""])
def test_an_id_never_given_is_refused_with_404(world, ident):
    thread, _ = world.send_later()
    assert world.http("POST", f"/api/permissions/{ident}",
                      {"answer": "always"}) == (404, {
                          "error": "unknown_request",
                          "message": "No permission request was given that "
                                     "ID."})
    [waiting] = world.http("GET", "/api/permissions")[1]["permissions"]
    world.http("POST", f"/api/permissions/{waiting['id']}",
               {"answer": "deny"})
    thread.join(5)
    assert not world.settings.path.exists()


def test_always_where_it_was_not_offered_is_refused_with_409(tmp_path):
    world = World(tmp_path, request=("Bash", {"command": "ls > out"}))
    try:
        thread, _ = world.send_later()
        [waiting] = world.http("GET", "/api/permissions")[1]["permissions"]
        assert waiting["grants"] == []
        assert world.http("POST", f"/api/permissions/{waiting['id']}",
                          {"answer": "always"}) == (409, {
                              "error": "not_offered",
                              "message": "This permission request offers no "
                                         "Always allow."})
        assert len(world.http("GET", "/api/permissions")[1][
            "permissions"]) == 1
        world.http("POST", f"/api/permissions/{waiting['id']}",
                   {"answer": "allow"})
        thread.join(5)
        assert world.answers == [{"behavior": "allow"}]
        assert not world.settings.path.exists()
    finally:
        world.stop()


@pytest.mark.parametrize("body", [
    {}, {"answer": "yes"}, {"answer": "allow", "more": 1}, {"answer": True},
    ["allow"], None,
])
def test_an_answer_not_of_the_shape_asked_for_is_400(world, body):
    thread, _ = world.send_later()
    [waiting] = world.http("GET", "/api/permissions")[1]["permissions"]
    status, refused = world.http("POST", f"/api/permissions/{waiting['id']}",
                                 body if body is not None else "allow")
    assert (status, refused["error"]) == (400, "bad_request")
    world.http("POST", f"/api/permissions/{waiting['id']}",
               {"answer": "deny"})
    thread.join(5)


def test_the_grants_are_listed_with_the_shell_setting(world):
    git, read = world.settings.add_grants([Grant("Bash", "git"),
                                           Grant("Read", "/etc/hosts")])
    assert world.http("GET", "/api/grants") == (200, {
        "grants": [{"id": git.id, "tool": "Bash", "family": "git"},
                   {"id": read.id, "tool": "Read", "path": "/etc/hosts"}],
        "every_shell_command": False})


def test_a_grant_is_removed_by_its_id(world):
    git, npm = world.settings.add_grants([Grant("Bash", "git"),
                                          Grant("Bash", "npm")])
    assert world.http("DELETE", f"/api/grants/{git.id}") == \
        (200, {"removed": git.id})
    assert world.http("GET", "/api/grants")[1]["grants"] == [npm.shape()]
    assert world.http("DELETE", f"/api/grants/{git.id}") == (404, {
        "error": "unknown_grant", "message": "No saved grant has that ID."})


def test_the_shell_setting_is_turned_on_and_off(world):
    assert world.http("PUT", "/api/every-shell-command", {"on": True}) == \
        (200, {"every_shell_command": True})
    assert world.settings.read().every_shell_command is True
    assert world.http("GET", "/api/grants")[1]["every_shell_command"] is True
    assert world.http("PUT", "/api/every-shell-command", {"on": False}) == \
        (200, {"every_shell_command": False})
    assert world.settings.read().every_shell_command is False


@pytest.mark.parametrize("body", [{}, {"on": 1}, {"on": "true"},
                                  {"on": True, "more": 1}, [True]])
def test_the_shell_setting_takes_true_or_false_alone(world, body):
    status, refused = world.http("PUT", "/api/every-shell-command", body)
    assert (status, refused["error"]) == (400, "bad_request")
    assert not world.settings.path.exists()


@pytest.mark.parametrize("method, path", [
    ("POST", "/api/permissions"), ("GET", "/api/permissions/" + "0" * 32),
    ("PUT", "/api/grants"), ("GET", "/api/grants/" + "0" * 32),
    ("GET", "/api/every-shell-command"),
])
def test_a_method_a_route_does_not_take_is_405(world, method, path):
    status, refused = world.http(method, path, {} if method != "GET"
                                 else None)
    assert (status, refused["error"]) == (405, "method_not_allowed")


@pytest.mark.parametrize("method, path, body", [
    ("POST", "/api/permissions/" + "0" * 32, {"answer": "allow"}),
    ("DELETE", "/api/grants/" + "0" * 32, None),
    ("PUT", "/api/every-shell-command", {"on": True}),
])
def test_a_write_from_another_origin_is_403(world, method, path, body):
    status, refused = world.http(method, path, body,
                                 {"Origin": "https://evil.example"})
    assert (status, refused["error"]) == (403, "origin_refused")
    assert not world.settings.path.exists()


@pytest.mark.parametrize("method, path", [
    ("GET", "/api/permissions"), ("GET", "/api/grants"),
    ("DELETE", "/api/grants/" + "0" * 32),
])
def test_a_host_not_on_the_list_is_421(world, method, path):
    status, refused = world.http(method, path, None,
                                 {"Host": "evil.example"})
    assert (status, refused["error"]) == (421, "host_refused")


def test_the_log_names_a_route_with_an_id_by_its_form_alone(world):
    world.server.log = FakeLog()
    git, = world.settings.add_grants([Grant("Bash", "git")])
    thread, _ = world.send_later()
    [waiting] = world.http("GET", "/api/permissions")[1]["permissions"]
    world.http("POST", f"/api/permissions/{waiting['id']}",
               {"answer": "deny"})
    world.http("DELETE", f"/api/grants/{git.id}")
    thread.join(5)
    log = requests_logged(world.server.log, 4)
    assert "GET /api/permissions 200" in log
    assert "POST /api/permissions/<id> 200" in log
    assert "DELETE /api/grants/<id> 200" in log
    entries = repr(world.server.log.entries)
    assert waiting["id"] not in entries and git.id not in entries


def test_settings_that_cannot_be_read_are_told_as_such(world):
    world.server.log = FakeLog()
    world.settings.path.write_text("{not json", encoding="utf-8")
    assert world.http("GET", "/api/grants") == (500, {
        "error": "settings_unreadable",
        "message": "The settings file cannot be read."})
    assert requests_logged(world.server.log) == ["GET /api/grants 500"]
    assert world.server.log.entries[0].fields["kind"] == \
        "settings_unreadable"


# Requests settled by a grant, and none by the setting.


def test_a_request_a_saved_grant_now_covers_is_settled_by_the_grant(
        tmp_path):
    world = World(tmp_path, request=("Read", {"file_path": "/etc/hosts"}))
    try:
        thread, sent = world.send_later()
        # A second request for the same file, waiting in the same turn.
        second = world.guardrails.request("Read", {"file_path": "/etc/hosts"})
        first, other = world.http("GET", "/api/permissions")[1]["permissions"]
        assert other["id"] == second.id
        status, answered = world.http(
            "POST", f"/api/permissions/{first['id']}", {"answer": "always"})
        assert status == 200
        assert second.wait(0) == {"behavior": "allow"}
        thread.join(5)
        [(_, stream)] = sent
        settled = [data for name, data in stream
                   if name == "permission_settled"]
        assert settled == [
            {"id": first["id"], "answer": "always", "by": "user",
             "withdrawn": None},
            {"id": second.id, "answer": "allow", "by": "grant",
             "withdrawn": None}]
        assert [name for name, _ in stream][-1] == "reply"
    finally:
        world.stop()


def test_a_shell_request_waiting_is_not_settled_by_the_setting(world):
    thread, sent = world.send_later()
    [waiting] = world.http("GET", "/api/permissions")[1]["permissions"]
    assert world.http("PUT", "/api/every-shell-command", {"on": True}) == \
        (200, {"every_shell_command": True})
    assert world.http("GET", "/api/permissions")[1]["permissions"] == \
        [waiting]
    world.http("POST", f"/api/permissions/{waiting['id']}",
               {"answer": "deny"})
    thread.join(5)
    assert world.answers == [{"behavior": "deny", "message": REFUSED}]
    [(_, stream)] = sent
    assert [data for name, data in stream if name == "permission_settled"] \
        == [{"id": waiting["id"], "answer": "deny", "by": "user",
             "withdrawn": None}]


def test_every_permission_event_queued_is_written_before_the_reply(
        tmp_path, monkeypatch):
    """A turn that ends with a request still waiting: its withdrawal is
    queued as the turn ends, and reaches the stream, on its watcher's
    thread, before the reply does, however slow that thread is."""
    from theophilus.adapters.inbound import api_server

    written = api_server._Events.permission

    def slowly(self, event):
        threading.Event().wait(0.2)
        written(self, event)

    monkeypatch.setattr(api_server._Events, "permission", slowly)
    world = World(tmp_path)

    def chat(text, conversation_id, *, on_text, recorded, stop):
        with world.guardrails.turn():
            world.guardrails.request("Bash", BASH, "toolu_1")
        return Reply("Done.")

    world.server.chat = chat
    try:
        status, stream = world.http("POST", "/api/messages",
                                    {"id": "m-1", "text": "Go."})
    finally:
        world.stop()
    assert [name for name, _ in stream] == ["permission",
                                            "permission_settled", "reply"]
    assert stream[1][1]["withdrawn"] == "turn_ended"
