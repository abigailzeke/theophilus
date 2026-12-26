"""A run that is ended before it ends by itself: what ends it, how, and the
reply that is left of it. The runs are the eight counted ones of Claude Code
2.1.357, each ended at the line its end was recorded after, and replayed to
the end that it came to, on a clock the test turns. No process is started
and nothing waits in real time but the adapter's look at its watch, which is
made short here."""

import json
import threading
import time

import pytest

from log_support import fake_log
from test_claude_code import (
    LATER,
    PROMPT,
    SCHEMA,
    Replay,
    changed,
    events,
    provider,
    recorded,
)
from theophilus.adapters.outbound import claude_code
from theophilus.ports.provider import (
    CAUSES,
    SERVER_STOPPED,
    SILENT,
    STOPPED,
    TIMED_OUT,
    USER_STOPPED,
    CallFailed,
    CutCall,
    Ending,
    Reply,
    Stop,
    Submission,
    TimedOut,
)
from theophilus.recording import Recorder
from theophilus.run_limits import Limits

# Each run that was ended, and the line after which its end began.
CUT = {"message-ended-command-sigterm": 23, "message-ended-text-sigterm": 78,
       "message-ended-text-sigint": 119, "message-ended-command-sigint": 29,
       "message-ended-subagent-sigint": 45, "message-ended-call-sigint": 162,
       "message-ended-command-killed": 34}
# The one that came after them all and was not.
WHOLE = "message-after-ended"

# What is left of each: how many characters of text, whether Claude Code's own
# conversation may lack them, and the calls that were cut.
LEFT = {
    "message-ended-command-sigterm": (25, False, (
        CutCall("Bash", "sh -c 'sleep 241; echo over'"),)),
    "message-ended-text-sigterm": (1230, True, ()),
    "message-ended-text-sigint": (1951, False, ()),
    "message-ended-command-sigint": (4, False, (
        CutCall("Bash", "sh -c 'sleep 244; echo over'"),)),
    # The subagent's own command has no result at all.
    "message-ended-subagent-sigint": (80, False, (
        CutCall("Agent", "Run sleep 245 command"),
        CutCall("Bash", "sh -c 'sleep 245; echo over'"))),
    # Its call was still being written, and never ran.
    "message-ended-call-sigint": (96, False, ()),
    "message-ended-command-killed": (97, False, (
        CutCall("Bash", "sh -c 'sleep 247; echo over'"),))}

GENTLE = (USER_STOPPED, TIMED_OUT)
# The seconds that are told with a cause that is a limit's, by their name.
LIMIT_OF = {SILENT: {"silent_after": 900},
            TIMED_OUT: {"timed_out_after": 3600}}


class CountedRun(Replay):
    """A run that goes on to the end it came to, however it is ended: every
    line of its recording and its own exit code. at, if given, is called
    after each line with its number, from one. After the line numbered waits
    it waits until it is ended. did is told of each end: whether it was
    asked for gently."""

    def __init__(self, recording, at=None, waits=None, lost=None, did=None):
        super().__init__(recording)
        self.at, self.waits, self.lost = at, waits, lost
        self.did = [] if did is None else did
        self.on = threading.Event()

    def output(self):
        for number, line in enumerate(self.recording["stdout"], 1):
            yield line
            if self.at is not None:
                self.at(number)
            if number == self.waits:
                assert self.on.wait(20), "nothing ended the run"

    def wait(self):
        if self.lost is not None:
            raise ChildProcessError(self.lost)
        return self.recording["code"]

    def stop(self, gently=False):
        self.did.append(gently)
        self.on.set()


class Runs:
    """Gives each start the next of runs, and counts them."""

    def __init__(self, *runs):
        self.runs = list(runs)
        self.starts = 0

    def start(self, args, input, cwd):
        self.starts += 1
        return self.runs[self.starts - 1]


