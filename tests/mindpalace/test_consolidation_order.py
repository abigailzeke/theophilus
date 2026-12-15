"""The order of a consolidation's tasks, through the door: EXTRACT and
DECIDE for each segment in turn, then every UPDATE at once; an EXTRACT
that stored nothing, a DECIDE with no event, an output refused, and two
consolidations whose chains run side by side. Each task queues what
follows it in the transaction that stores its own output."""

import json

import pytest
from session_fixtures import AGENT, S1, S2, S3, USER, episode
from shared_support import at
from consolidation_runner import (
    as_output,
    consolidate,
    drive,
    fixture,
    listed,
    none_selected,
    record,
    step_name,
    task_input,
)

NOTHING = {"new_entities": [], "episodes": []}

# S3 with its correction an episode like any other, its selection
# answered "none": two segments.
S3_STEPS = ["extract 1", "select 1", "decide 1", "extract 2", "decide 2",
            f"update {USER}", "update Marta Kovač",
            f"update {USER} & Fenwick", f"update {USER} & Marta Kovač"]


def parents(palace, consolidation):
    """Each task of a consolidation by its name, with its parent's."""
    rows = palace._query("SELECT id, parent FROM tasks "
                         "WHERE consolidation = ? ORDER BY id",
                         (consolidation,))
    names = {id: step_name(palace, id) for id, _ in rows}
    return [(names[id], names.get(parent)) for id, parent in rows]


def test_one_segment_runs_extract_then_decide_then_every_update(palace):
    _, trace, _ = consolidate(palace, S1)
    assert trace == [
        ("extract 1", "pending"), ("decide 1", "pending"),
        (f"update {USER}", "pending"),
        (f"update {USER} & Fenwick", "done")]


def test_several_segments_run_each_extract_and_decide_in_turn(palace):
    consolidate(palace, S1)
    consolidate(palace, S2)
    consolidation, trace, _ = consolidate(palace, S3, none_selected)
    assert trace == [(name, "pending") for name in S3_STEPS[:-1]] + [
        (S3_STEPS[-1], "done")]
    assert parents(palace, consolidation) == [
        ("extract 1", None), ("select 1", "extract 1"),
        ("decide 1", "select 1"), ("extract 2", "decide 1"),
        ("decide 2", "extract 2"),
        *[(name, "decide 2") for name in S3_STEPS[5:]]]
    assert palace._query("SELECT DISTINCT state FROM tasks") == [("done",)]


def test_the_state_at_each_step(palace):
    record(palace, S1)
    consolidation = palace.begin_consolidation(S1.id)
    answer = fixture(S1)

    def state():
        found = palace.consolidation(consolidation)
        return (found["state"], found["tasks_done"], found["tasks_pending"])

    seen = [state()]
    while (task := palace.next_task()) is not None:
        seen.append(state())  # running counts as pending
        palace.complete_task(task.id, as_output(
            palace, S1.id, answer(task, step_name(palace, task.id))))
        seen.append(state())
    assert seen == [
        ("pending", 0, 1),
        ("pending", 0, 1), ("pending", 1, 1),  # extract
        ("pending", 1, 1), ("pending", 2, 2),  # decide, two updates queued
        ("pending", 2, 2), ("pending", 3, 1),  # update of the user
        ("pending", 3, 1), ("done", 4, 0),  # update of the pair
    ]
    assert palace.consolidation(consolidation)["failed_task"] is None


def test_the_updates_are_queued_at_once_entities_first_then_relationships(
        palace):
    consolidate(palace, S1)
    consolidate(palace, S2)
    consolidation, _, task = consolidate(palace, S3, none_selected,
                                         until=f"update {USER}")
    decide = palace._query("SELECT parent FROM tasks WHERE id = ?",
                           (task.id,))[0][0]
    queued = palace._query("SELECT id FROM tasks WHERE parent = ? "
                           "ORDER BY id", (decide,))
    # Each through the last event of the consolidation that changed it,
    # by id: the user's profile was changed by events 4 and 5.
    assert [task_input(palace, id)[1] for (id,) in queued] == [
        {"entity": 2, "through": 5}, {"entity": 4, "through": 6},
        {"relationship": 2, "through": 4},
        {"relationship": 3, "through": 6}]
    assert [listed(palace, id)["state"] for (id,) in queued] == [
        "running", "pending", "pending", "pending"]
    assert palace.consolidation(consolidation)["tasks_pending"] == 4


def two_segments(palace):
    """A session cut in two, each segment one message."""
    palace.set_parties(AGENT, USER)
    for minute, text in enumerate(("I hurt my knee running. " * 20,
                                   "Lovely weather today. " * 20)):
        palace.record_message("s-1", at(2026, 12, 7, 18, minute), "user",
                              text)
    palace.set_settings({"segment_tokens": 150})
    return palace.begin_consolidation("s-1")


KNEE = {"new_entities": [], "episodes": [
    episode("Jonah Price hurt his knee running.", [2], 1)]}

KNEE_EVENT = {"events": [{"text": "Jonah Price hurt his knee running.",
                          "episodes": [1], "entities": [2], "pairs": []}]}

PROFILE = {"facts": [], "state": ["Jonah Price hurt his knee."],
           "essence": [], "index_line": "A runner."}


