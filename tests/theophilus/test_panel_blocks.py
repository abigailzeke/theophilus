"""The blocks of a panel (theophilus.panel_blocks): the seven kinds, their
fields and their limits, what a schedule and each of its groups have beside
its things, and what fitted keeps and drops, whatever it is given. Every
text is made up."""

import json

import pytest

from theophilus.panel_blocks import (
    ASKS,
    KINDS,
    MOST_BLOCKS,
    MOST_ITEMS,
    MOST_SCHEDULED,
    TONES,
    Fitted,
    Kind,
    fitted,
    is_date,
    is_media_type,
    is_moment,
    is_number,
    is_path,
    is_share,
    is_size,
    is_time,
    is_word,
)
from theophilus.plain_text import LINE_LENGTH, is_line

# Every kind, with every field it has.
ALL = {name: frozenset(kind.fields) for name, kind in KINDS.items()}

AT = "2026-12-23T09:30:00+08:00"
TEXT = {"kind": "text", "text": "No unread mail needs an answer."}
LIST = {"kind": "list", "items": [
    {"title": "Ferry to Naxos", "note": "Pier 7", "detail": "Seat 12",
     "time": AT, "until": "2026-12-23T13:00:00+08:00",
     "file": "trips/naxos/pier 7.jpg", "media_type": "image/jpeg",
     "bytes": 48213, "picture": "trips/naxos/pier 7.jpg",
     "changed": "2026-12-22T21:04:09.123456789+00:00", "tone": "waiting"},
    {"title": "Sea chart", "file": "trips/chart.tiff",
     "refused": "unsupported_type"},
    {"title": "Museum day", "time": "2026-12-24"}]}
QUESTIONS = {"kind": "questions", "items": [
    {"number": 2, "revision": 1, "asks": "review",
     "question": "Is this map ready?",
     "suggestion": "Yes, print it", "why": "All four stops are on it.",
     "file": "trips/map.png", "file_name": "map.png",
     "media_type": "image/png", "bytes": 0, "picture": "trips/map.png",
     "changed": "2026-12-23T01:12:44.123456789+00:00", "time": AT,
     "answered": True},
    {"number": 3, "revision": 7, "asks": "answer",
     "question": "Which night?", "time": AT},
    {"number": 14, "revision": 1, "asks": "comment",
     "question": "What is missing?", "file": "packing list.md", "time": AT},
    {"number": 15, "revision": 1, "asks": "review", "question": "And this?",
     "file_name": "a name whose path no block takes.png", "time": AT}]}
PAIRS = {"kind": "pairs", "pairs": [{"name": "Tools", "value": "4"},
                                    {"name": "Next update", "time": AT}]}
METER = {"kind": "meter", "label": "Week", "share": 0.42, "resets_at": AT}
STATUS = {"kind": "status", "tone": "good", "text": "Updated",
          "note": "Next update", "time": AT}
SCHEDULE = {"kind": "schedule", "day": "2026-12-23", "total": 12, "groups": [
    {"items": [
        {"number": 32, "title": "Boat show",
         "time": "2026-12-21T10:00+08:00", "until": "2026-12-24T18:00+08:00"},
        {"number": 7, "title": "Ferry to Naxos", "time": AT,
         "until": "2026-12-23T13:00:00+08:00", "done": True}]},
    {"title": "No time set", "items": [
        {"number": 41, "title": "Post the sea chart", "time": "2026-12-23"},
        {"number": 5, "title": "Pack"}]}]}
EACH = [TEXT, LIST, QUESTIONS, PAIRS, METER, STATUS, SCHEDULE]


def items(*given):
    return {"kind": "list", "items": list(given)}


def schedule(*groups, **changed):
    return {**SCHEDULE, "groups": list(groups), **changed}


def things(*numbers):
    return [{"number": number, "title": f"Event {number}"}
            for number in numbers]


