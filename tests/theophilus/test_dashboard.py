"""The dashboard (theophilus.dashboard): its panels, joined from
definitions, tools, choices and sources that are all made here. Every name
is made up."""

import threading
from dataclasses import replace
from datetime import datetime

import pytest

from theophilus.dashboard import Dashboard, fill, no_modules
from theophilus.dashboard_file import DashboardFile
from theophilus.panel_blocks import Fitted, Given, NotFilled
from theophilus.panel_definitions import (
    SERVER,
    SIZES,
    Definition,
    definitions_of,
)
from theophilus.tool_registry import (
    ACCOUNT,
    CONNECTED,
    CONNECTION,
    DISABLED,
    KINDS,
    MODULE,
    NEEDS_SIGN_IN,
    NOT_SEEN,
    Entry,
    kind_and_name,
    tool_id,
)

AT = "2026-12-24T09:30:00+08:00"
LINE = {"kind": "text", "text": "Nothing yet."}
ASKED = {"kind": "questions", "items": [
    {"number": 1, "revision": 1, "asks": "answer",
     "question": "Which night?", "time": "2026-12-24T08:00:00+08:00"}]}
FARES = Entry("connection:fares", CONNECTION, "fares", CONNECTED, ())
DIARY = Entry("account:claude.ai Example Diary", ACCOUNT, "Example Diary",
              NEEDS_SIGN_IN)

DEFINITIONS = definitions_of({
    "panels": [
        {"id": "weather", "title": "Weather", "mark": "usage",
         "size": "small", "source": "own", "shown": True,
         "blocks": {"text": ["text"]}},
        {"id": "events", "title": "Events", "mark": "calendar",
         "size": "wide", "source": "provider", "shown": False,
         "tool": DIARY.id,
         "blocks": {"text": ["text"], "list": ["title", "time"]},
         "lead": "time", "rows": 4, "count": True}],
    "tool": {"mark": "tool", "size": "small", "source": "tool",
             "shown": False, "blocks": {"text": ["text"]}}}, kind_and_name)


class Kept:
    """The user's choices, in memory."""

    def __init__(self, **shown):
        self.shown = dict(shown)
        self.order = ()
        self.size = {}

    def read(self):
        return self

    def show(self, panel, shown):
        self.shown[panel] = shown

    def arrange(self, order):
        self.order = tuple(order)

    def resize(self, panel, size):
        self.size[panel] = size


# A panel that a module offers, and that module as a tool.
ALMANAC = Entry("module:almanac", MODULE, "The Almanac", CONNECTED, ())
TIDES = Definition(
    "almanac.tides", "Tides", "tool", "wide", SERVER, True,
    {"text": frozenset({"text"})}, tool=ALMANAC.id,
    icon="data:image/svg+xml;base64,AAAA",
    empty=("No tide today.", "Ask Lark for another day."),
    service="The Almanac")


class World:
    """A dashboard whose tools, choices, sources and modules a test sets, and
    which panels were filled, in order."""

    def __init__(self):
        self.tools = [FARES]
        self.unseen = NOT_SEEN
        self.kept = Kept()
        self.blocks = {}
        self.counts = {}
        self.times = {}
        self.filled = []
        self.modules = no_modules
        self.dashboard = Dashboard(
            DEFINITIONS, registry=lambda: self.tools,
            unseen=lambda id: Entry(id, ACCOUNT, "Unseen", self.unseen)
            if id.startswith("account:") else None,
            choices=self.kept, modules=lambda: self.modules(),
            fill=self.fill)

    def fill(self, definition, tool, of_this_read={}):
        self.filled.append((definition.id, tool))
        return fill({each: self.given for each in ("own", "tool",
                                                   "provider")},
                    definition, tool, of_this_read)

    def given(self, definition, tool):
        blocks = self.blocks.get(definition.id, [LINE])
        if isinstance(blocks, Exception):
            raise blocks
        return Given(blocks, self.counts.get(definition.id),
                     self.times.get(definition.id))

    def panels(self):
        return self.dashboard.read()["panels"]

    def ids(self):
        return [panel["id"] for panel in self.panels()]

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
         "size": "small", "rows": None, "tool": None, "kind": None,
         "state": None, "shown": True, "failure": None, "count": None,
         "as_of": None, "blocks": [LINE]},
        {"id": "events", "title": "Events", "mark": "calendar",
         "lead": "time", "size": "wide", "rows": 4, "tool": DIARY.id,
         "kind": "account", "state": "needs sign-in", "shown": False,
         "failure": None, "count": None, "as_of": None, "blocks": []},
        {"id": FARES.id, "title": "fares", "mark": "tool", "lead": None,
         "size": "small", "rows": None, "tool": FARES.id,
         "kind": "connection", "state": "connected", "shown": False,
         "failure": None, "count": None, "as_of": None, "blocks": []}]}


