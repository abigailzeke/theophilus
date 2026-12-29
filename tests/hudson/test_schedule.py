"""A day's things as a block: which groups it has, in which order, how many
things it holds and how many it says that there are."""

import random
from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from hudson.core.schedule import HAS, KIND, Thing, schedule
from hudson.core.tool import Content
from support import a_word, seeds

DAY = date(2026, 12, 26)


def thing(number, time=None, until=None, done=False):
    """A thing of a time, or of the day alone."""
    return Thing(number, f"thing {number}", time or DAY.isoformat(), until,
                 done, datetime.fromisoformat(time) if time else None)


def of(things, untimed="No hour"):
    """The one block of these things."""
    [block] = schedule(DAY, things, untimed).blocks
    return block


def numbers(block):
    """The numbers of each group's things, by the group's title."""
    return {group.get("title"): [each["number"] for each in group["items"]]
            for group in block["groups"]}


def test_a_day_with_nothing_in_it_is_no_block():
    assert schedule(DAY, [], "No hour") == Content(())


def test_a_block_says_its_day_and_has_two_groups_at_the_most():
    untimed = f"No {a_word()}"
    assert of([
        thing(7), thing(3, "2026-12-26T14:05+02:00"),
        thing(5, "2026-12-26T08:00+02:00", "2026-12-26T08:45+02:00", True)],
        untimed) == {
        "kind": "schedule", "day": "2026-12-26", "total": 3, "groups": [
            {"items": [
                {"number": 5, "title": "thing 5", "done": True,
                 "time": "2026-12-26T08:00+02:00",
                 "until": "2026-12-26T08:45+02:00"},
                {"number": 3, "title": "thing 3",
                 "time": "2026-12-26T14:05+02:00"}]},
            {"title": untimed, "items": [
                {"number": 7, "title": "thing 7", "time": "2026-12-26"}]}]}


def test_a_group_with_nothing_in_it_is_left_out():
    assert numbers(of([thing(1)])) == {"No hour": [1]}
    assert numbers(of([thing(1, "2026-12-26T09:00Z")])) == {None: [1]}


def test_a_thing_has_no_more_than_a_schedule_says_it_may():
    """And each of those where it has a value: nothing is null or false."""
    whole, bare = (of([each])["groups"][0]["items"][0] for each in (
        thing(1, "2026-12-26T09:00Z", "2026-12-26T10:00Z", True), thing(2)))
    assert set(whole) == set(HAS) and KIND == "schedule"
    assert set(bare) == {"number", "title", "time"}


@pytest.mark.parametrize("seed", seeds(5))
def test_things_stand_by_their_moment_and_then_those_of_a_date_alone(seed):
    """Whatever offset each is written at, and in whatever order they come.
    Those of one moment, and those of a date, stand by their numbers."""
    chance = random.Random(seed)
    moment = datetime(2026, 12, 25, 20, tzinfo=UTC)
    count, things, told = chance.randint(20, 50), [], []
    of_a_date = chance.randint(1, 9)
    for number in range(1, count + 1):
        if number > count - of_a_date:
            things.append(thing(number))
            continue
        moment += timedelta(minutes=chance.choice([0, 0, 1, 45]))
        offset = timezone(timedelta(minutes=chance.randint(-12, 14) * 60))
        things.append(thing(number, moment.astimezone(offset).isoformat()))
    told = {None: [each.number for each in things if each.begins],
            "No hour": [each.number for each in things if not each.begins]}
    chance.shuffle(things)
    assert numbers(of(iter(things))) == told


@pytest.mark.parametrize("timed, dated, held", [
    (50, 0, (50, 0)), (0, 50, (0, 50)), (51, 0, (50, 0)), (0, 51, (0, 50)),
    (49, 2, (49, 1)), (50, 1, (50, 0)), (30, 90, (30, 20)),
    (120, 7, (50, 0))])
def test_a_block_has_the_first_50_and_says_how_many_there_are(timed, dated,
                                                              held):
    start = datetime(2026, 12, 26, tzinfo=UTC)
    hours = [thing(number, (start + timedelta(minutes=number)).isoformat())
             for number in range(1, timed + 1)]
    dates = [thing(number) for number in range(201, 201 + dated)]
    block = of(random.sample([*hours, *dates], timed + dated))
    assert block["total"] == timed + dated
    assert numbers(block) == {title: those for title, those in (
        (None, [each.number for each in hours[:held[0]]]),
        ("No hour", [each.number for each in dates[:held[1]]])) if those}
