"""The Provider port's adapter for Claude Code, for the modules, the services
installed with Theophilus: a message's run is given each that the look at its
start reached, by the run's file of servers alone, and the agent is told,
beside the message, of each that was missed. The look here is the test's own,
its IDs and words drawn at random. Replayed through the fake runner of
test_claude_code.py."""

import json
import os
from dataclasses import replace

import pytest

from module_support import drawn
from test_claude_code import (
    LATER,
    PROMPT,
    SCHEMA,
    FakeRunner,
    provider,
    recorded,
    value,
)
from test_claude_code_connectors import with_servers
from test_claude_code_opening import ENDINGS, MISSING, OPENING, QUOTING
from test_mcp_servers_names_and_run_files import ReadingRunner
from theophilus.modules import Look
from theophilus.ports.module_server import NO_ANSWER, Reached
from theophilus.ports.provider import (
    SERVER_STOPPED,
    USER_STOPPED,
    Ending,
    Stop,
    Submission,
)

KEY = "MARKER-" + "7a" * 29
WORDS = Submission("first-words-session", "", "Write your first words.",
                   tools=False)


class Looks:
    """The look at each start of a message's run, counted. A module is there
    by its ID, and one that was missed is told of."""

    def __init__(self, *reached, missed=()):
        self.taken = 0
        self.found = Look(
            {id: Reached(f"http://127.0.0.1:1/{id}", KEY) for id in reached},
            dict.fromkeys(missed, NO_ANSWER),
            "\n".join(f"told of {id}" for id in missed))
        self.ids = (*reached, *missed)

    def __call__(self):
        self.taken += 1
        return self.found


def sent(looks, submission=LATER, *names, **settings):
    """The runs that a submission starts, with the modules of looks: each
    start of the runner's."""
    runner = FakeRunner(*map(recorded, names or ("message-resumed",)))
    provider(runner, modules=looks, reserved=looks.ids,
             **settings).submit(submission)
    return runner.starts


def servers_of(args):
    return json.loads(value(args, "--mcp-config"))["mcpServers"]


def test_a_module_that_was_reached_is_a_server_of_the_run_under_its_id():
    looks = Looks(drawn(), drawn())
    [(args, _, _)] = sent(looks, mcp_servers=lambda: [
        {"name": "fares", "type": "http", "url": "https://fares.example"}])
    servers = servers_of(args)
    assert set(servers) == {"fares", "theophilus", *looks.ids}
    for id in looks.ids:
        assert servers[id] == {
            "type": "http", "url": f"http://127.0.0.1:1/{id}",
            "headers": {"Authorization": f"Bearer {KEY}"},
            "alwaysLoad": True}
    assert "alwaysLoad" not in servers["fares"]


def test_the_key_stands_in_the_runs_own_file_alone_and_goes_with_it(tmp_path):
    folder = tmp_path / "runs"
    folder.mkdir(mode=0o700)
    runner = ReadingRunner(folder, recorded("message-resumed"))
    told = []
    provider(runner, modules=Looks(drawn()), run_files=str(folder),
             on_activity=told.append, on_servers=told.append).submit(LATER)
    [(args, text, _)] = runner.starts
    [files] = runner.found
    assert [(name, mode) for name, (mode, held) in files.items()
            if KEY in held] == [
        (os.path.basename(value(args, "--mcp-config")), 0o600)]
    assert KEY not in " ".join([*args, text, *map(repr, told)])
    assert os.listdir(folder) == []


def test_a_message_takes_one_look_however_many_processes_it_has():
    looks = Looks(drawn(), missed=(drawn(),))
    assert len(sent(looks, LATER, MISSING, "message-resumed")) == 2
    assert looks.taken == 1
    [(args, _, _)] = sent(looks)
    assert looks.taken == 2


def test_a_module_that_was_missed_is_told_in_every_process_of_the_run():
    """Once in each, after what the message quotes and how the replies before
    it were ended, and before what begins a conversation."""
    looks = Looks(drawn(), missed=(drawn(), drawn()))
    whole = replace(LATER, quoting=QUOTING, endings=ENDINGS, opening=OPENING)
    tried, begun = sent(looks, whole, MISSING, "message-resumed")
    told = looks.found.told
    assert tried[1] == f"{LATER.text}\n\n{QUOTING}\n\n{ENDINGS}\n\n{told}"
    assert begun[1] == f"{tried[1]}\n\n{OPENING}"
    for args, _, _ in (tried, begun):
        assert set(servers_of(args)) == {looks.ids[0], "theophilus"}


def test_where_none_was_missed_the_agent_is_given_the_message_as_it_was():
    for looks in (Looks(), Looks(drawn())):
        [(_, text, _)] = sent(looks)
        assert text == LATER.text


def test_the_first_words_and_a_memory_prompt_take_no_look():
    looks = Looks(drawn(), missed=(drawn(),))
    [(args, text, _)] = sent(looks, WORDS)
    assert "--mcp-config" not in args and text == WORDS.text
    runner = FakeRunner(recorded("background"))
    provider(runner, modules=looks).background(PROMPT, SCHEMA)
    [(args, text, _)] = runner.starts
    assert "--mcp-config" not in args and text == PROMPT
    assert looks.taken == 0


@pytest.mark.parametrize("cause", [USER_STOPPED, SERVER_STOPPED])
def test_a_message_that_was_stopped_before_its_run_takes_no_look(cause):
    """No run of it starts, so that no module is asked for it, and none that
    is silent holds up the message after it."""
    looks, runner = Looks(drawn(), missed=(drawn(),)), FakeRunner()
    stop = Stop()
    stop.set(cause)
    reply = provider(runner, modules=looks).submit(replace(LATER, stop=stop))
    assert reply.ended == Ending(cause, started=False)
    assert (runner.starts, looks.taken) == ([], 0)


@pytest.mark.parametrize("reached", [True, False],
                         ids=["reached", "missed"])
def test_a_server_of_the_users_with_a_modules_id_is_left_out_of_the_run(
        reached):
    """Whether or not the module is there: a name is one service's."""
    id = drawn()
    looks = Looks(id) if reached else Looks(missed=(id,))
    done = []
    [(args, _, _)] = sent(looks, on_activity=done.append, mcp_servers=lambda: [
        {"name": id.upper(), "type": "http", "url": "https://x.example"},
        {"name": "fares", "type": "http", "url": "https://fares.example"}])
    assert set(servers_of(args)) == {
        "fares", "theophilus", *([id] if reached else [])}
    [skipped] = [each.facts for each in done if each.kind == "server_skipped"]
    assert skipped == {"server": id.upper(), "reason": "named_like_a_module"}


def test_a_module_that_the_run_names_is_handed_as_one():
    id, handed = drawn(), []
    for source in ("dynamic", None):
        runner = FakeRunner(with_servers(recorded("message-resumed"), [
            {"name": id, "status": "connected", "source": source},
            {"name": "theophilus", "status": "connected", "source": source}]))
        provider(runner, modules=Looks(id),
                 on_servers=handed.append).submit(LATER)
    assert [[each["from"] for each in servers] for servers in handed] == [
        ["module", "tool_server"], ["module", "tool_server"]]
