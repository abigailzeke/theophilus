"""A made-up collection over a store of its own: what a save, a removal and a
read of it do, at each limit and one past it, and what each refuses. Its
fields, its statuses and its words are drawn at random, so that nothing here
can lean on a collection that ships."""

import random
from datetime import date, datetime, timedelta, timezone

import pytest

from hudson.core.collection import Collection
from hudson.core.definitions import definition_of
from hudson.core.once import Once
from hudson.core.tool import NOTHING_CHANGED, Content, Refused
from support import drawn, drawn_line, made_up, seeds

MARK = "xanthippe"


@pytest.fixture
def made():
    return made_up()


@pytest.fixture
def one(store, made):
    return Collection(definition_of(made.data), Once(store.part(made.id)))


def save(one, call=None, **asked):
    return one.save(asked, call)


def number(one, made, name="a thing", **more):
    """The number of a new item."""
    return save(one, fields={made.name: name, **more})["number"]


def every(one):
    """Every item there is, whole."""
    return [one.item(each["number"]) for each in pages(one)]


def pages(one, **asked):
    """The items of every page of a reading."""
    items, more = [], {}
    while True:
        page = one.page({**asked, **more})
        assert len(page["items"]) == 50 or "next" not in page
        items += page["items"]
        if "next" not in page:
            return items
        more = {"cursor": page["next"]}


@pytest.fixture
def refused(one):
    """Sees a save refused, with all that is kept left as it was, and gives
    the sentence it was refused with, which has nothing of what was given."""
    def refused(**asked):
        before = every(one)
        with pytest.raises(Refused) as told:
            save(one, **asked)
        assert every(one) == before
        assert MARK not in str(told.value)
        return str(told.value)
    return refused


# A save.

def test_a_new_item_has_its_fields_and_the_first_status(one, made):
    text = "one\ntwo"
    given = {made.start: "2026-12-26", made.prose: text, made.name: "a thing"}
    saved = save(one, fields=given)
    fields = {made.name: "a thing", made.start: "2026-12-26"}
    assert saved == {"number": 1, "revision": 1, "item": {
        "number": 1, "revision": 1, "status": made.statuses[0],
        "fields": fields, "prose": [made.prose]}}
    assert one.item(1) == {"number": 1, "revision": 1,
                           "status": made.statuses[0],
                           "fields": {**fields, made.prose: text}}
    # In the order of the definition, whatever order they were given in.
    order = [name for name in made.data["kept"]["fields"] if name in given]
    assert list(one.item(1)["fields"]) == order


def test_a_new_item_has_another_status_where_one_is_given(one, made):
    for status in made.statuses:
        assert save(one, fields={made.name: "x"}, status=status)["item"][
            "status"] == status


def test_a_new_item_needs_its_name(one, made, refused):
    for asked in ({}, {"status": made.statuses[1]},
                  {"fields": {made.line: "x"}},
                  {"fields": {made.name: None, made.line: "x"}}):
        assert refused(**asked) == (
            f"The field {made.name} is needed by every item of the "
            f"collection {made.id}. {NOTHING_CHANGED} Give it.")


@pytest.mark.parametrize("which", ["line", "prose", "time"])
def test_every_field_that_is_needed_is_and_not_the_name_alone(store, made,
                                                              which):
    """Of a new item, and of one that is there, whatever would clear it."""
    needed = getattr(made, which)
    made.data["kept"]["fields"][needed]["needed"] = True
    one = Collection(definition_of(made.data), Once(store.part(made.id)))
    told = (f"The field {needed} is needed by every item of the collection "
            f"{made.id}. {NOTHING_CHANGED} Give it.")

    def refuses(**asked):
        with pytest.raises(Refused) as why:
            save(one, **asked)
        assert str(why.value) == told
    given = {made.name: "x", needed: "2026-12-26"}
    for fields in {made.name: "x"}, {**given, needed: None}:
        refuses(fields=fields)
    assert every(one) == []
    save(one, fields=given)
    refuses(number=1, fields={needed: None})
    if which == "prose":
        refuses(number=1, edits=[
            {"field": needed, "old": "2026-12-26", "new": ""}])
    assert one.item(1)["fields"] == given


def test_a_change_changes_what_it_is_given_and_no_more(one, made):
    save(one, fields={made.name: "x", made.line: "a", made.prose: "p",
                      made.time: "2026-12-26"}, status=made.statuses[1])
    saved = save(one, number=1, fields={made.line: "b", made.time: None,
                                        made.more: "m"})
    assert (saved["number"], saved["revision"]) == (1, 2)
    assert saved["was"] == {"fields": {made.line: "a",
                                       made.time: "2026-12-26"}}
    assert one.item(1) == {
        "number": 1, "revision": 2, "status": made.statuses[1],
        "fields": {made.name: "x", made.line: "b", made.prose: "p",
                   made.more: "m"}}
    saved = save(one, number=1, status=made.statuses[0])
    assert saved["was"] == {"fields": {}, "status": made.statuses[1]}
    assert one.item(1)["status"] == made.statuses[0]


