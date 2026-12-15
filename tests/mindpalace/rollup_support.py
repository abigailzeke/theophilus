"""Rows written through the door for the tests of rollups, and the tasks
worked.

A test gives its rows as Said and Dated values. They become the episodes
of a session of their own, one message for each row, which is the message
its episode names, consolidated by the runner of consolidation_runner.py:
its EXTRACT is answered with the rows,
and its DECIDE with the events the test names, each of which joins the
episodes of the rows it names by their sentences and changes the user's
profile, which its UPDATE then rewrites:

    written(palace,
            Said("Jonah Price sang.", at(2026, 12, 7)),
            Dated("Jonah Price moved.", "2026-03", told=at(2026, 12, 7)),
            events=[joined("Jonah Price sang and moved.",
                           "Jonah Price sang.", "Jonah Price moved.")])

run() takes every task until none is left, a consolidation's answered
with its session's own output, a rollup's with the output for its period,
a day's pass with the output for its day and a week's pattern step with
the output for its week, any of which the test may give, and an UPDATE a
pass or a pattern step queued with the profile the test gives for its
owner, and gives the
trace: each rollup by its period, each pass as "decide" and its day, each
pattern step as "pattern" and its week, and each step of a consolidation,
and each UPDATE, by its name. A day's pass that the test gives nothing
for returns no further event and no join, and a pattern step no pattern.

    run(palace, passes={"day:20261207": {
        "events": [], "joins": [{"episode": Ep("drove to York"),
                                 "event": Ev("moved to York")}]}})"""

import itertools
import json
from datetime import datetime
from typing import NamedTuple

from session_fixtures import (
    USER,
    Ent,
    Ep,
    Msg,
    Session,
    profile,
)
from shared_support import SGT
from consolidation_runner import (
    as_output,
    consolidate,
    fixture,
    record,
    resolve,
    step_name,
    task_input,
)

# When every period of 2026 has ended: the year's last week ends on Sunday
# 3 January 2027.
AFTER_2026 = datetime(2027, 1, 5, 12, 0, tzinfo=SGT)

# The kind of the day's pass, which comes before a day's summary, and of
# the week's pattern step, which comes before a week's.
PASS = "decide_day"
PATTERN = "pattern"

# What a day's pass returns when the test gives nothing for its day, and
# a pattern step when it gives nothing for its week.
NOTHING_FURTHER = {"events": [], "joins": []}
NO_PATTERN = {"patterns": []}


class Said(NamedTuple):
    """An episode said in a message of its own, timed by it to the
    instant."""
    sentence: str
    time: datetime
    kind: str = "happening"


class Dated(NamedTuple):
    """An episode known to a day, a month or a year, written 2026-12-07,
    2026-12 or 2026, told in a message at told."""
    sentence: str
    date: str
    told: datetime
    kind: str = "happening"


class Joined(NamedTuple):
    """An event of the user's, joining the episodes of the rows whose
    sentences it names."""
    text: str
    sentences: tuple


def joined(text, *sentences) -> Joined:
    """An event of the user's that joins the rows with these
    sentences."""
    return Joined(text, sentences)


_numbers = itertools.count(1)

# Every session the tests have made, by its id.
SESSIONS: dict[str, Session] = {}


def session_of(*rows, events=(), replacing=None) -> Session:
    """A session of its own holding the rows, one message each, with the
    outputs of its EXTRACT, of each SELECT, which replaces the episode of
    the sentence replacing gives for a correction's sentence, or nothing,
    of its DECIDE and, when it has an event or replaces an episode, of the
    UPDATE of the user's profile."""
    number = next(_numbers)
    messages, episodes = [], []
    for position, row in enumerate(rows, 1):
        mark = f"Row {number}.{position}:"
        if isinstance(row, Said):
            sent, when = row.time, None
        else:
            sent, when = row.told, row.date
        messages.append((sent, "user", f"{mark} {row.sentence}", None))
        # The row's own message, the one that says it.
        episodes.append({"sentence": row.sentence, "kind": row.kind,
                         "entities": [Ent(USER)], "message": Msg(mark),
                         "when": when})
    decided = [{"text": event.text,
                "episodes": [Ep(sentence) for sentence in event.sentences],
                "entities": [Ent(USER)], "pairs": []} for event in events]
    session = Session(
        id=f"rows-{number}",
        segment_tokens=None,
        messages=messages,
        extract=[{"new_entities": [], "episodes": episodes}],
        decide=[{"events": decided}],
        update={USER: profile(facts=[event.text for event in events] or [
            "Jonah Price is in the record."], index_line="Jonah Price.")}
        if events or replacing else {},
        select={correction: [{"answer": Ep(older)}]
                for correction, older in (replacing or {}).items()})
    SESSIONS[session.id] = session
    return session


