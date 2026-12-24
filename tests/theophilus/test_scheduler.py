"""The Scheduler with a clock of the test's and the fake memory: the hour a
day starts, in the process's own time zone, read from the memory; the
start with a session left open across it and with one that is not; the
order of the rollups; the waking; and the turn, which a wrap-up waits for.
No test waits for a real hour: the test's way to wait moves its clock
on."""

import threading
import time as clock_time
from datetime import datetime, timedelta, timezone
from functools import partial

import pytest

from fakes import FakeLog, FakeMemory
from test_wrap_up import Logged
from theophilus.adapters.inbound.scheduler import (
    LONGEST_WAIT,
    Scheduler,
    latest_start,
    next_start,
)
from theophilus.ports.memory import Message
from theophilus.use_cases.wrap_up import wrap_up

LONDON = "Europe/London"


@pytest.fixture
def zone(monkeypatch):
    """Sets the process's own time zone to the one given, for the test
    alone."""
    def set_zone(name):
        monkeypatch.setenv("TZ", name)
        clock_time.tzset()

    set_zone(LONDON)
    yield set_zone
    monkeypatch.undo()
    clock_time.tzset()


def local(*parts):
    """A time on the process's own clock, as an aware datetime."""
    return datetime(*parts).astimezone()


class Clock:
    """The test's clock, which its way to wait moves on. It stops the
    Scheduler once it has passed until, by giving True from the wait."""

    def __init__(self, now, until=None):
        self.now = now
        self.until = until
        self.waits = []

    def __call__(self):
        return self.now

    def wait(self, seconds):
        self.waits.append(seconds)
        self.now += timedelta(seconds=seconds)
        return self.until is not None and self.now >= self.until


class World:
    """A Scheduler on the fake memory, with every call to the memory and
    every waking logged in order."""

    def __init__(self, clock, memory=None, turn=None):
        self.fake = memory or FakeMemory()
        self.memory = Logged(self.fake)
        self.turn = turn or threading.Lock()
        self.log = self.memory.log
        self.lines = FakeLog()
        self.scheduler = Scheduler(
            partial(wrap_up, memory=self.memory), self.memory.request_rollup,
            open_session=self.fake.open_session,
            day_start_hour=self.fake.day_start_hour, turn=self.turn,
            wake=lambda: self.log.append(("wake",)), clock=clock,
            wait=clock.wait, log=self.lines)

    def said(self, session, time, text="Good night."):
        self.fake.record_message(Message(session, time, "user", text))

    def done(self):
        """What was done to the memory, and each waking, in order."""
        return [entry for entry in self.log
                if entry[0] in ("begin_consolidation", "request_rollup",
                                "wake")]


ROLLUPS = [("request_rollup", "day"), ("request_rollup", "week"),
           ("request_rollup", "month"), ("request_rollup", "year")]


# The hour a day starts.


def test_the_latest_and_the_next_start_of_a_day_are_at_the_hour(zone):
    assert latest_start(local(2026, 12, 10, 3, 59), 4) == \
        local(2026, 12, 9, 4, 0)
    assert next_start(local(2026, 12, 10, 3, 59), 4) == \
        local(2026, 12, 10, 4, 0)
    assert latest_start(local(2026, 12, 10, 4, 0), 4) == \
        local(2026, 12, 10, 4, 0)
    assert next_start(local(2026, 12, 10, 4, 0), 4) == \
        local(2026, 12, 11, 4, 0)


def test_the_hour_is_on_the_processs_own_clock_across_a_change_of_time(
        zone):
    # The clocks go forward at 01:00 on 29 March 2026 in London: from
    # 04:00 that Saturday to 04:00 that Sunday is 23 hours.
    saturday = next_start(local(2026, 3, 28, 1, 0), 4)
    sunday = next_start(saturday, 4)
    assert (saturday.hour, sunday.hour) == (4, 4)
    assert sunday - saturday == timedelta(hours=23)
    assert sunday.utcoffset() == timedelta(hours=1)


def test_the_same_instant_starts_a_day_by_the_processs_own_zone(zone):
    # 21:00 in London is 05:00 the next morning in Singapore.
    instant = datetime(2026, 12, 10, 21, 0, tzinfo=timezone.utc)
    assert latest_start(instant, 4) == \
        datetime(2026, 12, 10, 4, 0, tzinfo=timezone.utc)
    zone("Asia/Singapore")
    assert latest_start(instant, 4) == \
        datetime(2026, 12, 10, 20, 0, tzinfo=timezone.utc)


def test_at_the_hour_the_open_session_is_wrapped_up_and_the_worker_woken(
        zone):
    clock = Clock(local(2026, 12, 10, 3, 58), until=local(2026, 12, 10, 4, 1))
    world = World(clock)
    world.said("s-1", local(2026, 12, 9, 22, 0))
    world.fake.rollup_tasks = 2
    world.scheduler.run()
    # The rollups are the Worker's to request, once it has run the
    # session's consolidation.
    assert world.done() == [("begin_consolidation", "s-1"), ("wake",)]
    assert world.fake.open_session() is None


