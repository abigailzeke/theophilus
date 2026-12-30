"""The modules, the services installed with Theophilus, on the whole path
through the composition root: modules.json, a made-up module that is a server
of the MCP SDK's, and a stand-in for Claude Code that is a program
(module_claude.py), started as Theophilus starts Claude Code, which calls what
the run was given; and the panels that such a module offers, on the dashboard
as GET /api/dashboard gives it, each change of one told as the notice that an
open App reads it again at. Every ID, title, name and word is drawn at
random."""

import asyncio
import json
import shlex
import socket
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from message_time_support import without_time
from module_claude import READY
from module_support import (
    PATIENCE,
    MadeUp,
    Shown,
    drawn,
    entry_of,
    eventually,
    store_lost,
)
from test_api_server_notices import Listening
from test_composition import http as plain
from test_composition import placed, request
from theophilus import composition
from theophilus.adapters.outbound import mcp_modules
from theophilus.added import ADDED
from theophilus.composition import Theophilus
from theophilus.guardrails import Waiting
from theophilus.modules import Look
from theophilus.offered_file import FILE_NAME as OFFERED
from theophilus.ports.memory import Parties
from theophilus.ports.panel_server import MOST_URI
from theophilus.user_settings import Grant, UserSettings

STAND_IN = Path(__file__).with_name("module_claude.py")
MISSED = "are missing from this reply"


@pytest.fixture(autouse=True)
def patient(monkeypatch):
    """A module that answers is reached on however slow a machine, and one
    that did not is tried again at once. A test of one that does not answer
    gives the time itself."""
    monkeypatch.setattr(composition, "LOOK_WITHIN", PATIENCE)
    monkeypatch.setattr(composition, "PANEL_WITHIN", PATIENCE)
    monkeypatch.setattr(composition, "AGAIN", (0.05,))


class House:
    """A Theophilus in a folder, with the modules that it is given, and the
    stand-in's own folder beside it."""

    def __init__(self, root):
        self.root = root / "house"
        self.stand_in = root / "stand-in"
        self.stand_in.mkdir()
        self.list = self.root / "modules.json"
        self.root.mkdir()
        self.sent = 0
        self.theophilus = None

    def write(self, *entries, **more):
        self.list.write_text(json.dumps(
            {"version": 1, "modules": list(entries), **more}))

    def start(self, servers=(), **more):
        config = placed(self.root, **{
            "THEOPHILUS_MODULES": str(self.list),
            "THEOPHILUS_RUN_DIR": str(self.root / "runs"),
            "THEOPHILUS_PROVIDER_COMMAND": shlex.join(
                [sys.executable, str(STAND_IN), str(self.stand_in)]), **more})
        if not config.settings_dir.exists():
            config.settings_dir.mkdir(mode=0o700)
            settings = UserSettings(config.settings_dir)
            settings.save_names(Parties("Lark", "Ana Lima"))
            for server in servers:
                settings.add_mcp_server(server)
        self.theophilus = Theophilus(config)
        self.theophilus.start()
        return self.theophilus

    def send(self, *calls, text="Good morning."):
        """Send a message whose run makes these calls, and give the reply's
        text."""
        (self.stand_in / "calls.json").write_text(json.dumps(calls))
        self.sent += 1
        status, stream = request(self.theophilus, "POST", "/api/messages",
                                 {"id": f"m-{self.sent}", "text": text})
        assert (status, stream[-1][0]) == (200, "reply"), stream
        return stream[-1][1]["text"]

    @property
    def runs(self):
        """What each process of the stand-in was started with, and what came
        of its calls."""
        return [json.loads(line) for line in
                (self.stand_in / "runs.jsonl").read_text().splitlines()]

    def logged(self, *names):
        """The entries of these names, the oldest first, each by its level
        and its fields, once the log has kept those of the start."""
        def kept():
            return [each.entry for each in reversed(self.theophilus.log.read(
                level="debug", limit=200).entries)]
        eventually(lambda: [each for each in kept()
                            if each.name == "started"])
        return [(each.name, each.level, dict(each.fields))
                for each in kept() if each.name in names]

    def stop(self):
        if self.theophilus is not None:
            self.theophilus.stop()


@pytest.fixture
def house(tmp_path):
    made = House(tmp_path)
    yield made
    made.stop()


@pytest.fixture
def lamp(tmp_path):
    made = MadeUp(tmp_path).start()
    yield made
    made.stop()


def call_of(module, kind, **more):
    return {"server": module.id, "tool": getattr(module.named, kind),
            "given": {drawn(): drawn()}, **more}


