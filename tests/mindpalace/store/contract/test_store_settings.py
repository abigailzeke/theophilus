"""The settings row, for every adapter: one row, the parties unnamed, the
hour a day starts at 4 and every limit and count unset until changed; a
change writes only the values it names; and each value out of its rule is
refused."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.logic.settings import NAMES
from mindpalace.store.port import SettingsRow, StatementError

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=timezone(timedelta(hours=8)))

VALUES = NAMES[1:]


def settings(store):
    with store.read() as unit:
        return unit.settings()


def parties(store):
    with store.write() as unit:
        return (unit.add_entity("Theo", "theo", (), "", None),
                unit.add_entity("Ada", "ada", (), "", None))


def refused(store, changes, *values):
    """Refuses the change, leaving the row as it was, with a reason that
    holds none of the values given."""
    before = settings(store)
    with pytest.raises(WriteRefusedError) as error:
        with store.write() as unit:
            unit.change_settings(changes)
    assert str(error.value)
    for value in values:
        assert str(value) not in str(error.value)
    assert settings(store) == before


def test_a_new_store_names_no_party_starts_the_day_at_four_and_sets_no_value(
        store):
    assert settings(store) == SettingsRow(
        agent=None, user=None, day_start_hour=4,
        **{name: None for name in VALUES})


@pytest.mark.parametrize("name", VALUES)
def test_a_value_changed_is_read_back_and_the_others_are_left(store, name):
    with store.write() as unit:
        unit.change_settings({name: 1234})
    assert settings(store) == SettingsRow(
        agent=None, user=None, day_start_hour=4,
        **{other: 1234 if other == name else None for other in VALUES})


def test_none_unsets_a_value_and_a_change_of_nothing_writes_nothing(store):
    with store.write() as unit:
        unit.change_settings({"segment_tokens": 900, "overlap_tokens": 90})
        unit.change_settings({"segment_tokens": None})
        unit.change_settings({})
    changed = settings(store)
    assert (changed.segment_tokens, changed.overlap_tokens) == (None, 90)


def test_the_hour_a_day_starts_is_changed_while_nothing_holds_a_day(store):
    with store.write() as unit:
        unit.change_settings({"day_start_hour": 0})
    assert settings(store).day_start_hour == 0
    with store.write() as unit:
        unit.change_settings({"day_start_hour": 23})
    assert settings(store).day_start_hour == 23


def test_the_parties_are_named_by_their_entities_and_unnamed_by_none(store):
    agent, user = parties(store)
    with store.write() as unit:
        unit.change_settings({"agent": agent, "user": user})
    assert (settings(store).agent, settings(store).user) == (agent, user)
    with store.write() as unit:
        unit.change_settings({"agent": user, "user": agent})
    assert (settings(store).agent, settings(store).user) == (user, agent)
    with store.write() as unit:
        unit.change_settings({"agent": None})
    assert (settings(store).agent, settings(store).user) == (None, agent)


def test_a_new_store_holds_no_dated_row(store):
    with store.read() as unit:
        assert unit.has_dated_rows() is False


def test_the_agent_is_not_the_user(store):
    agent, _ = parties(store)
    refused(store, {"agent": agent, "user": agent})


def test_a_party_names_an_entity_that_exists(store):
    refused(store, {"agent": 987_654}, 987_654)


@pytest.mark.parametrize("hour", [-1, 24])
def test_the_hour_a_day_starts_is_from_0_to_23(store, hour):
    refused(store, {"day_start_hour": hour})


def test_the_hour_a_day_starts_is_never_unset(store):
    refused(store, {"day_start_hour": None})


@pytest.mark.parametrize("name", VALUES)
def test_a_value_is_from_1(store, name):
    refused(store, {name: 0})
    refused(store, {name: -73_219}, 73_219)


def test_the_hour_a_day_starts_is_kept_while_a_task_is_running(store):
    with store.write() as unit:
        task = unit.add_task("extract", {}, NOON)
        unit.save_task(task, state="running", attempts=0, output=None,
                       error=None, reasons=None, usage=None, started=NOON,
                       finished=None)
    refused(store, {"day_start_hour": 5})
    with store.write() as unit:
        unit.change_settings({"day_start_hour": 4, "segment_tokens": 800})
    assert settings(store).segment_tokens == 800


def test_a_field_the_settings_row_does_not_have_is_a_fault_of_code(store):
    with pytest.raises(StatementError):
        with store.write() as unit:
            unit.change_settings({"segment_size": 900})
    assert settings(store).segment_tokens is None
