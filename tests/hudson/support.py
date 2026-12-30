"""What Hudson's tests share: the service as a process, the SDK's client, a
request as it goes over the wire, and pages and collections drawn at
random."""

import asyncio
import http.client
import json
import os
import random
import signal
import socket
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime, timedelta
from typing import NamedTuple

import httpx2
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.client.subscriptions import SubscriptionLost
from mcp.shared.exceptions import MCPError

AGENT_KEY = "b2" * 32
HOST_KEY = "d4" * 32
STORE_KEY = "c3" * 32

CALL = "claudecode/toolUseId"
READ, EDIT = "read_scratch_pad", "edit_scratch_pad"

# How long a test waits for what is to come, in seconds.
PATIENCE = 30


class Clock:
    """A clock that stands until a test moves it on. It stands long past, so
    that whatever reads the day of the test in its place is found."""

    def __init__(self):
        self.now = datetime(2001, 2, 3, 4, 5, 6, 789_012, tzinfo=UTC)

    def __call__(self):
        return self.now

    def pass_(self, **time):
        self.now += timedelta(**time)


class Lines:
    """A log that keeps what it is told."""

    def __init__(self):
        self.lines = []

    def add(self, kind, **facts):
        self.lines.append((kind, facts))


def until(found, patience=PATIENCE):
    """What found gives, once it gives anything that is true."""
    end = time.monotonic() + patience
    while not (given := found()):
        assert time.monotonic() < end, "it did not come"
        time.sleep(0.01)
    return given


@asynccontextmanager
async def connected(port, key, mode="auto"):
    """The SDK's client of a service, which opens in the newest era, or in
    the one before with mode legacy."""
    async with httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {key}"}, trust_env=False,
            timeout=PATIENCE) as http_client, \
            Client(streamable_http_client(
                f"http://127.0.0.1:{port}/mcp", http_client=http_client),
                mode=mode) as client:
        yield client


class Agent:
    """The agent's client, by the SDK's, a connection for each call."""

    def __init__(self, port, key=AGENT_KEY, mode="auto"):
        self.port, self.key, self.mode = port, key, mode

    def ask(self, asked):
        """What an async function gives, of a client that is connected, or
        the protocol's error that it met."""
        async def asking():
            async with connected(self.port, self.key, self.mode) as client:
                try:
                    return await asked(client), None
                except MCPError as error:
                    # Raised in here, it would leave the client in a group.
                    return None, error
        given, error = asyncio.run(asking())
        if error is not None:
            raise error
        return given

    def operations(self):
        return {each.name: each for each in
                self.ask(lambda client: client.list_tools()).tools}

    def result(self, operation, given=None, call=None):
        """The result of a call, whether it is an error or not."""
        meta = {} if call is None else {"meta": {CALL: call}}
        return self.ask(lambda client: client.call_tool(
            operation, given, **meta))

    def call(self, operation, given=None, call=None):
        """What an operation gives, where it was carried out."""
        result = self.result(operation, given, call)
        assert not result.is_error, result.content
        [block] = result.content
        assert json.loads(block.text) == result.structured_content
        return result.structured_content


class Host(Agent):
    """The host's client, which asks as the agent's does, by its own key."""

    def __init__(self, port, key=HOST_KEY, mode="auto"):
        super().__init__(port, key, mode)

    def panels(self):
        """The panels there are, by their IDs, each as it is listed."""
        return {each.name: each for each in
                self.ask(lambda client: client.list_resources()).resources}

    def read(self, panel, day=None):
        """The blocks of a panel, of a day where one is given."""
        uri = f"hudson://panels/{panel}{f'?day={day}' if day else ''}"
        [content] = self.ask(lambda client: client.read_resource(uri)
                             ).contents
        assert (content.uri, content.mime_type) == (uri, "application/json")
        held = json.loads(content.text)
        assert set(held) == {"blocks"}
        return held["blocks"]


