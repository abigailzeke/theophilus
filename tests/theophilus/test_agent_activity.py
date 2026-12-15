"""What the agent does inside a message's run, read from the provider's
stream and recorded as log entries: each tool called, with what the log's
design keeps of its input and nothing more, each result, with
whether it was an error and the permission decision's source, each prompt
sent to the Model, and the run's start and end (docs/theophilus.md, 8.2).

The recordings are runs of Claude Code 2.1.341, scrubbed:
message-bash, message-write-edit, message-web (whose fetched URL carries a
made-up query), message-external-tool, message-denied and
message-permission-failed. Each is replayed after
message-resume-not-found, as a session's first message is."""

import json

import pytest

from fakes import FakeLog
from log_support import fake_log  # noqa: F401
from test_claude_code import (
    PROMPT,
    SCHEMA,
    TOOL,
    FakeRunner,
    provider,
    recorded,
)
from theophilus.ports.provider import Submission
from theophilus.recording import Recorder

SEARCH_TOOL = "mcp__theophilus__search_memory"
MESSAGE = Submission("proof-session-8", "# The profile of Lark", "Do it.")


def replayed(log, name, **settings):
    """Replays the recording name as a session's first message, with the
    activity recorded into log, and gives the reply."""
    recorder = Recorder(log, search_tool=SEARCH_TOOL)
    adapter = provider(FakeRunner(recorded("message-resume-not-found"),
                                  recorded(name)),
                       on_activity=recorder.activity, **settings)
    return adapter.submit(MESSAGE)


def calls(log):
    """Each tool call and each result, as (name, fields)."""
    return [(entry.name, dict(entry.fields), entry.level)
            for entry in log.entries
            if entry.component == "agent" and entry.name != "model_call"]


@pytest.mark.parametrize("name, wanted", [
    ("message-bash", [
        ("tool_called", {"tool": "Bash", "call": "toolu_recorded01",
                         "command": "touch /tmp/s8proof/bash-one.txt"},
         "info"),
        ("tool_returned", {"tool": "Bash", "call": "toolu_recorded01",
                           "result": "ok", "decision": "user_temporary"},
         "debug")]),
    ("message-write-edit", [
        ("tool_called", {"tool": "Write", "call": "toolu_recorded01",
                         "path": "/tmp/s8proof/write-one.txt"}, "info"),
        ("tool_returned", {"tool": "Write", "call": "toolu_recorded01",
                           "result": "ok", "decision": "user_temporary"},
         "debug"),
        ("tool_called", {"tool": "Edit", "call": "toolu_recorded02",
                         "path": "/tmp/s8proof/write-one.txt"}, "info"),
        ("tool_returned", {"tool": "Edit", "call": "toolu_recorded02",
                           "result": "ok", "decision": "user_temporary"},
         "debug")]),
    ("message-web", [
        ("tool_called", {"tool": "ToolSearch", "call": "toolu_recorded01"},
         "info"),
        ("tool_returned", {"tool": "ToolSearch", "call": "toolu_recorded01",
                           "result": "ok", "decision": "config"}, "debug"),
        ("tool_called", {"tool": "WebFetch", "call": "toolu_recorded02",
                         "host": "example.com"}, "info"),
        ("tool_returned", {"tool": "WebFetch", "call": "toolu_recorded02",
                           "result": "ok", "decision": "user_temporary"},
         "debug"),
        ("tool_called", {"tool": "WebSearch", "call": "toolu_recorded03"},
         "info"),
        ("tool_returned", {"tool": "WebSearch", "call": "toolu_recorded03",
                           "result": "ok", "decision": "user_temporary"},
         "debug")]),
    ("message-external-tool", [
        ("tool_called", {"tool": "mcp__external__write_note",
                         "call": "toolu_recorded01"}, "info"),
        ("tool_returned", {"tool": "mcp__external__write_note",
                           "call": "toolu_recorded01", "result": "ok",
                           "decision": "user_temporary"}, "debug")]),
    ("message-denied", [
        ("tool_called", {"tool": "Write", "call": "toolu_recorded01",
                         "path": "rel/relative-one.txt"}, "info"),
        ("tool_returned", {"tool": "Write", "call": "toolu_recorded01",
                           "result": "error", "decision": "user_reject"},
         "warning")]),
    ("message-permission-failed", [
        ("tool_called", {"tool": "Bash", "call": "toolu_recorded01",
                         "command": "touch /tmp/s8proof/fail-drop.txt"},
         "info"),
        ("tool_returned", {"tool": "Bash", "call": "toolu_recorded01",
                           "result": "error"}, "warning")]),
])
def test_each_call_and_result_keeps_exactly_what_is_allowed(fake_log, name,
                                                            wanted):
    replayed(fake_log, name)
    assert calls(fake_log) == wanted
    entries = repr(fake_log.entries)
    for words in ("Create marker file", "alpha line", "new_string", "beta",
                  "What is the title", "example domain IANA", "delta note",
                  "gamma", "made-up", "recorded&key", "the tool's result"):
        assert words not in entries, words