def written(palace, *rows, events=(), replacing=None) -> int:
    """Writes the rows through the door, consolidated whole by the runner,
    and gives the consolidation. No other task may be pending."""
    consolidation, _, _ = consolidate(palace, session_of(
        *rows, events=events, replacing=replacing))
    assert palace.consolidation(consolidation)["state"] == "done"
    return consolidation


def begun(palace, *rows, events=(), replacing=None) -> int:
    """The rows recorded and their consolidation begun, with nothing
    taken: run() works it with whatever else is pending."""
    session = session_of(*rows, events=events, replacing=replacing)
    record(palace, session)
    return palace.begin_consolidation(session.id)


def held_back(palace, *rows, events=()):
    """The rows' consolidation begun, its EXTRACT stored, and its DECIDE
    failed twice, so that rollups can be worked over the episodes before
    the DECIDE joins them into events. Gives the DECIDE's task, which
    retry_task makes pending again."""
    session = session_of(*rows, events=events)
    record(palace, session)
    palace.begin_consolidation(session.id)
    extract = palace.next_task()
    assert palace.complete_task(extract.id, _answer(palace, extract))
    decide = palace.next_task()
    assert decide.kind == "decide"
    palace.fail_task(decide.id, "held back")
    assert palace.next_task().id == decide.id
    palace.fail_task(decide.id, "held back again")
    return decide.id


def clock(palace, *moment, tz=SGT):
    """Sets the palace's clock, by which today is told."""
    palace._clock = lambda: datetime(*moment, tzinfo=tz)


def counted(periods):
    """The tasks a request counts for the summaries of these periods, each
    named by its kind first: one for each, and one more for each day's
    pass and each week's pattern step."""
    return sum(2 if kind in ("day", "week") else 1 for kind, *_ in periods)


def output(period, text=None):
    """A rollup's output for a period, by its ID or its kind alone."""
    return {"summary": text or f"The summary of {period}."}


def period_of(palace, task):
    """The period a rollup task writes, by its ID."""
    return task_input(palace, task)[1]["period"]


def run(palace, outputs=None, prompts=None, passes=None, updates=None,
        patterns=None):
    """Takes every task until none is left, answering a consolidation's
    with its session's own output, a rollup's with the output given for
    its period, or one of its own, a day's pass with the output given in
    passes for its day, or no further event and no join, a week's pattern
    step with the output given in patterns for its week, or no pattern,
    and an UPDATE that a pass or a pattern step queued with the profile
    given in updates for its owner, by name. Gives the trace, and keeps each rollup's prompt in
    prompts, by period, each pass's by "decide" and its day, and each
    pattern step's by "pattern" and its week, when it is given."""
    trace = []
    while (task := palace.next_task()) is not None:
        if task.kind.startswith("rollup_"):
            period = period_of(palace, task.id)
            if prompts is not None:
                prompts[period] = task.prompt
            value = (outputs or {}).get(period) or output(period)
            assert palace.complete_task(task.id, json.dumps(
                value, ensure_ascii=False)), period
            trace.append(period)
        elif task.kind == PASS:
            trace.append(passed(palace, task, passes, prompts))
        elif task.kind == PATTERN:
            trace.append(found(palace, task, patterns, prompts))
        elif _consolidation(palace, task.id) is None:
            name = step_name(palace, task.id)
            given = (updates or {}).get(name.partition(" ")[2])
            assert given is not None, f"no profile is given for {name}"
            assert palace.complete_task(task.id, json.dumps(
                given, ensure_ascii=False)), name
            trace.append(name)
        else:
            trace.append(step_name(palace, task.id))
            assert palace.complete_task(task.id, _answer(palace, task))
    return trace


def passed(palace, task, passes=None, prompts=None):
    """A day's pass answered with the output given in passes for its day,
    or with no further event and no join, its prompt kept in prompts by
    its name when they are given. Gives its name: "decide" and its
    day."""
    name = f"decide {period_of(palace, task.id)}"
    if prompts is not None:
        prompts[name] = task.prompt
    value = (passes or {}).get(name.partition(" ")[2], NOTHING_FURTHER)
    assert palace.complete_task(task.id, json.dumps(
        resolve(palace, None, value), ensure_ascii=False)), name
    return name


