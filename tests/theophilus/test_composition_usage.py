"""The account's usage, on the whole path: the composition root on a
temporary directory, a real memory, and both providers' adapters
replaying recordings of Claude Code through the fake runner of
test_claude_code.py. The chat's provider and the memory's report to one
holder, so GET /api/usage gives the latest reading of either; a run that
reports none leaves it; it is held in the process alone, so a restart
starts with none; and nothing of it is logged."""

import json
from datetime import datetime, timezone

from first_words_support import WordsRefused
from log_support import eventually
from test_claude_code import FakeRunner, recorded
from test_claude_code_usage import carrying, week_of
from test_composition import placed, request, started  # noqa: F401
from test_log_whole_path import entries

FIRST = "Remember the made-up word quillmoss. Reply in one sentence."
SECOND = "What was the made-up word? Answer in one short sentence."
PROMPT = "Give the colour of a ripe lemon, in one word."
SCHEMA = {"type": "object", "properties": {"colour": {"type": "string"}},
          "required": ["colour"]}

# What message-usage.json reports; and a memory prompt's reading, a day on.
CHAT = (604800, 0.37, datetime(2026, 1, 4, 9, tzinfo=timezone.utc))
MEMORY_RESETS = 1767603600
MEMORY = (604800, 0.52, datetime(2026, 1, 5, 9, tzinfo=timezone.utc))


def runs(*names):
    return WordsRefused(FakeRunner(*(recorded(name) for name in names)))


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
    theophilus = started(placed(tmp_path),
                         runner=runs("message-usage", "message-resumed"),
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


def test_a_restart_starts_with_none(tmp_path, started):
    config = placed(tmp_path)
    theophilus = started(config, runner=runs("message-usage"))
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    assert usage(theophilus) == CHAT
    theophilus.stop()
    again = started(config, runner=runs())
    assert usage(again) is None


def test_nothing_of_the_usage_is_logged(tmp_path, started):
    theophilus = started(placed(tmp_path), runner=runs("message-usage"),
                         memory_runner=memory_runs())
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
    for told in ("0.37", "0.52", "604800", "seven_day", "1767517200",
                 str(MEMORY_RESETS), "2026-01-04", "2026-01-05"):
        assert told not in logged()
