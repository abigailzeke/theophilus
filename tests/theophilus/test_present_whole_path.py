"""A file the agent makes, on the whole path, through the composition root:
Theophilus, made in a temporary folder and started on port 0, answers a
message with a run that replays message-present-file.json, which does
what the recorded run did at each of its tool calls: its Write sends its
permission request to the Tool server's permission tool, and writes the
file once allowed; its present_file calls the Tool server. The Write under
outputs/ is allowed with nothing put to the user, the file is presented,
the reply's stream carries it as a "file" event before the reply, the
reply is recorded with it, the conversation's route lists it, its bytes
are served, and the log keeps the decision and the file presented by its
path, and nothing of its name or its words. A call of a subagent's, or one
that the run did not make, presents nothing."""

import functools
import http.client
import json
import re
import threading
from pathlib import Path

import pytest

from test_claude_code import lines, recorded, value
from test_claude_code import events as recorded_events
from test_composition import placed, request
from theophilus.composition import Theophilus
from theophilus.guardrails import Waiting
from theophilus.ports.memory import Parties
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.user_settings import UserSettings

RECORDED_WORKSPACE = "/workspace"
WRITTEN = "outputs/kestrel-notes.md"
WORDS = "# Kestrel\n\nThe boathouse opens at nine.\n"


def tool_call(url, name, arguments, ident=None):
    """Calls a tool of the Tool server at url, as Claude Code does, by the
    call's ID when one is given, and gives its result's text and whether it
    is an error."""
    found = re.fullmatch(r"http://([0-9.]+):([0-9]+)(/mcp)", url)
    connection = http.client.HTTPConnection(found.group(1),
                                            int(found.group(2)), timeout=20)
    connection.request("POST", "/mcp", body=json.dumps(
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": name, "arguments": arguments,
                    **({} if ident is None else {"_meta": {
                        "claudecode/toolUseId": ident}})}}).encode(),
        headers={"Content-Type": "application/json",
                 "mcp-protocol-version": "2025-11-25"})
    result = json.loads(connection.getresponse().read())["result"]
    connection.close()
    return result["content"][0]["text"], result["isError"]


class PresentingRun:
    """The recording, with each tool call done as the recorded run did it,
    in the run's own Workspace, once its line is out: what each was answered
    is kept. subagent names a subagent that first makes the present call by
    itself, and shell says that the agent's shell does, with an ID of its
    own."""

    def __init__(self, args, cwd, subagent=None, shell=False):
        self.args, self.cwd = args, cwd
        self.subagent, self.shell = subagent, shell
        self.recording = recorded("message-present-file")
        self.done = []
        self.stopped = threading.Event()

    def output(self):
        url = json.loads(value(self.args, "--mcp-config"))["mcpServers"][
            "theophilus"]["url"]
        approve = value(self.args, "--permission-prompt-tool").removeprefix(
            "mcp__theophilus__")
        # The recorded run's Workspace is this run's.
        for event in json.loads(json.dumps(recorded_events(
                self.recording)).replace(RECORDED_WORKSPACE, self.cwd)):
            if self.stopped.is_set():
                return
            for call in tool_calls(event):
                if call["name"] == "Write":
                    continue
                tool = call["name"].removeprefix("mcp__theophilus__")
                if self.subagent is not None:
                    yield from lines([{
                        **event, "parent_tool_use_id": "toolu_made00",
                        "agent_id": self.subagent, "message": {
                            **event["message"],
                            "content": [{**call, "id": "toolu_made01"}]}}])
                    self.done.append((self.subagent, tool_call(
                        url, tool, call["input"], "toolu_made01")))
                if self.shell:
                    self.done += [("shell", tool_call(
                        url, tool, call["input"], ident))
                        for ident in (None, "toolu_made02")]
            yield from lines([event])
            for call in tool_calls(event):
                given = call["input"]
                if call["name"] == "Write":
                    answer = json.loads(tool_call(url, approve, {
                        "tool_name": "Write", "input": given,
                        "tool_use_id": call["id"]})[0])
                    if answer["behavior"] == "allow":
                        # As Claude Code's Write does, the folders the path
                        # needs are made: outputs/ among them.
                        written = Path(given["file_path"])
                        written.parent.mkdir(parents=True, exist_ok=True)
                        written.write_text(given["content"])
                    self.done.append(("Write", answer))
                else:
                    self.done.append((call["name"], tool_call(
                        url, call["name"].removeprefix("mcp__theophilus__"),
                        given, call["id"])))

    def wait(self):
        return self.recording["code"]

    def errors(self):
        return ""

    def stop(self, gently=False):
        self.stopped.set()


