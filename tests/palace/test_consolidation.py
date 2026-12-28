"""A run of the consolidation: what asks for one and what follows it, how it
ends, how it goes on after a stop or a failure, and what is counted of a step
that ends the service. A provider of the test's own answers, and the time that
a run waits passes as the test says."""

import json
import threading
import time
from datetime import UTC, datetime

import pytest

from palace.core import consolidation, limits, running
from palace.core.extract import Extract
from palace.core.failures import Failure
from palace.core.running import FAILURES
from palace.core.segments import unread
from palace.ports.db import DayStart, OutOfTime, StorageUnavailable
from palace.ports.provider import (
    CallFailed,
    DeadlinePassed,
    ModelUnavailable,
    ProviderLimited,
    ProviderUnavailable,
    RefusedByModel,
    RequestInvalid,
    Usage,
)
from runs import (
    AT,
    Gate,
    Model,
    decision,
    each_told,
    known,
    new,
    nothing_joined,
    told_in,
    unless,
)
from support import AGENT_KEY, HOST_KEY, Client, Uncommitted, at_once

SECRET = "Zelda"
LONG = "word " * 1504                     # 1,880 tokens: a segment by itself
LESS = "word " * 1500                     # and one that leaves room for a word

# An answer that is refused, whatever it is given.
BAD = {"new_entities": [], "episodes": [told_in(999_999)]}


def refused(kind, call, *given, **more):
    with pytest.raises(Failure) as raised:
        call(*given, **more)
    assert raised.value.kind == kind, raised.value
    assert SECRET not in raised.value.message
    return raised.value.message


# What asks for a run.

def test_a_run_is_returned_before_its_work_and_told_until_it_ends(runs):
    """Every field of its state, as it is asked for, while it works and once
    it has completed."""
    gate = Gate()
    run = runs(Model(gate)).start()
    run.model.usage = Usage(604_800, 0.25, datetime(2026, 12, 9, tzinfo=UTC))
    run.say("One", LONG)
    given = run.ask(requested_by="share")
    assert given["created"] is True and given["through"] == "message:2"
    assert len(given["task_id"]) == 32
    gate.wait()
    state = {"task_id": given["task_id"], "state": "working",
             "requested_by": "share", "through": "message:2", "messages": 2,
             "unread": 2, "undecided": 0, "step": "extract", "done": 0,
             "total": 2,
             "started": "2026-12-07T20:30:00.000+08:00", "ended": None,
             "model": None, "usage": None, "failure": None, "left_stale": 0,
             "set_aside": 0, "poll_interval_ms": 5000}
    assert run.status(given) == state
    gate.opened.set()
    assert run.ended(given) == {
        **state, "state": "completed", "unread": 0, "step": None, "done": 3,
        "total": 3, "ended": "2026-12-07T20:30:00.000+08:00", "model": "small",
        "usage": {"window_seconds": 604_800, "used": 0.25,
                  "resets_at": "2026-12-09T08:00:00.000+08:00"}}
    assert run.read() == [1, 2] and run.told == []


def test_the_endpoint_gives_the_host_both_tools(runs, memory, serve):
    run = runs().start()
    server = serve(memory, consolidation=run.itself)
    host = Client(server.port, HOST_KEY)
    run.say("One")
    given = host.call("request_consolidation", through="message:1", time=AT,
                      requested_by="clock").held
    run.ended(given)
    held = host.call("consolidation_status", task_id=given["task_id"]).held
    assert held["state"] == "completed" and held["requested_by"] == "clock"
    told = json.loads(host.call("request_consolidation", through="message:1",
                                time=AT, requested_by="clock").failure)
    assert told["kind"] == "nothing_to_consolidate"
    for wrong in ({"requested_by": "agent"}, {"through": 1},
                  {"after": None}, {"extra": 1}):
        told = json.loads(host.call("request_consolidation", **{
            "through": "message:1", "time": AT, "requested_by": "user",
            **wrong}).failure)
        assert told["kind"] == "invalid_argument"
    assert Client(server.port, AGENT_KEY).call(
        "consolidation_status", task_id="a").status == 403


def test_while_a_run_works_it_comes_back_whatever_is_asked(runs,
                                                           settings_file):
    """With its own through, whatever the arguments, and whatever the state
    of the settings file."""
    gate = Gate()
    run = runs(Model(gate)).start()
    run.say("One", "Two")
    given = run.ask(1)
    gate.wait()
    run.say("Three")
    settings_file.write_text("{")
    for asked in ({}, {"through": "message:3"}, {"through": "message:9"},
                  {"through": "?"}, {"after": "message:7"}, {"time": "now"}):
        assert run.itself.request_consolidation(**{
            "through": "message:1", "time": AT, "requested_by": "user",
            **asked}) == {**given, "created": False}
    gate.opened.set()
    assert run.ended(given)["messages"] == 1


def test_eight_requests_at_once_make_one_run(runs):
    run = runs(Model(otherwise=Model.waits)).start()
    run.model.otherwise = run.model.waits
    run.say("One")
    given = at_once([run.ask] * 8)
    assert len({each["task_id"] for each in given}) == 1
    assert sorted(each["created"] for each in given) == [False] * 7 + [True]


def test_a_request_just_as_a_run_ends_is_answered_by_it_or_makes_another(
        runs):
    """And never by an error, or by a run that nobody works at."""
    run = runs().start()
    for _ in range(20):
        run.say("One")
        first = run.ask()
        run.say("Two")
        while not (second := run.ask())["created"]:
            assert second["task_id"] == first["task_id"]
        assert run.ended(second)["state"] == "completed"
    assert run.read() == list(range(1, 41))


def test_what_a_request_names_is_there_and_in_its_order(runs):
    run = runs().start()
    assert "message:345" in refused("invalid_argument", run.ask, 0)
    refused("unknown_message", run.ask, 1)
    run.say("One", "Two", "Three")
    for through in (4, 2 ** 80):
        refused("unknown_message", run.ask, through)
    for through in ("3", "episode:1", "", "message:03"):
        refused("invalid_argument", run.itself.request_consolidation, through,
                AT, "user")
    refused("unknown_message", run.ask, 2, after="message:9")
    refused("invalid_argument", run.ask, 2, after="episode:1")
    refused("invalid_argument", run.ask, 2, time="2026-12-07")
    for after in (2, 3):
        assert "before through" in refused(
            "invalid_argument", run.ask, 2, after=f"message:{after}")
    refused("unknown_task", run.status, {"task_id": "0" * 32})
    refused("unknown_task", run.status, {"task_id": "?"})
    assert run.model.asked == [] and run.log.lines == []


def test_a_log_of_nothing_new_is_nothing_to_consolidate(runs):
    run = runs().start()
    run.say("One", "Two")
    assert run.run(1)["messages"] == 1
    assert run.run(2)["messages"] == 1
    for through in (1, 2):
        refused("nothing_to_consolidate", run.ask, through)
    assert run.read() == [1, 2]


def test_a_first_run_told_to_begin_after_a_message_takes_in_none_before_it(
        runs):
    """What stands before is given as context, no later run takes it in, and
    after is for a first run alone."""
    run = runs().start()
    run.say("One", "Two", "Three", "Four")
    state = run.run(3, after="message:1")
    assert (state["messages"], run.read()) == (2, [2, 3])
    assert run.model.asked[0].part("before") == [
        "[1] Monday 2026-12-07 18:15, user, Ines: One"]
    assert "first consolidation alone" in refused(
        "invalid_argument", run.ask, 4, after="message:3")
    assert run.run(4)["messages"] == 1
    assert run.read() == [2, 3, 4]


