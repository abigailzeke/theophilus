"""The operations as the protocol has them, of any tool there is: a made-up
one, with a name and a schema drawn at random, is listed and called with no
change to inbound/."""

import asyncio
import json
import re
import secrets
import socket
import threading

import pytest
from mcp.shared.exceptions import MCPError

from hudson.composition import _tools
from hudson.core.tool import Operation, Refused, StoreUnavailable
from hudson.inbound.operations import INSTRUCTIONS
from hudson.ports.store import REASONS
from support import (
    CALL,
    EDIT,
    READ,
    Agent,
    drawn,
    headers,
    message,
    send,
    sent_and_left,
    until,
)


class MadeUp:
    """A tool of one operation, whose name, argument and answer are words
    that no code has, and which does what a test gives it to do."""

    def __init__(self, does=lambda given: None, changes=True):
        self.name = f"op_{secrets.token_hex(6)}"
        self.takes = f"arg_{secrets.token_hex(6)}"
        self.gives = f"out_{secrets.token_hex(6)}"
        self.most = secrets.randbelow(900) + 100
        self.changes = changes
        self.does = does
        self.called = []

    def operations(self):
        def schema(name, **rules):
            return {"type": "object", "additionalProperties": False,
                    "required": [name], "properties": {
                        name: {"type": "integer", **rules}}}
        return (Operation(self.name, f"Does {self.name}.",
                          schema(self.takes, maximum=self.most),
                          schema(self.gives), self.changes),)

    def call(self, operation, given, call):
        self.called.append((operation, given, call))
        return self.does(given) or {self.gives: given[self.takes]}

    def panels(self):
        return ()


@pytest.fixture(params=["auto", "legacy"])
def era(request):
    return request.param


def test_a_made_up_tool_is_listed_and_called(serve, log, era):
    tools = MadeUp(), MadeUp(changes=False)
    agent = Agent(serve(*tools).port, mode=era)
    listed = agent.operations()
    assert list(listed) == [tool.name for tool in tools]
    for tool in tools:
        [operation], told = tool.operations(), listed[tool.name]
        assert (told.description, told.input_schema, told.output_schema) == \
            (operation.description, operation.takes, operation.gives)
        assert told.annotations.model_dump(exclude_none=True) == {
            "read_only_hint": not tool.changes,
            "destructive_hint": tool.changes, "open_world_hint": False}
        number = secrets.randbelow(100)
        assert agent.call(tool.name, {tool.takes: number}, call="id-7") == {
            tool.gives: number}
        assert tool.called == [(tool.name, {tool.takes: number}, "id-7")]
        assert log.lines.pop() == ("operation",
                                   {"name": tool.name, "ended": "done"})


def test_arguments_are_held_to_the_schema(serve, log, era):
    tool = MadeUp()
    agent = Agent(serve(tool).port, mode=era)
    for given, where in [
            (None, "What was given"), ({}, "What was given"),
            ({tool.takes: 1, "word": "of-the-users"}, "What was given"),
            ({tool.takes: "of-the-users"}, tool.takes),
            ({tool.takes: 1.5}, tool.takes),
            # A whole number, and not written as one.
            ({tool.takes: 1.0}, tool.takes),
            ({tool.takes: tool.most + 1}, tool.takes)]:
        result = agent.result(tool.name, given)
        [block] = result.content
        assert result.is_error and result.structured_content is None
        assert block.text.startswith(f"{where} does not fit")
        assert "of-the-users" not in block.text
        assert log.lines.pop() == ("operation",
                                   {"name": tool.name, "ended": "refused"})
    assert tool.called == []
    agent.call(tool.name, {tool.takes: tool.most})


def test_what_a_tool_refuses_is_a_result_that_says_so(serve, log, era):
    said = f"Give {secrets.token_hex(8)}."

    def refuse(given):
        raise Refused(said)
    tool = MadeUp(refuse)
    result = Agent(serve(tool).port, mode=era).result(tool.name,
                                                      {tool.takes: 1})
    assert result.is_error and result.structured_content is None
    assert [block.text for block in result.content] == [said]
    assert log.lines == [("operation",
                          {"name": tool.name, "ended": "refused"})]


