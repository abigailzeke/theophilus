"""The reply's stream and the files presented in its turn, over real HTTP:
one "file" event for each file the board is given for the message being
answered, carrying the file object, its direction "presented", as it comes
and before the reply; none for another turn's; none once the Chat turn
has closed the turn's files, the file then reaching the reply through its
record alone; none after the reply; what the stream's watcher raises
recorded as a failure, and the reply sent all the same; and the "reply"
event as before, with no files."""

import http.client
import json
import socket
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

from functools import partial

from api_server_support import parts
from fakes import FakeMemory, FakeProvider
from test_api_server import events
from theophilus.adapters.inbound import api_server
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.conversation import file_shown
from theophilus.file_board import FileBoard
from theophilus.ports.memory import Attachment, Parties
from theophilus.ports.provider import Reply
from theophilus.use_cases.chat_turn import chat_turn

AT = datetime(2026, 12, 22, 9, 30, tzinfo=timezone(timedelta(hours=8)))
PLAN = Attachment("a1b2c3d4e5f60718", "presented", "outputs/plan.md",
                  "plan.md", "text/markdown", 41, AT, turn="m-1")
HILL = Attachment("0718f6e5d4c3b2a1", "presented", "outputs/hill.png",
                  "hill.png", "image/png", 2048, AT, turn="m-1", width=640,
                  height=400)
OTHER = Attachment("1122334455667788", "presented", "outputs/x.md", "x.md",
                   "text/markdown", 3, AT, turn="m-0")


