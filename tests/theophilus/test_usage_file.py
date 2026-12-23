"""The Usage store port's adapter, on a directory of its own: a usage
saved is read back as it was, by the same store and by one made later; the
file is one, whole, its owner's alone; a missing file is no usage; and
whatever else is in its place is refused with a word for why, and replaced
by the next save. Then the composition root's holder over a store: read
once, the latest held the latest saved, and never failed by it."""

import json
import os
import stat
import threading
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeUsageStore
from test_whole_file import folders_fail
from theophilus.adapters.outbound.usage_file import FILE_NAME, UsageFile
from theophilus.composition import _LatestUsage
from theophilus.ports.provider import Usage
from theophilus.ports.usage_store import UsageUnavailable

RESETS = datetime(2026, 12, 21, 1, tzinfo=timezone.utc)
WEEK = Usage(604800, 0.37, RESETS)
KEPT = {"version": 1, "window": 604800, "used": 0.37,
        "resets_at": "2026-12-21T01:00:00+00:00"}


def held(content):
    """KEPT's file, with content's members in place of its own; one of
    None is taken out."""
    return json.dumps({key: value for key, value in
                       {**KEPT, **content}.items() if value is not None})


def refused(store):
    """The reason store's read is refused with."""
    with pytest.raises(UsageUnavailable) as raised:
        store.read()
    assert str(store.path) in str(raised.value)
    return raised.value.reason


# ------------------------------------------------------- kept, and read back

def test_a_missing_file_is_no_usage(tmp_path):
    assert UsageFile(tmp_path).read() is None
    assert os.listdir(tmp_path) == []


@pytest.mark.parametrize("usage", [
    WEEK, Usage(604800, 0.0, RESETS), Usage(18000, 1.0, RESETS),
    Usage(604800, 1 / 3, RESETS + timedelta(microseconds=250001)),
    Usage(604800, 0.5, RESETS.astimezone(timezone(timedelta(hours=8))))],
    ids=["a week", "none spent", "all spent", "to the last digit",
         "a reset east of utc"])
def test_a_usage_is_read_back_as_it_was_by_a_store_made_later(tmp_path,
                                                              usage):
    UsageFile(tmp_path).save(usage)
    assert UsageFile(tmp_path).read() == usage


def test_the_file_is_as_the_module_says(tmp_path):
    UsageFile(tmp_path).save(WEEK)
    assert json.loads((tmp_path / FILE_NAME).read_text("utf-8")) == KEPT


def test_the_last_saved_is_the_one_kept_in_one_file_its_owners_alone(
        tmp_path):
    store = UsageFile(tmp_path)
    store.save(WEEK)
    later = Usage(604800, 0.52, RESETS)
    store.save(later)
    assert store.read() == later
    assert os.listdir(tmp_path) == [FILE_NAME]
    assert stat.S_IMODE(store.path.stat().st_mode) == 0o600


# ------------------------------------------------------ what is no usage

MALFORMED = {
    "empty": "",
    "cut short": held({})[:20],
    "not json": "seven days",
    "a list": "[1]",
    "null": "null",
    "nested past python's depth": "[" * 100_000,
    "a number past python's digits": '{"version": ' + "1" * 5000 + "}",
    "no version": held({"version": None}),
    "a version as text": held({"version": "1"}),
    "a version true": held({"version": True}),
    "a member missing": held({"used": None}),
    "a member unknown": held({"plan": "max"}),
    "a window of none": held({"window": 0}),
    "a window in part": held({"window": 604800.5}),
    "a window true": held({"window": True}),
    "a share below 0": held({"used": -0.01}),
    "a share above 1": held({"used": 1.01}),
    "a share as text": held({"used": "0.37"}),
    "a share true": held({"used": True}),
    "a share not a number": held({"used": float("nan")}),
    "a reset not a time": held({"resets_at": "Monday"}),
    "a reset in seconds": held({"resets_at": 1766278800}),
    "a reset in no zone": held({"resets_at": "2026-12-21T01:00:00"}),
    "a reset past every time in utc":
        held({"resets_at": "9999-12-31T23:59:59-08:00"}),
}


@pytest.mark.parametrize("content", MALFORMED.values(), ids=MALFORMED.keys())
def test_a_malformed_file_is_refused_and_the_next_save_replaces_it(tmp_path,
                                                                   content):
    store = UsageFile(tmp_path)
    store.path.write_text(content, "utf-8")
    assert refused(store) == "malformed"
    store.save(WEEK)
    assert store.read() == WEEK