def test_a_name_is_changed_and_never_cleared(one, made, refused):
    number(one, made)
    assert "is needed" in refused(number=1, fields={made.name: None})
    save(one, number=1, fields={made.name: "another"})
    assert one.item(1)["fields"] == {made.name: "another"}


def test_what_is_none_of_the_collections_is_refused_with_those_that_are(
        one, made, refused):
    number(one, made)
    names = list(made.data["kept"]["fields"])
    fields = (f"One of the fields given is none of the collection "
              f"{made.id}'s, which are {', '.join(names[:-1])} and "
              f"{names[-1]}. {NOTHING_CHANGED} Use those.")
    assert refused(fields={made.name: "x", MARK: MARK}) == fields
    assert refused(number=1, edits=[
        {"field": MARK, "old": MARK, "new": ""}]) == fields
    statuses = (f"status takes {', '.join(made.statuses[:-1])}"
                f"{' or ' if made.statuses[:-1] else ''}{made.statuses[-1]}")
    for asked in ({"fields": {made.name: "x"}}, {"number": 1}):
        assert refused(status=MARK, **asked).startswith(statuses)
    with pytest.raises(Refused, match=statuses):
        one.page({"status": MARK})


def test_a_field_that_does_not_fit_is_named_with_what_it_takes(one, made,
                                                               refused):
    for name, wrong, says in [
            (made.name, f"{MARK}\n", "one line of text"),
            (made.line, [MARK], "one line of text"),
            (made.prose, "", "text on as many lines"),
            (made.time, "tomorrow", "a date alone"),
            (made.start, "2026-12-26T09:00", "a date alone")]:
        assert f"The field {name} takes {says}" in refused(
            fields={made.name: "x", name: wrong})
    assert f"the field {made.line} keeps no control character" in refused(
        fields={made.name: "x", made.line: f"{MARK}\a"})
    assert f"The field {made.prose} would have 8,001 characters" in refused(
        fields={made.name: "x", made.prose: "é" * 8_001})


def test_an_item_that_is_not_there_is_none(one, made, refused):
    save(one, fields={made.name: "x"})
    one.remove(1, None)
    for asked in (1, 2):
        assert "has no item under that number" in refused(
            number=asked, fields={made.line: "x"})
        for do in one.item, lambda number: one.remove(number, None):
            with pytest.raises(Refused, match="no item under that number"):
                do(asked)


def test_a_save_that_gives_nothing_to_change_is_refused(one, made, refused):
    number(one, made)
    assert "Give what is to change" in refused(number=1)


def test_prose_is_changed_by_passages(one, made):
    save(one, fields={made.name: "x", made.prose: "a b c", made.more: "d"})
    saved = save(one, number=1, edits=[
        {"field": made.prose, "old": "a", "new": "1"},
        {"field": made.more, "old": "d", "new": "e\nf"},
        {"field": made.prose, "old": "1 b", "new": "2"}],
        fields={made.line: "l"})
    assert saved["was"] == {"fields": {made.prose: "a b c", made.more: "d"}}
    fields = one.item(1)["fields"]
    assert (fields[made.prose], fields[made.more], fields[made.line]) == (
        "2 c", "e\nf", "l")


def test_an_edit_that_leaves_nothing_clears_the_field(one, made):
    save(one, fields={made.name: "x", made.prose: "a\n"})
    save(one, number=1, edits=[{"field": made.prose, "old": "a", "new": ""}])
    assert one.item(1)["fields"] == {made.name: "x"}


def test_edits_of_which_one_cannot_be_made_change_nothing(one, made,
                                                          refused):
    """The first of them named by its place among all of them, and nothing
    of what the save gave beside them is changed, which it says."""
    save(one, fields={made.name: "x", made.prose: "a b", made.more: "c c"})
    good = {"field": made.prose, "old": "a", "new": "1"}
    beside = {"number": 1, "fields": {made.line: "new"},
              "status": made.statuses[1]}
    assert refused(**beside, edits=[
        good, {"field": made.more, "old": "c c", "new": "2"},
        {"field": made.prose, "old": MARK, "new": ""}]) == (
            f"edits[2].old is not in the text as the edits before it leave "
            f"it. {NOTHING_CHANGED} Read the whole of it, and give a passage "
            f"word for word.")
    assert refused(**beside, edits=[
        good, {"field": made.more, "old": "c", "new": "2"}]) == (
            f"edits[1].old is in the text more than once. {NOTHING_CHANGED} "
            f"Give more of the words round it, so that it is there once.")
    told = refused(number=1, edits=[good, {
        "field": made.prose, "old": "b", "new": "é" * 8_000}])
    assert f"The field {made.prose} would have 8,002 characters" in told
    assert "changes prose alone" in refused(number=1, edits=[
        good, {"field": made.line, "old": "x", "new": "y"}])
    assert "edits[0].old is not in the text" in refused(number=1, edits=[
        {"field": made.more, "old": MARK, "new": "y"}])


