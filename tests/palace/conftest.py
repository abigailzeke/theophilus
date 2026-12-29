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

from palace.core.choices import Choices  # noqa: E402
from palace.core.consolidation import (  # noqa: E402
    Consolidation,
    functions,
)
from palace.core.log_entries import LogEntries  # noqa: E402
from palace.core.memory import Memory  # noqa: E402
from palace.inbound.mcp_server import McpServer  # noqa: E402
from palace.inbound.tools import Core  # noqa: E402
from palace.outbound.claude_code import ClaudeCode  # noqa: E402
from palace.outbound.sqlite import SqliteDatabase  # noqa: E402
from palace.service_log import ServiceLog  # noqa: E402
from palace.settings import SettingsReader  # noqa: E402
from runs import Runs  # noqa: E402
from support import (  # noqa: E402
    AGENT_KEY,
    HOST_KEY,
    MEMORY_KEY,
    PROFILE_TOKENS,
    Client,
    Lines,
)


def _raise(error):
    raise error


def alone(memory):
    """A core whose memory is all of it, for a server that is asked for
    nothing else."""
    return Core(memory, None, None, None)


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
def settings_file(tmp_path):
    """Where the settings that a server gives lie. No file is there yet."""
    return tmp_path / "settings.json"


@pytest.fixture
def providers(tmp_path):
    """The providers that a server gives, by their names. No program is where
    theirs should be, so that no test calls a model."""
    return {"claude_code": ClaudeCode(str(tmp_path / "no-program"), None, {},
                                      tmp_path / "calls")}


@pytest.fixture
def service_log(tmp_path):
    """The service's own log, in its file, which a server reads."""
    return ServiceLog(tmp_path / "log.jsonl")


@pytest.fixture
def serve(settings_file, providers, log, service_log):
    """Starts servers over a memory, each on a port of its own, and stops
    them once the test has ended. choices takes the place of those over the
    settings' file, and consolidation of one that is never started."""
    started = []

    def start(memory, choices=None, consolidation=None, **options):
        choices = choices or Choices(SettingsReader(settings_file, {}),
                                     providers, log, memory)
        consolidation = consolidation or Consolidation(
            memory._database, choices, functions(1880, PROFILE_TOKENS), log,
            "0.0.0", _raise)
        core = Core(memory, choices, LogEntries(service_log), consolidation)
        server = McpServer(core, host_key=HOST_KEY, agent_key=AGENT_KEY,
                           address="127.0.0.1", port=0, release="0.0.0",
                           **options)
        server.start()
        started.append(server)
        return server

    yield start
    for server in started:
        server.stop()


@pytest.fixture
def runs(database, settings_file):
    """Makes a consolidation over the memory, each time the one after another
    where a test says so, and stops them all once the test has ended."""
    made = []

    def make(model=None, **options):
        made.append(Runs(database, settings_file, model, **options))
        return made[-1]

    yield make
    for each in made:
        each.stop()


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
