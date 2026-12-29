"""Modules made up for a test: each a server of the MCP SDK's, on a port that
the system gives it, behind a key of its own, whose ID, title, operations and
words are drawn at random, so that no code can know one. One that is made with
panels has another server beside it at the same address, by a key of its own,
which offers those to the host and tells it of their changes.

Run as a program it is one such module in a process of its own, for a drive of
the App, which gives it its ID, its title and its panels, and tells it by
commands what they hold, what fails, and when it is to stop and to start
(main)."""

import asyncio
import base64
import json
import os
import secrets
import socket
import sys
import threading
import time
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import anyio
import uvicorn
from mcp.server.lowlevel import Server
from mcp.server.subscriptions import (
    InMemorySubscriptionBus,
    ListenHandler,
    ResourceUpdated,
)
from mcp.shared.exceptions import MCPError
from mcp_types import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    CallToolResult,
    Icon,
    ListResourcesResult,
    ListToolsResult,
    ReadResourceResult,
    Resource,
    TextContent,
    TextResourceContents,
    Tool,
    ToolAnnotations,
)

from theophilus.module_list import VERSION, Module
from theophilus.ports.panel_server import (
    FAILED,
    KEY_MISSING,
    KEY_REFUSED,
    NO_ANSWER,
    NOT_UNDERSTOOD,
    STORE_UNAVAILABLE,
    Held,
    Offered,
    PanelsUnavailable,
)

# Seconds that whatever is to come is waited for, on however slow a machine:
# a test that waits as long has failed.
PATIENCE = 60


def drawn(letter="m"):
    """A word that nothing else has."""
    return f"{letter}{os.urandom(5).hex()}"


def entry_of(**members):
    """A module as modules.json lists one."""
    return {"id": drawn(), "title": f"The {drawn()}",
            "address": f"http://127.0.0.1:1/{drawn()}",
            "clients": f"/nowhere/{drawn()}", **members}


# An operation of each kind: one that reads, one that changes the module
# alone, one that may change more, one whose annotations declare neither, and
# one that has none.
READS = {"read_only_hint": True, "open_world_hint": False}
CLOSED = {"read_only_hint": False, "open_world_hint": False}
OPEN = {"read_only_hint": False, "open_world_hint": True}
KINDS = {"reads": READS, "closed": CLOSED, "open": OPEN, "undeclared": {},
         "bare": None}


# What a host and a module agree on of the panels: the extension of the
# protocol, its revision, where a resource says that it is a panel, and where
# an error says that a store cannot be used.
EXTENSION = "io.github.abigailzeke/panels"
REVISION = "1"
PANEL = "io.github.abigailzeke/panel"
STORE = "io.github.abigailzeke/store"


class Shown:
    """A panel of a module, whose words are drawn at random: a day of things
    at a time, wide and shown. Whatever it says of itself is said, and may be
    changed by a test, and so is what it holds, by the day, as it is given to
    holds. fails is raised at each read of it, late is that none is answered,
    of which let_go is how many whoever asked gave up, and answers, where a
    test gives it, is what a read is answered with in place of its day."""

    def __init__(self):
        self.id, self.title = drawn("p"), f"The {drawn()}"
        self.uri = f"{drawn()}://{drawn()}/{self.id}"
        self.shape = f'<circle r="{os.urandom(1)[0] / 25}" cx="12" cy="12"/>'
        self.icon = icon_of(self.shape)
        self.says = {
            "size": "wide", "shown": True, "rows": 3,
            "blocks": {"schedule": ["number", "title", "time", "until",
                                    "done"]},
            "day": f"{self.uri}{{?day}}",
            "empty": [f"No {drawn()} on this day.",
                      f"Tell {{agent}} of a {drawn()}."]}
        self.fails = self.answers = None
        self.late, self.let_go = False, 0
        self._days = {}

    @classmethod
    def given(cls, module, given):
        """A panel of the module of that ID as a drive gives one (main)."""
        panel = cls()
        panel.id, panel.title = given["id"], given["title"]
        panel.icon = given["icon"]
        panel.uri = f"{module}://panels/{panel.id}"
        panel.says.update(
            {name: given[name] for name in ("size", "shown", "rows", "empty")},
            day=f"{panel.uri}{{?day}}")
        panel._days = given["days"]
        panel.fails = fault_of(given["fails"])
        return panel

    def holds(self, day, *things):
        """Have it hold these things on a day, each a title or the members of
        a thing, and give the blocks that it then has."""
        self._days[day.isoformat()] = blocks = [
            {"kind": "schedule", "day": day.isoformat(), "total": len(things),
             "groups": [{"items": [
                 {"number": number, **({"title": thing} if
                                       isinstance(thing, str) else thing)}
                 for number, thing in enumerate(things, 1)]}]}] \
            if things else []
        return blocks

    def of(self, day):
        """The blocks that it has on a day."""
        return self._days.get(day.isoformat(), [])

    @property
    def resource(self):
        return Resource(
            uri=self.uri, name=self.id, title=self.title,
            mime_type="application/json",
            icons=None if self.icon is None else [Icon(src=self.icon)],
            _meta={PANEL: self.says})

    async def read(self, uri):
        """What a read of one of its addresses is answered with."""
        if self.late:
            try:
                await anyio.sleep(PATIENCE)
            except asyncio.CancelledError:
                self.let_go += 1
                raise
        if self.fails is not None:
            raise self.fails
        if self.answers is not None:
            return self.answers
        day = date.fromisoformat(uri.removeprefix(f"{self.uri}?day="))
        return TextResourceContents(uri=uri, text=json.dumps(
            {"blocks": self.of(day)}))


