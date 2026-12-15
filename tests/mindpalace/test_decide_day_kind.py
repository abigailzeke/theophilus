"""DECIDE (day), the day's pass, through the door: what its prompt gives,
what its schema takes, what a valid output stores and what it queues
after it, and every rule its output is checked by, with its reason. The
day is day_pass_support.py's, its two sessions consolidated by the runner,
and every other row is written by a consolidation too; no model is
called."""

import json
import re
from datetime import date

import jsonschema
import pytest
from session_fixtures import USER, Ep, Ev
from shared_support import at
from consolidation_runner import beside, listed, reasons, resolve, section
from day_pass_support import ADA, DAY, FOUND, pass_running, the_day
from rollup_support import Dated, Said, clock, joined, written

from mindpalace.prompts import render

STAMP = "2026-12-14T{}:00.000+01:00"


@pytest.fixture
def running(palace):
    """The fixture day consolidated, and its pass running."""
    the_day(palace)
    return pass_running(palace)


def sent(palace, value):
    """An output with its markers made ids, as JSON."""
    return json.dumps(resolve(palace, None, value), ensure_ascii=False)


def events(palace):
    return palace._query(
        "SELECT id, starts, ends, period_kind, period_first_day, text, task, "
        "replaces, replaced_by FROM events ORDER BY id")


def joins(palace):
    return dict(palace._query("SELECT id, event FROM episodes"))


def changes(palace):
    return palace._query("SELECT event, entity, relationship "
                         "FROM event_changes ORDER BY id")


def queued_after(palace, task):
    """The tasks queued after a task, each by its kind, its input, its
    parent and its consolidation."""
    return [(kind, json.loads(input), parent, consolidation)
            for kind, input, parent, consolidation in palace._query(
                "SELECT kind, input, parent, consolidation FROM tasks "
                "WHERE id > ? ORDER BY id", (task,))]


def record(palace):
    """What a refused output must leave as it was: every event, every
    episode's event, every change, every relationship and every task but
    the one refused."""
    return (events(palace), joins(palace), changes(palace),
            palace._query("SELECT * FROM relationships"),
            palace._query("SELECT id, kind, input FROM tasks"))


# What it is given.

def test_it_is_given_the_day_its_episodes_of_no_event_its_events_and_profiles(
        palace, running):
    prompt = running.prompt
    assert section(prompt, "period") == (
        "Monday 14 December 2026, from 04:00 that day until 04:00 on Tuesday "
        "15 December 2026")
    # Its episodes that joined no event, in the order they happened; not
    # the entry's, which joined its event, nor Quill's claim.
    given = section(prompt, "episodes")
    assert re.findall(r'<episode id="(\d+)" time="[^"]+, (\d\d:\d\d)"',
                      given) == [("1", "07:40"), ("4", "07:43"),
                                 ("5", "19:30"), ("6", "19:30"),
                                 ("7", "19:33")]
    assert given.startswith(
        '<episode id="1" time="Monday 14 December 2026, 07:40" '
        'kind="happening" concerns="Jonah Price [2]">\n'
        "Jonah Price's left knee hurt on his morning run.\n</episode>")
    assert ('<episode id="7" time="Monday 14 December 2026, 19:33" '
            'kind="happening" concerns="Jonah Price [2], Ada Lind [3]">\n'
            "Ada Lind ran with Jonah Price after work.\n</episode>") in given
    assert "has entered the Fenwick 10k" not in given
    # Its events, each with the profiles it changed.
    assert section(prompt, "events") == (
        '<event id="1" time="Monday 14 December 2026, 07:40" '
        'changes="Jonah Price [2]">\n'
        "Jonah Price has entered the Fenwick 10k on 7 March 2027.\n</event>")
    # The profiles of the entities they concern, the parties marked, and
    # of the relationships among them; Ada Lind and Jonah Price have none
    # yet. Quill was concerned by his claim alone.
    profiles = section(prompt, "profiles")
    assert re.findall(r"<profile ([^>]*)>", profiles) == [
        'entity="2" name="Jonah Price" role="the user"',
        'entity="3" name="Ada Lind"']
    assert "- As of 14 December 2026, Jonah Price has entered the Fenwick " \
        "10k on 7 March 2027." in profiles
    assert section(prompt, "user") == "Jonah Price\nQuill"
    assert prompt.endswith("Record only what the episodes state, and infer "
                           "nothing: no cause, connection or prediction "
                           "that no episode states.\n")


def test_the_prompt_is_its_template_with_the_days_rows(palace, running):
    assert running.prompt == render(
        "decide_day",
        period=section(running.prompt, "period"),
        episodes=section(running.prompt, "episodes"),
        events=section(running.prompt, "events"),
        profiles=section(running.prompt, "profiles"),
        user="Jonah Price\nQuill")


