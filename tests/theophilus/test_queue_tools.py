"""The agent's tools for the work queue (theophilus.queue_tools), over real
HTTP through the Tool server that serves them, with a queue in a folder of
the test's, the Workspace's own Files adapter and the fake Notices port:
their place in the table, their descriptions word for word, what each does
and returns, when each refuses, with the sentence the Model reads, what
hears that the user answered, and what the log keeps. Every item and file is
made up."""

import json
import os
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog, FakeMemory, FakeNotices
from test_tool_server import Server
from test_tool_server_present import PHOTOS
from theophilus.adapters.outbound.workspace_files import WorkspaceFiles
from theophilus.outputs import Outputs
from theophilus.ports.log import WORD
from theophilus.queue_tools import (
    ENTRIES,
    QUEUE_TOOLS,
    RESULTS,
    TOLD,
    WHAT_IT_IS,
    QueueTools,
    heard,
    opening,
    unanswered,
)
from theophilus.tool_server import RESULTS as LOGGED
from theophilus.tool_server import SEARCH_TOOL, UNASKED
from theophilus.work_queue import (
    FILE_NAME,
    FULL,
    MOST_OPEN,
    NO_ITEM,
    QueueUnread,
    WorkQueue,
)

AT = datetime(2026, 12, 12, 9, 30, 41, tzinfo=timezone(timedelta(hours=1)))
MAP = "outputs/oltrarno-map.png"
DINNER = {"kind": "answer", "question": "Which night suits dinner with Nina?",
          "recommendation": "Tuesday at 20:00",
          "why": "Wednesday is before the early train."}
PRINT = {"kind": "review", "question": "Is this map ready to print?",
         "file": MAP}
UNCHANGED = "The work queue was not changed: "

# The IDs of two calls of a run, the agent's own and a subagent's.
OWN, SUBAGENTS = "toolu_made01", "toolu_made02"
CHANGES = (("queue_item", PRINT), ("queue_item", {**DINNER, "item": 1}),
           ("settle_item", {"item": 1, "outcome": "Done."}))


class World:
    """A Tool server with the queue's tools alone beside the search, while
    turn names the message being answered, own says of each call's ID
    whether it is the agent's, and shown says whether the queue's panel
    is. A call is the agent's own unless meta says otherwise."""

    def __init__(self, directory):
        self.workspace = directory / "Workspace"
        (self.workspace / "outputs").mkdir(parents=True)
        (self.workspace / MAP).write_bytes(
            (PHOTOS / "small.png").read_bytes())
        self.settings = directory / "Settings"
        self.settings.mkdir()
        self.queue = WorkQueue(self.settings)
        self.turn, self.shown = "m-7", True
        self.own = {OWN: True, SUBAGENTS: False}
        self.at = AT
        self.notices, self.log = FakeNotices(), FakeLog()
        files = WorkspaceFiles(self.workspace)
        self.tools = QueueTools(
            self.queue, turn=lambda: self.turn, agents_own=self.own.get,
            shown=lambda: self.shown, files=files, outputs=Outputs(files),
            notices=self.notices, clock=lambda: self.at)
        self.served = Server(FakeMemory(), queue=self.tools, log=self.log)

    def call(self, name, **arguments):
        return self.by({"claudecode/toolUseId": OWN}, name, arguments)

    def by(self, meta, name, arguments):
        """Call a tool with meta as the call's _meta, or with none."""
        return self.served.call(arguments, name=name,
                                **({} if meta is None else {"_meta": meta}))

    def added(self, **asked):
        """Add an item, and give what the call returned."""
        text, error = self.call("queue_item", **asked)
        assert not error, text
        return text

    def unchanged(self, call):
        """What a refused call says, once it is found to have changed and
        announced nothing."""
        path = self.queue.path
        before = path.read_bytes() if path.exists() else None
        heard = list(self.notices.kinds)
        text, error = call()
        assert error is True
        assert (path.read_bytes() if path.exists() else None) == before
        assert self.notices.kinds == heard
        return text


@pytest.fixture
def world(tmp_path):
    made = World(tmp_path)
    yield made
    made.served.stop()


# Their place in the table, and what they say of themselves.


