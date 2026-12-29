"""A tool nobody has heard of has a panel like any other's: a definition, a
tool and a source all made up here, with an ID and a title drawn at random,
give a panel that is read off the wire whole, with its mark, its lead, its
size, its rows, where its tool comes from, how many things in it wait for
the user, the time it is of, and its blocks, of every kind between two such
panels, since there are more kinds than one panel has blocks; a tool with no
definition has the generic one; and a module nobody has heard of has the
panels that it offers, beside those that ship, which are as they were. And no
part of the dashboard names a panel that ships, nor does what reads and hears
a message's quotes of their things, nor what passes those on, the route of a
message and the Chat turn, with what they call in their own module and in
those it takes from, as far as called() follows that; and the join passes on a
panel's mark, its lead and its rows and reads none of them, and gives its
definition's size where the user has chosen none and reads it for nothing
else, so that none is drawn, filled or ordered by a case of its own.

A panel is found by its ID or its title, as a word in any string of the code,
and by what is read of a quote. A name put together from pieces of which none
is a name is not found, nor one given by its letters' codes, nor a panel told
by its position. Whoever writes one of those means to."""

import ast
import functools
import re
import secrets
from datetime import datetime
from functools import partial

import pytest

from module_support import Shown, StandIn, icon_of
from test_api_server import World
from test_boundaries import KNOWN
from theophilus.dashboard import Dashboard, fill, no_modules
from theophilus.dashboard_file import DashboardFile
from theophilus.module_panels import ModulePanels
from theophilus.offered_file import OfferedFile
from theophilus.panel_blocks import KINDS as BLOCK_KINDS
from theophilus.panel_blocks import Given
from theophilus.panel_definitions import (
    LEADS,
    MARKS,
    SIZES,
    definitions_of,
    shipped,
)
from theophilus.tool_registry import (
    CONNECTED,
    CONNECTION,
    KINDS,
    MODULE,
    NEEDS_SIGN_IN,
    Entry,
    Tool,
    kind_and_name,
    tool_id,
)

AT = "2026-12-24T09:30:00+08:00"

# One of every kind of block, with every field it has: those of a panel with a
# list, and those of another.
BLOCKS = [
    {"kind": "list", "items": [
        {"title": "Pier 7", "note": "The night ferry", "detail": "Seat 12",
         "time": AT, "until": "2026-12-24", "file": "trips/pier 7.png",
         "media_type": "image/png", "bytes": 0,
         "picture": "trips/pier 7.png",
         "changed": "2026-12-24T01:12:44.123456789+00:00", "tone": "wrong"},
        {"title": "Pier 8", "file": "trips/pier 8.tiff",
         "refused": "unsupported_type"},
        {"title": "Pier 9"}]},
    {"kind": "status", "tone": "waiting", "text": "Boarding",
     "note": "Leaves at", "time": AT},
    {"kind": "meter", "label": "Seats taken", "share": 0.42},
    {"kind": "pairs", "pairs": [{"name": "Gate", "value": "4"},
                                {"name": "Opens", "time": AT}]},
    {"kind": "questions", "items": [
        {"number": 7, "revision": 3, "asks": "review",
         "question": "Is this the pier?", "suggestion": "Yes",
         "why": "It is the only one with a light.",
         "file": "trips/pier 7.png", "file_name": "pier 7.png",
         "media_type": "image/png", "bytes": 48213,
         "picture": "trips/pier 7.png",
         "changed": "2026-12-24T01:12:44.123456789+00:00",
         "time": AT, "answered": True}]},
    {"kind": "text", "text": "No delay is known of."}]
OTHERS = [
    {"kind": "schedule", "day": "2026-12-24", "total": 60, "groups": [
        {"items": [
            {"number": 12, "title": "Boat show",
             "time": "2026-12-23T10:00+08:00",
             "until": "2026-12-26T18:00+08:00"},
            {"number": 3, "title": "The night ferry", "time": AT,
             "until": "2026-12-24T10:15:00+08:00", "done": True}]},
        {"title": "No time set", "items": [
            {"number": 8, "title": "Pack a torch", "time": "2026-12-24"}]}]}]