class StandIn:
    """Stands in for the port of a module's panels, with a module of its own,
    whose ID and title are drawn at random, and panels, each a Shown. It has
    listed them where listed is true, and raises missed, a reason, where that
    is given: for its panels while they were never listed, and for a read of
    one, beside why. Each read that is begun is kept in asked, by the panel's
    name and the day; takes, where a test gives it, is called with the panel
    as one is begun, and what that returns as its answer is waited for; and
    took holds how many seconds it is to say that a panel took, by its name,
    for those of which a test has it say so."""

    def __init__(self, *panels, listed=True):
        self.module = Module(drawn(), f"The {drawn()}", "", "")
        self.offers, self.listed = list(panels), listed
        self.missed = self.why = None
        self.asked, self.takes = [], None
        self.took = {}

    def board_id(self, panel):
        """The ID of one of its panels on the dashboard."""
        return f"{self.module.id}.{panel.id}"

    def panels(self):
        if not self.listed:
            raise PanelsUnavailable(self.module.id, self.missed or NO_ANSWER)
        return tuple(offered(panel) for panel in self.offers)

    def read(self, panel, day):
        self.asked.append((panel.name, day))
        [shown] = [each for each in self.offers if each.uri == panel.uri]
        waited_for = self.takes(shown) if self.takes else lambda: None

        def answer():
            missed = waited_for() or self.missed
            took = self.took.get(panel.name)
            if missed is not None:
                raise PanelsUnavailable(self.module.id, missed, self.why,
                                        took)
            return Held(tuple(shown.of(day)), took)
        return answer


def offered(panel):
    """A panel of a made-up module, as the port has it."""
    return Offered(panel.uri, panel.id, panel.title, panel.icon,
                   dict(panel.says))


def icon_of(shapes, **root):
    """An icon as a module offers one: a picture of these shapes, whole in its
    address."""
    given = {"xmlns": "http://www.w3.org/2000/svg", "viewBox": "0 0 24 24",
             **(root or {"stroke": "#4a7"})}
    said = " ".join(f'{name}="{value}"' for name, value in given.items())
    return "data:image/svg+xml;base64," + base64.b64encode(
        f"<svg {said}>{shapes}</svg>".encode()).decode()


def store_lost(says="Its key file is missing. Put it back.",
               word="key_missing"):
    """The error of a module that cannot use what it keeps."""
    return MCPError(INTERNAL_ERROR, says, {STORE: word})


def fault_of(given):
    """What a panel raises where it is to be given with this on the dashboard,
    its failure and why, or None for nothing: of the two that are a panel's
    own, a store that is lost and a fault of the module's."""
    if given is None:
        return None
    if given.get("reason") == STORE_UNAVAILABLE:
        return store_lost(given["why"])
    assert given == {"failure": FAILED}, given
    return ValueError("a fault of the module's")