def test_an_extract_that_stored_nothing_goes_on_to_the_next_segment(
        palace):
    consolidation = two_segments(palace)
    trace, _ = drive(palace, consolidation, lambda task, name: {
        "extract 1": NOTHING,
        "extract 2": {"new_entities": [], "episodes": [episode(
            "The weather is lovely where Jonah Price is.", [2], 2)]},
        "decide 2": {"events": []}}[name])
    assert [name for name, _ in trace] == [
        "extract 1", "extract 2", "decide 2"]
    assert parents(palace, consolidation) == [
        ("extract 1", None), ("extract 2", "extract 1"),
        ("decide 2", "extract 2")]
    assert palace.consolidation(consolidation)["state"] == "done"


def test_a_last_extract_that_stored_nothing_queues_the_updates(palace):
    consolidation = two_segments(palace)
    trace, _ = drive(palace, consolidation, lambda task, name: {
        "extract 1": KNEE, "decide 1": KNEE_EVENT, "extract 2": NOTHING,
        f"update {USER}": PROFILE}[name])
    assert trace == [("extract 1", "pending"), ("decide 1", "pending"),
                     ("extract 2", "pending"), (f"update {USER}", "done")]
    assert parents(palace, consolidation)[-1] == (f"update {USER}",
                                                  "extract 2")


def test_a_decide_with_no_event_goes_on_and_queues_no_update_of_its_own(
        palace):
    consolidation = two_segments(palace)
    trace, _ = drive(palace, consolidation, lambda task, name: {
        "extract 1": KNEE, "decide 1": {"events": []},
        "extract 2": NOTHING}[name])
    assert [name for name, _ in trace] == [
        "extract 1", "decide 1", "extract 2"]
    assert palace.consolidation(consolidation) == {
        "state": "done", "failed_task": None, "tasks_done": 3,
        "tasks_pending": 0}


def test_a_session_of_nothing_worth_an_episode_is_one_task(palace):
    consolidation = two_segments(palace)
    palace.set_settings({"segment_tokens": 15_000})
    trace, _ = drive(palace, consolidation, lambda task, name: NOTHING)
    # Its segments were fixed when it began, at two.
    assert trace == [("extract 1", "pending"), ("extract 2", "done")]


@pytest.mark.parametrize("step, bad", [
    ("extract 1", '{"new_entities": []}'),
    ("decide 1", '{"events": "none"}'),
], ids=["extract", "decide"])
def test_an_output_refused_queues_nothing(palace, step, bad):
    consolidation, _, task = consolidate(palace, S1, until=step)
    before = palace._query("SELECT id FROM tasks")
    assert palace.complete_task(task.id, bad) is False
    assert palace._query("SELECT id FROM tasks") == before
    assert listed(palace, task.id)["state"] == "pending"
    assert palace.consolidation(consolidation)["state"] == "pending"


@pytest.mark.parametrize("step", ["extract 1", "decide 1"])
def test_a_task_refused_twice_stops_its_chain_until_it_is_retried(
        palace, step):
    bad = {"extract": '{"new_entities": []}', "decide": '{"events": 1}'}
    consolidation, trace, _ = consolidate(
        palace, S1, lambda task, name: bad[task.kind] if name == step
        else None, until=None)
    failed = palace.consolidation(consolidation)
    assert (failed["state"], failed["tasks_pending"]) == ("failed", 0)
    assert step_name(palace, failed["failed_task"]) == step
    assert [name for name, _ in trace][-2:] == [step, step]
    assert palace.next_task() is None
    palace.retry_task(failed["failed_task"])
    trace, _ = drive(palace, consolidation, fixture(S1), S1.id)
    assert trace[0][0] == step
    assert trace[-1] == (f"update {USER} & Fenwick", "done")


def test_two_consolidations_side_by_side_keep_their_own_chains(palace):
    record(palace, S1)
    record(palace, S2)
    s1 = palace.begin_consolidation(S1.id)
    s2 = palace.begin_consolidation(S2.id)
    sessions = {s1: S1, s2: S2}
    taken = []
    while (task := palace.next_task()) is not None:
        consolidation = listed(palace, task.id)["consolidation"]
        session = sessions[consolidation]
        name = step_name(palace, task.id)
        taken.append((session.id, name))
        palace.complete_task(task.id, as_output(
            palace, session.id, fixture(session)(task, name)))
    # Oldest first, across the two.
    assert taken == [
        ("s-1", "extract 1"), ("s-2", "extract 1"), ("s-1", "decide 1"),
        ("s-2", "decide 1"), ("s-1", f"update {USER}"),
        ("s-1", f"update {USER} & Fenwick"), ("s-2", "update Marta Kovač"),
        ("s-2", f"update {USER} & Marta Kovač")]
    for consolidation in (s1, s2):
        assert palace.consolidation(consolidation)["state"] == "done"
        rows = palace._query("SELECT parent FROM tasks "
                             "WHERE consolidation = ? AND parent IS NOT NULL",
                             (consolidation,))
        assert {listed(palace, parent)["consolidation"]
                for (parent,) in rows} == {consolidation}


def test_a_follower_is_queued_in_the_transaction_of_its_parents_output(
        palace):
    # Its output stored, the EXTRACT is done and its DECIDE pending, in
    # one call; nothing in between is seen.
    consolidation, _, task = consolidate(palace, S1, until="extract 1")
    assert palace.tasks("pending") == []
    palace.complete_task(task.id, as_output(palace, S1.id, S1.extract[0]))
    [done] = palace.tasks("done")
    [pending] = palace.tasks("pending")
    assert (done["id"], pending["kind"]) == (task.id, "decide")
    assert json.loads(palace._query(
        "SELECT output FROM tasks WHERE id = ?", (task.id,))[0][0]) == \
        as_output_json(palace, S1.extract[0])


def as_output_json(palace, output):
    return json.loads(as_output(palace, S1.id, output))
