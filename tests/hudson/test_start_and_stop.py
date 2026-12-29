"""How the service starts and stops, and the command check, each as a process
of its own."""

import asyncio
import json
import signal
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from hudson import composition
from hudson.folder import Folder
from hudson.inbound.check import NoAnswer, found
from hudson.ports.store import FAILED, FILE_MISSING, IN_USE, REASONS
from support import (
    AGENT_KEY,
    EDIT,
    PATIENCE,
    READ,
    Host,
    Listening,
    drawn,
    headers,
    message,
    send,
    sent_and_left,
    until,
)
from test_operations import MadeUp
from test_store import UNWRITTEN, WRONG, moved


def not_started(done):
    """Why a start did not come to be, by the one line it wrote."""
    assert done.stdout == b""
    [line] = done.stderr.splitlines()
    told = json.loads(line)
    assert told["kind"] == "not_started"
    return told["facts"]["why"]


def test_a_start_and_a_stop_are_told_in_the_log(service):
    service.start()
    assert service.folder.stat().st_mode & 0o777 == 0o700
    assert service.end() == 0
    kinds = [line["kind"] for line in service.lines()]
    assert kinds == ["started", "store_opened", "stopped"]
    assert service.lines("started") == [{
        "release": composition.release(), "address": "127.0.0.1",
        "port": service.port}]
    assert all(set(line) == {"time", "kind", "facts"} and
               line["time"].endswith("+00:00") for line in service.lines())


@pytest.mark.parametrize("how", [signal.SIGINT, signal.SIGTERM])
@pytest.mark.parametrize("given", [signal.SIG_DFL, signal.SIG_IGN])
def test_an_interrupt_and_a_stop_end_it(service, how, given):
    """Also where whatever started it ignores the two, as a shell has a job
    in its background ignore an interrupt."""
    was = signal.signal(how, given)
    try:
        service.start()
    finally:
        signal.signal(how, was)
    assert service.end(how) == 0
    assert service.lines("stopped") == [{}]


def test_a_stop_that_comes_as_it_starts_is_met(service):
    """From its first line on, in which its store is not yet open."""
    for _ in range(5):
        service.start(opened=False)
        assert service.end() == 0
        assert service.lines()[-1]["kind"] == "stopped"


def test_two_services_on_one_folder(service):
    agent = service.start().agent
    done = service.run("serve", HUDSON_PORT="0")
    assert done.returncode == 1
    assert "running on this folder already" in not_started(done)
    agent.call(EDIT, {"add": "x"})
    # The lock goes with the process, however that ends.
    service.end(signal.SIGKILL)
    assert service.start().agent.call(READ)["text"] == "x"


def test_a_port_that_is_taken(service):
    with socket.create_server(("127.0.0.1", 0)) as listening:
        port = listening.getsockname()[1]
        done = service.run("serve", HUDSON_PORT=str(port))
    assert done.returncode == 1
    why = not_started(done)
    assert f"port {port}" in why and "in use" in why
    assert not service.store.exists()


def test_a_folder_that_others_can_reach(service):
    service.folder.mkdir()
    service.folder.chmod(0o755)
    done = service.run("serve")
    assert done.returncode == 1 and "chmod 700" in not_started(done)
    assert list(service.folder.iterdir()) == []


def test_an_agents_key_that_is_refused(service):
    service.start()
    service.end()
    key = service.folder / "clients" / "agent.key"
    key.write_text("a secret word")
    done = service.run("serve")
    why = not_started(done)
    assert done.returncode == 1 and str(key) in why and "secret" not in why
    assert key.read_text() == "a secret word"
    key.unlink()
    assert service.start().agent.call(READ)["revision"] == 0


# The host's key.

A_DAY = "2026-12-26"


def test_a_start_makes_a_key_for_each_client(service):
    service.start()
    assert service.key != service.host_key
    for path in (service.folder / "clients").iterdir():
        assert path.stat().st_mode & 0o777 == 0o600
    assert {path.name for path in (service.folder / "clients").iterdir()} == {
        "agent.key", "host.key"}
    keys = service.key, service.host_key
    [panel] = service.host.panels()
    assert service.host.read(panel, A_DAY) == []
    service.end()
    assert (service.start().key, service.host_key) == keys
    assert not service.lines("host_key_refused")


