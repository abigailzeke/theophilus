"""Carried. Opening and closing: what the first opening makes, the
directory's mode, a with block, and an empty database file built."""

import stat

import pytest
from shared_support import at, files

from mindpalace import ClosedError, MindPalace

# The version this Mind Palace builds.
LATEST = 4


def test_the_working_directory_must_exist(tmp_path, key):
    directory = tmp_path / "missing" / ".mindpalace"
    with pytest.raises(FileNotFoundError):
        MindPalace(directory, key)
    assert not (tmp_path / "missing").exists()


def test_an_existing_directory_keeps_its_mode(directory, key):
    directory.mkdir(mode=0o750)
    directory.chmod(0o750)
    with MindPalace(directory, key):
        pass
    assert stat.S_IMODE(directory.stat().st_mode) == 0o750


def test_a_with_block_closes_the_palace(directory, key):
    with MindPalace(directory, key) as palace:
        pass
    with pytest.raises(ClosedError):
        palace.record_message("s-1", at(2026, 12, 4), "user", "Too late.")
    assert set(files(directory)) == {"palace.db"}


def test_an_empty_database_file_is_built(directory, key):
    directory.mkdir()
    (directory / "palace.db").touch()
    with MindPalace(directory, key) as palace:
        assert palace.schema_version == LATEST
