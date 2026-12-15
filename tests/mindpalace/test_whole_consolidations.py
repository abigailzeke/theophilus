"""Whole consolidations of the fixture sessions through the door, from the
first message recorded to the last profile written, with the fixtures'
outputs standing in for the model: the rows stored and the task each
names, nothing that joins two things no output joined, every output
fitting its schema; then an output refused once, refused twice and
retried, and a stop at each step recovered, each ending where an
uninterrupted run ends."""

import json

import jsonschema
import pytest
from session_fixtures import S1, S2, S3, SESSIONS, USER
from shared_support import at
from consolidation_runner import (
    as_output,
    consolidate,
    fixture,
    none_selected,
    step_name,
)

from mindpalace import MindPalace
from mindpalace.logic.update import written_out

NOW = at(2026, 12, 10, 23, 0)

# S3 with its correction an episode like any other, its selection
# answered "none".
S3_STEPS = ["extract 1", "select 1", "decide 1", "extract 2", "decide 2",
            f"update {USER}", "update Marta Kovač",
            f"update {USER} & Fenwick", f"update {USER} & Marta Kovač"]

# The steps before the UPDATEs.
SEGMENTS = 5

RECORD = ("messages", "consolidations", "entities", "relationships",
          "episodes", "episode_entities", "events", "event_changes",
          "profile_history", "summaries")


def answer_for(session):
    return none_selected if session is S3 else None


def s3_answer(task, name):
    """S3's good output for each step, with no correction resolved."""
    return none_selected(task, name) or fixture(S3)(task, name)


def consolidate_all(palace, sessions=SESSIONS):
    for session in sessions:
        consolidation, _, _ = consolidate(palace, session,
                                          answer_for(session))
        assert palace.consolidation(consolidation)["state"] == "done"


def snapshot(palace):
    """Every row of the record and of what is derived from it. A row of
    profile history is compared without its id, which follows the order
    the UPDATEs ran in."""
    found = {table: palace._query(f"SELECT * FROM {table} ORDER BY 1, 2")
             for table in RECORD}
    found["profile_history"] = sorted(
        (row[1:] for row in found["profile_history"]), key=repr)
    return found


@pytest.fixture
def clocked(palace):
    palace._clock = lambda: NOW
    return palace


@pytest.fixture
def uninterrupted(tmp_path, key):
    """What the three sessions store when nothing goes wrong."""
    work = tmp_path / "uninterrupted"
    work.mkdir()
    with MindPalace(work / ".mindpalace", key) as palace:
        palace._clock = lambda: NOW
        consolidate_all(palace)
        return snapshot(palace)


def tasks_by_name(palace, consolidation):
    return {step_name(palace, id): id for (id,) in palace._query(
        "SELECT id FROM tasks WHERE consolidation = ?", (consolidation,))}


# The whole of each session.

def test_each_session_is_consolidated_in_its_order(clocked):
    traces = [consolidate(clocked, session, answer_for(session))[1]
              for session in SESSIONS]
    assert traces == [
        [("extract 1", "pending"), ("decide 1", "pending"),
         (f"update {USER}", "pending"),
         (f"update {USER} & Fenwick", "done")],
        # The stomach ache passes, so the user's profile is not changed.
        [("extract 1", "pending"), ("decide 1", "pending"),
         ("update Marta Kovač", "pending"),
         (f"update {USER} & Marta Kovač", "done")],
        [(name, "pending") for name in S3_STEPS[:-1]]
        + [(S3_STEPS[-1], "done")],
    ]


