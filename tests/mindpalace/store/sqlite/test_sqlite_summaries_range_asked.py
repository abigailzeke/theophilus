"""The SQLite adapter asks the database for a range of days: the rows it
fetches for a read of summaries by days are the summaries of those days
alone, and none is fetched and passed over in Python."""

from datetime import date, datetime, timedelta, timezone

from mindpalace.store.sqlite import SqliteUnit

SGT = timezone(timedelta(hours=8))
NOON = datetime(2026, 12, 7, 12, 0, tzinfo=SGT)


def test_a_range_of_days_is_asked_of_the_database(store, monkeypatch):
    with store.write() as unit:
        task = unit.add_task("rollup_day", {}, NOON)
        for offset in range(60):
            unit.put_summary("day", date(2026, 11, 1) + timedelta(offset),
                             "Kept.", NOON, task)
    fetched = []
    original = SqliteUnit._rows

    def counted(self, sql, parameters=()):
        rows = original(self, sql, parameters)
        fetched.append((sql, len(rows)))
        return rows

    monkeypatch.setattr(SqliteUnit, "_rows", counted)
    with store.read() as unit:
        found = unit.summaries("day", date(2026, 12, 2), date(2026, 12, 6))
    assert [summary.first_day.day for summary in found] == [2, 3, 4, 5, 6]
    [(sql, rows)] = fetched
    assert rows == 5
    assert "first_day >=" in sql and "first_day <=" in sql
