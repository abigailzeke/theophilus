"""The Provider port's adapter for Claude Code, and the setting that allows
every shell command (docs/theophilus.md, 5.4 and 8.1): the setting is read
once, when a message's run starts, through what the adapter is given for
it, and a run started while it is on is started with the provider's own
rule that allows its shell tool, the bare Bash among the tools allowed
unasked, as the run of Claude Code 2.1.341 that proved the mechanism was
started; any other run is started exactly as before. Run against the
recordings of Claude Code 2.1.341, replayed through the fake runner of
test_claude_code.py."""

import pytest

from test_claude_code import (
    LATER,
    SLASH_CLEAR,
    FakeRunner,
    as_passed,
    provider,
    recorded,
    value,
)
from theophilus.adapters.outbound.claude_code import (
    SHELL_RULE,
    ClaudeCodeProvider,
)

SEARCH = "mcp__theophilus__search_memory"


def allowed(args):
    """The tools a run allows unasked: every value after --allowedTools, up
    to the next flag."""
    if "--allowedTools" not in args:
        return []
    at = args.index("--allowedTools") + 1
    given = []
    while at < len(args) and not args[at].startswith("--"):
        given.append(args[at])
        at += 1
    return given


def test_the_rule_is_the_bare_shell_tool():
    assert SHELL_RULE == "Bash"


def test_a_run_started_under_the_setting_allows_the_shell_tool_unasked():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, every_shell_command=lambda: True).submit(LATER)
    [(args, _, _)] = runner.starts
    at = args.index("--allowedTools")
    # As a real run passed it: the search tool, then the shell tool,
    # each a value of the one flag, and the permission tool after them.
    assert args[at:at + 4] == ["--allowedTools", SEARCH, "Bash",
                               "--permission-prompt-tool"]
    assert args.count("--allowedTools") == 1
    # Nothing else changes: the run is the recorded one, the rule added.
    expected = as_passed(recorded("message-resumed"), LATER.session)
    expected[expected.index(SEARCH) + 1:expected.index(SEARCH) + 1] = \
        ["Bash"]
    assert args == expected


@pytest.mark.parametrize("given", [
    {"every_shell_command": lambda: False}, {"every_shell_command": None}, {},
], ids=["off", "none", "not given"])
def test_any_other_run_is_started_exactly_as_before(given):
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, **given).submit(LATER)
    [(args, input, _)] = runner.starts
    assert (args, input) == (as_passed(recorded("message-resumed"),
                                       LATER.session),
                             recorded("message-resumed")["input"])
    assert allowed(args) == [SEARCH]


def test_with_no_tool_server_the_shell_tool_is_allowed_alone():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, every_shell_command=lambda: True).submit(LATER)
    [(args, _, _)] = runner.starts
    assert allowed(args) == ["Bash"]
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, every_shell_command=lambda: False).submit(LATER)
    [(args, _, _)] = runner.starts
    assert "--allowedTools" not in args


def test_the_setting_is_read_once_for_a_message_before_anything_starts():
    reads = []
    runner = FakeRunner(recorded("message-resume-not-found"),
                        recorded("message-slash-as-text"))

    def read():
        reads.append(len(runner.starts))
        return True

    provider(runner, every_shell_command=read).submit(SLASH_CLEAR)
    # Read before the first start, and not again when the conversation is
    # begun anew: both starts are the one message's run, and carry it.
    assert reads == [0]
    resume, new = (args for args, _, _ in runner.starts)
    assert allowed(resume) == allowed(new) == [SEARCH, "Bash"]


def test_each_messages_run_reads_it_as_it_starts():
    said = iter([True, False, True])
    runner = FakeRunner(*[recorded("message-resumed")] * 3)
    chosen = provider(runner, every_shell_command=lambda: next(said))
    for _ in range(3):
        chosen.submit(LATER)
    assert [allowed(args) for args, _, _ in runner.starts] == [
        [SEARCH, "Bash"], [SEARCH], [SEARCH, "Bash"]]


@pytest.mark.parametrize("held", [1, "true", "on", [True], None])
def test_only_true_starts_a_run_with_the_rule(held):
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, every_shell_command=lambda: held).submit(LATER)
    [(args, _, _)] = runner.starts
    assert allowed(args) == [SEARCH]


def test_a_memory_prompt_never_reads_the_setting_and_allows_nothing():
    def read():
        raise AssertionError("a memory prompt read the setting")

    runner = FakeRunner(recorded("background"))
    ClaudeCodeProvider(runner, every_shell_command=read).background(
        "Give the number of wheels a bicycle has.",
        {"type": "object", "properties": {"wheels": {"type": "integer"}}})
    [(args, _, _)] = runner.starts
    assert "--allowedTools" not in args and "Bash" not in args


def test_a_setting_that_cannot_be_read_starts_nothing():
    def read():
        raise RuntimeError("the setting could not be read")

    runner = FakeRunner(recorded("message-resumed"))
    with pytest.raises(RuntimeError):
        provider(runner, every_shell_command=read).submit(LATER)
    assert runner.starts == []


def test_it_can_be_given_once_made_as_the_tool_server_is():
    runner = FakeRunner(recorded("message-resumed"))
    made = provider(runner)
    made.every_shell_command = lambda: True
    made.submit(LATER)
    [(args, _, _)] = runner.starts
    assert allowed(args) == [SEARCH, "Bash"]
