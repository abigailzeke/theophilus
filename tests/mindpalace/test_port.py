"""The store's port: the operations of a unit of work with their
parameters, the values that cross it, and nothing of how a database
answers."""

import dataclasses
import inspect
from contextlib import contextmanager

import pytest

from mindpalace.errors import MindPalaceError
from mindpalace.logic.settings import NAMES as SETTINGS
from mindpalace.store import port
from mindpalace.store.port import Store, Unit

RECORD = {
    "add_message": ("session", "time", "sender", "text", "job",
                    "conversation_id"),
    "message_by_conversation_id": ("conversation_id",),
    "session_messages": ("session",),
    "messages": ("ids",),
    "latest_messages": ("limit", "before", "except_session"),
    "consolidation_of": ("session",),
    "consolidation_requested_by": ("session",),
    "add_consolidation": ("session", "begun", "requested_by"),
    "add_attachment": ("id", "direction", "turn", "path", "name",
                       "media_type", "bytes", "width", "height", "time"),
    "attachment": ("id",),
    "join_message": ("attachments", "message"),
    "turn_attachments": ("turn",),
    "unattached_attachments": ("older_than",),
    "remove_attachment": ("id",),
    "settings": (),
    "change_settings": ("values",),
    "has_dated_rows": (),
    "entities": ("ids",),
    "entity_by_key": ("key",),
    "add_entity": ("name", "key", "other_names", "index_line", "task"),
    "rename_entities": ("namings",),
    "relationships": ("among",),
    "relationship": ("id",),
    "add_relationship": ("first", "second", "task"),
    "write_profile": ("owner", "profile", "index_line", "time",
                      "last_event", "task"),
    "profile_history": ("owner",),
    "add_episode": ("start", "end", "period", "sentence", "kind", "message",
                    "task", "entities"),
    "episode": ("id",),
    "episodes_of_tasks": ("tasks",),
    "join_event": ("episodes", "event"),
    "replace_episode": ("correction", "older"),
    "episodes_concerning": ("before", "entities"),
    "episodes_overlapping": ("before", "start", "end"),
    "add_event": ("start", "end", "period", "text", "task", "replaces"),
    "event": ("id",),
    "events_of_tasks": ("tasks",),
    "add_change": ("event", "owner"),
    "changes_of": ("event",),
    "events_changing": ("owner",),
    "episodes_of_events": ("events",),
    "add_pattern": ("entity", "week", "text", "episodes", "written", "task"),
    "patterns": ("weeks", "entities", "replaced"),
    "replace_patterns": ("week", "task"),
    "period_rows": ("periods",),
    "episodes_of_periods": ("periods",),
    "held_periods": (),
    "last_seen": (),
    "search": ("source", "words", "before"),
    "summaries": ("kind", "first", "last"),
    "put_summary": ("kind", "first_day", "text", "written", "task"),
    "mark_stale": ("periods",),
    "remove_summary": ("kind", "first_day"),
    "context": ("session",),
    "save_context": ("session", "parts", "built"),
}

QUEUE = {
    "add_task": ("kind", "input", "created", "parent", "consolidation"),
    "task": ("id",),
    "next_pending": (),
    "save_task": ("id", "state", "attempts", "output", "error", "reasons",
                  "usage", "started", "finished"),
    "recover_running": (),
    "list_tasks": ("limit", "state"),
    "tasks_in": ("states", "kinds"),
    "task_ids": ("consolidation",),
    "consolidation_counts": ("consolidation",),
}

OPERATIONS = RECORD | QUEUE

