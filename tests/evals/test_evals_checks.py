"""The checks on a snapshot written by hand, for what the sample case does
not reach: each form of a time check's "when", the message an episode
names, the days a range falls in, a period as retrieval names it, a count
with where, a pattern that minds case, sentences, and the names a pronoun
may follow."""

from datetime import date, timedelta

import pytest

from evals import cases, checks
from mindpalace.logic.periods import Period, kept_under, monday_of


def snapshot(**rows):
    base = {"episodes": [], "events": [], "profiles": [], "summaries": [],
            "patterns": [], "messages": [], "tasks": [], "names": []}
    base.update(rows)
    return base


SAID = "2027-01-11T10:00:00.000+00:00"


def episode(id, sentence, start=SAID, end=None, kind="happening",
            event=None, entities=("Ana Lima",), message=4, period=None):
    """An episode as the snapshot holds one: a moment at start, or with
    end, a range, with the days it falls in when a day starts at four."""
    end = start if end is None else end
    first, last = checks.days_of(start, end, 4)
    return {"id": id, "sentence": sentence, "start": start, "end": end,
            "days": [first, last],
            "period": period or f"day:{first.replace('-', '')}",
            "kind": kind, "message": message, "event": event,
            "entities": list(entities)}


def over(first, last):
    """The range of the days from first to last, a day starting at four,
    as two stored times."""
    after = checks.date.fromisoformat(last) + checks.timedelta(days=1)
    return (f"{first}T04:00:00.000+00:00",
            f"{after.isoformat()}T04:00:00.000+00:00")


def entity(name, *lines, aliases=()):
    return {"type": "entity", "owner": name, "profile": "", "index_line": "",
            "aliases": list(aliases), "lines": list(lines)}


def run(check, snap):
    check = {"id": "x", "means": "m", **check}
    return checks.apply(check, snap)


def moved(first, last):
    """A snapshot of one episode of a move over these days."""
    return snapshot(episodes=[episode(1, "Ana Lima moved to Leeds.",
                                      *over(first, last))])


def test_an_event_check_with_text_needs_the_event_it_names():
    snap = snapshot(
        episodes=[episode(1, "Ana Lima paid the entry fee.", event=7)],
        events=[{"id": 7, "text": "Ana Lima's knee hurt twice.",
                 "changes": ["Ana Lima"], "episodes": [1]}])
    check = {"kind": "event", "episode": "entry fee", "profile": "Ana Lima"}
    assert run(check, snap).passed
    result = run(check | {"text": "half marathon"}, snap)
    assert not result.passed
    assert result.detail == ["event 7 does not match /half marathon/: "
                             "Ana Lima's knee hurt twice."]
    snap["events"][0]["text"] = "Ana Lima entered the half marathon."
    assert run(check | {"text": "half marathon"}, snap).passed


@pytest.mark.parametrize("first, last, when", [
    ("2026-03-01", "2026-03-31", "2026-03"),
    ("2026-03-01", "2026-03-31", {"from": "2026-03-01", "to": "2026-03-31"}),
    ("2026-03-14", "2026-03-14", "2026-03-14"),
    ("2026-01-01", "2026-12-31", "2026"),
    ("2026-03-14", "2026-03-15", {"from": "2026-03-14", "to": "2026-03-15"}),
    ("2026-03-01", "2026-05-31", {"from": "2026-03", "to": "2026-05"}),
    ("2025-12-24", "2026-01-03", {"from": "2025-12-24", "to": "2026-01-03"}),
    ("2024-02-01", "2024-02-29", "2024-02"),
], ids=["month", "a month as a pair", "day", "year", "weekend",
        "months", "across a year", "a leap February"])
def test_a_time_is_checked_by_the_days_its_when_gives(first, last, when):
    assert run({"kind": "time", "episode": "Leeds", "when": when},
               moved(first, last)).passed


