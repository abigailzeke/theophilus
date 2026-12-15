"""X-Content-Type-Options: nosniff on every reply of the API server, once,
from the one place every reply's headers end: a JSON answer and a JSON
refusal, a refusal made before any route, the standard library's own, a
stream, a reply of the log's routes, the App's files, and the photo's,
whose own headers already said it."""

import socket

import pytest

from fakes import FakeLog
from test_agent_photo import photo
from test_api_server import REPLY, World
from theophilus.agent_photo import AgentPhoto


@pytest.fixture
def world(tmp_path):
    app = tmp_path / "app"
    (app / "assets").mkdir(parents=True)
    (app / "index.html").write_text("<!doctype html><title>App</title>")
    (app / "assets" / "index-1a2b.js").write_text("console.log(1)")
    (tmp_path / "photo").mkdir()
    made = World(replies=[REPLY], app_files=app, log=FakeLog(),
                 agent_photo=AgentPhoto(tmp_path / "photo"))
    yield made
    made.server.stop()


def head(server, lines, body=b""):
    """Sends a request as lines, with a Host of the server's own unless
    one is given, and gives its status and its headers, each as given."""
    if not any(line.lower().startswith("host:") for line in lines[1:]):
        lines = [lines[0], f"Host: 127.0.0.1:{server.address[1]}",
                 *lines[1:]]
    with socket.create_connection(server.address, timeout=10) as connection:
        connection.sendall("\r\n".join(lines).encode() + b"\r\n\r\n" + body)
        received = b""
        while piece := connection.recv(65536):
            received += piece
    top, _, _ = received.partition(b"\r\n\r\n")
    first, *fields = top.decode("latin-1").split("\r\n")
    return int(first.split()[1]), [tuple(field.split(": ", 1))
                                   for field in fields]


def sniffing(fields):
    return [value for name, value in fields
            if name.lower() == "x-content-type-options"]


REPLIES = {
    "a JSON answer": (["GET /api/names HTTP/1.0"], b"", 200),
    "a JSON refusal": (["PUT /api/names HTTP/1.0",
                        "Content-Type: application/json",
                        "Content-Length: 2"], b"{}", 400),
    "no such route": (["GET /api/nothing HTTP/1.0"], b"", 404),
    "a method a route does not take": (["PATCH /api/names HTTP/1.0"], b"",
                                       405),
    "a host refused": (["GET /api/names HTTP/1.0",
                        "Host: pages.example"], b"", 421),
    "an origin refused": (["DELETE /api/agent-photo HTTP/1.0",
                           "Origin: https://pages.example"], b"", 403),
    "the standard library's own": (["FOO /api/names HTTP/1.0"], b"", 501),
    "a stream": (["POST /api/messages HTTP/1.0",
                  "Content-Type: application/json", "Content-Length: 27"],
                 b'{"id": "m-1", "text": "Hi"}', 200),
    "the log's": (["GET /api/log HTTP/1.0"], b"", 200),
    "the App's page": (["GET / HTTP/1.0"], b"", 200),
    "an App's file": (["GET /assets/index-1a2b.js HTTP/1.0"], b"", 200),
    "no photo": (["GET /api/agent-photo HTTP/1.0"], b"", 404),
}


@pytest.mark.parametrize("reply", sorted(REPLIES))
def test_every_reply_says_nosniff_once(world, reply):
    lines, body, status = REPLIES[reply]
    got, fields = head(world.server, lines, body)
    assert got == status
    assert sniffing(fields) == ["nosniff"]


def test_the_photo_and_its_304_say_it_once_too(world):
    data = photo("small.jpg")
    status, _ = head(world.server, ["PUT /api/agent-photo HTTP/1.0",
                                    f"Content-Length: {len(data)}"], data)
    assert status == 200
    status, fields = head(world.server, ["GET /api/agent-photo HTTP/1.0"])
    assert (status, sniffing(fields)) == (200, ["nosniff"])
    tag = dict(fields)["ETag"]
    status, fields = head(world.server, ["GET /api/agent-photo HTTP/1.0",
                                         f"If-None-Match: {tag}"])
    assert (status, sniffing(fields)) == (304, ["nosniff"])
