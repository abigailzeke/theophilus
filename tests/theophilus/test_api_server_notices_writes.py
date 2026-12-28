"""The notices, on the server's side: a stream another site asks for
is refused before it can cost anything, every check before the limit; and
every write the API server takes announces what it changed (the module
docstring of src/theophilus/adapters/inbound/api_server.py).

The writes are found by scanning the server's own tables of routes, so a
route that writes, added later, fails here until what it announces is
decided in WRITES; and each write is made, through the server, and the
notices an open App would hear are read back."""

import inspect
import re
import threading

import pytest

from test_api_server_notices import PHOTO, Listening, World, kinds, until
from theophilus.adapters.inbound.api_server import (
    ROUTES,
    WRITES as WRITE_METHODS,
    _Handler,
)
from theophilus.adapters.outbound.workspace_files import WorkspaceFiles
from theophilus.connections import Connections
from theophilus.guardrails import Waiting
from theophilus.notices import NoticeBoard
from theophilus.ports.notices import KINDS
from theophilus.ports.provider import ROLES, ModelChoice, Reply

CHOICES = (ModelChoice(None, "Default"), ModelChoice("haiku", "Haiku"))


class Models(World):
    """The world of the stream's tests, with a model to choose for each
    role, the requests the tests send raised and answered, and a message's
    files kept in a Workspace of its own."""

    def __init__(self, directory, **server):
        self.chosen = {}
        self.directory = directory
        (directory / "workspace").mkdir()
        # The connections, over the world's own User settings once
        # it has them, with one server offered from Claude Code.
        holder = {}
        super().__init__(
            directory, [Reply("Five days, then.", 900, 200000)] * 6,
            model_choices={role: (lambda: CHOICES) for role in ROLES},
            chosen_models=lambda: dict(self.chosen),
            choose_model=lambda role, model: self.chosen.__setitem__(role,
                                                                     model),
            connections=_Later(holder),
            files=WorkspaceFiles(directory / "workspace"),
            record_attachment=lambda attachment:
            self.memory.record_attachment(attachment),
            attachment=lambda id: self.memory.attachment(id),
            dashboard=OnePanel(), **server)
        holder["connections"] = Connections(
            self.settings, found=lambda: {
                "board": {"type": "http", "url": "https://b.example/mcp"}})

    def output(self, name):
        """A file the agent wrote under outputs/ in the Workspace."""
        folder = self.directory / "workspace" / "outputs"
        folder.mkdir(exist_ok=True)
        (folder / name).write_text("# Plan")

    def asking(self, answer):
        """Sends a message whose run asks to run the tests, and answers the
        request with answer once it waits."""
        waiting = threading.Event()
        unwatch = self.guardrails.watch(
            lambda event: waiting.set() if isinstance(event, Waiting)
            else None)
        sending = threading.Thread(target=lambda: self.http(
            "POST", "/api/messages", {"id": "m-9", "text": "Run the tests."}))
        sending.start()
        assert waiting.wait(5)
        [request] = self.http("GET", "/api/permissions")[2]["permissions"]
        status = self.http("POST", f"/api/permissions/{request['id']}",
                           {"answer": answer})[0]
        sending.join(5)
        unwatch(drain=2)
        return status


class OnePanel:
    """The dashboard, with one panel, "memory"."""

    def read(self):
        return {"panels": []}

    def show(self, panel, shown):
        return panel == "memory"

    def resize(self, panel, size):
        return panel == "memory"

    def arrange(self, order):
        return order == ["memory"]


class _Later:
    """Connections, made once the world's User settings are."""

    def __init__(self, holder):
        self._holder = holder

    def __getattr__(self, name):
        return getattr(self._holder["connections"], name)


def heard(world, write, count):
    """The kinds an open App hears while write is made, and its status."""
    listening = Listening(world)
    listening.head()
    listening.events(1)
    status = write(world)
    told = kinds(listening, count)
    listening.close()
    return status, told


def named(world):
    world.named()


def answered(world):
    world.named()
    world.http("POST", "/api/messages", {"id": "m-1", "text": "Plan."})


def photo(world):
    world.http("PUT", "/api/agent-photo", raw=PHOTO.read_bytes(),
               headers={"Content-Type": "image/jpeg"})


