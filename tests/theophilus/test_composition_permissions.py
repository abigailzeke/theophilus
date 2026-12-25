"""The composition root, for permission requests: it starts and stops the
Tool server with Theophilus, gives the Chat turn's provider its address
and its two tools' names, makes Guardrails with User settings and binds
it to the permission tool, to the API server's routes, to the turn's
window and to the run's tool list; and `python -m theophilus` starts both
servers, so that the agent can search the memory.

The whole path is the composition root wired on a temporary directory,
with a real memory, and a runner that stands in for Claude Code: it
replays a recording of Claude Code 2.1.341, and after the run's start it
sends one permission request to the permission tool it was given, as
Claude Code does, and waits for its answer."""

import http.client
import json
import os
import queue
import re
import signal
import socket
import subprocess
import sys
import threading

import pytest

from test_claude_code import events as recorded_events
from test_claude_code import lines, recorded, value
from test_composition import SOURCE, environment, placed, request
from theophilus.composition import (
    MESSAGE_LIMITS,
    PERMISSION_TOOL,
    Theophilus,
)
from theophilus.guardrails import ENDED, NO_TURN, Waiting
from theophilus.ports.memory import Parties
from theophilus.tool_server import UNASKED
from theophilus.user_settings import Grant, UserSettings

FARES = "mcp__fares__check"
ASKED = {"tool_name": FARES, "input": {"route": "Pisa to Firenze"},
         "tool_use_id": "toolu_01LqzjPPNSAsbCsthYAnYwqM"}


