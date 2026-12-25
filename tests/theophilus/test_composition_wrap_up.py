"""The composition root's wiring of the wrap-up: the one lock for the turn,
the Worker's start, its provider of its own, the lock file against two
starts on one memory, the lock by which a start waits for the runs before
it, the order of the shutdown, the Worker's call stopped at shutdown, and
the turn a wrap-up waits for."""

import contextlib
import http.client
import os
import shlex
import signal
import stat
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

import mindpalace
from clocks import FRIDAY, NOON, holding_memory, palace_of, running_from
from log_support import eventually, fake_log
from run_support import at_work, folder, gone, held_whole, stand_in
from test_api_server import events
from test_composition import (
    SOURCE,
    Spied,
    environment,
    http as sent_to,
    placed,
    request,
    run_entry_point,
)
from test_wrap_up_whole_path import (
    AGENT,
    FIRST,
    SECOND,
    USER,
    ModelRunner,
    said,
    settled,
)
from theophilus import composition
from theophilus.adapters.outbound import child_process, run_keeper
from theophilus.composition import (
    LOCK_FILE,
    MEMORY_TIMEOUT,
    RUNS_LOCK,
    RUNS_WAIT,
    StartRefused,
    Theophilus,
    configuration,
)
from theophilus.ports.memory import Parties
from theophilus.user_settings import UserSettings


@pytest.fixture
def started():
    """Starts a Theophilus, and stops each one started. With held, a
    clock, Theophilus and its memory are both held on it."""
    made = []

    def start(config, held=None, **given):
        if held is None:
            theophilus = Theophilus(config, **given)
        else:
            theophilus = holding_memory(
                Theophilus(config, clock=held, **given), held)
        theophilus.start()
        made.append(theophilus)
        return theophilus

    yield start
    for theophilus in made:
        theophilus.stop()


def soon():
    """Half a minute from now, as a start of a day that every message so
    far is from before."""
    return datetime.now().astimezone() + timedelta(seconds=30)


def named(config):
    """Saves the two names, as Naming would have."""
    config.settings_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    UserSettings(config.settings_dir).save_names(Parties(AGENT, USER))


# The wiring.


def test_one_lock_is_the_turn_of_the_api_server_and_the_scheduler(
        tmp_path, started):
    theophilus = started(placed(tmp_path))
    assert theophilus.api.turn is theophilus.turn
    assert theophilus.scheduler.turn is theophilus.turn


def test_the_tasks_left_running_are_recovered_once_as_the_worker_starts(
        tmp_path):
    theophilus = Theophilus(placed(tmp_path))
    log = []
    Spied(theophilus.memory, ["recover_tasks"], log)
    theophilus.start()
    theophilus.stop()
    assert log == [("recover_tasks",)]


def test_the_worker_has_a_provider_of_its_own_with_its_own_timeout(
        tmp_path, started):
    config = placed(tmp_path, THEOPHILUS_MODEL="haiku")
    theophilus = started(config, runner=ModelRunner())
    assert theophilus.memory_provider is not theophilus.provider
    assert theophilus.memory_runs is not theophilus.runs
    assert theophilus.memory_provider.timeout == MEMORY_TIMEOUT == 300
    assert theophilus.memory_provider.model == "haiku"
    empty = Path(theophilus.memory_provider.empty_directory)
    assert empty.is_dir() and list(empty.iterdir()) == []
    theophilus.stop()
    assert not empty.exists()


def test_the_memorys_prompts_run_in_the_empty_directory_on_the_model(
        tmp_path, started):
    config = placed(tmp_path, THEOPHILUS_MODEL="haiku",
                    THEOPHILUS_MEMORY_MODEL="sonnet")
    assert not hasattr(config, "memory_model")
    named(config)
    runner = ModelRunner()
    theophilus = started(config, runner=runner,
                         held=running_from(FRIDAY))
    said(theophilus, "m-1", FIRST)
    request(theophilus, "POST", "/api/new-session", {})
    settled(theophilus, [("extract", "done"), ("decide", "done")])
    message_args = runner.messages()[0]
    assert message_args[message_args.index("--model") + 1] == "haiku"
    assert len(runner.prompts()) == 2
    for args, cwd in runner.prompts():
        assert args[args.index("--model") + 1] == "haiku"
        assert cwd == theophilus.memory_provider.empty_directory


