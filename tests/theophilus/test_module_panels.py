"""The modules' panels as the dashboard has them (theophilus.module_panels):
their definitions, from what each module lists, from what it listed before
this start, or from neither; what fills them in one read of the dashboard;
and what a whole dashboard then has of each, and its log. The port is stood in
for, and every name is made up."""

import json
from datetime import date, datetime, timedelta, timezone
from functools import partial

import pytest

from fakes import FakeLog
from module_support import Shown, StandIn, drawn, store_lost
from theophilus import dashboard
from theophilus.dashboard import Dashboard, fill
from theophilus.dashboard_file import DashboardFile
from theophilus.module_panels import SERVICE_UNAVAILABLE, ModulePanels
from theophilus.offered_file import (
    CANNOT_WRITE,
    FILE_NAME,
    LIMIT,
    NOT_PANELS,
    OfferedFile,
)
from theophilus.panel_blocks import Given, NotFilled
from theophilus.panel_definitions import OWN, SERVER, shipped
from theophilus.ports.module_server import KEY_MISSING, NO_ANSWER
from theophilus.ports.panel_server import (
    FAILED,
    MOST_URI,
    REASONS,
    STORE_UNAVAILABLE,
)
from theophilus.recording import Recorder
from theophilus.tool_registry import kind_and_name
from theophilus.whole_file import TOO_LARGE

AT = datetime(2027, 4, 15, 9, 30, tzinfo=timezone(timedelta(hours=8)))
DAY = AT.date()


class Board:
    """The panels of some modules, whose file is in a folder, by a clock and
    an agent's name that a test sets; what was told of them; and the IDs of
    those that the user has hidden."""

    def __init__(self, folder, *servers):
        self.now, self.agent, self.told = AT, "Lark", []
        self.names_read, self.hidden = 0, set()

        def tell(what):
            return lambda told: self.told.append((what, told))
        self.panels = ModulePanels(
            {server.module: server for server in servers},
            OfferedFile(folder, unread=tell("unread"),
                        unkept=lambda reason, error: self.told.append(
                            ("unkept", reason, error and error.errno))),
            clock=lambda: self.now, agent=self.name,
            left_out=tell("left out"), icon_refused=tell("no icon"))

    def name(self):
        self.names_read += 1
        return self.agent

    def read(self):
        """One read of the dashboard: what each panel is, and holds, by its
        ID, or why it could not be filled."""
        definitions, begun = self.panels.offered()
        shown = [each for each in definitions if each.id not in self.hidden]
        sources, found = begun({each.id for each in shown}), {}
        for definition in shown:
            try:
                found[definition.id] = sources[definition.source](
                    definition, None)
            except NotFilled as error:
                found[definition.id] = (error.reason, error.cause, error.why)
        return definitions, found


def whole(board, folder):
    """One read of a whole dashboard, the server's own panels and then those
    of a board: each panel, and what the log has of its filling, by its ID."""
    log = FakeLog()
    panels = Dashboard(
        shipped(kind_and_name), registry=lambda: (), unseen=lambda id: None,
        choices=DashboardFile(folder), modules=board.panels.offered,
        fill=Recorder(log).filling(partial(fill, {
            OWN: lambda definition, tool: Given([])}))).read()["panels"]
    logged = log.named("dashboard", "panel_filled")
    assert log.refused == [] and len(logged) == len(panels)
    return {panel["id"]: panel for panel in panels}, {
        entry.fields["panel"]: entry for entry in logged}


def kept(folder, module):
    """What the file holds of a module, by each panel's name."""
    held = json.loads((folder / FILE_NAME).read_text())["modules"]
    return {panel["name"]: panel for panel in held[module.id]}


@pytest.fixture
def almanac():
    """A module with two panels, each with a thing on the day."""
    made = StandIn(Shown(), Shown())
    for panel in made.offers:
        panel.holds(DAY, f"High {drawn()}")
    return made


def test_a_modules_panels_are_what_it_lists_filled_for_today(
        almanac, tmp_path):
    board = Board(tmp_path, almanac)
    definitions, found = board.read()
    first, other = almanac.offers
    assert [(each.id, each.title, each.tool, each.service, each.source)
            for each in definitions] == [
        (almanac.board_id(panel), panel.title, f"module:{almanac.module.id}",
         almanac.module.title, SERVER) for panel in (first, other)]
    assert found == {almanac.board_id(panel): Given(tuple(panel.of(DAY)))
                     for panel in (first, other)}
    assert almanac.asked == [(first.id, DAY), (other.id, DAY)]
    assert board.told == []