def test_a_field_stands_in_fields_or_in_edits_and_not_in_both(one, made,
                                                              refused):
    save(one, fields={made.name: "x", made.prose: "a"})
    assert f"The field {made.prose} stands in fields and in edits" in refused(
        number=1, fields={made.prose: "b"},
        edits=[{"field": made.prose, "old": "a", "new": "c"}])


def test_edits_are_of_an_item_that_is_there(one, made, refused):
    assert "edits change an item that is there" in refused(
        fields={made.name: "x"},
        edits=[{"field": made.prose, "old": "a", "new": "c"}])


def test_another_of_the_same_name_is_told_and_stops_nothing(one, made):
    """In any case, and in either form of a letter with a mark."""
    for name in ("Café", "another", "cafe\u0301", "CAFÉ"):
        saved = save(one, fields={made.name: name})
    assert saved["same_name"] == [1, 3]
    assert "same_name" not in save(one, number=2, fields={made.line: "x"})
    assert save(one, number=2, fields={made.name: "café"})["same_name"] == \
        [1, 3, 4]
    assert save(one, number=1, status=made.statuses[1])["same_name"] == \
        [2, 3, 4]


def test_a_collection_holds_5_000_items_and_not_one_more(one, made, store,
                                                         refused):
    with store.part(made.id).writing() as writing:
        for n in range(4_999):
            writing.add({"status": made.statuses[0],
                         "fields": {made.name: f"{n}"}})
    assert number(one, made) == 5_000
    with pytest.raises(Refused) as told:
        number(one, made)
    assert str(told.value) == (
        f"The collection {made.id} holds 5,000 items, which is the most. "
        f"{NOTHING_CHANGED} Ask the user what may go from it.")
    # One that is there is changed all the same, and another has its place.
    save(one, number=7, fields={made.line: "x"})
    one.remove(8, None)
    assert number(one, made) == 5_001


# What a save and a removal give back.

def a_field(chance, made, name):
    """A value of a field, drawn at random, but for the day's end."""
    if name in (made.start, made.time):
        return chance.choice(["2026-12-26", "2026-12-26T09:00+08:00",
                              "2024-02-29T23:59:59.5-03:30"])
    lines = name in (made.prose, made.more)
    while not any(map(str.isalnum, text := (drawn if lines else drawn_line)(
            chance.random(), chance.randint(1, 60)))):
        pass
    return text


@pytest.mark.parametrize("seed", seeds(5))
def test_what_was_replaced_is_enough_to_put_an_item_back(one, made, seed):
    """A field that the save gave, and that is not in what was, had
    nothing."""
    chance = random.Random(seed)
    names = [made.line, made.prose, made.more, made.start, made.time]

    def some(least):
        return chance.sample(names, chance.randint(least, len(names)))
    save(one, fields={made.name: "x", **{
        name: a_field(chance, made, name) for name in some(0)}})
    for _ in range(12):
        before = one.item(1)
        fields = {name: None if chance.random() < 0.3
                  else a_field(chance, made, name) for name in some(1)}
        asked = {"fields": fields}
        prose = [name for name in (made.prose, made.more)
                 if name in before["fields"] and name not in fields]
        if prose:
            asked["edits"] = [{"field": name, "old": before["fields"][name],
                               "new": chance.choice(["", "new"])}
                              for name in prose]
        if chance.random() < 0.5:
            asked["status"] = chance.choice(made.statuses)
        was = save(one, number=1, **asked)["was"]
        back = {**dict.fromkeys([*fields, *prose]), **was.pop("fields")}
        save(one, number=1, fields=back, **was)
        after = one.item(1)
        assert after.pop("revision") == before.pop("revision") + 2
        assert after == before


def test_a_removal_gives_the_item_whole_to_be_put_back(one, made):
    save(one, fields={made.name: "x", made.prose: "a\nb", made.line: "l",
                      made.start: "2026-12-26"}, status=made.statuses[1])
    save(one, number=1, fields={made.line: "m"})
    before = one.item(1)
    gone = one.remove(1, None)
    assert gone == {"number": 1, "revision": 2, "item": before}
    assert every(one) == []
    saved = save(one, fields=gone["item"]["fields"],
                 status=gone["item"]["status"])
    assert saved["number"] == 2
    assert one.item(2) == {**before, "number": 2, "revision": 1}


