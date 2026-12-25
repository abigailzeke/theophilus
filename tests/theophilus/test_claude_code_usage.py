"""The account's usage, as the Claude Code adapter reports it to on_usage:
the week's window of each rate_limit_event, in a message's run, the first
words' and a memory prompt's alike, as the event comes, so before a run
refused for its rate limit raises. Any other event, and a reading of the
wrong kind or out of its bounds, reports nothing, and the run goes on. A
reset is held to the moment the event is read: after it, and at most a
week after it. That moment is the time the usage is of.

message-usage.json is message-resumed.json with its rate_limit_event in
the shape Claude Code 2.1.346 printed, with made-up numbers: the week a
37% spent, starting again three days and nine hours after the recordings'
made-up time, READ_AT, the moment these runs are read at. The other
recordings of 2.1.341 carry "status" alone; message-read-file.json, a run
of 2.1.346, carries message-usage.json's. Replayed through the fake runner
of test_claude_code.py."""

import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from test_claude_code import (
    LATER,
    LATER_REPLY,
    PROMPT,
    RECORDINGS,
    SCHEMA,
    FakeRunner,
    Replay,
    changed,
    events,
    lines,
    provider,
    recorded,
)
from theophilus.adapters.outbound.claude_code import (
    CLOCK_SKEW_SECONDS,
    SHARE_BOUNDS,
    WEEK,
    WEEK_SECONDS,
    _usage_of,
)
from theophilus.ports.provider import Submission, Unavailable, Usage

# The recordings' made-up time, at which their events are read; and what
# message-usage.json reports.
READ_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)
RESETS = 1767517200
REPORTED = Usage(WEEK_SECONDS, 0.37,
                 datetime(2026, 1, 4, 9, tzinfo=timezone.utc), READ_AT)

# The bounds of a reset read at READ_AT, in seconds since 1970.
AFTER = int(READ_AT.timestamp())
LAST = AFTER + WEEK_SECONDS + CLOCK_SKEW_SECONDS

FIRST_WORDS = Submission("proof-session-3", "", "Write your first words.",
                         tools=False)


def read_at(moment=READ_AT, **settings):
    """A provider's settings, with its events read at moment."""
    return {"now": lambda: moment, **settings}


def reporting(runner, **settings):
    """A provider over runner, its events read at READ_AT, and the list
    each Usage it reports goes to."""
    reported = []
    return provider(runner, **read_at(on_usage=reported.append, **settings)
                    ), reported


def info_of(name):
    """The rate_limit_info of the rate_limit_event of the recording name."""
    return next(event["rate_limit_info"] for event in events(recorded(name))
                if event["type"] == "rate_limit_event")


def carrying(name, info):
    """The recording name, with info in place of its rate_limit_event's
    rate_limit_info."""
    def change(event):
        if event["type"] == "rate_limit_event":
            event["rate_limit_info"] = info
    return changed(name, change)


def week_of(**given):
    """message-usage.json's rate_limit_info, with its week's window
    changed by given: a value of None takes the member out."""
    info = info_of("message-usage")
    week = info["unifiedWindows"][WEEK]
    for key, value in given.items():
        if value is None:
            del week[key]
        else:
            week[key] = value
    return info


class Counted(Replay):
    """A replay that counts the lines its run has given."""

    def __init__(self, recording):
        super().__init__(recording)
        self.given = 0

    def output(self):
        for line in super().output():
            self.given += 1
            yield line


class CountingRunner:
    """Starts one Counted run of a recording."""

    def __init__(self, recording):
        self.run = Counted(recording)

    def start(self, args, input, cwd):
        return self.run


def where_the_event_is(recording):
    """How many lines a run of recording gives up to its rate_limit_event,
    that event included."""
    return 1 + next(number for number, event in enumerate(events(recording))
                    if event["type"] == "rate_limit_event")


# ------------------------------------------------------- what is reported

def test_a_message_whose_run_carries_the_week_reports_it_once():
    reply_of, reported = reporting(FakeRunner(recorded("message-usage")))
    assert reply_of.submit(LATER).text == LATER_REPLY
    assert reported == [REPORTED]


def test_it_is_reported_as_its_event_comes_before_the_run_ends():
    recording = recorded("message-usage")
    runner = CountingRunner(recording)
    heard = []
    provider(runner, **read_at(
        on_usage=lambda usage: heard.append(runner.run.given))).submit(LATER)
    assert heard == [where_the_event_is(recording)]
    assert heard[0] < len(recording["stdout"])


def test_a_usage_is_of_the_moment_its_event_was_read_by_one_reading():
    # A clock east of UTC, a minute on at each reading.
    read, reported = [], []

    def now():
        read.append(READ_AT.astimezone(timezone(timedelta(hours=8))) +
                    timedelta(minutes=len(read)))
        return read[-1]
    provider(FakeRunner(recorded("message-usage")), now=now,
             on_usage=reported.append).submit(LATER)
    [usage] = reported
    assert [usage.read_at] == read
    # In UTC, as its reset is.
    assert usage.read_at.utcoffset() == usage.resets_at.utcoffset() == \
        timedelta(0)


