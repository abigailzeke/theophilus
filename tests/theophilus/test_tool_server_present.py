"""The Tool server's present tool, present_file, over real HTTP, with the
Workspace's own Files adapter over a folder of the test's, the fake memory
and a board that keeps what is published: its place in the table, what a
file presented becomes, the same path twice, and each refusal, with the one
sentence the Model reads for each, word for word."""

import io
import itertools
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from fakes import FakeLog, FakeMemory
from test_tool_server import Server
from theophilus.adapters.outbound.workspace_files import WorkspaceFiles
from theophilus.file_types import MIB
from test_workspace_files import SPELLINGS, spelled_alike
from theophilus.ports.files import UPLOADS, Opened, is_id
from theophilus.ports.memory import Attachment
from theophilus.tool_server import (
    PRESENT_DESCRIPTION,
    PRESENT_SCHEMA,
    PRESENT_RESULTS,
    PRESENT_TOOL,
    RESULTS,
    SEARCH_TOOL,
    UNASKED,
    ToolServer,
)

AT = datetime(2026, 12, 22, 9, 30, tzinfo=timezone(timedelta(hours=8)))
PHOTOS = Path(__file__).resolve().parent / "photos"
TURN = "m-7"
PLAN = b"# The week\n\n- Monday: the Uffizi at 8:15.\n"
PDF = b"%PDF-1.4\n1 0 obj\n<< >>\nendobj\n%%EOF\n"

# Each sentence, word for word, as the Model reads it.
SENTENCES = {
    "presented": "The file is presented: the user sees it with your reply, "
                 "and can open it.",
    "bad_arguments": "Nothing was presented: present_file takes one "
                     "argument, path, a string: the file's path, absolute or "
                     "relative to the Workspace.",
    "no_turn": "Nothing was presented: no message is being answered. A file "
               "can be presented only while you reply to one.",
    "from_subagent": "Nothing was presented: only the agent presents a file "
                     "to the user, and a subagent made this call. Give the "
                     "file's path to the agent in your answer.",
    "unknown_caller": "Nothing was presented: only the agent presents a file "
                      "to the user, and who made this call could not be "
                      "told. Give the file's path in your answer: to the "
                      "agent if you are a subagent, or else to the user.",
    "not_found": "Nothing was presented: the path is not a regular file "
                 "inside the Workspace. Symbolic links, folders and files "
                 "outside the Workspace cannot be presented.",
    "uploads": "Nothing was presented: files under uploads/ were sent by the "
               "user and cannot be presented back.",
    "bad_name": "Nothing was presented: the file's name is over 255 "
                "characters or contains a control character or a backslash.",
    "too_large": "Nothing was presented: the file is over 20 MiB, or a "
                 "picture over 8 MiB.",
    "too_many": "Nothing was presented: this reply already carries 10 files, "
                "the most a reply can carry.",
    "unsupported_type": "Nothing was presented: only JPEG, PNG and WebP "
                        "pictures, PDFs, and UTF-8 text without NUL bytes can "
                        "be presented.",
    "unreadable": "Nothing was presented: the picture could not be decoded; "
                  "it may be truncated or corrupt.",
    "too_many_pixels": "Nothing was presented: the picture has a side over "
                       "4,096 pixels.",
    "memory_unavailable": "Nothing was presented: the memory is unavailable.",
}


# The IDs of two calls of a run, the agent's own and a subagent's, and whose
# each is.
OWN, SUBAGENTS = "toolu_made01", "toolu_made02"
WHOSE = {OWN: True, SUBAGENTS: False}
META = {"claudecode/toolUseId": OWN}


class Board:
    """A file board that keeps what is published to it."""

    def __init__(self):
        self.published = []

    def publish(self, turn, attachment):
        self.published.append((turn, attachment))


