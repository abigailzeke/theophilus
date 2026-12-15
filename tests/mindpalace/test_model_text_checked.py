"""Every text a model writes shows something and holds no NUL: each kind's
check refuses a field of free text that is only white space and
characters that show nothing, or that holds a NUL character, with a
reason that names the field and never quotes it, and stores nothing. The
fields are a new entity's name, its other names and its index line, an
episode's sentence and each name it gives an entity by, an event's text,
each statement of a profile and its index line, a summary and a
pattern's text."""

import json

import pytest
from session_fixtures import S1, USER, Ent, Ep
from shared_support import at
from consolidation_runner import (
    consolidate,
    listed,
    reasons,
    record,
    resolve,
)
from rollup_support import AFTER_2026, Said, found, run, written

NUL = "\x00"

# Characters that show nothing, and white space.
NOTHING = "​ ⁠﻿"

BLANK = "a string that holds more than white space"
HOLDS_NUL = "holds a NUL character; write it without one"


def extract(palace):
    record(palace, S1)
    palace.begin_consolidation(S1.id)
    return palace.next_task(), resolve(palace, S1.id, S1.extract[0])


def decide(palace):
    _, _, task = consolidate(palace, S1, until="decide 1")
    return task, resolve(palace, S1.id, S1.decide[0])


def update(palace):
    _, _, task = consolidate(palace, S1, until=f"update {USER}")
    return task, resolve(palace, S1.id, S1.update[USER])


def sang(palace, kind):
    """A row on Monday 7 December 2026 and one on the Tuesday, after the
    year has ended, and for a week its days summarised first; then a
    request of the kind."""
    written(palace, Said("Jonah Price sang at the station.",
                         at(2026, 12, 7, 18)),
            Said("Jonah Price sang at the market.", at(2026, 12, 8, 18)))
    palace._clock = lambda: AFTER_2026
    if kind == "week":
        palace.request_rollup("day")
        run(palace)
    palace.request_rollup(kind)


def rollup(kind):
    def taken(palace):
        sang(palace, kind)
        task = palace.next_task()
        if kind == "week":
            assert found(palace, task) == "pattern week:20261207"
            task = palace.next_task()
        assert task.kind == f"rollup_{kind}"
        return task, {"summary": "Jonah Price sang."}
    return taken


def pattern_step(palace):
    sang(palace, "week")
    task = palace.next_task()
    assert task.kind == "pattern"
    return task, resolve(palace, None, {"patterns": [
        {"entity": Ent(USER),
         "text": "Jonah Price sang, as told of two days of the week.",
         "episodes": [Ep("at the station"), Ep("at the market")]}]})


def set_at(output, path, value):
    *steps, last = path
    for step in steps:
        output = output[step]
    output[last] = value


# Each field, the step it belongs to, its place in the output, and the
# start of the reason given when it shows nothing.
FIELDS = {
    "a new entity's name": (
        extract, ("new_entities", 0, "name"), "new_entities[0].name",
        "new_entities[0].name must be the entity's name, a string with "
        "something to show"),
    "a new entity's other name": (
        extract, ("new_entities", 0, "aliases"), "new_entities[0].aliases",
        "new_entities[0].aliases must be a JSON array of the other names"),
    "a new entity's index line": (
        extract, ("new_entities", 0, "index_line"),
        "new_entities[0].index_line",
        f"new_entities[0].index_line must be one line saying who or what "
        f"this is, {BLANK}"),
    "an episode's sentence": (
        extract, ("episodes", 0, "sentence"), "episodes[0].sentence",
        f"episodes[0].sentence must be the episode's sentence, {BLANK}"),
    "an event's text": (
        decide, ("events", 0, "text"), "events[0].text",
        f"events[0].text must be the event's text, {BLANK}"),
    "a statement of a profile": (
        update, ("facts", 0), "facts[0]",
        f"facts[0] must be a statement, {BLANK}"),
    "a profile's index line": (
        update, ("index_line",), "index_line",
        f"index_line must be one line saying who or what this is, {BLANK}"),
    "a day's summary": (
        rollup("day"), ("summary",), "summary",
        f"summary must be the summary, {BLANK}"),
    "a week's summary": (
        rollup("week"), ("summary",), "summary",
        f"summary must be the summary, {BLANK}"),
    "a pattern's text": (
        pattern_step, ("patterns", 0, "text"), "patterns[0].text",
        f"patterns[0].text must be the pattern's text, {BLANK}"),
}


def refused(palace, task, output):
    """The reasons an output is refused for, with nothing stored and one
    attempt counted; no reason, and not the task's error, holds a NUL."""
    before = palace._query("SELECT count(*) FROM entities"), \
        palace._query("SELECT count(*) FROM episodes"), \
        palace._query("SELECT count(*) FROM events"), \
        palace._query("SELECT count(*), group_concat(profile) "
                      "FROM entities"), \
        palace._query("SELECT count(*) FROM summaries"), \
        palace._query("SELECT count(*) FROM patterns")
    assert palace.complete_task(task.id, json.dumps(output)) is False
    found = reasons(palace, task.id)
    assert listed(palace, task.id)["attempts"] == 1
    assert not any(NUL in reason for reason in found)
    assert NUL not in listed(palace, task.id)["error"]
    assert (palace._query("SELECT count(*) FROM entities"),
            palace._query("SELECT count(*) FROM episodes"),
            palace._query("SELECT count(*) FROM events"),
            palace._query("SELECT count(*), group_concat(profile) "
                          "FROM entities"),
            palace._query("SELECT count(*) FROM summaries"),
            palace._query("SELECT count(*) FROM patterns")) == before
    return found


def wrong(field, value):
    """The field's value with value in place of its text, as a list for
    other names."""
    return [value] if field == "a new entity's other name" else value


@pytest.mark.parametrize("field", FIELDS)
def test_a_text_that_holds_a_nul_is_refused_naming_its_field(palace, field):
    step, path, name, _ = FIELDS[field]
    task, output = step(palace)
    set_at(output, path, wrong(field, "Fen\x00wick."))
    found = refused(palace, task, output)
    where = f"{name}[0]" if field == "a new entity's other name" else name
    assert f"{where} {HOLDS_NUL}" in found, found


@pytest.mark.parametrize("field", FIELDS)
def test_a_text_that_shows_nothing_is_refused_naming_its_field(palace,
                                                               field):
    step, path, _, reason = FIELDS[field]
    task, output = step(palace)
    set_at(output, path, wrong(field, NOTHING))
    found = refused(palace, task, output)
    assert any(found_reason.startswith(reason) for found_reason in found), \
        found


def test_a_name_an_episode_gives_an_entity_by_holds_no_nul(palace):
    task, output = extract(palace)
    output["episodes"][2]["entities"][1] = "Fen\x00wick"
    found = refused(palace, task, output)
    assert any(".entities holds a name with a NUL character" in reason
               for reason in found), found


@pytest.mark.parametrize("field", FIELDS)
def test_the_same_output_without_the_nul_is_stored(palace, field):
    step, path, _, _ = FIELDS[field]
    task, output = step(palace)
    if field not in ("a new entity's name", "a new entity's other name"):
        set_at(output, path, "Fenwick, written whole.")
    assert palace.complete_task(task.id, json.dumps(output)) is True