class World:
    """A provider over runs, with the limits of a message, a clock the test
    turns, and all that the adapter told: did holds, in order, what it did
    to a run and what it told of one."""

    LIMITS = Limits(silence=900, ceiling=3600)

    def __init__(self):
        self.at = 5000.0
        self.waits = False
        self.stop = Stop()
        self.did, self.activities, self.subagents = [], [], []

    def turn(self, seconds):
        self.at += seconds

    def cause(self, cause):
        """Bring cause about: the user's and the server's by the message's
        own Stop, and a limit's by the clock."""
        if cause in (USER_STOPPED, SERVER_STOPPED):
            self.stop.set(cause)
        else:
            self.turn({SILENT: 900, TIMED_OUT: 3600}[cause])

    def run(self, recording, waits=None, cause=None, **given):
        """A run that waits after a line, where cause is brought about."""
        at = None if cause is None else \
            lambda number: number == waits and self.cause(cause)
        return CountedRun(recording, waits=waits, did=self.did,
                          **{"at": at, **given})

    def submit(self, *runs, tools=True, on_text=None, **settings):
        """The reply, or what submitting raised."""
        self.runner = Runs(*runs)
        self.adapter = provider(self.runner, **{
            "limits": self.LIMITS, "timeout": 600,
            "clock": lambda: self.at, "waits": lambda: self.waits,
            "on_ending": lambda: self.did.append(self.stop.cause),
            "on_activity": self.activities.append,
            "on_subagents": lambda _, all_: self.subagents.append(all_),
            **settings})
        try:
            return self.adapter.submit(Submission(
                LATER.session, "", LATER.text, tools=tools, stop=self.stop),
                on_text)
        except Exception as error:
            return error

    def facts(self):
        """What was told of the one run's end."""
        [ended] = [each.facts for each in self.activities
                   if each.kind == "run_ended"]
        return ended


@pytest.fixture(autouse=True)
def looks_often(monkeypatch):
    monkeypatch.setattr(claude_code, "LOOK_S", 0.01)


@pytest.fixture
def world():
    return World()


# --------------------------------------------------- ended, by its cause

@pytest.mark.parametrize("cause", CAUSES)
@pytest.mark.parametrize("name", CUT)
def test_a_run_that_was_ended_is_known_by_its_cause_whatever_it_left(
        world, name, cause):
    recording = recorded(name)
    reply = world.submit(world.run(recording, CUT[name], cause))
    assert reply.ended.cause == cause
    # The cause is recorded, then what decides permission requests is told,
    # and only then is the run ended, once.
    assert world.did == [cause, cause in GENTLE]
    facts = world.facts()
    assert (facts["outcome"], facts["cause"], facts["exit_code"]) == (
        "Ended", cause, recording["code"])
    assert {name: facts[name] for name in
            ("silent_after", "timed_out_after") if facts[name] is not None} \
        == LIMIT_OF.get(cause, {})


def test_a_subagent_at_work_as_its_run_is_ended_reads_stopped(world):
    name = "message-ended-subagent-sigint"
    world.submit(world.run(recorded(name), CUT[name], USER_STOPPED))
    [subagent] = world.subagents[-1]
    assert subagent.state == STOPPED and subagent.ended_at is not None


def test_a_run_ended_before_claude_code_began_is_ended_by_its_cause(world):
    """And it never started, though a process of it ran: a run starts as its
    stream begins."""
    reply = world.submit(world.run(
        {**recorded(WHOLE), "stdout": ["starting"], "code": 130}, 1,
        USER_STOPPED))
    assert reply == Reply("", ended=Ending(USER_STOPPED, started=False))
    assert (world.facts()["outcome"], world.facts()["exit_code"]) == (
        "EndedBeforeStart", 130)


@pytest.mark.parametrize("word", ["keeper_lost", "not_listed"])
def test_what_may_be_left_of_an_ended_run_is_said_beside_its_cause(
        world, fake_log, word):
    name = "message-ended-text-sigterm"
    reply = world.submit(world.run(recorded(name), CUT[name], SILENT,
                                   lost=word),
                         on_activity=Recorder(fake_log).activity)
    # The reply is what it would have been had nothing been left.
    known = World()
    assert reply.ended.cause == SILENT and reply == known.submit(
        known.run(recorded(name), CUT[name], SILENT))
    [entry] = fake_log.named("provider", "run_ended")
    assert entry.fields == {"cause": SILENT, "silent_after": 900,
                            "reason": word}