class Listening:
    """A host that listens for the changes of panels, in a thread of its own,
    for as long as its block lasts. It hears the address of each that is
    told, in heard, and reads the panel of it then, of a day where it is given
    one, in read. How the stream ended, where it did, is in ended: by its end
    or lost, as the SDK's client has it."""

    def __init__(self, host, *panels, day=None):
        self._host = host
        self._asked = [f"hudson://panels/{panel}" for panel in panels]
        self._day = day
        self._open = threading.Event()
        self._thread = threading.Thread(target=self._run)
        self._error = None
        self.heard, self.read, self.ended = [], [], None

    def __enter__(self):
        self._thread.start()
        assert self._open.wait(PATIENCE)
        if self._error is not None:
            self.__exit__()
            raise self._error
        return self

    def __exit__(self, *_):
        # It may have gone by itself, where it could not connect.
        with suppress(RuntimeError):
            self._loop.call_soon_threadsafe(self._task.cancel)
        self._thread.join()

    def _run(self):
        with suppress(asyncio.CancelledError):
            asyncio.run(self._listens())

    async def _listens(self):
        self._loop = asyncio.get_running_loop()
        self._task = asyncio.current_task()
        try:
            async with connected(self._host.port, self._host.key) as client:
                await self._hears(client)
                # It has ended, and the test may still be looking at it.
                await asyncio.Event().wait()
        except Exception as error:
            self._error = error
            self._open.set()

    async def _hears(self, client):
        try:
            async with client.listen(
                    resource_subscriptions=self._asked) as stream:
                self._open.set()
                async for event in stream:
                    if self._day is not None:
                        [content] = (await client.read_resource(
                            f"{event.uri}?day={self._day}")).contents
                        self.read.append(json.loads(content.text)["blocks"])
                    self.heard.append(event.uri)
            self.ended = "by its end"
        except (SubscriptionLost, MCPError) as error:
            # Raised in here, it would leave the client in a group.
            if self._open.is_set():
                self.ended = "lost"
            else:
                self._error = error
                self._open.set()


class Service:
    """The service on a folder, started as a user starts it."""

    def __init__(self, folder, source):
        self.folder = folder
        self.port = 0
        self.environ = {"PYTHONPATH": source, "HUDSON_DIR": str(folder),
                        "PYTHONPYCACHEPREFIX": sys.pycache_prefix or
                        str(folder.parent / "pycache")}
        self.process = None
        self.written = []

    def _command(self, *arguments, by=None):
        """A command of the service, which a script may run in its place."""
        return [sys.executable, *(["-c", by] if by else ["-m", "hudson"]),
                *map(str, arguments)]

    def run(self, *arguments, given=None, by=None, **changed):
        """Run a command to its end, and give what it gave."""
        environ = {name: value for name, value in
                   {**self.environ, "HUDSON_PORT": str(self.port),
                    **changed}.items() if value is not None}
        return subprocess.run(self._command(*arguments, by=by), env=environ,
                              input=given, capture_output=True,
                              timeout=PATIENCE)

    def start(self, opened=True, by=None, **changed):
        """Start it, and wait until it answers, and until its store is open
        or, where a test says so, for the line of a kind it names. A script
        may start it in the command's place."""
        self.written = []
        self.process = subprocess.Popen(
            self._command("serve", by=by), stderr=subprocess.PIPE,
            env={**self.environ, "HUDSON_PORT": "0", **changed})
        self._reading = threading.Thread(target=self._read,
                                         args=(self.process.stderr,))
        self._reading.start()
        self.port = until(lambda: self.lines("started"))[0]["port"]
        if opened:
            until(lambda: self.lines(
                opened if isinstance(opened, str) else "store_opened"))
        return self

    def _read(self, errors):
        with errors:
            self.written.extend(errors)

    def lines(self, kind=None):
        """The facts of the log's lines of a kind, or every line."""
        lines = [json.loads(line) for line in list(self.written)
                 if line.endswith(b"\n")]
        return lines if kind is None else \
            [line["facts"] for line in lines if line["kind"] == kind]

    def end(self, how=signal.SIGTERM):
        """End it, and give its exit code."""
        if self.process is None:
            return None
        process, self.process = self.process, None
        process.send_signal(how)
        try:
            return process.wait(PATIENCE)
        finally:
            process.kill()
            process.wait()
            self._reading.join()

    @property
    def key(self):
        return (self.folder / "clients" / "agent.key").read_text()

    @property
    def host_key(self):
        return (self.folder / "clients" / "host.key").read_text()

    @property
    def store_key(self):
        return (self.folder / "keys" / "hudson.key").read_text()

    @property
    def store(self):
        return self.folder / "hudson.db"

    @property
    def agent(self):
        return Agent(self.port, self.key)

    @property
    def host(self):
        return Host(self.port, self.host_key)


