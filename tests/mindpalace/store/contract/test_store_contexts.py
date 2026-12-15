"""A session's context, for every adapter: the parts stored are read back
in order, each session's its own; a session with none stored has None; and
the parts are stored once, a second storing refused with nothing
written."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.interface import Part

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=timezone(timedelta(hours=8)))

PARTS = (
    Part("agent", "stable", "# The agent\n\nTheo, a lighthouse keeper."),
    Part("relationship", "stable", "# Theo and Ada\n\nOld friends."),
    Part("user", "stable", "# Ada\n\nA cartographer."),
    Part("entity index", "stable", "# Entities\n\n[1] Ada"),
    Part("day summaries", "changing", "# Days\n\n(None.)"),
    Part("yesterday and today", "changing", "# Today\n\nAda sailed."),
    Part("recent messages", "changing", "# Messages\n\nHello\x00there."),
)


def test_a_session_with_no_context_stored_has_none(store):
    with store.read() as unit:
        assert unit.context("session-1") is None


def test_a_sessions_parts_are_read_back_in_order(store):
    with store.write() as unit:
        unit.save_context("session-1", PARTS, NOON)
    with store.read() as unit:
        assert unit.context("session-1") == PARTS
        assert unit.context("session-2") is None


def test_one_part_is_stored_as_many_are(store):
    with store.write() as unit:
        unit.save_context("session-1", [PARTS[2]], NOON)
    with store.read() as unit:
        assert unit.context("session-1") == (PARTS[2],)


def test_each_sessions_context_is_its_own(store):
    with store.write() as unit:
        unit.save_context("session-1", PARTS[:2], NOON)
        unit.save_context("session-2", PARTS[2:], NOON)
    with store.read() as unit:
        assert unit.context("session-1") == PARTS[:2]
        assert unit.context("session-2") == PARTS[2:]


@pytest.mark.parametrize("second", [PARTS, PARTS[:1]], ids=["all", "one"])
def test_a_sessions_context_is_stored_once(store, second):
    with store.write() as unit:
        unit.save_context("session-1", PARTS, NOON)
    with pytest.raises(WriteRefusedError) as refused:
        with store.write() as unit:
            unit.save_context("session-1", second, NOON)
    assert "lighthouse" not in str(refused.value)
    with store.read() as unit:
        assert unit.context("session-1") == PARTS


@pytest.mark.parametrize("parts", [
    PARTS + (Part("eighth", "stable", "Quillback."),),
    (Part("agent", "loose", "Quillback."),),
    (Part("agent", "stable", ""),),
], ids=["eight-parts", "group", "empty-text"])
def test_a_context_against_the_rules_of_the_record_is_refused(store, parts):
    with pytest.raises(WriteRefusedError) as refused:
        with store.write() as unit:
            unit.save_context("session-1", parts, NOON)
    assert "Quillback" not in str(refused.value)
    with store.read() as unit:
        assert unit.context("session-1") is None
