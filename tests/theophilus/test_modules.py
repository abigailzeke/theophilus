"""What the modules are, as the latest message's run found them: a look at all
of them side by side, what the agent is told of each that was missed, and an
operation by the name that a run calls it by. The modules are stand-ins for the
port, each with an ID and a title drawn at random."""

import threading

import pytest

from module_support import PATIENCE, drawn, entry_of
from theophilus.added import ADDED
from theophilus.module_list import Module
from theophilus.modules import Look, Modules
from theophilus.ports.module_server import (
    KEY_MISSING,
    KEY_REFUSED,
    NO_ANSWER,
    NOT_UNDERSTOOD,
    ModuleUnavailable,
    Operation,
    Reached,
)

REASONS = (NO_ANSWER, KEY_MISSING, KEY_REFUSED, NOT_UNDERSTOOD)


class Server:
    """A module that is as it is told to be."""

    def __init__(self, module, *operations):
        self.module = module
        self.now = Reached(module.address, "k" * 64, operations)

    def reached(self):
        if isinstance(self.now, str):
            raise ModuleUnavailable(self.module.id, self.now)
        return self.now


def a_server(*operations, **members):
    return Server(Module(**entry_of(**members)), *operations)


def modules_of(*servers, left_out=None):
    """The modules of these, of which left_out, a list, is told of operations
    that are left out. With none, no operation may be."""
    def told(*left):
        assert left_out is not None, left
        left_out.append(left)
    return Modules({each.module: each for each in servers}, told)


def test_a_look_has_each_module_that_was_reached_and_each_that_was_missed():
    one, other = a_server(Operation(drawn())), a_server()
    other.now = NO_ANSWER
    modules = modules_of(one, other)
    look = modules.look()
    assert look.reached == {one.module.id: one.now}
    assert look.missed == {other.module.id: NO_ANSWER}
    assert modules.last() is look


def test_before_any_look_and_with_no_module_there_is_nothing():
    server = a_server(Operation("reads"))
    assert modules_of(server).last() == Look() == modules_of().look()
    assert modules_of(server).operation(
        f"mcp__{server.module.id}__reads") is None
    assert (Look().reached, Look().missed, Look().told) == ({}, {}, "")


def test_the_next_look_looks_again():
    server = a_server()
    modules = modules_of(server)
    reached = server.now
    for now in (reached, KEY_REFUSED, reached):
        server.now = now
        assert bool(modules.look().missed) == (now is not reached)


def test_the_modules_are_looked_for_side_by_side():
    """Each waits here until all of them have been asked."""
    asked = threading.Barrier(3)

    class Waiting(Server):
        def reached(self):
            asked.wait(PATIENCE)
            return super().reached()
    servers = [Waiting(Module(**entry_of())) for _ in range(3)]
    assert len(modules_of(*servers).look().reached) == 3


@pytest.mark.parametrize("reason", REASONS)
def test_the_agent_is_told_of_one_that_was_missed_in_one_line(reason):
    server = a_server()
    server.now = reason
    told = modules_of(server, a_server()).look().told
    assert told.count("\n") == 0
    assert told.startswith(f"{ADDED} ") and server.module.title in told
    assert "missing from this reply" in told
    assert server.module.id not in told and server.module.address not in told


def test_the_agent_is_told_what_a_missed_module_keeps_in_the_modules_words():
    """And what it is to say of it, by its title, beside a second one that
    says nothing of what it keeps."""
    server, other = a_server(keeps=f"It keeps {{the}} {drawn()}."), a_server()
    server.now = other.now = NO_ANSWER
    one, another = modules_of(server, other).look().told.split("\n")
    title, keeps = server.module.title, server.module.keeps
    assert one == (
        f"{ADDED} The tools of {title} are missing from this reply, because "
        f"it did not answer. {keeps} If the user asks for any of that, or "
        f"speaks of something that belongs there, say that {title} cannot be "
        "reached now. Do not look for it anywhere else, and do not say that "
        "anything is noted or saved.")
    assert another == (
        f"{ADDED} The tools of {other.module.title} are missing from this "
        "reply, because it did not answer. If the user asks for something "
        "that needs them, say so.")