TAKEN = {"list": ["title", "note", "detail", "time", "until", "file",
                  "media_type", "bytes", "picture", "changed", "refused",
                  "tone"],
         "status": ["tone", "text", "note", "time"],
         "meter": ["label", "share"], "pairs": ["name", "value", "time"],
         "questions": ["number", "revision", "asks", "question",
                       "suggestion", "why", "file", "file_name",
                       "media_type", "bytes", "picture", "changed", "time",
                       "answered"],
         "text": ["text"],
         "schedule": ["number", "title", "time", "until", "done"]}


def drawn():
    """A word that nobody has said."""
    return f"x{secrets.token_hex(6)}"


@pytest.mark.parametrize("told", [
    *({"lead": lead} for lead in (None, *LEADS)),
    *({"mark": mark} for mark in MARKS),
    *({"size": size, "rows": rows, "count": count} for size in SIZES
      for rows, count in ((None, None), (4, None), (None, 1), (4, 34))),
    *({"kind": kind} for kind in KINDS), {"as_of": AT}], ids=repr)
def test_a_tool_nobody_has_heard_of_is_read_off_the_wire_whole(tmp_path,
                                                               told):
    told = {"lead": "title", "mark": "calendar", "size": "wide",
            "rows": None, "kind": CONNECTION, "count": None, "as_of": None,
            **told}
    # Only a panel with a list has a lead.
    panels = [{"id": drawn(), "title": f"{drawn()} {drawn()}", **each,
               "tool": tool_id(told["kind"], drawn())} for each in (
        {**told, "blocks": BLOCKS if told["lead"] else BLOCKS[1:]},
        {**told, "lead": None, "blocks": OTHERS})]
    held = {panel["id"]: panel["blocks"] for panel in panels}
    assert {block["kind"] for block in BLOCKS + OTHERS} == set(BLOCK_KINDS)
    asked = []

    def source(definition, entry):
        asked.append((definition.id, entry))
        return Given(held[definition.id], told["count"], told["as_of"])

    entries = [Entry(panel["tool"], told["kind"], drawn(), NEEDS_SIGN_IN)
               for panel in panels]
    definitions = definitions_of({
        "panels": [{
            "id": panel["id"], "title": panel["title"], "mark": told["mark"],
            "size": told["size"], "source": "own",
            "shown": True, "tool": panel["tool"], "blocks": {
                block["kind"]: TAKEN[block["kind"]]
                for block in panel["blocks"]},
            **{key: panel[key] for key in ("lead", "rows") if panel[key]},
            **({"count": True} if told["count"] else {})}
            for panel in panels],
        "tool": {"mark": "tool", "size": "small", "source": "tool",
                 "shown": False, "blocks": {"text": ["text"]}}},
        kind_and_name)
    world = World([], dashboard=Dashboard(
        definitions, registry=lambda: entries, unseen=lambda id: None,
        choices=DashboardFile(tmp_path), modules=no_modules,
        fill=partial(fill, {"own": source})))
    try:
        status, _, body = world.request("GET", "/api/dashboard")
    finally:
        world.server.stop()
    assert (status, body) == (200, {"panels": [{
        **panel, "state": "needs sign-in", "shown": True, "failure": None}
        for panel in panels]})
    assert asked == list(zip(held, entries, strict=True))


def test_one_with_no_definition_has_the_generic_panel_and_can_be_first(
        tmp_path):
    id, title, line = f"connection:{drawn()}", drawn(), f"{drawn()} tools"
    entry = Entry(id, CONNECTION, title, CONNECTED, (Tool("a", "b"),))
    world = World([], dashboard=Dashboard(
        shipped(kind_and_name), registry=lambda: [entry],
        unseen=lambda id: None,
        choices=DashboardFile(tmp_path), modules=no_modules,
        fill=partial(fill, {
            "own": lambda definition, tool: Given([]),
            "tool": lambda definition, tool: Given([{"kind": "text",
                                                     "text": line}])})))
    try:
        assert world.request("PUT", f"/api/dashboard/{id}",
                             {"shown": True})[0] == 200
        status, _, body = world.request("PUT", "/api/dashboard",
                                        {"order": [id]})
    finally:
        world.server.stop()
    assert status == 200
    assert body["panels"][0] == {
        "id": id, "title": title, "mark": "tool", "lead": None,
        "size": "small", "rows": None, "tool": id, "kind": "connection",
        "state": "connected", "shown": True, "failure": None, "count": None,
        "as_of": None, "blocks": [{"kind": "text", "text": line}]}