def opens(service, key):
    """What a request with a key is answered, by its status."""
    asked = message("server/discover")
    return send(service.port, headers(service.port, asked, key),
                json.dumps(asked).encode())[0]


def looped(path):
    path.unlink()
    path.symlink_to(path)


@pytest.mark.parametrize("wrong, says", [
    (lambda key: key.write_text("a secret word"), "does not hold a key"),
    (lambda key: key.write_text(""), "does not hold a key"),
    (lambda key: key.chmod(0o644), "accounts other than its owner"),
    (lambda key: key.chmod(0o200), "cannot be read"),
    (lambda key: (key.unlink(), key.mkdir(0o700)), "is not a regular file"),
    (looped, "ymbolic link"),
    (lambda key: key.write_text(key.with_name("agent.key").read_text()),
     "the agent's own")])
def test_a_hosts_key_that_is_refused_leaves_the_agent_its_operations(
        service, wrong, says):
    """And the host 401, until it is put right and the service started
    again. The log says which file it is, and nothing that it holds."""
    service.start().agent.call(EDIT, {"add": "x"})
    was, path = service.host_key, service.folder / "clients" / "host.key"
    service.end()
    wrong(path)
    held = path.read_text() if path.is_file() and says != "cannot be read" \
        else None
    agent = service.start().agent
    [refused] = service.lines("host_key_refused")
    assert set(refused) == {"why"} and says in refused["why"]
    assert refused["why"].startswith(f"{path}: ")
    assert "secret" not in refused["why"]
    assert not any(key in refused["why"] for key in (was, service.key))
    assert agent.call(READ)["text"] == "x"
    assert opens(service, was) == 401
    # The agent's own key opens what is the agent's, and no panel.
    with pytest.raises(Exception, match="Method not found"):
        Host(service.port, service.key).panels()
    assert service.end() == 0
    # It is left as it is.
    assert held is None or path.read_text() == held
    path.rmdir() if path.is_dir() else path.unlink()
    path.write_text(was)
    path.chmod(0o600)
    assert service.start().host.panels()
    assert not service.lines("host_key_refused")


@pytest.mark.parametrize("client", ["agent", "host"])
def test_a_clients_key_that_is_gone_is_made_anew_and_may_be_put_back(
        service, client):
    """Each at a start, by the file as it is there then, and the other
    client's stays as it was."""
    service.start()
    path, other = (service.folder / "clients" / f"{name}.key" for name in (
        client, {"agent": "host", "host": "agent"}[client]))
    was, others = path.read_text(), other.read_text()
    path.rename(path.with_name("away"))
    assert opens(service, was) == 200
    service.end()
    service.start()
    new = path.read_text()
    assert [opens(service, key) for key in (was, new, others)] == [
        401, 200, 200]
    service.end()
    path.with_name("away").rename(path)
    service.start()
    assert [opens(service, key) for key in (was, new, others)] == [
        200, 401, 200]
    assert (path.read_text(), other.read_text()) == (was, others)
    assert not service.lines("host_key_refused")


def test_an_agents_key_that_is_refused_makes_no_host_a_key(service):
    """Since nothing is served then."""
    (service.folder / "clients").mkdir(0o700, parents=True)
    service.folder.chmod(0o700)
    key = service.folder / "clients" / "agent.key"
    key.write_text("no key")
    assert str(key) in not_started(service.run("serve"))
    assert not key.with_name("host.key").exists()


@pytest.mark.parametrize("command", [
    ("serve",), ("check",), ("backup", "-"), ("restore", "-")])
@pytest.mark.parametrize("given", [
    {"HUDSON_DIR": None}, {"HUDSON_DIR": ""}, {"HUDSON_PORT": "65536"},
    {"HUDSON_PORT": "-1"}, {"HUDSON_PORT": "http"}, {"HUDSON_PORT": "٣"},
    {"HUDSON_ADDRESS": "localhost"}])
def test_a_variable_that_is_given_wrong(service, capfd, command, given):
    environ = {**service.environ, "HUDSON_PORT": "0", **given}
    assert composition.main(command, {
        name: value for name, value in environ.items()
        if value is not None}) == 2
    out, errors = capfd.readouterr()
    assert out == "" and errors.count("\n") == 1
    assert next(iter(given)) in errors
    assert errors.startswith("{") == (command == ("serve",))
    assert not service.folder.exists()


