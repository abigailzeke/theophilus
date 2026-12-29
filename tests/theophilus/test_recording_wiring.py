"""Every adapter is reached only through a recording proxy: Theophilus,
made in a temporary folder with a module and started on port 0, is walked
object by object, through attributes, a partial's function and arguments, a
function's closure, a bound method's object, and lists, tuples, sets and
dicts, and no Mind Palace adapter, conversation record's adapter, Claude
Code adapter, key file adapter, Files adapter, usage file adapter, module's
adapter, adapter of its panels or User settings is reached by any edge but a
proxy's own inner. KeptMemory stands between a proxy and the Mind Palace adapter: it is guarded
as an adapter is, and alone may hold what it stands in front of. Every
function given to the API server, the Scheduler and the Worker is a recording
wrapper, and the Tool server's permissions is the wrapper of Guardrails'
request.

The adapters guarded are read from the composition root: every class it
takes from theophilus.adapters.outbound that has every member of a port,
the Log port aside, as the ports are found by scanning; and User settings.
So the adapter of a port added later is guarded with no change here."""

import functools
import inspect
import json
import types

import pytest

from log_support import eventually
from module_support import entry_of
from test_claude_code import FakeRunner
from test_composition import placed
from test_recording_ports import interfaces, members
from theophilus import composition
from theophilus.composition import Theophilus
from theophilus.conversation_record import KeptMemory
from theophilus.recording import Recorded, recorded
from theophilus.user_settings import UserSettings

OUTBOUND = "theophilus.adapters.outbound"


def guarded(namespace=None, ports=None):
    """The classes the walk guards: each one the composition root takes
    from the outbound adapters that has every member of a port, the Log
    port aside, and User settings."""
    namespace = vars(composition) if namespace is None else namespace
    ports = list(interfaces().values()) if ports is None else ports
    found = {UserSettings, KeptMemory}
    for value in namespace.values():
        if inspect.isclass(value) and \
                value.__module__.startswith(OUTBOUND + ".") and \
                any(all(hasattr(value, member) for member in members(port))
                    for port in ports):
            found.add(value)
    return tuple(sorted(found, key=lambda kind: kind.__name__))


GUARDED = guarded()

SKIPPED = (type, types.ModuleType, types.BuiltinFunctionType,
           types.CodeType, types.FrameType, str, bytes, int, float, bool)


def edges(thing):
    """Each object thing reaches, with the edge's name."""
    if isinstance(thing, functools.partial):
        yield "func", thing.func
        for number, arg in enumerate(thing.args):
            yield f"args[{number}]", arg
        for name, value in thing.keywords.items():
            yield f"keywords[{name}]", value
    if isinstance(thing, types.MethodType):
        yield "__self__", thing.__self__
        yield "__func__", thing.__func__
    if isinstance(thing, types.FunctionType):
        for number, cell in enumerate(thing.__closure__ or ()):
            try:
                yield f"closure[{number}]", cell.cell_contents
            except ValueError:
                pass
        for name, value in vars(thing).items():
            yield name, value
        return
    if isinstance(thing, dict):
        for key, value in thing.items():
            yield "key", key
            yield f"[{key!r}]", value
        return
    if isinstance(thing, (list, tuple, set, frozenset)):
        for number, value in enumerate(thing):
            yield f"[{number}]", value
        return
    if isinstance(thing, Recorded):
        for name in Recorded.__slots__:
            yield name, object.__getattribute__(thing, name)
        return
    held = getattr(thing, "__dict__", None)
    if isinstance(held, dict):
        for name, value in held.items():
            yield name, value
    for name in getattr(type(thing), "__slots__", ()):
        try:
            yield name, object.__getattribute__(thing, name)
        except AttributeError:
            pass


def walked(root):
    """Each guarded object reached by an edge but a proxy's inner, by its
    path; and each reached through a proxy's inner, by its type, with what
    a KeptMemory reached so stands in front of. What a proxy's inner holds
    is walked too."""
    leaks, through, seen = [], set(), set()
    stack = [(root, "theophilus")]
    while stack:
        thing, path = stack.pop()
        if id(thing) in seen or isinstance(thing, SKIPPED) or thing is None:
            continue
        seen.add(id(thing))
        for name, value in edges(thing):
            if isinstance(value, GUARDED):
                if (type(thing), name) in ((Recorded, "inner"),
                                           (KeptMemory, "_inner")):
                    # Walked on, so that what an adapter holds is held to
                    # the same rule.
                    through.add(type(value).__name__)
                    stack.append((value, f"{path}.{name}"))
                    continue
                leaks.append(f"{path}.{name}: {type(value).__name__}")
                continue
            stack.append((value, f"{path}.{name}"))
    return leaks, through


