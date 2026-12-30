"""What defines a collection: the files that ship, its icon among them, and
that a definition which is wrong is refused, by the place in it that is."""

import builtins
import dataclasses
import io
import json
import os
import random
import re
import xml.etree.ElementTree as ElementTree

import pytest

from hudson.core.definitions import (
    DefinitionRefused,
    Shown,
    definition_of,
    shipped,
)
from support import made_up, seeds
from test_boundaries import HUDSON, SOURCE

FOLDER = SOURCE / "hudson" / "core" / "collections"
FILES = sorted(FOLDER.glob("*.json"))
ICONS = sorted(FOLDER.glob("*.svg"))


def test_each_file_that_ships_defines_a_collection_by_its_own_name():
    """But the icons, each of which a definition has."""
    assert FILES and [each.id for each in shipped()] == [
        path.stem for path in FILES]
    assert {path.name for path in FOLDER.iterdir()} == {
        path.name for path in FILES} | {
        json.loads(path.read_text())["shown"]["icon"] for path in FILES
        if "shown" in json.loads(path.read_text())}


def test_the_planner_is_as_the_design_has_it():
    [planner] = [each for each in shipped() if each.id == "planner"]
    assert (planner.title, planner.one, planner.name) == (
        "Planner", "plan", "title")
    assert {name: (field.type, field.needed)
            for name, field in planner.fields.items()} == {
        "title": ("line", True), "when": ("time", False),
        "until": ("time", False), "note": ("prose", False)}
    assert list(planner.statuses) == ["planned", "done", "dropped"]
    assert (planner.day.start, planner.day.end, planner.day.open) == (
        "when", "until", ("planned",))
    assert planner.shown == Shown(
        icon=(FOLDER / "planner.svg").read_bytes(), size="wide", shown=True,
        rows=3, scheduled=("planned", "done"), done=("done",),
        untimed="No time set",
        empty=("Nothing planned today.", "Tell {agent} what is coming up."))


def test_no_module_names_a_collection_that_ships():
    """In no string, no name and no comment: its file alone has its ID."""
    ids = "|".join(re.escape(path.stem) for path in FILES)
    assert [name for name, source in HUDSON.items()
            if re.search(rf"(?i)(?<![a-z])(?:{ids})(?![a-z])", source)] == []


def test_a_made_up_definition_is_what_it_says():
    made = made_up()
    given = definition_of(json.loads(json.dumps(made.data)))
    kept = made.data["kept"]
    assert (given.id, given.title, given.one, given.holds, given.saved,
            given.name) == (
        made.id, made.data["title"], made.data["one"], kept["holds"],
        kept["saved"], made.name)
    assert list(given.fields) == list(kept["fields"])
    assert [name for name, field in given.fields.items() if field.needed] == \
        [made.name]
    assert given.of_type("prose") == tuple(
        name for name in kept["fields"] if name in (made.prose, made.more))
    assert given.statuses == {each["id"]: each["title"]
                              for each in kept["statuses"]}
    assert (given.day.start, given.day.end, given.day.open) == (
        made.start, made.end, made.open)
    assert given.shown is None
    assert definition_of(made_up(day=False).data).day is None


@pytest.mark.parametrize("seed", seeds(5))
def test_a_made_up_collection_is_shown_as_it_says(defined, seed):
    made = made_up(random.Random(seed), shown=True)
    said = made.data["shown"]
    given = defined(made)
    assert given.shown == Shown(
        made.icon, said["size"], said["shown"], said["rows"],
        made.shown, made.done, said["as"]["untimed"], tuple(said["empty"]))
    # All else of it is as that of one that is not shown.
    del made.data["shown"]
    assert dataclasses.replace(given, shown=None) == definition_of(made.data)


def put(*place, value):
    """A change of a definition, at a place in it."""
    def change(made):
        at = made.data
        for each in place[:-1]:
            at = at[getattr(made, each[1:]) if str(each).startswith("$")
                    else each]
        last = place[-1]
        at[getattr(made, last[1:]) if str(last).startswith("$") else last] = \
            value(made) if callable(value) else value
    return change


def without(*place):
    def change(made):
        at = made.data
        for each in place[:-1]:
            at = at[each]
        del at[place[-1]]
    return change