def test_a_defined_panel_whose_tool_has_no_entry_reads_not_seen(world):
    panel = world.panel("events")
    assert (panel["state"], panel["kind"]) == ("not seen", "account")


def test_a_defined_panel_whose_tool_is_turned_off_reads_disabled(world):
    world.unseen = DISABLED
    panel = world.panel("events")
    assert (panel["state"], panel["kind"]) == ("disabled", "account")


@pytest.mark.parametrize("kind", KINDS)
def test_where_a_tool_comes_from_is_known_though_nothing_knows_the_tool(
        world, kind):
    # As its state is, by the ID its definition has.
    weather, events = DEFINITIONS.panels
    world.dashboard._definitions = replace(DEFINITIONS, panels=(
        weather, replace(events, tool=tool_id(kind, "trains"))))
    world.dashboard._unseen = lambda id: None
    panel = world.panel("events")
    assert (panel["tool"], panel["kind"], panel["state"]) == \
        (f"{kind}:trains", kind, "not seen")


@pytest.mark.parametrize("kind", KINDS)
def test_where_a_tool_comes_from_is_known_by_its_entry_whatever_its_id(
        world, kind):
    # Of one whose ID is none that the registry reads as well, as no source
    # gives. None is of a panel that shows no tool alone.
    nameless = Entry(tool_id(kind, ""), kind, "", CONNECTED, ())
    world.tools = [nameless]
    assert kind_and_name(nameless.id) is None
    assert [(panel["tool"], panel["kind"]) for panel in world.panels()] == [
        (None, None), (DIARY.id, "account"), (nameless.id, kind)]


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
        "lead": "time", "size": "wide", "rows": 4, "tool": DIARY.id,
        "kind": "account", "state": "needs sign-in", "shown": True,
        "failure": None, "count": None, "as_of": None, "blocks": [LINE]}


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
        "size": "small", "rows": None, "tool": id, "kind": "account",
        "state": "not seen", "shown": True, "failure": None, "count": None,
        "as_of": None, "blocks": [LINE]}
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


# The user's order.


TRAINS = Entry("connection:trains", CONNECTION, "trains", CONNECTED, ())


def test_the_panels_put_in_an_order_come_first_and_the_others_follow(world):
    world.tools = [FARES, TRAINS]
    assert world.ids() == ["weather", "events", FARES.id, TRAINS.id]
    assert world.dashboard.arrange([TRAINS.id, "events"]) is True
    assert world.kept.order == (TRAINS.id, "events")
    assert world.ids() == [TRAINS.id, "events", "weather", FARES.id]
    # Each is the panel it was, but for its place.
    assert world.panel("weather")["blocks"] == [LINE]
    assert world.filled == [("weather", None)] * 3


