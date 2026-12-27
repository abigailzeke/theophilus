"""No member of a port goes unlogged: the ports are found by scanning the
modules of theophilus.ports, so a port added later, or a member added to
one, fails here until its describer is written in the recording module,
and the decision about its fields is made, not forgotten. The same for
User settings. The Log port is the one port not recorded, since its reads
are never logged. A call across a port is an entry of its caller's; a
call of User settings is an entry of user_settings's own, with caller
naming who made it."""

import importlib
import inspect
import pkgutil
import types
from dataclasses import replace
from typing import Generic, Protocol, runtime_checkable

import pytest

import theophilus.ports
from log_support import fake_log  # noqa: F401
from theophilus.ports.log import Log
from theophilus.ports.module_server import (
    ModuleUnavailable,
    Operation,
    Reached,
)
from theophilus.ports.panel_server import Held, Offered, PanelsUnavailable
from theophilus.ports.secret_store import ClientKeyUnavailable
from theophilus.recording import TABLES, Recorded, Recorder, Table
from theophilus.user_settings import UserSettings


def interfaces(modules=None):
    """Every Protocol defined in a module of theophilus.ports, whether it
    is runtime-checkable or not, the Log port aside, by its module's name;
    or in the modules given. One that another of its module extends is
    found with that other, which has its members; and a second that none
    extends is found by the module's name and its own."""
    if modules is None:
        modules = [importlib.import_module(f"theophilus.ports.{module.name}")
                   for module in pkgutil.iter_modules(
                       theophilus.ports.__path__)]
    found = {}
    for loaded in modules:
        declared = [value for value in vars(loaded).values()
                    if inspect.isclass(value) and
                    value.__module__ == loaded.__name__ and
                    getattr(value, "_is_protocol", False) and
                    value is not Log]
        for value in declared:
            if any(value in other.__mro__[1:] for other in declared):
                continue
            name = loaded.__name__.rpartition(".")[2]
            found[f"{name}.{value.__name__}" if name in found
                  else name] = value
    return found


def members(interface):
    """The public members of an interface or a class, with those it takes
    from what it extends."""
    return sorted({name for base in interface.__mro__
                   if base not in (object, Protocol, Generic)
                   for name, value in vars(base).items()
                   if callable(value) and not name.startswith("_")})


def unrecorded(given, tables):
    """Each interface of given with no table, and each member of one with
    no describer in its table."""
    problems = []
    for name, interface in sorted(given.items()):
        table = next((table for table in tables.values()
                      if table.interface is interface), None)
        if table is None:
            problems.append(f"{name}: no table of describers")
            continue
        problems += [f"{name}.{member}: no describer"
                     for member in members(interface)
                     if member not in table.members]
    return problems


ALL = {**interfaces(), "user_settings": UserSettings}


def test_the_ports_are_found_by_scanning():
    assert {"memory", "provider", "secret_store"} <= set(interfaces())
    assert "log" not in interfaces()


def test_a_port_declared_without_runtime_checkable_is_found_too():
    notifier = types.ModuleType("theophilus.ports.notifier")

    class Notifier(Protocol):
        def notify(self, text: str) -> None:
            ...

    Notifier.__module__ = notifier.__name__
    notifier.Notifier = Notifier
    found = interfaces([notifier])
    assert found == {"notifier": Notifier}
    assert unrecorded(found, TABLES) == ["notifier: no table of describers"]


def test_a_port_that_extends_another_is_found_with_all_its_members():
    grown = types.ModuleType("theophilus.ports.grown")

    class Reads(Protocol):
        def read(self): ...

    class Grown(Reads, Protocol):
        def write(self): ...

    class Other(Protocol):
        def look(self): ...

    for declared in (Reads, Grown, Other):
        declared.__module__ = grown.__name__
        setattr(grown, declared.__name__, declared)
    assert interfaces([grown]) == {"grown": Grown, "grown.Other": Other}
    assert members(Grown) == ["read", "write"]


def test_every_port_and_every_member_has_its_describers():
    assert unrecorded(ALL, TABLES) == []


def test_a_port_or_a_member_added_later_is_found_unrecorded():
    @runtime_checkable
    class Notifier(Protocol):
        def notify(self, text: str) -> None:
            ...

    class Grown(Protocol):
        def set_parties(self, parties): ...
        def forget(self): ...

    tables = dict(TABLES)
    tables["memory"] = Table(Grown, "memory", (), TABLES["memory"].members)
    assert unrecorded({"notifier": Notifier}, TABLES) == [
        "notifier: no table of describers"]
    assert unrecorded({"memory": Grown}, tables) == [
        "memory.forget: no describer"]


class Spy:
    """Takes any call of any member, and gives back what it is told to, or
    raises it."""

    def __init__(self, raising=None):
        self.raising = raising
        self.calls = []

    def __getattr__(self, name):
        def member(*args, **kwargs):
            self.calls.append(name)
            if self.raising is not None:
                raise self.raising
            return object()
        return member


def component(part, caller):
    """The component of an entry of part's, called by caller: the
    caller's, but User settings' own."""
    return "user_settings" if part == "user_settings" else caller


CASES = [(part, member) for part, interface in sorted(ALL.items())
         for member in members(interface)]