def test_a_list_that_is_another_is_taken_at_the_next_read(almanac, tmp_path):
    board = Board(tmp_path, almanac)
    board.read()
    almanac.offers = [almanac.offers[1], Shown()]
    assert [each.id for each in board.read()[0]] == [
        almanac.board_id(panel) for panel in almanac.offers]
    almanac.offers = []
    assert board.read() == ((), {})


def test_after_a_restart_with_the_module_down_its_panels_stand_and_say_why(
        almanac, tmp_path):
    before, _ = Board(tmp_path, almanac).read()
    almanac.listed, almanac.missed = False, NO_ANSWER
    board = Board(tmp_path, almanac)
    after, found = board.read()
    assert after == before
    assert found == {each.id: (SERVICE_UNAVAILABLE, NO_ANSWER, None)
                     for each in before}
    # What it lists once it is back takes their place.
    almanac.listed, almanac.missed = True, None
    almanac.offers = almanac.offers[:1]
    assert [each.id for each in board.read()[0]] == [before[0].id]


def test_what_is_kept_is_what_was_offered_and_nothing_of_what_one_holds(
        almanac, tmp_path):
    board = Board(tmp_path, almanac)
    board.read()
    text = (tmp_path / FILE_NAME).read_text()
    first, other = almanac.offers
    assert json.loads(text)["modules"] == {almanac.module.id: [
        {"uri": panel.uri, "name": panel.id, "title": panel.title,
         "icon": panel.icon, "says": panel.says}
        for panel in (first, other)]}
    held = [block["groups"][0]["items"][0]["title"]
            for panel in (first, other) for block in panel.of(DAY)]
    assert len(held) == 2 and not any(title in text for title in held)
    assert board.agent not in text


def test_a_list_is_kept_as_it_is_taken_in_with_no_read_of_the_dashboard(
        almanac, tmp_path):
    board = Board(tmp_path, almanac)
    assert not (tmp_path / FILE_NAME).exists()
    board.panels.take_in()
    almanac.listed = False
    assert len(Board(tmp_path, almanac).read()[0]) == 2
    assert almanac.asked == [(panel.id, DAY) for panel in almanac.offers]


def test_a_module_that_is_no_longer_listed_leaves_the_file(
        almanac, tmp_path):
    other = StandIn(Shown())
    Board(tmp_path, almanac, other).read()
    # Each has its own there.
    for each in (almanac, other):
        assert kept(tmp_path, each.module).keys() == {
            panel.id for panel in each.offers}
    almanac.listed = False
    Board(tmp_path, almanac)
    assert json.loads((tmp_path / FILE_NAME).read_text())["modules"].keys() \
        == {almanac.module.id}
    Board(tmp_path)
    assert json.loads((tmp_path / FILE_NAME).read_text())["modules"] == {}


def test_with_no_module_there_is_no_panel_and_no_file(tmp_path):
    board = Board(tmp_path)
    assert board.read() == ((), {})
    assert list(tmp_path.iterdir()) == []
    assert (board.told, board.names_read) == ([], 0)


def test_a_file_that_cannot_be_read_counts_as_none_and_is_told_once(
        almanac, tmp_path):
    (tmp_path / FILE_NAME).write_text("{")
    almanac.listed, almanac.missed = False, NO_ANSWER
    board = Board(tmp_path, almanac)
    [definition] = board.read()[0]
    assert definition.id == f"module:{almanac.module.id}"
    board.read()
    assert board.told == [("unread", NOT_PANELS)]


@pytest.mark.parametrize("missed", [reason for reason in REASONS
                                    if reason != KEY_MISSING])
def test_a_module_never_reached_has_one_panel_which_says_why(
        almanac, tmp_path, missed):
    almanac.listed, almanac.missed = False, missed
    board = Board(tmp_path, almanac)
    [definition], found = board.read()
    id = f"module:{almanac.module.id}"
    assert (definition.id, definition.tool, definition.title,
            definition.size, definition.shown) == (
        id, id, almanac.module.title, "small", True)
    assert found == {id: (FAILED, None, None) if missed == FAILED else
                     (SERVICE_UNAVAILABLE, missed, None)}
    # Nothing was asked for it, and it goes with the first list.
    assert almanac.asked == []
    almanac.listed, almanac.missed = True, None
    assert id not in [each.id for each in board.read()[0]]