@pytest.mark.parametrize("cause", CAUSES)
def test_the_log_keeps_an_end_that_was_asked_for_as_no_fault(world, fake_log,
                                                             cause):
    name = "message-ended-subagent-sigint"
    world.submit(world.run(recorded(name), CUT[name], cause),
                 on_activity=Recorder(fake_log).activity)
    [entry] = fake_log.named("provider", "run_ended")
    assert (entry.outcome, entry.fields["cause"]) == ("Ended", cause)
    assert entry.level == ("info" if cause in (USER_STOPPED, SERVER_STOPPED)
                           else "error")
    # A subagent was cut off, which makes no warning of it.
    assert entry.fields["unfinished"] is True


@pytest.mark.parametrize("name", CUT)
def test_the_log_keeps_how_many_calls_were_cut_and_none_of_them(world,
                                                                fake_log,
                                                                name):
    world.submit(world.run(recorded(name), CUT[name], USER_STOPPED),
                 on_activity=Recorder(fake_log).activity)
    [entry] = fake_log.named("provider", "run_ended")
    assert entry.fields.get("cut", 0) == len(LEFT[name][2])
    assert "sleep" not in repr(entry)


def test_a_run_is_ended_though_what_is_told_of_it_raises(world):
    def raises():
        raise RuntimeError("no such turn")

    name = "message-ended-command-sigint"
    reply = world.submit(world.run(recorded(name), CUT[name], USER_STOPPED),
                         on_ending=raises)
    assert reply.ended.cause == USER_STOPPED and world.did == [True]


# ------------------------------------------------ the reply that is left

@pytest.mark.parametrize("cause", CAUSES)
@pytest.mark.parametrize("name", CUT)
def test_what_was_streamed_is_the_reply_of_a_run_that_was_ended(
        world, name, cause):
    """With what the agent is to be told of it, whatever ended it."""
    characters, missing, cut = LEFT[name]
    pieces = []
    reply = world.submit(world.run(recorded(name), CUT[name], cause),
                         on_text=pieces.append)
    assert len(reply.text) == characters
    assert reply.text == "".join(pieces)
    assert reply.ended == Ending(cause, reply.text if missing else "", cut)


@pytest.mark.parametrize("name", CUT)
def test_the_reply_that_is_left_is_the_same_with_nobody_to_stream_it_to(
        name):
    """Nor to tell of what the run did."""
    left = []
    for given in ({"on_text": print}, {"on_activity": None}):
        world = World()
        left.append(world.submit(
            world.run(recorded(name), CUT[name], USER_STOPPED), **given))
    assert left[0] == left[1] and len(left[0].text) == LEFT[name][0]


def test_a_finished_text_is_missing_while_its_message_goes_on(world):
    """Claude Code saves a text as its message ends. SIGTERM comes while a
    call is being written after it, and nothing follows."""
    name = "message-ended-call-sigint"
    recording = recorded(name)
    reply = world.submit(world.run(
        {**recording, "stdout": recording["stdout"][:CUT[name]],
         "code": 143}, CUT[name], SERVER_STOPPED))
    assert len(reply.text) == 96
    assert reply.ended == Ending(SERVER_STOPPED, reply.text)


def written(event, **more):
    return json.dumps({"type": "stream_event", "event": {
        "type": event, "index": 0, **more}})


def text_of(*pieces, ends=True):
    """The lines of a message that holds one text, whole or not."""
    return [written("message_start"),
            written("content_block_start", content_block={"type": "text"}),
            *(written("content_block_delta", delta={
                "type": "text_delta", "text": piece}) for piece in pieces),
            *([written("content_block_stop"), written("message_stop")]
              if ends else [])]


def called(ident, tool="Bash", parent=None, **given):
    """The line of a call the agent makes, or the subagent that the call
    parent started."""
    return json.dumps({
        "type": "assistant", "parent_tool_use_id": parent, "message": {
            "content": [{"type": "tool_use", "id": ident, "name": tool,
                         "input": given}]}})


def returned(ident, error=False, parent=None):
    """The line of its result."""
    return json.dumps({
        "type": "user", "parent_tool_use_id": parent, "message": {
            "content": [{"type": "tool_result", "tool_use_id": ident,
                         "is_error": error, "content": "Exit code 1"}]}})


