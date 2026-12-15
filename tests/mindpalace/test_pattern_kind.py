"""PATTERN, the week's pattern step, through the door: what its prompt
gives, what its schema takes, what a valid output stores and what it
queues after it, and every rule its output is checked by, with its
reason. The week is pattern_support.py's, its three sessions consolidated
by the runner and its days summarised before the step; every other row is
written by a consolidation too; no model is called."""

import json
import re

import jsonschema
import pytest
from session_fixtures import AGENT, USER, Ent, Ep
from shared_support import at
from consolidation_runner import listed, reasons, resolve, section
from pattern_support import (
    ADA,
    ADA_RAN,
    FOUND,
    KNEE,
    RAN,
    WEEK,
    pattern_running,
    the_week,
)
from rollup_support import Dated, Said, clock, patterns_of, written

from mindpalace.prompts import render


@pytest.fixture
def running(palace):
    """The fixture week consolidated, its days summarised, and its pattern
    step running."""
    the_week(palace)
    return pattern_running(palace)


def sent(palace, value):
    """An output with its markers made ids, as JSON."""
    return json.dumps(resolve(palace, None, value), ensure_ascii=False)


def queued_after(palace, task):
    """The tasks queued after a task, each by its kind, its input, its
    parent and its consolidation."""
    return [(kind, json.loads(input), parent, consolidation)
            for kind, input, parent, consolidation in palace._query(
                "SELECT kind, input, parent, consolidation FROM tasks "
                "WHERE id > ? ORDER BY id", (task,))]


def record(palace):
    """What a refused output must leave as it was: every pattern with its
    episodes and its mark, and every task but the one refused."""
    return (patterns_of(palace, replaced=True),
            palace._query("SELECT id, kind, input FROM tasks"))


# What it is given.

def test_it_is_given_the_week_its_events_with_their_episodes_and_the_rest(
        palace, running):
    prompt = running.prompt
    assert section(prompt, "period") == (
        "The week from Monday 14 December 2026 to Sunday 20 December 2026")
    # The week's events in the order they happened, each with the week's
    # episodes that joined it, marked with its id, under it.
    events = section(prompt, "events")
    assert re.findall(r'<(event|episode) id="(\d+)"', events) == [
        ("event", "2"), ("episode", "6"), ("episode", "7"), ("event", "1"),
        ("episode", "8")]
    assert events.startswith(
        '<event id="2" time="Wednesday 16 December 2026, 19:31">\n'
        "Jonah Price's left knee hurt on the run, and again on the stairs.\n"
        "</event>\n\n"
        '<episode id="6" time="Wednesday 16 December 2026, 19:30" '
        'day="Wednesday 16 December 2026" kind="happening" event="2" '
        'concerns="Jonah Price [2]">\n'
        "Jonah Price's left knee hurt on the run.\n</episode>")
    # Its episodes of no event, in the order they happened, each with the
    # day it counts for: the weekend's, told once, its Saturday. Quill's
    # claim is not given.
    episodes = section(prompt, "episodes")
    assert re.findall(r'<episode id="(\d+)" time="([^"]+)" day="([^"]+)"',
                      episodes) == [
        ("1", "Monday 14 December 2026, 07:40", "Monday 14 December 2026"),
        ("2", "Monday 14 December 2026, 07:40", "Monday 14 December 2026"),
        ("4", "Wednesday 16 December 2026, 19:30",
         "Wednesday 16 December 2026"),
        ("5", "Wednesday 16 December 2026, 19:30",
         "Wednesday 16 December 2026"),
        ("11", "Thursday 17 December 2026", "Thursday 17 December 2026"),
        ("9", "19 to 20 December 2026", "Saturday 19 December 2026"),
        ("10", "Sunday 20 December 2026", "Sunday 20 December 2026")]
    assert "Quill told Jonah Price" not in episodes
    assert "event=" not in episodes
    assert section(prompt, "user") == "Jonah Price\nQuill"
    assert "at most 400 characters" in prompt
    assert prompt.endswith("Record only what the episodes state, and infer "
                           "nothing: no cause, habit, connection or "
                           "prediction that no episode states.\n")


