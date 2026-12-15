"""Three sessions of one week for the tests of the week's pattern step,
consolidated by the runner of consolidation_runner.py, and the outputs,
written as the templates ask, that stand in for the model: each day's
pass and summary, the pattern step's, and the week's summary after it.

    w-1  Mon 14 Dec, morning   a run along the canal, and Ada Lind's with
                               Jonah Price; what Quill told Jonah Price
                               of running before breakfast
    w-2  Wed 16 Dec, evening   another run, and Ada Lind's again; the knee
                               on the run and again on the stairs; the
                               Fenwick 10k entered, an event
    w-3  Mon 21 Dec, morning   told the Monday after: the walk in the Peak
                               District over the weekend, the knee on
                               Sunday, and a swim on Thursday

Wednesday's pass makes the knee's two episodes one further event, an ache
that came back within the day. Read whole, the week shows that Jonah
Price ran on two days, that his knee hurt on two days, Wednesday's two
tellings counting for one, and that Ada Lind ran with him on two days.
The walk is one telling of the weekend, which counts for its Saturday
alone, and what Quill told Jonah Price is Quill's claim: no pattern rests
on either.

The rows, by id, once the three sessions are consolidated:

    episode 1   Mon 07:40       the run
    episode 2   Mon 07:40       Ada Lind's run
    episode 3   Mon 07:41       what Quill told Jonah Price
    episode 4   Wed 19:30       the run
    episode 5   Wed 19:30       Ada Lind's run
    episode 6   Wed 19:30       the knee on the run
    episode 7   Wed 19:31       the knee on the stairs
    episode 8   Wed 19:32       the 10k, joined to event 1
    episode 9   19 to 20 Dec    the walk, the week's own row
    episode 10  Sun 20 Dec      the knee on Sunday
    episode 11  Thu 17 Dec      the swim
    event 1     Wed 19:32       the 10k, changing Jonah Price
    event 2     Wed 19:31       the knee, of Wednesday's pass

with the entities Quill [1], Jonah Price [2] and Ada Lind [3]."""

import json
from datetime import datetime

from session_fixtures import (
    AGENT,
    CET,
    USER,
    Ent,
    Ep,
    Msg,
    Session,
    at,
    episode,
    profile,
)
from consolidation_runner import consolidate, resolve, step_name
from rollup_support import output, passed, period_of, run

ADA = "Ada Lind"

# When the week of Monday 14 December 2026 has ended, and the Monday
# after it too.
AFTER_THE_WEEK = datetime(2026, 12, 22, 12, 0, tzinfo=CET)

WEEK = "week:20261214"
WEDNESDAY = "day:20261216"

MONDAY = Session(
    id="w-1",
    segment_tokens=None,
    messages=[
        (at(14, 7, 40), "user", "Morning, Quill! I ran along the canal "
         "before work, and Ada Lind from the running club ran with me.",
         None),
        (at(14, 7, 41), "agent", "Lovely start. A run before breakfast is "
         "the best kind.", None),
    ],
    extract=[{
        "new_entities": [
            {"name": ADA, "aliases": [],
             "index_line": "A member of Jonah Price's running club."},
        ],
        "episodes": [
            episode("Jonah Price ran along the canal before work.",
                    [Ent(USER)], Msg("I ran along the canal")),
            episode("Ada Lind ran along the canal with Jonah Price.",
                    [ADA, Ent(USER)], Msg("I ran along the canal")),
            episode("Quill told Jonah Price that a run before breakfast is "
                    "the best kind.", [Ent(AGENT), Ent(USER)],
                    Msg("best kind")),
        ],
    }],
    decide=[{"events": []}],
    update={},
)