class MadeUp:
    """A module, its files in folder, whose ID and title are drawn at random
    where none is given. Its operations are one of each of KINDS,
    by the names in named; each call of one is kept in calls, by its name, its
    arguments and the caller's ID of it, and answered with said.

    With panels, a number, it has as many, each a Shown, and a key of the
    host's, by which it lists them, a_page of them a page, answers a read of
    one, and holds a stream of their changes open. Each request that had that
    key is kept in asked_by_host, by its method in the protocol. revision is
    the extension's, None for a server that has no such extension; refuses is
    raised at each stream that is asked for; hangs holds the methods that are
    taken and never answered, and takes the seconds that each of some takes
    before it is; and with endless its list has always one page more, with
    nothing on it."""

    def __init__(self, folder, panels=0, *, id=None, title=None):
        self.id, self.title = id or drawn(), title or f"The {drawn()}"
        self.said = drawn("s")
        self.named = SimpleNamespace(**{kind: drawn("o") for kind in KINDS})
        self.keeps = f"The {drawn()} keeps the user's {drawn()}."
        self.calls = []
        # Each request that had the key, by its method.
        self.asked = []
        self.clients = Path(folder) / self.id
        self.clients.mkdir(mode=0o700)
        self.port = 0
        self.key = self.new_key()
        self._server = self._thread = self._loop = None
        self.panels = [Shown() for _ in range(panels)]
        self.revision, self.refuses = REVISION, None
        self.a_page, self.endless = 1, False
        self.hangs, self.takes = set(), {}
        self.asked_by_host = []
        self.host_key = self.new_host_key() if panels else None

    @property
    def address(self):
        return f"http://127.0.0.1:{self.port}/mcp"

    @property
    def key_file(self):
        return self.clients / "agent.key"

    @property
    def host_key_file(self):
        return self.clients / "host.key"

    @property
    def module(self):
        return Module(self.id, self.title, self.address, str(self.clients),
                      self.keeps)

    @property
    def entry(self):
        return {"id": self.id, "title": self.title, "address": self.address,
                "clients": str(self.clients), "keeps": self.keeps}

    def new_key(self):
        """Give its client another key, and take that one alone from now."""
        self.key = _new_key(self.key_file)
        return self.key

    def new_host_key(self):
        """Give the host another key, and take that one alone from now."""
        self.host_key = _new_key(self.host_key_file)
        return self.host_key

    def tool(self, kind):
        """The full name of its operation of a kind, as a run calls it."""
        return f"mcp__{self.id}__{getattr(self.named, kind)}"

    def start(self):
        """Serve, at the port it had where it had one."""
        listening = socket.create_server(("127.0.0.1", self.port))
        self.port = listening.getsockname()[1]
        self._stopping = False
        served = Server(drawn(), on_list_tools=self._listed,
                        on_call_tool=self._called)
        self._bus = InMemorySubscriptionBus()
        self._streams = ListenHandler(self._bus)
        hosted = Server(drawn(), on_list_resources=self._offered,
                        on_read_resource=self._read,
                        on_subscriptions_listen=self._listened)
        if self.revision is not None:
            hosted.extensions[EXTENSION] = {"revision": self.revision}
        app, host_app = (each.streamable_http_app(
            streamable_http_path="/mcp", stateless_http=True)
            for each in (served, hosted))
        self._server = uvicorn.Server(uvicorn.Config(
            self._gate(app, host_app), ws="none", lifespan="off",
            log_config=None, access_log=False, timeout_graceful_shutdown=1))
        begun = threading.Event()

        async def serve():
            self._loop = asyncio.get_running_loop()
            begun.set()
            async with served.session_manager.run(), \
                    hosted.session_manager.run():
                await self._server.serve(sockets=[listening])
        self._thread = threading.Thread(target=asyncio.run, args=(serve(),),
                                        daemon=True)
        self._thread.start()
        begun.wait(PATIENCE)
        return self

    def stop(self):
        """Stop, with each stream ended in its order first, and none begun
        after it."""
        if self._thread is not None:
            self._stopping = True
            self._loop.call_soon_threadsafe(self._streams.close)
            self._server.should_exit = True
            self._thread.join(PATIENCE)
            self._thread = None

    def miss(self, reason):
        """Have the host miss it for this reason, one of the port's that are
        a module's and not a panel's, or, for None, have the host reach it
        again: stopped; without its key, or with one that is not taken; or
        begun anew without the extension by which its panels are known."""
        key = None if reason == KEY_MISSING else \
            secrets.token_hex(32) if reason == KEY_REFUSED else self.host_key
        if key is None:
            self.host_key_file.unlink(missing_ok=True)
        elif not self.host_key_file.exists() or \
                self.host_key_file.read_text() != key:
            _put_key(self.host_key_file, key)
        revision = None if reason == NOT_UNDERSTOOD else REVISION
        if reason == NO_ANSWER or revision != self.revision:
            self.stop()
        self.revision = revision
        if reason != NO_ANSWER and self._thread is None:
            self.start()

    def cut(self):
        """Cut every connection there is, and take others as before."""
        def cut():
            for each in list(self._server.server_state.connections):
                each.transport.abort()
        self._loop.call_soon_threadsafe(cut)

    def tell(self, *panels):
        """Tell whoever listens that these panels have changed, at once:
        nobody does while it is stopped."""
        if self._thread is None:
            return

        async def told():
            for panel in panels:
                await self._bus.publish(ResourceUpdated(panel.uri))
        asyncio.run_coroutine_threadsafe(told(), self._loop).result(PATIENCE)

    def _gate(self, app, host_app):
        async def gate(scope, receive, send):
            headers = dict(scope["headers"])
            given = headers.get(b"authorization")
            if given == f"Bearer {self.key}".encode():
                self.asked.append(scope["method"])
                return await app(scope, receive, send)
            if self.host_key and given == f"Bearer {self.host_key}".encode():
                method = headers.get(b"mcp-method", b"").decode()
                self.asked_by_host.append(method)
                await anyio.sleep(PATIENCE if method in self.hangs else
                                  self.takes.get(method, 0))
                return await host_app(scope, receive, send)
            await send({"type": "http.response.start", "status": 401,
                        "headers": [(b"www-authenticate", b"Bearer")]})
            await send({"type": "http.response.body", "body": b""})
        return gate

    async def _listed(self, ctx, params):
        """Its operations, one a page."""
        tools = [Tool(name=getattr(self.named, kind), description=drawn(),
                      input_schema={"type": "object"},
                      annotations=None if declared is None else
                      ToolAnnotations(**declared))
                 for kind, declared in KINDS.items()]
        at = int(params.cursor) if params and params.cursor else 0
        return ListToolsResult(
            tools=tools[at:at + 1],
            next_cursor=str(at + 1) if at + 1 < len(tools) else None)

    async def _called(self, ctx, params):
        self.calls.append((params.name, params.arguments,
                           (ctx.meta or {}).get("claudecode/toolUseId")))
        return CallToolResult(content=[TextContent(type="text",
                                                   text=self.said)])

    async def _offered(self, ctx, params):
        """Its panels, a_page of them a page."""
        at = int(params.cursor) if params and params.cursor else 0
        after = at + self.a_page
        return ListResourcesResult(
            resources=[each.resource for each in self.panels[at:after]],
            next_cursor=str(after) if self.endless or
            after < len(self.panels) else None)

    async def _read(self, ctx, params):
        for panel in self.panels:
            if params.uri.partition("?")[0] == panel.uri:
                found = await panel.read(params.uri)
                return ReadResourceResult(contents=[found])
        raise MCPError(INVALID_PARAMS, "There is no such resource.")

    async def _listened(self, ctx, params):
        if self.refuses is not None:
            raise self.refuses
        if self._stopping:
            raise MCPError(INTERNAL_ERROR, "It is stopping.")
        return await self._streams(ctx, params)


