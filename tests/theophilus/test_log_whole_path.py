"""The log on the whole path: Theophilus wired on a temporary directory,
with a real memory and its real log, and a runner that stands in for Claude
Code, whose runs replay the shapes of recorded runs and, as Claude
Code does, call the Tool server's search tool and permission tool during a
message's run.

Never content: every path by which the text of a message, a reply, the
memory or a file, a name, a key or an error's message could reach a log
entry carries a sentinel of its own, and the log's file, its WAL and the
answers of both log routes, read as bytes, hold none of them, while the
masked command's program is there, so that the test cannot pass by
recording nothing. The streams with sentinels in them are written by hand
in the recordings' shape, since no recording holds them.

Correlation: what the Tool server's threads and Guardrails' raise during a
turn carries the message's ID; a request withdrawn after its turn ended
carries it; a message sent twice is listed with both its attempts. The
start, a start refused and the stop are recorded, and stopped is the last
entry; a log that cannot be opened stops nothing."""

import json
import os
import re
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from functools import partial
from pathlib import Path

import pytest

from api_server_support import parts
from fakes import FakeMemory
from first_words_support import WordsRefused
from log_support import eventually
from test_claude_code import events as recorded_events
from test_claude_code import lines, recorded, value
from test_composition import SOURCE, environment, placed, request
from test_composition_permissions import call
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.adapters.outbound.sqlite_log import SqliteLog
from theophilus.composition import Theophilus
from theophilus.ports.log import NAME_LENGTH, bounded
from theophilus.ports.memory import (
    MemoryUnavailable,
    NameTaken,
    Parties,
    Search,
    SearchRefused,
)
from theophilus.ports.provider import CallFailed, Unavailable
from theophilus.recording import Correlation, Recorder
from theophilus.use_cases.memory_task import memory_task
from theophilus.user_settings import UserSettings

# One sentinel for each path by which content could reach an entry.
S = {name: f"QZXW{name.upper()}Q" for name in (
    "text", "reply", "user", "agent", "content", "oldstring", "newstring",
    "description", "prompt", "query", "searched", "external", "stderr",
    "errors", "entity", "date", "words", "headers", "env", "answer",
    "result", "refused", "taken", "unavailable", "failure", "write")}
TOKEN = "QZXWTOKEN0123456789Q"
COMMAND = f"deploy --token {TOKEN} && git push origin"
MASKED = "deploy --token \ue000hidden\ue001 && git push origin"
# The masked command as JSON gives it, in the file and in the routes.
MASKED_JSON = json.dumps(MASKED)[1:-1].encode()
CONVERSATION = "00000000-0000-4000-8000-000000000001"
TIME = "2026-01-01T00:00:00.000Z"
CALLS = [("Bash", {"command": COMMAND, "description": S["description"]}),
         ("Write", {"file_path": "/workspace/plan.md",
                    "content": S["content"]}),
         ("Edit", {"file_path": "/workspace/plan.md",
                   "old_string": S["oldstring"],
                   "new_string": S["newstring"]}),
         ("WebFetch", {"url": f"https://example.com/fares?q={S['query']}",
                       "prompt": S["prompt"]}),
         ("WebSearch", {"query": S["searched"], "mode": "standard"}),
         ("mcp__fares__check", {"route": S["external"]})]


def event(kind, **given):
    return json.dumps({"type": kind, "session_id": CONVERSATION,
                       "parent_tool_use_id": None,
                       "uuid": "00000000-0000-4000-8000-000000000099",
                       **given})


def tool_use(number, name, input):
    return event("assistant", message={
        "model": "claude-haiku-5-5", "id": f"msg_written{number:02d}",
        "type": "message", "role": "assistant", "stop_reason": None,
        "content": [{"type": "tool_use", "id": f"toolu_written{number:02d}",
                     "name": name, "input": input}],
        "usage": {"input_tokens": 2, "output_tokens": 9}})


def tool_result(number):
    ident = f"toolu_written{number:02d}"
    return event("user", timestamp=TIME, message={"role": "user", "content": [
        {"tool_use_id": ident, "type": "tool_result",
         "content": S["result"], "is_error": False}]},
        tool_use_result={"stdout": S["result"]},
        tool_result_meta=[{"id": ident, "permission_decision": {
            "decision": "accept", "source": "user_temporary"}}])