def test_a_run_is_recorded_from_its_start_to_its_end(fake_log):
    reply = replayed(fake_log, "message-denied")
    assert [(entry.component, entry.name) for entry in fake_log.entries] == [
        ("provider", "conversation_started"), ("provider", "run_started"),
        ("agent", "tool_called"), ("agent", "model_call"),
        ("agent", "tool_returned"), ("agent", "model_call"),
        ("provider", "run_ended")]
    started = fake_log.named("provider", "run_started")[0]
    assert dict(started.fields) == {
        "model": "claude-haiku-5-5", "resumed": False, "tools": 10,
        "servers_seen": "theophilus:connected", "version": "2.1.341"}
    model_call = fake_log.named("agent", "model_call")[0]
    assert model_call.fields["stop_reason"] == "tool_use"
    assert {"input_tokens", "output_tokens", "cache_read_tokens",
            "cache_write_tokens"} <= set(model_call.fields)
    ended = fake_log.named("provider", "run_ended")[0]
    assert (ended.level, ended.outcome, ended.fields["subtype"],
            ended.fields["turns"], ended.fields["denials"],
            ended.fields["exit_code"], ended.fields["terminal_reason"]) == \
        ("info", "ok", "success", 2, 1, 0, "completed")
    assert reply.text


def test_a_resumed_conversation_starts_nothing_anew(fake_log):
    recorder = Recorder(fake_log, search_tool=SEARCH_TOOL)
    adapter = provider(FakeRunner(recorded("message-with-tool")),
                       on_activity=recorder.activity)
    adapter.submit(TOOL)
    assert fake_log.named("provider", "conversation_started") == []
    assert fake_log.named("provider", "run_started")[0].fields["resumed"] \
        is True


def test_a_tool_result_carries_how_long_its_call_took(fake_log):
    replayed(fake_log, "message-bash")
    [returned] = fake_log.named("agent", "tool_returned")
    assert returned.duration_ms is not None and returned.duration_ms >= 0


def test_a_memory_prompts_stream_gives_no_activity(fake_log):
    recorder = Recorder(fake_log, search_tool=SEARCH_TOOL)
    adapter = provider(FakeRunner(recorded("background")),
                       on_activity=recorder.activity)
    answer = adapter.background(PROMPT, SCHEMA)
    assert json.loads(answer.text) == {"colour": "Yellow", "legs": 8}
    assert fake_log.entries == []


def test_a_failed_run_ends_with_its_class_and_exit_code(fake_log):
    recorder = Recorder(fake_log, search_tool=SEARCH_TOOL)
    adapter = provider(FakeRunner(recorded("message-max-turns")),
                       on_activity=recorder.activity)
    with pytest.raises(Exception) as raised:
        adapter.submit(TOOL)
    [ended] = fake_log.named("provider", "run_ended")
    assert ended.outcome == type(raised.value).__name__
    assert ended.level == "error"
    assert ended.fields["exit_code"] == recorded("message-max-turns")["code"]


def test_an_activity_callback_that_raises_never_stops_the_run():
    told = []

    def raising(activity):
        told.append(activity.kind)
        raise RuntimeError("the log is gone")

    pieces = []
    adapter = provider(FakeRunner(recorded("message-resume-not-found"),
                                  recorded("message-write-edit")),
                       on_activity=raising)
    reply = adapter.submit(MESSAGE, on_text=pieces.append)
    assert reply.text and "".join(pieces) == reply.text
    assert "run_ended" in told and told.count("tool_called") == 2


def test_the_reply_is_the_same_with_the_callback_and_without_it():
    without = provider(FakeRunner(recorded("message-resume-not-found"),
                                  recorded("message-bash"))).submit(MESSAGE)
    log = FakeLog()
    assert replayed(log, "message-bash") == without