@pytest.mark.parametrize("arguments", [
    (), ("start",), ("backup",), ("restore",), ("serve", "now")])
def test_a_command_that_is_given_wrong(service, arguments):
    done = service.run(*arguments)
    assert done.returncode == 2 and b"usage: python -m hudson" in done.stderr


def test_the_hosts_and_the_address_are_the_variables(service):
    """An address of every interface is called at the loopback one."""
    service.start(HUDSON_ADDRESS="0.0.0.0",
                  HUDSON_HOSTS=" hudson:8644, box:1 ,")
    asked = message("server/discover")
    sent = headers(service.port, asked, service.key)[1:]
    for host, status in [("hudson:8644", 200), ("box:1", 200),
                         (f"127.0.0.1:{service.port}", 200),
                         ("other:1", 421), ("", 421)]:
        assert send(service.port, [("Host", host), *sent],
                    json.dumps(asked).encode())[0] == status
    assert service.run("check", HUDSON_ADDRESS="0.0.0.0").returncode == 0


def test_check_says_whether_the_service_answers_the_agents_key(service):
    assert service.run("check").returncode == 1
    assert not service.folder.exists()
    service.start()
    done = service.run("check")
    assert (done.returncode, done.stderr) == (0, b"Hudson answers.\n")
    # What a proxy of the environment's would be asked for, it is not.
    assert service.run("check", HTTP_PROXY="http://127.0.0.1:9",
                       ALL_PROXY="http://127.0.0.1:9").returncode == 0
    key = service.folder / "clients" / "agent.key"
    was = key.read_text()
    key.write_text("a1" * 32)
    done = service.run("check")
    assert done.returncode == 1 and b"does not answer" in done.stderr
    key.write_text(was)
    service.end()
    done = service.run("check")
    assert done.returncode == 1 and b"does not answer" in done.stderr
    assert b"Traceback" not in done.stderr


def test_check_waits_for_no_answer_for_ever(service):
    """It ends by itself, though none has come."""
    service.start()
    service.end()
    with socket.create_server(("127.0.0.1", 0)) as silent:
        done = service.run("check",
                           HUDSON_PORT=str(silent.getsockname()[1]))
    assert done.returncode == 1 and b"does not answer" in done.stderr


class Older(BaseHTTPRequestHandler):
    """A service that answers any key, and speaks an earlier revision of the
    protocol alone."""

    protocol_version = "HTTP/1.1"
    asked = []

    def do_POST(self):
        given = json.loads(self.rfile.read(
            int(self.headers["Content-Length"])))
        self.asked.append(given["method"])
        answer = {"jsonrpc": "2.0", "id": given.get("id")}
        if given["method"] == "initialize":
            answer["result"] = {
                "protocolVersion": "2025-11-25", "capabilities": {},
                "serverInfo": {"name": "older", "version": "1"}}
        else:
            answer["error"] = {"code": -32601, "message": "Method not found"}
        body = b"" if "id" not in given else json.dumps(answer).encode()
        self.send_response(200 if body else 202)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send_error(405)

    def log_message(self, *_):
        pass


def test_check_refuses_a_service_of_another_revision():
    """Though the SDK's client comes to terms with it."""
    with ThreadingHTTPServer(("127.0.0.1", 0), Older) as older:
        serving = threading.Thread(target=older.serve_forever)
        serving.start()
        try:
            with pytest.raises(NoAnswer):
                found("127.0.0.1", older.server_port, "a1" * 32)
        finally:
            older.shutdown()
            serving.join()
    assert Older.asked[:3] == ["server/discover", "initialize",
                               "notifications/initialized"]


def test_check_takes_no_revision_but_its_own(serve, monkeypatch):
    """Of the newest era either, whose server says what it is all the same."""
    port = serve(MadeUp()).port
    assert found("127.0.0.1", port, AGENT_KEY) is None
    monkeypatch.setitem(found.__globals__, "REVISION", "2027-01-01")
    with pytest.raises(NoAnswer):
        found("127.0.0.1", port, AGENT_KEY)


@pytest.fixture
def check(capfd):
    """Runs the command on a folder, for a service at a port, and gives its
    code and what it says."""
    def run(folder, port):
        capfd.readouterr()
        code = composition.main(("check",), {
            "HUDSON_DIR": str(folder), "HUDSON_PORT": str(port)})
        out, said = capfd.readouterr()
        assert out == ""
        return code, said
    return run


