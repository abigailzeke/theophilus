"""A reply that is ended before it is whole, on the whole path: the
composition root on a temporary directory, a real memory, and the Chat turn's
provider replaying the counted runs of Claude Code 2.1.357 that were ended.
The clock of every limit is the test's own, so that an hour takes no time."""

import json
import threading
import time
from datetime import datetime

import pytest

from first_words_support import waits_begun
from log_support import eventually, fake_log
from message_time_support import without_time
from run_support import folder, stand_in
from test_claude_code import (
    PROMPT,
    SCHEMA,
    FakeRunner,
    Replay,
    recorded,
    value,
)
from test_claude_code_ended import CUT, LIMIT_OF, WHOLE, CountedRun, Runs
from test_composition import placed, request
from test_composition_permissions import ASKED, call
from test_present_whole_path import tool_call
from theophilus.adapters.outbound import claude_code
from theophilus.adapters.outbound.child_process import ChildProcessRunner
from theophilus.adapters.outbound.sqlite_conversation import (
    SqliteConversation,
)
from theophilus.composition import (
    FIRST_WORDS_TIMEOUT,
    MEMORY_TIMEOUT,
    MESSAGE_LIMITS,
    Theophilus,
)
from theophilus.guardrails import ENDED
from theophilus.guardrails import TIMED_OUT as NO_ANSWER
from theophilus.ports.conversation import (
    ConversationUnavailable,
    RecordedEnding,
)
from theophilus.ports.memory import Message, Parties
from theophilus.ports.provider import (
    CAUSES,
    SERVER_STOPPED,
    SILENT,
    TIMED_OUT,
    USER_STOPPED,
    Ending,
    TimedOut,
)
from theophilus.run_limits import Limits
from theophilus.user_settings import UserSettings

QUESTION = "Which boat leaves first?"


def NOTHING_KEPT(cause):
    """The last event of a reply that cause ended before it had a word."""
    return ("reply", {"text": "", "context_tokens": None,
                      "context_window": None, "ended": cause})


class World:
    """A Theophilus with its names saved, on a clock the test turns, whose
    messages' runs a test gives."""

    def __init__(self, tmp_path, log):
        self.at = 5000.0
        self.log = log
        self.config = placed(tmp_path)
        self.config.settings_dir.mkdir(mode=0o700)
        UserSettings(self.config.settings_dir).save_names(
            Parties("Lark", "Ana Lima"))
        self.runs = Runs()
        # What each run was given to read.
        self.inputs = []
        self.begin()

    def begin(self):
        self.theophilus = Theophilus(self.config, runner=self, log=self.log,
                                     seconds=lambda: self.at)
        self.theophilus.start()

    def restart(self):
        self.theophilus.stop()
        self.begin()

    def start(self, args, input, cwd):
        self.args = args
        self.inputs.append(input)
        return self.runs.start(args, input, cwd)

    def given(self, *runs):
        self.runs = Runs(*runs)
        return runs[0]

    def turn(self, seconds):
        self.at += seconds

    def send(self, ident="m-1"):
        """Send a message on a thread of its own. Returns the thread, and
        the list its status and its events come in."""
        sent = []
        sending = threading.Thread(target=lambda: sent.append(request(
            self.theophilus, "POST", "/api/messages",
            {"id": ident, "text": QUESTION})))
        sending.start()
        return sending, sent

    def answered(self, ident, run):
        """Send a message whose run is run, to its end. Returns the last of
        its events, and what its run was given beside its words and its
        time."""
        self.given(run)
        sending, sent = self.send(ident)
        sending.join(20)
        words, _, told = without_time(self.inputs[-1]).partition("\n\n")
        assert words == QUESTION
        return sent[0][1][-1], told

    def ended_by(self, ident, run, end):
        """Send a message whose run waits, and is ended there by end. Returns
        as answered does, once both are over."""
        ending = threading.Thread(
            target=lambda: run.there.wait(20) and end())
        ending.start()
        given = self.answered(ident, run)
        ending.join(20)
        return given

    def stops(self, ident):
        """What has the user stop the reply to a message."""
        return lambda: self.http("POST", f"/api/messages/{ident}/stop", {})

    def http(self, *given):
        return request(self.theophilus, *given)

    def record(self):
        """The conversation's record, as nobody else has it."""
        return self.theophilus.record

    def ended(self):
        """The one entry of a run's end."""
        [entry] = self.log.named("provider", "run_ended")
        return entry


