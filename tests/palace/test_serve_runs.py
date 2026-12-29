"""A run of the consolidation in the service as a user starts it: python -m
palace, in a process of its own, with a program in the place of Claude Code.
What it stored is there however the process ends, and goes on by itself."""

import json
import os
import signal
import sys
import time

import pytest

from palace.names import release
from runs import AT
from stand_in import StandIn, gone
from support import said
from test_serve import Service

LONG = "word " * 1200                     # A segment by itself: 1,500 tokens.


class Consolidating(Service):
    """The service, with the program that it calls."""

    def __init__(self, folder):
        super().__init__(folder / "palace")
        self.program = StandIn(folder / "stand-in")
        self.environ["PALACE_CLAUDE_PROGRAM"] = str(self.program.path)

    def say(self, *texts):
        for place, text in enumerate(texts, 1):
            assert self.host.call("record_message", **said(
                f"{place} {text[:20]}", text)).held["created"]

    def ask(self, through):
        return self.host.call(
            "request_consolidation", through=f"message:{through}", time=AT,
            requested_by="user").held

    def status(self, given):
        return self.host.call("consolidation_status",
                              task_id=given["task_id"]).held

    def ended(self, given):
        until = time.monotonic() + 60
        while (held := self.status(given))["state"] == "working":
            assert time.monotonic() < until, held
            # Well within the 50 requests a second that a key may make.
            time.sleep(0.05)
        return held

    def ended_at_times(self, given, how, calls):
        """The state of a run once it has ended, though the service is ended
        again and again until then, each time once it has made so many calls
        more; and how far the run was each time."""
        ends = []
        while True:
            until = self.program.starts() + calls
            while self.program.starts() < until:
                state = self.status(given)
                if state["state"] != "working":
                    return state, ends
                time.sleep(0.03)        # As in ended.
            ends.append(state["done"])
            if how == "killed":
                self.kill()
            else:
                assert self.end()[0] == 0
            self.start()

    def read(self):
        """The messages of every episode, one for each."""
        rows = self.agent.call("list_episodes").held["rows"]
        return sorted(each["id"] for row in rows for each in self.agent.call(
            "read_episode", id=row["id"]).held["messages"]["rows"])

    def extracts(self):
        self.program.does(extracts=True)

    def never_ends(self):
        self.program.does({"type": "system", "subtype": "init",
                           "model": "small"}, then="waits")

    def calls(self):
        """The processes of the calls that were made."""
        return [each["process"] for each in
                self.program.seen(self.program.starts())]

    def kill(self):
        """End it outright, and what it left running: the program has a
        group of its own."""
        assert self.end(signal.SIGKILL)[0] == -signal.SIGKILL
        for process in self.calls():
            try:
                os.kill(process, signal.SIGKILL)
            except ProcessLookupError:
                pass


@pytest.fixture
def service(tmp_path):
    service = Consolidating(tmp_path)
    yield service
    service.end(signal.SIGKILL)


def test_the_log_becomes_episodes_that_are_listed_read_and_found(service):
    service.extracts()
    service.start()
    service.say("The boat", "The pier", LONG)
    given = service.ask(3)
    state = service.ended(given)
    assert (state["state"], state["messages"], state["done"],
            state["total"], state["model"]) == ("completed", 3, 3, 3, "small")
    assert service.read() == ["message:1", "message:2", "message:3"]
    [row] = service.agent.call("search_text", words="2",
                               kinds=["episode"]).held["rows"]
    assert row["text"] == "Message 2 told of the harbour."
    assert service.end() == (0, "")
    assert list((service.folder / "calls").iterdir()) == []
    assert service.log() == ["started", "consolidation_started",
                             *["model_called"] * 3,
                             "consolidation_ended", "stopped"]
    assert "harbour" not in (service.folder / "log.jsonl").read_text()


@pytest.mark.parametrize("size, calls", [(None, 2), ("1000", 1),
                                         ("500", 2)])
def test_a_segment_is_as_large_as_the_settings_say(service, size, calls):
    """1,500 tokens where they say nothing, and as few as 500."""
    if size:
        service.environ["PALACE_SEGMENT_TOKENS"] = size
    service.extracts()
    service.start()
    text = "word " * (400 if size else 601)     # 500 tokens, or 752
    service.say(text, text)
    # And one call more, for the batch of the episodes.
    assert service.ended(service.ask(2))["done"] == calls + 1