def test_a_messages_run_has_the_module_and_calls_it_and_replies(house, lamp):
    house.write(lamp.entry)
    house.start()
    reads, changes = call_of(lamp, "reads"), call_of(lamp, "closed")
    assert house.send(reads, changes) == f"{lamp.said}\n{lamp.said}"
    # Nothing was put to the user, and each call is the module's as it was
    # made, by the ID that the stream and the request had.
    begun = house.runs[-1]
    assert lamp.calls == [
        (call["tool"], call["given"], result["id"])
        for call, result in zip((reads, changes), begun["results"],
                                strict=True)]
    assert begun["servers"][lamp.id]["url"] == lamp.address
    assert eventually(lambda: [
        (fields["by"], fields["answer"], fields["tool"], fields["call"])
        for _, _, fields in house.logged("decided")]) == [
        ("module", "allow", lamp.tool(kind), result["id"])
        for kind, result in zip(("reads", "closed"), begun["results"])]


def test_the_module_is_looked_for_anew_at_each_message(house, lamp):
    house.write(lamp.entry)
    house.start()
    assert house.send(call_of(lamp, "reads")) == lamp.said
    first = lamp.key
    lamp.new_key()
    assert house.send(call_of(lamp, "reads")) == lamp.said
    assert house.runs[-1]["servers"][lamp.id]["headers"] == {
        "Authorization": f"Bearer {lamp.key}"}
    assert first != lamp.key
    lamp.stop()
    assert house.send() == READY
    assert lamp.id not in house.runs[-1]["servers"]
    lamp.start()
    assert house.send(call_of(lamp, "closed")) == lamp.said
    assert MISSED not in house.runs[-1]["text"]


def stopped(lamp):
    lamp.stop()


def key_missing(lamp):
    lamp.key_file.unlink()


def key_open(lamp):
    lamp.key_file.chmod(0o644)


def key_refused(lamp):
    lamp.key = "another"


@pytest.mark.parametrize("comes_about, reason, told", [
    (stopped, "no_answer", "because it did not answer"),
    (key_missing, "key_missing", "because its key is missing"),
    (key_open, "key_refused", "because its key was refused"),
    (key_refused, "key_refused", "because its key was refused")])
def test_the_agent_is_told_once_in_each_process_of_a_module_that_was_missed(
        house, lamp, comes_about, reason, told):
    comes_about(lamp)
    house.write(lamp.entry)
    house.start()
    assert house.send() == READY
    # The first process found no conversation, and the second began one.
    assert len(house.runs) == 2
    line = (f"{ADDED} The tools of {lamp.title} {MISSED}, {told}. "
            f"{lamp.keeps} If the user asks for any of that, or speaks of "
            f"something that belongs there, say that {lamp.title} cannot be "
            "reached now. Do not look for it anywhere else, and do not say "
            "that anything is noted or saved.")
    for run in house.runs:
        assert without_time(run["text"]) == f"Good morning.\n\n{line}"
        assert set(run["servers"]) == {"theophilus"}
    # The memory has the message as the user wrote it.
    assert [message.text for message in
            house.theophilus.memory.read_messages()] == [
        READY, "Good morning."]
    assert eventually(lambda: house.logged("module_server.reached")) == [
        ("module_server.reached", "warning",
         {"server": lamp.id, "reason": reason})]
    assert {level for _, level, _ in house.logged(
        "secret_store.read_client_key")} <= {"debug"}


def test_two_that_say_nothing_are_missed_by_the_time_the_test_gives(
        house, lamp, monkeypatch):
    monkeypatch.setattr(composition, "LOOK_WITHIN", 0.2)
    with socket.create_server(("127.0.0.1", 0)) as one, \
            socket.create_server(("127.0.0.1", 0)) as other:
        silent = [entry_of(clients=str(lamp.clients),
                           address="http://127.0.0.1:"
                           f"{each.getsockname()[1]}/mcp")
                  for each in (one, other)]
        house.write(*silent)
        house.start()
        assert house.send() == READY
    lines = [line for line in house.runs[-1]["text"].splitlines()
             if MISSED in line]
    assert [(entry["title"] in line, "it did not answer" in line)
            for entry, line in zip(silent, lines, strict=True)] == [
        (True, True)] * 2


def test_what_is_not_the_agents_own_change_is_refused(house, lamp):
    house.write(lamp.entry)
    house.start()
    house.theophilus.callers._wait = 0.1
    said = house.send(call_of(lamp, "closed", subagent="a71c"),
                      call_of(lamp, "closed", unseen=True),
                      call_of(lamp, "reads", subagent="a71c"))
    subagents, unseen, read = said.split("\n")
    assert "a subagent made this call" in subagents
    assert "could not be told" in unseen
    assert read == lamp.said
    assert [name for name, _, _ in lamp.calls] == [lamp.named.reads]


