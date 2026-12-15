"""Paging: a page that leaves rows of its list holds one row fewer than its
limit and ends with a more row, whose ID holds the key, a digest of its
arguments, where the page stopped and a check. Given as before with the
same key and arguments it goes on from there, to the last page and no
further; given with other arguments, or changed, it is refused. By words,
every row that matched and still matches is given once across pages,
whatever is written between them. before may also be an ordinary row of
an earlier call with the same key."""

import re

import jsonschema
import pytest
from session_fixtures import USER
from retrieval_support import (  # noqa: F401
    at,
    crowd,
    ids,
    page_through,
    read,
    summarised,
    world,
)

from mindpalace import RETRIEVE_SCHEMA, NotFoundError

MORE_ID = r"more:[0-9]+"

MORE_TEXT = ("There are more rows: call again with the same arguments and "
             "this row's ID as before to get them.")

UNREAD = ("before is not the ID of a more row this memory gave, or it has "
          "been changed; give the ID of the more row exactly as it was "
          "returned, or retrieve again without before")


def crates(palace, count, verb="lifted", events=True, start=None):
    """count episodes of crates, a minute apart from 06:00 on Wed 9 Dec,
    each with an event that changes the user when events."""
    return crowd(palace, [f"Jonah Price {verb} crate {n}."
                          for n in range(count)], events=events, start=start)


@pytest.mark.parametrize("limit", [30, 7, 2])
def test_every_row_of_a_long_list_is_given_once_across_pages(world, limit):
    _, events = crates(world.palace, 75)
    pages = page_through(world.palace, {"entity": USER}, limit)
    every = read(pages)
    assert every[:4] == ["entity:2", "relationship:1", "relationship:2",
                         "relationship:3"]
    assert every[4:] == [f"event:{world.pottery_event}"] + [
        f"event:{event}" for event in reversed(events)] + [
        f"event:{world.moved_event}"]
    # Every page but the last is full, and ends with its more row.
    assert all(len(page) == limit and page[-1].kind == "more"
               for page in pages[:-1])
    assert 0 < len(pages[-1]) <= limit and pages[-1][-1].kind != "more"


def test_every_row_of_a_day_and_of_words_is_given_once(world):
    added, _ = crates(world.palace, 45, events=False)
    for arguments in [{"date": "2026-12-09"}, {"of": "day:20261209"},
                      {"words": "crate"}]:
        pages = page_through(world.palace, arguments)
        assert [len(page) for page in pages] == [30, 16], arguments
        every = read(pages)
        assert sorted(every) == sorted(f"episode:{id}" for id in added)


def test_a_page_that_leaves_rows_ends_with_a_more_row(world):
    crates(world.palace, 40)
    crowd(world.palace, [f"Jonah Price painted gate {n}." for n in range(10)],
          dates=["2026-03"] * 10)
    for arguments in [{"entity": USER}, {"date": "2026-12-09"},
                      {"of": "day:20261209"}, {"words": "crate"},
                      {"date": "2026-03"}, {"of": "entity:2"},
                      {"of": "month:202603"}]:
        found = world.palace.retrieve(**arguments, limit=5)
        assert len(found) == 5
        more = found[-1]
        assert (more.kind, more.time, more.text) == ("more", None,
                                                     MORE_TEXT)
        assert re.fullmatch(MORE_ID, more.id)
        assert "more" not in [row.kind for row in found[:-1]]
        # The schema of the tool's arguments takes it.
        assert not list(jsonschema.Draft202012Validator(
            RETRIEVE_SCHEMA).iter_errors({**arguments, "before": more.id}))
        pages = page_through(world.palace, arguments, 5)
        every = read(pages)
        assert len(every) == len(set(every)) > 5
        assert [page[-1].kind == "more" for page in pages] == [True] * (
            len(pages) - 1) + [False]
        # Read five rows at a time, the list is the one read thirty at a
        # time; by words, the same rows, shared otherwise.
        whole = read(page_through(world.palace, arguments))
        if "words" in arguments:
            assert sorted(every) == sorted(whole)
        else:
            assert every == whole, arguments


