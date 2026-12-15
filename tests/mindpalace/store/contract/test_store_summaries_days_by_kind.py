"""Summaries read by a range of days, kind by kind, for every adapter: no
day, a first day alone, a last day alone, both, the same day as first and
last, a first day after the last, and a range that holds none, each for a
day, a week, a month and a year, with the summaries of the other kinds
kept beside them and never given."""

from datetime import date, datetime, timedelta, timezone

import pytest

SGT = timezone(timedelta(hours=8))
NOON = datetime(2026, 12, 7, 12, 0, tzinfo=SGT)

# Three summaries of each kind, each under a day its period may be kept
# under, and the kinds side by side on some days.
KEPT = {
    "day": (date(2026, 1, 5), date(2026, 12, 7), date(2027, 1, 4)),
    "week": (date(2026, 1, 5), date(2026, 12, 7), date(2027, 1, 4)),
    "month": (date(2026, 1, 5), date(2026, 12, 7), date(2027, 1, 4)),
    "year": (date(2025, 1, 6), date(2026, 1, 5), date(2027, 1, 4)),
}

FIRST, MIDDLE, LAST = 0, 1, 2


@pytest.fixture
def kept(store):
    with store.write() as unit:
        task = unit.add_task("rollup_day", {}, NOON)
        for kind, days in KEPT.items():
            for day in days:
                unit.put_summary(kind, day, f"The {kind} of {day}.", NOON,
                                 task)
    return store


def read(store, kind, first=None, last=None):
    with store.read() as unit:
        found = unit.summaries(kind, first, last)
    assert {summary.kind for summary in found} <= {kind}
    assert [summary.text for summary in found] == [
        f"The {kind} of {summary.first_day}." for summary in found]
    return [summary.first_day for summary in found]


@pytest.mark.parametrize("kind", KEPT)
def test_each_range_of_days_gives_the_summaries_of_its_kind_within_it(
        kept, kind):
    days = KEPT[kind]
    before, after = days[0] - timedelta(days=1), days[2] + timedelta(days=1)
    assert read(kept, kind) == list(days)
    assert read(kept, kind, first=days[MIDDLE]) == list(days[MIDDLE:])
    assert read(kept, kind, last=days[MIDDLE]) == list(days[:MIDDLE + 1])
    assert read(kept, kind, days[FIRST], days[MIDDLE]) == \
        list(days[:MIDDLE + 1])
    assert read(kept, kind, days[MIDDLE], days[MIDDLE]) == [days[MIDDLE]]
    assert read(kept, kind, days[LAST], days[FIRST]) == []
    assert read(kept, kind, days[MIDDLE] + timedelta(days=1),
                days[LAST] - timedelta(days=1)) == []
    assert read(kept, kind, last=before) == []
    assert read(kept, kind, first=after) == []
    assert read(kept, kind, date.min, date.max) == list(days)