def test_an_operation_whose_name_a_run_changes_is_decided_as_what_it_is(
        house, lamp):
    """A read is put to nobody, and a subagent's change is refused, though
    the user has saved a grant of a tool of that name."""
    lamp.named.reads, lamp.named.closed = "read.tides", "läs/väder"
    house.write(lamp.entry)
    theophilus = house.start()
    theophilus.settings.add_grants(
        [Grant(f"mcp__{lamp.id}__l_s_v_der")])
    read, change, others = house.send(
        call_of(lamp, "reads"), call_of(lamp, "closed"),
        call_of(lamp, "closed", subagent="a71c")).split("\n")
    assert (read, change) == (lamp.said, lamp.said)
    assert "a subagent made this call" in others
    assert [name for name, _, _ in lamp.calls] == ["read.tides", "läs/väder"]
    assert eventually(lambda: [
        (fields["by"], fields["answer"], fields["tool"])
        for _, _, fields in house.logged("decided")]) == [
        ("module", "allow", f"mcp__{lamp.id}__read_tides"),
        ("module", "allow", f"mcp__{lamp.id}__l_s_v_der"),
        ("module_refused", "deny", f"mcp__{lamp.id}__l_s_v_der")]
    assert house.logged("module_operations_left_out", "waiting") == []


def test_two_operations_that_a_run_cannot_tell_apart_are_said_in_the_log(
        house, lamp):
    """And the call of one is put to the user, as a tool that no module
    declares."""
    lamp.named.reads, lamp.named.open = "read.tides", "read_tides"
    house.write(lamp.entry)
    theophilus = house.start()

    def answer(event):
        if isinstance(event, Waiting):
            threading.Thread(target=theophilus.guardrails.answer,
                             args=(event.id, "allow")).start()
    theophilus.guardrails.watch(answer)
    assert house.send(call_of(lamp, "reads"), call_of(lamp, "closed")) == \
        f"{lamp.said}\n{lamp.said}"
    name = f"mcp__{lamp.id}__read_tides"
    assert [fields["tool"] for _, _, fields in eventually(
        lambda: house.logged("waiting"))] == [name]
    # Once for the message, whose one look its two processes had.
    assert house.logged("module_operations_left_out") == [
        ("module_operations_left_out", "warning", {
            "server": lamp.id, "tool": name, "reason": "named_twice"})]


def test_a_change_beyond_the_module_is_put_to_the_user(house, lamp):
    house.write(lamp.entry)
    theophilus = house.start()

    def answer(event):
        if isinstance(event, Waiting):
            threading.Thread(target=theophilus.guardrails.answer,
                             args=(event.id, "allow")).start()
    theophilus.guardrails.watch(answer)
    assert house.send(call_of(lamp, "open"), call_of(lamp, "bare")) == \
        f"{lamp.said}\n{lamp.said}"
    assert [fields["tool"] for _, _, fields in eventually(
        lambda: house.logged("waiting"))] == [lamp.tool("open"),
                                              lamp.tool("bare")]


def holding(folder, words):
    """Each file under folder that holds words."""
    return [str(path.relative_to(folder)) for path in folder.rglob("*")
            if path.is_file() and words.encode() in path.read_bytes()]


def test_the_key_stands_in_the_runs_file_alone_and_nowhere_after(
        house, lamp, capfd):
    house.write(lamp.entry)
    theophilus = house.start()
    during = []
    ran = theophilus.servers_seen.ran
    theophilus.provider.on_servers = lambda servers: (
        during.append(holding(house.root, lamp.key)), ran(servers))
    # The key is in the reply of no route, whatever the module's state is.
    routes = ("/api/messages", "/api/mcp-servers", "/api/connections",
              "/api/dashboard", "/api/log?level=debug", "/api/permissions")

    def given():
        return [plain(theophilus.api.address, "GET", route)
                for route in routes]
    house.send(call_of(lamp, "closed"))
    after = given()
    lamp.key = "another"
    house.send()
    after += given()
    assert all(status == 200 for status, _ in after)
    [held], none = during
    assert held.startswith("runs/servers-") and none == [
        each for each in none if each.startswith("runs/servers-")]
    assert not any(lamp.key_file.read_text() in body for _, body in after)
    house.stop()
    assert holding(house.root, lamp.key_file.read_text()) == []
    assert lamp.key_file.read_text() not in "".join(capfd.readouterr())
    arguments = " ".join(arg for run in house.runs for arg in run["args"])
    assert lamp.key_file.read_text() not in arguments


@pytest.mark.parametrize("name", [str.upper, str.title, lambda id: f" {id} "])
def test_a_server_of_the_users_with_the_modules_id_is_kept_and_not_used(
        house, lamp, name):
    house.write(lamp.entry)
    theophilus = house.start(servers=[
        {"name": name(lamp.id), "type": "http", "url": "https://x.example"},
        {"name": "fares", "type": "http", "url": "https://fares.example"}])
    assert house.send(call_of(lamp, "reads")) == lamp.said
    servers = house.runs[-1]["servers"]
    assert set(servers) == {lamp.id, "fares", "theophilus"}
    assert servers[lamp.id]["url"] == lamp.address
    _, connections = request(theophilus, "GET", "/api/connections")
    assert [(each["name"], each["left_out"])
            for each in connections["servers"]] == [
        (name(lamp.id), "named_like_a_module"), ("fares", None)]
    status, refused = request(theophilus, "POST", "/api/connections", {
        "name": lamp.id, "url": "https://x.example"})
    assert status == 400 and refused["error"] == "name_module"
    # The registry has the name once, as the module's.
    _, dashboard = request(theophilus, "GET", "/api/dashboard")
    assert [panel["title"] for panel in dashboard["panels"]
            if lamp.id in panel["id"].casefold()] == [lamp.title]