def test_a_list_that_fits_in_a_page_is_given_whole_with_no_more_row(palace):
    crates(palace, 28)
    # The profile, one relationship and 28 events.
    whole = palace.retrieve(entity=USER)
    assert len(whole) == 30 and "more" not in [row.kind for row in whole]
    crates(palace, 1, verb="dropped")
    found = palace.retrieve(entity=USER)
    assert len(found) == 30 and found[-1].kind == "more"
    first, second = page_through(palace, {"entity": USER})
    assert (len(first), len(second)) == (30, 2)
    # Two rows are a whole page at the least limit, and three are not.
    two, _ = crowd(palace, ["Jonah Price woke early.",
                            "Jonah Price ran to the canal."],
                   start=at(12, 7))
    assert ids(palace.retrieve(date="2026-12-12", limit=2)) == [
        f"episode:{id}" for id in two]
    crowd(palace, ["Jonah Price slept in the afternoon."], start=at(12, 15))
    assert [row.kind for row in palace.retrieve(date="2026-12-12",
                                                limit=2)] == [
        "episode", "more"]


def test_by_words_the_more_row_holds_when_rows_are_written_between_pages(
        palace):
    sentences = [f"Jonah Price saw lantern {n}." for n in range(40)]
    episodes, events = crowd(palace, sentences, events=[
        (f"Jonah Price lit lantern {n}.", [sentence])
        for n, sentence in enumerate(sentences)])
    old = {f"episode:{id}" for id in episodes} | {
        f"event:{id}" for id in events}
    first = palace.retrieve(words="lantern")
    # A row that ranks first in each of its sources, written after the
    # first page.
    [newer], [newest] = crowd(palace, ["Jonah Price saw lantern lantern "
                                       "lantern."],
                              events=[("Jonah Price lit lantern lantern.",
                                       ["Jonah Price saw lantern lantern "
                                        "lantern."])])
    assert ids(palace.retrieve(words="lantern"))[0] == f"event:{newest}"
    rest = read(page_through(palace, {"words": "lantern"},
                             before=first[-1].id))
    every = read([first]) + rest
    assert len(every) == len(set(every))
    assert old <= set(every)
    assert set(every) <= old | {f"episode:{newer}", f"event:{newest}"}


def test_by_words_the_more_row_holds_when_the_ranks_move(palace):
    sentences = ["Jonah Price saw " + "a lantern " * (1 + n % 4) + "by the "
                 + "old " * (n % 7) + f"mill {n}." for n in range(45)]
    texts = ["Jonah Price walked to the mill " + "again " * (n % 5)
             + f"with lantern {n}." for n in range(45)]
    episodes, events = crowd(palace, sentences, events=[
        (text, [sentence]) for text, sentence in zip(texts, sentences)])
    old = {f"episode:{id}" for id in episodes} | {
        f"event:{id}" for id in events}
    arguments = {"words": "lantern mill"}
    first = palace.retrieve(**arguments)
    ranks = read(page_through(palace, arguments))
    # Rows that move every rank of both indexes: many more with "mill",
    # which makes it common, and long ones, which move the average length.
    crowd(palace, ["Jonah Price passed the mill " + "slowly " * n + f"{n}."
                   for n in range(60)], events=True)
    assert read(page_through(palace, arguments)) != ranks
    every = read([first] + page_through(palace, arguments,
                                        before=first[-1].id))
    assert len(every) == len(set(every))
    assert old <= set(every)


def test_a_more_row_of_other_arguments_or_changed_is_refused(world):
    palace = world.palace
    crates(palace, 40, events=False)
    by_words = palace.retrieve(words="crate")[-1].id
    by_day = palace.retrieve(date="2026-12-09")[-1].id
    assert palace.retrieve(words="  CRATE!", before=by_words)
    for arguments, before, reason in [
            ({"entity": USER}, by_words, "before is the more row of a "
             "retrieval by words; give it with the same words as the call "
             "that returned it"),
            ({"words": "lifted"}, by_words, "before is the more row of a "
             "retrieval by other words; give it with the same words as the "
             "call that returned it"),
            ({"of": "day:20261209"}, by_day, "before is the more row of a "
             "retrieval by date; give it with the same date as the call "
             "that returned it"),
            ({"date": "2026-12-10"}, by_day, "before is the more row of a "
             "retrieval by another date; give it with the same date as the "
             "call that returned it")]:
        with pytest.raises(ValueError) as raised:
            palace.retrieve(**arguments, before=before)
        assert str(raised.value) == reason
    digits = by_words.split(":")[1]
    for before in [
            "more:", "more:1", "more:" + digits[:-1], "more:" + digits + "0",
            "more:" + "9" * len(digits), "more:" + "0" * len(digits),
            "more:" + digits[:5] + str((int(digits[5]) + 1) % 10)
            + digits[6:],
            "more:" + digits[:-1] + str((int(digits[-1]) + 1) % 10),
            "more:" + by_day.split(":")[1][:20] + digits[20:],
            "more: " + digits, "more:" + digits + " ",
            "more:" + "1" * 1_000_001]:
        with pytest.raises(ValueError) as raised:
            palace.retrieve(words="crate", before=before)
        assert str(raised.value) == UNREAD, before
    with pytest.raises(ValueError, match="more row, which opens nothing"):
        palace.retrieve(of=by_words)