TYPES = {
    port.Owner: ("kind", "id"),
    port.Entity: ("id", "name", "key", "other_names", "index_line",
                  "profile", "profile_time", "last_event", "task",
                  "profile_task"),
    port.Naming: ("id", "name", "key", "other_names"),
    port.Relationship: ("id", "first", "second", "index_line", "profile",
                        "profile_time", "last_event", "task",
                        "profile_task"),
    port.Episode: ("id", "start", "end", "period", "sentence", "kind",
                   "message", "event", "replaces", "replaced_by", "task",
                   "entities"),
    port.Event: ("id", "start", "end", "period", "text", "replaces",
                 "replaced_by", "task"),
    port.Pattern: ("id", "entity", "week", "text", "episodes", "written",
                   "task", "replaced_by"),
    port.History: ("owner", "time", "text", "last_event", "task"),
    port.Summary: ("kind", "first_day", "text", "stale", "written",
                   "task"),
    port.SettingsRow: ("agent", "user") + SETTINGS,
    port.TaskRow: ("id", "kind", "state", "input", "output", "parent",
                   "consolidation", "attempts", "error", "reasons", "usage",
                   "created", "started", "finished"),
    port.Counts: ("done", "open", "oldest_failed"),
    port.Match: ("id", "rank"),
}


def operations():
    return [name for name, member in vars(Unit).items()
            if callable(member) and not name.startswith("_")
            and name != "savepoint"]


def test_the_unit_has_the_sixty_three_operations_in_order():
    assert len(RECORD) == 54 and len(QUEUE) == 9
    assert operations() == list(OPERATIONS)


@pytest.mark.parametrize("name", OPERATIONS)
def test_each_operation_is_abstract_with_its_parameters_and_a_docstring(
        name):
    member = getattr(Unit, name)
    assert getattr(member, "__isabstractmethod__", False)
    parameters = list(inspect.signature(member).parameters)
    assert parameters == ["self", *OPERATIONS[name]]
    assert inspect.getdoc(member) and len(inspect.getdoc(member)) > 20


@pytest.mark.parametrize("name", OPERATIONS)
def test_no_signature_holds_sql_a_connection_or_a_cursor(name):
    signature = str(inspect.signature(getattr(Unit, name))).lower()
    for word in ("sql", "connection", "cursor", "statement", "query"):
        assert word not in signature


@pytest.mark.parametrize("kind", TYPES, ids=lambda kind: kind.__name__)
def test_each_value_is_a_frozen_dataclass_with_its_fields_in_order(kind):
    assert dataclasses.is_dataclass(kind)
    assert kind.__dataclass_params__.frozen
    assert tuple(field.name for field in dataclasses.fields(kind)) == \
        TYPES[kind]


def test_the_settings_row_holds_the_parties_then_every_setting_in_order():
    assert TYPES[port.SettingsRow][2:] == SETTINGS


def test_the_message_the_attachment_and_the_part_are_the_interfaces_own():
    from mindpalace import interface
    assert port.Message is interface.Message
    assert port.Attachment is interface.Attachment
    assert port.Part is interface.Part


def test_an_attachment_is_written_whole_under_the_callers_id_then_attached():
    # Written with all it holds but its message and its position, under
    # the caller's own id, a string, so the writing gives none back; then
    # attached to its message by its id, in order; and the unattached are
    # read by their turn or by their age.
    assert "attachment's id alone is a string" in " ".join(
        port.__doc__.split())
    assert RECORD["add_attachment"] == tuple(
        field.name for field in dataclasses.fields(port.Attachment)
        if field.name not in ("message", "position"))
    written = inspect.signature(Unit.add_attachment)
    assert written.parameters["id"].annotation is str
    assert written.return_annotation is None
    attached = inspect.signature(Unit.join_message).parameters
    assert attached["message"].annotation is int
    assert str(attached["attachments"].annotation) == \
        "collections.abc.Sequence[str]"
    for name in ("turn_attachments", "unattached_attachments"):
        assert inspect.signature(getattr(Unit, name)).return_annotation == \
            tuple[port.Attachment, ...]
    assert "in the order they were written" in " ".join(
        inspect.getdoc(Unit.turn_attachments).split())
    assert "An attached one is never removed" in " ".join(
        inspect.getdoc(Unit.remove_attachment).split())


def test_a_statement_that_cannot_run_is_internal_to_the_package():
    assert issubclass(port.StatementError, Exception)
    assert not issubclass(port.StatementError, MindPalaceError)


