"""Every field of free text in every kind's output, tried with each way a
text can show nothing or hold a NUL: empty, spaces alone, a zero-width
space alone, several characters that show nothing mixed, and a NUL at the
start, in the middle and at the end. Each is refused with a reason that
names the field, no reason and no error shows a NUL, nothing is stored,
and an output refused twice fails its task with nothing stored. The
fields are a new entity's name, each of its other names and its index
line, an episode's sentence, an event's text, a further event's text of
the day's pass, each statement of each part of an entity's and a
relationship's profile and the profile's index line, each kind's summary
and a pattern's text."""

import json

import pytest
from session_fixtures import S1, USER
from shared_support import at
from session_fixtures import Ent, Ep
from consolidation_runner import consolidate, listed, reasons, record, \
    resolve
from day_pass_support import FOUND, pass_running, the_day
from rollup_support import AFTER_2026, Said, found, output, period_of, \
    written

NUL = "\x00"

EMPTY = {
    "empty": "",
    "spaces": "   ",
    "a zero-width space": "\u200b",
    "several mixed": "\u200b \u2060\ufeff\u00ad\t\u200d",
}

HOLDING_NUL = {
    "a nul at the start": "\x00Fenwick.",
    "a nul in the middle": "Fen\x00wick.",
    "a nul at the end": "Fenwick.\x00",
    "a nul alone": "\x00",
}


def extract(palace):
    record(palace, S1)
    palace.begin_consolidation(S1.id)
    return palace.next_task(), resolve(palace, S1.id, S1.extract[0])


def decide(palace):
    _, _, task = consolidate(palace, S1, until="decide 1")
    return task, resolve(palace, S1.id, S1.decide[0])


def day_pass(palace):
    the_day(palace)
    return pass_running(palace), resolve(palace, None, FOUND)


def update(owner):
    def taken(palace):
        _, _, task = consolidate(palace, S1, until=f"update {owner}")
        return task, resolve(palace, S1.id, S1.update[owner])
    return taken


def sang(palace):
    """A row on Monday 7 December 2026 and one on the Tuesday, after the
    year has ended."""
    written(palace, Said("Jonah Price sang at the station.",
                         at(2026, 12, 7, 18)),
            Said("Jonah Price sang at the market.", at(2026, 12, 8, 18)))
    palace._clock = lambda: AFTER_2026


def rollup(kind):
    def taken(palace):
        sang(palace)
        palace.request_rollup(kind)
        while (task := palace.next_task()).kind != f"rollup_{kind}":
            if task.kind == "pattern":
                found(palace, task)
                continue
            assert palace.complete_task(task.id, json.dumps(
                output(period_of(palace, task.id))))
        return task, {"summary": "Jonah Price sang."}
    return taken


def pattern_step(palace):
    sang(palace)
    palace.request_rollup("week")
    while (task := palace.next_task()).kind != "pattern":
        assert palace.complete_task(task.id, json.dumps(
            output(period_of(palace, task.id))))
    return task, resolve(palace, None, {"patterns": [
        {"entity": Ent(USER),
         "text": "Jonah Price sang, as told of two days of the week.",
         "episodes": [Ep("at the station"), Ep("at the market")]}]})


PAIR = f"{USER} & Fenwick"

# Each field: the step it belongs to, its place in the output, and the
# path a reason names it by.
FIELDS = {
    "a new entity's name": (extract, ("new_entities", 0, "name"),
                            "new_entities[0].name"),
    "a new entity's other name": (extract, ("new_entities", 0, "aliases"),
                                  "new_entities[0].aliases"),
    "a new entity's index line": (extract,
                                  ("new_entities", 0, "index_line"),
                                  "new_entities[0].index_line"),
    "an episode's sentence": (extract, ("episodes", 1, "sentence"),
                              "episodes[1].sentence"),
    "an event's text": (decide, ("events", 0, "text"), "events[0].text"),
    "a further event's text": (day_pass, ("events", 0, "text"),
                               "events[0].text"),
    "an entity's fact": (update(USER), ("facts", 0), "facts[0]"),
    "an entity's state": (update(USER), ("state", 0), "state[0]"),
    "an entity's essence": (update(USER), ("essence", 0), "essence[0]"),
    "an entity's index line": (update(USER), ("index_line",), "index_line"),
    "a relationship's fact": (update(PAIR), ("facts", 0), "facts[0]"),
    "what each does for the other": (update(PAIR), ("for_each_other", 0),
                                     "for_each_other[0]"),
    "a relationship's index line": (update(PAIR), ("index_line",),
                                    "index_line"),
    "a day's summary": (rollup("day"), ("summary",), "summary"),
    "a week's summary": (rollup("week"), ("summary",), "summary"),
    "a pattern's text": (pattern_step, ("patterns", 0, "text"),
                         "patterns[0].text"),
    "a month's summary": (rollup("month"), ("summary",), "summary"),
    "a year's summary": (rollup("year"), ("summary",), "summary"),
}


def put(output, path, value):
    *steps, last = path
    for step in steps:
        output = output[step]
    if last == "aliases":
        output[last] = ["Fen", value]
    elif isinstance(output, list) and last >= len(output):
        output.append(value)
    else:
        output[last] = value


def counts(palace):
    return [palace._query(f"SELECT count(*), group_concat({column}, '|') "
                          f"FROM {table}")
            for table, column in (("entities", "profile"),
                                  ("episodes", "sentence"),
                                  ("events", "text"),
                                  ("patterns", "text"),
                                  ("summaries", "text"))]


def refused(palace, task, value, attempts=1):
    before = counts(palace)
    assert palace.complete_task(task.id, json.dumps(value)) is False
    found = reasons(palace, task.id) or []
    row = listed(palace, task.id)
    assert row["attempts"] == attempts
    assert not any(NUL in reason for reason in found)
    assert NUL not in (row["error"] or "")
    assert counts(palace) == before
    return found, row


@pytest.mark.parametrize("text", list(EMPTY.values()) + list(
    HOLDING_NUL.values()), ids=list(EMPTY) + list(HOLDING_NUL))
@pytest.mark.parametrize("field", FIELDS)
def test_a_field_that_shows_nothing_or_holds_a_nul_is_refused_by_name(
        palace, field, text):
    step, path, name = FIELDS[field]
    task, value = step(palace)
    put(value, path, text)
    found, _ = refused(palace, task, value)
    named = f"{name}[1]" if path[-1] == "aliases" and NUL in text and \
        text.strip(NUL) else name
    assert any(reason.startswith(named) or f" {named} " in reason
               for reason in found), found


@pytest.mark.parametrize("field", FIELDS)
def test_a_field_refused_twice_fails_its_task_and_stores_nothing(palace,
                                                                  field):
    step, path, _ = FIELDS[field]
    task, value = step(palace)
    put(value, path, "Fen\x00wick.")
    refused(palace, task, value)
    again = palace.next_task()
    assert again.id == task.id and NUL not in again.prompt
    put(value, path, "\u200b \u2060")
    _, row = refused(palace, again, value, attempts=2)
    assert row["state"] == "failed"