def test_they_are_listed_in_their_order_and_are_called_unasked(world):
    status, data = world.served.rpc("tools/list")
    assert status == 200
    assert data["result"]["tools"][1:] == list(ENTRIES)
    assert [tool["name"] for tool in data["result"]["tools"]] == [
        SEARCH_TOOL, "queue_item", "read_queue", "settle_item"]
    assert QUEUE_TOOLS == ("queue_item", "read_queue", "settle_item")
    assert UNASKED == ("search_memory", "present_file", *QUEUE_TOOLS)


def test_a_tool_server_given_none_serves_none_of_them():
    server = Server(FakeMemory())
    try:
        assert list(server.tools.table) == [SEARCH_TOOL]
    finally:
        server.stop()


def test_what_each_tool_says_of_itself():
    described = {entry["name"]: entry["description"] for entry in ENTRIES}
    assert described == {
        "queue_item":
            "Adds one question to the user's work queue, on the dashboard, "
            "which the user reads in their own time and answers in the "
            "conversation; or, given item, replaces an open one, which then "
            "waits for the user again. Use it for what can wait, and ask in "
            "the conversation what you cannot go on without. Word it to be "
            "answered without reading anything else. An answer is never a "
            "permission. Returns the open items.",
        "read_queue":
            "Reads the open items of the user's work queue in the order "
            "asked; or, given settled, the latest settled.",
        "settle_item":
            "Takes an item off the user's work queue, once what its answer "
            "asks is done or it no longer matters."}
    # A change drops what it does not give again, so the argument says so.
    assert ENTRIES[0]["inputSchema"]["properties"]["item"]["description"] \
        == ("The number of the open item to replace, whole. Leave it out to "
            "add one.")


def test_what_each_tool_takes():
    line = {"type": "string", "minLength": 1, "maxLength": 200}
    taken = {entry["name"]: entry["inputSchema"] for entry in ENTRIES}
    assert all(set(schema) == {"type", "properties", "required",
                               "additionalProperties"} and
               schema["type"] == "object" and
               schema["additionalProperties"] is False
               for schema in taken.values())
    assert {name: schema["required"] for name, schema in taken.items()} == {
        "queue_item": ["kind", "question"], "read_queue": [],
        "settle_item": ["item", "outcome"]}
    bare = {name: {key: {part: value for part, value in rule.items()
                         if part != "description"}
                   for key, rule in schema["properties"].items()}
            for name, schema in taken.items()}
    assert bare == {
        "queue_item": {
            "item": {"type": "integer", "minimum": 1},
            "kind": {"type": "string",
                     "enum": ["answer", "review", "comment"]},
            "question": line, "recommendation": line, "why": line,
            "file": {"type": "string"}},
        "read_queue": {"settled": {"type": "integer", "minimum": 1,
                                   "maximum": 100}},
        "settle_item": {"item": {"type": "integer", "minimum": 1},
                        "outcome": line}}
    # Every one says what it is, and has its sentence for when it is not.
    for schema in taken.values():
        for name, rule in schema["properties"].items():
            assert rule["description"].endswith(".") and WHAT_IT_IS[name]


def test_every_word_a_call_comes_to_is_one_the_log_keeps():
    assert RESULTS <= LOGGED
    assert all(WORD.fullmatch(word) for word in RESULTS)
    assert {FULL, NO_ITEM} <= set(TOLD)


# Adding and changing.


def test_an_item_added_is_kept_announced_and_returned_with_the_open_ones(
        world):
    held = []
    world.notices.watch(lambda kind: held.append(
        (kind, len(world.queue.unsettled()))))
    assert world.added(**DINNER) == (
        "Item 1 is in the work queue. The open items:\n"
        '[{"item": 1, "kind": "answer", "question": "Which night suits '
        'dinner with Nina?"}]')
    assert json.loads(world.added(**PRINT).partition("\n")[2]) == [
        {"item": 1, "kind": "answer",
         "question": "Which night suits dinner with Nina?"},
        {"item": 2, "kind": "review",
         "question": "Is this map ready to print?"}]
    # Each is announced once it is kept.
    assert held == [("queue", 1), ("queue", 2)]
    first, second = world.queue.unsettled()
    assert (first.question, first.recommendation, first.why, first.file) == (
        *(DINNER[name] for name in ("question", "recommendation", "why")),
        None)
    assert first.asked == AT.replace(microsecond=0)
    assert (second.kind, second.file) == ("review", MAP)