def granted(world):
    world.named()
    world.asking("always")


# Every write the server takes: what is made ready first, the write, the
# status it answers, and the kinds an open App hears of it, in order.
WRITES = {
    ("PUT", "/api/names"): (
        None, lambda w: w.http("PUT", "/api/names",
                               {"agent": "Lark", "user": "Ana"})[0],
        200, ["names"]),
    ("POST", "/api/messages"): (
        named, lambda w: w.http("POST", "/api/messages",
                                {"id": "m-1", "text": "Plan."})[0],
        200, ["message", "reply_begun", "message", "reply_ended"]),
    # The end of the reply it stops is announced as every reply's is.
    ("POST", "/api/messages/<id>/stop"): (
        None, lambda w: w.http("POST", "/api/messages/m-1/stop", {})[0],
        200, []),
    ("POST", "/api/new-session"): (
        answered, lambda w: w.http("POST", "/api/new-session", {})[0],
        200, ["session"]),
    ("POST", "/api/permissions/<id>"): (
        named, lambda w: w.asking("allow"),
        200, ["message", "reply_begun", "permission", "permission",
              "message", "reply_ended"]),
    ("DELETE", "/api/grants/<id>"): (
        granted, lambda w: w.http(
            "DELETE",
            f"/api/grants/{w.http('GET', '/api/grants')[2]['grants'][0]['id']}"
        )[0],
        200, ["settings"]),
    ("PUT", "/api/every-shell-command"): (
        None, lambda w: w.http("PUT", "/api/every-shell-command",
                               {"on": True})[0],
        200, ["settings"]),
    ("PUT", "/api/paced-bubbles"): (
        None, lambda w: w.http("PUT", "/api/paced-bubbles",
                               {"on": False})[0],
        200, ["settings"]),
    ("POST", "/api/unsaved-sessions/<id>/retry"): (
        None, lambda w: w.http(
            "POST", "/api/unsaved-sessions/failed-session/retry", {})[0],
        200, ["memory"]),
    ("PUT", "/api/models"): (
        None, lambda w: w.http("PUT", "/api/models",
                               {"role": ROLES[0], "model": "haiku"})[0],
        200, ["settings"]),
    ("PUT", "/api/agent-photo"): (
        None, lambda w: w.http("PUT", "/api/agent-photo",
                               raw=PHOTO.read_bytes(),
                               headers={"Content-Type": "image/jpeg"})[0],
        200, ["names"]),
    ("DELETE", "/api/agent-photo"): (
        photo, lambda w: w.http("DELETE", "/api/agent-photo")[0],
        200, ["names"]),
    ("POST", "/api/connections"): (
        None, lambda w: w.http("POST", "/api/connections",
                               {"name": "weather",
                                "url": "https://w.example/mcp"})[0],
        200, ["settings"]),
    ("DELETE", "/api/connections/<name>"): (
        lambda w: w.http("POST", "/api/connections",
                         {"name": "weather", "url": "https://w.example/mcp"}),
        lambda w: w.http("DELETE", "/api/connections/weather")[0],
        200, ["settings"]),
    ("POST", "/api/found-connections"): (
        None, lambda w: w.http("POST", "/api/found-connections",
                               {"name": "board"})[0],
        200, ["settings"]),
    ("PUT", "/api/account-connectors"): (
        None, lambda w: w.http("PUT", "/api/account-connectors",
                               {"on": False})[0],
        200, ["settings"]),
    # A file under outputs/ deleted: the list, on every App, is read again.
    ("DELETE", "/api/outputs/<path>"): (
        lambda w: w.output("plan.md"),
        lambda w: w.http("DELETE", "/api/outputs/plan.md")[0],
        200, ["outputs"]),
    # A panel shown or hidden: the dashboard, on every App, is read again.
    ("PUT", "/api/dashboard/<id>"): (
        None, lambda w: w.http("PUT", "/api/dashboard/memory",
                               {"shown": False})[0],
        200, ["panels"]),
    # And so it is once its panels are put in another order.
    ("PUT", "/api/dashboard"): (
        None, lambda w: w.http("PUT", "/api/dashboard",
                               {"order": ["memory"]})[0],
        200, ["panels"]),
    # A file no message names yet is in no read of the App's.
    ("POST", "/api/files"): (
        None, lambda w: w.http("POST", "/api/files", raw=b"Plan.",
                               headers={"X-File-Name": "plan.txt"})[0],
        201, []),
}