@pytest.mark.parametrize("size", SIZES)
def test_one_given_another_size_over_the_wire_is_read_with_it(tmp_path,
                                                              size):
    id, title = f"connection:{drawn()}", drawn()
    entry = Entry(id, CONNECTION, title, CONNECTED, (Tool("a", "b"),))
    world = World([], dashboard=Dashboard(
        shipped(kind_and_name), registry=lambda: [entry],
        unseen=lambda id: None, choices=DashboardFile(tmp_path),
        modules=no_modules,
        fill=partial(fill, {"own": lambda definition, tool: Given([]),
                            "tool": lambda definition, tool: Given([])})))
    try:
        before = world.request("GET", "/api/dashboard")[2]["panels"]
        status, _, body = world.request("PUT", f"/api/dashboard/{id}",
                                        {"size": size})
        after = world.request("GET", "/api/dashboard")[2]
    finally:
        world.server.stop()
    assert status == 200 and body == after
    assert (before[-1]["id"], before[-1]["size"]) == (id, "small")
    assert after["panels"] == [*before[:-1], {**before[-1], "size": size}]


@pytest.mark.parametrize("offers", [True, False],
                         ids=["with a module", "with none"])
def test_a_panel_of_a_module_nobody_has_heard_of_is_read_off_the_wire_whole(
        tmp_path, offers):
    """With a day in rows, beside those that ship, which are as they are with
    no module; and with none there is no panel of one."""
    at = datetime.fromisoformat(AT)
    panel = Shown()
    almanac = StandIn(panel)
    blocks = panel.holds(at.date(), *OTHERS[0]["groups"][0]["items"],
                         {"number": 8, "title": drawn(),
                          "time": "2026-12-24"})
    modules = ModulePanels(
        {almanac.module: almanac} if offers else {},
        OfferedFile(tmp_path, unread=pytest.fail, unkept=pytest.fail),
        clock=lambda: at, agent=lambda: "Lark", left_out=pytest.fail,
        icon_refused=pytest.fail)
    entry = Entry(f"module:{almanac.module.id}", MODULE,
                  almanac.module.title, CONNECTED, ())
    definitions = shipped(kind_and_name)
    world = World([], dashboard=Dashboard(
        definitions, registry=lambda: [entry], unseen=lambda id: None,
        choices=DashboardFile(tmp_path), modules=modules.offered,
        fill=partial(fill, {"own": lambda definition, tool: Given(
            [{"kind": "text", "text": definition.id}])})))
    try:
        status, _, body = world.request("GET", "/api/dashboard")
    finally:
        world.server.stop()
    *others, last = body["panels"]
    assert status == 200 and others == [{
        "id": each.id, "title": each.title, "mark": each.mark,
        "lead": each.lead, "size": each.size, "rows": each.rows,
        "tool": None, "kind": None, "state": None, "shown": True,
        "failure": None, "count": None, "as_of": None,
        "blocks": [{"kind": "text", "text": each.id}]
        if "text" in each.blocks else []} for each in definitions.panels]
    assert last == ({
        "id": almanac.board_id(panel), "title": panel.title, "mark": "tool",
        "lead": None, "size": "wide", "rows": 3, "tool": entry.id,
        "kind": "module", "state": None, "service": almanac.module.title,
        "icon": icon_of(panel.shape, fill="none", stroke="#000", **{
            "stroke-width": "1.75", "stroke-linecap": "round",
            "stroke-linejoin": "round"}),
        "empty": [line.replace("{agent}", "Lark")
                  for line in panel.says["empty"]],
        "shown": True, "failure": None, "count": None, "as_of": None,
        "blocks": blocks} if offers else {
        "id": entry.id, "title": entry.title, "mark": "tool", "lead": None,
        "size": "small", "rows": None, "tool": entry.id, "kind": "module",
        "state": "connected", "shown": False, "failure": None, "count": None,
        "as_of": None, "blocks": []})