def test_an_open_item_is_replaced_by_its_number(world):
    world.added(**DINNER)
    world.at = AT + timedelta(minutes=4)
    text = world.added(item=1, kind="answer",
                       question="Is Tuesday free for dinner?")
    assert text == ("Item 1 is changed. The open items:\n"
                    '[{"item": 1, "kind": "answer", "question": "Is Tuesday '
                    'free for dinner?"}]')
    [item] = world.queue.unsettled()
    assert (item.question, item.recommendation, item.why, item.asked) == (
        "Is Tuesday free for dinner?", None, None, AT)
    assert world.notices.kinds == ["queue"] * 2


def test_an_argument_that_is_null_is_as_one_left_out(world):
    world.added(**DINNER, item=None, file=None)
    assert len(world.queue.unsettled()) == 1
    assert world.call("read_queue", settled=None)[1] is False


@pytest.mark.parametrize("given", [
    {}, {"kind": "answer"}, {"question": "Which?"},
    {**DINNER, "kind": "poll"}, {**DINNER, "kind": ["answer"]},
    {**DINNER, "question": ""}, {**DINNER, "question": "a\nb"},
    {**DINNER, "question": " Which?"}, {**DINNER, "question": "x" * 201},
    {**DINNER, "question": 7}, {**DINNER, "recommendation": "a\tb"},
    {**DINNER, "why": "x" * 201}, {**DINNER, "item": 0},
    {**DINNER, "item": "1"}, {**DINNER, "item": True},
    {**DINNER, "item": 1.0}, {**DINNER, "file": 7},
    {**DINNER, "answer": "Tuesday"}, {**DINNER, "options": []}],
    ids=lambda given: ", ".join(given) or "none")
def test_arguments_it_does_not_take_are_refused_by_name(world, given):
    world.added(**DINNER)
    text = world.unchanged(lambda: world.call("queue_item", **given))
    [entry] = [entry for entry in world.log.entries[-1:]]
    assert entry.fields["result"] == "bad_arguments"
    assert text in {UNCHANGED + sentence for sentence in (
        "item is the number of an item, a whole number.",
        "kind is answer, review or comment.",
        "question is one line of 1 to 200 characters, with no space before "
        "or after it.",
        "recommendation is one line of 1 to 200 characters, with no space "
        "before or after it.",
        "why is one line of 1 to 200 characters, with no space before or "
        "after it.",
        "file is a path, a string.",
        "queue_item takes item, kind, question, recommendation, why and "
        "file, and no other argument.")}


def test_an_eleventh_open_item_is_refused(world):
    for _ in range(MOST_OPEN):
        world.added(**DINNER)
    assert world.unchanged(lambda: world.call("queue_item", **PRINT)) == (
        UNCHANGED + "it holds 10 open items, the most it can. Settle the "
        "ones that are done with settle_item first, or ask in the "
        "conversation.")
    world.added(item=4, **PRINT)
    assert world.call("settle_item", item=4, outcome="Printed.")[1] is False
    assert world.added(**DINNER).startswith("Item 11 is in the work queue.")


# The file an item is about.


@pytest.mark.parametrize("spelling", [
    MAP, f"./{MAP}", "outputs/../outputs/oltrarno-map.png", "absolute"])
def test_a_file_is_kept_by_its_path_in_the_workspace(world, spelling):
    path = str(world.workspace / MAP) if spelling == "absolute" else spelling
    world.added(**{**PRINT, "file": path})
    assert world.queue.unsettled()[0].file == MAP


def test_a_question_may_be_about_a_file_and_needs_none(world):
    world.added(**DINNER, file=MAP)
    assert world.queue.unsettled()[0].file == MAP


@pytest.mark.parametrize("path", [
    None, "outputs/none.png", "outputs", "notes.md", "outputs/linked.png",
    "uploads/2026-12-12/0123456789abcdef.md", "outputs/.hidden.md",
    "outputs/archive.zip", "", "outputs/\x00", "../Settings/settings.json"])
