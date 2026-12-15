"""The contract suite runs every test against every adapter the registry
names, each on a store opened fresh, with a new key, in the test's own
temporary folder."""

import pytest

from mindpalace.store import ADAPTERS, open_store


@pytest.fixture(params=ADAPTERS)
def adapter(request):
    return request.param


@pytest.fixture
def store(adapter, directory, key):
    opened = open_store(adapter, directory, key)
    yield opened
    opened.close()


@pytest.fixture
def reopened(adapter, directory, key, store):
    """A function that closes the store and opens it again, as a new
    process would."""
    opened = []

    def reopen():
        store.close()
        for earlier in opened:
            earlier.close()
        opened.append(open_store(adapter, directory, key))
        return opened[-1]

    yield reopen
    for earlier in opened:
        earlier.close()
