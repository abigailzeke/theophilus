"""What defines a collection: the files that ship, and that a definition which
is wrong is refused, by the place in it that is."""

import json
import re

import pytest

from hudson.core import definitions
from hudson.core.definitions import (
    DefinitionRefused,
    definition_of,
    shipped,
)
from support import made_up
from test_boundaries import HUDSON, SOURCE

FOLDER = SOURCE / "hudson" / "core" / "collections"
FILES = sorted(FOLDER.iterdir())


def test_each_file_that_ships_defines_a_collection_by_its_own_name():
    assert FILES and all(path.suffix == ".json" for path in FILES)
    assert [each.id for each in shipped()] == [path.stem for path in FILES]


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


def test_no_module_names_a_collection_that_ships():
    """In no string, no name and no comment: its file alone has its ID."""
    ids = "|".join(re.escape(path.stem) for path in FILES)
    assert [name for name, source in HUDSON.items()
            if re.search(rf"(?i)(?<![a-z])(?:{ids})(?![a-z])", source)] == []


def test_a_made_up_definition_is_what_it_says():
    made = made_up()
    given = definition_of(json.loads(json.dumps(made.data)))
    kept = made.data["kept"]
    assert (given.id, given.title, given.one, given.holds, given.name) == (
        made.id, made.data["title"], made.data["one"], kept["holds"],
        made.name)
    assert list(given.fields) == list(kept["fields"])
    assert [name for name, field in given.fields.items() if field.needed] == \
        [made.name]
    assert given.of_type("prose") == tuple(
        name for name in kept["fields"] if name in (made.prose, made.more))
    assert given.statuses == {each["id"]: each["title"]
                              for each in kept["statuses"]}
    assert (given.day.start, given.day.end, given.day.open) == (
        made.start, made.end, made.open)
    assert definition_of(made_up(day=False).data).day is None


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
    (put("shown", value={}), "the definition has shown"),
    (put("kept", "cover", value={}), "kept has cover"),
    (put("kept", "fields", "$line", "most", value=7), "has most"),
    (put("kept", "statuses", 0, "open", value=True), "has open"),
    (put("kept", "day", "at", value="x"), "kept.day has at"),
    *((without(name), f"the definition has no {name}")
      for name in ("id", "title", "one", "kept")),
    *((without("kept", name), f"kept has no {name}")
      for name in ("holds", "name", "fields", "statuses")),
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


@pytest.fixture
def ships(tmp_path, monkeypatch):
    """Has other files ship."""
    monkeypatch.setattr(definitions, "_FOLDER", tmp_path)

    def ships(name, held):
        (tmp_path / name).write_bytes(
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


def test_no_collection_has_the_id_of_another_tools_part(ships):
    """Since the two would have one part of the store between them."""
    made = made_up()
    ships(f"{made.id}.json", json.dumps(made.data))
    assert shipped(["another"])
    with pytest.raises(DefinitionRefused, match="another tool's"):
        shipped(["another", made.id])