@pytest.mark.parametrize("change, where", [
    # A member that is not known, that is missing or that is of another form.
    (put("colour", value="red"), "the definition has colour"),
    (put("kept", "cover", value={}), "kept has cover"),
    (put("kept", "fields", "$line", "most", value=7), "has most"),
    (put("kept", "statuses", 0, "open", value=True), "has open"),
    (put("kept", "day", "at", value="x"), "kept.day has at"),
    *((without(name), f"the definition has no {name}")
      for name in ("id", "title", "one", "kept")),
    *((without("kept", name), f"kept has no {name}")
      for name in ("holds", "saved", "name", "fields", "statuses")),
    *((without("kept", "day", name), f"kept.day has no {name}")
      for name in ("from", "to", "open")),
    (put("kept", "statuses", 0, value={"id": "a"}), "has no title"),
    (put("kept", "fields", "$line", value={}), "has no type"),
    (put("kept", value=[]), "kept is not an object"),
    (put("kept", "fields", "$line", value="line"), "is not an object"),
    (put("kept", "statuses", value={}), "kept.statuses is not a list"),
    (put("kept", "statuses", value=[]), "kept.statuses is not a list"),
    (put("kept", "day", "open", value="x"), "kept.day.open is not a list"),
    (put("title", value=""), "title is not"),
    (put("one", value=7), "one is not"),
    (put("kept", "holds", value=" "), "kept.holds is not"),
    (put("kept", "saved", value=" "), "kept.saved is not"),
    (put("kept", "fields", "$name", "needed", value="yes"),
     "needed is not true or false"),
    # A word that is none.
    (put("id", value="A list"), "id is not"),
    (put("id", value="../x"), "id is not"),
    (put("id", value=7), "id is not"),
    (put("kept", "fields", "a field", value={"type": "line"}),
     "a name in kept.fields is not"),
    (put("kept", "statuses", 0, "id", value=""), "id is not"),
    # What does not agree with the rest of it.
    (put("kept", "fields", "$line", "type", value="colour"),
     "type is not a type of a field"),
    (put("kept", "fields", "$line", "type", value=["line"]),
     "type is not a type of a field"),
    (put("kept", "name", value="nowhere"), "kept.name"),
    (put("kept", "name", value=lambda made: made.line), "kept.name"),
    (put("kept", "name", value=["x"]), "kept.name"),
    (put("kept", "fields", "$name", "type", value="prose"), "kept.name"),
    (put("kept", "statuses", 1, "id", value=lambda made: made.statuses[0]),
     "kept.statuses has one ID twice"),
    (put("kept", "day", "from", value="nowhere"), "kept.day.from"),
    (put("kept", "day", "from", value=lambda made: made.line),
     "kept.day.from"),
    (put("kept", "day", "to", value=lambda made: made.prose), "kept.day.to"),
    (put("kept", "day", "open", 0, value="nowhere"), "kept.day.open"),
])
def test_a_definition_that_is_wrong_is_refused(change, where):
    made = made_up()
    definition_of(made.data)
    change(made)
    with pytest.raises(DefinitionRefused) as told:
        definition_of(made.data)
    assert where in str(told.value)


@pytest.mark.parametrize("given", [None, [], "planner", 7])
def test_what_is_no_definition_is_refused(given):
    with pytest.raises(DefinitionRefused, match="is not an object"):
        definition_of(given)


# How it is shown.

LINE = "one line of text, of 1 to 200 characters"


def an_icon_of(size):
    """A change by which the icon is a drawing of a size, in bytes."""
    def change(made, folder):
        icon = made.icon.replace(b"/>", b" />", 1)
        (folder / made.data["shown"]["icon"]).write_bytes(
            icon + b" " * (size - len(icon)))
    return change


def no_day(made):
    del made.data["kept"]["day"]