def init():
    first = recorded_events(recorded("message-bash"))[0]
    first["tools"] = [*first["tools"], "mcp__fares__check"]
    return json.dumps(first)


def replied(text, *, errors=None):
    """The stream's end: the reply's text, streamed and whole, and the
    result, or a result that failed with errors."""
    if errors is not None:
        return [event("result", subtype="error_during_execution",
                      is_error=True, num_turns=1, errors=errors,
                      duration_ms=5, usage={"input_tokens": 1})]
    return [
        event("stream_event", event={"type": "content_block_start",
                                     "index": 0, "content_block": {
                                         "type": "text", "text": ""}}),
        event("stream_event", event={"type": "content_block_delta",
                                     "index": 0, "delta": {
                                         "type": "text_delta",
                                         "text": text}}),
        event("stream_event", event={"type": "message_delta",
                                     "delta": {"stop_reason": "end_turn"},
                                     "usage": {"input_tokens": 2,
                                               "output_tokens": 5}}),
        event("assistant", message={
            "model": "claude-haiku-5-5", "id": "msg_written99",
            "type": "message", "role": "assistant",
            "content": [{"type": "text", "text": text}],
            "usage": {"input_tokens": 2, "output_tokens": 5}}),
        event("result", subtype="success", is_error=False, num_turns=2,
              result=text, duration_ms=5, terminal_reason="completed",
              usage={"input_tokens": 4, "output_tokens": 14},
              modelUsage={"claude-haiku-5-5": {"contextWindow": 200000}},
              permission_denials=[])]


class Run:
    """One run: its lines, with what it does at the Tool server after its
    start, and its exit code and standard error."""

    def __init__(self, lines, code=0, errors="", after_start=None):
        self.lines = lines
        self.code = code
        self.stderr = errors
        self.after_start = after_start
        self.stopped = threading.Event()

    def output(self):
        for number, line in enumerate(self.lines):
            if self.stopped.is_set():
                return
            yield line
            if number == 0 and self.after_start is not None:
                self.after_start()

    def wait(self):
        return 143 if self.stopped.is_set() else self.code

    def errors(self):
        return self.stderr

    def stop(self, gently=False):
        self.stopped.set()


class Runner:
    """Gives each message's start the next run made, and each memory
    prompt's a replay of the background recording, its answer holding a
    sentinel. Each run made is given the run's arguments."""

    def __init__(self):
        self.made = []
        self.prompts = []

    def start(self, args, input, cwd):
        if any(arg.startswith("--json-schema=") for arg in args):
            self.prompts.append(input)
            recording = recorded("background")
            return Run([line.replace("Yellow", S["answer"])
                        for line in recording["stdout"]], recording["code"])
        return self.made.pop(0)(args)


def not_found(args):
    recording = recorded("message-resume-not-found")
    return Run(recording["stdout"], recording["code"], recording["stderr"])


def tools_of(args):
    url = json.loads(value(args, "--mcp-config"))["mcpServers"][
        "theophilus"]["url"]
    return url, value(args, "--permission-prompt-tool").removeprefix(
        "mcp__theophilus__")


def with_sentinels(args):
    """The run with a sentinel in every input and every result: after its
    start it searches the memory three ways, and sends two permission
    requests, waiting for each, as Claude Code does."""
    url, permission = tools_of(args)

    def after_start():
        for search in ({"entity": S["entity"]}, {"date": S["date"]},
                       {"words": S["words"]}):
            call(url, "search_memory", search)
        call(url, permission, {"tool_name": "Write", "input": {
            "file_path": "/workspace/plan.md", "content": S["write"]},
            "tool_use_id": "toolu_written02"})
        call(url, permission, {"tool_name": "Bash", "input": {
            "command": COMMAND, "description": S["description"]},
            "tool_use_id": "toolu_written01"})

    body = [init()]
    for number, (name, input) in enumerate(CALLS, 1):
        body += [tool_use(number, name, input), tool_result(number)]
    return Run(body + replied(S["reply"]), after_start=after_start)