def test_a_store_opens_units_gives_its_schema_version_and_closes():
    assert Store.__abstractmethods__ == {"write", "read", "close",
                                        "schema_version"}
    assert isinstance(inspect.getattr_static(Store, "schema_version"),
                      property)
    assert Store.schema_version.fset is None
    assert Unit.__abstractmethods__ == set(OPERATIONS) | {"savepoint"}


def test_an_adapter_that_leaves_an_operation_out_cannot_be_made():
    members = {name: (lambda self, *args, **kwargs: None)
               for name in OPERATIONS if name != "search"}
    members["savepoint"] = contextmanager(lambda self: (yield))
    partial = type("Partial", (Unit,), members)
    with pytest.raises(TypeError, match="search"):
        partial()
    whole = type("Whole", (Unit,), members | {
        "search": lambda self, *args: ()})
    assert isinstance(whole(), Unit)


def test_an_owner_names_the_task_that_made_it_and_the_one_that_wrote_its_profile():
    for kind in (port.Entity, port.Relationship):
        types = {field.name: field.type for field in dataclasses.fields(kind)}
        assert types["task"] == types["profile_task"] == int | None
        assert "profile_task" in inspect.getdoc(kind)
    written = inspect.getdoc(Unit.write_profile)
    assert "profile_task" in written


def test_a_row_of_history_names_the_task_that_wrote_its_text():
    types = {field.name: field.type
             for field in dataclasses.fields(port.History)}
    assert types["task"] == int | None
    assert "wrote the text" in inspect.getdoc(port.History)


def test_a_profile_may_be_written_with_no_last_event():
    # A profile may be written when no event changed its owner, so its
    # last event, on the owner and in its history, may be absent.
    for kind in (port.Entity, port.Relationship, port.History):
        types = {field.name: field.type for field in dataclasses.fields(kind)}
        assert types["last_event"] == int | None
    written = inspect.signature(Unit.write_profile)
    assert written.parameters["last_event"].annotation == int | None
    assert "no event" in " ".join(inspect.getdoc(port.History).split())
    assert "no event" in " ".join(inspect.getdoc(Unit.write_profile).split())


def test_search_gives_each_match_with_its_rank_and_no_score():
    assert tuple(field.name for field in dataclasses.fields(port.Match)) \
        == ("id", "rank")
    assert port.Match.__dataclass_params__.frozen
    assert inspect.signature(Unit.search).return_annotation == \
        tuple[port.Match, ...]
    told = " ".join(inspect.getdoc(Unit.search).split())
    for said in ("1 for the best", "share a rank", "its own rule",
                 "score never crosses the port"):
        assert said in told


# The operations whose rows the earlier code's callers ordered in more
# than one way: each gives one stated order, and says that a caller sorts
# for its own rule.
BASE_ORDERED = ("entities", "episodes_concerning", "episodes_overlapping",
                "events_of_tasks", "events_changing", "period_rows",
                "episodes_of_periods", "search")


def test_an_order_on_the_port_is_a_base_order():
    assert "base order" in " ".join(inspect.getdoc(Unit).split())


@pytest.mark.parametrize("name", BASE_ORDERED)
def test_an_operation_whose_callers_order_its_rows_otherwise_says_so(name):
    told = " ".join(inspect.getdoc(getattr(Unit, name)).split())
    assert "base order" in told and "its own rule" in told


@pytest.mark.parametrize("unit", ["write", "read"])
def test_a_unit_whose_transaction_the_database_ended_rolls_back_nothing_more(
        unit):
    told = " ".join(inspect.getdoc(getattr(Store, unit)).split())
    assert "ended the transaction by itself" in told
    assert "nothing more" in told


def test_an_empty_collection_selects_no_row_and_none_every_row():
    told = " ".join(inspect.getdoc(Unit).split())
    assert "an empty collection selects no row" in told
    assert "None selects every row" in told


def test_a_renaming_takes_the_name_key_and_other_names_alone():
    parameters = inspect.signature(Unit.rename_entities).parameters
    assert str(parameters["namings"].annotation) == \
        "collections.abc.Sequence[mindpalace.store.port.Naming]"
    told = " ".join(inspect.getdoc(Unit.rename_entities).split())
    assert "Nothing else of an entity is written" in told