# No panel is named in the code.


def words(source, table=None):
    """Every string in source's code, its comments and its docstrings, which
    are no code, left out; and what is assigned to table, if that is given,
    left out too."""
    tree = ast.parse(source)
    told = {id(node.body[0].value) for node in ast.walk(tree)
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef))
            and isinstance(node.body[0], ast.Expr)}
    left = {id(each) for node in tree.body if isinstance(node, ast.Assign)
            and [ast.unparse(target) for target in node.targets] == [table]
            for each in ast.walk(node)}
    return [node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
            and id(node) not in told | left]


def named(source, table=None):
    """The IDs and the titles of the panels that ship that source's code
    holds, as words, in any case."""
    names = {name.casefold() for panel in shipped(kind_and_name).panels
             for name in (panel.id, panel.title)}
    return sorted({name for name in names for word in words(source, table)
                   if re.search(rf"\b{re.escape(name)}\b", word.casefold())})


@pytest.mark.parametrize("module, table", [
    ("dashboard", None), ("panel_blocks", None), ("quotes", None),
    ("module_panels", None), ("offered_file", None), ("panel_icon", None),
    ("ports.panel_server", None), ("adapters.outbound.mcp_modules", None),
    ("panel_definitions", "MARKS")])
def test_no_part_names_a_panel_that_ships_but_in_the_table_of_marks(module,
                                                                    table):
    source = KNOWN[f"theophilus.{module}"].read_text(encoding="utf-8")
    assert named(source, table) == []
    # A case of one panel's own would be found.
    for case in ('if definition.id == "memory": pass',
                 'WIDE = {"usage": 2}', 'title = f"{at} Recent files"'):
        assert named(f"{source}\n{case}\n", table) != []


# What is given a message's quotes and passes them on, by its module and the
# function that they come to first: the route of a message, and the Chat
# turn; each with the words of its code, and of what it calls, that are a
# panel's name too, of which none is of a panel: a message's own files, and
# the memory that keeps it.
GIVEN_QUOTES = {
    "theophilus.adapters.inbound.api_server": ("_send_message", ["files"]),
    "theophilus.use_cases.chat_turn": ("chat_turn", ["files", "memory"])}
# What of a quote says which panel it is of, and whether that one's things
# have a revision.
OF_A_QUOTE = ("panel", "revision")

# Every module of the package as it stands, by its name; and the one that says
# what a quote is, which reads whose each is, and is held by itself above.
SOURCES = {name: path.read_text(encoding="utf-8")
           for name, path in KNOWN.items()}
OF_QUOTES = "theophilus.quotes"


@functools.cache
def parts_of(source):
    """What a module holds, by name, from its source: its functions and its
    methods, a class being what makes one; and what it takes from another,
    each with the module it is in and the name it has there."""
    tree = ast.parse(source)
    made = {node.name: [each for each in node.body
                        if getattr(each, "name", None) == "__init__"]
            for node in ast.walk(tree) if isinstance(node, ast.ClassDef)}
    taken = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            made.setdefault(node.name, []).append(node)
        elif isinstance(node, ast.ImportFrom):
            taken |= {each.asname or each.name: (node.module, each.name)
                      for each in node.names}
    return made, taken


