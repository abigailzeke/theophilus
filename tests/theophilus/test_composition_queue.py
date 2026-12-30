"""The work queue on the whole path: the composition root on a temporary
directory, a real memory, and a runner that stands in for Claude Code, whose
message runs call the queue's tools on the Tool server as Claude Code calls
them, each call in the run's stream too. What the agent asks is in the first
panel of the dashboard and is announced; a subagent's call changes nothing;
it outlasts a memory update and a restart, and is told to the agent as each
conversation of its own begins; a hidden panel sends the agent to the
conversation; what an item recommends decides no permission; and no word of
an item reaches the memory or the log. What the user answers, by a message
that quotes an item, marks it as answered, on every device and after a
restart, and is told to the agent; what has changed since it was quoted, or
is gone, is not; and no quote costs the user the message. An answer stands
with its message: where that fails, is stopped by the user or with the
server, or is cut off by a crash, the item waits again. Every item is made
up."""

import json
import os
import stat
import threading
import time
from datetime import datetime, timedelta
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import quote

import pytest

from files_support import png
from first_words_support import WordsRefused
from log_support import eventually
from message_time_support import without_time
from test_claude_code import value
from test_composition import placed, request, started  # noqa: F401
from test_composition_conversation import without_its_key
from test_composition_dashboard import panels, show
from test_log_whole_path import entries
from test_present_whole_path import tool_call
from test_recording_ports import members
from test_wrap_up_whole_path import ModelRunner
from theophilus import composition, outputs
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.composition import PERMISSION_TOOL
from theophilus.file_types import found_in
from theophilus.guardrails import Waiting
from theophilus.ports.files import Output
from theophilus.ports.log import COMPONENTS, FIELDS
from theophilus.ports.memory import MemoryUnavailable
from theophilus.quotes import Row
from theophilus.recording import TABLES
from theophilus.tool_server import UNASKED
from theophilus.work_queue import FILE_NAME, WorkQueue

DINNER = {"kind": "answer",
          "question": "Which night suits dinner at Zanzibar?",
          "recommendation": "Tuesday at 20:00",
          "why": "Wednesday is before the early train."}
MAP = {"kind": "review", "question": "Is the quillmoss map ready to print?",
       "file": "outputs/oltrarno-map.md"}


# The start of the subagent that makes a call, and its ID.
STARTED_BY, SUBAGENT = "toolu_made00", "agent_made01"


class QueueRunner(ModelRunner):
    """ModelRunner, whose next message's run first calls the tools of
    calls, each by its name on the Tool server and its arguments: what each
    returned is kept in said. The stream gives each call as it is made, or
    late seconds after: as the agent's own, as a subagent's where a third
    says SUBAGENT, and not at all where it says None. begins is called as
    each run is started."""

    late = 0

    def __init__(self):
        super().__init__()
        self.calls, self.said = [], []
        self.begins = lambda: None

    def start(self, args, input, cwd):
        self.begins()
        run = super().start(args, input, cwd)
        found = "--resume" not in args or \
            value(args, "--resume") in self.started
        return Calling(run, self, args) if found and self.calls else run


class Calling:
    def __init__(self, run, runner, args):
        self.run, self.runner, self.args = run, runner, args

    def __getattr__(self, name):
        return getattr(self.run, name)

    def output(self):
        url = json.loads(value(self.args, "--mcp-config"))["mcpServers"][
            "theophilus"]["url"]
        calls, self.runner.calls = self.runner.calls, []
        lines = self.run.output()
        for line in lines:
            yield line
            if json.loads(line).get("subtype") == "init":
                break
        self.runner.said = []
        for number, (name, given, *whose) in enumerate(calls, 1):
            ident = f"toolu_made0{number}"
            asking = threading.Thread(
                target=lambda: self.runner.said.append(
                    tool_call(url, name, given, ident)))
            if self.runner.late:
                asking.start()
                time.sleep(self.runner.late)
            if whose != [None]:
                yield json.dumps({
                    "type": "assistant",
                    **({"parent_tool_use_id": STARTED_BY,
                        "agent_id": SUBAGENT} if whose
                       else {"parent_tool_use_id": None}),
                    "message": {"content": [{
                        "type": "tool_use", "id": ident, "input": given,
                        "name": f"mcp__theophilus__{name}"}]}})
            if not self.runner.late:
                asking.start()
            asking.join(20)
        yield from lines


class World:
    """A Theophilus of tmp_path's places, started again by restart, with
    its names confirmed and a file the agent made, and a clock that is fast
    by skew."""

    def __init__(self, tmp_path, started):
        self.places, self.started = placed(tmp_path), started
        self.count, self.skew = 0, timedelta(0)
        self.restart()
        (self.places.workspace / "outputs").mkdir()
        (self.places.workspace / MAP["file"]).write_text("# The map")
        assert request(self.theophilus, "PUT", "/api/names",
                       {"agent": "Lark", "user": "Ana Lima"})[0] == 200

    def restart(self):
        self.runner = QueueRunner()
        self.theophilus = self.started(
            self.places, runner=WordsRefused(self.runner),
            clock=lambda: datetime.now().astimezone() + self.skew)

    @property
    def file(self):
        return self.places.settings_dir / FILE_NAME

    def message(self, *calls, text="Good morning.", quotes=()):
        """Send a message that quotes quotes, whose run calls the tools of
        calls, and give what each returned."""
        self.count += 1
        self.runner.calls = list(calls)
        status, stream = request(self.theophilus, "POST", "/api/messages", {
            "id": f"m-{self.count}", "text": text,
            **({"quotes": list(quotes)} if quotes else {})})
        assert (status, stream[-1][0]) == (200, "reply"), stream
        return self.runner.said if calls else []

    def inputs(self):
        """What each message's run was given beside its time, in order."""
        return [without_time(input) for args, input, _ in self.runner.starts
                if "--mcp-config" in args]

    def asked(self):
        """The queue panel's items."""
        panel = panels(self.theophilus)["queue"]
        assert panel["failure"] is None
        [block] = panel["blocks"]
        return block.get("items", block.get("text"))


@pytest.fixture
def world(tmp_path, started):  # noqa: F811
    return World(tmp_path, started)


def kinds(stream):
    """The kinds of the notices an open App has heard and not taken."""
    heard = []
    while isinstance(notice := stream.next(0.2), tuple):
        heard.append(notice[1])
    return heard