def test_a_late_hour_leaves_alone_a_session_begun_after_it(zone):
    clock = Clock(local(2026, 12, 10, 3, 59), until=local(2026, 12, 10, 9, 1))
    world = World(clock)
    world.said("s-1", local(2026, 12, 9, 22, 0))
    world.fake.begin_consolidation("s-1")
    slept = clock.wait

    def sleeping(seconds):
        # The machine sleeps through the hour, and wakes at 09:00, when
        # the user begins a session before the timer reads the clock.
        if clock.now < local(2026, 12, 10, 9, 0):
            clock.now = local(2026, 12, 10, 8, 59, 30)
            world.said("s-2", local(2026, 12, 10, 8, 59, 40),
                       "Good morning.")
        return slept(seconds)

    world.scheduler._wait = sleeping
    world.scheduler.run()
    assert world.fake.open_session() == "s-2"
    assert world.fake.wrap_ups == ["s-1"]
    assert world.done() == ROLLUPS


@pytest.mark.parametrize("at", ["start", "the hour"])
def test_a_message_at_the_very_instant_of_the_hour_belongs_to_the_new_day(
        zone, at):
    world = World(Clock(local(2026, 12, 10, 9, 0)))
    world.said("s-1", local(2026, 12, 10, 4, 0))
    if at == "start":
        world.scheduler.at_start()
    else:
        world.scheduler.at_day_start(local(2026, 12, 10, 4, 0))
    assert world.fake.open_session() == "s-1"
    assert world.done() == ROLLUPS


def test_a_reply_recorded_after_the_hour_keeps_its_session_open_a_day(zone):
    world = World(Clock(local(2026, 12, 10, 4, 0, 10)))
    world.said("s-1", local(2026, 12, 10, 3, 59, 50))
    world.said("s-1", local(2026, 12, 10, 4, 0, 5), "One more thing.")
    world.scheduler.at_day_start(local(2026, 12, 10, 4, 0))
    assert world.fake.open_session() == "s-1"


def test_it_does_nothing_before_the_hour(zone):
    clock = Clock(local(2026, 12, 10, 3, 0), until=local(2026, 12, 10, 3, 59))
    world = World(clock)
    world.said("s-1", local(2026, 12, 9, 22, 0))
    world.scheduler.run()
    assert world.done() == []
    assert world.fake.open_session() == "s-1"


def test_each_wait_is_at_most_a_minute_and_the_hour_is_not_missed(zone):
    clock = Clock(local(2026, 12, 10, 3, 57, 30),
                  until=local(2026, 12, 10, 4, 0, 1))
    world = World(clock)
    world.scheduler.run()
    assert LONGEST_WAIT == 60
    assert clock.waits[:3] == [60, 60, 30]
    assert max(clock.waits) <= 60
    assert world.done() == ROLLUPS


def test_the_hour_is_read_from_the_memory(zone):
    clock = Clock(local(2026, 12, 10, 3, 0), until=local(2026, 12, 10, 6, 1))
    world = World(clock)
    world.fake.day_start = 6
    fired = []
    world.scheduler.at_day_start = lambda start: fired.append(
        (clock.now, start))
    world.scheduler.run()
    assert fired == [(local(2026, 12, 10, 6, 0), local(2026, 12, 10, 6, 0))]


def test_it_fires_once_a_day(zone):
    clock = Clock(local(2026, 12, 10, 3, 0), until=local(2026, 12, 12, 23, 0))
    world = World(clock)
    fired = []
    world.scheduler.at_day_start = lambda start: fired.append(clock.now)
    world.scheduler.run()
    assert fired == [local(2026, 12, day, 4, 0) for day in (10, 11, 12)]


def test_with_no_open_session_at_the_hour_only_the_rollups_are_requested(
        zone):
    clock = Clock(local(2026, 12, 10, 3, 59), until=local(2026, 12, 10, 4, 1))
    world = World(clock)
    world.scheduler.run()
    assert world.done() == ROLLUPS


def test_each_rollup_request_stands_alone(zone):
    world = World(Clock(local(2026, 12, 10, 9, 0)))

    def request_rollup(kind):
        world.log.append(("request_rollup", kind))
        if kind in ("week", "year"):
            raise RuntimeError("Ana's sister Wren keeps bees")
        return 1

    world.scheduler.request_rollup = request_rollup
    assert world.scheduler.request_rollups() == 2
    assert world.done() == [*ROLLUPS, ("wake",)]
    assert [(entry.fields["period"], entry.fields["error"])
            for entry in world.lines.named("scheduler", "rollup_failed")] == \
        [("week", "RuntimeError"), ("year", "RuntimeError")]


