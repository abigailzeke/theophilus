"""The API server's read of the conversation, the whole of it readable from
the App: GET
/api/messages gives the open session's messages and a page of the thirty
before them, across every earlier session, with where each session on the
page stands in the memory; GET /api/messages?before=<cursor> gives the page
before a page, until none is older. Over real HTTP, against the fake memory
and against Mind Palace over a real memory: whole conversations read back to
their first message, with the pages falling inside sessions and between
them, and no message given twice or left out (docs/theophilus.md, 5.1 and
5.3; docs/mind-palace.md, 5.2)."""

from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import pytest

from fakes import FakeMemory
from test_api_server import REPLY, World
from test_failed_consolidations import (
    FAILED,
    NOTHING_FOUND,
    fails_for_good,
    real,
)
from theophilus.adapters.inbound.api_server import TOLD_CURSOR
from theophilus.conversation import EARLIER_PAGE
from theophilus.ports.memory import MemoryUnavailable, Message, Parties

DAY_ONE = datetime(2026, 12, 9, 21, 0, tzinfo=timezone(timedelta(hours=8)))

FIRST_WORDS = ("Hello Ines, I'm Rowan. I remember what you tell me, since "
               "every message is kept. How would you like me to be?")


class Conversation:
    """A conversation recorded into a memory, session after session, over
    several days: each session a run of messages of the user's and the
    agent's, a user's message with a conversation ID of its own followed by
    up to three of the agent's with none, so that a page often begins or
    ends on a message no cursor can name. It keeps every message, oldest
    first, as (session, sender, text)."""

    def __init__(self, memory):
        self.memory = memory
        self.said = []
        self.minute = 0

    def first_words(self, session="s-0"):
        self._record(session, "agent", FIRST_WORDS, "first_words",
                     job="first_words")
        self.memory.begin_consolidation(session)
        return self

    def session(self, session, count, wrapped=True, day=0, same_time=False):
        """Records count messages in session, on the day given, and wraps
        it up unless wrapped is False. With same_time, every message of it
        has one time, and only the order they were recorded in tells them
        apart."""
        self.minute = max(self.minute, day * 24 * 60)
        at = self.minute + 1
        first = sum(1 for said in self.said if said[0] == session)
        for index in range(first, first + count):
            sender = "user" if index % 4 == 0 else "agent"
            self._record(session, sender, f"{session}, message {index + 1}",
                         f"{session}/m-{index}" if sender == "user" else None,
                         minute=at if same_time else None)
        if same_time:
            self.minute = at
        if wrapped:
            self.memory.begin_consolidation(session)
        return self

    def _record(self, session, sender, text, conversation_id, job=None,
                minute=None):
        if minute is None:
            self.minute += 1
            minute = self.minute
        self.memory.record_message(Message(
            session, DAY_ONE + timedelta(minutes=minute), sender, text,
            conversation_id, job))
        self.said.append((session, sender, text))


def served(memory, replies=(), **given):
    """An API server over memory, given the reads of the earlier messages:
    its read of the messages takes before, as the memory's own does."""
    world = World(replies, memory=memory,
                  consolidation_state=memory.consolidation_state,
                  failed_consolidations=memory.failed_consolidations,
                  **given)
    world.server.read_messages = memory.read_messages
    return world


def read(world, cursor=None):
    path = "/api/messages" if cursor is None else \
        f"/api/messages?before={quote(cursor, safe='')}"
    status, _, data = world.request("GET", path)
    assert status == 200, data
    return data


def every_page(world):
    """The first read, then each page before it, until none is older."""
    first = read(world)
    pages = [first["earlier"]]
    while pages[-1]["before"] is not None:
        pages.append(read(world, pages[-1]["before"]))
        assert len(pages) < 100
    return first, pages


def as_said(message):
    return (message["session"], message["sender"], message["text"])


def shown(first, pages):
    """Every message the reads gave, newest first: the open session's,
    then each page's."""
    return [(first["session"], message["sender"], message["text"])
            for message in first["messages"]] + \
        [as_said(message) for page in pages for message in page["messages"]]


@pytest.fixture
def memory():
    return FakeMemory()


@pytest.fixture
def world(memory):
    made = served(memory)
    yield made
    made.server.stop()