@pytest.fixture
def world(tmp_path, fake_log, monkeypatch):
    monkeypatch.setattr(claude_code, "LOOK_S", 0.01)
    made = World(tmp_path, fake_log)
    yield made
    made.theophilus.stop()


def held(recording, line):
    """A run that waits after a line until it is ended, or let on by its on.
    Its there is set once it is at that line."""
    there = threading.Event()
    run = CountedRun(recording, waits=line, at=lambda number:
                     there.set() if number == line else None)
    run.there = there
    return run


def cut(name):
    """The counted run of that name, which waits where its end began."""
    return held(recorded(name), CUT[name])


def waiting_for_the_first_words(world, *idents):
    """The first words' run, under way, once a request of each of the
    messages waits for it, and those requests, as send gives them."""
    words = world.given(held(recorded(WHOLE), 3))
    assert world.http("GET", "/api/messages")[1]["first_words"] is True
    assert words.there.wait(20)
    begun = waits_begun(world.theophilus.api)
    sent = [world.send(ident) for ident in idents]
    assert all(begun.acquire(timeout=10) for _ in sent)
    return words, sent


# ------------------------------------------------------------ the numbers

def test_a_message_has_a_silence_and_an_hour_and_the_others_a_deadline(world):
    provider = world.theophilus.provider
    assert MESSAGE_LIMITS == Limits(silence=900, ceiling=3600)
    assert provider.limits == MESSAGE_LIMITS
    assert provider.timeout == FIRST_WORDS_TIMEOUT == 600
    assert world.theophilus.memory_provider.timeout == MEMORY_TIMEOUT == 300


class AskingRun(Replay):
    """A run that asks for permission that many minutes after it began,
    having said that it is alive every ten, and then goes on to a whole
    reply."""

    def __init__(self, world, after):
        super().__init__(recorded(WHOLE))
        self.world = world
        self.tens = after // 10
        self.answers = []

    def output(self):
        first, *rest = self.recording["stdout"]
        yield first
        for _ in range(self.tens):
            self.world.turn(600)
            yield json.dumps({"type": "tool_progress"})
        url = json.loads(value(self.world.args, "--mcp-config"))[
            "mcpServers"]["theophilus"]["url"]
        self.answers.append(json.loads(call(url, "approve", ASKED)))
        yield from rest


def waiting(world):
    return world.http("GET", "/api/permissions")[1]["permissions"]


def test_a_request_may_wait_for_longer_than_a_run_may_be_silent(world):
    run = world.given(AskingRun(world, after=0))
    sending, sent = world.send()
    [asked] = eventually(lambda: waiting(world))
    world.turn(40 * 60)
    sending.join(0.2)
    assert world.http("POST", f"/api/permissions/{asked['id']}",
                      {"answer": "allow"})[0] == 200
    sending.join(20)
    assert run.answers == [{"behavior": "allow"}]
    assert sent[0][1][-1][0] == "reply"


def test_a_request_raised_in_the_fiftieth_minute_can_be_answered(world):
    run = world.given(AskingRun(world, after=50))
    sending, sent = world.send()
    [asked] = eventually(lambda: waiting(world))
    assert asked["seconds_left"] == 8 * 60
    world.turn(7 * 60)
    assert world.http("POST", f"/api/permissions/{asked['id']}",
                      {"answer": "allow"})[0] == 200
    sending.join(20)
    assert run.answers == [{"behavior": "allow"}]
    assert sent[0][1][-1][0] == "reply"


def test_a_request_left_waiting_is_refused_at_the_fifty_eighth_minute(world):
    run = world.given(AskingRun(world, after=50))
    sending, sent = world.send()
    assert eventually(lambda: waiting(world))
    world.turn(8 * 60 - 1)
    assert waiting(world)[0]["seconds_left"] == 1
    world.turn(1)
    sending.join(20)
    assert run.answers == [{"behavior": "deny", "message": NO_ANSWER}]
    # The agent goes on without the call, and has two minutes to say so.
    assert sent[0][1][-1][0] == "reply"


def test_a_silent_run_is_ended_after_fifteen_minutes(world):
    run = world.given(cut("message-ended-command-killed"))
    sending, sent = world.send()
    assert run.there.wait(20)
    world.turn(899)
    sending.join(0.2)
    assert sending.is_alive()
    world.turn(1)
    sending.join(20)
    assert run.did == [False]
    kind, reply = sent[0][1][-1]
    assert (kind, reply["ended"], len(reply["text"])) == (
        "reply", "silent", 97)
    ended = world.ended()
    assert (ended.level, ended.fields["cause"],
            ended.fields["silent_after"]) == ("error", "silent", 900)