# A day.

@pytest.mark.parametrize("start, end, why", [
    (None, "2026-12-26", "needs the field"),
    ("2026-12-26", "2026-12-26T09:00Z", "must have the form that the field"),
    ("2026-12-26T09:00Z", "2026-12-26", "must have the form that the field"),
    ("2026-12-26", "2026-12-25", "would be before"),
    ("2026-12-26T09:00Z", "2026-12-26T08:59Z", "would be before"),
    ("2026-12-26T09:00+08:00", "2026-12-26T09:00+09:00", "would be before"),
])
def test_an_end_is_of_the_starts_form_and_not_before_it(one, made, refused,
                                                        start, end, why):
    given = {made.name: "x", made.start: start, made.end: end}
    assert f"The field {made.end} {why}" in refused(fields=given)
    # Also where only one of the two is given, and the other is there.
    save(one, fields={made.name: "x", made.start: "2020-01-01",
                      made.end: "2020-01-02"})
    if start is None:
        assert why in refused(number=1, fields={made.start: None})
    save(one, number=1, fields={made.start: None, made.end: None})
    save(one, number=1, fields={made.start: start})
    assert why in refused(number=1, fields={made.end: end})


def test_an_end_may_be_its_start_or_be_written_on_the_day_before(one, made):
    """As of a flight over the line where the date changes."""
    for start, end in [("2026-12-26", "2026-12-26"),
                       ("2026-12-26T09:00Z", "2026-12-26T17:00+08:00"),
                       ("2027-01-02T00:30+13:00", "2027-01-01T15:30-08:00")]:
        save(one, fields={made.name: "x", made.start: start, made.end: end})
    for day in "2027-01-01", "2027-01-02":
        assert [each["number"] for each in one.page({"day": day})["items"]
                if "from_before" not in each] == [3]


def on(one, made, day, start, end=None, status=None):
    """Whether a new item is of a day, or from before it, or neither."""
    fields = {made.name: "x", made.start: start, made.end: end}
    saved = save(one, fields=fields, status=status or made.statuses[0])
    found = [each for each in one.page({"day": day})["items"]
             if each["number"] == saved["number"]]
    one.remove(saved["number"], None)
    return found and found[0].get("from_before", False)


def test_an_item_is_of_each_day_from_its_first_time_to_its_second(one, made):
    status = next(each for each in made.statuses if each not in made.open)
    for day, start, end, is_of in [
            ("2026-12-26", "2026-12-26", None, True),
            ("2026-12-27", "2026-12-26", None, False),
            ("2026-12-25", "2026-12-26", None, False),
            # On either side of midnight, by the day it is written in.
            ("2026-12-26", "2026-12-26T00:00+08:00", None, True),
            ("2026-12-26", "2026-12-26T23:59:59+08:00", None, True),
            ("2026-12-26", "2026-12-27T00:00+08:00", None, False),
            ("2026-12-26", "2026-12-25T23:59-10:00", None, False),
            ("2026-12-25", "2026-12-26T00:30+14:00", None, False),
            # Of several days.
            *((day, "2026-12-24", "2026-12-26", of) for day, of in [
                ("2026-12-23", False), ("2026-12-24", True),
                ("2026-12-25", True), ("2026-12-26", True),
                ("2026-12-27", False)]),
            ("2026-12-27", "2026-12-26T22:00+08:00",
             "2026-12-27T02:00+08:00", True),
            # What ends as a day begins is not of that day, and is of the
            # day that it begins on whenever it ends.
            *((day, "2026-12-24T22:00+08:00", "2026-12-26T00:00+08:00", of)
              for day, of in [("2026-12-24", True), ("2026-12-25", True),
                              ("2026-12-26", False)]),
            *((day, "2026-12-26T00:00+08:00", "2026-12-26T00:00+08:00", of)
              for day, of in [("2026-12-25", False), ("2026-12-26", True),
                              ("2026-12-27", False)])]:
        assert on(one, made, day, start, end, status) == (
            False if is_of else []), (day, start, end)


def test_what_is_still_open_comes_with_the_days_after_it(one, made):
    for status in made.statuses:
        for start, end in (("2026-12-20", None),
                           ("2026-12-20T09:00Z", None),
                           ("2026-12-20", "2026-12-25")):
            assert on(one, made, "2026-12-26", start, end, status) == (
                True if status in made.open else [])
    assert on(one, made, "2026-12-26", "2026-12-27", None,
              made.open[0]) == []


def test_what_ends_at_midnight_and_is_open_is_from_the_day_before(one, made):
    """The agent is told so of it on the day that begins then."""
    given = "2026-12-25T22:00+08:00", "2026-12-26T00:00+08:00"
    assert on(one, made, "2026-12-25", *given, made.open[0]) is False
    assert on(one, made, "2026-12-26", *given, made.open[0]) is True


