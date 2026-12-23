"""The blocks of a panel (theophilus.panel_blocks): the five kinds, their
fields and their limits, and what fitted keeps and drops, whatever it is
given. Every text is made up."""

import json

import pytest

from theophilus.panel_blocks import (
    KINDS,
    LINE_LENGTH,
    MOST_BLOCKS,
    MOST_ITEMS,
    TONES,
    Fitted,
    fitted,
    is_line,
    is_path,
    is_share,
    is_time,
    one_line,
)

# Every kind, with every field it has.
ALL = {name: frozenset(kind.fields) for name, kind in KINDS.items()}

AT = "2026-12-23T09:30:00+08:00"
TEXT = {"kind": "text", "text": "No unread mail needs an answer."}
LIST = {"kind": "list", "items": [
    {"title": "Ferry to Naxos", "note": "Pier 7", "detail": "Seat 12",
     "time": AT, "until": "2026-12-23T13:00:00+08:00",
     "picture": "trips/naxos/pier 7.jpg"},
    {"title": "Museum day", "time": "2026-12-24"}]}
PAIRS = {"kind": "pairs", "pairs": [{"name": "Tools", "value": "4"},
                                    {"name": "Next update", "time": AT}]}
METER = {"kind": "meter", "label": "Week", "share": 0.42, "resets_at": AT}
STATUS = {"kind": "status", "tone": "good", "text": "Updated",
          "note": "Next update", "time": AT}
EACH = [TEXT, LIST, PAIRS, METER, STATUS]


def items(*given):
    return {"kind": "list", "items": list(given)}


def test_there_are_five_kinds_of_block():
    assert ALL == {
        "text": {"text"},
        "list": {"title", "note", "detail", "time", "until", "picture"},
        "pairs": {"name", "value", "time"},
        "meter": {"label", "share", "resets_at"},
        "status": {"tone", "text", "note", "time"}}
    assert TONES == ("good", "waiting", "wrong")


def test_blocks_of_every_kind_that_fit_are_kept_as_they_are():
    assert fitted(EACH, ALL) == Fitted(tuple(EACH), 0)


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
    {"title": "Ferry", "picture": "https://example.com/pier.png"}])
def test_an_item_that_does_not_fit_is_dropped_whole_and_the_others_kept(
        item):
    kept = {"title": "Museum day"}
    assert fitted([items(item, kept)], ALL) == Fitted((items(kept),), 1)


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


def test_a_list_with_nothing_in_it_is_left_out_and_not_counted():
    assert fitted([items(), {"kind": "pairs", "pairs": []}], ALL) == \
        Fitted((), 0)


def test_a_list_none_of_whose_items_fit_is_left_out():
    assert fitted([items({}, {})], ALL) == Fitted((), 2)


def test_a_list_holds_at_most_ten_items_the_first_that_fit():
    many = [{"title": f"Event {at}"} for at in range(MOST_ITEMS + 2)]
    assert MOST_ITEMS == 10
    assert fitted([items({}, *many)], ALL) == \
        Fitted((items(*many[:MOST_ITEMS]),), 3)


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


# The fields.


@pytest.mark.parametrize("text, fits", [
    ("Ferry", True), ("x" * LINE_LENGTH, True), ("Café — 9 € 🛳️", True),
    ("<b>Ferry</b> [x](https://example.com)", True),
    ("", False), (" ", False), (" Ferry", False), ("Ferry ", False),
    ("x" * (LINE_LENGTH + 1), False), ("two\nlines", False),
    ("a\ttab", False), ("a\x00nul", False), ("a\u2028b", False),
    ("half \ud83d", False), ("a\x85b", False), (None, False), (3, False),
    # A joiner makes one emoji of three, and is plain.
    ("A family \U0001f468\u200d\U0001f469\u200d\U0001f467", True)])
def test_a_line_is_one_trimmed_line_of_at_most_200_characters(text, fits):
    assert LINE_LENGTH == 200
    assert is_line(text) is fits


@pytest.mark.parametrize("mark", [
    "\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u2066", "\u2067",
    "\u2068", "\u2069"], ids=ascii)
def test_a_mark_that_turns_the_direction_of_text_is_in_no_line(mark):
    # "plan" + mark + "gnp.md" would be drawn as a picture's name.
    assert is_line(f"plan{mark}gnp.md") is False
    assert one_line(f"plan{mark}gnp.md") == "plan gnp.md"


@pytest.mark.parametrize("time, fits", [
    (AT, True), ("2026-12-23T09:30+00:00", True), ("2026-12-23", True),
    ("2026-12-23T09:30:00Z", True), ("2026-12-23T09:30:00.250-03:30", True),
    ("2026-12-23T09:30:00", False), ("2026-12-23 09:30:00+08:00", False),
    ("2026-13-23", False), ("2026-02-30T09:30:00Z", False),
    ("20261223", False), ("2026-W52-3", False), ("today", False),
    ("2026-12-23T25:00:00Z", False), ("", False), (None, False),
    (1766453400, False), ("٢٠٢٦-12-23", False)])
def test_a_time_has_its_offset_or_is_a_date_alone(time, fits):
    assert is_time(time) is fits


@pytest.mark.parametrize("share, fits", [
    (0, True), (1, True), (0.5, True), (-0.01, False), (1.01, False),
    (float("nan"), False), (float("inf"), False), (True, False),
    (-float("inf"), False), (10 ** 400, False), (-10 ** 400, False),
    ("0.5", False), (None, False)],
    ids=lambda given: repr(given)[:24])
def test_a_share_is_a_number_from_0_to_1(share, fits):
    assert is_share(share) is fits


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


@pytest.mark.parametrize("text, line", [
    ("plan.md", "plan.md"), ("  two\nlines\t here ", "two lines here"),
    ("half \ud83d.md", "half .md"), ("a\u2029b", "a b"), ("\n", ""),
    ("x" * LINE_LENGTH, "x" * LINE_LENGTH),
    ("x" * (LINE_LENGTH + 1), "x" * (LINE_LENGTH - 1) + "…")])
def test_a_text_is_made_a_line(text, line):
    assert one_line(text) == line
    assert is_line(line) or not line


@pytest.mark.parametrize("text, keep, line", [
    ("x" * 300 + ".md", 3, "x" * 196 + "….md"),
    ("x" * 196 + "    " + "y" * 90 + ".md", 3, "x" * 196 + "….md"),
    ("x" * 300, 0, "x" * 199 + "…"), ("plan.md", 3, "plan.md")])
def test_what_is_cut_keeps_as_much_of_its_end_as_is_asked(text, keep, line):
    assert one_line(text, keep) == line and is_line(line)
