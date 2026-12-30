"""The three operations over every collection there is, as the protocol has
them, with collections that are made up at random and with those that ship."""

import json
from datetime import date

import pytest

from hudson.core.collecting import Collections
from hudson.core.collection import Collection
from hudson.core.definitions import definition_of, shipped
from hudson.core.once import Once
from hudson.core.tool import HIGHEST, Content, Panel, Refused
from support import Agent, a_word, made_up

READ_ALL = "read_collection"
SAVE = "save_to_collection"
REMOVE = "remove_from_collection"
MARK = "xanthippe"


def over(store, *definitions):
    return Collections(Collection(each, Once(store.part(each.id)))
                       for each in definitions)


@pytest.fixture
def two():
    return made_up(), made_up(day=False)


@pytest.fixture
def tool(store, two):
    return over(store, *(definition_of(each.data) for each in two))


@pytest.fixture(params=["auto", "legacy"])
def agent(request, serve, tool):
    return Agent(serve(tool).port, mode=request.param)


def test_the_three_operations_are_listed_over_every_collection(agent, two):
    listed = agent.operations()
    assert list(listed) == [READ_ALL, SAVE, REMOVE]
    assert [each.annotations.read_only_hint for each in listed.values()] == \
        [True, False, False]
    for each in listed.values():
        assert each.annotations.open_world_hint is False
        for made in two:
            assert f"- {made.id}: {made.data['kept']['holds']}" in \
                each.description
        assert each.input_schema["properties"]["collection"]["enum"] == \
            [made.id for made in two]
        # A model's provider takes no schema that chooses at its top.
        assert not {"oneOf", "anyOf", "allOf"} & set(each.input_schema)


def test_the_bounds_of_a_write_are_told(agent):
    listed = agent.operations()
    save, remove = listed[SAVE].description, listed[REMOVE].description
    for told in ("as the user speaks of it, without asking",
                 "say in your reply that it was saved",
                 "Never save one for a name that is only mentioned"):
        assert told in save
    assert "only when the user asks" in remove


def test_when_an_item_is_saved_is_told_by_what_saves_it_alone(agent, two):
    """Each collection's own, since a read and a removal have another time."""
    listed = agent.operations()
    for made in two:
        saved = made.data["kept"]["saved"]
        assert [name for name, each in listed.items()
                if saved in each.description] == [SAVE]


def test_what_stays_and_what_a_read_gives_is_told(agent):
    """In the words that a model does the right thing by."""
    listed = agent.operations()
    read, save = listed[READ_ALL], listed[SAVE]
    for told in ("Call it with no arguments to learn the fields and the "
                 "statuses of each.",
                 "those with no time first, then by their time"):
        assert told in read.description
    for told in ("What you leave out stays as it was, so give an item's "
                 "start and its end together when you move it.",
                 f"Call {READ_ALL} with no arguments for the fields and the "
                 f"statuses of each."):
        assert told in save.description
    assert read.input_schema["properties"]["words"]["description"] == (
        "Only the items whose lines and prose hold every one of these, as a "
        "word or a part of one, in any case.")
    assert save.output_schema["properties"]["was"]["properties"]["fields"][
        "description"] == (
            "What the fields that you gave or edited held before, whole. One "
            "that is not here had nothing.")


def test_what_a_status_that_is_open_is_is_told(agent):
    """By what it is, and not by where the item is seen, since its panel has
    its own day alone."""
    day = agent.operations()[READ_ALL].output_schema["properties"][
        "collections"]["items"]["properties"]["day"]
    assert day["properties"]["open"]["description"] == (
        "The statuses in which an item is still open once its day is over.")


