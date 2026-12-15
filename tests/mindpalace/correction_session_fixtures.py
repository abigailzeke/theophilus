"""Carried, as data alone. An invented correction, with the model's outputs
as fixtures: S5, a fifth session, on Thursday 7 January 2027, after the
three sessions of session_fixtures.py are consolidated, S3
with its correction resolved, and their periods summarised with the
outputs of rollup_period_fixtures.py.

Jonah Price says that his neighbour Marta Kovač lives at number 14, not at
number 12. Number 12 was recorded on Tuesday 8 December 2026, a day already
summarised, in the episode of his meeting her, which joined an event with
the loaf she brought round, and that event changed Marta Kovač's profile
and the profile of their relationship:

    episode   Jonah Price met his
              neighbour Marta Kovač,
              who lives at number 12.
      │  replaced by the correction
      v
    event     the meeting and the loaf
      │  replaced by the event the
      │  correction joins; the loaf
      │  follows it
      v
    profiles  Marta Kovač; Jonah Price
              and Marta Kovač

The correction is written as EXTRACT's prompt asks, as the correct fact in
the form and with the time the fact it corrects had: Tuesday 8 December.
Its second episode, said after it, joins no event, and is recorded after
the correction, so no selection may name it.

REBUILT holds the outputs that write again the summaries the correction
made stale: the day, its week, December and the year."""

from datetime import datetime

from session_fixtures import (
    CET,
    USER,
    Ent,
    Ep,
    Ev,
    Msg,
    Pair,
    Session,
    episode,
    profile,
)
from rollup_period_fixtures import D8, DECEMBER, W7, YEAR

# The correction's sentence, and the episode and the event it puts right.
CORRECTION = ("Jonah Price met his neighbour Marta Kovač, who lives at number "
              "14, not at number 12.")
WRONG = "Jonah Price met his neighbour Marta Kovač, who lives at number 12."
WRONG_EVENT = ("Jonah Price met his neighbour Marta Kovač, who lives at "
               "number 12, on 8 December 2026, and she brought a loaf round.")
RIGHT_EVENT = ("Jonah Price met his neighbour Marta Kovač, who lives at "
               "number 14, not at number 12 as recorded before, on 8 December "
               "2026, and she brought a loaf round.")

S5 = Session(
    id="s-5",
    segment_tokens=None,
    messages=[
        (datetime(2027, 1, 7, 19, 0, tzinfo=CET), "user", "Evening, Quill. "
         "One thing to put right: I told you Marta lives at number 12. She's "
         "at number 14, the blue door. I always mix them up.", None),
        (datetime(2027, 1, 7, 19, 1, tzinfo=CET), "agent", "Number 14, the "
         "blue door. Thanks, Jonah.", None),
        (datetime(2027, 1, 7, 19, 3, tzinfo=CET), "user", "The depot's been "
         "mad since the holidays, too.", None),
    ],
    extract=[{
        "new_entities": [],
        "episodes": [
            episode(CORRECTION, [Ent(USER), Ent("Marta Kovač")],
                    Msg("number 14"), "2026-12-08", kind="correction"),
            episode("Jonah Price's depot has been busy since the holidays.",
                    [Ent(USER)], Msg("mad since")),
        ],
    }],
    select={"number 14": [{"answer": Ep(WRONG)}]},
    decide=[{
        "events": [
            {"text": RIGHT_EVENT, "episodes": [Ep("number 14")],
             "entities": [Ent("Marta Kovač")],
             "pairs": [Pair(USER, "Marta Kovač")],
             "replaces": Ev("who lives at number 12, on 8 December")},
        ],
    }],
    update={
        # The replaced episode concerns Jonah Price too, whose profile
        # never held the number, and is written again as it was.
        USER: profile(
            facts=["Jonah Price moved to Fenwick in February 2026."],
            state=["As of 10 December 2026, Jonah Price starts a pottery "
                   "course at the community hall on 9 January 2027."],
            index_line="Jonah Price, who moved to Fenwick in February "
                       "2026."),
        "Marta Kovač": profile(
            facts=["Marta Kovač is Jonah Price's neighbour, at number 14.",
                   "Marta Kovač runs the bakery on Mill Lane."],
            state=["As of 10 December 2026, Marta Kovač goes to the pottery "
                   "course at the community hall."],
            index_line="Jonah Price's neighbour at number 14, who runs the "
                       "bakery on Mill Lane."),
        f"{USER} & Marta Kovač": profile(
            facts=["Jonah Price and Marta Kovač are neighbours, and met on "
                   "8 December 2026."],
            for_each_other=[
                "Marta Kovač brought a loaf round to Jonah Price when they "
                "met on 8 December 2026.",
                "Marta Kovač talked Jonah Price into the pottery course at "
                "the community hall, which she goes to too."],
            index_line="Neighbours: Jonah Price, and Marta Kovač at number "
                       "14."),
    },
)

S5_STEPS = ["extract 1", "select 1", "decide 1", f"update {USER}",
            "update Marta Kovač", f"update {USER} & Marta Kovač"]

# The day as written again, from its rows as they are now.
D8_REBUILT = D8.replace("who lives at number 12", "who lives at number 14")

REBUILT = {
    "day:20261208": {"summary": D8_REBUILT},
    "week:20261207": {"summary": W7.replace("who lives at number 12",
                                            "who lives at number 14")},
    # Neither December's summary nor the year's gives the number, so each
    # is written again as it was.
    "month:202612": {"summary": DECEMBER},
    "year:2026": {"summary": YEAR},
}
