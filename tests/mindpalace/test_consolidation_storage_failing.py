"""The database failing in the middle of a consolidation's write, forced by
making one operation of the store fail once: the call is rolled back
whole, its task stays as it was, nothing is half written, and the same
call made again writes every row once, so that the consolidation ends as
one that never failed."""

from datetime import date

import pytest
from session_fixtures import S1
from shared_support import at
from consolidation_runner import (
    as_output,
    consolidate,
    drive,
    fixture,
    record,
    tables,
)
from rollup_support import AFTER_2026, Dated, Said, counted, run, written

from mindpalace import MindPalace, StorageError
from mindpalace.store.sqlite import SqliteUnit

NOW = at(2026, 12, 10, 23, 0)


def everything(palace):
    """Every row of every table, in a fixed order."""
    return {table: sorted(palace._query(f"SELECT * FROM {table}"),
                          key=repr)
            for table in tables(palace)}


@pytest.fixture
def failing(monkeypatch):
    """A function that makes one operation of the store fail at its call
    of that number, counted from now, as a full disk would, or at none for
    0; every other call goes through. Gives the calls made, by their
    arguments."""
    def fail(operation, call):
        original = getattr(SqliteUnit, operation)
        made = []

        def once(self, *args, **kwargs):
            made.append(args)
            if len(made) == call:
                raise StorageError("the database or disk is full")
            return original(self, *args, **kwargs)

        monkeypatch.setattr(SqliteUnit, operation, once)
        return made
    return fail


@pytest.fixture
def clocked(palace):
    palace._clock = lambda: NOW
    return palace


@pytest.fixture
def clean(tmp_path, key):
    """S1 consolidated whole on a palace of its own, with nothing failing:
    every row as a consolidation that never failed leaves it."""
    work = tmp_path / "clean"
    work.mkdir()
    with MindPalace(work / ".mindpalace", key) as palace:
        palace._clock = lambda: NOW
        consolidate(palace, S1)
        return everything(palace)


# Each kind's writes, in the order its store makes them, and the task's
# own save after them.
POINTS = [
    ("extract 1", "add_entity", 1), ("extract 1", "add_episode", 1),
    ("extract 1", "add_episode", 3), ("extract 1", "mark_stale", 1),
    ("extract 1", "add_task", 1), ("extract 1", "save_task", 1),
    ("decide 1", "add_event", 1), ("decide 1", "join_event", 1),
    ("decide 1", "add_change", 2), ("decide 1", "add_relationship", 1),
    ("decide 1", "mark_stale", 1), ("decide 1", "add_task", 2),
    ("decide 1", "save_task", 1),
    ("update Jonah Price", "write_profile", 1),
    ("update Jonah Price", "save_task", 1),
    ("update Jonah Price & Fenwick", "write_profile", 1),
    ("update Jonah Price & Fenwick", "save_task", 1),
]


@pytest.mark.parametrize("step, operation, call", POINTS,
                         ids=[f"{step}, {operation} {call}"
                              for step, operation, call in POINTS])
def test_a_failure_in_a_store_rolls_the_whole_call_back(
        clocked, clean, failing, step, operation, call):
    consolidation, _, task = consolidate(clocked, S1, until=step)
    before = everything(clocked)
    made = failing(operation, call)
    output = as_output(clocked, S1.id, fixture(S1)(task, step))
    with pytest.raises(StorageError):
        clocked.complete_task(task.id, output)
    assert len(made) == call
    # Nothing written, and the task running as it was.
    assert everything(clocked) == before
    # Made again, the call is stored, and the rest of the run goes on as
    # if nothing had failed.
    assert clocked.complete_task(task.id, output) is True
    drive(clocked, consolidation, fixture(S1), S1.id)
    assert clocked.consolidation(consolidation)["state"] == "done"
    assert everything(clocked) == clean


@pytest.mark.parametrize("operation", ["add_consolidation", "add_task"])
def test_a_failure_as_a_consolidation_begins_begins_nothing(
        clocked, clean, failing, operation):
    record(clocked, S1)
    before = everything(clocked)
    failing(operation, 1)
    with pytest.raises(StorageError):
        clocked.begin_consolidation(S1.id)
    assert everything(clocked) == before
    # The session is still open, and begun again it runs whole.
    consolidation = clocked.begin_consolidation(S1.id)
    drive(clocked, consolidation, fixture(S1), S1.id)
    assert everything(clocked) == clean


# Every period S1's rows fall in: Monday 7 December 2026, and March 2026,
# each summarised through the door from an earlier session's rows.
SUMMARISED = (("day", date(2026, 12, 7)), ("week", date(2026, 12, 7)),
              ("month", date(2026, 12, 7)), ("month", date(2026, 3, 2)),
              ("year", date(2026, 1, 5)))

EARLIER = (Said("Jonah Price sang at the depot.", at(2026, 12, 7, 9)),
           Dated("Jonah Price read in March.", "2026-03",
                 told=at(2026, 12, 7, 10)))


def stale_periods(palace):
    return {(kind, date.fromisoformat(first_day))
            for kind, first_day in palace._query(
                "SELECT kind, first_day FROM summaries WHERE stale = 1")}


@pytest.mark.parametrize("step, stale", [
    ("extract 1", SUMMARISED),
    # The one event, of the move known to March, joins that episode alone.
    ("decide 1", SUMMARISED[3:])])
def test_summaries_marked_stale_are_rolled_back_with_the_write(
        clocked, failing, step, stale):
    # Every period summarised through the door before S1 is consolidated,
    # and again after its EXTRACT while its DECIDE is held back, so that
    # only the step's own writes mark them.
    written(clocked, *EARLIER)
    clocked._clock = lambda: AFTER_2026
    assert clocked.request_rollup("year") == counted(SUMMARISED)
    run(clocked)
    consolidation, _, task = consolidate(clocked, S1, until=step)
    if step == "decide 1":
        clocked.fail_task(task.id, "held back")
        assert clocked.next_task().id == task.id
        clocked.fail_task(task.id, "held back again")
        assert clocked.request_rollup("year") == counted(SUMMARISED)
        run(clocked)
        clocked.retry_task(task.id)
        task = clocked.next_task()
    assert stale_periods(clocked) == set()
    before = everything(clocked)
    # The marks are made, and what follows them fails: queuing the next
    # task.
    marked = failing("mark_stale", 0)
    failing("add_task", 1)
    output = as_output(clocked, S1.id, fixture(S1)(task, step))
    with pytest.raises(StorageError):
        clocked.complete_task(task.id, output)
    assert len(marked) == 1 and marked[0][0]
    assert everything(clocked) == before
    assert clocked.complete_task(task.id, output) is True
    assert stale_periods(clocked) == set(stale)