def test_its_day_alone_is_given_and_no_row_replaced(palace):
    written(palace,
            Said("Jonah Price ate soup.", at(2026, 12, 14, 12)),
            Said("Jonah Price ate stew, not soup.", at(2026, 12, 14, 12, 1),
                 kind="correction"),
            Said("Jonah Price swam in the lido.", at(2026, 12, 14, 18)),
            Said("Jonah Price swam again.", at(2026, 12, 15, 18)),
            Dated("Jonah Price walked the canal path.",
                  {"from": "2026-12-12", "to": "2026-12-13"},
                  told=at(2026, 12, 14, 19)),
            replacing={"Jonah Price ate stew, not soup.":
                       "Jonah Price ate soup."})
    clock(palace, 2026, 12, 16, 12)
    assert palace.request_rollup("day") == 4
    task = palace.next_task()
    assert task.kind == "decide_day"
    given = section(task.prompt, "episodes")
    assert re.findall(r"\n(.*)\n</episode>", given) == [
        "Jonah Price ate stew, not soup.", "Jonah Price swam in the lido."]
    assert section(task.prompt, "events") == "(None.)"
    assert "canal path" not in task.prompt
    assert "swam again" not in task.prompt


# Its schema.

def test_the_schema_takes_what_its_check_takes(palace, running):
    good = resolve(palace, None, FOUND)
    jsonschema.validate(good, running.schema)
    jsonschema.validate({"events": [], "joins": []}, running.schema)
    for bad in (
            {"events": []},
            good | {"notes": "Hi."},
            {"events": [good["events"][0] | {"episodes": [1]}], "joins": []},
            {"events": [good["events"][0] | {"replaces": 1}], "joins": []},
            {"events": [good["events"][0] | {"episodes": [1, 2]}],
             "joins": []},
            {"events": [], "joins": [{"episode": 6, "event": 2}]},
            {"events": [], "joins": [{"episode": 6, "event": 1,
                                      "replaces": 1}]}):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(bad, running.schema)
    assert "replaces" not in json.dumps(running.schema)
    assert palace.complete_task(running.id, json.dumps(good)) is True


def test_a_day_with_no_event_takes_no_join_and_one_episode_no_event(palace):
    written(palace,
            Said("Jonah Price sang.", at(2026, 12, 14, 9)),
            Said("Jonah Price swam.", at(2026, 12, 14, 18)),
            Said("Jonah Price packed the van.", at(2026, 12, 15, 8)),
            Said("Jonah Price drove to York.", at(2026, 12, 15, 9)),
            Said("Jonah Price waved to Marta.", at(2026, 12, 15, 10)),
            events=[joined("Jonah Price moved to York.",
                           "Jonah Price packed the van.",
                           "Jonah Price drove to York.")])
    clock(palace, 2026, 12, 16, 12)
    assert palace.request_rollup("day") == 4
    monday = palace.next_task()
    assert monday.schema["properties"]["joins"] == {"type": "array",
                                                    "maxItems": 0}
    assert palace.complete_task(monday.id, '{"events": [], "joins": []}')
    tuesday = palace.next_task()
    assert tuesday.kind == "decide_day"
    assert tuesday.schema["properties"]["events"] == {"type": "array",
                                                      "maxItems": 0}
    assert tuesday.schema["properties"]["joins"]["items"]["properties"][
        "event"] == {"type": "integer", "enum": [1]}


# What it stores, and what it queues.

def test_a_further_event_takes_the_range_of_its_latest_episode(palace,
                                                               running):
    assert palace.complete_task(running.id, sent(palace, FOUND)) is True
    # The knee's by its stairs at 19:30, after the run at 07:40; the
    # runs' by the run after work; each of its day, and written by the
    # pass.
    assert events(palace) == [
        (1, STAMP.format("07:40"), STAMP.format("07:40"), "day",
         "2026-12-14", "Jonah Price has entered the Fenwick 10k on 7 March "
         "2027.", 2, None, None),
        (2, STAMP.format("19:30"), STAMP.format("19:30"), "day",
         "2026-12-14", "Jonah Price's left knee hurt on his morning run, and "
         "again on the stairs at the depot.", running.id, None, None),
        (3, STAMP.format("19:33"), STAMP.format("19:33"), "day",
         "2026-12-14", "Ada Lind ran with Jonah Price on his morning run, "
         "and again after work.", running.id, None, None)]


