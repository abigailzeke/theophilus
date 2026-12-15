"""Summaries marked stale: a summary is written from the rows of its period,
so a write that adds a row to a period already summarised leaves that
summary out of date, and every summary above it.

A row belongs to the finest period that contains its range, which the
store keeps with it, and to every period above that one:

  a row of Tue 8 Dec 2026       day, week of Mon 7 Dec, December, 2026
  a row of Sat 5 to Sun 6 Dec   week of Mon 30 Nov, November, 2026
  a row of March 2026           March 2026, 2026

Each kind's write that adds such a row marks them in the same unit as the
write, so that no reader finds the row without its summary marked. Only
summaries that exist are marked, and a request for rollups writes them
again."""

from collections.abc import Iterable
from datetime import date

from ..store.port import Unit
from .periods import kept_under, lineage


def periods_of(rows: Iterable[tuple[str, date]]) -> list[tuple[str, date]]:
    """Every period the rows belong to, each a kind and the first day its
    summary is kept under, once, finest first for each row: the row's own
    period, as the store names it, and every period above it."""
    found = {}
    for kind, first_day in rows:
        for period in lineage(kept_under(kind, first_day)):
            found[period.key] = None
    return list(found)


def mark_stale(unit: Unit, rows: Iterable[tuple[str, date]]) -> int:
    """Marks stale the summaries of every period the rows belong to, each
    row given by its own period, where a summary exists, and gives how
    many it marked."""
    periods = periods_of(rows)
    if not periods:
        return 0
    return unit.mark_stale(periods)