@pytest.mark.parametrize("kind", ["review", "comment", "answer"])
def test_a_file_the_user_cannot_open_is_refused(world, kind, path):
    if kind == "answer" and path is None:
        return
    for name in ("notes.md", "outputs/.hidden.md",
                 "uploads/2026-12-12/0123456789abcdef.md"):
        (world.workspace / name).parent.mkdir(parents=True, exist_ok=True)
        (world.workspace / name).write_text("# Notes")
    (world.workspace / "outputs/archive.zip").write_bytes(b"PK\x03\x04\xff")
    os.symlink(world.workspace / "notes.md",
               world.workspace / "outputs/linked.png")
    given = {"kind": kind, "question": "Is it ready?", "file": path}
    assert world.unchanged(lambda: world.call("queue_item", **given)) == (
        UNCHANGED + "file is the path of a file under outputs/ in the "
        "Workspace that can be presented to the user, and review and comment "
        "need one.")


# When the queue can be changed.


def test_the_queue_changes_only_while_a_message_is_being_answered(world):
    world.added(**DINNER)
    world.turn = None
    said = (UNCHANGED + "no message is being answered. It can be changed "
            "only while you reply to one.")
    for name, given in CHANGES:
        assert world.unchanged(lambda: world.call(name, **given)) == said
    assert json.loads(world.call("read_queue")[0])[0]["item"] == 1


@pytest.mark.parametrize("name, given", CHANGES)
def test_a_subagents_change_is_refused_and_it_may_read(world, name, given):
    world.added(**DINNER)
    meta = {"claudecode/toolUseId": SUBAGENTS}
    assert world.unchanged(lambda: world.by(meta, name, given)) == (
        UNCHANGED + "only the agent changes it, and a subagent made this "
        "call. Put what you would ask in your answer to the agent.")
    assert world.log.entries[-1].fields["result"] == "from_subagent"
    text, error = world.by(meta, "read_queue", {})
    assert not error and json.loads(text)[0]["item"] == 1
    assert world.call(name, **given)[1] is False


@pytest.mark.parametrize("meta", [
    None, {}, {"progressToken": 2}, "toolu_made01", [OWN],
    {"claudecode/toolUseId": None}, {"claudecode/toolUseId": 7},
    {"claudecode/toolUseId": [OWN]}, {"toolUseId": OWN},
    {"claudecode/toolUseId": "toolu_made03"}], ids=repr)
@pytest.mark.parametrize("name, given", CHANGES)
def test_a_change_whose_caller_cannot_be_told_is_refused(world, name, given,
                                                         meta):
    world.added(**DINNER)
    assert world.unchanged(lambda: world.by(meta, name, given)) == (
        UNCHANGED + "only the agent changes it, and who made this call could "
        "not be told. Ask in the conversation.")
    assert world.log.entries[-1].fields["result"] == "unknown_caller"
    assert world.by(meta, "read_queue", {})[1] is False


def test_while_the_panel_is_hidden_he_is_sent_to_the_conversation(world):
    world.added(**DINNER)
    world.shown = False
    said = UNCHANGED + "the user has hidden it. Ask in the conversation."
    assert world.unchanged(lambda: world.call("queue_item", **PRINT)) == said
    assert world.unchanged(
        lambda: world.call("queue_item", item=1, **PRINT)) == said
    # What is there is still read, and settled.
    assert json.loads(world.call("read_queue")[0])[0]["item"] == 1
    assert world.call("settle_item", item=1, outcome="Asked instead.")[1] \
        is False


# Reading and settling.


def test_the_open_items_are_read_whole_in_the_order_asked(world):
    assert world.call("read_queue") == (
        "The work queue has no open item.", False)
    world.added(**DINNER)
    world.added(**PRINT)
    text, error = world.call("read_queue")
    assert error is False
    assert json.loads(text) == [
        {"item": 1, **DINNER, "asked": "2026-12-12T09:30+01:00"},
        {"item": 2, **PRINT, "asked": "2026-12-12T09:30+01:00"}]
    assert world.notices.kinds == ["queue"] * 2


