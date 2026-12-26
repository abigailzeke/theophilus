"""The changes that the host is told of, over the endpoint: each that is kept,
at its own panel's address, for as long as the host listens, and how a stream
of them ends."""

import asyncio
import threading
from contextlib import contextmanager, suppress
from functools import partial

import pytest
from mcp.server.subscriptions import InMemorySubscriptionBus
from mcp.shared.exceptions import MCPError

from hudson.core.collecting import Collections
from hudson.core.collection import Collection
from hudson.core.once import Once
from hudson.inbound import changes as inbound_changes
from support import (
    Agent,
    Host,
    Listening,
    as_sent,
    made_up,
    message,
    until,
)
from test_arriving import SHORT, connected, ended

READ_ALL = "read_collection"
SAVE = "save_to_collection"
REMOVE = "remove_from_collection"
DAY = "2026-12-26"


def address(made):
    return f"hudson://panels/{made.id}"


@pytest.fixture
def two():
    """Two made-up collections, each shown."""
    return made_up(shown=True), made_up(shown=True)


@pytest.fixture
def tool(store, defined, two, changes):
    return over(store, defined, two, changes)


def over(store, defined, each_made, changes, part=lambda part: part):
    """The collections, each of which tells of its changes by its panel."""
    return Collections(Collection(defined(made), Once(
        part(store.part(made.id)), partial(changes.tell, made.id)))
        for made in each_made)


def new(made, name="x"):
    """What a save of a new item on the day is asked with."""
    return {"collection": made.id, "status": made.shown[0],
            "fields": {made.name: name, made.start: DAY,
                       made.prose: "one two"}}


def total(blocks):
    return blocks[0]["total"] if blocks else 0


def test_each_operation_that_changes_a_collection_is_heard(serve, tool, two):
    """At its panel's own address, with no day, and once it can be read."""
    port, (made, _) = serve(tool).port, two
    agent, of = Agent(port), {"collection": made.id}
    with Listening(Host(port), made.id, day=DAY) as host:
        for count, (operation, asked, there) in enumerate([
                (SAVE, new(made), 1), (SAVE, new(made), 2),
                (SAVE, {**of, "number": 1, "fields": {made.start: None}}, 1),
                (SAVE, {**of, "number": 1, "fields": {made.start: DAY}}, 2),
                (SAVE, {**of, "number": 1, "edits": [
                    {"field": made.prose, "old": "one", "new": "1"}]}, 2),
                (REMOVE, {**of, "number": 2}, 1),
                (REMOVE, {**of, "number": 1}, 0)], start=1):
            agent.call(operation, asked)
            until(lambda: len(host.heard) == count)
            assert total(host.read[-1]) == there
        assert host.heard == [address(made)] * 7


def test_none_that_reads_or_is_refused_is_heard(serve, tool, two):
    """Or that is a repeat: what comes after them is the first to be."""
    port, (made, _) = serve(tool).port, two
    agent, of = Agent(port), {"collection": made.id}
    agent.call(SAVE, new(made), call="toolu_1")
    with Listening(Host(port), made.id, day=DAY) as host:
        for asked in {}, of, {**of, "number": 1}, {**of, "day": DAY}:
            agent.call(READ_ALL, asked)
        agent.call(SAVE, new(made), call="toolu_1")
        for operation, asked in [
                (SAVE, {**of, "number": 9, "status": made.shown[0]}),
                (SAVE, {**of, "fields": {made.start: DAY}}),
                (REMOVE, {**of, "number": 9})]:
            assert agent.result(operation, asked).is_error
        Host(port).read(made.id, DAY)
        agent.call(SAVE, new(made))
        until(lambda: host.heard)
        assert [total(each) for each in host.read] == [2]


def test_each_of_two_collections_is_heard_at_its_own(serve, tool, two):
    """And by whoever listens for it alone, however many there are."""
    port, (first, second) = serve(tool).port, two
    agent = Agent(port)
    with Listening(Host(port), first.id, second.id) as both, \
            Listening(Host(port), first.id, second.id) as as_well, \
            Listening(Host(port), second.id) as one:
        for made in first, second, first:
            told = len(both.heard)
            agent.call(SAVE, new(made))
            for host in both, as_well:
                until(lambda: len(host.heard) > told)
        agent.call(SAVE, new(second))
        until(lambda: len(one.heard) == 2)
        for host in both, as_well:
            until(lambda: len(host.heard) == 4)
            assert host.heard == [address(first), address(second),
                                  address(first), address(second)]
        assert one.heard == [address(second)] * 2


def test_what_nobody_listened_for_is_told_to_nobody_later(serve, tool, two):
    """Whoever listens again reads again."""
    port, (made, _) = serve(tool).port, two
    agent = Agent(port)
    agent.call(SAVE, new(made))
    with Listening(Host(port), made.id) as host:
        agent.call(SAVE, new(made))
        until(lambda: host.heard)
    agent.call(SAVE, new(made))
    with Listening(Host(port), made.id, day=DAY) as host:
        agent.call(SAVE, new(made))
        until(lambda: host.heard)
        assert [total(each) for each in host.read] == [4]