def test_one_that_gave_no_key_of_the_hosts_has_none(almanac, tmp_path):
    almanac.listed, almanac.missed = False, KEY_MISSING
    assert Board(tmp_path, almanac).read() == ((), {})


def test_of_two_modules_the_one_that_is_down_stands_in_its_own_place(
        almanac, tmp_path):
    down = StandIn(Shown(), listed=False)
    definitions, found = Board(tmp_path, down, almanac).read()
    assert [each.id for each in definitions] == [
        f"module:{down.module.id}",
        *(almanac.board_id(panel) for panel in almanac.offers)]
    reasons = list(found.values())
    assert reasons[0] == (SERVICE_UNAVAILABLE, NO_ANSWER, None)
    assert all(isinstance(each, Given) for each in reasons[1:])


@pytest.mark.parametrize("missed", REASONS)
def test_one_that_cannot_be_read_is_asked_for_each_of_its_panels(
        almanac, tmp_path, missed):
    """So that each of them is known to be so, and is read again by itself."""
    almanac.missed = missed
    _, found = Board(tmp_path, almanac).read()
    assert set(found.values()) == {
        (FAILED, None, None) if missed == FAILED else
        (SERVICE_UNAVAILABLE, missed, None)}
    assert len(almanac.asked) == 2


def test_why_a_store_cannot_be_used_is_said_in_the_modules_own_words(
        almanac, tmp_path):
    almanac.missed = STORE_UNAVAILABLE
    almanac.why = store_lost().message
    _, found = Board(tmp_path, almanac).read()
    assert set(found.values()) == {(
        SERVICE_UNAVAILABLE, STORE_UNAVAILABLE,
        "Its key file is missing. Put it back.")}


def test_a_fault_of_a_modules_is_any_panels_own_failure():
    assert FAILED == dashboard.FAILED


@pytest.mark.parametrize("hour, minute, day", [
    (23, 59, date(2027, 4, 15)), (0, 0, date(2027, 4, 15))])
def test_today_is_by_the_clock_that_is_given(almanac, tmp_path, hour, minute,
                                             day):
    board = Board(tmp_path, almanac)
    board.now = AT.replace(hour=hour, minute=minute)
    board.read()
    board.now += timedelta(minutes=1) if hour else -timedelta(minutes=1)
    board.read()
    other = date(2027, 4, 16 if hour else 14)
    assert [asked for _, asked in almanac.asked] == [day] * 2 + [other] * 2


def test_one_read_of_the_dashboard_is_of_one_day(almanac, tmp_path):
    board = Board(tmp_path, almanac)
    board.now = AT.replace(hour=23, minute=59)
    definitions, begun = board.panels.offered()
    board.now += timedelta(minutes=5)
    sources = begun({definition.id for definition in definitions})
    for definition in definitions:
        sources[SERVER](definition, None)
    assert [asked for _, asked in almanac.asked] == [DAY, DAY]


@pytest.mark.parametrize("agent, said", [
    ("Lark", "Lark"), (None, "the agent"), ("Two\nlines", "Two lines")])
def test_the_agents_name_is_in_what_a_panel_says_while_it_holds_nothing(
        almanac, tmp_path, agent, said):
    board = Board(tmp_path, almanac)
    board.agent = agent
    definitions, _ = board.read()
    assert [each.empty for each in definitions] == [
        tuple(line.replace("{agent}", said) for line in panel.says["empty"])
        for panel in almanac.offers]
    # It is read once for each read, and one that is changed is said.
    board.agent = "Wren"
    assert "Wren" in board.read()[0][0].empty[1]
    assert board.names_read == 2


def test_a_name_that_is_too_long_for_the_line_is_cut_with_it(
        almanac, tmp_path):
    board = Board(tmp_path, almanac)
    board.agent = "x" * 300
    line = board.read()[0][0].empty[1]
    assert (len(line), line[-1]) == (200, "…")


# What is left out.


