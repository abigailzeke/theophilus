"""What the tests of the memory service share: a client that sends any
request, well formed or not, and sample messages. Every message is
invented."""

import http.client
import json
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from palace.core import episodes, events
from palace.core.ids import shown_id
from palace.core.limits import ProfileTokens
from palace.outbound.sqlite import driver
from palace.ports.db import DayStart, Making, NewEpisode, NewRun, Profile

HOST_KEY = "a1" * 32
AGENT_KEY = "b2" * 32
MEMORY_KEY = "c3" * 32

# The most tokens of each profile, as the settings have them by default.
PROFILE_TOKENS = ProfileTokens(4000, 4000, 6000, 2000)

REVISION = "2026-07-28"
VERSION = "io.modelcontextprotocol/protocolVersion"
CAPABILITIES = "io.modelcontextprotocol/clientCapabilities"
SERVER = "io.modelcontextprotocol/serverInfo"
META = {VERSION: REVISION, CAPABILITIES: {}}


@dataclass(frozen=True)
class Answer:
    status: int
    headers: dict[str, str]
    body: bytes
    json: Any = field(init=False)

    def __post_init__(self):
        object.__setattr__(self, "json", json.loads(self.body)
                           if self.body else None)

    @property
    def code(self):
        """The JSON-RPC error's code, or None for a result."""
        return (self.json or {}).get("error", {}).get("code")

    @property
    def result(self):
        return self.json["result"]

    @property
    def held(self):
        """A tool's own result."""
        assert not self.result["isError"], self.result
        return self.result["structuredContent"]

    @property
    def failure(self):
        """The one block of text that a tool's failure is told by."""
        assert self.result["isError"] is True
        assert "structuredContent" not in self.result
        [block] = self.result["content"]
        assert block["type"] == "text"
        return block["text"]


def message(method, params=None, id=1, meta=META):
    """A request, or a notification when id is None."""
    params = dict(params or {})
    if meta is not None:
        params["_meta"] = meta
    return {"jsonrpc": "2.0", **({} if id is None else {"id": id}),
            "method": method, "params": params}