def test_a_tool_added_later_stands_last_until_it_is_moved(world):
    assert world.dashboard.arrange([FARES.id, "events", "weather"])
    world.tools = [TRAINS, FARES]
    assert world.ids() == [FARES.id, "events", "weather", TRAINS.id]
    assert world.dashboard.arrange([TRAINS.id, FARES.id])
    assert world.ids() == [TRAINS.id, FARES.id, "weather", "events"]


def test_no_order_is_the_default_one(world):
    assert world.dashboard.arrange(["events", "weather"])
    assert world.dashboard.arrange([]) is True
    assert world.ids() == ["weather", "events", FARES.id]


def test_a_hidden_panel_keeps_its_place_and_a_choice_moves_none(world):
    world.dashboard.arrange(["events", FARES.id, "weather"])
    for panel, shown in ((FARES.id, True), ("events", True),
                         ("weather", False)):
        assert world.dashboard.show(panel, shown)
        assert world.ids() == ["events", FARES.id, "weather"]


@pytest.mark.parametrize("order", [
    ["events", "connection:trains"], ["Weather"], [""],
    ["account:claude.ai Unknown", "weather"]])
def test_no_order_is_kept_that_names_a_panel_there_is_not(world, order):
    world.dashboard.arrange(["events"])
    assert world.dashboard.arrange(order) is False
    assert world.kept.order == ("events",)


def test_an_id_no_panel_has_is_passed_over_and_has_its_place_again(world):
    # As one of the account's connectors, hidden, from a restart until a
    # run names it.
    world.tools = [FARES, DIARY, TRAINS]
    world.dashboard.arrange(["events", TRAINS.id, "weather", FARES.id])
    world.tools = [FARES, DIARY]
    assert world.ids() == ["events", "weather", FARES.id]
    world.tools = [FARES, DIARY, TRAINS]
    assert world.ids() == ["events", TRAINS.id, "weather", FARES.id]


@pytest.mark.parametrize("before, order, after", [
    # It stays after the one it followed, wherever that is moved.
    (["events", "gone:a", "weather"], ["weather", "events"],
     ["weather", "events", "gone:a"]),
    (["gone:a", "events"], ["weather", "events"],
     ["gone:a", "weather", "events"]),
    (["events", "gone:a", "gone:b", "weather"], ["events", "weather"],
     ["events", "gone:a", "gone:b", "weather"]),
    # One that a panel has, and the new order leaves out, has none, and
    # what followed it goes after the last panel named, never first.
    (["events", "weather", "gone:a"], ["events"], ["events", "gone:a"]),
    (["events", "gone:a", "gone:b"], ["weather", "connection:fares"],
     ["weather", "connection:fares", "gone:a", "gone:b"]),
    (["events", "gone:a", "weather", "gone:b"],
     ["weather", "connection:fares"],
     ["weather", "gone:b", "connection:fares", "gone:a"])])
def test_the_place_of_a_panel_that_is_away_outlives_another_order(
        world, before, order, after):
    # Whoever arranges the panels meanwhile has no ID of it to give.
    world.kept.order = tuple(before)
    assert world.dashboard.arrange(order) is True
    assert world.kept.order == tuple(after)


@pytest.mark.parametrize("before", [
    ["events", "connection:trains"], ["connection:trains", "events"],
    ["connection:trains"]])
def test_an_empty_order_is_the_default_one_with_a_panel_away_as_well(world,
                                                                     before):
    world.kept.order = tuple(before)
    assert world.dashboard.arrange([]) is True
    assert world.kept.order == ()
    # What is away comes back where the default has it, and not first.
    world.tools = [FARES, TRAINS]
    assert world.ids() == ["weather", "events", FARES.id, TRAINS.id]


def test_a_panel_back_since_an_app_read_the_order_is_left_out_by_it(world):
    # The App has not heard that it is back, so its order names it not, and
    # nothing tells that from an order that leaves it out.
    world.kept.order = ("events", TRAINS.id, "weather")
    given = [panel for panel in world.ids() if panel != FARES.id]
    assert given == ["events", "weather"]
    world.tools = [FARES, TRAINS]
    assert world.dashboard.arrange(given[::-1]) is True
    assert world.kept.order == ("weather", "events")
    assert world.ids() == ["weather", "events", FARES.id, TRAINS.id]