@pytest.mark.parametrize("when, said", [
    ("2026-02", "not the days from 2026-02-01 to 2026-02-28"),
    ("2026-03-01", "not the days from 2026-03-01 to 2026-03-01"),
    ({"from": "2026-03-01", "to": "2026-03-30"},
     "not the days from 2026-03-01 to 2026-03-30"),
    ("2026", "not the days from 2026-01-01 to 2026-12-31"),
    ("2026-03-01T04:00", "not a moment at 2026-03-01T04:00"),
])
def test_a_time_of_other_days_fails_and_says_which_it_wanted(when, said):
    failed = run({"kind": "time", "episode": "Leeds", "when": when},
                 moved("2026-03-01", "2026-03-31"))
    assert not failed.passed
    assert failed.detail == [
        f"{said}: [episode 1, happening, 2026-03-01 to 2026-03-31] Ana Lima "
        "moved to Leeds."]


def test_a_moment_is_not_the_day_that_holds_it():
    snap = snapshot(episodes=[episode(1, "Ana Lima moved to Leeds.")])
    failed = run({"kind": "time", "episode": "Leeds", "when": "2027-01-11"},
                 snap)
    assert not failed.passed
    assert failed.detail == [
        "not the days from 2027-01-11 to 2027-01-11: [episode 1, "
        f"happening, at {SAID}] Ana Lima moved to Leeds."]


def test_a_stated_time_of_day_is_a_moment_at_that_time_on_its_own_clock():
    alarm = "2027-01-11T06:40:00.000+08:00"
    snap = snapshot(episodes=[episode(1, "Ana Lima's alarm went off.",
                                      alarm)])
    check = {"kind": "time", "episode": "alarm", "when": "2027-01-11T06:40"}
    assert run(check, snap).passed
    assert not run(check | {"when": "2027-01-11T06:41"}, snap).passed
    # The same instant on another clock is another time of day.
    assert not run(check | {"when": "2027-01-10T22:40"}, snap).passed
    # A day that starts at 06:40 and ends at once is no moment.
    snap["episodes"][0]["end"] = "2027-01-12T06:40:00.000+08:00"
    assert not run(check, snap).passed


def test_a_range_falls_in_the_days_the_hour_a_day_starts_gives():
    assert checks.days_of(*over("2027-03-06", "2027-03-07"), 4) == [
        "2027-03-06", "2027-03-07"]
    # A moment before the hour belongs to the day before.
    early = "2027-03-08T02:30:00.000+00:00"
    assert checks.days_of(early, early, 4) == ["2027-03-07", "2027-03-07"]
    assert checks.days_of(early, early, 0) == ["2027-03-08", "2027-03-08"]
    # A range ends as the day after its last day starts.
    assert checks.days_of("2027-03-06T00:00:00.000+00:00",
                          "2027-03-08T00:00:00.000+00:00", 0) == [
        "2027-03-06", "2027-03-07"]


def test_a_time_at_a_message_needs_the_words_of_exactly_one_message():
    message = {"id": 4, "session": "s1", "text": "I fly on Friday.",
               "time": SAID, "sender": "user"}
    snap = snapshot(episodes=[episode(1, "Ana Lima flies on Friday.")],
                    messages=[message, dict(message, id=5)])
    for key in ("at_message", "said_in"):
        failed = run({"kind": "time", "episode": "flies", key: "fly"}, snap)
        assert not failed.passed and "2 messages hold" in failed.detail[0]


def test_a_time_at_a_message_is_a_moment_at_that_messages_time():
    message = {"id": 4, "session": "s1", "text": "I fly on Friday.",
               "time": SAID, "sender": "user"}
    check = {"kind": "time", "episode": "flies", "at_message": "FLY ON"}
    snap = snapshot(episodes=[episode(1, "Ana Lima flies on Friday.")],
                    messages=[message])
    assert run(check, snap).passed
    # The whole day of the message is not the moment of it.
    snap["episodes"] = [episode(1, "Ana Lima flies on Friday.",
                                *over("2027-01-11", "2027-01-11"))]
    failed = run(check, snap)
    assert not failed.passed
    assert f"not a moment at message 4, {SAID}" in failed.detail[0]
    # Nor is a moment at another time.
    snap["episodes"] = [episode(1, "Ana Lima flies on Friday.",
                                "2027-01-11T10:00:00.001+00:00")]
    assert not run(check, snap).passed