def test_a_memory_prompt_reports_it_too():
    runner = FakeRunner(carrying("background", info_of("message-usage")))
    answering, reported = reporting(runner)
    answer = answering.background(PROMPT, SCHEMA)
    assert json.loads(answer.text) == {"colour": "Yellow", "legs": 8}
    assert reported == [REPORTED]


def test_the_first_words_report_it_too():
    writing, reported = reporting(FakeRunner(recorded("message-usage")))
    writing.submit(FIRST_WORDS)
    assert reported == [REPORTED]


def test_a_run_refused_for_its_rate_limit_reports_before_it_raises():
    def refused(event):
        if event["type"] == "rate_limit_event":
            event["rate_limit_info"]["status"] = "rejected"
            event["rate_limit_info"]["unifiedWindows"][WEEK].update(
                {"utilization": 1, "status": "rejected"})
        if event["type"] == "assistant":
            event["error"] = "rate_limit"
        if event["type"] == "result":
            event.update({"is_error": True, "api_error_status": 429})

    recording = changed("message-usage", refused)
    runner = CountingRunner(recording)
    heard = []

    def hear(usage):
        heard.append((usage, runner.run.given))

    with pytest.raises(Unavailable, match="rate_limit"):
        provider(runner, **read_at(on_usage=hear)).submit(LATER)
    assert heard == [(replace(REPORTED, used=1.0),
                      where_the_event_is(recording))]


@pytest.mark.parametrize("share, reset", [
    (SHARE_BOUNDS[0], AFTER + 1), (SHARE_BOUNDS[1], LAST)],
    ids=["the lower bounds", "the upper bounds"])
def test_each_bound_is_within(share, reset):
    runner = FakeRunner(carrying("message-usage",
                                 week_of(utilization=share, resetsAt=reset)))
    reading, reported = reporting(runner)
    reading.submit(LATER)
    assert reported == [Usage(WEEK_SECONDS, float(share),
                              datetime.fromtimestamp(reset, timezone.utc),
                              READ_AT)]


def test_the_bounds_are_a_share_a_week_and_the_clocks_skew():
    assert SHARE_BOUNDS == (0, 1)
    assert WEEK_SECONDS == 604800
    assert CLOCK_SKEW_SECONDS == 300
    assert datetime.fromtimestamp(LAST, timezone.utc) == \
        READ_AT + timedelta(days=7, minutes=5)


def test_a_fresh_week_is_read_by_a_clock_a_second_behind_the_accounts():
    reported = []
    runner = FakeRunner(recorded("message-usage"))
    behind = REPORTED.resets_at - timedelta(days=7, seconds=1)
    assert provider(runner, **read_at(behind, on_usage=reported.append)
                    ).submit(LATER).text == LATER_REPLY
    assert reported == [replace(REPORTED, read_at=behind)]


@pytest.mark.parametrize("moment", [
    datetime(2026, 1, 4, 9, tzinfo=timezone.utc),
    datetime(2026, 1, 4, 17, tzinfo=timezone(timedelta(hours=8))),
    datetime(2025, 12, 28, 8, 54, 59, tzinfo=timezone.utc)],
    ids=["read at its reset", "read at its reset east of utc",
         "read more than a week and the clocks' skew before it"])
def test_a_reset_is_held_to_the_moment_its_event_is_read(moment):
    reported = []
    runner = FakeRunner(recorded("message-usage"))
    assert provider(runner, **read_at(moment, on_usage=reported.append)
                    ).submit(LATER).text == LATER_REPLY
    assert reported == []


# ------------------------------------------------- what reports nothing

def version_of(name):
    """The Claude Code version the recording name's run named, or None."""
    return next((event.get("claude_code_version")
                 for event in events(recorded(name))
                 if event.get("subtype") == "init"), None)


OLD = sorted(path.stem for path in RECORDINGS.glob("*.json")
             if path.stem != "message-usage" and
             version_of(path.stem) == "2.1.341" and
             any(event["type"] == "rate_limit_event"
                 for event in events(recorded(path.stem))))


def test_the_events_of_2_1_341_hold_status_alone():
    assert len(OLD) == 9
    assert all(info_of(name) == {"status": "allowed"} for name in OLD)


@pytest.mark.parametrize("name", OLD)
def test_an_event_of_2_1_341_reports_nothing(name):
    runner = FakeRunner(carrying("message-usage", info_of(name)))
    reading, reported = reporting(runner)
    assert reading.submit(LATER).text == LATER_REPLY
    assert reported == []


