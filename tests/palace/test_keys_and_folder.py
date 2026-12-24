"""The folder and its lock, the key files, and a file written whole."""

import os
import re
import stat

import pytest

from palace import whole_file
from palace.folder import Folder, FolderRefused
from palace.keys import KeyRefused, client_key, memory_key, read_key
from palace.whole_file import write_whole


def _mode(path):
    return stat.S_IMODE(path.stat().st_mode)


@pytest.fixture
def key_file(tmp_path):
    path = tmp_path / "some.key"
    path.write_text("ab" * 32)
    path.chmod(0o600)
    return path


# The folder.

def test_the_folder_is_made_for_its_owner_alone(tmp_path):
    folder = Folder(tmp_path / "palace")
    old = os.umask(0)
    try:
        folder.make()
        folder.make()
    finally:
        os.umask(old)
    assert {_mode(path) for path in (
        folder.path, folder.path / "keys", folder.path / "clients")} == \
        {0o700}


@pytest.mark.parametrize("mode", [0o750, 0o705, 0o710, 0o777])
def test_a_folder_that_others_can_reach_is_refused_and_left(tmp_path, mode):
    folder = Folder(tmp_path / "palace")
    folder.path.mkdir()
    folder.path.chmod(mode)
    with pytest.raises(FolderRefused, match="chmod 700"):
        folder.make()
    assert _mode(folder.path) == mode
    assert list(folder.path.iterdir()) == []


def test_a_folder_in_no_folder_is_refused(tmp_path):
    with pytest.raises(FolderRefused):
        Folder(tmp_path / "none" / "palace").make()
    (tmp_path / "file").touch()
    with pytest.raises(FolderRefused):
        Folder(tmp_path / "file").make()


def test_the_lock_is_held_once_until_it_is_let_go(tmp_path):
    tmp_path.chmod(0o700)
    held = Folder(tmp_path).lock()
    assert held is not None
    assert Folder(tmp_path).lock() is None
    os.close(held)
    again = Folder(tmp_path).lock()
    assert again is not None
    os.close(again)


# The keys.

def test_a_client_is_given_a_key_once(tmp_path):
    path = tmp_path / "host.key"
    key = client_key(path)
    assert re.fullmatch("[0-9a-f]{64}", key)
    assert path.read_text() == key and _mode(path) == 0o600
    assert client_key(path) == key
    assert client_key(tmp_path / "agent.key") != key
    assert sorted(each.name for each in tmp_path.iterdir()) == \
        ["agent.key", "host.key"]


def test_the_memorys_key_is_made_only_where_there_is_no_memory(tmp_path):
    path, memory = tmp_path / "memory.key", tmp_path / "memory.db"
    key = memory_key(path, memory)
    memory.touch()
    assert memory_key(path, memory) == key
    path.unlink()
    with pytest.raises(KeyRefused, match="missing") as refused:
        memory_key(path, memory)
    assert refused.value.why == "missing"
    assert not path.exists()


def test_a_key_may_end_in_one_line_feed(key_file):
    key_file.write_text("AB" * 32 + "\n")
    assert read_key(key_file) == "AB" * 32


@pytest.mark.parametrize("held", [
    "", "ab" * 31, "ab" * 32 + "a", "ab" * 32 + "\n\n", "zz" * 32,
    " " + "ab" * 32, "ab" * 32 + " "])
def test_a_file_that_holds_no_key_is_refused_and_not_quoted(key_file, held):
    key_file.write_text(held)
    with pytest.raises(KeyRefused, match="does not hold a key") as refused:
        client_key(key_file)
    assert refused.value.why == "not_a_key"
    assert "abab" not in str(refused.value)
    assert key_file.read_text() == held


@pytest.mark.parametrize("mode", [0o640, 0o604, 0o620, 0o644])
def test_a_key_file_that_others_can_reach_is_refused(key_file, mode):
    key_file.chmod(mode)
    with pytest.raises(KeyRefused, match="accounts other than its owner"
                       ) as refused:
        client_key(key_file)
    assert refused.value.why == "open_to_others"


def test_what_is_no_regular_file_is_refused_without_waiting(tmp_path):
    os.mkfifo(tmp_path / "pipe.key", 0o600)
    (tmp_path / "folder.key").mkdir(mode=0o700)
    for name in ("pipe.key", "folder.key"):
        with pytest.raises(KeyRefused, match="not a regular file"
                           ) as refused:
            client_key(tmp_path / name)
        assert refused.value.why == "not_a_file"
    (tmp_path / "link.key").symlink_to(tmp_path / "nothing")
    with pytest.raises(KeyRefused, match="missing"):
        client_key(tmp_path / "link.key")


# A file written whole.

def test_a_write_that_fails_leaves_what_was_there(tmp_path, monkeypatch):
    path = tmp_path / "file"
    write_whole(path, b"old")
    assert _mode(path) == 0o600

    def full(descriptor):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(whole_file.os, "fsync", full)
    with pytest.raises(OSError):
        write_whole(path, b"new")
    assert path.read_bytes() == b"old"
    assert [each.name for each in tmp_path.iterdir()] == ["file"]


def test_what_a_write_that_was_cut_off_left_is_written_over(tmp_path):
    left = tmp_path / ".file.new"
    left.write_bytes(b"half of something longer")
    left.chmod(0o644)
    write_whole(tmp_path / "file", b"new")
    assert (tmp_path / "file").read_bytes() == b"new"
    assert _mode(tmp_path / "file") == 0o600
    assert not left.exists()