def panel_of(theophilus, module):
    _, dashboard = request(theophilus, "GET", "/api/dashboard")
    [panel] = [each for each in dashboard["panels"]
               if each["id"] == f"module:{module.id}"]
    return panel


def test_a_module_has_the_generic_panel_hidden_until_the_user_shows_it(
        house, lamp):
    house.write(lamp.entry)
    theophilus = house.start()
    panel = panel_of(theophilus, lamp)
    assert (panel["title"], panel["shown"], panel["kind"]) == (
        lamp.title, False, "module")
    request(theophilus, "PUT", f"/api/dashboard/module:{lamp.id}",
            {"shown": True})
    states = [panel_of(theophilus, lamp)]
    house.send()
    states.append(panel_of(theophilus, lamp))
    lamp.stop()
    house.send()
    states.append(panel_of(theophilus, lamp))
    assert ["not seen" in json.dumps(states[0]),
            "connected" in json.dumps(states[1]),
            "failed" in json.dumps(states[2])] == [True, True, True]
    _, seen = request(theophilus, "GET", "/api/mcp-servers")
    assert [each["name"] for each in seen["servers"]] == ["theophilus"]


def test_a_server_that_a_run_named_is_said_to_be_a_module(house, lamp):
    house.write(lamp.entry)
    theophilus = house.start()
    house.send()
    _, seen = request(theophilus, "GET", "/api/mcp-servers")
    [server] = [each for each in seen["servers"] if each["name"] == lamp.id]
    assert (server["from"], sorted(server["tools"])) == (
        "module", sorted(vars(lamp.named).values()))


@pytest.mark.parametrize("held, reason", [
    (None, "missing"), ("{", "cannot_read"),
    ('{"version": 1, "modules": [{"id": "lamp"}]}', "cannot_read"),
    ('{"version": 2, "modules": []}', "newer_version"),
    ("twice", "named_twice"), ("half a pair", "cannot_read")])
def test_a_list_that_gives_no_module_is_said_and_theophilus_goes_on(
        house, lamp, held, reason):
    if held == "twice":
        house.write(lamp.entry, {**entry_of(), "id": lamp.id.upper()})
    elif held == "half a pair":
        house.write({**lamp.entry, "keeps": "\ud83d"})
    elif held is not None:
        house.list.write_text(held)
    house.start()
    assert house.send() == READY
    assert set(house.runs[-1]["servers"]) == {"theophilus"}
    assert MISSED not in house.runs[-1]["text"]
    assert house.logged("modules_unused") == [
        ("modules_unused", "warning", {"reason": reason})]


def test_a_module_whose_id_is_refused_is_left_out_and_the_others_stand(
        house, lamp):
    refused = f"{drawn()}__{drawn()}"
    house.write({**entry_of(), "id": refused}, lamp.entry)
    house.start()
    assert house.send(call_of(lamp, "reads")) == lamp.said
    assert set(house.runs[-1]["servers"]) == {lamp.id, "theophilus"}
    assert MISSED not in house.runs[-1]["text"]
    assert house.logged("module_left_out", "modules_unused") == [
        ("module_left_out", "warning", {
            "server": refused, "reason": "named_with_two_underscores"})]


@pytest.mark.parametrize("folder", ["/keys/\0", "/keys/\ud83d"],
                         ids=["a NUL", "half a pair"])
