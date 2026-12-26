"""Hudson's own tests, a root of their own: run them as `pytest
tests/hudson`. The package is imported from the source beside these tests,
whatever copy is installed. No test calls a model or the network, and each
has a folder of its own, and a port of its own that the system gives it."""

import sys
from pathlib import Path

SOURCE = str(Path(__file__).resolve().parents[2] / "src")
if sys.path[:1] != [SOURCE]:
    sys.path.insert(0, SOURCE)

import shutil  # noqa: E402
import signal  # noqa: E402

import pytest  # noqa: E402

from hudson.core import definitions  # noqa: E402
from hudson.core.once import Once  # noqa: E402
from hudson.core.scratch_pad import ScratchPad  # noqa: E402
from hudson.inbound.changes import Changes  # noqa: E402
from hudson.inbound.http import Endpoint  # noqa: E402
from hudson.inbound.operations import agent_server  # noqa: E402
from hudson.inbound.panels import host_server  # noqa: E402
from hudson.outbound.sqlite import SqliteStore, begin  # noqa: E402
from support import (  # noqa: E402
    AGENT_KEY,
    HOST_KEY,
    PATIENCE,
    STORE_KEY,
    Clock,
    Lines,
    Service,
)


@pytest.fixture
def path(tmp_path):
    """Where a store lies, once it is begun and opened."""
    return tmp_path / "hudson.db"


@pytest.fixture
def clock():
    """The store's clock."""
    return Clock()


@pytest.fixture
def store(path, clock):
    """An empty store, opened."""
    begin(path)
    store = SqliteStore(path, lambda: STORE_KEY, clock)
    store.open()
    yield store
    store.close()


@pytest.fixture
def pad(store):
    return ScratchPad(Once(store.part("scratch-pad")))


@pytest.fixture
def log():
    """What the service's log is told, as (kind, facts), in log.lines."""
    return Lines()


@pytest.fixture
def changes():
    """What tells the host of a change, on whatever a test has served."""
    return Changes()


@pytest.fixture
def serve(log, changes):
    """Serves tools to the agent's key and to the host's, each time on a port
    of its own, and stops them all once the test has ended."""
    started = []

    def start(*tools, hosts=(), deadline=PATIENCE, unusable=lambda: None):
        endpoint = Endpoint({
            AGENT_KEY: agent_server(tools, "0.0.0", log, unusable),
            HOST_KEY: host_server(tools, "0.0.0", log, changes.listen)},
            "127.0.0.1", 0, deadline, hosts)
        endpoint.start()
        started.append(endpoint)
        return endpoint

    yield start
    changes.end()
    for endpoint in started:
        endpoint.stop()


@pytest.fixture
def folder_of_definitions(tmp_path, monkeypatch):
    """An empty folder in the place of the one whose definitions ship."""
    folder = tmp_path / "definitions"
    folder.mkdir()
    monkeypatch.setattr(definitions, "_FOLDER", folder)
    return folder


@pytest.fixture
def defined(folder_of_definitions):
    """Has a made-up collection ship, and gives its definition."""
    def defined(made):
        made.put_into(folder_of_definitions)
        return definitions.definition_of(made.data)
    return defined


@pytest.fixture
def source(tmp_path):
    """A copy of the package's source, for a test to put a file into."""
    copy = tmp_path / "source"
    shutil.copytree(Path(SOURCE) / "hudson", copy / "hudson",
                    ignore=shutil.ignore_patterns("__pycache__"))
    return copy


@pytest.fixture
def service(tmp_path):
    """The service as a process, on a folder that is not there yet."""
    service = Service(tmp_path / "hudson", SOURCE)
    yield service
    service.end(signal.SIGKILL)