def test_what_the_agent_asks_is_in_the_first_panel_and_is_announced(world):
    changed = (world.places.workspace / MAP["file"]).stat().st_mtime_ns
    stream = world.theophilus.notices.listen()
    said = world.message(("queue_item", DINNER), ("queue_item", MAP))
    assert [error for _, error in said] == [False, False]
    heard = kinds(stream)
    assert heard.count("queue") == 2
    # While the reply is written, before it has ended.
    assert "reply_ended" in heard[heard.index("queue"):]
    given = panels(world.theophilus)
    assert next(iter(given)) == "queue"
    assert {id: panel["count"] for id, panel in given.items()
            if panel["count"] is not None} == {"queue": 2}
    assert [{key: item[key] for key in item if key != "time"}
            for item in world.asked()] == [
        {"number": 1, "revision": 1, "asks": "answer",
         "question": DINNER["question"],
         "suggestion": DINNER["recommendation"], "why": DINNER["why"]},
        {"number": 2, "revision": 1, "asks": "review",
         "question": MAP["question"], "file": "oltrarno-map.md",
         "file_name": "oltrarno-map.md", "media_type": "text/markdown",
         "bytes": 9, "changed": outputs.changed_exactly_at(
             Output(MAP["file"], 9, changed))}]
    # Answered in the conversation, and settled in the reply to it.
    [(_, error)] = world.message(
        ("settle_item", {"item": 1, "outcome": "Booked for Thursday."}),
        text="Thursday suits.")
    assert error is False
    assert [item["question"] for item in world.asked()] == [MAP["question"]]
    assert panels(world.theophilus)["queue"]["count"] == 1
    assert kinds(stream).count("queue") == 1


def log_of(world, name=None):
    """The log's entries, or those of a name alone, oldest first, once its
    writer, a thread of its own that may be behind the reply, has written
    them all."""
    assert world.theophilus.log.idle(10)
    return [each.entry for each in entries(world.theophilus)
            if name in (None, each.entry.name)]


def answers_logged(world):
    """Of each entry of an answer: how it came out, whose it is, and what
    it keeps."""
    return [(entry.level, entry.outcome, entry.message_id,
             dict(entry.fields))
            for entry in log_of(world, "work_queue.answer")]


def served(world, path):
    """What the API server serves of the file at path under outputs/: the
    status and the bytes."""
    connection = HTTPConnection(*world.theophilus.api.address, timeout=20)
    connection.request("GET", f"/api/outputs/{quote(path, safe='')}")
    response = connection.getresponse()
    data = response.read()
    connection.close()
    return response.status, data


def test_a_question_about_a_picture_shows_it_while_it_is_there(world):
    path = world.places.workspace / "outputs/trips/map.png"
    path.parent.mkdir()
    path.write_bytes(png(7, 5))
    world.message(("queue_item", {**MAP, "file": str(path)}))
    [item] = world.asked()
    assert (item["file"], item["picture"]) == ("trips/map.png",) * 2
    assert item["file_name"] == "map.png"
    # Made again under the same path, it is told from the one before.
    nanoseconds = path.stat().st_mtime_ns
    path.write_bytes(png(5, 7))
    os.utime(path, ns=(nanoseconds, nanoseconds + 1))
    [again] = world.asked()
    assert again["changed"] > item["changed"]
    assert {**again, "changed": item["changed"]} == item
    path.write_bytes(png(7, 5))
    # The App's one route for a file under outputs/ takes the path as it is
    # given, and not with that folder's name.
    assert served(world, item["picture"]) == (200, png(7, 5))
    assert served(world, f"outputs/{item['picture']}")[0] == 410
    # Gone, it leaves its question, which has no picture.
    path.unlink()
    [left] = world.asked()
    assert left == {key: value for key, value in item.items()
                    if key not in ("media_type", "bytes", "picture",
                                   "changed")}


def test_each_version_of_a_file_is_read_once_whoever_comes_to_it(
        world, monkeypatch):
    read = []
    monkeypatch.setattr(outputs, "found_in", lambda name, *given: (
        read.append(name), found_in(name, *given))[1])
    path = world.places.workspace / MAP["file"]

    def looks():
        """The agent asks about it, and the user sees it in the dashboard,
        in the Files view and opened."""
        world.message(("queue_item", MAP))
        assert "media_type" in world.asked()[0]
        status, listed = request(world.theophilus, "GET", "/api/outputs")
        assert (status, [each["name"] for each in listed["files"]]) == (
            200, [path.name])
        assert served(world, path.name) == (200, path.read_bytes())
    looks()
    assert read == [path.name]
    path.write_text("# The map, made again")
    looks()
    assert read == [path.name] * 2


# What the user answers, by a message that quotes it.


def quoted(item, **changed):
    """An item of the queue's panel as a message quotes it."""
    return {"panel": "queue", "number": item["number"],
            "revision": item["revision"], **changed}


ANSWER = (f"> {DINNER['question']}\nTuesday at 20:00\n\n"
          f"> {MAP['question']}\nYes, but with larger street names")
QUOTING = ("Added by Theophilus, not written by the user. This message "
           "quotes:\n")


def how(world):
    """Of each item of the queue's panel: its number, its revision, and
    whether it was answered; and how many wait."""
    return ([(item["number"], item["revision"], item.get("answered"))
             for item in world.asked()],
            panels(world.theophilus)["queue"]["count"])


def test_two_questions_quoted_in_one_message_are_answered(world):
    world.message(("queue_item", DINNER), ("queue_item", MAP))
    assert how(world) == ([(1, 1, None), (2, 1, None)], 2)
    shown, stream = world.asked(), world.theophilus.notices.listen()
    world.message(text=ANSWER, quotes=[quoted(item) for item in shown])
    # What the run was given, to the letter.
    assert world.inputs()[-1] == (f"{ANSWER}\n\n{QUOTING}"
                                  "Work queue, item 1\nWork queue, item 2")
    heard = kinds(stream)
    assert heard.count("queue") == 1
    # Once the message is recorded, and before the reply has ended.
    assert heard.index("message") < heard.index("queue") < \
        heard.index("reply_ended")
    # Both are still there, in their order, and nothing waits.
    assert how(world) == ([(1, 1, True), (2, 1, True)], None)
    assert world.asked() == [{**item, "answered": True} for item in shown]
    # The memory holds the text as it came, and nothing of the quotes.
    [kept] = [message.text for message in
              world.theophilus.memory.read_messages(20)
              if message.conversation_id == "m-2"]
    assert kept == ANSWER
    # And another device reads the same after a restart.
    world.theophilus.stop()
    world.restart()
    assert how(world) == ([(1, 1, True), (2, 1, True)], None)
    # Only the agent settles them.
    world.message(("settle_item", {"item": 1, "outcome": "Booked."}))
    assert how(world) == ([(2, 1, True)], None)