def test_a_module_whose_keys_can_be_at_no_path_is_left_out_of_a_list(
        house, almanac, folder):
    """In a run and on the dashboard alike."""
    none = entry_of(clients=folder)
    house.write(none, almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    assert not any(none["id"] in id for id in board(theophilus))
    assert house.send(call_of(almanac, "reads")) == almanac.said
    assert MISSED not in house.runs[-1]["text"]
    assert house.logged("module_left_out", "modules_unused") == [
        ("module_left_out", "warning", {
            "server": none["id"], "reason": "no_path"})]


def test_with_no_folder_for_a_runs_servers_there_is_no_module(house, lamp):
    house.write(lamp.entry)
    house.start(THEOPHILUS_RUN_DIR="")
    assert lamp.asked == []
    assert house.theophilus.provider.inner.modules() == Look()
    assert house.logged("modules_unused") == [
        ("modules_unused", "warning", {"reason": "no_run_dir"})]


def test_with_no_list_named_there_is_no_module_and_nothing_is_said(house):
    house.start(THEOPHILUS_MODULES="")
    assert house.send() == READY
    assert house.logged("modules_unused", "module_left_out",
                        "module_server.reached") == []


def test_a_memory_prompts_provider_has_no_module(house, lamp):
    house.write(lamp.entry)
    theophilus = house.start()
    assert theophilus.memory_provider.inner.modules() == Look()
    assert lamp.asked == []


def test_what_looks_for_a_module_ends_as_theophilus_stops(house, lamp):
    house.write(lamp.entry)
    house.start()
    house.send()

    def its_own():
        return [each for each in threading.enumerate()
                if each.name == f"module-{lamp.id}"]
    assert len(its_own()) == 1
    house.stop()
    assert its_own() == []


# The panels that a module offers.


DAY = date(2027, 4, 15)

# How long a read of one has, and the pace at which what failed is tried
# again, as an install has them.
RULED = (composition.PANEL_WITHIN, composition.AGAIN, mcp_modules.SILENCE,
         mcp_modules.LISTING)


@pytest.fixture
def today(monkeypatch):
    """Every start in the test is on one day, by the server's own clock."""
    class Dated(Theophilus):
        def __init__(self, config):
            super().__init__(config, clock=lambda: datetime.combine(
                DAY, time(9, 30), timezone(timedelta(hours=8))))
    monkeypatch.setitem(House.start.__globals__, "Theophilus", Dated)


@pytest.fixture
def almanac(tmp_path, today):
    """A module that offers two panels, with a thing on the day in each."""
    made = MadeUp(tmp_path, panels=2)
    for panel in made.panels:
        panel.holds(DAY, f"High {drawn()}", {
            "title": drawn(), "time": "2027-04-15T14:05+08:00"})
    made.start()
    yield made
    made.stop()


def board(theophilus):
    """The panels of the dashboard, by their IDs."""
    status, body = request(theophilus, "GET", "/api/dashboard")
    assert status == 200, body
    return {panel["id"]: panel for panel in body["panels"]}


def its_own(theophilus, module):
    """The panels that a module has there, by the words after its ID, once
    each says how it is."""
    return {id.removeprefix(f"{module.id}."): panel
            for id, panel in board(theophilus).items()
            if id == f"module:{module.id}" or id.startswith(f"{module.id}.")}


def how(theophilus, module):
    """How each panel of a module stands: what it holds, or why it holds
    nothing, by its name."""
    return {name: panel["blocks"] or
            tuple(panel[each] for each in ("failure", "reason", "why")
                  if each in panel)
            for name, panel in its_own(theophilus, module).items()}


def filled(module):
    """How a module's panels stand while it answers."""
    return {panel.id: panel.of(DAY) for panel in module.panels}


def missed(module, reason, *why):
    """How they stand while it cannot."""
    return {panel.id: ("service_unavailable", reason, *why)
            for panel in module.panels}


class Told:
    """An open App, by its stream of notices."""

    def __init__(self, theophilus):
        self._stream = Listening(SimpleNamespace(
            server=theophilus.api,
            host=f"127.0.0.1:{theophilus.api.address[1]}"))
        self._stream.sock.settimeout(PATIENCE)
        self._stream.head()
        self._stream.events(1, PATIENCE)

    def until(self, is_so):
        """Read the dashboard at each notice of its panels, as an App does and
        at no other time, until what it then finds is so."""
        while True:
            [(_, notice)] = self._stream.events(1, PATIENCE)
            if notice["kind"] == "panels" and is_so():
                return

    def close(self):
        self._stream.close()


@pytest.fixture
def told(house):
    """Makes open Apps, and closes each after the test."""
    made = []

    def make():
        made.append(Told(house.theophilus))
        return made[-1]
    yield make
    for each in made:
        each.close()


def test_a_modules_panels_are_on_the_dashboard_filled_for_today(
        house, almanac):
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    panels = board(theophilus)
    first, other = almanac.panels
    found = panels[f"{almanac.id}.{first.id}"]
    assert {**found, "icon": found["icon"][:26]} == {
        "id": f"{almanac.id}.{first.id}", "title": first.title,
        "mark": "tool", "lead": None, "size": "wide", "rows": 3,
        "tool": f"module:{almanac.id}", "kind": "module", "state": None,
        "service": almanac.title, "icon": "data:image/svg+xml;base64,",
        "empty": [line.replace("{agent}", "Lark")
                  for line in first.says["empty"]],
        "shown": True, "failure": None, "count": None, "as_of": None,
        "blocks": first.of(DAY)}
    # They stand after the server's own, and the module has no other.
    assert list(panels)[6:8] == [f"{almanac.id}.{first.id}",
                                 f"{almanac.id}.{other.id}"]
    assert f"module:{almanac.id}" not in panels
    assert house.logged("panels_listed") == [
        ("panels_listed", "info", {"server": almanac.id, "count": 2})]


def test_a_change_is_told_to_every_open_app_which_then_reads_it(
        house, almanac, told):
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    apps = [told(), told()]
    almanac.panels[0].holds(DAY, "Moved")
    almanac.tell(almanac.panels[0])
    for app in apps:
        app.until(lambda: how(theophilus, almanac) == filled(almanac))
    assert how(theophilus, almanac)[almanac.panels[0].id][0]["total"] == 1


def test_a_module_that_stops_says_why_and_is_back_with_nothing_pressed(
        house, almanac, told):
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    for back in (1, 2):
        app = told()
        almanac.stop()
        app.until(lambda: how(theophilus, almanac) ==
                  missed(almanac, "no_answer"))
        almanac.start()
        app.until(lambda: how(theophilus, almanac) == filled(almanac))
        # A break is said once, and not at each try, and what it has is said
        # each time that it is back.
        assert eventually(lambda: [
            each for each in house.logged("panels_lost")
            if len(house.logged("panels_listed")) == back + 1]) == [
            ("panels_lost", "warning", {"server": almanac.id,
                                        "reason": "no_answer"})] * back


def test_after_a_restart_with_the_module_down_its_panels_stand_and_say_why(
        house, almanac, told):
    house.write(almanac.entry)
    theophilus = house.start()
    before = eventually(lambda: how(theophilus, almanac) ==
                        filled(almanac) and its_own(theophilus, almanac))
    request(theophilus, "PUT", "/api/dashboard",
            {"order": [f"{almanac.id}.{almanac.panels[1].id}"]})
    house.stop()
    almanac.stop()
    theophilus = house.start()
    after = its_own(theophilus, almanac)
    # Each is what it was, but for what it holds, and in its place.
    assert {id: {**panel, "failure": None, "blocks": before[id]["blocks"]}
            for id, panel in after.items()} == {
        id: {**panel, "reason": "no_answer"} for id, panel in before.items()}
    assert list(after) == [panel.id for panel in almanac.panels[::-1]]
    app = told()
    almanac.start()
    app.until(lambda: how(theophilus, almanac) == filled(almanac))


def test_a_modules_panels_stay_as_the_user_put_them_with_the_module_down(
        house, almanac):
    """One that is hidden, sized and moved, and one that is sized and moved,
    both while Theophilus runs and after a restart, and once it is back."""
    house.write(almanac.entry)
    house.start()
    eventually(lambda: how(house.theophilus, almanac) == filled(almanac))
    first, other = (f"{almanac.id}.{panel.id}" for panel in almanac.panels)

    def put(path, body):
        status, given = request(house.theophilus, "PUT",
                                f"/api/dashboard{path}", body)
        assert status == 200, given
    put(f"/{other}", {"shown": False})
    put(f"/{other}", {"size": "tall"})
    put(f"/{first}", {"size": "small"})
    put("", {"order": [other, "usage", first]})

    def stand():
        return [(id, panel["shown"], panel["size"]) for id, panel in
                board(house.theophilus).items()][:4]
    as_put = [(other, False, "tall"), ("usage", True, "small"),
              (first, True, "small"), ("queue", True, "wide")]
    assert stand() == as_put
    down = {almanac.panels[0].id: ("service_unavailable", "no_answer"),
            almanac.panels[1].id: (None,)}
    almanac.stop()
    eventually(lambda: how(house.theophilus, almanac) == down)
    assert stand() == as_put
    house.stop()
    house.start()
    assert (how(house.theophilus, almanac), stand()) == (down, as_put)
    almanac.start()
    put(f"/{other}", {"shown": True})
    eventually(lambda: how(house.theophilus, almanac) == filled(almanac))
    assert stand() == [(other, True, "tall"), *as_put[1:]]


def test_what_a_module_offers_is_kept_though_nobody_opened_the_dashboard(
        house, almanac):
    house.write(almanac.entry)
    settings = house.start().configuration.settings_dir
    eventually((settings / OFFERED).exists)
    house.stop()
    almanac.stop()
    assert how(house.start(), almanac) == missed(almanac, "no_answer")


def test_one_that_was_never_reached_has_one_panel_until_it_is(
        house, almanac, told):
    almanac.stop()
    house.write(almanac.entry)
    theophilus = house.start()
    [panel] = its_own(theophilus, almanac).values()
    assert (panel["title"], panel["shown"], panel["size"], panel["state"],
            panel["failure"], panel["reason"], panel["service"]) == (
        almanac.title, True, "small", None, "service_unavailable",
        "no_answer", almanac.title)
    app = told()
    almanac.start()
    app.until(lambda: how(theophilus, almanac) == filled(almanac))


def test_a_key_that_is_taken_away_and_put_back_is_found_with_nothing_pressed(
        house, almanac, told):
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    app = told()
    key = almanac.host_key_file.read_text()
    almanac.host_key_file.unlink()
    assert how(theophilus, almanac) == missed(almanac, "key_missing")
    almanac.host_key_file.touch(0o600)
    app.until(lambda: how(theophilus, almanac) ==
              missed(almanac, "key_refused"))
    almanac.host_key_file.write_text(key)
    app.until(lambda: how(theophilus, almanac) == filled(almanac))
    # The agent's key to it is another, and is not what was missed.
    assert house.logged("panels_lost") == []


def test_a_store_that_cannot_be_used_says_why_in_the_modules_own_words(
        house, almanac, told):
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    first, other = almanac.panels
    first.fails = store_lost("Its disk is full. Make room.", "disk_full")
    assert how(theophilus, almanac) == {
        **filled(almanac), first.id: (
            "service_unavailable", "store_unavailable",
            "Its disk is full. Make room.")}
    app = told()
    first.fails = ValueError("a fault of the code")
    app.until(lambda: how(theophilus, almanac)[first.id] == ("failed",))
    first.fails = None
    app.until(lambda: how(theophilus, almanac) == filled(almanac))


@pytest.mark.parametrize("fails", [
    store_lost(), ValueError("a fault of the code")],
    ids=["its store", "a fault of its own"])
def test_what_one_app_finds_to_be_lost_is_told_to_every_other(
        house, almanac, told, fails):
    """Though the module's stream stays open, and tells nothing of it."""
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    others, first = [told(), told()], almanac.panels[0]
    first.fails = fails
    lost = how(theophilus, almanac)
    assert lost[first.id] != filled(almanac)[first.id]
    for other in others:
        other.until(lambda: how(theophilus, almanac) == lost)
    assert house.logged("panels_lost") == []


def test_what_is_refused_of_a_panel_is_said_in_the_log_and_the_others_stand(
        house, almanac):
    first, other = almanac.panels
    first.says["count"] = True
    other.icon = "https://x.example/tides.svg"
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: list(how(theophilus, almanac)) == [other.id])
    assert "icon" not in its_own(theophilus, almanac)[other.id]
    board(theophilus)
    assert eventually(lambda: house.logged("panel_left_out")) == [
        ("panel_left_out", "warning",
         {"panel": f"{almanac.id}.{first.id}"})]
    assert house.logged("panel_icon_refused") == [
        ("panel_icon_refused", "warning",
         {"panel": f"{almanac.id}.{other.id}"})]