ANSWERS = 0, "Hudson answers.\n"


def cannot_use(reason):
    return 3, f"Hudson answers, and cannot use its store: {REASONS[reason]}.\n"


@pytest.mark.parametrize("word, says", [
    (None, ANSWERS), *((reason, cannot_use(reason)) for reason in REASONS),
    ("a word of another release's", cannot_use(FAILED))])
def test_check_says_in_words_why_the_store_cannot_be_used(
        serve, log, check, tmp_path, word, says):
    port = serve(MadeUp(), unusable=lambda: word).port
    folder = Folder(tmp_path / "hudson")
    folder.make()
    folder.agent_key.write_text(AGENT_KEY)
    folder.agent_key.chmod(0o600)
    assert check(folder.path, port) == says
    assert log.lines == []


def test_what_check_says_is_the_words_of_the_design():
    assert cannot_use("key_missing")[1] == (
        "Hudson answers, and cannot use its store: its key file is missing. "
        "Put it back.\n")


@pytest.mark.parametrize("wrong", [
    "the key is missing", "the key is no key", "the key is another",
    "the file is missing", "the file is newer", "the file is not to be read",
    "another process holds the file"])
@pytest.mark.parametrize("was_open", [False, True])
def test_check_knows_how_the_store_is_and_the_log_nothing_of_it(
        service, check, wrong, was_open):
    """Where it never opened since the start, and where a call met what is
    wrong later. Once that is put right the next one knows, though no call
    comes between."""
    (reason, make), folder = WRONG[wrong], Folder(service.folder)
    service.start()
    if was_open:
        with moved(folder.store), pytest.raises(Exception):
            service.agent.call(EDIT, {"add": "x"})
    else:
        service.end()
    with make(folder):
        if was_open:
            with pytest.raises(Exception, match="cannot use its store"):
                service.agent.call(READ)
        else:
            service.start(opened="store_unavailable")
        for _ in range(3):
            assert check(folder.path, service.port) == cannot_use(reason)
    until(lambda: check(folder.path, service.port) == ANSWERS)
    port = service.port
    assert service.end() == 0
    assert [line["kind"] for line in service.lines()] == [
        "started", *(["store_opened", "operation", "operation"] if was_open
                     else ["store_unavailable"]),
        *(["store_opened"] if reason == IN_USE and not was_open else []),
        "stopped"]
    assert check(folder.path, port) == (
        1, f"Hudson does not answer at port {port}.\n")


@pytest.mark.parametrize("read_between", [False, True])
def test_check_never_says_that_all_is_well_over_a_store_it_cannot_write(
        service, check, read_between):
    """However often it is asked, and though the page is still read."""
    agent, folder = service.start().agent, Folder(service.folder)
    agent.call(EDIT, {"add": "x"})
    reason, make = UNWRITTEN["the folder takes no file"]
    with make(folder):
        with pytest.raises(Exception, match="cannot use its store"):
            agent.call(EDIT, {"add": "y"})
        for _ in range(5):
            assert check(folder.path, service.port) == cannot_use(reason)
            if read_between:
                assert agent.call(READ)["text"] == "x"
    until(lambda: check(folder.path, service.port) == ANSWERS)
    assert agent.call(READ)["text"] == "x"
    assert [line["kind"] for line in service.lines()
            if line["kind"] != "operation"] == ["started", "store_opened"]


