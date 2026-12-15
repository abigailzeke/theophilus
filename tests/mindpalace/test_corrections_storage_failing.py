"""The database failing in the middle of a correction's writes, forced by
making one operation of the store fail once: S5's selection, the DECIDE
that replaces the event and the UPDATEs that follow it. The call is rolled
back whole, its task stays as it was, nothing is half written, and the
same call made again lets the consolidation end as one that never
failed."""

from datetime import datetime

import pytest
from session_fixtures import CET, S1, S2, S3
from correction_session_fixtures import S5
from consolidation_runner import consolidate, tables
from correction_support import good_output

from mindpalace import MindPalace, StorageError
from mindpalace.store.sqlite import SqliteUnit

# When the three sessions are consolidated, and when S5 is.
DECEMBER = datetime(2026, 12, 10, 23, 0, tzinfo=CET)
JANUARY = datetime(2027, 1, 7, 20, 0, tzinfo=CET)


def consolidated(palace):
    """The three sessions consolidated, S3 with its correction resolved,
    and the clock at S5's evening."""
    palace._clock = lambda: DECEMBER
    for session in (S1, S2):
        consolidate(palace, session)
    consolidate(palace, S3)
    palace._clock = lambda: JANUARY
    return palace


def everything(palace):
    """Every row of every table, in a fixed order."""
    return {table: sorted(palace._query(f"SELECT * FROM {table}"),
                          key=repr)
            for table in tables(palace)}


@pytest.fixture
def failing(monkeypatch):
    """A function that makes one operation of the store fail at its call
    of that number, counted from now, as a full disk would; every other
    call goes through. Gives the calls made, by their arguments."""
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
def clean(tmp_path, key):
    """S5 consolidated whole on a palace of its own, with nothing failing."""
    work = tmp_path / "clean"
    work.mkdir()
    with MindPalace(work / ".mindpalace", key) as palace:
        consolidated(palace)
        consolidate(palace, S5)
        return everything(palace)


# Each kind's writes, in the order its store makes them, and the task's
# own save after them.
POINTS = [
    ("select 1", "replace_episode", 1), ("select 1", "mark_stale", 1),
    ("select 1", "add_task", 1), ("select 1", "save_task", 1),
    ("decide 1", "add_event", 1), ("decide 1", "join_event", 1),
    ("decide 1", "add_change", 1), ("decide 1", "add_change", 2),
    ("decide 1", "mark_stale", 1), ("decide 1", "add_task", 1),
    ("decide 1", "add_task", 3), ("decide 1", "save_task", 1),
    ("update Jonah Price", "write_profile", 1),
    ("update Marta Kovač", "write_profile", 1),
    ("update Marta Kovač", "save_task", 1),
]


@pytest.mark.parametrize("step, operation, call", POINTS,
                         ids=[f"{step}, {operation} {call}"
                              for step, operation, call in POINTS])
def test_a_failure_in_a_corrections_store_rolls_the_whole_call_back(
        palace, clean, failing, step, operation, call):
    consolidated(palace)
    consolidation, _, task = consolidate(palace, S5, until=step)
    before = everything(palace)
    made = failing(operation, call)
    output = good_output(palace, S5, task)
    with pytest.raises(StorageError):
        palace.complete_task(task.id, output)
    assert len(made) == call
    # Nothing written, and the task running as it was.
    assert everything(palace) == before
    # Made again, the call is stored, and the rest of the run goes on as
    # if nothing had failed.
    assert palace.complete_task(task.id, output) is True
    while (following := palace.next_task()) is not None:
        palace.complete_task(following.id,
                             good_output(palace, S5, following))
    assert palace.consolidation(consolidation)["state"] == "done"
    assert everything(palace) == clean