def failing(args):
    return Run([init(), *replied("", errors=[f"API Error: 400 {S['errors']}"])],
               code=1, errors=f"{S['stderr']} at the end\n")


def answered(args):
    return Run([init(), *replied("Answered at last.")])


def leaving_a_request(args):
    """A run that sends a permission request and ends without waiting for
    it, so that its turn ends with the request still waiting."""
    url, permission = tools_of(args)
    sent = threading.Event()

    def after_start():
        threading.Thread(target=lambda: (sent.set(), call(
            url, permission, {"tool_name": "Read",
                              "input": {"file_path": "/etc/hosts"},
                              "tool_use_id": "toolu_left01"})),
            daemon=True).start()
        sent.wait(5)
        time.sleep(0.5)

    return Run([init(), *replied("Left it.")], after_start=after_start)


class Answering:
    """Answers every permission request waiting with Always allow, as the
    API server does, through Guardrails as it is given it, until
    stopped."""

    def __init__(self, theophilus):
        self.theophilus = theophilus
        self.done = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        given = self.theophilus.api.permissions
        while not self.done.wait(0.05):
            for waiting in given.waiting():
                try:
                    given.answer(waiting.id, "always")
                except Exception:
                    pass

    def stop(self):
        self.done.set()
        self.thread.join(5)


def entries(theophilus, **given):
    """Every entry the log holds, oldest first, read through the Log
    port."""
    found, before = [], None
    while True:
        page = theophilus.log.read(level="debug", limit=200, before=before,
                                   **given)
        found += page.entries
        before = page.before
        if before is None:
            return list(reversed(found))


def named(theophilus, component, name):
    return [kept.entry for kept in entries(theophilus)
            if (kept.entry.component, kept.entry.name) == (component, name)]


def http_bytes(theophilus, path):
    import http.client
    connection = http.client.HTTPConnection(*theophilus.api.address,
                                            timeout=20)
    connection.request("GET", path)
    data = connection.getresponse().read()
    connection.close()
    return data


def every_page(theophilus):
    """The answers of the log's route, page after page, as bytes."""
    found, before = [], None
    while True:
        raw = http_bytes(theophilus, "/api/log?level=debug&limit=200" +
                         (f"&before={before}" if before else ""))
        found.append(raw)
        before = json.loads(raw)["before"]
        if before is None:
            return b"".join(found)


@pytest.fixture
def world(tmp_path):
    """Theophilus with its own log, an MCP server entry whose headers and
    env hold sentinels, and the runner; stopped at the end."""
    config = placed(tmp_path, THEOPHILUS_LOG_DIR=str(tmp_path / "log"))
    config.settings_dir.mkdir(mode=0o700)
    UserSettings(config.settings_dir).save_mcp_servers([{
        "name": "fares", "type": "http", "url": "https://fares.example/mcp",
        "headers": {"Authorization": f"Bearer {S['headers']}"},
        "env": {"FARES_KEY": S["env"]}}])
    runner = WordsRefused(Runner())
    theophilus = Theophilus(config, runner=runner)
    theophilus.start()
    theophilus.runner = runner
    yield theophilus
    theophilus.stop()