def test_a_file_not_in_utf_8_is_malformed(tmp_path):
    store = UsageFile(tmp_path)
    store.path.write_bytes(b"\xff\xfe" + held({}).encode())
    assert refused(store) == "malformed"


@pytest.mark.parametrize("content", [
    held({"version": 2}), held({"version": 2, "used": None, "share": 37})],
    ids=["the same shape", "another shape"])
def test_a_later_versions_file_is_refused_as_one(tmp_path, content):
    store = UsageFile(tmp_path)
    store.path.write_text(content, "utf-8")
    assert refused(store) == "other_version"
    assert store.path.read_text("utf-8") == content


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads any file")
def test_a_file_it_may_not_read_is_refused(tmp_path):
    store = UsageFile(tmp_path)
    store.save(WEEK)
    store.path.chmod(0)
    assert refused(store) == "unreadable"


@pytest.mark.parametrize("make", [os.mkdir, os.mkfifo],
                         ids=["a folder", "a fifo"])
def test_a_thing_that_is_no_file_is_refused_at_once(tmp_path, make):
    store = UsageFile(tmp_path)
    make(store.path)
    assert refused(store) == "not_a_file"


# --------------------------------------------------- a save that fails

def test_a_save_that_fails_says_so_and_leaves_the_file_as_it_was(
        tmp_path, monkeypatch):
    store = UsageFile(tmp_path)
    store.save(WEEK)

    def full(descriptor):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "fsync", full)
    with pytest.raises(UsageUnavailable) as raised:
        store.save(Usage(604800, 0.52, RESETS))
    monkeypatch.undo()
    assert raised.value.reason == "not_written"
    assert store.read() == WEEK
    assert os.listdir(tmp_path) == [FILE_NAME]


def test_a_save_whose_folder_alone_is_not_flushed_has_kept_the_usage(
        tmp_path, monkeypatch):
    store = UsageFile(tmp_path)
    store.save(WEEK)
    folders_fail(monkeypatch)
    later = Usage(604800, 0.52, RESETS)
    store.save(later)
    assert store.read() == later
    assert os.listdir(tmp_path) == [FILE_NAME]


def test_a_save_where_its_directory_has_gone_says_so(tmp_path):
    with pytest.raises(UsageUnavailable) as raised:
        UsageFile(tmp_path / "gone").save(WEEK)
    assert raised.value.reason == "not_written"


# ------------------------------------------------ the holder over a store

BEFORE = RESETS - timedelta(days=3)
FAILING = UsageUnavailable("a usage's file", reason="unreadable")


def test_the_holder_reads_the_store_once_as_it_is_made():
    store = FakeUsageStore(WEEK)
    holder = _LatestUsage(lambda: BEFORE, store)
    assert [holder.read() for _ in range(3)] == [WEEK] * 3
    assert store.reads == 1


def test_the_holder_saves_each_usage_it_is_given():
    store = FakeUsageStore()
    holder = _LatestUsage(lambda: BEFORE, store)
    for used in (0.38, 0.39):
        holder.hold(Usage(604800, used, RESETS))
        assert store.usage == holder.read() == Usage(604800, used, RESETS)


class Stalled(FakeUsageStore):
    """A store whose first save waits until go is set. saving is set once
    it waits."""

    def __init__(self):
        super().__init__()
        self.saving, self.go = threading.Event(), threading.Event()

    def save(self, usage):
        if not self.saving.is_set():
            self.saving.set()
            assert self.go.wait(10)
        super().save(usage)


def test_of_two_runs_reporting_at_once_the_latest_held_is_the_latest_saved():
    store = Stalled()
    holder = _LatestUsage(lambda: BEFORE, store)
    first, second = (Usage(604800, used, RESETS) for used in (0.38, 0.39))
    runs = [threading.Thread(target=holder.hold, args=(usage,))
            for usage in (first, second)]
    runs[0].start()
    assert store.saving.wait(10)
    # No read waits for the save.
    assert holder.read() == first
    runs[1].start()
    # Time for the second to be saved, were nothing to hold it.
    runs[1].join(0.2)
    store.go.set()
    for run in runs:
        run.join(10)
        assert not run.is_alive()
    assert holder.read() == store.usage == second


def test_a_store_that_fails_costs_the_holder_nothing_else():
    holder = _LatestUsage(lambda: BEFORE, FakeUsageStore(failing=FAILING))
    assert holder.read() is None
    holder.hold(WEEK)
    assert holder.read() == WEEK