@pytest.mark.parametrize("cause", LIMIT_OF)
def test_the_log_says_of_a_limit_before_the_agent_began_what_it_says_of_any(
        world, cause):
    """Claude Code was running, though it had given nothing yet: the agent
    was stopped, and no message was before it began."""
    starting = held({**recorded(WHOLE), "stdout": ["starting"],
                     "code": 143}, 1)
    assert world.ended_by("m-1", starting, by(world, cause))[0] == \
        NOTHING_KEPT(cause)
    ended = world.ended()
    [sent] = world.log.named("chat_turn", "provider.submit")
    assert (ended.outcome, dict(ended.fields), dict(sent.fields)) == (
        "Ended", {"cause": cause, **LIMIT_OF[cause], "exit_code": 143},
        {"cause": cause})


def test_a_memory_prompt_is_held_to_its_deadline_by_the_roots_clock(world):
    recording = recorded("background")
    run = world.given(held(
        {**recording, "stdout": recording["stdout"][:1], "code": 143}, 1))
    raised = []

    def prompt():
        try:
            world.theophilus.memory_provider.background(PROMPT, SCHEMA)
        except TimedOut as error:
            raised.append(error.timed_out_after)

    prompting = threading.Thread(target=prompt)
    prompting.start()
    assert run.there.wait(20)
    world.turn(299)
    prompting.join(0.2)
    assert prompting.is_alive()
    world.turn(1)
    prompting.join(5)
    assert raised == [300] and run.did == [False]


# ------------------------------------------------- the server's own stop

def test_a_server_stopped_in_order_while_it_answers_logs_that_it_was(world):
    run = world.given(cut("message-ended-command-sigterm"))
    sending, sent = world.send()
    assert run.there.wait(20)
    world.theophilus.stop()
    sending.join(20)
    assert sent[0][1][-1] == ("reply", {
        "text": "The code word is KESTREL.", "context_tokens": 10472,
        "context_window": None, "ended": "server_stopped"})
    # SIGTERM alone, whoever came first of the two that end it.
    assert set(run.did) == {False}
    ended = world.ended()
    assert (ended.level, ended.outcome) == ("info", "Ended")
    assert (ended.fields["cause"], ended.fields["exit_code"]) == (
        "server_stopped", 143)


def test_the_cause_is_there_before_any_run_is_stopped(world, monkeypatch):
    """Else a run could end, and be read, with nothing to say why."""
    theophilus, held, seen = world.theophilus, [], []

    def holds(message, hold=theophilus.api.stops.hold):
        held.append(hold(message))
        return held[-1]

    def stops(stop=theophilus.runs.stop):
        seen.append([each.cause for each in held])
        stop()

    monkeypatch.setattr(theophilus.api.stops, "hold", holds)
    monkeypatch.setattr(theophilus.runs, "stop", stops)
    run = world.given(cut("message-ended-command-sigterm"))
    sending, _ = world.send()
    assert run.there.wait(20)
    theophilus.stop()
    sending.join(20)
    assert seen == [["server_stopped"]]


class Closing:
    """part, which calls closes as it is closed."""

    def __init__(self, part, closes):
        self.part, self.closes = part, closes

    def __getattr__(self, name):
        return getattr(self.part, name)

    def close(self):
        self.closes()
        self.part.close()


def test_the_memory_and_the_record_are_closed_once_the_message_has_its_end(
        world, monkeypatch):
    """So that what an ended message leaves is still written to both."""
    theophilus, closed = world.theophilus, []
    for name in ("memory", "record"):
        monkeypatch.setattr(theophilus, name, Closing(
            getattr(theophilus, name), lambda name=name: closed.append(
                (name, theophilus.api.answering))))
    name, there = "message-ended-command-sigterm", threading.Event()

    def at(number):
        if number == CUT[name]:
            there.set()
        elif number == CUT[name] + 1:
            # A run takes a while to end.
            time.sleep(0.3)

    world.given(CountedRun(recorded(name), at=at, waits=CUT[name]))
    sending, sent = world.send()
    assert there.wait(20)
    assert theophilus.api.answering == "m-1"
    theophilus.stop()
    assert closed == [("memory", None), ("record", None)]
    sending.join(20)
    assert sent[0][1][-1][1]["ended"] == "server_stopped"


def test_a_message_that_waits_for_the_first_words_hears_of_the_servers_stop(
        world):
    words, [(sending, sent)] = waiting_for_the_first_words(world, "m-1")
    world.theophilus.stop()
    sending.join(20)
    assert set(words.did) == {False} and world.runs.starts == 1
    assert sent[0][1][-1] == NOTHING_KEPT("server_stopped")


