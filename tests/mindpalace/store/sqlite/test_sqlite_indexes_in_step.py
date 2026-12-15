"""The SQLite adapter's four full-text indexes are in step with the rows
they index after each write of the record: FTS5's own integrity check,
read against the rows themselves, passes, and an index finds a row by the
words it holds now and by none it held before."""

from datetime import date, datetime, timedelta, timezone

import pytest

from mindpalace.errors import StorageError
from mindpalace.store.port import Naming, Owner
from mindpalace.store.sqlite import driver

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=timezone(timedelta(hours=8)))
DAY = date(2026, 12, 7)
TODAY = ("day", DAY)
INDEXES = ("episodes_fts", "events_fts", "entities_fts", "relationships_fts")


def check(store):
    """FTS5's integrity check of every index, against its table's rows."""
    with store.write() as unit:
        for index in INDEXES:
            with driver.translated():
                unit._rows(f"INSERT INTO {index} ({index}, rank) "
                           "VALUES ('integrity-check', 1)")


def found(store, index, word):
    return [rowid for (rowid,) in store.inspect(
        f"SELECT rowid FROM {index} WHERE {index} MATCH ? ORDER BY rowid",
        (f'"{word}"',))]


@pytest.fixture
def held(store):
    """A task, a message, two entities named by the host, their
    relationship and an event; gives them by name."""
    with store.write() as unit:
        task = unit.add_task("extract", {}, NOON)
        message = unit.add_message("s", NOON, "user", "Ada sold a lantern.",
                                   None, None)
        ada = unit.add_entity("Ada", "ada", ["Addy"], "A glassblower.", None)
        theo = unit.add_entity("Theo", "theo", (), "", None)
        return {"task": task, "message": message, "ada": ada, "theo": theo,
                "pair": unit.add_relationship(ada, theo, None),
                "event": unit.add_event(NOON, NOON, TODAY,
                                        "Ada blew a vase.", task)}


def test_the_check_finds_an_index_out_of_step(store, held):
    with pytest.raises(StorageError):
        with store.write() as unit:
            with driver.translated():
                unit._rows("INSERT INTO episodes_fts (rowid, sentence) "
                           "VALUES (424242, 'Quillback.')")
                unit._rows("INSERT INTO episodes_fts (episodes_fts, rank) "
                           "VALUES ('integrity-check', 1)")
    check(store)


def test_an_episode_written_is_in_its_index(store, held):
    with store.write() as unit:
        id = unit.add_episode(NOON, NOON, TODAY, "Ada sold a lantern.",
                              "happening", held["message"], held["task"],
                              [held["ada"]])
    check(store)
    assert found(store, "episodes_fts", "lantern") == [id]


def test_an_episode_joined_and_replaced_stays_in_step(store, held):
    with store.write() as unit:
        older = unit.add_episode(NOON, NOON, TODAY, "Ada sold a lantern.",
                                 "happening", held["message"],
                                 held["task"], [held["ada"]])
        correction = unit.add_episode(NOON, NOON, TODAY,
                                      "Ada kept the lantern.", "correction",
                                      held["message"], held["task"],
                                      [held["ada"]])
        unit.join_event([older], held["event"])
        unit.replace_episode(correction, older)
    check(store)
    assert found(store, "episodes_fts", "lantern") == [older, correction]


def test_an_event_written_and_replaced_is_in_its_index(store, held):
    with store.write() as unit:
        replacing = unit.add_event(NOON, NOON, TODAY,
                                   "Ada blew a lamp, not a vase.",
                                   held["task"], held["event"])
        unit.add_change(replacing, Owner("entity", held["ada"]))
    check(store)
    assert found(store, "events_fts", "vase") == [held["event"], replacing]
    assert found(store, "events_fts", "lamp") == [replacing]


@pytest.mark.parametrize("kind, index", [("entity", "entities_fts"),
                                         ("relationship",
                                          "relationships_fts")])
def test_a_profile_rewritten_is_in_its_index_and_the_one_before_is_not(
        store, held, kind, index):
    owner = Owner(kind, held["ada"] if kind == "entity" else held["pair"])
    with store.write() as unit:
        unit.write_profile(owner, "Lives in Lyon.", "Blows glass in Lyon.",
                           NOON, held["event"], held["task"])
    check(store)
    assert found(store, index, "lyon") == [owner.id]
    with store.write() as unit:
        unit.write_profile(owner, "Lives in Porto.", "Lays tiles.", NOON,
                           held["event"], held["task"])
    check(store)
    assert found(store, index, "lyon") == []
    assert found(store, index, "porto") == [owner.id]
    assert found(store, index, "tiles") == [owner.id]


def test_an_entitys_names_stay_in_its_index_when_its_profile_is_written(
        store, held):
    with store.write() as unit:
        unit.write_profile(Owner("entity", held["ada"]), "Lives in Lyon.",
                           "A glassblower in Lyon.", NOON, held["event"],
                           held["task"])
    check(store)
    assert found(store, "entities_fts", "addy") == [held["ada"]]
    assert found(store, "entities_fts", "ada") == [held["ada"]]


def test_two_entities_that_exchange_names_stay_in_step(store, held):
    ada, theo = held["ada"], held["theo"]
    with store.write() as unit:
        unit.write_profile(Owner("entity", ada), "Lives in Lyon.",
                           "A glassblower.", NOON, held["event"],
                           held["task"])
        unit.rename_entities([Naming(ada, "Theo", "theo", ["Teddy"]),
                              Naming(theo, "Ada", "ada", ["Addy"])])
    check(store)
    assert found(store, "entities_fts", "ada") == [theo]
    assert found(store, "entities_fts", "addy") == [theo]
    assert found(store, "entities_fts", "teddy") == [ada]
    assert found(store, "entities_fts", "lyon") == [ada]
