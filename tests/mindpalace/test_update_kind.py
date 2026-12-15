"""UPDATE through the door: what it is given, each profile's limit, what a
valid output stores with the profile's history, each rule of its check,
and an UPDATE that fails, waits, or finds its events taken in by
another before it is built."""

import json

import jsonschema
import pytest
from session_fixtures import (
    AGENT,
    BAD_UPDATE,
    S1,
    S1_MARKET_WITH_QUILL,
    S2,
    S3,
    USER,
    Ent,
    Ep,
    Pair,
    episode,
)
from shared_support import at
from consolidation_runner import (
    beside,
    consolidate,
    listed,
    no_words_in_the_error,
    none_selected,
    reasons,
    section,
    step_name,
    task_input,
)
from door_support import calls_to

from mindpalace.logic.update import last_included, written_out
from mindpalace.prompts import render
from mindpalace.store.port import Owner

NOW = at(2026, 12, 10, 23, 0)

STAMP = "2026-12-10T23:00:00.000+08:00"


@pytest.fixture
def clocked(palace):
    palace._clock = lambda: NOW
    return palace


@pytest.fixture
def running(clocked):
    """S1 consolidated as far as its UPDATE of the user's profile."""
    consolidation, _, task = consolidate(clocked, S1,
                                         until=f"update {USER}")
    return consolidation, task


def plain(name):
    """A valid profile for any owner, by the step's name."""
    output = {"facts": ["Recorded."], "state": [], "essence": [],
              "index_line": "Recorded."}
    if " & " in name:
        output["for_each_other"] = []
    return output


def profile_row(palace, table, id):
    return palace._query(
        f"SELECT profile, profile_time, profile_through, index_line, "
        f"profile_task FROM {table} WHERE id = ?", (id,))[0]


def history(palace, column, id):
    return palace._query(
        f"SELECT time, text, event, task FROM profile_history "
        f"WHERE {column} = ? ORDER BY id", (id,))


# What it is given.

def test_it_is_given_the_subject_the_profile_its_new_events_and_its_limit(
        palace, running):
    _, task = running
    assert task.prompt == render(
        "update",
        subject="An entity: Jonah Price [2], the user\nIndex line: "
                "(none yet)",
        profile="(Empty: nothing has been recorded in this profile yet.)",
        events='<event id="1" time="March 2026">\n'
               "Jonah Price moved to Fenwick in March 2026.\n</event>",
        limit_characters="16,000", limit_tokens="4,000")
    assert "must fit within 16,000 characters, which is 4,000 tokens" in \
        task.prompt
    assert task.prompt.endswith("stay within 16,000 characters, and infer "
                                "nothing: no cause, connection or "
                                "prediction that no event states.\n")


def test_a_relationships_subject_names_its_two_entities(palace, running):
    _, task = running
    palace.complete_task(task.id, json.dumps(S1.update[USER]))
    pair = palace.next_task()
    assert section(pair.prompt, "subject") == (
        "A relationship: between Jonah Price [2] and Fenwick [3]\n"
        "Index line: (none yet)")
    assert "within 8,000 characters, which is 2,000 tokens" in pair.prompt
    assert pair.schema["required"] == [
        "facts", "state", "essence", "for_each_other", "index_line"]
    assert task.schema["required"] == [
        "facts", "state", "essence", "index_line"]
    for schema, output in ((task.schema, S1.update[USER]),
                           (pair.schema, S1.update[f"{USER} & Fenwick"])):
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.validate(output, schema)


def test_an_entitys_other_names_and_index_line_are_in_its_subject(
        clocked):
    consolidate(clocked, S1)
    _, _, task = consolidate(clocked, S2, until="update Marta Kovač")
    assert section(task.prompt, "subject") == (
        "An entity: Marta Kovač [4] (also: Marta)\nIndex line: Jonah "
        "Price's neighbour at number 12, who runs the bakery on Mill Lane.")


