"""Who updated the memory, as the API server says it: given the
Memory port's consolidation_requested_by, every session on a page whose
wrap-up has begun carries "wrapped_up_by", who requested it, "user" or
"schedule", as the memory keeps it with the session, and null where the
memory keeps no one; a session not wrapped up carries null; and a wiring
without the read gives what it gave before. Through the composition root,
"New session", which "Update now" calls, is the user's, and the wrap-up
at the hour a day starts the schedule's."""

from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeMemory
from test_api_server import World
from test_api_server_earlier import Conversation, read
from test_composition import placed, request
from test_wrap_up_whole_path import AGENT, FIRST, USER, ModelRunner, said
from first_words_support import WordsRefused
from theophilus.composition import Theophilus
from theophilus.ports.memory import Message, Parties

AT_FOUR = datetime(2026, 12, 13, 4, 0, tzinfo=timezone(timedelta(hours=8)))


def served(memory, **given):
    reads = {"consolidation_state": memory.consolidation_state,
             "failed_consolidations": memory.failed_consolidations,
             "consolidation_begun": memory.consolidation_begun,
             "consolidation_requested_by":
                 memory.consolidation_requested_by}
    world = World((), memory=memory, **{**reads, **given})
    world.server.read_messages = memory.read_messages
    return world


@pytest.fixture
def memory():
    made = FakeMemory()
    made.clock = lambda: AT_FOUR
    return made


def by_session(world):
    return {session: standing.get("wrapped_up_by", "absent")
            for session, standing in read(world)["earlier"]["sessions"]
            .items()}


def test_each_session_says_who_requested_its_wrap_up(memory):
    world = served(memory)
    try:
        made = Conversation(memory)
        made.session("s-1", 3, wrapped=False)
        memory.begin_consolidation("s-1", requested_by="schedule")
        made.session("s-2", 3, wrapped=False)
        memory.begin_consolidation("s-2", requested_by="user")
        made.session("s-3", 2, wrapped=False)
        memory.begin_consolidation("s-3")
        made.session("s-4", 2, wrapped=False)
        assert by_session(world) == {"s-1": "schedule", "s-2": "user",
                                     "s-3": None}
    finally:
        world.server.stop()


def test_a_session_not_wrapped_up_says_no_one(memory):
    world = served(memory)
    try:
        Conversation(memory).session("s-1", 2, wrapped=False).session(
            "s-2", 2, wrapped=False, day=1)
        assert by_session(world) == {"s-1": None}
    finally:
        world.server.stop()


def test_a_word_the_memory_should_never_give_is_no_one(memory):
    world = served(memory, consolidation_requested_by=lambda session: "me")
    try:
        Conversation(memory).session("s-1", 2).session("s-2", 1,
                                                       wrapped=False)
        assert by_session(world) == {"s-1": None}
    finally:
        world.server.stop()


def test_new_session_through_the_composition_root_is_the_users(tmp_path):
    theophilus = Theophilus(placed(tmp_path),
                            runner=WordsRefused(ModelRunner()))
    theophilus.start()
    try:
        assert request(theophilus, "PUT", "/api/names",
                       {"agent": AGENT, "user": USER})[0] == 200
        said(theophilus, "m-1", FIRST)
        first = request(theophilus, "GET", "/api/messages")[1]["session"]
        assert request(theophilus, "POST", "/api/new-session", {})[1] == \
            {"wrapped_up": first}
        earlier = request(theophilus, "GET", "/api/messages")[1]["earlier"]
        assert earlier["sessions"][first]["wrapped_up_by"] == "user"
        assert theophilus.memory.consolidation_requested_by(first) == "user"
    finally:
        theophilus.stop()


def test_the_wrap_up_at_the_hour_a_day_starts_is_the_schedules(tmp_path):
    theophilus = Theophilus(placed(tmp_path),
                            runner=WordsRefused(ModelRunner()))
    theophilus.start()
    try:
        # Confirmed, as they are before any message is recorded.
        theophilus.settings.save_names(Parties(AGENT, USER))
        theophilus.memory.set_parties(Parties(AGENT, USER))
        theophilus.memory.record_message(Message(
            "s-old", datetime.now().astimezone() - timedelta(days=2), "user",
            "Plan Saturday.", "m-old"))
        theophilus.scheduler.at_day_start()
        assert theophilus.memory.consolidation_requested_by("s-old") == \
            "schedule"
        earlier = request(theophilus, "GET", "/api/messages")[1]["earlier"]
        assert earlier["sessions"]["s-old"]["wrapped_up_by"] == "schedule"
    finally:
        theophilus.stop()