def test_new_session_wakes_the_worker_which_runs_the_consolidation(
        tmp_path, started):
    config = placed(tmp_path)
    named(config)
    theophilus = started(config, runner=ModelRunner(),
                         held=running_from(FRIDAY))
    said(theophilus, "m-1", FIRST)
    assert tasks_of(theophilus) == []
    request(theophilus, "POST", "/api/new-session", {})
    assert settled(theophilus, [("extract", "done"), ("decide", "done")]) \
        == [("extract", "done"), ("decide", "done")]


def tasks_of(theophilus):
    return [(task["kind"], task["state"])
            for task in reversed(palace_of(theophilus).tasks())]


# The lock file.


def test_a_second_start_on_one_memory_is_refused_and_names_its_directory(
        tmp_path, started):
    config = placed(tmp_path)
    first = started(config)
    second = Theophilus(config)
    with pytest.raises(StartRefused) as refused:
        second.start()
    second.stop()
    assert str(refused.value) == (
        f"another Theophilus is running on the memory in "
        f"{config.memory_dir}: one memory is used by one Theophilus at a "
        f"time")
    assert request(first, "GET", "/api/names")[0] == 200
    lock = config.memory_dir / LOCK_FILE
    assert stat.S_IMODE(lock.stat().st_mode) == 0o600


def test_a_refused_start_touches_no_memory(tmp_path, started):
    config = placed(tmp_path)
    named(config)
    started(config)
    second = Theophilus(config)
    log = []
    Spied(second.memory, ["set_parties", "recover_tasks", "open_session",
                          "request_rollup"], log)
    with pytest.raises(StartRefused):
        second.start()
    second.stop()
    assert log == []


def test_once_stopped_the_memory_may_be_started_again(tmp_path, started):
    config = placed(tmp_path)
    started(config).stop()
    started(config)


def test_on_another_memory_a_second_start_is_taken(tmp_path, started):
    started(placed(tmp_path / "a"))
    started(placed(tmp_path / "b"))


def test_a_crash_lets_go_of_the_lock(tmp_path, started):
    given = {**os.environ, **environment(tmp_path),
             "PYTHONPATH": str(SOURCE),
             "THEOPHILUS_PROVIDER_COMMAND": str(tmp_path / "none")}
    process = subprocess.Popen([sys.executable, "-m", "theophilus"],
                               env=given, stderr=subprocess.PIPE, text=True)
    try:
        assert "listening" in process.stderr.readline()
        config = configuration(given)
        refused = Theophilus(config)
        with pytest.raises(StartRefused):
            refused.start()
        refused.stop()
        process.send_signal(signal.SIGKILL)
        assert process.wait(20) == -signal.SIGKILL
    finally:
        process.kill()
        process.wait()
        process.stderr.close()
    started(config)


# The runs before a start.


def test_a_start_waits_longer_than_a_run_has_to_end():
    assert RUNS_WAIT > child_process.GRACE + run_keeper.LISTED_IN_ALL


def test_a_start_waits_for_a_run_that_is_still_being_ended(
        folder, started, monkeypatch):
    config = placed(folder, THEOPHILUS_RUN_DIR=str(folder / "runs"),
                    THEOPHILUS_PROVIDER_COMMAND=shlex.join(
                        stand_in(folder)))
    earlier = started(config)
    earlier.runs._runner.grace = 2
    assert next(earlier.runs.start(["deaf"], "", None).output()) == "here"
    earlier.stop()
    assert at_work(folder)
    # The files a run left are cleared once the run is gone.
    cleared = []
    monkeypatch.setattr(composition, "clear_run_files",
                        lambda _: cleared.append(gone(folder, 0.5)))
    started(config)
    assert cleared == [True]
    lock = config.memory_dir / RUNS_LOCK
    assert stat.S_IMODE(lock.stat().st_mode) == 0o600