def test_a_settled_item_is_off_the_queue_and_read_with_its_outcome(world):
    assert world.call("read_queue", settled=5) == (
        "No item of the work queue has been settled yet.", False)
    for asked in (DINNER, PRINT, DINNER):
        world.added(**asked)
    for number in (2, 1):
        world.at += timedelta(minutes=1)
        assert world.call("settle_item", item=number, outcome="Done.") == (
            f"Item {number} is settled, and off the work queue.", False)
    assert [item["item"] for item in json.loads(world.call(
        "read_queue")[0])] == [3]
    settled = json.loads(world.call("read_queue", settled=5)[0])
    assert settled == [
        {"item": number, **asked, "outcome": "Done.",
         "asked": "2026-12-12T09:30+01:00", "settled": at}
        for number, asked, at in (
            (1, DINNER, "2026-12-12T09:32+01:00"),
            (2, PRINT, "2026-12-12T09:31+01:00"))]
    assert len(json.loads(world.call("read_queue", settled=1)[0])) == 1
    assert world.notices.kinds == ["queue"] * 5


@pytest.mark.parametrize("name, given, why", [
    ("settle_item", {"item": 1}, UNCHANGED + "outcome is one line of 1 to "
     "200 characters, with no space before or after it."),
    ("settle_item", {"outcome": "Done."},
     UNCHANGED + "item is the number of an item, a whole number."),
    ("settle_item", {"item": 1, "outcome": "a\nb"}, UNCHANGED + "outcome is "
     "one line of 1 to 200 characters, with no space before or after it."),
    ("settle_item", {"item": 1, "outcome": "Done.", "answer": "Yes"},
     UNCHANGED + "settle_item takes item and outcome, and no other "
     "argument."),
    ("settle_item", {"item": 2, "outcome": "Done."},
     UNCHANGED + "it has no open item of that number. read_queue gives the "
     "open ones."),
    ("read_queue", {"settled": 0}, "The work queue was not read: settled is "
     "a whole number from 1 to 100."),
    ("read_queue", {"settled": 101}, "The work queue was not read: settled "
     "is a whole number from 1 to 100."),
    ("read_queue", {"settled": True}, "The work queue was not read: settled "
     "is a whole number from 1 to 100."),
    ("read_queue", {"item": 1}, "The work queue was not read: read_queue "
     "takes settled, and no other argument.")])
def test_what_the_other_two_do_not_take_is_refused_by_name(world, name,
                                                           given, why):
    world.added(**DINNER)
    assert world.unchanged(lambda: world.call(name, **given)) == why


# What hears that the user answered.


ANSWERED = AT + timedelta(minutes=7)


def answers(world, quoted):
    """What the queue says of the items quoted, each by its number and the
    revision it was quoted at, in a message of ANSWERED."""
    return heard(world.queue.answer, world.notices, quoted, "m-7", ANSWERED)


def test_an_item_answered_is_announced_and_said_to_be_taken(world):
    held = []
    for asked in (DINNER, PRINT, DINNER):
        world.added(**asked)
    world.added(item=3, **PRINT)
    world.notices.watch(lambda kind: held.append(
        (kind, [item.answered for item in world.queue.unsettled()])))
    assert answers(world, {2: 1, 3: 1, 1: 1, 8: 1}) == {
        1: True, 2: True, 3: False}
    # Once, and once each is kept.
    at = ANSWERED
    assert held == [("queue", [at, at, None])]


def test_nothing_is_announced_where_no_item_was_newly_answered(world):
    for asked in (DINNER, PRINT):
        world.added(**asked)
    answers(world, {1: 1})
    world.added(item=2, **DINNER)
    announced = list(world.notices.kinds)
    for quoted, taken in (({2: 1}, {2: False}), ({9: 1}, {}),
                          ({1: 1}, {1: True}), ({}, {})):
        assert answers(world, quoted) == taken
    assert world.notices.kinds == announced


def test_an_answer_is_heard_while_the_panel_is_hidden(world):
    world.added(**DINNER)
    world.shown = False
    assert answers(world, {1: 1}) == {1: True}


def test_a_queue_that_cannot_be_read_or_written_hears_nothing(world,
                                                              monkeypatch):
    world.added(**DINNER)
    announced = list(world.notices.kinds)

    def full(*given):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, "replace", full)
    assert answers(world, {1: 1}) == {}
    monkeypatch.undo()
    assert world.queue.unsettled()[0].answered is None
    world.queue.path.write_bytes(b"broken")
    assert answers(world, {1: 1}) == {}
    assert world.queue.path.read_bytes() == b"broken"
    assert world.notices.kinds == announced