def test_a_failed_first_run_hands_on_what_it_begins_after(runs):
    """To a request that gives none, and one that does moves it."""
    fails = ModelUnavailable("Gone.")
    run = runs(Model(fails, fails, fails)).start()
    run.say(*map(str, range(1, 7)))
    assert run.run(3, after="message:2")["messages"] == 1
    assert run.run(4)["messages"] == 2
    assert run.run(5, after="message:3")["messages"] == 2
    assert run.run(5)["messages"] == 2
    assert run.read() == [4, 5]


def test_an_after_inside_a_segment_that_is_read_stores_nothing_twice(runs):
    """The first run failed after that segment, whose last messages the next
    request takes in, and which is read already."""
    run = runs(Model(each_told, ModelUnavailable("Gone.")), segment=4).start()
    run.say(*"abcde")
    assert run.run()["done"] == 1
    assert run.read() == [1, 2, 3, 4]
    state = run.run(after="message:2")
    # The segment, a batch of what stands before the after, and one of the
    # rest.
    assert (state["state"], state["messages"], state["done"]) == (
        "completed", 3, 3)
    assert run.model.asked[-1].numbers == [5]
    assert [each.episodes for each in run.model.decided] == [[1, 2],
                                                             [3, 4, 5]]
    assert run.read() == [1, 2, 3, 4, 5]


def test_a_run_counts_what_no_completed_run_has_taken_in(runs):
    """A failed run's messages are among them, and it reaches at least as far
    as that one did."""
    run = runs(Model(each_told, ModelUnavailable("Gone."))).start()
    run.say(LONG, LESS, "Three", "Four")
    failed = run.run(3)
    assert (failed["state"], failed["messages"], failed["done"],
            failed["total"], failed["step"]) == ("failed", 3, 1, 2,
                                                 "extract")
    given = run.ask(1)
    assert given["through"] == "message:3"
    state = run.ended(given)
    assert (state["messages"], state["done"], state["total"]) == (3, 2, 2)
    assert run.run()["messages"] == 1
    assert run.read() == [1, 2, 3, 4]


def test_a_run_that_only_finishes_what_was_all_stored_completes(
        runs, database, monkeypatch):
    """One whose last word alone could not be written."""
    run = runs().start()
    run.say("One")
    ends = []
    held = consolidation._written

    def written(unit, end):
        if not ends:
            ends.append(end)
            raise StorageUnavailable("disk_full", "the disk is full")
        return held(unit, end)

    monkeypatch.setattr(consolidation, "_written", written)
    state = run.run()
    assert (state["state"], state["failure"]["kind"]) == ("failed",
                                                          "storage_failed")
    state = run.run()
    assert (state["state"], state["messages"], state["done"],
            state["total"]) == ("completed", 1, 0, 0)
    assert run.read() == [1] and len(run.model.asked) == 1


# A stop, and a start after it.

def test_a_run_cut_off_by_a_stop_goes_on_by_itself(runs):
    """Under its own task ID, at the first step that is not stored, and with
    one line of its start in the log."""
    first = runs(Model(each_told)).start()
    first.model.otherwise = first.model.waits
    first.say(LONG, LESS, "Three")
    given = first.ask()
    first.model.begun(), first.model.begun()
    first.stop()
    assert first.status(given)["state"] == "working"
    assert first.status(given)["done"] == 1 and first.read() == [1]
    second = runs(log=first.log).start()
    state = second.ended(given)
    assert (state["state"], state["done"], state["total"]) == (
        "completed", 3, 3)
    assert [asked.numbers for asked in second.model.asked] == [[2, 3]]
    assert second.model.asked[0].reasons == []
    assert second.read() == [1, 2, 3]
    assert [kind for kind, _ in first.log.lines if "started" in kind] == [
        "consolidation_started"]


def test_a_stop_between_two_tries_ends_the_wait_and_not_the_run(runs):
    first = runs(Model(ProviderUnavailable("Busy."))).start()
    first.waits.held = True
    first.say("One")
    given = first.ask()
    assert first.waits.reached.wait(30)
    first.stop()
    assert first.waits.asked == [10]
    assert first.status(given)["state"] == "working"
    assert runs().start().ended(given)["state"] == "completed"
    assert first.read() == [1]


def test_a_stop_in_the_last_try_of_a_call_is_no_failure(runs):
    first = runs(Model(*[CallFailed("It ended.")] * 3)).start()
    first.model.otherwise = first.model.waits
    first.say("One")
    given = first.ask()
    for _ in range(4):
        first.model.begun()
    first.stop()
    assert first.status(given)["state"] == "working"
    assert runs().start().ended(given)["state"] == "completed"


@pytest.mark.parametrize("said", [["One", "Two"], ["One"]],
                         ids=["a segment", "a lone message"])
def test_a_deadline_that_comes_with_a_stop_is_no_answer_too_long(runs, said):
    """Nothing is halved then, and nothing set aside: the run goes on with the
    segment whole."""
    first = runs(Model()).start()

    def late(asked):
        first.itself.stop()
        return DeadlinePassed("The call was ended at its deadline.")

    first.model.otherwise = late
    first.say(*said)
    given = first.ask()
    first.itself._thread.join(30)
    state = first.status(given)
    assert (state["state"], state["done"], state["set_aside"]) == (
        "working", 0, 0)
    second = runs().start()
    assert second.ended(given)["set_aside"] == 0
    assert [each.numbers for each in second.model.asked] == [
        [*range(1, len(said) + 1)]]
    assert len(first.model.asked) == 1


def test_a_stop_while_another_process_holds_the_memory_ends_the_wait(
        runs, database, monkeypatch):
    run = runs(Model(gate := Gate())).start()
    run.say("One")
    given, writing, met = run.ask(), database.writing, threading.Event()
    gate.wait()

    def held():
        if threading.current_thread() is run.itself._thread:
            met.set()
            raise StorageUnavailable("in_use", "another process holds it")
        return writing()

    monkeypatch.setattr(database, "writing", held)
    gate.opened.set()
    assert met.wait(30)
    run.stop()
    assert not run.itself._thread.is_alive()
    monkeypatch.undo()
    assert run.status(given)["state"] == "working" and run.read() == []
    assert runs().start().ended(given)["state"] == "completed"


def test_a_stop_in_a_halving_reads_every_message_once(runs):
    """What was stored of the halves stays, and what was not is cut anew."""
    first = runs(Model(BAD, BAD, BAD, each_told)).start()
    first.model.otherwise = first.model.waits
    first.say(*map(str, range(1, 8)))
    given = first.ask()
    for _ in range(5):
        first.model.begun()
    assert (first.status(given)["done"], first.status(given)["total"]) == (
        1, 2)
    first.stop()
    second = runs().start()
    assert second.ended(given)["state"] == "completed"
    assert [asked.numbers for asked in second.model.asked] == [[4, 5, 6, 7]]
    assert second.read() == list(range(1, 8))