def test_another_spelling_of_the_same_arguments_goes_on(world):
    palace = world.palace
    crates(palace, 40)
    more = palace.retrieve(entity=USER)[-1].id
    assert palace.retrieve(entity="  jonah PRICE", before=more) == \
        palace.retrieve(entity=USER, before=more)
    more = palace.retrieve(words="lifted crate")[-1].id
    assert palace.retrieve(words="CRATE, lifted!", before=more) == \
        palace.retrieve(words="lifted crate", before=more)
    more = palace.retrieve(of="entity:2")[-1].id
    assert palace.retrieve(of="entity:002", before=more) == \
        palace.retrieve(of="entity:2", before=more)
    # Another name of the same entity is another argument.
    more = palace.retrieve(entity="Marta Kovač", limit=2)[-1].id
    with pytest.raises(ValueError, match="by another entity"):
        palace.retrieve(entity="Marta", before=more, limit=2)


def test_before_that_is_not_a_row_of_the_list_is_refused(world):
    palace = world.palace
    with pytest.raises(ValueError) as raised:
        palace.retrieve(entity=USER, before=f"event:{world.met_event}")
    assert str(raised.value) == (
        f"before is event:{world.met_event}, which is not a row of this "
        "retrieval; give the ID of the more row of an earlier call with "
        "the same entity")
    with pytest.raises(ValueError, match="not a row of this retrieval"):
        palace.retrieve(date="2026-12-08", before="day:20261208")
    with pytest.raises(NotFoundError, match="no event has the ID event:99"):
        palace.retrieve(entity=USER, before="event:99")
    with pytest.raises(ValueError, match="^before is"):
        palace.retrieve(entity=USER, before="message:1")


def test_paging_to_the_last_page_and_past_it(world):
    palace = world.palace
    found = palace.retrieve(entity=USER)
    assert palace.retrieve(entity=USER, before=found[-1].id) == []
    crates(palace, 40)
    for arguments in [{"entity": USER}, {"words": "crate"},
                      {"date": "2026-12-09"}]:
        last = page_through(palace, arguments)[-1]
        assert last[-1].kind != "more"
        if "words" not in arguments:
            assert palace.retrieve(**arguments, before=last[-1].id) == [], \
                arguments


def test_rows_written_between_two_pages_leave_no_row_out_or_twice(world):
    palace = world.palace

    def add(minute, day=9):
        lift = f"Jonah Price lifted crate {day}-{minute}."
        crowd(palace, [lift, f"Jonah Price swept the yard at {day}-{minute}.",
                       f"Jonah Price lost a glove at {day}-{minute}."],
              start=at(day, 10, minute),
              dates=[None, None, "2026-03"],
              events=[(lift, [lift])])

    for minute in range(0, 40, 2):
        add(minute)
    lists = [{"entity": USER}, {"date": "2026-12-09"},
             {"of": "day:20261209"}, {"date": "2026-03"}]
    held = [read(page_through(palace, arguments, 7)) for arguments in lists]
    firsts = [palace.retrieve(**arguments, limit=7) for arguments in lists]
    # Rows at every place in the lists: before each first page's last row,
    # after it, and newer and older than every row so far.
    for minute in (1, 13, 39, 59):
        add(minute)
    add(30, day=10)
    for arguments, rows, first in zip(lists, held, firsts):
        every = read([first] + page_through(palace, arguments, 7,
                                            before=first[-1].id))
        assert len(rows) > 14
        assert len(every) == len(set(every)), arguments
        assert set(rows) <= set(every), arguments


