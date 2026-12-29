"""The adapters of the two ports to a module, over the MCP SDK's client:
McpModule, of the Module server port, by the agent's key, and McpPanels, of
the Panel server port, by Theophilus's own.

A look at a module is one connection: server/discover, by which the two agree
on the protocol's revision, and tools/list, page by page, each with the
agent's key as it is at that look. It has the seconds that it is given,
whatever takes them. A read of a panel is one connection too, and one request.
Several are under way side by side, each with the whole time of a read, so that
one which hangs costs no other anything; and each is timed by itself, from the
moment that the module is asked. One panel is read for a day once at a time,
however many ask for it: whoever does while a read of it is under way has the
answer of that one, unless the panel was said to have changed since that
began. A key goes to the module's address and to no proxy of the environment's.

A module is another program, and nothing that it sends is trusted: no message
of it is taken that is larger than MOST_ANSWER bytes, none is read whole to
find that out, and none is unpacked. One that is, is an answer that is not
understood.

The panels of a module are its resources that say so, by an extension of the
protocol, EXTENSION, in the one revision that is known here. McpPanels follows
them from begin until close: it lists them, the port's MOST_PANELS at the
most, opens a stream on which the module tells of each that has changed, and
says that something has. All of that before the stream is open has LISTING
seconds, and each request of it as many as a read has. A stream that cannot be
opened within that, that is over, in whatever way, or that says nothing for
SILENCE seconds, where a module says that it is there every fifteen, is opened
again at the pace that is given, and the panels are listed again with it, since
nothing of what was missed is told later. Nothing tells either that a panel
which could not be read can be: so one that could not, while the stream is open
and for as long as it is listed, is read again by itself, at the same pace.

The SDK's client is asynchronous. It runs on one event loop, in a thread of
each adapter's own, which starts with its first use and stays until close.
The caller waits for what it asked and no longer than its time, and what is
left of a look or a read that was missed ends by itself: so a system that
takes long to say that a name is not there holds nobody up. Once an adapter is
closed a call is answered by its port's own error, and starts nothing.

Nothing of what a module answered is in an error's message or in a log. What
the SDK logs of an answer it could not read quotes the answer, so it is heard
by nobody, and why a module was missed is said by the port's word."""

import asyncio
import json
import logging
import math
import threading
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Coroutine,
    Iterable,
    Iterator,
    Mapping,
    Sequence,
)
from concurrent.futures import CancelledError, Future
from contextlib import aclosing, asynccontextmanager, contextmanager
from dataclasses import dataclass, field, replace
from datetime import date
from functools import partial
from itertools import chain, repeat
from typing import Any

import anyio
import httpx2
from mcp import Client
from mcp.client.extension import advertise
from mcp.client.streamable_http import streamable_http_client
from mcp.client.subscriptions import ResourceUpdated, SubscriptionLost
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
    MOST_PANELS,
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

# The seconds for which a stream says nothing before it is taken for broken;
# and those that all has together by which one is opened.
SILENCE = 45.0
LISTING = 10.0

# The most bytes of one message of a module's: 1 MiB.
MOST_ANSWER = 1024 * 1024

# The extension of the protocol that a module's panels are, and the revision
# of it that is known here; where a resource says what it is as a panel; and
# where an error says, by a word, that the module cannot use what it keeps.
EXTENSION = "io.github.abigailzeke/panels"
REVISION = "1"
PANEL = "io.github.abigailzeke/panel"
STORE = "io.github.abigailzeke/store"