def test_there_are_seven_kinds_of_block():
    assert ALL == {
        "text": {"text"},
        "list": {"title", "note", "detail", "time", "until", "file",
                 "media_type", "bytes", "picture", "changed", "refused",
                 "tone"},
        "questions": {"number", "revision", "asks", "question", "suggestion",
                      "why", "file", "file_name", "media_type", "bytes",
                      "picture", "changed", "time", "answered"},
        "pairs": {"name", "value", "time"},
        "meter": {"label", "share", "resets_at"},
        "status": {"tone", "text", "note", "time"},
        "schedule": {"number", "title", "time", "until", "done"}}
    assert TONES == ("good", "waiting", "wrong")
    assert ASKS == ("answer", "review", "comment")


# Of more than one panel, since there are more kinds than a panel has blocks.
@pytest.mark.parametrize("given", [EACH[:MOST_BLOCKS], EACH[MOST_BLOCKS:]],
                         ids=["the first", "the rest"])
def test_blocks_of_every_kind_that_fit_are_kept_as_they_are(given):
    assert {block["kind"] for block in EACH} == set(KINDS)
    assert fitted(given, ALL) == Fitted(tuple(given), 0)


@pytest.mark.parametrize("given", [None, "text", {"kind": "text"}, 3])
def test_what_is_no_list_of_blocks_is_dropped_whole(given):
    assert fitted(given, ALL) == Fitted((), 1)


@pytest.mark.parametrize("block", [
    None, "text", [], {}, {"kind": None}, {"kind": ["text"]},
    {"kind": "picture", "url": "https://example.com/a.png"},
    {"text": "No kind."}, {"kind": "text"}, {"kind": "text", "text": 3},
    {**TEXT, "link": "https://example.com"},
    {"kind": "list"}, {"kind": "list", "items": "one"},
    {**LIST, "heading": "Today"}, {"kind": "pairs", "items": []},
    {**METER, "share": 1.01}, {**METER, "share": "0.4"},
    {**METER, "resets_at": "Sunday"}, {"kind": "meter", "label": "Week"},
    {"kind": "meter", "share": 0.4, "resets_at": AT},
    {**STATUS, "tone": "red"}, {"kind": "status", "tone": "good"},
    {**STATUS, "note": "two\nlines"}, {**STATUS, "time": "at four"},
    {"kind": "status", "note": "Next update", "time": AT}])
def test_a_block_of_another_shape_is_dropped_and_the_others_kept(block):
    assert fitted([TEXT, block, STATUS], ALL) == Fitted((TEXT, STATUS), 1)


@pytest.mark.parametrize("item", [
    None, "Ferry", {}, {"note": "No title"}, {"title": ""},
    {"title": "Ferry", "time": "at nine"}, {"title": "Ferry", "until": 3},
    {"title": "Ferry", "note": "Pier\n7"},
    {"title": "Ferry", "link": "https://example.com"},
    {"title": "Ferry", "picture": "https://example.com/pier.png"},
    {"title": "Ferry", "file": "https://example.com/pier.png"},
    {"title": "Ferry", "media_type": "a picture"},
    {"title": "Ferry", "bytes": -1}, {"title": "Ferry", "changed": "now"},
    {"title": "Ferry", "refused": "It is gone."},
    {"title": "Ferry", "refused": True}, {"title": "Ferry", "tone": "stopped"},
    {"title": "Ferry", "tone": ["good"]}])
def test_an_item_that_does_not_fit_is_dropped_whole_and_the_others_kept(
        item):
    kept = {"title": "Museum day"}
    assert fitted([items(item, kept)], ALL) == Fitted((items(kept),), 1)


@pytest.mark.parametrize("tone", [*TONES, None])
def test_an_item_says_how_it_stands_by_a_tone_or_has_none(tone):
    ferry = {"title": "Ferry", "detail": "On its way"}
    kept = ferry if tone is None else {**ferry, "tone": tone}
    assert fitted([items({**ferry, "tone": tone})], ALL) == \
        Fitted((items(kept),), 0)