def called(sources, module, first):
    """The source of the function first of a module of sources, and of each
    function and method that it calls, or that one of those does, in that
    module or in one that it takes from: every one whose name, or whose
    class's, the code of one holds. So no method of its own module that is
    called by its name is left out, whatever holds it, though another of the
    same name may be taken with it.

    OF_QUOTES is not gone into. Nor is what a function is given, and calls a
    method of: whose that is, only the composition root says. And these are
    not followed, each of which could be written by chance: of a class, in
    its own module too, an __init__ that it inherits, a __call__ and a
    __post_init__; of another module's class, a method that is called on what
    is made of it; an async def; a lambda, or a table of functions, that a
    module gives a name; and what is taken by import *, by a relative import,
    or by an import that is not from a module."""
    found, seen, places = {}, set(), [(module, first)]
    while places:
        place = at, name = places.pop()
        if place in seen or at not in sources or at == OF_QUOTES:
            continue
        seen.add(place)
        made, taken = parts_of(sources[at])
        if name in taken:
            places.append(taken[name])
        for node in made.get(name, []):
            found[at, node.lineno] = ast.get_source_segment(sources[at], node)
            for each in ast.walk(node):
                if isinstance(each, ast.Name):
                    places.append((at, each.id))
                elif isinstance(each, ast.Attribute):
                    places.append((at, each.attr))
                    # Of a module or a class that is taken, what is called.
                    if (of := taken.get(ast.unparse(each.value))) is not None:
                        places += [(".".join(of), each.attr),
                                   (of[0], each.attr)]
    return "\n".join(found[place] for place in sorted(found))


def of_one(source):
    """The panels that source's code names, and what it reads of a quote by
    which one is told from another."""
    return named(source), passed_on(source, OF_A_QUOTE)[1]


def handing(module, helper, added):
    """The source of a module of GIVEN_QUOTES whose function gives the quotes
    to helper, which added, at its end, makes or takes from another."""
    whole = SOURCES[module]
    calling = re.sub(r"quotes is None(?=:)|(?<=replied = )False",
                     f"{helper}(quotes)", whole, count=1)
    assert calling != whole
    return f"{calling}\n\n{added}\n"


@pytest.mark.parametrize("module", GIVEN_QUOTES)
def test_the_route_and_the_chat_turn_pass_quotes_on_and_name_no_panel(module):
    first, others = GIVEN_QUOTES[module]
    source = called(SOURCES, module, first)
    assert of_one(source) == (others, [])
    # What it calls is among it, however far down.
    helper = "def first_helper(given):\n    second_helper(given)\n\n" \
        "def second_helper(given):\n    return given[0].panel\n"
    calling = handing(module, "first_helper", helper)
    assert of_one(called({**SOURCES, module: calling}, module, first)) == (
        others, ["given[0].panel"])
    # A case of one panel's own would be found, by its name, or, where that
    # is a word of the code's own too, by what it reads of a quote.
    for case in ('if any(each.panel == "queue" for each in quotes): pass',
                 'if any(each.panel == "files" for each in quotes): pass',
                 'if body["quotes"][0]["panel"] in files: pass',
                 'if quotes == (("memory", 4, 1),): title = "Work queue"',
                 'first = getattr(quotes[0], "panel")',
                 "match quotes:\n    case [Quote(revision=1)]: pass"):
        assert of_one(f"{source}\n{case}\n") != (others, [])


READS = "    return given[0].panel\n"


@pytest.mark.parametrize("module", GIVEN_QUOTES)
@pytest.mark.parametrize("helper, taking, helpers, found", [
    ("helped", "from theophilus.helper import helped",
     {"helper": f"def helped(given):\n{READS}"}, ([], ["given[0].panel"])),
    ("helped", "from theophilus.helper import told as helped",
     {"helper": 'def told(given):\n    return "queue" in str(given)\n'},
     (["queue"], [])),
    ("helper.helped", "from theophilus import helper",
     {"helper": f"def helped(given):\n{READS}"}, ([], ["given[0].panel"])),
    ("Helper", "from theophilus.helper import Helper",
     {"helper": "class Helper:\n    def __init__(self, given):\n"
                "        self.panel = given[0].panel\n"},
     ([], ["self.panel", "given[0].panel"])),
    ("Helper.helped", "from theophilus.helper import Helper",
     {"helper": "class Helper:\n    @staticmethod\n    def helped(given):\n"
                f"    {READS}"}, ([], ["given[0].panel"])),
    ("helped", "from theophilus.helper import helped",
     {"helper": "from theophilus.further import read_first\n\n"
                "def helped(given):\n    return read_first(given)\n",
      "further": f"def read_first(given):\n{READS}"},
     ([], ["given[0].panel"])),
    ("helped", "from theophilus.helper import helped",
     {"helper": "from theophilus.further import helped\n",
      "further": f"def helped(given):\n{READS}"},
     ([], ["given[0].panel"]))],
    ids=["reads it", "names one", "of a module taken whole", "a class",
         "of a class", "two modules down", "handed on by the first"])