# What an answer is that is not packed, and one that is a stream of events.
_AS_IT_IS = "identity"
_EVENTS = "text/event-stream"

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
        try:
            looking = self._loop.begun(self._look(key))
            found = looking.result(self._within)
        except TimeoutError:
            looking.cancel()
            raise self._missed(NO_ANSWER) from None
        except CancelledError:
            # It is closed, or was meanwhile.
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
    word for it, and the module's own sentence, or None; and how long that
    took, by which no two are told apart."""
    reason: str
    why: str | None = None
    took: float | None = field(default=None, compare=False)


class McpPanels:
    """The panels of one module, behind the Panel server port.

    key reads Theophilus's key to it; within is how many seconds a read has,
    and each request by which the stream is opened; and again holds the
    seconds after which what failed is tried again, once and once more, the
    last of them from there on.

    Each of the others is told on the thread that follows the module, and is
    to hold it up by nothing: changed, that what the panels are, or what one
    holds, may have changed; listed, that they were listed, as the stream is
    opened; cut, how many are taken, where it lists more; and broke, the
    port's word for why a stream that was open is no more."""

    def __init__(self, module: Module, key: Callable[[], ClientKey],
                 within: float, again: Sequence[float],
                 changed: Callable[[], None], *,
                 listed: Callable[[], None],
                 cut: Callable[[int], None],
                 broke: Callable[[str], None]) -> None:
        self._module = module
        self._key = key
        self._within = within
        self._changed = changed
        self._tell_listed = listed
        self._tell_cut = cut
        self._tell_broke = broke
        self._loop = _Loop(f"panels-{module.id}")
        self._connection = partial(_of_the_host, module.address, key)
        self._waits = partial(_waits, again)
        self._reads = _Reads(self._connection, within, self._waits, changed)
        self._listed: tuple[Offered, ...] | None = None
        # Why there is no stream, as the last try to open one found it.
        self._reason = NO_ANSWER

    def begin(self) -> None:
        """Follow the module from now on, until close. Raises
        PanelsUnavailable after it."""
        if self._loop.begun(self._follow()).cancelled():
            raise self._unavailable(_Missed(NO_ANSWER))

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

    def read(self, panel: Offered, day: date) -> Callable[[], Held]:
        return partial(self._answer,
                       self._loop.begun(self._reads.read(panel, day)))

    def _answer(self, reading: Future) -> Held:
        """Wait for what a read comes to, which is no longer than one has."""
        try:
            found = reading.result()
        except CancelledError:
            # It is closed, or was meanwhile.
            raise self._unavailable(_Missed(NO_ANSWER)) from None
        if isinstance(found, _Missed):
            raise self._unavailable(found)
        return found

    def _unavailable(self, missed: _Missed) -> PanelsUnavailable:
        return PanelsUnavailable(self._module.id, missed.reason, missed.why,
                                 missed.took)

    async def _follow(self) -> None:
        """Hold the stream open, and open it again whenever it is over. That
        it cannot be is said once, as the first try fails."""
        waits, told = self._waits(), False
        while True:
            was_open, self._reason = await self._stream()
            if was_open:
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
            with _limited(self._within) as limits:
                async with connection.opened() as client:
                    self._reads.known = _has_panels(client)
                    if not self._reads.known:
                        raise ValueError("no extension that is known")
                    limits.next()
                    panels, more = await _listed(client, limits)
                    uris = [panel.uri for panel in panels if panel.addressed]
                    async with client.listen(
                            resource_subscriptions=uris) as changes:
                        limits.lift()
                        was_open, self._listed = True, panels
                        with self._reads.followed(uris):
                            self._tell_listed()
                            if more:
                                self._tell_cut(MOST_PANELS)
                            self._changed()
                            async for change in changes:
                                if isinstance(change, ResourceUpdated):
                                    self._reads.let_go(change.uri)
                                self._changed()
        except Exception as error:
            reason = _missed(connection, error).reason
        return was_open, reason


@dataclass(frozen=True)
class _Limits:
    """The time that there is to open a stream in: each seconds for each
    request, and all of them by ends."""
    scope: anyio.CancelScope
    each: float
    ends: float

    def next(self) -> None:
        """The next request begins."""
        self.scope.deadline = min(anyio.current_time() + self.each, self.ends)

    def lift(self) -> None:
        """The stream is open, and is so for as long as it is."""
        self.scope.deadline = math.inf


