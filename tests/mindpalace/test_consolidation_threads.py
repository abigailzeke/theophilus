"""Consolidations worked by two threads at once, each taking the next task,
holding it a moment, and giving it back: three sessions consolidated in
turn, and two consolidations side by side that change one profile.
Whatever the order the threads ask for tasks in, every task is done once,
every episode, event and profile is written once, and each consolidation
ends done."""

import json
import random
import threading
import time

from session_fixtures import AGENT, S1, S2, S3, USER
from shared_support import at
from consolidation_runner import (
    as_output,
    consolidate,
    fixture,
    message_ids,
    none_selected,
    record,
    step_name,
    task_input,
)

from mindpalace import MindPalace

NOW = at(2026, 12, 10, 23, 0)

THREADS = 2


def work(palace, answer, threads=THREADS, hold=0.004):
    """Takes and answers tasks from several threads at once until none is
    pending and none is running, each task held for a moment of up to hold
    seconds, at random, between taking it and giving it back, so that the
    order the tasks are given back in varies. Gives what any thread
    raised."""
    guard = threading.Lock()
    running = [0]
    raised = []

    def worker():
        try:
            while True:
                with guard:
                    task = palace.next_task()
                    if task is None and not running[0]:
                        return
                    if task is not None:
                        running[0] += 1
                if task is None:
                    time.sleep(hold)
                    continue
                try:
                    output = answer(task)
                    time.sleep(random.uniform(0, hold))
                    palace.complete_task(task.id, output)
                finally:
                    with guard:
                        running[0] -= 1
        except BaseException as error:  # reported by the test
            raised.append(error)

    workers = [threading.Thread(target=worker) for _ in range(threads)]
    for thread in workers:
        thread.start()
    for thread in workers:
        thread.join(timeout=120)
    assert not any(thread.is_alive() for thread in workers)
    return raised


def rows(palace):
    """The record, every row of it but its tasks' times."""
    return {
        "entities": palace._query("SELECT * FROM entities ORDER BY id"),
        "relationships": palace._query(
            "SELECT * FROM relationships ORDER BY id"),
        "episodes": palace._query("SELECT * FROM episodes ORDER BY id"),
        "episode_entities": palace._query(
            "SELECT * FROM episode_entities ORDER BY 1, 2"),
        "events": palace._query("SELECT * FROM events ORDER BY id"),
        "event_changes": palace._query(
            "SELECT * FROM event_changes ORDER BY id"),
        "history": palace._query(
            "SELECT entity, relationship, time, text, event, task FROM "
            "profile_history ORDER BY entity, relationship, id"),
        "tasks": palace._query(
            "SELECT id, kind, state, input, output, parent, consolidation, "
            "attempts, error FROM tasks ORDER BY id"),
    }


def test_one_consolidation_worked_by_two_threads_is_written_once(
        palace, tmp_path, key):
    def by_fixture(session, chosen=None):
        good = fixture(session)

        def answer(task):
            name = step_name(palace, task.id)
            output = chosen(task, name) if chosen is not None else None
            return as_output(palace, session.id,
                             good(task, name) if output is None else output)
        return answer

    palace._clock = lambda: NOW
    for session, chosen in ((S1, None), (S2, None), (S3, none_selected)):
        record(palace, session)
        consolidation = palace.begin_consolidation(session.id)
        assert work(palace, by_fixture(session, chosen)) == []
        assert palace.consolidation(consolidation)["state"] == "done"
    # The same rows as the three run one task at a time.
    work_dir = tmp_path / "alone"
    work_dir.mkdir()
    with MindPalace(work_dir / ".mindpalace", key) as alone:
        alone._clock = lambda: NOW
        for session, chosen in ((S1, None), (S2, None), (S3, none_selected)):
            consolidate(alone, session, chosen)
        assert rows(palace) == rows(alone)


def any_session(palace):
    """An answer to any task of a session of the user's: an episode of each
    message, said in it, with a new place for each segment; an event of
    each episode that changes the user's profile alone, so that each
    consolidation's one UPDATE is of the user's profile; and that
    profile."""
    def answer(task):
        kind, input = task_input(palace, task.id)
        if kind == "extract":
            [(consolidation,)] = palace._query(
                "SELECT consolidation FROM tasks WHERE id = ?", (task.id,))
            place = f"Place {consolidation}-{input['segment']}"
            return json.dumps({
                "new_entities": [{"name": place, "aliases": [],
                                  "index_line": "A place."}],
                "episodes": [{"sentence": f"Jonah Price went to {place}.",
                              "kind": "happening", "entities": [2, place],
                              "message": id, "when": None}
                             for id in message_ids(task.prompt)]})
        if kind == "decide":
            event = task.schema["properties"]["events"]["items"]
            episodes = event["properties"]["episodes"]["items"]["enum"]
            return json.dumps({"events": [
                {"text": f"Jonah Price went out, {episode}.",
                 "episodes": [episode], "entities": [2], "pairs": []}
                for episode in episodes]})
        output = {key: [f"Recorded by task {task.id}."]
                  for key in task.schema["required"] if key != "index_line"}
        return json.dumps(output | {"index_line": "Recorded."})
    return answer


def test_two_consolidations_that_change_one_profile_by_two_threads(palace):
    palace._clock = lambda: NOW
    palace.set_parties(AGENT, USER)
    # One message a segment, so that each session has three.
    palace.set_settings({"segment_tokens": 1})
    for session, day in (("s-a", 7), ("s-b", 8)):
        for minute in range(3):
            palace.record_message(session, at(2026, 12, day, 18, minute),
                                  "user", f"Out again, {minute}.")
    consolidations = [palace.begin_consolidation(session)
                      for session in ("s-a", "s-b")]
    assert work(palace, any_session(palace)) == []
    for consolidation in consolidations:
        assert palace.consolidation(consolidation)["state"] == "done"
    assert palace._query("SELECT DISTINCT state FROM tasks") == [("done",)]
    # Every message an episode, once; every episode in one event; every
    # event of the user's taken in by the user's profile.
    assert palace._query("SELECT count(*), count(DISTINCT sentence) FROM "
                         "episodes") == [(6, 6)]
    assert palace._query("SELECT count(*) FROM episodes WHERE event IS "
                         "NULL") == [(0,)]
    assert palace._query("SELECT count(*) FROM events") == [(6,)]
    assert palace._query("SELECT profile_through FROM entities WHERE id = "
                         "2") == palace._query("SELECT max(id) FROM events")
