"""The connectors' setting and the compaction, through the Claude Code
adapter, replayed through the fake runner of test_claude_code.py.

- Whether the account's connectors are on may be a function, read
  once as each message's run starts, as the setting that allows every
  shell command is, so that a change holds from the next message with no
  restart; never for the first words' run or a memory prompt, which never
  have them; and what it raises is raised, and nothing starts.
- A message's run and the first words' run are started with Claude Code's own
  compaction off, with the connectors on and off alike; a memory prompt is one
  prompt, and is given nothing for it."""

import json

import pytest

from test_claude_code import (
    LATER,
    MESSAGE_ENV,
    PROMPT,
    SCHEMA,
    WAITED_FOR,
    FakeRunner,
    provider,
    recorded,
    value,
)
from theophilus.adapters.outbound.claude_code import (
    NO_AUTO_COMPACT,
)
from theophilus.ports.provider import Submission

WORDS = Submission("first-words-session", "", "Write your first words.",
                   tools=False)


class Switch:
    """Whether the connectors are on, as the user's settings give it, with
    how many times it was read."""

    def __init__(self, *values):
        self.values = list(values)
        self.reads = 0

    def __call__(self):
        self.reads += 1
        value = self.values.pop(0) if len(self.values) > 1 else \
            self.values[0]
        if isinstance(value, Exception):
            raise value
        return value


def settings(args):
    return json.loads(value(args, "--settings"))


def message_runs(switch, count):
    runner = FakeRunner(*[recorded("message-resumed")] * count)
    chosen = provider(runner, connectors=switch)
    for _ in range(count):
        chosen.submit(LATER)
    return [args for args, _, _ in runner.starts]


# -------------------------------------------- the connectors, read per run

def test_a_change_holds_from_the_next_message(tmp_path):
    switch = Switch(True, False, True)
    first, second, third = message_runs(switch, 3)
    assert "--strict-mcp-config" not in first
    assert settings(first)["env"] == MESSAGE_ENV
    assert "--strict-mcp-config" in second
    assert settings(second)["env"] == WAITED_FOR["env"]
    assert settings(second)["disableClaudeAiConnectors"] is True
    assert "--strict-mcp-config" not in third
    assert switch.reads == 3


@pytest.mark.parametrize("given", [None, 1, "on", "true"])
def test_only_true_turns_them_on(given):
    [args] = message_runs(Switch(given), 1)
    assert "--strict-mcp-config" in args
    assert settings(args)["disableClaudeAiConnectors"] is True


def test_they_are_read_once_for_each_message():
    switch = Switch(True)
    message_runs(switch, 2)
    assert switch.reads == 2


def test_the_first_words_and_a_memory_prompt_never_read_them():
    switch = Switch(True)
    runner = FakeRunner(recorded("message-resumed"), recorded("background"))
    chosen = provider(runner, connectors=switch)
    chosen.submit(WORDS)
    chosen.background(PROMPT, SCHEMA)
    assert switch.reads == 0
    for args, _, _ in runner.starts:
        assert settings(args)["disableClaudeAiConnectors"] is True


def test_what_the_reading_raises_is_raised_and_nothing_starts():
    runner = FakeRunner(recorded("message-resumed"))
    with pytest.raises(OSError):
        provider(runner, connectors=Switch(OSError("unreadable"))).submit(
            LATER)
    assert runner.starts == []


# ------------------------------------------- Claude Code's own compaction

@pytest.mark.parametrize("connectors", [True, False])
def test_a_messages_run_never_compacts_by_itself(connectors):
    [args] = message_runs(Switch(connectors), 1)
    assert settings(args)["autoCompactEnabled"] is False
    assert NO_AUTO_COMPACT == {"autoCompactEnabled": False}


def test_the_first_words_run_never_compacts_by_itself():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner).submit(WORDS)
    [(args, _, _)] = runner.starts
    assert settings(args)["autoCompactEnabled"] is False


def test_a_memory_prompt_is_given_nothing_for_it():
    runner = FakeRunner(recorded("background"))
    provider(runner).background(PROMPT, SCHEMA)
    [(args, _, _)] = runner.starts
    assert "autoCompactEnabled" not in settings(args)
