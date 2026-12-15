"""Two sessions of one day for the tests of the day's pass, consolidated by
the runner of consolidation_runner.py, and the outputs, written as the
templates ask, that stand in for the model: the pass's, the UPDATEs it
queues, and the day's summary after it.

    d-1  Mon 14 Dec, morning   a knee that hurt on a run; the Fenwick
                               10k entered, an event; what Quill told
                               Jonah Price of a sore knee; a run with
                               Ada Lind of the running club
    d-2  Mon 14 Dec, evening   the knee, on the stairs at the depot; the
                               10k's entry fee paid; another run with
                               Ada Lind, after work

Each part's DECIDE judged its own episodes: the morning's made the entry
an event, and nothing else changed a profile, an ache mentioned once
passing and a run being a run; the evening's found nothing, the entry
being in the profile already. Read whole, the day shows what neither part
could: the same knee hurt twice, an ache that came back; Ada Lind ran with
Jonah Price twice, a change in what the two do together; and the fee is a
step of the entry, which joins its event. What Quill told Jonah Price of
the knee is Quill's claim, which Jonah Price did not confirm, and joins
nothing.

The rows, by id, once both sessions are consolidated:

    episode 1  07:40  the knee on the run
    episode 2  07:40  the entry, joined to event 1
    episode 3  07:41  what Quill told Jonah Price
    episode 4  07:43  the run with Ada Lind
    episode 5  19:30  the knee on the stairs
    episode 6  19:30  the fee
    episode 7  19:33  the run after work
    event 1    07:40  the entry, changing Jonah Price

with the entities Quill [1], Jonah Price [2] and Ada Lind [3], and the
parties' relationship [1]."""

from datetime import datetime

from session_fixtures import (
    AGENT,
    CET,
    USER,
    Ent,
    Ep,
    Ev,
    Msg,
    Pair,
    Session,
    at,
    episode,
    profile,
)
from consolidation_runner import consolidate

ADA = "Ada Lind"

# When Monday 14 December 2026 has ended, and its week has not.
TUESDAY = datetime(2026, 12, 15, 12, 0, tzinfo=CET)

# When the week of Monday 14 December 2026 has ended.
NEXT_WEEK = datetime(2026, 12, 21, 12, 0, tzinfo=CET)

DAY = "day:20261214"

MORNING = Session(
    id="d-1",
    segment_tokens=None,
    messages=[
        (at(14, 7, 40), "user", "Morning, Quill! My left knee hurt on my "
         "run just now. Good news, though: I've entered the Fenwick 10k, on "
         "7 March.", None),
        (at(14, 7, 41), "agent", "Well done on the entry! A knee that hurts "
         "on a run should be rested.", None),
        (at(14, 7, 43), "user", "Ada Lind from the running club ran with me "
         "this morning.", None),
    ],
    extract=[{
        "new_entities": [
            {"name": ADA, "aliases": [],
             "index_line": "A member of Jonah Price's running club."},
        ],
        "episodes": [
            episode("Jonah Price's left knee hurt on his morning run.",
                    [Ent(USER)], Msg("knee hurt on my run")),
            episode("Jonah Price has entered the Fenwick 10k on 7 March "
                    "2027.", [Ent(USER)], Msg("entered the Fenwick 10k")),
            episode("Quill told Jonah Price that a knee that hurts on a run "
                    "should be rested.", [Ent(AGENT), Ent(USER)],
                    Msg("should be rested")),
            episode("Ada Lind ran with Jonah Price on his morning run.",
                    [ADA, Ent(USER)], Msg("ran with me")),
        ],
    }],
    decide=[{
        "events": [
            {"text": "Jonah Price has entered the Fenwick 10k on 7 March "
                     "2027.",
             "episodes": [Ep("has entered the Fenwick 10k")],
             "entities": [Ent(USER)], "pairs": []},
        ],
    }],
    update={
        USER: profile(
            state=["As of 14 December 2026, Jonah Price has entered the "
                   "Fenwick 10k on 7 March 2027."],
            index_line="Jonah Price, who has entered the Fenwick 10k."),
    },
)

EVENING = Session(
    id="d-2",
    segment_tokens=None,
    messages=[
        (at(14, 19, 30), "user", "Evening! My knee hurt on the stairs at the "
         "depot on my way out. I paid the entry fee for the 10k, too.", None),
        (at(14, 19, 31), "agent", "Rest it tonight, Jonah.", None),
        (at(14, 19, 33), "user", "And Ada ran with me after work.", None),
    ],
    extract=[{
        "new_entities": [],
        "episodes": [
            episode("Jonah Price's left knee hurt on the stairs at the "
                    "depot.", [Ent(USER)], Msg("stairs at the depot")),
            episode("Jonah Price paid the entry fee for the Fenwick 10k.",
                    [Ent(USER)], Msg("paid the entry fee")),
            episode("Ada Lind ran with Jonah Price after work.",
                    [Ent(ADA), Ent(USER)], Msg("after work")),
        ],
    }],
    decide=[{"events": []}],
    update={},
)

# The pass's output for the day: the knee's two episodes and the two runs
# made further events, and the fee joined to the entry.
FOUND = {
    "events": [
        {"text": "Jonah Price's left knee hurt on his morning run, and "
                 "again on the stairs at the depot.",
         "episodes": [Ep("knee hurt on his morning run"),
                      Ep("stairs at the depot")],
         "entities": [Ent(USER)], "pairs": []},
        {"text": "Ada Lind ran with Jonah Price on his morning run, and "
                 "again after work.",
         "episodes": [Ep("ran with Jonah Price on his morning run"),
                      Ep("ran with Jonah Price after work")],
         "entities": [], "pairs": [Pair(USER, ADA)]},
    ],
    "joins": [
        {"episode": Ep("paid the entry fee"),
         "event": Ev("has entered the Fenwick 10k")},
    ],
}

# The profiles the UPDATEs the pass queues rewrite, by the name each
# UPDATE goes by.
UPDATES = {
    USER: profile(
        state=["As of 14 December 2026, Jonah Price has entered the Fenwick "
               "10k on 7 March 2027.",
               "On 14 December 2026, Jonah Price's left knee hurt on his "
               "morning run, and again on the stairs at the depot."],
        index_line="Jonah Price, who has entered the Fenwick 10k."),
    f"{USER} & {ADA}": profile(
        state=["On 14 December 2026, Ada Lind ran with Jonah Price on his "
               "morning run, and again after work."],
        for_each_other=[],
        index_line="Jonah Price and Ada Lind, of his running club."),
}

# The day's summary, written from its rows once the pass has stored.
SUMMARY = {"summary": (
    "As of 14 December 2026, Jonah Price has entered the Fenwick 10k on 7 "
    "March 2027. Quill told Jonah Price that a knee that hurts on a run "
    "should be rested. Jonah Price's left knee hurt on his morning run, and "
    "again on the stairs at the depot, and Ada Lind ran with Jonah Price on "
    "his morning run, and again after work.")}


def the_day(palace):
    """Both sessions consolidated through the door, each whole, and the
    clock set on the Tuesday after, when the day has ended."""
    palace._clock = lambda: at(14, 21, 0)
    for session in (MORNING, EVENING):
        consolidation, _, _ = consolidate(palace, session)
        assert palace.consolidation(consolidation)["state"] == "done"
    palace._clock = lambda: TUESDAY
    return palace


def pass_running(palace):
    """The day's pass, its rollup requested and the task taken: running,
    with its call to be made."""
    assert palace.request_rollup("day") == 2
    task = palace.next_task()
    assert task.kind == "decide_day"
    return task
