"""consolidation_of through the door: the id of the consolidation that
wrapped a session up, or None for a session never seen and for one that
holds messages and has not been wrapped up; each session's own; and a read
that writes nothing."""

import pytest
from shared_support import at, files

NOW = at(2026, 12, 7, 23, 30)


def everything(palace):
    return [palace._query(f"SELECT * FROM {table}")
            for table in ("messages", "consolidations", "contexts", "tasks",
                          "settings")]


@pytest.fixture
def session(palace):
    palace._clock = lambda: NOW
    palace.set_parties("Quill", "Jonah Price")
    palace.record_message("s-1", at(2026, 12, 7, 18), "user", "Hello.")
    palace.record_message("s-1", at(2026, 12, 7, 18, 1), "agent", "Hi.")
    return "s-1"


def test_a_session_never_seen_has_none(palace):
    assert palace.consolidation_of("s-1") is None


def test_a_session_with_messages_and_no_wrap_up_has_none(palace, session):
    assert palace.consolidation_of(session) is None


def test_a_wrapped_up_session_gives_its_consolidations_id(palace, session):
    consolidation = palace.begin_consolidation(session)
    assert palace.consolidation_of(session) == consolidation
    # Each session's own, and nothing of one wrapped up after it.
    palace.record_message("s-2", at(2026, 12, 7, 19), "user", "Again.")
    assert palace.consolidation_of("s-2") is None
    second = palace.begin_consolidation("s-2")
    assert second != consolidation
    assert palace.consolidation_of("s-2") == second
    assert palace.consolidation_of(session) == consolidation


def test_the_read_changes_nothing(palace, directory, session):
    palace.build_context(session)
    palace.record_message("s-2", at(2026, 12, 7, 19), "user", "Again.")
    palace.begin_consolidation("s-2")
    before, held = everything(palace), files(directory)
    for each in ("s-1", "s-2", "s-3"):
        palace.consolidation_of(each)
    assert everything(palace) == before
    assert files(directory) == held
    # The open session still takes a message.
    assert palace.record_message("s-1", at(2026, 12, 7, 20), "user",
                                 "One more.").created


@pytest.mark.parametrize("session, error", [
    (None, TypeError), (12, TypeError), ("", ValueError),
    ("s" * 201, ValueError), ("s-\x001", ValueError),
    ("s-\ud8001", ValueError)])
def test_a_session_is_checked_as_record_message_checks_it(palace, session,
                                                          error):
    with pytest.raises(error):
        palace.consolidation_of(session)