class World:
    """A Tool server that presents files from a Workspace of the test's,
    while turn names the message being answered. A call is the agent's own
    unless meta, its _meta, says otherwise."""

    def __init__(self, directory):
        self.workspace = directory / "Workspace"
        (self.workspace / "outputs").mkdir(parents=True)
        self.memory = FakeMemory()
        self.board = Board()
        self.turn = TURN
        self.log = FakeLog()
        self.served = Server(self.memory, files=WorkspaceFiles(
            self.workspace), board=self.board, turn=lambda: self.turn,
            agents_own=WHOSE.get, clock=lambda: AT, log=self.log)

    def put(self, relative, data=PLAN):
        path = self.workspace / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def present(self, arguments, meta=META):
        if isinstance(arguments, (str, Path)):
            arguments = {"path": str(arguments)}
        return self.served.call(arguments, name=PRESENT_TOOL,
                                **({} if meta is None else {"_meta": meta}))

    def held(self):
        return self.memory.turn_attachments(TURN)


@pytest.fixture
def world(tmp_path):
    made = World(tmp_path)
    yield made
    made.served.stop()


def refused(world, kind):
    """That the last call gave kind's sentence as an error, and nothing
    was recorded or published."""
    return world.held() == () and world.board.published == []


# Its place in the table.


def test_it_is_listed_after_the_search_with_its_description_and_schema(
        world):
    status, data = world.served.rpc("tools/list")
    assert status == 200
    assert [tool["name"] for tool in data["result"]["tools"]] == [
        SEARCH_TOOL, PRESENT_TOOL]
    assert data["result"]["tools"][1] == {
        "name": "present_file", "description": PRESENT_DESCRIPTION,
        "inputSchema": PRESENT_SCHEMA}
    assert PRESENT_SCHEMA == {
        "type": "object",
        "properties": {"path": {"type": "string", "description":
                                "The file's path, absolute or relative to "
                                "the Workspace."}},
        "required": ["path"], "additionalProperties": False}
    assert PRESENT_DESCRIPTION == (
        "Shows the user a file you made, alongside the reply you are "
        "writing; it appears in the conversation, where the user can open "
        "it. path: the file's path, absolute or relative to the Workspace. "
        "Accepted: JPEG, PNG or WebP pictures (at most 8 MiB and 4,096 "
        "pixels a side), PDFs, and UTF-8 text such as Markdown or CSV, up to "
        "20 MiB, inside the Workspace and not under uploads/. A reply "
        "carries at most 10 files.")


def test_it_is_called_unasked_after_the_search():
    assert UNASKED[:2] == ("search_memory", "present_file")


def test_it_is_served_with_all_that_it_needs_or_not_at_all(tmp_path):
    needs = {"files": WorkspaceFiles(tmp_path), "board": Board(),
             "turn": lambda: TURN, "agents_own": WHOSE.get}
    for count in range(1, len(needs)):
        for given in itertools.combinations(needs, count):
            with pytest.raises(ValueError):
                ToolServer(FakeMemory(), **{name: needs[name]
                                            for name in given})
    alone = ToolServer(FakeMemory())
    try:
        assert list(alone.table) == [SEARCH_TOOL]
    finally:
        alone.stop()


def test_every_word_it_comes_to_is_a_result_the_log_keeps():
    assert set(PRESENT_RESULTS) <= RESULTS
    assert PRESENT_RESULTS == SENTENCES


# What a file presented becomes.


@pytest.mark.parametrize("given", ["absolute", "relative", "dotted"])
def test_a_file_is_recorded_for_the_turn_and_published_as_recorded(
        world, given):
    path = world.put("outputs/plan.md")
    arguments = {"absolute": str(path), "relative": "outputs/plan.md",
                 "dotted": "./outputs/../outputs/plan.md"}[given]
    assert world.present(arguments) == (SENTENCES["presented"], False)
    [held] = world.held()
    assert is_id(held.id)
    assert held == Attachment(held.id, "presented", "outputs/plan.md",
                              "plan.md", "text/markdown", len(PLAN), AT,
                              turn=TURN)
    assert world.board.published == [(TURN, held)]


