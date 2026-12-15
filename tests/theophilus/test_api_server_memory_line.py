"""The API server's read of the memory's updates: GET
/api/memory gives when the memory was last updated, which is when the
latest session wrapped up was, whether any was, the hour a day starts and
the next start of a day, so that the App's line at the top of the
conversation is right on a device that has read no earlier message. Over
real HTTP, against the fake memory, and through the composition root
(docs/theophilus.md, 5.1 and 5.3)."""

from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeMemory
from test_api_server import REPLY, World
from test_api_server_earlier import Conversation
from test_composition import placed, request
from test_failed_consolidations import NOTHING_FOUND, fails_for_good
from theophilus.adapters.inbound.api_server import MEMORY, NOTICE_HEADER
from theophilus.adapters.inbound.scheduler import next_start
from theophilus.adapters.outbound.claude_code import CHOICES
from theophilus.composition import Theophilus
from theophilus.conversation import UPDATES_READ
from theophilus.notices import NoticeBoard
from theophilus.ports.memory import MemoryUnavailable, Message, Parties
from theophilus.ports.provider import ROLES

SINGAPORE = timezone(timedelta(hours=8))
AT_FOUR = datetime(2026, 12, 13, 4, 0, 0, 250000, tzinfo=SINGAPORE)
SAID_AT_FOUR = "2026-12-13T04:00:00+08:00"
NEXT_FOUR = datetime(2026, 12, 14, 4, 0, tzinfo=SINGAPORE)


def served(memory, replies=(), **given):
    """An API server over memory, given the reads of the memory's line."""
    reads = {"consolidation_state": memory.consolidation_state,
             "failed_consolidations": memory.failed_consolidations,
             "consolidation_begun": memory.consolidation_begun,
             "day_start_hour": memory.day_start_hour,
             "next_day_start": lambda hour: NEXT_FOUR.replace(hour=hour)}
    world = World(replies, memory=memory, **{**reads, **given})
    world.server.read_messages = memory.read_messages
    return world


def line(world):
    status, headers, data = world.request("GET", MEMORY)
    assert status == 200, data
    return data


@pytest.fixture
def memory():
    made = FakeMemory()
    made.clock = lambda: AT_FOUR
    return made


def done(memory):
    """Every task waiting in the memory answered, so that each session
    wrapped up is taken into it whole."""
    while (task := memory.next_task()) is not None:
        memory.complete_task(task.id, NOTHING_FOUND)


@pytest.fixture
def world(memory):
    made = served(memory)
    yield made
    made.server.stop()


def test_before_any_wrap_up_the_memory_was_never_updated(world):
    assert line(world) == {"latest": None, "updated_at": None,
                           "day_start_hour": 4,
                           "next_update_at": "2026-12-14T04:00:00+08:00"}


def test_an_open_session_with_no_session_before_is_not_an_update(world,
                                                                memory):
    Conversation(memory).session("s-1", 4, wrapped=False)
    assert line(world)["latest"] is None
    assert line(world)["updated_at"] is None