def test_the_servers_stop_waits_for_every_message_that_waits(world):
    """Each is told how it was ended, by whoever stopped it first, and each is
    recorded with that, one after the other."""
    words, sent = waiting_for_the_first_words(world, "m-1", "m-2", "m-3")
    assert world.http("POST", "/api/messages/m-2/stop", {})[0] == 202
    world.theophilus.stop()
    how = {"m-1": "server_stopped", "m-2": "stopped", "m-3": "server_stopped"}
    for (sending, given), cause in zip(sent, how.values()):
        sending.join(20)
        assert given[0][1][-1] == NOTHING_KEPT(cause)
    assert world.runs.starts == 1
    world.begin()
    assert {message["id"]: message["ended"] for message in world.http(
        "GET", "/api/messages")[1]["messages"]
        if message["sender"] == "user"} == how


# -------------------------------------------------------- the user's word

def test_what_was_streamed_of_an_ended_message_is_its_reply(world):
    run = world.given(cut("message-ended-text-sigint"))
    sending, sent = world.send()
    assert run.there.wait(20)
    assert world.http("POST", "/api/messages/m-1/stop", {}) == \
        (202, {"id": "m-1", "stopping": True})
    sending.join(20)
    assert run.did == [True]
    events = sent[0][1]
    text = "".join(data["text"] for kind, data in events if kind == "text")
    kind, reply = events[-1]
    assert (kind, reply["text"], reply["ended"]) == ("reply", text, "stopped")
    assert len(text) == 1951
    read = world.http("GET", "/api/messages")[1]
    assert [(message["sender"], message["text"]) for message in
            read["messages"]] == [("agent", text), ("user", QUESTION)]
    assert read["answering"] is None
    ended = world.ended()
    assert (ended.level, ended.fields["cause"]) == ("info", "stopped")


@pytest.mark.parametrize("files", [0, 1], ids=["nothing", "a file alone"])
def test_the_log_says_whether_anything_was_kept_of_an_ended_reply(world,
                                                                  files):
    run = nothing_yet()
    if files:
        run = PresentsAFile(world)
    world.ended_by("m-1", run, world.stops("m-1"))
    [ended] = world.log.named("chat_turn", "ended")
    assert (ended.outcome, dict(ended.fields)) == (
        "ok", {"cause": "stopped", "created": bool(files)})


def test_a_reply_of_files_alone_that_was_ended_is_kept_with_its_ending(world):
    """With no word said, the file that was presented is the reply."""
    last, _ = world.ended_by("m-1", PresentsAFile(world), world.stops("m-1"))
    assert last == NOTHING_KEPT("stopped")
    [reply, asked] = world.http("GET", "/api/messages")[1]["messages"]
    assert (reply["sender"], reply["text"], reply["ended"]) == (
        "agent", "", "stopped")
    assert [file["name"] for file in reply["files"]] == ["plan.md"]
    assert asked["ended"] is None
    assert world.answered("m-2", whole())[1] == BY_THE_USER


def test_a_message_that_was_ended_before_a_word_can_be_sent_again(world):
    run = world.given(held(recorded("message-ended-text-sigterm"), 3),
                      FakeRunner(recorded(WHOLE)).start([], "", None))
    run.recording["stdout"] = run.recording["stdout"][:3]
    sending, sent = world.send()
    assert run.there.wait(20)
    world.http("POST", "/api/messages/m-1/stop", {})
    sending.join(20)
    assert sent[0][1][1:] == [NOTHING_KEPT("stopped")]
    assert len(world.http("GET", "/api/messages")[1]["messages"]) == 1
    sending, sent = world.send()
    sending.join(20)
    assert sent[0][1][-1][1]["ended"] is None
    assert len(world.http("GET", "/api/messages")[1]["messages"]) == 2


class AsksAgain(CountedRun):
    """A run that asks for permission where its end began, and sends the same
    call again as a new one as it is ended, as Claude Code does."""

    def __init__(self, world, name):
        super().__init__(recorded(name), at=self.asks, waits=CUT[name])
        self.world, self.name = world, name
        self.answers, self.calls = [], []

    def ask(self):
        url = json.loads(value(self.world.args, "--mcp-config"))[
            "mcpServers"]["theophilus"]["url"]
        self.answers.append(json.loads(call(url, "approve", ASKED)))

    def asks(self, number):
        if number == CUT[self.name]:
            self.calls.append(threading.Thread(target=self.ask))
            self.calls[0].start()
        elif number == CUT[self.name] + 1:
            self.calls[0].join(20)
            self.ask()


