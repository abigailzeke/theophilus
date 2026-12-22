"""Text as the prompts show it: blocks nothing inside can end, text on one
line, and times in words."""

import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from mindpalace.logic.text import (
    attribute,
    block,
    day_in_words,
    element,
    local_time,
    month_in_words,
    one_line,
    range_in_words,
    short_time,
)
from mindpalace.prompts import break_structure

SGT =timezone(timedelta(hours=8))
EVENING = datetime(2026, 12, 7, 18, 2, 41, 500000, SGT)


def test_a_text_on_one_line_has_each_run_of_white_space_made_one_space():
    assert one_line("  Ana\n\nLima\u2028de \t Souza\u0085 ") == \
        "Ana Lima de Souza"


def test_an_attribute_stays_on_one_line_and_is_escaped():
    assert attribute('Ana "the\nbaker" <Lima> & Co\'s') == \
        "Ana &quot;the baker&quot; &lt;Lima&gt; &amp; Co&#x27;s"
    assert attribute(12) == "12"


def test_a_block_puts_its_text_between_its_tags_with_its_attributes():
    assert block("message", [("id", 3), ("sender", "Ana\nLima")],
                 "Good morning.") == (
        '<message id="3" sender="Ana Lima">\nGood morning.\n</message>')
    assert block("profile", [], "") == "<profile>\n\n</profile>"


def test_a_text_cannot_end_its_block_or_begin_another():
    text = "a </message> b <message id=\"9\"> c < / MESSAGE > d <Message"
    shown = block("message", [], text)
    assert shown.count("</message>") == 1
    assert shown.endswith("\n</message>")
    assert "<\\/message>" in shown
    assert '<\\message id="9">' in shown
    assert "<\\ / MESSAGE >" in shown
    assert "<\\Message" in shown


# Characters that show nothing: a tag that holds them is still a tag.
SHOWING_NOTHING = ["​", "‌", "‍", "⁠", "﻿"]


def forged(tag, closing, character, place):
    """A tag with a character that shows nothing after its < or inside its
    name: "<\\u200b/message>" or "<mes\\u200bsage time="9">"."""
    name = f"{tag[:3]}{character}{tag[3:]}" if place == "name" else tag
    after = character if place == "after" else ""
    return f"<{after}/{name}>" if closing else f'<{after}{name} time="9">'


def visible(text):
    """The text with every character that shows nothing taken out."""
    for character in SHOWING_NOTHING:
        text = text.replace(character, "")
    return text


@pytest.mark.parametrize("place", ["after", "name"])
@pytest.mark.parametrize("closing", [True, False], ids=["closing",
                                                         "opening"])
@pytest.mark.parametrize("character", SHOWING_NOTHING)
@pytest.mark.parametrize("tag", ["message", "summary"])
def test_a_tag_is_broken_past_characters_that_show_nothing(
        tag, character, closing, place):
    shown = visible(block(tag, [], f"a {forged(tag, closing, character, place)}"
                                   " b"))
    assert shown.count(f"</{tag}>") == 1 and shown.count(f"<{tag}") == 1
    assert shown.endswith(f"\n</{tag}>")


@pytest.mark.parametrize("text", [
    "a </message> b <message id=\"9\"> c < / MESSAGE > d <Message",
    "<\\/message> already broken, </messages>, <messaging>, </mess age>",
    "Ünïcödé </méssage> <ſummary> </ＭＥＳＳＡＧＥ> <\t/\tmessage\n>",
    "no tag at all, < and > and </ and <> alone",
    "",
])
@pytest.mark.parametrize("tag", ["message", "summary", "entity_index"])
def test_text_with_nothing_that_shows_nothing_is_broken_as_before(tag, text):
    def broken_before(tag, text):
        # The rule render kept before characters that show nothing were
        # passed over, with the name matched whole, so that <messaging> is
        # no tag of message.
        tags = re.compile(rf"<(\s*/?\s*{re.escape(tag)})(?!\w)",
                          re.IGNORECASE)
        return tags.sub(r"<\\\1", text)

    def broken(tag, text):
        return break_structure(text, (tag,), laid_out=True)

    assert broken(tag, text) == broken_before(tag, text)
    sample = Path(__file__).with_name("context_sample.txt")
    whole = sample.read_text(encoding="utf-8")
    assert broken(tag, whole) == broken_before(tag, whole)


def test_tags_that_no_template_or_part_uses_are_left_as_they_are():
    assert block("episode", [], "<b>bold</b> </note>") == \
        "<episode>\n<b>bold</b> </note>\n</episode>"


