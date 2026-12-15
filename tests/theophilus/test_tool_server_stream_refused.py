"""The stream the provider's client asks the Tool server for at the start of
every run: a GET of the endpoint, which the server refuses with 405, as a
server of MCP's Streamable HTTP transport that offers no stream does. A
refusal the protocol expects is recorded below a warning; every other
refusal stays a warning."""

import socket

import pytest

from log_support import fake_log  # noqa: F401
from test_tool_server import host
from test_tool_server_log import requests, served  # noqa: F401


def sent(server, lines, body=b""):
    lines = [f"Host: {host(server.tools)}" if line == "HOST" else line
             for line in lines]
    with socket.create_connection(server.tools.address,
                                  timeout=10) as connection:
        connection.sendall("\r\n".join(lines).encode() + b"\r\n\r\n" + body)
        received = b""
        while chunk := connection.recv(65536):
            received += chunk
    return int(received.split()[1])


def test_the_stream_asked_for_is_refused_and_recorded_as_debug(served,
                                                               fake_log):
    assert sent(served, ["GET /mcp HTTP/1.0", "HOST",
                         "Accept: text/event-stream"]) == 405
    [entry] = requests(fake_log, 1)
    assert entry.fields["method"] == "GET"
    assert entry.fields["status"] == 405
    assert entry.level == "debug"
    assert entry.outcome == "refused"


@pytest.mark.parametrize("lines, status", [
    (["HEAD /mcp HTTP/1.0", "HOST"], 405),
    (["PUT /mcp HTTP/1.0", "HOST"], 405),
    (["DELETE /mcp HTTP/1.0", "HOST"], 405),
    (["GET /other HTTP/1.0", "HOST"], 404),
    (["GET /mcp HTTP/1.0", "Host: evil.example"], 421),
    (["GET /mcp HTTP/1.0", "HOST", "Origin: http://evil.example"], 403),
], ids=["head", "put", "delete", "another path", "host", "origin"])
def test_every_other_refusal_stays_a_warning(served, fake_log, lines,
                                             status):
    assert sent(served, lines) == status
    [entry] = requests(fake_log, 1)
    assert entry.fields["status"] == status
    assert entry.level == "warning"