@contextmanager
def _limited(each: float) -> Iterator[_Limits]:
    """Hold what is done within to each seconds for each request, the first
    from now on, and to LISTING for all of them together. Past either it raises
    TimeoutError, whatever is under way. The scope is of the library that the
    SDK's client is written over, so that this ends in its own order."""
    with anyio.fail_after(None) as scope:
        limits = _Limits(scope, each, anyio.current_time() + LISTING)
        limits.next()
        yield limits


@dataclass
class _Unsettled:
    """A panel that could not be read, until it has been for a whole step of
    the pace: the day that it was last asked for, why it could not be read as
    it was last found, or None where it was, and whether there is anything to
    tell of it, as that it could not be read is at first, and whatever is found
    after that and is other than what was found before; whether it was told of
    as one that can be read; the waits that are left before the steps to come;
    and what takes the next of these once its wait is over."""
    panel: Offered
    day: date
    missed: _Missed | None
    waits: Iterator[float]
    other: bool = True
    was_read: bool = False
    step: asyncio.TimerHandle | None = None


class _Reads:
    """What the panels of one module hold, asked of it a day at a time, each
    ask with within seconds, however many are under way. All of it is on the
    event loop.

    Whoever asks for a panel and a day while a read of the same is under way
    shares that one, and waits for no more than is left of it. It is over as
    its answer comes, whatever else is under way, and whoever asks after that
    has a new one. So however many ask at once, the module is asked for each
    panel once. A read that began before a panel may have come to hold
    something other is let go of as that is said: it goes on for whoever waits
    for it, and whoever asks from then on has one that began later. A read at
    a step of the pace, below, is shared with nobody.

    A panel that is followed and could not be read is read again by itself at
    each step of the pace, until it can be. Those that were listed are
    followed while the stream is open, and no other: nobody asks for one that
    has gone from the list, and while there is no stream its opening is said.
    That one can be read is said at once, the first time. That it cannot, and
    for another reason, and whatever is other after that, is said at a step
    alone, whoever found it, and once: whoever hears of it reads the panel, and
    would hear of what that finds. For as long as it stays so nothing more is
    said. The pace is the steps' own, and no read of whoever asks puts one off,
    but the one that finds that it can be read. A step at which there is
    nothing to say of a panel that can be read ends this, and what comes later
    is new.

    connection makes one to the module, which is not open yet; waits gives the
    pace, the seconds to wait before each of those reads; and changed says
    that something is other than it was."""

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
        # Those that are followed, by their addresses.
        self._followed: frozenset[str] = frozenset()
        self._unsettled: dict[str, _Unsettled] = {}
        # The reads that are shared, each while it is under way, by the
        # panel's address and name and the day.
        self._shared: dict[tuple[str, str, date],
                           asyncio.Task[Held | _Missed]] = {}
        # The loop itself holds a task no more than weakly.
        self._under_way: set[asyncio.Task[Any]] = set()

    @contextmanager
    def followed(self, uris: Iterable[str]) -> Iterator[None]:
        """Follow the panels at these addresses, and no other, until this is
        left, in whatever way that is: no step is to come after it. What
        changed in them before is told by nobody."""
        self._followed = frozenset(uris)
        self._shared.clear()
        try:
            yield
        finally:
            self._followed = frozenset()
            for unsettled in self._unsettled.values():
                unsettled.step.cancel()
            self._unsettled.clear()

    def let_go(self, address: str) -> None:
        """Share the reads of the panel at this address that are under way
        with nobody more, since what it holds may be other than it was. The
        protocol lets a change be told at an address within a panel's own."""
        for asked_for in [each for each in self._shared
                          if address.startswith(each[0])]:
            del self._shared[asked_for]

    async def read(self, panel: Offered, day: date) -> Held | _Missed:
        """Find what a panel holds of a day, or why that cannot be told, for
        whoever asks: by the read of it that is under way, or by a new one."""
        asked_for = panel.uri, panel.name, day

        async def shared() -> Held | _Missed:
            try:
                return await self._read(panel, day)
            finally:
                # Unless it was let go of, and another is in its place.
                if self._shared.get(asked_for) is asyncio.current_task():
                    del self._shared[asked_for]
        if asked_for not in self._shared:
            self._shared[asked_for] = asyncio.ensure_future(shared())
        return await self._shared[asked_for]

    async def _read(self, panel: Offered, day: date,
                    at_a_step: bool = False) -> Held | _Missed:
        """Ask the module for what a panel holds of a day, for whoever asked
        or at a step of the pace, and take in what that comes to."""
        found = self._to_ask_by()
        if not isinstance(found, _Missed):
            found = await self._timed(self._asked(found, panel, day))
        self._came_to(panel, day, found, at_a_step)
        return found

    def _to_ask_by(self) -> "_Connection | _Missed":
        """A connection to ask the module by, or why it is not asked."""
        if not self.known:
            return _Missed(NOT_UNDERSTOOD)
        try:
            # With the revision known, nothing is asked for before the read.
            return self._connection(mode=LATEST_MODERN_VERSION)
        except ClientKeyUnavailable as error:
            return _Missed(_of_the_key(error))

    async def _timed(self, ask: Coroutine[Any, Any, Held | _Missed]
                     ) -> Held | _Missed:
        """What an ask comes to by the time that one has, and how long that
        took."""
        clock = asyncio.get_running_loop().time
        began = clock()
        asking = asyncio.ensure_future(ask)
        await asyncio.wait([asking], timeout=self._within)
        if asking.done():
            found = asking.result()
        else:
            asking.cancel()
            found = _Missed(NO_ANSWER)
        return replace(found, took=clock() - began)

    async def _asked(self, connection: "_Connection", panel: Offered,
                     day: date) -> Held | _Missed:
        """Ask the module for what a panel holds of a day. It raises nothing,
        since nobody is left to hear it of an ask whose time is up."""
        try:
            address = UriTemplate.parse(panel.says["day"]).expand(
                {"day": day.isoformat()})
            async with connection.opened() as client:
                return _held(await client.read_resource(address))
        except Exception as error:
            return _missed(connection, error)

    def _came_to(self, panel: Offered, day: date, found: Held | _Missed,
                 at_a_step: bool) -> None:
        """Take in what a read of a panel came to, whoever asked for it."""
        if panel.uri not in self._followed:
            return
        missed = found if isinstance(found, _Missed) else None
        unsettled = self._unsettled.get(panel.uri)
        if unsettled is None:
            if missed is None:
                return
            unsettled = self._unsettled[panel.uri] = _Unsettled(
                panel, day, missed, self._waits())
            self._wait(unsettled)
        unsettled.day = day
        unsettled.other = unsettled.other or unsettled.missed != missed
        unsettled.missed = missed
        told = unsettled.other and (
            at_a_step or missed is None and not unsettled.was_read)
        if told:
            unsettled.other = False
            if missed is None:
                unsettled.was_read = True
                self.let_go(panel.uri)
            self._changed()
        # What is still to be told is told at the step that is to come.
        if told or at_a_step and missed is not None:
            self._wait(unsettled)

    def _wait(self, unsettled: _Unsettled) -> None:
        """Have the next step taken once the next wait is over, in place of
        the one that was to come."""
        if unsettled.step is not None:
            unsettled.step.cancel()
        unsettled.step = asyncio.get_running_loop().call_later(
            next(unsettled.waits), self._take_step, unsettled)

    def _take_step(self, unsettled: _Unsettled) -> None:
        """Read the panel again, or have done with it where it can be read and
        nothing is to be told of it."""
        if unsettled.missed is None and not unsettled.other:
            del self._unsettled[unsettled.panel.uri]
            return
        reading = asyncio.ensure_future(self._read(
            unsettled.panel, unsettled.day, at_a_step=True))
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
                headers={"Authorization": f"Bearer {self._key}",
                         "Accept-Encoding": _AS_IT_IS},
                event_hooks={"response": [self._answered]},
                timeout=httpx2.Timeout(None, read=self._silence),
                transport=_Bounded(trust_env=False), trust_env=False
                ) as http, \
                Client(streamable_http_client(
                    self._address, http_client=http,
                    max_sse_event_size=MOST_ANSWER), **self._client
                ) as client:
            yield client

    def why(self, error: Exception) -> str:
        """The ports' word for what ended it, of one that is no error of the
        module's own."""
        return KEY_REFUSED if self._refused else NO_ANSWER \
            if _among(error, httpx2.TransportError, ConnectionClosedError,
                      TimeoutError) else NOT_UNDERSTOOD

    async def _answered(self, response: httpx2.Response) -> None:
        self.status = response.status_code
        self._refused = self._refused or response.status_code == 401