def test_an_item_that_is_moved_by_its_start_alone_leaves_its_end(agent, two):
    """And so is of both days, as the save's description has it."""
    made, _ = two
    of = {"collection": made.id}

    def on(day):
        items = agent.call(READ_ALL, {**of, "day": day})["items"]
        return [each["number"] for each in items if "from_before" not in each]
    agent.call(SAVE, {**of, "fields": {
        made.name: "lunch", made.start: "2026-12-28T12:30+08:00",
        made.end: "2026-12-28T13:30+08:00"}})
    start = {made.start: "2026-12-27T12:30+08:00"}
    agent.call(SAVE, {**of, "number": 1, "fields": start})
    assert (on("2026-12-27"), on("2026-12-28")) == ([1], [1])
    agent.call(SAVE, {**of, "number": 1, "fields": {
        **start, made.end: "2026-12-27T13:30+08:00"}})
    assert (on("2026-12-27"), on("2026-12-28")) == ([1], [])


def test_a_field_that_a_page_leaves_out_is_not_told_as_having_nothing(agent):
    """Where it holds prose, which the page only names."""
    page = agent.operations()[READ_ALL].output_schema["properties"]["items"]
    assert "neither here nor in `prose` has nothing" in \
        page["items"]["properties"]["fields"]["description"]


def test_what_a_collection_holds_is_told_by_a_read_of_nothing(agent, two):
    told = agent.call(READ_ALL)["collections"]
    for made, each in zip(two, told, strict=True):
        kept = made.data["kept"]
        assert {name: each[name] for name in ("id", "title", "one")} == {
            name: made.data[name] for name in ("id", "title", "one")}
        assert (each["holds"], each["name"], each["statuses"]) == (
            kept["holds"], kept["name"], kept["statuses"])
        assert each.get("day") == kept.get("day")
        assert [(field["name"], field["needed"])
                for field in each["fields"]] == [
            (name, name == made.name) for name in kept["fields"]]
        assert {field["name"]: field["takes"] for field in each["fields"]
                }[made.line].startswith("one line of text")


def test_an_item_is_saved_read_changed_and_removed(agent, two):
    made, _ = two
    of = {"collection": made.id}
    fields = {made.name: "a thing", made.start: "2026-12-26T09:00+08:00",
              made.prose: "one\ntwo"}
    saved = agent.call(SAVE, {**of, "fields": fields})
    assert (saved["number"], saved["revision"]) == (1, 1)
    [item] = agent.call(READ_ALL, {**of, "day": "2026-12-26"})["items"]
    assert item == saved["item"] and item["prose"] == [made.prose]
    assert agent.call(READ_ALL, {**of, "number": 1})["item"]["fields"] == \
        fields
    saved = agent.call(SAVE, {
        **of, "number": 1, "status": made.statuses[1],
        "fields": {made.start: None, made.line: "a line"},
        "edits": [{"field": made.prose, "old": "one", "new": "1"}]})
    assert saved["was"] == {"status": made.statuses[0], "fields": {
        made.start: "2026-12-26T09:00+08:00", made.prose: "one\ntwo"}}
    assert agent.call(READ_ALL, {
        **of, "status": made.statuses[1], "words": "LINE thing"}
        )["items"] == [saved["item"]]
    whole = agent.call(READ_ALL, {**of, "number": 1})["item"]
    assert agent.call(REMOVE, {**of, "number": 1}) == {
        "number": 1, "revision": 2, "item": whole}
    assert agent.call(READ_ALL, of) == {"items": []}


def test_the_two_have_items_of_their_own(agent, two):
    for made in two:
        for _ in range(2):
            agent.call(SAVE, {"collection": made.id,
                              "fields": {made.name: f"of {made.id}"}})
    agent.call(REMOVE, {"collection": two[0].id, "number": 1})
    for made, numbers in zip(two, ([2], [2, 1])):
        items = agent.call(READ_ALL, {"collection": made.id})["items"]
        assert sorted(each["number"] for each in items) == sorted(numbers)
        assert {each["fields"][made.name] for each in items} == {
            f"of {made.id}"}


def test_the_rest_of_a_reading_is_read_by_its_cursor(agent, two, store):
    made, _ = two
    with store.part(made.id).writing() as writing:
        for _ in range(51):
            writing.add({"status": made.statuses[0],
                         "fields": {made.name: "x"}})
    first = agent.call(READ_ALL, {"collection": made.id})
    rest = agent.call(READ_ALL, {"collection": made.id,
                                 "cursor": first["next"]})
    assert len(first["items"]) == 50 and len(rest["items"]) == 1
    assert "next" not in rest