@pytest.mark.parametrize("how", ["killed", "stopped"])
def test_a_run_goes_on_after_the_service_ended_in_a_call(service, how):
    """In the first and in the second, under its own task ID, and every
    message is read once. A stop leaves no program running, keeps to the
    seconds that it had, and is no failure."""
    service.extracts()
    service.start()
    service.say(LONG, "The boat " * 600, "The pier")
    service.never_ends()
    given = service.ask(3)
    for done in (0, 1):
        service.program.seen(2 * done + 1)
        assert service.status(given)["done"] == done
        if how == "killed":
            service.kill()
        else:
            began = time.monotonic()
            assert service.end() == (0, "")
            assert time.monotonic() - began < 10
            assert gone(service.calls()[-1])
        if not done:
            # The first is stored, and the second does not come to an end.
            service.extracts()
            service.start(wait=False)
            until = time.monotonic() + 30
            while service.program.starts() < 2:
                assert time.monotonic() < until
                time.sleep(0.001)
            service.never_ends()
            while service.program.starts() < 3 and \
                    service.status(given)["state"] == "working":
                assert time.monotonic() < until
                time.sleep(0.005)
    service.extracts()
    service.start()
    assert service.ended(given)["state"] == "completed"
    assert service.read() == ["message:1", "message:2", "message:3"]
    assert service.log().count("consolidation_started") == 1


def _happened(service):
    """What the agent is given of what happened: each row by its ID, and for
    an event by the messages of its episodes."""
    held = {}
    for row in service.agent.call("list_what_happened").held["rows"]:
        held[row["id"]] = [message["id"] for each in service.agent.call(
            "read_event", id=row["id"]).held["episodes"]["rows"]
            for message in service.agent.call(
                "read_episode", id=each["id"]).held["messages"]["rows"]] \
            if "told" in row else row["text"]
    return held


@pytest.mark.parametrize("how", ["killed", "stopped"])
@pytest.mark.parametrize("call", ["decide", "decide_event"])
def test_what_is_told_twice_is_once_there_however_the_service_ended(
        service, how, call):
    """In a call of either function of the deciding, which is made again, and
    no other. It is one event, on the first day and with what the second
    adds."""
    service.program.does(extracts=True, joins=True)
    service.start()
    service.say("The boat", "The pier")
    assert service.ended(service.ask(2))["done"] == 3
    assert _happened(service) == {"event:1": ["message:1", "message:2"]}
    service.host.call("record_message", **said(
        "again", "The harbour", time="2026-12-08T09:00:00+08:00"))
    service.program.does(extracts=True, joins=True, waits=call)
    given = service.ask(3)
    until = time.monotonic() + 30
    while not service.program.waits():
        assert time.monotonic() < until
        time.sleep(0.005)
    assert service.status(given)["step"] == call
    if how == "killed":
        service.kill()
    else:
        assert service.end() == (0, "")
    service.program.does(extracts=True, joins=True)
    starts = service.program.starts()
    service.start()
    state = service.ended(given)
    assert (state["state"], state["done"], state["total"]) == (
        "completed", 3, 3)
    assert service.program.starts() - starts == (
        2 if call == "decide" else 1)
    assert _happened(service) == {"event:1": [
        "message:1", "message:2", "message:3"]}
    event = service.agent.call("read_event", id="event:1").held["event"]
    assert (event["version"], event["days"], event["text"]) == (
        2, ["2026-12-07", "2026-12-08"], "All that is known of the harbour.")


