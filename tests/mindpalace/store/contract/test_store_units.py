"""Units of work, for every adapter: a write unit commits when its block
ends and rolls back when it raises; a savepoint rolls back alone; a read
unit refuses every write; units do not nest; and after an operation raises,
a unit is good only for rolling back, unless a savepoint round the
operation is rolled back, which restores it."""

from datetime import date, datetime, timedelta, timezone

import pytest

from mindpalace.errors import ClosedError, WriteRefusedError
from mindpalace.interface import Part
from mindpalace.store.port import Naming, Owner, StatementError, Unit

SGT = timezone(timedelta(hours=8))
NOON = datetime(2026, 12, 7, 12, 0, tzinfo=SGT)
TODAY = ("day", NOON.date())
SESSION = "session-units"
# The week before, of Monday 30 November, whose weekend was told at noon.
WEEK_BEFORE = date(2026, 11, 30)


class Interrupted(Exception):
    """An error of the block's own."""


def add(unit, text, conversation_id=None):
    return unit.add_message(SESSION, NOON, "user", text, None,
                            conversation_id)


def texts(store):
    with store.read() as unit:
        return [message.text for message in unit.session_messages(SESSION)]


def test_a_write_unit_commits_when_its_block_ends(store, reopened):
    with store.write() as unit:
        add(unit, "Kept.")
        assert [m.text for m in unit.session_messages(SESSION)] == ["Kept."]
    assert texts(store) == ["Kept."]
    assert texts(reopened()) == ["Kept."]


def test_a_write_unit_rolls_back_when_its_block_raises_and_the_error_goes_on(
        store):
    with pytest.raises(Interrupted):
        with store.write() as unit:
            add(unit, "Never kept.")
            raise Interrupted()
    assert texts(store) == []


def test_a_savepoint_rolled_back_alone_keeps_the_units_other_writes(store):
    with store.write() as unit:
        add(unit, "Before.")
        with pytest.raises(Interrupted):
            with unit.savepoint():
                add(unit, "Inside.")
                raise Interrupted()
        add(unit, "After.")
    assert texts(store) == ["Before.", "After."]


def test_a_savepoint_whose_block_ends_keeps_its_writes(store):
    with store.write() as unit:
        with unit.savepoint():
            add(unit, "Inside.")
    assert texts(store) == ["Inside."]


def test_savepoints_nest_and_the_inner_one_rolls_back_alone(store):
    with store.write() as unit:
        with unit.savepoint():
            add(unit, "Outer.")
            with pytest.raises(Interrupted):
                with unit.savepoint():
                    add(unit, "Inner.")
                    raise Interrupted()
    assert texts(store) == ["Outer."]


def test_a_savepoint_rolled_back_takes_its_inner_ones_with_it(store):
    with store.write() as unit:
        with pytest.raises(Interrupted):
            with unit.savepoint():
                with unit.savepoint():
                    add(unit, "Inner.")
                raise Interrupted()
    assert texts(store) == []


def test_a_read_unit_reads_what_was_committed(store):
    with store.write() as unit:
        add(unit, "Committed.")
    with store.read() as unit:
        assert [m.text for m in unit.session_messages(SESSION)] == \
            ["Committed."]


def test_a_read_units_own_error_goes_on_as_it_was_raised(store):
    with pytest.raises(Interrupted):
        with store.read():
            raise Interrupted()
    assert texts(store) == []