def test_a_stop_while_nothing_is_done_returns_at_once(runs):
    run = runs().start()
    run.stop()
    run.say("One")
    given = run.ask()
    assert run.status(given)["state"] == "working"
    assert runs().start().ended(given)["state"] == "completed"
    never = runs()
    never.stop()


class Ended(BaseException):
    """The service was ended outright: nothing after it is done."""


def killed_in(database, at, before):
    """A connection of the database that is ended at the statement of this
    number from now on, before it is carried out or after, as a kill of the
    process ends it: what is not committed is gone."""
    connection, count = database._connection, [0]

    class Killed:
        def __getattr__(self, name):
            return getattr(connection, name)

        def execute(self, statement, *given):
            count[0] += 1
            if count[0] == at and before:
                raise Ended
            made = connection.execute(statement, *given)
            if count[0] == at:
                raise Ended
            return made

    return Killed(), count


@pytest.mark.parametrize("before", [True, False])
def test_an_end_at_any_point_of_what_stores_a_step_loses_and_doubles_nothing(
        tmp_path, runs, database, monkeypatch, before):
    """At each statement of the transaction, before it and after it."""
    answer = {"new_entities": [new("Mara")], "episodes": [
        told_in(1, mentions=["the Petrel"]),
        told_in(2, new_entities=["Mara"], named_subjects=["Mara"])]}
    run = runs()
    run.say("One", "Two")
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    whole, place = database._connection, 0
    given = None
    while True:
        place += 1
        kills = []

        def storing(asked):
            killed, count = killed_in(database, place, before)
            database._connection = killed
            kills.append(count)
            return answer

        each = runs(Model(storing)).start()
        given = given or each.ask()
        each.itself._thread.join(30)
        ended = not each.itself._thread.is_alive()
        database._connection = whole
        if whole.in_transaction:
            whole.execute("ROLLBACK")
        episodes = len(run.episodes())
        assert episodes in (0, 2)
        with database.reading(60, lambda: False) as unit:
            people = [every.profile.name for every in unit.entities()]
            assert people == (["Ines", "Mara"] if episodes else ["Ines"])
            assert (unit.last_run().done == 1) == bool(episodes)
            # What is stored is counted no more, whatever ends it then.
            assert not episodes or unit.last_run().count == 0
        if episodes:
            break
        assert ended and place < 80
        # Three ends at one step fail the run. The kill is the test's.
        whole.execute("UPDATE runs SET count = 0")
    assert place > 10
    if ended:
        assert runs().start().ended(given)["state"] == "completed"
    assert run.read() == [1, 2] and run.episodes()[0].number == 1


def test_a_memory_that_another_process_holds_for_a_moment_fails_nothing(
        runs, database, monkeypatch):
    """It waits a second and asks again, and fails nothing. So does a read
    that found no turn in time."""
    run = runs().start()
    run.say("One")
    held = {"writing": database.writing, "reading": database.reading}
    refusals = {"writing": [StorageUnavailable("in_use", "it is held")] * 3,
                "reading": [OutOfTime(waited=True),
                            StorageUnavailable("in_use", "it is held")]}

    def refusing(which):
        def unit(*given):
            if threading.current_thread() is run.itself._thread and \
                    refusals[which]:
                raise refusals[which].pop()
            return held[which](*given)
        return unit

    for which in held:
        monkeypatch.setattr(database, which, refusing(which))
    assert run.run()["state"] == "completed"
    assert refusals == {"writing": [], "reading": []}
    assert run.waits.asked == [1.0] * 5
    assert run.read() == [1]


def test_a_read_that_took_all_its_time_itself_is_a_fault_and_no_endless_wait(
        runs, database, monkeypatch):
    run = runs().start()
    run.say("One")
    reading = database.reading

    def slow(seconds, gone):
        if threading.current_thread() is run.itself._thread:
            assert seconds == 30
            raise OutOfTime(waited=False)
        return reading(seconds, gone)

    monkeypatch.setattr(database, "reading", slow)
    assert run.run()["failure"]["kind"] == "service_fault"


# What ends a run.

FIVE = [
    (ProviderUnavailable("It has too much to do."), "provider_unavailable", 4),
    (CallFailed("The call ended without an answer."),
     "provider_unavailable", 4),
    (ModelUnavailable(SECRET), "model_unavailable", 1),
    (ProviderLimited("It is at its limit.", datetime(
        2026, 12, 8, 2, tzinfo=UTC)), "provider_limited", 1),
    (ProviderLimited("Claude Code is signed out. Sign in to it again."),
     "provider_limited", 1),
    (RefusedByModel(SECRET), "output_refused", None)]


@pytest.mark.parametrize("later", [False, True], ids=["first", "later"])
@pytest.mark.parametrize("error, kind, calls", FIVE,
                         ids=lambda each: str(each)[:20])
def test_each_way_a_call_ends_is_a_failure_of_its_kind(runs, error, kind,
                                                       calls, later):
    """At the first call and at a later one, with what was stored kept. The
    message is of ours, and none of it is what was said or was printed."""
    run = runs(Model(*[each_told] * later, otherwise=error),
               PALACE_MODEL="small-1").start()
    run.say(*[f"{SECRET} {LONG}"[:7520]] * (8 if calls is None else 2))
    state = run.run()
    failure = state["failure"]
    assert (state["state"], failure["kind"], failure["retryable"]) == (
        "failed", kind, True)
    assert (state["done"], state["step"]) == (
        later + (4 if calls is None else 0), "extract")
    assert calls is None or len(run.model.asked) == calls + later
    assert run.waits.asked == ([10, 60, 300] if calls == 4 else [])
    assert failure["until"] == ("2026-12-08T10:00:00.000+08:00" if getattr(
        error, "until", None) else None)
    assert failure["message"].endswith(".") and \
        SECRET not in failure["message"] and "again by itself" not in \
        failure["message"]
    if kind in ("model_unavailable", "output_refused"):
        assert "small-1" in failure["message"]
    else:
        assert failure["message"] == str(error)
    assert run.read() == [1] * later
    assert state["ended"] == "2026-12-07T20:30:00.000+08:00"


def test_the_providers_own_model_has_a_name_in_the_sentence(runs):
    run = runs(Model(ModelUnavailable("Gone."))).start()
    run.say("One")
    assert "The model that The stand-in has by default" in \
        run.run()["failure"]["message"]


def test_a_call_that_works_at_the_last_of_the_waits_is_as_good_as_any(runs):
    fails = CallFailed("It ended.")
    run = runs(Model(fails, ProviderUnavailable("Busy."), fails, each_told,
                     fails)).start()
    run.say(LONG, LONG)
    assert run.run()["state"] == "completed"
    # The waits begin anew with the next call.
    assert run.waits.asked == [10, 60, 300, 10]
    assert [facts["tokens"] for kind, facts in run.log.lines
            if kind == "model_called"] == [
        None, None, {"read": 30, "written": 4}, None,
        {"read": 30, "written": 4}, {"read": 30, "written": 4}]


def test_a_run_that_failed_twice_is_finished_by_a_third(runs):
    gone = ModelUnavailable("Gone.")
    run = runs(Model(each_told, gone, each_told, gone, each_told)).start()
    run.say(LONG, LONG, LONG)
    tasks = {run.ask()["task_id"]}
    states = [run.ended({"task_id": tasks.copy().pop()})]
    states += [run.run(), run.run()]
    assert [(each["state"], each["messages"], each["done"], each["total"])
            for each in states] == [
        ("failed", 3, 1, 3), ("failed", 3, 1, 2), ("completed", 3, 2, 2)]
    assert run.read() == [1, 2, 3]
    # But for what is unread and undecided, which is told as it now is.
    assert run.status({"task_id": tasks.pop()}) == {
        **states[0], "unread": 0, "undecided": 0}