def test_every_matching_episode_names_the_message_that_holds_the_words():
    said = [{"id": 4, "session": "s1", "text": "I moved to Leeds in March.",
             "time": SAID, "sender": "user"},
            {"id": 5, "session": "s1", "text": "Leeds suits me.",
             "time": SAID, "sender": "user"}]
    march = over("2026-03-01", "2026-03-31")
    check = {"kind": "time", "episode": "Leeds", "when": "2026-03",
             "said_in": "moved to leeds"}
    snap = snapshot(messages=said, episodes=[
        episode(1, "Ana Lima moved to Leeds.", *march, message=4)])
    assert run(check, snap).passed
    assert run({"kind": "time", "episode": "Leeds",
                "said_in": "moved to Leeds"}, snap).passed
    # A dated episode put down to another message of its segment has the
    # right range, which a check of its range alone cannot tell.
    snap["episodes"] = [
        episode(1, "Ana Lima moved to Leeds.", *march, message=4),
        episode(2, "Ana Lima lives in Leeds.", *march, message=5)]
    assert run({"kind": "time", "episode": "Leeds", "when": "2026-03"},
               snap).passed
    failed = run(check, snap)
    assert not failed.passed
    assert failed.detail == [
        "said in message 5, not in message 4: [episode 2, happening, "
        "2026-03-01 to 2026-03-31] Ana Lima lives in Leeds."]


@pytest.mark.parametrize("fields, reason", [
    ({}, "a time check gives when, at_message or said_in"),
    ({"when": "2026-03", "at_message": "fly"},
     "a time check gives when or at_message, and not both"),
    ({"when": "2026-3"}, "when is a date"),
    ({"when": "2026-02-30"}, "a date that does not exist"),
    ({"when": {"from": "2026-13", "to": "2027"}},
     "a date that does not exist"),
    ({"when": "2026-03-01T25:00"},
     "a day or a time of day that does not exist"),
    ({"when": {"from": "2026-03"}}, "has from and to alone"),
    ({"when": {"from": "2026-03-02", "to": "2026-03-01"}},
     "runs from a date to an earlier one"),
    ({"when": {"from": "2026-03-01T10:00", "to": "2026-03-02"}},
     "when is a date"),
    ({"when": None}, "when is a date"),
    ({"said_in": " "}, "said_in must be words of one message"),
    ({"at_message": 4}, "at_message must be words of one message"),
    ({"when": "2026-03", "precision": "month"},
     "has fields its kind does not take: precision"),
    ({"day": "2026-03-01"}, "has fields its kind does not take: day"),
])
def test_a_time_check_that_is_not_well_formed_is_refused(fields, reason):
    case = cases.load("times")
    case["checks"] = [{"id": "x", "kind": "time", "episode": "Leeds",
                       "means": "m", **fields}]
    with pytest.raises(cases.CaseError, match=reason):
        cases.check(case, "times")


def test_a_count_with_where_counts_only_its_rows():
    snap = snapshot(episodes=[episode(1, "a", kind="correction"),
                              episode(2, "b"), episode(3, "c")])
    assert run({"kind": "count", "of": "episodes",
                "where": {"kind": "correction"}, "min": 1, "max": 1},
               snap).passed
    assert not run({"kind": "count", "of": "episodes", "max": 2},
                   snap).passed


def test_a_period_is_named_as_retrieval_names_it():
    # The memory keeps a period under the first day of its summary, and the
    # snapshot names it as retrieval's IDs do, by the function they come
    # from: every day, week, month and year of four years.
    for offset in range(4 * 366):
        day = date(2025, 1, 1) + timedelta(days=offset)
        for period in (Period("day", day), Period("week", monday_of(day)),
                       Period("month", day.replace(day=1)),
                       Period("year", day.replace(month=1, day=1))):
            kind, first_day = period.key
            assert checks.period_id(kind, first_day.isoformat()) == \
                kept_under(kind, first_day).id == period.id
    assert checks.period_id("month", "2026-03-02") == "month:202603"
    assert checks.period_id("year", "2027-01-04") == "year:2027"