# The user's sizes.


def sizes(world):
    return {panel["id"]: panel["size"] for panel in world.panels()}


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("panel", ["weather", "events", FARES.id])
def test_a_panel_has_the_size_the_user_chose_and_any_other_its_definitions(
        world, panel, size):
    # A defined panel's, one's that is hidden, and a tool's with the generic
    # definition alike.
    before = world.panels()
    assert sizes(world) == {"weather": "small", "events": "wide",
                            FARES.id: "small"}
    assert world.dashboard.resize(panel, size) is True
    assert world.kept.size == {panel: size}
    # Each is the panel it was, but for its size.
    assert world.panels() == [
        {**each, "size": size} if each["id"] == panel else each
        for each in before]


@pytest.mark.parametrize("word", ["enormous", "Wide", "", "wide "])
def test_a_word_that_is_no_size_leaves_a_panel_at_its_definitions(world,
                                                                  word):
    # As one that a later version kept.
    world.kept.size.update({"events": word, FARES.id: word})
    assert sizes(world) == {"weather": "small", "events": "wide",
                            FARES.id: "small"}
    assert world.kept.size == {"events": word, FARES.id: word}


@pytest.mark.parametrize("panel", ["", "Weather", "connection:trains",
                                   "account:claude.ai Unknown"])
def test_no_size_is_kept_for_a_panel_there_is_not(world, panel):
    assert world.dashboard.resize(panel, "wide") is False
    assert world.kept.size == {}


def test_a_size_outlives_hiding_and_a_tools_absence(world):
    assert world.dashboard.resize(FARES.id, "tall")
    for shown in (True, False, True):
        assert world.dashboard.show(FARES.id, shown)
        assert world.panel(FARES.id)["size"] == "tall"
    world.tools = []
    assert FARES.id not in world.ids()
    assert world.dashboard.resize(FARES.id, "small") is False
    world.tools = [FARES]
    assert world.panel(FARES.id)["size"] == "tall"


def test_a_size_moves_no_panel_and_an_order_resizes_none(world):
    world.dashboard.arrange(["events", FARES.id, "weather"])
    assert world.dashboard.resize("weather", "tall")
    assert world.ids() == ["events", FARES.id, "weather"]
    world.dashboard.arrange(["weather"])
    assert sizes(world) == {"weather": "tall", "events": "wide",
                            FARES.id: "small"}


class Together(DashboardFile):
    """The real file, whose readers wait until two of them have read."""

    def __init__(self, folder):
        super().__init__(folder)
        self.both = threading.Barrier(2)

    def read(self):
        chosen = super().read()
        self.both.wait(5)
        return chosen


def test_of_two_orders_given_at_once_one_holds_whole_and_no_place_is_lost(
        world, tmp_path):
    kept = DashboardFile(tmp_path)
    kept.show("weather", False)
    kept.arrange(["events", "gone:a", "weather", FARES.id])
    world.dashboard._choices = Together(tmp_path)
    orders = (["weather", FARES.id, "events"], [FARES.id, "events", "weather"])
    done = []
    makers = [threading.Thread(target=lambda order=order: done.append(
        world.dashboard.arrange(order))) for order in orders]
    for maker in makers:
        maker.start()
    for maker in makers:
        maker.join()
    assert done == [True, True]
    chosen = kept.read()
    assert chosen.order in (("weather", FARES.id, "events", "gone:a"),
                            (FARES.id, "events", "gone:a", "weather"))
    assert chosen.shown == {"weather": False}


