"""The one writer of Theophilus's own small files (theophilus.whole_file):
a file is put in its place whole or not at all; the reader of one, which
reads a regular file and nothing in its place; and the five that write
through it, the settings, the agent's photo, the dashboard's choices, the
work queue and the account's latest usage, each keep what it keeps."""

import os
import stat
from datetime import datetime, timezone
from pathlib import Path

import pytest

from test_agent_photo import photo
from theophilus import (
    agent_photo,
    dashboard_file,
    user_settings,
    work_queue,
)
from theophilus.adapters.outbound import usage_file
from theophilus.adapters.outbound.usage_file import UsageFile
from theophilus.agent_photo import AgentPhoto
from theophilus.dashboard_file import DashboardFile
from theophilus.ports.memory import Parties
from theophilus.ports.provider import Usage
from theophilus.user_settings import UserSettings
from theophilus.whole_file import (
    NOT_A_FILE,
    TOO_LARGE,
    NotFlushed,
    NotRead,
    read_whole,
    write_whole,
)
from theophilus.work_queue import Asked, WorkQueue

SOURCE = Path(user_settings.__file__).parent


@pytest.fixture
def path(tmp_path):
    return tmp_path / "kept.json"


def folders_fail(monkeypatch):
    """No folder can be flushed from now on; a file can."""
    flushed = os.fsync

    def failing(descriptor):
        if stat.S_ISDIR(os.fstat(descriptor).st_mode):
            raise OSError(5, "Input/output error")
        flushed(descriptor)
    monkeypatch.setattr(os, "fsync", failing)


def test_the_bytes_are_put_in_place_of_what_was_there(path):
    write_whole(path, b"first")
    write_whole(path, b"\x00second\xff")
    assert path.read_bytes() == b"\x00second\xff"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert os.listdir(path.parent) == [path.name]


def test_a_file_others_could_read_is_its_owners_alone_once_written(path):
    path.write_bytes(b"first")
    path.chmod(0o644)
    write_whole(path, b"second")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_the_new_file_has_a_name_of_its_own_each_time(path, monkeypatch):
    names = []
    replace = os.replace
    monkeypatch.setattr(os, "replace", lambda new, old: names.append(
        os.path.basename(new)) or replace(new, old))
    for _ in range(8):
        write_whole(path, b"x")
    assert len(set(names)) == 8
    assert all(name.startswith(".kept.json.") and name.endswith(".new")
               for name in names)


@pytest.mark.parametrize("failing", ["fsync", "replace", "fchmod"])
def test_a_write_that_fails_leaves_what_was_there_and_nothing_beside_it(
        path, monkeypatch, failing):
    write_whole(path, b"first")

    def full(*given):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, failing, full)
    with pytest.raises(OSError) as raised:
        write_whole(path, b"second")
    assert not isinstance(raised.value, NotFlushed)
    assert path.read_bytes() == b"first"
    assert os.listdir(path.parent) == [path.name]


def test_a_folder_not_flushed_is_said_apart_with_the_file_in_its_place(
        path, monkeypatch):
    write_whole(path, b"first")
    folders_fail(monkeypatch)
    with pytest.raises(NotFlushed) as raised:
        write_whole(path, b"second")
    assert raised.value.errno == 5
    assert path.read_bytes() == b"second"
    assert os.listdir(path.parent) == [path.name]


def test_a_link_at_the_path_is_replaced_and_not_followed(path, tmp_path):
    (tmp_path / "elsewhere").write_bytes(b"left as it is")
    path.symlink_to(tmp_path / "elsewhere")
    write_whole(path, b"mine")
    assert not path.is_symlink() and path.read_bytes() == b"mine"
    assert (tmp_path / "elsewhere").read_bytes() == b"left as it is"


def test_only_what_a_write_of_the_same_path_left_is_removed(path, tmp_path):
    for name in (".kept.json.k2j3.new", ".kept.json.new"):
        (tmp_path / name).write_bytes(b"half")
    others = {".kept.jsonx.k2j3.new", ".other.json.k2j3.new", "kept.json.new",
              ".kept.json.old"}
    for name in others:
        (tmp_path / name).write_bytes(b"another's")
    (tmp_path / ".kept.json.folder.new").mkdir()
    write_whole(path, b"mine")
    assert set(os.listdir(tmp_path)) == {*others, path.name,
                                         ".kept.json.folder.new"}


# Reading one back.


def not_read(path, limit=8):
    """The word a thing at path is not read by."""
    with pytest.raises(NotRead) as raised:
        read_whole(path, limit)
    assert str(raised.value) == raised.value.reason
    return raised.value.reason


def test_a_file_is_read_whole_up_to_its_limit(path):
    for data in (b"", b"\x00seven\xff", b"8 bytes."):
        write_whole(path, data)
        assert read_whole(path, 8) == data
    write_whole(path, b"9 bytes..")
    assert not_read(path) == TOO_LARGE


def test_a_missing_file_is_told_apart_from_one_that_is_not_read(path):
    with pytest.raises(FileNotFoundError):
        read_whole(path, 8)


def test_a_link_a_folder_and_a_fifo_are_not_read_and_hold_nobody(
        path, tmp_path):
    (tmp_path / "elsewhere").write_bytes(b"left")
    for make in (lambda: path.symlink_to(tmp_path / "elsewhere"), path.mkdir,
                 lambda: os.mkfifo(path)):
        make()
        assert not_read(path) == NOT_A_FILE
        path.rmdir() if path.is_dir() else path.unlink()


# The five that write through it.


def settings_saved(folder):
    UserSettings(folder).save_names(Parties("Lark", "Ana Lima"))


def photo_saved(folder):
    AgentPhoto(folder).save(photo("small.jpg"))


def choice_made(folder):
    DashboardFile(folder).show("memory", False)


def item_added(folder):
    WorkQueue(folder).add(Asked("answer", "Which night?"),
                          datetime(2026, 12, 12, tzinfo=timezone.utc))


def usage_kept(folder):
    UsageFile(folder).save(Usage(
        604800, 0.37, datetime(2026, 12, 21, 1, tzinfo=timezone.utc)))


EACH = [(settings_saved, user_settings.FILE_NAME),
        (photo_saved, agent_photo.FILE_NAME),
        (choice_made, dashboard_file.FILE_NAME),
        (item_added, work_queue.FILE_NAME),
        (usage_kept, usage_file.FILE_NAME)]
IDS = ["settings", "photo", "dashboard", "queue", "usage"]


@pytest.mark.parametrize("write, name", EACH, ids=IDS)
def test_each_removes_what_a_write_of_its_own_cut_off_left(tmp_path, write,
                                                           name):
    (tmp_path / f".{name}.k2j3h4.new").write_bytes(b"half")
    write(tmp_path)
    assert os.listdir(tmp_path) == [name]


@pytest.mark.parametrize("write, name", EACH[:2], ids=IDS[:2])
def test_the_settings_and_the_photo_say_that_a_folder_was_not_flushed(
        tmp_path, monkeypatch, write, name):
    folders_fail(monkeypatch)
    with pytest.raises(OSError, match="Input/output error"):
        write(tmp_path)
    assert os.listdir(tmp_path) == [name]


@pytest.mark.parametrize("module", ["user_settings", "agent_photo",
                                    "dashboard_file", "work_queue",
                                    "adapters/outbound/usage_file"])
def test_none_of_the_five_writes_a_file_by_itself(module):
    source = (SOURCE / f"{module}.py").read_text(encoding="utf-8")
    assert "write_whole(self.path, " in source
    for own in ("os.replace", "mkstemp", "os.fsync", "O_CREAT"):
        assert own not in source, own