def test_how_many_panels_a_module_has_is_said_of_those_that_stand(
        house, tmp_path, today):
    """And of none that is left out, for its address or for whatever else."""
    made = MadeUp(tmp_path, panels=9)
    for panel in made.panels[:3]:
        panel.uri += "x" * MOST_URI
    made.panels[3].says["count"] = True
    made.start()
    try:
        house.write(made.entry)
        theophilus = house.start()
        eventually(lambda: list(its_own(theophilus, made)) == [
            panel.id for panel in made.panels[4:]])
        assert eventually(lambda: house.logged("panels_listed")) == [
            ("panels_listed", "info", {"server": made.id, "count": 5})]
        assert len(house.logged("panel_left_out")) == 4
    finally:
        made.stop()


def test_what_was_kept_and_cannot_be_read_or_written_is_said_and_no_more(
        house, almanac):
    house.write(almanac.entry)
    house.start()
    house.stop()
    kept = house.theophilus.configuration.settings_dir / OFFERED
    kept.unlink(missing_ok=True)
    kept.mkdir()
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    assert house.logged("saved_panels_unread") == [
        ("saved_panels_unread", "warning", {"reason": "not_a_file"})]
    assert house.logged("saved_panels_unkept") == [
        ("saved_panels_unkept", "warning", {"reason": "cannot_write",
                                            "errno": "EISDIR"})]