def test_its_episodes_join_it_and_its_changes_are_recorded(palace, running):
    assert palace.complete_task(running.id, sent(palace, FOUND)) is True
    assert joins(palace) == {1: 2, 2: 1, 3: None, 4: 3, 5: 2, 6: 1, 7: 3}
    # A pair with no relationship is given one, by the pass, the lower id
    # first.
    assert palace._query("SELECT id, entity_a, entity_b, task "
                         "FROM relationships ORDER BY id") == [
        (1, 1, 2, None), (2, 2, 3, running.id)]
    assert changes(palace) == [(1, 2, None), (2, 2, None), (3, None, 2)]


def test_a_join_changes_nothing_of_its_event_and_no_profile(palace, running):
    before = events(palace)
    profiles = palace._query("SELECT profile, profile_through FROM entities")
    value = {"events": [], "joins": FOUND["joins"]}
    assert palace.complete_task(running.id, sent(palace, value)) is True
    assert events(palace) == before
    assert joins(palace)[6] == 1
    assert changes(palace) == [(1, 2, None)]
    # It queues no UPDATE: the day's summary alone follows, with the rows
    # the pass left: the fee is no longer among them.
    assert queued_after(palace, running.id) == [
        ("rollup_day", {"period": DAY, "up_to": "day", "read": {
            "episodes": [1, 3, 4, 5, 7], "events": [1]}}, running.id, None)]
    assert palace._query("SELECT profile, profile_through "
                         "FROM entities") == profiles


def test_it_queues_an_update_for_each_profile_changed_then_the_summary(
        palace, running):
    assert palace.complete_task(running.id, sent(palace, FOUND)) is True
    # Entities first, then relationships, each through the last further
    # event that changed it, and the day's summary after them, with the
    # pass's own input and the rows it left, its own events among them;
    # none of them a consolidation's.
    assert queued_after(palace, running.id) == [
        ("update", {"entity": 2, "through": 2}, running.id, None),
        ("update", {"relationship": 2, "through": 3}, running.id, None),
        ("rollup_day", {"period": DAY, "up_to": "day", "read": {
            "episodes": [3], "events": [1, 2, 3]}}, running.id, None)]
    assert listed(palace, running.id)["state"] == "done"


def test_nothing_is_superseded(palace, running):
    assert palace.complete_task(running.id, sent(palace, FOUND)) is True
    assert palace._query(
        "SELECT count(*) FROM events WHERE replaces IS NOT NULL "
        "OR replaced_by IS NOT NULL") == [(0,)]
    assert palace._query(
        "SELECT count(*) FROM episodes WHERE replaces IS NOT NULL "
        "OR replaced_by IS NOT NULL") == [(0,)]


def test_its_writes_mark_the_days_summary_and_those_above_it_stale(
        palace, key, running):
    # Summaries of the day and its week written round the door while the
    # pass runs: through it, a summary is never current while its day's
    # pass is in hand.
    with beside(palace, key) as unit:
        for kind, first_day in (("day", date(2026, 12, 14)),
                                ("week", date(2026, 12, 14)),
                                ("day", date(2026, 12, 13))):
            unit.put_summary(kind, first_day, "Written elsewhere.",
                             at(2026, 12, 15), running.id)
    assert palace.complete_task(running.id, sent(palace, FOUND)) is True
    assert sorted(palace._query("SELECT kind, first_day, stale "
                                "FROM summaries")) == [
        ("day", "2026-12-13", 0), ("day", "2026-12-14", 1),
        ("week", "2026-12-14", 1)]


def test_a_join_alone_marks_its_episodes_day_stale(palace, key, running):
    with beside(palace, key) as unit:
        unit.put_summary("day", date(2026, 12, 14), "Written elsewhere.",
                         at(2026, 12, 15), running.id)
    value = {"events": [], "joins": FOUND["joins"]}
    assert palace.complete_task(running.id, sent(palace, value)) is True
    assert palace._query("SELECT stale FROM summaries") == [(1,)]


def test_an_output_with_nothing_found_stores_nothing_and_queues_the_summary(
        palace, running):
    before = record(palace)
    assert palace.complete_task(running.id, '{"events": [], "joins": []}')
    after = record(palace)
    assert after[:4] == before[:4]
    assert queued_after(palace, running.id) == [
        ("rollup_day", {"period": DAY, "up_to": "day", "read": {
            "episodes": [1, 3, 4, 5, 6, 7], "events": [1]}},
         running.id, None)]


# Every rule of the check, with its reason.

KNEE = {"text": "Jonah Price's left knee hurt on his morning run, and again "
                "on the stairs at the depot.",
        "episodes": [Ep("knee hurt on his morning run"),
                     Ep("stairs at the depot")],
        "entities": [2], "pairs": []}

FEE = {"episode": Ep("paid the entry fee"),
       "event": Ev("has entered the Fenwick 10k")}


def knee(**changed):
    return {"events": [KNEE | changed], "joins": []}