def held_by_another(service):
    """A process that holds the store's file until its input is closed."""
    script = """if True:
        import sys
        from pathlib import Path
        from hudson.outbound.sqlite import driver
        connection = driver.connect(Path(sys.argv[1]), sys.argv[2])
        connection.execute(sys.argv[3])
        connection.execute("SELECT count(*) FROM records").fetchall()
        print("held", flush=True)
        sys.stdin.read()
        """

    def hold(begin):
        process = subprocess.Popen(
            [sys.executable, "-c", script, str(service.store),
             service.store_key, begin], env=service.environ,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        assert process.stdout.readline() == b"held\n"
        return process
    return hold


@pytest.fixture
def holder(service):
    held = []

    def hold(begin):
        held.append(held_by_another(service)(begin))
        return held[-1]
    yield hold
    for process in held:
        process.communicate()


def told_together(agent, calls):
    """What the protocol's error says of each of the calls, all sent at
    once."""
    async def all_of_them(client):
        return await asyncio.gather(*(
            client.call_tool(*call) for call in calls),
            return_exceptions=True)
    return [str(error) for error in agent.ask(all_of_them)]


def test_the_endpoint_answers_while_the_store_is_held(service, holder):
    service.start().agent.call(EDIT, {"add": "x"})
    service.end()
    held = holder("BEGIN EXCLUSIVE")
    agent = service.start(opened=False).agent
    assert {READ, EDIT} < set(agent.operations())
    assert service.run("check").returncode == 3
    assert not service.lines("store_opened")
    # Whenever it is asked and however often, it is told as held.
    assert set(told_together(agent, [
        (READ, {}), (EDIT, {"add": "y"})] * 5)) == {
            "Nothing was read or changed, since Hudson cannot use its "
            "store: another process holds its file. Try again once that has "
            "let go of it."}
    assert until(lambda: service.lines("store_unavailable")) == [{
        "reason": "in_use", "why": "another process holds its file. Try "
                                   "again once that has let go of it"}]
    held.communicate()
    # By itself, with no call.
    until(lambda: service.lines("store_opened"))
    assert agent.call(READ)["text"] == "x"
    # It is told once, however often it was tried.
    assert len(service.lines("store_unavailable")) == 1


def test_a_stop_ends_the_wait_for_a_store_that_is_held(service, holder):
    """Though it is held still, which it is until this test has ended."""
    service.start()
    service.end()
    holder("BEGIN EXCLUSIVE")
    service.start(opened="store_unavailable")
    assert service.end() == 0
    assert [line["kind"] for line in service.lines()] == [
        "started", "store_unavailable", "stopped"]


def test_a_store_that_cannot_be_used_is_told_to_the_host_until_it_can_be(
        service):
    service.start()
    service.end()
    key = service.folder / "keys" / "hudson.key"
    key.rename(key.with_name("away"))
    host = service.start(opened="store_unavailable").host
    [panel] = host.panels()
    with pytest.raises(Exception) as told:
        host.read(panel, A_DAY)
    assert str(told.value) == "Its key file is missing. Put it back."
    assert told.value.data == {"io.github.abigailzeke/store": "key_missing"}
    key.with_name("away").rename(key)
    assert host.read(panel, A_DAY) == []
    assert service.lines("panel") == [{
        "id": panel, "ended": "unavailable", "why": "key_missing"}]


def test_a_key_that_is_put_back_is_used_at_the_next_call(service):
    service.start().agent.call(EDIT, {"add": "x"})
    service.end()
    key = service.folder / "keys" / "hudson.key"
    key.rename(key.with_name("away"))
    agent = service.start(opened="store_unavailable").agent
    for operation, given in ((READ, {}), (EDIT, {"add": "y"})):
        with pytest.raises(Exception, match="its key file is missing"):
            agent.call(operation, given)
    assert not key.exists()
    key.with_name("away").rename(key)
    assert agent.call(READ)["text"] == "x"


def test_a_store_that_goes_with_its_key_is_missing_until_the_next_start(
        service, check):
    """Though the folder of the keys is left: the user is given no empty page
    as if all were well."""
    agent = service.start().agent
    agent.call(EDIT, {"add": "x"})
    gone = [service.store, service.folder / "keys" / "hudson.key"]
    for each in gone:
        each.rename(each.with_name("away"))
    for operation, given in ((EDIT, {"add": "y"}), (READ, {})) * 2:
        with pytest.raises(Exception, match="its file is missing"):
            agent.call(operation, given)
        assert check(service.folder, service.port) == cannot_use(FILE_MISSING)
    assert not any(each.exists() for each in gone)
    for each in gone:
        each.with_name("away").rename(each)
    assert agent.call(READ)["text"] == "x"
    for each in gone:
        each.unlink()
    service.end()
    assert service.start().agent.call(READ)["revision"] == 0


def takes_no_more(service):
    """Whether the endpoint has closed its port, as it does first of all as
    the service stops."""
    try:
        socket.create_connection(("127.0.0.1", service.port)).close()
    except ConnectionRefusedError:
        return True
    return False


@pytest.mark.parametrize("how", [signal.SIGINT, signal.SIGTERM])
def test_a_stop_ends_the_streams_of_changes_and_waits_for_none(service, how):
    """The host is told what came before it, and that it was not cut off. The
    HTTP server would log a stream that it had to wait for and cut off."""
    service.start()
    [panel] = service.host.panels()
    with Listening(service.host, panel) as host, \
            Listening(service.host, panel) as another:
        service.agent.call("save_to_collection", {
            "collection": panel, "fields": {"title": "x"}})
        assert service.end(how) == 0
        for each in host, another:
            assert until(lambda: each.ended) == "by its end"
            assert each.heard == [f"hudson://panels/{panel}"]
    assert [line["kind"] for line in service.lines()] == [
        "started", "store_opened", "operation", "stopped"]
    # Whoever listens to the service that is started next is told of its own.
    service.start()
    with Listening(service.host, panel) as host:
        service.agent.call("remove_from_collection", {
            "collection": panel, "number": 1})
        until(lambda: host.heard)


def test_a_stop_during_a_write_waits_for_it(service, holder):
    """The write waits for another process, which reads: it is carried out
    and answered once that has let go, and the service ends after it."""
    service.start().agent.call(EDIT, {"add": "one"})
    held = holder("BEGIN")
    asked = message("tools/call", {"name": EDIT, "arguments": {"add": "two"}})
    answered = []
    writer = threading.Thread(target=lambda: answered.append(send(
        service.port, headers(service.port, asked, service.key),
        json.dumps(asked).encode())))
    writer.start()
    until(lambda: (service.folder / "hudson.db-journal").exists())
    process = service.process
    process.send_signal(signal.SIGTERM)
    until(lambda: takes_no_more(service))
    assert process.poll() is None and not answered
    held.communicate()
    writer.join()
    status, _, body = answered[0]
    assert status == 200 and json.loads(body)["result"][
        "structuredContent"]["revision"] == 2
    assert service.end() == 0
    assert service.start().agent.call(READ)["text"] == "one\ntwo"


def test_a_stop_during_a_write_that_does_not_end(service, holder):
    """It is taken back, and the service ends all the same, while the other
    process holds the file still."""
    agent = service.start().agent
    agent.call(EDIT, {"add": "one"})
    held = holder("BEGIN")
    sent_and_left(service.port, message("tools/call", {
        "name": EDIT, "arguments": {"add": "two"}}), service.key)
    until(lambda: (service.folder / "hudson.db-journal").exists())
    assert service.end() == 0
    assert service.lines("stopped") == [{}]
    assert service.lines("operation")[1:] == [
        {"name": EDIT, "ended": "unavailable", "why": "in_use"}]
    held.communicate()
    assert service.start().agent.call(READ)["text"] == "one"


def test_a_stop_does_not_wait_for_ever_for_a_request(service):
    """As for one whose body never comes, though the service has begun to
    wait for it, and has said so."""
    service.start()
    asked = message("server/discover")
    head = "".join(f"{name}: {value}\r\n" for name, value in [
        *headers(service.port, asked, service.key),
        ("Content-Length", "1000"), ("Expect", "100-continue")])
    with socket.create_connection(("127.0.0.1", service.port),
                                  PATIENCE) as line:
        line.sendall(f"POST /mcp HTTP/1.1\r\n{head}\r\n".encode())
        assert line.recv(100).startswith(b"HTTP/1.1 100 ")
        assert service.end() == 0
    assert service.lines("stopped") == [{}]


def test_stops_at_any_moment_of_many_writes(service):
    """The page is whole, and has every write that was answered."""
    revision, pages = 0, {0: ""}
    for turn in range(6):
        agent = service.start().agent
        ended = threading.Event()
        said = []

        def write():
            at = revision
            while not ended.is_set():
                text = drawn(at, 5_000)
                pages[at + 1] = text
                try:
                    at = agent.call(EDIT, {"whole": {
                        "text": text, "revision": at}})["revision"]
                    said.append(at)
                except Exception:  # The service has gone.
                    return
        writer = threading.Thread(target=write)
        writer.start()
        until(lambda: len(said) >= 2)
        time.sleep(turn / 50)
        how = signal.SIGTERM if turn % 2 else signal.SIGKILL
        assert service.end(how) == (0 if turn % 2 else -how)
        ended.set()
        writer.join()
        page = service.start().agent.call(READ)
        service.end()
        assert page["revision"] in (said[-1], said[-1] + 1)
        assert page["text"] == pages[page["revision"]]
        revision = page["revision"]