# Every write of the port, with values each would take in a unit that
# writes, against the rows _filled wrote, by the ids it gives.
WRITES = {
    "add_message": lambda unit, ids: add(unit, "Refused."),
    "add_consolidation": lambda unit, ids: unit.add_consolidation(
        SESSION, NOON),
    "add_attachment": lambda unit, ids: unit.add_attachment(
        "f-new", "sent", None, "uploads/f-new.txt", "Refused.txt",
        "text/plain", 8, None, None, NOON),
    "join_message": lambda unit, ids: unit.join_message(
        ["f-waiting"], ids["message"]),
    "remove_attachment": lambda unit, ids: unit.remove_attachment(
        "f-waiting"),
    "change_settings": lambda unit, ids: unit.change_settings(
        {"segment_tokens": 900}),
    "add_entity": lambda unit, ids: unit.add_entity(
        "Odile Brandt", "odile brandt", (), "", None),
    "rename_entities": lambda unit, ids: unit.rename_entities(
        [Naming(ids["ines"], "Odile Brandt", "odile brandt", ())]),
    "add_relationship": lambda unit, ids: unit.add_relationship(
        ids["ines"], ids["marek"], None),
    "write_profile": lambda unit, ids: unit.write_profile(
        Owner("entity", ids["ines"]), "Refused.", "Refused.", NOON,
        ids["event"], ids["task"]),
    "add_episode": lambda unit, ids: unit.add_episode(
        NOON, NOON, TODAY, "Refused.", "happening",
        ids["message"], ids["task"], [ids["ines"]]),
    "join_event": lambda unit, ids: unit.join_event(
        [ids["happening"]], ids["event"]),
    "replace_episode": lambda unit, ids: unit.replace_episode(
        ids["correction"], ids["happening"]),
    "add_event": lambda unit, ids: unit.add_event(
        NOON, NOON, TODAY, "Refused.", ids["task"]),
    "add_change": lambda unit, ids: unit.add_change(
        ids["event"], Owner("entity", ids["ines"])),
    "add_pattern": lambda unit, ids: unit.add_pattern(
        ids["marek"], WEEK_BEFORE, "Refused.",
        [ids["saturday"], ids["sunday"]], NOON, ids["later"]),
    "replace_patterns": lambda unit, ids: unit.replace_patterns(
        WEEK_BEFORE, ids["later"]),
    "put_summary": lambda unit, ids: unit.put_summary(
        "day", NOON.date(), "Refused.", NOON, ids["task"]),
    "mark_stale": lambda unit, ids: unit.mark_stale([TODAY]),
    "remove_summary": lambda unit, ids: unit.remove_summary(
        "week", NOON.date()),
    "save_context": lambda unit, ids: unit.save_context(
        SESSION, [Part("agent", "stable", "Refused.")], NOON),
    "add_task": lambda unit, ids: unit.add_task("extract", {}, NOON),
    "save_task": lambda unit, ids: unit.save_task(
        ids["task"], state="running", attempts=0, output=None, error=None,
        reasons=None, usage=None, started=NOON, finished=None),
    "recover_running": lambda unit, ids: unit.recover_running(),
}


def _filled(store):
    """A message, two entities, two tasks, an episode and a correction, an
    event, an episode on each day of the weekend before and a pattern the
    first task found in them, a current summary of the day and a stale one
    of its week, and a sent attachment that waits for its message; gives
    the ids of the message, the entities, the tasks, the episodes and the
    event by name."""
    with store.write() as unit:
        unit.add_attachment("f-waiting", "sent", None,
                            "uploads/f-waiting.txt", "Held.txt",
                            "text/plain", 5, None, None, NOON)
        ids = {"message": add(unit, "Held."),
               "ines": unit.add_entity("Ines Calloway", "ines calloway", (),
                                       "", None),
               "marek": unit.add_entity("Marek Szabo", "marek szabo", (), "",
                                        None),
               "task": unit.add_task("extract", {}, NOON)}
        for kind in ("happening", "correction"):
            ids[kind] = unit.add_episode(NOON, NOON, TODAY, "Ines sang.",
                                         kind, ids["message"],
                                         ids["task"], [ids["ines"]])
        ids["event"] = unit.add_event(NOON, NOON, TODAY,
                                      "Ines sang.", ids["task"])
        for name, day in (("saturday", 5), ("sunday", 6)):
            when = NOON.replace(day=day)
            ids[name] = unit.add_episode(
                when, when, ("day", when.date()), "Ines sang.", "happening",
                ids["message"], ids["task"], [ids["ines"]])
        unit.add_pattern(ids["ines"], WEEK_BEFORE, "Ines sang each day.",
                         [ids["saturday"], ids["sunday"]], NOON, ids["task"])
        ids["later"] = unit.add_task("pattern", {}, NOON)
        for kind in ("day", "week"):
            unit.put_summary(kind, NOON.date(), "Ines sang.", NOON,
                             ids["task"])
        unit.mark_stale([("week", NOON.date())])
    return ids


def _everything(store, ids):
    with store.read() as unit:
        return (unit.session_messages(SESSION), unit.consolidation_of(SESSION),
                unit.settings(), unit.entities(), unit.relationships(),
                unit.list_tasks(100), unit.episodes_of_tasks([ids["task"]]),
                unit.events_of_tasks([ids["task"]]),
                unit.changes_of(ids["event"]),
                unit.profile_history(Owner("entity", ids["ines"])),
                unit.patterns(replaced=True), unit.summaries(),
                unit.context(SESSION), unit.attachment("f-waiting"),
                unit.attachment("f-new"))


def test_every_write_of_the_port_is_listed():
    assert set(WRITES) == {
        name for name in Unit.__abstractmethods__
        if name.startswith(("add_", "save_", "write_", "put_", "mark_",
                            "remove_", "rename_", "join_", "replace_",
                            "change_", "recover_"))}


@pytest.mark.parametrize("operation", WRITES)
def test_every_write_takes_its_values_in_a_write_unit(store, operation):
    ids = _filled(store)
    with store.write() as unit:
        WRITES[operation](unit, ids)


