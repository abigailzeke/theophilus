"""The subagents, on the whole path: the composition root on a temporary
directory, a real memory, and the Chat turn's provider replaying the runs
of test_claude_code_subagents.py. While one works, GET /api/subagents says
so and an open App has been told by a "subagents" notice; once the reply
has ended, each has; a permission request of a subagent's, which names no
subagent, is put to the user and answered as any other; and what one does
is in its message's log, by its ID, and no word of it. The dashboard's panel
says the same of them, while they work, once they have ended or were stopped
with the reply, and until a later reply starts others. The list is held in
the process alone, so a restart starts with none."""

import json
import threading

from first_words_support import WordsRefused
from log_support import eventually, fake_log  # noqa: F401
from test_claude_code import FakeRunner, Replay, recorded, value
from test_claude_code_ended import WHOLE
from test_composition import placed, request, started  # noqa: F401
from test_composition_ended import cut, held, world  # noqa: F401
from test_composition_permissions import call
from test_log_whole_path import entries
from theophilus.run_limits import Limits

QUESTION = "Start two subagents."


class Paused(Replay):
    """A run that waits, after its line number after, until it is let on or
    stopped; asked, if given, is called there first, with the run's
    arguments."""

    def __init__(self, recording, args, after, asked=None):
        super().__init__(recording)
        self.args = args
        self.after = after
        self.asked = asked
        self.there, self.on = threading.Event(), threading.Event()

    def output(self):
        for number, line in enumerate(super().output()):
            yield line
            if number == self.after:
                if self.asked is not None:
                    self.asked(self.args)
                self.there.set()
                assert self.on.wait(20)

    def stop(self, gently=False):
        super().stop(gently)
        self.on.set()


class PausedRunner:
    def __init__(self, recording, after, asked=None):
        self.given = (recording, after, asked)
        self.run = None
        self.begun = threading.Event()

    def start(self, args, input, cwd):
        recording, after, asked = self.given
        self.run = Paused(recording, list(args), after, asked)
        self.begun.set()
        return self.run


def where(recording, subtype, count):
    """The number of the count-th line whose event is of subtype."""
    found = [number for number, line in enumerate(recording["stdout"])
             if json.loads(line).get("subtype") == subtype]
    return found[count - 1]


def confirmed(theophilus):
    assert request(theophilus, "PUT", "/api/names",
                   {"agent": "Lark", "user": "Ana Lima"})[0] == 200


def subagents(theophilus):
    status, data = request(theophilus, "GET", "/api/subagents")
    assert status == 200
    return data


def panel(theophilus):
    """The blocks of the dashboard's panel of them, the times left out."""
    status, data = request(theophilus, "GET", "/api/dashboard")
    assert status == 200
    [found] = [each for each in data["panels"] if each["id"] == "subagents"]
    assert (found["shown"], found["failure"], found["count"],
            found["as_of"]) == (True, None, None, None)
    for thing in (thing for block in found["blocks"]
                  for thing in (block, *block.get("items", ()))):
        thing.pop("time", None)
    return found["blocks"]


def heard(listener):
    kinds = []
    while isinstance(told := listener.next(0.05), tuple):
        kinds.append(told[1])
    return kinds


def test_the_app_can_say_that_they_work_and_that_they_have_ended(tmp_path,
                                                                 started):
    recording = recorded("message-subagents")
    runner = PausedRunner(recording, where(recording, "task_started", 3))
    theophilus = started(placed(tmp_path), runner=WordsRefused(runner))
    confirmed(theophilus)
    assert subagents(theophilus) == {"session": None, "subagents": []}
    listener = theophilus.notices.listen()
    answer = []
    sending = threading.Thread(target=lambda: answer.append(request(
        theophilus, "POST", "/api/messages", {"id": "m-1",
                                              "text": QUESTION})))
    sending.start()
    assert runner.begun.wait(20) and runner.run.there.wait(20)
    now = subagents(theophilus)
    assert now["session"] == request(theophilus, "GET",
                                     "/api/messages")[1]["session"]
    assert [(each["title"], each["state"], each["ended_at"], each["parent"])
            for each in now["subagents"]] == [
        ("Run sleep 4, answer one", "working", None, None),
        ("Spawn subagent that runs sleep 5, answer two", "working", None,
         None),
        ("Run sleep and reply", "working", None,
         now["subagents"][1]["id"])]
    # One for each of the changes so far: three started, two on a step.
    assert heard(listener).count("subagents") == 5
    runner.run.on.set()
    sending.join(20)
    assert answer[0][0] == 200 and answer[0][1][-1][0] == "reply"
    after = subagents(theophilus)["subagents"]
    assert [each["state"] for each in after] == ["done"] * 3
    assert [each["id"] for each in after] == [
        each["id"] for each in now["subagents"]]
    kinds = heard(listener)
    assert kinds.count("subagents") == 4
    assert kinds.index("subagents") < kinds.index("reply_ended")