# What is recorded only when it fails: each goes with a call of the
# memory's, or with a read of the App's, that has an entry of its own.
SILENT = {"panel_server.panels"} | {f"conversation.{member}" for member in (
    "add_messages", "add_waiting", "close", "count", "count_at", "filled",
    "exchange", "forget_attachment", "holds", "latest_updates",
    "save_update", "unfinished", "unreplied", "waiting")}


def test_what_is_silent_is_a_member_of_its_port():
    assert SILENT <= {f"{part}.{member}" for part, member in CASES}


@pytest.mark.parametrize("part, member", CASES,
                         ids=[f"{part}.{member}" for part, member in CASES])
def test_a_call_through_a_proxy_records_exactly_one_entry_or_none_if_silent(
        fake_log, part, member):
    spy = Spy()
    proxy = Recorded(spy, "chat_turn", Recorder(fake_log), TABLES[part])
    getattr(proxy, member)("one", 2)
    assert spy.calls == [member]
    if f"{part}.{member}" in SILENT:
        assert fake_log.entries == []
        return
    assert [(entry.component, entry.name, entry.outcome)
            for entry in fake_log.entries] == \
        [(component(part, "chat_turn"), f"{part}.{member}", "ok")]
    if part == "user_settings":
        assert fake_log.entries[0].fields["caller"] == "chat_turn"


class Refused(Exception):
    pass


def test_a_proxy_of_failures_alone_records_no_call_that_succeeds(fake_log):
    given = dict(caller="memory", part="memory", failures_alone=True)
    recorder = Recorder(fake_log)
    recorder.proxy(Spy(), **given).consolidation_state("s-1")
    assert fake_log.entries == []
    with pytest.raises(Refused):
        recorder.proxy(Spy(raising=Refused()),
                       **given).consolidation_state("s-1")
    [entry] = fake_log.entries
    assert (entry.component, entry.name, entry.outcome) == \
        ("memory", "memory.consolidation_state", "Refused")


@pytest.mark.parametrize("part, member", CASES,
                         ids=[f"{part}.{member}" for part, member in CASES])
def test_a_call_that_raises_is_recorded_by_its_class_and_raised_again(
        fake_log, part, member):
    error = Refused("a SENTINEL of what was asked")
    proxy = Recorded(Spy(raising=error), "worker", Recorder(fake_log),
                     TABLES[part])
    with pytest.raises(Refused) as raised:
        getattr(proxy, member)()
    assert raised.value is error
    [entry] = fake_log.entries
    assert (entry.component, entry.name, entry.outcome, entry.level) == \
        (component(part, "worker"), f"{part}.{member}", "Refused", "error")
    assert "SENTINEL" not in repr(entry)


def test_a_module_that_was_reached_is_kept_by_how_many_operations_it_has(
        fake_log):
    key = "SENTINEL" * 8
    found = Reached("http://127.0.0.1:1/mcp", key, (
        Operation("SENTINEL"), Operation("SENTINEL-2", True, True)))
    assert "SENTINEL" not in repr(replace(found, operations=()))

    class Module:
        def reached(self):
            return found

    assert Recorder(fake_log).proxy(
        Module(), "provider", "module_server").reached() is found
    [entry] = fake_log.entries
    assert (entry.level, entry.outcome, entry.fields) == (
        "debug", "ok", {"count": 2})


def test_a_module_that_was_missed_is_kept_by_its_id_and_the_reason(fake_log):
    proxy = Recorder(fake_log).proxy(
        Spy(ModuleUnavailable("lamp", "no_answer")), "provider",
        "module_server")
    with pytest.raises(ModuleUnavailable):
        proxy.reached()
    [entry] = fake_log.entries
    assert (entry.component, entry.name, entry.level, entry.fields) == (
        "provider", "module_server.reached", "warning",
        {"server": "lamp", "reason": "no_answer"})


@pytest.mark.parametrize("read", ["read_client_key", "read_host_key"])
def test_a_clients_key_that_cannot_be_read_is_told_by_the_module_it_misses(
        fake_log, read):
    proxy = Recorder(fake_log).proxy(
        Spy(ClientKeyUnavailable("SENTINEL", reason="key_missing")),
        "provider", "secret_store")
    with pytest.raises(ClientKeyUnavailable):
        getattr(proxy, read)("lamp")
    assert fake_log.entries == []


def test_a_panel_of_a_modules_that_was_read_is_kept_by_no_word_of_it(
        fake_log):
    held = Held(({"SENTINEL": "SENTINEL"},))

    class Module:
        def read(self, panel, day):
            return held

    assert Recorder(fake_log).proxy(
        Module(), "dashboard", "panel_server").read(
        Offered("SENTINEL", "SENTINEL"), "SENTINEL") is held
    [entry] = fake_log.entries
    assert (entry.component, entry.name, entry.level, entry.fields) == (
        "dashboard", "panel_server.read", "debug", {})


@pytest.mark.parametrize("member", ["panels", "read"])
def test_a_modules_panels_that_cannot_be_read_are_told_by_the_panel_it_leaves(
        fake_log, member):
    proxy = Recorder(fake_log).proxy(
        Spy(PanelsUnavailable("lamp", "store_unavailable", "SENTINEL")),
        "dashboard", "panel_server")
    with pytest.raises(PanelsUnavailable):
        getattr(proxy, member)()
    assert fake_log.entries == []