def test_a_reply_stopped_while_a_request_waits_asks_for_nothing_more(world):
    run = world.given(AsksAgain(world, "message-ended-command-sigint"))
    sending, sent = world.send()
    assert eventually(lambda: waiting(world))
    assert world.http("POST", "/api/messages/m-1/stop", {})[0] == 202
    sending.join(20)
    assert run.answers == [{"behavior": "deny", "message": ENDED}] * 2
    assert waiting(world) == []
    raised = [data for kind, data in sent[0][1] if kind == "permission"]
    settled = [data for kind, data in sent[0][1]
               if kind == "permission_settled"]
    assert len(raised) == 1
    assert [each["withdrawn"] for each in settled] == ["run_ending"]
    assert [entry.fields["by"] for entry in
            world.log.named("guardrails", "decided")] == ["run_ending"]


def test_a_message_stopped_as_it_waits_for_the_first_words_starts_no_run(
        world):
    """It is ended at once, whatever the first words still take. They go on to
    their end, and it is recorded then, by how it was ended."""
    words, [(sending, sent)] = waiting_for_the_first_words(world, "m-1")
    heard = world.theophilus.notices.listen()
    assert world.http("POST", "/api/messages/m-1/stop", {})[0] == 202
    sending.join(20)
    assert sent == [(200, [NOTHING_KEPT("stopped")])]
    # The run that is under way is not touched, nor what every device reads
    # of it, and nothing of the message is recorded beside it.
    read = world.http("GET", "/api/messages")[1]
    assert (read["first_words"], read["answering"], read["messages"]) == (
        True, None, [])
    assert words.did == [] and heard.next(0) is None
    words.on.set()
    assert eventually(lambda: world.theophilus.api.first.writing() is None)
    assert words.did == [] and world.runs.starts == 1
    assert said_of_each(world.http("GET", "/api/messages")[1][
        "messages"]) == [("user", "stopped"), ("agent", None)]
    # Every device hears of the one and then of the other.
    assert [heard.next(0)[1] for _ in range(5)] == [
        "message", "message", "reply_begun", "reply_ended", "reply_ended"]
    # Its log says of no agent that it was stopped, nor that it was sent it.
    [*_, ended] = world.log.named("provider", "run_ended")
    assert (ended.message_id, ended.level, ended.outcome) == (
        "m-1", "info", "EndedBeforeStart")
    [sent] = world.log.named("chat_turn", "provider.submit")
    assert dict(sent.fields) == {"cause": "stopped", "started": False}
    assert world.answered("m-2", whole())[1] == NEVER_BEGUN


def test_what_waits_behind_a_stopped_message_is_answered_after_it(world):
    """It was sent while the first words were still being written, once the
    stopped one's stream had ended, and its agent is told of that one."""
    words, [(sending, sent)] = waiting_for_the_first_words(world, "m-1")
    assert world.http("POST", "/api/messages/m-1/stop", {})[0] == 202
    sending.join(20)
    begun = waits_begun(world.theophilus.api)
    world.given(whole())
    behind, answer = world.send("m-2")
    assert begun.acquire(timeout=10) and world.runs.starts == 0
    words.on.set()
    behind.join(20)
    kind, reply = answer[0][1][-1]
    assert (kind, reply["ended"]) == ("reply", None)
    assert world.runs.starts == 1
    assert without_time(world.inputs[-1]) == f"{QUESTION}\n\n{NEVER_BEGUN}"
    assert [(message["id"], message["sender"], message["ended"])
            for message in world.http("GET", "/api/messages")[1][
                "messages"]] == [
        (None, "agent", None), ("m-2", "user", None),
        ("m-1", "user", "stopped"), ("first_words", "agent", None)]


def test_two_requests_of_one_message_are_stopped_together(world):
    """It is sent again, as after a reload, while the first still waits for
    the first words."""
    words, both = waiting_for_the_first_words(world, "m-1", "m-1")
    assert world.http("POST", "/api/messages/m-1/stop", {})[0] == 202
    for sending, sent in both:
        sending.join(20)
        assert sent[0][1][-1] == NOTHING_KEPT("stopped")
    words.on.set()
    assert eventually(lambda: world.theophilus.api.first.writing() is None)
    assert world.runs.starts == 1
    assert [message["sender"] for message in world.http(
        "GET", "/api/messages")[1]["messages"]] == ["user", "agent"]
    # It is one message all the same.
    assert world.answered("m-2", whole())[1] == NEVER_BEGUN