def test_an_ordinary_row_of_an_earlier_call_goes_on_after_it(world):
    palace = world.palace
    crates(palace, 40)
    crowd(palace, [f"Jonah Price painted gate {n}." for n in range(20)],
          dates=["2026-03"] * 20)
    for arguments in [{"entity": USER}, {"date": "2026-12-09"},
                      {"date": "2026-03"}, {"of": "entity:2"},
                      {"of": "day:20261209"}, {"of": "month:202603"}]:
        whole = read(page_through(palace, arguments, 10))
        for place in (0, 5, 17, len(whole) - 2):
            after = read(page_through(palace, arguments, 10,
                                      before=whole[place]))
            assert after == whole[place + 1:], (arguments, place)


def test_by_words_before_is_a_more_row_and_never_an_ordinary_row(world):
    palace = world.palace
    crates(palace, 40)
    first = palace.retrieve(words="crate", limit=10)
    for row in first[:-1] + [f"event:{world.met_event}", "entity:1",
                             "event:99", "day:20261209"]:
        before = row if isinstance(row, str) else row.id
        with pytest.raises(ValueError) as raised:
            palace.retrieve(words="crate", before=before, limit=10)
        assert str(raised.value) == (
            f"before is {before}, a row and not a more row; by words, give "
            "as before the ID of the more row that ended the earlier call, "
            "with the same words")
    # The more row goes on, at any limit.
    every = read([first] + page_through(palace, {"words": "crate"}, 4,
                                        before=first[-1].id))
    assert sorted(every) == sorted(read(page_through(
        palace, {"words": "crate"})))
    assert len(every) == len(set(every))


def test_the_limit_may_change_between_pages(world):
    crates(world.palace, 40)
    for arguments in [{"entity": USER}, {"words": "crate"}]:
        first = world.palace.retrieve(**arguments, limit=5)
        rest = read(page_through(world.palace, arguments, 13,
                                 before=first[-1].id))
        every = read([first]) + rest
        whole = read(page_through(world.palace, arguments))
        assert len(every) == len(set(every))
        assert set(every) == set(whole)
        if "entity" in arguments:
            assert every == whole


def test_a_more_row_whose_last_row_has_left_the_list_goes_on_after_it(
        world):
    summarised(world.palace, "day", {
        "day:20261208": "Jonah Price met Marta Kovač."})
    first = world.palace.retrieve(date="2026-12-08", limit=2)
    assert ids(first[:-1]) == ["day:20261208"]
    # A later session records a row of that day, which puts its summary
    # out of date, and so out of the list.
    [gate], _ = crowd(world.palace, ["Jonah Price fixed the gate."],
                      start=at(8, 21))
    rest = read(page_through(world.palace, {"date": "2026-12-08"}, 2,
                             before=first[-1].id))
    assert rest == [f"event:{world.met_event}",
                    f"event:{world.bakery_event}",
                    f"episode:{world.ache}", f"episode:{gate}"]


def test_a_more_row_whose_last_episode_was_replaced_goes_on_after_it(
        world):
    palace = world.palace
    [cat], _ = crowd(palace, ["Jonah Price fed the cat."], start=at(7, 21))
    first = palace.retrieve(date="2026-12-07", limit=2)
    assert [row.kind for row in first] == ["episode", "more"]
    assert first[0].id == f"episode:{world.apple}"
    pear = "Jonah Price ate a pear at lunch, not an apple."
    crowd(palace, [pear], start=at(9, 6), kind="correction",
          replacing={pear: world.apple})
    assert ids(palace.retrieve(date="2026-12-07", before=first[-1].id,
                               limit=2)) == [f"episode:{world.staff}",
                                             f"episode:{cat}"]


def test_a_more_row_whose_last_week_has_left_the_month_goes_on_after_it(
        world):
    palace = world.palace
    [fourteenth], _ = crowd(palace, ["Jonah Price painted the shed."],
                            start=at(14, 9))
    crowd(palace, ["Jonah Price swept the shed."], start=at(21, 9))
    crowd(palace, ["Jonah Price oiled the shed."], start=at(28, 9))
    first = palace.retrieve(date="2026-12", limit=3)
    assert ids(first[:-1]) == ["week:20261207", "week:20261214"]
    # The one row of the week of the 14th is replaced by a correction of
    # the week of the 21st, and the week is held no longer.
    fence = "Jonah Price painted the fence, not the shed."
    crowd(palace, [fence], start=at(22, 9), kind="correction",
          replacing={fence: fourteenth})
    assert "week:20261214" not in ids(palace.retrieve(date="2026-12"))
    rest = read(page_through(palace, {"date": "2026-12"}, 3,
                             before=first[-1].id))
    assert rest == ["week:20261221", "week:20261228"]