def test_an_item_of_no_day_is_on_no_days_page(one, made):
    save(one, fields={made.name: "x", made.time: "2026-12-26"},
         status=made.open[0])
    assert one.page({"day": "2026-12-26"}) == {"items": []}
    assert len(one.page({})["items"]) == 1


def test_a_days_page_has_its_order(one, made):
    """Those of a date alone, then the others by their moment at whatever
    offset, and then those from before, the oldest first."""
    days = [("2026-12-26", None), ("2026-12-24", "2026-12-28"),
            ("2026-12-25T23:00+08:00", "2026-12-26T01:00+08:00"),
            ("2026-12-26T09:00+08:00", None), ("2026-12-26T02:00+00:00", None),
            ("2026-12-26T10:00:00.5+08:00", None),
            ("2026-12-26T09:00-05:00", None)]
    before = ["1969-12-31", "1969-12-31T09:00Z", "2026-12-01",
              "2026-12-01T00:00+14:00", "2026-12-25", "2026-12-25T09:00Z"]
    made_in = [(place, start, end) for place, (start, end) in enumerate(
        [*days, *((each, None) for each in before)])]
    numbers = {}
    for place, start, end in random.sample(made_in, len(made_in)):
        numbers[place] = save(one, status=made.open[0], fields={
            made.name: "x", made.start: start, made.end: end})["number"]
    dates = sorted(numbers[place] for place in (0, 1))
    items = one.page({"day": "2026-12-26"})["items"]
    assert [each["number"] for each in items] == [
        *dates, *(numbers[place] for place in range(2, len(made_in)))]
    assert [each.get("from_before") for each in items] == \
        [None] * len(days) + [True] * len(before)


def test_a_day_is_asked_of_a_collection_that_has_one(one, made, store):
    for wrong in ("today", "2026-02-29", "2026-12-26T09:00Z", "",
                  # Another form of a date, and one with more round it.
                  "20261226", "2026-W52-6", "2026-W52", "2026-12-26\n"):
        with pytest.raises(Refused, match="day takes a date alone"):
            one.page({"day": wrong})
    other = made_up(day=False)
    without = Collection(definition_of(other.data),
                         Once(store.part(other.id)))
    with pytest.raises(Refused, match="have no day"):
        without.page({"day": "2026-12-26"})
    # Nor is one time of it held to another.
    save(without, fields={other.name: "x", other.end: "2026-12-26"})


# A day as its panel has it.

@pytest.fixture
def shown():
    """What a collection that is shown is made up of."""
    return made_up(shown=True)


@pytest.fixture
def on_board(store, shown, defined):
    return Collection(defined(shown), Once(store.part(shown.id)))


def there(one, day):
    """The things of a day's block, in their order, by their numbers."""
    return {each["number"]: each for block in one.day(
        date.fromisoformat(day)).blocks for group in block["groups"]
        for each in group["items"]}


def test_a_day_is_shown_as_its_block(on_board, shown):
    done = shown.done[0]
    for name, start, end, status in [
            ("low tide", "2026-12-26T14:05+02:00", None, shown.shown[0]),
            ("high tide", "2026-12-26T08:00+02:00", "2026-12-26T08:45+02:00",
             done), ("paint", "2026-12-26", None, shown.shown[0])]:
        save(on_board, status=status, fields={
            shown.name: name, shown.start: start, shown.end: end,
            shown.prose: MARK, shown.line: MARK})
    is_done = {"done": True} if shown.shown[0] in shown.done else {}
    assert on_board.day(date(2026, 12, 26)) == Content(({
        "kind": "schedule", "day": "2026-12-26", "total": 3, "groups": [
            {"items": [{"number": 2, "title": "high tide", "done": True,
                        "time": "2026-12-26T08:00+02:00",
                        "until": "2026-12-26T08:45+02:00"},
                       {"number": 1, "title": "low tide", **is_done,
                        "time": "2026-12-26T14:05+02:00"}]},
            {"title": shown.data["shown"]["as"]["untimed"], "items": [
                {"number": 3, "title": "paint", **is_done,
                 "time": "2026-12-26"}]}]},))
    assert on_board.day(date(2026, 12, 27)) == Content(())