@pytest.mark.parametrize("operation, asked, told", [
    (READ_ALL, {"collection": MARK}, "collection does not fit"),
    (READ_ALL, {"status": "x"}, "Give collection too"),
    (READ_ALL, {"number": 1}, "Give collection too"),
    (READ_ALL, {"collection": None, "number": 1, "words": MARK},
     "number stands with collection alone"),
    (READ_ALL, {"collection": None, "number": 1, "cursor": MARK},
     "number stands with collection alone"),
    (READ_ALL, {"collection": None, "number": 0}, "number does not fit"),
    *((operation, {"collection": None, "number": number}, told)
      for operation in (READ_ALL, SAVE, REMOVE) for number, told in [
          (1.0, 'number does not fit the operation\'s schema, by its rule '
                'type: "integer"'),
          (HIGHEST + 1, f"number does not fit the operation's schema, by its "
                        f"rule maximum: {HIGHEST}"),
          (HIGHEST, "has no item under that number")]),
    *((READ_ALL, {"collection": None, "day": day}, "day takes a date alone")
      for day in ("20261226", "2026-W52-6")),
    (READ_ALL, {"collection": None, "words": " "}, "words does not fit"),
    (READ_ALL, {"collection": None, MARK: 1}, "What was given does not fit"),
    (SAVE, {}, "What was given does not fit"),
    (SAVE, {"collection": None, "fields": {}}, "fields does not fit"),
    (SAVE, {"collection": None, "fields": {MARK: MARK}},
     "One of the fields given is none"),
    (SAVE, {"collection": None, "number": 1, "edits": []},
     "edits does not fit"),
    (SAVE, {"collection": None, "number": 1, "edits": [
        {"field": MARK, "old": "", "new": ""}]}, "edits[0].old does not fit"),
    (SAVE, {"collection": None, "number": 1, "edits": [
        {"field": MARK, "old": "a", "new": "b"}] * 21}, "edits does not fit"),
    (SAVE, {"collection": None, "number": True}, "number does not fit"),
    (REMOVE, {"collection": None}, "What was given does not fit"),
    (REMOVE, {"collection": None, "number": 1}, "has no item under that"),
])
def test_what_is_asked_wrong_is_refused_in_one_sentence(agent, two,
                                                        operation, asked,
                                                        told):
    """With nothing in it of what was given."""
    if "collection" in asked and asked["collection"] is None:
        asked = {**asked, "collection": two[0].id}
    result = agent.result(operation, asked)
    [block] = result.content
    assert result.is_error and told in block.text
    assert MARK not in block.text


def test_a_write_that_is_sent_twice_is_told_its_numbers_alone(agent, two):
    made, _ = two
    of = {"collection": made.id}
    for operation, asked in [
            (SAVE, {**of, "fields": {made.name: MARK}}),
            (SAVE, {**of, "number": 1, "fields": {made.name: "x"}}),
            (REMOVE, {**of, "number": 1})]:
        call = a_word()
        first = agent.call(operation, asked, call)
        assert agent.call(operation, asked, call) == {
            "number": 1, "revision": first["revision"], "already":
            "This change was made when the same call came before, and was "
            "not made again. The numbers are as it left them. Read it for "
            "what it says now."}


# The panels.

def test_each_collection_that_is_shown_has_a_panel(store, defined):
    """By its own ID, and read for a day. One that is not shown has none."""
    made = made_up(shown=True), made_up(), made_up(shown=True)
    tool = over(store, *map(defined, made))
    assert tool.panels() == tuple(Panel(
        id=each.id, title=each.data["title"], icon=each.icon,
        size=each.data["shown"]["size"], shown=each.data["shown"]["shown"],
        rows=each.data["shown"]["rows"],
        blocks={"schedule": ("number", "title", "time", "until", "done")},
        day=True, empty=tuple(each.data["shown"]["empty"]))
        for each in (made[0], made[2]))


