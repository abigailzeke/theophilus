"""The account's usage, on the whole path: the composition root on a
temporary directory, a real memory, and both providers' adapters
replaying recordings of Claude Code through the fake runner of
test_claude_code.py, on the held time of clocks.py, which both providers
hold a reset to. The chat's provider and the memory's report to one
holder, so GET /api/usage gives the latest reading of either to arrive;
a run that reports none leaves it; none is given once its window has
started again by the clock; it is held in the process alone, so a restart
starts with none; and nothing of it is logged."""

import json
from datetime import datetime, timedelta, timezone

from clocks import FRIDAY, running_from
from first_words_support import WordsRefused
from log_support import eventually
from test_claude_code import FakeRunner, recorded
from test_claude_code_usage import carrying, week_of
from test_composition import placed, request, started  # noqa: F401
from test_log_whole_path import entries
from theophilus.composition import _LatestUsage
from theophilus.ports.provider import Usage

FIRST = "Remember the made-up word quillmoss. Reply in one sentence."
SECOND = "What was the made-up word? Answer in one short sentence."
PROMPT = "Give the colour of a ripe lemon, in one word."
SCHEMA = {"type": "object", "properties": {"colour": {"type": "string"}},
          "required": ["colour"]}

# A message's reading, its week starting again three days on, and a memory
# prompt's, four days on; each as the route gives it.
CHAT_RESETS = int((FRIDAY + timedelta(days=3)).timestamp())
MEMORY_RESETS = int((FRIDAY + timedelta(days=4)).timestamp())
CHAT = (604800, 0.37, datetime.fromtimestamp(CHAT_RESETS, timezone.utc))
MEMORY = (604800, 0.52, datetime.fromtimestamp(MEMORY_RESETS, timezone.utc))


class Moving:
    """A clock that runs from start at the rate of the real one, and that a
    test moves on at once, by moved."""

    def __init__(self, start):
        self.running = running_from(start)
        self.moved = timedelta(0)

    def __call__(self):
        return self.running() + self.moved


def runs(*recordings):
    return WordsRefused(FakeRunner(*recordings))


def chat_run():
    """A message's run whose rate_limit_event carries CHAT."""
    return carrying("message-usage", week_of(utilization=0.37,
                                             resetsAt=CHAT_RESETS))


def memory_runs():
    """A memory prompt's run whose rate_limit_event carries MEMORY."""
    return FakeRunner(carrying("background", week_of(
        utilization=0.52, resetsAt=MEMORY_RESETS)))


def confirmed(theophilus):
    status, _ = request(theophilus, "PUT", "/api/names",
                        {"agent": "Lark", "user": "Ana Lima"})
    assert status == 200


def sent(theophilus, text, ident):
    status, stream = request(theophilus, "POST", "/api/messages",
                             {"id": ident, "text": text})
    assert status == 200
    return stream[-1]


def usage(theophilus):
    """The usage GET /api/usage gives, as (window, used, resets_at), or
    None."""
    status, data = request(theophilus, "GET", "/api/usage")
    assert status == 200
    given = data["usage"]
    return None if given is None else (
        given["window"], given["used"],
        datetime.fromisoformat(given["resets_at"]))


def test_the_latest_reading_of_either_provider_is_the_one_served(tmp_path,
                                                                 started):
    theophilus = started(placed(tmp_path), held=running_from(FRIDAY),
                         runner=runs(chat_run(), recorded("message-resumed")),
                         memory_runner=memory_runs())
    assert usage(theophilus) is None
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    assert usage(theophilus) == CHAT
    theophilus.memory_provider.background(PROMPT, SCHEMA)
    assert usage(theophilus) == MEMORY
    # A run of Claude Code 2.1.341, whose event says nothing of the week,
    # leaves the latest reading.
    assert sent(theophilus, SECOND, "m-2")[0] == "reply"
    assert usage(theophilus) == MEMORY


def test_once_its_window_starts_again_by_the_clock_none_is_served(
        tmp_path, started):
    clock = Moving(FRIDAY)
    theophilus = started(placed(tmp_path), held=clock,
                         runner=runs(chat_run()))
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    clock.moved = timedelta(days=3, minutes=-1)
    assert usage(theophilus) == CHAT
    clock.moved = timedelta(days=3)
    assert usage(theophilus) is None


def test_the_holder_keeps_the_latest_to_arrive_until_its_reset():
    now = FRIDAY
    holder = _LatestUsage(lambda: now)
    assert holder.read() is None
    later = Usage(604800, 0.37, FRIDAY + timedelta(days=5))
    sooner = Usage(604800, 0.52, FRIDAY + timedelta(days=3))
    holder.hold(later)
    holder.hold(sooner)
    assert holder.read() == sooner
    now = sooner.resets_at - timedelta(microseconds=1)
    assert holder.read() == sooner
    now = sooner.resets_at
    assert holder.read() is None


def test_a_restart_starts_with_none(tmp_path, started):
    config = placed(tmp_path)
    theophilus = started(config, held=running_from(FRIDAY),
                         runner=runs(chat_run()))
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    assert usage(theophilus) == CHAT
    theophilus.stop()
    again = started(config, held=running_from(FRIDAY), runner=runs())
    assert usage(again) is None


def test_nothing_of_the_usage_is_logged(tmp_path, started):
    theophilus = started(placed(tmp_path), held=running_from(FRIDAY),
                         runner=runs(chat_run()), memory_runner=memory_runs())
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    theophilus.memory_provider.background(PROMPT, SCHEMA)
    assert usage(theophilus) == MEMORY

    def logged():
        return json.dumps([kept.entry.fields
                           for kept in entries(theophilus)], default=str)

    # The reads themselves are logged as requests, by their route alone,
    # the second folded into the first's entry.
    assert eventually(lambda: '"/api/usage"' in logged())
    for told in ("0.37", "0.52", "604800", "seven_day", str(CHAT_RESETS),
                 str(MEMORY_RESETS), CHAT[2].isoformat()[:16],
                 MEMORY[2].isoformat()[:16],
                 CHAT[2].astimezone().isoformat()[:16],
                 MEMORY[2].astimezone().isoformat()[:16]):
        assert told not in logged()