# ------------------------------------------------ what each device is told

def by(world, cause):
    """What ends the reply to m-1 by cause."""
    return {USER_STOPPED: world.stops("m-1"),
            SERVER_STOPPED: world.theophilus.stop,
            SILENT: lambda: world.turn(900),
            TIMED_OUT: lambda: world.turn(3600)}[cause]


class NoRunner:
    """Starts nothing."""

    def start(self, *given):
        raise FileNotFoundError("no such program")


def said_of_each(messages):
    """The sender and the ending of each message, newest first."""
    return [(message["sender"], message["ended"]) for message in messages]


@pytest.mark.parametrize("kept", [True, False], ids=["kept", "nothing kept"])
@pytest.mark.parametrize("cause", CAUSES)
def test_every_device_is_told_how_a_reply_was_ended_now_and_later(
        world, cause, kept):
    """In the stream; on the reply, or on the user's message where nothing
    was kept, as the open session is read, after a restart too; and there
    still once its session is an earlier one, and more has been said."""
    if kept:
        last, _ = world.ended_by("m-1", cut("message-ended-command-killed"),
                                 by(world, cause))
        assert (last[0], len(last[1]["text"]), last[1]["ended"]) == (
            "reply", 97, cause)
    else:
        assert world.ended_by("m-1", nothing_yet(), by(world, cause))[0] == \
            NOTHING_KEPT(cause)
    told = [("agent", cause), ("user", None)] if kept else [("user", cause)]
    if cause == SERVER_STOPPED:
        world.begin()
    assert said_of_each(world.http("GET", "/api/messages")[1][
        "messages"]) == told
    world.restart()
    read = world.http("GET", "/api/messages")[1]
    assert said_of_each(read["messages"]) == told
    # The memory's update has no run of its own, and takes none of these.
    world.theophilus.memory_provider.runner = NoRunner()
    assert world.http("POST", "/api/new-session", {})[1]["wrapped_up"] == \
        read["session"]
    assert world.answered("m-2", whole())[0][1]["ended"] is None
    read = world.http("GET", "/api/messages")[1]
    assert said_of_each(read["messages"]) == [("agent", None), ("user", None)]
    assert said_of_each(read["earlier"]["messages"]) == told
    asked = world.http("GET", "/api/messages?before=0:m-2")[1]
    assert said_of_each(asked["messages"]) == told


def test_with_no_record_the_stream_alone_tells_it(tmp_path, fake_log,
                                                  monkeypatch):
    """The memory, which the App then reads, is told nothing of it."""
    monkeypatch.setattr(claude_code, "LOOK_S", 0.01)

    def refused(self, *given):
        raise ConversationUnavailable("full", reason="disk_full")

    with monkeypatch.context() as patched:
        patched.setattr(SqliteConversation, "fill", refused)
        world = World(tmp_path, fake_log)
        try:
            last, _ = world.ended_by("m-1", cut("message-ended-text-sigint"),
                                     world.stops("m-1"))
            assert last[1]["ended"] == "stopped"
            untold = [("agent", None), ("user", None)]
            assert said_of_each(world.http("GET", "/api/messages")[1][
                "messages"]) == untold
            # Nor is there anything to tell the agent.
            assert world.answered("m-2", whole())[1] == ""
            world.theophilus.stop()
            patched.undo()
            world.begin()
            assert world.theophilus.record.filled()
            assert said_of_each(world.http("GET", "/api/messages")[1][
                "messages"]) == untold * 2
        finally:
            world.theophilus.stop()


# ------------------------------------------------- what the agent is told

ADDED = "Added by Theophilus, not written by the user. "
BY_THE_USER = f"{ADDED}The user stopped your last reply."
NEVER_BEGUN = (f"{ADDED}The user stopped a message of theirs before you began "
               "to reply to it.")
CUT_OFF = ("This conversation may say that the user rejected these calls. "
           "Nobody rejected them: they were cut off as the reply ended, and "
           "may be half done. Check what each completed before you run it "
           "again:")
CUT_244 = f"{CUT_OFF}\nBash\n> sh -c 'sleep 244; echo over'"


def whole():
    return FakeRunner(recorded(WHOLE)).start([], "", None)


def failing():
    """A run that fails by itself, with no word of a reply."""
    return FakeRunner({**recorded(WHOLE), "code": 1, "stdout":
                       recorded(WHOLE)["stdout"][:1]}).start([], "", None)


