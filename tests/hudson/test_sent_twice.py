"""A write that is sent twice, by its caller's own ID of the call: it is done
once, and has the answer that the first had."""

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier

import pytest

from hudson.core.scratch_pad import ScratchPad
from hudson.core.tool import Refused
from hudson.outbound.sqlite import SqliteStore
from support import CALL, EDIT, READ, STORE_KEY, connected


def test_it_is_done_once_in_turn(pad):
    first = pad.call(EDIT, {"add": "milk"}, "toolu_1")
    pad.call(EDIT, {"add": "eggs"}, "toolu_2")
    assert pad.call(EDIT, {"add": "milk"}, "toolu_1") == first == {
        "revision": 1, "room": 19_996}
    assert pad.call(READ, {}, None)["text"] == "milk\neggs"


@pytest.mark.parametrize("given", [
    {"edits": [{"old": "milk", "new": "oat drink"}]},
    {"whole": {"text": "new", "revision": 1}}])
def test_a_write_that_would_be_refused_the_second_time_is_not(pad, given):
    pad.call(EDIT, {"add": "milk"}, None)
    first = pad.call(EDIT, given, "toolu_1")
    assert pad.call(EDIT, given, "toolu_1") == first
    with pytest.raises(Refused):
        pad.call(EDIT, given, "toolu_2")


def test_one_with_no_id_is_done_each_time(pad):
    for _ in range(2):
        pad.call(EDIT, {"add": "milk"}, None)
    assert pad.call(READ, {}, None)["text"] == "milk\nmilk"


def test_one_that_was_refused_was_not_carried_out(pad):
    given = {"edits": [{"old": "milk", "new": "rye"}]}
    with pytest.raises(Refused):
        pad.call(EDIT, given, "toolu_1")
    pad.call(EDIT, {"add": "milk"}, None)
    assert pad.call(EDIT, given, "toolu_1")["revision"] == 2


class Unhurried:
    """A part of the store whose caller, once it has ended a transaction,
    lets the others go first."""

    def __init__(self, part):
        self._part = part
        self.reading = part.reading

    @contextmanager
    def writing(self):
        with self._part.writing() as writing:
            yield writing
        time.sleep(0.05)


def test_it_is_done_once_at_once(store, clock):
    """Eight threads send it together, each through the one store."""
    pad = ScratchPad(Unhurried(store.part("scratch-pad")), clock)
    together = Barrier(8)

    def write(_):
        together.wait()
        return pad.call(EDIT, {"add": "milk"}, "toolu_1")

    with ThreadPoolExecutor(8) as threads:
        answers = list(threads.map(write, range(8)))
    assert answers == [{"revision": 1, "room": 19_996}] * 8
    assert pad.call(READ, {}, None)["text"] == "milk"


def test_it_is_done_once_within_ten_minutes_and_again_after(pad, clock):
    pad.call(EDIT, {"add": "milk"}, "toolu_1")
    clock.pass_(minutes=9, seconds=59)
    assert pad.call(EDIT, {"add": "milk"}, "toolu_1")["revision"] == 1
    clock.pass_(seconds=1)
    assert pad.call(EDIT, {"add": "milk"}, "toolu_1")["revision"] == 2
    # The ten minutes are now counted from this one.
    clock.pass_(minutes=9)
    assert pad.call(EDIT, {"add": "milk"}, "toolu_1")["revision"] == 2


def test_it_is_done_once_over_a_store_that_was_opened_again(pad, store, path,
                                                            clock):
    first = pad.call(EDIT, {"add": "milk"}, "toolu_1")
    store.close()
    again = SqliteStore(path, lambda: STORE_KEY)
    pad = ScratchPad(again.part("scratch-pad"), clock)
    assert pad.call(EDIT, {"add": "milk"}, "toolu_1") == first
    clock.pass_(minutes=10)
    assert pad.call(EDIT, {"add": "milk"}, "toolu_1")["revision"] == 2
    again.close()


def test_what_a_write_of_another_tool_was_answered_is_its_own(store, clock):
    one, other = (ScratchPad(store.part(tool), clock)
                  for tool in ("one", "other"))
    one.call(EDIT, {"add": "milk"}, "toolu_1")
    other.call(EDIT, {"add": "eggs"}, "toolu_1")
    assert other.call(READ, {}, None)["text"] == "eggs"


def test_through_the_service_at_once_and_after_a_restart(service):
    agent = service.start().agent

    async def together(client):
        return await asyncio.gather(*(client.call_tool(
            EDIT, {"add": "milk"}, meta={CALL: "toolu_1"})
            for _ in range(6)))

    answers = [each.structured_content for each in agent.ask(together)]
    assert answers == [{"revision": 1, "room": 19_996}] * 6
    service.end()
    agent = service.start().agent
    assert agent.call(EDIT, {"add": "milk"}, call="toolu_1") == answers[0]
    assert agent.call(READ)["text"] == "milk"


@pytest.mark.parametrize("id", [7, None, ["toolu_1"]])
def test_an_id_that_is_no_text_is_none(serve, pad, id):
    port = serve(pad).port

    async def twice():
        async with connected(port, "b2" * 32) as client:
            for _ in range(2):
                await client.call_tool(EDIT, {"add": "x"}, meta={CALL: id})
    asyncio.run(twice())
    assert pad.call(READ, {}, None)["text"] == "x\nx"