def test_a_partys_name_stays_on_the_line_of_its_subject(clocked):
    clocked.set_parties(AGENT, "Jonah \t Price")
    clocked.record_message("s-1", at(2026, 12, 7, 18), "user", "Hello.")
    clocked.begin_consolidation("s-1")
    task = clocked.next_task()
    clocked.complete_task(task.id, json.dumps({
        "new_entities": [], "episodes": [
            episode("Jonah Price greeted Quill.", [2, 1], 1)]}))
    task = clocked.next_task()
    clocked.complete_task(task.id, json.dumps({"events": [
        {"text": "Jonah Price greeted Quill.", "episodes": [1],
         "entities": [2], "pairs": [[1, 2]]}]}))
    entity = clocked.next_task()
    assert section(entity.prompt, "subject") == (
        "An entity: Jonah Price [2], the user\nIndex line: (none yet)")
    clocked.complete_task(entity.id, json.dumps(plain("entity")))
    pair = clocked.next_task()
    assert section(pair.prompt, "subject") == (
        "A relationship: between Quill [1] and Jonah Price [2], the agent "
        "and the user\nIndex line: (none yet)")


def test_an_existing_profile_and_index_line_are_given_as_they_stand(
        clocked):
    # S2 changes no profile of the user's, so S3 is the next to.
    consolidate(clocked, S1)
    consolidate(clocked, S2)
    _, _, task = consolidate(clocked, S3, none_selected,
                             until=f"update {USER}")
    [(profile, line)] = clocked._query(
        "SELECT profile, index_line FROM entities WHERE id = 2")
    assert profile == written_out(S1.update[USER], relationship=False)
    assert section(task.prompt, "profile") == profile
    assert section(task.prompt, "subject").endswith(f"Index line: {line}")
    # Only the events after the last the profile includes, in the order
    # they happened.
    assert section(task.prompt, "events") == (
        '<event id="4" time="February 2026">\n'
        "Jonah Price moved to Fenwick in February 2026, not in March 2026 "
        "as recorded before.\n</event>\n\n"
        '<event id="5" time="Thursday 10 December 2026, 20:40">\n'
        "Jonah Price starts a pottery course at the community hall on 9 "
        "January 2027.\n</event>")


def limits(palace):
    """The limit in each UPDATE's prompt, by its step, for S1 with an event
    that changes the agent's profile and the parties' relationship too."""
    found = {}

    def answer(task, name):
        if name == "extract 1":
            return S1_MARKET_WITH_QUILL
        if name == "decide 1":
            return {"events": S1.decide[0]["events"] + [
                {"text": "Jonah Price took up Quill's idea of the "
                         "Saturday market.",
                 "episodes": [Ep("try the Saturday market")],
                 "entities": [Ent(AGENT)], "pairs": [Pair(AGENT, USER)]}]}
        if name.startswith("update"):
            found[name] = task.prompt.split("must fit within ")[1].split(
                " characters")[0]
            return plain(name)
        return None

    consolidate(palace, S1, answer=answer)
    return found


def test_each_profile_has_its_limit(palace):
    assert limits(palace) == {
        "update Quill": "16,000",
        f"update {USER}": "16,000",
        f"update Quill & {USER}": "24,000",
        f"update {USER} & Fenwick": "8,000",
    }


def test_the_limits_are_settings(palace):
    palace.set_settings({"agent_profile_tokens": 100,
                         "user_profile_tokens": 200,
                         "parties_profile_tokens": 300,
                         "profile_tokens": 50})
    assert limits(palace) == {
        "update Quill": "400",
        f"update {USER}": "800",
        f"update Quill & {USER}": "1,200",
        f"update {USER} & Fenwick": "200",
    }


# What a valid output stores.

def test_a_valid_output_stores_the_profile_its_history_and_its_last_event(
        palace, running):
    _, task = running
    assert palace.complete_task(task.id,
                                json.dumps(S1.update[USER])) is True
    text = written_out(S1.update[USER], relationship=False)
    assert text == ("## Facts\n\n- Jonah Price moved to Fenwick in March "
                    "2026.\n\n## State\n\nNothing recorded.\n\n## Essence"
                    "\n\nNothing recorded.")
    assert profile_row(palace, "entities", 2) == (
        text, STAMP, 1, "Jonah Price, who moved to Fenwick in March 2026.",
        task.id)
    # The empty profile before it, which no task wrote.
    assert history(palace, "entity", 2) == [(STAMP, "", 1, None)]
    assert palace._query("SELECT relationship FROM profile_history") == [
        (None,)]


