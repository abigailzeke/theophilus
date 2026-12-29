"""The deadline of a request, over uvicorn's own protocol class for HTTP.

A connection waits for a request from when it is taken, and for the next from
when it is done with the one before: that one has come whole, and its answer
has ended. A request that has not come whole, its head and its body, by its
deadline is ended with its connection, whatever it was answered meanwhile. One
that has is answered for as long as that takes, and what was answered is still
sent to whoever reads it slowly.

What has come of a request is asked of h11, which reads them for uvicorn, by
its own two states of a connection: the client's, and this side's."""

import asyncio
from typing import Any

import h11
from uvicorn.protocols.http.h11_impl import H11Protocol


class Arriving(H11Protocol):
    """One connection. deadline is how many seconds a request has."""

    def __init__(self, *given: Any, deadline: float, **more: Any) -> None:
        super().__init__(*given, **more)
        self._deadline = deadline
        self._due: asyncio.TimerHandle | None = None
        # How long uvicorn itself lets a connection be on which nothing comes
        # after an answer, which would else be less.
        self.timeout_keep_alive = deadline

    def connection_made(self, transport: asyncio.Transport) -> None:
        super().connection_made(transport)
        self._wait()

    def connection_lost(self, exc: Exception | None) -> None:
        super().connection_lost(exc)
        self._wait_no_more()

    def data_received(self, data: bytes) -> None:
        # Answered already, though its body is still to come.
        answered = self.conn.our_state is h11.DONE
        super().data_received(data)
        if self.conn.their_state not in (h11.IDLE, h11.SEND_BODY):
            self._wait_no_more()
        elif answered and self.conn.our_state is not h11.DONE:
            # That body has come, and this is the next request's time.
            self._wait_no_more()
            self._wait()

    def on_response_complete(self) -> None:
        super().on_response_complete()
        if self.conn.their_state in (h11.IDLE, h11.SEND_BODY):
            self._wait()

    def _wait(self) -> None:
        """Wait for a request until its deadline, which stands once it is
        set."""
        if self._due is None:
            self._due = self.loop.call_later(self._deadline,
                                             self.transport.close)

    def _wait_no_more(self) -> None:
        if self._due is not None:
            self._due.cancel()
            self._due = None