@pytest.mark.parametrize("changed", [
    {"number": None}, {"number": 0}, {"number": "2"}, {"number": True},
    {"revision": None}, {"revision": 0}, {"revision": "1"},
    {"revision": True}, {"media_type": "text"}, {"bytes": "4 KB"},
    {"answered": False}, {"answered": 1}, {"answered": AT},
    {"asks": None}, {"asks": "To review"}, {"asks": ["review"]},
    {"question": None}, {"question": "Which\nnight?"}, {"question": ""},
    {"suggestion": "x" * 201}, {"why": "two\nlines"}, {"why": 3},
    {"file": "https://example.com/map.png"}, {"file": "../map.png"},
    {"file": "trips/.map.png"}, {"file_name": "map\n.png"},
    {"file_name": "map\u202egnp.png"}, {"file_name": " "},
    {"file_name": "x" * 201}, {"changed": "just now"},
    {"changed": 1797067800}, {"picture": "/map.png"},
    {"picture": "//example.com/map.png"}, {"time": None}, {"time": "soon"},
    {"refused": "gone"}, {"answer": "Yes"},
    {"title": "Is this map ready?"}], ids=repr)
def test_a_question_that_does_not_fit_is_dropped_whole_and_the_others_kept(
        changed):
    whole, *others = QUESTIONS["items"]
    given = {"kind": "questions", "items": [{**whole, **changed}, *others]}
    assert fitted([given], ALL) == \
        Fitted(({"kind": "questions", "items": others},), 1)


@pytest.mark.parametrize("without", [
    "suggestion", "why", "file", "file_name", "media_type", "bytes",
    "picture", "changed", "answered"])
def test_a_question_may_be_without_each_field_it_does_not_need(without):
    # And with it null is as without it.
    whole = QUESTIONS["items"][0]
    left = {key: value for key, value in whole.items() if key != without}
    for given in (left, {**whole, without: None}):
        assert fitted([{"kind": "questions", "items": [given]}], ALL) == \
            Fitted(({"kind": "questions", "items": [left]},), 0)


@pytest.mark.parametrize("pair", [
    {"name": "Tools"}, {"value": "4"},
    {"name": "Tools", "value": "4", "time": AT},
    {"name": "Tools", "value": 4}])
def test_a_pair_has_a_name_and_either_a_value_or_a_time(pair):
    kept = {"name": "Tools", "value": "4"}
    given = {"kind": "pairs", "pairs": [pair, kept]}
    assert fitted([given], ALL) == \
        Fitted(({"kind": "pairs", "pairs": [kept]},), 1)


def test_a_meter_that_never_starts_again_has_no_reset():
    meter = {"kind": "meter", "label": "Context", "share": 0.42}
    assert fitted([meter], ALL) == Fitted((meter,), 0)
    assert fitted([{**meter, "resets_at": None}], ALL) == Fitted((meter,), 0)


@pytest.mark.parametrize("second", [
    {}, {"note": "Next update"}, {"time": AT},
    {"note": "Next update", "time": AT}], ids=lambda second: "+".join(second))
def test_a_status_has_each_part_of_its_second_line_or_not(second):
    status = {"kind": "status", "tone": "good", "text": "Updated", **second}
    assert fitted([status], ALL) == Fitted((status,), 0)
    # In the order of the table, whatever the source's.
    [kept] = fitted([dict(reversed(status.items()))], ALL).blocks
    assert list(kept) == ["kind", "tone", "text", *second]


def test_a_number_too_large_for_a_float_drops_its_block_alone():
    # JSON can carry it.
    meter = json.loads(json.dumps({**METER, "share": 10 ** 400}))
    assert fitted([meter, TEXT], ALL) == Fitted((TEXT,), 1)