@pytest.mark.parametrize("changed", [
    {"question": "Is the quillmoss map ready for A3?"},
    {"file": "outputs/oltrarno-map-2.md"}], ids=["question", "file"])
def test_an_answer_to_what_the_agent_replaced_meanwhile_leaves_it_waiting(
        world, changed):
    (world.places.workspace / "outputs/oltrarno-map-2.md").write_text("# 2")
    world.message(("queue_item", DINNER), ("queue_item", MAP))
    shown = world.asked()
    # Read by the user, and replaced before the answer to it comes.
    world.message(("queue_item", {**MAP, **changed, "item": 2}))
    before = world.asked()
    assert how(world) == ([(1, 1, None), (2, 2, None)], 2)
    world.message(text=ANSWER, quotes=[quoted(item) for item in shown])
    assert world.inputs()[-1] == (
        f"{ANSWER}\n\n{QUOTING}Work queue, item 1\nWork queue, item 2, which "
        "changed after it was quoted")
    # It waits as it now is, and the other does not.
    assert how(world) == ([(1, 1, True), (2, 2, None)], 1)
    assert world.asked() == [{**before[0], "answered": True}, before[1]]
    assert ANSWER in {message.text for message in
                      world.theophilus.memory.read_messages(20)}
    # Its answer is taken once it is given on what it asks now.
    world.message(text="Yes.", quotes=[quoted(before[1])])
    assert how(world) == ([(1, 1, True), (2, 2, True)], None)


def test_what_is_gone_or_heard_by_nobody_is_passed_over(world):
    world.message(("queue_item", DINNER), ("queue_item", MAP))
    dinner, map = world.asked()
    world.message(("settle_item", {"item": 2, "outcome": "Printed."}))
    before, stream = world.file.read_bytes(), world.theophilus.notices.listen()
    gone = [quoted(map), quoted(dinner, number=9),
            {"panel": "files", "number": 1},
            {"panel": "connection:quillmoss", "number": 1, "revision": 1}]
    world.message(text="Tuesday.", quotes=gone)
    # The reply was given, and the agent is told of nothing.
    assert world.inputs()[-1] == "Tuesday."
    assert world.file.read_bytes() == before
    assert "queue" not in kinds(stream)
    # Beside one that is there, that one alone is told.
    world.message(text="Tuesday.", quotes=[*gone, quoted(dinner)])
    assert world.inputs()[-1] == f"Tuesday.\n\n{QUOTING}Work queue, item 1"
    assert how(world) == ([(1, 1, True)], None)
    assert "quillmoss" not in json.dumps(
        [dict(entry.fields) for entry in log_of(world)])


def test_a_queue_that_cannot_be_read_or_written_costs_no_message(
        world, monkeypatch):
    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    before = world.file.read_bytes()
    replaced = os.replace

    def full(source, target):
        if Path(target) == world.file:
            raise OSError(28, "No space left on device")
        replaced(source, target)
    monkeypatch.setattr(os, "replace", full)
    world.message(text="Tuesday.", quotes=[quoted(dinner)])
    monkeypatch.undo()
    assert world.file.read_bytes() == before
    world.file.write_bytes(b"broken")
    world.message(text="Wednesday.", quotes=[quoted(dinner)])
    assert world.file.read_bytes() == b"broken"
    assert world.inputs()[-2:] == ["Tuesday.", "Wednesday."]
    kept = {message.text for message in
            world.theophilus.memory.read_messages(20)}
    assert {"Tuesday.", "Wednesday."} <= kept
    # Each is logged with its reason, once, and with no number.
    assert answers_logged(world) == [
        ("error", "OSError", "m-2", {"caller": "chat_turn",
                                     "reason": "cannot_write",
                                     "errno": "ENOSPC"}),
        ("warning", "QueueUnread", "m-3", {"caller": "chat_turn",
                                           "reason": "not_a_queue"})]


@pytest.mark.parametrize("first", [True, False], ids=["before", "after"])
@pytest.mark.parametrize("fault", [KeyError("quillmoss"), None], ids=repr)
def test_a_row_that_fails_costs_neither_the_message_nor_the_queues_answer(
        world, fault, first):
    def faulty(*given):
        if fault is not None:
            raise fault

    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    quotes = world.theophilus.quotes
    rows = [("files", Row(faulty, False)), *quotes._table.items()]
    quotes._table = dict(rows if first else rows[::-1])
    quotes._titles["files"] = "Recent files"
    world.message(text="Tuesday.", quotes=[{"panel": "files", "number": 1},
                                           quoted(dinner)])
    # The message was answered, and the queue heard its own.
    assert world.inputs()[-1] == f"Tuesday.\n\n{QUOTING}Work queue, item 1"
    assert how(world) == ([(1, 1, True)], None)
    # The fault is in the log by its class and its panel, with no content.
    [entry] = log_of(world, "quotes_failed")
    assert (entry.component, entry.level, entry.outcome, entry.message_id) \
        == ("chat_turn", "error",
            "TypeError" if fault is None else "KeyError", "m-2")
    assert {**entry.fields, "trace": ""} == {"panel": "files", "trace": ""}
    assert "quotes.py" in entry.fields["trace"]
    assert "quillmoss" not in str(entry)


def test_an_answer_that_begins_a_conversation_is_heard_before_it_is_opened(
        world):
    world.message(("queue_item", DINNER), ("queue_item", MAP))
    dinner, _ = world.asked()
    assert request(world.theophilus, "POST", "/api/new-session", {})[0] == 200
    world.message(text="Tuesday.", quotes=[quoted(dinner)])
    told = f"Tuesday.\n\n{QUOTING}Work queue, item 1"
    assert world.inputs()[-2:] == [told, (
        f"{told}\n\n"
        "Added by Theophilus, not written by the user. These are questions "
        "you asked, which wait for the user's answer. Do nothing about them "
        "until the user answers:\n"
        f'Item 2, for the user to review: "{MAP["question"]}"\n\n'
        "Added by Theophilus, not written by the user. These are questions "
        "you asked, which the user has answered in the conversation, and "
        "which you have not settled. Do what is still to be done about each, "
        f'and settle it:\nItem 1: "{DINNER["question"]}"')]


def test_an_answer_is_heard_while_the_queues_panel_is_hidden(world):
    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    show(world.theophilus, "queue", False)
    world.message(text="Tuesday.", quotes=[quoted(dinner)])
    assert world.inputs()[-1] == f"Tuesday.\n\n{QUOTING}Work queue, item 1"
    show(world.theophilus, "queue", True)
    assert how(world) == ([(1, 1, True)], None)


# An answer stands with its message.