def test_the_prompt_is_its_template_with_the_weeks_rows(palace, running):
    assert running.prompt == render(
        "pattern",
        period=section(running.prompt, "period"),
        events=section(running.prompt, "events"),
        episodes=section(running.prompt, "episodes"),
        user="Jonah Price\nQuill",
        limit_characters="400")


def test_its_week_alone_is_given_its_days_rows_and_its_own_and_none_replaced(
        palace):
    written(palace,
            Said("Jonah Price ate soup.", at(2026, 12, 14, 12)),
            Said("Jonah Price ate stew, not soup.", at(2026, 12, 14, 12, 1),
                 kind="correction"),
            Said("Jonah Price swam.", at(2026, 12, 16, 18)),
            Said("Jonah Price swam again.", at(2026, 12, 21, 18)),
            Dated("Jonah Price walked the canal path.",
                  {"from": "2026-12-19", "to": "2026-12-20"},
                  told=at(2026, 12, 21, 9)),
            Dated("Jonah Price had a cold.",
                  {"from": "2026-12-10", "to": "2026-12-15"},
                  told=at(2026, 12, 21, 10)),
            replacing={"Jonah Price ate stew, not soup.":
                       "Jonah Price ate soup."})
    clock(palace, 2026, 12, 22, 12)
    assert palace.request_rollup("week") == 6
    while (task := palace.next_task()).kind != "pattern":
        palace.complete_task(task.id, json.dumps({"summary": "A day."}))
    given = section(task.prompt, "episodes")
    assert re.findall(r"\n(.*)\n</episode>", given) == [
        "Jonah Price ate stew, not soup.", "Jonah Price swam.",
        "Jonah Price walked the canal path."]
    assert section(task.prompt, "events") == "(None.)"
    # Neither the next week's swim nor the cold that began the week
    # before is the week's.
    assert "swam again" not in task.prompt
    assert "had a cold" not in task.prompt


# Its schema.

def test_the_schema_takes_what_its_check_takes(palace, running):
    good = resolve(palace, None, FOUND)
    jsonschema.validate(good, running.schema)
    jsonschema.validate({"patterns": []}, running.schema)
    first = good["patterns"][0]
    for bad in (
            {},
            good | {"notes": "Hi."},
            {"patterns": [first | {"episodes": [1]}]},
            {"patterns": [first | {"episodes": [1, 99]}]},
            {"patterns": [first | {"entity": 99}]},
            {"patterns": [first | {"text": ""}]},
            {"patterns": [first | {"text": "x" * 401}]},
            {"patterns": [first | {"replaces": 1}]}):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(bad, running.schema)
    # Quill is concerned by his claim alone, which is not given.
    assert running.schema["properties"]["patterns"]["items"]["properties"][
        "entity"]["enum"] == [2, 3]
    assert running.schema["properties"]["patterns"]["items"]["properties"][
        "episodes"]["items"]["enum"] == [1, 2, 4, 5, 6, 7, 8, 11, 9, 10]
    assert palace.complete_task(running.id, json.dumps(good)) is True


# What it stores, and what it queues.

def test_it_writes_each_pattern_with_its_entity_episodes_week_and_task(
        palace, running):
    assert palace.complete_task(running.id, sent(palace, FOUND)) is True
    assert patterns_of(palace, replaced=True) == [
        (1, 2, "2026-12-14", RAN, (1, 4), running.id, None),
        (2, 2, "2026-12-14", KNEE, (6, 7, 10), running.id, None),
        (3, 3, "2026-12-14", ADA_RAN, (2, 5), running.id, None)]
    assert palace._query("SELECT written FROM patterns") == [
        ("2026-12-22T12:00:00.000+01:00",)] * 3
    assert listed(palace, running.id)["state"] == "done"


def test_its_text_is_kept_with_its_ends_trimmed(palace, running):
    value = {"patterns": [FOUND["patterns"][0] | {"text": f"  {RAN}  "}]}
    assert palace.complete_task(running.id, sent(palace, value)) is True
    assert [text for _, _, _, text, *_ in patterns_of(palace)] == [RAN]


def test_it_queues_the_weeks_summary_with_the_rows_it_read(palace, running):
    assert palace.complete_task(running.id, sent(palace, FOUND)) is True
    # The week's episodes, joined or not, and its events: its own and its
    # days'. The summary is the step's child, in no consolidation, and
    # comes after the UPDATEs the step queues.
    assert queued_after(palace, running.id)[-1] == (
        "rollup_week", {"period": WEEK, "up_to": "week", "read": {
            "episodes": list(range(1, 12)), "events": [1, 2]}},
        running.id, None)