class _Bounded(httpx2.AsyncHTTPTransport):
    """The way to a module, by which no answer is taken that is packed, since
    none was asked for so, nor one that is larger than MOST_ANSWER. A stream
    of events has no end, and the SDK's client holds each event of it to as
    much."""

    async def handle_async_request(self, request: httpx2.Request
                                   ) -> httpx2.Response:
        response = await super().handle_async_request(request)
        if response.headers.get("Content-Encoding", _AS_IT_IS) != _AS_IT_IS:
            await response.aclose()
            raise ValueError("an answer that is packed")
        if response.headers.get("Content-Type", "").startswith(_EVENTS):
            return response
        return httpx2.Response(
            response.status_code, headers=response.headers,
            stream=_BoundedStream(response.stream),
            extensions=response.extensions)


class _BoundedStream(httpx2.AsyncByteStream):
    """The body of an answer, of MOST_ANSWER bytes at the most."""

    def __init__(self, stream: Any) -> None:
        self._stream = stream

    async def __aiter__(self) -> AsyncIterator[bytes]:
        taken = 0
        async for piece in self._stream:
            taken += len(piece)
            if taken > MOST_ANSWER:
                raise ValueError("an answer that is too large")
            yield piece

    async def aclose(self) -> None:
        await self._stream.aclose()


