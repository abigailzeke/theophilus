"""retrieve over the three invented sessions of
session_fixtures.py, consolidated through the door, s-3's
correction resolved, with Tuesday's summary written by its rollup: a few
retrievals as the model is given them, an episode opened to its message
among them, made again and compared with retrieve_sample.txt; and
no row of any of them, or of a few more, that holds the apple at lunch
beside the stomach ache."""

import json
from datetime import datetime
from pathlib import Path

import pytest
from session_fixtures import AGENT, CET, SESSIONS
from consolidation_runner import consolidate, task_input
from rollup_support import passed

SAMPLE = Path(__file__).with_name("retrieve_sample.txt")

# Tuesday's summary, so that the sample shows a summary coming before what
# it summarises.
TUESDAY = ("Jonah Price met his neighbour Marta Kovač, who lives at number "
           "12, runs the bakery on Mill Lane and brought a loaf round. In the "
           "evening Jonah Price had had a stomach ache since the afternoon.")

# A call's before that stands for the more row that ended the call before.
FOLLOWS = "<the more row above>"

CALLS = [
    {"entity": "Jonah Price"},
    {"entity": "Marta"},
    {"words": "stomach ache"},
    {"words": "pottery"},
    {"date": "2026-12-08"},
    {"date": "2026-12"},
    {"date": "2026"},
    {"date": "2026-02"},
    {"of": "week:20261207"},
    {"of": "relationship:3"},
    {"of": "event:6"},
    {"of": "episode:13"},
    {"entity": "Jonah Price", "limit": 3},
    {"entity": "Jonah Price", "before": FOLLOWS, "limit": 3},
    {"entity": "Jonah Price", "before": FOLLOWS, "limit": 3},
]

SAMPLE_HEADER = """\
Retrievals from the three invented sessions of
session_fixtures.py, consolidated, with Tuesday's summary
written by its rollup and no other day's: each call to retrieve, then each
row it returns, with its ID, its kind, its time and its text, whole. A row
with no time says none. The last three calls are one list read three rows
at a time: each page that leaves rows unread ends with a more row, and the
next call gives its ID as before. test_retrieve_sample.py makes the calls
again and compares.
"""


def consolidate_all(palace):
    """The three sessions consolidated, and Tuesday summarised: of the days'
    rollups, Monday's pass fails twice, which holds Monday's summary back,
    Tuesday's and Thursday's passes add nothing, and Thursday's summary is
    never taken."""
    palace._clock = lambda: datetime(2026, 12, 10, 23, 0, tzinfo=CET)
    for session in SESSIONS:
        consolidation, _, _ = consolidate(palace, session)
        assert palace.consolidation(consolidation)["state"] == "done"
    palace._clock = lambda: datetime(2026, 12, 11, 12, 0, tzinfo=CET)
    assert palace.request_rollup("day") == 6
    monday = palace.next_task()
    assert task_input(palace, monday.id) == (
        "decide_day", {"period": "day:20261207", "up_to": "day"})
    palace.fail_task(monday.id, "the provider timed out")
    assert palace.next_task().id == monday.id
    palace.fail_task(monday.id, "the provider timed out")
    for day in ("day:20261208", "day:20261210"):
        assert passed(palace, palace.next_task()) == f"decide {day}"
    tuesday = palace.next_task()
    assert task_input(palace, tuesday.id)[1]["period"] == "day:20261208"
    assert palace.complete_task(tuesday.id, json.dumps({"summary": TUESDAY}))
    return palace


@pytest.fixture
def consolidated(palace):
    return consolidate_all(palace)


def retrievals(palace, calls):
    """Each call with the arguments it was made with, and its rows."""
    found = []
    for arguments in calls:
        if arguments.get("before") == FOLLOWS:
            arguments = {**arguments, "before": found[-1][1][-1].id}
        found.append((arguments, palace.retrieve(**arguments)))
    return found


def sample(palace):
    """The calls and their rows, as retrieve_sample.txt holds
    them."""
    sections = [SAMPLE_HEADER]
    for arguments, rows in retrievals(palace, CALLS):
        listed = ", ".join(f"{name}={value!r}"
                           for name, value in arguments.items())
        sections.append(f"\n===== retrieve({listed}): {len(rows)} "
                        f"row{'' if len(rows) == 1 else 's'} =====\n")
        for row in rows:
            when = row.time.isoformat() if row.time else "no time"
            sections.append(f"\n--- {row.id} | {row.kind} | {when}\n"
                            f"{row.text}\n")
    return "".join(sections)


def test_the_retrievals_are_the_sample(consolidated):
    text = sample(consolidated)
    assert AGENT in text
    assert text == SAMPLE.read_text(encoding="utf-8")


def test_no_retrieval_of_the_sample_links_the_apple_to_the_stomach_ache(
        consolidated):
    more = [{"date": "2026-12-07"}, {"of": "day:20261208"},
            {"words": "apple stomach ache lunch"}]
    for _, rows in retrievals(consolidated, CALLS + more):
        for row in rows:
            assert not ("apple" in row.text and "stomach" in row.text), row