def test_no_content_reaches_the_log_and_every_entry_is_tied_to_its_message(
        world, tmp_path):
    theophilus, runner = world, world.runner
    assert request(theophilus, "PUT", "/api/names",
                   {"agent": S["agent"], "user": S["user"]})[0] == 200
    answering = Answering(theophilus)
    runner.made += [not_found, with_sentinels]
    status, stream = request(theophilus, "POST", "/api/messages",
                             {"id": "m-1", "text": S["text"]})
    answering.stop()
    assert stream[-1][0] == "reply" and stream[-1][1]["text"] == S["reply"]

    # Sent twice: failed, then answered.
    runner.made += [failing]
    assert request(theophilus, "POST", "/api/messages",
                   {"id": "m-2", "text": "Again."})[1][-1][1]["error"] == \
        "call_failed"
    runner.made += [answered]
    assert request(theophilus, "POST", "/api/messages",
                   {"id": "m-2", "text": "Again."})[1][-1][0] == "reply"

    # A request left waiting as its turn ends.
    runner.made += [leaving_a_request]
    assert request(theophilus, "POST", "/api/messages",
                   {"id": "m-3", "text": "Leave it."})[1][-1][0] == "reply"

    # One memory task: the session wrapped up, and its first task run.
    assert request(theophilus, "POST", "/api/new-session", {})[0] == 200
    assert eventually(lambda: any(entry.fields.get("ran") for entry in
                                  named(theophilus, "memory_task", "ran")),
                      20)
    assert any(S["text"] in prompt for prompt in runner.prompts)
    assert eventually(lambda: named(theophilus, "guardrails", "withdrawn"))

    # What each message's entries are.
    first = [(kept.entry.component, kept.entry.name)
             for kept in theophilus.log.read_message("m-1")]
    for wanted in [("api_server", "request"), ("chat_turn", "began"),
                   ("user_settings", "user_settings.read"),
                   ("chat_turn", "memory.open_session"),
                   ("chat_turn", "memory.build_context"),
                   ("chat_turn", "memory.record_message"),

                   ("provider", "conversation_started"),
                   ("provider", "run_started"),
                   ("tool_server", "request"),
                   ("tool_server", "memory.retrieve"),
                   ("guardrails", "waiting"), ("guardrails", "settled"),
                   ("user_settings", "user_settings.add_grants"),
                   ("agent", "tool_called"), ("agent", "tool_returned"),
                   ("agent", "model_call"), ("provider", "run_ended"),
                   ("chat_turn", "provider.submit"), ("chat_turn", "ended")]:
        assert wanted in first, wanted
    retrieved = [kept.entry for kept in theophilus.log.read_message("m-1")
                 if kept.entry.name == "memory.retrieve"]
    assert [entry.fields.get("key") for entry in retrieved] == \
        ["entity", "date", "words"]
    assert all(entry.session for entry in retrieved)
    second = theophilus.log.read_message("m-2")
    # Its two beginnings, debug entries alike, are folded into one row.
    assert sum(kept.repeated for kept in second
               if kept.entry.name == "began") == 2
    assert [kept.entry.outcome for kept in second
            if kept.entry.name == "ended"] == ["CallFailed", "ok"]
    assert [kept.entry.fields["kind"] for kept in second
            if kept.entry.name == "request"] == ["call_failed", "reply"]
    [left] = named(theophilus, "guardrails", "withdrawn")
    assert (left.message_id, left.fields["reason"]) == ("m-3", "turn_ended")
    tasks = named(theophilus, "memory_task", "provider.background")
    assert tasks and all(entry.task is not None and
                         entry.message_id is None for entry in tasks)

    # Never content, in the file, its WAL and both routes, as bytes.
    raw = [every_page(theophilus),
           http_bytes(theophilus, "/api/log/messages/m-1"),
           http_bytes(theophilus, "/api/log/messages/m-2")]
    folder = tmp_path / "log"
    raw += [(folder / name).read_bytes() for name in ("log.db", "log.db-wal")
            if (folder / name).exists()]
    key = (tmp_path / "key" / "memory.key").read_text().strip().encode()
    for given in raw:
        for name, sentinel in S.items():
            assert sentinel.encode() not in given, name
        assert TOKEN.encode() not in given
        assert key not in given
    # Something was recorded: the masked command, with its program.
    assert MASKED_JSON in raw[0]
    assert MASKED_JSON in b"".join(raw[3:])