class Full(Uncommitted):
    """A disk with no room: nothing can be written, and all is read."""

    _writes = False

    def execute(self, statement, *given):
        if statement.startswith("BEGIN"):
            self._writes = "IMMEDIATE" in statement
        return super().execute(statement, *given) if self._writes else \
            self._connection.execute(statement, *given)


def test_a_disk_with_no_room_fails_the_run_and_is_told_until_it_is_written(
        runs, database):
    """The failure cannot be written either. The service holds it, a request
    writes it once there is room, and a start finds the run working."""
    gate = Gate()
    run = runs(Model(gate)).start()
    run.say("One")
    given = run.ask()
    gate.wait()
    whole, database._connection = database._connection, Full(
        database._connection)
    gate.opened.set()
    state = run.ended(given)
    assert (state["failure"]["kind"], state["failure"]["retryable"]) == (
        "storage_failed", True)
    assert "the disk is full" in state["failure"]["message"]
    assert state["ended"] and run.read() == [] and run.told == []
    assert "consolidation_ended" not in dict(run.log.lines)
    refused("storage_unavailable", run.ask)
    assert run.status(given) == state
    database._connection = whole
    # What a service that starts now finds is a run that works.
    with database.reading(60, lambda: False) as unit:
        assert unit.last_run().state == "working"
    again = run.ask()
    assert again["created"] is True and again["task_id"] != given["task_id"]
    assert run.ended(again)["state"] == "completed"
    assert run.status(given) == {**state, "unread": 0} and run.read() == [1]
    assert [facts["state"] for kind, facts in run.log.lines
            if kind == "consolidation_ended"] == ["failed", "completed"]


def test_a_failure_that_could_not_be_written_is_no_bar_to_the_next_start(
        runs, database):
    first = runs().start()
    first.say("One")
    whole, gate = database._connection, Gate()
    first.model.answers.append(gate)
    given = first.ask()
    gate.wait()
    database._connection = Full(whole)
    gate.opened.set()
    first.ended(given)
    first.stop()
    database._connection = whole
    assert runs().start().ended(given)["state"] == "completed"
    assert first.read() == [1]


class Fault(Exception):
    """A fault of the code's own, whose message holds what was said."""


FAULTS = {
    "in planning": lambda patch: patch.setattr(
        "palace.core.extract.Read", _fault),
    "in what is given": lambda patch: patch.setattr(
        "palace.core.extract.known", _fault),
    "in the prompt": lambda patch: patch.setattr(
        "palace.core.templates.Template.filled", _fault),
    "in the provider": lambda patch: None,
    "in the checks": lambda patch: patch.setattr(
        "palace.core.extract.wrong_with", _fault),
    "in the writing": lambda patch: patch.setattr(
        "palace.core.extract.written", _fault),
    "in the last word": lambda patch: patch.setattr(
        "palace.core.consolidation._End", _fault_once())}


def _fault(*given, **more):
    raise Fault(SECRET)


def _fault_once():
    held, made = consolidation._End, []

    def once(*given):
        if not made:
            made.append(1)
            _fault()
        return held(*given)
    return once


@pytest.mark.parametrize("where", FAULTS)
def test_a_fault_of_the_codes_own_fails_the_run_and_is_told_by_its_class(
        runs, monkeypatch, where):
    """Whatever it is in, and the thread works on at the next run."""
    run = runs(Model(*[Fault(SECRET)] * (where == "in the provider"))
               ).start()
    run.say(SECRET)
    with monkeypatch.context() as patch:
        FAULTS[where](patch)
        state = run.run()
    failure = state["failure"]
    assert (state["state"], failure["kind"], failure["retryable"]) == (
        "failed", "service_fault", True)
    assert SECRET not in failure["message"]
    [error] = run.told
    assert type(error) is Fault
    assert run.run()["state"] == "completed" and run.read() == [1]


def test_every_kind_of_failure_is_one_the_schema_and_the_tool_have():
    assert set(FAILURES) == {
        "provider_unavailable", "model_unavailable", "provider_limited",
        "output_refused", "settings_unreadable", "storage_failed",
        "service_fault"}
    assert running.FAILURES is FAILURES


def test_a_fault_that_nobody_can_be_told_of_ends_nothing_else(runs):
    run = runs(Model(Fault(SECRET)))

    def closed(error):
        raise OSError("standard error is closed")

    run.itself._tell = closed
    run.start()
    run.say("One")
    assert run.run()["state"] == "failed"
    assert run.run()["state"] == "completed"


# The count of a step that ends the service.

class Killer:
    """Ends the service at a call, as a crash in it would."""

    def __init__(self, runs, database, monkeypatch):
        monkeypatch.setattr(threading, "excepthook", lambda ended: None)
        self.runs = runs
        self.database = database
        self.release = "0.5.0"

    def start(self, *answers, otherwise=Ended(), **more):
        return self.runs(Model(*answers, otherwise=otherwise),
                         release=self.release, **more).start()

    def ends(self, *answers, request=False):
        """A service that is started, and that ends at its first call of a
        model after these answers. Returns the task that is asked for."""
        each = self.start(*answers)
        given = each.ask() if request else None
        each.itself._thread.join(30)
        assert not each.itself._thread.is_alive()
        assert len(each.model.asked) == len(answers) + 1
        return given

    def count(self):
        with self.database.reading(60, lambda: False) as unit:
            return unit.last_run().count


@pytest.fixture
def killer(runs, database, monkeypatch):
    runs().say(LONG, LONG)
    return Killer(runs, database, monkeypatch)


BY_ITSELF = "not tried again by itself"


def test_a_step_that_ends_the_service_three_times_is_begun_no_more(killer):
    """The start after them fails the run, and says that nobody but a hand
    tries it again."""
    given = killer.ends(request=True)
    for count in (1, 2):
        assert killer.count() == count
        killer.ends()
    last = killer.start()
    state = last.ended(given)
    assert last.model.asked == [] and last.told == []
    failure = state["failure"]
    assert (state["state"], failure["kind"], failure["retryable"]) == (
        "failed", "service_fault", False)
    assert BY_ITSELF in failure["message"]
    assert (state["step"], state["done"]) == ("extract", 0)
    # No start resumes it.
    after = killer.start()
    refused("unknown_task", after.status, {"task_id": "0" * 32})
    assert after.status(given) == state and after.model.asked == []


@pytest.mark.parametrize("between", ["a stop", "another failure"])
def test_what_ends_a_step_otherwise_adds_nothing_and_clears_nothing(killer,
                                                                    between):
    def other(given):
        if between == "a stop":
            each = killer.runs(Model(), release=killer.release)
            each.model.otherwise = each.model.waits
            each.start().model.begun()
            each.stop()
            return given
        each = killer.start(otherwise=ModelUnavailable("Gone."))
        assert each.ended(given)["failure"]["retryable"] is True
        given = each.ask()
        each.ended(given)
        return given

    given = killer.ends(request=True)
    given = other(given)
    assert killer.count() == 1
    given = killer.ends(request=between != "a stop") or given
    given = other(given)
    assert killer.count() == 2
    given = killer.ends(request=between != "a stop") or given
    last = killer.start()
    assert last.ended(given)["failure"]["retryable"] is False
    assert last.model.asked == []