def tool_calls(event):
    if event.get("type") != "assistant":
        return []
    return [block for block in event["message"]["content"]
            if block["type"] == "tool_use"]


class Runner:
    def __init__(self):
        self.runs = []
        self.besides = {}

    def start(self, args, input, cwd):
        if "--resume" in args:
            from test_claude_code import Replay
            return Replay(recorded("message-resume-not-found"))
        run = PresentingRun(list(args), cwd, **self.besides)
        self.runs.append(run)
        return run


@pytest.fixture
def started(tmp_path):
    config = placed(tmp_path)
    config.settings_dir.mkdir(mode=0o700)
    UserSettings(config.settings_dir).save_names(Parties("Lark", "Ana Lima"))
    runner = Runner()
    theophilus = Theophilus(config, runner=runner)
    theophilus.start()
    asked = []
    theophilus.guardrails.watch(
        lambda event: asked.append(event) if isinstance(event, Waiting)
        else None)
    yield theophilus, runner, asked, config
    theophilus.stop()


def test_a_file_written_under_outputs_is_presented_with_the_reply(started):
    theophilus, runner, asked, config = started
    assert not (config.workspace / "outputs").exists()
    status, stream = request(theophilus, "POST", "/api/messages",
                             {"id": "m-1", "text": "Note when the boathouse "
                              "opens."})
    assert status == 200
    [run] = runner.runs
    assert [name for name, _ in run.done] == [
        "Write", "mcp__theophilus__present_file"]
    assert run.done[0][1] == {"behavior": "allow"}
    assert run.done[1][1] == ("The file is presented: the user sees it with "
                              "your reply, and can open it.", False)
    assert asked == []
    assert (config.workspace / WRITTEN).read_text() == WORDS

    # The stream: the file and the words, each written by a thread of its
    # own and so in either order, then the reply, which carries no file.
    names = [event for event, _ in stream]
    assert names[-1] == "reply"
    assert (names[:-1].count("file"), names[:-1].count("text")) == (1, 1)
    [shown] = [data for event, data in stream if event == "file"]
    assert re.fullmatch(r"[0-9a-f]{16}", shown["id"])
    assert shown == {"id": shown["id"], "name": "kestrel-notes.md",
                     "media_type": "text/markdown",
                     "bytes": len(WORDS.encode()), "width": None,
                     "height": None, "direction": "presented"}
    assert stream[-1] == ("reply", {"text": "Done.", "context_tokens":
                                    stream[-1][1]["context_tokens"],
                                    "context_window":
                                    stream[-1][1]["context_window"],
                                    "ended": None})

    # The record: the reply holds it, and the route lists it.
    status, listed = request(theophilus, "GET", "/api/messages")
    assert status == 200
    reply = listed["messages"][0]
    assert (reply["sender"], reply["text"], reply["files"]) == (
        "agent", "Done.", [shown])
    held = theophilus.memory.attachment(shown["id"])
    assert (held.path, held.turn) == (WRITTEN, "m-1")

    # Its bytes, as a presented file's.
    connection = http.client.HTTPConnection(*theophilus.api.address,
                                            timeout=10)
    connection.request("GET", f"/api/files/{shown['id']}")
    response = connection.getresponse()
    assert (response.status, response.read().decode()) == (200, WORDS)
    assert response.headers["Cache-Control"] == "private, no-cache"
    connection.close()


