"""The endpoint: Streamable HTTP at PATH, by the SDK's own app for each
client's server, behind the gate, on uvicorn. No session is kept, and a
request has a deadline to come whole by.

The SDK answers a request only where its Host is one the endpoint answers to,
and none that has an Origin, since no client is a browser."""

import asyncio
import ipaddress
import socket
import threading
from collections.abc import Iterable, Mapping
from contextlib import AsyncExitStack
from typing import Any

import uvicorn
from mcp.server.lowlevel import Server
from mcp.server.transport_security import TransportSecuritySettings

from hudson.inbound.arriving import Arriving
from hudson.inbound.gate import Gate

PATH = "/mcp"

# How long a stop waits for the requests under way, in seconds.
STOP_WAIT = 5


class Endpoint:
    """Serves each server to the client whose key it is under. deadline is how
    many seconds a request has to come whole. hosts are the values of Host it
    answers to beside its address and the loopback names at its port, which is
    the system's to choose where port is 0."""

    def __init__(self, servers: Mapping[str, Server], address: str, port: int,
                 deadline: float, hosts: Iterable[str] = ()) -> None:
        self._servers = dict(servers)
        self._address = address
        self._deadline = deadline
        self._hosts = list(hosts)
        self.port = port
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None
        # Whether it was told that no connection can be taken, since the last
        # that was.
        self._told = False

    def start(self) -> None:
        """Listen, and serve on a thread of its own. Whoever connects once
        this has returned is answered. Raises OSError where the port cannot
        be had."""
        listening = socket.create_server(
            (self._address, self.port), family=socket.AF_INET6
            if ipaddress.ip_address(self._address).version == 6
            else socket.AF_INET)
        self.port = listening.getsockname()[1]
        self._server = uvicorn.Server(uvicorn.Config(
            self._app(), loop="asyncio", ws="none",
            http=self._taken,
            interface="asgi3", lifespan="off", log_config=None,
            access_log=False, proxy_headers=False, server_header=False,
            workers=1, timeout_graceful_shutdown=STOP_WAIT))
        self._thread = threading.Thread(
            target=asyncio.run, args=(self._served(listening),),
            name="hudson-endpoint")
        self._thread.start()

    def stop(self) -> None:
        """Take no more requests, and wait for those under way, STOP_WAIT
        seconds at the most."""
        if self._server is not None and self._thread is not None:
            self._server.should_exit = True
            self._thread.join()

    def _app(self) -> Gate:
        hosts = {f"{name}:{self.port}" for name in
                 (_shown(self._address), "127.0.0.1", "localhost", "[::1]")}
        security = TransportSecuritySettings(
            allowed_hosts=[*sorted(hosts), *self._hosts], allowed_origins=[])
        return Gate({key: server.streamable_http_app(
            streamable_http_path=PATH, stateless_http=True,
            transport_security=security)
            for key, server in self._servers.items()})

    def _taken(self, **given: Any) -> Arriving:
        """What serves a connection that was taken."""
        self._told = False
        return Arriving(deadline=self._deadline, **given)

    def _met(self, loop: asyncio.AbstractEventLoop,
             context: dict[str, Any]) -> None:
        """What asyncio meets that no caller hears of, which it logs. It
        names a socket only where it can take no connection from one, as while
        the process has no file left, and meets that again at every try: it
        is told once, until a connection is taken."""
        if "socket" in context:
            if self._told:
                return
            self._told = True
        loop.default_exception_handler(context)

    async def _served(self, listening: socket.socket) -> None:
        asyncio.get_running_loop().set_exception_handler(self._met)
        async with AsyncExitStack() as running:
            for server in self._servers.values():
                await running.enter_async_context(server.session_manager.run())
            await self._server.serve(sockets=[listening])


def _shown(address: str) -> str:
    return f"[{address}]" if ":" in address else address
