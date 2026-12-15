"""The SQLite adapter's units at their edges: a transaction the database
ended by itself, a database too busy to write, a reader's one snapshot
while another connection writes, the errors of a statement that cannot
run, the writes refused in a unit that reads before any statement, and
every operation of the port built."""

import inspect
from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import StorageError, WriteRefusedError
from mindpalace.store.port import StatementError, Unit
from mindpalace.store.sqlite import WRITES, SqliteStore, SqliteUnit, driver

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=timezone(timedelta(hours=8)))


def add(unit, text):
    return unit.add_message("s", NOON, "user", text, None, None)


def texts(store):
    return [text for (text,) in store.inspect(
        "SELECT text FROM messages ORDER BY id")]


@pytest.fixture
def ending(store):
    """A store whose database ends the whole transaction when a message
    reads "End.", as SQLite does by itself after some failures."""
    store._connection.execute(
        "CREATE TEMP TRIGGER ending BEFORE INSERT ON main.messages "
        "WHEN NEW.text = 'End.' BEGIN SELECT RAISE(ROLLBACK, 'ended'); END")
    return store


def test_a_savepoint_whose_transaction_the_database_ended_raises_storage_error(
        ending):
    with pytest.raises(StorageError) as raised:
        with ending.write() as unit:
            add(unit, "Before.")
            with unit.savepoint():
                add(unit, "End.")
    assert isinstance(raised.value.__cause__, WriteRefusedError)
    assert texts(ending) == []
    with ending.write() as unit:
        add(unit, "Afterwards.")
    assert texts(ending) == ["Afterwards."]


def test_a_unit_whose_transaction_the_database_ended_lets_its_error_go_on(
        ending):
    with pytest.raises(WriteRefusedError):
        with ending.write() as unit:
            add(unit, "Before.")
            add(unit, "End.")
    assert texts(ending) == []
    with ending.write() as unit:
        add(unit, "Afterwards.")
    assert texts(ending) == ["Afterwards."]


def test_a_database_too_busy_to_write_is_a_storage_error(store, key):
    other = driver.connect(store.path, key)
    try:
        other.execute("BEGIN IMMEDIATE")
        store._connection.execute("PRAGMA busy_timeout = 50")
        with pytest.raises(StorageError, match="locked"):
            with store.write():
                pass
        other.execute("ROLLBACK")
    finally:
        other.close()
    with store.write() as unit:
        add(unit, "Free again.")
    assert texts(store) == ["Free again."]


def test_a_write_unit_holds_the_write_lock_from_its_start(store, key):
    other = driver.connect(store.path, key)
    try:
        other.execute("PRAGMA busy_timeout = 50")
        with store.write():
            with pytest.raises(driver.Error, match="locked"):
                other.execute("BEGIN IMMEDIATE")
        other.execute("BEGIN IMMEDIATE")
        other.execute("ROLLBACK")
    finally:
        other.close()


def test_a_reader_keeps_one_snapshot_while_another_connection_writes(
        store, directory, key):
    other = SqliteStore(directory, key)
    try:
        with store.read() as unit:
            assert unit.session_messages("s") == ()
            with other.write() as writing:
                add(writing, "Written meanwhile.")
            assert unit.session_messages("s") == ()
        with store.read() as unit:
            assert [m.text for m in unit.session_messages("s")] == \
                ["Written meanwhile."]
    finally:
        other.close()


def test_a_value_a_statement_cannot_take_is_a_fault_of_code_that_quotes_it_not(
        store):
    with pytest.raises(StatementError) as raised:
        with store.write() as unit:
            add(unit, "\ud800Ottoline")
    assert "Ottoline" not in str(raised.value)
    assert "UnicodeEncodeError" in str(raised.value)
    assert texts(store) == []


@pytest.mark.parametrize("call", [
    lambda unit: unit.task("1"),
    lambda unit: unit.task(True),
    lambda unit: unit.messages("12"),
    lambda unit: unit.latest_messages("10"),
    lambda unit: unit.relationships([1.5]),
], ids=["text-id", "bool-id", "text-ids", "text-limit", "float-id"])
def test_a_value_of_the_wrong_type_is_a_fault_of_code(store, call):
    with pytest.raises(StatementError):
        with store.read() as unit:
            call(unit)


def test_any_other_error_an_operation_raises_is_a_fault_of_code(
        store, monkeypatch):
    def unrunnable(self, sql, parameters=()):
        raise NotImplementedError("Ottoline")

    with store.write() as unit:
        add(unit, "Held.")
    monkeypatch.setattr(SqliteUnit, "_rows", unrunnable)
    with pytest.raises(StatementError) as raised:
        with store.read() as unit:
            try:
                unit.episode(1)
            finally:
                with pytest.raises(StatementError, match="rolling back"):
                    unit.event(1)
    assert "Ottoline" not in str(raised.value)
    assert "NotImplementedError" in str(raised.value)


def test_a_statement_that_cannot_run_is_a_fault_of_code(store):
    with pytest.raises(StatementError):
        with store.write() as unit:
            with driver.translated():
                unit._rows("SELEC 1")


# The verbs of the operations that write.
VERBS = ("add_", "save_", "write_", "put_", "mark_", "remove_", "rename_",
         "join_", "replace_", "change_", "recover_")

OPERATIONS = sorted(Unit.__abstractmethods__ - {"savepoint"})


def placeholders(name):
    """None for each parameter an operation must be given: a write in a
    unit that reads is refused before it reads one."""
    parameters = list(inspect.signature(getattr(Unit, name)).parameters
                      .values())[1:]
    positional = [None for parameter in parameters
                  if parameter.default is inspect.Parameter.empty
                  and parameter.kind is not inspect.Parameter.KEYWORD_ONLY]
    keywords = {parameter.name: None for parameter in parameters
                if parameter.kind is inspect.Parameter.KEYWORD_ONLY}
    return positional, keywords


def test_the_operations_refused_in_a_read_unit_are_those_that_write():
    assert WRITES == {name for name in OPERATIONS if name.startswith(VERBS)}


@pytest.mark.parametrize("name", sorted(WRITES))
def test_a_write_is_refused_in_a_read_unit_before_any_statement(store, name):
    positional, keywords = placeholders(name)
    with pytest.raises(WriteRefusedError,
                       match=r"^a unit that reads writes nothing "
                             r"\(unit_reads_only\)$"):
        with store.read() as unit:
            getattr(unit, name)(*positional, **keywords)


@pytest.mark.parametrize("name", OPERATIONS)
def test_every_operation_of_the_port_is_built(store, name):
    # Given None for each value it must be given, an operation reads,
    # raises a fault of code or is refused: none raises NotImplementedError,
    # which the unit would give as a fault of code.
    positional, keywords = placeholders(name)
    try:
        with store.write() as unit:
            getattr(unit, name)(*positional, **keywords)
    except (StatementError, WriteRefusedError) as error:
        assert not isinstance(error.__cause__, NotImplementedError)