def test_a_panel_has_an_item_on_each_of_its_days_and_on_no_other(on_board,
                                                                 shown):
    """By the days that its times are written in, whatever is still open."""
    for start, end, days in [
            ("2026-12-26", None, "26"),
            ("2026-12-26T00:00+08:00", None, "26"),
            ("2026-12-26T23:59:59.5+08:00", None, "26"),
            ("2026-12-27T00:00+08:00", None, "27"),
            ("2026-12-25T23:59-10:00", None, "25"),
            ("2026-12-26T00:30+14:00", None, "26"),
            ("2026-12-25", "2026-12-27", "25 26 27"),
            ("2026-12-25T22:00+08:00", "2026-12-27T02:00+08:00", "25 26 27"),
            ("2026-12-27T00:30+13:00", "2026-12-26T15:30-08:00", "26 27"),
            # What ends as a day begins, by the clock that it is written at,
            # is not of that day.
            ("2026-12-26T22:00+08:00", "2026-12-27T00:00+08:00", "26"),
            ("2026-12-26T22:00Z", "2026-12-27T00:00:00.000Z", "26"),
            ("2026-12-26T22:00Z", "2026-12-27T00:00:00.001Z", "26 27"),
            ("2026-12-26T22:00Z", "2026-12-27T00:01Z", "26 27"),
            ("2026-12-26T00:00Z", "2026-12-28T00:00Z", "26 27"),
            ("2026-12-26T00:00Z", "2026-12-26T00:00Z", "26"),
            ("2026-12-26T09:00+08:00", "2026-12-26T00:00-05:00", "26"),
            ("2026-12-26T22:00Z", "2026-12-27T00:00-05:00", "26"),
            ("2026-12-26T22:00Z", "2026-12-27T08:00+08:00", "26 27"),
            # Written on the day before the first, as that begins there.
            ("2026-12-27T00:30+13:00", "2026-12-26T00:00-12:00", "27"),
            # A date alone is a day whole.
            ("2026-12-26", "2026-12-27", "26 27")]:
        number = save(on_board, status=random.choice(shown.shown), fields={
            shown.name: "x", shown.start: start, shown.end: end})["number"]
        for day in range(23, 31):
            things = there(on_board, f"2026-12-{day}")
            assert list(things) == ([number] if str(day) in days else [])
            assert all(each["time"] == start and each.get("until") == end
                       for each in things.values())
        on_board.remove(number, None)


def test_a_panel_has_the_items_of_its_statuses_and_marks_what_is_done(
        on_board, shown):
    numbers = {save(on_board, status=status, fields={
        shown.name: "x", shown.start: "2026-12-26"})["number"]: status
        for status in shown.statuses}
    assert set(shown.shown) < set(shown.statuses)
    assert {numbers[number]: each.get("done")
            for number, each in there(on_board, "2026-12-26").items()} == {
        status: True if status in shown.done else None
        for status in shown.shown}


def test_an_item_of_no_day_is_on_no_panel(on_board, shown):
    save(on_board, status=shown.shown[0],
         fields={shown.name: "x", shown.time: "2026-12-26"})
    assert there(on_board, "2026-12-26") == {}


@pytest.mark.parametrize("seed", seeds(3))
def test_what_began_on_an_earlier_day_stands_first_and_a_date_last(
        on_board, shown, seed):
    """Those of several dates among the last."""
    chance = random.Random(seed)
    status = shown.shown[0]
    ordered = [("2026-12-24T23:00+08:00", "2026-12-26T01:00+08:00"),
               ("2026-12-26T00:30+14:00", None),
               ("2026-12-25T22:00-05:00", "2026-12-26T02:00-05:00"),
               ("2026-12-26T09:00+05:00", None),
               ("2026-12-26T08:00+00:00", None),
               ("2026-12-26T08:00:00.5+00:00", None)]
    numbers = {}
    for place in chance.sample(range(len(ordered)), len(ordered)):
        start, end = ordered[place]
        numbers[place] = save(on_board, status=status, fields={
            shown.name: "x", shown.start: start, shown.end: end})["number"]
    dates = [save(on_board, status=status, fields={
        shown.name: "x", shown.start: start, shown.end: end})["number"]
        for start, end in [("2026-12-26", None), ("2026-12-20", "2026-12-28"),
                           ("2026-12-26", "2026-12-26")]]
    assert list(there(on_board, "2026-12-26")) == [
        *(numbers[place] for place in range(len(ordered))), *dates]


@pytest.mark.parametrize("count", [50, 51, 120])
def test_a_panel_has_50_things_of_a_day_and_says_how_many_there_are(
        on_board, shown, store, count):
    with store.part(shown.id).writing() as writing:
        for number in range(count):
            writing.add({"status": shown.shown[0], "fields": {
                shown.name: f"{number}", shown.start: "2026-12-26"}})
    [block] = on_board.day(date(2026, 12, 26)).blocks
    assert block["total"] == count
    assert list(there(on_board, "2026-12-26")) == list(range(1, 51))


# What turns the direction of the text after it.
TURNS = [chr(each) for each in (*range(0x202A, 0x202F),
                                *range(0x2066, 0x206A))]


