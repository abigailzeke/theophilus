"""What a text may hold, by the one rule there is for the page and for every
field, and what each type of field takes, at its limit and one past it."""

import re

import pytest

from hudson.core.fields import FIELDS, LINE, PROSE, TIME, day_of, moment_of
from hudson.core.text import seen
from hudson.core.tool import Refused
from support import drawn, seeds
from test_boundaries import HUDSON

WHERE = "the field xanthippe"


def refused(do, *given):
    with pytest.raises(Refused) as told:
        do(*given)
    return str(told.value)


# A text.

def test_a_text_is_seen_to_its_limit_and_not_one_past_it():
    for most in 1, 200, 8_000:
        seen("\U0001f95b" * most, most, WHERE)
        assert refused(seen, "x" * (most + 1), most, WHERE) == (
            f"The field xanthippe would have {most + 1:,} characters, which "
            f"is 1 more than it holds. Nothing was changed. Write less, or "
            f"ask the user what may go from the field xanthippe.")


@pytest.mark.parametrize("sign", ["\0", "\a", "\r", "\x1b", "\x7f", "\x85",
                                  "\x9f", "\ud83e", "\udd5b"])
def test_a_text_holds_no_control_character_and_no_half_of_a_pair(sign):
    seen("a\tb\nc", 5, WHERE)
    assert refused(seen, f"a\nb\nc{sign}", 9, WHERE) == (
        f"Line 3 of the field xanthippe would hold U+{ord(sign):04X}, and "
        f"the field xanthippe keeps no control character but the line feed "
        f"and the tab. Nothing was changed. Write it without that.")


@pytest.mark.parametrize("seed", seeds(3))
def test_a_text_drawn_at_random_is_seen(seed):
    seen(drawn(seed, 5_000), 5_000, WHERE)


def test_the_rule_of_characters_stands_in_one_place():
    assert [name for name, source in HUDSON.items()
            if re.search(r"unicodedata\.category", source)] == [
                "hudson.core.text"]


# The types of a field.

def test_the_types_there_are():
    assert set(FIELDS) == {LINE, PROSE, TIME} == {"line", "prose", "time"}


@pytest.mark.parametrize("type_", FIELDS)
@pytest.mark.parametrize("given", [None, 7, True, 1.5, [], {}, ["a"],
                                   {"xanthippe": 1}, "", " ", " \t"])
def test_what_is_no_text_or_an_empty_one_is_refused_by_what_it_takes(
        type_, given):
    told = refused(FIELDS[type_].held, given, WHERE)
    assert told == (f"The field xanthippe takes {FIELDS[type_].says}. "
                    f"Nothing was changed. Write it so.")


@pytest.mark.parametrize("type_, most", [(LINE, 200), (PROSE, 8_000)])
def test_a_text_is_kept_as_it_is_written_up_to_its_limit(type_, most):
    held = FIELDS[type_].held
    for given in ("  a # b \t<b>&amp;</b> \ufeff", "é" * most,
                  "e\u0301", "\U0001f469\u200d\U0001f9b0"):
        assert held(given, WHERE) == given
    assert f"{most:,} characters" in FIELDS[type_].says
    assert "is 1 more than it holds" in refused(held, "é" * (most + 1), WHERE)
    for sign in "\a", "\ud83e":
        assert "Line 1 of the field xanthippe" in refused(
            held, f"x{sign}", WHERE)


def test_a_line_is_one_line_and_prose_is_as_many_as_it_has():
    for end in "\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029":
        for given in f"a{end}b", f"a{end}", f"{end}a", f"a{end}{end}b":
            assert "takes one line of text" in refused(FIELDS[LINE].held,
                                                       given, WHERE)
    for given in "a\n\nb\n", "a\u2028b\u2029":
        assert FIELDS[PROSE].held(given, WHERE) == given


# A time.

DAYS = ["2026-12-26", "2024-02-29", "0001-01-01", "9999-12-31"]
MOMENTS = ["2026-12-26T09:05+08:00", "2026-12-26T09:05:59+08:00",
           "2026-12-26T09:05:59.123+08:00", "2026-12-26T09:05Z",
           "2026-12-26T00:00-11:30", "2026-12-26T23:59:59+14:00",
           "0001-01-01T00:00+14:00", "9999-12-31T23:59-12:00"]
NO_TIMES = [
    # A date that is none, and a time of day that is none.
    "2026-02-29", "2026-13-01", "2026-00-10", "0000-01-01", "2026-12-32",
    "2026-12-26T24:00+08:00", "2026-12-26T09:60Z", "2026-12-26T09:05:60Z",
    # With no offset, and with one that is none.
    "2026-12-26T09:05", "2026-12-26T09:05:59", "2026-12-26T09:05+24:00",
    "2026-12-26T09:05+08:60", "2026-12-26T09:05 Asia/Singapore",
    # Another form of either.
    "26 December 2026", "today", "26/12/2026", "2026-12", "20261226",
    "2026-W52-6", "2026-360", "2026-12-26T09+08:00", "2026-12-26T0905+0800",
    "2026-12-26 09:05+08:00", "2026-12-26T09:05+0800", " 2026-12-26",
    "2026-12-26\n", "2026-12-26T09:05Z ", "２０２６-12-26", "26-12-26"]


@pytest.mark.parametrize("given", DAYS + MOMENTS)
def test_a_time_is_kept_as_it_is_written(given):
    assert FIELDS[TIME].held(given, WHERE) == given


@pytest.mark.parametrize("given", NO_TIMES)
def test_what_is_no_time_or_has_no_offset_is_refused(given):
    assert refused(FIELDS[TIME].held, given, WHERE) == (
        f"The field xanthippe takes {FIELDS[TIME].says}. Nothing was "
        f"changed. Write it so.")
    assert "offset" in FIELDS[TIME].says


def test_a_time_is_of_the_day_that_it_is_written_in():
    """At its own offset, whatever day it is anywhere else."""
    for kept in "2026-12-26T00:30+08:00", "2026-12-26T23:30-08:00":
        assert day_of(kept).isoformat() == "2026-12-26"
    assert {day_of(each).isoformat() for each in DAYS} == set(DAYS)
    assert all(day_of(each).isoformat() == each[:10] for each in MOMENTS)


def test_the_moment_of_a_time_is_the_same_at_any_offset():
    """And a date alone has none."""
    assert moment_of("2026-12-26T00:30+08:00") == \
        moment_of("2026-12-25T16:30Z") < moment_of("2026-12-26T00:30:00.001"
                                                   "+08:00")
    assert sorted(MOMENTS, key=moment_of)[0].startswith("0001")
    assert sorted(MOMENTS, key=moment_of)[-1].startswith("9999")
    assert {moment_of(each) for each in DAYS} == {None}