def test_a_definition_that_is_none_is_left_out_by_itself_and_told_once(
        almanac, tmp_path):
    first, other = almanac.offers
    del first.says["day"]
    board = Board(tmp_path, almanac)
    for _ in range(3):
        definitions, found = board.read()
        assert [each.id for each in definitions] == [almanac.board_id(other)]
    assert board.told == [("left out", almanac.board_id(first))]
    # It is told again only of another list.
    other.title = "Another"
    board.read()
    assert board.told == [("left out", almanac.board_id(first))] * 2


def test_a_module_of_which_every_one_is_left_out_offers_none(
        almanac, tmp_path):
    for panel in almanac.offers:
        panel.says["count"] = True
    assert Board(tmp_path, almanac).read() == ((), {})


def test_the_second_of_two_of_one_id_is_left_out(almanac, tmp_path):
    first, other = almanac.offers
    other.id = first.id
    board = Board(tmp_path, almanac)
    [definition], found = board.read()
    assert definition.title == first.title
    assert found == {definition.id: Given(tuple(first.of(DAY)))}
    assert board.told == [("left out", definition.id)]


def test_so_it_is_of_two_modules(almanac, tmp_path):
    first, other = StandIn(Shown()), StandIn(Shown())
    first.module = type(first.module)("a", "A", "", "")
    first.offers[0].id = "b.c"
    other.module = type(first.module)("a.b", "B", "", "")
    other.offers[0].id = "c"
    board = Board(tmp_path, first, other)
    [definition], _ = board.read()
    assert (definition.id, definition.service) == ("a.b.c", "A")
    assert board.told == [("left out", "a.b.c")]


def test_an_icon_that_is_refused_is_told_and_its_panel_stands_without(
        almanac, tmp_path):
    first, other = almanac.offers
    first.icon = "https://x.example/tides.svg"
    board = Board(tmp_path, almanac)
    for _ in range(2):
        definitions, _ = board.read()
        assert [each.icon is None for each in definitions] == [True, False]
    assert board.told == [("no icon", almanac.board_id(first))]


def test_one_with_no_icon_is_told_nothing_of(almanac, tmp_path):
    for panel in almanac.offers:
        panel.icon = None
    board = Board(tmp_path, almanac)
    assert [each.icon for each in board.read()[0]] == [None, None]
    assert board.told == []


def test_a_file_that_cannot_be_written_is_told_and_stops_nothing(
        almanac, tmp_path):
    tmp_path.chmod(0o500)
    try:
        board = Board(tmp_path, almanac)
        for _ in range(3):
            assert len(board.read()[1]) == 2
    finally:
        tmp_path.chmod(0o700)
    assert board.told == [("unkept", CANNOT_WRITE, 13)]


# What of an offer is kept.


def test_what_is_refused_takes_no_room_in_the_file(almanac, tmp_path):
    """So that a panel that is none costs the others nothing after a
    restart."""
    first, other = almanac.offers
    first.says["day"] = "x" * 3_000_000
    other.icon = "data:image/svg+xml;base64," + "A" * 3_000_000
    board = Board(tmp_path, almanac)
    assert [each.id for each in board.read()[0]] == [almanac.board_id(other)]
    assert board.told == [("left out", almanac.board_id(first)),
                          ("no icon", almanac.board_id(other))]
    assert kept(tmp_path, almanac.module) == {other.id: {
        "uri": other.uri, "name": other.id, "title": other.title,
        "icon": None, "says": other.says}}
    almanac.listed = False
    again = Board(tmp_path, almanac)
    assert [each.id for each in again.read()[0]] == [almanac.board_id(other)]
    assert again.told == []


