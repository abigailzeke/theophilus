"""The fixtures of the Mac install's tests. What the tests share, the
Recorder among it, is in mac_support.py, a module with a name of its own."""

from pathlib import Path

import pytest

from mac_support import Recorder, build_wheel, copy_repository, make_home


@pytest.fixture
def home(tmp_path) -> Path:
    return make_home(tmp_path)


@pytest.fixture
def repo(tmp_path) -> Path:
    return copy_repository(tmp_path, built=True)


@pytest.fixture(scope="session")
def built_wheel(tmp_path_factory) -> Path | None:
    """Theophilus's wheel, built once for the session."""
    return build_wheel(tmp_path_factory.mktemp("wheel"))


@pytest.fixture
def recorder(home, built_wheel):
    """Makes a Recorder for the home folder, with the wheel built once."""
    def make(**given):
        given.setdefault("wheel", built_wheel)
        return Recorder(home, **given)
    return make
