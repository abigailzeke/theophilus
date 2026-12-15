"""What every test of the store starts from: a new key, and a directory
for the database that does not exist yet, inside the test's own temporary
folder."""

import pytest

from mindpalace.keys import generate_key


@pytest.fixture
def key():
    return generate_key()


@pytest.fixture
def directory(tmp_path):
    return tmp_path / ".mindpalace"
