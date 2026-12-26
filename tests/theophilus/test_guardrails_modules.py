"""Guardrails, for an operation of a module, a service installed with
Theophilus: it is decided by what its module declares of it and by whose the
call is, and never by its name, before any grant. One that reads is allowed to
whoever calls it; one that changes the module alone is allowed at the agent's
own call while a message is being answered, and to nobody else; and any other
is the user's to allow, as a tool of a connection is. The operations are named
at random, and whose a call is comes from Callers, as the run's stream tells
it."""

import threading

import pytest

from log_support import fake_log  # noqa: F401
from module_support import PATIENCE, drawn
from test_guardrails import ALLOW, Kit
from theophilus.callers import Callers
from theophilus.guardrails import DECIDED_BY, Decided
from theophilus.ports.module_server import Operation
from theophilus.recording import REFUSING, Recorder
from theophilus.user_settings import Grant

KINDS = {"reads": Operation("", reads=True, closed=True),
         "reads, of an open world": Operation("", reads=True),
         "closed": Operation("", closed=True),
         "open": Operation("")}
AGENT, SUBAGENT, NOBODY = "toolu_agent", "toolu_subagent", "toolu_nobody"
CALLERS = {"the agent": AGENT, "a subagent": SUBAGENT, "nobody": NOBODY,
           "no ID": None, "an ID that is no text": 7}


class Modules(Kit):
    """Guardrails that knows an operation of each kind, by a full name that
    is made up, and whose two calls are."""

    def __init__(self, directory, wait=0.0):
        self.names = {kind: f"mcp__{drawn()}__{drawn()}" for kind in KINDS}
        self.callers = Callers(wait)
        self.callers.called(AGENT, None)
        self.callers.called(SUBAGENT, "a71c")
        super().__init__(
            directory, agents_own=self.callers.agents_own,
            operation={self.names[kind]: operation
                       for kind, operation in KINDS.items()}.get)

    def call(self, kind, caller=AGENT):
        return self.ask(self.names[kind], {drawn(): drawn()}, caller)


@pytest.fixture
def modules(tmp_path):
    made = Modules(tmp_path)
    yield made
    made.unwatch(drain=2)


def decided(asked):
    """What an immediate decision came to: its answer, and its word."""
    assert isinstance(asked, Decided)
    return asked.wait(0)["behavior"], asked.by


@pytest.mark.parametrize("caller", CALLERS.values(), ids=CALLERS)
@pytest.mark.parametrize("kind", ["reads", "reads, of an open world"])
def test_an_operation_that_reads_is_allowed_to_whoever_calls_it(
        modules, kind, caller):
    assert modules.call(kind, caller).wait(0) == ALLOW
    with modules.guardrails.turn():
        assert decided(modules.call(kind, caller)) == ("allow", "module")
        modules.guardrails.run_ends()
        assert decided(modules.call(kind, caller)) == ("deny", "run_ending")
    assert modules.events == []


def test_a_change_of_the_module_alone_is_allowed_at_the_agents_own_call(
        modules):
    with modules.guardrails.turn():
        assert modules.call("closed").wait(0) == ALLOW
        assert decided(modules.call("closed")) == ("allow", "module")
    assert modules.events == []


@pytest.mark.parametrize("caller, told", [
    (SUBAGENT, "a subagent made this call"),
    (NOBODY, "could not be told"), (None, "could not be told"),
    (7, "could not be told"), (["x"], "could not be told")])
def test_anybody_elses_change_is_refused_and_left_to_the_agent(
        modules, caller, told):
    with modules.guardrails.turn():
        asked = modules.call("closed", caller)
        assert decided(asked) == ("deny", "module_refused")
        message = asked.wait(0)["message"]
        assert told in message and "to the agent" in message
        assert message.startswith("Nothing was changed: ")
    assert modules.events == []


@pytest.mark.parametrize("caller", CALLERS.values(), ids=CALLERS)
def test_no_change_is_made_while_no_message_is_being_answered(
        modules, caller):
    """Though the calls of the latest run are known still."""
    with modules.guardrails.turn():
        pass
    asked = modules.call("closed", caller)
    assert decided(asked) == ("deny", "no_turn")
    assert "no message is being answered" in asked.wait(0)["message"]


@pytest.mark.parametrize("caller", CALLERS.values(), ids=CALLERS)
def test_no_change_is_made_once_the_run_is_being_ended(modules, caller):
    with modules.guardrails.turn():
        modules.guardrails.run_ends()
        assert decided(modules.call("closed", caller)) == (
            "deny", "run_ending")
    modules.guardrails.stop()
    assert decided(modules.call("closed", caller)) == ("deny", "stopped")


