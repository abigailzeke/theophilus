"""The adapters of the two ports to a module, over the MCP SDK's client:
McpModule, of the Module server port, by the agent's key, and McpPanels, of
the Panel server port, by Theophilus's own.

A look at a module is one connection: server/discover, by which the two agree
on the protocol's revision, and tools/list, page by page, each with the
agent's key as it is at that look. It has the seconds that it is given,
whatever takes them. A read of a panel is one connection too, and one request,
with as many seconds as it is given.
A key goes to the module's address and to no proxy of the environment's.

The panels of a module are its resources that say so, by an extension of the
protocol, EXTENSION, in the one revision that is known here. McpPanels follows
them from begin until close: it lists them, opens a stream on which the module
tells of each that has changed, and says that something has. A stream that is
over, in whatever way, or that says nothing for SILENCE seconds, where a module
says that it is there every fifteen, is opened again at the pace that is
given, and the panels are listed again with it, since nothing of what was
missed is told later. Nothing tells either that a panel which could not be read
can be: so one that could not, while the stream is open, is read again by
itself, at the same pace.

The SDK's client is asynchronous. It runs on one event loop, in a thread of
each adapter's own, which starts with its first use and stays until close.
The caller waits for what it asked and no longer than its time, and what is
left of a look or a read that was missed ends by itself: so a system that
takes long to say that a name is not there holds nobody up.

Nothing of what a module answered is in an error's message or in a log. What
the SDK logs of an answer it could not read quotes the answer, so it is heard
by nobody, and why a module was missed is said by the port's word."""

import asyncio
import json
import logging
import threading
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Iterator,
    Mapping,
    Sequence,
)
from concurrent.futures import CancelledError, Future
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import date
from functools import partial
from itertools import chain, repeat
from typing import Any

import httpx2
from mcp import Client
from mcp.client.extension import advertise
from mcp.client.streamable_http import streamable_http_client
from mcp.client.subscriptions import SubscriptionLost
from mcp.shared.exceptions import ConnectionClosedError, MCPError
from mcp.shared.uri_template import UriTemplate
from mcp_types import (
    CONNECTION_CLOSED,
    INTERNAL_ERROR,
    INVALID_REQUEST,
    PARSE_ERROR,
    ReadResourceResult,
    Resource,
    TextResourceContents,
    Tool,
)
from mcp_types.version import LATEST_MODERN_VERSION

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
from theophilus.ports.panel_server import (
    FAILED,
    STORE_UNAVAILABLE,
    Held,
    Offered,
    PanelsUnavailable,
)
from theophilus.ports.secret_store import ClientKey, ClientKeyUnavailable

# Seconds that close waits for the thread to end, and those after which what
# is left on its loop is ended again.
CLOSE_WAIT = 2.0
ENDED_AGAIN = 0.05

# The seconds for which a stream says nothing before it is taken for broken.
SILENCE = 45.0

# The extension of the protocol that a module's panels are, and the revision
# of it that is known here; where a resource says what it is as a panel; and
# where an error says, by a word, that the module cannot use what it keeps.
EXTENSION = "io.github.abigailzeke/panels"
REVISION = "1"
PANEL = "io.github.abigailzeke/panel"
STORE = "io.github.abigailzeke/store"

# The codes of the errors that the SDK's client makes of an answer that came
# and is none of the protocol's, or that did not come whole.
_NO_ANSWERS = frozenset({CONNECTION_CLOSED, INVALID_REQUEST, PARSE_ERROR})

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
            raise self._missed(_of_the_key(error)) from None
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
        connection = _Connection(self._module.address, key)
        try:
            async with connection.opened() as client:
                return tuple([_operation(tool)
                              async for page in _pages(client.list_tools)
                              for tool in page.tools])
        except Exception as error:
            return connection.why(error)

    def _missed(self, reason: str) -> ModuleUnavailable:
        return ModuleUnavailable(self._module.id, reason)


@dataclass(frozen=True)
class _Missed:
    """What was met in the place of panels, or of what one holds: the port's
    word for it, and the module's own sentence, or None."""
    reason: str
    why: str | None = None


