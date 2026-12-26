"""The context's numbers read alone, as the dashboard's panel reads them,
beside those that GET /api/messages gives with the whole open session: the
same numbers and the same time of the reply, whichever message they are held
with, in each state that a conversation can be in, from its record and from
the memory before that is filled."""

import pytest

from api_server_support import parts
from conversation_support import AT, Kept, converse, recorded
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.ports.conversation import SessionUpdate

NUMBERS = (18000, 200000)
NONE = ((None, None), None)


@pytest.fixture
def kept(tmp_path):
    made = Kept(tmp_path / "theo")
    yield made
    made.close()


def read_alone(shown, *ids):
    """What is read alone of the conversation that is shown, for each of ids
    that the numbers may be held with, or each of its newest messages; each
    found to be what is given with the messages."""
    server = ApiServer(
        chat=None, naming=None, names=lambda: None,
        default_agent_name="Theo", open_session=shown.open_session,
        read_messages=shown.read_messages,
        exchange=shown.exchange, port=0, **parts())
    given = {}
    try:
        for id in ids or [message.conversation_id for message in
                          shown.read_messages(1000)
                          if message.conversation_id is not None]:
            server.last_context.hold(id, *NUMBERS)
            given[id] = server.read_context()
            assert given[id] == server.read_open_session()[2:], id
    finally:
        server._server.server_close()
    return given


def test_the_record_gives_them_as_the_memory_does_before_it_is_filled(kept):
    converse(kept.palace)
    from_the_memory = read_alone(kept.shown)
    kept.memory.bring_level()
    given = read_alone(kept.shown)
    assert given == from_the_memory
    # The open session's, each with its reply's time, and no other's.
    there = {id for id, (numbers, at) in given.items()
             if numbers == NUMBERS and at is not None}
    assert there == {id for id in given if id.startswith("s-open-")}
    assert len(there) == 20
    assert {given[id] for id in given.keys() - there} == {NONE}
    assert read_alone(kept.shown, "nobody-has-it") == {"nobody-has-it": NONE}


def test_they_are_not_given_from_before_another_sessions_messages(kept):
    """Which lie between the open session's where an older memory was put
    back."""
    kept.record.fill((), (), ())
    for number, session in enumerate(("s-1", "s-1", "s-2", "s-1", "s-1")):
        kept.record.add_messages((recorded(session, number, "Hello.",
                                           id=f"m-{number}"),))
    there = (NUMBERS, None)
    assert read_alone(kept.shown) == {
        "m-4": there, "m-3": there, "m-2": NONE, "m-1": NONE, "m-0": NONE}
    kept.record.save_update("s-1", SessionUpdate("pending", AT, "user"))
    assert set(read_alone(kept.shown).values()) == {NONE}


def test_they_are_given_as_far_back_as_the_messages_are_read(kept):
    """A thousand of them, the last of which has them still."""
    converse(kept.palace, more=998)
    kept.memory.bring_level()
    read = [message.conversation_id for message in
            kept.record.read_messages(1000)]
    assert (read[-1], "s-open-218" in read) == ("s-open-219", False)
    given = read_alone(kept.shown, "s-open-219", "s-open-218")
    assert given["s-open-219"][0] == NUMBERS
    assert given["s-open-218"] == NONE