def _new_key(file):
    """A key, which the file then holds."""
    return _put_key(file, secrets.token_hex(32))


def _put_key(file, key):
    file.touch(0o600)
    file.write_text(key)
    return key


def eventually(found, what="it did not come"):
    """What found gives, once it gives anything that is true."""
    ends = time.monotonic() + PATIENCE
    while not (given := found()):
        assert time.monotonic() < ends, what
        time.sleep(0.01)
    return given


def main():
    """Be one made-up module, for a drive of the App (web/e2e/servers.mjs), of
    the folder for its files, the ID and the title that the arguments give.

    It serves, prints one line of JSON, {"list": <the path of a list of the
    installed modules, as an install writes one, which has it alone>}, and
    goes on until standard input closes. Each line that it reads there before
    then is a command, a JSON object of one member, answered by one line of
    JSON:

      panels  Given the panels that it has from now on, each {"id", "title",
              "icon", "size", "shown", "rows", "empty", "days", "fails"}, as it
              offers one: days, what it holds, its blocks by the day; and
              fails, why it cannot give that, by the members that the
              dashboard then has of it, or null. Whoever listens is told of
              each. Answers {"panels": <how many>}.
      fails   Given {"id", "fails"}, the same of one panel, of which nobody is
              told: a module says nothing by itself of a store that it lost,
              nor of one that it has again. Answers {"fails": <the ID>}.
      missed  Given why the host is to miss it, or null (MadeUp.miss). Answers
              {"missed": <the same>}."""
    folder, id, title = sys.argv[1:]
    made = MadeUp(folder, id=id, title=title)
    made.new_host_key()
    made.start()
    listed = Path(folder) / "modules.json"
    listed.write_text(json.dumps(
        {"version": VERSION, "modules": [made.entry]}))

    def panels(given):
        made.panels = [Shown.given(made.id, each) for each in given]
        made.tell(*made.panels)
        return {"panels": len(given)}

    def fails(given):
        [panel] = [each for each in made.panels if each.id == given["id"]]
        panel.fails = fault_of(given["fails"])
        return {"fails": panel.id}

    def missed(given):
        made.miss(given)
        return {"missed": given}

    commands = {"panels": panels, "fails": fails, "missed": missed}
    print(json.dumps({"list": str(listed)}), flush=True)
    for line in sys.stdin:
        (command, given), = json.loads(line).items()
        print(json.dumps(commands[command](given)), flush=True)
    made.stop()


if __name__ == "__main__":
    main()