class McpPanels:
    """The panels of one module, behind the Panel server port.

    key reads Theophilus's key to it; within is how many seconds a read has;
    and again holds the seconds after which what failed is tried again, once
    and once more, the last of them from there on.

    Each of the others is told on the thread that follows the module, and is
    to hold it up by nothing: changed, that what the panels are, or what one
    holds, may have changed; listed, how many there are, as the stream is
    opened; and broke, the port's word for why one that was open is no
    more."""

    def __init__(self, module: Module, key: Callable[[], ClientKey],
                 within: float, again: Sequence[float],
                 changed: Callable[[], None], *,
                 listed: Callable[[int], None],
                 broke: Callable[[str], None]) -> None:
        self._module = module
        self._key = key
        self._changed = changed
        self._tell_listed = listed
        self._tell_broke = broke
        self._loop = _Loop(f"panels-{module.id}")
        self._connection = partial(_of_the_host, module.address, key)
        self._waits = partial(_waits, again)
        self._reads = _Reads(self._connection, within, self._waits, changed)
        self._listed: tuple[Offered, ...] | None = None
        # Why there is no stream, as the last try to open one found it.
        self._reason = NO_ANSWER

    def begin(self) -> None:
        """Follow the module from now on, until close."""
        self._loop.begun(self._follow())

    def close(self) -> None:
        """End the event loop, with whatever is left on it."""
        self._loop.end(CLOSE_WAIT)

    def panels(self) -> tuple[Offered, ...]:
        if self._listed is None:
            # The key says why by itself, before anything was tried.
            try:
                self._key()
            except ClientKeyUnavailable as error:
                raise self._unavailable(
                    _Missed(_of_the_key(error))) from None
            raise self._unavailable(_Missed(self._reason))
        return self._listed

    def read(self, panel: Offered, day: date) -> Held:
        try:
            found = self._loop.begun(self._reads.read(panel, day)).result()
        except CancelledError:
            # It was closed meanwhile.
            raise self._unavailable(_Missed(NO_ANSWER)) from None
        if isinstance(found, _Missed):
            raise self._unavailable(found)
        return found

    def _unavailable(self, missed: _Missed) -> PanelsUnavailable:
        return PanelsUnavailable(self._module.id, missed.reason, missed.why)

    async def _follow(self) -> None:
        """Hold the stream open, and open it again whenever it is over. That
        it cannot be is said once, as the first try fails."""
        waits, told = self._waits(), False
        while True:
            was_open, self._reason = await self._stream()
            if was_open:
                self._reads.end()
                self._tell_broke(self._reason)
                waits, told = self._waits(), False
            elif not told:
                told = True
                self._changed()
            await asyncio.sleep(next(waits))

    async def _stream(self) -> tuple[bool, str]:
        """List the panels, open the stream of their changes, and say each,
        until it is over. Return whether it was ever open, and why it is
        not."""
        was_open, reason = False, NO_ANSWER
        try:
            connection = self._connection(silence=SILENCE)
        except ClientKeyUnavailable as error:
            return False, _of_the_key(error)
        try:
            async with connection.opened() as client:
                self._reads.known = _has_panels(client)
                if not self._reads.known:
                    raise ValueError("no extension that is known")
                panels = tuple([_offered(each) async for page in
                                _pages(client.list_resources)
                                for each in page.resources
                                if PANEL in (each.meta or {})])
                async with client.listen(resource_subscriptions=[
                        panel.uri for panel in panels]) as changes:
                    was_open, self._listed = True, panels
                    self._reads.begin()
                    self._tell_listed(len(panels))
                    self._changed()
                    async for _ in changes:
                        self._changed()
        except Exception as error:
            reason = _missed(connection, error).reason
        return was_open, reason


@dataclass(frozen=True)
class _Failing:
    """A panel that could not be read: why, the waits that are left before it
    is read again, and what does that once the next of them is over."""
    missed: _Missed
    waits: Iterator[float]
    again: asyncio.TimerHandle