# SQLCipher 4's file: pages of one size, each with its own initialisation
# vector and a hash at its end, and the first with the file's salt before it.
_PAGE, _SALT, _VECTOR, _HASH = 4096, 16, 16, 64


def as_it_lies(path, key):
    """Every byte that the store's file holds, decrypted: those of the pages
    that nothing uses too, and what lies between the rows of the others."""
    held, plain = path.read_bytes(), []
    for start in range(0, len(held), _PAGE):
        words = held[start + (0 if start else _SALT):
                     start + _PAGE - _VECTOR - _HASH]
        vector = held[start + _PAGE - _VECTOR - _HASH:start + _PAGE - _HASH]
        cipher = Cipher(algorithms.AES(bytes.fromhex(key)),
                        modes.CBC(vector)).decryptor()
        plain.append(cipher.update(words) + cipher.finalize())
    return b"".join(plain)


REVISION = "2026-07-28"
_META = "io.modelcontextprotocol/"


def message(method, params=None, id=1):
    """A request of the newest era."""
    return {"jsonrpc": "2.0", "id": id, "method": method, "params": {
        **(params or {}), "_meta": {
            f"{_META}protocolVersion": REVISION,
            f"{_META}clientCapabilities": {},
            **(params or {}).get("_meta", {})}}}


def headers(port, message, key=AGENT_KEY):
    """The headers that a request of the newest era is sent with."""
    name = message["params"].get("name") or message["params"].get("uri")
    return [("Host", f"127.0.0.1:{port}"),
            ("Authorization", f"Bearer {key}"),
            ("Content-Type", "application/json"),
            ("Accept", "application/json, text/event-stream"),
            ("MCP-Protocol-Version", REVISION),
            ("Mcp-Method", message["method"]),
            *([("Mcp-Name", name)] if name else [])]


def send(port, headers, body=b"", method="POST", path="/mcp"):
    """Send a request just as it is given, and give its status, its headers
    and its body."""
    connection = http.client.HTTPConnection("127.0.0.1", port,
                                            timeout=PATIENCE)
    try:
        connection.putrequest(method, path, skip_host=True,
                              skip_accept_encoding=True)
        for name, value in [*headers, ("Content-Length", str(len(body)))]:
            connection.putheader(name, value)
        connection.endheaders(body or None)
        answer = connection.getresponse()
        return answer.status, dict(
            (name.lower(), value) for name, value in answer.getheaders()), \
            answer.read()
    finally:
        connection.close()


def as_sent(port, message, key=AGENT_KEY, length=None):
    """The head and the body of a request, as they go over the wire. The head
    may say that the body has another length."""
    body = json.dumps(message).encode()
    head = "".join(f"{name}: {value}\r\n" for name, value in [
        *headers(port, message, key),
        ("Content-Length", str(length or len(body)))])
    return f"POST /mcp HTTP/1.1\r\n{head}\r\n".encode(), body


def sent_and_left(port, message, key, after=0.0):
    """Send a request whole, and go after a while without its answer."""
    with socket.create_connection(("127.0.0.1", port)) as line:
        line.sendall(b"".join(as_sent(port, message, key)))
        time.sleep(after)


