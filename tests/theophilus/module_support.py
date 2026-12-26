"""Modules made up for a test: each a server of the MCP SDK's, on a port that
the system gives it, behind a key of its own, whose ID, title, operations and
words are drawn at random, so that no code can know one."""

import asyncio
import os
import secrets
import socket
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import uvicorn
from mcp.server.lowlevel import Server
from mcp_types import (
    CallToolResult,
    ListToolsResult,
    TextContent,
    Tool,
    ToolAnnotations,
)

from theophilus.module_list import Module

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


class MadeUp:
    """A module, its files in folder. Its operations are one of each of KINDS,
    by the names in named; each call of one is kept in calls, by its name, its
    arguments and the caller's ID of it, and answered with said."""

    def __init__(self, folder):
        self.id, self.title, self.said = drawn(), f"The {drawn()}", drawn("s")
        self.named = SimpleNamespace(**{kind: drawn("o") for kind in KINDS})
        self.keeps = f"The {drawn()} keeps the user's {drawn()}."
        self.calls = []
        # Each request that had the key, by its method.
        self.asked = []
        self.clients = Path(folder) / self.id
        self.clients.mkdir(mode=0o700)
        self.port = 0
        self.key = self.new_key()
        self._server = self._thread = None

    @property
    def address(self):
        return f"http://127.0.0.1:{self.port}/mcp"

    @property
    def key_file(self):
        return self.clients / "agent.key"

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
        key = secrets.token_hex(32)
        self.key_file.touch(0o600)
        self.key_file.write_text(key)
        self.key = key
        return key

    def tool(self, kind):
        """The full name of its operation of a kind, as a run calls it."""
        return f"mcp__{self.id}__{getattr(self.named, kind)}"

    def start(self):
        """Serve, at the port it had where it had one."""
        listening = socket.create_server(("127.0.0.1", self.port))
        self.port = listening.getsockname()[1]
        served = Server(drawn(), on_list_tools=self._listed,
                        on_call_tool=self._called)
        app = served.streamable_http_app(streamable_http_path="/mcp",
                                         stateless_http=True)
        self._server = uvicorn.Server(uvicorn.Config(
            self._gate(app), ws="none", lifespan="off", log_config=None,
            access_log=False, timeout_graceful_shutdown=1))

        async def serve():
            async with served.session_manager.run():
                await self._server.serve(sockets=[listening])
        self._thread = threading.Thread(target=asyncio.run, args=(serve(),),
                                        daemon=True)
        self._thread.start()
        return self

    def stop(self):
        if self._thread is not None:
            self._server.should_exit = True
            self._thread.join(PATIENCE)
            self._thread = None

    def _gate(self, app):
        async def gate(scope, receive, send):
            given = dict(scope["headers"]).get(b"authorization")
            if given == f"Bearer {self.key}".encode():
                self.asked.append(scope["method"])
                return await app(scope, receive, send)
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


def eventually(found, what="it did not come"):
    """What found gives, once it gives anything that is true."""
    ends = time.monotonic() + PATIENCE
    while not (given := found()):
        assert time.monotonic() < ends, what
        time.sleep(0.01)
    return given
