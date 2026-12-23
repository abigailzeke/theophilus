"""The Provider port's adapter for Claude Code and the Tool server's tools
called unasked: a message's run allows each of them by --allowedTools and
its full name, the present tool and the work queue's beside the search, and
nothing else of the server.

message-present-file.json is a run of Claude Code 2.1.346, under the
adapter's own arguments, in which the agent wrote a file under outputs/,
its Write sent to the permission tool and allowed there, then presented it
with present_file, which Claude Code called with no permission request,
by the rule --allowedTools gives it, and answered: the events in the order
and shape that run gave them, every value in them made up. Replayed through
the fake runner of test_claude_code.py."""

import json

import pytest

from fakes import FakeLog
from test_claude_code import (
    CONTEXT,
    CONVERSATION,
    LATER,
    FakeRunner,
    conversation,
    events,
    provider,
    recorded,
    value,
    with_subagents,
)
from theophilus.adapters.outbound.claude_code import SHELL_RULE
from theophilus.ports.provider import Submission
from theophilus.recording import Recorder
from theophilus.tool_server import PRESENT_TOOL, SEARCH_TOOL, UNASKED

SEARCH = f"mcp__theophilus__{SEARCH_TOOL}"
PRESENT = f"mcp__theophilus__{PRESENT_TOOL}"
QUEUE = [f"mcp__theophilus__{name}"
         for name in ("queue_item", "read_queue", "settle_item")]
# The tools called unasked when message-present-file.json was made.
AS_RECORDED = (SEARCH_TOOL, PRESENT_TOOL)
WRITTEN = "/workspace/outputs/kestrel-notes.md"
PRESENTING = Submission(
    "proof-session-6", CONTEXT,
    f"Write a file at the absolute path {WRITTEN} holding when the boathouse "
    "opens, with the Write tool. Then present it with "
    "mcp__theophilus__present_file, giving that same absolute path. Then "
    "answer in one word.")


def allowed(args):
    """Every value after --allowedTools, up to the next flag."""
    if "--allowedTools" not in args:
        return []
    at = args.index("--allowedTools") + 1
    found = []
    while at < len(args) and not args[at].startswith("--"):
        found.append(args[at])
        at += 1
    return found


def started(**settings):
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, **settings).submit(LATER)
    [(args, _, _)] = runner.starts
    return args


# The tools allowed unasked.


def test_the_tools_called_unasked_are_allowed_each_by_its_full_name():
    args = started(unasked=UNASKED)
    assert allowed(args) == [SEARCH, PRESENT, *QUEUE]
    assert args.count("--allowedTools") == 1
    assert value(args, "--permission-prompt-tool") == \
        "mcp__theophilus__approve"
    assert not any(arg in ("mcp__theophilus", "mcp__theophilus__*")
                   for arg in args)


def test_with_every_shell_command_its_rule_comes_after_them():
    args = started(unasked=UNASKED, every_shell_command=lambda: True)
    assert allowed(args) == [SEARCH, PRESENT, *QUEUE, SHELL_RULE]


def test_as_its_recordings_were_made_the_search_tool_alone_is_allowed():
    assert allowed(started()) == [SEARCH]


def test_given_no_tool_none_is_allowed_unasked():
    assert "--allowedTools" not in started(unasked=())


def test_with_no_tool_server_nothing_is_allowed_unasked():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, tool_server=None, permission_tool=None,
             unasked=UNASKED).submit(LATER)
    [(args, _, _)] = runner.starts
    assert "--allowedTools" not in args


# The recording replayed.


def test_the_recorded_run_is_the_adapters_own():
    present = recorded("message-present-file")
    runner = FakeRunner(recorded("message-resume-not-found"), present)
    reply = provider(runner, unasked=AS_RECORDED,
                     max_turns=4).submit(PRESENTING)
    _, (args, given, _) = runner.starts
    assert [CONVERSATION if arg == conversation(PRESENTING.session) else arg
            for arg in args] == with_subagents(present["args"])
    assert given == present["input"]
    assert reply.text == "Done."
    assert allowed(present["args"]) == [SEARCH, PRESENT]


def test_the_write_went_to_the_permission_tool_and_the_present_to_none():
    stream = events(recorded("message-present-file"))
    calls = [block for event in stream if event["type"] == "assistant"
             for block in event["message"]["content"]
             if block["type"] == "tool_use"]
    assert [(call["name"], call["input"]) for call in calls] == [
        ("Write", {"file_path": WRITTEN,
                   "content": "# Kestrel\n\nThe boathouse opens at nine.\n"}),
        (PRESENT, {"path": WRITTEN})]
    results = [event for event in stream if event["type"] == "user"]
    assert [result["tool_result_meta"] for result in results] == [
        [{"id": calls[0]["id"], "permission_decision": {
            "decision": "accept", "source": "user_temporary"}}],
        [{"id": calls[1]["id"], "permission_decision": {
            "decision": "accept", "source": "config", "reason_type": "rule"}}]]
    [said] = results[1]["message"]["content"][0]["content"]
    assert said == {"type": "text", "text": "The file is presented: the user "
                    "sees it with your reply, and can open it."}
    [init] = [event for event in stream if event.get("subtype") == "init"]
    assert {SEARCH, PRESENT} <= set(init["tools"])
    assert init["claude_code_version"] == "2.1.346"
    [ended] = [event for event in stream if event["type"] == "result"]
    assert ended["permission_denials"] == [] and ended["num_turns"] == 3


@pytest.mark.parametrize("present_tool", [PRESENT, None],
                         ids=["named", "not named"])
def test_the_log_keeps_the_present_tools_path_as_a_files(present_tool):
    log = FakeLog()
    recorder = Recorder(log, search_tool=SEARCH, present_tool=present_tool)
    provider(FakeRunner(recorded("message-resume-not-found"),
                        recorded("message-present-file")),
             on_activity=recorder.activity, unasked=UNASKED,
             max_turns=4).submit(PRESENTING)
    assert [(entry.name, dict(entry.fields)) for entry in log.entries
            if entry.component == "agent" and entry.name != "model_call"] == [
        ("tool_called", {"tool": "Write", "call": "toolu_recorded01",
                         "path": WRITTEN}),
        ("tool_returned", {"tool": "Write", "call": "toolu_recorded01",
                           "result": "ok", "decision": "user_temporary"}),
        ("tool_called", {"tool": PRESENT, "call": "toolu_recorded02",
                         **({"path": WRITTEN} if present_tool else {})}),
        ("tool_returned", {"tool": PRESENT, "call": "toolu_recorded02",
                           "result": "ok", "decision": "config"})]
    kept = json.dumps([dict(entry.fields) for entry in log.entries])
    assert "boathouse" not in kept and "Kestrel" not in kept