def test_a_panel_that_cannot_be_filled_says_why_and_stops_no_other(world):
    world.kept.shown[FARES.id] = True
    world.blocks["weather"] = NotFilled("memory_unavailable")
    first, _, last = world.panels()
    assert (first["blocks"], first["failure"]) == ([], "memory_unavailable")
    assert (last["blocks"], last["failure"]) == ([LINE], None)
    assert "reason" not in first and "reason" not in last
    world.blocks["weather"] = NotFilled("conversation_unavailable",
                                        "key_missing")
    [first, *_] = world.panels()
    assert (first["blocks"], first["failure"], first["reason"]) == \
        ([], "conversation_unavailable", "key_missing")
    world.blocks["weather"] = RuntimeError("a sentence of somebody's")
    first = world.panel("weather")
    assert first["failure"] == "failed" and "reason" not in first


def test_blocks_that_do_not_fit_the_definition_are_not_given(world):
    world.blocks["weather"] = [
        {"kind": "text", "text": "two\nlines"}, LINE,
        {"kind": "status", "tone": "good", "text": "No such block here."}]
    assert world.panel("weather")["blocks"] == [LINE]
    [definition, _] = DEFINITIONS.panels
    assert world.fill(definition, None) == Fitted((LINE,), 2)


@pytest.mark.parametrize("source, given", [
    ("own", Fitted((ASKED, LINE), 0)), ("tool", Fitted((LINE,), 1)),
    ("provider", Fitted((LINE,), 1))])
def test_only_the_servers_own_panel_asks_whatever_its_definition_takes(
        world, source, given):
    # A definition as none is read: what reads one refuses it.
    definition = replace(DEFINITIONS.panels[0], source=source, blocks={
        "text": {"text"}, "questions": {"number", "revision", "asks",
                                        "question", "time"}})
    world.blocks["weather"] = [ASKED, LINE]
    assert world.fill(definition, None) == given


def test_a_source_nobody_bound_fails_its_own_panel_alone(world):
    world.kept.shown["events"] = True
    world.dashboard._fill = lambda definition, tool, of_this_read: fill(
        {"own": world.given}, definition, tool, of_this_read)
    assert world.panel("events")["failure"] == "failed"
    assert world.panel("weather")["blocks"] == [LINE]


# How many things wait for the user.


def test_how_many_things_wait_is_the_sources_to_say_and_not_its_blocks(world):
    # As mail would: 34 wait, and it gives two.
    world.kept.shown["events"] = True
    listed = {"kind": "list", "items": [{"title": "One"}, {"title": "Two"}]}
    world.blocks["events"], world.counts["events"] = [listed], 34
    panel = world.panel("events")
    assert (panel["count"], panel["blocks"]) == (34, [listed])
    del world.counts["events"]
    assert world.panel("events")["count"] is None


@pytest.mark.parametrize("given, count, dropped", [
    (1, 1, 0), (34, 34, 0), (None, None, 0), (0, None, 0), (-1, None, 1),
    (2.0, None, 1), (0.0, None, 1), ("3", None, 1), (True, None, 1),
    (False, None, 1), ([3], None, 1)], ids=repr)
def test_a_count_that_is_no_whole_number_is_dropped_alone(world, given,
                                                          count, dropped):
    world.counts["events"] = given
    [_, definition] = DEFINITIONS.panels
    assert world.fill(definition, None) == Fitted((LINE,), dropped, count)
    # And counted with what else was dropped.
    world.blocks["events"] = [LINE, None]
    assert world.fill(definition, None) == \
        Fitted((LINE,), dropped + 1, count)


@pytest.mark.parametrize("given, dropped", [(3, 1), (0, 0), (None, 0)],
                         ids=repr)
def test_a_count_no_definition_asks_for_is_dropped_as_a_field_is(
        world, given, dropped):
    world.counts["weather"] = given
    [definition, _] = DEFINITIONS.panels
    assert world.fill(definition, None) == Fitted((LINE,), dropped, None)
    assert world.panel("weather")["count"] is None


