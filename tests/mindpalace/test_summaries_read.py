"""Who reads which summaries: a reader that wants a few days asks the store
for theirs alone, and never reads every summary there is. The session's
context reads the day summaries of its five days; a retrieval by date, or
of a period, the summaries of the periods it gives; and a rollup's task
the summaries of the year its period belongs to, which hold every period
it waits on or may queue. A request for rollups surveys the whole record,
and reads every summary."""

from datetime import date

import pytest
from session_fixtures import AGENT, USER
from shared_support import at as at_sgt
from consolidation_runner import beside
from context_support import at as at_cet
from retrieval_support import world  # noqa: F401
from rollup_support import AFTER_2026, Said, run, written

from mindpalace.logic.periods import Period
from mindpalace.store.sqlite import SqliteUnit


def read(monkeypatch):
    """Every summary the store gives back, as it gives it, from now on."""
    found = []
    original = SqliteUnit.summaries

    def recorded(self, *args, **kwargs):
        summaries = original(self, *args, **kwargs)
        found.extend(summaries)
        return summaries

    monkeypatch.setattr(SqliteUnit, "summaries", recorded)
    return found


def summarise(palace, key, kind, first_day, text):
    """A period's summary, written beside the door by a task of its own,
    whether or not the period holds anything, so that a read can be shown
    to pass over the summaries of other periods."""
    with beside(palace, key) as unit:
        task = unit.add_task("test-summary", {}, AFTER_2026)
        unit.put_summary(kind, first_day, text, AFTER_2026, task)


def kept(found):
    return sorted((summary.kind, summary.first_day) for summary in found)


# The session's context.

def test_the_context_reads_the_summaries_of_its_five_days_alone(palace, key,
                                                                monkeypatch):
    palace.set_parties(AGENT, USER)
    for day in range(1, 21):
        summarise(palace, key, "day", date(2026, 12, day), f"Day {day}.")
    found = read(monkeypatch)
    part = palace.build_context("s-1", at_cet(10, 23, 30))[4].text
    assert "Day 4." in part and "Day 8." in part
    assert kept(found) == [("day", date(2026, 12, day))
                           for day in range(4, 9)]


# Retrieval.

SPAN = Period("month", date(2026, 12, 1)).span()


@pytest.fixture
def summarised_around(world):
    """Summaries of December 2026, of its weeks and of one of its days, and
    of periods outside it on either side."""
    for kind, first_day in (
            ("year", date(2026, 1, 5)), ("month", date(2026, 11, 2)),
            ("week", date(2026, 11, 30)), ("day", date(2026, 12, 6)),
            ("month", date(2026, 12, 7)), ("week", date(2026, 12, 7)),
            ("day", date(2026, 12, 8)), ("week", date(2026, 12, 14)),
            ("day", date(2027, 1, 4)), ("month", date(2027, 1, 4))):
        summarise(world.palace, world.key, kind, first_day,
                  f"The {kind} of {first_day}.")
    return world


def test_a_retrieval_by_date_reads_the_summaries_of_what_it_gives(
        summarised_around, monkeypatch):
    found = read(monkeypatch)
    rows = summarised_around.palace.retrieve(date="2026-12")
    assert "The month of 2026-12-07." in rows[0].text
    assert found and all(SPAN[0] <= summary.first_day <= SPAN[1]
                         for summary in found)
    del found[:]
    rows = summarised_around.palace.retrieve(date="2026-12-08")
    assert "The day of 2026-12-08." in rows[0].text
    assert kept(found) == [("day", date(2026, 12, 8))]


def test_a_retrieval_of_a_period_reads_the_summaries_of_what_it_gives(
        summarised_around, monkeypatch):
    found = read(monkeypatch)
    rows = summarised_around.palace.retrieve(of="week:20261207")
    assert "The day of 2026-12-08." in rows[1].text
    first, last = Period("week", date(2026, 12, 7)).span()
    assert found and all(first <= summary.first_day <= last
                         for summary in found)


def test_a_retrieval_by_entity_or_words_reads_no_summary(summarised_around,
                                                         monkeypatch):
    found = read(monkeypatch)
    summarised_around.palace.retrieve(entity="Marta")
    summarised_around.palace.retrieve(words="bakery")
    assert found == []


# Rollups.

def test_a_rollups_task_reads_the_summaries_of_its_year_alone(palace, key,
                                                              monkeypatch):
    written(palace, Said("Jonah Price sang at the station.",
                         at_sgt(2026, 12, 7, 18)))
    with beside(palace, key) as unit:
        task = unit.add_task("test-summary", {}, AFTER_2026)
        for first_day in (date(2025, 12, 1), date(2027, 6, 7)):
            unit.put_summary("day", first_day, "Elsewhere.", AFTER_2026,
                             task)
    palace._clock = lambda: AFTER_2026
    assert palace.request_rollup("week") == 4
    found = read(monkeypatch)
    assert run(palace) == ["day:20261207", "week:20261207"]
    first, last = Period("year", date(2026, 1, 1)).span()
    assert ("day", date(2026, 12, 7)) in kept(found)
    assert all(first <= summary.first_day <= last for summary in found)


def test_a_request_for_rollups_reads_every_summary(palace, key, monkeypatch):
    with beside(palace, key) as unit:
        task = unit.add_task("test-summary", {}, AFTER_2026)
        for first_day in (date(2025, 12, 1), date(2027, 6, 7)):
            unit.put_summary("day", first_day, "Elsewhere.", AFTER_2026,
                             task)
    palace._clock = lambda: AFTER_2026
    found = read(monkeypatch)
    assert palace.request_rollup("year") == 0
    assert kept(found) == [("day", date(2025, 12, 1)),
                           ("day", date(2027, 6, 7))]