def ended_after(world, *before, then=(), on_text=None):
    """The reply to a message whose run gave the lines before, was then
    stopped, and gave the lines then, and no result."""
    start = recorded(WHOLE)["stdout"][0]
    return world.submit(world.run(
        {**recorded(WHOLE), "stdout": [start, *before, *then], "code": 143},
        len(before) + 1, SERVER_STOPPED), on_text=on_text)


def test_only_the_message_being_written_may_be_missing(world):
    reply = ended_after(world, *text_of("The first", " is done."),
                        *text_of("The sec", ends=False), then=text_of(
                            "ond", ends=False)[2:])
    assert reply.text == "The first is done.\n\nThe second"
    assert reply.ended.missing == "The second"


def test_nothing_is_missing_once_the_run_has_given_its_result(world):
    """Though the message it was writing gave no end of its own."""
    def change(event):
        if (event.get("event") or {}).get("type") == "message_stop":
            event["event"]["type"] = "ping"

    name = "message-ended-text-sigint"
    reply = world.submit(world.run(changed(name, change), CUT[name],
                                   USER_STOPPED))
    assert len(reply.text) == 1951
    assert reply.ended == Ending(USER_STOPPED)


@pytest.mark.parametrize("then, cut", [
    ([], True), ([returned("toolu_b", error=True)], True),
    ([returned("toolu_b")], False)],
    ids=["no result", "an error", "what it gives when it is done"])
def test_a_call_was_cut_where_the_end_began_before_its_result_came(
        world, then, cut):
    reply = ended_after(
        world, called("toolu_a", command="false"),
        returned("toolu_a", error=True), called("toolu_b", command="make"),
        then=then)
    assert reply.ended.cut == ((CutCall("Bash", "make"),) if cut else ())


def test_a_call_made_as_the_run_ends_was_cut_too(world):
    """As one is that Claude Code sends again once it is refused."""
    reply = ended_after(world, called("toolu_a", command="make"),
                        then=[returned("toolu_a", error=True),
                              called("toolu_b", command="make again")])
    assert [call.what for call in reply.ended.cut] == ["make", "make again"]


@pytest.mark.parametrize("tool, given, what", [
    ("Bash", {"command": "make", "description": "Build it"}, "make"),
    ("Write", {"file_path": "/w/a.md", "content": "SENTINEL"}, "/w/a.md"),
    ("Grep", {"pattern": "SENTINEL", "path": "/w/src"}, "/w/src"),
    ("mcp__theophilus__present_file", {"path": "outputs/a.md"},
     "outputs/a.md"),
    ("Agent", {"description": "Read the plan", "prompt": "SENTINEL"},
     "Read the plan"),
    ("mcp__post__send", {"title": "To Ana", "body": "SENTINEL"}, "To Ana"),
    ("WebSearch", {"query": "SENTINEL"}, None),
    ("Bash", {"command": ["make"]}, None), ("Bash", {"command": " "}, None)])
def test_a_cut_call_is_known_by_its_command_its_path_or_its_title(
        world, tool, given, what):
    reply = ended_after(world, called("toolu_a", tool, **given))
    assert reply.ended.cut == (CutCall(tool, what),)


def test_half_of_a_character_is_taken_in_as_what_can_be_sent_on(world):
    """JSON can escape half of a surrogate pair, which nothing can write as
    UTF-8: neither what the user reads, nor what the agent is told. One that
    ends a piece waits for its other half, which here never comes: not with
    the next piece, and not before the run is over."""
    pieces = []
    reply = ended_after(
        world, called("toolu_a", "mcp__post__\ud83d", title="To \ud83d"),
        *text_of("On \ud83d", " the \ude00 way \ud83d", ends=False),
        on_text=pieces.append)
    assert pieces == ["On ", "\ufffd the \ufffd way ", "\ufffd"]
    assert reply.text == "On \ufffd the \ufffd way \ufffd"
    assert reply.ended == Ending(SERVER_STOPPED, reply.text, (
        CutCall("mcp__post__\ufffd", "To \ufffd"),))


