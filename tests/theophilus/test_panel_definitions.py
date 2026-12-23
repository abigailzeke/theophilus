"""The dashboard's panel definitions (theophilus.panel_definitions): those
that ship, as data in the package; the form of one, and what it refuses;
and that the form takes a definition the provider would fill, of which none
ships."""

import json
from importlib import resources

import pytest

from theophilus.panel_blocks import is_line
from theophilus.panel_definitions import (
    DEFINITIONS,
    OWN,
    PROVIDER,
    TOOL,
    DefinitionRefused,
    definition_of,
    definitions_of,
    shipped,
)

# A panel as the provider would fill one: made up, and shipped nowhere.
EVENTS = {"id": "events", "title": "Events", "source": "provider",
          "shown": False, "tool": "account:claude.ai Example Diary",
          "blocks": {"list": ["title", "note", "time", "until"]},
          "asks": {"instruction": "Give the next five events.",
                   "tools": ["list_events"], "drops_passed": True}}


def test_four_panels_ship_shown_and_filled_by_the_server_itself():
    panels = shipped().panels
    assert [(panel.id, panel.title, panel.source, panel.shown, panel.tool)
            for panel in panels] == [
        ("queue", "Work queue", OWN, True, None),
        ("memory", "Memory", OWN, True, None),
        ("usage", "Usage", OWN, True, None),
        ("files", "Recent files", OWN, True, None)]


def test_no_definition_the_provider_fills_ships():
    definitions = shipped()
    assert PROVIDER not in {each.source for each in (*definitions.panels,
                                                     definitions.generic)}


def test_the_definitions_are_a_file_of_the_package_and_hold_no_code():
    file = resources.files("theophilus") / DEFINITIONS
    assert definitions_of(json.loads(file.read_text(encoding="utf-8"))) == \
        shipped()


def test_any_other_tool_has_the_generic_panel_hidden_by_default():
    made = shipped().of_tool("connection:fares", "fares")
    assert (made.id, made.tool, made.title) == \
        ("connection:fares", "connection:fares", "fares")
    assert (made.source, made.shown) == (TOOL, False)
    assert made.blocks == {"pairs": {"name", "value"}}


@pytest.mark.parametrize("name, shown", [
    ("two\nlines", "two lines"), ("x" * 300, "x" * 199 + "…"),
    (" ", "account:"), ("\u202e\n", "account:"),
    ("plan\u202egnp.md", "plan gnp.md")])
def test_a_tools_title_is_one_line_whatever_it_is_named(name, shown):
    made = shipped().of_tool(f"account:{name}", name)
    assert made.title == shown and is_line(made.title)
    # The panel is still taken by the tool's own ID, to the letter.
    assert made.id == made.tool == f"account:{name}"


def test_the_form_takes_a_panel_the_provider_fills_as_it_is():
    made = definition_of(EVENTS)
    assert (made.source, made.shown, made.tool) == \
        (PROVIDER, False, "account:claude.ai Example Diary")
    assert made.blocks == {"list": {"title", "note", "time", "until"}}
    # What its source is asked for is kept, and not read.
    assert made.asks == EVENTS["asks"]


def test_a_panel_the_provider_fills_is_refused_when_shown_by_default():
    with pytest.raises(DefinitionRefused, match="not shown by default"):
        definition_of({**EVENTS, "shown": True})


@pytest.mark.parametrize("changed", [
    {"id": ""}, {"id": None}, {"title": "two\nlines"}, {"title": 3},
    {"source": "elsewhere"}, {"source": None}, {"shown": "yes"},
    {"tool": 3}, {"tool": ""}, {"asks": "the events"}, {"extra": 1},
    {"source": "own"},
    {"blocks": {}}, {"blocks": []}, {"blocks": {"picture": ["url"]}},
    {"blocks": {"list": "title"}}, {"blocks": {"list": []}},
    {"blocks": {"list": ["note"]}}, {"blocks": {"list": ["title", "link"]}},
    {"blocks": {"pairs": ["name"]}}, {"blocks": {"list": [["title"]]}}],
    ids=repr)
def test_a_definition_of_another_form_is_refused(changed):
    with pytest.raises(DefinitionRefused):
        definition_of({**EVENTS, **changed})


@pytest.mark.parametrize("missing", ["id", "title", "source", "shown",
                                     "blocks"])
def test_a_definition_without_a_member_it_needs_is_refused(missing):
    with pytest.raises(DefinitionRefused):
        definition_of({key: value for key, value in EVENTS.items()
                       if key != missing})


def test_a_tool_and_what_is_asked_may_be_left_out():
    made = definition_of({key: value for key, value in EVENTS.items()
                          if key not in ("tool", "asks")})
    assert (made.tool, made.asks) == (None, None)


def altered(change):
    """The shipped file's data, changed."""
    data = json.loads((resources.files("theophilus") / DEFINITIONS)
                      .read_text(encoding="utf-8"))
    change(data)
    return data


@pytest.mark.parametrize("change", [
    lambda data: data.pop("tool"), lambda data: data.pop("panels"),
    lambda data: data.update(version=1),
    lambda data: data.update(panels={}),
    lambda data: data["panels"].append(data["panels"][0]),
    lambda data: data["panels"].extend([EVENTS, {**EVENTS, "id": "other"}]),
    lambda data: data["tool"].update(id="tool"),
    lambda data: data.update(tool=None)],
    ids=["no generic", "no panels", "extra", "no list", "one id twice",
         "one tool twice", "generic with an id", "generic of null"])
def test_definitions_of_another_form_are_refused(change):
    with pytest.raises(DefinitionRefused):
        definitions_of(altered(change))
