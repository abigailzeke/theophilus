"""The dashboard's panel definitions (theophilus.panel_definitions): those
that ship, as data in the package; the form of one, and what it refuses;
what its mark, its lead, its size, its rows, its count and its tool may be,
and what it takes of a schedule; and that the form takes a definition the
provider would fill, of which none ships."""

import json
from functools import partial
from importlib import resources

import pytest

from theophilus import panel_definitions
from theophilus.plain_text import is_line
from theophilus.panel_blocks import MOST_ITEMS
from theophilus.panel_definitions import (
    DEFINITIONS,
    LEADS,
    MARKS,
    OWN,
    PROVIDER,
    SIZES,
    SOURCES,
    TOOL,
    TOOL_ID,
    DefinitionRefused,
)
from theophilus.tool_registry import KINDS, kind_and_name, tool_id

# A panel as the provider would fill one: made up, and shipped nowhere.
EVENTS = {"id": "events", "title": "Events", "mark": "calendar",
          "size": "tall", "source": "provider", "shown": False,
          "lead": "time",
          "tool": "account:claude.ai Example Diary",
          "blocks": {"list": ["title", "note", "time", "until"]},
          "asks": {"instruction": "Give the next five events.",
                   "tools": ["list_events"], "drops_passed": True}}


# A stand-in for what reads a tool's ID, which knows the one tool above; and
# what reads the definitions, each with it.
READ_TOOL = {EVENTS["tool"]: ("a kind", "a name")}.get
definition_of, definitions_of, shipped = (
    partial(read, read_tool=READ_TOOL) for read in (
        panel_definitions.definition_of, panel_definitions.definitions_of,
        panel_definitions.shipped))


def test_six_panels_ship_shown_and_filled_by_the_server_itself():
    panels = shipped().panels
    assert [(panel.id, panel.title, panel.source, panel.shown, panel.tool)
            for panel in panels] == [
        ("queue", "Work queue", OWN, True, None),
        ("memory", "Memory", OWN, True, None),
        ("context", "Context", OWN, True, None),
        ("usage", "Usage", OWN, True, None),
        ("subagents", "Subagents", OWN, True, None),
        ("files", "Recent files", OWN, True, None)]


def test_each_that_ships_says_what_it_is_about_and_what_leads_its_list():
    definitions = shipped()
    assert [(panel.id, panel.mark, panel.lead)
            for panel in definitions.panels] == [
        ("queue", "queue", None), ("memory", "memory", None),
        ("context", "context", None), ("usage", "usage", None),
        ("subagents", "subagents", "title"), ("files", "files", "picture")]
    made = definitions.of_tool("connection:fares", "fares")
    assert (made.mark, made.lead) == ("tool", None)


def test_each_that_ships_says_how_its_tile_is_and_whether_it_counts():
    definitions = shipped()
    assert [(panel.id, panel.size, panel.rows, panel.count)
            for panel in definitions.panels] == [
        ("queue", "wide", 3, True), ("memory", "small", None, False),
        ("context", "small", None, False), ("usage", "small", None, False),
        ("subagents", "small", None, False), ("files", "wide", None, False)]
    made = definitions.of_tool("connection:fares", "fares")
    assert (made.size, made.rows, made.count) == ("small", None, False)


def test_what_the_agent_asks_is_a_block_of_questions_and_no_list():
    first, *others = shipped().panels
    assert first.blocks == {"text": {"text"}, "questions": {
        "number", "revision", "asks", "question", "suggestion", "why",
        "file", "file_name", "media_type", "bytes", "picture", "changed",
        "time", "answered"}}
    # And no other panel's.
    assert not any("questions" in panel.blocks for panel in others)


def test_the_recent_files_are_a_list_of_files_that_a_press_opens():
    [files] = [panel for panel in shipped().panels if panel.id == "files"]
    assert files.blocks == {"text": {"text"}, "list": {
        "title", "time", "file", "media_type", "bytes", "picture",
        "changed", "refused"}}


def test_the_subagents_are_a_status_and_a_list_that_opens_nothing():
    [subagents] = [panel for panel in shipped().panels
                   if panel.id == "subagents"]
    assert subagents.blocks == {
        "status": {"tone", "text", "note", "time"},
        "list": {"title", "note", "detail", "time", "tone"},
        "text": {"text"}}


