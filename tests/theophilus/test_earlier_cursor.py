"""The cursor of a page of earlier messages: it is not signed. A cursor
that is malformed, or names no message, is refused; any other gives a page
of this conversation's messages, and of nothing else, two made by hand
among them (docs/theophilus.md, 5.3)."""

from urllib.parse import quote

import pytest

from fakes import FakeMemory
from test_api_server_earlier import Conversation, read, served
from theophilus.adapters.inbound.api_server import TOLD_CURSOR
from theophilus.conversation import CURSOR_SKIP


@pytest.fixture
def conversation():
    """A conversation of three sessions, the last open, and the server
    over it."""
    memory = FakeMemory()
    made = Conversation(memory).first_words().session("s-1", 40).session(
        "s-2", 25, day=1).session("s-3", 6, wrapped=False, day=2)
    world = served(memory)
    yield world, memory, made
    world.server.stop()


def asked(world, cursor):
    return world.request("GET", f"/api/messages?before={quote(cursor, safe='')}")


def of_this_conversation(page, made):
    """Whether every message of a page, and every session it states, is one
    the memory holds."""
    held = set(made.said)
    return all((message["session"], message["sender"], message["text"]) in held
               for message in page["messages"]) and \
        set(page["sessions"]) == {message["session"]
                                  for message in page["messages"]}


@pytest.mark.parametrize("cursor", [
    "", "s-2/m-0", "x:s-2/m-0", "-1:s-2/m-0", "１:s-2/m-0", "0:",
    f"{CURSOR_SKIP + 1}:s-2/m-0", "12345:s-2/m-0", "0:" + "m" * 201,
    "0:a\x00b",
], ids=["empty", "no count", "a count that is no number", "a negative count",
        "a count in other digits", "no conversation ID",
        "a count past what one read holds", "a count of five digits",
        "a conversation ID too long", "a NUL"])
def test_a_malformed_cursor_is_refused(conversation, cursor):
    world, _, _ = conversation
    status, _, data = asked(world, cursor)
    assert (status, data) == (400, {"error": "bad_request",
                                    "message": TOLD_CURSOR})


def test_a_cursor_that_names_no_message_is_refused(conversation):
    world, _, _ = conversation
    status, _, data = asked(world, "0:nobody-said-this")
    assert (status, data["message"]) == (400, TOLD_CURSOR)


def test_two_cursors_at_once_are_refused(conversation):
    world, _, _ = conversation
    status, _, data = world.request(
        "GET", "/api/messages?before=0%3As-2%2Fm-0&before=0%3As-2%2Fm-0")
    assert (status, data["message"]) == (400, TOLD_CURSOR)


def test_a_cursor_one_past_the_servers_own_passes_over_a_message_of_this_conversation(
        conversation):
    # One more passed over than the server's own cursor says, as "1:<anchor>"
    # where it gave "0:<anchor>": a page of this conversation that passes
    # over one message more.
    world, _, made = conversation
    given = read(world)["earlier"]["before"]
    count, _, anchor = given.partition(":")
    status, _, page = asked(world, f"{int(count) + 1}:{anchor}")
    assert status == 200
    assert of_this_conversation(page, made)
    assert page["messages"][:29] == read(world, given)["messages"][1:]


def test_a_cursor_at_a_message_of_the_open_session_begins_among_its_messages(
        conversation):
    # "0:<the ID of one of the open session's messages>": the open
    # session's own older messages, and nothing but this conversation's.
    world, _, made = conversation
    status, _, page = asked(world, "0:s-3/m-4")
    assert status == 200
    assert of_this_conversation(page, made)
    assert [message["session"] for message in page["messages"][:4]] == \
        ["s-3"] * 4


@pytest.mark.parametrize("cursor", ["0:first_words", "3:s-1/m-20",
                                    f"{CURSOR_SKIP}:s-2/m-0", "7:s-3/m-0"])
def test_any_other_cursor_gives_a_page_of_this_conversation_alone(
        conversation, cursor):
    world, _, made = conversation
    status, _, page = asked(world, cursor)
    assert status == 200
    assert of_this_conversation(page, made)
    assert set(page) == {"messages", "sessions", "before"}