def test_the_first_words_session_is_an_update_once_it_is_done(world,
                                                              memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    Conversation(memory).first_words("s-0").session("s-1", 3, wrapped=False,
                                                    day=1)
    # Still working: no time is given as the last update.
    assert line(world)["latest"] == "pending"
    assert line(world)["updated_at"] is None
    done(memory)
    assert line(world)["latest"] == "done"
    assert line(world)["updated_at"] == SAID_AT_FOUR


def test_the_latest_session_done_gives_the_time(world, memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    made = Conversation(memory).first_words().session("s-1", 3)
    hours = iter(AT_FOUR + timedelta(hours=hour) for hour in range(1, 9))
    memory.clock = lambda: next(hours)
    made.session("s-2", 3).session("s-3", 2, wrapped=False)
    done(memory)
    # s-2 was wrapped up at five, an hour after s-1; s-3 is open.
    assert line(world)["updated_at"] == "2026-12-13T05:00:00+08:00"
    # With nothing open, the newest session wrapped up is the latest, and
    # once it is done, its time is the last update's.
    memory.begin_consolidation("s-3")
    assert line(world)["latest"] == "pending"
    assert line(world)["updated_at"] == "2026-12-13T05:00:00+08:00"
    done(memory)
    assert line(world)["updated_at"] == "2026-12-13T06:00:00+08:00"


def test_the_latest_update_says_how_it_stands_and_only_one_done_its_time(
        world, memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    made = Conversation(memory).first_words()
    memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    assert line(world)["latest"] == "done"
    assert line(world)["updated_at"] == SAID_AT_FOUR
    # s-1, wrapped up at ten, is still working, and then fails for good:
    # the last update is still four's.
    memory.clock = lambda: AT_FOUR + timedelta(hours=6)
    made.session("s-1", 3)
    assert line(world)["latest"] == "pending"
    assert line(world)["updated_at"] == SAID_AT_FOUR
    fails_for_good(memory, memory.next_task())
    assert memory.consolidation_state("s-1") == "failed"
    assert line(world)["latest"] == "failed"
    assert line(world)["updated_at"] == SAID_AT_FOUR


def test_a_time_the_memory_cannot_tell_is_updated_with_no_time(memory):
    world = served(memory, consolidation_begun=lambda session: None,
                   failed_consolidations=lambda: ())
    try:
        memory.set_parties(Parties("Rowan", "Ines"))
        Conversation(memory).first_words().session("s-1", 2, wrapped=False)
        done(memory)
        assert line(world)["latest"] == "done"
        assert line(world)["updated_at"] is None
    finally:
        world.server.stop()


def test_it_reads_back_past_an_open_session_longer_than_one_read(world,
                                                                 memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    Conversation(memory).first_words("s-0").session("s-1", 2205,
                                                    wrapped=False)
    done(memory)
    assert len(memory.read_messages(1000)) == 1000
    assert line(world) == {"latest": "done", "updated_at": SAID_AT_FOUR,
                           "day_start_hour": 4,
                           "next_update_at": "2026-12-14T04:00:00+08:00"}


def test_the_hour_a_day_starts_is_the_memorys_own(world, memory):
    memory.day_start = 6
    assert line(world)["day_start_hour"] == 6
    assert line(world)["next_update_at"] == "2026-12-14T06:00:00+08:00"


def test_it_takes_get_alone(world):
    status, headers, data = world.request("POST", MEMORY, {})
    assert status == 405 and headers["Allow"] == "GET"


def test_an_unavailable_memory_is_503(world, memory):
    def unavailable():
        raise MemoryUnavailable("closed", reason="closed")
    world.server.day_start_hour = unavailable
    status, _, data = world.request("GET", MEMORY)
    assert status == 503 and data["error"] == "memory_unavailable"


def test_it_carries_the_number_of_the_last_notice(memory):
    board = NoticeBoard()
    world = served(memory, notices=board)
    try:
        board.announce("session")
        status, headers, _ = world.request("GET", MEMORY)
        assert status == 200
        assert headers[NOTICE_HEADER] == str(board.number())
    finally:
        world.server.stop()


def test_new_session_moves_the_time_to_its_own_wrap_up(memory):
    def wrapped():
        session = memory.open_session()
        if session is not None:
            memory.begin_consolidation(session)
        return session
    world = served(memory, [REPLY], new_session=wrapped)
    try:
        memory.set_parties(Parties("Rowan", "Ines"))
        memory.record_message(Message("s-1", AT_FOUR - timedelta(hours=1),
                                      "user", "Plan Saturday.", "m-1"))
        assert line(world)["latest"] is None
        memory.clock = lambda: AT_FOUR + timedelta(hours=6)
        status, _, data = world.request("POST", "/api/new-session", {})
        assert (status, data) == (200, {"wrapped_up": "s-1"})
        assert line(world)["latest"] == "pending"
        assert line(world)["updated_at"] is None
        done(memory)
        assert line(world) == {"latest": "done",
                               "updated_at": "2026-12-13T10:00:00+08:00",
                               "day_start_hour": 4,
                               "next_update_at": "2026-12-14T04:00:00+08:00"}
    finally:
        world.server.stop()


def test_the_next_start_of_a_day_is_the_schedulers_own():
    # The composition root gives the server the Scheduler's reckoning.
    now = datetime(2026, 12, 13, 3, 59).astimezone()
    assert next_start(now, 4) == now.replace(minute=0, hour=4)
    later = datetime(2026, 12, 13, 4, 0).astimezone()
    assert next_start(later, 4).date() == later.date() + timedelta(days=1)


def test_the_composition_root_serves_it(tmp_path):
    theophilus = Theophilus(placed(tmp_path))
    theophilus.start()
    try:
        status, given = request(theophilus, "GET", MEMORY)
        assert status == 200
        assert given["latest"] is None and given["updated_at"] is None
        assert given["day_start_hour"] == 4
        upcoming = datetime.fromisoformat(given["next_update_at"])
        assert upcoming > datetime.now().astimezone()
        assert upcoming.hour == 4 and upcoming.minute == 0
        assert upcoming - datetime.now().astimezone() <= timedelta(days=1)
    finally:
        theophilus.stop()


def test_the_models_read_carries_the_number_of_the_last_notice(memory):
    # The App reads the models again on a change of the settings, for the
    # model's name at the top of the conversation, as it reads the rest.
    board = NoticeBoard()
    world = served(memory, notices=board,
                   model_choices={role: lambda: CHOICES for role in ROLES},
                   choose_model=lambda role, model: None)
    try:
        board.announce("settings")
        board.announce("settings")
        status, headers, _ = world.request("GET", "/api/models")
        assert (status, headers[NOTICE_HEADER]) == (200, str(board.number()))
        status, headers, _ = world.request(
            "PUT", "/api/models", {"role": "conversation", "model": "opus"})
        assert status == 200 and NOTICE_HEADER not in headers
    finally:
        world.server.stop()


def test_it_looks_back_no_further_than_its_bound_for_an_update_done(
        world, memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    made = Conversation(memory).first_words()
    done(memory)
    for number in range(1, UPDATES_READ + 1):
        made.session(f"s-{number}", 1)
    assert line(world)["latest"] == "pending"
    # The update done is the bound's one further back: not looked at.
    assert line(world)["updated_at"] is None