def test_twenty_writes_at_once_are_told_until_the_last_can_be_read(
        serve, tool, two):
    """The host is told at least once more after the last of them, so that
    what it reads as it is told comes to have them all."""
    port, (made, _) = serve(tool).port, two

    async def many(client):
        return await asyncio.gather(*(client.call_tool(
            SAVE, new(made, f"thing {number}")) for number in range(20)))
    with Listening(Host(port), made.id, day=DAY) as host:
        assert not any(each.is_error for each in Agent(port).ask(many))
        until(lambda: host.read and total(host.read[-1]) == 20)
        assert set(host.heard) == {address(made)}


class Held:
    """A part of the store whose write, once it is made, waits to be kept
    until a test lets it."""

    def __init__(self, part):
        self._part = part
        self.reading = part.reading
        self.made, self.go_on = threading.Event(), threading.Event()

    @contextmanager
    def writing(self):
        with self._part.writing() as writing:
            yield writing
            self.made.set()
            assert self.go_on.wait(20)


def test_a_write_whose_caller_has_gone_is_told_as_it_is_kept(
        serve, store, defined, changes, two):
    """And not before."""
    held, (made, _) = [], two

    def part(part):
        held.append(Held(part))
        return held[-1]
    port = serve(over(store, defined, [made], changes, part)).port
    with Listening(Host(port), made.id, day=DAY) as host:
        with connected(port) as caller:
            caller.sendall(b"".join(as_sent(port, message("tools/call", {
                "name": SAVE, "arguments": new(made)}))))
            assert held[0].made.wait(20)
        # It has gone, and the service has seen so: it answers another.
        Agent(port).operations()
        assert host.heard == []
        held[0].go_on.set()
        until(lambda: host.heard)
        assert [total(each) for each in host.read] == [1]


def test_a_stream_on_which_nothing_comes_outlasts_the_deadline_of_a_request(
        serve, tool, two):
    """Which has passed since, for a connection that was taken after it. On a
    machine that is slower than the deadline a request of the opening may be
    ended on its way, and so it is opened again."""
    port, (made, _) = serve(tool, deadline=SHORT).port, two

    def listens():
        with suppress(Exception):
            return Listening(Host(port), made.id).__enter__()
    host = until(listens)
    try:
        for _ in range(3):
            with connected(port) as silent:
                assert ended(silent) == b""
        assert host.ended is None and host.heard == []
        tool.call(SAVE, new(made), None)
        until(lambda: host.heard)
        assert host.heard == [address(made)] and host.ended is None
    finally:
        host.__exit__()


@pytest.fixture
def ran(monkeypatch):
    """The threads that a bus was used in: by whoever listens, and by whoever
    publishes."""
    ran = {"listens": [], "publishes": []}

    class Noted(InMemorySubscriptionBus):
        def subscribe(self, listener):
            ran["listens"].append(threading.get_ident())
            return super().subscribe(listener)

        async def publish(self, event):
            ran["publishes"].append(threading.get_ident())
            await super().publish(event)
    monkeypatch.setattr(inbound_changes, "InMemorySubscriptionBus", Noted)
    return ran


def test_a_change_is_published_on_the_loop_of_the_endpoint(ran, serve, tool,
                                                           two):
    """Whatever thread wrote it, this one or one of the endpoint's workers,
    since nothing of a stream may be touched from another."""
    port, (made, _) = serve(tool).port, two
    with Listening(Host(port), made.id) as host:
        tool.call(SAVE, new(made), None)
        until(lambda: len(host.heard) == 1)
        Agent(port).call(SAVE, new(made))
        until(lambda: len(host.heard) == 2)
    [loops] = ran["listens"]
    assert ran["publishes"] == [loops] * 2
    assert loops != threading.get_ident()


# The end.

def test_an_end_is_told_to_every_stream_after_what_came_before_it(
        serve, tool, changes, two):
    """By the end of its loop, as whoever is cut off is not."""
    port, (made, other) = serve(tool).port, two
    with Listening(Host(port), made.id) as host, \
            Listening(Host(port), other.id) as another:
        tool.call(SAVE, new(made), None)
        changes.end()
        for each in host, another:
            assert until(lambda: each.ended) == "by its end"
        assert (host.heard, another.heard) == ([address(made)], [])


def test_from_the_end_on_no_stream_is_begun(serve, tool, changes, two):
    """Whether one was before or not. The panels are read as they were, and a
    change is kept, though nobody hears of it."""
    port, (made, _) = serve(tool).port, two
    changes.end()
    for _ in range(2):
        with pytest.raises(MCPError) as told, \
                Listening(Host(port), made.id):
            pass
        assert (told.value.code, str(told.value)) == (
            -32603, "Hudson is stopping, and tells of no more changes.")
    tool.call(SAVE, new(made), None)
    assert total(Host(port).read(made.id, DAY)) == 1


def test_a_change_stands_where_the_endpoint_has_gone(serve, tool, two):
    """With whoever listened, and though nobody ended the streams."""
    endpoint, (made, _) = serve(tool), two
    tool.call(SAVE, new(made), None)
    with Listening(Host(endpoint.port), made.id):
        pass
    endpoint.stop()
    assert tool.call(SAVE, new(made), None)["number"] == 2


def test_a_host_that_is_cut_off_is_told_apart(serve, tool, two):
    """By the same means that say of the others how they ended. An endpoint
    that stops with a stream open cuts it off, once it has waited."""
    endpoint, (made, _) = serve(tool), two
    with Listening(Host(endpoint.port), made.id) as host:
        endpoint.stop()
        assert until(lambda: host.ended) == "lost"