@pytest.mark.parametrize("how", ["killed", "stopped"])
@pytest.mark.parametrize("where", ["of a person", "of two", "made again"])
def test_a_profile_is_brought_up_to_date_once_however_the_service_ended(
        service, how, where):
    """In the call that updates that of the user, or that of the two parties;
    or in that by which the user's is made again, once what it says is of the
    two. The call is made again, and no other, and the agent is given what the
    profile then says."""
    again = where == "made again"
    plan = {"extracts": True, "joins": again,
            "lasts": "both" if where == "of two" else True}
    service.program.does(**plan)
    service.start()
    service.say("The boat", "The pier")
    assert service.host.call("record_message", **said(
        "agent", "Aye", sender="agent", name="Leo")).held["created"]
    if again:
        assert service.ended(service.ask(3))["state"] == "completed"
        assert service.agent.call("read_profile", names=["Ines"]).held[
            "profile"]["facts"] == "All that is known of the harbour."
        service.host.call("record_message", **said(
            "again", "The harbour", time="2026-12-08T09:00:00+08:00"))
        plan["lasts"] = "both"
    waits = f"update_{'relationship' if where == 'of two' else 'entity'}" \
            f"_profile"
    service.program.does(**plan, waits=waits)
    given = service.ask(3 + again)
    until = time.monotonic() + 30
    while not service.program.waits():
        assert time.monotonic() < until
        time.sleep(0.005)
    state = service.status(given)
    assert (state["step"], state["left_stale"]) == (waits, 0)
    if how == "killed":
        service.kill()
    else:
        assert service.end() == (0, "")
    service.program.does(**plan)
    starts = service.program.starts()
    service.start()
    state = service.ended(given)
    assert (state["state"], state["left_stale"],
            service.program.starts() - starts) == ("completed", 0, 1)
    row = service.agent.call("read_profile", names=[
        "Ines", "Leo"][:1 + (where != "of a person")]).held["profile"]
    assert (row["version"], row["stale"]) == (2, False)
    assert row["facts"] == ("All that is known of the harbour." if again else
                            "\n\n".join(f"Message {number} told of the "
                                        f"harbour." for number in (1, 2, 3)))
    if again:
        row = service.agent.call("read_profile", names=["Ines"]).held[
            "profile"]
        assert (row["version"], row["stale"]) == (3, False)