def test_an_output_with_no_pattern_writes_none_and_queues_the_summary(
        palace, running):
    before = record(palace)
    assert palace.complete_task(running.id, '{"patterns": []}') is True
    assert patterns_of(palace, replaced=True) == before[0] == []
    [(kind, input, _, _)] = queued_after(palace, running.id)
    assert (kind, input["period"]) == ("rollup_week", WEEK)


def test_it_writes_no_row_of_the_record_and_marks_nothing_stale(
        palace, running):
    tables = ("episodes", "events", "event_changes", "summaries",
              "entities", "relationships")
    before = {table: palace._query(f"SELECT * FROM {table}")
              for table in tables}
    assert palace.complete_task(running.id, sent(palace, FOUND)) is True
    assert {table: palace._query(f"SELECT * FROM {table}")
            for table in tables} == before


# A weekend told once, and a moment after midnight.

def test_a_row_over_several_days_counts_for_the_day_it_starts_on(palace):
    # The weekend, told once, counts for its Saturday alone; a moment
    # after midnight and before four counts for the day before.
    written(palace,
            Dated("Jonah Price walked in the Peak District.",
                  {"from": "2026-12-19", "to": "2026-12-20"},
                  told=at(2026, 12, 21, 9)),
            Said("Jonah Price walked to the shop.", at(2026, 12, 19, 18)),
            Said("Jonah Price walked home late.", at(2026, 12, 21, 2)))
    clock(palace, 2026, 12, 22, 12)
    palace.request_rollup("week")
    while (task := palace.next_task()).kind != "pattern":
        palace.complete_task(task.id, json.dumps({"summary": "A day."}))
    days = re.findall(r'<episode id="(\d+)" time="[^"]+" day="(\w+)',
                      section(task.prompt, "episodes"))
    assert days == [("1", "Saturday"), ("2", "Saturday"), ("3", "Sunday")]
    on_saturday = {"patterns": [{
        "entity": Ent(USER), "text": "Jonah Price walked, as told of two "
        "days of the week.", "episodes": [Ep("Peak District"),
                                         Ep("to the shop")]}]}
    assert palace.complete_task(task.id, sent(palace, on_saturday)) is False
    assert any("rests on episodes that all start on one day" in reason
               for reason in reasons(palace, task.id))
    again = palace.next_task()
    across = {"patterns": [on_saturday["patterns"][0] | {
        "episodes": [Ep("Peak District"), Ep("home late")]}]}
    assert palace.complete_task(again.id, sent(palace, across)) is True
    assert [episodes for _, _, _, _, episodes, *_ in
            patterns_of(palace)] == [(1, 3)]


# Every rule of the check, with its reason.

def pattern(**changed):
    return {"patterns": [FOUND["patterns"][0] | changed]}