def test_the_marks_the_leads_and_the_sizes_are_these():
    # The App has an icon for each mark, and draws each lead and each size
    # its own way.
    assert MARKS == ("queue", "memory", "context", "usage", "files",
                     "calendar", "mail", "subagents", "tool")
    assert LEADS == {"title": "title", "time": "time", "who": "note",
                     "picture": "picture"}
    assert SIZES == ("small", "wide", "tall")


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
    {"blocks": {"pairs": ["name"]}}, {"blocks": {"list": [["title"]]}},
    {"source": "own", "asks": None, "blocks": {"questions": [
        "number", "asks", "question", "time"]}}],
    ids=repr)
def test_a_definition_of_another_form_is_refused(changed):
    # Of a list alone is a lead needed, so none of these is refused by it.
    lead = "title" if "list" in changed.get("blocks", ["list"]) else None
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**EVENTS, "lead": lead, **changed})
    assert "lead" not in str(raised.value) or "extra" in changed


@pytest.mark.parametrize("missing", ["id", "title", "mark", "size",
                                     "source", "shown", "blocks"])
def test_a_definition_without_a_member_it_needs_is_told_which(missing):
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({key: value for key, value in EVENTS.items()
                       if key != missing})
    # And whose it is, by its title where the ID is what is missing.
    whose = "Events" if missing == "id" else "events"
    assert str(raised.value) == f"{whose}: it has no {missing}"


def test_a_definition_is_told_each_member_it_lacks_and_each_it_may_not_hold():
    for data, said in (
            ({"id": "events", "title": "Events", "shown": False},
             "events: it has no blocks, mark, size, source"),
            ({"mark": "mail"}, "a definition: it has no blocks, id, shown, "
                               "size, source, title"),
            ({**EVENTS, "interval": 15, "colour": "green"},
             "events: it may not hold colour, interval, since each member is "
             "one of asks, blocks, count, id, lead, mark, rows, shown, size, "
             "source, title, tool"),
            (["events"], "a definition is an object of blocks, id, mark, "
                         "shown, size, source, title")):
        with pytest.raises(DefinitionRefused) as raised:
            definition_of(data)
        assert str(raised.value) == said


# What it says it is, and what leads.


@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize("mark", MARKS)
def test_a_definition_of_any_source_takes_each_mark(source, mark):
    given = {key: value for key, value in EVENTS.items() if key != "asks"}
    assert definition_of({**given, "source": source,
                          "mark": mark}).mark == mark


@pytest.mark.parametrize("mark", [None, "", "gmail", "Mail", "events", 3,
                                  ["mail"], "https://example.com/a.png"],
                         ids=repr)
def test_a_mark_of_another_word_is_refused_with_the_words_there_are(mark):
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**EVENTS, "mark": mark})
    assert str(raised.value) == (
        "events: its mark is one of queue, memory, context, usage, files, "
        "calendar, mail, subagents, tool")


# A panel the server fills by itself, whose list takes every field.
ROWS = {"id": "rows", "title": "Rows", "mark": "files", "size": "wide",
        "source": "own", "shown": True, "lead": "title", "blocks": {"list": [
            "title", "note", "detail", "time", "until", "file", "media_type",
            "bytes", "picture"]}}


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


# How large its tile is, how many rows that shows, and whether it counts.


@pytest.mark.parametrize("size", SIZES)
def test_a_definition_takes_each_size(size):
    assert definition_of({**EVENTS, "size": size}).size == size


@pytest.mark.parametrize("size", [None, "", "large", "Small", 2, ["small"]],
                         ids=repr)
def test_a_size_of_another_word_is_refused_with_the_words_there_are(size):
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**EVENTS, "size": size})
    assert str(raised.value) == "events: its size is one of small, wide, tall"


ASKING = {**{key: value for key, value in ROWS.items() if key != "lead"},
          "blocks": {"text": ["text"], "questions": [
              "number", "revision", "asks", "question", "time"]}}


# A panel that holds a day in rows, with every field a thing of it has.
DAY = {**ASKING, "blocks": {"schedule": ["number", "title", "time", "until",
                                         "done"]}}


@pytest.mark.parametrize("given", [ROWS, ASKING, DAY],
                         ids=["list", "questions", "schedule"])
def test_a_definition_that_may_hold_rows_may_say_how_many_are_shown(given):
    for rows in (1, MOST_ITEMS):
        assert definition_of({**given, "rows": rows}).rows == rows
    assert definition_of(given).rows is None