@pytest.fixture
def theophilus(tmp_path):
    modules = tmp_path / "modules.json"
    modules.write_text(json.dumps({"version": 1, "modules": [entry_of()]}))
    made = Theophilus(placed(tmp_path, THEOPHILUS_MODULES=str(modules),
                             THEOPHILUS_RUN_DIR=str(tmp_path / "runs")),
                      runner=FakeRunner())
    made.start()
    yield made
    made.stop()


def test_no_adapter_is_reached_but_through_its_proxy(theophilus):
    leaks, through = walked(theophilus)
    assert leaks == []
    assert through == {"KeptMemory", "MindPalaceMemory",
                       "SqliteConversation", "ClaudeCodeProvider",
                       "KeyFileSecretStore", "McpModule", "McpPanels",
                       "UsageFile", "UserSettings", "WorkspaceFiles"}


def test_a_raw_adapter_kept_anywhere_is_found(theophilus):
    kept = theophilus.memory.inner
    theophilus.leaked = [functools.partial(print, kept),
                         {"raw": kept._inner}]
    leaks, _ = walked(theophilus)
    assert sorted(leaks) == [
        "theophilus.leaked.[0].args[0]: KeptMemory",
        "theophilus.leaked.[1].['raw']: MindPalaceMemory"]


def test_every_function_given_to_the_inbound_adapters_is_recorded(
        theophilus):
    api, scheduler, worker = (theophilus.api, theophilus.scheduler,
                              theophilus.worker)
    for given in (api.chat, api.naming, api.open_session, api.read_messages,
                  api.new_session, api.failed_consolidations,
                  api.retry_consolidation, api.record_attachment,
                  api.attachment, api.remembered, scheduler.wrap_up,
                  scheduler.request_rollup, scheduler.open_session,
                  scheduler.day_start_hour, scheduler.wake,
                  scheduler.forget, worker.memory_task,
                  worker.recover_tasks):
        assert recorded(given), given
    assert isinstance(api.files, Recorded)
    assert isinstance(api.dashboard._choices, Recorded)
    assert recorded(api.dashboard._fill)
    assert recorded(theophilus.tools.permissions)
    assert isinstance(theophilus.tools.memory, Recorded)
    assert isinstance(theophilus.guardrails.settings, Recorded)
    assert api.log is theophilus.log


def test_the_names_the_api_server_reads_are_read_through_its_proxy(
        theophilus):
    assert theophilus.api.names() is None
    assert eventually(lambda: [
        kept for kept in theophilus.log.read(
            level="debug", components=frozenset({"user_settings"})).entries
        if kept.entry.name == "user_settings.read" and
        kept.entry.fields["caller"] == "api_server"])


def test_an_attribute_set_on_a_proxy_reaches_its_adapter(theophilus):
    assert theophilus.provider.inner.tool_server == theophilus.tools.url
    assert theophilus.provider.inner.permission_tool == "approve"
    assert theophilus.memory_provider.inner.empty_directory is not None


def test_the_adapters_guarded_are_read_from_the_composition_root():
    assert {kind.__name__ for kind in GUARDED} == {
        "ClaudeCodeProvider", "KeptMemory", "KeyFileSecretStore",
        "McpModule", "McpPanels", "MindPalaceMemory", "SqliteConversation",
        "UsageFile", "UserSettings", "WorkspaceFiles"}


def test_the_adapter_of_a_port_added_later_is_guarded():
    from typing import Protocol

    class Notifier(Protocol):
        def notify(self, text: str) -> None:
            ...

    class PushNotifier:
        def notify(self, text):
            pass

    PushNotifier.__module__ = f"{OUTBOUND}.push"
    found = guarded({**vars(composition), "PushNotifier": PushNotifier},
                    [*interfaces().values(), Notifier])
    assert PushNotifier in found
