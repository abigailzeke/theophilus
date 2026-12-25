"""A slow start, and a server left out for its name, through the Claude Code
adapter and the recording, replayed through the fake runner of
test_claude_code.py.

- A message's run whose system/init event comes more than SLOW_START_S
  seconds after its start is said in the log, once, at warning, with how
  long it took and each server's name and state as that event gives them:
  a connector that does not answer holds every reply about thirty
  seconds, and this entry is how the slow one is
  seen. The first words' run and a memory prompt are never measured.
- A server of the MCP server list whose name, trimmed and in any case,
  begins with "claude.ai" is never given to a run: it would take the place
  of the account's connector of that name and hold the run. It is left
  out, the reply goes on, and one entry at warning
  names it and says why. A server named like the Tool server, trimmed and
  in any case, is left out in the same way, and the Tool
  server's own entry stands."""

import json

import pytest

from fakes import FakeLog
from test_claude_code import (
    LATER,
    PROMPT,
    SCHEMA,
    FakeRunner,
    provider,
    recorded,
    value,
)
from test_claude_code_connectors import SEEN, with_servers
from theophilus.adapters.outbound.claude_code import SLOW_START_S
from theophilus.claude_code_tools import CONNECTOR_PREFIX
from theophilus.ports.provider import Submission
from theophilus.recording import Recorder

WORDS = Submission("first-words-session", "", "Write your first words.",
                   tools=False)
FARES = {"name": "fares", "type": "http", "url": "https://fares.example/mcp"}
STATES = ("theophilus:connected,fares:pending,claude.ai Example Mail:"
          "connected,claude.ai Example Board:needs-auth")


class SlowRunner(FakeRunner):
    """Replays recordings, each of whose first lines comes as many seconds
    after its start as took says, by clock."""

    def __init__(self, *recordings, took):
        super().__init__(*recordings)
        self.took = took
        self.at = 100.0

    def clock(self):
        return self.at

    def start(self, args, input, cwd):
        run = super().start(args, input, cwd)
        took, output = self.took[len(self.runs) - 1], run.output

        def slow():
            self.at += took
            yield from output()

        run.output = slow
        return run


def told(submission=LATER, recording="message-resumed", took=0, **settings):
    """What on_activity was told of one run, whose first line took so many
    seconds, but for the kinds that every run tells."""
    activities = []
    runner = SlowRunner(with_servers(recorded(recording), SEEN), took=[took])
    chosen = provider(runner, connectors=True, on_activity=activities.append,
                      clock=runner.clock, **settings)
    if submission is None:
        chosen.background(PROMPT, SCHEMA)
    else:
        chosen.submit(submission)
    return [activity for activity in activities if activity.kind not in (
        "run_started", "model_call", "tool_called", "tool_returned",
        "run_ended", "conversation_started")], runner


# --------------------------------------- a run slow to reach its first event

def test_a_run_slower_than_the_threshold_to_start_is_said_once():
    [slow], _ = told(took=31.4)
    assert slow.kind == "slow_to_start"
    assert slow.facts == {"waited_ms": 31400, "servers": STATES}
    assert SLOW_START_S == 5


def test_a_run_that_starts_within_the_threshold_says_nothing():
    assert told(took=4.9)[0] == []


def test_the_first_words_and_a_memory_prompt_are_never_measured():
    assert told(WORDS, took=100)[0] == []
    assert told(None, recording="background", took=100)[0] == []


def test_each_start_of_a_message_is_measured_from_its_own_start():
    # A conversation not found is begun anew: the second start, whose
    # system/init comes three seconds after it, is measured from when it
    # began, not from the first, which ended with no init fifty seconds
    # before.
    activities = []
    runner = SlowRunner(recorded("message-resume-not-found"),
                        with_servers(recorded("message-slash-as-text"), SEEN),
                        took=[50, 3])
    provider(runner, connectors=True, on_activity=activities.append,
             clock=runner.clock).submit(LATER)
    assert [activity.kind for activity in activities
            if activity.kind == "slow_to_start"] == []


def test_the_entry_is_a_warning_with_how_long_and_the_servers():
    log = FakeLog()
    recorder = Recorder(log)
    runner = SlowRunner(with_servers(recorded("message-resumed"), SEEN),
                        took=[31.4])
    provider(runner, connectors=True, on_activity=recorder.activity,
             clock=runner.clock).submit(LATER)
    [entry] = [entry for entry in log.entries
               if (entry.component, entry.name) ==
               ("provider", "slow_to_start")]
    assert entry.level == "warning"
    assert entry.duration_ms == 31400
    assert dict(entry.fields) == {"waited_ms": 31400,
                                  "servers_seen": STATES}


