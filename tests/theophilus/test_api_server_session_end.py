"""The API server's word of when each session on a page was wrapped up:
given the Memory port's consolidation_begun, every session on a page whose
wrap-up has begun carries "wrapped_up_at", the time its
consolidation began, pending, done and failed alike, in the format GET
/api/unsaved-sessions lists it; a session whose wrap-up has not begun
keeps null; and a wiring without the read gives what it gave before. Over
real HTTP, against the fake memory and against Mind Palace over a real
memory (docs/theophilus.md, 5.1, 5.3 and 6.6)."""

from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeMemory
from test_api_server import REPLY, World
from test_api_server_earlier import Conversation, Counted, read
from test_failed_consolidations import NOTHING_FOUND, fails_for_good, real
from theophilus.ports.memory import MemoryUnavailable, Parties

# The hour a day starts, on 13 Dec 2026.
AT_FOUR = datetime(2026, 12, 13, 4, 0, 0, 250000,
                   tzinfo=timezone(timedelta(hours=8)))
SAID_AT_FOUR = "2026-12-13T04:00:00+08:00"


def served(memory, replies=(), **given):
    """An API server over memory, given every read of the earlier
    messages, the time of a wrap-up's beginning among them."""
    reads = {"consolidation_state": memory.consolidation_state,
             "failed_consolidations": memory.failed_consolidations,
             "consolidation_begun": memory.consolidation_begun}
    world = World(replies, memory=memory, **{**reads, **given})
    world.server.read_messages = memory.read_messages
    return world


@pytest.fixture
def memory():
    made = FakeMemory()
    made.clock = lambda: AT_FOUR
    return made


@pytest.fixture
def world(memory):
    made = served(memory)
    yield made
    made.server.stop()