def found(palace, task, patterns=None, prompts=None):
    """A week's pattern step answered with the output given in patterns
    for its week, or with no pattern, its prompt kept in prompts by its
    name when they are given. Gives its name: "pattern" and its week."""
    name = f"pattern {period_of(palace, task.id)}"
    if prompts is not None:
        prompts[name] = task.prompt
    value = (patterns or {}).get(name.partition(" ")[2], NO_PATTERN)
    assert palace.complete_task(task.id, json.dumps(
        resolve(palace, None, value), ensure_ascii=False)), name
    return name


def next_summary(palace, passes=None):
    """The next rollup's task, running, each day's pass and each week's
    pattern step taken before it answered as run() answers it."""
    while (task := palace.next_task()).kind in (PASS, PATTERN):
        if task.kind == PASS:
            passed(palace, task, passes)
        else:
            found(palace, task)
    return task


def rolled_up(palace, kind, now, outputs=None, patterns=None,
              updates=None):
    """Every period of a kind that is due at now summarised through the
    door, with the finer periods each waits for: the palace's clock set to
    now, and left there, the rollups requested and every task worked as
    run() works it, a week's pattern step with the output patterns gives
    for its week, and each UPDATE it queues with the profile updates gives
    for its owner. Gives the trace."""
    palace._clock = lambda: now
    palace.request_rollup(kind)
    return run(palace, outputs, patterns=patterns, updates=updates)


def of_the_chain(task):
    """Whether a task, as the door lists it, is a rollup's, a day's pass's
    or a week's pattern step's."""
    return task["kind"].startswith("rollup_") or task["kind"] in (PASS,
                                                                  PATTERN)


def pending(palace):
    """The periods of the pending tasks of rollups, a day's pass's and a
    week's pattern step's included, oldest first."""
    return [period_of(palace, task["id"])
            for task in reversed(palace.tasks(state="pending"))
            if of_the_chain(task)]


def inputs(palace):
    """The kind and the input of every task of rollups, a day's pass's and
    a week's pattern step's included, oldest first."""
    return [task_input(palace, task["id"])
            for task in reversed(palace.tasks(limit=1000))
            if of_the_chain(task)]


def passes(palace):
    """The tasks of the days' passes as the door lists them, oldest
    first."""
    return [task for task in reversed(palace.tasks(limit=1000))
            if task["kind"] == PASS]


def rollup_tasks(palace, kind=None):
    """The rollup tasks as the door lists them, oldest first."""
    return [task for task in reversed(palace.tasks(limit=1000))
            if task["kind"].startswith("rollup_")
            and kind in (None, task["kind"])]


def summaries(palace):
    """Every summary, by its kind and first day: its text and whether it
    is stale."""
    return {(kind, first_day): (text, bool(stale))
            for kind, first_day, text, stale in palace._query(
                "SELECT kind, first_day, text, stale FROM summaries")}


def stale(palace):
    """The summaries marked stale, by kind and first day."""
    return {key for key, (_, marked) in summaries(palace).items()
            if marked}


def patterns_of(palace, week=None, replaced=False):
    """The patterns, of a week by its Monday when one is given, by id:
    each its id, its entity, its week, its text, the episodes it rests on,
    the task that wrote it and the task that superseded it; the live ones
    alone, or with replaced, those superseded too."""
    found = []
    for id, entity, monday, text, task, by in palace._query(
            "SELECT id, entity, week, text, task, replaced_by FROM patterns "
            "WHERE (? IS NULL OR week = ?) AND (? OR replaced_by IS NULL) "
            "ORDER BY id", (week, week, replaced)):
        episodes = tuple(episode for (episode,) in palace._query(
            "SELECT episode FROM pattern_episodes WHERE pattern = ? "
            "ORDER BY episode", (id,)))
        found.append((id, entity, monday, text, episodes, task, by))
    return found


def reasons(palace, task):
    """The reasons kept for a task's next attempt."""
    [(stored,)] = palace._query("SELECT reasons FROM tasks WHERE id = ?",
                                (task,))
    return json.loads(stored)


def _consolidation(palace, task):
    """The consolidation a task belongs to, or None."""
    [(found,)] = palace._query("SELECT consolidation FROM tasks WHERE id = ?",
                               (task,))
    return found


def _answer(palace, task):
    """A consolidation's task answered with its session's own output."""
    [(session,)] = palace._query(
        "SELECT session FROM consolidations JOIN tasks "
        "ON tasks.consolidation = consolidations.id WHERE tasks.id = ?",
        (task.id,))
    value = fixture(SESSIONS[session])(task, step_name(palace, task.id))
    return as_output(palace, session, value)