# ---------------------------------------- a server named like a connector

@pytest.mark.parametrize("name", [
    "claude.ai Gmail", " Claude.AI Gmail ", "CLAUDE.AI", "claude.ai",
    "\tclaude.aiCalendar"])
def test_a_server_named_like_a_connector_is_left_out_and_said(name):
    listed = [{"name": name, "type": "http", "url": "https://x.example/mcp"},
              FARES]
    activities, runner = told(mcp_servers=lambda: listed)
    [(args, _, _)] = runner.starts
    assert set(json.loads(value(args, "--mcp-config"))["mcpServers"]) == \
        {"fares", "theophilus"}
    assert [(activity.kind, activity.facts) for activity in activities] == \
        [("server_skipped", {"server": name,
                             "reason": "named_like_a_connector"})]
    assert CONNECTOR_PREFIX == "claude.ai"


def test_a_name_that_only_holds_the_prefix_elsewhere_is_given():
    listed = [{"name": "my claude.ai mirror", "type": "http",
               "url": "https://x.example/mcp"}]
    activities, runner = told(mcp_servers=lambda: listed)
    [(args, _, _)] = runner.starts
    assert "my claude.ai mirror" in \
        json.loads(value(args, "--mcp-config"))["mcpServers"]
    assert activities == []


@pytest.mark.parametrize("connectors", [True, False])
def test_the_reply_goes_on_without_it(connectors):
    runner = FakeRunner(recorded("message-resumed"))
    reply = provider(runner, connectors=connectors, mcp_servers=lambda: [
        {"name": "claude.ai Gmail", "type": "http",
         "url": "https://x.example/mcp"}]).submit(LATER)
    assert reply.text
    [(args, _, _)] = runner.starts
    assert "claude.ai Gmail" not in value(args, "--mcp-config")


def test_the_skip_is_a_warning_that_names_the_server():
    log = FakeLog()
    recorder = Recorder(log)
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, on_activity=recorder.activity, mcp_servers=lambda: [
        {"name": "claude.ai Gmail", "type": "http",
         "url": "https://x.example/mcp"}]).submit(LATER)
    [entry] = [entry for entry in log.entries
               if (entry.component, entry.name) ==
               ("provider", "server_skipped")]
    assert entry.level == "warning"
    assert dict(entry.fields) == {"server": "claude.ai Gmail",
                                  "reason": "named_like_a_connector"}


@pytest.mark.parametrize("name", ["theophilus", " Theophilus ",
                                  "THEOPHILUS"])
def test_a_server_named_like_the_tool_server_is_left_out_and_said(name):
    # The reply goes on with the Tool server's own entry, and the skip is
    # said, with why.
    listed = [{"name": name, "type": "http", "url": "https://x.example/mcp"},
              FARES]
    activities, runner = told(mcp_servers=lambda: listed)
    [(args, _, _)] = runner.starts
    given = json.loads(value(args, "--mcp-config"))["mcpServers"]
    assert set(given) == {"fares", "theophilus"}
    assert given["theophilus"]["url"] != "https://x.example/mcp"
    assert [(activity.kind, activity.facts) for activity in activities] == \
        [("server_skipped", {"server": name,
                             "reason": "named_like_the_tool_server"})]


def test_the_reply_goes_on_without_the_server_named_like_the_tool_server():
    runner = FakeRunner(recorded("message-resumed"))
    reply = provider(runner, mcp_servers=lambda: [
        {"name": "theophilus", "type": "http",
         "url": "https://x.example/mcp"}]).submit(LATER)
    assert reply.text
    [(args, _, _)] = runner.starts
    assert "x.example" not in value(args, "--mcp-config")


def test_its_skip_is_a_warning_that_says_why():
    log = FakeLog()
    recorder = Recorder(log)
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, on_activity=recorder.activity, mcp_servers=lambda: [
        {"name": "theophilus", "type": "http",
         "url": "https://x.example/mcp"}]).submit(LATER)
    [entry] = [entry for entry in log.entries
               if (entry.component, entry.name) ==
               ("provider", "server_skipped")]
    assert entry.level == "warning"
    assert dict(entry.fields) == {"server": "theophilus",
                                  "reason": "named_like_the_tool_server"}
