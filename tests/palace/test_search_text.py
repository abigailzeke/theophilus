"""search_text: what it finds, the part of a text it gives, the days it
looks in, and its pages."""

import base64
import json
import re
import threading
import time

import pytest

from palace.core import cursors, limits
from palace.core.cursors import LONGEST
from palace.core.failures import Failure
from palace.core.memory import Memory
from palace.outbound.sqlite import driver
from support import LONG_TEXT, SLOW_WORDS, begun, record, said


def _texts(page):
    return [row["text"] for row in page["rows"]]


def test_a_match_is_a_row_with_the_day_and_who_said_it(memory):
    record(memory, "The harbour at noon", sender="agent")
    assert memory.search_text("harbour") == {
        "rows": [{"id": "message:1", "day": "2026-12-07",
                  "said_by": "agent", "text": "The harbour at noon",
                  "cut": False, "stale": False}],
        "next": None}


@pytest.mark.parametrize("words", [
    "harbour", "HARBOURS", "walk", "cafe", "caf\xe9s", "don't", "don\u2019t",
    "well-known", "3.5", "ines@example.com", "nothing harbour", "\u6771\u4eac",
    "\u0939\u093f\u0928\u094d\u0926\u0940", "(harbour)", 'har" OR "bour noon',
    "harbour*", "text:harbour", "NEAR(harbour noon)"])
def test_a_word_is_found_whatever_its_form(memory, words):
    """In other forms, without regard to case or accents, with punctuation
    in it, in other scripts, and with nothing read as a search's syntax."""
    text = ("Walking to the harbour's caf\xe9 at noon, don't be late: 3.5 km "
            "on a well known road, says ines@example.com. \u6771\u4eac "
            "\u0939\u093f\u0928\u094d\u0926\u0940")
    record(memory, text, "Something else said")
    assert _texts(memory.search_text(words)) == [text]


@pytest.mark.parametrize("words", [
    "harb", "known-well", "won't", "5.3", "example.org", "\u4eac",
    "\u0928\u093f\u0939"])
def test_what_is_not_there_is_not_found(memory, words):
    """Nor are the parts of a word in another order, or by themselves."""
    record(memory, "The harbour, 3 or 5 km, a well known t: won "
                   "ines@example.com \u6771\u4eac \u0939\u093f\u0928")
    assert memory.search_text(words) == {"rows": [], "next": None}


@pytest.mark.parametrize("words", ["?!", "  ", "\U0001f600", "'-._@", "\x00"])
def test_words_with_no_letter_and_no_digit_are_an_empty_page(memory, words):
    record(memory, "? ! \U0001f600 '-._@ \x00")
    assert memory.search_text(words) == {"rows": [], "next": None}


def test_an_attachments_name_is_not_searched(memory):
    record(memory, "See this", attachments=[
        {"name": "harbour.pdf", "media_type": "application/pdf"}])
    assert memory.search_text("harbour")["rows"] == []


def test_the_best_match_is_first_and_the_newest_among_equals(memory):
    record(memory, "harbour and a boat, a long way down the coast",
           "a harbour", "a harbour", "harbour harbour", "nothing")
    assert [row["id"] for row in memory.search_text("harbour")["rows"]] == \
        ["message:4", "message:3", "message:2", "message:1"]


def test_the_best_match_is_on_the_first_page_however_old_it_is(memory):
    record(memory, "harbour harbour", *["the harbour once"] * 40)
    assert memory.search_text("harbour")["rows"][0]["id"] == "message:1"


@pytest.mark.parametrize("words", [
    "Ines's", "ines\u2019s", "INES'S birthday", "well-known's"])
def test_a_possessive_looks_for_the_plain_word(memory, words):
    """In texts that have no possessive, and in one that has."""
    record(memory, "Ines came by", "a well-known road", "Ines's boat",
           "s and nothing else")
    texts = _texts(memory.search_text(words))
    if "well" in words:
        assert texts == ["a well-known road"]
    else:
        assert sorted(texts) == ["Ines came by", "Ines's boat"]


@pytest.mark.parametrize("word", [
    "2026-12-07", "a.b.c.d@example.com", "a-b-c-d-e-f-g-h",
    "a-b-c-d-e-f-g-h's"])
def test_a_word_may_have_eight_parts(memory, word):
    record(memory, f"There is {word} in it")
    assert len(memory.search_text(word)["rows"]) == 1


@pytest.mark.parametrize("word", [
    "a-b-c-d-e-f-g-h-i", "a.b'c@d_e-f\u2011g\u2010h\u2019i",
    "-".join("a" * 500)])