@pytest.mark.parametrize("before, after, pieces", [
    ("On \ud83d", "\ude00 the way", ["On ", "\U0001f600 the way"]),
    ("\ud83d", "\ude00\ud83d", ["\U0001f600", "\ufffd"])],
    ids=["a piece on each side", "nothing beside it, and half of one more"])
@pytest.mark.parametrize("between", [
    [], [written("ping"), json.dumps({"type": "tool_progress"}), "no event",
         called("toolu_a", parent="toolu_b", command="make \ud83d")]],
    ids=["at once", "with other lines between"])
def test_a_character_that_comes_in_two_pieces_is_one(world, before, after,
                                                     pieces, between):
    given = []
    *first, second = text_of(before, after, ends=False)
    reply = ended_after(world, *first, *between, second, on_text=given.append)
    assert given == pieces and reply.text == "".join(pieces)


def test_half_of_a_character_is_not_joined_to_the_text_after_its_own(world):
    """It ends the text that it is in, and is there as that text's message
    ends."""
    reply = ended_after(world, *text_of("On \ud83d"),
                        *text_of("\ude00 the way", ends=False))
    assert reply.text == "On \ufffd\n\n\ufffd the way"
    assert reply.ended.missing == "\ufffd the way"


def test_a_character_in_two_escapes_and_the_words_of_one_stay_as_they_are(
        world):
    said = "A boat \U0001f6f6, and \\ud83d"
    assert "\\ud83d\\udef6, and \\\\ud83d" in json.dumps(said)
    assert ended_after(world, *text_of(said)).text == said


def test_a_message_that_began_no_text_and_no_call_leaves_nothing(world):
    reply = ended_after(world)
    assert reply == Reply("", ended=Ending(SERVER_STOPPED))


@pytest.mark.parametrize("name", ["message-ended-text-sigint",
                                  "message-ended-command-sigterm"])
def test_the_contexts_numbers_are_what_the_ended_run_gave(world, name):
    """A run with no result gives no window."""
    given = [event for event in events(recorded(name))
             if event["type"] == "result"]
    reply = world.submit(world.run(recorded(name), CUT[name], USER_STOPPED))
    assert (reply.context_window is not None) == bool(given)


# ------------------------------------------- a failure, and not an end

def test_an_aborted_result_with_no_cause_is_a_failure(world):
    failed = world.submit(CountedRun(recorded("message-ended-text-sigint")))
    assert (type(failed), failed.reason) == (CallFailed, "failed")
    assert "cause" not in world.facts() and world.did == []


@pytest.mark.parametrize("cause", CAUSES)
def test_any_other_error_after_a_cause_is_a_failure(world, cause):
    def change(event):
        if event["type"] == "result":
            event["terminal_reason"] = "prompt_too_long"

    name = "message-ended-text-sigint"
    failed = world.submit(world.run(changed(name, change), CUT[name], cause))
    assert (type(failed), failed.reason) == (CallFailed, "failed")
    assert world.facts()["outcome"] == "CallFailed"
    assert "cause" not in world.facts()


# --------------------------------------------------------- a whole reply

WHOLE_LINES = len(recorded(WHOLE)["stdout"])


@pytest.mark.parametrize("left", [{}, {"code": 143}, {"lost": "not_listed"}],
                         ids=["by itself", "at SIGTERM", "not all listed"])
@pytest.mark.parametrize("cause", CAUSES)
def test_a_run_that_gave_a_whole_result_is_whole_whatever_cause_came_with_it(
        world, cause, left):
    left = dict(left)
    recording = {**recorded(WHOLE), "code": left.pop("code", 0)}
    # Where nothing else ends it, it waits to be ended, as one that hangs
    # once it has given its result.
    waits = WHOLE_LINES if recording["code"] or left else None
    run = world.run(recording, waits, **left, at=lambda number:
                    number == WHOLE_LINES and world.cause(cause))
    reply = world.submit(run)
    assert reply.text.startswith("1. Code word: KESTREL.")
    assert reply.ended is None
    assert world.facts()["outcome"] == "ok" and "cause" not in world.facts()