@pytest.mark.parametrize("rows", [0, -1, MOST_ITEMS + 1, 2.0, "3", True,
                                  None, [3]], ids=repr)
def test_rows_that_are_no_number_a_block_can_hold_are_refused(rows):
    # Of a schedule too, though a block of that holds more.
    for given in (ROWS, DAY):
        with pytest.raises(DefinitionRefused) as raised:
            definition_of({**given, "rows": rows})
        assert str(raised.value) == \
            "rows: rows is a whole number from 1 to 10"


def test_rows_are_refused_where_no_block_has_any():
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**ASKING, "rows": 3, "blocks": {
            "text": ["text"], "pairs": ["name", "value"]}})
    assert str(raised.value) == \
        "rows: rows is of a definition that may hold a list, questions or a " \
        "schedule"


# A day in rows.


@pytest.mark.parametrize("source", SOURCES)
def test_a_definition_of_any_source_may_hold_a_schedule(source):
    # Nothing in one is of a file, and none of it asks the user for anything.
    made = definition_of({**DAY, "source": source, "shown": False})
    assert (made.source, made.lead, made.blocks) == (source, None, {
        "schedule": {"number", "title", "time", "until", "done"}})


@pytest.mark.parametrize("fields", [
    ["number", "title"], ["title", "number", "time"],
    ["number", "title", "done"]], ids="+".join)
def test_a_schedule_takes_a_number_a_title_and_any_of_the_rest(fields):
    made = definition_of({**DAY, "blocks": {"schedule": fields}})
    assert made.blocks == {"schedule": set(fields)}


@pytest.mark.parametrize("fields", [
    [], ["number"], ["title"], ["title", "time", "until", "done"],
    ["number", "title", "day"], ["number", "title", "total"],
    ["number", "title", "groups"], ["number", "title", "items"],
    ["number", "title", "note"], ["number", "title", "file"]],
    ids=lambda fields: "+".join(fields) or "none")
def test_a_schedule_takes_no_field_that_its_things_do_not_have(fields):
    # What the block has of its own comes with it, and no definition names it.
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**DAY, "blocks": {"schedule": fields}})
    assert str(raised.value) == ("rows: schedule takes fields it does not "
                                 "have, or not those it needs")


@pytest.mark.parametrize("lead", LEADS)
def test_a_schedule_has_no_lead(lead):
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**DAY, "lead": lead})
    assert str(raised.value) == \
        "rows: lead is of a definition that may hold a list"


@pytest.mark.parametrize("source", SOURCES)
def test_a_definition_of_any_source_may_have_it_count_what_waits(source):
    given = {key: value for key, value in EVENTS.items() if key != "asks"}
    given["source"] = source
    assert definition_of({**given, "count": True}).count is True
    assert definition_of({**given, "count": False}).count is False
    assert definition_of(given).count is False


@pytest.mark.parametrize("count", [None, 1, 0, "true", 34], ids=repr)
def test_a_count_that_is_not_true_or_false_is_refused(count):
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**EVENTS, "count": count})
    assert str(raised.value) == "events: count is true or false"


@pytest.mark.parametrize("fields, said", [
    (["picture"], "picture"), (["file"], "file"),
    (["media_type"], "media_type"), (["bytes"], "bytes"),
    (["changed"], "changed"), (["refused"], "refused"),
    (["note", "file", "media_type", "bytes", "picture", "changed",
      "refused"],
     "bytes, changed, file, media_type, picture, refused")],
    ids=lambda given: "+".join(given) if isinstance(given, list) else "")
def test_a_panel_the_provider_fills_takes_no_file_and_no_picture(fields,
                                                                 said):
    # What fills it can be a stranger's mail.
    given = {**ROWS, "blocks": {"list": ["title", *fields]}}
    for lead in ("title", "picture") if "picture" in fields else ("title",):
        with pytest.raises(DefinitionRefused) as raised:
            definition_of({**given, "source": "provider", "shown": False,
                           "lead": lead})
        assert str(raised.value) == \
            f"rows: a panel the provider fills takes no {said}"
        # And the server's own may.
        assert definition_of({**given, "lead": lead}).source == OWN


