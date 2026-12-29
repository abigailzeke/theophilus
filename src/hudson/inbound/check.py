"""The client of the command check: one connection of the SDK's client, which
asks server/discover."""

import anyio
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from hudson.inbound.http import PATH
from hudson.inbound.operations import STORE

# The revision that the service and its clients speak.
REVISION = "2026-07-28"

# Seconds the service is given to answer.
PATIENCE = 5.0


class NoAnswer(Exception):
    """The service does not answer the key, in this revision."""


def found(address: str, port: int, key: str) -> str | None:
    """Why the service at address and port cannot use its store, by the one
    word that it says of it, or None where it can. Raises NoAnswer, whatever
    it met in the place of an answer."""
    try:
        return anyio.run(_told, f"http://{address}:{port}{PATH}", key)
    except Exception as error:
        raise NoAnswer from error


async def _told(url: str, key: str) -> str | None:
    # The key goes to this address alone, and to no proxy of the
    # environment's.
    with anyio.fail_after(PATIENCE):
        async with httpx2.AsyncClient(
                headers={"Authorization": f"Bearer {key}"},
                timeout=PATIENCE, trust_env=False) as http, \
                Client(streamable_http_client(url, http_client=http)
                       ) as client:
            if client.protocol_version != REVISION:
                raise NoAnswer
            word = (client.session.discover_result.meta or {}).get(STORE)
            return None if word is None else str(word)
