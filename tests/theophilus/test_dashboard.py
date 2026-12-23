"""The dashboard (theophilus.dashboard): its panels, joined from
definitions, tools, choices and sources that are all made here. Every name
is made up."""

import pytest

from theophilus.dashboard import Dashboard, fill
from theophilus.panel_blocks import Fitted, NotFilled
from theophilus.panel_definitions import definitions_of
from theophilus.tool_registry import (
    ACCOUNT,
    CONNECTED,
    CONNECTION,
    DISABLED,
    NEEDS_SIGN_IN,
    NOT_SEEN,
    Entry,
)

LINE = {"kind": "text", "text": "Nothing yet."}
FARES = Entry("connection:fares", CONNECTION, "fares", CONNECTED, ())
DIARY = Entry("account:claude.ai Example Diary", ACCOUNT, "Example Diary",
              NEEDS_SIGN_IN)

DEFINITIONS = definitions_of({
    "panels": [
        {"id": "weather", "title": "Weather", "mark": "usage",
         "source": "own", "shown": True, "blocks": {"text": ["text"]}},
        {"id": "events", "title": "Events", "mark": "calendar",
         "source": "provider", "shown": False, "tool": DIARY.id,
         "blocks": {"text": ["text"], "list": ["title", "time"]},
         "lead": "time"}],
    "tool": {"mark": "tool", "source": "tool", "shown": False,
             "blocks": {"text": ["text"]}}})


class Kept:
    """The user's choices, in memory."""

    def __init__(self, **shown):
        self.shown = dict(shown)

    def read(self):
        return self

    def show(self, panel, shown):
        self.shown[panel] = shown


class World:
    """A dashboard whose tools, choices and sources a test sets, and which
    panels were filled, in order."""

    def __init__(self):
        self.tools = [FARES]
        self.unseen = NOT_SEEN
        self.kept = Kept()
        self.blocks = {}
        self.filled = []
        self.dashboard = Dashboard(
            DEFINITIONS, registry=lambda: self.tools,
            unseen=lambda id: Entry(id, ACCOUNT, "Unseen", self.unseen)
            if id.startswith("account:") else None,
            choices=self.kept, fill=self.fill)

    def fill(self, definition, tool):
        self.filled.append((definition.id, tool))
        return fill({each: self.given for each in ("own", "tool",
                                                   "provider")},
                    definition, tool)

    def given(self, definition, tool):
        blocks = self.blocks.get(definition.id, [LINE])
        if isinstance(blocks, Exception):
            raise blocks
        return blocks

    def panels(self):
        return self.dashboard.read()["panels"]

    def panel(self, id):
        [found] = [panel for panel in self.panels() if panel["id"] == id]
        return found


@pytest.fixture
def world():
    return World()


def test_each_panel_is_given_in_order_the_defined_ones_first(world):
    world.tools = [FARES, DIARY]
    assert world.dashboard.read() == {"panels": [
        {"id": "weather", "title": "Weather", "mark": "usage", "lead": None,
         "tool": None, "state": None, "shown": True, "failure": None,
         "blocks": [LINE]},
        {"id": "events", "title": "Events", "mark": "calendar",
         "lead": "time", "tool": DIARY.id, "state": "needs sign-in",
         "shown": False, "failure": None, "blocks": []},
        {"id": FARES.id, "title": "fares", "mark": "tool", "lead": None,
         "tool": FARES.id, "state": "connected", "shown": False,
         "failure": None, "blocks": []}]}


def test_a_defined_panel_whose_tool_has_no_entry_reads_not_seen(world):
    assert world.panel("events")["state"] == "not seen"


def test_a_defined_panel_whose_tool_is_turned_off_reads_disabled(world):
    world.unseen = DISABLED
    assert world.panel("events")["state"] == "disabled"


def test_only_a_panel_that_is_shown_is_filled(world):
    world.panels()
    assert world.filled == [("weather", None)]
    world.filled.clear()
    world.kept.shown.update({"weather": False, FARES.id: True})
    assert world.panel("weather")["blocks"] == []
    assert world.panel(FARES.id)["blocks"] == [LINE]
    assert world.filled == [(FARES.id, FARES)] * 2