def test_every_session_wrapped_up_says_when_pending_done_or_failed(world,
                                                                  memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    made = Conversation(memory).first_words().session("s-1", 3)
    # Each wrap-up an hour after the one before.
    hours = iter(AT_FOUR + timedelta(hours=hour) for hour in range(1, 9))
    memory.clock = lambda: next(hours)
    made.session("s-2", 3).session("s-3", 3).session("s-4", 2, wrapped=False)
    # s-0 done, s-1 failed, s-2 running, s-3 waiting.
    assert memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    fails_for_good(memory, memory.next_task())
    memory.next_task()
    sessions = read(world)["earlier"]["sessions"]
    assert sessions == {
        "s-3": {"consolidation": "pending",
                "wrapped_up_at": "2026-12-13T06:00:00+08:00",
                "wrapped_up_by": None},
        "s-2": {"consolidation": "pending",
                "wrapped_up_at": "2026-12-13T05:00:00+08:00",
                "wrapped_up_by": None},
        "s-1": {"consolidation": "failed", "wrapped_up_at": SAID_AT_FOUR,
                "wrapped_up_by": None},
        "s-0": {"consolidation": "done", "wrapped_up_at": SAID_AT_FOUR,
                "wrapped_up_by": None}}
    # A failed one says what the unsaved sessions say of it.
    [listed] = world.request("GET", "/api/unsaved-sessions")[2]["sessions"]
    assert listed == {"id": "s-1", "wrapped_up_at": SAID_AT_FOUR}


def test_a_session_not_wrapped_up_keeps_no_time(world, memory):
    Conversation(memory).session("s-1", 2, wrapped=False).session(
        "s-2", 2, wrapped=False, day=1)
    assert read(world)["earlier"]["sessions"] == {
        "s-1": {"consolidation": None, "wrapped_up_at": None,
                "wrapped_up_by": None}}


def test_the_time_stays_from_pending_to_done(world, memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    Conversation(memory).session("s-1", 2).session("s-2", 1, wrapped=False)
    memory.clock = lambda: AT_FOUR + timedelta(days=1)
    seen = [read(world)["earlier"]["sessions"]["s-1"]]
    assert memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    seen.append(read(world)["earlier"]["sessions"]["s-1"])
    assert seen == [{"consolidation": "pending", "wrapped_up_at": SAID_AT_FOUR,
                     "wrapped_up_by": None},
                    {"consolidation": "done", "wrapped_up_at": SAID_AT_FOUR,
                     "wrapped_up_by": None}]


def test_after_new_session_the_session_just_wrapped_up_says_when(memory):
    def new_session():
        session = memory.open_session()
        if session is not None:
            memory.begin_consolidation(session)
        return session

    world = served(memory, replies=[REPLY], new_session=new_session)
    try:
        world.send("Book the train to Florence.", "m-1")
        assert world.request("POST", "/api/new-session", {})[2] == \
            {"wrapped_up": "session-1"}
        assert read(world)["earlier"]["sessions"] == {"session-1": {
            "consolidation": "pending", "wrapped_up_at": SAID_AT_FOUR,
            "wrapped_up_by": None}}
    finally:
        world.server.stop()


def test_a_page_before_says_when_its_sessions_were_wrapped_up(world, memory):
    days = iter(AT_FOUR + timedelta(days=day) for day in range(9))
    memory.clock = lambda: next(days)
    Conversation(memory).first_words().session("s-1", 40).session(
        "s-2", 2, wrapped=False, day=1)
    cursor = read(world)["earlier"]["before"]
    page = read(world, cursor)
    assert page["sessions"] == {
        "s-1": {"consolidation": "pending",
                "wrapped_up_at": "2026-12-14T04:00:00+08:00",
                "wrapped_up_by": None},
        "s-0": {"consolidation": "pending", "wrapped_up_at": SAID_AT_FOUR,
                "wrapped_up_by": None}}


def test_the_time_is_to_the_second_at_the_memorys_own_offset(world, memory):
    memory.clock = lambda: datetime(2026, 12, 13, 4, 0, 59, 999000,
                                    tzinfo=timezone(timedelta(hours=-5,
                                                              minutes=-30)))
    Conversation(memory).session("s-1", 2)
    assert read(world)["earlier"]["sessions"]["s-1"]["wrapped_up_at"] == \
        "2026-12-13T04:00:59-05:30"


@pytest.mark.parametrize("given", [
    None, "2026-12-13T04:00:00+08:00", datetime(2026, 12, 13, 4), 1765584000,
], ids=["none", "a string", "a time with no offset", "a number"])
def test_what_is_not_an_aware_time_is_no_time(memory, given):
    Conversation(memory).session("s-1", 2)
    world = served(memory, consolidation_begun=lambda session: given)
    try:
        assert read(world)["earlier"]["sessions"]["s-1"] == \
            {"consolidation": "pending", "wrapped_up_at": None,
             "wrapped_up_by": None}
    finally:
        world.server.stop()


def test_a_failed_session_with_no_time_of_the_memorys_has_the_lists(memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    Conversation(memory).session("s-1", 2).session("s-2", 2)
    fails_for_good(memory, memory.next_task())
    world = served(memory, consolidation_begun=lambda session: None)
    try:
        assert read(world)["earlier"]["sessions"] == {
            "s-2": {"consolidation": "pending", "wrapped_up_at": None,
                    "wrapped_up_by": None},
            "s-1": {"consolidation": "failed",
                    "wrapped_up_at": SAID_AT_FOUR, "wrapped_up_by": None}}
    finally:
        world.server.stop()


def test_what_one_read_asks_of_the_memory(memory):
    names = ["consolidation_state", "consolidation_begun",
             "failed_consolidations"]
    counted = Counted(memory, names)
    world = served(memory, **{name: getattr(counted, name) for name in names})
    try:
        memory.set_parties(Parties("Rowan", "Ines"))
        Conversation(memory).first_words().session("s-1", 5).session(
            "s-2", 3, wrapped=False).session("s-3", 2, wrapped=False)
        read(world)
        # The page holds s-0, s-1 and s-2, the last not wrapped up: a time
        # for each of the two that were.
        assert counted.calls == {"consolidation_state": 3,
                                 "consolidation_begun": 2,
                                 "failed_consolidations": 0}
        # A failed one with its time from the memory needs no list.
        fails_for_good(memory, memory.next_task())
        read(world)
        assert counted.calls == {"consolidation_state": 6,
                                 "consolidation_begun": 4,
                                 "failed_consolidations": 0}
    finally:
        world.server.stop()


def test_a_memory_that_cannot_say_when_refuses_the_read(world, memory):
    Conversation(memory).session("s-1", 2)

    def unavailable(session):
        raise MemoryUnavailable("the memory's database failed",
                                reason="database_failed")

    world.server.consolidation_begun = unavailable
    status, _, data = world.request("GET", "/api/messages")
    assert (status, data["error"]) == (503, "memory_unavailable")


def test_without_the_read_a_session_has_a_time_only_once_failed(memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    Conversation(memory).session("s-1", 2).session("s-2", 2)
    fails_for_good(memory, memory.next_task())
    world = World(memory=memory,
                  consolidation_state=memory.consolidation_state,
                  failed_consolidations=memory.failed_consolidations)
    world.server.read_messages = memory.read_messages
    try:
        assert read(world)["earlier"]["sessions"] == {
            "s-2": {"consolidation": "pending", "wrapped_up_at": None,
                    "wrapped_up_by": None},
            "s-1": {"consolidation": "failed",
                    "wrapped_up_at": SAID_AT_FOUR, "wrapped_up_by": None}}
    finally:
        world.server.stop()


# Against Mind Palace, over a real memory.


@pytest.fixture
def palace(tmp_path):
    made = real(tmp_path / "memory")
    made._memory()._clock = lambda: AT_FOUR
    world = served(made)
    yield world
    world.server.stop()
    made.close()


@pytest.mark.parametrize("state", ["pending", "running", "done", "failed"])
def test_with_mind_palace_each_state_says_when(palace, state):
    memory = palace.memory
    memory.set_parties(Parties("Rowan", "Ines"))
    Conversation(memory).session("s-1", 2)
    memory._memory()._clock = lambda: AT_FOUR + timedelta(hours=2)
    if state == "running":
        memory.next_task()
    elif state == "done":
        assert memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    elif state == "failed":
        fails_for_good(memory, memory.next_task())
    sessions = read(palace)["earlier"]["sessions"]
    assert sessions == {"s-1": {
        "consolidation": {"running": "pending"}.get(state, state),
        "wrapped_up_at": SAID_AT_FOUR, "wrapped_up_by": None}}
    if state == "failed":
        [listed] = palace.request("GET", "/api/unsaved-sessions")[2][
            "sessions"]
        assert listed["wrapped_up_at"] == SAID_AT_FOUR


def test_with_mind_palace_a_page_before_says_when(palace):
    memory = palace.memory
    Conversation(memory).first_words().session("s-1", 40).session(
        "s-2", 2, wrapped=False, day=1)
    cursor = read(palace)["earlier"]["before"]
    page = read(palace, cursor)
    assert {session: standing["wrapped_up_at"]
            for session, standing in page["sessions"].items()} == \
        {"s-1": SAID_AT_FOUR, "s-0": SAID_AT_FOUR}