def test_a_field_that_is_null_is_as_one_left_out():
    assert fitted([items({"title": "Ferry", "note": None, "time": AT})],
                  ALL) == Fitted((items({"title": "Ferry", "time": AT}),), 0)
    # And so is a member of a block that holds several things, or of a group.
    assert fitted([{**items({"title": "Ferry"}), "heading": None}], ALL) == \
        Fitted((items({"title": "Ferry"}),), 0)
    assert fitted([schedule({"title": None, "items": things(1)}, next=None)],
                  ALL) == Fitted((schedule({"items": things(1)}),), 0)


def test_a_list_with_nothing_in_it_is_left_out_and_not_counted():
    assert fitted([items(), {"kind": "pairs", "pairs": []},
                   {"kind": "questions", "items": []}], ALL) == \
        Fitted((), 0)


def test_a_list_none_of_whose_items_fit_is_left_out():
    assert fitted([items({}, {})], ALL) == Fitted((), 2)


def test_a_list_holds_at_most_ten_items_the_first_that_fit():
    many = [{"title": f"Event {at}"} for at in range(MOST_ITEMS + 2)]
    assert MOST_ITEMS == 10
    assert fitted([items({}, *many)], ALL) == \
        Fitted((items(*many[:MOST_ITEMS]),), 3)
    asked = [{**QUESTIONS["items"][1], "number": at}
             for at in range(1, MOST_ITEMS + 3)]
    assert fitted([{"kind": "questions", "items": asked}], ALL) == \
        Fitted(({"kind": "questions", "items": asked[:MOST_ITEMS]},), 2)
    pairs = [{"name": f"Gate {at}", "value": "open"}
             for at in range(MOST_ITEMS + 1)]
    assert fitted([{"kind": "pairs", "pairs": pairs}], ALL) == \
        Fitted(({"kind": "pairs", "pairs": pairs[:MOST_ITEMS]},), 1)


def test_a_panel_holds_at_most_six_blocks_the_first_that_fit():
    many = [{"kind": "text", "text": f"Line {at}."}
            for at in range(MOST_BLOCKS + 2)]
    assert MOST_BLOCKS == 6
    assert fitted([None, *many], ALL) == \
        Fitted(tuple(many[:MOST_BLOCKS]), 3)


def test_a_panel_takes_only_its_definitions_blocks_and_fields():
    allowed = {"list": frozenset({"title", "time"})}
    given = [TEXT, items({"title": "Ferry", "time": AT},
                         {"title": "Ferry", "note": "Pier 7"})]
    assert fitted(given, allowed) == \
        Fitted((items({"title": "Ferry", "time": AT}),), 2)


# A schedule: what it has of its own, its groups, and its things.


def test_a_schedule_is_kept_whole_and_in_the_order_of_its_table():
    turned = {**dict(reversed(SCHEDULE.items())), "groups": [
        {**dict(reversed(group.items())), "items": [
            dict(reversed(thing.items())) for thing in group["items"]]}
        for group in SCHEDULE["groups"]]}
    found = fitted([turned], ALL)
    assert found == Fitted((SCHEDULE,), 0)
    # As text, since the order of its members is no part of what an object is.
    assert json.dumps(found.blocks[0]) == json.dumps(SCHEDULE)


@pytest.mark.parametrize("changed", [
    {"day": None}, {"day": AT}, {"day": "2026-02-30"}, {"day": "today"},
    {"day": 20261223}, {"total": None}, {"total": 0}, {"total": "12"},
    {"total": 12.0}, {"total": True}, {"groups": None}, {"groups": "one"},
    {"groups": {"items": things(1)}}, {"items": things(1)},
    {"title": "Wednesday"}, {"id": "day"}, {"next": "c1"}, {"now": 7}],
    ids=repr)
def test_a_schedule_with_a_member_that_does_not_fit_is_dropped_as_one(
        changed):
    assert fitted([TEXT, {**SCHEDULE, **changed}, SCHEDULE], ALL) == \
        Fitted((TEXT, SCHEDULE), 1)