@pytest.mark.parametrize("source", [TOOL, PROVIDER])
@pytest.mark.parametrize("fields", [
    ["number", "revision", "asks", "question", "time"],
    ["number", "revision", "asks", "question", "time", "file", "picture"]],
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


# The tool it shows.


@pytest.mark.parametrize("kind", KINDS)
def test_a_definition_may_show_a_tool_of_each_kind_the_registry_has(kind):
    tool = tool_id(kind, "fares")
    assert definition_of({**EVENTS, "tool": tool},
                         read_tool=kind_and_name).tool == tool


@pytest.mark.parametrize("tool", ["fares", "account:", ":fares",
                                  "Account:fares", "harbour:fares"])
def test_a_tool_whose_id_the_registry_cannot_read_is_refused(tool):
    # So that where a panel's tool comes from is always known.
    with pytest.raises(DefinitionRefused) as raised:
        definition_of({**EVENTS, "tool": tool}, read_tool=kind_and_name)
    assert str(raised.value) == ("events: its tool is a tool's ID, its kind "
                                 "and its name, as connection:fares")
    # What it is told such an ID looks like is one.
    assert kind_and_name(TOOL_ID) == ("connection", "fares")


@pytest.mark.parametrize("kind", KINDS)
def test_a_definition_has_a_tools_id_only_where_it_shows_that_tool(kind):
    # The tool has a panel of its own by that ID, and an ID is one panel's.
    id = tool_id(kind, "fares")
    without = {key: value for key, value in EVENTS.items() if key != "tool"}
    for data in (without, {**EVENTS, "tool": tool_id(kind, "trains")}):
        with pytest.raises(DefinitionRefused) as raised:
            definition_of({**data, "id": id}, read_tool=kind_and_name)
        assert str(raised.value) == (
            f"{id}: its ID is that of a tool which it does not show, and "
            f"which has a panel of its own")
    made = definition_of({**EVENTS, "id": id, "tool": id},
                         read_tool=kind_and_name)
    assert (made.id, made.tool) == (id, id)


def test_what_a_tools_id_is_is_for_the_reader_given_to_say():
    # A definition knows nothing of the registry, nor of its kinds.
    read_tool = {"a ferry": ("a boat", "")}.get
    assert definition_of({**EVENTS, "tool": "a ferry"},
                         read_tool=read_tool).tool == "a ferry"
    for read in (definition_of,
                 lambda data: definitions_of(altered(
                     lambda shipped: shipped["panels"].append(data)))):
        with pytest.raises(DefinitionRefused, match="a tool's ID"):
            read({**EVENTS, "tool": "account:claude.ai Another Diary"})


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
    lambda data: data["tool"].pop("size"),
    lambda data: data["tool"].update(size="large"),
    lambda data: data["tool"].update(rows=3),
    lambda data: data["tool"].update(count=True),
    lambda data: data["tool"].update(count=False),
    lambda data: data["tool"].update(lead="title"),
    lambda data: data["tool"].update(blocks={"list": ["title"]}),
    lambda data: data["tool"].update(blocks={
        "questions": ["number", "revision", "asks", "question", "time"]})],
    ids=["no generic", "no panels", "extra", "no list", "one id twice",
         "one tool twice", "generic with an id", "generic of null",
         "generic with no mark", "generic of another mark",
         "generic with no size", "generic of another size",
         "generic with rows and no list", "generic that counts",
         "generic that says it does not count",
         "generic with a lead and no list",
         "generic with a list and no lead", "generic that asks"])
def test_definitions_of_another_form_are_refused(change):
    with pytest.raises(DefinitionRefused):
        definitions_of(altered(change))


@pytest.mark.parametrize("change, said", [
    (lambda data: data["tool"].pop("size"), "it has no size"),
    (lambda data: data["tool"].update(count=True),
     "it may not hold count, since each member is one of blocks, lead, mark, "
     "rows, shown, size, source")], ids=["no size", "a count"])
def test_the_generic_definition_is_told_as_its_own_what_is_wrong(change,
                                                                 said):
    with pytest.raises(DefinitionRefused) as raised:
        definitions_of(altered(change))
    assert str(raised.value) == f"the generic definition: {said}"


def test_the_generic_panel_may_hold_a_list_with_a_lead_as_any_other():
    made = definitions_of(altered(lambda data: data["tool"].update(
        blocks={"list": ["title", "time"]}, lead="time", rows=3)))
    fares = made.of_tool("connection:fares", "fares")
    assert (fares.lead, fares.rows) == ("time", 3)