def test_a_start_whose_wait_runs_out_goes_on_and_records_the_run_left(
        folder, started, monkeypatch, fake_log):
    config = placed(folder)
    config.memory_dir.mkdir(mode=0o700)
    monkeypatch.setattr(composition, "RUNS_WAIT", 1)
    run = child_process.ChildProcessRunner(
        stand_in(folder), lock=config.memory_dir / RUNS_LOCK).start(
        ["stays"], "", None)
    theophilus = started(config, log=fake_log)
    [left] = fake_log.named("theophilus", "run_left")
    assert (left.level, left.fields) == ("error", {"wait_seconds": 1})
    assert request(theophilus, "GET", "/api/names")[0] == 200
    assert at_work(folder)
    run.stop()
    assert run.wait() == 128 + signal.SIGTERM


def test_a_lock_held_whole_by_a_stranger_holds_up_no_message_and_no_stop(
        folder, started):
    config = placed(folder, THEOPHILUS_PROVIDER_COMMAND=shlex.join(
        stand_in(folder, "claude")))
    named(config)
    theophilus = started(config)
    with held_whole(config.memory_dir / RUNS_LOCK):
        began = time.monotonic()
        status, sent = request(theophilus, "POST", "/api/messages",
                               {"id": "m-1", "text": FIRST})
        assert (status, sent[-1][1]["error"]) == (200,
                                                  "provider_unavailable")
        theophilus.stop()
        assert time.monotonic() - began < 2.5


def test_a_server_killed_as_it_answers_leaves_no_run_and_the_next_answers(
        folder):
    named(placed(folder))
    command = shlex.join(stand_in(folder, "claude"))
    (folder / "hold").touch()
    process, address = run_entry_point(folder,
                                       THEOPHILUS_PROVIDER_COMMAND=command)

    def send():
        with contextlib.suppress(OSError, http.client.HTTPException):
            sent_to(address, "POST", "/api/messages",
                    {"id": "m-1", "text": FIRST})

    sending = threading.Thread(target=send)
    try:
        sending.start()
        assert eventually((folder / "held").exists, 10)
        process.send_signal(signal.SIGKILL)
        assert process.wait(20) == -signal.SIGKILL
    finally:
        process.kill()
        process.wait()
        process.stderr.close()
        sending.join(20)
    assert gone(folder, 5)
    (folder / "hold").unlink()
    process, address = run_entry_point(folder,
                                       THEOPHILUS_PROVIDER_COMMAND=command)
    try:
        status, data = sent_to(address, "POST", "/api/messages",
                               {"id": "m-2", "text": FIRST})
        assert (status, events(data)[-1][0]) == (200, "reply")
        process.send_signal(signal.SIGTERM)
        assert process.wait(20) == 0
    finally:
        process.kill()
        process.wait()
        process.stderr.close()


# The shutdown.