# What a task is queued with and never changes.
FIXED = ("kind", "input", "parent", "consolidation", "created")


def test_saving_a_task_takes_its_id_and_the_fields_that_change_alone():
    parameters = inspect.signature(Unit.save_task).parameters
    assert set(FIXED).isdisjoint(parameters)
    changing = [name for name, parameter in parameters.items()
                if parameter.kind is inspect.Parameter.KEYWORD_ONLY]
    assert changing == list(QUEUE["save_task"][1:])
    assert set(changing) | {"id"} | set(FIXED) == set(TYPES[port.TaskRow])


def test_a_change_by_an_id_that_names_no_row_is_refused():
    told = " ".join(inspect.getdoc(Unit).split())
    assert "takes exactly what it writes" in told
    assert "an id that names no row" in told
    assert "WriteRefusedError" in told


def test_a_refused_writes_reason_names_the_rule_and_holds_no_stored_value():
    told = " ".join(port.__doc__.split())
    assert "WriteRefusedError, whose reason names the rule that was broken " \
        "and holds no stored value" in told


def test_after_an_operation_raises_a_unit_is_good_only_for_rolling_back():
    told = " ".join(inspect.getdoc(Unit).split())
    assert "After an operation raises, the unit is good only for rolling " \
        "back" in told
    restored = " ".join(inspect.getdoc(Unit.savepoint).split())
    assert "restores the unit" in restored


def test_a_row_of_the_record_holds_a_range_and_its_period_and_no_single_time():
    for kind in (port.Episode, port.Event):
        types = {field.name: field.type for field in dataclasses.fields(kind)}
        assert types["start"] == types["end"] == port.datetime
        assert types["period"] == tuple[str, port.date]
        assert not {"time", "day", "precision"} & set(types)
    for name in ("add_episode", "add_event"):
        parameters = inspect.signature(getattr(Unit, name)).parameters
        assert parameters["period"].annotation == tuple[str, port.date]
    assert "overlap" in inspect.getdoc(Unit.episodes_overlapping)
    assert "by start, then by end" in " ".join(
        inspect.getdoc(Unit.period_rows).split())


def test_a_pattern_is_written_whole_and_only_its_mark_changes_after():
    # Written with all it holds but its id, which the store gives, and its
    # mark, which a later task sets with the week alone to choose by.
    fields = TYPES[port.Pattern]
    assert RECORD["add_pattern"] == tuple(
        name for name in fields if name not in ("id", "replaced_by"))
    assert RECORD["replace_patterns"] == ("week", "task")
    types = {field.name: field.type
             for field in dataclasses.fields(port.Pattern)}
    assert types["week"] == port.date
    assert types["episodes"] == tuple[int, ...]
    assert types["replaced_by"] == int | None
    assert inspect.signature(Unit.patterns).return_annotation == \
        tuple[port.Pattern, ...]
    # Whether the replaced come too is never passed by position.
    assert inspect.signature(Unit.patterns).parameters["replaced"].kind \
        is inspect.Parameter.KEYWORD_ONLY
    told = " ".join(inspect.getdoc(Unit.patterns).split())
    for said in ("by week, then by id", "base order", "its own rule",
                 "with no weeks, those of every week",
                 "with no entities, those of every entity"):
        assert said in told
    marked = " ".join(inspect.getdoc(Unit.replace_patterns).split())
    assert "Nothing else of a pattern is written" in marked
    assert "how many it marked" in marked


def test_a_periods_episodes_are_read_joined_or_not_and_a_summary_holds_no_patterns():
    # A week's pattern step is shown its episodes whether or not they
    # joined an event, and a week's patterns are rows of their own.
    told = " ".join(inspect.getdoc(Unit.episodes_of_periods).split())
    for said in ("whether or not they joined an event",
                 "by start, then by end, then by id",
                 "a week gives none of its days' episodes"):
        assert said in told
    assert inspect.signature(Unit.episodes_of_periods).return_annotation \
        == tuple[port.Episode, ...]
    assert "patterns" not in TYPES[port.Summary]
    assert "patterns" not in RECORD["put_summary"]