def test_a_panel_hidden_or_not_filled_has_no_count(world):
    world.counts["events"] = 34
    assert world.panel("events")["count"] is None
    world.kept.shown["events"] = True
    assert world.panel("events")["count"] == 34
    world.blocks["events"] = NotFilled("memory_unavailable")
    panel = world.panel("events")
    assert (panel["count"], panel["failure"]) == (None, "memory_unavailable")
    # Nor where why it was not filled has a cause of its own.
    world.blocks["events"] = NotFilled("conversation_unavailable",
                                       "key_missing")
    panel = world.panel("events")
    assert (panel["count"], panel["blocks"], panel["failure"],
            panel["reason"]) == \
        (None, [], "conversation_unavailable", "key_missing")


# The time that what a panel holds is of.


@pytest.mark.parametrize("panel", ["weather", "events", FARES.id])
def test_a_panel_is_of_the_time_its_source_says_and_no_definition_asks(
        world, panel):
    # Of the server's own source, the provider's and a tool's alike.
    world.kept.shown.update({"events": True, FARES.id: True})
    world.times[panel] = AT
    assert {each["id"]: each["as_of"] for each in world.panels()} == {
        "weather": None, "events": None, FARES.id: None, panel: AT}


@pytest.mark.parametrize("given, as_of, dropped", [
    *((given, given, 0) for given in (
        AT, "2026-12-24T01:30:00.123456789Z", "2026-12-24T09:30+08:00",
        # One dated ahead is passed on: nobody here compares a time.
        "9999-12-31T23:59:59-08:00", None)),
    *((given, None, 1) for given in (
        "2026-12-24", "2026-12-24T09:30:00", "2026-02-30T09:30:00+08:00",
        "yesterday", "", 1766539800, 0, False, [AT],
        datetime.fromisoformat(AT)))], ids=repr)
def test_what_is_no_time_with_its_offset_is_dropped_alone(world, given,
                                                          as_of, dropped):
    world.times["events"] = given
    [_, definition] = DEFINITIONS.panels
    assert world.fill(definition, None) == \
        Fitted((LINE,), dropped, None, as_of)
    # And counted with what else was dropped, a count among it, which it
    # costs nothing.
    world.blocks["events"], world.counts["events"] = [LINE, None], 34
    assert world.fill(definition, None) == \
        Fitted((LINE,), dropped + 1, 34, as_of)
    world.counts["events"] = -1
    assert world.fill(definition, None) == \
        Fitted((LINE,), dropped + 2, None, as_of)


def test_a_panel_hidden_or_not_filled_is_of_no_time(world):
    world.times["events"] = AT
    assert world.panel("events")["as_of"] is None
    world.kept.shown["events"] = True
    assert world.panel("events")["as_of"] == AT
    for failure in (NotFilled("memory_unavailable"),
                    NotFilled("conversation_unavailable", "key_missing"),
                    RuntimeError("a sentence of somebody's")):
        world.blocks["events"] = failure
        panel = world.panel("events")
        assert panel["failure"] is not None and panel["as_of"] is None


# The panels that the modules offer.


def offering(world, *definitions):
    """A module that offers these, filled as any panel of world's is."""
    return lambda: (definitions, lambda shown: {SERVER: world.given})


@pytest.fixture
def almanac(world):
    """A module that offers one panel, whose tool is registered."""
    world.tools = [FARES, ALMANAC]
    world.modules = offering(world, TIDES)
    return world


def test_a_modules_panel_stands_after_the_servers_own_and_says_its_own(
        almanac):
    assert almanac.ids() == ["weather", "events", TIDES.id, FARES.id]
    assert almanac.panel(TIDES.id) == {
        "id": "almanac.tides", "title": "Tides", "mark": "tool",
        "lead": None, "size": "wide", "rows": None, "tool": ALMANAC.id,
        "kind": "module", "state": None, "service": "The Almanac",
        "icon": TIDES.icon, "empty": ["No tide today.",
                                      "Ask Lark for another day."],
        "shown": True, "failure": None, "count": None, "as_of": None,
        "blocks": [LINE]}
    assert almanac.filled == [("weather", None), (TIDES.id, ALMANAC)] * 2


