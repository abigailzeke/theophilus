"""The panels as the protocol has them, of any tool there is, to the host: a
made-up one, with panels whose every word is drawn at random, is listed and
read with no change to inbound/."""

import base64
import json
import random
import threading
from datetime import date

import pytest
from mcp.shared.exceptions import MCPError

from hudson.core.tool import Content, Panel, Refused, StoreUnavailable
from hudson.ports.store import REASONS
from support import (
    AGENT_KEY,
    EDIT,
    HOST_KEY,
    Agent,
    Host,
    a_word,
    an_icon,
    headers,
    message,
    send,
)
from test_operations import MadeUp

MARK = "xanthippe"
DAY = "2027-04-15"


class Shows:
    """A tool of two panels, one of which is read for a day, whose every word
    is one that no code has, and which hold what a test gives them to."""

    def __init__(self, holds=lambda panel, day: ()):
        self.of_a_day, self.of_none = (Panel(
            id=a_word(), title=f"The {a_word()}", icon=an_icon(),
            size=random.choice(["small", "wide", "tall"]),
            shown=random.choice([True, False]), rows=random.randint(1, 10),
            blocks={a_word(): (a_word(), a_word()), a_word(): (a_word(),)},
            day=day, empty=(f"No {a_word()}.", f"Tell {{agent}} {a_word()}."))
            for day in (True, False))
        self.holds = holds
        self.asked = []

    def operations(self):
        return ()

    def panels(self):
        return self.of_a_day, self.of_none

    def read(self, panel, day):
        self.asked.append((panel, day))
        return Content(tuple(self.holds(panel, day)))


def answered(port, method, key=HOST_KEY, **params):
    """What a request is answered, as it goes over the wire."""
    asked = message(method, params)
    _, _, body = send(port, headers(port, asked, key),
                      json.dumps(asked).encode())
    return json.loads(body)


def without_null(held):
    """The same with no member that is null, which nobody tells from one that
    is not there."""
    if isinstance(held, dict):
        return {name: without_null(each) for name, each in held.items()
                if each is not None}
    return [without_null(each) for each in held] if isinstance(held, list) \
        else held


def test_the_host_is_told_of_the_panels_and_of_no_operation(serve):
    can = answered(serve(Shows()).port, "server/discover")["result"][
        "capabilities"]
    assert can["extensions"] == {
        "io.github.abigailzeke/panels": {"revision": "1"}}
    assert can.get("resources") is not None
    assert can.get("tools") is None and can.get("prompts") is None


def test_a_made_up_tools_panels_are_listed(serve, log):
    """Each as the contract has it, with nothing beside."""
    tools = Shows(), MadeUp(), Shows()
    port = serve(*tools).port
    result = answered(port, "resources/list")["result"]
    assert without_null(result["resources"]) == [{
        "uri": f"hudson://panels/{panel.id}", "name": panel.id,
        "title": panel.title, "mimeType": "application/json",
        "annotations": {"audience": ["user"]},
        "icons": [{"mimeType": "image/svg+xml", "src":
                   "data:image/svg+xml;base64,"
                   f"{base64.b64encode(panel.icon).decode()}"}],
        "_meta": {"io.github.abigailzeke/panel": {
            "size": panel.size, "shown": panel.shown, "rows": panel.rows,
            "blocks": {kind: list(has) for kind, has in panel.blocks.items()},
            **({"day": f"hudson://panels/{panel.id}{{?day}}"}
               if panel.day else {}),
            "empty": list(panel.empty)}}}
        for tool in (tools[0], tools[2]) for panel in tool.panels()]
    assert result.get("nextCursor") is None
    assert log.lines == []


def test_a_panel_that_has_a_day_is_a_template_of_addresses(serve):
    tools = Shows(), Shows()
    result = answered(serve(*tools).port, "resources/templates/list")[
        "result"]
    assert without_null(result["resourceTemplates"]) == [{
        "uriTemplate": f"hudson://panels/{tool.of_a_day.id}{{?day}}",
        "name": tool.of_a_day.id, "title": tool.of_a_day.title,
        "mimeType": "application/json"} for tool in tools]


def test_a_made_up_tools_panels_are_read(serve, log):
    """Of a day, where it has one. The log is not told of one that was
    read."""
    tools = [Shows(lambda panel, day: [{"kind": a_word(), "day": str(day),
                                        "says": f"é {panel}"}] * 2)
             for _ in range(2)]
    host = Host(serve(*tools).port)
    for tool in tools:
        of_a_day, of_none = tool.panels()
        first, second = host.read(of_a_day.id, DAY)
        assert first == second and first["says"] == f"é {of_a_day.id}"
        assert first["day"] == DAY
        assert host.read(of_none.id)[0]["day"] == "None"
        assert tool.asked == [(of_a_day.id, date(2027, 4, 15)),
                              (of_none.id, None)]
    assert log.lines == []


def test_a_panel_that_holds_nothing_has_no_block(serve):
    tool = Shows()
    assert Host(serve(tool).port).read(tool.of_a_day.id, DAY) == []


@pytest.mark.parametrize("uri", [
    MARK, "hudson://panels/", f"hudson://panels/{MARK}",
    f"hudson://panels/{MARK}?day={DAY}", "hudson://panels/{id}/",
    "hudson://panels/{id}/items/1", f"hudson://panels/{MARK}/{{id}}",
    "hudson://pictures/{id}", "https://panels/{id}", "file:///etc/{id}",
    # Of the one that has no day.
    f"hudson://panels/{{other}}?day={DAY}"])