@pytest.mark.parametrize("change, where", [
    # A member that is not known, that is missing or that is of another form.
    (put("shown", "colour", value="red"), "shown has colour"),
    (put("shown", "lead", value="x"), "shown has lead"),
    (put("shown", "as", "order", value="x"), "shown.as has order"),
    (put("shown", "as", value={"shelves": ["x"]}), "shown.as has no schedule"),
    (put("shown", value=None), "shown is not an object"),
    (put("shown", "as", value="schedule"), "shown.as is not an object"),
    *((without("shown", name), f"shown has no {name}")
      for name in ("icon", "size", "shown", "rows", "as", "empty")),
    *((without("shown", "as", name), f"shown.as has no {name}")
      for name in ("schedule", "done", "untimed")),
    *((put("shown", "size", value=value), "shown.size is not")
      for value in ("large", "Wide", "", 3, None, ["wide"])),
    *((put("shown", "shown", value=value), "shown.shown is not true or false")
      for value in ("yes", 1, None)),
    *((put("shown", "rows", value=value),
       "shown.rows is not a whole number from 1 to 10")
      for value in (0, 11, -1, 3.0, True, "3", None)),
    # What does not agree with the rest of it.
    (no_day, "shown.as has a schedule, and kept has no day"),
    (put("shown", "as", "schedule", value=[]), "shown.as.schedule is not"),
    (put("shown", "as", "schedule", 0, value="nowhere"),
     "shown.as.schedule is not one of its statuses"),
    (put("shown", "as", "done", value="x"), "shown.as.done is not a list"),
    (put("shown", "as", "done", 0, value="nowhere"),
     "shown.as.done is not one of those in shown.as.schedule"),
    (put("shown", "as", "done", 0, value=lambda made: next(
        each for each in made.statuses if each not in made.shown)),
     "shown.as.done is not one of those in shown.as.schedule"),
    # A text that is no line of a panel's.
    *((put(*place, value=value), f"{'.'.join(map(str, name))} is not {LINE}")
      for *name, place in [
          ("title", ("title",)),
          ("shown", "as", "untimed", ("shown", "as", "untimed")),
          ("shown", "empty", ("shown", "empty", 0)),
          ("shown", "empty", ("shown", "empty", 1))]
      for value in ("one\ntwo", "one\u2028two", "x" * 201, " x", "x\t",
                    "a\tb", "a\u202eb", "\u2066", "a\ab", "", " ", 7, None)),
    *((put(*place, value=value), "has another word in braces than {agent}")
      for place in [("title",), ("shown", "as", "untimed"),
                    ("shown", "empty", 0), ("shown", "empty", 1)]
      for value in ("Tell {user}.", "{agent} and {", "}", "{{agent}}", "{}",
                    "{Agent}", "{ag{agent}ent}")),
    *((put("shown", "empty", value=value), "shown.empty is not")
      for value in ("x", [], ["x"], ["x", "y", "z"])),
    # An icon that is none.
    *((put("shown", "icon", value=value), "shown.icon is not the plain name")
      for value in ("../x.svg", "/x.svg", "a/x.svg", "a\\x.svg", ".x.svg",
                    ".svg", "x.png", "x.svg.png", "x", "x.svg\n", "X.svg", "",
                    7, None, ["x.svg"], "data:image/svg+xml;base64,x")),
    (put("shown", "icon", value="nowhere.svg"),
     "shown.icon is a file that is not beside it"),
])
def test_a_collection_that_is_shown_wrong_is_refused(defined, change, where):
    made = made_up(shown=True)
    defined(made)
    change(made)
    with pytest.raises(DefinitionRefused) as told:
        definition_of(made.data)
    assert where in str(told.value)


def test_a_line_that_a_panel_shows_is_so_long_and_may_name_the_agent(
        defined):
    made = made_up(shown=True)
    for line in "x" * 200, "{agent}, {agent}", "Ünlü \u200fשלום 你好 \U0001f95b":
        made.data["title"] = line
        made.data["shown"]["as"]["untimed"] = line
        made.data["shown"]["empty"] = [line, line]
        given = defined(made)
        assert {given.title, given.shown.untimed, *given.shown.empty} == {
            line}


def test_an_icon_has_8_kib_at_the_most(defined, folder_of_definitions):
    made = made_up(shown=True)
    defined(made)
    an_icon_of(8 * 1024)(made, folder_of_definitions)
    assert len(definition_of(made.data).shown.icon) == 8 * 1024
    an_icon_of(8 * 1024 + 1)(made, folder_of_definitions)
    with pytest.raises(DefinitionRefused, match="shown.icon has more than "
                                                "8,192 bytes"):
        definition_of(made.data)


@pytest.mark.parametrize("drawn", [
    "<path d='M8 2v4'/>", "<path d='m9 16 2 2 4-4'/>",
    "<path d='M3.5,4A2 2 0 0 1 .5-1Z' fill='red'/>",
    "<g fill='none'><g><circle cx='12' cy='12' r='1.75'/></g></g>",
    "<rect width='18' height='18' x='3' y='4' rx='2'/>\n  <line x2='-3.'/>",
    "<ellipse rx='2' ry='3'/>", "<polyline points='1,2 3 4,5.5 6'/>"])