def test_one_whose_panels_take_more_than_the_file_may_is_told_of(
        almanac, tmp_path):
    first, other = almanac.offers
    board = Board(tmp_path, almanac)
    board.read()
    before = (tmp_path / FILE_NAME).read_text()
    first.says["blocks"] = {"schedule": [
        *first.says["blocks"]["schedule"], *["done"] * (LIMIT // 10)]}
    assert len(board.read()[1]) == 2
    assert board.told == [("unkept", TOO_LARGE, None)]
    assert (tmp_path / FILE_NAME).read_text() == before


@pytest.mark.parametrize("more", [0, 1])
def test_an_address_has_a_most_and_one_past_it_leaves_its_panel_out(
        almanac, tmp_path, more):
    first, other = almanac.offers
    first.uri = first.uri.ljust(MOST_URI - 1, "x") + "é" * more + "x" * (
        1 - more)
    board = Board(tmp_path, almanac)
    assert [each.id for each in board.read()[0]] == [
        almanac.board_id(panel) for panel in (first, other)[more:]]
    assert board.told == [("left out", almanac.board_id(first))] * more
    assert kept(tmp_path, almanac.module).keys() == {
        panel.id for panel in (first, other)[more:]}


def test_how_many_stand_is_how_many_are_kept(almanac, tmp_path):
    """Of one module's own, and of none that is refused for whatever it is."""
    long, none, first, second, other = almanac.offers = [
        Shown() for _ in range(5)]
    long.uri += "x" * MOST_URI
    del none.says["day"]
    second.id = first.id
    other.icon = "https://x.example/tides.svg"
    beside = StandIn(Shown())
    board = Board(tmp_path, almanac, beside)
    board.panels.take_in()
    assert board.panels.standing(almanac.module) == 2 == len(
        kept(tmp_path, almanac.module))
    assert board.panels.standing(beside.module) == 1


def test_an_address_of_half_a_character_is_read_as_any_other(
        almanac, tmp_path):
    almanac.offers[0].uri += "\ud83d"
    assert len(Board(tmp_path, almanac).read()[1]) == 2


# Side by side.


class Seconds:
    """A clock that only a wait moves: takes gives how a panel is waited for
    that answers so many seconds after it was asked for, with a reason or with
    none."""

    def __init__(self):
        self.now = 0

    def takes(self, seconds, missed=None):
        ends = self.now + seconds

        def waited_for():
            self.now = max(self.now, ends)
            return missed
        return waited_for


def test_five_of_half_a_second_each_take_half_a_second(almanac, tmp_path):
    almanac.offers, clock = [Shown() for _ in range(5)], Seconds()
    almanac.takes = lambda panel: clock.takes(0.5)
    _, found = Board(tmp_path, almanac).read()
    assert len(found) == 5
    assert all(isinstance(each, Given) for each in found.values())
    assert clock.now == 0.5


@pytest.mark.parametrize("at", [0, 1, 2])
def test_one_that_hangs_costs_those_beside_it_nothing(
        almanac, tmp_path, at):
    almanac.offers, clock = [Shown() for _ in range(3)], Seconds()
    hangs = almanac.offers[at]
    almanac.takes = lambda panel: clock.takes(2, NO_ANSWER) \
        if panel is hangs else clock.takes(0.1)
    _, found = Board(tmp_path, almanac).read()
    assert {id: isinstance(each, Given) for id, each in found.items()} == {
        almanac.board_id(panel): panel is not hangs
        for panel in almanac.offers}
    assert found[almanac.board_id(hangs)] == (
        SERVICE_UNAVAILABLE, NO_ANSWER, None)
    assert clock.now == 2


def test_two_modules_that_hang_hold_a_read_up_as_long_as_one(
        almanac, tmp_path):
    other, clock = StandIn(Shown()), Seconds()
    almanac.takes = other.takes = lambda panel: clock.takes(2, NO_ANSWER)
    _, found = Board(tmp_path, almanac, other).read()
    assert set(found.values()) == {(SERVICE_UNAVAILABLE, NO_ANSWER, None)}
    assert (len(found), clock.now) == (3, 2)


def test_one_that_is_hidden_is_not_asked_for(almanac, tmp_path):
    first, other = almanac.offers
    board = Board(tmp_path, almanac)
    board.hidden = {almanac.board_id(first)}
    assert board.read()[1].keys() == {almanac.board_id(other)}
    assert almanac.asked == [(other.id, DAY)]


@pytest.mark.parametrize("as_it_begins", [True, False],
                         ids=["as it begins", "as its answer is taken"])
def test_a_read_that_raises_costs_its_own_panel_alone(
        almanac, tmp_path, as_it_begins):
    """Whatever it raises, and whenever: the server's own panels, the other
    of its module and another module's are filled as if it had not."""
    first, other = almanac.offers
    beside = StandIn(Shown())
    beside.offers[0].holds(DAY, "High tide")

    def raises():
        raise RuntimeError("a fault of the code")

    def takes(panel):
        if panel is first:
            return raises() if as_it_begins else raises
        return lambda: None
    almanac.takes = takes
    panels, logged = whole(Board(tmp_path, almanac, beside), tmp_path)
    broken = almanac.board_id(first)
    failed, entry = panels.pop(broken), logged.pop(broken)
    assert (failed["failure"], failed["blocks"]) == (FAILED, [])
    assert "reason" not in failed
    assert (entry.level, entry.outcome) == ("error", "RuntimeError")
    assert entry.fields["trace"].endswith(" in raises")
    # How long it took nobody has said.
    assert entry.duration_ms is None
    # The others are the server's own and the two that are well.
    assert {id: panel["blocks"] for id, panel in panels.items()} == {
        **{each.id: [] for each in shipped(kind_and_name).panels},
        almanac.board_id(other): other.of(DAY),
        beside.board_id(beside.offers[0]): beside.offers[0].of(DAY)}
    assert {panel["failure"] for panel in panels.values()} == {None}
    assert {entry.outcome for entry in logged.values()} == {"ok"}


def raising(*given):
    raise RuntimeError("a fault of the code")


def test_a_module_whose_list_raises_costs_no_other_anything(
        almanac, tmp_path):
    """Whatever it raises: that module says that it failed, and the server's
    own panels and another module's are filled as if it had not."""
    broken = StandIn(Shown())
    broken.panels = raising
    panels, logged = whole(Board(tmp_path, broken, almanac), tmp_path)
    id = f"module:{broken.module.id}"
    failed, entry = panels.pop(id), logged.pop(id)
    assert (failed["title"], failed["failure"], failed["blocks"]) == (
        broken.module.title, FAILED, [])
    assert "reason" not in failed
    assert (entry.level, entry.outcome) == ("error", "RuntimeError")
    assert entry.fields["trace"].endswith(" in raising")
    assert {id: panel["blocks"] for id, panel in panels.items()} == {
        **{each.id: [] for each in shipped(kind_and_name).panels},
        **{almanac.board_id(panel): panel.of(DAY)
           for panel in almanac.offers}}
    assert {panel["failure"] for panel in panels.values()} == {None}
    assert {entry.outcome for entry in logged.values()} == {"ok"}


def test_what_was_listed_before_its_list_raises_stands_and_is_filled(
        almanac, tmp_path):
    """As it does while its module cannot be reached; and what another module
    lists meanwhile is taken in."""
    other = StandIn(Shown())
    board = Board(tmp_path, almanac, other)
    before, found = board.read()
    almanac.panels = raising
    assert board.read() == (before, found)
    other.offers = []
    assert board.panels.take_in() == {}
    assert [each.id for each in board.read()[0]] == [
        almanac.board_id(panel) for panel in almanac.offers]


# How long each took.


@pytest.mark.parametrize("fails", [STORE_UNAVAILABLE, FAILED])
def test_each_is_logged_with_the_time_that_it_took_itself(
        almanac, tmp_path, fails):
    """As its server says it, and not with how much longer the dashboard
    waited for it once the one before it was done."""
    five = [(0.5, None), (2.0, NO_ANSWER), (0.0, fails), (2.0004, NO_ANSWER),
            (1.0, None)]
    almanac.offers = [Shown() for _ in five]
    each = dict(zip((panel.id for panel in almanac.offers), five))
    almanac.took = {id: took for id, (took, _) in each.items()}
    almanac.takes = lambda panel: lambda: each[panel.id][1]
    _, logged = whole(Board(tmp_path, almanac), tmp_path)
    entries = [logged[almanac.board_id(panel)] for panel in almanac.offers]
    assert [(entry.duration_ms, entry.fields.get(
        "cause", entry.fields.get("reason"))) for entry in entries] == [
        (500, None), (2000, NO_ANSWER), (0, fails), (2000, NO_ANSWER),
        (1000, None)]


def test_one_that_was_not_asked_for_is_logged_with_no_time(
        almanac, tmp_path):
    """As the one that says why of a module that was never reached; while one
    of the server's own is asked for as it is filled, and has that."""
    almanac.listed = False
    _, logged = whole(Board(tmp_path, almanac), tmp_path)
    entry = logged.pop(f"module:{almanac.module.id}")
    assert (entry.fields["cause"], entry.duration_ms) == (NO_ANSWER, None)
    assert logged and all(entry.duration_ms is not None
                          for entry in logged.values())
