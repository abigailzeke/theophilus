"""A run of the consolidation: what asks for one and what follows it, how it
ends, how it goes on after a stop or a failure, and what is counted of a step
that ends the service. A provider of the test's own answers, and the time that
a run waits passes as the test says."""

import json
import threading
from datetime import UTC, datetime, timedelta

import pytest

from palace.core import consolidation, limits, running
from palace.core.failures import Failure
from palace.core.running import FAILURES
from palace.outbound.sqlite import driver
from palace.ports.db import DayStart, StorageUnavailable
from palace.ports.provider import (
    CallFailed,
    ModelUnavailable,
    ProviderLimited,
    ProviderUnavailable,
    RefusedByModel,
    Usage,
)
from runs import AT, NOTHING, Gate, Model, each_told, new, told_in
from support import AGENT_KEY, HOST_KEY, Client, Uncommitted, at_once, said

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
             "step": "extract", "done": 0, "total": 2,
             "started": "2026-12-07T20:30:00.000+08:00", "ended": None,
             "model": None, "usage": None, "failure": None, "left_stale": 0,
             "set_aside": 0, "poll_interval_ms": 5000}
    assert run.status(given) == state
    gate.opened.set()
    assert run.ended(given) == {
        **state, "state": "completed", "step": None, "done": 2,
        "ended": "2026-12-07T20:30:00.000+08:00", "model": "small",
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
    assert (state["messages"], state["done"], state["total"]) == (3, 1, 1)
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
        "completed", 2, 2)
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
        if episodes:
            break
        assert ended and place < 80
        # Three ends at one step fail the run. The kill is the test's.
        whole.execute("UPDATE runs SET count = 0")
    assert place > 10
    if ended:
        assert runs().start().ended(given)["state"] == "completed"
    assert run.read() == [1, 2] and run.episodes()[0].number == 1