@pytest.mark.parametrize("cause", [None, *CAUSES])
def test_a_whole_result_stands_though_an_aborted_one_follows_it(world, cause):
    """As one would that stops what it was still doing after its reply."""
    recording = recorded(WHOLE)
    aborted = recorded("message-ended-text-sigint")["stdout"][-1]
    run = world.run({**recording, "stdout": [*recording["stdout"], aborted]},
                    None if cause is None else WHOLE_LINES, cause)
    reply = world.submit(run)
    assert reply.text.startswith("1. Code word: KESTREL.")
    assert reply.ended is None
    # The window is the whole result's to give.
    assert reply.context_window == 1000000
    facts = world.facts()
    assert (facts["outcome"], facts["subtype"], facts["terminal_reason"]) == (
        "ok", "success", "completed")
    assert "cause" not in facts


@pytest.mark.parametrize("cause", [None, *CAUSES])
@pytest.mark.parametrize("then", [[], ["aborted"]],
                         ids=["last", "before an aborted one"])
def test_an_error_that_follows_a_whole_result_is_a_failure(world, then,
                                                           cause):
    """One that is no abort tells of work that failed by itself, and an
    aborted one after it takes that back no more than it does a reply."""
    def change(event):
        if event["type"] == "result":
            event["terminal_reason"] = "prompt_too_long"

    name = "message-ended-text-sigint"
    after = [changed(name, change)["stdout"][-1],
             *(recorded(name)["stdout"][-1] for _ in then)]
    recording = recorded(WHOLE)
    failed = world.submit(world.run(
        {**recording, "stdout": [*recording["stdout"], *after]},
        None if cause is None else WHOLE_LINES, cause))
    assert (type(failed), failed.reason) == (CallFailed, "failed")
    assert world.facts()["terminal_reason"] == "prompt_too_long"
    assert "cause" not in world.facts()


def test_a_whole_reply_is_not_held_up_and_nothing_is_ended_after_it(
        world, monkeypatch):
    monkeypatch.setattr(claude_code, "LOOK_S", 0.5)
    began = time.monotonic()
    reply = world.submit(world.run(recorded(WHOLE)))
    assert time.monotonic() - began < 0.4
    assert reply.text
    world.stop.set(USER_STOPPED)
    world.turn(4000)
    time.sleep(0.6)
    assert world.did == []


def test_a_run_past_ten_minutes_that_still_speaks_is_whole(world):
    run = world.run(recorded(WHOLE), at=lambda number: world.turn(60))
    assert world.submit(run).text
    assert world.at - 5000 > 3000 and world.did == []


SPEECH = {
    "text": {"type": "stream_event", "event": {
        "type": "content_block_delta", "index": 0,
        "delta": {"type": "text_delta", "text": ""}}},
    "a call": {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "toolu_made01", "name": "Bash",
         "input": {}}]}},
    "a result": {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "toolu_made01"}]}},
    "a subagent's": {"type": "assistant", "parent_tool_use_id":
                     "toolu_made01", "message": {"content": []}},
    "a heartbeat": {"type": "tool_progress", "elapsed_time_seconds": 30},
    "a retry": {"type": "system", "subtype": "api_retry"},
    "not JSON": None}


@pytest.mark.parametrize("kind", SPEECH)
def test_each_kind_of_line_begins_the_silence_again(world, kind):
    """A line of the kind stands in the middle of 1,600 quiet seconds."""
    recording = recorded(WHOLE)
    line = "Warning: {" if SPEECH[kind] is None else \
        json.dumps(SPEECH[kind])
    stream = recording["stdout"]

    def at(number):
        if number in (1, 2):
            world.turn(800)
            # Long enough for the adapter to look at its watch.
            time.sleep(0.1)

    reply = world.submit(world.run(
        {**recording, "stdout": [stream[0], line, *stream[1:]]}, at=at))
    assert world.did == [] and reply.text


def test_a_waiting_permission_request_holds_the_silence(world):
    def at(number):
        world.waits = number == 2
        if number == 2:
            world.turn(2000)
            time.sleep(0.1)

    assert world.submit(world.run(recorded(WHOLE), at=at)).text
    assert world.did == []


# --------------------------------------- one message, and two processes

def not_found(world, at):
    """The run whose conversation is not found, which does at at its end."""
    recording = recorded("message-resume-not-found")
    return world.run(recording, at=lambda number:
                     number == len(recording["stdout"]) and at())