def test_a_module_that_offers_too_much_is_taken_in_part_and_that_is_said(
        house, tmp_path, today):
    made = MadeUp(tmp_path, panels=21)
    for panel in made.panels:
        panel.says["blocks"]["schedule"] += ["done"] * 5_000
    made.start()
    try:
        house.write(made.entry)
        theophilus = house.start()
        eventually(lambda: len(its_own(theophilus, made)) == 20)
        assert eventually(lambda: house.logged("panels_cut")) == [
            ("panels_cut", "warning", {"server": made.id, "count": 20})]
        assert house.logged("saved_panels_unkept") == [
            ("saved_panels_unkept", "warning", {"reason": "too_large"})]
        settings = theophilus.configuration.settings_dir
        assert not (settings / OFFERED).exists()
    finally:
        made.stop()


def test_each_panel_that_was_slow_is_told_of_as_it_is_back(
        house, almanac, told, monkeypatch):
    """Whichever of them it was, the second of a read as well as the first."""
    monkeypatch.setattr(composition, "PANEL_WITHIN", 1)
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    for slow in almanac.panels[::-1]:
        app = told()
        slow.late = True
        assert how(theophilus, almanac)[slow.id] == (
            "service_unavailable", "no_answer")
        slow.late = False
        app.until(lambda: how(theophilus, almanac) == filled(almanac))


def test_two_that_hang_are_each_logged_with_the_whole_time_of_a_read(
        house, almanac, monkeypatch):
    """So that neither looks like one of a service that is stopped."""
    monkeypatch.setattr(composition, "PANEL_WITHIN", 1)
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    for panel in almanac.panels:
        panel.late = True
    assert how(theophilus, almanac) == missed(almanac, "no_answer")

    theirs = {f"{almanac.id}.{panel.id}" for panel in almanac.panels}

    def took():
        return [each.entry.duration_ms for each in theophilus.log.read(
            level="debug", limit=200).entries
            if each.entry.fields.get("cause") == "no_answer" and
            each.entry.fields["panel"] in theirs]
    eventually(lambda: len(took()) == 2)
    assert min(took()) >= 1000