def test_the_rows_stored_by_the_three_sessions(clocked):
    consolidate_all(clocked)
    assert clocked._query(
        "SELECT id, name, aliases FROM entities ORDER BY id") == [
        (1, "Quill", "[]"), (2, "Jonah Price", "[]"), (3, "Fenwick", "[]"),
        (4, "Marta Kovač", '["Marta"]')]
    assert clocked._query(
        "SELECT id, entity_a, entity_b, profile_through FROM relationships "
        "ORDER BY id") == [(1, 1, 2, None), (2, 2, 3, 4), (3, 2, 4, 6)]
    def moment(day, clock):
        """A moment of a day of December 2026, as two stored times."""
        return (f"2026-12-{day:02d}T{clock}:00.000+01:00",) * 2

    def whole(first, last):
        """A range from the start of one day to the start of another."""
        return (f"{first}T04:00:00.000+01:00", f"{last}T04:00:00.000+01:00")

    monday = whole("2026-12-07", "2026-12-08")
    tuesday = whole("2026-12-08", "2026-12-09")
    march = whole("2026-03-01", "2026-04-01")
    february = whole("2026-02-01", "2026-03-01")
    assert clocked._query(
        "SELECT kind, starts, ends, event FROM episodes ORDER BY id") == [
        ("happening", *monday, None),
        ("happening", *moment(7, "18:05"), None),
        ("happening", *march, 1),
        ("happening", *moment(7, "18:11"), None),
        ("happening", *moment(7, "18:15"), None),
        # The stomach ache and its end join no event.
        ("happening", *moment(8, "19:40"), None),
        ("happening", *tuesday, 2),
        ("happening", *moment(8, "19:45"), 3),
        ("happening", *tuesday, 2),
        ("happening", *moment(10, "20:30"), None),
        ("correction", *february, 4),
        ("happening", *moment(10, "20:40"), 5),
        ("happening", *moment(10, "20:40"), 6),
        ("happening", *moment(10, "20:40"), 6)]
    # Each episode and event belongs to the period that contains its
    # range: its day, or the month it is the whole of.
    for table in ("episodes", "events"):
        assert clocked._query(
            f"SELECT count(*) FROM {table} WHERE period_kind = 'day' "
            "AND period_first_day <> substr(starts, 1, 10)") == [(0,)]
        assert clocked._query(
            f"SELECT DISTINCT period_kind, period_first_day FROM {table} "
            "WHERE period_kind <> 'day' ORDER BY period_first_day") == [
            ("month", "2026-02-02"), ("month", "2026-03-02")]
    assert clocked._query(
        "SELECT id, starts, ends, period_kind, period_first_day "
        "FROM events ORDER BY id") == [
        (1, *march, "month", "2026-03-02"),
        (2, *tuesday, "day", "2026-12-08"),
        (3, *moment(8, "19:45"), "day", "2026-12-08"),
        (4, *february, "month", "2026-02-02"),
        (5, *moment(10, "20:40"), "day", "2026-12-10"),
        (6, *moment(10, "20:40"), "day", "2026-12-10")]
    assert clocked._query(
        "SELECT entity, count(*) FROM profile_history "
        "WHERE entity IS NOT NULL GROUP BY entity") == [(2, 2), (4, 2)]
    # Nothing replaced: S3's selection is answered none.
    assert clocked._query(
        "SELECT count(*) FROM episodes WHERE replaces IS NOT NULL "
        "OR replaced_by IS NOT NULL") == [(0,)]


def test_the_last_profiles_are_the_last_outputs_written_out(clocked):
    consolidate_all(clocked)
    profiles = dict(clocked._query(
        "SELECT name, profile FROM entities ORDER BY id"))
    assert profiles == {
        "Quill": "", "Fenwick": "",
        USER: written_out(S3.update[USER], False),
        "Marta Kovač": written_out(S3.update["Marta Kovač"], False)}
    assert clocked._query(
        "SELECT profile, index_line FROM relationships ORDER BY id") == [
        ("", ""),
        (written_out(S3.update[f"{USER} & Fenwick"], True),
         S3.update[f"{USER} & Fenwick"]["index_line"]),
        (written_out(S3.update[f"{USER} & Marta Kovač"], True),
         S3.update[f"{USER} & Marta Kovač"]["index_line"])]


def test_every_row_names_the_task_that_wrote_it(clocked):
    s1, _, _ = consolidate(clocked, S1)
    by_name = tasks_by_name(clocked, s1)
    assert clocked._query("SELECT DISTINCT task FROM episodes") == [
        (by_name["extract 1"],)]
    assert clocked._query("SELECT DISTINCT task FROM events") == [
        (by_name["decide 1"],)]
    assert clocked._query("SELECT id, task, profile_task FROM entities "
                          "ORDER BY id") == [
        (1, None, None), (2, None, by_name[f"update {USER}"]),
        (3, by_name["extract 1"], None)]
    assert clocked._query("SELECT id, task, profile_task FROM "
                          "relationships ORDER BY id") == [
        (1, None, None),
        (2, by_name["decide 1"], by_name[f"update {USER} & Fenwick"])]
    # A row of history names the task that wrote the text it holds: the
    # empty profile before the first, none.
    assert clocked._query("SELECT DISTINCT task FROM profile_history") == [
        (None,)]


def test_nothing_stored_joins_the_apple_to_the_stomach_ache(clocked):
    consolidate_all(clocked)
    texts = [row[0] for row in clocked._query(
        "SELECT sentence FROM episodes UNION ALL SELECT text FROM events "
        "UNION ALL SELECT profile FROM entities "
        "UNION ALL SELECT profile FROM relationships "
        "UNION ALL SELECT index_line FROM entities")]
    apple = [text for text in texts if "apple" in text]
    stomach = [text for text in texts if "stomach" in text]
    assert apple and stomach
    assert not set(apple) & set(stomach)
    assert clocked._query(
        "SELECT event FROM episodes WHERE instr(sentence, 'apple')") == [
        (None,)]