class _Reads:
    """What the panels of one module hold, asked of it a day at a time, each
    ask with within seconds. All of it is on the event loop.

    A panel that could not be read while the stream is open, from begin until
    end, is read again by itself until that comes to something else, which is
    then said; and for as long as it still cannot be, from there on. While
    there is no stream nothing is, since its opening is said too.

    connection makes one to the module, which is not open yet; waits gives the
    seconds to wait before each of those reads; and changed says that
    something is other than it was."""

    def __init__(self, connection: Callable[..., "_Connection"],
                 within: float, waits: Callable[[], Iterator[float]],
                 changed: Callable[[], None]) -> None:
        self._connection = connection
        self._within = within
        self._waits = waits
        self._changed = changed
        # Whether the module has panels that are known here, as it was last
        # found: one of another revision is not asked for what they hold.
        self.known = True
        self._open = False
        self._failing: dict[str, _Failing] = {}
        # The loop itself holds a task no more than weakly.
        self._under_way: set[asyncio.Task[Any]] = set()

    def begin(self) -> None:
        self._open = True

    def end(self) -> None:
        self._open = False
        for failing in self._failing.values():
            failing.again.cancel()
        self._failing.clear()

    async def read(self, panel: Offered, day: date) -> Held | _Missed:
        """Find what a panel holds of a day, or why that cannot be told, by
        the time that an ask has."""
        asking = asyncio.ensure_future(self._asked(panel, day))
        await asyncio.wait([asking], timeout=self._within)
        if asking.done():
            found = asking.result()
        else:
            asking.cancel()
            found = _Missed(NO_ANSWER)
        if self._open:
            self._came_to(panel, day, found)
        return found

    async def _asked(self, panel: Offered, day: date) -> Held | _Missed:
        """Ask the module for what a panel holds of a day. It raises nothing,
        since nobody is left to hear it of an ask whose time is up."""
        if not self.known:
            return _Missed(NOT_UNDERSTOOD)
        try:
            # With the revision known, nothing is asked for before the read.
            connection = self._connection(mode=LATEST_MODERN_VERSION)
        except ClientKeyUnavailable as error:
            return _Missed(_of_the_key(error))
        try:
            address = UriTemplate.parse(panel.says["day"]).expand(
                {"day": day.isoformat()})
            async with connection.opened() as client:
                return _held(await client.read_resource(address))
        except Exception as error:
            return _missed(connection, error)

    def _came_to(self, panel: Offered, day: date,
                 found: Held | _Missed) -> None:
        """Take in what a read of a panel came to, whoever asked for it."""
        before = self._failing.pop(panel.uri, None)
        same = before is not None and before.missed == found
        if before is not None:
            before.again.cancel()
            if not same:
                self._changed()
        if isinstance(found, _Missed):
            waits = before.waits if same else self._waits()
            self._failing[panel.uri] = _Failing(
                found, waits, asyncio.get_running_loop().call_later(
                    next(waits), self._again, panel, day))

    def _again(self, panel: Offered, day: date) -> None:
        reading = asyncio.ensure_future(self.read(panel, day))
        self._under_way.add(reading)
        reading.add_done_callback(self._under_way.discard)