def test_a_refusal_of_the_memory_or_the_provider_is_kept_by_its_class(
        tmp_path):
    """The errors whose messages quote what was asked, raised with a
    sentinel each, through the proxies into the log's file."""
    class Refusing(FakeMemory):
        def retrieve(self, search):
            raise SearchRefused(f"date is {S['refused']}")

        def set_parties(self, parties):
            raise NameTaken(f"that name is held by another entity, "
                            f"{S['taken']}")

        def build_context(self, session):
            raise MemoryUnavailable(f"the memory's database failed: "
                                    f"{S['unavailable']}")

    class Failing:
        def submit(self, submission, on_text=None):
            raise CallFailed(f"Claude Code's call failed: {S['failure']}",
                             reason="failed", exit_code=1)

        def background(self, prompt, schema):
            raise Unavailable(f"Claude Code ended with exit code 1 before "
                              f"it started: {S['stderr']}",
                              reason="ended_before_start", exit_code=1)

    log = SqliteLog(tmp_path / "log.db", warn=lambda line: None)
    recorder = Recorder(log)
    memory = recorder.proxy(Refusing(), "tool_server", "memory")
    provider = recorder.proxy(Failing(), "chat_turn", "provider")
    for attempt in (lambda: memory.retrieve(Search(date=S["date"])),
                    lambda: memory.set_parties(Parties(S["agent"],
                                                       S["user"])),
                    lambda: memory.build_context("s-1"),
                    lambda: provider.submit(None),
                    lambda: provider.background(S["prompt"], {})):
        with pytest.raises(Exception):
            attempt()
    log.close(2)
    raw = (tmp_path / "log.db").read_bytes()
    for name, sentinel in S.items():
        assert sentinel.encode() not in raw, name
    with sqlite3.connect(tmp_path / "log.db") as db:
        kept = db.execute("SELECT name, outcome, fields FROM entries WHERE "
                          "component != 'log' ORDER BY id").fetchall()
    assert [(name, outcome) for name, outcome, _ in kept] == [
        ("memory.retrieve", "SearchRefused"),
        ("memory.set_parties", "NameTaken"),
        ("memory.build_context", "MemoryUnavailable"),
        ("provider.submit", "CallFailed"),
        ("provider.background", "Unavailable")]
    assert json.loads(kept[3][2]) == {"exit_code": 1, "reason": "failed"}


def test_an_unexpected_failure_is_kept_by_its_class_and_frames(tmp_path):
    log = SqliteLog(tmp_path / "log.db", warn=lambda line: None)

    def chat(text, conversation_id, *, on_text, recorded, stop):
        raise RuntimeError(f"{S['failure']} {S['text']}")

    server = ApiServer(chat=chat, naming=lambda parties: None,
                       names=lambda: Parties("Lark", "Ana"),
                       default_agent_name="Theo", open_session=lambda: None,
                       read_messages=lambda limit, before=None: (), port=0,
                       **parts(log=log))
    server.start()
    try:
        import http.client
        connection = http.client.HTTPConnection(*server.address, timeout=10)
        connection.request("POST", "/api/messages", body=json.dumps(
            {"id": "m-1", "text": S["text"]}),
            headers={"Content-Type": "application/json"})
        connection.getresponse().read()
        connection.close()
    finally:
        server.stop()
    assert log.idle(5)
    log.close(2)
    raw = (tmp_path / "log.db").read_bytes()
    for name, sentinel in S.items():
        assert sentinel.encode() not in raw, name
    with sqlite3.connect(tmp_path / "log.db") as db:
        [(fields,)] = db.execute("SELECT fields FROM entries WHERE "
                                 "name = 'failed'").fetchall()
    trace = json.loads(fields)["trace"]
    assert json.loads(fields)["error"] == "RuntimeError"
    assert re.fullmatch(r"(\S+\.py:\d+ in \S+\n?)+", trace)
    assert "raise" not in trace


# Correlation, at the Recorder.


def test_the_workers_entries_during_a_turn_carry_its_task_and_no_message(
        tmp_path):
    from fakes import FakeLog, FakeProvider
    from theophilus.ports.provider import Answer
    log = FakeLog()
    recorder = Recorder(log)
    held = Correlation(message_id="m-9", session="s-9")
    recorder._set_current(held)
    fake = FakeMemory()
    task = fake.add_task("Read")
    ran = recorder.memory_task(partial(
        memory_task, memory=recorder.proxy(fake, "memory_task", "memory"),
        provider=recorder.proxy(FakeProvider(answers=[Answer("{}")]),
                                "memory_task", "provider")))
    thread = threading.Thread(target=ran)
    thread.start()
    thread.join(5)
    assert log.entries
    assert all(entry.message_id is None for entry in log.entries)
    assert {entry.task for entry in log.entries} == {task}