def test_a_word_of_more_parts_is_refused_and_not_looked_for(memory, word):
    record(memory, word)
    with pytest.raises(Failure, match="more than 8 parts") as failure:
        memory.search_text(f"plain {word}")
    assert failure.value.kind == "invalid_argument"


def test_as_many_words_as_an_argument_can_hold(memory):
    record(memory, "the last is zz")
    assert len(memory.search_text(" ".join(
        chr(97 + place % 26) for place in range(498)) + " zz")["rows"]) == 1


# The part of a text.

def _long(memory, before, after, word="harbour"):
    """The match of a word in a text with this much round it, and the
    text."""
    text = f"{'left ' * before}{word} {'starboard ' * after}"
    record(memory, text)
    [row] = memory.search_text(word)["rows"]
    return row, text


def test_a_text_of_two_hundred_tokens_is_given_whole(memory):
    text = f"harbour {'a ' * 396}"
    assert len(text) == 800
    record(memory, text, text + "b")
    longer, whole = memory.search_text("harbour")["rows"]
    if longer["id"] == "message:1":
        longer, whole = whole, longer
    assert (whole["text"], whole["cut"]) == (text, False)
    assert longer["cut"] is True and len(longer["text"]) <= 800


@pytest.mark.parametrize("before, after", [
    (0, 1000), (1000, 0), (1000, 1000), (100, 100), (150_000, 10_000)])
def test_the_part_given_is_the_one_round_the_word(memory, before, after):
    row, text = _long(memory, before, after)
    part = row["text"]
    assert row["cut"] is True
    assert part in text and "harbour" in part
    assert 700 < len(part) <= 800
    # As much on one side as on the other, but at an end of the text.
    left, right = part.split("harbour")
    if before == after:
        assert abs(len(left) - len(right)) < 90
    # And no word of it is cut.
    assert set(part.split()) <= {"left", "harbour", "starboard"}


def test_the_part_given_holds_the_most_of_the_words(memory):
    filler = "nothing here " * 200
    record(memory, f"The harbour. {filler} The harbour and the boat. "
                   f"{filler} A boat.")
    [row] = memory.search_text("boat harbour")["rows"]
    assert "The harbour and the boat." in row["text"]


def test_a_word_found_in_another_form_is_what_the_part_is_round(memory):
    row, _ = _long(memory, 900, 900, "caf\xe9s")
    record(memory, "nothing")
    [row] = memory.search_text("CAFE")["rows"]
    assert "caf\xe9s" in row["text"]


def test_a_text_with_no_white_space_is_cut_all_the_same(memory):
    text = "," * 5_000 + "harbour" + "," * 5_000
    record(memory, text)
    [row] = memory.search_text("harbour")["rows"]
    assert len(row["text"]) == 800 and "harbour" in row["text"]


def test_a_part_with_nul_and_marks_in_the_text_is_still_round_the_word(
        memory):
    record(memory, "\x00\x01\x02 " * 900 + "harbour" + " \x02\x01\x00" * 900)
    [row] = memory.search_text("harbour")["rows"]
    assert "harbour" in row["text"] and "\x00" in row["text"]


def test_a_phrase_longer_than_a_part_still_gives_a_part(memory):
    """No part of the text holds the whole of it, and its beginning is
    given."""
    word = "ab" * 450
    record(memory, f"{'x ' * 600}{word}")
    [row] = memory.search_text(word)["rows"]
    assert row["cut"] and row["text"].startswith("x x")


# The days.

def test_the_days_are_both_included_and_begin_at_their_hour(database):
    """By each message's own clock, taken back by the hour a day starts."""
    hour = [4]
    memory = Memory(database, lambda: hour[0])
    for time in ("2026-12-07T03:59:59+08:00", "2026-12-07T04:00:00+08:00",
                 "2026-12-08T03:59:59-05:00", "2026-12-08T04:00:00-05:00"):
        record(memory, f"harbour at {time}", time=time)

    def days(**asked):
        return sorted((row["id"][-1], row["day"][-2:]) for row in
                      memory.search_text("harbour", **asked)["rows"])

    assert days() == [("1", "06"), ("2", "07"), ("3", "07"), ("4", "08")]
    assert days(first_day="2026-12-07", last_day="2026-12-07") == \
        [("2", "07"), ("3", "07")]
    assert days(first_day="2026-12-07") == \
        [("2", "07"), ("3", "07"), ("4", "08")]
    assert days(last_day="2026-12-06") == [("1", "06")]
    # The hour holds from the moment it changes.
    hour[0] = 0
    assert days() == [("1", "07"), ("2", "07"), ("3", "08"), ("4", "08")]
    assert days(last_day="2026-12-07") == [("1", "07"), ("2", "07")]


