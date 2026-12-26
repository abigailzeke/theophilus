"""POST /api/messages/<id>/stop, over real HTTP: each status it answers,
asked once and twice, while the message is answered, as it ends and after,
and while it waits for the agent's first words; that a press for one message
leaves the next one alone; and what the stream then ends with. The provider
is a stand-in that a message's Stop ends, as it does the adapter's."""

import json
import socket
import threading
import time
from urllib.parse import quote

import pytest

from first_words_support import waits_begun
from log_support import eventually
from test_api_server import REPLY, World, recorded_at
from test_api_server_first_words import ANSWER, Gate
from test_api_server_first_words import World as FirstWordsWorld
from theophilus.adapters.inbound.api_server import ROUTES, STOP, TOLD
from theophilus.ports.provider import USER_STOPPED, Ending, Reply

LONG = "m" * 201


def path(ident):
    return f"/api/messages/{quote(ident, safe='')}/stop"


class Answering:
    """A provider whose reply is on its way until go is set, or until its
    message is stopped, once over is set too: a run takes a while to end.
    whole has it give a whole reply all the same, and said is what it had said
    by then of one that is not."""

    def __init__(self):
        self.submissions = []
        self.begun, self.go = threading.Event(), threading.Event()
        self.over = threading.Event()
        self.over.set()
        self.whole = False
        self.said = ""

    def submit(self, submission, on_text=None):
        self.submissions.append(submission)
        self.begun.set()
        while not self.go.is_set():
            if submission.stop.wait(0.01) is not None:
                assert self.over.wait(10)
                if self.whole:
                    break
                return Reply(self.said, ended=Ending(submission.stop.cause))
        return REPLY


@pytest.fixture
def world():
    made = World(Answering())
    yield made
    made.provider.go.set()
    made.server.stop()


def sending(world, ident="m-1"):
    """Send a message on a thread of its own, once it is being answered.
    Returns what joins it and gives its status and events."""
    world.provider.begun.clear()
    sent = []
    thread = threading.Thread(target=lambda: sent.append(
        world.send("Plan the day.", ident)))
    thread.start()
    assert world.provider.begun.wait(10)

    def joined():
        thread.join(10)
        return sent[0]
    return joined


def stop(world, ident="m-1"):
    return world.request("POST", path(ident), {})[::2]


def test_the_route_takes_a_press_alone():
    assert STOP == "/api/messages/<id>/stop"
    assert ROUTES[STOP] == ("POST",)


def test_a_message_that_is_being_answered_is_stopped_and_says_so_each_time(
        world):
    world.provider.over.clear()
    joined = sending(world)
    stopping = (202, {"id": "m-1", "stopping": True})
    assert [stop(world) for _ in range(3)] == [stopping] * 3
    # Its turn is held until its run has ended.
    assert world.send("And then?", "m-2")[0] == 409
    assert world.request("GET", "/api/messages")[2]["answering"] == "m-1"
    world.provider.over.set()
    assert joined() == (200, [recorded_at("user", 0), ("reply", {
        "text": "", "context_tokens": None, "context_window": None,
        "ended": "stopped"})])
    assert stop(world) == (200, {"id": "m-1", "stopping": False})
    [submitted] = world.provider.submissions
    assert submitted.stop.cause == USER_STOPPED


def test_what_it_had_said_by_then_is_its_reply(world):
    world.provider.said = "The 08:12 "
    joined = sending(world)
    assert stop(world)[0] == 202
    assert joined()[1][1:] == [recorded_at("agent", 1), ("reply", {
        "text": "The 08:12 ", "context_tokens": None, "context_window": None,
        "ended": "stopped"})]


def test_it_is_no_longer_being_answered_once_its_end_is_announced(world):
    asked = []

    def announced(kind, announce=world.server.announce):
        if kind == "reply_ended":
            asked.append(stop(world))
        announce(kind)

    world.server.announce = announced
    joined = sending(world)
    world.provider.go.set()
    assert joined()[1][-1][0] == "reply"
    assert asked == [(200, {"id": "m-1", "stopping": False})]


