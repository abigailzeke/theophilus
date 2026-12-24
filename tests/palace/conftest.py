"""The memory service's own tests, a root of their own: run them as
`pytest tests/palace`. The package is imported from the source beside these
tests, whatever copy is installed. No test calls a model or the network, and
each has a folder of its own."""

import sys
from pathlib import Path

SOURCE = str(Path(__file__).resolve().parents[2] / "src")
if sys.path[:1] != [SOURCE]:
    sys.path.insert(0, SOURCE)

import pytest  # noqa: E402

from palace.core.memory import Memory  # noqa: E402
from palace.inbound.mcp_server import McpServer  # noqa: E402
from palace.outbound.sqlite import SqliteDatabase  # noqa: E402
from support import (  # noqa: E402
    AGENT_KEY,
    HOST_KEY,
    MEMORY_KEY,
    Client,
    Lines,
)


@pytest.fixture
def database(tmp_path):
    """An empty memory, opened."""
    database = SqliteDatabase(tmp_path / "memory.db", lambda: MEMORY_KEY)
    database.open()
    yield database
    database.close()


@pytest.fixture
def log():
    """What the service's log is told, as (kind, facts), in log.lines."""
    return Lines()


@pytest.fixture
def memory(database, log):
    return Memory(database, lambda: 4, log)


@pytest.fixture
def serve():
    """Starts servers over a memory, each on a port of its own, and stops
    them once the test has ended."""
    started = []

    def start(memory, **options):
        server = McpServer(memory, host_key=HOST_KEY, agent_key=AGENT_KEY,
                           address="127.0.0.1", port=0, release="0.0.0",
                           **options)
        server.start()
        started.append(server)
        return server

    yield start
    for server in started:
        server.stop()


@pytest.fixture
def server(memory, serve):
    # The rate has tests of its own, and no other test may meet it.
    return serve(memory, linger=0.5, rate=10_000)


@pytest.fixture
def host(server):
    return Client(server.port, HOST_KEY)


@pytest.fixture
def agent(server):
    return Client(server.port, AGENT_KEY)