def test_a_step_that_is_stored_clears_the_count_for_the_next(killer):
    given = killer.ends(request=True)
    killer.ends()
    # The third time it is stored, and the next step ends the service twice.
    killer.ends(each_told)
    killer.ends()
    assert killer.count() == 2
    last = killer.start(otherwise=each_told)
    assert last.ended(given)["state"] == "completed"
    assert last.read() == [1, 2]


def test_a_fault_that_is_caught_is_counted_and_carried_to_the_next_run(
        killer):
    """It fails the run at once, whatever the count."""
    first = killer.start(otherwise=Fault(SECRET))
    failure = first.run()["failure"]
    assert (failure["kind"], failure["retryable"]) == ("service_fault", True)
    assert BY_ITSELF not in failure["message"]
    given = killer.ends(request=True)
    assert killer.count() == 2
    killer.ends()
    last = killer.start()
    failure = last.ended(given)["failure"]
    assert (failure["kind"], failure["retryable"]) == ("service_fault",
                                                       False)
    assert BY_ITSELF in failure["message"]
    # The failed run before it has a count of its own, which stays.
    assert first.log.lines


def spent(killer):
    """A run whose step has ended the service too often."""
    given = killer.ends(request=True)
    killer.ends(), killer.ends()
    each = killer.start()
    each.ended(given)
    each.stop()
    return given


def test_a_run_asked_for_once_the_count_is_spent_begins_the_step_once_more(
        killer):
    """If that ends the service again, the next start fails the run."""
    spent(killer)
    given = killer.ends(request=True)
    last = killer.start()
    state = last.ended(given)
    assert (state["failure"]["kind"], state["failure"]["retryable"]) == (
        "service_fault", False)
    assert last.model.asked == []


def test_a_spent_count_stays_so_when_the_step_fails_otherwise(killer):
    spent(killer)
    each = killer.start(otherwise=ProviderUnavailable("Busy."))
    failure = each.run()["failure"]
    assert (failure["kind"], failure["retryable"]) == (
        "provider_unavailable", False)
    assert failure["message"].startswith("Busy.") and \
        BY_ITSELF in failure["message"]


INVALID = RequestInvalid("The provider refused the request as not valid.")


def test_a_provider_that_takes_no_request_for_a_valid_one_is_told_of(killer):
    """Once it was so of three messages, each asked about by itself, of which
    one is new: the first call is made again after the waits, and no other, and
    each is made once more with the names alone. It counts against no step,
    however many runs end so, and all is read once a request is taken
    again."""
    each = killer.start(otherwise=INVALID)
    each.say("Three", "Four")
    for asked in ([*[1] * 5, 2, 2, [3, 4], [3, 4], 3, 3],
                  [*[4] * 5, 1, 1, 2, 2], [*[5] * 5, 3, 3, 4, 4]):
        each.say(*["Five"] * (asked[0] == 5))
        count = len(each.model.asked)
        failure = each.run()["failure"]
        assert (failure["kind"], failure["retryable"], failure["message"]) \
            == ("provider_unavailable", True,
                "The provider took what it was asked for a request that is "
                "not valid, 3 times in a row.")
        assert [each.numbers for each in each.model.asked[count:]] == [
            number if isinstance(number, list) else [number]
            for number in asked]
        assert killer.count() == 0
    assert each.waits.asked == [10, 60, 300] * 3
    # A run of which none is new loses nothing by it, and completes.
    assert each.run()["state"] == "completed" and each.read() == []
    each.model.otherwise = each_told
    assert each.run()["state"] == "completed"
    assert each.read() == [1, 2, 3, 4, 5]


@pytest.mark.parametrize("error", [
    ProviderUnavailable("Busy."), CallFailed("It ended without an answer.")],
    ids=["unavailable", "failed"])
def test_any_other_call_that_fails_may_be_made_again_by_itself(killer, error):
    """However often it did: what is wrong may be over by then."""
    each = killer.start(otherwise=error)
    for _ in range(4):
        assert each.run()["failure"]["retryable"] is True
        assert killer.count() == 0


def test_a_request_that_is_valid_the_next_time_is_as_good_as_any(killer):
    """Within the waits of a run, which are for the first such request of it
    alone, though that was then taken; and in the run after it, which has
    waits of its own."""
    each = killer.start(*[INVALID] * 3, each_told, *[INVALID] * 3)
    state = each.run()
    assert (state["state"], state["set_aside"]) == ("completed", 1)
    assert each.waits.asked == [10, 60, 300]
    each.model.answers.extend([INVALID, each_told])
    assert each.run()["state"] == "completed"
    assert [asked.numbers for asked in each.model.asked] == [
        *[[1]] * 4, *[[2]] * 5]
    assert each.waits.asked == [10, 60, 300, 10]
    assert each.read() == [1, 2] and killer.count() == 0


def test_the_waits_of_a_run_for_a_request_are_not_begun_anew_by_a_stop(
        killer):
    """Once it was made again: then it is over, as any later one is."""
    each = killer.start(INVALID)

    def holds(asked):
        each.waits.held = True
        return INVALID

    each.model.otherwise = holds
    given = each.ask()
    until = time.monotonic() + 30
    while each.waits.asked != [10, 60]:
        assert time.monotonic() < until
        time.sleep(0.002)
    each.stop()
    last = killer.start(INVALID, INVALID, otherwise=each_told)
    assert last.ended(given)["state"] == "completed"
    assert last.waits.asked == [] and last.read() == [2]


def test_a_spent_count_is_cleared_when_the_step_is_stored(killer):
    first = spent(killer)
    each = killer.start(each_told, ModelUnavailable("Gone."))
    failure = each.run()["failure"]
    assert (failure["kind"], failure["retryable"]) == ("model_unavailable",
                                                       True)
    assert BY_ITSELF not in failure["message"]
    # What the run before says is its own, and is read from its own count.
    assert each.status(first)["failure"]["retryable"] is False


def test_a_new_release_clears_the_count_as_it_first_starts(killer):
    """A failed run may then be tried again by itself, and none is resumed.
    The second start of that release clears nothing."""
    given = spent(killer)
    killer.release = "0.6.0"
    each = killer.start()
    until = each.ended(given)["failure"]
    each.itself._begun.wait(30)
    until = each.status(given)["failure"]
    assert until["retryable"] is True and BY_ITSELF not in until["message"]
    assert each.model.asked == []
    each.stop()
    given = killer.ends(request=True)
    killer.ends()
    assert killer.count() == 2
    killer.ends()
    assert killer.count() == 3
    killer.release = "0.7.0"
    # And a run that is still working goes on, as at any start.
    last = killer.start(otherwise=each_told)
    assert last.ended(given)["state"] == "completed"


def test_nothing_of_the_count_is_said_before_it_is_spent(killer):
    given = killer.ends(request=True)
    for count in (1, 2):
        each = killer.start(otherwise=ModelUnavailable("Gone."))
        failure = each.ended(given)["failure"]
        assert killer.count() == count
        assert failure["retryable"] is True
        assert BY_ITSELF not in failure["message"]
        each.stop()
        given = killer.ends(request=True)