def test_one_that_ends_as_it_is_asked_may_be_whole(world):
    world.provider.whole = True
    joined = sending(world)
    assert stop(world)[0] == 202
    assert joined()[1][-1][0] == "reply"


def test_a_press_for_one_message_leaves_the_next_one_alone(world):
    joined = sending(world)
    assert stop(world)[0] == 202
    joined()
    joined = sending(world, "m-2")
    assert stop(world) == (200, {"id": "m-1", "stopping": False})
    world.provider.go.set()
    assert joined()[1][-1][0] == "reply"
    assert world.provider.submissions[1].stop.cause is None


def test_a_message_sent_again_while_it_is_answered_is_stopped_all_the_same(
        world):
    joined = sending(world)
    assert world.send("Plan the day.", "m-1")[0] == 409
    assert stop(world)[0] == 202
    assert joined()[1][-1][1]["ended"] == "stopped"


@pytest.mark.parametrize("ident", [
    "m-9", "first_words", "m" * 200, "a/b?c=d&e %41", "caffè ☕", " "])
def test_a_message_that_is_not_being_answered_has_nothing_to_stop(world,
                                                                  ident):
    joined = sending(world)
    assert stop(world, ident) == (200, {"id": ident, "stopping": False})
    world.provider.go.set()
    assert joined()[1][-1][0] == "reply"


def test_an_id_is_read_as_it_was_sent(world):
    ident = "a/b?c=d&e %41 ☕ \ue000"
    joined = sending(world, ident)
    assert stop(world, ident) == (202, {"id": ident, "stopping": True})
    assert joined()[1][-1][1]["ended"] == "stopped"


@pytest.mark.parametrize("ident", ["", LONG, "%00", "m%00", "%ff",
                                   "%ed%a0%80"])
def test_an_id_that_no_message_can_have_is_refused(world, ident):
    status, _, data = world.request("POST", f"/api/messages/{ident}/stop",
                                    {})
    assert (status, data["error"]) == (400, "bad_request")


@pytest.mark.parametrize("body", [[], None, {"id": "m-1"}, "stop"])
def test_a_body_that_is_not_empty_is_refused_and_stops_nothing(world, body):
    joined = sending(world)
    status, _, data = world.request("POST", path("m-1"),
                                    raw=json.dumps(body).encode())
    assert (status, data["error"]) == (400, "bad_request")
    world.provider.go.set()
    assert joined()[1][-1][0] == "reply"


@pytest.mark.parametrize("given, status, kind", [
    ({"headers": {"Origin": "http://evil.example"}}, 403, "origin_refused"),
    ({"method": "GET", "raw": None}, 405, "method_not_allowed"),
    ({"raw": None, "headers": {"Transfer-Encoding": "chunked"}}, 411,
     "length_required"),
    ({"headers": {"Content-Length": str(2 ** 21)}}, 413, "too_large"),
    ({"headers": {"Content-Type": "text/plain"}}, 415,
     "unsupported_media_type"),
    ({"headers": {"Host": "evil.example"}}, 421, "host_refused")],
    ids=lambda given: given if isinstance(given, str) else "")
def test_it_is_checked_as_every_write_is(world, given, status, kind):
    asked = {"method": "POST", "raw": b"{}", **given}
    got, headers, data = world.request(
        asked["method"], path("m-1"), raw=asked["raw"],
        headers={"Content-Type": "application/json",
                 **asked.get("headers", {})})
    assert (got, data["error"]) == (status, kind)
    if status == 405:
        assert headers["Allow"] == "POST"