@pytest.mark.parametrize("caller", CALLERS.values(), ids=CALLERS)
def test_any_other_is_the_users_to_allow_as_a_connections_is(modules, caller):
    name = modules.names["open"]
    assert decided(modules.call("open", caller)) == ("deny", "no_turn")
    with modules.guardrails.turn():
        modules.guardrails.run_tools([name])
        asked = modules.call("open", caller)
        assert asked.wait(0) is None
        [waiting] = modules.guardrails.waiting()
        assert (waiting.tool, [grant.tool for grant in waiting.offered]) == (
            name, [name])
        modules.guardrails.answer(waiting.id, "always")
        assert asked.wait(0) == ALLOW
        assert decided(modules.call("open", caller)) == ("allow", "grant")


def test_a_saved_grant_gives_nobody_a_change(modules):
    """As one that was saved when a connection of the user's had the name."""
    modules.settings.add_grants([
        Grant(name, None) for name in modules.names.values()])
    for caller in (SUBAGENT, NOBODY):
        with modules.guardrails.turn():
            assert decided(modules.call("closed", caller)) == (
                "deny", "module_refused")
        assert decided(modules.call("closed", caller)) == ("deny", "no_turn")


def test_a_tool_that_no_module_has_is_decided_as_before(modules):
    with modules.guardrails.turn():
        asked = modules.ask(f"{modules.names['closed']}x")
        assert asked.wait(0) is None


class Told(threading.Thread):
    """Asks for a change whose caller the stream has not told of yet."""

    def __init__(self, modules, call):
        super().__init__(daemon=True)
        self.modules, self.id, self.came = modules, call, None
        # Set as whose the call is begins to be waited for.
        self.waits = threading.Event()
        known = modules.guardrails.agents_own

        def agents_own(call):
            self.waits.set()
            return known(call)
        modules.guardrails.agents_own = agents_own
        self.start()
        assert self.waits.wait(PATIENCE)

    def run(self):
        self.came = self.modules.call("closed", self.id)

    def decided(self):
        self.join(PATIENCE)
        return decided(self.came)


@pytest.mark.parametrize("subagent, comes_to", [
    (None, ("allow", "module")), ("a71c", ("deny", "module_refused"))])
def test_a_caller_told_late_is_waited_for_while_another_request_is_decided(
        tmp_path, subagent, comes_to):
    modules = Modules(tmp_path, wait=PATIENCE)
    with modules.guardrails.turn():
        late = Told(modules, "toolu_late")
        assert decided(modules.call("reads")) == ("allow", "module")
        assert modules.ask().wait(0) is None
        assert late.is_alive()
        modules.callers.called("toolu_late", subagent)
        assert late.decided() == comes_to
    modules.unwatch(drain=2)


@pytest.mark.parametrize("ends, word", [
    (lambda each: each.run_ends(), "run_ending"),
    (lambda each: each.stop(), "stopped")], ids=["the run", "Theophilus"])
def test_a_change_whose_caller_is_told_once_all_is_ending_is_refused(
        tmp_path, ends, word):
    modules = Modules(tmp_path, wait=PATIENCE)
    with modules.guardrails.turn():
        late = Told(modules, "toolu_late")
        ends(modules.guardrails)
        modules.callers.called("toolu_late", None)
        assert late.decided() == ("deny", word)
    modules.unwatch(drain=2)


def test_a_change_whose_caller_is_told_once_the_reply_is_over_is_refused(
        tmp_path):
    modules = Modules(tmp_path, wait=PATIENCE)
    with modules.guardrails.turn():
        late = Told(modules, "toolu_late")
    modules.callers.called("toolu_late", None)
    assert late.decided() == ("deny", "no_turn")
    modules.unwatch(drain=2)


def test_the_log_has_a_word_for_each_and_none_of_the_arguments(
        modules, fake_log):  # noqa: F811
    request = Recorder(fake_log).permissions(modules.guardrails.request)
    name, words = modules.names["closed"], {"text": "MARKER"}
    with modules.guardrails.turn():
        request(name, words, AGENT)
        request(name, words, SUBAGENT)
    request(name, words, AGENT)
    assert [(entry.level, entry.fields) for entry in fake_log.entries] == [
        ("info", {"by": "module", "answer": "allow", "call": AGENT,
                  "tool": name}),
        ("warning", {"by": "module_refused", "answer": "deny",
                     "call": SUBAGENT, "tool": name}),
        ("warning", {"by": "no_turn", "answer": "deny", "call": AGENT,
                     "tool": name})]
    assert {"module", "module_refused"} <= set(DECIDED_BY)
    assert "module_refused" in REFUSING and "module" not in REFUSING

