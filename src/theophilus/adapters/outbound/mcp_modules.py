"""The Module server port's adapter, over the MCP SDK's client.

A look at a module is one connection: server/discover, by which the two agree
on the protocol's revision, and tools/list, page by page, each with the
agent's key as it is at that look. It has the seconds that it is given,
whatever takes them.
The key goes to the module's address and to no proxy of the environment's.

The SDK's client is asynchronous. It runs on one event loop, in a thread of
this adapter's own, which starts with the first look and stays until close.
The caller waits for the look and no longer than its time, and what is left of
a look that was missed ends by itself: so a system that takes long to say that
a name is not there holds nobody up.

Nothing of what a module answered is in an error or in a log. What the SDK
logs of an answer it could not read quotes the answer, so it is heard by
nobody, and why a module was missed is said by the port's word."""

import asyncio
import logging
import threading
from collections.abc import Callable
from concurrent.futures import Future

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp_types import Tool

from theophilus.module_list import Module
from theophilus.ports.module_server import (
    KEY_MISSING,
    KEY_REFUSED,
    NO_ANSWER,
    NOT_UNDERSTOOD,
    ModuleUnavailable,
    Operation,
    Reached,
)
from theophilus.ports.secret_store import ClientKey, ClientKeyUnavailable

# Seconds that close waits for the thread to end.
CLOSE_WAIT = 2.0

logging.getLogger("mcp").setLevel(logging.CRITICAL + 1)


class McpModule:
    """One module, behind the Module server port. key reads the agent's key to
    it, and within is how many seconds a look has."""

    def __init__(self, module: Module, key: Callable[[], ClientKey],
                 within: float) -> None:
        self._module = module
        self._key = key
        self._within = within
        self._loop = _Loop(f"module-{module.id}")

    def reached(self) -> Reached:
        try:
            key = self._key().value
        except ClientKeyUnavailable as error:
            raise self._missed(KEY_MISSING if error.reason == KEY_MISSING
                               else KEY_REFUSED) from None
        looking = self._loop.begun(self._look(key))
        try:
            found = looking.result(self._within)
        except TimeoutError:
            looking.cancel()
            raise self._missed(NO_ANSWER) from None
        if isinstance(found, str):
            raise self._missed(found)
        return Reached(self._module.address, key, found)

    def close(self) -> None:
        """End the event loop, with whatever is left on it."""
        self._loop.end(CLOSE_WAIT)

    async def _look(self, key: str) -> tuple[Operation, ...] | str:
        """Ask the module for its operations, and return them, or the port's
        word for whatever was met in their place. It raises nothing, since
        nobody is left to hear it of a look whose time is up."""
        refused = False

        async def answered(response: httpx2.Response) -> None:
            nonlocal refused
            refused = refused or response.status_code == 401
        try:
            async with httpx2.AsyncClient(
                    headers={"Authorization": f"Bearer {key}"},
                    event_hooks={"response": [answered]},
                    timeout=None, trust_env=False) as http, \
                    Client(streamable_http_client(
                        self._module.address, http_client=http)) as client:
                found: list[Operation] = []
                page = await client.list_tools()
                found += map(_operation, page.tools)
                while page.next_cursor is not None:
                    page = await client.list_tools(cursor=page.next_cursor)
                    found += map(_operation, page.tools)
                return tuple(found)
        except Exception as error:
            return KEY_REFUSED if refused else NO_ANSWER \
                if _of_the_connection(error) else NOT_UNDERSTOOD

    def _missed(self, reason: str) -> ModuleUnavailable:
        return ModuleUnavailable(self._module.id, reason)


class _Loop:
    """One event loop in a thread of its own, from its first use until it is
    ended."""

    def __init__(self, name: str) -> None:
        self._name = name
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._running: asyncio.AbstractEventLoop | None = None
        self._ended: asyncio.Event | None = None

    def begun(self, coroutine) -> Future:
        """Run a coroutine on the loop, and return what it comes to."""
        with self._lock:
            if self._thread is None:
                self._start()
            return asyncio.run_coroutine_threadsafe(coroutine, self._running)

    def end(self, wait: float) -> None:
        with self._lock:
            thread, self._thread = self._thread, None
            if thread is not None:
                self._running.call_soon_threadsafe(self._ended.set)
        if thread is not None:
            thread.join(wait)

    def _start(self) -> None:
        started = threading.Event()

        async def stay() -> None:
            self._running = asyncio.get_running_loop()
            self._ended = ended = asyncio.Event()
            started.set()
            await ended.wait()
        # It keeps no process from ending.
        self._thread = threading.Thread(
            target=lambda: asyncio.run(stay()), name=self._name, daemon=True)
        self._thread.start()
        started.wait()


def _operation(tool: Tool) -> Operation:
    """A tool of tools/list, by what its annotations declare. MCP takes one
    that is not declared for a tool that may change anything anywhere."""
    declared = tool.annotations
    return Operation(
        tool.name,
        reads=declared is not None and declared.read_only_hint is True,
        closed=declared is not None and declared.open_world_hint is False)


def _of_the_connection(error: Exception) -> bool:
    """Whether what ended a look is that no answer came, alone or among what
    the client's tasks raised together."""
    if isinstance(error, ExceptionGroup):
        return error.subgroup(httpx2.TransportError) is not None
    return isinstance(error, httpx2.TransportError)