@pytest.mark.parametrize("reason", REASONS)
def test_a_store_that_cannot_be_used_is_told_with_why(serve, log, era,
                                                      reason):
    def fail(given):
        raise StoreUnavailable(reason)
    tool = MadeUp(fail)
    with pytest.raises(MCPError) as told:
        Agent(serve(tool).port, mode=era).result(tool.name, {tool.takes: 1})
    assert told.value.code == -32603
    assert "Nothing was read or changed" in str(told.value)
    assert REASONS[reason] in str(told.value)
    assert log.lines == [("operation", {
        "name": tool.name, "ended": "unavailable", "why": reason})]


@pytest.mark.parametrize("does", [
    lambda given: 1 / 0, lambda given: {"no": "such answer"}])
def test_a_fault_of_the_code_says_nothing_of_itself(serve, log, era, does):
    """An answer that does not fit its schema among them."""
    tool = MadeUp(does)
    with pytest.raises(MCPError) as told:
        Agent(serve(tool).port, mode=era).result(tool.name, {tool.takes: 1})
    assert "zero" not in str(told.value) and "such" not in str(told.value)
    assert log.lines == [("operation",
                          {"name": tool.name, "ended": "failed"})]


def test_an_operation_there_is_not_is_the_protocols_error(serve, log, era):
    with pytest.raises(MCPError) as told:
        Agent(serve(MadeUp()).port, mode=era).result("made_up", {})
    assert told.value.code == -32602
    assert log.lines == []


def test_the_server_says_what_it_is_and_how_it_is_used(serve, era):
    async def what(client):
        return client.server_info, client.instructions, \
            client.server_capabilities
    itself, instructions, can = Agent(serve(MadeUp()).port, mode=era
                                      ).ask(what)
    assert (itself.name, itself.title, itself.version) == \
        ("hudson", "Hudson", "0.0.0")
    assert instructions == INSTRUCTIONS
    assert can.tools is not None
    assert can.resources is None and can.prompts is None


def test_the_agent_is_told_to_keep_a_thing_that_is_said_in_passing():
    """Where an operation says so, since one may wait for the user's word."""
    for told in ("Hudson keeps the user's own",
                 "Each operation says when it is to be used.",
                 "says in passing, without asking for it to be kept, a thing "
                 "that an operation says to save, save it then",
                 "Do not ask first",
                 "tell them in a line what was saved"):
        assert told in INSTRUCTIONS


def test_the_instructions_name_no_tool_no_collection_and_no_operation(store):
    """Of those that are installed, so that a new one changes nothing there:
    neither by its name nor by what the user calls it."""
    names = {name for tool in _tools(store) for name in (
        *tool.keeps(), *(each.name for each in tool.operations()),
        *(id for each in tool.operations() for id in each.takes.get(
            "properties", {}).get("collection", {}).get("enum", ())))}
    assert {"Scratch pad", "Planner", "planner", READ} < names
    assert [name for name in sorted(names) if re.search(
        re.sub("[-_ ]", "[-_ ]?", name), INSTRUCTIONS, re.IGNORECASE)] == []


@pytest.mark.parametrize("word", [None, *REASONS])
def test_the_server_says_by_one_word_whether_its_store_can_be_used(
        serve, log, word):
    """As it is at the time, to the client of the newest era that asks it
    what it is."""
    said = ["another word"]

    async def what(client):
        return client.session.discover_result.meta.get(
            "io.github.abigailzeke/store")
    agent = Agent(serve(MadeUp(), unusable=lambda: said[-1]).port)
    assert agent.ask(what) == "another word"
    said.append(word)
    assert agent.ask(what) == word
    assert log.lines == []


def test_the_scratch_pads_two_operations(serve, pad, era):
    listed = Agent(serve(pad).port, mode=era).operations()
    assert list(listed) == [READ, EDIT]
    assert [listed[name].annotations.read_only_hint for name in listed] == \
        [True, False]
    assert "only when the user tells you to" in listed[EDIT].description
    for each in listed.values():
        # What Claude Code cuts a description at.
        assert len(each.description) < 4096
        # A model's provider takes no schema that chooses at its top.
        assert not {"oneOf", "anyOf", "allOf"} & set(each.input_schema)


