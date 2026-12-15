"""What the tests of corrections share, beside the runner of
consolidation_runner.py, whose fixture answers each selection as a
session gives it: a fixture session's good output for a task, and an
earlier record built through the door.

said() records a session of its own, with a message for each episode,
which is the message that episode names, begins its consolidation and
answers its EXTRACT with the episodes, leaving what follows pending;
decided() answers every task left, each SELECT as the test chooses or
"none", the first DECIDE with the events given and each UPDATE with a
profile of one statement; summarised() works a rollup of every period.
Times are in CET, and the clock stands at NOW."""

import json
import re
from datetime import date, datetime

from session_fixtures import AGENT, CET, USER
from consolidation_runner import (
    RULE_WORDS,
    as_output,
    beside,
    fixture,
    listed,
    reasons,
    step_name,
    task_input,
)
from rollup_support import AFTER_2026, rolled_up

from mindpalace.logic.names import name_key

NOW = datetime(2026, 12, 20, 23, 0, tzinfo=CET)

# The user's entity, named second by set_parties.
JONAH = 2


def good_output(palace, session, task):
    """The fixture's good output for a task, its selections included, as
    complete_task is given it."""
    return as_output(palace, session.id, fixture(session)(
        task, step_name(palace, task.id)))


# An earlier record, through the door.


def prepared(palace):
    """The parties named, Quill [1] and Jonah Price [2], and the clock at
    NOW."""
    palace.set_parties(AGENT, USER)
    palace._clock = lambda: NOW
    return palace


def at(month, day, hour=12, minute=0, year=2026):
    return datetime(year, month, day, hour, minute, tzinfo=CET)


def happening(sentence, entities=(JONAH,), time=None):
    """An episode for said(): its entities by id, or by name, a new entity
    for a name the index does not hold; its time a datetime, at which its
    own message is recorded, a "when" as EXTRACT writes one, a date,
    2026-12-05, 2026-12 or 2026, a stated time of day, 2026-12-05T10:30,
    or a pair of dates, a dict of from and to, or None for the session's
    time."""
    return {"sentence": sentence, "kind": "happening",
            "entities": list(entities), "time": time}


def correction(sentence, entities=(JONAH,), time=None):
    return happening(sentence, entities, time) | {"kind": "correction"}


def an_event(text, episodes, entities=(), pairs=(), replaces=None):
    """An event of DECIDE's output; replaces, when given, the event it
    replaces."""
    event = {"text": text, "episodes": list(episodes),
             "entities": list(entities),
             "pairs": [list(pair) for pair in pairs]}
    if replaces is not None:
        event["replaces"] = replaces
    return event


def entity(palace, name):
    """The id of the entity of a name, or None."""
    found = palace._query("SELECT id FROM entities WHERE name_key = ?",
                          (name_key(name),))
    return found[0][0] if found else None


def take(palace, kind):
    """The next task, which is of this kind."""
    task = palace.next_task()
    assert task is not None and task.kind == kind, (
        task and (task.kind, task.prompt[-300:]))
    return task


def answer(palace, task, output):
    return palace.complete_task(task.id, json.dumps(output,
                                                    ensure_ascii=False))


def parent(palace, task):
    [(found,)] = palace._query("SELECT parent FROM tasks WHERE id = ?",
                               (task.id,))
    return found


def said(palace, name, episodes, when, lines=None):
    """Records a session of its own, a message of the user's for each
    episode, at the episode's time when it gives a datetime and otherwise
    at when; begins its consolidation and answers its EXTRACT with the
    episodes, each said in its own message, at its moment unless it gives
    a "when". A name
    the index does not hold is a new entity, with its index line from
    lines or its name. Gives the consolidation, the EXTRACT and the ids of
    the episodes, in order; what follows the EXTRACT is left pending."""
    messages = [palace.record_message(
        name, item["time"] if isinstance(item["time"], datetime) else when,
        "user", f"Words {number} of {name}.",
        conversation_id=f"{name}-{number}").id
        for number, item in enumerate(episodes, start=1)]
    consolidation = palace.begin_consolidation(name)
    extract = take(palace, "extract")
    new, output = {}, []
    for message, item in zip(messages, episodes):
        references = []
        for reference in item["entities"]:
            held = entity(palace, reference) \
                if isinstance(reference, str) else reference
            if held is None:
                new.setdefault(name_key(reference), {
                    "name": reference, "aliases": [],
                    "index_line": (lines or {}).get(reference,
                                                    f"{reference}.")})
            references.append(reference if held is None else held)
        output.append({
            "sentence": item["sentence"], "kind": item["kind"],
            "entities": references, "message": message,
            "when": item["time"] if isinstance(item["time"], (str, dict))
            else None})
    assert answer(palace, extract, {"new_entities": list(new.values()),
                                    "episodes": output}), reasons(
        palace, extract.id)
    ids = [id for (id,) in palace._query(
        "SELECT id FROM episodes WHERE task = ? ORDER BY id", (extract.id,))]
    return consolidation, extract, ids