def test_a_picture_carries_its_sides_and_a_pdf_and_text_their_types(world):
    world.put("outputs/small.png", (PHOTOS / "small.png").read_bytes())
    world.put("outputs/fares.pdf", PDF)
    world.put("notes/fares.csv", b"day,fare\nMonday,19.90\n")
    world.put("outputs/empty.txt", b"")
    for path in ("outputs/small.png", "outputs/fares.pdf", "notes/fares.csv",
                 "outputs/empty.txt"):
        assert world.present(path) == (SENTENCES["presented"], False)
    assert [(each.path, each.media_type, each.bytes, each.width, each.height)
            for each in world.held()] == [
        ("outputs/small.png", "image/png", 223, 9, 11),
        ("outputs/fares.pdf", "application/pdf", len(PDF), None, None),
        ("notes/fares.csv", "text/csv", 22, None, None),
        ("outputs/empty.txt", "text/plain", 0, None, None)]


def test_a_path_through_a_folder_linked_inside_is_its_real_path(world):
    world.put("outputs/2026/plan.md")
    os.symlink(world.workspace / "outputs" / "2026",
               world.workspace / "latest")
    assert world.present("latest/plan.md") == (SENTENCES["presented"], False)
    assert [each.path for each in world.held()] == ["outputs/2026/plan.md"]


def test_the_same_path_twice_is_the_row_first_made_published_once(world):
    path = world.put("outputs/plan.md")
    assert world.present("outputs/plan.md")[0] == SENTENCES["presented"]
    path.write_bytes(PLAN + b"- Tuesday: Pisa.\n")
    assert world.present(str(path)) == (SENTENCES["presented"], False)
    # Even bytes that would now be refused: the row stands as first made.
    path.write_bytes(b"PK\x03\x04\x00\xff")
    assert world.present("outputs/plan.md") == (SENTENCES["presented"],
                                                False)
    [held] = world.held()
    assert held.bytes == len(PLAN)
    assert world.board.published == [(TURN, held)]


# Its refusals, each with its sentence, recording and publishing nothing.


@pytest.mark.parametrize("arguments", [
    {}, {"path": ""}, {"path": None}, {"path": 7}, {"path": ["a"]},
    {"path": "outputs/plan.md", "name": "plan.md"}, {"file_path": "x"}],
    ids=["none", "empty", "null", "a number", "a list", "a key more",
         "another key"])
def test_arguments_but_one_path_are_refused(world, arguments):
    world.put("outputs/plan.md")
    assert world.present(arguments) == (SENTENCES["bad_arguments"], True)
    assert refused(world, "bad_arguments")


def test_a_call_while_no_message_is_answered_is_refused(world):
    world.put("outputs/plan.md")
    world.turn = None
    assert world.present("outputs/plan.md") == (SENTENCES["no_turn"], True)
    assert refused(world, "no_turn")


@pytest.mark.parametrize("case", ["missing", "a folder", "a link to a file",
                                  "outside, absolute", "outside, by ..",
                                  "a link out"])
def test_a_path_that_names_no_regular_file_inside_is_refused(
        world, tmp_path, case):
    world.put("outputs/plan.md")
    outside = tmp_path / "Settings.json"
    outside.write_bytes(b"{}")
    os.symlink(world.workspace / "outputs" / "plan.md",
               world.workspace / "outputs" / "linked.md")
    os.symlink(outside, world.workspace / "outputs" / "out.json")
    path = {"missing": "outputs/gone.md", "a folder": "outputs",
            "a link to a file": "outputs/linked.md",
            "outside, absolute": str(outside),
            "outside, by ..": "../Settings.json",
            "a link out": "outputs/out.json"}[case]
    assert world.present(path) == (SENTENCES["not_found"], True)
    assert refused(world, "not_found")


@pytest.mark.parametrize("path", ["uploads/2026-12-22/0123456789abcdef.jpg",
                                  "uploads/loose.md"])
