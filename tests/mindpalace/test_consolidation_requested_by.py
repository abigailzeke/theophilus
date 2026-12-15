"""Who requested a consolidation, through the door:
begin_consolidation keeps who requested it, "user" or "schedule", or no one
when not given; consolidation_requested_by gives it back for the session,
or None for a session never wrapped up; a second request keeps the first's;
a value of any other kind is refused before anything is written; and a
read that writes nothing."""

import pytest
from shared_support import at, files

NOW = at(2026, 12, 13, 4, 0)


def everything(palace):
    return [palace._query(f"SELECT * FROM {table}")
            for table in ("messages", "consolidations", "contexts", "tasks",
                          "settings")]


@pytest.fixture
def session(palace):
    palace._clock = lambda: NOW
    palace.set_parties("Rowan", "Ines")
    palace.record_message("s-1", at(2026, 12, 12, 21, 40), "user", "Hello.")
    palace.record_message("s-1", at(2026, 12, 12, 21, 41), "agent", "Hi.")
    return "s-1"


def test_a_session_never_wrapped_up_has_no_one(palace, session):
    assert palace.consolidation_requested_by("s-0") is None
    assert palace.consolidation_requested_by(session) is None


@pytest.mark.parametrize("who", ["user", "schedule"])
def test_who_requested_it_is_kept_with_the_session(palace, session, who):
    palace.begin_consolidation(session, requested_by=who)
    assert palace.consolidation_requested_by(session) == who
    assert palace._query("SELECT session, requested_by FROM "
                         "consolidations") == [(session, who)]


def test_one_begun_with_no_one_given_has_no_one(palace, session):
    palace.begin_consolidation(session)
    assert palace.consolidation_of(session) is not None
    assert palace.consolidation_requested_by(session) is None


def test_each_session_keeps_its_own(palace, session):
    palace.begin_consolidation(session, requested_by="user")
    palace.record_message("s-2", at(2026, 12, 13, 9), "user", "Again.")
    palace.begin_consolidation("s-2", requested_by="schedule")
    assert palace.consolidation_requested_by(session) == "user"
    assert palace.consolidation_requested_by("s-2") == "schedule"


def test_a_second_request_keeps_the_first(palace, session):
    first = palace.begin_consolidation(session, requested_by="schedule")
    assert palace.begin_consolidation(session, requested_by="user") == first
    assert palace.consolidation_requested_by(session) == "schedule"


@pytest.mark.parametrize("who", ["agent", "", "User", 1, True])
def test_another_value_is_refused_and_writes_nothing(palace, session, who):
    before = everything(palace)
    with pytest.raises(ValueError):
        palace.begin_consolidation(session, requested_by=who)
    assert everything(palace) == before
    assert palace.consolidation_of(session) is None


def test_the_read_changes_nothing(palace, directory, session):
    palace.begin_consolidation(session, requested_by="user")
    before, held = everything(palace), files(directory)
    for each in ("s-1", "s-2"):
        palace.consolidation_requested_by(each)
    assert everything(palace) == before
    assert files(directory) == held


def test_a_session_is_checked_as_a_message_checks_it(palace):
    with pytest.raises(ValueError):
        palace.consolidation_requested_by("")
    with pytest.raises(TypeError):
        palace.consolidation_requested_by(None)
