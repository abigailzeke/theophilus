"""Carried. The memory interface: the six types, exported from the
package as frozen dataclasses with exactly their fields, and the
operations with exactly their parameters. The orchestrator is built
against the same text, so a difference here is a broken contract."""

import dataclasses
import inspect
from datetime import datetime, timezone

import pytest

import mindpalace
from mindpalace import (
    Attachment,
    Message,
    MindPalace,
    Part,
    Recorded,
    Row,
    Task,
)

TYPES = {
    Attachment: {"id": str, "direction": str, "turn": str | None,
                 "message": int | None, "position": int | None, "path": str,
                 "name": str, "media_type": str, "bytes": int,
                 "width": int | None, "height": int | None,
                 "time": datetime},
    Recorded: {"id": int, "created": bool, "session": str, "time": datetime,
               "text": str, "attachments": tuple[Attachment, ...]},
    Message: {"id": int, "conversation_id": str | None, "session": str,
              "time": datetime, "sender": str, "text": str,
              "job": str | None, "attachments": tuple[Attachment, ...]},
    Task: {"id": int, "kind": str, "prompt": str, "schema": dict,
           "attempt": int},
    Part: {"name": str, "group": str, "text": str},
    Row: {"id": str, "kind": str, "time": datetime | None, "text": str},
}

SENT = Attachment("f-1", "sent", None, 12, 1, "uploads/2026-12-04/f-1.jpg",
                  "Harbour.jpg", "image/jpeg", 48_213, 1600, 1200,
                  datetime(2026, 12, 4, tzinfo=timezone.utc))

EXAMPLES = {
    Attachment: tuple(getattr(SENT, name) for name in TYPES[Attachment]),
    Recorded: (12, True, "s-1", datetime(2026, 12, 4, tzinfo=timezone.utc),
               "", (SENT,)),
    Message: (12, "m-1", "s-1", datetime(2026, 12, 4, tzinfo=timezone.utc),
              "user", "Hello.", None, (SENT,)),
    Task: (3, "extract", "Read these messages.", {"type": "object"}, 1),
    Part: ("the agent's profile", "stable", "Orrin is an agent."),
    Row: ("event:12", "event", None, "Ana Lima moved to York."),
}


@pytest.mark.parametrize("kind", TYPES, ids=lambda kind: kind.__name__)
def test_each_type_is_exported_with_exactly_its_fields_in_order(kind):
    assert getattr(mindpalace, kind.__name__) is kind
    assert kind.__name__ in mindpalace.__all__
    assert dataclasses.is_dataclass(kind)
    fields = dataclasses.fields(kind)
    assert [field.name for field in fields] == list(TYPES[kind])
    assert {field.name: field.type for field in fields} == TYPES[kind]


def test_a_message_has_no_attachments_unless_it_is_given_them():
    fields = {field.name: field for field in dataclasses.fields(Message)}
    assert fields["attachments"].default == ()
    assert all(field.default is dataclasses.MISSING
               for name, field in fields.items() if name != "attachments")
    assert Message(*EXAMPLES[Message][:-1]).attachments == ()


@pytest.mark.parametrize("kind", TYPES, ids=lambda kind: kind.__name__)
def test_each_type_is_frozen(kind):
    value = kind(*EXAMPLES[kind])
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(value, dataclasses.fields(kind)[0].name, 99)
    assert value == kind(*EXAMPLES[kind])


SIGNATURES = {
    "set_parties": ("(agent_name: str, user_name: str) -> None"),
    "record_message": (
        "(session: str, time: datetime.datetime, sender: str, text: str, "
        "job: str | None = None, conversation_id: str | None = None, "
        "attachments: collections.abc.Sequence[str] = ()) "
        "-> mindpalace.interface.Recorded"),
    # Attachments, before their message and until it.
    "record_attachment": (
        "(id: str, direction: str, path: str, name: str, media_type: str, "
        "bytes: int, time: datetime.datetime, turn: str | None = None, "
        "width: int | None = None, height: int | None = None) "
        "-> mindpalace.interface.Attachment"),
    "attachment": "(id: str) -> mindpalace.interface.Attachment | None",
    "turn_attachments": (
        "(turn: str) -> list[mindpalace.interface.Attachment]"),
    "unattached_attachments": (
        "(older_than: datetime.datetime) "
        "-> list[mindpalace.interface.Attachment]"),
    "forget_attachment": "(id: str) -> bool",
    "begin_consolidation": (
        "(session: str, requested_by: str | None = None) -> int | None"),
    "consolidation": "(id: int) -> dict",
    "consolidation_of": "(session: str) -> int | None",
    "consolidation_requested_by": "(session: str) -> str | None",
    "recover_tasks": "() -> int",
    "next_task": "() -> mindpalace.interface.Task | None",
    "complete_task": (
        "(id: int, output: str, usage: dict | None = None) -> bool"),
    "fail_task": "(id: int, error: str, usage: dict | None = None) -> None",
    "release_task": "(id: int, error: str) -> None",
    "retry_task": "(id: int) -> None",
    # With the time of the call, and the settings.
    "build_context": (
        "(session: str, now: datetime.datetime | None = None) "
        "-> list[mindpalace.interface.Part]"),
    "agent_profile": "() -> str | None",
    "read_messages": (
        "(before: str | None = None, limit: int = 100) "
        "-> list[mindpalace.interface.Message]"),
    "settings": "() -> dict",
    "set_settings": "(changes: dict) -> None",
    # Retrieval, and the tasks.
    "retrieve": (
        "(entity: str | None = None, date: str | None = None, "
        "words: str | None = None, of: str | None = None, "
        "before: str | None = None, limit: int = 30) "
        "-> list[mindpalace.interface.Row]"),
    "tasks": "(state: str | None = None, limit: int = 100) -> list[dict]",
}


@pytest.mark.parametrize("name", SIGNATURES)
def test_each_operation_has_exactly_its_signature(palace, name):
    assert str(inspect.signature(getattr(palace, name))) == SIGNATURES[name]
    assert not name.startswith("_") and callable(getattr(MindPalace, name))