def test_a_file_under_uploads_is_not_presented_back(world, path):
    world.put(path, (PHOTOS / "small.jpg").read_bytes())
    assert world.present(path) == (SENTENCES["uploads"], True)
    assert world.present(str(world.workspace / path)) == (
        SENTENCES["uploads"], True)
    assert refused(world, "uploads")


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_a_sent_file_by_another_spelling_of_uploads_is_not_presented_back(
        world, tmp_path, spelling):
    path = f"{UPLOADS}/2026-12-22/0123456789abcdef.jpg"
    world.put(path, (PHOTOS / "small.jpg").read_bytes())
    spelled_alike(world.workspace, spelling)
    other = path.replace(UPLOADS, spelling, 1)
    os.symlink(world.workspace, tmp_path / "Linked")
    for given in (other, str(world.workspace / other),
                  str(tmp_path / "Linked" / other),
                  str(tmp_path / "Linked" / path)):
        assert world.present(given) == (SENTENCES["uploads"], True), given
    assert refused(world, "uploads")


def test_a_file_named_uploads_beside_it_is_presented(world):
    world.put("uploads.md")
    assert world.present("uploads.md") == (SENTENCES["presented"], False)


@pytest.mark.parametrize("name", ["plan\x7f.md", "plan\x01.md",
                                  "plan\u0085.md", "plan\\week.md"],
                         ids=["DEL", "C0", "C1", "a backslash"])
def test_a_name_no_file_may_have_is_refused(world, name):
    world.put(f"outputs/{name}")
    assert world.present(f"outputs/{name}") == (SENTENCES["bad_name"], True)
    assert refused(world, "bad_name")


def test_a_file_over_twenty_mib_is_refused_before_it_is_read(world):
    path = world.put("outputs/big.pdf", PDF)
    with open(path, "r+b") as file:
        file.truncate(20 * MIB + 1)
    assert world.present("outputs/big.pdf") == (SENTENCES["too_large"], True)
    assert refused(world, "too_large")
    with open(path, "r+b") as file:
        file.truncate(20 * MIB)
    assert world.present("outputs/big.pdf") == (SENTENCES["presented"],
                                                False)
    assert [(each.media_type, each.bytes) for each in world.held()] == [
        ("application/pdf", 20 * MIB)]


class Unread(io.BytesIO):
    """A file's bytes that are never to be read."""

    def read(self, *given):
        raise AssertionError("a file over the limit was read")


class Large:
    """The Files port over one file, over 20 MiB by its size."""

    def resolve(self, path):
        return "outputs/big.pdf"

    def sent(self, path):
        return False

    def open(self, path):
        return Opened(Unread(), 20 * MIB + 1, 0)


def test_a_file_over_twenty_mib_by_its_size_is_never_read(tmp_path):
    served = Server(FakeMemory(), files=Large(), board=Board(),
                    turn=lambda: TURN, agents_own=WHOSE.get)
    try:
        assert served.call({"path": "outputs/big.pdf"}, name=PRESENT_TOOL,
                           _meta=META) == (SENTENCES["too_large"], True)
    finally:
        served.stop()


def test_a_picture_over_eight_mib_is_refused_as_too_large(world):
    head = (PHOTOS / "small.png").read_bytes()
    world.put("outputs/big.png", head + bytes(8 * MIB))
    assert world.present("outputs/big.png") == (SENTENCES["too_large"], True)
    assert refused(world, "too_large")


@pytest.mark.parametrize("data, kind", [
    (b"PK\x03\x04\x00\xff\xfe\x00", "unsupported_type"),
    (b"Monday\x00Tuesday", "unsupported_type"),
    (b"\xff\xfe not UTF-8", "unsupported_type"),
    ((PHOTOS / "small.png").read_bytes()[:100], "unreadable"),
    ((PHOTOS / "wide-4097.png").read_bytes(), "too_many_pixels"),
], ids=["a zip", "a NUL", "not UTF-8", "a picture cut short",
        "a side over 4,096"])
def test_a_file_its_bytes_refuse_is_refused_with_their_kind(world, data,
                                                            kind):
    world.put("outputs/made.txt" if kind == "unsupported_type"
              else "outputs/made.png", data)
    path = "outputs/made.txt" if kind == "unsupported_type" \
        else "outputs/made.png"
    assert world.present(path) == (SENTENCES[kind], True)
    assert refused(world, kind)


