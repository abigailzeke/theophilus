"""The client of the command check: one call of server/discover."""

import http.client
import json

from palace.core.json_text import written
from palace.inbound import mcp_messages as mcp
from palace.inbound.mcp_server import PATH
from palace.names import CODE

# Seconds the service is given to answer, as many as Claude Code gives it.
PATIENCE = 5.0


def answers(address: str, port: int, key: str,
            patience: float = PATIENCE) -> bool:
    """Whether the service at address and port answers server/discover with
    this key. It is called by a loopback name, which every service answers
    to, wherever it listens."""
    connection = http.client.HTTPConnection(address, port, timeout=patience)
    body = written({
        "jsonrpc": "2.0", "id": 1, "method": mcp.DISCOVER,
        "params": {"_meta": {mcp.META_VERSION: mcp.REVISION,
                             mcp.META_CAPABILITIES: {}}}}).encode("utf-8")
    try:
        connection.request("POST", PATH, body, {
            "Host": f"127.0.0.1:{port}", "Authorization": f"Bearer {key}",
            "Content-Type": "application/json", "User-Agent": f"{CODE}-check",
            mcp.VERSION_HEADER: mcp.REVISION,
            mcp.METHOD_HEADER: mcp.DISCOVER})
        answer = connection.getresponse()
        held = json.loads(answer.read())
        return answer.status == 200 and \
            mcp.REVISION in held["result"]["supportedVersions"]
    except (OSError, http.client.HTTPException, ValueError, KeyError,
            TypeError):
        return False
    finally:
        connection.close()