class _Connection:
    """One connection to a module, over the SDK's client, by the key of one
    client of it. silence is for how many seconds nothing may come of an
    answer, None for as long as it takes, and the rest is the client's own."""

    def __init__(self, address: str, key: str, silence: float | None = None,
                 **client: Any) -> None:
        self._address = address
        self._key = key
        self._silence = silence
        self._client = client
        self._refused = False
        # The status of the last answer that came.
        self.status: int | None = None

    @asynccontextmanager
    async def opened(self) -> AsyncIterator[Client]:
        """Open it, for as long as the client that is given is used."""
        async with httpx2.AsyncClient(
                headers={"Authorization": f"Bearer {self._key}"},
                event_hooks={"response": [self._answered]},
                timeout=httpx2.Timeout(None, read=self._silence),
                trust_env=False) as http, \
                Client(streamable_http_client(
                    self._address, http_client=http), **self._client
                ) as client:
            yield client

    def why(self, error: Exception) -> str:
        """The ports' word for what ended it, of one that is no error of the
        module's own."""
        return KEY_REFUSED if self._refused else NO_ANSWER \
            if _among(error, httpx2.TransportError, ConnectionClosedError) \
            else NOT_UNDERSTOOD

    async def _answered(self, response: httpx2.Response) -> None:
        self.status = response.status_code
        self._refused = self._refused or response.status_code == 401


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
            # The SDK's client can give an end that comes as it connects as a
            # connection that failed, after which whoever asked goes on, and
            # can wait for a task of its own that has ended before it. So what
            # is left is ended again, until nothing is.
            while left := asyncio.all_tasks() - {asyncio.current_task()}:
                for task in left:
                    task.cancel()
                await asyncio.wait(left, timeout=ENDED_AGAIN)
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


def _of_the_host(address: str, key: Callable[[], ClientKey],
                 **more: Any) -> _Connection:
    """A connection of Theophilus's own to a module, by the key as it is now,
    which says that it knows the module's panels. It is not open yet."""
    return _Connection(address, key().value, extensions=[advertise(
        EXTENSION, {"revision": REVISION})], **more)


def _waits(again: Sequence[float]) -> Iterator[float]:
    """The seconds to wait before each time that a thing is tried again."""
    return chain(again, repeat(again[-1]))


def _of_the_key(error: ClientKeyUnavailable) -> str:
    """The ports' word for a key that cannot be read."""
    return KEY_MISSING if error.reason == KEY_MISSING else KEY_REFUSED


async def _pages(listed: Callable[..., Awaitable[Any]]) -> AsyncIterator[Any]:
    """Each page of what a module lists."""
    page = await listed()
    yield page
    while page.next_cursor is not None:
        page = await listed(cursor=page.next_cursor)
        yield page


def _has_panels(client: Client) -> bool:
    """Whether a module has the extension, at the revision known here."""
    declared = (client.server_capabilities.extensions or {}).get(EXTENSION)
    return declared is not None and declared.get("revision") == REVISION


def _offered(resource: Resource) -> Offered:
    """A resource that says that it is a panel, as the port has one."""
    says = (resource.meta or {})[PANEL]
    return Offered(resource.uri, resource.name, resource.title,
                   resource.icons[0].src if resource.icons else None,
                   says if isinstance(says, Mapping) else {})


def _held(read: ReadResourceResult) -> Held:
    """What a panel holds, as its module answered it: one text of JSON. Raises
    an error for any other answer."""
    [content] = read.contents
    if isinstance(content, TextResourceContents):
        held = json.loads(content.text)
        if isinstance(held, dict) and isinstance(held.get("blocks"), list):
            return Held(tuple(held["blocks"]))
    raise ValueError("no text of blocks")


def _missed(connection: _Connection, error: Exception) -> _Missed:
    """What was met in the place of an answer about a module's panels. The
    module's own errors come as any other answer does, by the status of one,
    and what the SDK makes of anything else has a code of its own."""
    said = _among(error, MCPError)
    if said is None or connection.status != 200 or said.code in _NO_ANSWERS:
        return _Missed(connection.why(error))
    word = said.data.get(STORE) if isinstance(said.data, Mapping) else None
    if said.code == INTERNAL_ERROR and isinstance(word, str) and word:
        return _Missed(STORE_UNAVAILABLE, said.message)
    return _Missed(FAILED)


def _among(error: BaseException | None, *kinds: type[Exception]
           ) -> Any | None:
    """The first of these kinds that error is: among what the client's tasks
    raised together, as what a stream was lost by, or by itself; or None."""
    within = error.exceptions if isinstance(error, ExceptionGroup) else \
        [error.__cause__] if isinstance(error, SubscriptionLost) else []
    return next((found for each in within
                 if (found := _among(each, *kinds)) is not None),
                error if isinstance(error, kinds) else None)
