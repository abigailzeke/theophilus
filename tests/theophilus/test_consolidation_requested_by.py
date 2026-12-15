"""The Memory port's consolidation_requested_by: who requested a session's
wrap-up, "user" or "schedule", kept with the session as begin_consolidation
was given it, so that the App says "Memory updated by you" or "Memory
updated automatically" from a fact the memory holds and never from the
time (docs/theophilus.md, 5.1 and 5.3; docs/mind-palace.md, 5.2
and 6.1.1). One body of tests, run against the fake memory and against the
adapter for Mind Palace over a real memory in a temporary directory; then
Wrap-up, which passes it on; then its log entries."""

import pytest

from fakes import FakeLog, FakeMemory
from test_failed_consolidations import real, said
from theophilus.ports.memory import MemoryUnavailable, Parties
from theophilus.recording import Recorder
from theophilus.use_cases.wrap_up import wrap_up


@pytest.fixture(params=["fake", "mind palace"])
def memory(request, tmp_path):
    made = FakeMemory() if request.param == "fake" else \
        real(tmp_path / "memory")
    made.set_parties(Parties("Rowan", "Ines"))
    yield made
    made.close()


def test_a_session_not_wrapped_up_has_no_one(memory):
    assert memory.consolidation_requested_by("s-0") is None
    memory.record_message(said("s-1", "Plan Saturday."))
    assert memory.consolidation_requested_by("s-1") is None


@pytest.mark.parametrize("who", ["user", "schedule"])
def test_who_requested_it_is_kept_with_the_session(memory, who):
    memory.record_message(said("s-1", "Plan Saturday."))
    memory.begin_consolidation("s-1", requested_by=who)
    assert memory.consolidation_requested_by("s-1") == who
    assert memory.consolidation_state("s-1") == "pending"


def test_with_no_one_given_no_one_is_kept(memory):
    memory.record_message(said("s-1", "Plan Saturday."))
    memory.begin_consolidation("s-1")
    assert memory.consolidation_state("s-1") == "pending"
    assert memory.consolidation_requested_by("s-1") is None


def test_each_session_keeps_its_own_and_a_second_request_the_first(memory):
    memory.record_message(said("s-1", "Plan Saturday."))
    memory.begin_consolidation("s-1", requested_by="schedule")
    memory.begin_consolidation("s-1", requested_by="user")
    memory.record_message(said("s-2", "And Sunday."))
    memory.begin_consolidation("s-2", requested_by="user")
    assert memory.consolidation_requested_by("s-1") == "schedule"
    assert memory.consolidation_requested_by("s-2") == "user"


def test_a_session_with_no_message_keeps_no_one(memory):
    memory.begin_consolidation("s-9", requested_by="user")
    assert memory.consolidation_requested_by("s-9") is None


@pytest.mark.parametrize("who", ["agent", "", "User", 1])
def test_another_value_is_refused_and_nothing_is_written(memory, who):
    memory.record_message(said("s-1", "Plan Saturday."))
    with pytest.raises(ValueError):
        memory.begin_consolidation("s-1", requested_by=who)
    assert memory.consolidation_state("s-1") is None
    assert memory.open_session() == "s-1"


def test_a_session_id_not_of_its_form_is_a_value_error(memory):
    with pytest.raises(ValueError):
        memory.consolidation_requested_by("")


def test_once_closed_it_is_unavailable(memory):
    memory.close()
    with pytest.raises(MemoryUnavailable):
        memory.consolidation_requested_by("s-1")


@pytest.mark.parametrize("who", ["user", "schedule", None])
def test_wrap_up_passes_on_who_requested_it(memory, who):
    memory.record_message(said("s-1", "Plan Saturday."))
    wrap_up("s-1", memory=memory, requested_by=who)
    assert memory.consolidation_requested_by("s-1") == who


def test_its_log_entries_say_who_and_nothing_else():
    log = FakeLog()
    memory = Recorder(log).proxy(FakeMemory(), "api_server", "memory")
    memory.set_parties(Parties("Rowan", "Ines"))
    memory.record_message(said("s-1", "Plan Saturday."))
    memory.begin_consolidation("s-1", requested_by="user")
    assert memory.consolidation_requested_by("s-1") == "user"
    assert memory.consolidation_requested_by("s-2") is None
    entries = [entry for entry in log.entries
               if entry.name in ("memory.begin_consolidation",
                                 "memory.consolidation_requested_by")]
    assert [(entry.name, entry.level, entry.session, entry.fields)
            for entry in entries] == [
        ("memory.begin_consolidation", "info", "s-1", {"by": "user"}),
        ("memory.consolidation_requested_by", "debug", "s-1",
         {"by": "user"}),
        ("memory.consolidation_requested_by", "debug", "s-2", {})]