def _written(message):
    """A message as JSON in UTF-8, with nothing escaped that need not be:
    half of a surrogate pair, which UTF-8 cannot hold, must be."""
    try:
        return json.dumps(message, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:
        return json.dumps(message).encode("ascii")


class Client:
    """A client of the server at port, with a key."""

    def __init__(self, port, key):
        self.port = port
        self.key = key

    def headers(self, message):
        """The headers that a message is sent with."""
        params = message.get("params") or {}
        name = {"Mcp-Name": params["name"]} \
            if message.get("method") == "tools/call" else {}
        return {"Host": f"127.0.0.1:{self.port}",
                "Authorization": f"Bearer {self.key}",
                "Content-Type": "application/json",
                "MCP-Protocol-Version": params.get("_meta", META).get(
                    VERSION, REVISION),
                "Mcp-Method": message.get("method"), **name}

    def send(self, message=None, *, body=None, method="POST", path="/mcp",
             timeout=20, **changed):
        """Send a message with its headers. body is sent in its place, and
        a header named in changed is sent with that value, its name written
        with underscores, or not at all for None."""
        headers = self.headers(message or {"method": "server/discover"})
        for name, value in changed.items():
            name = name.replace("_", "-").lower()
            headers = {each: held for each, held in headers.items()
                       if each.lower() != name}
            if value is not None:
                headers[name] = value
        if body is None:
            body = _written(message) if message else b""
        connection = http.client.HTTPConnection("127.0.0.1", self.port,
                                                timeout=timeout)
        try:
            connection.putrequest(method, path, skip_host=True,
                                  skip_accept_encoding=True)
            if "content-length" not in {name.lower() for name in headers} \
                    and "content_length" not in changed and (
                        body or method == "POST"):
                headers["Content-Length"] = str(len(body))
            for name, value in headers.items():
                connection.putheader(name, value)
            connection.endheaders()
            try:
                connection.send(body)
            except (BrokenPipeError, ConnectionResetError):
                pass  # Refused before it was read whole: the answer says so.
            answer = connection.getresponse()
            return Answer(answer.status, dict(answer.getheaders()),
                          answer.read())
        finally:
            connection.close()

    def ask(self, method, params=None):
        return self.send(message(method, params))

    def call(self, tool, **arguments):
        return self.ask("tools/call", {"name": tool,
                                       "arguments": arguments})


def said(key, text, *, sender="user", name="Ines", attachments=None,
         time="2026-12-07T18:15:00.000+08:00"):
    """The arguments of record_message."""
    given = {"key": key, "time": time, "sender": sender, "name": name,
             "text": text}
    return given if attachments is None else \
        {**given, "attachments": attachments}


def begun(database, monkeypatch):
    """An event that is set once a read of the database is under way, for a
    test to wait on in place of trusting how soon a thread starts."""
    event, reading = threading.Event(), database.reading

    @contextmanager
    def told(seconds, gone):
        with reading(seconds, gone) as unit:
            event.set()
            yield unit

    monkeypatch.setattr(database, "reading", told)
    return event


# A text that takes long to search, and words that make a search of it take
# longer: each is one phrase to the index, "a a a a a a a a", and another to
# whoever compares them. Four such texts take all the words some 20 seconds.
LONG_TEXT = "a " * 500_000
SLOW_WORDS = " ".join("-".join(
    "\xe1" if place & 1 << bit else "a" for bit in range(8))
    for place in range(50))


class Lines:
    """A log that keeps the lines it is told."""

    def __init__(self):
        self.lines = []

    def add(self, kind, **facts):
        self.lines.append((kind, facts))


class Uncommitted:
    """A connection whose every COMMIT fails, as on a disk with no room, and
    which is the given one in all else."""

    def __init__(self, connection):
        self._connection = connection

    def __getattr__(self, name):
        return getattr(self._connection, name)

    def execute(self, statement, *given):
        if statement == "COMMIT":
            error = driver.Error("database or disk is full")
            error.sqlite_errorcode = 13
            raise error
        return self._connection.execute(statement, *given)


def at_once(calls):
    """Make each of the calls on a thread of its own, all at the same time,
    and return what each returned or raised, in their order."""
    ready, ended = threading.Barrier(len(calls)), [None] * len(calls)

    def make(place, call):
        ready.wait()
        try:
            ended[place] = call()
        except Exception as error:
            ended[place] = error

    threads = [threading.Thread(target=make, args=each)
               for each in enumerate(calls)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return ended


def added(text):
    """The edits that add a text to the instructions."""
    return [{"find": "", "replace": text}]


def record(memory, *texts, key=None, **shared):
    """Record each text as a message, and return their IDs. key is the host's
    own ID of one, which is made of its text where none is given."""
    return [memory.record_message(**said(key or f"{text[:150]}#{place}", text,
                                         **shared))["message_id"]
            for place, text in enumerate(texts)]


# When what a run makes is made in a test, and the run that makes it.
MADE = datetime.fromisoformat("2026-12-07T20:00:00.000+08:00")
MAKING = Making(MADE, "extract", None)
RUN = NewRun("0" * 32, "user", MADE, 1, None, MADE, "claude_code", "a-model",
             None, 0, "0.5.0", DayStart(4, "default"))


def person(database, name, *others, line="Someone."):
    """Add a person, and return the number of the entity."""
    with database.writing() as unit:
        return unit.add_entity(None, name, others, Profile(line), MAKING)


def told(database, text="Something happened.", *, messages=(1,), about=(1,),
         names=(), mentions=(), mentions_only=(), things={},
         start=lambda: DayStart(4, "default"), kind="happened",
         lasting=False, said_by="user", told_from=None, told_to=None):
    """Write an episode of the one run there is, which is added with the
    first, and return its ID. It is about the entities in about and the
    mentions in mentions, and only names those in names and in
    mentions_only, and says what those in things are. start gives the hour a
    day starts by the settings."""
    with database.writing() as unit:
        run = unit.connection.execute("SELECT max(id) FROM runs").fetchone(
            )[0] or unit.add_run(RUN)
        return shown_id("episode", episodes.written(unit, NewEpisode(
            run, kind, lasting, said_by, text, told_from, told_to,
            tuple(messages),
            {**dict.fromkeys(names, False), **dict.fromkeys(about, True)},
            {**dict.fromkeys(mentions, True),
             **dict.fromkeys(mentions_only, False)}, things=things), start))


# What was asked for the names that were mentioned before a message, and for
# the people, until an index had either in the order of the log. What waits
# since it was not taken is none of the first since then, but says all the same
# what a thing is.
_TAKEN = """episodes.id NOT IN (
                SELECT episode FROM refused_episodes WHERE not_taken)"""
_NUMBERED = f"""SELECT name, first_message, id, text, (
        SELECT what FROM episode_mentions AS said
            CROSS JOIN episodes ON episodes.id = said.episode
        WHERE said.alike = latest.alike AND said.what IS NOT NULL
            AND first_message < :before
        ORDER BY first_message DESC, episodes.id DESC LIMIT 1)
    FROM (SELECT name, alike, first_message, id, text, row_number() OVER (
            PARTITION BY alike ORDER BY first_message DESC, episodes.id DESC)
            AS place
        FROM episode_mentions JOIN episodes ON id = episode
        WHERE first_message < :before AND {_TAKEN}) AS latest
    WHERE place = 1"""
_PEOPLE_NUMBERED = """SELECT id, version, first_message, episode
    FROM entity_profiles LEFT JOIN (
        SELECT entity, first_message, episode, row_number() OVER (
            PARTITION BY entity ORDER BY first_message DESC, episodes.id DESC)
            AS place
        FROM episode_entities JOIN episodes ON episodes.id = episode)
        ON entity = id AND place = 1
    ORDER BY id"""


def assert_mentioned_as_when_all_were_numbered(unit, before):
    """What a unit gives of the names mentioned before a message is what the
    statement above does, to the letter and in its order."""
    assert [(each.name, *each.last, each.text, each.what)
            for each in unit.mentioned(before)] == unit.connection.execute(
        _NUMBERED, {"before": before}).fetchall()


def assert_people_as_when_all_were_numbered(unit):
    """And what it gives of the people. Returns how many of them an episode
    names."""
    given = [(each.entity.number, each.entity.version,
              *(each.last or (None, None))) for each in unit.people()]
    assert given == unit.connection.execute(_PEOPLE_NUMBERED).fetchall()
    return sum(last is not None for *_, last in given)


def named(*names):
    """The mentions of a row, each a name, or a name and what the thing is."""
    return [dict(zip(("name", "what"), (each, None) if isinstance(each, str)
                     else each, strict=True)) for each in names]


def ended(database):
    """End the run that told left at work, as one that has completed."""
    with database.writing() as unit:
        unit.end_run(unit.last_run().number, MADE, None, 0)


def joined(database, *ids, text="What is known now.", event=None,
           told_from=None, told_to=None):
    """Write what is known of one thing, which these episodes are, each by its
    ID: a new event, or the next version of the one of this ID. Returns the
    event's ID."""
    def number(id):
        return int(id.split(":")[1])

    with database.writing() as unit:
        written, _ = events.written(
            unit, lambda: MADE, "decide_event", text, told_from, told_to,
            [*map(number, ids)], event and number(event))
    return shown_id("event", written)


def rows_of(connection):
    """Every row of every table, but for the indexes' own."""
    return {table: connection.execute(f"SELECT * FROM {table}").fetchall()
            for table, in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND sql "
                "NOT LIKE 'CREATE VIRTUAL%' AND name NOT LIKE '%\\_text\\_%' "
                "ESCAPE '\\' AND name NOT LIKE '%\\_characters\\_%' "
                "ESCAPE '\\'").fetchall()}


def pages_of(call, **asked):
    """Every page of a list, each by the cursor of the one before it."""
    pages = [call(**asked)]
    while pages[-1]["next"]:
        assert len(pages) < 50
        pages.append(call(**asked, cursor=pages[-1]["next"]))
    return pages


def state_of(path):
    """What changes when a file is written, or another takes its place, and
    stays when it is only read: a read may move the time of the last one."""
    found = path.stat()
    return (found.st_dev, found.st_ino, found.st_mode, found.st_size,
            found.st_mtime_ns, found.st_ctime_ns)


def size_of(result):
    """The characters of a result as the client gives it to the model."""
    return len(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