def test_no_failure_of_a_rollup_request_stops_the_start(zone):
    world = World(Clock(local(2026, 12, 10, 9, 0, 0),
                        until=local(2026, 12, 10, 9, 0, 0)))

    def request_rollup(kind):
        raise ValueError(kind)

    world.scheduler.request_rollup = request_rollup
    world.scheduler.start()
    assert len(world.lines.named("scheduler", "rollup_failed")) == 4
    assert world.scheduler.stop(5)


def test_a_wrap_up_that_fails_at_the_hour_is_tried_after_the_next_wait(
        zone):
    clock = Clock(local(2026, 12, 10, 3, 59), until=local(2026, 12, 10, 4, 3))
    world = World(clock)
    world.said("s-1", local(2026, 12, 9, 22, 0))
    failing = [True]
    wrapped = []
    inner = world.scheduler.open_session

    def open_session(**given):
        if failing:
            failing.clear()
            raise RuntimeError("the database is locked")
        return inner(**given)

    def wrap_up(session):
        wrapped.append(clock.now)
        world.fake.begin_consolidation(session)

    world.scheduler.open_session = open_session
    world.scheduler.wrap_up = wrap_up
    world.scheduler.run()
    assert [entry.fields["error"] for entry in
            world.lines.named("scheduler", "failed")] == ["RuntimeError"]
    assert wrapped == [local(2026, 12, 10, 4, 1)]


def test_a_log_that_raises_never_ends_the_timer(zone):
    clock = Clock(local(2026, 12, 10, 3, 59), until=local(2026, 12, 11, 4, 1))
    world = World(clock)
    asked = []
    failing = [True]
    inner = world.scheduler.open_session

    def open_session(**given):
        if failing:
            failing.clear()
            raise RuntimeError("the database is locked")
        return inner(**given)

    def request_rollup(kind):
        asked.append(clock.now)
        raise RuntimeError("Ana's sister Wren keeps bees")

    class Raising:
        def record(self, entry):
            raise BrokenPipeError("the log's pipe is closed")

    world.scheduler.open_session = open_session
    world.scheduler.request_rollup = request_rollup
    world.scheduler.log = Raising()
    world.scheduler.run()
    # The wrap-up that failed at 04:00 was tried at 04:01, and the next
    # day's hour was kept, though every entry the log was given raised.
    assert sorted(set(asked)) == [local(2026, 12, 10, 4, 1),
                                  local(2026, 12, 11, 4, 0)]
    assert len(asked) == 8


def test_it_holds_the_turn_as_a_wrap_up_while_it_wraps_up(zone):
    world = World(Clock(local(2026, 12, 10, 9, 0)))
    world.said("s-1", local(2026, 12, 9, 22, 0))
    seen = []
    inner = world.scheduler.wrap_up
    world.scheduler.wrap_up = lambda session: (
        seen.append(world.scheduler.wrapping_up), inner(session))
    assert not world.scheduler.wrapping_up
    world.scheduler.at_day_start()
    assert seen == [True] and not world.scheduler.wrapping_up


# A clock that is set.


@pytest.mark.parametrize("at", ["start", "the hour"])
@pytest.mark.parametrize("closed", [True, False],
                         ids=["in a session closed since", "in the open one"])
@pytest.mark.parametrize("ahead", [(19, 22, 0), (10, 5, 0)],
                         ids=["fast, and put right", "set back"])
def test_a_message_dated_ahead_holds_off_no_wrap_up_once_another_is_recorded(
        zone, at, closed, ahead):
    world = World(Clock(local(2026, 12, 10, 9, 0)))
    world.said("s-1", local(2026, 12, *ahead))
    if closed:
        world.fake.begin_consolidation("s-1")
    # The clock is set, and the next message is recorded by it.
    last = "s-2" if closed else "s-1"
    world.said(last, local(2026, 12, 9, 22, 0))
    if at == "start":
        world.scheduler.at_start()
    else:
        world.scheduler.at_day_start(local(2026, 12, 10, 4, 0))
    assert world.done()[:2] == [("begin_consolidation", last), ("wake",)]
    assert world.fake.open_session() is None


def test_a_clock_put_right_brings_the_next_start_of_a_day_nearer(zone):
    # A month fast as the timer first reads it, and put right in its wait.
    clock = Clock(local(2027, 1, 10, 3, 0), until=local(2026, 12, 11, 4, 1))
    world = World(clock)
    world.said("s-1", local(2026, 12, 9, 22, 0))

    def put_right(seconds):
        world.scheduler._wait = clock.wait
        clock.now = local(2026, 12, 10, 3, 58)
        return False

    world.scheduler._wait = put_right
    world.scheduler.run()
    assert world.done() == [("begin_consolidation", "s-1"), ("wake",),
                            *ROLLUPS]