# The start and the stop.


def test_the_start_and_the_stop_are_recorded_and_stopped_is_last(tmp_path):
    config = placed(tmp_path)
    theophilus = Theophilus(config, runner=Runner())
    theophilus.start()
    theophilus.stop()
    with sqlite3.connect(config.settings_dir / "log.db") as db:
        kept = db.execute("SELECT component, name, fields FROM entries "
                          "ORDER BY id").fetchall()
    names = [(component, name) for component, name, _ in kept]
    assert names[:4] == [("log", "opened"), ("theophilus", "starting"),
                         ("theophilus", "memory_key_made"),
                         ("theophilus", "conversation_key_made")]
    assert ("theophilus", "started") in names
    assert names[-2:] == [("theophilus", "memory.close"),
                          ("theophilus", "stopped")]
    started = json.loads(kept[names.index(("theophilus", "started"))][2])
    assert started["address"] == "127.0.0.1" and started["port"] > 0
    assert started["names_saved"] is False
    stopped = json.loads(kept[-1][2])
    assert stopped == {"in_time": True, "scheduler_stopped": True,
                       "worker_stopped": True}
    assert oct(os.stat(config.settings_dir / "log.db").st_mode & 0o777) == \
        "0o600"


def test_each_start_names_once_each_setting_it_does_not_know(tmp_path):
    config = placed(tmp_path)
    config.settings_dir.mkdir(mode=0o700)
    path = config.settings_dir / "settings.json"
    path.write_text(json.dumps({
        "version": 1, "names": None, "mcp_servers": [], "grants": [],
        "paced_bubbles": False, "theme": S["text"],
        "a key\x00 of words": {"held": S["text"]}, "long" * 100: 1}))
    before = path.read_bytes()
    for start in (1, 2):
        theophilus = Theophilus(config, runner=Runner())
        theophilus.start()
        assert request(theophilus, "GET", "/api/names")[0] == 200
        theophilus.stop()
        with sqlite3.connect(config.settings_dir / "log.db") as db:
            kept = db.execute(
                "SELECT component, level, fields FROM entries WHERE "
                "name = 'setting_unknown' ORDER BY id").fetchall()
        said = [json.loads(fields)["setting"] for _, _, fields in kept]
        assert said == start * ["theme", "a key\ufffd of words",
                                bounded("long" * 100, NAME_LENGTH)]
        assert {(component, level) for component, level, _ in kept} == \
            {("theophilus", 30)}
    assert S["text"].encode() not in \
        (config.settings_dir / "log.db").read_bytes()
    assert path.read_bytes() == before


def test_a_start_refused_is_recorded_by_its_class(tmp_path):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        config = placed(tmp_path, THEOPHILUS_PORT=str(taken.getsockname()[1]))
        theophilus = Theophilus(config, runner=Runner())
        with pytest.raises(OSError):
            theophilus.start()
        theophilus.stop()
    with sqlite3.connect(config.settings_dir / "log.db") as db:
        [(level, outcome, fields)] = db.execute(
            "SELECT level, outcome, fields FROM entries WHERE "
            "name = 'start_refused'").fetchall()
    assert (level, outcome) == (40, "OSError")
    assert json.loads(fields) == {"error": "OSError", "errno": "EADDRINUSE"}


def test_a_refusal_in_the_making_is_recorded_and_the_log_closed(tmp_path):
    config = placed(tmp_path)
    (tmp_path / "memory").mkdir(mode=0o700)
    (tmp_path / "memory" / "palace.db").write_bytes(b"")
    with pytest.raises(Exception, match="never given a new key"):
        Theophilus(config, runner=Runner())
    with sqlite3.connect(config.settings_dir / "log.db") as db:
        names = [name for (name,) in db.execute(
            "SELECT name FROM entries ORDER BY id")]
    assert names == ["opened", "starting", "start_refused"]