BAD = {
    "not an object": ([], "the output must be a JSON object with the keys "
                      '"events" and "joins"'),
    "no joins": ({"events": []}, 'the output is missing "joins"'),
    "a key too many": ({"events": [], "joins": [], "replaces": [1]},
                       'has "replaces", which is not one of its keys'),
    "events not a list": ({"events": {}, "joins": []},
                          "events must be a JSON array of further events"),
    "joins not a list": ({"events": [], "joins": FEE},
                         "joins must be a JSON array of joins"),
    "an event not an object": ({"events": ["x"], "joins": []},
                               "events[0] must be a JSON object"),
    "an event on one episode": (
        knee(episodes=[Ep("knee hurt on his morning run")]),
        "rests on one episode; a further event rests on at least two "
        "episodes from <episodes>"),
    "an event on no episode": (knee(episodes=[]), "rests on no episode"),
    "episodes not a list": (knee(episodes=1),
                            ".episodes must be a JSON array of the IDs of "
                            "at least two episodes"),
    "an event that supersedes": (
        knee(replaces=Ev("has entered the Fenwick 10k")),
        'events[0] has "replaces", which is not one of its keys'),
    "an episode not given": (
        knee(episodes=[Ep("knee hurt on his morning run"),
                       Ep("has entered the Fenwick 10k")]),
        "episodes names 2, which is not the ID of an episode in "
        "<episodes>"),
    "an episode twice in an event": (
        knee(episodes=[Ep("knee hurt on his morning run")] * 2),
        "episodes names episode 1 twice"),
    "an episode in two events": (
        {"events": [KNEE, KNEE | {"text": "Jonah Price's knee hurt."}],
         "joins": []},
        "names episode 1, which events[0] names too; an episode is named "
        "once, in one further event or in one join"),
    "an episode in an event and a join": (
        {"events": [KNEE],
         "joins": [FEE | {"episode": Ep("stairs at the depot")}]},
        "joins[0] names episode 5, which events[0] names too"),
    "an episode joined twice": (
        {"events": [], "joins": [FEE, FEE]},
        "joins[1] names episode 6, which joins[0] names too"),
    "a join to an event not given": (
        {"events": [], "joins": [FEE | {"event": 99}]},
        "joins[0].event names 99, which is not the ID of an event in "
        "<events>"),
    "a join of an episode not given": (
        {"events": [], "joins": [FEE | {"episode": Ep(
            "has entered the Fenwick 10k")}]},
        "joins[0].episode names 2, which is not the ID of an episode in "
        "<episodes>"),
    "a join with a key too many": (
        {"events": [], "joins": [FEE | {"replaces": 1}]},
        'joins[0] has "replaces", which is not one of its keys'),
    "a join with no event": ({"events": [], "joins": [{"episode": 6}]},
                             'joins[0] is missing "event"'),
    "a blank text": (knee(text="  "), "events[0].text must be the event's "
                     "text"),
    "no profile named": (knee(entities=[]), "names no profile it changed"),
    "an entity not given": (knee(entities=[99]),
                            "entities names 99, which is not the ID of an "
                            "entity with a profile in <profiles>"),
    "a pair of one entity": (knee(entities=[], pairs=[[2, 2]]),
                             "an entity paired with itself"),
    "a pair of an entity not given": (
        knee(entities=[], pairs=[[2, 99]]),
        "both must be IDs of entities with a profile in <profiles>"),
}


@pytest.mark.parametrize("name", BAD)
def test_an_output_that_cannot_be_stored_is_refused(palace, running, name):
    value, reason = BAD[name]
    before = record(palace)
    resolved = resolve(palace, None, value)
    assert palace.complete_task(running.id, json.dumps(resolved)) is False
    found = reasons(palace, running.id)
    assert any(reason in one for one in found), found
    assert record(palace)[:4] == before[:4]
    assert queued_after(palace, running.id) == []
    # The error the door lists names each rule, and no text of the output
    # or name of an entity.
    error = listed(palace, running.id)["error"]
    assert error.startswith("the output was refused: ")
    for text in _texts(resolved) + [USER, ADA]:
        assert text not in error, (text, error)


def test_a_refused_output_is_told_its_reasons_at_its_second_attempt(
        palace, running):
    assert palace.complete_task(running.id, sent(
        palace, BAD["an event on one episode"][0])) is False
    again = palace.next_task()
    assert again.id == running.id and again.attempt == 2
    [reason] = reasons(palace, running.id)
    assert reason in again.prompt
    assert palace.complete_task(again.id, sent(palace, FOUND)) is True


def _texts(value):
    if isinstance(value, str):
        return [value.strip()] if len(value.strip()) > 2 else []
    if isinstance(value, dict):
        return [found for item in value.values() for found in _texts(item)]
    if isinstance(value, list):
        return [found for item in value for found in _texts(item)]
    return []