# At start.


def test_at_start_a_session_left_open_across_the_hour_is_wrapped_up(zone):
    world = World(Clock(local(2026, 12, 10, 9, 0)))
    world.said("s-1", local(2026, 12, 9, 23, 0))
    world.scheduler.at_start()
    assert world.done() == [("begin_consolidation", "s-1"), ("wake",),
                            *ROLLUPS]


def test_at_start_a_session_with_a_message_since_the_hour_is_left_open(
        zone):
    world = World(Clock(local(2026, 12, 10, 9, 0)))
    world.said("s-1", local(2026, 12, 9, 23, 0))
    world.said("s-1", local(2026, 12, 10, 5, 0), "Good morning.")
    world.scheduler.at_start()
    assert world.done() == ROLLUPS
    assert world.fake.open_session() == "s-1"


@pytest.mark.parametrize("now, wrapped", [((3, 50), False), ((4, 10), True)])
def test_at_start_a_message_before_the_hour_counts_by_the_day_it_is_in(
        zone, now, wrapped):
    world = World(Clock(local(2026, 12, 10, *now)))
    world.said("s-1", local(2026, 12, 10, 3, 30))
    world.scheduler.at_start()
    assert (world.fake.open_session() is None) == wrapped


def test_at_start_with_no_open_session_the_rollups_wake_when_they_queue(
        zone):
    world = World(Clock(local(2026, 12, 10, 9, 0)))
    world.fake.rollup_tasks = 1
    world.scheduler.at_start()
    assert world.done() == [*ROLLUPS, ("wake",)]


def test_start_does_what_is_due_before_it_returns(zone):
    clock = Clock(local(2026, 12, 10, 9, 0), until=local(2026, 12, 10, 9, 0))
    world = World(clock)
    world.said("s-1", local(2026, 12, 9, 23, 0))
    world.scheduler.start()
    assert world.done()[:2] == [("begin_consolidation", "s-1"), ("wake",)]
    assert world.scheduler.stop(5)


def test_the_rollups_give_how_many_were_queued_and_wake_only_then(zone):
    world = World(Clock(local(2026, 12, 10, 9, 0)))
    assert world.scheduler.request_rollups() == 0
    world.fake.rollup_tasks = 3
    assert world.scheduler.request_rollups() == 12
    assert world.done() == [*ROLLUPS, *ROLLUPS, ("wake",)]


# The turn.


def test_the_wrap_up_waits_for_the_turn_to_end(zone):
    turn = threading.Lock()
    world = World(Clock(local(2026, 12, 10, 4, 0)), turn=turn)
    world.said("s-1", local(2026, 12, 9, 23, 0))
    turn.acquire()
    doing = threading.Thread(target=world.scheduler.at_day_start)
    doing.start()
    clock_time.sleep(0.3)
    assert world.done() == [] and world.fake.open_session() == "s-1"
    # The reply is recorded in the session the turn chose, which then is
    # wrapped up with it.
    world.said("s-1", local(2026, 12, 9, 23, 0, 5), "One more thing.")
    turn.release()
    doing.join(5)
    assert world.done()[:2] == [("begin_consolidation", "s-1"), ("wake",)]
    assert [message.session for message in world.fake.messages] == \
        ["s-1", "s-1"]
    assert not turn.locked()


def test_stopped_while_it_waits_for_the_turn_it_ends(zone):
    turn = threading.Lock()
    clock = Clock(local(2026, 12, 10, 3, 59, 59))
    world = World(clock, turn=turn)
    world.scheduler._wait = lambda seconds: clock_time.sleep(0.01) or \
        clock.wait(seconds)
    world.said("s-1", local(2026, 12, 9, 23, 0))
    turn.acquire()
    running = threading.Thread(target=world.scheduler.run)
    running.start()
    clock_time.sleep(0.3)
    assert clock.now >= local(2026, 12, 10, 4, 0) and running.is_alive()
    began = clock_time.monotonic()
    world.scheduler.stop()
    running.join(5)
    assert not running.is_alive()
    assert clock_time.monotonic() - began < 2
    assert world.done() == []
    assert not world.scheduler.wrapping_up
    turn.release()


def test_stopped_before_it_started_it_ends_at_once(zone):
    world = World(Clock(local(2026, 12, 10, 9, 0)))
    assert world.scheduler.stop(1)


def test_by_default_it_waits_on_its_own_stop(zone):
    world = World(Clock(local(2026, 12, 10, 9, 0)))
    scheduler = Scheduler(
        world.scheduler.wrap_up, world.fake.request_rollup,
        open_session=world.fake.open_session,
        day_start_hour=world.fake.day_start_hour, turn=threading.Lock())
    scheduler.start()
    began = clock_time.monotonic()
    assert scheduler.stop(5)
    assert clock_time.monotonic() - began < 1