@pytest.mark.parametrize("mark", ["\t", *TURNS], ids=ascii)
def test_a_title_is_shown_as_a_line_and_kept_as_it_was_written(
        on_board, shown, mark):
    for title, line in [
            (f"high{mark}tide", "high tide"), (f"{mark} high {mark}", "high"),
            (f"\u3000high tide\u00a0{mark}", "high tide"),
            (f"{mark}{'x' * 198}{mark}", "x" * 198), ("y" * 200, "y" * 200),
            # What joins, or only says which way it goes itself, is a part.
            ("\u200fשלום\u200e \U0001f469\u200d\U0001f680",
             "\u200fשלום\u200e \U0001f469\u200d\U0001f680")]:
        number = save(on_board, status=shown.shown[0], fields={
            shown.name: title, shown.start: "2026-12-26"})["number"]
        assert there(on_board, "2026-12-26")[number]["title"] == line
        assert on_board.item(number)["fields"][shown.name] == title


@pytest.mark.parametrize("title", ["\t", *TURNS, "".join(TURNS),
                                   f" {''.join(TURNS)}\t" * 18, "\u200b",
                                   "\u3164"], ids=ascii)
def test_a_title_that_would_show_nothing_is_never_kept(one, made, refused,
                                                       title):
    """Of a new item, or of one that is there, shown or not."""
    number(one, made)
    for asked in {}, {"number": 1}:
        assert refused(**asked, fields={made.name: title}) == (
            f"The field {made.name} takes one line of text with something "
            f"to read in it, of 1 to 200 characters. {NOTHING_CHANGED} Write "
            f"it so.")


# Pages.

@pytest.mark.parametrize("count", [0, 1, 49, 50, 51, 100, 101])
def test_a_page_has_50_items(one, made, clock, count):
    for _ in range(count):
        number(one, made)
        clock.pass_(milliseconds=1)
    page = one.page({})
    assert len(page["items"]) == min(count, 50)
    assert ("next" in page) == (count > 50)
    # What was changed last comes first.
    assert [each["number"] for each in pages(one)] == \
        list(range(count, 0, -1))


def test_what_changed_last_comes_first(one, made, clock):
    for _ in range(4):
        number(one, made)
        clock.pass_(milliseconds=1)
    save(one, number=2, fields={made.line: "x"})
    assert [each["number"] for each in pages(one)] == [2, 4, 3, 1]


@pytest.mark.parametrize("seed", seeds(4))
@pytest.mark.parametrize("by_day", [False, True])
def test_every_item_that_stays_as_it_is_comes_once_over_all_the_pages(
        one, made, clock, seed, by_day):
    """While others are added, changed and removed between two of them."""
    chance = random.Random(seed)

    def anew():
        """Fields of an item, many of them of one time or one moment."""
        start = datetime(2026, 12, 26, chance.randrange(3), tzinfo=timezone(
            timedelta(hours=chance.randrange(3)))) + timedelta(
                days=chance.randint(-2, 0))
        return {made.name: "x", made.start: start.isoformat()
                if chance.random() < 0.7 else start.date().isoformat()}

    def add():
        clock.pass_(milliseconds=chance.randrange(2))
        return save(one, fields=anew(), status=chance.choice(
            made.statuses))["number"]
    stays = {add() for _ in range(chance.randint(120, 200))}
    asked = {"day": "2026-12-26"} if by_day else {}
    all_of_them = [each["number"] for each in pages(one, **asked)]
    assert len(set(all_of_them)) == len(all_of_them)
    assert by_day or set(all_of_them) == stays
    stays = set(all_of_them)
    came, more, seen = [], {}, 0
    while more is not None:
        page = one.page({**asked, **more})
        came += [each["number"] for each in page["items"]]
        more = {"cursor": page["next"]} if "next" in page else None
        for _ in range(chance.randint(0, 9)):
            add()
        for each in chance.sample(sorted(stays), 5):
            stays.discard(each)
            if chance.random() < 0.5:
                one.remove(each, None)
            else:
                save(one, number=each, fields={**anew(), made.end: None})
        # The last one given among them, whose place is still a place.
        if page["items"] and chance.random() < 0.5:
            last = page["items"][-1]["number"]
            if last in stays:
                stays.discard(last)
                one.remove(last, None)
        seen += 1
    assert seen > 2 or by_day
    assert [each for each in came if each in stays] == \
        [each for each in all_of_them if each in stays]


def test_a_cursor_that_is_none_of_the_readings_is_refused(one, made):
    for n in range(60):
        number(one, made, f"thing {n}", **{made.start: "2026-12-26"})
    asked = {"status": made.statuses[0]}
    given = one.page(asked)["next"]
    assert len(one.page({**asked, "cursor": given})["items"]) == 10
    for more in ({**asked, "cursor": MARK}, {**asked, "cursor": ""},
                 {**asked, "cursor": f"{given}.x"},
                 {**asked, "cursor": "9" * 5_000},
                 # Another reading's.
                 {"cursor": given}, {**asked, "words": "x", "cursor": given},
                 {"day": "2026-12-26", "cursor": given}):
        with pytest.raises(Refused) as told:
            one.page(more)
        assert str(told.value) == (
            "cursor is none that this reading gave. Give the `next` of the "
            "page before, just as it was given, and all else as it was, or "
            "leave cursor out to begin again.")
        assert MARK not in str(told.value)


