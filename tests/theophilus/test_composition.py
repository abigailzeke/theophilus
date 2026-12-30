"""The composition root and the entry point: where things are, from the
environment; the Memory key at the first start; the orchestrator's start
and its shutdown; and the whole path, with nothing faked but the Model.

The whole path is the composition root wired on a temporary directory, a
real memory with the key the first start makes, and the provider's adapter
replaying recordings of Claude Code through the fake runner of
test_claude_code.py. A message sent over HTTP comes back streamed, and both
messages are read back from the memory; then the same after a restart on
the same directory, which finds the open session, with the context bar's
numbers of its last reply read back from the log, and goes on with it.

The entry point runs as `python -m theophilus` in a process of its own,
with a provider's program that does not exist, so that no Claude Code is
ever started."""

import json
import os
import re
import secrets
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from clocks import FRIDAY, holding_memory, running_from
from first_words_support import WordsRefused
from message_time_support import without_time
from test_api_server import events, exchange
from test_claude_code import (
    WAITED_FOR,
    FakeRunner,
    conversation,
    recorded,
    value,
)
from theophilus.adapters.inbound.api_server import TOLD
from theophilus.adapters.outbound.child_process import ChildProcessRunner
from theophilus.composition import (
    MESSAGE_LIMITS,
    Configuration,
    StartRefused,
    Theophilus,
    configuration,
)
from theophilus.ports.memory import MemoryUnavailable, Message, Parties
from theophilus.user_settings import UserSettings

SOURCE = Path(__file__).resolve().parents[2] / "src"

FIRST = "Remember the made-up word quillmoss. Reply in one sentence."
SECOND = ("What was the made-up word, and in which town does the user live? "
          "Answer in one short sentence.")
FIRST_REPLY = ("The quillmoss drifted past the old map, quiet as the rain on "
               "Westbury's slate roofs.")
SECOND_REPLY = "The made-up word was quillmoss, and you live in Westbury."


def environment(root, **more):
    return {"THEOPHILUS_SETTINGS_DIR": str(root / "settings"),
            "THEOPHILUS_MEMORY_DIR": str(root / "memory"),
            "THEOPHILUS_MEMORY_KEY_FILE": str(root / "key" / "memory.key"),
            "THEOPHILUS_WORKSPACE": str(root / "workspace"),
            "THEOPHILUS_PORT": "0", **more}


def placed(root, **more):
    return configuration(environment(root, **more))


def request(theophilus, method, path, body=None):
    """Sends a request to the API server, and gives its status and its
    body, as JSON or as events."""
    import http.client
    connection = http.client.HTTPConnection(*theophilus.api.address,
                                            timeout=20)
    connection.request(method, path, body=None if body is None else
                       json.dumps(body),
                       headers={"Content-Type": "application/json"})
    response = connection.getresponse()
    data = response.read().decode()
    connection.close()
    if response.headers["Content-Type"].startswith("text/event-stream"):
        return response.status, events(data)
    return response.status, json.loads(data)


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


# Where things are.


def test_each_place_and_setting_is_read_from_its_variable(tmp_path):
    assert configuration({
        "THEOPHILUS_SETTINGS_DIR": str(tmp_path / "s"),
        "THEOPHILUS_MEMORY_DIR": str(tmp_path / "m"),
        "THEOPHILUS_MEMORY_KEY_FILE": str(tmp_path / "k" / "key"),
        "THEOPHILUS_WORKSPACE": str(tmp_path / "w"),
        "THEOPHILUS_ADDRESS": "127.0.0.2",
        "THEOPHILUS_PORT": "20480",
        "THEOPHILUS_PROVIDER_COMMAND":
            "docker exec -i 'a box' claude --max-turns 3",
        "THEOPHILUS_MODEL": "haiku",
        "THEOPHILUS_CONNECTORS": "off",
        "THEOPHILUS_MODULES": str(tmp_path / "modules.json"),
    }) == Configuration(
        tmp_path / "s", tmp_path / "m", tmp_path / "k" / "key",
        tmp_path / "w", "127.0.0.2", 20480,
        ("docker", "exec", "-i", "a box", "claude", "--max-turns", "3"),
        "haiku", False, modules=tmp_path / "modules.json")