def call(url, name, arguments):
    """Calls a tool of the Tool server at url, as Claude Code does, and
    gives the result's text."""
    found = re.fullmatch(r"http://([0-9.]+):([0-9]+)(/mcp)", url)
    connection = http.client.HTTPConnection(found.group(1),
                                            int(found.group(2)), timeout=20)
    connection.request("POST", found.group(3), body=json.dumps(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": name, "arguments": arguments}}).encode(),
        headers={"Content-Type": "application/json",
                 "mcp-protocol-version": "2025-11-25"})
    data = json.loads(connection.getresponse().read())
    connection.close()
    return data["result"]["content"][0]["text"]


def tools_list(url):
    found = re.fullmatch(r"http://([0-9.]+):([0-9]+)(/mcp)", url)
    connection = http.client.HTTPConnection(found.group(1),
                                            int(found.group(2)), timeout=20)
    connection.request("POST", "/mcp", body=json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode(),
        headers={"Content-Type": "application/json"})
    data = json.loads(connection.getresponse().read())
    connection.close()
    return [tool["name"] for tool in data["result"]["tools"]]


class AskingRun:
    """One run: the recording's output, with FARES in its start's tool
    list; after the start, one permission request to the permission tool
    the run's arguments name, waited for, then the rest."""

    def __init__(self, args):
        self.args = args
        recording = recorded("message-resumed")
        stream = recorded_events(recording)
        for event in stream:
            if event.get("subtype") == "init":
                event["tools"] = [*event["tools"], FARES]
        self.lines = lines(stream)
        self.code = recording["code"]
        self.answers = []
        self.stopped = threading.Event()

    def output(self):
        config = json.loads(value(self.args, "--mcp-config"))
        url = config["mcpServers"]["theophilus"]["url"]
        tool = value(self.args, "--permission-prompt-tool")
        for line in self.lines:
            if self.stopped.is_set():
                return
            yield line
            if '"subtype": "init"' in line:
                self.answers.append(json.loads(call(
                    url, tool.removeprefix("mcp__theophilus__"), ASKED)))

    def wait(self):
        return 143 if self.stopped.is_set() else self.code

    def errors(self):
        return ""

    def stop(self, gently=False):
        self.stopped.set()


class AskingRunner:
    def __init__(self):
        self.runs = []

    def start(self, args, input, cwd):
        run = AskingRun(list(args))
        self.runs.append(run)
        return run


@pytest.fixture
def named(tmp_path):
    """A Theophilus with the names saved, started with the asking runner,
    and every request that waits told to an Event."""
    config = placed(tmp_path)
    config.settings_dir.mkdir(mode=0o700)
    UserSettings(config.settings_dir).save_names(Parties("Lark",
                                                         "Ana Lima"))
    runner = AskingRunner()
    theophilus = Theophilus(config, runner=runner)
    theophilus.start()
    waiting = threading.Event()
    theophilus.guardrails.watch(
        lambda event: waiting.set() if isinstance(event, Waiting) else None)
    yield theophilus, runner, waiting
    theophilus.stop()


def send_later(theophilus):
    sent = []
    thread = threading.Thread(target=lambda: sent.append(request(
        theophilus, "POST", "/api/messages", {"id": "m-1",
                                              "text": "Check the fare."})))
    thread.start()
    return thread, sent


def test_the_tool_server_serves_the_agents_tools_and_the_permission_tool(
        named):
    theophilus, _, _ = named
    host, port = theophilus.tools.address
    assert host == "127.0.0.1" and port > 0
    assert tools_list(theophilus.tools.url) == [*UNASKED, PERMISSION_TOOL]
    assert call(theophilus.tools.url, "search_memory",
                {"words": "boat"}).startswith("No rows")


def test_a_request_during_a_message_reaches_the_app_and_its_answer_returns(
        named):
    theophilus, runner, waiting = named
    thread, sent = send_later(theophilus)
    assert waiting.wait(10)
    status, listed = request(theophilus, "GET", "/api/permissions")
    [asked] = listed["permissions"]
    assert asked["tool"] == FARES and asked["input"] == ASKED["input"]
    # The run's own tool list reached Guardrails, so the tool is offered.
    assert asked["grants"] == [{"tool": FARES}]
    status, answered = request(theophilus, "POST",
                               f"/api/permissions/{asked['id']}",
                               {"answer": "always"})
    assert status == 200 and answered["saved"][0]["tool"] == FARES
    thread.join(20)
    [(status, stream)] = sent
    # The run goes on as it is answered, and words of its reply may reach the
    # stream before what tells the App that the request is settled.
    names = [name for name, _ in stream]
    assert [name for name in names if name.startswith("permission")] == \
        ["permission", "permission_settled"]
    assert names[-1] == "reply"
    assert runner.runs[0].answers == [{"behavior": "allow"}]
    assert [grant.key for grant in theophilus.guardrails.grants()] == [
        (FARES, None)]
    # The grant answers the same request later with no turn, unasked.
    assert json.loads(call(theophilus.tools.url, PERMISSION_TOOL, ASKED)) == \
        {"behavior": "allow"}


def test_the_providers_entry_waits_past_the_turns_limit(named):
    theophilus, runner, waiting = named
    thread, _ = send_later(theophilus)
    assert waiting.wait(10)
    args = runner.runs[0].args
    entry = json.loads(value(args, "--mcp-config"))["mcpServers"][
        "theophilus"]
    assert entry == {"type": "http", "url": theophilus.tools.url,
                     "alwaysLoad": True,
                     "timeout": (MESSAGE_LIMITS.ceiling + 60) * 1000}
    assert value(args, "--allowedTools") == "mcp__theophilus__search_memory"
    assert value(args, "--permission-prompt-tool") == \
        f"mcp__theophilus__{PERMISSION_TOOL}"
    [asked] = theophilus.guardrails.waiting()
    assert asked.seconds_left <= MESSAGE_LIMITS.ceiling - 120
    theophilus.guardrails.answer(asked.id, "deny")
    thread.join(20)


def test_outside_a_turn_a_request_no_grant_covers_is_denied(named):
    theophilus, _, _ = named
    assert json.loads(call(theophilus.tools.url, PERMISSION_TOOL, ASKED)) == \
        {"behavior": "deny", "message": NO_TURN}
    assert request(theophilus, "GET", "/api/permissions") == \
        (200, {"permissions": [], "photo": None})


def test_the_grant_routes_and_the_shell_setting_are_bound(named):
    theophilus, _, _ = named
    git, = theophilus.settings.add_grants([Grant("Bash", "git")])
    assert request(theophilus, "GET", "/api/grants") == (200, {
        "grants": [git.shape()], "every_shell_command": False})
    assert request(theophilus, "PUT", "/api/every-shell-command",
                   {"on": True})[0] == 200
    assert request(theophilus, "GET", "/api/grants")[1][
        "every_shell_command"] is True
    # The setting answers no shell request itself: with no message's run
    # to tie it to, this one is decided as with the setting off.
    assert json.loads(call(theophilus.tools.url, PERMISSION_TOOL, {
        "tool_name": "Bash", "input": {"command": "rm -rf x"}})) == \
        {"behavior": "deny", "message": NO_TURN}
    assert request(theophilus, "DELETE", f"/api/grants/{git.id}")[0] == 200
    assert theophilus.settings.read().saved_grants == ()


def test_a_stop_denies_what_waits_and_stops_the_tool_server(tmp_path):
    config = placed(tmp_path)
    config.settings_dir.mkdir(mode=0o700)
    UserSettings(config.settings_dir).save_names(Parties("Lark",
                                                         "Ana Lima"))
    runner = AskingRunner()
    theophilus = Theophilus(config, runner=runner)
    theophilus.start()
    waiting = threading.Event()
    theophilus.guardrails.watch(
        lambda event: waiting.set() if isinstance(event, Waiting) else None)
    thread, sent = send_later(theophilus)
    assert waiting.wait(10)
    address = theophilus.tools.address
    theophilus.stop()
    thread.join(20)
    assert runner.runs[0].answers == [{"behavior": "deny", "message": ENDED}]
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(address, timeout=5)


def test_a_start_refused_after_the_tool_server_is_made_lets_it_go(
        tmp_path, monkeypatch):
    theophilus = Theophilus(placed(tmp_path))

    def refused(*args):
        raise OSError("refused")

    monkeypatch.setattr(theophilus.worker, "start", refused)
    with pytest.raises(OSError):
        theophilus.start()
    address = theophilus.tools.address
    theophilus.stop()
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(address, timeout=5)


def test_the_entry_point_starts_both_servers_and_the_agent_can_search(
        tmp_path):
    given = {**os.environ, **environment(tmp_path),
             "PYTHONPATH": str(SOURCE),
             "THEOPHILUS_PROVIDER_COMMAND": str(tmp_path / "no-such-program")}
    process = subprocess.Popen([sys.executable, "-m", "theophilus"],
                               env=given, stderr=subprocess.PIPE, text=True)
    said = queue.Queue()
    threading.Thread(target=lambda: [said.put(line) for line in
                                     iter(process.stderr.readline, "")],
                     daemon=True).start()
    try:
        assert "listening on http://" in said.get(timeout=20)
        line = said.get(timeout=20)
        found = re.search(r"the tool server is on (http://127\.0\.0\.1:"
                          r"[0-9]+/mcp)", line)
        assert found, line
        url = found.group(1)
        assert tools_list(url) == [*UNASKED, PERMISSION_TOOL]
        assert call(url, "search_memory", {"words": "boat"}).startswith(
            "No rows")
        assert json.loads(call(url, PERMISSION_TOOL, ASKED)) == \
            {"behavior": "deny", "message": NO_TURN}
        process.send_signal(signal.SIGTERM)
        assert process.wait(20) == 0
    finally:
        process.kill()
        process.wait()
        process.stderr.close()
    found = re.fullmatch(r"http://([0-9.]+):([0-9]+)/mcp", url)
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection((found.group(1), int(found.group(2))),
                                 timeout=5)