@pytest.mark.parametrize("asked, other", [
    ({"day": "2026-12-26"}, {"day": "2026-12-27"}),
    ({"status": 0}, {"status": 1}), ({"words": "thing"}, {"words": "x"}),
    ({"status": 0, "day": "2026-12-26"}, {"status": 1, "day": "2026-12-26"})])
def test_a_cursor_of_another_reading_with_the_same_members_is_refused(
        one, made, asked, other):
    """Of another day, another status or other words."""
    asked, other = ({**each, "status": made.statuses[each["status"]]}
                    if "status" in each else each for each in (asked, other))
    for _ in range(60):
        number(one, made, **{made.start: "2026-12-26"})
    given = one.page(asked)["next"]
    assert len(one.page({**asked, "cursor": given})["items"]) == 10
    with pytest.raises(Refused, match="none that this reading gave"):
        one.page({**other, "cursor": given})


def test_what_is_from_before_is_marked_on_every_page_of_a_day(one, made):
    """On the one where it begins, and on those after it."""
    for start, count in ("2026-12-26", 30), ("2026-12-20", 90):
        for _ in range(count):
            save(one, status=made.open[0],
                 fields={made.name: "x", made.start: start})
    items = pages(one, day="2026-12-26")
    assert [each.get("from_before") for each in items] == \
        [None] * 30 + [True] * 90


def test_a_cursor_that_was_cut_or_changed_is_refused(one, made):
    """Wherever it was, and though it would be read as the same place."""
    for n in range(60):
        number(one, made, **{made.start: "2026-12-26T09:00Z"})
    for asked in {}, {"day": "2026-12-26"}:
        given = one.page(asked)["next"]
        assert len(one.page({**asked, "cursor": given})["items"]) == 10
        for wrong in (*(given[:end] for end in range(len(given))),
                      *(given[:at] + ("8" if sign == "7" else "7")
                        + given[at + 1:] for at, sign in enumerate(given)),
                      f"{given}0", f"{given}.0", f"{given} ", f"+{given}",
                      f"0{given}", given.replace(".", ".0", 1)):
            with pytest.raises(Refused, match="none that this reading gave"):
                one.page({**asked, "cursor": wrong})


def test_items_are_chosen_by_their_status_and_their_words(one, made):
    save(one, status=made.statuses[0], fields={
        made.name: "The Hobbit", made.prose: "Read to\nthe children"})
    save(one, status=made.statuses[1], fields={
        made.name: "Straße nach Café", made.line: "hobbits",
        made.start: "2026-12-26"})
    for asked, found in [
            ({}, {1, 2}), ({"status": made.statuses[0]}, {1}),
            ({"status": made.statuses[1]}, {2}),
            ({"words": "hobbit"}, {1, 2}), ({"words": "HOBBIT the"}, {1}),
            ({"words": "children  hobbit"}, {1}),
            ({"words": "STRASSE cafe\u0301"}, {2}),
            # A time is no word, and no more is a status.
            ({"words": "2026"}, set()), ({"words": made.statuses[0]}, set()),
            ({"words": "hobbit", "status": made.statuses[1]}, {2}),
            ({"words": "hobbit", "day": "2026-12-26"}, {2}),
            # Nor does one go on from a field into another.
            ({"words": "hobbitread"}, set()),
            ({"words": "childrenthe"}, set())]:
        assert {each["number"] for each in one.page(asked)["items"]} == \
            found, asked


def test_a_page_names_the_prose_and_does_not_give_it(one, made):
    save(one, fields={made.name: "x", made.more: MARK, made.prose: MARK})
    save(one, fields={made.name: "y"})
    without, having = one.page({})["items"]
    assert "prose" not in without
    assert having["prose"] == [name for name in made.data["kept"]["fields"]
                               if name in (made.prose, made.more)]
    assert MARK not in str(having)
    assert one.item(1)["fields"][made.more] == MARK


def test_two_collections_keep_their_items_apart(store):
    made, other = made_up(), made_up()
    first, second = (Collection(definition_of(each.data),
                                Once(store.part(each.id)))
                     for each in (made, other))
    number(first, made, "of the first")
    number(second, other, "of the second")
    second.remove(1, None)
    assert [each["fields"] for each in pages(first)] == [
        {made.name: "of the first"}]
    assert pages(second) == []