def writes(tables=(ROUTES,)):
    """Every write the server takes, as (method, route), from its tables of
    routes."""
    return {(method, route) for table in tables
            for route, methods in table.items()
            for method in methods if method in WRITE_METHODS}


def undecided(found):
    """Each write of found whose notices are not decided in WRITES."""
    return sorted(f"{method} {route}" for method, route in found
                  if (method, route) not in WRITES)


@pytest.fixture
def world(tmp_path):
    made = Models(tmp_path)
    yield made
    made.stop()


def test_the_writes_are_found_by_scanning_the_routes():
    assert {("PUT", "/api/models"), ("DELETE", "/api/agent-photo"),
            ("POST", "/api/messages")} <= writes()


def test_what_each_write_announces_is_decided():
    assert undecided(writes()) == []


def test_the_stream_says_what_each_kind_of_notice_tells_of():
    told = re.findall(r"^  (\w+)  +\S", inspect.getdoc(
        _Handler._watch_notices), re.MULTILINE)
    assert told == list(KINDS)


def test_a_write_added_later_is_found_undecided():
    later = {"/api/forget": ("POST",), "/api/names": ("GET", "PUT")}
    assert undecided(writes([later])) == ["POST /api/forget"]


@pytest.mark.parametrize("write", sorted(WRITES), ids=" ".join)
def test_each_write_is_announced_as_it_is_made(world, write):
    ready, made, expected, wanted = WRITES[write]
    if ready is not None:
        ready(world)
    before = world.board.number()
    status, told = heard(world, made, len(wanted))
    assert status == expected
    if not wanted:
        assert world.board.number() == before
    # The notice of a request settled comes on Guardrails' watcher's
    # thread, so it may be heard before or after the reply is recorded, and
    # always before the reply has ended.
    if write == ("POST", "/api/permissions/<id>"):
        assert sorted(told) == sorted(wanted)
        assert told[-1] == "reply_ended"
    else:
        assert told == wanted


def test_always_allow_that_saves_a_grant_is_a_change_of_the_settings(world):
    world.named()
    listening = Listening(world)
    listening.head()
    listening.events(1)
    assert world.asking("always") == 200
    told = kinds(listening, 7)
    assert sorted(told) == sorted(["message", "reply_begun", "permission",
                                   "settings", "permission", "message",
                                   "reply_ended"])
    assert told[-1] == "reply_ended"
    listening.close()


# Another site.


@pytest.mark.parametrize("site", ["cross-site", "same-site", "Cross-Site",
                                  "anything"])
def test_a_stream_another_site_asks_for_is_refused_and_opens_nothing(world,
                                                                     site):
    listening = Listening(world, headers={"Sec-Fetch-Site": site})
    assert listening.head()[0] == 403
    assert listening.ends()
    assert world.board.open() == 0


@pytest.mark.parametrize("site", ["same-origin", "none", None])
def test_the_apps_own_page_and_the_user_typing_it_are_taken(world, site):
    listening = Listening(world, headers={} if site is None
                          else {"Sec-Fetch-Site": site})
    assert listening.head()[0] == 200
    assert until(lambda: world.board.open() == 1)


@pytest.mark.parametrize("asked", [
    {"host": "theophilus.attacker.example"},
    {"headers": {"Origin": "https://attacker.example"}},
    {"headers": {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "no-cors",
                 "Sec-Fetch-Dest": "image"}}],
    ids=["host", "origin", "site"])
def test_no_stream_open_is_closed_for_a_request_that_is_refused(tmp_path,
                                                                asked):
    world = World(tmp_path, board=NoticeBoard(first=0, streams=1))
    try:
        app = Listening(world)
        assert app.head()[0] == 200
        app.events(1)
        refused = Listening(world, **asked)
        assert refused.head()[0] in (403, 421)
        assert not app.ends(timeout=1.5)
        world.board.announce("names")
        assert kinds(app, 1) == ["names"]
    finally:
        world.stop()