def test_the_shutdown_goes_in_order_and_closes_the_two_files_last(tmp_path):
    theophilus = Theophilus(placed(tmp_path))
    theophilus.start()
    log = []
    # What is left of a start that went on without the memory.
    theophilus._memory_thread = SimpleNamespace(
        join=lambda timeout: log.append("the start's rest"))
    for part, name in [(theophilus.api, "stop"),
                       (theophilus.guardrails, "stop"),
                       (theophilus.api, "end_replies"),
                       (theophilus.runs, "stop"),
                       (theophilus.api, "wait_for_turn"),
                       (theophilus.tools, "stop"),
                       (theophilus.scheduler, "stop"),
                       (theophilus.levelling, "stop"),
                       (theophilus.worker, "stop"),
                       (theophilus.memory, "close"),
                       (theophilus.record, "close")]:
        operation = getattr(part, name)
        # The two files are told apart by what a proxy stands before.
        kind = type(getattr(part, "inner", part)).__name__

        def logged(*arguments, operation=operation, label=f"{kind}.{name}"):
            log.append(label)
            return operation(*arguments)
        setattr(part, name, logged)
    theophilus.stop()
    assert log == ["ApiServer.stop", "Guardrails.stop",
                   "ApiServer.end_replies", "_Runs.stop",
                   "ApiServer.wait_for_turn", "ToolServer.stop",
                   "Scheduler.stop", "the start's rest", "Levelling.stop",
                   "Worker.stop", "KeptMemory.close",
                   "SqliteConversation.close"]
    # The Worker's stop stopped its call's runs, which start no more.
    with pytest.raises(OSError, match="stopping"):
        theophilus.memory_runs.start(["-p"], "", None)
    assert not theophilus.worker._thread.is_alive()
    assert not theophilus.scheduler._thread.is_alive()


def test_the_workers_call_is_stopped_and_its_task_left_for_the_next_start(
        tmp_path, started):
    config = placed(tmp_path)
    named(config)
    holding = ModelRunner(hold=True)
    friday = running_from(FRIDAY)
    theophilus = started(config, runner=holding, held=friday)
    said(theophilus, "m-1", FIRST)
    request(theophilus, "POST", "/api/new-session", {})
    assert holding.prompted.wait(10)
    began = time.monotonic()
    theophilus.stop()
    assert time.monotonic() - began < 10
    prompt_run = next(run for (args, _, _), run in zip(holding.starts,
                                                       holding.runs)
                      if any(arg.startswith("--json-schema=")
                             for arg in args))
    assert prompt_run.stopped.is_set()
    with mindpalace.MindPalace(config.memory_dir,
                               config.memory_key_file.read_text()) as palace:
        [task] = palace.tasks()
        assert (task["kind"], task["state"], task["attempts"]) == \
            ("extract", "running", 0)
    # The next start recovers it, with no attempt counted, and runs it.
    restarted = started(config, runner=ModelRunner(), held=friday)
    assert settled(restarted, [("extract", "done"), ("decide", "done")]) == \
        [("extract", "done"), ("decide", "done")]
    assert palace_of(restarted).tasks()[-1]["attempts"] == 0


# The turn.


def test_the_schedulers_wrap_up_waits_for_the_turn_and_takes_its_reply(
        tmp_path, started):
    config = placed(tmp_path)
    named(config)
    gate = threading.Event()
    runner = ModelRunner(gate=gate)
    theophilus = started(config, runner=runner)
    gate.set()
    said(theophilus, "m-1", FIRST)
    gate.clear()
    answered = []
    sending = threading.Thread(target=lambda: answered.append(
        said(theophilus, "m-2", SECOND)))
    sending.start()
    # The first message took two runs: --resume, which found no
    # conversation, then --session-id. The second's is held by the gate.
    for _ in range(200):
        if len(runner.runs) == 3:
            break
        time.sleep(0.05)
    # The hour a day starts, as if it came half a minute from now, once
    # the reply held by the gate is recorded.
    wrapping = threading.Thread(target=theophilus.scheduler.at_day_start,
                                args=(soon(),))
    wrapping.start()
    time.sleep(0.3)
    assert wrapping.is_alive()
    assert theophilus.memory.open_session() is not None
    gate.set()
    sending.join(20)
    wrapping.join(20)
    assert answered and not wrapping.is_alive()
    messages = theophilus.memory.read_messages()
    assert len(messages) == 4 and len({message.session
                                       for message in messages}) == 1
    assert theophilus.memory.open_session() is None