def test_a_subagents_file_is_refused_and_the_agents_own_is_presented(started):
    theophilus, runner, asked, config = started
    runner.besides = {"subagent": "agent_made01"}
    status, stream = request(theophilus, "POST", "/api/messages",
                             {"id": "m-1", "text": "Note when the boathouse "
                              "opens."})
    assert (status, stream[-1][0]) == (200, "reply")
    [run] = runner.runs
    assert [name for name, _ in run.done] == [
        "Write", "agent_made01", "mcp__theophilus__present_file"]
    assert run.done[1][1] == (
        "Nothing was presented: only the agent presents a file to the user, "
        "and a subagent made this call. Give the file's path to the agent in "
        "your answer.", True)
    # The same file, presented by the agent: once, and with its reply.
    assert run.done[2][1][1] is False
    assert [data["name"] for event, data in stream if event == "file"] == [
        "kestrel-notes.md"]
    assert asked == []
    logged = [kept.entry for kept in theophilus.log.read_message("m-1")]
    assert sorted(entry.fields["result"] for entry in logged
                  if entry.fields.get("tool") == "present_file") == [
        "from_subagent", "presented"]
    assert [entry.name for entry in logged].count("file_presented") == 1


def test_a_file_the_run_did_not_present_is_refused(started):
    """As one the agent's shell asks for over the loopback port, with no ID
    or with one the run never gave."""
    theophilus, runner, _, _ = started
    theophilus.callers._wait = 0.2
    runner.besides = {"shell": True}
    _, stream = request(theophilus, "POST", "/api/messages",
                        {"id": "m-1", "text": "Note when the boathouse "
                         "opens."})
    [run] = runner.runs
    assert run.done[1:3] == [("shell", (
        "Nothing was presented: only the agent presents a file to the user, "
        "and who made this call could not be told. Give the file's path in "
        "your answer: to the agent if you are a subagent, or else to the "
        "user.", True))] * 2
    assert run.done[3][1][1] is False
    assert [event for event, _ in stream].count("file") == 1


def test_the_log_keeps_the_decision_and_the_file_by_its_path_alone(started):
    theophilus, _, _, config = started
    request(theophilus, "POST", "/api/messages",
            {"id": "m-1", "text": "Note when the boathouse opens."})
    entries = theophilus.log.read_message("m-1")
    found = [(kept.entry.component, kept.entry.name, dict(kept.entry.fields))
             for kept in entries]
    written = str(config.workspace / WRITTEN)
    assert ("guardrails", "decided", {
        "by": "outputs", "answer": "allow", "call": "toolu_recorded01",
        "tool": "Write", "path": written}) in found
    assert ("tool_server", "file_presented", {"path": WRITTEN}) in found
    assert ("agent", "tool_called", {
        "tool": "mcp__theophilus__present_file", "call": "toolu_recorded02",
        "path": written}) in found
    assert not any(name == "waiting" for _, name, _ in found)
    kept = json.dumps(found)
    assert "boathouse" not in kept and "Kestrel" not in kept


def test_a_message_answered_with_no_file_draws_none(started, tmp_path):
    theophilus, _, _, _ = started
    status, listed = request(theophilus, "GET", "/api/messages")
    assert status == 200 and listed["messages"] == []
    assert theophilus.board._watchers == {}


def test_the_chat_turn_closes_its_turns_files_on_the_board(started):
    theophilus, _, _, _ = started
    # The Chat turn the API server calls, found through its wrappers.
    found, stack, seen = [], [theophilus.chat], set()
    while stack:
        thing = stack.pop()
        if id(thing) in seen:
            continue
        seen.add(id(thing))
        if isinstance(thing, functools.partial):
            if thing.func is chat_turn:
                found.append(thing)
            stack.append(thing.func)
        for cell in getattr(thing, "__closure__", None) or ():
            stack.append(cell.cell_contents)
        stack.extend(getattr(thing, "__wrapped__", None) and
                     [thing.__wrapped__] or [])
    [chat] = found
    assert chat.keywords["written"] == theophilus.board.close