# A user's very first conversation.


def test_a_first_conversation_has_nothing_earlier(world, memory):
    assert read(world) == {"session": None, "messages": [],
                           "context_tokens": None, "context_window": None,
                           "answering": None,
                           "earlier": {"messages": [], "sessions": {},
                                       "before": None},
                           "first_words": True}
    memory.record_message(Message("s-0", DAY_ONE, "agent", FIRST_WORDS,
                                  "first_words", job="first_words"))
    Conversation(memory).session("s-0", 5, wrapped=False)
    data = read(world)
    assert len(data["messages"]) == 6
    assert data["earlier"] == {"messages": [], "sessions": {},
                               "before": None}


# The whole conversation, read back to its first message.


LAYOUTS = {
    # The first page ends where a session began: between two sessions.
    "a page ends between two sessions": (
        [("s-1", 20, 0), ("s-2", 9, 1), ("s-3", 21, 1)], ("s-4", 4),
        [30, 21]),
    # The first page ends inside a session, and so do the next.
    "a page ends inside a session": (
        [("s-1", 40, 0), ("s-2", 25, 2)], ("s-3", 3), [30, 30, 6]),
    # No session is open: the first page is the newest thirty.
    "no session is open": (
        [("s-1", 12, 0), ("s-2", 30, 1)], None, [30, 13]),
    # Exactly thirty earlier: one page, and none older.
    "exactly thirty are earlier": (
        [("s-1", 29, 0)], ("s-2", 2), [30]),
    # Fewer than a page.
    "fewer than a page": (
        [("s-1", 7, 0), ("s-2", 5, 1)], ("s-3", 1), [13]),
}


@pytest.mark.parametrize("layout", LAYOUTS)
def test_the_whole_conversation_is_read_back_to_its_first_message(
        world, memory, layout):
    earlier, open_session, sizes = LAYOUTS[layout]
    made = Conversation(memory).first_words()
    for session, count, day in earlier:
        made.session(session, count, day=day)
    if open_session is not None:
        made.session(open_session[0], open_session[1], wrapped=False, day=3)
    first, pages = every_page(world)
    assert [len(page["messages"]) for page in pages] == sizes
    # Every message once, newest first, the first words last.
    assert shown(first, pages) == list(reversed(made.said))
    assert shown(first, pages)[-1] == ("s-0", "agent", FIRST_WORDS)
    assert pages[-1]["before"] is None
    assert all(page["before"] is not None for page in pages[:-1])


def test_a_session_of_one_time_is_paged_by_the_order_it_was_recorded(
        world, memory):
    # The memory orders by time and then by the order recorded: one time
    # for a whole session leaves only the second to tell its messages
    # apart, and the cursor still never skips or repeats.
    made = Conversation(memory).first_words()
    made.session("s-1", 37, same_time=True).session("s-2", 3, wrapped=False)
    first, pages = every_page(world)
    assert shown(first, pages) == list(reversed(made.said))


def test_a_run_of_the_agents_longer_than_a_page_is_read_whole(world, memory):
    # Seventy of the agent's messages with no conversation ID after one of
    # the user's: whole pages that hold none a cursor can name, so the
    # cursor keeps its anchor and passes over more each page.
    said = [("s-1", "user", "Tell me everything about Siena.")]
    memory.record_message(Message("s-1", DAY_ONE, "user", said[0][2],
                                  "s-1/m-0"))
    for index in range(70):
        text = f"Siena, part {index + 1}."
        memory.record_message(Message(
            "s-1", DAY_ONE + timedelta(minutes=index + 1), "agent", text))
        said.append(("s-1", "agent", text))
    memory.begin_consolidation("s-1")
    memory.record_message(Message("s-2", DAY_ONE + timedelta(days=1),
                                  "user", "Thank you.", "s-2/m-0"))
    said.append(("s-2", "user", "Thank you."))
    first, pages = every_page(world)
    assert [len(page["messages"]) for page in pages] == [30, 30, 11]
    assert shown(first, pages) == list(reversed(said))


