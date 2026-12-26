"""The changes of the panels, told to the host as they are kept.

The host listens on a stream that it holds open, which the SDK serves, and is
told the address of each panel that has changed, and no more: it reads the
panel again. Nothing is told twice, and nothing later: what nobody listened
for is gone, and whoever listens again reads again.

A change comes from whatever thread made it, and goes to the streams on the
loop that they are open on, which is the endpoint's. That is known from the
first of them on, and before there is one there is nobody to tell.

A stop ends the streams before the endpoint stops, each once it has told what
came before, with the answer by which a client knows that it was ended and not
cut off. From then on none is begun."""

import asyncio
from collections.abc import Callable, Coroutine
from contextlib import suppress
from typing import Any

from mcp.server.subscriptions import (
    InMemorySubscriptionBus,
    ListenHandler,
    ResourceUpdated,
)
from mcp.shared.exceptions import MCPError
from mcp_types import INTERNAL_ERROR, SubscriptionsListenResult

from hudson.inbound.panels import address
from hudson.names import PRODUCT


class Changes:
    """What is told of a change, and whoever listens."""

    def __init__(self) -> None:
        self._bus = InMemorySubscriptionBus()
        self._streams = ListenHandler(self._bus)
        self._under_way: set[asyncio.Task[None]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._ended = False

    async def listen(self, ctx: Any, params: Any
                     ) -> SubscriptionsListenResult:
        """Serve a stream, for as long as it is open: it is what answers
        subscriptions/listen."""
        # The loop first: an end that comes between the two finds it, and has
        # the streams closed there once this one is among them.
        self._loop = asyncio.get_running_loop()
        if self._ended:
            raise MCPError(INTERNAL_ERROR, f"{PRODUCT} is stopping, and tells "
                                           f"of no more changes.")
        return await self._streams(ctx, params)

    def tell(self, panel: str) -> None:
        """Tell whoever listens that a panel has changed, by its ID. It is
        called from any thread, waits for nothing and raises nothing."""
        self._soon(self._bus.publish, ResourceUpdated(address(panel)))

    def end(self) -> None:
        """End every stream, once it has told what came before, and begin no
        other."""
        self._ended = True
        self._soon(self._close)

    async def _close(self) -> None:
        self._streams.close()

    def _soon(self, do: Callable[..., Coroutine[Any, Any, None]], *given: Any
              ) -> None:
        """Have a thing done on the loop of the streams, where there is one,
        after all that was to be done there before it."""
        if self._loop is not None:
            # A loop that is closed has gone with all who listened there.
            with suppress(RuntimeError):
                self._loop.call_soon_threadsafe(self._begin, do, *given)

    def _begin(self, do: Callable[..., Coroutine[Any, Any, None]],
               *given: Any) -> None:
        # Each is a task, so that they are begun in their order. The loop
        # itself holds one no more than weakly.
        task = asyncio.create_task(do(*given))
        self._under_way.add(task)
        task.add_done_callback(self._under_way.discard)