def test_new_session_while_a_reply_is_coming_is_refused_with_409(
        tmp_path, started):
    config = placed(tmp_path)
    named(config)
    gate = threading.Event()
    runner = ModelRunner(gate=gate)
    theophilus = started(config, runner=runner)
    sending = threading.Thread(target=lambda: said(theophilus, "m-1", FIRST))
    sending.start()
    for _ in range(200):
        if runner.runs:
            break
        time.sleep(0.05)
    status, data = request(theophilus, "POST", "/api/new-session", {})
    assert (status, data["error"]) == (409, "busy")
    gate.set()
    sending.join(20)
    status, data = request(theophilus, "POST", "/api/new-session", {})
    assert status == 200 and data["wrapped_up"] is not None


# At start.


def test_a_session_left_open_across_the_hour_is_wrapped_up_at_start(
        tmp_path, started):
    config = placed(tmp_path)
    named(config)
    earlier = started(config, runner=ModelRunner(),
                      held=running_from(NOON))
    said(earlier, "m-1", FIRST)
    session = earlier.memory.open_session()
    earlier.stop()
    # Restarted on the Friday after, when Wednesday has ended and its
    # week has not.
    restarted = started(config, runner=ModelRunner(),
                        held=running_from(FRIDAY))
    assert restarted.memory.open_session() is None
    wanted = [("extract", "done"), ("decide", "done"),
              ("decide_day", "done"), ("rollup_day", "done")]
    assert settled(restarted, wanted) == wanted
    assert {message.session for message in
            restarted.memory.read_messages()} == {session}


@pytest.mark.parametrize("closed", [True, False],
                         ids=["in a session closed since", "in the open one"])
@pytest.mark.parametrize("before, after, restart", [
    (timedelta(days=10), timedelta(0), FRIDAY),
    (timedelta(0), timedelta(days=-1), NOON - timedelta(hours=3))],
    ids=["fast, and put right", "set back"])
def test_a_clock_that_was_set_holds_off_no_wrap_up_once_a_message_is_recorded(
        tmp_path, started, before, after, restart, closed):
    config = placed(tmp_path)
    named(config)
    right, skew = running_from(NOON), [before]
    earlier = started(config, runner=ModelRunner(),
                      held=lambda: right() + skew[0])
    said(earlier, "m-1", FIRST)
    if closed:
        assert request(earlier, "POST", "/api/new-session", {})[0] == 200
    skew[0] = after
    said(earlier, "m-2", FIRST)
    session = earlier.memory.open_session()
    newest, *_ = earlier.memory.read_messages()
    assert newest.time > restart > earlier.memory.read_messages(
        1000)[-1].time
    earlier.stop()
    restarted = started(config, runner=ModelRunner(),
                        held=running_from(restart))
    assert restarted.memory.open_session() is None
    assert restarted.memory.consolidation_requested_by(session) == "schedule"


def test_a_session_with_a_message_since_the_hour_is_left_open_at_start(
        tmp_path, started):
    config = placed(tmp_path)
    named(config)
    friday = running_from(FRIDAY)
    earlier = started(config, runner=ModelRunner(), held=friday)
    said(earlier, "m-1", FIRST)
    session = earlier.memory.open_session()
    earlier.stop()
    restarted = started(config, runner=ModelRunner(), held=friday)
    assert restarted.memory.open_session() == session
    assert tasks_of(restarted) == []


def test_a_message_sent_while_the_scheduler_wraps_up_is_told_so(
        tmp_path, started):
    config = placed(tmp_path)
    named(config)
    theophilus = started(config, runner=ModelRunner())
    said(theophilus, "m-1", FIRST)
    inside, release = threading.Event(), threading.Event()
    inner = theophilus.scheduler.wrap_up

    def held(session):
        inside.set()
        assert release.wait(10)
        inner(session)

    theophilus.scheduler.wrap_up = held
    wrapping = threading.Thread(target=theophilus.scheduler.at_day_start,
                                args=(soon(),))
    wrapping.start()
    try:
        assert inside.wait(10)
        status, data = request(theophilus, "POST", "/api/messages",
                               {"id": "m-2", "text": SECOND})
        assert (status, data["error"]) == (409, "wrapping_up")
    finally:
        release.set()
        wrapping.join(10)
    assert theophilus.memory.open_session() is None