@pytest.mark.parametrize("group", [
    None, "No time set", things(2, 3), {}, {"title": "No time set"},
    {"items": None}, {"items": "one"}, {"items": things(2)[0]},
    *({"items": things(2, 3), **other} for other in (
        {"title": ""}, {"title": "No\ntime"}, {"title": 3}, {"title": ["a"]},
        {"note": "All day"}, {"total": 2}, {"day": "2026-12-23"},
        {"number": 4}))], ids=repr)
def test_a_group_that_does_not_fit_is_dropped_as_one_and_the_others_kept(
        group):
    # Its things have no number then, so that another's may be the same.
    others = {"items": things(1)}, {"title": "Later", "items": things(2)}
    assert fitted([schedule(others[0], group, others[1])], ALL) == \
        Fitted((schedule(*others),), 1)


@pytest.mark.parametrize("thing", [
    None, "Ferry", 2, [], {}, {"title": "Ferry"}, {"number": 2},
    *({"number": 2, "title": "Ferry", **other} for other in (
        {"number": None}, {"number": 0}, {"number": "2"}, {"number": True},
        {"title": None}, {"title": ""}, {"title": " Ferry"}, {"title": 3},
        {"title": "x" * (LINE_LENGTH + 1)}, {"time": "09:30"},
        {"time": "2026-12-23T09:30"}, {"until": "at one"}, {"until": 3},
        {"done": False}, {"done": 1}, {"done": AT}, {"note": "Pier 7"},
        {"tone": "good"}, {"now": True}))], ids=repr)
def test_a_thing_that_does_not_fit_is_dropped_whole_and_the_others_kept(
        thing):
    kept = {"title": "Later", "items": things(1)}
    given = {"title": "Later", "items": [thing, *things(1)]}
    assert fitted([schedule(given)], ALL) == Fitted((schedule(kept),), 1)


@pytest.mark.parametrize("without", ["time", "until", "done"])
def test_a_thing_may_be_without_each_field_it_does_not_need(without):
    # And with it null is as without it.
    whole = SCHEDULE["groups"][0]["items"][1]
    left = {key: value for key, value in whole.items() if key != without}
    for given in (left, {**whole, without: None}):
        assert fitted([schedule({"items": [given]})], ALL) == \
            Fitted((schedule({"items": [left]}),), 0)


def test_no_two_things_of_a_schedule_have_one_number():
    first, second = {"number": 7, "title": "Ferry"}, \
        {"number": 7, "title": "Museum day"}
    one, two = things(1, 2)
    # In one group, and in two.
    assert fitted([schedule({"items": [one, first, second, two]})], ALL) == \
        Fitted((schedule({"items": [one, first, two]}),), 1)
    assert fitted([schedule({"items": [first]},
                            {"title": "Later", "items": [second, two]})],
                  ALL) == \
        Fitted((schedule({"items": [first]},
                         {"title": "Later", "items": [two]}),), 1)
    # And however many stand between them.
    [eight] = things(8)
    assert fitted([schedule({"items": [first, eight, second]})], ALL) == \
        Fitted((schedule({"items": [first, eight]}),), 1)
    assert fitted([schedule({"items": [first]},
                            {"title": "Later", "items": [eight, second]})],
                  ALL) == \
        Fitted((schedule({"items": [first]},
                         {"title": "Later", "items": [eight]}),), 1)
    # One that did not fit has no number, whichever group it stood in.
    unfit = {**first, "time": "at nine"}
    for given in (schedule({"items": [unfit, second]}),
                  schedule({"items": [unfit]}, {"items": [second]})):
        assert fitted([given], ALL) == \
            Fitted((schedule({"items": [second]}),), 1)
    # And another schedule's things are its own.
    both = [schedule({"items": [first]}), schedule({"items": [second]})]
    assert fitted(both, ALL) == Fitted(tuple(both), 0)