def test_a_log_that_cannot_be_opened_stops_nothing(tmp_path):
    (tmp_path / "not a folder").write_text("a file")
    config = placed(tmp_path,
                    THEOPHILUS_LOG_DIR=str(tmp_path / "not a folder" / "log"))
    theophilus = Theophilus(config, runner=Runner())
    theophilus.start()
    try:
        assert request(theophilus, "PUT", "/api/names",
                       {"agent": "Lark", "user": "Ana Lima"})[0] == 200
        assert request(theophilus, "GET", "/api/log") == (503, {
            "error": "log_unavailable",
            "message": "The log cannot be read now."})
        assert eventually(lambda: theophilus.log.dropped() > 5)
    finally:
        theophilus.stop()


def test_the_entry_point_records_the_signal_and_closes_the_log(tmp_path):
    given = {**os.environ, **environment(tmp_path),
             "THEOPHILUS_LOG_DIR": str(tmp_path / "log"),
             "PYTHONPATH": str(SOURCE),
             "THEOPHILUS_PROVIDER_COMMAND": str(tmp_path / "no-such-program")}
    process = subprocess.Popen([sys.executable, "-m", "theophilus"],
                               env=given, stderr=subprocess.PIPE, text=True)
    try:
        assert "listening" in process.stderr.readline()
        process.send_signal(signal.SIGTERM)
        assert process.wait(30) == 0
        said = process.stderr.read()
    finally:
        process.kill()
        process.wait()
        process.stderr.close()
    assert said.rstrip().endswith("theophilus: stopped")
    with sqlite3.connect(tmp_path / "log" / "log.db") as db:
        kept = db.execute("SELECT name, fields FROM entries "
                          "WHERE component = 'theophilus' ORDER BY id") \
            .fetchall()
    assert [name for name, _ in kept] == [
        "starting", "memory_key_made", "conversation_key_made",
        "usage_store.read", "files.clear_unfinished",
        "conversation.bring_level", "started", "stopping", "memory.close",
        "stopped"]
    assert json.loads(kept[5][1]) == {"created": True, "count": 0}
    assert json.loads(kept[7][1]) == {"signal": "SIGTERM"}
    assert not os.path.exists(tmp_path / "log" / "log.db-wal") or \
        os.path.getsize(tmp_path / "log" / "log.db-wal") == 0


def test_the_logs_directory_is_the_settings_unless_one_is_given(tmp_path):
    from theophilus.composition import configuration
    assert placed(tmp_path).log_directory == tmp_path / "settings"
    given = configuration({**environment(tmp_path),
                           "THEOPHILUS_LOG_DIR": "relative/log"})
    assert given.log_directory == Path(os.path.abspath("relative/log"))


def test_what_the_app_does_by_itself_during_a_turn_belongs_to_no_message(
        tmp_path):
    theophilus = Theophilus(placed(tmp_path), runner=Runner())
    theophilus.start()
    try:
        turn = Correlation(message_id="m-5", session="s-5")
        theophilus.recorder._set_current(turn)
        assert request(theophilus, "PUT", "/api/every-shell-command",
                       {"on": True})[0] == 200
        assert request(theophilus, "GET", "/api/grants")[0] == 200
        theophilus.recorder._clear_current(turn)
        settings = eventually(lambda: [
            entry for entry in named(theophilus, "user_settings",
                                     "user_settings.set_every_shell_command")
            + named(theophilus, "user_settings", "user_settings.read")
            if entry.fields.get("caller") == "guardrails"])
        assert settings and all(entry.message_id is None
                                for entry in settings)
    finally:
        theophilus.stop()


def test_a_memory_unavailable_is_kept_by_its_reasons_word(tmp_path):
    from fakes import FakeLog, FakeSecretStore
    from theophilus.adapters.outbound import mind_palace
    assert set(mind_palace._REASONS) == set(mind_palace._UNAVAILABLE)
    log = FakeLog()
    raw = mind_palace.MindPalaceMemory(tmp_path / "memory", FakeSecretStore())
    raw.close()
    memory = Recorder(log).proxy(raw, "chat_turn", "memory")
    with pytest.raises(MemoryUnavailable) as raised:
        memory.open_session()
    assert raised.value.reason == "closed"
    [entry] = log.entries
    assert (entry.outcome, entry.level, dict(entry.fields)) == \
        ("MemoryUnavailable", "error", {"reason": "closed"})