def test_a_pattern_minds_case_only_when_told():
    snap = snapshot(episodes=[episode(1, "Ana Lima knows that I is a letter."),
                              episode(2, "Ana Lima met Ian Ross.")])
    assert not run({"kind": "absent", "in": ["episodes"], "pattern": r"\bI\b",
                    "case": True}, snap).passed
    assert run({"kind": "absent", "in": ["episodes"], "pattern": r"\bi\b",
                "case": True}, snap).passed
    assert not run({"kind": "absent", "in": ["episodes"],
                    "pattern": r"\bi\b"}, snap).passed


def test_sentences_end_at_a_stop_followed_by_a_capital():
    assert checks.sentences("Ana Lima ran 5.5 km. She was tired! Then? No.") \
        == ["Ana Lima ran 5.5 km.", "She was tired!", "Then?", "No."]
    assert checks.sentences("Ana Lima met Dr. Ross.") == [
        "Ana Lima met Dr.", "Ross."]


def test_a_pronoun_may_follow_any_name_the_memory_or_the_case_knows():
    snap = snapshot(
        profiles=[entity("Ana Lima", "Ana is tired after her shift.",
                         "Her sister Bea Lima rang Ana Lima.",
                         aliases=("Ana",)),
                  entity("Bea Lima")],
        names=["Porto"],
        summaries=[{"kind": "day", "first_day": "2027-01-11",
                    "text": "Porto was busy, and its mayor said he was "
                            "pleased. Bea Lima rang. She was happy."}])
    result = run({"kind": "pronouns", "in": ["profiles", "summaries"]}, snap)
    assert not result.passed
    assert len(result.detail) == 2
    assert "'Her' with no name before it" in result.detail[0]
    assert "'She' with no name before it" in result.detail[1]


def test_a_relationship_is_named_by_its_two_names_in_order():
    assert checks.owner_of_pair("Mira Castell", "Cobalt Hotel") == \
        "Cobalt Hotel & Mira Castell"
    assert checks.owner_of_pair("bo", "Ana") == "Ana & bo"


def test_found_with_several_patterns_needs_them_in_one_unit():
    snap = snapshot(episodes=[episode(1, "Ana Lima ran."),
                              episode(2, "Ana Lima ate cake.")])
    assert not run({"kind": "found", "in": ["episodes"],
                    "pattern": ["ran", "cake"]}, snap).passed
    assert run({"kind": "found", "in": ["episodes"],
                "pattern": ["Lima", "cake"]}, snap).passed


def test_a_weeks_patterns_are_read_from_their_own_rows():
    # A pattern is a row of its own, with its entity and its week, which a
    # check finds and counts; a week's summary holds no pattern.
    snap = snapshot(
        summaries=[{"kind": "week", "first_day": "2027-02-01",
                    "text": "Teo Marsh ran.", "stale": False}],
        patterns=[{"id": 1, "entity": "Teo Marsh", "week": "2027-02-01",
                   "text": "Teo Marsh ran, as told of three days of the "
                           "week.", "episodes": [1, 2, 3]}])
    assert run({"kind": "found", "in": ["patterns"],
                "pattern": ["\\bran\\b", "three"]}, snap).passed
    assert not run({"kind": "found", "in": ["patterns"],
                    "pattern": "Teo Marsh ran\\.$"}, snap).passed
    assert run({"kind": "count", "of": "patterns", "min": 1, "max": 1},
               snap).passed
    assert run({"kind": "count", "of": "patterns",
                "where": {"entity": "Teo Marsh", "week": "2027-02-01"},
                "min": 1}, snap).passed
    assert run({"kind": "count", "of": "patterns", "max": 0},
               snapshot()).passed