def test_a_subagents_permission_request_is_answered_as_any_other(tmp_path,
                                                                 started):
    """As a counted run of Claude Code 2.1.357 sent it: the tool, its input
    and the call's ID, with nothing that names the subagent."""
    recording = recorded("message-subagents")
    answers, asking = [], []

    def ask(url):
        answers.append(json.loads(call(url, "approve", {
            "tool_name": "Bash", "input": {
                "command": "touch made.txt", "description": "Make the file"},
            "tool_use_id": "toolu_recorded03"})))

    def asked(args):
        url = json.loads(value(args, "--mcp-config"))["mcpServers"][
            "theophilus"]["url"]
        asking.append(threading.Thread(target=ask, args=(url,)))
        asking[-1].start()

    runner = PausedRunner(recording, where(recording, "task_progress", 1),
                          asked)
    theophilus = started(placed(tmp_path), runner=WordsRefused(runner))
    confirmed(theophilus)
    sending = threading.Thread(target=request, args=(
        theophilus, "POST", "/api/messages",
        {"id": "m-1", "text": QUESTION}))
    sending.start()
    assert runner.begun.wait(20) and runner.run.there.wait(20)
    waiting = []
    while not waiting:
        waiting = request(theophilus, "GET",
                          "/api/permissions")[1]["permissions"]
    [one] = waiting
    assert (one["tool"], one["input"]["command"], one["grants"]) == (
        "Bash", "touch made.txt", [{"tool": "Bash", "family": "touch"}])
    assert "agent_recorded" not in json.dumps(one)
    assert request(theophilus, "POST", f"/api/permissions/{one['id']}",
                   {"answer": "always"})[0] == 200
    asking[-1].join(20)
    assert answers == [{"behavior": "allow"}]
    # The grant it saves covers the same call, whoever makes it next.
    asked(runner.run.args)
    asking[-1].join(20)
    assert answers == [{"behavior": "allow"}] * 2
    runner.run.on.set()
    sending.join(20)


def test_one_cut_off_with_its_run_is_not_left_at_work(tmp_path, started):
    theophilus = started(placed(tmp_path), runner=WordsRefused(FakeRunner(
        recorded("message-subagent-cut"))))
    confirmed(theophilus)
    assert request(theophilus, "POST", "/api/messages", {
        "id": "m-1", "text": QUESTION})[1][-1][0] == "error"
    [cut] = subagents(theophilus)["subagents"]
    assert cut["state"] == "stopped" and cut["ended_at"] is not None


def test_a_reply_stopped_at_the_time_limit_says_so_and_so_does_its_log(
        tmp_path, started):
    recording = recorded("message-subagent-one-level")
    theophilus = started(placed(tmp_path), runner=WordsRefused(PausedRunner(
        recording, where(recording, "task_progress", 1))))
    confirmed(theophilus)
    theophilus.provider.limits = Limits(ceiling=1)
    status, stream = request(theophilus, "POST", "/api/messages", {
        "id": "m-1", "text": QUESTION})
    assert (status, stream[-1][0], stream[-1][1]["ended"]) == (
        200, "reply", "timed_out")
    [cut] = subagents(theophilus)["subagents"]
    assert cut["state"] == "stopped"
    shown = {entry["name"]: entry for entry in request(
        theophilus, "GET", "/api/log/messages/m-1")[1]["entries"]}
    ended = shown["run_ended"]
    assert (ended["level"], ended["outcome"]) == ("error", "Ended")
    assert {name: ended["fields"].get(name) for name in (
        "cause", "timed_out_after", "exit_code", "subagents",
        "unfinished")} == {
        "cause": "timed_out", "timed_out_after": 1, "exit_code": 143,
        "subagents": 1, "unfinished": True}