WEDNESDAY_EVENING = Session(
    id="w-2",
    segment_tokens=None,
    messages=[
        (at(16, 19, 30), "user", "Ran the canal again tonight, with Ada "
         "again. My left knee hurt on the run.", None),
        (at(16, 19, 31), "user", "And again on the stairs after.", None),
        (at(16, 19, 32), "user", "Good news, though: I've entered the "
         "Fenwick 10k.", None),
    ],
    extract=[{
        "new_entities": [],
        "episodes": [
            episode("Jonah Price ran along the canal.", [Ent(USER)],
                    Msg("Ran the canal again")),
            episode("Ada Lind ran along the canal with Jonah Price again.",
                    [Ent(ADA), Ent(USER)], Msg("Ran the canal again")),
            episode("Jonah Price's left knee hurt on the run.", [Ent(USER)],
                    Msg("Ran the canal again")),
            episode("Jonah Price's left knee hurt on the stairs.",
                    [Ent(USER)], Msg("stairs after")),
            episode("Jonah Price has entered the Fenwick 10k.", [Ent(USER)],
                    Msg("entered the Fenwick 10k")),
        ],
    }],
    decide=[{"events": [
        {"text": "Jonah Price has entered the Fenwick 10k.",
         "episodes": [Ep("entered the Fenwick 10k")],
         "entities": [Ent(USER)], "pairs": []},
    ]}],
    update={
        USER: profile(
            state=["As of 16 December 2026, Jonah Price has entered the "
                   "Fenwick 10k."],
            index_line="Jonah Price, who has entered the Fenwick 10k."),
    },
)

MONDAY_AFTER = Session(
    id="w-3",
    segment_tokens=None,
    messages=[
        (at(21, 9, 0), "user", "The weekend was lovely: Ada and I walked in "
         "the Peak District.", None),
        (at(21, 9, 1), "user", "My knee hurt again last night, though.",
         None),
        (at(21, 9, 2), "user", "Oh, and I swam at the lido on Thursday.",
         None),
    ],
    extract=[{
        "new_entities": [],
        "episodes": [
            episode("Jonah Price and Ada Lind walked in the Peak District.",
                    [Ent(USER), Ent(ADA)], Msg("Peak District"),
                    {"from": "2026-12-19", "to": "2026-12-20"}),
            episode("Jonah Price's left knee hurt.", [Ent(USER)],
                    Msg("knee hurt again"), "2026-12-20"),
            episode("Jonah Price swam at the lido.", [Ent(USER)],
                    Msg("swam at the lido"), "2026-12-17"),
        ],
    }],
    decide=[{"events": []}],
    update={},
)

# Wednesday's pass: the knee hurt on the run and again on the stairs, an
# ache that came back within the day.
WEDNESDAYS_PASS = {
    "events": [
        {"text": "Jonah Price's left knee hurt on the run, and again on the "
                 "stairs.",
         "episodes": [Ep("knee hurt on the run"),
                      Ep("knee hurt on the stairs")],
         "entities": [Ent(USER)], "pairs": []},
    ],
    "joins": [],
}

# The profile the UPDATE that pass queues rewrites.
PASS_UPDATES = {
    USER: profile(
        state=["As of 16 December 2026, Jonah Price has entered the Fenwick "
               "10k.",
               "On 16 December 2026, Jonah Price's left knee hurt on the "
               "run, and again on the stairs."],
        index_line="Jonah Price, who has entered the Fenwick 10k."),
}

RAN = ("Jonah Price ran along the canal, as told of two days of the week: "
       "Monday 14 and Wednesday 16 December 2026.")
KNEE = ("Jonah Price's left knee hurt, as told of two days of the week: "
        "Wednesday 16 and Sunday 20 December 2026.")
ADA_RAN = ("Ada Lind ran along the canal with Jonah Price, as told of two "
           "days of the week: Monday 14 and Wednesday 16 December 2026.")

# The pattern step's output for the week.
FOUND = {"patterns": [
    {"entity": Ent(USER), "text": RAN,
     "episodes": [Ep("canal before work"), Ep("ran along the canal.")]},
    {"entity": Ent(USER), "text": KNEE,
     "episodes": [Ep("knee hurt on the run"), Ep("knee hurt on the stairs"),
                  Ep("left knee hurt.")]},
    {"entity": Ent(ADA), "text": ADA_RAN,
     "episodes": [Ep("Ada Lind ran along the canal with Jonah Price."),
                  Ep("with Jonah Price again")]},
]}