def test_ten_apps_that_read_at_once_are_one_read_of_each_panel(
        house, almanac, monkeypatch):
    """Whose answer each of them has: the module answers once all ten have
    asked for both of its panels, and is asked anew after that."""
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    asked, all_have, read = [], threading.Event(), mcp_modules.McpPanels.read

    def counted(server, panel, day):
        given = read(server, panel, day)
        asked.append(panel.name)
        if len(asked) == 10 * len(almanac.panels):
            all_have.set()
        return given
    monkeypatch.setattr(mcp_modules.McpPanels, "read", counted)

    def held(read_it):
        async def reading(uri):
            while not all_have.is_set():
                await asyncio.sleep(0.001)
            return await read_it(uri)
        return reading
    for panel in almanac.panels:
        panel.read = held(panel.read)
    almanac.asked_by_host.clear()
    with ThreadPoolExecutor(10) as apps:
        found = list(apps.map(lambda _: how(theophilus, almanac), range(10)))
    assert found == [filled(almanac)] * 10
    assert almanac.asked_by_host == ["resources/read"] * 2
    almanac.panels[0].holds(DAY, "Moved")
    assert how(theophilus, almanac) == filled(almanac)
    assert almanac.asked_by_host == ["resources/read"] * 4


def test_a_read_of_the_hosts_key_is_not_said_beside_what_it_is_for(
        house, almanac):
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == filled(almanac))
    assert eventually(lambda: house.logged("panel_filled"))
    assert house.logged("secret_store.read_host_key") == []


def test_no_word_of_a_panel_is_in_the_log_nor_the_hosts_key(
        house, almanac, capfd):
    first, other = almanac.panels
    word = "Zanzibar"
    first.title = f"{word} tides"
    first.icon = f"data:image/svg+xml;base64,{word}"
    first.says["empty"] = [f"No {word}.", f"Tell {{agent}} of {word}."]
    first.holds(DAY, word, f"{word}\n")
    other.says[word] = word
    house.write(almanac.entry)
    theophilus = house.start()
    eventually(lambda: how(theophilus, almanac) == {
        first.id: [{**first.of(DAY)[0], "groups": [{"items": [
            {"number": 1, "title": word}]}]}]})
    first.fails = store_lost(f"{word} is lost.")
    assert how(theophilus, almanac)[first.id][-1] == f"{word} is lost."
    eventually(lambda: [
        fields for _, _, fields in house.logged("panel_filled")
        if fields.get("cause") == "store_unavailable"])
    assert len(house.logged("panel_left_out", "panel_icon_refused")) == 2
    assert word not in repr(theophilus.log.read(level="debug",
                                                limit=200).entries)
    house.stop()
    folder = theophilus.configuration.log_directory
    assert holding(folder, word) == [theophilus.configuration.settings_dir
                                     .joinpath(OFFERED).relative_to(folder)
                                     .as_posix()]
    key = almanac.host_key_file.read_text()
    assert holding(house.root, key) == []
    assert key not in "".join(capfd.readouterr())


def test_a_module_that_offers_no_panel_has_the_generic_one(
        house, tmp_path, today):
    made = MadeUp(tmp_path, panels=1)
    made.panels = []
    made.start()
    try:
        house.write(made.entry)
        theophilus = house.start()
        eventually(lambda: house.logged("panels_listed"))
        [panel] = eventually(lambda: [
            each for each in its_own(theophilus, made).values()
            if "service" not in each])
        assert (panel["title"], panel["shown"]) == (made.title, False)
        # And one that offers any has none.
        made.panels = [Shown()]
        made.stop()
        made.start()
        eventually(lambda: list(its_own(theophilus, made)) == [
            made.panels[0].id])
    finally:
        made.stop()


def test_a_read_has_two_seconds_and_a_module_is_tried_again_at_this_pace():
    assert RULED == (2.0, (1.0, 2.0, 4.0, 8.0, 16.0, 30.0), 45.0, 10.0)


def test_what_follows_a_module_begins_with_the_start_and_ends_with_the_stop(
        house, almanac):
    def following():
        return [each for each in threading.enumerate()
                if each.name.startswith("panels-")]
    house.write(almanac.entry)
    house.start()
    [thread] = following()
    assert thread.name == f"panels-{almanac.id}"
    house.stop()
    assert following() == []


def test_with_no_module_there_is_neither_a_file_nor_a_thread(house):
    theophilus = house.start(THEOPHILUS_MODULES="")
    assert not any(id.startswith("module:") for id in board(theophilus))
    assert [each for each in threading.enumerate()
            if each.name.startswith("panels-")] == []
    house.stop()
    assert not (theophilus.configuration.settings_dir / OFFERED).exists()