def test_what_they_do_is_logged_and_no_word_of_theirs_and_a_restart_has_none(
        tmp_path, started):
    config = placed(tmp_path)
    theophilus = started(config, runner=WordsRefused(FakeRunner(
        recorded("message-subagent-one-level"))))
    confirmed(theophilus)
    assert request(theophilus, "POST", "/api/messages", {
        "id": "m-1", "text": QUESTION})[1][-1][0] == "reply"
    [one] = subagents(theophilus)["subagents"]
    theophilus.stop()
    again = started(config, runner=WordsRefused(FakeRunner()))
    assert subagents(again) == {"session": None, "subagents": []}
    kept = [each.entry for each in entries(again)]
    assert any(entry.name == "notices.announce" and
               entry.fields.get("kind") == "subagents" for entry in kept)
    assert [entry.fields.get("subagents") for entry in kept
            if entry.name == "run_ended"] == [1]
    # What it did is in its message's log, beside its ID, and nothing that
    # was said to it or that it said.
    shown = request(again, "GET", "/api/log/messages/m-1")[1]["entries"]
    assert [(entry["name"], entry["fields"].get("command"))
            for entry in shown
            if entry["fields"].get("subagent") == one["id"]] == [
        ("tool_called", "echo kestrel"), ("tool_returned", None)]
    logged = json.dumps([dict(entry.fields) for entry in kept], default=str)
    for words in (one["title"], one["step"], "Do the following", "Option 2"):
        assert words not in logged


NONE = [{"kind": "text", "text": "No recent subagents."}]


def test_the_dashboard_says_how_they_stand_until_a_later_reply_starts_others(
        world):
    assert panel(world.theophilus) == NONE
    recording = recorded("message-subagents")
    # Once each of the three has told a step.
    working = world.given(held(recording,
                               where(recording, "task_progress", 3) + 1))
    sending, _ = world.send("m-1")
    assert working.there.wait(20)
    assert panel(world.theophilus) == [
        {"kind": "status", "tone": "waiting", "text": "3 working"},
        {"kind": "list", "items": [
            {"title": "Run sleep 4, answer one",
             "note": "Running Sleep for 4 seconds", "detail": "Working",
             "tone": "waiting"},
            {"title": "Spawn subagent that runs sleep 5, answer two",
             "note": "Run sleep and reply", "detail": "Working",
             "tone": "waiting"},
            {"title": "Run sleep and reply",
             "note": "Running Sleep for 5 seconds", "detail": "Working",
             "tone": "waiting"}]}]
    working.on.set()
    sending.join(20)
    # The last to end first, and no step of what has ended.
    assert panel(world.theophilus) == [
        {"kind": "status", "tone": "good", "text": "3 finished"},
        {"kind": "list", "items": [
            {"title": title, "detail": "Finished", "tone": "good"}
            for title in ("Spawn subagent that runs sleep 5, answer two",
                          "Run sleep and reply", "Run sleep 4, answer one")]}]
    last, _ = world.ended_by("m-2", cut("message-ended-subagent-sigint"),
                             world.stops("m-2"))
    assert last[1]["ended"] == "stopped"
    stopped = [
        {"kind": "status", "tone": "waiting", "text": "1 stopped"},
        {"kind": "list", "items": [{"title": "Run sleep 245 command",
                                    "detail": "Stopped"}]}]
    assert panel(world.theophilus) == stopped
    # A reply that starts none leaves them.
    last, _ = world.answered("m-3", Replay(recorded(WHOLE)))
    assert (last[0], last[1]["ended"]) == ("reply", None)
    assert panel(world.theophilus) == stopped
    assert eventually(lambda: [
        entry for entry in world.log.named("dashboard", "panel_filled")
        if entry.fields["panel"] == "subagents"])
    logged = repr(world.log.entries)
    for words in ("Run sleep", "Running Sleep", "Spawn subagent"):
        assert words not in logged
    world.restart()
    assert panel(world.theophilus) == NONE
