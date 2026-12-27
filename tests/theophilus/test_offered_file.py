"""The file of the panels that the modules last offered
(theophilus.offered_file), kept beside the dashboard's own: read back by
another start, written only where it is another, and each thing in its place
that counts as none, with why."""

import json
import os
import stat

import pytest

from theophilus.offered_file import (
    CANNOT_READ,
    CANNOT_WRITE,
    FILE_NAME,
    LIMIT,
    NEWER_VERSION,
    NOT_PANELS,
    OfferedFile,
)
from theophilus.whole_file import NOT_A_FILE, TOO_LARGE

TIDES = {"uri": "made:up/tides", "name": "tides", "title": "Tides",
         "icon": "data:,", "says": {"size": "wide", "rows": None,
                                    "blocks": {"text": ["text"]}}}
MOON = {"uri": "made:up/moon", "name": "moon", "title": None, "icon": None,
        "says": {}}
OFFERED = {"almanac": [TIDES, MOON], "lamp": []}


class Kept(OfferedFile):
    """The file in a folder, with what it told of itself."""

    def __init__(self, folder):
        self.told = []
        super().__init__(
            folder, unread=self.told.append,
            unkept=lambda reason, error: self.told.append(
                (reason, error and error.errno)))


@pytest.fixture
def kept(tmp_path):
    return Kept(tmp_path)


def written(path):
    """What tells one writing of a file from another."""
    status = os.stat(path)
    return status.st_ino, status.st_mtime_ns


def test_a_missing_file_holds_none_and_is_no_fault(kept):
    assert (kept.read(), kept.told) == ({}, [])
    # Nor is one made to say so.
    kept.keep({})
    assert not kept.path.exists()


def test_what_was_offered_is_read_back_by_another_start(kept, tmp_path):
    kept.read()
    kept.keep(OFFERED)
    assert Kept(tmp_path).read() == OFFERED
    assert json.loads((tmp_path / FILE_NAME).read_text()) == {
        "version": 1, "modules": OFFERED}
    assert kept.told == []


def test_the_file_is_its_owners_alone_and_nothing_is_left_beside_it(
        kept, tmp_path):
    kept.keep(OFFERED)
    assert stat.S_IMODE(os.stat(kept.path).st_mode) == 0o600
    assert os.listdir(tmp_path) == ["module_panels.json"]


def test_it_is_written_only_where_it_is_another(kept, tmp_path):
    kept.read()
    kept.keep(OFFERED)
    first = written(kept.path)
    kept.keep(OFFERED)
    again = Kept(tmp_path)
    again.read()
    again.keep(json.loads(json.dumps(OFFERED)))
    assert written(kept.path) == first
    # A module that is no longer listed leaves it, and so does the last.
    again.keep({"almanac": [TIDES]})
    assert written(kept.path) != first
    assert Kept(tmp_path).read() == {"almanac": [TIDES]}
    again.keep({})
    assert Kept(tmp_path).read() == {}


def a_link(path):
    path.with_name("other.json").write_text(json.dumps(
        {"version": 1, "modules": OFFERED}))
    path.symlink_to(path.with_name("other.json"))


def a_fifo(path):
    os.mkfifo(path)


def of(text):
    """What puts a file of text there."""
    def put(path):
        path.write_bytes(text if isinstance(text, bytes) else
                         json.dumps(text).encode())
    return put