def test_the_agent_is_told_how_its_last_reply_was_ended_with_the_next_message(
        world):
    """Once: with each message until it has replied to one."""
    last, told = world.ended_by("m-1", cut("message-ended-command-sigint"),
                                world.stops("m-1"))
    assert (last[1]["ended"], told) == ("stopped", "")
    last, told = world.answered("m-2", failing())
    assert last[0] == "error" and told == f"{BY_THE_USER}\n{CUT_244}"
    last, told = world.answered("m-3", whole())
    # Of the message that failed too, as of one that a crash cut off: it is
    # the last by now.
    assert last[1]["ended"] is None and told == (
        f"{ADDED}An earlier reply of yours was stopped by the user.\n"
        f"{CUT_244}\n\n{ADDED}Your last reply was not "
        "finished: the server stopped, or the call failed. The user may have "
        "seen part of it, and a command that was running may be half done.")
    assert world.answered("m-4", whole())[1] == ""


def test_the_agent_is_told_of_a_subagent_that_was_cut_off(world):
    """By the name that Claude Code's stream gives its tool."""
    world.ended_by("m-1", cut("message-ended-subagent-sigint"),
                   world.stops("m-1"))
    told = world.answered("m-2", whole())[1]
    assert ("An Agent call below is a subagent that may have started, and may "
            "have done part of its work. The calls that a subagent had made "
            "are listed with the rest. Check what") in told
    assert told.endswith("again:\nAgent\n> Run sleep 245 command\nBash\n"
                         "> sh -c 'sleep 245; echo over'")


def test_a_text_that_claude_codes_file_may_lack_is_told_over_a_restart(world):
    """The server is stopped in order as the agent writes."""
    world.ended_by("m-1", cut("message-ended-text-sigterm"),
                   world.theophilus.stop)
    world.begin()
    [reply, _] = world.http("GET", "/api/messages")[1]["messages"]
    assert (reply["sender"], len(reply["text"])) == ("agent", 1230)
    assert world.answered("m-2", whole())[1] == "\n".join((
        f"{ADDED}Your last reply was cut off because the server stopped, "
        "and not by the user.",
        "The user saw this part of it, which may be missing from this "
        "conversation:", *(f"> {line}" for line
                           in reply["text"].split("\n"))))
    world.restart()
    assert world.answered("m-3", whole())[1] == ""


class PresentsAFile(CountedRun):
    """A run that presents a file before it has a word, and waits there."""

    CALL = {"type": "assistant", "message": {"content": [{
        "type": "tool_use", "id": "toolu_made01",
        "name": "mcp__theophilus__present_file",
        "input": {"path": "outputs/plan.md"}}]}}
    RESULT = {"type": "user", "message": {"content": [{
        "type": "tool_result", "tool_use_id": "toolu_made01"}]}}

    def __init__(self, world):
        recording = recorded("message-ended-text-sigterm")
        super().__init__({**recording, "stdout": [
            recording["stdout"][0], *map(json.dumps, (
                self.CALL, self.RESULT))]}, at=self.presents, waits=3)
        self.world, self.there = world, threading.Event()

    def presents(self, number):
        if number == 2:
            outputs = self.world.config.workspace / "outputs"
            outputs.mkdir()
            (outputs / "plan.md").write_text("# Plan\n")
            url = json.loads(value(self.world.args, "--mcp-config"))[
                "mcpServers"]["theophilus"]["url"]
            [call] = self.CALL["message"]["content"]
            assert not tool_call(url, "present_file", call["input"],
                                 call["id"])[1]
        elif number == 3:
            self.there.set()


def nothing_yet():
    """A run that is ended before it has a word or a call."""
    recording = recorded("message-ended-text-sigterm")
    return held({**recording, "stdout": recording["stdout"][:3]}, 3)


def test_a_message_sent_again_is_told_of_its_own_ending(world):
    assert world.ended_by("m-1", nothing_yet(), world.stops("m-1")) == (
        NOTHING_KEPT("stopped"), "")
    assert world.answered("m-1", whole())[1] == BY_THE_USER
    assert world.answered("m-2", whole())[1] == ""


def test_a_message_whose_server_was_killed_is_told_as_one_that_failed(world):
    """It is in the memory and the record, with nothing after it."""
    world.answered("m-1", whole())
    world.theophilus._memory_of["chat_turn"].record_message(Message(
        world.theophilus.record.open_session(), datetime.now().astimezone(),
        "user", QUESTION, "m-2"))
    world.restart()
    assert world.answered("m-3", whole())[1].startswith(
        f"{ADDED}Your last reply was not finished: the server stopped, or "
        "the call failed.")