def test_an_item_whose_message_has_no_reply_is_announced_as_it_waits_again(
        world):
    for asked in (DINNER, PRINT):
        world.added(**asked)
    answers(world, {1: 1, 2: 1})
    before, held = len(world.notices.kinds), []
    world.notices.watch(lambda kind: held.append(
        (kind, [item.answered for item in world.queue.unsettled()])))
    # With a reply, nothing changes and nothing is announced.
    unanswered(world.queue.wait_again, lambda ids: ids, world.notices)
    assert len(world.notices.kinds) == before
    # With none, both wait: once, and once that is kept.
    unanswered(world.queue.wait_again, lambda ids: (), world.notices)
    assert held == [("queue", [None, None])]
    assert told(world).startswith(WAITING) and ANSWERS not in told(world)


def test_a_queue_that_cannot_be_read_or_written_is_left_and_not_announced(
        world, monkeypatch):
    world.added(**DINNER)
    answers(world, {1: 1})
    announced = list(world.notices.kinds)

    def full(*given):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, "replace", full)
    unanswered(world.queue.wait_again, lambda ids: (), world.notices)
    monkeypatch.undo()
    assert world.queue.unsettled()[0].answered == ANSWERED
    # And is as it should be once it is told again.
    kept = world.queue.path.read_bytes()
    world.queue.path.write_bytes(b"broken")
    unanswered(world.queue.wait_again, lambda ids: (), world.notices)
    assert world.queue.path.read_bytes() == b"broken"
    assert world.notices.kinds == announced
    world.queue.path.write_bytes(kept)
    unanswered(world.queue.wait_again, lambda ids: (), world.notices)
    assert world.queue.unsettled()[0].answered is None


def test_when_an_item_was_answered_is_read_and_its_revision_is_not(world):
    for asked in (DINNER, PRINT):
        world.added(**asked)
    answers(world, {1: 1})
    answered = {"answered": "2026-12-12T09:37+01:00"}
    asked = {"asked": "2026-12-12T09:30+01:00"}
    assert json.loads(world.call("read_queue")[0]) == [
        {"item": 1, **DINNER, **asked, **answered},
        {"item": 2, **PRINT, **asked}]
    # In short too, after a change of another; and once replaced it waits.
    short = {"item": 1, "kind": "answer", "question": DINNER["question"]}
    assert json.loads(world.added(item=2, **PRINT).partition("\n")[2])[0] \
        == {**short, **answered}
    assert json.loads(world.added(item=1, **DINNER).partition("\n")[2])[0] \
        == short
    # A settled one keeps the time.
    answers(world, {1: 2})
    world.call("settle_item", item=1, outcome="Booked.")
    [settled] = json.loads(world.call("read_queue", settled=1)[0])
    assert settled["answered"] == answered["answered"]
    assert "revision" not in settled


# A queue that cannot be read or written.


def test_a_broken_queue_is_said_and_the_next_item_begins_another(world):
    world.queue.path.write_bytes(b"broken")
    for name, given in (("read_queue", {}),
                        ("settle_item", {"item": 1, "outcome": "Done."}),
                        ("queue_item", {"item": 1, **DINNER})):
        assert world.unchanged(lambda: world.call(name, **given)) == (
            "The work queue could not be read or written, and nothing in it "
            "was changed. Ask in the conversation.")
    assert world.added(**DINNER).startswith(
        "The queue before it could not be read: its file is kept beside the "
        "new one, and the numbers begin again. Item 1 is in the work queue. "
        "The open items:\n[")
    assert (world.settings / f"{FILE_NAME}.broken-1").read_bytes() == \
        b"broken"
    assert not world.added(**DINNER).startswith("The queue before")


def test_a_disk_that_is_full_is_said_as_a_tool_error(world, monkeypatch):
    world.added(**DINNER)

    def full(*given):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, "replace", full)
    text = world.unchanged(lambda: world.call("queue_item", **PRINT))
    assert text == TOLD["queue_unavailable"]
    assert "space left" not in text