def test_the_step_that_is_counted_is_the_first_that_the_next_run_takes_up(
        runs, killer):
    """Before what is new, though it is a message that a failed run set aside,
    so that nothing else takes the count, or clears it."""
    killer.start(BAD, BAD, BAD, otherwise=ModelUnavailable("Gone.")).run()
    given = killer.ends(each_told, request=True)
    assert killer.count() == 1
    fails = killer.start(otherwise=Fault(SECRET))
    fails.ended(given)
    assert killer.count() == 2
    fails.say("Three")
    last = killer.start(otherwise=each_told)
    last.run()
    assert [asked.numbers for asked in last.model.asked] == [[1], [3]]
    assert last.read() == [1, 2, 3]


def test_nothing_but_that_step_is_done_before_the_functions_have_their_turns(
        killer, monkeypatch):
    given, asked, work = killer.ends(request=True), [], Extract.work

    def seen(extract, running):
        asked.append([each.numbers for each in last.model.asked])
        work(extract, running)

    monkeypatch.setattr(Extract, "work", seen)
    last = killer.runs(Model(), release=killer.release)
    assert last.start().ended(given)["state"] == "completed"
    assert asked == [[[1]]] and last.read() == [1, 2]


def test_a_part_of_a_message_is_a_step_by_itself(killer):
    """And its count is its own, and not that of another part."""
    each = killer.start(*[each_told] * 2, otherwise=BAD)
    each.say("x" * 9_000)
    each.model.answers.extend([BAD] * 3)
    given = each.ask()
    each.model.answers.append(Ended())
    each.itself._thread.join(30)
    assert [asked.numbers for asked in each.model.asked] == [
        [1], [2], [3], [3], [3], [3]]
    fails = killer.start(otherwise=Fault(SECRET))
    fails.ended(given)
    assert killer.count() == 2
    last = killer.start()
    last.model.otherwise = last.model.waits
    last.ask()
    last.model.begun()
    assert "part 2 of 2" in last.model.asked[0].part("messages")[0]


def test_a_step_that_nobody_asks_for_any_more_takes_its_count_with_it(killer):
    """Where a request begins after it."""
    killer.ends(request=True)
    killer.ends()
    fails = killer.start(otherwise=ModelUnavailable("Gone."))
    fails.itself._begun.wait(30)
    with killer.database.reading(60, lambda: False) as unit:
        task = unit.last_run().task
    fails.ended({"task_id": task})
    assert killer.count() == 2
    each = killer.start()
    each.ask(after="message:1")
    each.itself._thread.join(30)
    assert [asked.numbers for asked in each.model.asked] == [[2]]
    assert killer.count() == 1


def test_what_a_run_does_before_its_first_step_is_counted_too(
        runs, killer, monkeypatch):
    def ends(*given):
        raise Ended

    given = None
    with monkeypatch.context() as patch:
        patch.setattr("palace.core.extract.Read", ends)
        for count in (1, 2, 3):
            each = killer.start()
            given = given or each.ask()
            each.itself._thread.join(30)
            assert killer.count() == count
    last = killer.start(otherwise=each_told)
    failure = last.ended(given)["failure"]
    assert (failure["kind"], failure["retryable"]) == ("service_fault", False)
    assert last.run()["state"] == "completed"


# How much is unread.

class Unread:
    """A run whose model says, as each of its calls comes, how many messages
    are unread by then: in seen, beside what the call was about. reads gives
    the answer of each call of extract."""

    def __init__(self, runs, reads=each_told, **more):
        self.reads, self.seen, self.given = reads, [], None
        self.run = runs(Model(otherwise=self.answer), **more).start()

    def answer(self, asked):
        given = self.run.ask()
        assert given["created"] is False
        self.seen.append((*asked.numbers, self.run.status(given)["unread"]))
        return self.reads(asked)

    def after(self, *said, **more):
        """How many are unread once a run has ended, after these were said."""
        self.run.say(*said)
        self.seen.clear()
        self.given = self.run.ask(**more)
        self.run.ended(self.given)
        return self.run.status(self.given)["unread"]


def test_what_is_unread_is_told_while_a_run_works_and_once_it_has_ended(
        runs):
    """Of the whole log, whichever run is asked for: what it was not asked to
    take in, and what was said since, are among it."""
    unread = Unread(runs)
    assert unread.after(LONG, "a", LONG, "b", "c", through=4) == 1
    assert unread.seen == [(1, 5), (2, 4), (3, 3), (4, 2)]
    first = unread.given
    unread.run.say("d", "e")
    assert unread.run.status(first)["unread"] == 3
    assert unread.after() == 0
    assert unread.run.status(first)["unread"] == 0


def test_what_a_failed_run_had_left_is_unread_until_it_is_read(runs):
    """What it stored is read, whether the run that finishes it has begun or
    not."""
    unread = Unread(runs, lambda asked: ModelUnavailable("Gone.") if
                    3 in asked.numbers else each_told(asked))
    assert unread.after(LONG, LONG, LONG, "a") == 2
    unread.run.say("b")
    assert unread.run.status(unread.given)["unread"] == 3
    unread.reads = each_told
    assert unread.after() == 0
    assert unread.seen == [(3, 3), (4, 5, 2)]


@pytest.mark.parametrize("error", [DeadlinePassed("Late."), BAD],
                         ids=["late", "refused"])
def test_what_is_set_aside_is_unread_until_a_later_run_reads_it(runs, error):
    """Each once, by whichever run it was set aside, one that failed among
    them, and though it is tried no more."""
    slow = {2, 4}
    unread = Unread(runs, lambda asked: error if slow & {*asked.numbers} else
                    each_told(asked))
    assert unread.after(*"abcd") == unread.after("e") == 2
    slow |= {6, 7, 8, 9}
    assert unread.after(*"fghi", "j" * 7520) == 7
    assert unread.run.status(unread.given)["state"] == "failed"
    slow.clear()
    unread.run.choices.change_settings({"model": "large"})
    assert unread.after("k") == 0


def test_a_message_in_parts_is_unread_until_all_of_them_are_read(runs):
    """And where some of them are set aside, until those are, as the one
    message that it is."""
    def reads(asked):
        return BAD if bad and ", part " in asked.part("messages")[0] \
            else each_told(asked)

    bad = [True]
    unread = Unread(runs, reads)
    assert unread.after("a", "x" * 20_000, "b") == 1
    assert unread.seen == [(1, 3), (2, 2), *[(2, 2)] * 6, (3, 2)]
    bad.clear()
    assert unread.after() == 0
    assert unread.seen == [(2, 1), (2, 1)]
    assert unread.after("y" * 20_000) == 0
    assert unread.seen == [(4, 1)] * 3


def test_what_an_after_left_out_is_not_counted_among_the_unread(runs):
    """Nor what a failed run had set aside of it, before a later request moved
    where the first begins."""
    unread = Unread(runs, lambda asked: BAD)
    assert unread.after(*"abcdefgh", after="message:1") == 7
    assert unread.run.status(unread.given)["state"] == "failed"
    unread.reads = each_told
    assert unread.after("i", through=8, after="message:3") == 1
    assert unread.seen == [(6, 7, 8, 6), (4, 3), (5, 2)]