def test_a_message_stopped_as_claude_code_starts_leaves_the_last_reply_whole(
        world):
    """The user presses stop right after sending: the reply before it is not
    what was stopped, nor is the agent told so."""
    world.answered("m-1", whole())
    starting = held({**recorded(WHOLE), "stdout": ["starting"],
                     "code": 130}, 1)
    assert world.ended_by("m-2", starting, world.stops("m-2")) == (
        NOTHING_KEPT("stopped"), "")
    assert world.answered("m-3", whole())[1] == NEVER_BEGUN


def test_a_cause_of_a_later_version_shuts_nothing(world):
    """A user may go back from a version that knows one more."""
    world.answered("m-1", failing())
    world.record().add_messages((), (RecordedEnding(
        "m-1", Ending("call_failed")),))
    world.restart()
    [message] = world.http("GET", "/api/messages")[1]["messages"]
    assert message["ended"] == "call_failed"
    last, told = world.answered("m-2", whole())
    assert last[1]["ended"] is None
    assert told == f"{ADDED}Your last reply was ended before it was finished."


def test_a_call_of_a_later_version_shuts_nothing(world):
    """It holds more of a call than this version knows, which tells the rest
    of it."""
    world.answered("m-1", failing())
    with world.record().inner._writing() as db:
        db.execute(
            "INSERT INTO endings (message, cause, missing, cut, started) "
            "VALUES ('m-1', 'stopped', '', ?, 1)", (json.dumps(
                [{"tool": "Bash", "what": "sh -c 'sleep 244; echo over'",
                  "by": "subagent-1"}]),))
    world.restart()
    last, told = world.answered("m-2", whole())
    assert last[1]["ended"] is None
    assert told == f"{BY_THE_USER}\n{CUT_244}"


def test_half_of_a_character_in_what_was_cut_shuts_nothing(world, folder):
    """Claude Code can write one, in the words of a reply and in a call, and
    nothing can be told it: a message that held one would reach the agent
    empty, and so would each after it, over a restart too. The program is a
    process here, since it is given what it reads as bytes."""
    world.runs = ChildProcessRunner(stand_in(folder, "cut_off"))
    sending, sent = world.send()
    assert eventually(lambda: world.log.named("agent", "tool_called"))
    assert world.http("POST", "/api/messages/m-1/stop", {})[0] == 202
    sending.join(20)
    assert sent[0][1][-1][1]["text"] == "A boat \ufffd"
    world.restart()
    sending, sent = world.send("m-2")
    sending.join(20)
    kind, reply = sent[0][1][-1]
    assert (kind, reply["ended"]) == ("reply", None) and reply["text"]
    read = without_time((folder / "read-2").read_text("utf-8"))
    assert read.startswith(f"{QUESTION}\n\n{BY_THE_USER}\n")
    assert "\n> A boat \ufffd\n" in read
    assert read.endswith("\nBash\n> echo \ufffd")


def test_a_message_is_refused_where_the_record_cannot_say_what_to_tell(
        world, monkeypatch):
    def unreadable():
        raise ConversationUnavailable("in use", reason="in_use")
    record = world.record().inner
    monkeypatch.setattr(record, "unreplied", unreadable)
    sending, sent = world.send()
    sending.join(20)
    [(kind, said)] = sent[0][1]
    assert (kind, said["error"], said["reason"]) == (
        "error", "conversation_unavailable", "in_use")
    assert world.inputs == []
    assert world.theophilus.memory.read_messages() == ()
    monkeypatch.undo()
    assert world.answered("m-1", whole())[1] == ""


def test_the_log_holds_nothing_of_what_the_agent_is_told(world):
    world.ended_by("m-1", cut("message-ended-command-sigterm"),
                   world.stops("m-1"))
    world.answered("m-2", whole())
    # A turn that ended a reply early was no failure, and says what it did.
    assert [(entry.level, entry.outcome, dict(entry.fields)) for entry in
            world.log.named("chat_turn", "ended")] == [
        ("info", "ok", {"cause": "stopped", "created": True}),
        ("info", "ok", {})]
    [entry] = world.log.named("chat_turn", "memory.record_ended")
    assert (entry.message_id, dict(entry.fields)) == (
        "m-1", {"cause": "stopped", "created": True})
    # The command stands where the agent's call of it does, and nowhere
    # else.
    assert [entry.name for entry in world.log.entries
            if "sleep 241" in repr(entry)] == ["tool_called"]
    assert "KESTREL" not in repr(world.log.entries)
