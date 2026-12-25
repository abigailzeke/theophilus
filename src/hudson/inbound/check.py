"""The client of the command check: one connection of the SDK's client, which
asks server/discover."""

import anyio
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from hudson.inbound.http import PATH

# The revision that the service and its clients speak.
REVISION = "2026-07-28"

# Seconds the service is given to answer.
PATIENCE = 5.0


def answers(address: str, port: int, key: str) -> bool:
    """Whether the service at address and port answers this key, in this
    revision."""
    try:
        return anyio.run(_revision, f"http://{address}:{port}{PATH}", key
                         ) == REVISION
    except Exception:  # Whatever it met, the service does not answer.
        return False


async def _revision(url: str, key: str) -> str:
    # The key goes to this address alone, and to no proxy of the
    # environment's.
    with anyio.fail_after(PATIENCE):
        async with httpx2.AsyncClient(
                headers={"Authorization": f"Bearer {key}"},
                timeout=PATIENCE, trust_env=False) as http, \
                Client(streamable_http_client(url, http_client=http)
                       ) as client:
            return client.protocol_version
