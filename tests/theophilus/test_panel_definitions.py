"""The dashboard's panel definitions (theophilus.panel_definitions): those
that ship, as data in the package; the form of one, and what it refuses;
what its mark and its lead may be; and that the form takes a definition the
provider would fill, of which none ships."""

import json
from importlib import resources

import pytest

from theophilus.plain_text import is_line
from theophilus.panel_definitions import (
    DEFINITIONS,
    LEADS,
    MARKS,
    OWN,
    PROVIDER,
    TOOL,
    DefinitionRefused,
    definition_of,
    definitions_of,
    shipped,
)

# A panel as the provider would fill one: made up, and shipped nowhere.
EVENTS = {"id": "events", "title": "Events", "mark": "calendar",
          "source": "provider", "shown": False, "lead": "time",
          "tool": "account:claude.ai Example Diary",
          "blocks": {"list": ["title", "note", "time", "until"]},
          "asks": {"instruction": "Give the next five events.",
                   "tools": ["list_events"], "drops_passed": True}}


def test_five_panels_ship_shown_and_filled_by_the_server_itself():
    panels = shipped().panels
    assert [(panel.id, panel.title, panel.source, panel.shown, panel.tool)
            for panel in panels] == [
        ("queue", "Work queue", OWN, True, None),
        ("memory", "Memory", OWN, True, None),
        ("context", "Context", OWN, True, None),
        ("usage", "Usage", OWN, True, None),
        ("files", "Recent files", OWN, True, None)]


def test_each_that_ships_says_what_it_is_about_and_what_leads_its_list():
    definitions = shipped()
    assert [(panel.id, panel.mark, panel.lead)
            for panel in definitions.panels] == [
        ("queue", "queue", None), ("memory", "memory", None),
        ("context", "context", None), ("usage", "usage", None),
        ("files", "files", "picture")]
    made = definitions.of_tool("connection:fares", "fares")
    assert (made.mark, made.lead) == ("tool", None)


def test_what_the_agent_asks_is_a_block_of_questions_and_no_list():
    first, *others = shipped().panels
    assert first.blocks == {"text": {"text"}, "questions": {
        "number", "asks", "question", "suggestion", "why", "file",
        "file_name", "picture", "changed", "time"}}
    # And no other panel's.
    assert not any("questions" in panel.blocks for panel in others)


def test_the_marks_and_the_leads_are_these():
    # The App has an icon for each mark, and draws each lead its own way.
    assert (*MARKS,) == ("queue", "memory", "context", "usage", "files",
                         "calendar", "mail", "tool")
    assert LEADS == {"title": "title", "time": "time", "who": "note",
                     "picture": "picture"}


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
    assert made.blocks == {"text": {"text"}}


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
    assert (made.mark, made.lead) == ("calendar", "time")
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
    # Of a list alone is a lead needed, so none of these is refused by it.
    lead = "title" if "list" in changed.get("blocks", ["list"]) else None
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**EVENTS, "lead": lead, **changed})
    assert "lead" not in str(raised.value) or "extra" in changed


@pytest.mark.parametrize("missing", ["id", "title", "mark", "source",
                                     "shown", "blocks"])
def test_a_definition_without_a_member_it_needs_is_refused(missing):
    with pytest.raises(DefinitionRefused, match="a definition holds"):
        definition_of({key: value for key, value in EVENTS.items()
                       if key != missing})


# What it says it is, and what leads.


@pytest.mark.parametrize("mark", MARKS)
def test_a_definition_the_server_fills_by_itself_takes_each_mark(mark):
    assert definition_of({**ROWS, "mark": mark}).mark == mark


@pytest.mark.parametrize("source", [TOOL, PROVIDER])
def test_a_definition_of_another_source_takes_each_but_what_the_agent_asks_has(
        source):
    # So that none is drawn as the panel of what the agent asks.
    given = {key: value for key, value in EVENTS.items() if key != "asks"}
    asking, *others = MARKS
    for mark in others:
        assert definition_of({**given, "source": source,
                              "mark": mark}).mark == mark
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**given, "source": source, "mark": asking})
    assert str(raised.value) == \
        "events: the mark queue is of a definition whose source is own"