def test_what_no_two_things_of_a_kind_have_alike_is_what_each_needs():
    # Or two that had none of it could not be told apart.
    fields = {"number": is_number, "title": is_line}
    number, both = frozenset({"number"}), frozenset({"number", "title"})
    assert Kind(fields, both, unlike=number).unlike == number
    for needs, unlike in ((frozenset({"title"}), number), (number, both)):
        with pytest.raises(ValueError):
            Kind(fields, needs, unlike=unlike)


def test_a_schedule_holds_at_most_fifty_things_over_all_its_groups():
    assert MOST_SCHEDULED == 50
    hours, evening = {"items": things(*range(1, 21))}, \
        {"title": "Evening", "items": things(*range(21, 41))}
    full = schedule(hours, evening, {"title": "No time set",
                                     "items": things(*range(41, 51))})
    assert fitted([full], ALL) == Fitted((full,), 0)
    # The first that fit, so that one which does not takes no place.
    more = schedule(hours, {**evening, "items": [{}, *evening["items"]]},
                    {"title": "No time set",
                     "items": things(*range(41, 52))})
    assert fitted([more], ALL) == Fitted((full,), 2)
    # And a group of which each is past the fiftieth goes.
    assert fitted([schedule(*full["groups"], {"title": "Some day",
                                              "items": things(51, 52)})],
                  ALL) == Fitted((full,), 2)


@pytest.mark.parametrize("total", [1, 2, 3, 5000])
def test_how_many_a_day_has_is_the_sources_own_count(total):
    given = schedule({"items": things(1, 2)}, total=total)
    assert fitted([given], ALL) == Fitted((given,), 0)


@pytest.mark.parametrize("time, until", [
    ("2026-12-21T10:00+08:00", "2026-12-24T18:00+08:00"),
    ("2026-12-21", "2026-12-23"), ("2026-12-24T00:30+14:00", None),
    ("2031-01-01", "1999-12-31")])
def test_when_a_thing_is_is_compared_with_nothing(time, until):
    # One of several days began on another, and an hour has a day of its own
    # at each offset.
    thing = {"number": 1, "title": "Boat show", "time": time,
             **({"until": until} if until else {})}
    given = schedule({"items": [thing]})
    assert fitted([given], ALL) == Fitted((given,), 0)


def test_a_schedule_with_nothing_in_it_is_left_out_and_not_counted():
    empty = {"title": "No time set", "items": []}
    assert fitted([schedule(), schedule(empty),
                   schedule({"items": []}, empty)], ALL) == Fitted((), 0)
    # Nor is a group with none, beside one that has some.
    assert fitted([schedule(empty, {"items": things(1)}, empty)], ALL) == \
        Fitted((schedule({"items": things(1)}),), 0)
    # And where none fits, its things alone are.
    assert fitted([schedule({"items": [{}, {}]}, {"items": [None]})],
                  ALL) == Fitted((), 3)


def test_a_definition_takes_the_fields_of_a_schedules_things_alone():
    # What a schedule has of its own comes with it.
    allowed = {"schedule": frozenset({"number", "title"})}
    assert fitted([schedule({"title": "Later", "items": [
        *things(1), {"number": 2, "title": "Ferry", "time": AT}]})],
        allowed) == \
        Fitted((schedule({"title": "Later", "items": things(1)}),), 1)


# The fields.


@pytest.mark.parametrize("time, fits", [
    (AT, True), ("2026-12-23T09:30+00:00", True), ("2026-12-23", True),
    ("2026-12-23T09:30:00Z", True), ("2026-12-23T09:30:00.250-03:30", True),
    ("2026-12-23T09:30:00.123456789+00:00", True),
    ("2026-12-23T09:30:00.1234567890+00:00", False),
    ("2026-12-23T09:30:00", False), ("2026-12-23 09:30:00+08:00", False),
    ("2026-13-23", False), ("2026-02-30T09:30:00Z", False),
    ("20261223", False), ("2026-W52-3", False), ("today", False),
    ("2026-12-23T25:00:00Z", False), ("", False), (None, False),
    (1766453400, False), ("٢٠٢٦-12-23", False)])