def test_each_reason_is_told_in_words_of_its_own():
    server, told = a_server(), set()
    for server.now in REASONS:
        told.add(modules_of(server).look().told)
    assert len(told) == len(REASONS)


def test_two_that_were_missed_are_a_line_each_in_the_lists_order():
    one, other = a_server(), a_server()
    one.now, other.now = NO_ANSWER, KEY_MISSING
    lines = modules_of(one, a_server(), other).look().told.split("\n")
    assert [each.module.title in line
            for each, line in zip((one, other), lines, strict=True)] == [
        True, True]


@pytest.mark.parametrize("id, in_a_tool", [
    ("lamp", "lamp"), ("Lamp Oil", "Lamp_Oil"), ("lamp.oil", "lamp_oil")])
def test_an_operation_is_found_by_its_full_name_alone(id, in_a_tool):
    reads = Operation("read_it", reads=True, closed=True)
    server = a_server(reads, Operation("write_it", closed=True), id=id)
    modules = modules_of(server, a_server(Operation("other")))
    modules.look()
    assert modules.operation(f"mcp__{in_a_tool}__read_it") == reads
    for tool in ("read_it", f"mcp__{in_a_tool}__", f"mcp__{in_a_tool}__other",
                 f"mcp__{in_a_tool}__READ_IT", f"mcp__{in_a_tool}__read_it2"):
        assert modules.operation(tool) is None
    server.now = NO_ANSWER
    modules.look()
    assert modules.operation(f"mcp__{in_a_tool}__read_it") is None


@pytest.mark.parametrize("name, in_a_run", [
    ("read.tides", "read_tides"), ("note tide/v1", "note_tide_v1"),
    ("läs-väder", "l_s-v_der"), ("a..b", "a__b"), ("Read-it_2", "Read-it_2")])
def test_an_operation_is_found_by_its_name_as_a_run_has_it(name, in_a_run):
    """Each character changed as Claude Code changes it, and found by no name
    beside that one, its own with them among those."""
    operation = Operation(name, reads=True)
    server = a_server(operation, Operation("other"), id="lamp.oil")
    modules = modules_of(server)
    assert modules.look().reached == {"lamp.oil": server.now}
    assert modules.operation(f"mcp__lamp_oil__{in_a_run}") == operation
    if name != in_a_run:
        assert modules.operation(f"mcp__lamp_oil__{name}") is None


@pytest.mark.parametrize("one, other, in_a_run", [
    ("read.tides", "read_tides", "read_tides"),
    ("läs", "lös", "l_s"), ("same", "same", "same")])
def test_two_operations_that_a_run_calls_by_one_name_are_both_left_out(
        one, other, in_a_run):
    """Whatever each declares, and the others stand: told once at a look, and
    looked for again at the next."""
    stands = Operation("stands", closed=True)
    server = a_server(Operation(one, reads=True), stands, Operation(other))
    told = []
    modules = modules_of(server, a_server(Operation(one)), left_out=told)
    full = f"mcp__{server.module.id}__{in_a_run}"
    assert modules.look().reached[server.module.id].operations == (stands,)
    assert modules.operation(full) is None
    assert told == [(server.module.id, full, "named_twice")]
    server.now = Reached(server.module.address, server.now.key,
                         (Operation(one, reads=True), stands))
    modules.look()
    assert modules.operation(full) == Operation(one, reads=True)
    assert len(told) == 1


def test_one_name_in_two_modules_is_two_operations():
    one, other = (a_server(Operation("read.it", reads=reads))
                  for reads in (True, False))
    modules = modules_of(one, other)
    modules.look()
    assert [modules.operation(f"mcp__{each.module.id}__read_it").reads
            for each in (one, other)] == [True, False]


def test_no_key_is_in_what_a_look_shows_of_itself():
    server = a_server(Operation(drawn()))
    modules = modules_of(server)
    assert server.now.key not in repr(modules.look())