@pytest.mark.parametrize("mark", [None, "", "gmail", "Mail", "events", 3,
                                  ["mail"], "https://example.com/a.png"],
                         ids=repr)
def test_a_mark_of_another_word_is_refused_with_the_words_there_are(mark):
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**EVENTS, "mark": mark})
    assert str(raised.value) == (
        "events: its mark is one of queue, memory, context, usage, files, "
        "calendar, mail, tool")


# A panel the server fills by itself, whose list takes every field.
ROWS = {"id": "rows", "title": "Rows", "mark": "files", "source": "own",
        "shown": True, "lead": "title", "blocks": {"list": [
            "title", "note", "detail", "time", "until", "picture"]}}


@pytest.mark.parametrize("lead, needs", LEADS.items())
def test_a_lead_needs_its_field_among_those_the_list_takes(lead, needs):
    assert definition_of({**ROWS, "lead": lead}).lead == lead
    if needs == "title":  # Every item has one.
        return
    without = [field for field in ROWS["blocks"]["list"] if field != needs]
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**ROWS, "lead": lead, "blocks": {"list": without}})
    assert str(raised.value) == \
        f"rows: the lead {lead} needs the list's {needs}"


@pytest.mark.parametrize("given", [{}, {"lead": None}, {"lead": "note"},
                                   {"lead": "Title"}, {"lead": ["title"]}],
                         ids=repr)
def test_a_definition_that_may_hold_a_list_says_what_leads_it(given):
    without = {key: value for key, value in ROWS.items() if key != "lead"}
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**without, **given})
    assert str(raised.value) == (
        "rows: a definition that may hold a list has a lead, one of title, "
        "time, who, picture")


def test_a_lead_is_refused_where_there_is_no_list():
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**ROWS, "blocks": {"text": ["text"]}})
    assert str(raised.value) == \
        "rows: lead is of a definition that may hold a list"


@pytest.mark.parametrize("lead", ["title", "picture"])
def test_a_panel_the_provider_fills_takes_no_picture(lead):
    # What fills it can be a stranger's mail.
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**ROWS, "source": "provider", "shown": False,
                       "lead": lead})
    assert str(raised.value) == \
        "rows: a panel the provider fills takes no picture"


@pytest.mark.parametrize("source", [TOOL, PROVIDER])
@pytest.mark.parametrize("fields", [
    ["number", "asks", "question", "time"],
    ["number", "asks", "question", "time", "file", "picture"]],
    ids=["no picture", "a picture"])
def test_only_a_panel_the_server_fills_by_itself_asks_the_user(source,
                                                               fields):
    asking = {**ROWS, "source": source, "shown": False, "blocks": {
        "text": ["text"], "questions": fields}}
    del asking["lead"]
    with pytest.raises(DefinitionRefused) as raised:
        definition_of(asking)
    assert str(raised.value) == (
        "rows: a definition whose source is not own takes no questions, "
        "since a stranger's words can fill its panel, and only the agent "
        "asks the user for anything")
    # And the server's own has no lead.
    assert definition_of({**asking, "source": OWN}).lead is None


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
    lambda data: data.update(tool=None),
    lambda data: data["tool"].pop("mark"),
    lambda data: data["tool"].update(mark="fares"),
    lambda data: data["tool"].update(mark="queue"),
    lambda data: data["tool"].update(lead="title"),
    lambda data: data["tool"].update(blocks={"list": ["title"]}),
    lambda data: data["tool"].update(blocks={
        "questions": ["number", "asks", "question", "time"]})],
    ids=["no generic", "no panels", "extra", "no list", "one id twice",
         "one tool twice", "generic with an id", "generic of null",
         "generic with no mark", "generic of another mark",
         "generic with the mark of what is asked",
         "generic with a lead and no list",
         "generic with a list and no lead", "generic that asks"])
def test_definitions_of_another_form_are_refused(change):
    with pytest.raises(DefinitionRefused):
        definitions_of(altered(change))


def test_the_generic_panel_may_hold_a_list_with_a_lead_as_any_other():
    made = definitions_of(altered(lambda data: data["tool"].update(
        blocks={"list": ["title", "time"]}, lead="time")))
    assert made.of_tool("connection:fares", "fares").lead == "time"
