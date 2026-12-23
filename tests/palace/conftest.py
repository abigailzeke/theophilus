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
from palace.outbound.sqlite import SqliteDatabase  # noqa: E402
from support import MEMORY_KEY  # noqa: E402


@pytest.fixture
def database(tmp_path):
    """An empty memory, opened."""
    database = SqliteDatabase(tmp_path / "memory.db", lambda: MEMORY_KEY)
    database.open()
    yield database
    database.close()


@pytest.fixture
def memory(database):
    return Memory(database, lambda: 4)

