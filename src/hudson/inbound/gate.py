"""The gate, which every request comes to first: it knows the client by its
key, and hands the request to what that client's key opens.

A request has one `Authorization: Bearer`, with a key. Any other is answered
401, whatever its path and method, and its body is not read."""

import hmac
from collections.abc import Iterable, Mapping

from starlette.types import ASGIApp, Receive, Scope, Send


class Gate:
    """An ASGI app over the app that each key opens. It is asked for HTTP
    alone."""

    def __init__(self, apps: Mapping[str, ASGIApp]) -> None:
        self._apps = [(key.encode("ascii"), app) for key, app in apps.items()]

    async def __call__(self, scope: Scope, receive: Receive,
                       send: Send) -> None:
        app = self._opened(scope["headers"])
        if app is not None:
            await app(scope, receive, send)
            return
        await send({"type": "http.response.start", "status": 401,
                    "headers": [(b"www-authenticate", b"Bearer"),
                                (b"content-length", b"0")]})
        await send({"type": "http.response.body", "body": b""})

    def _opened(self, headers: Iterable[tuple[bytes, bytes]]
                ) -> ASGIApp | None:
        """What the one key of a request opens. It is held to every key there
        is, each in the time that any takes."""
        sent = [value for name, value in headers if name == b"authorization"]
        scheme, _, given = sent[0].partition(b" ") if len(sent) == 1 else \
            (b"", b"", b"")
        opened = [app for key, app in self._apps
                  if hmac.compare_digest(key, given)]
        return opened[0] if opened and scheme.lower() == b"bearer" else None
