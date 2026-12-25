"""The account's usage, on the whole path: the composition root on a
temporary directory, a real memory, and both providers' adapters
replaying recordings of Claude Code through the fake runner of
test_claude_code.py, on the held time of clocks.py, which both providers
hold a reset to. The chat's provider and the memory's report to one
holder, so GET /api/usage gives the latest reading of either to arrive;
a run that reports none leaves it, and so does an update of the memory;
none is given once its window has started again by the clock; it is kept
beside the Settings file, so a restart starts with it, and a file that
cannot be read or written stops no start and no run, and is logged once;
one kept is shown neither by the route nor on the dashboard where no
provider reports the usage; and nothing of what it says is logged, nor
when."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from clocks import FRIDAY, running_from
from first_words_support import WordsRefused
from fakes import FakeUsageStore
from log_support import eventually
from test_claude_code import FakeRunner, recorded
from test_claude_code_usage import carrying, week_of
from test_composition import placed, request, started  # noqa: F401
from test_log_whole_path import entries
from test_wrap_up_whole_path import FIRST as TOLD
from test_wrap_up_whole_path import ModelRunner, settled
from theophilus.adapters.outbound.claude_code import ClaudeCodeProvider
from theophilus.adapters.outbound.usage_file import FILE_NAME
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
    holder = _LatestUsage(lambda: now, FakeUsageStore())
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


def spent(tmp_path, started):
    """Starts a Theophilus, has a message's run report CHAT, and stops it.
    Gives its configuration."""
    config = placed(tmp_path)
    theophilus = started(config, held=running_from(FRIDAY),
                         runner=runs(chat_run()))
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    assert usage(theophilus) == CHAT
    theophilus.stop()
    return config


def stored(theophilus):
    """Each call of the usage store that failed or read it, as the log
    keeps it: its name, level, outcome and fields."""
    return [(kept.entry.name, kept.entry.level, kept.entry.outcome,
             dict(kept.entry.fields)) for kept in entries(theophilus)
            if kept.entry.name.startswith("usage_store.") and
            (kept.entry.name, kept.entry.outcome) != ("usage_store.save",
                                                      "ok")]


def test_a_restart_starts_with_the_latest(tmp_path, started):
    config = spent(tmp_path, started)
    again = started(config, held=running_from(FRIDAY), runner=runs())
    assert usage(again) == CHAT


def test_a_restart_after_its_window_started_again_starts_with_none(
        tmp_path, started):
    config = spent(tmp_path, started)
    again = started(config, held=running_from(FRIDAY + timedelta(days=3)),
                    runner=runs())
    assert usage(again) is None


def test_where_no_provider_reports_it_one_kept_is_shown_nowhere(
        tmp_path, started, monkeypatch):
    config = spent(tmp_path, started)
    # As with another provider in place of the one whose run reported it.
    monkeypatch.setattr(ClaudeCodeProvider, "reports_usage", False)
    again = started(config, held=running_from(FRIDAY), runner=runs())
    assert request(again, "GET", "/api/usage") == \
        (200, {"reports_usage": False, "usage": None})
    status, body = request(again, "GET", "/api/dashboard")
    assert status == 200
    assert [panel["blocks"] for panel in body["panels"]
            if panel["id"] == "usage"] == [
        [{"kind": "text", "text": "No reading yet."}]]


def test_it_is_kept_beside_the_settings_file(tmp_path, started):
    config = spent(tmp_path, started)
    assert (config.settings_dir / FILE_NAME).is_file()
    assert (config.settings_dir / "settings.json").is_file()
    assert not list(config.workspace.rglob(FILE_NAME))


@pytest.mark.parametrize("content, reason", [
    (b'{"version": 1, "window": 6048', "malformed"),
    (b'{"version": 3, "share": 37}', "other_version")],
    ids=["cut short", "a later version's"])
def test_a_file_that_is_no_usage_stops_no_start_and_is_logged_once(
        tmp_path, started, content, reason):
    config = placed(tmp_path)
    config.settings_dir.mkdir(parents=True)
    (config.settings_dir / FILE_NAME).write_bytes(content)
    theophilus = started(config, held=running_from(FRIDAY),
                         runner=runs(chat_run()))
    assert usage(theophilus) is None and usage(theophilus) is None
    failed = ("usage_store.read", "warning", "UsageUnavailable",
              {"reason": reason})
    assert eventually(lambda: stored(theophilus)) == [failed]
    # The next run to report one replaces it.
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    assert usage(theophilus) == CHAT
    assert stored(theophilus) == [failed]
    theophilus.stop()
    assert usage(started(config, held=running_from(FRIDAY),
                         runner=runs())) == CHAT


def test_a_missing_file_is_logged_once_as_none(tmp_path, started):
    theophilus = started(placed(tmp_path), held=running_from(FRIDAY),
                         runner=runs())
    assert usage(theophilus) is None
    assert eventually(lambda: stored(theophilus)) == [
        ("usage_store.read", "debug", "ok", {"present": False})]


def test_a_write_that_fails_is_logged_and_costs_the_run_nothing(tmp_path,
                                                                started):
    config = placed(tmp_path)
    theophilus = started(config, held=running_from(FRIDAY),
                         runner=runs(chat_run()))
    confirmed(theophilus)
    # A folder in the file's place takes no file moved over it.
    (config.settings_dir / FILE_NAME).mkdir()
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    assert usage(theophilus) == CHAT
    assert eventually(lambda: stored(theophilus)[1:]) == [
        ("usage_store.save", "warning", "UsageUnavailable",
         {"reason": "not_written"})]


def test_an_update_of_the_memory_leaves_it(tmp_path, started):
    # The memory's own runs here say nothing of the week, as those of
    # Claude Code 2.1.341 did.
    theophilus = started(placed(tmp_path), held=running_from(FRIDAY),
                         runner=runs(chat_run()),
                         memory_runner=ModelRunner())
    confirmed(theophilus)
    assert sent(theophilus, TOLD, "m-1")[0] == "reply"
    assert usage(theophilus) == CHAT
    status, given = request(theophilus, "POST", "/api/new-session", {})
    assert status == 200 and given["wrapped_up"] is not None
    assert usage(theophilus) == CHAT
    done = [("extract", "done"), ("decide", "done")]
    assert settled(theophilus, done) == done
    assert usage(theophilus) == CHAT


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
    read_at = theophilus.usage.read().read_at
    for told in ("0.37", "0.52", "604800", "seven_day", str(CHAT_RESETS),
                 read_at.isoformat()[:16],
                 read_at.astimezone().isoformat()[:16],
                 str(MEMORY_RESETS), CHAT[2].isoformat()[:16],
                 MEMORY[2].isoformat()[:16],
                 CHAT[2].astimezone().isoformat()[:16],
                 MEMORY[2].astimezone().isoformat()[:16]):
        assert told not in logged()