@pytest.mark.parametrize("operation", WRITES)
def test_every_write_is_refused_in_a_read_unit(store, operation):
    ids = _filled(store)
    before = _everything(store, ids)
    with pytest.raises(WriteRefusedError) as refused:
        with store.read() as unit:
            WRITES[operation](unit, ids)
    assert str(refused.value)
    assert _everything(store, ids) == before


@pytest.mark.parametrize("outer", ["write", "read"])
@pytest.mark.parametrize("inner", ["write", "read"])
def test_units_do_not_nest(store, outer, inner):
    with getattr(store, outer)() as unit:
        with pytest.raises(StatementError):
            with getattr(store, inner)():
                pass
        assert unit.session_messages(SESSION) == ()
        if outer == "write":
            add(unit, "Still whole.")
    assert texts(store) == (["Still whole."] if outer == "write" else [])


def test_after_an_operation_raises_the_unit_is_good_only_for_rolling_back(
        store):
    with store.write() as unit:
        add(unit, "Held.", "conversation-1")
    with pytest.raises(StatementError):
        with store.write() as unit:
            add(unit, "Lost.")
            with pytest.raises(WriteRefusedError):
                add(unit, "Twice.", "conversation-1")
            with pytest.raises(StatementError):
                unit.session_messages(SESSION)
            with pytest.raises(StatementError):
                with unit.savepoint():
                    pass
    assert texts(store) == ["Held."]


def test_a_savepoint_rolled_back_after_a_refusal_restores_the_unit(store):
    with store.write() as unit:
        add(unit, "Held.", "conversation-1")
    with store.write() as unit:
        add(unit, "Before.")
        with pytest.raises(WriteRefusedError):
            with unit.savepoint():
                add(unit, "Inside.")
                add(unit, "Twice.", "conversation-1")
        add(unit, "After.")
    assert texts(store) == ["Held.", "Before.", "After."]


@pytest.mark.parametrize("second_names, raised", [
    (("Moss",), WriteRefusedError), ((7,), StatementError)],
    ids=["refused", "fault-of-code"])
def test_a_savepoint_restores_a_unit_after_an_operation_half_written(
        store, second_names, raised):
    # The renaming writes the first entity before it fails on the second:
    # refused for a key the third holds, or a fault of code.
    with store.write() as unit:
        first = unit.add_entity("Ada", "ada", (), "", None)
        second = unit.add_entity("Theo", "theo", (), "", None)
        unit.add_entity("Moss", "moss", (), "", None)
        before = unit.entities()
    key = second_names[0].lower() if raised is WriteRefusedError else "t"
    with store.write() as unit:
        with pytest.raises(raised):
            with unit.savepoint():
                unit.rename_entities([
                    Naming(first, "Ada Byron", "ada byron", ()),
                    Naming(second, "Theo", key, second_names)])
        assert unit.entities() == before
        unit.rename_entities([Naming(first, "Ada Byron", "ada byron", ())])
    with store.read() as unit:
        assert [e.name for e in unit.entities()] == \
            ["Ada Byron", "Theo", "Moss"]
        assert unit.entity_by_key("theo").id == second


def test_a_savepoint_whose_block_carries_on_after_a_refusal_raises_as_it_ends(
        store):
    with store.write() as unit:
        add(unit, "Held.", "conversation-1")
    with pytest.raises(StatementError):
        with store.write() as unit:
            add(unit, "Lost.")
            with unit.savepoint():
                with pytest.raises(WriteRefusedError):
                    add(unit, "Twice.", "conversation-1")
    assert texts(store) == ["Held."]


def test_a_refusal_in_an_outer_savepoint_is_not_restored_by_an_inner_one(
        store):
    with store.write() as unit:
        add(unit, "Held.", "conversation-1")
    with pytest.raises(StatementError):
        with store.write() as unit:
            with pytest.raises(WriteRefusedError):
                add(unit, "Twice.", "conversation-1")
            with unit.savepoint():
                pass
    assert texts(store) == ["Held."]


def test_a_unit_is_not_used_once_its_block_has_ended(store):
    with store.write() as unit:
        pass
    with pytest.raises(StatementError):
        unit.session_messages(SESSION)
    with pytest.raises(StatementError):
        add(unit, "Too late.")
    assert texts(store) == []


def test_a_closed_store_opens_no_unit_and_closing_twice_does_nothing(store):
    store.close()
    store.close()
    with pytest.raises(ClosedError):
        with store.write():
            pass
    with pytest.raises(ClosedError):
        with store.read():
            pass


def test_the_store_gives_its_schema_version_which_cannot_be_set(
        store, reopened):
    version = store.schema_version
    assert isinstance(version, int) and version >= 1
    with pytest.raises(AttributeError):
        store.schema_version = version + 1
    assert store.schema_version == version
    assert reopened().schema_version == version


def test_a_closed_store_gives_no_schema_version(store):
    store.close()
    with pytest.raises(ClosedError):
        store.schema_version