def test_what_a_modules_panel_does_not_say_is_absent_and_never_null(almanac):
    without = replace(TIDES, icon=None, empty=None)
    almanac.modules = offering(almanac, without)
    panel = almanac.panel(TIDES.id)
    assert "icon" not in panel and "empty" not in panel
    assert panel["service"] == "The Almanac"


def test_a_module_with_no_panel_of_its_own_has_the_generic_one(almanac):
    almanac.modules = no_modules
    assert almanac.ids() == ["weather", "events", FARES.id, ALMANAC.id]
    panel = almanac.panel(ALMANAC.id)
    assert (panel["kind"], panel["state"], panel["shown"]) == (
        "module", "connected", False)
    assert "service" not in panel


def test_a_modules_kind_is_known_and_no_state_though_nothing_knows_it(
        almanac):
    almanac.tools = []
    panel = almanac.panel(TIDES.id)
    assert (panel["kind"], panel["state"]) == ("module", None)


def test_a_modules_panel_is_hidden_sized_and_moved_as_any_other(almanac):
    assert almanac.dashboard.show(TIDES.id, False) is True
    assert almanac.dashboard.resize(TIDES.id, "tall") is True
    assert almanac.dashboard.arrange([FARES.id, TIDES.id]) is True
    assert almanac.ids() == [FARES.id, TIDES.id, "weather", "events"]
    panel = almanac.panel(TIDES.id)
    assert (panel["shown"], panel["size"], panel["blocks"]) == (
        False, "tall", [])
    # It keeps its place while the module offers none.
    almanac.modules = no_modules
    assert TIDES.id not in almanac.ids()
    assert almanac.dashboard.show(TIDES.id, True) is False


def test_a_modules_panel_stands_where_the_user_put_it_beside_every_other_kind(
        almanac):
    # Beside the server's own, one that a definition gives a tool, and one of
    # each kind of tool by the generic definition, another module's among
    # them.
    trains = [Entry(tool_id(kind, "trains"), kind, "trains", CONNECTED, ())
              for kind in KINDS]
    almanac.tools = [ALMANAC, *trains]
    before = {panel["id"]: panel for panel in almanac.panels()}
    default = ["weather", "events", TIDES.id, *(each.id for each in trains)]
    assert list(before) == default
    assert {panel["kind"] for panel in before.values()} == {None, *KINDS}
    others = [id for id in default if id != TIDES.id]
    for order in (default[::-1], [TIDES.id, *others], [*others, TIDES.id],
                  [*others[4:], TIDES.id, *others[:4]]):
        assert almanac.dashboard.arrange(order) is True
        # Each is the panel it was, but for its place.
        assert almanac.panels() == [before[id] for id in order]


def test_what_was_chosen_for_a_panel_a_module_offers_no_more_is_of_nothing(
        almanac):
    moon = replace(TIDES, id="almanac.moon")
    almanac.modules = offering(almanac, TIDES, moon)
    assert almanac.dashboard.arrange(["events", moon.id, TIDES.id, "weather"])
    assert almanac.dashboard.resize(moon.id, "tall")
    assert almanac.dashboard.show(moon.id, True)
    before = almanac.panels()
    almanac.modules = offering(almanac, TIDES)
    # Every other is the panel it was, and in its place.
    assert almanac.panels() == [panel for panel in before
                                if panel["id"] != moon.id]
    # There is none to choose for, and what was chosen stays.
    assert almanac.dashboard.show(moon.id, False) is False
    assert almanac.dashboard.resize(moon.id, "wide") is False
    assert almanac.dashboard.arrange([moon.id, "weather"]) is False
    assert (almanac.kept.shown, almanac.kept.size, almanac.kept.order) == (
        {moon.id: True}, {moon.id: "tall"},
        ("events", moon.id, TIDES.id, "weather"))
    # So it is the panel it was, after the one it followed, once it is
    # offered again.
    assert almanac.dashboard.arrange(["weather", "events", TIDES.id])
    almanac.modules = offering(almanac, TIDES, moon)
    assert almanac.ids() == ["weather", "events", moon.id, TIDES.id, FARES.id]
    assert almanac.panel(moon.id) == before[1]