def test_an_icon_that_the_host_takes_is_known(drawn):
    """Its other words, as its colour, are passed over."""
    assert is_taken(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24'
                    f' 24">{drawn}</svg>'.encode())


@pytest.mark.parametrize("wrong, says", [
    (lambda icon: (icon.unlink(), os.mkfifo(icon)), "is not a plain file"),
    (lambda icon: (icon.unlink(), icon.symlink_to(FILES[0])),
     "is not a plain file"),
    (lambda icon: (icon.unlink(), icon.mkdir()), "is not a plain file"),
    (lambda icon: icon.chmod(0o200), "is a file that cannot be read"),
    (lambda icon: os.truncate(icon, 2 ** 31), "has more than 8,192 bytes")],
    ids=["a FIFO", "a link", "a folder", "not to be read", "2 GiB"])
def test_an_icon_that_is_refused_is_never_opened(
        folder_of_definitions, monkeypatch, wrong, says):
    """Which one that is taken is, and is seen to be."""
    made = made_up(shown=True)
    icon = folder_of_definitions / made.data["shown"]["icon"]
    opened, may_be = [], [True]
    for module, name in (io, "open"), (os, "open"), (builtins, "open"):
        def noted(path, *given, _open=getattr(module, name), **more):
            if str(path) == str(icon):
                opened.append(name)
                assert may_be, "it was opened"
            return _open(path, *given, **more)
        monkeypatch.setattr(module, name, noted)
    made.put_into(folder_of_definitions)
    opened.clear()
    assert definition_of(made.data).shown.icon == made.icon and opened
    wrong(icon)
    may_be.clear()
    opened.clear()
    with pytest.raises(DefinitionRefused, match=f"^shown.icon {says}"):
        definition_of(made.data)
    assert opened == []


def test_the_title_of_one_that_is_not_shown_is_any_text():
    """As it was before one could be."""
    made = made_up()
    made.data["title"] = " {one}\ntwo"
    assert definition_of(made.data).title == " {one}\ntwo"


# What the host takes of an icon, which draws its shape anew: each shape by
# what says its form, with what it draws nothing without, and each of those by
# the characters that it has.
SVG = "{http://www.w3.org/2000/svg}"
NUMBER = r"[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)"
HAS = {"d": r"\s*[Mm][MmZzLlHhVvCcSsQqTtAa0-9+\-.,\s]*",
       "points": rf"\s*{NUMBER}([\s,]+{NUMBER})*\s*"}
SHAPES = {"path": ("d",), "polyline": ("points",), "polygon": ("points",),
          "circle": ("r", "cx", "cy"), "ellipse": ("rx", "ry", "cx", "cy"),
          "line": ("x1", "y1", "x2", "y2"),
          "rect": ("width", "height", "x", "y", "rx", "ry")}
NEEDS = {"path": 1, "polyline": 1, "polygon": 1, "circle": 1, "ellipse": 2,
         "line": 0, "rect": 2}


def is_shape(each):
    """Whether an element is a shape, whole, with nothing in it."""
    name = each.tag.removeprefix(SVG)
    if each.tag != f"{SVG}{name}" or name not in SHAPES or len(each):
        return False
    says = [each.get(what) for what in SHAPES[name]]
    return None not in says[:NEEDS[name]] and all(
        re.fullmatch(HAS.get(what, NUMBER), said)
        for what, said in zip(SHAPES[name], says) if said is not None)


def is_taken(icon):
    """Whether the host takes an icon's file."""
    if len(icon) > 8 * 1024 or b"<!" in icon.replace(b"<!--", b""):
        return False
    try:
        root = ElementTree.fromstring(icon.decode("utf-8"))
    except (UnicodeDecodeError, ElementTree.ParseError):
        return False
    every = list(root.iter())
    shapes = [each for each in every[1:] if each.tag != f"{SVG}g"]
    return root.tag == f"{SVG}svg" and root.get("viewBox") == "0 0 24 24" \
        and shapes != [] and all(map(is_shape, shapes)) \
        and not any("transform" in each.keys() for each in every) \
        and not "".join(root.itertext()).strip()


