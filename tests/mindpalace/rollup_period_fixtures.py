"""Carried, as data alone. Invented rollups of the sessions of
session_fixtures.py, with the model's output for each period
as fixtures.

After the three sessions are consolidated, these periods hold something:

    day:20261207    the apple, the depot, the list, the market
    day:20261208    the stomach ache; Marta Kovač met
    day:20261210    the stomach ache gone; the pottery course
    week:20261207   those three days
    month:202602    the correction, of February and of no week in it
    month:202612    the week from 7 December
    year:2026       February and December

March holds nothing once s-3's correction replaces the move that s-1
dated to March, with its event.

S4 is a fourth session, on Wednesday 6 January 2027, in which Jonah Price
tells of something that happened on 8 December 2026: a late addition to a
day already summarised, which makes that day's summary stale, with the
week's, December's and the year's above it. REBUILT holds the outputs that
write them again.

No output joins the apple to the stomach ache: each is said in a sentence
of its own."""

from datetime import datetime

from session_fixtures import CET, USER, Ent, Msg, Session, \
    episode

# When the year 2026 has ended: its last week ends on Sunday 3 January
# 2027.
AFTER_THE_YEAR = datetime(2027, 1, 5, 10, 0, tzinfo=CET)

D7 = ("Jonah Price ate an apple at lunch, sitting on the loading bay wall at "
      "the depot. As of 7 December 2026, Jonah Price's depot is "
      "short-staffed until the new year. Quill made Jonah Price a list of "
      "cheap things to do in Fenwick on a Saturday, and Jonah Price means to "
      "try the Saturday market on Mill Lane on 12 December 2026.")

D8 = ("Jonah Price met his neighbour Marta Kovač, who lives at number 12, "
      "and Marta Kovač brought a loaf round. In the evening Jonah Price had "
      "had a stomach ache since the afternoon. Marta Kovač runs the bakery "
      "on Mill Lane.")

D10 = ("In the evening Jonah Price's stomach ache had gone. Jonah Price "
       "starts a pottery course at the community hall on 9 January 2027, and "
       "Marta Kovač talked him into the pottery course, which she goes to "
       "too.")

W7 = ("On 7 December 2026 Jonah Price ate an apple at lunch at the depot. "
      "As of 7 December 2026, Jonah Price's depot is short-staffed until the "
      "new year, and Jonah Price means to try the Saturday market on Mill "
      "Lane on 12 December 2026, from a list of cheap things to do in "
      "Fenwick that Quill made him. On 8 December 2026 Jonah Price met his "
      "neighbour Marta Kovač, who lives at number 12, runs the bakery on "
      "Mill Lane and brought a loaf round. Jonah Price had a stomach ache on "
      "8 December 2026, and on 10 December 2026 it had gone. Jonah Price "
      "starts a pottery course at the community hall on 9 January 2027, "
      "which Marta Kovač talked him into and goes to too.")

FEBRUARY = ("Jonah Price moved to Fenwick in February 2026, not in March "
            "2026 as recorded before.")

DECEMBER = ("In the week from 7 December 2026 Jonah Price met his neighbour "
            "Marta Kovač, who runs the bakery on Mill Lane. As of 7 December "
            "2026, Jonah Price's depot is short-staffed until the new year. "
            "Jonah Price starts a pottery course at the community hall on 9 "
            "January 2027, which Marta Kovač talked him into.")

YEAR = ("Jonah Price moved to Fenwick in February 2026, not in March 2026 as "
        "recorded before. In December 2026 Jonah Price met his neighbour "
        "Marta Kovač, who runs the bakery on Mill Lane. Jonah Price starts a "
        "pottery course at the community hall on 9 January 2027, which Marta "
        "Kovač talked him into.")

SUMMARIES = {
    "day:20261207": {"summary": D7},
    "day:20261208": {"summary": D8},
    "day:20261210": {"summary": D10},
    "week:20261207": {"summary": W7},
    "month:202602": {"summary": FEBRUARY},
    "month:202612": {"summary": DECEMBER},
    "year:2026": {"summary": YEAR},
}

S4 = Session(
    id="s-4",
    segment_tokens=None,
    messages=[
        (datetime(2027, 1, 6, 19, 0, tzinfo=CET), "user", "Happy new year, "
         "Quill! I forgot to tell you: on Tuesday 8 December I took the bus "
         "to the depot for the first time.", None),
        (datetime(2027, 1, 6, 19, 1, tzinfo=CET), "agent", "Happy new year, "
         "Jonah!", None),
    ],
    extract=[{
        "new_entities": [],
        "episodes": [
            episode("Jonah Price took the bus to the depot for the first "
                    "time.", [Ent(USER)], Msg("took the bus"), "2026-12-08"),
        ],
    }],
    decide=[{"events": []}],
    update={},
)

# The bus to the depot, added to each summary it reaches.
BUS = "Jonah Price took the bus to the depot for the first time."

REBUILT = {
    "day:20261208": {"summary": f"{BUS} {D8}"},
    "week:20261207": {"summary": W7.replace(
        "On 8 December 2026 Jonah Price met",
        "On 8 December 2026 Jonah Price took the bus to the depot for the "
        "first time, and met")},
    "month:202612": {"summary": DECEMBER.replace(
        "In the week from 7 December 2026 Jonah Price met",
        "In the week from 7 December 2026 Jonah Price took the bus to the "
        "depot for the first time, and met")},
    "year:2026": {"summary": YEAR.replace(
        "In December 2026 Jonah Price met",
        "In December 2026 Jonah Price took the bus to the depot for the "
        "first time and met")},
}