def _of_a_release(service, folder, version):
    """Have the service be of this release, as an installed one is."""
    held = folder / version / "theophilus-0.dist-info"
    held.mkdir(parents=True)
    (held / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: theophilus\nVersion: {version}\n")
    path = service.environ["PYTHONPATH"].split(os.pathsep)[-1]
    service.environ["PYTHONPATH"] = os.pathsep.join(
        [str(folder / version), path])


def test_a_step_that_ends_the_service_is_not_called_without_end(service,
                                                                tmp_path):
    """After three ends no start begins it, and the first start of another
    release says that the run may be tried again."""
    _of_a_release(service, tmp_path, "9.1.0")
    service.never_ends()
    service.start()
    service.say("The boat")
    given = service.ask(1)
    for count in (1, 2, 3):
        service.program.seen(count)
        service.kill()
        service.start()
    failure = service.ended(given)["failure"]
    assert (failure["kind"], failure["retryable"]) == ("service_fault", False)
    assert "not tried again by itself" in failure["message"]
    assert service.program.starts() == 3
    # A restore is free again, since no run works.
    assert "no instructions yet" in service.run("restore", "instructions",
                                                "1").stderr
    service.end()
    _of_a_release(service, tmp_path, "9.2.0")
    assert service.start().lines()[-1]["facts"]["release"] == "9.2.0"
    until = time.monotonic() + 30
    while not (failure := service.status(given)["failure"])["retryable"]:
        assert time.monotonic() < until
    assert "not tried again" not in failure["message"]
    assert service.program.starts() == 3 and release() != "9.2.0"


def test_restore_is_refused_while_a_run_is_cut_off(service):
    service.never_ends()
    service.start()
    service.say("The boat")
    service.agent.call("keep_moment", what="a", note="b")
    service.ask(1)
    service.program.seen(1)
    for _ in range(2):
        ended = service.run("restore", "moment:1", "1")
        assert ended.returncode == 1 and "Nothing was restored" in \
            ended.stderr
        service.end()


def test_an_account_that_is_signed_out_fails_the_run_at_once(service):
    service.program.does(
        {"type": "system", "subtype": "init", "model": "small"},
        {"type": "assistant", "error": "authentication_failed",
         "message": {}},
        {"type": "result", "subtype": "success", "is_error": True,
         "result": "Zelda"}, code=1)
    service.start()
    service.say("The boat")
    failure = service.ended(service.ask(1))["failure"]
    assert (failure["kind"], failure["until"], failure["retryable"]) == (
        "provider_limited", None, True)
    assert "is signed out" in failure["message"]
    assert service.program.starts() == 1


def test_a_fault_of_the_codes_own_is_told_on_standard_error(service):
    """By its class and its place, with no word of what it held."""
    service.start()
    service.say("The boat")
    service.end()
    script = """if True:
        import sys
        from palace import composition
        from palace.core import extract

        def fault(*given):
            raise KeyError("Zelda")

        extract.known = fault
        sys.exit(composition.main(["serve"]))"""
    service._command = lambda *arguments: [sys.executable, "-c", script]
    service.start()
    failure = service.ended(service.ask(1))["failure"]
    assert failure["kind"] == "service_fault"
    code, errors = service.end()
    assert code == 0 and "Zelda" not in errors
    assert errors.startswith("Mind Palace met a fault: KeyError, ")
    assert "extract.py:" in errors and errors.count("\n") == 1


def _late_once_it_hangs(service):
    """Have the deadline of each call of a service come once the program that
    it started has said that it is there, and hangs, however long that
    takes."""
    script = f"""if True:
        import sys
        import time
        from functools import partial
        from pathlib import Path
        from palace import composition
        from palace.core import limits

        seen, calls = Path({str(service.program.folder / "seen")!r}), []

        def wait(event, seconds):
            if seconds != limits.CALL:
                return event.wait(seconds)
            calls.append(event)
            until = time.monotonic() + 60
            while len(list(seen.glob("*.json"))) < len(calls):
                if event.wait(0.01) or time.monotonic() > until:
                    sys.exit("The program did not start.")
            return event.is_set()

        composition.ClaudeCode = partial(composition.ClaudeCode, wait=wait)
        sys.exit(composition.main(["serve"]))"""
    service._command = lambda *arguments: [sys.executable, "-c", script]


def test_a_program_that_hangs_is_told_of_and_what_it_left_is_read_later(
        service):
    """After three messages in a row by themselves, with nothing left
    running."""
    _late_once_it_hangs(service)
    service.never_ends()
    service.start()
    service.say("The boat", "The pier", "The harbour")
    failure = service.ended(service.ask(3))["failure"]
    assert (failure["kind"], failure["retryable"]) == (
        "provider_unavailable", True)
    assert "did not answer in time" in failure["message"]
    assert service.program.starts() == 5
    assert all(gone(process) for process in service.calls())
    assert service.end() == (0, "")
    del service._command
    service.extracts()
    service.start()
    assert service.ended(service.ask(3))["state"] == "completed"
    assert service.read() == ["message:1", "message:2", "message:3"]


def _late_once_it_waits(service, times):
    """Have the deadline of a call come once the program has said that it
    waits, for so many calls of the service that is started, and then no
    more."""
    script = f"""if True:
        import sys
        from functools import partial
        from pathlib import Path
        from palace import composition
        from palace.core import limits

        seen, late = Path({str(service.program.folder / "seen")!r}), []
        before = len(list(seen.glob("*.waits")))

        def wait(event, seconds):
            if seconds != limits.CALL:
                return event.wait(seconds)
            while not event.wait(0.01):
                if len(late) < {times} and len(list(seen.glob(
                        "*.waits"))) > before + len(late):
                    late.append(event)
                    return False
            return True

        composition.ClaudeCode = partial(composition.ClaudeCode, wait=wait)
        sys.exit(composition.main(["serve"]))"""
    service._command = lambda *arguments: [sys.executable, "-c", script]


def test_what_a_run_left_of_what_is_late_is_read_by_the_next(service):
    """Six messages at which the program hangs, by two runs that failed at
    them. The next run is killed as it asks about the third, and goes on: it
    leaves the last three, of which it has made no try, and completes. The
    host is told all the while how many are unread."""
    service.program.does(extracts=True, hangs=[*range(1, 7)])
    _late_once_it_waits(service, 99)
    service.start()
    for texts in (("a", "b", "c"), ("d", "e", "f")):
        service.say(*texts)
        state = service.ended(service.ask(3 if "a" in texts else 6))
        assert state["failure"]["kind"] == "provider_unavailable"
    assert state["unread"] == 6
    service.end()
    _late_once_it_waits(service, 2)
    service.start()
    service.say("g")
    waited, given = service.program.waits(), service.ask(7)
    until = time.monotonic() + 30
    while service.program.waits() < waited + 3:
        assert time.monotonic() < until
        time.sleep(0.005)
    state = service.status(given)
    assert (state["done"], state["unread"]) == (3, 6)
    service.kill()
    _late_once_it_waits(service, 99)
    service.start()
    state = service.ended(given)
    assert (state["state"], state["set_aside"], state["unread"]) == (
        "completed", 3, 6)
    assert service.program.waits() == waited + 4
    assert service.read() == ["message:7"]
    service.program.does(extracts=True)
    state = service.ended(service.ask(7))
    assert (state["state"], state["unread"]) == ("completed", 0)
    assert service.read() == [f"message:{number}" for number in range(1, 8)]


def _waits_for_nothing(service):
    """Have the service make a call that failed again at once."""
    service._command = lambda *arguments: [sys.executable, "-c", """if True:
        import sys
        from palace import composition
        from palace.core import limits

        limits.CALL_AGAIN = (0.0, 0.0, 0.0)
        sys.exit(composition.main(["serve"]))"""]


def test_a_join_that_ends_the_service_is_counted_behind_one_that_is_not_valid(
        service):
    """Of two of one batch, which both wait: nothing is answered in the run,
    so that nothing is stored of the first, and the service is killed as it
    asks about the second. No start begins that a fourth time, and the host is
    told so."""
    _waits_for_nothing(service)
    service.program.does(extracts=True, pairs=True, refuses=["decide_event"])
    service.start()
    service.say("One", "Two", "Three", "Four")
    state = service.ended(service.ask(4))
    assert (state["state"], state["undecided"]) == ("completed", 4)
    given = None
    # Both together, four times by the first start alone, and the first.
    for number, calls in enumerate((5, 2, 2), 1):
        service.program.does(extracts=True, bars=["Message 1 told"],
                             answers=service.program.starts() + calls)
        if given:
            service.start()
        given = given or service.ask(4)
        until = time.monotonic() + 30
        while service.program.waits() < number:
            assert time.monotonic() < until
            time.sleep(0.005)
        assert service.status(given)["step"] == "decide_event"
        service.kill()
    service.extracts()
    starts = service.program.starts()
    service.start()
    failure = service.ended(given)["failure"]
    assert failure and (failure["kind"], failure["retryable"]) == (
        "service_fault", False)
    assert service.program.starts() == starts
    # By hand it is asked about once more, and written.
    assert service.ended(service.ask(4))["undecided"] == 0
    assert len(_happened(service)) == 2


@pytest.mark.parametrize("how", ["killed", "stopped"])
def test_what_no_prompt_may_hold_is_all_that_waits_however_the_service_ends(
        service, how):
    """A message, and an episode, which the provider takes in no prompt. The
    service is ended again and again in the run, and in the run that asks
    again, each time once it has made as many calls as it takes to come from a
    segment, or a batch, to the piece of it that is why: all else is read once
    and decided about once, and the host is told what waits, until a model
    takes that too, for which a request makes a run though nothing is new. The
    episode is a piece by itself once its batch was cut twice, wherever the
    service ended."""
    ends = []

    def ended_at_times(given):
        state, ended = service.ended_at_times(given, how, calls=9)
        ends.extend(ended)
        return state

    _waits_for_nothing(service)
    service.program.does(extracts=True, bars=["quagga", "Message 4 told"])
    service.start()
    service.say("One", "The quagga", "Three", "Four", "Five", "Six")
    state = ended_at_times(service.ask(6))
    rest = [f"message:{number}" for number in (1, 3, 4, 5, 6)]
    assert (state["state"], state["unread"], state["undecided"]) == (
        "completed", 1, 1)
    assert service.read() == rest
    assert service.host.call("record_message", **said("7", "Seven")).held[
        "created"]
    assert len(ends) > 1 and ends == sorted(ends)
    state = ended_at_times(service.ask(7))
    assert (state["state"], state["unread"], state["undecided"]) == (
        "completed", 1, 1)
    assert service.read() == [*rest, "message:7"]
    assert "nothing left to try again" in service.host.call(
        "request_consolidation", through="message:7", time=AT,
        requested_by="user").failure
    service.program.does(extracts=True)
    service.host.call("change_settings", changes={"model": "sonnet"})
    state = service.ended(service.ask(7))
    assert (state["state"], state["unread"], state["undecided"]) == (
        "completed", 0, 0)
    assert service.read() == [f"message:{number}" for number in range(1, 8)]


@pytest.mark.parametrize("how", ["killed", "stopped"])
def test_what_only_the_model_before_took_holds_up_nothing_that_is_new(service,
                                                                      how):
    """A message and an episode that stand beside what is said since. The
    service is ended in the search for that episode, which begins anew; and the
    run ends with all read and all decided about, each once, and with nothing
    due."""
    _waits_for_nothing(service)
    service.extracts()
    service.start()
    service.say("One", "The quagga", "Three", "Four")
    assert service.ended(service.ask(4))["state"] == "completed"
    service.host.call("change_settings", changes={"model": "sonnet"})
    bars = ["quagga", "Message 3 told"]
    for number in (5, 6):
        assert service.host.call("record_message", **said(
            f"{number}", f"Again {number}")).held["created"]
    # The messages four times and by themselves; and the batch with all that
    # stands beside it, with nothing and with the first half of that.
    count = service.program.starts()
    service.program.does(extracts=True, bars=bars, answers=count + 8)
    given = service.ask(6)
    until = time.monotonic() + 30
    while not service.program.waits():
        assert time.monotonic() < until
        time.sleep(0.01)
    state = service.status(given)
    assert (state["step"], state["done"], service.program.starts()) == (
        "decide", 1, count + 9)
    if how == "killed":
        service.kill()
    else:
        assert service.end()[0] == 0
    service.program.does(extracts=True, bars=bars)
    service.start()
    state = service.ended(given)
    assert (state["state"], state["unread"], state["undecided"]) == (
        "completed", 0, 0)
    # With each half of the one it was in, down to that, and without it.
    assert service.program.starts() == count + 14
    assert service.read() == [f"message:{number}" for number in range(1, 7)]
    assert "nothing left to try again" in service.host.call(
        "request_consolidation", through="message:6", time=AT,
        requested_by="user").failure


def test_a_day_of_which_no_batch_is_taken_is_decided_once_one_is(service):
    """The host is told that the run failed and may be tried again, though the
    service is killed in the middle of it, and nothing of the day is left
    loose."""
    _waits_for_nothing(service)
    service.program.does(extracts=True, refuses=["decide", "decide_event"])
    service.start()
    service.say("The boat", "The pier")

    def told(given):
        state = service.ended(given)
        failure = state["failure"]
        assert (state["state"], state["step"], state["unread"]) == (
            "failed", "decide", 0)
        assert (failure["kind"], failure["retryable"]) == (
            "provider_unavailable", True)
        assert "for a request that is not valid" in failure["message"]

    told(service.ask(2))
    # The messages, and the batch four times and in halves.
    assert service.program.starts() == 7
    given = service.ask(2)
    until = time.monotonic() + 30
    while service.program.starts() < 9:
        assert time.monotonic() < until
        time.sleep(0.002)
    service.kill()
    service.start()
    told(given)
    service.program.does(extracts=True, joins=True)
    assert service.ended(service.ask(2))["state"] == "completed"
    assert _happened(service) == {"event:1": ["message:1", "message:2"]}


@pytest.mark.parametrize("error, calls", [("max_output_tokens", 3),
                                          ("invalid_request", 9)])
def test_a_program_that_fails_each_time_is_not_asked_without_end(
        service, error, calls):
    """It is asked for halves, down to each message, which is set aside: of an
    answer that is cut off at once, and where the request is not valid after
    it was made again three times, and each once more with the names alone. The
    waits are not waited for here."""
    script = """if True:
        import sys
        from palace import composition
        from palace.core import limits

        limits.CALL_AGAIN = (0.0, 0.0, 0.0)
        sys.exit(composition.main(["serve"]))"""
    service._command = lambda *arguments: [sys.executable, "-c", script]
    service.program.does(
        {"type": "system", "subtype": "init", "model": "small"},
        {"type": "assistant", "error": error, "message": {}},
        {"type": "result", "subtype": "success", "is_error": True}, code=1)
    service.start()
    service.say("The boat", "The pier")
    state = service.ended(service.ask(2))
    assert (state["state"], state["set_aside"]) == ("completed", 2)
    assert service.program.starts() == calls


def test_the_prompt_goes_in_by_standard_input_and_no_argument(service):
    service.extracts()
    service.start()
    service.say("The boat")
    service.ended(service.ask(1))
    seen, _ = service.program.seen(2)
    assert "[1] Monday 2026-12-07 18:15, user, Ines: The boat" in \
        seen["input"]
    assert not any("The boat" in each for each in seen["arguments"])
    schema = next(each for each in seen["arguments"]
                  if each.startswith("--json-schema="))
    assert list(json.loads(schema.split("=", 1)[1])["properties"]) == [
        "new_entities", "episodes"]