def test_the_modules_are_asked_once_for_each_read_and_what_fills_is_its_own(
        almanac):
    reads = []

    def modules():
        reads.append(at := len(reads))
        return (TIDES, replace(TIDES, id="almanac.moon")), lambda shown: {
            SERVER: lambda definition, tool: Given(
                [{"kind": "text", "text": f"Read {at}."}])}
    almanac.modules = modules
    for at in range(2):
        assert [panel["blocks"][0]["text"] for panel in almanac.panels()
                if panel["kind"] == "module"] == [f"Read {at}."] * 2
    assert reads == [0, 1]
    # Of which panel is shown a defined one's own question asks none.
    assert almanac.dashboard.shown("weather") is True
    assert reads == [0, 1]


def test_a_modules_panel_that_cannot_be_read_says_why_and_stops_no_other(
        almanac):
    almanac.blocks[TIDES.id] = NotFilled("service_unavailable", "no_answer")
    panel = almanac.panel(TIDES.id)
    assert (panel["failure"], panel["reason"], panel["blocks"]) == (
        "service_unavailable", "no_answer", [])
    assert "why" not in panel
    almanac.blocks[TIDES.id] = NotFilled(
        "service_unavailable", "store_unavailable", "Its disk is full.")
    panel = almanac.panel(TIDES.id)
    assert (panel["reason"], panel["why"]) == ("store_unavailable",
                                               "Its disk is full.")
    assert almanac.panel("weather")["blocks"] == [LINE]


@pytest.mark.parametrize("why", ["Its disk is full.\nMake room.", "", " ",
                                 "x" * 201, "Full\u202e", 3, ["Full"]],
                         ids=repr)
def test_why_is_said_only_where_it_is_a_line(almanac, why):
    almanac.blocks[TIDES.id] = NotFilled("service_unavailable",
                                         "store_unavailable", why)
    panel = almanac.panel(TIDES.id)
    assert panel["reason"] == "store_unavailable" and "why" not in panel


def test_no_modules_panel_asks_the_user(almanac):
    asking = replace(TIDES, blocks={"text": {"text"}, "questions": {
        "number", "revision", "asks", "question", "time"}})
    almanac.modules = offering(almanac, asking)
    almanac.blocks[TIDES.id] = [ASKED, LINE]
    assert almanac.panel(TIDES.id)["blocks"] == [LINE]


def test_a_modules_read_is_begun_with_what_is_shown_before_any_is_filled(
        almanac):
    """So that all of those are asked for side by side, and no other."""
    begun, moon = [], replace(TIDES, id="almanac.moon")

    def modules():
        def begins(shown):
            begun.append((shown, list(almanac.filled)))
            return {SERVER: almanac.given}
        return (TIDES, moon, replace(TIDES, id="almanac.sun", shown=False)), \
            begins
    almanac.modules = modules
    almanac.kept.shown[TIDES.id] = False
    panels = {panel["id"]: panel["shown"] for panel in almanac.panels()}
    [(shown, filled)] = begun
    assert shown == {id for id, is_shown in panels.items() if is_shown} == {
        "weather", moon.id}
    assert filled == []
    # Neither a choice nor a question of one's own begins any.
    almanac.dashboard.show(moon.id, True)
    almanac.dashboard.arrange([moon.id])
    almanac.dashboard.shown("weather")
    assert len(begun) == 1