def test_the_first_day_there_is_and_the_last_can_be_looked_in(memory):
    record(memory, "harbour", time="0001-01-02T03:00:00Z")
    record(memory, "a boat", time="9999-12-31T23:59:59.999Z")
    for words, day in (("harbour", "0001-01-01"), ("boat", "9999-12-31")):
        [row] = memory.search_text(words, first_day=day,
                                   last_day=day)["rows"]
        assert row["day"] == day


# The pages.

def _pages(memory, words, **asked):
    pages = [memory.search_text(words, **asked)]
    while pages[-1]["next"]:
        assert len(pages[-1]["next"]) <= LONGEST
        pages.append(memory.search_text(words, cursor=pages[-1]["next"],
                                        **asked))
    return pages


def test_every_match_is_given_once_thirty_a_page(memory):
    ids = record(memory, *["harbour"] * 61)
    pages = _pages(memory, "harbour")
    assert [len(page["rows"]) for page in pages] == [30, 30, 1]
    assert [row["id"] for page in pages for row in page["rows"]] == ids[::-1]


def test_a_page_that_is_just_full_has_none_after_it(memory):
    record(memory, *["harbour"] * 30)
    assert len(_pages(memory, "harbour")) == 1


def test_what_is_recorded_between_two_pages_is_not_given(memory):
    ids = record(memory, *["harbour"] * 40)
    first = memory.search_text("harbour")
    memory.record_message(**said("late", "harbour harbour harbour"))
    second = memory.search_text("harbour", cursor=first["next"])
    assert [row["id"] for row in first["rows"] + second["rows"]] == ids[::-1]
    assert second["next"] is None


@pytest.mark.parametrize("character", ["a ", '"', "\n", "\x01"])
def test_a_page_ends_before_the_row_that_would_pass_the_limit(memory,
                                                              character):
    """Measured as its JSON is written, with what that escapes."""
    count = 40
    record(memory, *["harbour " + character * 1_000] * count)
    pages = _pages(memory, "harbour")
    for page in pages:
        size = len(json.dumps(page, ensure_ascii=False,
                              separators=(",", ":")))
        assert size <= limits.RESULT == 32_000
        # One more of its rows would have passed it.
        assert page["next"] is None or len(page["rows"]) == 30 or \
            size + size // len(page["rows"]) > limits.RESULT - LONGEST
    ids = [row["id"] for page in pages for row in page["rows"]]
    assert len(set(ids)) == len(ids) == count


def test_a_cursor_goes_on_with_its_own_search_alone(memory):
    record(memory, *["harbour boat"] * 31)
    asked = {"words": "harbour", "first_day": "2026-12-01"}
    cursor = memory.search_text(**asked)["next"]
    assert len(memory.search_text(**asked, cursor=cursor)["rows"]) == 1
    for other in ({"words": "boat"}, {"first_day": "2026-12-02"},
                  {"last_day": "2026-12-30"}):
        with pytest.raises(Failure, match="cursor"):
            memory.search_text(**{**asked, **other}, cursor=cursor)


def test_a_damaged_cursor_is_an_invalid_argument(memory):
    record(memory, *["harbour"] * 31)
    cursor = memory.search_text("harbour")["next"]
    damaged = [cursor[:-4], cursor + "AAAA", cursor[4:], cursor.lower(), "a",
               "====", "caf\xe9", cursor + "\n"]
    damaged += [cursor[:place] + ("A" if cursor[place] != "A" else "B") +
                cursor[place + 1:] for place in range(len(cursor.rstrip("="))
                                                      - 1)]
    for each in damaged:
        with pytest.raises(Failure) as failure:
            memory.search_text("harbour", cursor=each)
        assert failure.value.kind == "invalid_argument"


@pytest.mark.parametrize("held", [
    [["episode", 1, 1]], [], [["message", 1, 1], ["episode", 1, 1]],
    [["message", -1, 0]], [["message", 1, 2 ** 63]], [["message", 1]],
    [[["message"], 1, 1]], {"message": [1, 1]}, 5])
def test_a_forged_cursor_is_an_invalid_argument(memory, held):
    """Its digest is no secret, so what it holds is checked as well."""
    record(memory, "harbour")
    written = json.dumps(held, separators=(",", ":"))
    digest = cursors._digest(["harbour", ["message"], None, None], written)
    forged = base64.urlsafe_b64encode(digest + written.encode()).decode()
    with pytest.raises(Failure) as failure:
        memory.search_text("harbour", cursor=forged)
    assert failure.value.kind == "invalid_argument"