def test_a_body_that_does_not_come_in_time_is_refused():
    world = World(Answering(), socket_timeout=0.2)
    try:
        with socket.create_connection(world.server.address, 5) as caller:
            caller.sendall(f"POST {path('m-1')} HTTP/1.1\r\n"
                           f"Host: 127.0.0.1:{world.server.address[1]}\r\n"
                           f"Content-Type: application/json\r\n"
                           f"Content-Length: 2\r\n\r\n".encode())
            assert b" 408 " in caller.recv(4096).split(b"\r\n")[0]
    finally:
        world.server.stop()


# While it waits for the first words.

SECOND = {"id": "m-2", "text": "And good night."}


def STOPPED(cause):
    """All that the stream says of a message that cause ended before it had
    its turn."""
    return (200, [("reply", {"text": "", "context_tokens": None,
                             "context_window": None, "ended": cause})])


@pytest.fixture
def writing():
    """An API server that writes the first words, once m-1 waits for them;
    with their gate, and what joins the request that sent m-1."""
    gate = Gate()
    world = FirstWordsWorld(gate, ANSWER)
    try:
        assert world.messages()["first_words"] is True
        assert gate.waiting.wait(10)
        begun = waits_begun(world.server)
        sent = world.later("POST", "/api/messages",
                           {"id": "m-1", "text": "Good evening."})
        assert begun.acquire(timeout=10)
        yield world, gate, sent
    finally:
        gate.open()
        world.server.stop()


def said_by(world):
    """Whose each message is that the memory holds, as it recorded them."""
    return [message.conversation_id or message.sender
            for message in world.memory.messages]


def test_a_message_that_waits_for_the_first_words_is_stopped_at_once(writing):
    world, gate, sent = writing
    assert world.request("POST", path("m-1"), {}) == (
        202, {"id": "m-1", "stopping": True})
    # Its stream ends though the words are still being written.
    assert sent() == STOPPED("stopped")
    read = world.messages()
    assert (read["first_words"], read["answering"], read["messages"]) == (
        True, None, [])
    # It has its end; and the first words are nobody's to stop.
    for ident in ("m-1", "first_words"):
        assert world.request("POST", path(ident), {}) == \
            (200, {"id": ident, "stopping": False})
    gate.open()
    assert world.ended()
    # They end as they would have, and the message then goes down to the
    # provider with its Stop set, which starts nothing by it.
    first, message = world.provider.submissions
    assert (first.stop.cause, message.stop.cause) == (None, USER_STOPPED)
    assert said_by(world)[:2] == ["first_words", "m-1"]


def test_the_message_sent_after_a_stopped_one_is_answered_after_it(writing):
    """It waits for the first words too, and has the turn once what was
    stopped is recorded: never refused as busy, and never ahead of it."""
    world, gate, sent = writing
    assert world.request("POST", path("m-1"), {})[0] == 202
    assert sent() == STOPPED("stopped")
    begun = waits_begun(world.server)
    world.provider.steps.append(ANSWER)
    second = world.later("POST", "/api/messages", SECOND)
    assert begun.acquire(timeout=10)
    gate.open()
    assert second()[1][-1][0] == "reply"
    recorded = said_by(world)
    assert recorded[:2] == ["first_words", "m-1"]
    assert recorded.index("m-2") > recorded.index("m-1")


def test_a_stopped_message_that_is_not_recorded_lets_the_turn_go(writing):
    world, gate, sent = writing
    chat = world.server.chat

    def broken(*given, **more):
        world.server.chat = chat
        raise RuntimeError("the record of it fails")
    world.server.chat = broken
    assert world.request("POST", path("m-1"), {})[0] == 202
    assert sent() == STOPPED("stopped")
    gate.open()
    assert world.ended()
    assert world.request("POST", "/api/messages", SECOND)[1][-1][0] == \
        "reply"


def test_a_message_that_waited_and_got_no_turn_is_not_taken(writing):
    world, gate, sent = writing
    world.server.turn = Taken(world.server.turn)
    gate.open()
    assert sent() == (200, [("error", {"error": "busy",
                                       "message": TOLD["busy"]})])
    assert len(world.provider.submissions) == 1