def test_a_helper_in_another_module_is_read_as_one_beside_them_is(
        module, helper, taking, helpers, found):
    first, others = GIVEN_QUOTES[module]
    sources = {**SOURCES, module: handing(module, helper, taking),
               **{f"theophilus.{name}": source
                  for name, source in helpers.items()}}
    names, read = found
    assert of_one(called(sources, module, first)) == (
        sorted([*others, *names]), read)


# What the join passes on of a definition.
PASSED = ["mark", "lead", "rows"]


def passed_on(source, words=PASSED):
    """Of source's code, by its syntax tree: which of words it returns as a
    member of an object, by that name and as the definition has it; and
    every other place that holds one of them, whether an attribute, a key, a
    string or an argument."""
    tree = ast.parse(source)
    members = [(key, value) for node in ast.walk(tree)
               if isinstance(node, ast.Return)
               and isinstance(node.value, ast.Dict)
               for key, value in zip(node.value.keys, node.value.values,
                                     strict=True)
               if isinstance(key, ast.Constant) and key.value in words
               and ast.unparse(value) == f"definition.{key.value}"]
    passed = {id(node) for member in members for node in member}

    def holds(node):
        held = [each for _, value in ast.iter_fields(node)
                for each in (value if isinstance(value, list) else [value])]
        return any(isinstance(each, str) and each in words for each in held)
    return [key.value for key, _ in members], [
        ast.unparse(node) for node in ast.walk(tree)
        if holds(node) and id(node) not in passed]


def test_the_join_passes_on_how_a_panel_is_drawn_and_reads_none_of_it():
    source = KNOWN["theophilus.dashboard"].read_text(encoding="utf-8")
    assert passed_on(source) == (PASSED, [])
    # A case by any would be found, however it reads it.
    for case in ('if definition.mark == "usage": pass',
                 "first = [each for each in panels if each[0].lead]",
                 'first = getattr(definition, "lead")',
                 'wide = panel["mark"]',
                 "shown = held.blocks[:definition.rows]",
                 'def least(it): return {"rows": it.rows or 1}',
                 'made = replace(definition, mark="tool")',
                 "match definition:\n    case Definition(mark=word): pass",
                 'def again(definition): return {"mark": "tool"}'):
        assert passed_on(f"{source}\n{case}\n") != (PASSED, [])


def of_the_definitions_size(source):
    """Every place of source's code that reads a size of anything but what
    the user chose, by its syntax tree."""
    return [ast.unparse(node) for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Attribute) and node.attr == "size"
            and ast.unparse(node.value) != "chosen"]


def test_the_join_gives_the_definitions_size_where_none_is_chosen_alone():
    source = KNOWN["theophilus.dashboard"].read_text(encoding="utf-8")
    assert of_the_definitions_size(source) == ["definition.size"]
    [given] = [node for node in ast.walk(ast.parse(source))
               if isinstance(node, ast.IfExp)
               and "definition.size" in ast.unparse(node)]
    assert ast.unparse(given) == \
        "size if size in SIZES else definition.size"
    # A case by one would be found.
    for case in ('if definition.size == "wide": pass',
                 "tall = [each for each in panels if each[0].size]"):
        assert len(of_the_definitions_size(f"{source}\n{case}\n")) == 2


def test_the_table_of_marks_is_the_one_place_that_holds_them():
    source = KNOWN["theophilus.panel_definitions"].read_text(encoding="utf-8")
    assert named(source) == ["context", "files", "memory", "queue",
                             "subagents", "usage"]