def test_each_change_keeps_the_profile_before_it(clocked):
    first, _, _ = consolidate(clocked, S1)
    consolidate(clocked, S2)
    consolidate(clocked, S3, none_selected)
    [s1_update] = [row["id"] for row in clocked.tasks()
                   if row["consolidation"] == first
                   and step_name(clocked, row["id"]) == f"update {USER}"]
    # S2 changes no profile of the user's.
    assert history(clocked, "entity", 2) == [
        (STAMP, "", 1, None),
        (STAMP, written_out(S1.update[USER], False), 5, s1_update)]
    assert clocked._query("SELECT profile, profile_through FROM entities "
                          "WHERE id = 2") == [
        (written_out(S3.update[USER], False), 5)]
    assert clocked._query("SELECT profile, profile_through FROM "
                          "relationships WHERE id = 3") == [
        (written_out(S3.update[f"{USER} & Marta Kovač"], True), 6)]


def test_a_relationships_profile_has_its_fourth_part(palace, running):
    _, task = running
    palace.complete_task(task.id, json.dumps(S1.update[USER]))
    pair = palace.next_task()
    output = dict(S1.update[f"{USER} & Fenwick"])
    output["for_each_other"] = ["Fenwick has a market on Saturdays."]
    assert palace.complete_task(pair.id, json.dumps(output)) is True
    assert profile_row(palace, "relationships", 2)[0].endswith(
        "## What each does for the other\n\n- Fenwick has a market on "
        "Saturdays.")


def test_statements_are_stored_trimmed_a_line_each(palace, running):
    _, task = running
    output = S1.update[USER] | {"state": ["  Busy.  ", "Tired.\t"],
                                "index_line": "  Jonah Price. "}
    assert palace.complete_task(task.id, json.dumps(output)) is True
    profile, _, _, line, _ = profile_row(palace, "entities", 2)
    assert "## State\n\n- Busy.\n- Tired.\n\n## Essence" in profile
    assert line == "Jonah Price."


# Each rule of the check, with its reason.

@pytest.mark.parametrize("output, reason", BAD_UPDATE.values(),
                         ids=BAD_UPDATE)
def test_an_invalid_output_is_refused_with_its_reason(
        palace, running, output, reason):
    _, task = running
    before = palace._query("SELECT * FROM entities"), palace._query(
        "SELECT * FROM profile_history")
    assert palace.complete_task(task.id, json.dumps(output)) is False
    found = reasons(palace, task.id)
    assert any(reason in found_reason for found_reason in found), found
    assert listed(palace, task.id)["attempts"] == 1
    assert (palace._query("SELECT * FROM entities"),
            palace._query("SELECT * FROM profile_history")) == before
    no_words_in_the_error(palace, task.id, output)


def test_a_relationships_profile_without_its_fourth_part_is_refused(
        palace, running):
    _, task = running
    palace.complete_task(task.id, json.dumps(S1.update[USER]))
    pair = palace.next_task()
    output = dict(S1.update[f"{USER} & Fenwick"])
    del output["for_each_other"]
    assert palace.complete_task(pair.id, json.dumps(output)) is False
    assert reasons(palace, pair.id) == [
        'the output is missing "for_each_other"']


@pytest.mark.parametrize("over, valid", [(0, True), (1, False)])
def test_a_profile_may_fill_its_limit_exactly(palace, over, valid):
    palace.set_settings({"profile_tokens": 100})
    _, _, task = consolidate(palace, S1, until=f"update {USER} & Fenwick")
    shape = {"facts": ["x"], "state": [], "essence": [],
             "for_each_other": [], "index_line": "Fenwick."}
    room = 400 - len(written_out(shape, relationship=True)) + 1
    shape["facts"] = ["x" * (room + over)]
    assert len(written_out(shape, True)) == 400 + over
    assert palace.complete_task(task.id, json.dumps(shape)) is valid
    if not valid:
        assert reasons(palace, task.id) == [
            "the profile, written out, is 401 characters, over its limit "
            "of 400; condense it as the prompt says, keeping every fact"]