def test_a_time_has_its_offset_or_is_a_date_alone(time, fits):
    assert is_time(time) is fits
    # A date alone is a time, and is no moment.
    assert is_date(time) is (time == "2026-12-23")
    assert is_moment(time) is (fits and not is_date(time))


@pytest.mark.parametrize("share, fits", [
    (0, True), (1, True), (0.5, True), (-0.01, False), (1.01, False),
    (float("nan"), False), (float("inf"), False), (True, False),
    (-float("inf"), False), (10 ** 400, False), (-10 ** 400, False),
    ("0.5", False), (None, False)],
    ids=lambda given: repr(given)[:24])
def test_a_share_is_a_number_from_0_to_1(share, fits):
    assert is_share(share) is fits


@pytest.mark.parametrize("number, fits", [
    (1, True), (114, True), (0, False), (-1, False), (1.0, False),
    (True, False), ("1", False), (None, False)])
def test_a_number_is_a_whole_number_from_1(number, fits):
    assert is_number(number) is fits


@pytest.mark.parametrize("size, fits", [
    (0, True), (1, True), (20 * 1024 * 1024, True), (-1, False),
    (1.0, False), (True, False), (False, False), ("1", False),
    (None, False)])
def test_a_size_is_a_whole_number_from_0(size, fits):
    assert is_size(size) is fits


@pytest.mark.parametrize("given, fits", [
    ("text/markdown", True), ("application/pdf", True), ("image/webp", True),
    ("application/vnd.ms-excel", True), ("image/svg+xml", True),
    ("text", False), ("text/", False), ("/plain", False),
    ("text/plain; charset=utf-8", False), ("Text/Plain", False),
    ("text/plain ", False), ("text/pl\nain", False), ("a/b/c", False),
    ("text/" + "x" * LINE_LENGTH, False), ("", False), (None, False),
    (["text/plain"], False)], ids=lambda given: ascii(given)[:32])
def test_a_media_type_is_a_type_and_a_subtype_alone(given, fits):
    assert is_media_type(given) is fits


@pytest.mark.parametrize("given, fits", [
    ("gone", True), ("not_read", True), ("too_many_pixels", True),
    ("x" * LINE_LENGTH, True), ("x" * (LINE_LENGTH + 1), False),
    ("", False), ("_", False), ("_gone", False), ("gone_", False),
    ("not__read", False), ("Gone", False), ("not read", False),
    ("not-read", False), ("gone\n", False), ("error_410", False),
    ("disparué", False), (None, False), (True, False), (410, False),
    (["gone"], False)], ids=lambda given: ascii(given)[:32])
def test_a_word_is_lower_case_letters_joined_by_underscores(given, fits):
    assert is_word(given) is fits


@pytest.mark.parametrize("path, fits", [
    ("map.png", True), ("trips/map.png", True), ("a b/ü.md/x..png", True),
    ("x" * LINE_LENGTH, True), ("x" * (LINE_LENGTH + 1), False),
    ("", False), ("/map.png", False), ("trips/", False),
    ("trips//map.png", False), ("https://example.com/map.png", False),
    ("//example.com/map.png", False), (".", False), ("../map.png", False),
    ("trips/../map.png", False), (".hidden/map.png", False),
    ("trips/.map.png", False), ("two\nlines.png", False),
    ("map.png ", False), ("map\u202egnp.md", False), (None, False),
    (["trips", "map.png"], False)], ids=lambda given: ascii(given)[:32])
def test_a_path_is_a_line_with_no_part_empty_or_beginning_with_a_dot(path,
                                                                     fits):
    assert is_path(path) is fits