class _Loop:
    """One event loop in a thread of its own, from its first use until it is
    ended, and never again after that."""

    def __init__(self, name: str) -> None:
        self._name = name
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._running: asyncio.AbstractEventLoop | None = None
        self._ended: asyncio.Event | None = None
        self._over = False

    def begun(self, coroutine) -> Future:
        """Run a coroutine on the loop, and return what it comes to. Once the
        loop was ended that is cancelled, as what is on it then is."""
        with self._lock:
            if self._over:
                coroutine.close()
                never = Future()
                never.cancel()
                return never
            if self._thread is None:
                self._start()
            return asyncio.run_coroutine_threadsafe(coroutine, self._running)

    def end(self, wait: float) -> None:
        with self._lock:
            self._over = True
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


async def _listed(client: Client, limits: _Limits
                  ) -> tuple[tuple[Offered, ...], bool]:
    """The panels that a module lists, up to MOST_PANELS, and whether it has
    more to list. Nothing is asked for past the page of the last of them."""
    panels: list[Offered] = []
    async with aclosing(_pages(client.list_resources)) as pages:
        async for page in pages:
            limits.next()
            panels += [_offered(each) for each in page.resources
                       if PANEL in (each.meta or {})]
            if len(panels) > MOST_PANELS or len(panels) == MOST_PANELS and \
                    page.next_cursor is not None:
                return tuple(panels[:MOST_PANELS]), True
    return tuple(panels), False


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