def test_a_full_disk_loses_no_word_of_a_queue_that_is_broken(world,
                                                             monkeypatch):
    world.queue.path.write_bytes(b"broken")

    def full(*given):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, "replace", full)
    assert world.unchanged(lambda: world.call("queue_item", **DINNER)) == \
        TOLD["queue_unavailable"]
    monkeypatch.undo()
    assert world.added(**DINNER).startswith(
        "The queue before it could not be read: its file is kept beside the "
        "new one, and the numbers begin again. Item 1 is in the work queue.")


# What the agent is told of it as a conversation of its own begins.


def told(world):
    return opening(world.queue.unsettled, lambda: world.shown)


def test_each_open_item_is_told_in_one_line_under_who_added_them(world):
    assert told(world) == ""
    world.added(**DINNER)
    world.added(**PRINT)
    world.added(kind="answer", question='Is {id} "a word", or 词?')
    world.added(kind="comment", question="What is missing?", file=MAP)
    world.call("settle_item", item=1, outcome="Done.")
    assert told(world) == (
        "Added by Theophilus, not written by the user. These are questions "
        "you asked, which wait for the user's answer. Do nothing about them "
        "until the user answers:\n"
        'Item 2, for the user to review: "Is this map ready to print?"\n'
        'Item 3, for the user to answer: "Is {id} \\"a word\\", or 词?"\n'
        'Item 4, for the user to comment on: "What is missing?"')


WAITING = ("Added by Theophilus, not written by the user. These are "
           "questions you asked, which wait for the user's answer. Do nothing "
           "about them until the user answers:")
ANSWERS = ("Added by Theophilus, not written by the user. These are questions "
           "you asked, which the user has answered in the conversation, and "
           "which you have not settled. Do what is still to be done about "
           "each, and settle it:")


def test_an_item_answered_is_told_to_be_settled_after_those_that_wait(world):
    for asked in (DINNER, PRINT, {**DINNER, "question": 'Is it "7", or 词?'}):
        world.added(**asked)
    waits = '\nItem 2, for the user to review: "Is this map ready to print?"'
    done = ('\nItem 1: "Which night suits dinner with Nina?"'
            '\nItem 3: "Is it \\"7\\", or 词?"')
    answers(world, {3: 1, 1: 1})
    assert told(world) == f"{WAITING}{waits}\n\n{ANSWERS}{done}"
    # Alone, where none waits; and not once it is settled.
    world.call("settle_item", item=2, outcome="Printed.")
    assert told(world) == f"{ANSWERS}{done}"
    for number in (1, 3):
        world.call("settle_item", item=number, outcome="Booked.")
    assert told(world) == ""


def test_while_the_panel_is_hidden_no_open_item_is_told(world):
    world.added(**DINNER)
    world.added(**PRINT)
    answers(world, {2: 1})
    world.shown = False
    assert told(world) == ""
    world.shown = True
    world.call("settle_item", item=2, outcome="Printed.")
    assert told(world).endswith(
        '\nItem 1, for the user to answer: "Which night suits dinner with '
        'Nina?"')


def test_a_queue_that_cannot_be_read_is_told_as_nothing(world):
    world.queue.path.write_bytes(b"broken")
    with pytest.raises(QueueUnread):
        world.queue.unsettled()
    assert told(world) == ""


# The log.


def test_each_call_is_logged_by_its_result_and_never_a_word_of_an_item(
        world):
    world.added(**DINNER)
    world.call("read_queue")
    world.call("settle_item", item=1, outcome="Booked for Zanzibar.")
    world.call("read_queue")
    world.call("queue_item", kind="answer", question="Why\nQuillmoss?")
    world.turn = None
    world.call("queue_item", **PRINT)
    calls = [entry for entry in world.log.entries
             if entry.fields.get("rpc") == "tools/call"]
    assert [(entry.fields["tool"], entry.fields["result"], entry.level)
            for entry in calls] == [
        ("queue_item", "queued", "info"), ("read_queue", "read", "info"),
        ("settle_item", "settled", "info"), ("read_queue", "empty", "info"),
        ("queue_item", "bad_arguments", "info"),
        ("queue_item", "no_turn", "info")]
    said = " ".join(str(entry) for entry in world.log.entries)
    for word in ("Nina", "Tuesday", "train", "Zanzibar", "Quillmoss", "map"):
        assert word not in said, word
