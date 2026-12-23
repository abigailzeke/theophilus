"""The service as a user starts it: python -m palace, in a process of its
own, on a folder and a port of its own. It listens on the loopback interface
alone, and each process a test starts is ended with the test."""

import json
import os
import signal
import socket
import subprocess
import sys
import time

import pytest

from conftest import SOURCE
from palace import composition
from palace.names import release
from palace.outbound.sqlite import driver
from support import MEMORY_KEY, Client, message, said


def _free_port():
    with socket.create_server(("127.0.0.1", 0)) as listening:
        return listening.getsockname()[1]


class Service:
    """The service on a folder, with what it is started with."""

    def __init__(self, folder):
        self.folder = folder
        self.port = _free_port()
        self.environ = {"PYTHONPATH": SOURCE, "PALACE_DIR": str(folder),
                        "PALACE_PORT": str(self.port)}
        self.process = None

    def _command(self, *arguments):
        return [sys.executable, "-m", "palace", *arguments]

    def run(self, *arguments, **changed):
        """Run a command to its end."""
        environ = {name: value for name, value in
                   {**self.environ, **changed}.items() if value is not None}
        return subprocess.run(self._command(*arguments), env=environ,
                              capture_output=True, text=True, timeout=30)

    def start(self, wait=True):
        starts = self.log().count("started")
        self.process = subprocess.Popen(
            self._command("serve"), env=self.environ, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.said = self.process.stdout.readline()
        if wait:
            # The first line is said once the endpoint is open, and the
            # log's once the memory is, or is known not to be.
            until = time.monotonic() + 20
            while self.log().count("started") == starts:
                assert time.monotonic() < until
                time.sleep(0.01)
        return self

    def end(self, how=signal.SIGTERM):
        """End the process, and return its exit code and what it wrote to
        standard error."""
        if self.process is None:
            return None
        process = self.process
        process.send_signal(how)
        try:
            written, errors = process.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise
        finally:
            self.process = None
        assert written == ""
        return process.returncode, errors

    def log(self):
        """The kinds of the log's lines."""
        return [line["kind"] for line in self.lines()]

    def lines(self):
        path = self.folder / "log.jsonl"
        return [json.loads(line) for line in
                path.read_text().splitlines()] if path.exists() else []

    def client(self, name):
        key = (self.folder / "clients" / f"{name}.key").read_text()
        return Client(self.port, key)

    @property
    def host(self):
        return self.client("host")

    @property
    def agent(self):
        return self.client("agent")


@pytest.fixture
def service(tmp_path):
    service = Service(tmp_path / "palace")
    yield service
    service.end(signal.SIGKILL)


def test_a_message_is_recorded_found_and_read(service):
    service.start()
    assert service.said == (f"Mind Palace answers at http://127.0.0.1:"
                            f"{service.port}/mcp\n")
    made = service.host.call("record_message", **said("k", "The harbour"))
    assert made.held["created"]
    [row] = service.agent.call("search_text", words="harbour").held["rows"]
    read = service.agent.call("read_message", id=row["id"]).held
    assert read["message"]["text"] == "The harbour"


def test_a_message_whose_result_was_given_is_on_disk(service):
    """Killed outright after each result, the service has the message when
    it is started again, and is the only one on its folder."""
    for count in range(1, 4):
        service.start()
        given = said(f"k{count}", f"The harbour, {count}")
        assert service.host.call("record_message", **given).held == {
            "message_id": f"message:{count}", "created": True}
        assert service.end(signal.SIGKILL)[0] == -signal.SIGKILL
        service.start()
        read = service.agent.call("read_message", id=f"message:{count}")
        assert read.held["message"]["text"] == given["text"]
        # Sent again after the stop, it is the message there already.
        assert service.host.call("record_message", **given).held == {
            "message_id": f"message:{count}", "created": False}
        assert service.end() == (0, "")


def test_a_second_service_on_the_folder_ends_at_once(service):
    service.start()
    second = service.run("serve", PALACE_PORT=str(_free_port()))
    assert second.returncode == 1
    assert "another service" in second.stderr and second.stdout == ""
    assert service.agent.send(message("server/discover")).status == 200
    assert service.log() == ["started"]


@pytest.mark.parametrize("command", ["serve", "check"])
def test_a_command_without_its_folder_ends_and_says_so(service, command):
    for given in (None, ""):
        ended = service.run(command, PALACE_DIR=given)
        assert ended.returncode == 2
        assert "PALACE_DIR is not set" in ended.stderr
    assert not service.folder.exists()


@pytest.mark.parametrize("arguments", [[], ["restore"], ["serve", "now"]])
def test_a_command_there_is_not_is_refused(service, arguments):
    assert service.run(*arguments).returncode == 2
    assert not service.folder.exists()


def test_check_says_whether_the_service_answers_the_agents_key(service):
    assert service.run("check").returncode == 1
    service.start()
    assert service.run("check").returncode == 0
    # By the settings it is given, as the service is.
    assert service.run("check", PALACE_PORT=str(_free_port())
                       ).returncode == 1
    path = service.folder / "clients" / "agent.key"
    held = path.read_text()
    path.write_text("0" * 64)
    assert service.run("check").returncode == 1
    path.write_text(held)
    service.end()
    ended = service.run("check")
    assert ended.returncode == 1 and "does not answer" in ended.stderr
    assert held not in ended.stderr


def test_check_reaches_a_service_on_another_address(service):
    service.environ["PALACE_ADDRESS"] = "::1"
    try:
        service.start()
    except AssertionError:
        pytest.skip("this machine has no loopback address of IPv6")
    assert f"http://[::1]:{service.port}/mcp" in service.said
    assert service.run("check").returncode == 0
    # A service that listens on every interface is asked on the loopback
    # one. None is started here, since that would ask the user's leave.
    assert composition._reached("0.0.0.0") == "127.0.0.1"
    assert composition._reached("::") == "::1"
    assert composition._reached("192.0.2.5") == "192.0.2.5"


def test_the_endpoint_answers_within_a_second_while_the_memory_opens(
        service):
    """The file is held by another process, so that opening it waits, as it
    would for a long upgrade."""
    service.folder.mkdir(mode=0o700)
    (service.folder / "keys").mkdir(mode=0o700)
    key = service.folder / "keys" / "memory.key"
    key.write_text(MEMORY_KEY)
    key.chmod(0o600)
    holding = driver.connect(service.folder / "memory.db", MEMORY_KEY)
    (service.folder / "memory.db").chmod(0o600)
    try:
        holding.execute("BEGIN EXCLUSIVE")
        service.start(wait=False)
        given = said("k", "The harbour")
        for _ in range(5):
            for client in (service.agent, service.host):
                for method in ("server/discover", "tools/list"):
                    began = time.monotonic()
                    assert client.ask(method).status == 200
                    assert time.monotonic() - began < 1
            began = time.monotonic()
            told = json.loads(service.host.call(
                "record_message", **given).failure)
            assert time.monotonic() - began < 1
            assert (told["kind"], told["reason"]) == (
                "storage_unavailable", "opening")
            assert set(told) == {"kind", "message", "reason"}
            time.sleep(0.1)
        assert service.log() == []
        holding.execute("ROLLBACK")
    finally:
        holding.close()
    until = time.monotonic() + 10
    while service.log() != ["started"]:
        assert time.monotonic() < until
        time.sleep(0.01)
    assert service.lines()[0]["facts"]["memory_opened"] is True
    assert service.host.call("record_message", **given).held["created"]


def test_a_memory_whose_key_is_gone_is_given_no_other(service):
    service.start()
    service.host.call("record_message", **said("k", "The harbour"))
    service.end()
    key = service.folder / "keys" / "memory.key"
    held = key.read_text()
    key.unlink()
    before = (service.folder / "memory.db").read_bytes()
    service.start()
    told = json.loads(service.host.call(
        "record_message", **said("k2", "a")).failure)
    assert (told["kind"], told["reason"]) == ("storage_unavailable",
                                              "key_missing")
    assert "key of the memory is missing" in told["message"]
    assert service.agent.send(message("tools/list")).status == 200
    assert service.lines()[-1]["facts"]["memory_opened"] is False
    code, errors = service.end()
    assert code == 0 and "did not open" in errors
    assert not key.exists()
    assert (service.folder / "memory.db").read_bytes() == before
    key.write_text(held)
    key.chmod(0o600)
    service.start()
    assert service.agent.call("search_text", words="harbour").held["rows"]


def test_the_log_tells_of_each_start_and_stop_and_of_nothing_said(service):
    service.start()
    service.host.call("record_message", **said("the-key", "The harbour",
                                               name="Zelda"))
    service.agent.call("search_text", words="harbour")
    assert service.end() == (0, "")
    facts = {"release": release(), "memory_opened": True}
    assert [(line["number"], line["kind"], line["facts"])
            for line in service.lines()] == [
        (1, "started", facts), (2, "stopped", facts)]


def test_an_interrupt_ends_it_as_a_stop_does(service):
    service.start()
    assert service.end(signal.SIGINT) == (0, "")
    assert service.log() == ["started", "stopped"]


@pytest.mark.parametrize("wrong", ["open", "damaged", "same"])
def test_a_clients_key_that_cannot_be_used_ends_the_start(service, wrong):
    service.start()
    service.end()
    host, agent = (service.folder / "clients" / f"{name}.key"
                   for name in ("host", "agent"))
    key = agent.read_text()
    if wrong == "open":
        agent.chmod(0o644)
    elif wrong == "damaged":
        agent.write_text(key[:-1])
    else:
        agent.write_text(host.read_text())
    ended = service.run("serve")
    assert ended.returncode == 1 and ended.stdout == ""
    assert str(agent) in ended.stderr
    assert key[:20] not in ended.stderr
    assert host.read_text() not in ended.stderr


def test_a_port_that_is_taken_ends_the_start(service):
    with socket.create_server(("127.0.0.1", 0)) as listening:
        port = listening.getsockname()[1]
        ended = service.run("serve", PALACE_PORT=str(port))
    assert ended.returncode == 1
    assert f"port {port}" in ended.stderr


def test_the_settings_file_is_read_and_a_fault_in_it_is_told(service):
    """The hour a day starts holds as soon as the file is changed."""
    service.folder.mkdir(mode=0o700)
    path = service.folder / "settings.json"
    del service.environ["PALACE_PORT"]
    path.write_text(json.dumps({"port": service.port, "hour": 3}))
    service.start()
    service.host.call("record_message", **said(
        "k", "The harbour", time="2026-12-07T03:30:00Z"))

    def day():
        return service.agent.call(
            "search_text", words="harbour").held["rows"][0]["day"]

    assert day() == "2026-12-06"
    path.write_text(json.dumps({"port": service.port, "day_start_hour": 3}))
    assert day() == "2026-12-07"
    code, errors = service.end()
    assert code == 0 and '"hour" is no setting' in errors


def test_the_key_of_the_other_client_opens_nothing_of_its_own(service):
    service.start()
    assert service.agent.call("record_message", **said("k", "a")
                              ).status == 403
    assert service.host.call("search_text", words="a").status == 403
    assert oct(os.stat(service.folder / "clients" / "agent.key").st_mode
               )[-3:] == "600"