@pytest.mark.parametrize("given", [
    {}, {"add": "x", "edits": [{"old": "a", "new": "b"}]},
    {"add": "x", "whole": {"text": "", "revision": 0}}, {"add": ""},
    {"add": 7}, {"edits": []}, {"edits": [{"old": "", "new": "x"}]},
    {"edits": [{"old": "a"}]}, {"edits": [{"old": "a", "new": "b", "c": 1}]},
    {"edits": [{"old": "a", "new": "b"}] * 21}, {"whole": {"text": "x"}},
    {"whole": {"text": "x", "revision": -1}},
    {"whole": {"text": "x", "revision": True}}, {"text": "x"}])
def test_the_scratch_pad_is_given_one_of_three_and_no_more(serve, pad, given):
    result = Agent(serve(pad).port).result(EDIT, given)
    assert result.is_error and "does not fit" in result.content[0].text
    assert pad.call(READ, {}, None)["revision"] == 0


def test_twenty_edits_are_taken_at_once(serve, pad):
    agent = Agent(serve(pad).port)
    agent.call(EDIT, {"add": "0"})
    assert agent.call(EDIT, {"edits": [
        {"old": str(n), "new": str(n + 1)} for n in range(20)]}
        )["revision"] == 2
    assert agent.call(READ)["text"] == "20"


def test_half_of_a_pair_is_refused_on_the_wire(serve, pad):
    """The SDK takes no JSON that has one, and so the page is never asked."""
    port = serve(pad).port
    asked = message("tools/call", {"name": EDIT,
                                   "arguments": {"add": "\ud83e"}})
    status, _, answer = send(port, headers(port, asked),
                             json.dumps(asked).encode())
    assert (status, json.loads(answer)["error"]["code"]) == (400, -32700)
    assert pad.call(READ, {}, None)["revision"] == 0


# A caller that has gone.

def test_a_call_that_has_begun_is_carried_out_though_its_caller_goes(
        serve, log):
    begun, go_on = threading.Event(), threading.Event()

    def wait(given):
        begun.set()
        assert go_on.wait(20)
    tool = MadeUp(wait)
    port = serve(tool).port
    asked = message("tools/call", {
        "name": tool.name, "arguments": {tool.takes: 3},
        "_meta": {CALL: "toolu_1"}})
    body = json.dumps(asked).encode()
    with socket.create_connection(("127.0.0.1", port)) as line:
        line.sendall("".join(
            ["POST /mcp HTTP/1.1\r\n",
             *(f"{name}: {value}\r\n" for name, value in [
                 *headers(port, asked), ("Content-Length", len(body))]),
             "\r\n"]).encode() + body)
        assert begun.wait(20)
    # It has gone, and the service has seen so: it answers another meanwhile.
    Agent(port).operations()
    assert log.lines == []
    go_on.set()
    assert until(lambda: log.lines) == [
        ("operation", {"name": tool.name, "ended": "done"})]


def test_a_page_is_whole_whenever_its_caller_goes(service):
    """At the old revision or at the new, and never between."""
    agent = service.start().agent
    revision, sent = 0, {0: {""}}
    for number in range(40):
        new = drawn(number, 6_000)
        sent.setdefault(revision + 1, set()).add(new)
        sent_and_left(service.port, message("tools/call", {
            "name": EDIT, "arguments": {
                "whole": {"text": new, "revision": revision}}}),
            service.key, after=number / 4_000)
        # A write that is only on its way may still come after this.
        page = agent.call(READ)
        assert page["revision"] in (revision, revision + 1)
        assert page["text"] in sent[page["revision"]]
        revision = page["revision"]
    assert revision > 0


def test_calls_that_come_together_are_each_answered(serve, pad):
    async def many(client):
        return await asyncio.gather(*(
            client.call_tool(EDIT, {"add": f"line {number}"})
            for number in range(25)))
    results = Agent(serve(pad).port).ask(many)
    assert sorted(each.structured_content["revision"] for each in results) \
        == list(range(1, 26))
    assert sorted(pad.call(READ, {}, None)["text"].split("\n")) == \
        sorted(f"line {number}" for number in range(25))