def test_a_panel_is_read_for_what_its_own_collection_has(store, defined):
    made = made_up(shown=True), made_up(shown=True)
    tool = over(store, *map(defined, made))
    for each in made:
        tool.call(SAVE, {"collection": each.id, "status": each.shown[0],
                         "fields": {each.name: f"of {each.id}",
                                    each.start: "2026-12-26"}}, None)
    for each in made:
        [block] = tool.read(each.id, date(2026, 12, 26)).blocks
        [group] = block["groups"]
        assert [thing["title"] for thing in group["items"]] == [
            f"of {each.id}"]
        assert tool.read(each.id, date(2026, 12, 27)) == Content(())


# Those that ship.

def test_the_descriptions_of_those_that_ship_are_whole(store):
    """Claude Code cuts one at 4,096 characters."""
    operations = over(store, *shipped()).operations()
    assert len(operations) == 3
    for each in operations:
        assert len(each.description) < 4096
        json.dumps([each.takes, each.gives])
        for definition in shipped():
            assert f"- {definition.id}: {definition.holds}" in \
                each.description


def test_the_agent_is_told_when_a_plan_is_saved_in_the_users_terms(store):
    [save] = [each for each in over(store, *shipped()).operations()
              if each.name == SAVE]
    for told in ("when the user says what they mean to do on a day, today or "
                 "a day that they name, whether or not they ask for it to be "
                 "saved",
                 "each thing is a plan of its own, in the order said",
                 "a time of day only where they said one",
                 "nothing invented",
                 "Save none for what is past, for a wish with no day or for a "
                 "question about planning"):
        assert told in save.description


def test_the_day_is_planned_through_the_collection_that_ships(store):
    tool = over(store, *shipped())
    plan = {"collection": "planner"}

    def on(day):
        items = tool.call(READ_ALL, {**plan, "day": day}, None)["items"]
        return [(each["fields"]["title"], each["status"],
                 each.get("from_before", False)) for each in items]
    for title, when in [("Dentist", "2026-12-28T15:00+08:00"),
                        ("Pack", "2026-12-28"), ("Flight", "2026-12-29")]:
        tool.call(SAVE, {**plan, "fields": {"title": title, "when": when}},
                  None)
    assert on("2026-12-28") == [("Pack", "planned", False),
                                ("Dentist", "planned", False)]
    tool.call(SAVE, {**plan, "number": 1, "status": "done"}, None)
    assert on("2026-12-29") == [("Flight", "planned", False),
                                ("Pack", "planned", True)]
    tool.call(SAVE, {**plan, "number": 2, "status": "dropped"}, None)
    assert on("2026-12-29") == [("Flight", "planned", False)]
    with pytest.raises(Refused, match="status takes planned, done or drop"):
        tool.call(SAVE, {**plan, "number": 2, "status": "over"}, None)


def test_what_was_left_and_what_was_dropped_is_on_no_panel_of_a_later_day(
        store):
    """Through the collection that ships. A day begins empty, and the agent
    is given what is still open all the same."""
    tool = over(store, *shipped())
    plan = {"collection": "planner"}

    def on(day):
        blocks = tool.read("planner", date.fromisoformat(day)).blocks
        return [(each["title"], each.get("done", False)) for block in blocks
                for group in block["groups"] for each in group["items"]]
    for title, more in [("Mend the sail", {}), ("Oil", {"status": "done"}),
                        ("Buy rope", {"status": "dropped"})]:
        tool.call(SAVE, {**plan, **more, "fields": {
            "title": title, "when": "2026-12-28"}}, None)
    assert on("2026-12-28") == [("Mend the sail", False), ("Oil", True)]
    assert on("2026-12-29") == []
    [left] = tool.call(READ_ALL, {**plan, "day": "2026-12-29"}, None)["items"]
    assert left["fields"]["title"] == "Mend the sail" and left["from_before"]