def test_an_open_session_whose_oldest_no_cursor_can_name_is_read_whole(
        world, memory):
    # The open session begins with messages that carry no conversation ID,
    # which only a memory arranged so holds: the first page passes over
    # them after the oldest it can name.
    made = Conversation(memory).first_words().session("s-1", 40)
    for index in range(3):
        text = f"Unasked, {index + 1}."
        memory.record_message(Message(
            "s-2", DAY_ONE + timedelta(days=1, minutes=index), "agent", text))
        made.said.append(("s-2", "agent", text))
    made.minute = 24 * 60 + 10
    made.session("s-2", 2, wrapped=False)
    first, pages = every_page(world)
    assert len(first["messages"]) == 5
    assert shown(first, pages) == list(reversed(made.said))


def test_messages_recorded_meanwhile_change_no_page_already_begun(
        world, memory):
    made = Conversation(memory).first_words()
    made.session("s-1", 50).session("s-2", 2, wrapped=False, day=1)
    first = read(world)
    # The user goes on talking while reading back: newer messages, in the
    # open session.
    made.session("s-2", 6, wrapped=False, day=1)
    pages = [first["earlier"]]
    while pages[-1]["before"] is not None:
        pages.append(read(world, pages[-1]["before"]))
    assert [as_said(m) for page in pages for m in page["messages"]] == \
        [said for said in reversed(made.said) if said[0] != "s-2"]


def test_an_earlier_message_carries_its_session_and_the_users_its_id(
        world, memory):
    Conversation(memory).first_words().session("s-1", 9).session(
        "s-2", 2, wrapped=False)
    messages = read(world)["earlier"]["messages"]
    assert {frozenset(message) for message in messages} == \
        {frozenset({"session", "sender", "text", "time", "id"})}
    assert messages[0]["time"] == (DAY_ONE + timedelta(minutes=10)) \
        .isoformat(timespec="milliseconds")
    # The user's messages carry their conversation ID, for matching alone;
    # the agent's, the first words among them, carry none.
    assert [(m["sender"], m["id"]) for m in reversed(messages)] == [
        ("agent", None)] + [
        ("user", f"s-1/m-{index}") if index % 4 == 0 else ("agent", None)
        for index in range(9)]


def test_no_earlier_message_is_among_the_open_sessions(world, memory):
    Conversation(memory).first_words().session("s-1", 40).session(
        "s-2", 12, wrapped=False, day=1)
    first, pages = every_page(world)
    opened = {message["text"] for message in first["messages"]}
    earlier = [message for page in pages for message in page["messages"]]
    assert len(opened) == 12 and len(earlier) == 41
    assert not opened & {message["text"] for message in earlier}
    assert {message["session"] for message in earlier} == {"s-0", "s-1"}


def test_after_new_session_the_session_just_wrapped_up_is_earlier(memory):
    def new_session():
        session = memory.open_session()
        if session is not None:
            memory.begin_consolidation(session)
        return session

    world = served(memory, replies=[REPLY, REPLY], new_session=new_session)
    try:
        world.send("Book the train to Florence.", "m-1")
        assert world.request("POST", "/api/new-session", {})[2] == \
            {"wrapped_up": "session-1"}
        data = read(world)
        assert (data["session"], data["messages"]) == (None, [])
        assert [(m["session"], m["sender"]) for m in
                data["earlier"]["messages"]] == \
            [("session-1", "agent"), ("session-1", "user")]
        assert data["earlier"]["sessions"] == {"session-1": {
            "consolidation": "pending", "wrapped_up_at": None,
            "wrapped_up_by": None}}
        world.send("And a hotel near the Duomo.", "m-2")
        data = read(world)
        assert data["session"] == "session-2"
        assert [message["id"] for message in data["messages"]] == \
            [None, "m-2"]
        assert {m["session"] for m in data["earlier"]["messages"]} == \
            {"session-1"}
    finally:
        world.server.stop()


# Where each session on a page stands, as the memory says.