def test_an_eleventh_file_in_a_turn_is_refused_and_one_of_the_ten_is_not(
        world):
    for number in range(1, 11):
        world.put(f"outputs/note-{number}.md")
        assert world.present(f"outputs/note-{number}.md")[1] is False
    world.put("outputs/note-11.md")
    assert world.present("outputs/note-11.md") == (SENTENCES["too_many"],
                                                   True)
    assert len(world.held()) == 10 and len(world.board.published) == 10
    assert world.present("outputs/note-3.md") == (SENTENCES["presented"],
                                                  False)
    assert len(world.held()) == 10 and len(world.board.published) == 10
    # Another turn counts its own.
    world.turn = "m-8"
    assert world.present("outputs/note-11.md")[1] is False


@pytest.mark.parametrize("meta, kind", [
    ({"claudecode/toolUseId": SUBAGENTS}, "from_subagent"),
    (None, "unknown_caller"), ({}, "unknown_caller"),
    ({"claudecode/toolUseId": "toolu_made03"}, "unknown_caller"),
    ({"claudecode/toolUseId": [OWN]}, "unknown_caller"),
    (OWN, "unknown_caller")], ids=repr)
def test_a_call_that_is_not_the_agents_own_is_refused(world, meta, kind):
    world.put("outputs/plan.md")
    for path in ("outputs/plan.md", "outputs/gone.md"):
        assert world.present(path, meta) == (SENTENCES[kind], True)
        assert world.log.entries[-1].fields["result"] == kind
    assert refused(world, kind)
    assert world.present("outputs/plan.md")[1] is False
    # With no message being answered, it is told that first.
    world.turn = None
    assert world.present("outputs/plan.md", meta) == (SENTENCES["no_turn"],
                                                      True)


class SlowToRecord(FakeMemory):
    """The fake memory, slow to record an attachment, so that two calls
    that were not held apart would both count the files before either
    recorded."""

    def record_attachment(self, attachment):
        time.sleep(0.2)
        return super().record_attachment(attachment)


def test_two_calls_at_once_with_nine_held_make_ten_published_in_order(
        tmp_path):
    workspace = tmp_path / "Workspace"
    (workspace / "outputs").mkdir(parents=True)
    for number in range(1, 12):
        (workspace / "outputs" / f"note-{number}.md").write_bytes(PLAN)
    memory, board = SlowToRecord(), Board()
    served = Server(memory, files=WorkspaceFiles(workspace), board=board,
                    turn=lambda: TURN, agents_own=WHOSE.get)
    try:
        for number in range(1, 10):
            served.call({"path": f"outputs/note-{number}.md"},
                        name=PRESENT_TOOL, _meta=META)
        said = []
        calls = [threading.Thread(target=lambda number=number: said.append(
            served.call({"path": f"outputs/note-{number}.md"},
                        name=PRESENT_TOOL, _meta=META)))
            for number in (10, 11)]
        for call in calls:
            call.start()
        for call in calls:
            call.join(10)
        assert sorted(said) == sorted([(SENTENCES["presented"], False),
                                       (SENTENCES["too_many"], True)])
        held = memory.turn_attachments(TURN)
        assert len(held) == 10
        assert [attachment for _, attachment in board.published] == \
            list(held)
    finally:
        served.stop()


def test_a_memory_unavailable_is_refused_in_words_of_its_own(world):
    world.put("outputs/plan.md")
    world.memory.closed = True
    assert world.present("outputs/plan.md") == (
        SENTENCES["memory_unavailable"], True)
    assert world.board.published == []


# The log.


def test_each_call_is_logged_by_its_result_and_never_its_path(world):
    world.put("outputs/plan.md")
    world.present("outputs/plan.md")
    world.present("outputs/gone.md")
    world.turn = None
    world.present("outputs/plan.md")
    calls = [entry for entry in world.log.entries
             if entry.fields.get("rpc") == "tools/call"]
    assert [(entry.fields["tool"], entry.fields["result"], entry.level)
            for entry in calls] == [
        (PRESENT_TOOL, "presented", "info"), (PRESENT_TOOL, "not_found",
                                              "info"),
        (PRESENT_TOOL, "no_turn", "info")]
    assert not any("plan" in str(entry) or "gone" in str(entry)
                   for entry in world.log.entries)
