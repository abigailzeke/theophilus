"""A write that is sent twice, as each tool's operations have it by Once, and
as the service has it from its caller. What Once does by itself is in
test_once.py."""

import asyncio

import pytest

from hudson.core.collection import Collection
from hudson.core.definitions import definition_of
from hudson.core.once import Once
from hudson.core.tool import Refused
from hudson.outbound.sqlite import copied
from support import (
    CALL,
    EDIT,
    READ,
    STORE_KEY,
    Agent,
    as_it_lies,
    connected,
    made_up,
)

FIRST = {"revision": 1, "room": 19_996}
AGAIN = {**FIRST, "already": (
    "This change was made when the same call came before, and was not made "
    "again. The numbers are as it left them. Read it for what it says now.")}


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


@pytest.fixture
def one(store):
    """A made-up collection of one item, whose prose is on many pages of the
    file, and what it is made up of."""
    made = made_up()
    one = Collection(definition_of(made.data), Once(store.part(made.id)))
    one.save({"fields": {made.name: "alcibiades",
                         made.prose: "xanthippe " * 700}}, None)
    return one, made


def writes(made):
    """Each write that a collection has, on an item that is there."""
    return {
        "a new item": lambda one, call: one.save(
            {"fields": {made.name: "socrates"}}, call),
        "a change": lambda one, call: one.save(
            {"number": 1, "fields": {made.name: "socrates",
                                     made.prose: None}}, call),
        "an edit": lambda one, call: one.save(
            {"number": 1, "edits": [{"field": made.prose, "new": "socrates",
                                     "old": "xanthippe " * 700}]}, call),
        "a removal": lambda one, call: one.remove(1, call)}


@pytest.mark.parametrize("write", writes(made_up()))
def test_each_write_of_a_collection_is_done_once(one, write):
    one, made = one
    do = writes(made)[write]
    first = do(one, "toolu_1")
    items = one.page({})
    assert do(one, "toolu_1") == {
        "number": first["number"], "revision": first["revision"],
        "already": AGAIN["already"]}
    assert one.page({}) == items
    # An ID that comes again as any other write is refused.
    for name, other in writes(made).items():
        if name != write:
            with pytest.raises(Refused, match="ID of an earlier one"):
                other(one, "toolu_1")
    assert one.page({}) == items


@pytest.mark.parametrize("write", ["a change", "an edit", "a removal"])
@pytest.mark.parametrize("call", ["toolu_1", None])
def test_what_a_write_took_from_an_item_is_kept_nowhere(
        one, path, tmp_path, write, call):
    """Nor is it in a copy. The first answer alone gives it."""
    one, made = one
    assert b"xanthippe" in as_it_lies(path, STORE_KEY)
    assert "xanthippe" in str(writes(made)[write](one, call))
    copied(path, STORE_KEY, tmp_path / "a copy.db")
    for each in (path, tmp_path / "a copy.db"):
        lies = as_it_lies(each, STORE_KEY)
        assert b"xanthippe" not in lies
        assert (b"alcibiades" in lies) == (write == "an edit")


def test_through_the_service_an_id_with_other_arguments_is_refused(serve, pad,
                                                                   log):
    agent = Agent(serve(pad).port)
    agent.call(EDIT, {"add": "milk"}, call="toolu_1")
    result = agent.result(EDIT, {"add": "eggs"}, call="toolu_1")
    assert result.is_error and result.structured_content is None
    assert "Send it as a new call" in result.content[0].text
    assert [facts["ended"] for _, facts in log.lines] == ["done", "refused"]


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