class World:
    """An API server whose Chat turn says a word, then presents what
    presenting holds, as the Tool server would, through the board."""

    def __init__(self, board=None, presenting=()):
        self.board = board
        self.presenting = list(presenting)
        self.after = threading.Event()
        given = {} if board is None else {"board": board}
        self.server = ApiServer(
            chat=self.chat, naming=lambda parties: None, names=lambda: None,
            default_agent_name="Theo", open_session=lambda: None,
            read_messages=lambda limit, before=None: (), port=0,
            **parts(), **given)
        self.server.start()

    def chat(self, text, conversation_id, *, on_text, recorded, stop):
        on_text("Here is the plan.")
        for turn, attachment in self.presenting:
            self.server.board.publish(turn, attachment)
        return Reply("Here is the plan.", 900, 200000)

    def send(self, id="m-1", text="Plan the week."):
        connection = http.client.HTTPConnection(*self.server.address,
                                                timeout=10)
        connection.request("POST", "/api/messages",
                           body=json.dumps({"id": id, "text": text}),
                           headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        data = response.read().decode()
        connection.close()
        return data

    def stop(self):
        self.server.stop()


@pytest.fixture
def made():
    worlds = []

    def make(**given):
        world = World(**given)
        worlds.append(world)
        return world
    yield make
    for world in worlds:
        world.stop()


def test_each_file_presented_in_the_turn_is_one_file_event_before_the_reply(
        made):
    world = made(board=FileBoard(), presenting=[("m-1", PLAN),
                                                ("m-0", OTHER),
                                                ("m-1", HILL)])
    assert events(world.send()) == [
        ("text", {"text": "Here is the plan."}),
        ("file", file_shown(PLAN)),
        ("file", file_shown(HILL)),
        ("reply", {"text": "Here is the plan.", "context_tokens": 900,
                   "context_window": 200000, "ended": None})]


def test_a_file_event_is_the_file_object_exactly(made):
    world = made(board=FileBoard(), presenting=[("m-1", HILL)])
    stream = world.send()
    assert ('event: file\ndata: {"id": "0718f6e5d4c3b2a1", "name": '
            '"hill.png", "media_type": "image/png", "bytes": 2048, "width": '
            '640, "height": 400, "direction": "presented"}\n\n') in stream


def test_the_stream_watches_its_own_turn_and_stops_with_it(made):
    board = FileBoard()
    world = made(board=board, presenting=[("m-1", PLAN)])
    world.send()
    assert board._watchers == {}
    # A file presented once the reply is sent reaches no stream.
    board.publish("m-1", HILL)
    assert board._watchers == {}


def test_with_no_board_given_one_of_its_own_carries_nothing(made):
    world = made(presenting=[("m-1", PLAN)])
    assert isinstance(world.server.board, FileBoard)
    assert [event for event, _ in events(world.send())] == ["text", "file",
                                                             "reply"]
    plain = made()
    assert [event for event, _ in events(plain.send())] == ["text", "reply"]


def test_a_stream_whose_caller_has_gone_takes_its_files_and_ends(made):
    board = FileBoard()
    ended = threading.Event()

    class Slow(World):
        def chat(self, text, conversation_id, *, on_text, recorded, stop):
            gone.wait(5)
            for _ in range(50):
                self.server.board.publish(conversation_id, PLAN)
            ended.set()
            return Reply("Done.")

    gone = threading.Event()
    world = Slow(board=board)
    try:
        connection = socket.create_connection(world.server.address)
        body = json.dumps({"id": "m-1", "text": "Plan it."}).encode()
        connection.sendall(
            b"POST /api/messages HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n"
            b"Content-Type: application/json\r\nContent-Length: %d\r\n\r\n"
            % (world.server.address[1], len(body)) + body)
        connection.close()
        gone.set()
        assert ended.wait(10)
        assert world.server.wait_for_turn(10)
    finally:
        world.stop()


def test_a_file_presented_once_the_reply_is_written_reaches_it_by_its_record(
        made):
    board, memory = FileBoard(), FakeMemory()
    late = Attachment("5566778899aabbcc", "presented", "outputs/late.md",
                      "late.md", "text/markdown", 9, AT, turn="m-1")

    def written(turn):
        # The composition root closes the turn's files; then, before the
        # record, a file is presented, as a program of the agent's might.
        board.close(turn)
        board.publish(turn, memory.record_attachment(late))

    world = made(board=board)
    world.server.chat = partial(
        chat_turn, memory=memory, provider=FakeProvider([Reply(
            "Here.", 900, 200000)]), names=lambda: Parties("Lark", "Ana"),
        new_session=lambda: "s-1", clock=lambda: AT, written=written)
    sent = events(world.send())
    assert [event for event, _ in sent] == ["recorded", "text", "recorded",
                                            "reply"]
    [reply] = [message for message in memory.messages
               if message.sender == "agent"]
    assert reply.attachments == (late,)


def test_what_the_streams_watcher_raises_is_recorded_and_the_reply_sent(
        made):
    # A size that is not JSON: what the stream writes of it raises.
    broken = Attachment("99aabbccddeeff00", "presented", "outputs/x.md",
                        "x.md", "text/markdown", object(), AT, turn="m-1")
    world = made(board=FileBoard(), presenting=[("m-1", broken),
                                                ("m-1", PLAN)])
    sent = events(world.send())
    assert sent[1:] == [("file", file_shown(PLAN)), (
        "reply", {"text": "Here is the plan.", "context_tokens": 900,
                  "context_window": 200000, "ended": None})]
    failed = [entry for entry in world.server.log.entries
              if entry.name == "failed"]
    assert [(entry.component, entry.level, entry.fields["error"])
            for entry in failed] == [("api_server", "error", "TypeError")]


def test_a_stream_that_fails_to_begin_leaves_no_watcher_waiting(
        made, monkeypatch):
    def failing(self):
        raise RuntimeError("no thread for the keep-alive")

    monkeypatch.setattr(api_server._Events, "begin", failing)
    board = FileBoard()
    world = made(board=board, presenting=[("m-1", PLAN)])
    world.send()
    assert board._watchers == {} and world.server.answering is None
    for _ in range(100):
        if not any(thread.name == "file-board-watcher"
                   for thread in threading.enumerate()):
            break
        time.sleep(0.02)
    assert not any(thread.name == "file-board-watcher"
                   for thread in threading.enumerate())
