"""The modules, the services installed with Theophilus, on the whole path
through the composition root: modules.json, a made-up module that is a server
of the MCP SDK's, and a stand-in for Claude Code that is a program
(module_claude.py), started as Theophilus starts Claude Code, which calls what
the run was given. Every ID, title, name and word is drawn at random."""

import json
import shlex
import socket
import sys
import threading
from pathlib import Path

import pytest

from module_claude import READY
from module_support import PATIENCE, MadeUp, drawn, entry_of, eventually
from test_composition import http as plain
from test_composition import placed, request
from theophilus import composition
from theophilus.added import ADDED
from theophilus.composition import Theophilus
from theophilus.guardrails import Waiting
from theophilus.modules import Look
from theophilus.ports.memory import Parties
from theophilus.user_settings import Grant, UserSettings

STAND_IN = Path(__file__).with_name("module_claude.py")
MISSED = "are missing from this reply"


@pytest.fixture(autouse=True)
def patient(monkeypatch):
    """A module that answers is reached on however slow a machine. A test of
    one that does not gives the time itself."""
    monkeypatch.setattr(composition, "LOOK_WITHIN", PATIENCE)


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
        assert run["text"] == f"Good morning.\n\n{line}"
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