# The time it takes. Each bound is far below what a search takes that is not
# ended, and far above what one takes that is, on a machine that is busy too.

def test_a_read_that_takes_too_long_is_ended(memory, monkeypatch):
    record(memory, *[LONG_TEXT] * 4, "nothing")
    with monkeypatch.context() as patched:
        patched.setattr(limits, "READING", 0.2)
        began = time.monotonic()
        with pytest.raises(Failure, match="took too long") as failure:
            memory.search_text(SLOW_WORDS)
    assert failure.value.kind == "out_of_time"
    assert "Give fewer words" in failure.value.message
    assert time.monotonic() - began < 8
    # And the next is answered.
    assert _texts(memory.search_text("nothing")) == ["nothing"]


@pytest.mark.parametrize("why", ["late", "gone"])
def test_so_is_looking_for_the_parts_to_give(memory, database, monkeypatch,
                                             why):
    """By itself, once the read before it has ended, and with as many
    seconds of its own: it alone is hurried here, or left by its caller. A
    slow machine is given a minute for the rest, and a fast one is asked at
    every look."""
    monkeypatch.setattr(limits, "READING", 60)
    monkeypatch.setattr(driver, "_ASKED_EVERY", 0)
    record(memory, *["harbour " + LONG_TEXT[:900_000]] * 30)
    assert len(memory.search_text("harbour")["rows"]) == 30
    places, looked = database.places, []

    def ended(texts, words, most, seconds, gone):
        looked.append((len(texts), seconds, gone()))
        return places(texts, words, most, 0 if why == "late" else seconds,
                      lambda: why == "gone")

    monkeypatch.setattr(database, "places", ended)
    with pytest.raises(Failure, match="Give fewer words") as failure:
        memory.search_text("harbour")
    assert failure.value.kind == "out_of_time"
    assert looked == [(30, 60, False)]


def test_a_read_has_three_seconds():
    assert limits.READING == 3


def test_a_read_ends_once_its_caller_has_gone(memory, monkeypatch):
    record(memory, *[LONG_TEXT] * 4)
    monkeypatch.setattr(limits, "READING", 60)
    gone = threading.Event()
    threading.Timer(0.2, gone.set).start()
    began = time.monotonic()
    with pytest.raises(Failure) as failure:
        memory.search_text(SLOW_WORDS, gone=gone.is_set)
    assert failure.value.kind == "out_of_time"
    assert 0.1 < time.monotonic() - began < 8


@pytest.mark.parametrize("count", [1, 10])
def test_slow_searches_at_once_end_together_and_a_record_waits_for_one(
        memory, database, monkeypatch, count):
    """Each has its time from when it asked, so that the last waits no
    longer than the first, and what is recorded behind them goes before
    those that have not begun. One after another, ten would take ten times
    as long as one."""
    record(memory, *[LONG_TEXT] * 4)
    monkeypatch.setattr(limits, "READING", 0.5)
    under_way, ended = begun(database, monkeypatch), []

    def search():
        try:
            memory.search_text(SLOW_WORDS)
        except Failure as failure:
            ended.append(failure.kind)

    began = time.monotonic()
    searching = [threading.Thread(target=search) for _ in range(count)]
    for each in searching:
        each.start()
    assert under_way.wait(20)
    assert memory.record_message(**said("k", "Meanwhile"))["created"]
    recorded = time.monotonic() - began
    for each in searching:
        each.join()
    assert ended == ["out_of_time"] * count
    assert recorded < 4 and time.monotonic() - began < 4


def test_nothing_waits_while_the_parts_to_give_are_looked_for(
        memory, database, monkeypatch):
    record(memory, "harbour " * 200)
    looking, go_on, pages = threading.Event(), threading.Event(), []
    places = database.places

    def slow(*given):
        looking.set()
        assert go_on.wait(5)
        return places(*given)

    monkeypatch.setattr(database, "places", slow)
    searching = threading.Thread(
        target=lambda: pages.append(memory.search_text("harbour")))
    searching.start()
    assert looking.wait(5)
    assert memory.record_message(**said("k", "Meanwhile"))["created"]
    assert memory.read_message("message:2")["message"]["text"] == "Meanwhile"
    go_on.set()
    searching.join()
    assert pages[0]["rows"][0]["cut"] is True


def test_a_cursor_holds_nothing_of_what_was_searched_for(memory):
    record(memory, *["harbour"] * 31)
    held = base64.urlsafe_b64decode(memory.search_text("harbour")["next"])
    assert re.search(rb"harbour", held) is None
