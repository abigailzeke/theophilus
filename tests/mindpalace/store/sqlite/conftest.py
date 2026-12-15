"""The SQLite adapter's own tests open it directly."""

import pytest

from mindpalace.store.sqlite import SqliteStore


@pytest.fixture
def store(directory, key):
    opened = SqliteStore(directory, key)
    yield opened
    opened.close()