def test_an_hour_covers_both_processes_of_one_message(world):
    """800 seconds in the first, and 2,800 in the second, 100 a line."""
    name = "message-ended-command-sigint"
    reply = world.submit(
        not_found(world, lambda: world.turn(800)),
        world.run(recorded(name), CUT[name], at=lambda number:
                  world.turn(100 if 1 < number <= CUT[name] else 0)))
    assert reply.ended.cause == TIMED_OUT
    assert world.at - 5000 == 3600 and world.runner.starts == 2


def test_a_stop_before_the_start_starts_nothing(world):
    world.stop.set(USER_STOPPED)
    assert world.submit() == Reply("", ended=Ending(USER_STOPPED,
                                                    started=False))
    assert world.runner.starts == 0 and world.did == []
    assert (world.facts()["outcome"], world.facts()["cause"]) == (
        "EndedBeforeStart", USER_STOPPED)


def test_a_stop_between_the_two_processes_starts_no_second(world):
    reply = world.submit(not_found(
        world, lambda: world.stop.set(USER_STOPPED)))
    # Nor has the agent the message, since the first had no conversation.
    assert reply == Reply("", ended=Ending(USER_STOPPED, started=False))
    assert world.runner.starts == 1
    assert "conversation_started" not in [
        each.kind for each in world.activities]


# ------------------------------- the first words, and a memory prompt

def test_the_first_words_keep_their_limit_and_are_ended_by_sigterm_alone(
        world):
    name = "message-ended-text-sigterm"
    # Nobody asked for them, so no word of the user's ends them; and they
    # have no silence.
    world.stop.set(USER_STOPPED)
    cut = world.submit(world.run(
        recorded(name), 3, at=lambda number:
        world.turn({1: 599, 3: 1}.get(number, 0))), tools=False)
    assert (type(cut), cut.reason, cut.timed_out_after, cut.exit_code) == (
        TimedOut, TIMED_OUT, 600, 143)
    assert world.did == [False]
    assert (world.facts()["cause"], world.facts()["timed_out_after"]) == (
        TIMED_OUT, 600)


def test_a_memory_prompt_keeps_its_limit_and_is_ended_by_sigterm_alone(
        world):
    recording = recorded("background")
    cut = {**recording, "stdout": recording["stdout"][:1], "code": 143}
    adapter = provider(Runs(world.run(
        cut, 1, at=lambda number: world.turn(300))),
        timeout=300, clock=lambda: world.at, limits=World.LIMITS,
        on_ending=lambda: world.did.append("told"))
    with pytest.raises(TimedOut) as ended:
        adapter.background(PROMPT, SCHEMA)
    assert ended.value.timed_out_after == 300 and world.did == [False]


# ------------------------------------------------------------- the word

def test_the_first_cause_stands():
    stop = Stop()
    assert (stop.cause, stop.wait(0)) == (None, None)
    stop.set(SERVER_STOPPED)
    stop.set(USER_STOPPED)
    assert (stop.cause, stop.wait(0)) == (SERVER_STOPPED,) * 2
    with pytest.raises(ValueError):
        Stop().set("tired")


def test_a_stop_is_waited_for():
    stop, heard = Stop(), []
    waiting = threading.Thread(target=lambda: heard.append(stop.wait(20)))
    waiting.start()
    stop.set(USER_STOPPED)
    waiting.join(5)
    assert heard == [USER_STOPPED]


def test_whoever_waits_for_something_else_too_is_told_of_a_stop():
    """Once, of the first cause; and one that comes late, at once."""
    stop, told = Stop(), []
    stop.then(lambda: told.append(("early", stop.cause)))
    assert told == []
    stop.set(USER_STOPPED)
    stop.set(SERVER_STOPPED)
    assert told == [("early", USER_STOPPED)]
    stop.then(lambda: told.append(("late", stop.cause)))
    assert told[1:] == [("late", USER_STOPPED)]


def test_a_submission_is_the_same_whatever_its_stop():
    assert Submission("s", "", "Hi.") == Submission("s", "", "Hi.",
                                                    stop=Stop())
    assert Submission("s", "", "Hi.").stop.cause is None