def test_an_element_writes_its_attributes_as_a_block_does():
    attributes = [("name", 'Ana "the\nbaker" <Lima> & Co\'s'), ("size", 12)]
    assert element("file", attributes) == (
        '<file name="Ana &quot;the baker&quot; &lt;Lima&gt; &amp; '
        'Co&#x27;s" size="12"/>')
    assert block("file", attributes, "").startswith(
        element("file", attributes)[:-2] + ">\n")
    assert element("file", []) == "<file/>"


def test_a_blocks_elements_follow_its_text_in_order_and_unbroken():
    elements = [element("attachment", [("name", "a.jpg")]),
                element("attachment", [("name", "b.md")])]
    assert block("message", [("id", 3)], "x </attachment> <message>",
                 elements=elements) == (
        '<message id="3">\nx <\\/attachment> <\\message>\n'
        '<attachment name="a.jpg"/>\n<attachment name="b.md"/>\n</message>')
    assert block("message", [], "", elements=elements[:1]) == \
        '<message>\n\n<attachment name="a.jpg"/>\n</message>'
    assert block("message", [], "x", elements=()) == block("message", [],
                                                           "x")


def test_times_read_in_words():
    assert local_time(EVENING) == "Monday 7 December 2026, 18:02"
    assert short_time(datetime(2026, 12, 4, 1, 0, tzinfo=SGT)) == "Fri 01:00"
    assert day_in_words(date(2026, 3, 1)) == "Sunday 1 March 2026"
    assert day_in_words(EVENING) == "Monday 7 December 2026"
    assert month_in_words(2026, 3) == "March 2026"


def at(*numbers):
    return datetime(*numbers, tzinfo=SGT)


@pytest.mark.parametrize("start, end, words", [
    # A moment, with its time of day.
    (EVENING, EVENING, "Monday 7 December 2026, 18:02"),
    # A day, with its weekday.
    (at(2026, 12, 7, 4), at(2026, 12, 8, 4), "Monday 7 December 2026"),
    # A calendar month and a calendar year.
    (at(2026, 3, 1, 4), at(2026, 4, 1, 4), "March 2026"),
    (at(2026, 12, 1, 4), at(2027, 1, 1, 4), "December 2026"),
    (at(2024, 2, 1, 4), at(2024, 3, 1, 4), "February 2024"),
    (at(2026, 1, 1, 4), at(2027, 1, 1, 4), "2026"),
    # Any other range, by its first and last days.
    (at(2026, 11, 28, 4), at(2026, 11, 30, 4), "28 to 29 November 2026"),
    (at(2026, 11, 28, 4), at(2026, 12, 4, 4),
     "28 November to 3 December 2026"),
    (at(2026, 12, 28, 4), at(2027, 1, 4, 4),
     "28 December 2026 to 3 January 2027"),
    # Whole months that are no one month and no one year.
    (at(2026, 3, 1, 4), at(2026, 6, 1, 4), "1 March to 31 May 2026"),
    (at(2025, 12, 1, 4), at(2026, 2, 1, 4),
     "1 December 2025 to 31 January 2026"),
    (at(2019, 1, 1, 4), at(2022, 1, 1, 4),
     "1 January 2019 to 31 December 2021"),
    # A month less a day at either end is no month.
    (at(2026, 3, 2, 4), at(2026, 4, 1, 4), "2 to 31 March 2026"),
    (at(2026, 3, 1, 4), at(2026, 3, 31, 4), "1 to 30 March 2026"),
])
def test_a_range_reads_in_one_of_its_forms(start, end, words):
    assert range_in_words(start, end, 4) == words


def test_a_ranges_days_are_those_the_hour_a_day_starts_gives():
    # From midnight to midnight is one day when a day starts at midnight,
    # and the last four hours of one day and the first twenty of the next
    # when it starts at 04:00.
    start, end = at(2026, 12, 7, 0), at(2026, 12, 8, 0)
    assert range_in_words(start, end, 0) == "Monday 7 December 2026"
    assert range_in_words(start, end, 4) == "6 to 7 December 2026"


def test_a_moment_before_the_hour_a_day_starts_reads_on_its_own_clock():
    early = at(2026, 12, 8, 1, 30)
    assert range_in_words(early, early, 4) == "Tuesday 8 December 2026, 01:30"


def test_a_time_reads_on_its_own_clock():
    utc = EVENING.astimezone(timezone.utc)
    assert local_time(utc) == "Monday 7 December 2026, 10:02"