def test_an_after_in_what_was_read_takes_no_more_from_the_unread(runs):
    """Than what stands after it."""
    unread = Unread(runs, segment=4)
    unread.reads = lambda asked: ModelUnavailable("Gone.") \
        if 5 in asked.numbers else each_told(asked)
    assert unread.after(*"abcde") == 1
    unread.reads = each_told
    assert unread.after(after="message:2") == 0
    assert unread.seen == [(5, 1)]


def test_a_log_that_is_being_read_by_nobody_is_unread_but_for_what_was(
        runs, database):
    with database.reading(60, lambda: False) as unit:
        assert unread(unit) == 0
    run = runs()
    run.say("a", "b")
    with database.reading(60, lambda: False) as unit:
        assert unread(unit) == 2


# How much is undecided.

class Undecided:
    """A run whose model says, as each of its calls comes, how many episodes
    are undecided by then: in seen, beside the function, each held to what the
    records say. decides gives the answer of each call of the deciding."""

    def __init__(self, runs, decides=nothing_joined, **more):
        self.decides, self.seen, self.given = decides, [], None
        self.run = runs(Model(otherwise=self.answer,
                              decides_otherwise=self.answer), **more).start()

    def answer(self, asked):
        self.given = self.run.ask()
        self.seen.append((asked.function, self.told()))
        return (each_told if asked.function == "extract" else self.decides)(
            asked)

    def told(self):
        told = self.run.status(self.given)["undecided"]
        assert told == len(self.run.loose())
        return told

    def after(self, *said):
        """How many are undecided once a run has ended, after these were
        said."""
        self.run.say(*said)
        self.seen.clear()
        self.given = self.run.ask()
        self.run.ended(self.given)
        return self.told()


def test_what_is_undecided_is_told_while_a_run_works_and_once_it_has_ended(
        runs, monkeypatch):
    """In every state: as it reads and as it decides, as a batch is held back
    and once it waits; of a run that failed and of one that completed; and
    whichever run is asked for."""
    monkeypatch.setattr(limits, "BATCH", 2)
    held = Undecided(runs)
    assert held.after(LONG, "a", "b") == 0
    first = held.given
    assert held.seen == [("extract", 0), ("extract", 1), ("decide", 3),
                         ("decide", 1)]
    # A batch that is refused is undecided, and one that is held back.
    held.decides = unless("message 4.", INVALID, nothing_joined)
    assert held.after("c", "d", "e") == 1
    assert held.seen == [("extract", 0), *[("decide", 3)] * 8, ("decide", 2)]
    assert held.run.status(first)["undecided"] == 1
    held.run.say("f")
    assert held.told() == 1
    # A run that fails leaves what it had not come to, beside what waits.
    held.decides = unless("message 7.", ModelUnavailable("Gone."),
                          nothing_joined)
    assert held.after("g") == 3
    assert held.run.status(held.given)["state"] == "failed"
    held.run.say("h")
    assert held.told() == 3
    held.decides = nothing_joined
    assert held.after() == 0
    assert held.seen == [("extract", 3), ("decide", 4), ("decide", 2),
                         ("decide", 1)]


def test_what_is_undecided_is_told_over_a_stop_and_an_end(runs, monkeypatch):
    monkeypatch.setattr(limits, "BATCH", 1)
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    held = Undecided(runs, unless("message 2.", Ended(), nothing_joined))
    held.run.say("a", "b", "c")
    held.given = held.run.ask()
    held.run.itself._thread.join(30)
    assert held.told() == 2
    after = Undecided(runs, unless("message 3.", RefusedByModel("No."),
                                   nothing_joined))
    after.given = held.given
    after.run.ended(after.given)
    assert after.told() == 1
    assert after.seen == [("decide", 2), *[("decide", 1)] * 4]


def test_an_episode_is_undecided_no_more_once_an_event_holds_it(
        runs, monkeypatch):
    """That a later batch made, which was given it beside; whether the run
    completed or failed."""
    monkeypatch.setattr(limits, "BATCH", 1)
    bad = [decision((None, 98, 99))] * 3
    run = runs(Model(decides=[*bad, decision((None, 1, 2))])).start()
    run.say("a", "b")
    assert run.run()["undecided"] == 0
    run = runs(Model(decides=[*bad, decision((None, 3, 4)), known,
                              ModelUnavailable("Gone.")])).start()
    run.say("c", "d", "e")
    state = run.run()
    assert (state["state"], state["undecided"]) == ("failed", 1)
    assert [each.event for each in run.episodes()] == [1, 1, 2, 2, None]


# Whether a run had an answer.
def answered_by(run):
    return run.database._connection.execute(
        "SELECT run, function FROM functions_answered ORDER BY 1, 2"
        ).fetchall()


def test_an_answer_is_one_of_the_function_that_asked(runs):
    """An answer to the deciding says nothing of how a message is taken. The
    batch that ended the service is done first, and the message is then the
    only one that is asked about: it is late, and no try of it is made."""
    run = runs(Model(decides=[KeyError("a fault")])).start()
    run.say("a")
    assert run.run()["failure"]["kind"] == "service_fault"
    assert answered_by(run) == [(1, "extract")]
    run.model.otherwise = INVALID
    run.say("b")
    assert run.run()["state"] == "completed"
    assert answered_by(run) == [(1, "extract"), (2, "decide")]
    assert run.database._connection.execute(
        "SELECT message, tries, late FROM set_aside").fetchall() == [(2, 0, 1)]


def test_an_answer_to_either_function_of_the_deciding_is_one_of_the_deciding(
        runs, monkeypatch):
    """As where the join of a failed run is written, and no batch is taken:
    the batch is why, and waits. The join is the only thing that was
    answered."""
    monkeypatch.setattr(limits, "BATCH", 2)
    run = runs(Model(decides=[decision((None, 1, 2)),
                              ModelUnavailable("Gone.")],
                     decides_otherwise=lambda asked: known(asked)
                     if asked.function == "decide_event" else INVALID)
               ).start()
    run.say("a", "b", "c")
    assert run.run()["step"] == "decide_event"
    state = run.run()
    assert (state["state"], state["undecided"]) == ("completed", 1)
    assert answered_by(run) == [(1, "decide"), (1, "extract"),
                                (2, "decide_event")]


def test_an_answer_is_one_though_nothing_of_it_was_kept_and_over_a_stop(runs):
    """It is said as it comes: a batch whose first answer was refused, and
    whose second try a stop cut off, is why it is not taken after that."""
    first = runs(Model(decides=[decision((None, 1, 9))])).start()
    first.model.decides_otherwise = first.model.waits
    first.say("a")
    given = first.ask()
    first.model.deciding(), first.model.deciding()
    first.stop()
    second = runs(Model(decides_otherwise=INVALID)).start()
    state = second.ended(given)
    assert (state["state"], state["undecided"]) == ("completed", 1)
    assert answered_by(second) == [(1, "decide"), (1, "extract")]