@pytest.mark.parametrize("put, reason", [
    (a_link, NOT_A_FILE), (os.mkdir, NOT_A_FILE), (a_fifo, NOT_A_FILE),
    (of(b" " * (LIMIT + 1)), TOO_LARGE), (of(b""), NOT_PANELS),
    (of(b'{"version": 1, "mod'), NOT_PANELS), (of(b"\xff"), NOT_PANELS),
    # Nested too deep, and cut short as deep as that.
    (of(b"[" * 500_000 + b"]" * 500_000), NOT_PANELS),
    (of(b"[" * 1_000_000), NOT_PANELS), (of([]), NOT_PANELS),
    (of({"modules": OFFERED}), NOT_PANELS),
    (of({"version": "1", "modules": OFFERED}), NOT_PANELS),
    (of({"version": True, "modules": OFFERED}), NOT_PANELS),
    (of({"version": 0, "modules": OFFERED}), NOT_PANELS),
    (of({"version": 2, "modules": OFFERED}), NEWER_VERSION),
    (of({"version": 1}), NOT_PANELS),
    (of({"version": 1, "modules": [TIDES]}), NOT_PANELS),
    (of({"version": 1, "modules": {"almanac": TIDES}}), NOT_PANELS),
    (of({"version": 1, "modules": {"almanac": ["tides"]}}), NOT_PANELS),
    *((of({"version": 1, "modules": {"almanac": [{**TIDES, **change}]}}),
       NOT_PANELS) for change in ({"uri": None}, {"name": 3}, {"title": 3},
                                  {"icon": []}, {"says": None},
                                  {"says": []}, {"held": "High tide"})),
    *((of({"version": 1, "modules": {"almanac": [
        {key: value for key, value in TIDES.items() if key != missing}]}}),
       NOT_PANELS) for missing in TIDES)])
def test_one_that_is_broken_counts_as_none_and_says_why(
        kept, tmp_path, put, reason):
    put(kept.path)
    assert (kept.read(), kept.told) == ({}, [reason])


def test_one_that_the_system_cannot_read_counts_as_none(kept):
    of({"version": 1, "modules": OFFERED})(kept.path)
    kept.path.chmod(0)
    assert (kept.read(), kept.told) == ({}, [CANNOT_READ])


@pytest.mark.parametrize("offered", [{}, OFFERED], ids=["none", "some"])
def test_one_that_could_not_be_read_is_replaced_by_the_next(
        kept, tmp_path, offered):
    kept.path.write_text("{")
    kept.read()
    kept.keep(offered)
    assert json.loads(kept.path.read_text())["modules"] == offered
    assert Kept(tmp_path).read() == offered
    assert kept.told == [NOT_PANELS]


def test_a_write_that_fails_leaves_the_file_as_it_was_and_is_told(
        kept, tmp_path, monkeypatch):
    kept.keep(OFFERED)

    def full(*given):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, "replace", full)
    kept.keep({"almanac": []})
    monkeypatch.undo()
    assert (Kept(tmp_path).read(), kept.told) == (OFFERED, [
        (CANNOT_WRITE, 28)])
    # And the same is written once it can be.
    kept.keep({"almanac": []})
    assert Kept(tmp_path).read() == {"almanac": []}


def test_it_is_never_written_larger_than_it_is_read(kept, tmp_path):
    kept.read()

    def of_size(room):
        return {"almanac": [{**TIDES, "title": "x" * room}]}
    kept.keep(of_size(0))
    room = LIMIT - os.path.getsize(kept.path)
    kept.keep(of_size(room))
    assert os.path.getsize(kept.path) == LIMIT
    first = written(kept.path)
    kept.keep(of_size(room + 1))
    assert (written(kept.path), kept.told) == (first, [(TOO_LARGE, None)])
    # What is there is what a start reads.
    assert Kept(tmp_path).read() == of_size(room)
    kept.keep(OFFERED)
    assert Kept(tmp_path).read() == OFFERED


def test_a_folder_that_cannot_be_flushed_after_it_fails_no_write(
        kept, tmp_path, monkeypatch):
    flushed = os.fsync

    def fails_for_a_folder(descriptor):
        if stat.S_ISDIR(os.fstat(descriptor).st_mode):
            raise OSError(5, "Input/output error")
        flushed(descriptor)
    monkeypatch.setattr(os, "fsync", fails_for_a_folder)
    kept.keep(OFFERED)
    assert (Kept(tmp_path).read(), kept.told) == (OFFERED, [])