@pytest.mark.parametrize("cause", ["stopped", "server_stopped"])
def test_one_that_is_stopped_as_another_takes_its_turn_is_ended_at_once_too(
        writing, cause):
    """And is recorded by that other, as it lets the turn go."""
    world, gate, sent = writing
    turn = world.server.turn = Taken(world.server.turn, lambda:
                                     world.server.stops.set(cause))
    gate.open()
    assert sent() == STOPPED(cause)
    assert len(turn.left) == 1 and len(world.provider.submissions) == 1


def test_one_whose_turn_is_free_again_by_then_is_recorded_and_ended_once(
        writing):
    """Whoever took its turn has let it go, so that it is recorded before its
    request is over, and its stream says nothing after its end."""
    world, gate, sent = writing
    turn = world.server.turn
    world.server.turn = Taken(turn, lambda: world.server.stops.set("stopped"))
    world.server.turn.leave = turn.leave
    gate.open()
    assert sent() == STOPPED("stopped")
    assert said_by(world)[:2] == ["first_words", "m-1"]


class Taken:
    """The turn, which somebody else takes as soon as it is let go of, and
    taken is called then. left holds what is left for them to do."""

    def __init__(self, turn, taken=lambda: None):
        self.release = turn.release
        self.taken = taken
        self.left = []
        self.leave = self.left.append

    def acquire(self, blocking=True, timeout=-1):
        self.taken()
        return False


def presses(world, ident):
    """The presses that a message's own log shows, by their status."""
    entries = world.request("GET", "/api/log/messages/" + quote(
        ident, safe=""))[2]["entries"]
    return [entry["fields"]["status"] for entry in entries
            if entry["fields"].get("route") == STOP]


def test_a_messages_log_shows_each_press_that_stopped_it(world):
    ident = "a/b ☕ \ue000"
    world.provider.over.clear()
    joined = sending(world, ident)
    assert [stop(world, ident)[0] for _ in range(2)] == [202, 202]
    world.provider.over.set()
    joined()
    assert eventually(lambda: presses(world, ident) == [202, 202])


def test_an_id_that_no_message_being_answered_has_is_kept_nowhere(world):
    """The words of a route's ID are whatever the request said."""
    joined = sending(world)
    assert stop(world, "buy flowers")[0] == 200
    assert world.request("POST", path("m-1"), {"id": "m-1"})[0] == 400
    world.provider.go.set()
    joined()
    # A press that came too late stopped nothing.
    assert stop(world)[0] == 200
    log = world.server.log
    asked = eventually(lambda: [found for found in [[
        entry for entry in log.entries if entry.fields.get("route") == STOP]]
        if len(found) == 3])[0]
    assert [(entry.fields["status"], entry.message_id) for entry in asked] \
        == [(200, None), (400, None), (200, None)]
    assert "flowers" not in repr(log.entries)


def test_the_turn_is_taken_for_good_once_every_message_has_its_end(world):
    """What one that was stopped left to be recorded is then done in it."""
    held, taken = world.server.stops.hold("m-1"), []
    waiting = threading.Thread(target=lambda: taken.append(
        world.server.wait_for_turn(20)))
    waiting.start()
    waiting.join(0.2)
    assert waiting.is_alive() and world.server.turn.acquire(blocking=False)
    world.server.turn.release()
    world.server.stops.let_go(held)
    waiting.join(10)
    assert taken == [True] and not world.server.turn.acquire(blocking=False)


def test_a_message_that_has_no_end_is_waited_for_no_longer_than_asked(world):
    world.server.stops.hold("m-1")
    began = time.monotonic()
    assert world.server.wait_for_turn(0.2)
    assert 0.2 <= time.monotonic() - began < 5


def test_the_servers_own_stop_reaches_whatever_is_being_answered(world):
    joined = sending(world)
    world.server.end_replies("server_stopped")
    assert joined()[1][-1][1]["ended"] == "server_stopped"