@pytest.mark.parametrize("stopped_in", ["extract", "decide"])
def test_an_answer_of_the_model_before_says_nothing_of_the_next(
        runs, monkeypatch, stopped_in):
    """Where a run goes on after a start with another, which takes no request:
    that is said of the provider, and not that the model could not read or
    decide, and nothing is said to have been refused."""
    monkeypatch.setattr(limits, "BATCH", 1)
    first = runs(Model(), segment=20).start()
    if stopped_in == "extract":
        first.model.answers.append(each_told)
        first.model.otherwise = first.model.waits
        begun = first.model.begun
    else:
        first.model.decides.append(decision())
        first.model.decides_otherwise = first.model.waits
        begun = first.model.deciding
    first.say(*["word " * 14] * 8)
    given = first.ask()
    begun(), begun()
    first.stop()
    first.choices.change_settings({"model": "large"})
    second = runs(Model(otherwise=INVALID, decides_otherwise=INVALID)).start()
    failure = second.ended(given)["failure"]
    assert failure["kind"] == "provider_unavailable"
    assert "is not valid" in failure["message"]
    assert second.database._connection.execute(
        "SELECT count(*) FROM set_aside WHERE tries > 0").fetchone() == (0,)
    assert second.database._connection.execute(
        "SELECT count(*) FROM refused_episodes").fetchone() == (0,)


# The settings during a run.

def test_a_run_keeps_the_model_that_it_started_with(runs):
    """A change holds for the next, and for one that goes on after a failure
    or a start."""
    gate = Gate()
    run = runs(Model(gate, each_told, ModelUnavailable("Gone."))).start()
    run.say(LONG, LONG, LONG)
    given = run.ask()
    gate.wait()
    run.choices.change_settings({"model": "large"})
    gate.opened.set()
    run.ended(given)
    assert [each.model for each in run.model.asked] == [None] * 3
    run.model.otherwise = run.model.waits
    given = run.ask()
    for _ in range(4):
        run.model.begun()
    run.choices.change_settings({"model": "small-2"})
    run.stop()
    assert run.model.asked[-1].model == "large"
    last = runs().start()
    last.ended(given)
    assert [each.model for each in last.model.asked] == ["small-2"]
    with last.database.reading(60, lambda: False) as unit:
        assert unit.last_run().model == "small-2"


def test_a_damaged_file_refuses_the_run_that_would_be_made_and_no_other(
        runs, settings_file, database):
    run = runs().start()
    run.say("One")
    settings_file.write_text("{\n nothing")
    assert "Line 2" in refused("settings_unreadable", run.ask)
    with database.reading(60, lambda: False) as unit:
        assert unit.last_run() is None
    settings_file.unlink()
    assert run.run()["state"] == "completed"
    settings_file.write_text("{")
    refused("nothing_to_consolidate", run.ask)


def test_a_run_goes_on_to_its_end_while_the_file_is_damaged(runs,
                                                            settings_file):
    gate = Gate()
    run = runs(Model(gate), PALACE_MODEL="large").start()
    run.say(LONG, LONG)
    given = run.ask()
    gate.wait()
    settings_file.write_text("{")
    assert run.ask() == {**given, "created": False}
    gate.opened.set()
    assert run.ended(given)["state"] == "completed"
    assert [each.model for each in run.model.asked] == ["large"] * 2


def test_a_run_that_a_start_resumes_reads_the_file_and_fails_by_it(
        runs, settings_file):
    first = runs().start()
    first.model.otherwise = first.model.waits
    first.say("One")
    given = first.ask()
    first.model.begun()
    first.stop()
    settings_file.write_text("{\n\n?")
    second = runs().start()
    failure = second.ended(given)["failure"]
    assert (failure["kind"], failure["retryable"]) == ("settings_unreadable",
                                                       True)
    assert "Line 3" in failure["message"]
    settings_file.unlink()
    assert second.run()["state"] == "completed"


def test_the_hour_a_run_began_with_is_the_one_it_keeps(runs, settings_file,
                                                       database):
    """For its prompts and for its episodes, whatever the file says since,
    and with what gave it then. No change of it is taken while a run
    works."""
    settings_file.write_text('{"day_start_hour": 6}')
    gate = Gate()
    run = runs(Model(gate)).start()
    run.say(LONG, LONG, time="2026-12-07T05:30:00+08:00")
    given = run.ask()
    gate.wait()
    refused("setting_fixed", run.choices.change_settings,
            {"day_start_hour": 5})
    settings_file.write_text("{}")
    gate.opened.set()
    run.ended(given)
    assert all("A day starts at 06:00, so" in each.prompt
               for each in run.model.asked)
    assert [each.day.isoformat() for each in run.episodes()] == [
        "2026-12-06"] * 2
    with database.reading(60, lambda: False) as unit:
        assert unit.day_start() == DayStart(6, "file")
    refused("setting_fixed", run.choices.change_settings,
            {"day_start_hour": 5})
    # From then on the memory's own holds, whatever is edited by hand.
    settings_file.write_text('{"day_start_hour": 9}')
    run.say("Three")
    run.run()
    assert "A day starts at 06:00, so" in run.model.asked[-1].prompt


# The log.

def test_the_log_has_the_facts_of_a_run_and_no_word_of_what_was_said(runs):
    run = runs(Model(BAD, each_told, ModelUnavailable("Gone.")),
               PALACE_MODEL="small-1").start()
    run.model.usage = Usage(604_800, 0.5, datetime(2026, 12, 9, tzinfo=UTC))
    run.say(SECRET, LONG)
    state = run.run()
    task = {"task_id": state["task_id"], "requested_by": "user",
            "messages": 2}
    called = [facts for kind, facts in run.log.lines
              if kind == "model_called"]
    assert all(facts.pop("seconds") >= 0 for facts in called)
    assert called == [{
        "function": "extract", "model": "small", "attempt": attempt,
        "tokens": {"read": 30, "written": 4}, "usage": {
            "window_seconds": 604_800, "used": 0.5,
            "resets_at": "2026-12-09T00:00:00.000+00:00"}}
        for attempt in (1, 2)]
    assert [line for line in run.log.lines if line[0] != "model_called"] == [
        ("consolidation_started", task), ("consolidation_ended", {
            **task, "state": "failed", "failure": "model_unavailable"})]
    assert SECRET not in json.dumps(run.log.lines)


def test_a_count_that_cannot_be_cleared_is_no_failure_of_the_ended_run(
        killer, database):
    """On a disk with no room as another release starts: the run that failed
    stays as it is, and the run that finishes it once there is room begins
    with nothing counted."""
    given = spent(killer)
    killer.release = "0.6.0"
    whole = database._connection
    database._connection = Full(whole)
    each = killer.start(otherwise=ModelUnavailable("Gone."))
    assert each.itself._begun.wait(30)
    database._connection = whole
    assert each.status(given)["failure"]["retryable"] is False
    assert each.told == []
    failure = each.run()["failure"]
    assert (failure["kind"], failure["retryable"]) == ("model_unavailable",
                                                       True)
    assert killer.count() == 0


def test_a_start_that_cannot_read_what_it_finds_asks_again(runs, database,
                                                           monkeypatch):
    """So that a run which was cut off is not left with nobody at it."""
    first = runs().start()
    first.model.otherwise = first.model.waits
    first.say("One")
    given = first.ask()
    first.model.begun()
    first.stop()
    second, reading = runs(), database.reading
    fails = [StorageUnavailable("failed", "it could not be read")] * 2

    def failing(*given):
        if threading.current_thread() is second.itself._thread and fails:
            raise fails.pop()
        return reading(*given)

    monkeypatch.setattr(database, "reading", failing)
    second.start()
    assert second.ended(given)["state"] == "completed"
    assert second.waits.asked == [1.0, 1.0]