# An UPDATE that fails, or waits.

def fail_twice(palace, session, name):
    """Consolidates a session with the step named answered badly twice."""
    return consolidate(palace, session, answer=lambda task, step: (
        '{"facts": []}' if step == name else None))


def test_a_failed_update_leaves_the_others_stored_and_its_events_waiting(
        clocked):
    consolidate(clocked, S1)
    consolidation, trace, _ = fail_twice(clocked, S2, "update Marta Kovač")
    assert [name for name, _ in trace] == [
        "extract 1", "decide 1", "update Marta Kovač", "update Marta Kovač",
        f"update {USER} & Marta Kovač"]
    failed = clocked.consolidation(consolidation)
    assert failed["state"] == "failed"
    assert step_name(clocked, failed["failed_task"]) == "update Marta Kovač"
    # The profile is as EXTRACT made it: empty, and including no event.
    assert profile_row(clocked, "entities", 4)[:3] == ("", None, None)
    assert profile_row(clocked, "relationships", 3)[0] == written_out(
        S2.update[f"{USER} & Marta Kovač"], True)
    assert profile_row(clocked, "relationships", 3)[2] == 2
    # retry_task repeats it, and its events are taken in.
    clocked.retry_task(failed["failed_task"])
    task = clocked.next_task()
    assert task.id == failed["failed_task"] and task.attempt == 1
    clocked.complete_task(task.id, json.dumps(S2.update["Marta Kovač"]))
    assert profile_row(clocked, "entities", 4)[2] == 3
    assert clocked.consolidation(consolidation)["state"] == "done"


def test_waiting_events_are_taken_in_by_the_next_update_of_their_profile(
        clocked):
    consolidate(clocked, S1)
    s2, _, _ = fail_twice(clocked, S2, "update Marta Kovač")
    _, _, task = consolidate(clocked, S3, none_selected,
                             until="update Marta Kovač")
    events = section(task.prompt, "events")
    assert [line.split('"')[1] for line in events.splitlines()
            if line.startswith("<event")] == ["2", "3", "6"]
    clocked.complete_task(task.id, json.dumps(S3.update["Marta Kovač"]))
    assert profile_row(clocked, "entities", 4)[2] == 6
    # The failed UPDATE, repeated, has nothing left to do: it is done with
    # no call made.
    failed = clocked.consolidation(s2)["failed_task"]
    clocked.retry_task(failed)
    while (task := clocked.next_task()) is not None:
        assert task.id != failed
        clocked.complete_task(task.id, json.dumps(
            S3.update[step_name(clocked, task.id).partition(" ")[2]]))
    assert (listed(clocked, failed)["state"],
            listed(clocked, failed)["error"]) == ("done", None)
    assert clocked._query("SELECT output FROM tasks WHERE id = ?",
                          (failed,)) == [(None,)]
    assert clocked.consolidation(s2)["state"] == "done"
    assert len(history(clocked, "entity", 4)) == 1


def test_an_update_takes_in_no_event_written_after_its_consolidations(
        clocked):
    # S2's UPDATE of Marta Kovač fails, and S3 then writes an event for the
    # same profile; repeated, S2's UPDATE takes in S2's events alone.
    consolidate(clocked, S1)
    s2, _, _ = fail_twice(clocked, S2, "update Marta Kovač")
    _, _, s3_update = consolidate(clocked, S3, none_selected,
                                  until="update Marta Kovač")
    clocked.release_task(s3_update.id, "stopping")
    failed = clocked.consolidation(s2)["failed_task"]
    assert task_input(clocked, failed)[1] == {"entity": 4, "through": 3}
    clocked.retry_task(failed)
    task = clocked.next_task()
    assert task.id == failed
    assert section(task.prompt, "events") == (
        '<event id="2" time="Tuesday 8 December 2026">\n'
        "Jonah Price met his neighbour Marta Kovač, who lives at number 12, "
        "on 8 December 2026, and she brought a loaf round.\n</event>\n\n"
        '<event id="3" time="Tuesday 8 December 2026, 19:45">\n'
        "Marta Kovač runs the bakery on Mill Lane.\n"
        "</event>")
    clocked.complete_task(task.id, json.dumps(S2.update["Marta Kovač"]))
    assert profile_row(clocked, "entities", 4)[2] == 3
    # S3's, taken again, takes in the one event left.
    again = clocked.next_task()
    assert again.id == s3_update.id
    assert [line.split('"')[1] for line in section(
        again.prompt, "events").splitlines()
        if line.startswith("<event")] == ["6"]