def test_whether_a_defined_panel_is_shown_is_told_with_nothing_filled(world):
    world.tools = None  # Never read for it.
    assert world.dashboard.shown("weather") is True
    assert world.dashboard.shown("events") is False
    world.kept.shown.update({"weather": False, "events": True,
                             FARES.id: True})
    assert world.dashboard.shown("weather") is False
    assert world.dashboard.shown("events") is True
    # An ID that no definition has is no panel defined.
    assert world.dashboard.shown(FARES.id) is False
    assert world.filled == []


def test_a_choice_is_kept_and_an_id_with_none_takes_its_default(world):
    assert world.dashboard.show("weather", False) is True
    assert world.dashboard.show(FARES.id, True) is True
    assert world.kept.shown == {"weather": False, FARES.id: True}
    assert [(panel["id"], panel["shown"]) for panel in world.panels()] == [
        ("weather", False), ("events", False), (FARES.id, True)]


def test_a_panel_the_provider_fills_needs_only_a_source_of_its_own(world):
    # The one thing to add for it is what fills it, which is bound outside.
    world.tools = [DIARY]
    assert world.dashboard.show("events", True)
    assert world.panel("events") == {
        "id": "events", "title": "Events", "mark": "calendar",
        "lead": "time", "tool": DIARY.id, "state": "needs sign-in",
        "shown": True, "failure": None, "blocks": [LINE]}


@pytest.mark.parametrize("panel", ["", "Weather", "connection:trains",
                                   "account:claude.ai Unknown"])
def test_no_choice_is_kept_for_a_panel_there_is_not(world, panel):
    assert world.dashboard.show(panel, True) is False
    assert world.kept.shown == {}


def test_a_shown_tool_that_may_come_back_is_listed_not_seen(world):
    # As one of the account's connectors after a restart.
    id = "account:claude.ai Example Mail"
    world.kept.shown[id] = True
    assert world.panels()[-1] == {
        "id": id, "title": "Unseen", "mark": "tool", "lead": None,
        "tool": id, "state": "not seen", "shown": True, "failure": None,
        "blocks": [LINE]}
    # It can be hidden, and is then in no list until a source names it.
    assert world.dashboard.show(id, False) is True
    assert id not in [panel["id"] for panel in world.panels()]


def test_a_tool_that_is_gone_is_not_listed_and_its_choice_stands(world):
    world.kept.shown[FARES.id] = True
    world.tools = []
    assert FARES.id not in [panel["id"] for panel in world.panels()]
    world.tools = [FARES]
    assert world.panel(FARES.id)["shown"] is True


def test_a_shown_tool_with_a_definition_is_listed_once(world):
    world.kept.shown[DIARY.id] = True
    assert [panel["tool"] for panel in world.panels()].count(DIARY.id) == 1


def test_a_panel_that_cannot_be_filled_says_why_and_stops_no_other(world):
    world.kept.shown[FARES.id] = True
    world.blocks["weather"] = NotFilled("memory_unavailable")
    first, _, last = world.panels()
    assert (first["blocks"], first["failure"]) == ([], "memory_unavailable")
    assert (last["blocks"], last["failure"]) == ([LINE], None)
    world.blocks["weather"] = RuntimeError("a sentence of somebody's")
    assert world.panel("weather")["failure"] == "failed"


def test_blocks_that_do_not_fit_the_definition_are_not_given(world):
    world.blocks["weather"] = [
        {"kind": "text", "text": "two\nlines"}, LINE,
        {"kind": "status", "tone": "good", "text": "No such block here."}]
    assert world.panel("weather")["blocks"] == [LINE]
    [definition, _] = DEFINITIONS.panels
    assert world.fill(definition, None) == Fitted((LINE,), 2)


def test_a_source_nobody_bound_fails_its_own_panel_alone(world):
    world.kept.shown["events"] = True
    world.dashboard._fill = lambda definition, tool: fill(
        {"own": world.given}, definition, tool)
    assert world.panel("events")["failure"] == "failed"
    assert world.panel("weather")["blocks"] == [LINE]