# Letters of many scripts, signs outside the basic plane, one that joins and
# one that turns the direction, and what a page may be laid out with.
_SIGNS = ("abcdefghijklmnopqrstuvwxyzABCXYZ0123456789" * 3 + " " * 30 +
          "\n" * 8 + "\t.,;:!?'\"\\/{}[]<>%$&`*_#-+=" + "éßñøΩжחعหक你好日本"
          "\u0301\u200d\u200f\ufeff\u2028\U0001f95b\U0001f469\U00020000")


def drawn(seed, length):
    """A text of a length, drawn at random."""
    chance = random.Random(seed)
    return "".join(chance.choices(_SIGNS, k=length))


def drawn_line(seed, length):
    """The same on one line, which may so be a little shorter."""
    return " ".join(drawn(seed, length).splitlines())


def seeds(count):
    """Seeds that no run has twice, each named by the test it fails."""
    return [int.from_bytes(os.urandom(4)) for _ in range(count)]


def a_word(*others):
    """An ID that no code has, and none of the others."""
    while (word := f"w{os.urandom(5).hex()}") in others:
        pass
    return word


def an_icon(chance=random):
    """An icon that nobody has drawn, as a file of a definition's holds it."""
    points = " ".join(f"{chance.randint(2, 22)} {chance.randint(2, 22)}"
                      for _ in range(chance.randint(2, 9)))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
            f'<path d="M{points}"/></svg>').encode()


def made_up(chance=random, day=True, shown=False):
    """A definition whose every word is drawn at random: a name, a second
    line, prose twice, and three times, two of them its day's, in an order of
    their own, and up to six statuses, one or more of them open. Where it is
    shown it has an icon too, and one or more of its statuses are on its
    panel, and one or more of those done. The parts of it by what they are for
    are beside it."""
    name, line, prose, more, start, end, time = words = [
        a_word() for _ in range(7)]
    fields = {name: {"type": "line", "needed": True}, line: {"type": "line"},
              prose: {"type": "prose"}, more: {"type": "prose"},
              start: {"type": "time"}, end: {"type": "time"},
              time: {"type": "time"}}
    chance.shuffle(words)
    statuses = [a_word() for _ in range(chance.randint(2, 6))]
    opened = chance.sample(statuses, chance.randint(1, len(statuses) - 1))
    kept = {"holds": f"What {a_word()} holds.",
            "saved": f"Save one for {a_word()}.", "name": name,
            "fields": {word: fields[word] for word in words},
            "statuses": [{"id": each, "title": a_word()}
                         for each in statuses]}
    if day:
        kept["day"] = {"from": start, "to": end, "open": opened}
    data = {"id": a_word(), "title": a_word(), "one": a_word(), "kept": kept}
    on_it, done = [], []
    if shown:
        on_it = chance.sample(statuses, chance.randint(1, len(statuses) - 1))
        done = chance.sample(on_it, chance.randint(1, len(on_it)))
        data["shown"] = {
            "icon": f"{a_word()}.svg",
            "size": chance.choice(["small", "wide", "tall"]),
            "shown": chance.choice([True, False]),
            "rows": chance.randint(1, 10),
            "as": {"schedule": on_it, "done": done, "untimed": a_word()},
            "empty": [f"No {a_word()} yet.",
                      f"Tell {{agent}} of a {a_word()}."]}
    return MadeUpCollection(
        data, name, line, prose, more, start, end, time, tuple(statuses),
        tuple(opened), tuple(on_it), tuple(done), an_icon(chance))


class MadeUpCollection(NamedTuple):
    data: dict
    name: str
    line: str
    prose: str
    more: str
    start: str
    end: str
    time: str
    statuses: tuple
    open: tuple
    shown: tuple
    done: tuple
    icon: bytes

    @property
    def id(self):
        return self.data["id"]

    def put_into(self, folder):
        """Have it ship from a folder: its file and its icon's. Gives where
        the first is."""
        if "shown" in self.data:
            (folder / self.data["shown"]["icon"]).write_bytes(self.icon)
        file = folder / f"{self.id}.json"
        file.write_text(json.dumps(self.data))
        return file
