"""Hudson's own tests, a root of their own: run them as `pytest
tests/hudson`. The package is imported from the source beside these tests,
whatever copy is installed. No test calls a model or the network, and each
has a folder of its own, and a port of its own that the system gives it."""

import sys
from pathlib import Path

SOURCE = str(Path(__file__).resolve().parents[2] / "src")
if sys.path[:1] != [SOURCE]:
    sys.path.insert(0, SOURCE)

import signal  # noqa: E402
from datetime import UTC, datetime  # noqa: E402

import pytest  # noqa: E402

from hudson.core.scratch_pad import ScratchPad  # noqa: E402
from hudson.inbound.http import Endpoint  # noqa: E402
from hudson.inbound.operations import agent_server  # noqa: E402
from hudson.outbound.sqlite import SqliteStore, begin  # noqa: E402
from support import AGENT_KEY, STORE_KEY, Clock, Lines, Service  # noqa: E402


@pytest.fixture
def path(tmp_path):
    """Where a store lies, once it is begun and opened."""
    return tmp_path / "hudson.db"


@pytest.fixture
def store(path):
    """An empty store, opened."""
    begin(path)
    store = SqliteStore(path, lambda: STORE_KEY)
    store.open()
    yield store
    store.close()


@pytest.fixture
def clock():
    """A clock that stands until a test moves it."""
    return Clock(datetime(2026, 3, 1, 12, tzinfo=UTC))


@pytest.fixture
def pad(store, clock):
    return ScratchPad(store.part("scratch-pad"), clock)


@pytest.fixture
def log():
    """What the service's log is told, as (kind, facts), in log.lines."""
    return Lines()


@pytest.fixture
def serve(log):
    """Serves tools to the agent's key, each time on a port of its own, and
    stops them all once the test has ended."""
    started = []

    def start(*tools, hosts=()):
        endpoint = Endpoint({AGENT_KEY: agent_server(tools, "0.0.0", log)},
                            "127.0.0.1", 0, hosts)
        endpoint.start()
        started.append(endpoint)
        return endpoint

    yield start
    for endpoint in started:
        endpoint.stop()


@pytest.fixture
def service(tmp_path):
    """The service as a process, on a folder that is not there yet."""
    service = Service(tmp_path / "hudson", SOURCE)
    yield service
    service.end(signal.SIGKILL)