BAD = {
    "not an object": ([], 'the output must be a JSON object with the keys '
                      '"patterns"'),
    "no patterns": ({}, 'the output is missing "patterns"'),
    "a key too many": ({"patterns": [], "summary": "x"},
                       'has "summary", which is not one of its keys'),
    "patterns not a list": ({"patterns": FOUND["patterns"][0]},
                            "patterns must be a JSON array of patterns"),
    "a pattern not an object": ({"patterns": ["x"]},
                                "patterns[0] must be a JSON object"),
    "a pattern with no entity": (
        {"patterns": [{"text": RAN, "episodes": [1, 4]}]},
        'patterns[0] is missing "entity"'),
    "a pattern that supersedes": (pattern(replaces=1),
                                  'patterns[0] has "replaces"'),
    "a blank text": (pattern(text="  "), "patterns[0].text must be the "
                     "pattern's text"),
    "a text on two lines": (pattern(text="Jonah Price ran.\n# The profile"),
                            "holds a line break; write a pattern on one "
                            "line"),
    "a text over its limit": (pattern(text="Jonah Price ran. " * 30),
                              "patterns[0].text is 509 characters long, "
                              "over its limit of 400"),
    "an entity not given": (pattern(entity=99), ".entity names 99, which "
                            "is not the ID of an entity that an episode "
                            "given concerns"),
    "an entity that is not an id": (pattern(entity="Jonah Price"),
                                    "which is not the ID of an entity"),
    "episodes not a list": (pattern(episodes=1),
                            ".episodes must be a JSON array of the IDs of "
                            "at least two episodes"),
    "a pattern on one episode": (
        pattern(episodes=[Ep("canal before work")]),
        "rests on one episode; a pattern rests on at least two episodes"),
    "a pattern on no episode": (pattern(episodes=[]),
                                "rests on no episode"),
    "an episode not given": (pattern(episodes=[Ep("canal before work"),
                                               99]),
                             ".episodes names 99, which is not the ID of an "
                             "episode given"),
    "an episode twice": (
        pattern(episodes=[Ep("canal before work"), Ep("canal before work"),
                          Ep("ran along the canal.")]),
        ".episodes names episode 1 twice"),
    "a pattern on one day": (
        pattern(episodes=[Ep("knee hurt on the run"),
                          Ep("knee hurt on the stairs")]),
        "rests on episodes that all start on one day"),
    "an episode not of its entity": (
        {"patterns": [{"entity": Ent(ADA), "text": ADA_RAN,
                       "episodes": [Ep("canal before work"),
                                    Ep("with Jonah Price again")]}]},
        "names episode 1, which does not concern entity 3; a pattern rests "
        "only on episodes that concern its entity"),
    "the same pattern twice": (
        {"patterns": [FOUND["patterns"][0],
                      FOUND["patterns"][0] | {"text": "Jonah Price ran "
                                              "twice."}]},
        "patterns[1] (\"Jonah Price ran twice.\") is tied to the same "
        "entity and rests on the same episodes as patterns[0]"),
}


@pytest.mark.parametrize("name", BAD)
def test_an_output_that_cannot_be_stored_is_refused(palace, running, name):
    value, reason = BAD[name]
    before = record(palace)
    resolved = resolve(palace, None, value)
    assert palace.complete_task(running.id, json.dumps(resolved)) is False
    found_reasons = reasons(palace, running.id)
    assert any(reason in one for one in found_reasons), found_reasons
    assert record(palace)[0] == before[0]
    assert queued_after(palace, running.id) == []
    # The error the door lists names each rule, and no text of the output
    # or name of an entity.
    error = listed(palace, running.id)["error"]
    assert error.startswith("the output was refused: ")
    for text in _texts(resolved) + [USER, ADA, AGENT]:
        assert text not in error, (text, error)


def test_two_patterns_of_one_entity_on_different_episodes_are_taken(
        palace, running):
    value = {"patterns": FOUND["patterns"][:2]}
    assert palace.complete_task(running.id, sent(palace, value)) is True
    assert len(patterns_of(palace)) == 2


def test_a_refused_output_is_told_its_reasons_at_its_second_attempt(
        palace, running):
    assert palace.complete_task(running.id, sent(
        palace, BAD["a pattern on one day"][0])) is False
    again = palace.next_task()
    assert again.id == running.id and again.attempt == 2
    [reason] = reasons(palace, running.id)
    assert reason in again.prompt
    assert palace.complete_task(again.id, sent(palace, FOUND)) is True


def test_the_store_refuses_what_the_check_would_have_refused(palace, running,
                                                             monkeypatch):
    # Behind the check, the store refuses a pattern on one day by its own
    # rule; the refusal is the output's one reason, and nothing is kept.
    from mindpalace.logic import pattern as step

    monkeypatch.setattr(step, "_check", lambda output, week, reasons: None)
    value = BAD["a pattern on one day"][0]
    assert palace.complete_task(running.id, sent(palace, value)) is False
    [reason] = reasons(palace, running.id)
    assert reason == ("the output could not be stored: a pattern rests on "
                      "episodes that start on two days or more "
                      "(patterns_two_days)")
    assert patterns_of(palace, replaced=True) == []


def _texts(value):
    if isinstance(value, str):
        return [value.strip()] if len(value.strip()) > 2 else []
    if isinstance(value, dict):
        return [item for part in value.values() for item in _texts(part)]
    if isinstance(value, list):
        return [item for part in value for item in _texts(part)]
    return []
