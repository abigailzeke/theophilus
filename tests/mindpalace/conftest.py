"""A palace of its own for every test, in a temporary folder."""

import pytest

from mindpalace import MindPalace, generate_key


@pytest.fixture
def key():
    return generate_key()


@pytest.fixture
def directory(tmp_path):
    """The .mindpalace directory of a working directory that exists."""
    work = tmp_path / "work"
    work.mkdir()
    return work / ".mindpalace"


@pytest.fixture
def palace(directory, key):
    with MindPalace(directory, key) as palace:
        yield palace