def test_an_update_of_no_consolidation_reads_none_and_takes_in_its_events(
        clocked, key, monkeypatch):
    # S1's UPDATE of the user's profile fails twice. One of no
    # consolidation, as the day's pass queues one, is queued round the
    # door, through S1's event: it is built, checked and stored without
    # asking for any consolidation's tasks.
    fail_twice(clocked, S1, f"update {USER}")
    with beside(clocked, key) as unit:
        free = unit.add_task("update", {"entity": 2, "through": 1}, NOW)
    asked = calls_to(monkeypatch, "task_ids")
    task = clocked.next_task()
    assert task.id == free
    assert section(task.prompt, "events") == (
        '<event id="1" time="March 2026">\n'
        "Jonah Price moved to Fenwick in March 2026.\n</event>")
    assert "<corrections>" not in task.prompt
    assert clocked.complete_task(task.id, json.dumps(S1.update[USER]))
    assert asked == []
    assert listed(clocked, free)["consolidation"] is None
    assert profile_row(clocked, "entities", 2)[2:] == (
        1, S1.update[USER]["index_line"], free)


def test_an_update_that_finds_no_new_event_when_it_stores_fails_closed(
        palace, key, running):
    # One task at a time runs, so no other task can take in its events
    # between its prompt and its answer; written round the door, the
    # profile already includes them, and the UPDATE stores nothing.
    consolidation, task = running
    with beside(palace, key) as unit:
        unit.write_profile(Owner("entity", 2), "Written elsewhere.",
                           "Jonah Price.", NOW, 1, task.id)
    stored = profile_row(palace, "entities", 2)
    assert palace.complete_task(task.id,
                                json.dumps(S1.update[USER])) is False
    assert profile_row(palace, "entities", 2) == stored
    row = listed(palace, task.id)
    assert (row["state"], row["attempts"], row["error"]) == (
        "failed", 0, "the output could not be stored: KindError: the "
        "profile's new events were taken in by another task after this "
        "prompt was built")
    assert palace.consolidation(consolidation)["failed_task"] == task.id


# The last event a profile includes.

@pytest.mark.parametrize("taken, held, last", [
    ([5, 3, 8], 2, 8),
    ([4], None, 4),
    ([], 6, 6),
    ([], None, None),
], ids=["the latest taken", "the first", "none taken",
        "no event ever"])
def test_the_last_event_a_profile_includes(taken, held, last):
    assert last_included(taken, held) == last


@pytest.mark.parametrize("owner", [{"entity": 2}, {"relationship": 1}],
                         ids=["an entity", "a relationship"])
def test_an_update_naming_a_pattern_step_with_nothing_of_its_owner_is_unneeded(
        clocked, key, owner):
    # Queued round the door: a pattern step queues an UPDATE only for an
    # entity whose patterns it changed, and a relationship has no
    # patterns. With no new event either, there is nothing to take in.
    consolidate(clocked, S1)
    with beside(clocked, key) as unit:
        step = unit.add_task("pattern", {"period": "week:20261207",
                                         "up_to": "week"}, NOW)
        free = unit.add_task("update", owner | {"through": None,
                                                "patterns": step}, NOW)
        unit.save_task(step, state="done", attempts=0, output=None,
                       error=None, reasons=None, usage=None, started=None,
                       finished=NOW)
    assert clocked.next_task() is None
    row = listed(clocked, free)
    assert (row["state"], row["attempts"], row["started"]) == ("done", 0,
                                                               None)