def test_a_memory_prompt_of_2_1_341_reports_nothing():
    answering, reported = reporting(FakeRunner(recorded("background")))
    answering.background(PROMPT, SCHEMA)
    assert reported == []


def test_a_run_with_no_rate_limit_event_reports_nothing():
    recording = recorded("message-usage")
    stream = [event for event in events(recording)
              if event["type"] != "rate_limit_event"]
    reading, reported = reporting(
        FakeRunner({**recording, "stdout": lines(stream)}))
    assert reading.submit(LATER).text == LATER_REPLY
    assert reported == []


def other_windows():
    info = info_of("message-usage")
    info["unifiedWindows"] = {"five_hour": info["unifiedWindows"][WEEK]}
    return info


MALFORMED = {
    "info not an object": "allowed",
    "info null": None,
    "info a list": [info_of("message-usage")],
    "no windows": {"status": "allowed", "resetsAt": RESETS,
                   "rateLimitType": WEEK},
    "windows a list": {**info_of("message-usage"), "unifiedWindows": [
        info_of("message-usage")["unifiedWindows"][WEEK]]},
    "windows null": {**info_of("message-usage"), "unifiedWindows": None},
    "another window alone": other_windows(),
    "the week not an object": {**info_of("message-usage"),
                               "unifiedWindows": {WEEK: 0.37}},
    "the week null": {**info_of("message-usage"),
                      "unifiedWindows": {WEEK: None}},
    "the week a list": {**info_of("message-usage"), "unifiedWindows": {
        WEEK: [info_of("message-usage")["unifiedWindows"][WEEK]]}},
    "no share": week_of(utilization=None),
    "a share as text": week_of(utilization="0.37"),
    "a share true": week_of(utilization=True),
    "a share a list": week_of(utilization=[0.37]),
    "a share past every float": week_of(utilization=10 ** 400),
    "a share below 0": week_of(utilization=-0.01),
    "a share above 1": week_of(utilization=1.01),
    "a share not a number": week_of(utilization=float("nan")),
    "a share infinite": week_of(utilization=float("inf")),
    "no reset": week_of(resetsAt=None),
    "a reset as text": week_of(resetsAt=str(RESETS)),
    "a reset true": week_of(resetsAt=True),
    "a reset an object": week_of(resetsAt={"seconds": RESETS}),
    "a reset past every float": week_of(resetsAt=10 ** 400),
    "a reset before 1970": week_of(resetsAt=-1),
    "a reset as the event is read": week_of(resetsAt=AFTER),
    "a reset before the event is read": week_of(resetsAt=AFTER - 1),
    "a reset more than a week and the clocks' skew on":
        week_of(resetsAt=LAST + 1),
    "a reset past what a datetime holds": week_of(resetsAt=253402300800),
    "a reset infinite": week_of(resetsAt=float("inf")),
    "a reset not a number": week_of(resetsAt=float("nan")),
}


@pytest.mark.parametrize("info", MALFORMED.values(), ids=MALFORMED.keys())
def test_a_malformed_reading_reports_nothing_and_the_run_completes(info):
    reading, reported = reporting(
        FakeRunner(carrying("message-usage", info)))
    assert reading.submit(LATER).text == LATER_REPLY
    assert reported == []


# ------------------------------------------- the reading of an event, whole

def held_at():
    """The moment READ_AT, as the adapter's now gives it."""
    return READ_AT


@pytest.mark.parametrize("info", MALFORMED.values(), ids=MALFORMED.keys())
def test_reading_a_malformed_event_gives_none_and_raises_nothing(info):
    event = {"type": "rate_limit_event", "rate_limit_info": info}
    assert _usage_of(event, held_at) is None


def test_a_rate_limit_event_with_no_info_gives_none():
    assert _usage_of({"type": "rate_limit_event"}, held_at) is None


def test_every_other_event_of_the_recordings_gives_none_and_reads_no_time():
    def unread():
        raise AssertionError("the time was read")

    for path in sorted(RECORDINGS.glob("*.json")):
        for event in events(recorded(path.stem)):
            if event["type"] != "rate_limit_event":
                assert _usage_of(event, unread) is None, path.stem


def test_the_recorded_event_gives_its_usage():
    [event] = [event for event in events(recorded("message-usage"))
               if event["type"] == "rate_limit_event"]
    assert _usage_of(event, held_at) == REPORTED


def test_what_on_usage_raises_is_dropped_and_the_run_goes_on():
    def broken(usage):
        raise RuntimeError("the holder failed")
    reply = provider(FakeRunner(recorded("message-usage")),
                     **read_at(on_usage=broken)).submit(LATER)
    assert reply.text == LATER_REPLY


def test_with_no_on_usage_a_run_is_as_before():
    reply = provider(FakeRunner(recorded("message-usage"))).submit(LATER)
    assert reply.text == LATER_REPLY