class Failing:
    """runner, whose next message's runs fail: with OSError as they are
    started, where midway is False, and else once the reply has begun, by
    ending there. Whatever the queue's panel shows as a run is started is
    kept in seen."""

    def __init__(self, runner, world, midway):
        self.runner, self.world, self.midway = runner, world, midway
        self.seen = []

    def __getattr__(self, name):
        return getattr(self.runner, name)

    def start(self, args, input, cwd):
        self.seen.append(how(self.world))
        if not self.midway:
            self.runner.begins()
            raise OSError(2, "No such file or directory")
        run = self.runner.start(args, input, cwd)
        lines = list(run.output())
        run.output = lambda: iter(lines[:len(lines) // 2])
        return run


def failed(world, midway=False, **sent):
    """Send a message whose run fails, and give the last event of its stream
    and what the panel showed while it was being answered."""
    runs = world.theophilus.runs
    working, runs._runner = runs._runner, Failing(world.runner, world, midway)
    try:
        status, stream = request(world.theophilus, "POST", "/api/messages",
                                 sent)
        assert (status, stream[0][0], stream[0][1]["sender"]) == (
            200, "recorded", "user")
        return stream[-1], runs._runner.seen
    finally:
        runs._runner = working


@pytest.mark.parametrize("midway", [False, True],
                         ids=["not started", "midway"])
def test_an_answer_whose_message_fails_leaves_its_question_waiting(world,
                                                                   midway):
    world.message(("queue_item", DINNER), ("queue_item", MAP))
    dinner, map = world.asked()
    world.message(text="Yes, print it.", quotes=[quoted(map)])
    before, stream = world.file.read_bytes(), world.theophilus.notices.listen()
    sent = {"id": "m-9", "text": "Tuesday.",
            "quotes": [quoted(dinner), quoted(map)]}
    (kind, _), seen = failed(world, midway, **sent)
    assert kind == "error"
    # It counts as answered while its message is being answered, and waits
    # again once that has failed, at its revision; what an earlier message
    # answered, which has a reply, is still answered.
    assert seen and all(each == ([(1, 1, True), (2, 1, True)], None)
                        for each in seen)
    assert how(world) == ([(1, 1, None), (2, 1, True)], 1)
    assert world.file.read_bytes() == before
    # An open App is told of both, and of the second before the end.
    heard = kinds(stream)
    assert heard.count("queue") == 2
    assert heard.index("reply_ended") > max(
        at for at, kind in enumerate(heard) if kind == "queue")
    # The log says which waits again, by its number, under the message.
    [entry] = log_of(world, "work_queue.wait_again")
    assert (entry.level, entry.outcome, entry.message_id,
            dict(entry.fields)) == (
        "warning", "ok", "m-9", {"caller": "chat_turn", "item": 1})
    # The same message sent again answers it, and has its reply.
    status, stream = request(world.theophilus, "POST", "/api/messages", sent)
    assert (status, stream[-1][0]) == (200, "reply")
    assert how(world) == ([(1, 1, True), (2, 1, True)], None)
    assert [entry[2:] for entry in answers_logged(world)] == [
        (id, {"caller": "chat_turn", "item": item})
        for id, item in (("m-2", 2), ("m-9", 1), ("m-9", 1))]


def test_an_answer_whose_message_failed_is_none_after_another_message(world):
    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    failed(world, id="m-9", text="Tuesday.", quotes=[quoted(dinner)])
    world.message(text="Are you there?")
    assert how(world) == ([(1, 1, None)], 1)
    world.theophilus.stop()
    world.restart()
    assert how(world) == ([(1, 1, None)], 1)
    # The agent is told that it waits, as the next conversation begins.
    assert request(world.theophilus, "POST", "/api/new-session", {})[0] == 200
    world.message(text="Good evening.")
    assert world.inputs()[-1].endswith(
        "until the user answers:\n"
        f'Item 1, for the user to answer: "{DINNER["question"]}"')


def disk_full(world, patched):
    """Have no change of the queue written from now on."""
    replaced = os.replace

    def full(source, target):
        if Path(target) == world.file:
            raise OSError(28, "No space left on device")
        replaced(source, target)
    patched.setattr(os, "replace", full)


def memory_unread(world, patched):
    """Have no message of the memory read from now on."""
    def unread(*given, **named):
        raise MemoryUnavailable("the memory's database failed: quillmoss",
                                reason="database_failed")
    patched.setattr(MindPalaceMemory, "read_messages", unread)


@pytest.fixture
def left_answered(world, monkeypatch):
    """Send a message that answers the first of two items and fails, while
    what cannot be done from then on keeps the item from waiting again."""
    world.message(("queue_item", DINNER), ("queue_item", MAP))
    dinner, _ = world.asked()

    def leave(cannot):
        with monkeypatch.context() as patched:
            world.runner.begins = lambda: cannot(world, patched)
            failed(world, id="m-9", text="Tuesday.", quotes=[quoted(dinner)])
            world.runner.begins = lambda: None
        assert how(world) == ([(1, 1, True), (2, 1, None)], 1)
    return leave


@pytest.mark.parametrize("cannot", [disk_full, memory_unread])
def test_an_item_that_could_not_wait_again_does_as_the_next_message_is_heard(
        world, left_answered, cannot):
    left_answered(cannot)
    seen, stream = [], world.theophilus.notices.listen()
    world.runner.begins = lambda: seen.append(how(world))
    # One that quotes nothing, before its run is started.
    world.message(text="Are you there?")
    assert seen and all(each == ([(1, 1, None), (2, 1, None)], 2)
                        for each in seen)
    assert how(world) == seen[0]
    assert kinds(stream).count("queue") == 1
    # The log says why it could not, once, and then which waits again.
    kept = [(entry.level, entry.outcome, entry.message_id,
             entry.fields.get("item"))
            for entry in log_of(world, "work_queue.wait_again")]
    assert kept == [
        ("error", "OSError" if cannot is disk_full else "MemoryUnavailable",
         "m-9", None), ("warning", "ok", "m-2", 1)]


def test_a_look_that_failed_is_not_said_to_be_a_quote_not_heard(
        world, left_answered):
    left_answered(memory_unread)
    assert log_of(world, "quotes_failed") == []
    [entry] = log_of(world, "answers_unchecked")
    assert (entry.component, entry.level, entry.outcome, entry.message_id,
            entry.fields["panel"]) == (
        "dashboard", "error", "MemoryUnavailable", "m-9", "queue")


def test_a_look_that_failed_is_logged_with_no_content(world, left_answered):
    left_answered(memory_unread)
    [entry] = log_of(world, "answers_unchecked")
    assert {**entry.fields, "trace": ""} == {"panel": "queue", "trace": ""}
    assert "quotes.py" in entry.fields["trace"]
    assert "quillmoss" not in str(entry)


@pytest.mark.parametrize("cannot", [disk_full, memory_unread])
def test_an_item_answered_again_is_the_later_messages_to_answer(
        world, left_answered, cannot):
    left_answered(cannot)
    dinner, map = world.asked()
    world.message(text="Tuesday, as I said.", quotes=[quoted(dinner)])
    assert json.loads(world.file.read_text())["items"][0]["answered_by"] == \
        "m-2"
    # That one has its reply, so a later failure takes nothing from it.
    failed(world, id="m-10", text="Yes.", quotes=[quoted(map)])
    assert how(world) == ([(1, 1, True), (2, 1, None)], 1)


@pytest.mark.parametrize("reply, after", [
    (timedelta(minutes=-10), timedelta(minutes=-10)),
    (timedelta(minutes=10), timedelta(0))],
    ids=["set back", "fast, and put right"])
def test_a_clock_that_is_set_changes_no_answer(world, reply, after):
    world.message(("queue_item", DINNER), ("queue_item", MAP))
    dinner, map = world.asked()
    # The clock is set while the first is being answered, and again after.
    world.runner.begins = lambda: setattr(world, "skew", reply)
    world.message(text="Tuesday.", quotes=[quoted(dinner)])
    world.runner.begins, world.skew = lambda: None, after
    failed(world, id="m-9", text="Yes.", quotes=[quoted(map)])
    said = [message.conversation_id or message.sender for message in
            world.theophilus.memory.read_messages(3)]
    assert said != ["m-9", "agent", "m-2"]
    # The first has its reply and the second none, whatever the times say.
    assert how(world) == ([(1, 1, True), (2, 1, None)], 1)
    world.message(text="Are you there?")
    world.theophilus.stop()
    world.restart()
    assert how(world) == ([(1, 1, True), (2, 1, None)], 1)


@pytest.mark.parametrize("wrapped", [False, True],
                         ids=["in one session", "after a wrap-up"])
@pytest.mark.parametrize("skews", [(0, -10), (10, 0)],
                         ids=["set back", "fast, and put right"])
def test_a_failed_answer_is_sent_again_and_taken_whatever_the_clock_said(
        world, skews, wrapped):
    before, after = (timedelta(minutes=minutes) for minutes in skews)
    world.skew = before
    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    if wrapped:
        assert request(world.theophilus, "POST", "/api/new-session",
                       {})[0] == 200
    world.skew = after
    sent = {"id": "m-9", "text": "Tuesday.", "quotes": [quoted(dinner)]}
    failed(world, **sent)
    assert how(world) == ([(1, 1, None)], 1)
    # A start reads the order from the memory, and not from what it saw.
    world.theophilus.stop()
    world.restart()
    status, stream = request(world.theophilus, "POST", "/api/messages", sent)
    assert (status, stream[-1][0]) == (200, "reply")
    assert how(world) == ([(1, 1, True)], None)
    status, stream = request(world.theophilus, "POST", "/api/messages", sent)
    assert stream[-1][1]["error"] == "already_sent"


def being_answered(world, **sent):
    """Send a message whose run does not end, and return, once it is being
    answered, the thread that waits for it and its stream, as a list."""
    gate, ended = threading.Event(), []
    world.runner.gate = gate
    ran = len(world.runner.starts)
    sending = threading.Thread(target=lambda: ended.append(request(
        world.theophilus, "POST", "/api/messages", sent)))
    sending.start()
    assert eventually(lambda: len(world.runner.starts) > ran)
    return sending, ended


@pytest.mark.parametrize("whole", [False, True],
                         ids=["before its reply", "once it was whole"])
def test_an_answer_whose_message_the_user_stops_stands_only_with_a_reply(
        world, whole):
    """The queue goes by whether the message has a reply, and never by why
    it has none."""
    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    before = world.file.read_bytes()
    sent = {"id": "m-9", "text": "Tuesday.", "quotes": [quoted(dinner)]}
    sending, ended = being_answered(world, **sent)
    assert how(world) == ([(1, 1, True)], None)
    if whole:
        # Its run had said all of it by the time it was to end.
        world.runner.runs[-1].stop = lambda gently=False: None
    stream = world.theophilus.notices.listen()
    assert request(world.theophilus, "POST", "/api/messages/m-9/stop", {}) \
        == (202, {"id": "m-9", "stopping": True})
    world.runner.gate.set()
    sending.join(20)
    [(_, events)] = ended
    if whole:
        assert events[-1][0] == "reply"
        assert how(world) == ([(1, 1, True)], None)
        return
    assert events[-1][1]["ended"] == "stopped"
    # It waits as it did, and every open App is told before the end.
    assert world.file.read_bytes() == before
    assert how(world) == ([(1, 1, None)], 1)
    heard = kinds(stream)
    assert heard.index("queue") < heard.index("reply_ended")
    [entry] = log_of(world, "work_queue.wait_again")
    assert (entry.message_id, dict(entry.fields)) == (
        "m-9", {"caller": "chat_turn", "item": 1})
    # The same message sent again answers it, and has its reply.
    status, events = request(world.theophilus, "POST", "/api/messages", sent)
    assert (status, events[-1][0]) == (200, "reply")
    assert how(world) == ([(1, 1, True)], None)


def test_an_answer_whose_message_is_stopped_with_the_server_waits_again(
        world):
    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    before = world.file.read_bytes()
    sending, ended = being_answered(world, id="m-9", text="Tuesday.",
                                    quotes=[quoted(dinner)])
    assert how(world) == ([(1, 1, True)], None)
    world.theophilus.stop()
    sending.join(20)
    [(_, stream)] = ended
    assert stream[-1][1]["ended"] == "server_stopped"
    # Before the start after it looks for any.
    assert world.file.read_bytes() == before
    world.restart()
    assert how(world) == ([(1, 1, None)], 1)


@pytest.mark.parametrize("replied", [False, True],
                         ids=["with no reply", "with its reply"])
def test_an_answer_that_a_crash_left_stands_only_if_its_message_has_a_reply(
        world, replied, monkeypatch):
    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    answer = {"id": "m-9", "text": "Tuesday.", "quotes": [quoted(dinner)]}
    if replied:
        status, stream = request(world.theophilus, "POST", "/api/messages",
                                 answer)
        assert (status, stream[-1][0]) == (200, "reply")
        left = world.file.read_bytes()
    else:
        sending, _ = being_answered(world, **answer)
        left = world.file.read_bytes()
    world.theophilus.stop()
    if not replied:
        sending.join(20)
        assert world.file.read_bytes() != left
    # The file as a server that was killed there leaves it.
    world.file.write_bytes(left)
    assert json.loads(left)["items"][0]["answered_by"] == "m-9"
    # It is put right before the API server serves a word of it.
    serves, held = ApiServer.start, []
    monkeypatch.setattr(ApiServer, "start", lambda server: held.append(
        json.loads(world.file.read_text())["items"][0]["answered_by"]) or
        serves(server))
    world.restart()
    assert held == ["m-9" if replied else None]
    assert how(world) == (([(1, 1, True)], None) if replied
                          else ([(1, 1, None)], 1))
    # Said once, at the start, of no message, as the server's own doing.
    kept = [entry for entry in log_of(world, "work_queue.wait_again")
            if entry.message_id is None]
    assert [dict(entry.fields) for entry in kept] == (
        [] if replied else [{"caller": "theophilus", "item": 1}])


def test_an_answer_that_a_crash_left_waits_again_once_the_memory_is_back(
        world, monkeypatch):
    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    sending, _ = being_answered(world, id="m-9", text="Tuesday.",
                                quotes=[quoted(dinner)])
    left = world.file.read_bytes()
    world.theophilus.stop()
    sending.join(20)
    world.file.write_bytes(left)
    back = without_its_key(world.places)
    monkeypatch.setattr(composition, "MEMORY_RETRY", 0.05)
    world.restart()
    # Only the memory says that its message has no reply.
    assert how(world) == ([(1, 1, True)], None)
    # It is the look that puts it right, by itself: no message has been
    # sent since, and nothing that the start does after it is needed.
    held, steps = [], world.theophilus._memory_steps
    steps.insert(steps.index(world.theophilus._look_for_cut_off) + 1,
                 lambda: held.append(how(world)))
    back()
    assert eventually(lambda: not steps, 60)
    assert held == [([(1, 1, None)], 1)] == [how(world)]
    assert [(entry.message_id, dict(entry.fields))
            for entry in log_of(world, "work_queue.wait_again")
            if entry.message_id is None] == [
        (None, {"caller": "theophilus", "item": 1})]


def test_a_memory_that_goes_down_again_as_the_look_waits_is_told_of_again(
        world, monkeypatch):
    """In the log and to every open App, once each time it is back; and what
    the look could not ask then, it asks once it can."""
    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    sending, _ = being_answered(world, id="m-9", text="Tuesday.",
                                quotes=[quoted(dinner)])
    left = world.file.read_bytes()
    world.theophilus.stop()
    sending.join(20)
    world.file.write_bytes(left)
    back = without_its_key(world.places)
    monkeypatch.setattr(composition, "MEMORY_RETRY", 0.05)
    world.restart()
    theophilus, down = world.theophilus, threading.Event()
    opened = MindPalaceMemory._open

    def failing(memory):
        if down.is_set():
            raise MemoryUnavailable(reason="database_failed")
        return opened(memory)

    monkeypatch.setattr(MindPalaceMemory, "_open", failing)
    stream = theophilus.notices.listen()

    def said():
        return [entry.name for entry in log_of(world) if entry.name in
                ("memory_unavailable", "memory_available")]

    # As a message that is being answered holds it.
    theophilus.turn.acquire()
    back()
    once = ["memory_unavailable", "memory_available"]
    assert eventually(lambda: said() == once, 60)
    assert kinds(stream).count("memory") == 1
    down.set()
    theophilus.turn.release()
    assert eventually(lambda: said() == [*once, "memory_unavailable"], 60)
    theophilus.turn.acquire()
    down.clear()
    assert eventually(lambda: said() == once * 2, 60)
    assert kinds(stream).count("memory") == 1
    assert how(world) == ([(1, 1, True)], None)
    theophilus.turn.release()
    theophilus._memory_thread.join(60)
    assert not theophilus._memory_thread.is_alive()
    assert how(world) == ([(1, 1, None)], 1)
    assert theophilus.scheduler._thread is not None
    assert said() == once * 2
    assert "memory" not in kinds(stream)


def test_an_answer_being_given_as_the_rest_of_a_start_is_done_stands(world):
    """The memory is back, a message is sent, and only then is what the start
    left done: the message has no reply yet, and is not cut off."""
    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    world.theophilus.stop()
    back = without_its_key(world.places)
    world.restart()
    back()
    sending, ended = being_answered(world, id="m-9", text="Tuesday.",
                                    quotes=[quoted(dinner)])
    rest = threading.Thread(target=world.theophilus._memory_started)
    rest.start()
    rest.join(0.5)
    assert how(world) == ([(1, 1, True)], None)
    world.runner.gate.set()
    sending.join(20)
    rest.join(20)
    [(status, stream)] = ended
    assert (status, stream[-1][0]) == (200, "reply")
    assert not world.theophilus._memory_steps
    assert how(world) == ([(1, 1, True)], None)
    assert log_of(world, "work_queue.wait_again") == []


@pytest.fixture
def left_waiting(world, monkeypatch):
    """Have a start that went on without the memory do first, once that is
    back, and just before the step that a test names, what the test gives,
    and come to that step. Gives the Theophilus that it is a start of."""
    world.message(("queue_item", DINNER))
    world.theophilus.stop()
    monkeypatch.setattr(composition, "MEMORY_RETRY", 0.05)
    back = without_its_key(world.places)
    world.restart()
    theophilus, done = world.theophilus, []
    steps = theophilus._memory_steps

    def leave(step, first):
        step = {"the look": theophilus._look_for_cut_off,
                "the Scheduler's start": theophilus.scheduler.start}[step]
        steps.insert(steps.index(step), lambda: done.append(first()))
        back()
        assert eventually(lambda: done and steps[0] == step, 60)
        return theophilus
    return leave


def test_what_needs_no_turn_starts_while_a_message_is_being_answered(
        world, left_waiting):
    """The Worker and Levelling, which would else wait for as long as a run
    may take."""
    theophilus = left_waiting("the look", world.theophilus.turn.acquire)
    assert theophilus.worker._thread.is_alive()
    assert theophilus.levelling._thread.is_alive()
    # The Scheduler's start wraps up, and so takes the turn.
    assert theophilus.scheduler._thread is None
    theophilus.turn.release()
    assert eventually(lambda: theophilus.scheduler._thread is not None, 20)


def test_a_stop_waits_for_no_start_that_waits_for_the_message_it_ends(
        world, left_waiting):
    [dinner], sent = world.asked(), []
    theophilus = left_waiting("the look", lambda: sent.append(being_answered(
        world, id="m-9", text="Tuesday.", quotes=[quoted(dinner)])))
    run = world.runner.runs[-1]

    def ends(gently=False, stop=run.stop):
        stop(gently)
        world.runner.gate.set()
    run.stop = ends
    began = time.monotonic()
    theophilus.stop()
    assert time.monotonic() - began < 5
    [(sending, ended)] = sent
    sending.join(20)
    assert ended[0][1][-1][1]["ended"] == "server_stopped"
    world.restart()
    assert how(world) == ([(1, 1, None)], 1)
    # What was left of that start is no failure.
    assert log_of(world, "memory_start_failed") == []


@pytest.mark.parametrize("step", ["the look", "the Scheduler's start"])
def test_what_waits_for_the_turn_as_a_start_goes_on_gives_up_at_a_stop(
        world, left_waiting, monkeypatch, step):
    """Whoever has the turn, as a run that takes long to end."""
    monkeypatch.setattr(composition, "STOP_WAIT", 2)
    theophilus = left_waiting(step, world.theophilus.turn.acquire)
    theophilus.stop()
    assert not theophilus._memory_thread.is_alive()


def test_a_quote_not_of_the_form_records_sends_and_answers_nothing(world):
    world.message(("queue_item", DINNER))
    [dinner] = world.asked()
    ran = len(world.inputs())
    for wrong in ([{"panel": "queue", "number": 1}],
                  [quoted(dinner, revision=0)], [quoted(dinner)] * 2, []):
        status, body = request(world.theophilus, "POST", "/api/messages", {
            "id": "m-9", "text": "Tuesday.", "quotes": wrong})
        assert (status, body["error"]) == (400, "bad_request")
        assert body["message"].startswith("quotes, if the message has any, is")
    assert len(world.inputs()) == ran
    assert how(world) == ([(1, 1, None)], 1)
    assert "m-9" not in {message.conversation_id for message in
                         world.theophilus.memory.read_messages(20)}


def test_the_log_keeps_the_number_of_each_item_newly_answered_and_no_word(
        world):
    world.message(("queue_item", DINNER), ("queue_item", MAP))
    dinner, map = world.asked()
    world.message(text=ANSWER, quotes=[quoted(map), quoted(dinner)])
    world.message(text=ANSWER, quotes=[quoted(map), quoted(dinner)])
    assert answers_logged(world) == [
        ("info", "ok", "m-2", {"caller": "chat_turn", "item": item})
        for item in (1, 2)]
    kept = json.dumps([[entry.name, dict(entry.fields)]
                       for entry in log_of(world)], default=str)
    for word in ("Zanzibar", "quillmoss", "Tuesday", "larger street"):
        assert word not in kept, word


def test_only_the_agent_changes_it_and_a_subagent_may_read_it(world):
    done = {"item": 1, "outcome": "Booked for Thursday."}
    said = world.message(
        ("queue_item", DINNER), ("queue_item", MAP, SUBAGENT),
        ("queue_item", {**MAP, "item": 1}, SUBAGENT),
        ("settle_item", done, SUBAGENT), ("read_queue", {}, SUBAGENT))
    assert [error for _, error in said] == [False, True, True, True, False]
    assert all("a subagent made this call" in text for text, _ in said[1:4])
    assert DINNER["question"] in said[4][0]
    assert [item["question"] for item in world.asked()] == [DINNER["question"]]
    # The log says whose each was, and why it came to nothing.
    logged = log_of(world)
    assert [entry.fields.get("subagent") for entry in logged
            if entry.name == "tool_called"] == [None, *[SUBAGENT] * 4]
    assert [entry.fields["result"] for entry in logged
            if entry.component == "tool_server" and entry.name == "request"
            and entry.fields.get("tool")] == [
        "queued", *["from_subagent"] * 3, "read"]
    assert [entry.name for entry in logged
            if entry.component == "work_queue"] == ["work_queue.add"]


def test_a_call_the_run_did_not_make_changes_nothing(world):
    """As one the agent's shell makes over the loopback port, by the ID of a
    call of an earlier run, or by none."""
    world.message(("queue_item", DINNER))
    world.theophilus.callers._wait = 0.2
    [(text, error)] = world.message(("queue_item", MAP, None))
    assert error and "who made this call could not be told" in text
    assert [item["question"] for item in world.asked()] == [DINNER["question"]]


def test_a_call_that_comes_before_its_line_in_the_stream_is_the_agents(world):
    world.runner.late = 0.3
    [(_, error)] = world.message(("queue_item", DINNER))
    assert error is False and len(world.asked()) == 1


def test_a_call_with_no_message_being_answered_changes_nothing(world):
    text, error = tool_call(world.theophilus.tools.url, "queue_item", DINNER)
    assert error and "no message is being answered" in text
    assert not world.file.exists()
    assert world.asked() == "Nothing waiting."


def test_it_outlasts_a_restart_in_its_owners_file_beside_the_settings(world):
    world.message(("queue_item", DINNER))
    before = world.asked()
    assert stat.S_IMODE(world.file.stat().st_mode) == 0o600
    world.theophilus.stop()
    world.restart()
    assert world.asked() == before


def test_the_open_items_are_told_at_the_first_message_of_each_session(world):
    told = ("Added by Theophilus, not written by the user. These are "
            "questions you asked, which wait for the user's answer. Do "
            "nothing about them until the user answers:\n"
            f'Item 1, for the user to answer: "{DINNER["question"]}"')
    world.message(("queue_item", DINNER), ("queue_item", MAP),
                  ("settle_item", {"item": 2, "outcome": "Printed."}))
    world.message(text="And then?")
    # The first conversation began with nothing open, and goes on as it was.
    assert not any("work queue" in given for given in world.inputs())
    before = world.file.read_bytes()
    assert request(world.theophilus, "POST", "/api/new-session", {})[0] == 200
    assert world.file.read_bytes() == before
    world.message(text="Good evening.")
    world.message(text="Thank you.")
    *_, tried, begun, later = world.inputs()
    assert (tried, begun, later) == (
        "Good evening.", f"Good evening.\n\n{told}", "Thank you.")
    # It is no message of the user's: the memory holds what was typed.
    kept = world.theophilus.memory.read_messages(20)
    assert "Good evening." in {message.text for message in kept}
    assert not any("work queue" in message.text or "Zanzibar" in message.text
                   for message in kept)


def test_no_open_item_is_told_while_the_queues_panel_is_hidden(world):
    world.message(("queue_item", DINNER))
    for shown in (False, True):
        show(world.theophilus, "queue", shown)
        assert request(world.theophilus, "POST", "/api/new-session",
                       {})[0] == 200
        world.message(text="Good evening.")
        # The words alone while it is hidden, and more once it is shown.
        assert (world.inputs()[-1] != "Good evening.") is shown


def test_a_broken_queue_keeps_no_message_from_being_answered(world):
    world.file.write_bytes(b"broken")
    panel = panels(world.theophilus)["queue"]
    assert (panel["blocks"], panel["failure"]) == ([], "queue_unread")
    [(text, error)] = world.message(("queue_item", DINNER))
    assert not error and "could not be read" in text
    assert [item["question"] for item in world.asked()] == [DINNER["question"]]
    assert world.file.with_name(f"{FILE_NAME}.broken-1").read_bytes() == \
        b"broken"
    [entry] = log_of(world, "work_queue.add")
    assert (entry.level, dict(entry.fields)) == ("warning", {
        "caller": "tool_server", "item": 1, "reason": "not_a_queue"})


def test_a_change_that_cannot_be_written_is_logged_with_the_reason(
        world, monkeypatch):
    world.message(("queue_item", DINNER))
    replaced = os.replace

    def full(source, target):
        if Path(target) == world.file:
            raise OSError(28, "No space left on device")
        replaced(source, target)
    monkeypatch.setattr(os, "replace", full)
    said = world.message(
        ("queue_item", MAP), ("queue_item", {**DINNER, "item": 1}),
        ("settle_item", {"item": 1, "outcome": "Booked."}))
    assert [error for _, error in said] == [True] * 3
    world.file.write_bytes(b"broken")
    [(_, error)] = world.message(("queue_item", MAP))
    assert error and world.file.read_bytes() == b"broken"
    kept = [entry for entry in log_of(world)
            if entry.component == "work_queue" and entry.name not in
            ("work_queue.unsettled", "work_queue.wait_again")][1:]
    why = {"caller": "tool_server", "reason": "cannot_write",
           "errno": "ENOSPC"}
    assert [(entry.name, entry.level, entry.outcome, dict(entry.fields))
            for entry in kept] == [
        ("work_queue.add", "error", "OSError", why),
        ("work_queue.change", "error", "OSError", {**why, "item": 1}),
        ("work_queue.settle", "error", "OSError", {**why, "item": 1}),
        ("work_queue.add", "error", "OSError", why)]


def test_a_hidden_panel_sends_the_agent_to_the_conversation(world):
    world.message(("queue_item", DINNER))
    show(world.theophilus, "queue", False)
    before = world.file.read_bytes()
    [(text, error)] = world.message(("queue_item", MAP))
    assert error and "Ask in the conversation." in text
    assert world.file.read_bytes() == before
    show(world.theophilus, "queue", True)
    [(_, error)] = world.message(("queue_item", MAP))
    assert error is False and len(world.asked()) == 2


PUSH = {"kind": "answer", "question": "May I run git push?",
        "recommendation": "Yes, run git push"}


@pytest.mark.parametrize("answered", [False, True],
                         ids=["recommended", "answered"])
def test_an_action_an_open_item_recommends_still_asks_for_permission(
        world, answered):
    item, sent = PUSH, {}
    push = {"tool_name": "Bash", "input": {"command": "git push"},
            "tool_use_id": "toolu_01LqzjPPNSAsbCsthYAnYwqM"}
    asking = [("queue_item", item)]
    if answered:
        # As the user answers it, in the words that it suggests.
        world.message(*asking)
        asking = []
        sent = {"text": f"> {item['question']}\n{item['recommendation']}",
                "quotes": [quoted(world.asked()[0])]}
    guardrails, waits = world.theophilus.guardrails, threading.Event()
    guardrails.watch(
        lambda event: waits.set() if isinstance(event, Waiting) else None)
    # One run puts the item in the queue, or is told that it is answered,
    # and then asks to do what it recommends, by the permission tool, as
    # Claude Code asks.
    reply = threading.Thread(target=world.message, args=(
        *asking, (PERMISSION_TOOL, push)), kwargs=sent)
    reply.start()
    assert waits.wait(10)
    assert [(each["suggestion"], each.get("answered", False))
            for each in world.asked()] == [(item["recommendation"], answered)]
    [asked] = request(world.theophilus, "GET", "/api/permissions")[1][
        "permissions"]
    assert (asked["tool"], asked["input"]) == ("Bash", push["input"])
    # What comes of it is the user's answer to the request alone.
    assert request(world.theophilus, "POST",
                   f"/api/permissions/{asked['id']}",
                   {"answer": "deny"})[0] == 200
    reply.join(20)
    *_, (text, _) = world.runner.said
    assert json.loads(text)["behavior"] == "deny"
    assert guardrails.grants() == ()


def test_every_member_of_the_queue_has_its_describer():
    table = TABLES["work_queue"]
    assert table.interface is WorkQueue and table.own
    assert members(WorkQueue) == sorted(table.members)
    assert "work_queue" in COMPONENTS and FIELDS["item"] == "int"


def test_the_log_keeps_an_items_number_and_what_was_done_and_no_word_of_it(
        world):
    world.message(("queue_item", DINNER), ("queue_item", MAP),
                  ("queue_item", {**DINNER, "item": 2}),
                  ("queue_item", {**DINNER, "item": 9}), ("read_queue", {}),
                  ("settle_item", {"item": 1, "outcome": "Quayside, then."}),
                  ("settle_item", {"item": 1, "outcome": "Quayside, then."}))
    panels(world.theophilus)
    kept = [entry for entry in log_of(world)
            if entry.component == "work_queue"]
    assert [(entry.name, entry.level, entry.outcome, dict(entry.fields))
            for entry in kept] == [
        (f"work_queue.{name}", level, outcome,
         {"caller": "tool_server", "item": item, **more})
        for name, level, outcome, item, more in (
            ("add", "info", "ok", 1, {}), ("add", "info", "ok", 2, {}),
            ("change", "info", "ok", 2, {}),
            ("change", "warning", "QueueRefused", 9, {"reason": "no_item"}),
            ("settle", "info", "ok", 1, {}),
            ("settle", "warning", "QueueRefused", 1, {"reason": "no_item"}))]
    # Each is the message's, whose turn it was.
    assert {entry.message_id for entry in kept} == {"m-1"}
    calls = [entry for entry in log_of(world, "request")
             if entry.component == "tool_server" and
             entry.fields.get("tool") in UNASKED]
    assert [entry.fields["result"] for entry in calls] == [
        "queued", "queued", "changed", "no_item", "read", "settled",
        "no_item"]
    logged = json.dumps([[entry.name, dict(entry.fields)]
                         for entry in log_of(world)], default=str)
    for word in ("Zanzibar", "quillmoss", "Tuesday", "early train",
                 "Quayside", "oltrarno"):
        assert word not in logged, word
