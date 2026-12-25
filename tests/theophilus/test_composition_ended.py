"""A reply that is ended before it is whole, on the whole path: the
composition root on a temporary directory, a real memory, and the Chat turn's
provider replaying the counted runs of Claude Code 2.1.357 that were ended.
The clock of every limit is the test's own, so that an hour takes no time."""

import json
import threading

import pytest

from log_support import eventually, fake_log
from test_claude_code import Replay, recorded, value
from test_claude_code_ended import CUT, WHOLE, CountedRun, Runs
from test_composition import placed, request
from test_composition_permissions import ASKED, call
from theophilus.adapters.inbound.api_server import TOLD
from theophilus.adapters.outbound import claude_code
from theophilus.composition import (
    FIRST_WORDS_TIMEOUT,
    MEMORY_TIMEOUT,
    MESSAGE_LIMITS,
    Theophilus,
)
from theophilus.guardrails import TIMED_OUT as NO_ANSWER
from theophilus.ports.memory import Parties
from theophilus.run_limits import Limits
from theophilus.user_settings import UserSettings

QUESTION = "Which boat leaves first?"


class World:
    """A Theophilus with its names saved, on a clock the test turns, whose
    messages' runs a test gives."""

    def __init__(self, tmp_path, log):
        self.at = 5000.0
        self.log = log
        config = placed(tmp_path)
        config.settings_dir.mkdir(mode=0o700)
        UserSettings(config.settings_dir).save_names(
            Parties("Lark", "Ana Lima"))
        self.runs = Runs()
        self.theophilus = Theophilus(config, runner=self, log=log,
                                     seconds=lambda: self.at)
        self.theophilus.start()

    def start(self, args, input, cwd):
        self.args = args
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

    def http(self, *given):
        return request(self.theophilus, *given)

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


def cut(name, **given):
    """The counted run of that name, which waits where its end began."""
    there = threading.Event()
    run = CountedRun(recorded(name), waits=CUT[name], at=lambda number:
                     there.set() if number == CUT[name] else None, **given)
    run.there = there
    return run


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
    assert sent[0][1][-1] == ("error", {"error": "silent",
                                        "message": TOLD["silent"]})
    ended = world.ended()
    assert (ended.level, ended.fields["cause"],
            ended.fields["silent_after"]) == ("error", "silent", 900)


# ------------------------------------------------- the server's own stop

def test_a_server_stopped_in_order_while_it_answers_logs_that_it_was(world):
    run = world.given(cut("message-ended-command-sigterm"))
    sending, sent = world.send()
    assert run.there.wait(20)
    world.theophilus.stop()
    sending.join(20)
    assert sent[0][1][-1] == ("error", {
        "error": "server_stopped", "message": TOLD["server_stopped"]})
    # SIGTERM alone, whoever came first of the two that end it.
    assert set(run.did) == {False}
    ended = world.ended()
    assert (ended.level, ended.outcome) == ("info", "Ended")
    assert (ended.fields["cause"], ended.fields["exit_code"]) == (
        "server_stopped", 143)
