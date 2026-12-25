"""A write that is sent twice, by its caller's own ID of the call: it is done
once, and the second is told so, with what the first came to and none of the
page's words."""

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier

import pytest

from hudson.core.scratch_pad import ScratchPad
from hudson.core.tool import Refused
from hudson.outbound.sqlite import SqliteStore, copied
from support import (
    CALL,
    EDIT,
    READ,
    STORE_KEY,
    Agent,
    as_it_lies,
    connected,
)

FIRST = {"revision": 1, "room": 19_996}
AGAIN = {**FIRST, "already": (
    "This change was made when the same call came before, and was not made "
    "again. The revision and the room are as it left them. Read the page for "
    "what it says now.")}


def test_it_is_done_once_in_turn(pad):
    assert pad.call(EDIT, {"add": "milk"}, "toolu_1") == FIRST
    pad.call(EDIT, {"add": "eggs"}, "toolu_2")
    for _ in range(2):
        assert pad.call(EDIT, {"add": "milk"}, "toolu_1") == AGAIN
    assert pad.call(READ, {}, None)["text"] == "milk\neggs"


@pytest.mark.parametrize("given", [
    {"edits": [{"old": "milk", "new": "oat drink"}]},
    {"whole": {"text": "new", "revision": 1}}])
def test_a_write_that_would_be_refused_the_second_time_is_not(pad, given):
    pad.call(EDIT, {"add": "milk"}, None)
    first = pad.call(EDIT, given, "toolu_1")
    first.pop("was", None)
    assert pad.call(EDIT, given, "toolu_1") == {**AGAIN, **first}
    with pytest.raises(Refused):
        pad.call(EDIT, given, "toolu_2")


@pytest.mark.parametrize("given", [
    {"whole": {"text": "socrates", "revision": 1}},
    {"edits": [{"old": "xanthippe " * 1_500, "new": "socrates"}]}])
@pytest.mark.parametrize("call", ["toolu_1", None])
def test_what_a_write_took_from_the_page_is_kept_nowhere(
        pad, store, path, tmp_path, given, call):
    """Nor is it in a copy. The first answer alone gives it."""
    pad.call(EDIT, {"add": "xanthippe " * 1_500}, None)
    assert b"xanthippe" in as_it_lies(path, STORE_KEY)
    first = pad.call(EDIT, given, call)
    assert ("was" in first) == ("whole" in given)
    copied(path, STORE_KEY, tmp_path / "a copy.db")
    for each in (path, tmp_path / "a copy.db"):
        lies = as_it_lies(each, STORE_KEY)
        assert b"socrates" in lies and b"xanthippe" not in lies


@pytest.mark.parametrize("other", [
    {"add": "eggs"}, {"edits": [{"old": "milk", "new": "eggs"}]},
    {"whole": {"text": "eggs", "revision": 1}}])
def test_an_id_that_comes_again_with_other_arguments_is_refused(pad, clock,
                                                                other):
    """So that a client which gives one twice is not told that what it asks
    now was done."""
    pad.call(EDIT, {"add": "milk"}, "toolu_1")
    page = pad.call(READ, {}, None)
    with pytest.raises(Refused) as told:
        pad.call(EDIT, other, "toolu_1")
    assert str(told.value) == (
        "This call has the ID of an earlier one, which was carried out with "
        "other arguments, so this one was not. Nothing was changed by it. "
        "Send it as a new call, with an ID of its own.")
    assert pad.call(READ, {}, None) == page
    # The first is still known, and the other is done as what it says.
    assert pad.call(EDIT, {"add": "milk"}, "toolu_1") == AGAIN
    assert pad.call(EDIT, other, "toolu_2")["revision"] == 2
    # An ID counts for its ten minutes, and then it is anybody's.
    clock.pass_(minutes=10)
    assert pad.call(EDIT, {"add": "bread"}, "toolu_1")["revision"] == 3


def test_through_the_service_an_id_with_other_arguments_is_refused(serve, pad,
                                                                   log):
    agent = Agent(serve(pad).port)
    agent.call(EDIT, {"add": "milk"}, call="toolu_1")
    result = agent.result(EDIT, {"add": "eggs"}, call="toolu_1")
    assert result.is_error and result.structured_content is None
    assert "Send it as a new call" in result.content[0].text
    assert [facts["ended"] for _, facts in log.lines] == ["done", "refused"]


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


def test_it_is_done_once_at_once(store):
    """Eight threads send it together, each through the one store."""
    pad = ScratchPad(Unhurried(store.part("scratch-pad")))
    together = Barrier(8)

    def write(_):
        together.wait()
        return pad.call(EDIT, {"add": "milk"}, "toolu_1")

    with ThreadPoolExecutor(8) as threads:
        answers = list(threads.map(write, range(8)))
    assert sorted(answers, key=len) == [FIRST] + [AGAIN] * 7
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


def test_what_is_kept_of_it_is_gone_with_its_ten_minutes(pad, clock, path):
    """What was asked cannot be guessed at from the file any longer than the
    call is known."""
    pad.call(EDIT, {"add": "the door's code is 314159"}, "toolu_1")
    clock.pass_(minutes=9, seconds=59)
    pad.call(EDIT, {"whole": {"text": "", "revision": 1}}, None)
    assert b"toolu_1" in as_it_lies(path, STORE_KEY)
    clock.pass_(seconds=1)
    pad.call(EDIT, {"add": "milk"}, None)
    assert b"toolu_1" not in as_it_lies(path, STORE_KEY)


def test_it_is_done_once_over_a_store_that_was_opened_again(pad, store, path,
                                                            clock):
    pad.call(EDIT, {"add": "milk"}, "toolu_1")
    store.close()
    again = SqliteStore(path, lambda: STORE_KEY, clock)
    pad = ScratchPad(again.part("scratch-pad"))
    assert pad.call(EDIT, {"add": "milk"}, "toolu_1") == AGAIN
    clock.pass_(minutes=10)
    assert pad.call(EDIT, {"add": "milk"}, "toolu_1")["revision"] == 2
    again.close()


def test_what_a_write_of_another_tool_was_answered_is_its_own(store):
    one, other = (ScratchPad(store.part(tool)) for tool in ("one", "other"))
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
    assert sorted(answers, key=len) == [FIRST] + [AGAIN] * 5
    service.end()
    agent = service.start().agent
    assert agent.call(EDIT, {"add": "milk"}, call="toolu_1") == AGAIN
    assert agent.call(READ)["text"] == "milk"


@pytest.mark.parametrize("id", [7, None, ["toolu_1"], ""])
def test_an_id_that_is_no_text_or_is_empty_is_none(serve, pad, id):
    port = serve(pad).port

    async def twice():
        async with connected(port, "b2" * 32) as client:
            for _ in range(2):
                await client.call_tool(EDIT, {"add": "x"}, meta={CALL: id})
    asyncio.run(twice())
    assert pad.call(READ, {}, None)["text"] == "x\nx"
