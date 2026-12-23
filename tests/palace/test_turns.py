"""Whose turn it is on the database: a write before the reads that wait, each
in the order it asked, and a read whose wait is part of its time. Nothing
here rests on how fast the machine is: a unit is held open until those that
are to wait for it do."""

import threading
import time
from contextlib import nullcontext

import pytest

from palace.core import limits
from palace.core.failures import Failure
from palace.outbound.sqlite import driver, turns
from palace.ports.db import OutOfTime, StorageUnavailable
from support import record


def _waiting():
    return False


def _until(true):
    """Wait until something is true, which it soon is."""
    until = time.monotonic() + 20
    while not true():
        assert time.monotonic() < until
        time.sleep(0.001)


class Asking:
    """Asks a database for units, each on a thread of its own, and keeps the
    order in which they were given."""

    def __init__(self, database):
        self.database = database
        self.given = []
        self.threads = []

    def _ask(self, name, unit):
        waits = len(self.threads)
        thread = threading.Thread(target=self._take, args=(name, unit),
                                  daemon=True)
        self.threads.append(thread)
        thread.start()
        held = self.database._turns
        _until(lambda: len(held._reads) + len(held._writes) == waits + 1)

    def _take(self, name, unit):
        try:
            with unit() as taken:
                self.given.append(name)
                assert taken.newest_message() == 0
        except StorageUnavailable as error:
            self.given.append(error.reason)

    def read(self, name, seconds=60):
        self._ask(name, lambda: self.database.reading(seconds, _waiting))

    def write(self, name):
        self._ask(name, self.database.writing)

    def close(self):
        self._ask("close", lambda: _closing(self.database))

    def ended(self):
        for thread in self.threads:
            thread.join(20)
            assert not thread.is_alive()
        return self.given


class _closing:
    """The database closed, as a unit is taken."""

    def __init__(self, database):
        self.database = database

    def __enter__(self):
        self.database.close()
        raise StorageUnavailable("closed", "")

    def __exit__(self, *given):
        pass


def test_a_write_goes_before_the_reads_that_wait_each_in_its_order(database):
    asking = Asking(database)
    with database.reading(60, _waiting):
        for name in ("read 1", "read 2"):
            asking.read(name)
        for name in ("write 1", "write 2"):
            asking.write(name)
        asking.read("read 3")
        assert asking.given == []
    assert asking.ended() == ["write 1", "write 2", "read 1", "read 2",
                              "read 3"]


def test_a_close_goes_before_the_reads_that_wait_and_they_are_refused(
        database):
    """So that a stop waits for the unit under way and for no other."""
    asking = Asking(database)
    with database.reading(60, _waiting):
        asking.read("read")
        asking.close()
    assert asking.ended() == ["closed", "stopping"]


def _late(call):
    """How a call fails that waits for a turn it is not given, and how long
    it took to."""
    failed, began = [], time.monotonic()

    def waits():
        try:
            call()
        except (OutOfTime, Failure) as error:
            failed.append(error)

    thread = threading.Thread(target=waits, daemon=True)
    thread.start()
    thread.join(20)
    [error] = failed
    return error, time.monotonic() - began


def test_the_wait_for_a_turn_is_part_of_a_reads_time(database):
    def read():
        with database.reading(0.2, _waiting):
            pytest.fail("it was given a turn that another has")

    with database.writing():
        error, seconds = _late(read)
        assert isinstance(error, OutOfTime) and 0.2 <= seconds < 10
        assert error.waited
    # It waits no more, and the turn goes to who asks next.
    with database.reading(60, _waiting) as unit:
        assert unit.newest_message() == 0


def test_a_read_that_waited_has_what_is_left_of_its_time(database,
                                                         monkeypatch):
    left, ended_after = [], driver.ended_after

    def seen(connection, seconds, gone):
        left.append(seconds)
        return ended_after(connection, seconds, gone)

    monkeypatch.setattr(driver, "ended_after", seen)
    asking = Asking(database)
    with database.writing():
        asking.read("read", seconds=60)
        time.sleep(0.2)
    assert asking.ended() == ["read"]
    assert 0 < left[0] <= 59.8


@pytest.mark.parametrize("held, waited", [(0.3, True), (0, False)])
def test_a_read_that_is_ended_says_whether_its_wait_took_the_time(
        database, held, waited):
    """Its turn may come with next to nothing left of its time, and what
    ends it then is the wait and not the read."""
    ended = []

    def read():
        try:
            with database.reading(60, _waiting):
                time.sleep(0 if held else 0.3)
                raise OutOfTime
        except OutOfTime as error:
            ended.append(error.waited)

    reading = threading.Thread(target=read, daemon=True)
    with database.writing() if held else nullcontext():
        reading.start()
        if held:
            _until(lambda: database._turns._reads)
            time.sleep(held)
    reading.join(20)
    assert ended == [waited]


def test_a_turn_that_comes_as_the_wait_ends_is_taken_and_handed_on(
        database, monkeypatch):
    class Late(threading.Event):
        """Comes, and is told of as if it had not."""
        def wait(self, seconds=None):
            super().wait(20)
            return False

    asking = Asking(database)
    with database.reading(60, _waiting):
        with monkeypatch.context() as patched:
            # The thread's own start waits for an event too, of the module
            # threading, which is left as it is.
            patched.setattr(turns, "threading", type("", (), {
                "Event": Late, "Lock": threading.Lock}))
            asking.read("read 1")
        asking.read("read 2")
    assert asking.ended() == ["read 1", "read 2"]


@pytest.mark.parametrize("name, given, what", [
    ("search_text", "harbour", "The search could not be made in time"),
    ("read_message", "message:1", "The message could not be read in time")])
def test_a_read_whose_time_went_in_waiting_is_told_to_ask_again(
        memory, database, monkeypatch, name, given, what):
    """And never to give fewer words, which would not have helped it."""
    record(memory, "The harbour")
    read = getattr(memory, name)
    monkeypatch.setattr(limits, "READING", 0.1)
    with database.writing():
        error, _ = _late(lambda: read(given))
    assert error.kind == "out_of_time" and error.message.startswith(what)
    assert "at work on something else. Ask for it again" in error.message
    assert "fewer" not in error.message
    # And is answered once the memory is free.
    monkeypatch.undo()
    assert read(given)
