"""The reasons the SQLite adapter gives when a write of the record names a
row which does not exist: a row it changes by its id, with the rule of
that row's kind, and a row it refers to, with the rule that every
reference names a row that exists. Each reason is the rule's sentence and
name alone."""

import ast
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.port import Owner
from mindpalace.store.sqlite import schema

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=timezone(timedelta(hours=8)))
DAY = date(2026, 12, 7)
TODAY = ("day", DAY)


@pytest.fixture
def held(store):
    """A task, a message, an entity, an episode, a correction and an
    event."""
    with store.write() as unit:
        task = unit.add_task("extract", {}, NOON)
        message = unit.add_message("s", NOON, "user", "Ada sang.", None, None)
        entity = unit.add_entity("Ada", "ada", (), "", None)
        episode, correction = (
            unit.add_episode(NOON, NOON, TODAY, "Ada sang.", kind,
                             message, task, [entity])
            for kind in ("happening", "correction"))
        event = unit.add_event(NOON, NOON, TODAY, "Ada sang.", task)
    return {"task": task, "message": message, "entity": entity,
            "episode": episode, "correction": correction, "event": event}


CASES = {
    "owners_exist": [
        lambda unit, held: unit.write_profile(
            Owner("entity", 404), "", "", NOON, held["event"], held["task"]),
        lambda unit, held: unit.write_profile(
            Owner("relationship", 404), "", "", NOON, held["event"],
            held["task"]),
    ],
    "episodes_exist": [
        lambda unit, held: unit.join_event(
            [held["episode"], 404], held["event"]),
        lambda unit, held: unit.replace_episode(404, held["episode"]),
    ],
    "attachments_exist": [
        lambda unit, held: unit.join_message(["f-404"], held["message"]),
        lambda unit, held: unit.remove_attachment("f-404"),
    ],
    "references_exist": [
        lambda unit, held: unit.join_event([held["episode"]], 404),
        lambda unit, held: unit.join_event([], 404),
        lambda unit, held: unit.replace_episode(held["correction"], 404),
        lambda unit, held: unit.write_profile(
            Owner("entity", held["entity"]), "", "", NOON, 404,
            held["task"]),
        lambda unit, held: unit.add_change(
            held["event"], Owner("relationship", 404)),
        lambda unit, held: unit.add_episode(
            NOON, NOON, TODAY, "Ada sang.", "happening", held["message"],
            held["task"], [404]),
        lambda unit, held: unit.add_episode(
            NOON, NOON, TODAY, "Ada sang.", "happening", 404,
            held["task"], [held["entity"]]),
        lambda unit, held: unit.add_event(
            NOON, NOON, TODAY, "Ada sang.", held["task"], 404),
        lambda unit, held: unit.put_summary(
            "day", DAY, "A day.", NOON, 404),
        lambda unit, held: unit.join_message([], 404),
    ],
}


@pytest.mark.parametrize("rule, write", [
    (rule, write) for rule, writes in CASES.items() for write in writes],
    ids=[f"{rule}-{n}" for rule, writes in CASES.items()
         for n in range(1, len(writes) + 1)])
def test_a_write_naming_a_row_that_does_not_exist_gives_its_rule(
        store, held, rule, write):
    with pytest.raises(WriteRefusedError) as refused:
        with store.write() as unit:
            write(unit, held)
    sentence = schema.RULES.get(rule) or schema.ADAPTER_RULES[rule]
    assert str(refused.value) == f"{sentence} ({rule})"


def test_the_adapters_own_rules_are_those_its_schema_states():
    # Every rule the adapter keeps outside the database's constraints is
    # written where the others are, and no module adds one as it loads.
    tree = ast.parse(Path(schema.__file__).read_text(encoding="utf-8"))
    [stated] = [ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign)
                and [getattr(target, "id", None) for target in node.targets]
                == ["ADAPTER_RULES"]]
    assert schema.ADAPTER_RULES == stated
    assert set(CASES) <= set(stated) | set(schema.RULES)