def test_each_session_on_a_page_has_its_own_state(world, memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    made = Conversation(memory).first_words().session("s-1", 3)
    made.session("s-2", 3).session("s-3", 3).session("s-4", 2, wrapped=False)
    # s-0 done, s-1 failed, s-2 running, s-3 waiting.
    assert memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    fails_for_good(memory, memory.next_task())
    memory.next_task()
    sessions = read(world)["earlier"]["sessions"]
    assert sessions == {
        "s-3": {"consolidation": "pending", "wrapped_up_at": None,
                "wrapped_up_by": None},
        "s-2": {"consolidation": "pending", "wrapped_up_at": None,
                "wrapped_up_by": None},
        "s-1": {"consolidation": "failed",
                "wrapped_up_at": "2026-12-10T21:40:03+08:00",
                "wrapped_up_by": None},
        "s-0": {"consolidation": "done", "wrapped_up_at": None,
                "wrapped_up_by": None}}
    [listed] = world.request("GET", "/api/unsaved-sessions")[2]["sessions"]
    assert listed == {"id": "s-1",
                      "wrapped_up_at": "2026-12-10T21:40:03+08:00"}


def test_done_is_said_only_once_every_task_is_done(world, memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    Conversation(memory).session("s-1", 2).session("s-2", 1, wrapped=False)
    states = []
    task = memory.next_task()
    states.append(read(world)["earlier"]["sessions"]["s-1"])
    memory.fail_task(task.id, FAILED)
    states.append(read(world)["earlier"]["sessions"]["s-1"])
    assert memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    states.append(read(world)["earlier"]["sessions"]["s-1"])
    assert [state["consolidation"] for state in states] == \
        ["pending", "pending", "done"]


def test_a_session_on_a_page_not_wrapped_up_is_said_so(world, memory):
    # Only a memory arranged so, or a message that started a session since
    # the open session was asked for, has one.
    Conversation(memory).session("s-1", 2, wrapped=False).session(
        "s-2", 2, wrapped=False, day=1)
    data = read(world)
    assert data["session"] == "s-2"
    assert data["earlier"]["sessions"] == {
        "s-1": {"consolidation": None, "wrapped_up_at": None,
                "wrapped_up_by": None}}


def test_with_no_list_of_unsaved_sessions_a_failed_one_has_no_time(memory):
    memory.set_parties(Parties("Rowan", "Ines"))
    Conversation(memory).session("s-1", 2)
    fails_for_good(memory, memory.next_task())
    world = World(memory=memory,
                  consolidation_state=memory.consolidation_state)
    world.server.read_messages = memory.read_messages
    try:
        assert read(world)["earlier"]["sessions"]["s-1"] == \
            {"consolidation": "failed", "wrapped_up_at": None,
             "wrapped_up_by": None}
    finally:
        world.server.stop()


def test_a_memory_that_cannot_say_a_state_refuses_the_read(world, memory):
    Conversation(memory).session("s-1", 2)

    def unavailable(session):
        raise MemoryUnavailable("the memory's database failed",
                                reason="database_failed")

    world.server.consolidation_state = unavailable
    status, _, data = world.request("GET", "/api/messages")
    assert (status, data["error"]) == (503, "memory_unavailable")


# The cursor.


@pytest.mark.parametrize("path", [
    "/api/messages?before=",
    "/api/messages?before=first_words",
    "/api/messages?before=x%3Afirst_words",
    "/api/messages?before=-1%3Afirst_words",
    "/api/messages?before=%EF%BC%91%3Afirst_words",
    "/api/messages?before=0%3A",
    "/api/messages?before=0%3Anobody-said-this",
    "/api/messages?before=0%3Aa%00b",
    "/api/messages?before=970%3Afirst_words",
    "/api/messages?before=0%3Afirst_words&before=0%3Afirst_words",
], ids=["empty", "no count", "a count that is no number", "a negative count",
        "a count in other digits", "no anchor", "an anchor no message holds",
        "a NUL", "more to pass over than one read holds", "two cursors"])
def test_a_cursor_the_server_did_not_give_is_refused(world, memory, path):
    Conversation(memory).first_words().session("s-1", 40).session(
        "s-2", 2, wrapped=False)
    status, _, data = world.request("GET", path)
    assert (status, data) == (400, {"error": "bad_request",
                                    "message": TOLD_CURSOR})


def test_a_cursor_reads_the_same_page_every_time_it_is_asked(world, memory):
    Conversation(memory).first_words().session("s-1", 70).session(
        "s-2", 2, wrapped=False)
    cursor = read(world)["earlier"]["before"]
    assert read(world, cursor) == read(world, cursor)
    assert len(read(world, cursor)["messages"]) == EARLIER_PAGE


def test_with_no_message_to_name_the_read_gives_no_page_and_no_false_end(
        world, memory):
    # Forty messages with no conversation ID, which no conversation of
    # version 1 holds: no cursor could name the page before, so no page is
    # given, rather than one that says none is older.
    for index in range(40):
        memory.record_message(Message("s-1", DAY_ONE + timedelta(
            minutes=index), "agent", f"Unasked, {index}."))
    memory.begin_consolidation("s-1")
    assert read(world)["earlier"] is None


# What is read.


class Counted:
    """The memory, with each call of the operations named counted."""

    def __init__(self, memory, names):
        self.calls = {name: 0 for name in names}
        for name in names:
            operation = getattr(memory, name)

            def counted(*arguments, operation=operation, name=name,
                        **keywords):
                self.calls[name] += 1
                return operation(*arguments, **keywords)
            setattr(self, name, counted)


def test_what_one_read_asks_of_the_memory(memory):
    names = ["read_messages", "open_session", "consolidation_state",
             "failed_consolidations"]
    counted = Counted(memory, names)
    world = World(memory=memory)
    world.server.open_session = counted.open_session
    world.server.read_messages = counted.read_messages
    world.server.consolidation_state = counted.consolidation_state
    world.server.failed_consolidations = counted.failed_consolidations
    try:
        memory.set_parties(Parties("Rowan", "Ines"))
        Conversation(memory).first_words().session("s-1", 5).session(
            "s-2", 3, wrapped=False)
        read(world)
        # The open session's read, and the page's; one state for each
        # session on the page.
        assert counted.calls == {"read_messages": 2, "open_session": 1,
                                 "consolidation_state": 2,
                                 "failed_consolidations": 0}
        fails_for_good(memory, memory.next_task())
        read(world)
        assert counted.calls == {"read_messages": 4, "open_session": 2,
                                 "consolidation_state": 4,
                                 "failed_consolidations": 1}
        memory.begin_consolidation("s-2")
        read(world)
        # No session open: the page's read, and First words' read of
        # whether the memory holds a message.
        assert counted.calls["read_messages"] == 6
    finally:
        world.server.stop()


# Against Mind Palace, over a real memory.


@pytest.fixture
def palace(tmp_path):
    made = real(tmp_path / "memory")
    world = served(made)
    yield world
    world.server.stop()
    made.close()


@pytest.mark.parametrize("same_time", [False, True],
                         ids=["a minute apart", "one time a session"])
def test_with_mind_palace_the_whole_conversation_is_read_back(palace,
                                                              same_time):
    memory = palace.memory
    made = Conversation(memory).first_words()
    made.session("s-1", 33, same_time=same_time)
    made.session("s-2", 27, day=1, same_time=same_time)
    made.session("s-3", 5, wrapped=False, day=2, same_time=same_time)
    first, pages = every_page(palace)
    assert [len(page["messages"]) for page in pages] == [30, 30, 1]
    assert shown(first, pages) == list(reversed(made.said))


@pytest.mark.parametrize("state", ["pending", "running", "done", "failed"])
def test_with_mind_palace_each_state_is_its_own(palace, state):
    memory = palace.memory
    memory.set_parties(Parties("Rowan", "Ines"))
    Conversation(memory).session("s-1", 2)
    if state == "running":
        memory.next_task()
    elif state == "done":
        assert memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    elif state == "failed":
        fails_for_good(memory, memory.next_task())
    earlier = read(palace)["earlier"]
    assert [as_said(m) for m in earlier["messages"]] == [
        ("s-1", "agent", "s-1, message 2"), ("s-1", "user", "s-1, message 1")]
    unsaved = palace.request("GET", "/api/unsaved-sessions")[2]["sessions"]
    assert earlier["sessions"] == {"s-1": {
        "consolidation": {"running": "pending"}.get(state, state),
        "wrapped_up_at": unsaved[0]["wrapped_up_at"]
        if state == "failed" else None, "wrapped_up_by": None}}


def test_with_mind_palace_a_cursor_no_message_holds_is_refused(palace):
    Conversation(palace.memory).session("s-1", 2)
    status, _, data = palace.request(
        "GET", "/api/messages?before=0%3Anobody-said-this")
    assert (status, data["message"]) == (400, TOLD_CURSOR)