def test_a_resource_that_there_is_not_is_the_protocols_error(serve, log, uri):
    tool = Shows()
    error = answered(serve(tool).port, "resources/read", uri=uri.replace(
        "{id}", tool.of_a_day.id).replace("{other}", tool.of_none.id)
        )["error"]
    assert error == {"code": -32602, "message": "There is no such resource."}
    assert tool.asked == [] and log.lines == []


@pytest.mark.parametrize("asked", [
    "", "?", "?day=", "?day", f"?{MARK}={DAY}", f"?day={MARK}",
    "?day=2027-02-29", "?day=20270415", "?day=2027-W15-4", "?day=today",
    f"?day={DAY}T09:00%2B02:00", f"?day={DAY}%0A", f"?day=%20{DAY}",
    f"?day={DAY},{DAY}", f"#day={DAY}"])
def test_a_panel_of_a_day_is_read_for_one_and_says_so(serve, log, asked):
    """With nothing of what was given."""
    tool = Shows()
    error = answered(serve(tool).port, "resources/read",
                     uri=f"hudson://panels/{tool.of_a_day.id}{asked}")["error"]
    assert error == {"code": -32602, "message": (
        "This panel is read for one day. Give day in its address, as a date "
        "alone that there is, such as 2026-12-31.")}
    assert tool.asked == []
    assert log.lines == [("panel", {"id": tool.of_a_day.id,
                                    "ended": "refused"})]


@pytest.mark.parametrize("reason", REASONS)
def test_a_store_that_cannot_be_used_is_told_by_its_word_and_its_sentence(
        serve, log, reason):
    """The sentence whole, on one line that a host can show as it stands."""
    def fail(panel, day):
        raise StoreUnavailable(reason)
    tool = Shows(fail)
    error = answered(serve(tool).port, "resources/read",
                     uri=f"hudson://panels/{tool.of_none.id}")["error"]
    says = REASONS[reason]
    assert error == {"code": -32603,
                     "message": f"{says[0].upper()}{says[1:]}.",
                     "data": {"io.github.abigailzeke/store": reason}}
    assert error["message"].splitlines() == [error["message"].strip()]
    assert len(error["message"]) <= 200
    assert log.lines == [("panel", {
        "id": tool.of_none.id, "ended": "unavailable", "why": reason})]


def test_what_is_said_of_a_key_that_is_missing_is_as_the_contract_has_it(
        serve):
    def fail(panel, day):
        raise StoreUnavailable("key_missing")
    tool = Shows(fail)
    assert answered(serve(tool).port, "resources/read", uri=(
        f"hudson://panels/{tool.of_a_day.id}?day={DAY}"))["error"] == {
            "code": -32603, "message": "Its key file is missing. Put it back.",
            "data": {"io.github.abigailzeke/store": "key_missing"}}


@pytest.mark.parametrize("holds", [
    lambda panel, day: 1 / 0, lambda panel, day: [{"kind": object()}],
    lambda panel, day: {}[MARK]])
def test_a_fault_of_the_code_says_nothing_of_itself(serve, log, holds):
    """What is no JSON among them."""
    tool = Shows(holds)
    error = answered(serve(tool).port, "resources/read",
                     uri=f"hudson://panels/{tool.of_none.id}")["error"]
    assert error == {"code": -32603, "message": "Internal server error"}
    assert log.lines == [("panel", {"id": tool.of_none.id,
                                    "ended": "failed"})]


def test_what_a_tool_refuses_is_said_as_it_says_it(serve, log):
    said = f"Read {a_word()} in its place."

    def refuse(panel, day):
        raise Refused(said)
    tool = Shows(refuse)
    assert answered(serve(tool).port, "resources/read", uri=(
        f"hudson://panels/{tool.of_none.id}"))["error"] == {
            "code": -32602, "message": said}
    assert log.lines == [("panel", {"id": tool.of_none.id,
                                    "ended": "refused"})]


def test_one_panel_that_is_slow_keeps_no_other_waiting(serve):
    """Each reading is in a thread of its own."""
    begun, go_on, held = threading.Event(), threading.Event(), []

    def holds(panel, day):
        if day is not None:
            begun.set()
            assert go_on.wait(20)
        return [{"kind": panel}]
    tool = Shows(holds)
    host = Host(serve(tool).port)
    slow = threading.Thread(target=lambda: held.append(
        host.read(tool.of_a_day.id, DAY)))
    slow.start()
    try:
        assert begun.wait(20)
        assert host.read(tool.of_none.id) == [{"kind": tool.of_none.id}]
        assert held == []
    finally:
        go_on.set()
        slow.join()
    assert held == [[{"kind": tool.of_a_day.id}]]


def test_neither_key_opens_what_the_other_does(serve, pad):
    """In either era."""
    tool = Shows()
    port = serve(tool, pad).port
    for mode in "auto", "legacy":
        agent, host = Agent(port, mode=mode), Host(port, mode=mode)
        assert set(agent.operations()) and set(host.panels())
        for asks in (lambda: Host(port, AGENT_KEY, mode).panels(),
                     lambda: Host(port, AGENT_KEY, mode).read(
                         tool.of_none.id),
                     host.operations, lambda: host.result(EDIT, {"add": "x"})):
            with pytest.raises(MCPError) as told:
                asks()
            assert told.value.code == -32601
    assert tool.asked == []
    assert answered(port, "subscriptions/listen", AGENT_KEY,
                    notifications={})["error"]["code"] == -32601
    assert pad.call("read_scratch_pad", {}, None)["revision"] == 0
