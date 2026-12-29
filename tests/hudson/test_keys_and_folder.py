"""The key files, the folder, and a small file written whole."""

import errno
import os
import re
import stat

import pytest

from hudson import keys, whole_file
from hudson.folder import Folder, FolderRefused
from hudson.keys import KeyRefused, made_key, read_key
from hudson.whole_file import write_whole
from support import AGENT_KEY


def mode(path):
    return stat.S_IMODE(path.stat().st_mode)


def why(do, *given):
    with pytest.raises(KeyRefused) as told:
        do(*given)
    assert str(given[0]) in str(told.value)
    return told.value.why


def test_a_key_is_32_random_bytes_that_its_owner_alone_reads(tmp_path):
    made = {made_key(tmp_path / f"{n}.key") for n in range(20)}
    assert len(made) == 20
    assert all(re.fullmatch("[0-9a-f]{64}", key) for key in made)
    path = tmp_path / "0.key"
    assert mode(path) == 0o600
    assert path.read_text() == made_key(path) == read_key(path)
    assert len(list(tmp_path.iterdir())) == 20


def test_a_key_that_is_not_there_is_not_read(tmp_path):
    assert why(read_key, tmp_path / "a.key") == keys.MISSING
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("held, given_mode, word", [
    (b"", 0o600, keys.NOT_A_KEY),
    (AGENT_KEY.encode()[:-1], 0o600, keys.NOT_A_KEY),
    (AGENT_KEY.encode() + b"0", 0o600, keys.NOT_A_KEY),
    (AGENT_KEY.encode() + b"\n\n", 0o600, keys.NOT_A_KEY),
    (b"g" * 64, 0o600, keys.NOT_A_KEY),
    (AGENT_KEY.encode(), 0o640, keys.OPEN_TO_OTHERS),
    (AGENT_KEY.encode(), 0o604, keys.OPEN_TO_OTHERS),
    (AGENT_KEY.encode(), 0o200, keys.UNREADABLE)])
def test_a_key_file_that_is_refused_is_left_as_it_is(tmp_path, held,
                                                     given_mode, word):
    path = tmp_path / "a.key"
    path.write_bytes(held)
    path.chmod(given_mode)
    assert why(made_key, path) == word
    assert why(read_key, path) == word
    assert mode(path) == given_mode
    path.chmod(0o600)
    assert path.read_bytes() == held


def test_what_is_no_file_is_no_key(tmp_path):
    folder, pipe, link = (tmp_path / name for name in ("a", "b", "c"))
    folder.mkdir()
    os.mkfifo(pipe, 0o600)
    link.symlink_to(tmp_path / "nowhere")
    assert why(made_key, folder) == keys.NOT_A_FILE
    assert why(made_key, pipe) == keys.NOT_A_FILE
    assert why(made_key, link) == keys.MISSING
    assert link.is_symlink()


def test_one_line_feed_after_a_key_is_let_be(tmp_path):
    path = tmp_path / "a.key"
    path.write_text(f"{AGENT_KEY}\n")
    path.chmod(0o600)
    assert read_key(path) == AGENT_KEY


@pytest.mark.parametrize("error", [errno.EMFILE, errno.EIO])
def test_what_the_system_fails_in_is_not_the_key_files_fault(
        tmp_path, monkeypatch, error):
    path = tmp_path / "a.key"
    made_key(path)

    def failing(*_):
        raise OSError(error, os.strerror(error), str(path))
    monkeypatch.setattr(keys.os, "open", failing)
    with pytest.raises(OSError) as told:
        read_key(path)
    assert told.value.errno == error


def test_a_key_that_cannot_be_made_is_refused(tmp_path):
    path = tmp_path / "nowhere" / "a.key"
    assert why(made_key, path) == keys.NOT_MADE


def test_whether_a_key_is_there_is_not_known_where_its_folder_is_refused(
        tmp_path):
    """Which is not to be taken for a no, and a key made there."""
    path = tmp_path / "keys" / "a.key"
    path.parent.mkdir()
    assert not keys.there(path)
    key = made_key(path)
    assert keys.there(path)
    path.parent.chmod(0)
    for do in keys.there, made_key, read_key:
        assert why(do, path) == keys.UNREADABLE
    path.parent.chmod(0o700)
    assert read_key(path) == key


# The folder.

def test_the_folder_is_made_for_its_owner_alone(tmp_path):
    was = os.umask(0)
    try:
        folder = Folder(tmp_path / "hudson")
        folder.make()
        folder.make()
    finally:
        os.umask(was)
    assert {each.relative_to(tmp_path).as_posix(): mode(each)
            for each in tmp_path.rglob("*")} == {
        "hudson": 0o700, "hudson/keys": 0o700, "hudson/clients": 0o700}


@pytest.mark.parametrize("open_to", [0o750, 0o705, 0o701, 0o777])
def test_a_folder_that_others_can_reach_is_refused(tmp_path, open_to):
    path = tmp_path / "hudson"
    path.mkdir()
    path.chmod(open_to)
    for do in (Folder(path).make, Folder(path).look):
        with pytest.raises(FolderRefused, match="chmod 700"):
            do()
    assert mode(path) == open_to and list(path.iterdir()) == []


def test_a_folder_is_not_made_in_one_that_is_not_there(tmp_path):
    folder = Folder(tmp_path / "a" / "hudson")
    with pytest.raises(FolderRefused, match="No such file"):
        folder.make()
    with pytest.raises(FolderRefused, match="No such file"):
        folder.look()
    assert list(tmp_path.iterdir()) == []


def test_the_lock_is_one_holders_until_it_is_closed(tmp_path):
    folder = Folder(tmp_path)
    held = folder.lock()
    with pytest.raises(FolderRefused, match="running on this folder already"):
        folder.lock()
    os.close(held)
    os.close(folder.lock())


# A small file written whole.

def test_a_file_is_replaced_whole_or_not_at_all(tmp_path, monkeypatch):
    path = tmp_path / "a"
    write_whole(path, b"one")
    path.chmod(0o644)
    write_whole(path, b"two")
    assert path.read_bytes() == b"two" and mode(path) == 0o600

    def full(_):
        raise OSError(errno.ENOSPC, "full")
    monkeypatch.setattr(whole_file.os, "fsync", full)
    with pytest.raises(OSError):
        write_whole(path, b"three")
    assert path.read_bytes() == b"two"
    assert list(tmp_path.iterdir()) == [path]