def test_what_is_not_set_takes_its_default(tmp_path):
    given = environment(tmp_path)
    del given["THEOPHILUS_PORT"]
    config = configuration({**given, "THEOPHILUS_MODEL": ""})
    assert (config.address, config.port, config.provider_command,
            config.model, config.connectors, config.modules) == \
        ("127.0.0.1", 8642, ("claude",), None, True, None)


def test_a_relative_place_is_taken_from_the_working_directory(tmp_path,
                                                              monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = configuration({**environment(tmp_path),
                            "THEOPHILUS_WORKSPACE": "work"})
    assert config.workspace == Path(os.getcwd()) / "work"


@pytest.mark.parametrize("name", [
    "THEOPHILUS_SETTINGS_DIR", "THEOPHILUS_MEMORY_DIR",
    "THEOPHILUS_MEMORY_KEY_FILE", "THEOPHILUS_WORKSPACE"])
@pytest.mark.parametrize("missing", ["unset", "empty"])
def test_a_needed_variable_missing_stops_the_start_and_is_named(tmp_path,
                                                                name,
                                                                missing):
    given = environment(tmp_path)
    if missing == "unset":
        del given[name]
    else:
        given[name] = ""
    with pytest.raises(StartRefused, match=name):
        configuration(given)


@pytest.mark.parametrize("name, given", [
    ("THEOPHILUS_PORT", "eighty"), ("THEOPHILUS_PORT", "65536"),
    ("THEOPHILUS_PORT", "-1"), ("THEOPHILUS_PORT", "²"),
    ("THEOPHILUS_CONNECTORS", "yes"), ("THEOPHILUS_CONNECTORS", "On"),
    ("THEOPHILUS_PROVIDER_COMMAND", "claude 'unclosed"),
    ("THEOPHILUS_PROVIDER_COMMAND", "   ")])
def test_a_variable_that_cannot_be_read_stops_the_start(tmp_path, name,
                                                        given):
    with pytest.raises(StartRefused, match=name):
        configuration({**environment(tmp_path), name: given})


# The Memory key.


def test_the_first_start_makes_the_key_and_the_missing_directories(
        tmp_path):
    config = placed(tmp_path)
    Theophilus(config).stop()
    key = config.memory_key_file
    assert re.fullmatch(r"[0-9a-f]{64}", key.read_text())
    assert stat.S_IMODE(key.stat().st_mode) == 0o600
    for directory in (config.settings_dir, config.memory_dir,
                      key.parent, config.workspace):
        assert stat.S_IMODE(directory.stat().st_mode) == 0o700


def test_a_later_start_keeps_the_key(tmp_path, started):
    config = placed(tmp_path)
    started(config).stop()
    made = config.memory_key_file.read_text()
    started(config)
    assert config.memory_key_file.read_text() == made


def test_a_key_missing_beside_a_memory_database_refuses_the_start(
        tmp_path, started):
    config = placed(tmp_path)
    started(config).stop()
    config.memory_key_file.unlink()
    with pytest.raises(StartRefused, match="memory database"):
        Theophilus(config)
    assert not config.memory_key_file.exists()


def test_a_key_given_by_hand_opens_the_memory(tmp_path, started):
    config = placed(tmp_path)
    config.memory_key_file.parent.mkdir(mode=0o700)
    config.memory_key_file.write_text(secrets.token_hex(32))
    config.memory_key_file.chmod(0o600)
    made = config.memory_key_file.read_text()
    started(config)
    assert config.memory_key_file.read_text() == made


# The start and the shutdown.


class Spied:
    """Logs the calls of the operations named on the memory given."""

    def __init__(self, memory, names, log):
        for name in names:
            operation = getattr(memory, name)

            def logged(*arguments, operation=operation, name=name):
                log.append((name, *arguments))
                return operation(*arguments)
            setattr(memory, name, logged)


def test_the_start_gives_the_memory_the_saved_names_and_recovers_tasks(
        tmp_path):
    config = placed(tmp_path)
    config.settings_dir.mkdir(mode=0o700)
    UserSettings(config.settings_dir).save_names(Parties("Lark", "Ana Lima"))
    theophilus = Theophilus(config)
    log = []
    Spied(theophilus.memory, ["set_parties", "recover_tasks"], log)
    theophilus.start()
    theophilus.stop()
    assert log == [("set_parties", Parties("Lark", "Ana Lima")),
                   ("recover_tasks",)]


def test_with_no_names_saved_the_start_names_no_party(tmp_path):
    theophilus = Theophilus(placed(tmp_path))
    log = []
    Spied(theophilus.memory, ["set_parties", "recover_tasks"], log)
    theophilus.start()
    theophilus.stop()
    assert log == [("recover_tasks",)]


def test_the_pause_is_on_until_turned_off_and_a_restart_keeps_it(
        tmp_path, started):
    config = placed(tmp_path)
    theophilus = started(config)
    path = UserSettings(config.settings_dir).path
    assert request(theophilus, "GET", "/api/names")[1]["paced_bubbles"] is True
    assert not path.exists()
    assert request(theophilus, "PUT", "/api/paced-bubbles", {"on": False}) \
        == (200, {"paced_bubbles": False})
    assert json.loads(path.read_text())["paced_bubbles"] is False
    theophilus.stop()
    again = started(config)
    assert request(again, "GET", "/api/names")[1]["paced_bubbles"] is False


def test_a_memory_the_key_does_not_open_stops_the_start(tmp_path, started):
    config = placed(tmp_path)
    started(config).stop()
    config.memory_key_file.write_text(secrets.token_hex(32))
    theophilus = Theophilus(config)
    with pytest.raises(MemoryUnavailable):
        theophilus.start()
    theophilus.stop()


def test_stopping_twice_does_nothing_more(tmp_path):
    theophilus = Theophilus(placed(tmp_path))
    theophilus.start()
    theophilus.stop()
    began = time.monotonic()
    theophilus.stop()
    assert time.monotonic() - began < 1


def test_the_api_server_listens_where_it_is_placed(tmp_path, started):
    theophilus = started(placed(tmp_path, THEOPHILUS_ADDRESS="127.0.0.1"))
    host, port = theophilus.api.address
    assert host == "127.0.0.1" and port > 0


def test_shutdown_stops_the_run_in_flight_and_closes_the_memory(tmp_path):
    runner = WordsRefused(FakeRunner(recorded("message-resumed"), hold=True))
    theophilus = Theophilus(placed(tmp_path), runner=runner)
    theophilus.start()
    assert request(theophilus, "PUT", "/api/names",
                   {"agent": "Lark", "user": "Ana Lima"})[0] == 200
    answered = []
    sending = threading.Thread(target=lambda: answered.append(request(
        theophilus, "POST", "/api/messages", {"id": "m-1", "text": FIRST})))
    sending.start()
    for _ in range(200):
        if runner.runs:
            break
        time.sleep(0.05)
    address = theophilus.api.address
    theophilus.stop()
    sending.join(20)
    assert runner.runs[0].stopped.is_set()
    [(status, [(first, _), last])] = answered
    assert (status, first, last) == (200, "recorded", ("reply", {
        "text": "", "context_tokens": None, "context_window": None,
        "ended": "server_stopped"}))
    with pytest.raises(MemoryUnavailable):
        theophilus.memory.read_messages()
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(address, timeout=5)


def test_after_shutdown_no_run_is_started(tmp_path):
    runner = FakeRunner(recorded("message-resumed"))
    theophilus = Theophilus(placed(tmp_path), runner=runner)
    theophilus.runs.stop()
    with pytest.raises(OSError):
        theophilus.runs.start(["-p"], "", None)
    assert runner.starts == []
    theophilus.memory.close()


def test_a_run_that_has_ended_is_no_longer_in_flight(tmp_path):
    runner = FakeRunner(recorded("message-resumed"))
    theophilus = Theophilus(placed(tmp_path), runner=runner)
    run = theophilus.runs.start(["-p"], "", None)
    list(run.output())
    run.wait()
    theophilus.runs.stop()
    assert not runner.runs[0].stopped.is_set()
    theophilus.memory.close()


# The provider, as it is started.


def test_the_provider_has_the_tool_server_and_runs_in_the_workspace(
        tmp_path, started):
    config = placed(tmp_path, THEOPHILUS_MODEL="haiku",
                    THEOPHILUS_CONNECTORS="off")
    runner = WordsRefused(FakeRunner(recorded("message-resumed")))
    theophilus = started(config, runner=runner)
    assert theophilus.provider.limits == MESSAGE_LIMITS
    request(theophilus, "PUT", "/api/names",
            {"agent": "Lark", "user": "Ana Lima"})
    request(theophilus, "POST", "/api/messages", {"id": "m-1", "text": FIRST})
    [(args, given, cwd)] = runner.starts
    assert json.loads(value(args, "--mcp-config")) == {"mcpServers": {
        "theophilus": {"type": "http", "url": theophilus.tools.url,
                       "alwaysLoad": True,
                       "timeout": (MESSAGE_LIMITS.ceiling + 60) * 1000}}}
    assert value(args, "--permission-prompt-tool") == \
        "mcp__theophilus__approve"
    assert value(args, "--allowedTools") == "mcp__theophilus__search_memory"
    assert value(args, "--model") == "haiku"
    assert "--max-turns" not in args
    assert json.loads(value(args, "--settings")) == {
        "autoMemoryEnabled": False, "disableAllHooks": True,
        "autoCompactEnabled": False, "disableClaudeAiConnectors": True,
        **WAITED_FOR}
    assert (without_time(given), cwd) == (FIRST, str(config.workspace))


def test_the_mcp_server_list_is_read_from_the_settings(tmp_path, started):
    config = placed(tmp_path)
    config.settings_dir.mkdir(mode=0o700)
    settings = UserSettings(config.settings_dir)
    settings.save_names(Parties("Lark", "Ana Lima"))
    settings.save_mcp_servers([{"name": "fares", "type": "http",
                                "url": "https://fares.example/mcp"}])
    runner = FakeRunner(recorded("message-resumed"))
    theophilus = started(config, runner=runner)
    request(theophilus, "POST", "/api/messages", {"id": "m-1", "text": FIRST})
    [(args, _, _)] = runner.starts
    assert list(json.loads(value(args, "--mcp-config"))["mcpServers"]) == \
        ["fares", "theophilus"]
    assert "disableClaudeAiConnectors" not in value(args, "--settings")


# The whole path, with nothing faked but the Model.


def test_a_message_goes_in_and_its_reply_streams_out_both_recorded_and_go_on(
        tmp_path, started):
    config = placed(tmp_path)
    first_runner = WordsRefused(FakeRunner(
        recorded("message-resume-not-found"),
        recorded("message-slash-unmatched")))
    # Held far from the hour a day starts, so that the restart finds
    # the session open on whatever day and at whatever hour it runs.
    friday = running_from(FRIDAY)
    theophilus = started(config, runner=first_runner, held=friday)
    assert request(theophilus, "GET", "/api/names") == (200, {
        "confirmed": False, "agent": "Theo", "user": None, "photo": None,
        "paced_bubbles": True})
    assert request(theophilus, "POST", "/api/messages",
                   {"id": "m-1", "text": FIRST}) == \
        (200, [("error", {"error": "no_names", "message": TOLD["no_names"]})])
    assert request(theophilus, "PUT", "/api/names",
                   {"agent": "Lark", "user": "Ana Lima"}) == (200, {
                       "confirmed": True, "agent": "Lark",
                       "user": "Ana Lima", "photo": None,
                       "paced_bubbles": True})

    status, sent = request(theophilus, "POST", "/api/messages",
                           {"id": "m-1", "text": FIRST})
    assert status == 200
    first, *pieces, answered, (last, reply) = sent
    assert len(pieces) > 1
    assert "".join(data["text"] for _, data in pieces) == FIRST_REPLY
    assert last == "reply" and reply["text"] == FIRST_REPLY
    assert 0 < reply["context_tokens"] < reply["context_window"]

    status, read = request(theophilus, "GET", "/api/messages")
    session = read["session"]
    assert [(message["sender"], message["text"], message["id"])
            for message in read["messages"]] == \
        [("agent", FIRST_REPLY, None), ("user", FIRST, "m-1")]
    # The stream gave each message the time the conversation gives it.
    assert [answered, first] == [
        ("recorded", {"sender": message["sender"], "time": message["time"]})
        for message in read["messages"]]
    resume, new = (args for args, _, _ in first_runner.starts)
    assert value(resume, "--resume") == value(new, "--session-id") == \
        conversation(session)
    assert [(message.session, message.sender, message.text)
            for message in theophilus.memory.read_messages()] == \
        [(session, "agent", FIRST_REPLY), (session, "user", FIRST)]

    theophilus.stop()
    second_runner = FakeRunner(recorded("message-resumed"))
    restarted = started(config, runner=second_runner, held=friday)
    # The context bar's two numbers too, read back from the log.
    assert (read["context_tokens"], read["context_window"]) == \
        (reply["context_tokens"], reply["context_window"])
    assert request(restarted, "GET", "/api/messages") == (200, read)
    assert second_runner.starts == []
    assert request(restarted, "GET", "/api/names")[1]["confirmed"]

    status, sent = request(restarted, "POST", "/api/messages",
                           {"id": "m-2", "text": SECOND})
    assert sent[-1] == ("reply", {
        "text": SECOND_REPLY, "context_tokens": sent[-1][1]["context_tokens"],
        "context_window": sent[-1][1]["context_window"], "ended": None})
    [(args, given, _)] = second_runner.starts
    assert value(args, "--resume") == conversation(session)
    assert without_time(given) == SECOND
    status, again = request(restarted, "GET", "/api/messages")
    assert again["session"] == session
    assert [(message["sender"], message["text"])
            for message in again["messages"]] == \
        [("agent", SECOND_REPLY), ("user", SECOND), ("agent", FIRST_REPLY),
         ("user", FIRST)]
    assert all(isinstance(message, Message)
               for message in restarted.memory.read_messages())


def test_the_agent_is_told_when_each_message_was_taken_by_the_servers_clock(
        tmp_path, started):
    """A message sent again after a restart keeps its own time, which the
    memory holds, and nothing else that a run is given has any."""
    config = placed(tmp_path)
    first = datetime(2026, 12, 11, 23, 58, 59, tzinfo=timezone(timedelta(
        hours=1), "CET"))
    now = [first]
    failing = {**recorded("message-resumed"), "code": 1,
               "stdout": recorded("message-resumed")["stdout"][:1]}

    def sent(theophilus, ident, text):
        return request(theophilus, "POST", "/api/messages",
                       {"id": ident, "text": text})[1][-1][0]
    runner = WordsRefused(FakeRunner(failing))
    theophilus = started(config, runner=runner, held=lambda: now[0])
    request(theophilus, "PUT", "/api/names",
            {"agent": "Lark", "user": "Ana Lima"})
    assert sent(theophilus, "m-1", FIRST) == "error"
    theophilus.stop()
    now[0] += timedelta(minutes=3)
    again = FakeRunner(recorded("message-resumed"),
                       recorded("message-resumed"))
    theophilus = started(config, runner=again, held=lambda: now[0])
    assert sent(theophilus, "m-1", FIRST) == "reply"
    assert sent(theophilus, "m-2", SECOND) == "reply"
    told = "Added by Theophilus, not written by the user. The local time of " \
        "this message is"
    runs = [*runner.starts, *again.starts]
    # Straight after the words, whatever else is told of the first's failure.
    assert [given.split("\n\n")[:2] for _, given, _ in runs] == [
        *[[FIRST, f"{told} Friday 11 December 2026, 23:58, UTC+01:00."]] * 2,
        [SECOND, f"{told} Saturday 12 December 2026, 00:01, UTC+01:00."]]
    # The context is the session's own, the same to the byte for each.
    [context] = {arg for args, _, _ in runs for arg in args
                 if arg.startswith("--append-system-prompt=")}
    assert "Today, Friday 11 December 2026" in context
    assert "23:58" not in context and "00:01" not in context


# The entry point.


def run_entry_point(tmp_path, **more):
    """Starts `python -m theophilus` in a process of its own, and gives it
    once it listens, with its address. Its provider's program does not
    exist, unless more names one."""
    given = {**os.environ, "PYTHONPATH": str(SOURCE),
             "THEOPHILUS_PROVIDER_COMMAND": str(tmp_path / "no-such-program"),
             **environment(tmp_path, **more)}
    process = subprocess.Popen([sys.executable, "-m", "theophilus"],
                               env=given, stderr=subprocess.PIPE, text=True)
    line = process.stderr.readline()
    found = re.search(r"listening on http://([0-9.]+):([0-9]+)", line)
    assert found, line
    return process, (found.group(1), int(found.group(2)))


def http(address, method, path, body=None):
    import http.client
    connection = http.client.HTTPConnection(*address, timeout=20)
    connection.request(method, path, body=None if body is None else
                       json.dumps(body),
                       headers={"Content-Type": "application/json"})
    response = connection.getresponse()
    data = response.read().decode()
    connection.close()
    return response.status, data


@pytest.mark.parametrize("signal_number", [signal.SIGTERM, signal.SIGINT],
                         ids=["SIGTERM", "SIGINT"])
def test_the_entry_point_serves_until_a_signal_stops_it(tmp_path,
                                                        signal_number):
    process, address = run_entry_point(tmp_path)
    try:
        assert http(address, "PUT", "/api/names",
                    {"agent": "Lark", "user": "Ana Lima"})[0] == 200
        status, data = http(address, "POST", "/api/messages",
                            {"id": "m-1", "text": "Good morning."})
        [(first, _), last] = events(data)
        assert (status, first, last) == (200, "recorded", ("error", {
            "error": "provider_unavailable",
            "message": TOLD["provider_unavailable"]}))
        process.send_signal(signal_number)
        assert process.wait(20) == 0
        assert "theophilus: stopped" in process.stderr.read()
    finally:
        process.kill()
        process.wait()
        process.stderr.close()
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(address, timeout=5)


def test_the_entry_point_refuses_to_start_without_a_needed_place(tmp_path):
    given = {**os.environ, **environment(tmp_path),
             "PYTHONPATH": str(SOURCE)}
    del given["THEOPHILUS_WORKSPACE"]
    done = subprocess.run([sys.executable, "-m", "theophilus"], env=given,
                          capture_output=True, text=True, timeout=60)
    assert done.returncode == 0
    assert "THEOPHILUS_WORKSPACE is not set" in done.stderr


def test_the_entry_point_refuses_a_port_in_use(tmp_path):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        given = {**os.environ, **environment(tmp_path),
                 "THEOPHILUS_PORT": str(taken.getsockname()[1]),
                 "PYTHONPATH": str(SOURCE)}
        done = subprocess.run([sys.executable, "-m", "theophilus"],
                              env=given, capture_output=True, text=True,
                              timeout=60)
    assert done.returncode == 0
    assert "did not start" in done.stderr


def test_the_child_process_runner_is_made_from_the_command_line(tmp_path):
    theophilus = Theophilus(placed(
        tmp_path, THEOPHILUS_PROVIDER_COMMAND="docker exec -i box claude"))
    runner = theophilus.runs._runner
    assert isinstance(runner, ChildProcessRunner)
    assert runner.program == ("docker", "exec", "-i", "box", "claude")
    theophilus.memory.close()


# Who may speak to it.


def test_the_hosts_are_read_from_their_variable(tmp_path):
    assert placed(tmp_path, THEOPHILUS_HOSTS=" Theo.tail1234.ts.net, "
                  "localhost:8642,[::1]:9000,10.0.0.5 ").hosts == \
        ("theo.tail1234.ts.net", "localhost:8642", "[::1]:9000", "10.0.0.5")
    assert placed(tmp_path).hosts == ()
    assert placed(tmp_path, THEOPHILUS_HOSTS="").hosts == ()


@pytest.mark.parametrize("given", [
    "theo.example,,localhost", "http://theo.example", "theo.example:0",
    "theo.example:70000", "theo example", "-theo.example", "theo.example:",
    "theo.example/x", "[::1", "theo.example,"])
def test_a_host_list_that_cannot_be_read_stops_the_start(tmp_path, given):
    with pytest.raises(StartRefused, match="THEOPHILUS_HOSTS"):
        placed(tmp_path, THEOPHILUS_HOSTS=given)


def test_the_hosts_given_are_answered_and_others_refused(tmp_path, started):
    theophilus = started(placed(tmp_path,
                                THEOPHILUS_HOSTS="theo.tail1234.ts.net"))
    for host, status in [("theo.tail1234.ts.net", 200),
                         ("evil.example", 421)]:
        assert exchange(theophilus.api, "GET", "/api/names",
                        [("Host", host)])[0] == status


# The start.


def test_a_second_start_on_a_taken_port_fails_before_it_touches_the_memory(
        tmp_path, started):
    first = started(placed(tmp_path))
    port = first.api.address[1]
    second = Theophilus(placed(tmp_path, THEOPHILUS_PORT=str(port)))
    UserSettings(second.configuration.settings_dir).save_names(
        Parties("Lark", "Ana Lima"))
    log = []
    Spied(second.memory, ["set_parties", "recover_tasks"], log)
    with pytest.raises(OSError):
        second.start()
    second.stop()
    assert log == []


def test_every_directory_the_start_makes_is_its_owners_alone(tmp_path):
    root = tmp_path / "a"
    Theophilus(placed(tmp_path, THEOPHILUS_SETTINGS_DIR=str(
        root / "b" / "c" / "settings"))).stop()
    for made in (root, root / "b", root / "b" / "c",
                 root / "b" / "c" / "settings"):
        assert stat.S_IMODE(made.stat().st_mode) == 0o700, made


def test_a_directory_that_exists_is_left_as_it_is(tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir(mode=0o755)
    shared.chmod(0o755)
    Theophilus(placed(tmp_path, THEOPHILUS_WORKSPACE=str(shared))).stop()
    assert stat.S_IMODE(shared.stat().st_mode) == 0o755


# The shutdown.


class FinishesAfterStop:
    """A runner whose one run gives its first line, waits until it is
    stopped, and then still gives the rest of its reply and ends well, as
    a run that finishes what it was writing."""

    def __init__(self, recording):
        self.recording = recording
        self.started = threading.Event()
        self.stopped = threading.Event()

    def start(self, args, input, cwd):
        self.started.set()
        return self

    def output(self):
        lines = self.recording["stdout"]
        yield lines[0]
        assert self.stopped.wait(10)
        time.sleep(0.2)
        yield from lines[1:]

    def wait(self):
        return self.recording["code"]

    def errors(self):
        return ""

    def stop(self, gently=False):
        self.stopped.set()


def test_the_memory_is_closed_only_after_the_turn_in_flight_has_ended(
        tmp_path):
    config = placed(tmp_path)
    runner = WordsRefused(FinishesAfterStop(recorded("message-resumed")))
    theophilus = Theophilus(config, runner=runner)
    theophilus.start()
    request(theophilus, "PUT", "/api/names",
            {"agent": "Lark", "user": "Ana Lima"})
    answered = []
    sending = threading.Thread(target=lambda: answered.append(request(
        theophilus, "POST", "/api/messages", {"id": "m-1", "text": SECOND})))
    sending.start()
    assert runner.started.wait(10)
    theophilus.stop()
    sending.join(20)
    assert answered[0][1][-1] == ("reply", {
        "text": SECOND_REPLY,
        "context_tokens": answered[0][1][-1][1]["context_tokens"],
        "context_window": answered[0][1][-1][1]["context_window"],
        "ended": None})
    reopened = Theophilus(config, runner=FakeRunner())
    try:
        assert [(message.sender, message.text)
                for message in reopened.memory.read_messages()] == \
            [("agent", SECOND_REPLY), ("user", SECOND)]
    finally:
        reopened.memory.close()