@pytest.mark.parametrize("path", ICONS, ids=lambda path: path.name)
def test_an_icon_that_ships_is_one_that_the_host_takes(path):
    assert is_taken(path.read_bytes())


@pytest.mark.parametrize("old, new", [
    ("</svg>", ""), ("0 0 24 24", "0 0 16 16"), ("viewBox", "viewbox"),
    ("http://www.w3.org/2000/svg", "http://www.w3.org/1999/xhtml"),
    ("<svg", "<!DOCTYPE svg><svg"), ("<svg", "<!ENTITY a 'b'><svg"),
    ("<path", "<text>a</text><path"), ("<path", "<script/><path"),
    ("<path", "<g transform='scale(2)'/><path"),
    ("<path", "<path transform='scale(2)'"), ("<path", "é"),
    # A number, or a form, by a character that it does not have, a shape that
    # says none, and a text between two.
    ("<path", "<rect width='NaN' height='2'/><path"),
    ("<path", "<rect width='2' height='2' x='1e999'/><path"),
    ("<path", "<path d='hello url(x)'/><path"), ("<path", "<path/><path"),
    ("<path", "between<path"), ("</svg>", "after</svg>"),
    ("<path", "<g>within</g><path"), ("<path", "<path d=''/><path"),
    ("<path", "<circle cx='2' cy='2'/><path"),
    ("<path", "<circle r='2px'/><path"), ("<path", "<rect width='2'/><path"),
    ("<path", "<polygon points='1,2 x'/><path"),
    ("<path", "<path d='M1 1'><path d='M1 1'/></path><path"),
    ("</svg>", f"</svg>{' ' * 8 * 1024}")])
def test_an_icon_that_the_host_does_not_take_is_known(old, new):
    """By what the test before this one holds an icon to."""
    icon = made_up(shown=True).icon.decode()
    assert is_taken(icon.encode()) and icon.count(old)
    assert not is_taken(icon.replace(old, new, 1).encode("latin-1"))


# The files.

@pytest.fixture
def ships(folder_of_definitions):
    """Has other files ship."""
    def ships(name, held):
        (folder_of_definitions / name).write_bytes(
            held if isinstance(held, bytes) else held.encode())
    return ships


def test_a_file_that_is_wrong_is_named(ships):
    made = made_up()
    ships(f"{made.id}.json", json.dumps(made.data))
    assert [each.id for each in shipped()] == [made.id]
    ships("other.json", json.dumps(made.data))
    with pytest.raises(DefinitionRefused, match="other.json: .*its own name"):
        shipped()
    ships("other.json", "{")
    with pytest.raises(DefinitionRefused, match="other.json: it is not JSON"):
        shipped()
    ships("other.json", json.dumps({**made.data, "title": "Lesestücke"},
                                   ensure_ascii=False).encode("latin-1"))
    with pytest.raises(DefinitionRefused, match="other.json: it is not UTF"):
        shipped()
    ships("other.json", json.dumps({**made.data, "id": "other", "kept": 1}))
    with pytest.raises(DefinitionRefused, match="other.json: kept is not"):
        shipped()


@pytest.mark.parametrize("name", [".DS_Store", "notes.txt", "other.json~",
                                  "other", "json"])
def test_a_stray_file_among_them_stops_nothing(ships, name):
    """Whatever it holds, since it is no definition's."""
    made = made_up()
    ships(f"{made.id}.json", json.dumps(made.data))
    for held in b"\0\0\0\1Bud1\xff", b"{", json.dumps(made_up().data):
        ships(name, held)
        assert [each.id for each in shipped()] == [made.id]


def test_an_icon_that_is_wrong_is_told_by_the_file_that_names_it(
        ships, folder_of_definitions):
    made = made_up(shown=True)
    ships(f"{made.id}.json", json.dumps(made.data))
    with pytest.raises(DefinitionRefused,
                       match=f"{made.id}.json: shown.icon is a file"):
        shipped()
    made.put_into(folder_of_definitions)
    [given] = shipped()
    assert given.shown.icon == made.icon


def test_no_collection_has_the_id_of_another_tools_part(ships):
    """Since the two would have one part of the store between them."""
    made = made_up()
    ships(f"{made.id}.json", json.dumps(made.data))
    assert shipped(["another"])
    with pytest.raises(DefinitionRefused, match="another tool's"):
        shipped(["another", made.id])