# The profiles the UPDATEs the pattern step queues rewrite, by the name
# each UPDATE goes by.
UPDATES = {
    USER: profile(
        state=["As of 16 December 2026, Jonah Price has entered the Fenwick "
               "10k.",
               "On 16 December 2026, Jonah Price's left knee hurt on the "
               "run, and again on the stairs.",
               "In the week from 14 to 20 December 2026, Jonah Price ran "
               "along the canal, as told of two days: 14 and 16 December "
               "2026.",
               "In the week from 14 to 20 December 2026, Jonah Price's left "
               "knee hurt, as told of two days: 16 and 20 December 2026."],
        index_line="Jonah Price, who has entered the Fenwick 10k."),
    ADA: profile(
        state=["In the week from 14 to 20 December 2026, Ada Lind ran along "
               "the canal with Jonah Price, as told of two days: 14 and 16 "
               "December 2026."],
        index_line="A member of Jonah Price's running club."),
}

# The week's summary, written from its days, its own row and its patterns.
SUMMARY = {"summary": (
    "Jonah Price ran along the canal, as told of two days of the week, 14 "
    "and 16 December 2026, and Ada Lind ran with Jonah Price on both. "
    "Jonah Price's left knee hurt, as told of two days of the week, 16 and "
    "20 December 2026. As of 16 December 2026, Jonah Price has entered the "
    "Fenwick 10k. On 17 December 2026 Jonah Price swam at the lido, and from "
    "19 to 20 December 2026 Jonah Price and Ada Lind walked in the Peak "
    "District.")}


def the_week(palace):
    """The three sessions consolidated through the door, each whole, and
    the clock set on the Tuesday after the week, when it has ended."""
    for session, now in ((MONDAY, at(14, 8, 0)),
                         (WEDNESDAY_EVENING, at(16, 20, 0)),
                         (MONDAY_AFTER, at(21, 10, 0))):
        palace._clock = lambda now=now: now
        consolidation, _, _ = consolidate(palace, session)
        assert palace.consolidation(consolidation)["state"] == "done"
    palace._clock = lambda: AFTER_THE_WEEK
    return palace


# What the week's request queues and what follows, up to its pattern step:
# its four days with a row, each a pass and a summary, Monday's and
# Wednesday's passes read with a call, and the UPDATE Wednesday's queues.
BEFORE = ["decide day:20261214", f"decide {WEDNESDAY}", "day:20261214",
          "update Jonah Price", "day:20261216", "day:20261217",
          "day:20261220"]


def pattern_running(palace):
    """The week requested, its days summarised through the door with
    Wednesday's pass and the UPDATE it queues, and the pattern step taken:
    running, with its call to be made."""
    assert palace.request_rollup("week") == 10
    trace = []
    while (task := palace.next_task()).kind != "pattern":
        trace.append(answered(palace, task))
    assert trace == BEFORE
    return task


def answered(palace, task):
    """A task of the week's days answered as run() answers it, Wednesday's
    pass with its further event; gives its name."""
    if task.kind == "decide_day":
        return passed(palace, task, {WEDNESDAY: WEDNESDAYS_PASS})
    if task.kind == "update":
        name = step_name(palace, task.id)
        assert palace.complete_task(task.id, json.dumps(
            resolve(palace, None, PASS_UPDATES[USER]), ensure_ascii=False))
        return name
    period = period_of(palace, task.id)
    assert palace.complete_task(task.id, json.dumps(output(period)))
    return period


def summarised(palace, prompts=None, patterns=None):
    """The week rolled up through the door, with its days as
    pattern_running() takes them, its pattern step answered with patterns,
    FOUND unless given, each UPDATE it queues with UPDATES, and its summary
    with SUMMARY, each prompt kept in prompts as run() keeps it. Gives the
    trace from the pattern step on."""
    task = pattern_running(palace)
    palace.release_task(task.id, "taken again by run()")
    return run(palace, {WEEK: SUMMARY}, prompts, updates=UPDATES,
               patterns={WEEK: FOUND if patterns is None else patterns})