def test_every_good_output_fits_its_tasks_schema(clocked):
    checked = []

    for current in SESSIONS:
        good = fixture(current)

        def answer(task, name, good=good, current=current):
            if current is S3 and name in ("select 1", "decide 1"):
                output = none_selected(task, name)
            else:
                output = good(task, name)
            jsonschema.Draft202012Validator.check_schema(task.schema)
            jsonschema.validate(
                json.loads(as_output(clocked, current.id, output)),
                task.schema)
            checked.append(task.kind)
            return output

        consolidate(clocked, current, answer)
    assert len(checked) == 17


# An output refused, a chain failed, a stop.

BAD = {"extract": '{"new_entities": []}', "select": '{"answer": "maybe"}',
       "decide": '{"events": "none"}', "update": '{"facts": []}'}


def answer_badly(palace, step, times):
    """Answers the step named badly, the given number of times, and every
    other as S3 is answered with no correction resolved."""
    left = [times]

    def answer(task, name):
        if name == step and left[0]:
            left[0] -= 1
            return BAD[task.kind]
        return none_selected(task, name)

    return answer


@pytest.mark.parametrize("step", S3_STEPS)
def test_an_output_invalid_once_and_then_valid_goes_on(
        clocked, uninterrupted, step):
    consolidate(clocked, S1)
    consolidate(clocked, S2)
    consolidation, trace, _ = consolidate(
        clocked, S3, answer_badly(clocked, step, 1))
    assert [name for name, _ in trace] == (
        S3_STEPS[:S3_STEPS.index(step)] + [step]
        + S3_STEPS[S3_STEPS.index(step):])
    assert clocked.consolidation(consolidation)["state"] == "done"
    assert snapshot(clocked) == uninterrupted


@pytest.mark.parametrize("step", S3_STEPS)
def test_an_output_invalid_twice_fails_its_chain_until_it_is_retried(
        clocked, uninterrupted, step):
    consolidate(clocked, S1)
    consolidate(clocked, S2)
    consolidation, trace, _ = consolidate(
        clocked, S3, answer_badly(clocked, step, 2))
    failed = clocked.consolidation(consolidation)
    assert failed["state"] == "failed" and failed["tasks_pending"] == 0
    assert step_name(clocked, failed["failed_task"]) == step
    before = S3_STEPS[:S3_STEPS.index(step)]
    if step.startswith("update"):
        # The other UPDATEs run.
        assert [name for name, _ in trace] == S3_STEPS[:SEGMENTS] + [
            name for update in S3_STEPS[SEGMENTS:]
            for name in [update] * (2 if update == step else 1)]
    else:
        # Nothing that follows it is queued.
        assert [name for name, _ in trace] == before + [step, step]
        assert clocked._query(
            "SELECT count(*) FROM tasks WHERE consolidation = ?",
            (consolidation,)) == [(len(before) + 1,)]
    # The rows already stored stay.
    assert clocked._query("SELECT count(*) FROM episodes")[0][0] >= 9
    clocked.retry_task(failed["failed_task"])
    while (task := clocked.next_task()) is not None:
        clocked.complete_task(task.id, as_output(
            clocked, S3.id, s3_answer(task, step_name(clocked, task.id))))
    assert clocked.consolidation(consolidation)["state"] == "done"
    assert snapshot(clocked) == uninterrupted


@pytest.mark.parametrize("step", S3_STEPS)
def test_a_stop_at_each_step_is_recovered(
        directory, key, uninterrupted, step):
    with MindPalace(directory, key) as palace:
        palace._clock = lambda: NOW
        consolidate(palace, S1)
        consolidate(palace, S2)
        consolidation, _, task = consolidate(palace, S3, none_selected,
                                             until=step)
        # The process stops with the task in flight.
    with MindPalace(directory, key) as palace:
        palace._clock = lambda: NOW
        assert palace.consolidation(consolidation)["state"] == "pending"
        # Opening it touches no running task, which nothing hands out
        # again until recover_tasks.
        other = palace.next_task()
        if not step.startswith("update"):
            assert other is None
        assert other is None or other.id != task.id
        assert palace.recover_tasks() == (1 if other is None else 2)
        while (next_task := palace.next_task()) is not None:
            palace.complete_task(next_task.id, as_output(
                palace, S3.id,
                s3_answer(next_task, step_name(palace, next_task.id))))
        assert palace.consolidation(consolidation)["state"] == "done"
        assert snapshot(palace) == uninterrupted
        assert palace._query("SELECT attempts FROM tasks WHERE id = ?",
                             (task.id,)) == [(0,)]


def test_a_second_begin_consolidation_after_the_whole_run_changes_nothing(
        clocked):
    consolidation, _, _ = consolidate(clocked, S1)
    before = snapshot(clocked), clocked._query("SELECT * FROM tasks")
    assert clocked.begin_consolidation(S1.id) == consolidation
    assert (snapshot(clocked), clocked._query("SELECT * FROM tasks")) == \
        before