def recorded(task):
    """A profile of one statement, for whatever an UPDATE rewrites."""
    output = {"facts": ["Recorded."], "state": [], "essence": [],
              "index_line": "Recorded."}
    if "for_each_other" in task.schema["properties"]:
        output["for_each_other"] = []
    return output


def decided(palace, events=(), selections=None):
    """Answers every task left: each SELECT with the episode selections
    gives for its correction, or "none"; the first DECIDE with the events,
    and any after it with none; and each UPDATE with a profile of one
    statement. Gives the ids of the events the first DECIDE stored, in
    order."""
    stored = None
    while (task := palace.next_task()) is not None:
        if task.kind == "select":
            correction_id = task_input(palace, task.id)[1]["correction"]
            output = {"answer": (selections or {}).get(correction_id,
                                                       "none")}
        elif task.kind == "decide":
            output = {"events": list(events) if stored is None else []}
        else:
            output = recorded(task)
        assert answer(palace, task, output), reasons(palace, task.id)
        if task.kind == "decide" and stored is None:
            stored = [id for (id,) in palace._query(
                "SELECT id FROM events WHERE task = ? ORDER BY id",
                (task.id,))]
    return stored or []


def candidates(task):
    """The ids on a selection's page, in order."""
    return task.schema["properties"]["answer"]["anyOf"][0]["enum"]


def one(palace, sql, *parameters):
    [(value,)] = palace._query(sql, parameters)
    return value


def updates(palace, consolidation):
    """The inputs of a consolidation's UPDATEs, in the order they were
    queued."""
    return [json.loads(input) for (input,) in palace._query(
        "SELECT input FROM tasks WHERE kind = 'update' "
        "AND consolidation = ? ORDER BY id", (consolidation,))]


# Summaries.


def summarised(palace):
    """Every period of 2026 that holds something summarised through the
    door: a rollup of the year worked with the clock at AFTER_2026, each
    summary one of its own. The clock is then set back as it was."""
    clock = palace._clock
    rolled_up(palace, "year", AFTER_2026)
    palace._clock = clock


def summarise(palace, key, periods, task=1):
    """Writes a current summary of each period, a kind and a first day, by
    a second store: round the door, for a summary written while a
    consolidation's task is pending, which no rollup can write, since a
    consolidation's tasks are taken before any other."""
    with beside(palace, key) as unit:
        for kind, first_day in periods:
            unit.put_summary(kind, first_day, "Written.", NOW, task)


def stale(palace):
    return {(kind, date.fromisoformat(first_day))
            for kind, first_day in palace._query(
                "SELECT kind, first_day FROM summaries WHERE stale = 1")}


def no_words_in_the_error(palace, task, sent):
    """The error the door lists for a refused output holds no string of the
    output sent and no entity's name, as the runner checks it, with
    "answer", SELECT's one key, among the words a rule holds."""
    error = listed(palace, task)["error"]
    assert error.startswith("the output was refused: ")
    names = [name for (name,) in palace._query("SELECT name FROM entities")]
    for text in _strings(sent) + names:
        text = text.strip()
        if len(text) > 2 and text not in RULE_WORDS | {"answer"}:
            assert not re.search(rf"(?<!\w){re.escape(text)}(?!\w)",
                                 error), (text, error)


def _strings(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [found for key, item in value.items()
                for found in [key] + _strings(item)]
    if isinstance(value, list):
        return [found for item in value for found in _strings(item)]
    return []
