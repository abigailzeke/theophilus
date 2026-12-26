"""The context bar after the page is loaded again: GET /api/messages gives
the two numbers of the open session's last reply, held in the process,
null before any reply, after "New session" and once the open session is
another, and never one number of one reply with the other of another, or
with the ID of another's message; and, for the server itself, the time of
the reply that gave them, where it was recorded. The server here is given no
log, so a new one holds none; what a restart reads back from the log is
test_api_server_context_kept.py's."""

import sys
import threading

from fakes import FakeMemory
from test_api_server import World
from theophilus.adapters.inbound.api_server import _LastContext
from theophilus.conversation import Newest
from theophilus.ports.memory import Message
from theophilus.ports.provider import Reply, Unavailable

FIRST = Reply("The 08:12 from Pisa is booked.", 21588, 1000000)
SECOND = Reply("The hotel is booked too.", 23110, 1000000)


def bar(world):
    data = world.request("GET", "/api/messages")[2]
    return data["context_tokens"], data["context_window"]


def stopped_after(world, test):
    try:
        test()
    finally:
        world.server.stop()


def test_the_last_replys_numbers_are_given_with_the_messages():
    world = World([FIRST, SECOND])

    def test():
        assert bar(world) == (None, None)
        world.send("Book the train to Florence.", "m-1")
        assert bar(world) == (21588, 1000000)
        world.send("And the hotel.", "m-2")
        assert bar(world) == (23110, 1000000)
    stopped_after(world, test)


def test_a_turn_with_no_reply_leaves_the_last_replys_numbers():
    world = World([FIRST, Unavailable("Claude Code could not be started")])

    def test():
        world.send("Book the train to Florence.", "m-1")
        status, events = world.send("And the hotel.", "m-2")
        assert events[-1][0] == "error"
        assert bar(world) == (21588, 1000000)
    stopped_after(world, test)


def test_numbers_the_provider_did_not_report_are_null():
    world = World([Reply("Booked.")])

    def test():
        world.send("Book the train to Florence.", "m-1")
        assert bar(world) == (None, None)
    stopped_after(world, test)


def test_an_empty_reply_still_gives_its_numbers():
    world = World([Reply("", 512, 200000)])

    def test():
        world.send("Say nothing.", "m-1")
        assert bar(world) == (512, 200000)
    stopped_after(world, test)


def test_a_reply_that_was_not_recorded_has_no_time_whatever_comes_after():
    world = World([Reply(" ", 512, 200000), SECOND])

    def read():
        return world.server.read_open_session(Newest(world.server))

    def test():
        world.send("Say nothing.", "m-1")
        assert (read().context, read().replied_at) == ((512, 200000), None)
        # As the next message is recorded, and has no reply yet.
        world.memory.record_message(Message(
            "session-1", world.memory.messages[-1].time, "user", "And now?",
            "m-2"))
        assert (read().context, read().replied_at) == ((512, 200000), None)
        world.send("And now?", "m-2")
        assert (read().context, read().replied_at) == (
            (23110, 1000000), world.memory.messages[-1].time)
        assert world.memory.messages[-1].text == SECOND.text
    stopped_after(world, test)


def test_new_session_clears_them_even_when_it_closed_nothing():
    world = World([FIRST], new_session=lambda: None)

    def test():
        world.send("Book the train to Florence.", "m-1")
        assert bar(world) == (21588, 1000000)
        status, _, data = world.request("POST", "/api/new-session", {})
        assert (status, data) == (200, {"wrapped_up": None})
        # The session is still the open one, and its numbers are gone.
        assert world.request("GET", "/api/messages")[2]["session"] == \
            "session-1"
        assert bar(world) == (None, None)
    stopped_after(world, test)


def test_once_the_open_session_is_another_they_are_null():
    memory = FakeMemory()
    world = World([FIRST], memory=memory)

    def test():
        world.send("Book the train to Florence.", "m-1")
        # Wrapped up by another, as the Scheduler does at the hour a day
        # starts.
        memory.begin_consolidation("session-1")
        assert bar(world) == (None, None)
        memory.record_message(Message(
            "session-2", memory.messages[-1].time, "user", "Hello again.",
            "m-2"))
        assert world.request("GET", "/api/messages")[2]["session"] == \
            "session-2"
        assert bar(world) == (None, None)
    stopped_after(world, test)


def test_a_new_server_holds_none():
    memory = FakeMemory()
    first = World([FIRST], memory=memory)
    first.send("Book the train to Florence.", "m-1")
    first.server.stop()
    again = World(memory=memory)

    def test():
        assert again.request("GET", "/api/messages")[2]["session"] == \
            "session-1"
        assert bar(again) == (None, None)
    stopped_after(again, test)


def test_a_reader_never_has_one_number_of_one_reply_and_one_of_another():
    held = _LastContext()
    held.hold("m-0", 0, 0)
    done = threading.Event()
    mixed = []

    def write():
        for number in range(1, 200_000):
            held.hold(f"m-{number % 2}", number, number)
        done.set()

    def read():
        while not done.is_set():
            message, tokens, window = held.of({"m-0", "m-1"})
            if tokens != window or message != f"m-{tokens % 2}":
                mixed.append((message, tokens, window))

    # The threads change as often as Python lets them, so that the reader
    # runs between any two steps of the writer.
    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        threads = [threading.Thread(target=write),
                   threading.Thread(target=read)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
    finally:
        sys.setswitchinterval(interval)
    assert mixed == []
    assert held.of({"m-1"}) == ("m-1", 199_999, 199_999)
    assert held.of({"m-2", None}) == (None, None, None)
