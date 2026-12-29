"""What the tests of a run share: a provider that does as a test tells it, the
time that a run waits, which the test holds, and a consolidation over a memory
of the test's own, which it starts and stops as the service does. No model is
called, and every message is invented."""

import json
import threading
import time
from collections import deque
from contextlib import contextmanager
from datetime import UTC, datetime
from itertools import zip_longest
from typing import NamedTuple

import jsonschema

from palace.core.choices import Choices
from palace.core.consolidation import Consolidation, functions
from palace.core.memory import Memory
from palace.inbound.tools import TOOLS
from palace.ports.provider import (
    CallFailed,
    Completion,
    Provider,
    ProviderUnavailable,
    Tokens,
)
from palace.settings import SettingsReader
from support import PROFILE_TOKENS, Lines, record

STATUS = next(tool.result for tool in TOOLS
              if tool.name == "consolidation_status")

NOW = datetime(2026, 12, 7, 12, 30, tzinfo=UTC)
AT = "2026-12-07T20:30:00.000+08:00"


def number_of(line):
    """The number that a line of a prompt begins with."""
    return int(line[1:line.index("]")])


class Asked(NamedTuple):
    function: str
    prompt: str
    schema: dict
    deadline: float
    model: str | None

    def part(self, tag):
        """What stands in a part of the prompt, by its lines."""
        held = self.prompt.rsplit(f"<{tag}>\n", 1)[1].split(f"\n</{tag}>")[0]
        return held.splitlines()

    @property
    def reasons(self):
        """The reasons that end the prompt, a line each, or none."""
        held = self.prompt.rsplit("</messages>\n\n", 1)[1]
        return [line for line in held.split("\n") if line]

    @property
    def numbers(self):
        """The numbers of the messages that are given to be read."""
        return [number_of(line) for line in self.part("messages")
                if line.startswith("[")]

    @property
    def episodes(self):
        """The numbers of the episodes that are to be decided about."""
        return [number_of(line) for line in self.part("episodes")]

    @property
    def told(self):
        """The IDs of the records that an update is given, those of what has
        changed first, and each once."""
        return [*dict.fromkeys(
            line[1:line.index("]")] for tag in ("changed_records",
                                                "new_records")
            for line in self.part(tag) if line.startswith("["))]

    @property
    def joins(self):
        """The episodes of each join that is asked about, by its number."""
        held = {}
        for line in self.part("joins"):
            if line.startswith("Join "):
                held[number := int(line[5:])] = []
            elif line.startswith("["):
                held[number].append(number_of(line))
        return held


NOTHING = {"new_entities": [], "episodes": []}


def told_in(message, text="Ines spoke.", **changed):
    """An episode of an answer, about the user, who is entity 1."""
    return {"text": text, "other_phrasings": [], "kind": "said",
            "lasting": False, "said_by": "user", "from": None, "to": None,
            "entities": [1], "new_entities": [], "mentions": [],
            "things": [], "subjects": [1], "named_subjects": [],
            "messages": [message] if isinstance(message, int)
            else list(message), **changed}


def new(name, *others, line="Someone."):
    return {"name": name, "other_names": list(others), "line": line}


def answered(*episodes, people=()):
    return {"new_entities": list(people), "episodes": list(episodes)}


def each_told(asked):
    """An answer with an episode for each message that is given, which says
    its number."""
    return answered(*(told_in(number, f"Ines sent message {number}.")
                      for number in asked.numbers))


def decision(*joins, moments=(), pending=(), relationships=()):
    """An answer of decide. A join is its event, or None, and its episodes;
    and a moment its number and its episodes."""
    return {"joins": [{"event": event, "episodes": list(episodes)}
                      for event, *episodes in joins],
            "relationships": list(relationships),
            "moments": [{"moment": number, "episodes": list(episodes)}
                        for number, *episodes in moments],
            "pending": list(pending)}


def known(asked, *not_one, **more):
    """An answer of decide_event by which every join is one thing, but for
    those of these numbers. The text of each event says of which episodes it
    is known."""
    return {"events": [{
        "join": number, "one_thing": number not in not_one,
        "text": None if number in not_one else
        f"Known of {' '.join(map(str, episodes))}.", "from": None,
        "to": None, **more} for number, episodes in asked.joins.items()]}


def nothing_joined(asked):
    """What either function of the deciding is answered with where a test says
    nothing of it."""
    return known(asked) if asked.function == "decide_event" else decision()


def edit(find, replace, *because, part="facts"):
    return {"part": part, "find": find, "replace": replace,
            "because": list(because)}


def updated(asked, *edits, line=None, left_out=None, **names):
    """An answer of either update. What no edit is a reason for is left out,
    where the test does not say otherwise, and two who have no profile yet are
    given a line."""
    because = {id for each in edits for id in each["because"]}
    named = {} if asked.function == "update_relationship_profile" else {
        "name": None, "other_names": None, **names}
    return {"edits": list(edits), **named, "line": line or (
        None if asked.part("profile_line") else "Two who met."),
        "left_out": [id for id in asked.told if id not in because]
        if left_out is None else left_out}


def taken_in(asked):
    """An answer by which a profile says each thing that it is told of, a
    paragraph of the facts for each, and nothing more of what it is not to say
    any longer. What has changed takes the place of what the facts say by
    it."""
    facts, was, edits = asked.part("profile_facts"), [], []
    lines = [*filter(None, asked.part("changed_records"))]
    for line, after in zip_longest(lines, lines[1:], fillvalue=""):
        id, said = line[1:].split("] ", 1)
        told, _, text = said.partition(": ")
        if told in ("was", "its day has passed"):
            was.append((id, text))
        # How it is now is followed by with whom it is kept, where it has gone.
        if told == "was" or "] is kept " in after:
            continue
        gone = told.startswith(("is kept", "its day"))
        finds = [each for each in was if each[1] in facts] or [(id, "")] * (
            not gone)
        edits += [edit(before, "" if gone or place else text, each)
                  for place, (each, before) in enumerate(finds)]
        was = []
    for line in filter(None, asked.part("new_records")):
        id, said = line[1:].split("] ", 1)
        edits.append(edit("", said.split(": ", 1)[1], id))
    return updated(asked, *edits)


def unless(word, error, answer):
    """An answer as this one is, but for a prompt that holds the word: to that
    the error, wherever in it the word stands and whatever else is asked. So a
    provider judges what it is sent, which is the whole of a prompt and not
    the part of it that is asked about."""
    return lambda asked: error if word in asked.prompt else answer(asked)


def _topic(line):
    return line.rsplit(" ", 1)[1].rstrip(".")


def by_topic(asked):
    """Answers as somebody would for whom a thing is the last word of a text:
    what has the same is one thing."""
    if asked.function == "decide_event":
        lines = [line for line in asked.part("joins") if line[:1] == "["]
        topics = {number_of(line): _topic(line) for line in lines}
        return {"events": [{
            "join": number, "one_thing": True, "from": None, "to": None,
            "text": f"What is known of the {topics[episodes[0]]}."}
            for number, episodes in asked.joins.items()]}
    held, joins = {}, []
    for line in asked.part("same_day"):
        if line:
            event = line.split(": ")[0].partition(", event ")[2]
            held.setdefault(_topic(line), (set(), set()))[not event].add(
                int(event or number_of(line)))
    for place, tag in enumerate(("earlier_events", "earlier_episodes")):
        for line in filter(None, asked.part(tag)):
            held.setdefault(_topic(line), (set(), set()))[place].add(
                number_of(line))
    new = {}
    for line in asked.part("episodes"):
        new.setdefault(_topic(line), []).append(number_of(line))
    for topic, numbers in new.items():
        events, loose = held.get(topic, ((), ()))
        assert len(events) < 2, f"The {topic} has the events {events}."
        if events or len(loose) + len(numbers) > 1:
            joins.append((next(iter(events), None), *sorted(loose), *numbers))
    return decision(*joins)


class Model(Provider):
    """A provider that answers each call of extract with the next of its
    answers, and once they are used up with otherwise; each call of decide
    and of decide_event with the next of decides, and then with
    decides_otherwise; and each of an update of a profile with the next of
    updates, and then with updates_otherwise. An answer is an output, an error
    to raise, or a function of what was asked that gives either. asked has the
    calls of extract, decided those of the deciding, updated those of the
    updates, and calls all of them in their order."""

    label = "The stand-in"

    def __init__(self, *answers, otherwise=each_told, decides=(),
                 decides_otherwise=nothing_joined, updates=(),
                 updates_otherwise=updated):
        self.answers = deque(answers)
        self.otherwise = otherwise
        self.decides = deque(decides)
        self.decides_otherwise = decides_otherwise
        self.updates = deque(updates)
        self.updates_otherwise = updates_otherwise
        self.asked = []
        self.decided = []
        self.updated = []
        self.calls = []
        self.usage = None
        self.named = "small"
        self._stopped = threading.Event()
        self._begun = threading.Semaphore(0)
        self._deciding = threading.Semaphore(0)
        self._updating = threading.Semaphore(0)

    def ready(self):
        return True

    def models(self):
        return ()

    def complete(self, function, prompt, schema, deadline, model):
        if self._stopped.is_set():
            raise ProviderUnavailable("The service is stopping.")
        asked = Asked(function, prompt, schema, deadline, model)
        self.calls.append(asked)
        calls, begun, answers, otherwise = (
            self.asked, self._begun, self.answers, self.otherwise
            ) if function == "extract" else (
            self.decided, self._deciding, self.decides, self.decides_otherwise
            ) if function.startswith("decide") else (
            self.updated, self._updating, self.updates,
            self.updates_otherwise)
        calls.append(asked)
        begun.release()
        answer = answers.popleft() if answers else otherwise
        if callable(answer) and not isinstance(answer, type):
            answer = answer(asked)
        if isinstance(answer, BaseException):
            raise answer
        return Completion(answer, self.named, Tokens(30, 4), self.usage)

    def stop(self):
        self._stopped.set()

    def waits(self, asked):
        """An answer that never comes: the call ends with a stop alone."""
        assert self._stopped.wait(30)
        return CallFailed("The call was ended, since the service is stopping.")

    def begun(self):
        """Wait until one call more of extract has reached it."""
        assert self._begun.acquire(timeout=30)

    def deciding(self):
        """Wait until one call more of the deciding has."""
        assert self._deciding.acquire(timeout=30)

    def updating(self):
        """Wait until one call more of an update has."""
        assert self._updating.acquire(timeout=30)


class Gate:
    """An answer that a test holds back until it opens the gate."""

    def __init__(self, answer=each_told):
        self.answer = answer
        self.reached, self.opened = threading.Event(), threading.Event()

    def __call__(self, asked):
        self.reached.set()
        assert self.opened.wait(30)
        return self.answer(asked) if callable(self.answer) else self.answer

    def wait(self):
        assert self.reached.wait(30)


class Waits:
    """The time that a run waits, which passes at once, or once the test says
    so where it holds it. asked has the seconds of each wait."""

    def __init__(self):
        self.asked = []
        self.held = False
        self.reached = threading.Event()

    def __call__(self, event, seconds):
        self.asked.append(seconds)
        self.reached.set()
        until = time.monotonic() + 30
        while self.held and not event.wait(0.002):
            assert time.monotonic() < until
        return event.is_set()


class _Told:
    """A unit that says what it was asked for."""

    def __init__(self, unit, asked):
        self._unit, self._asked = unit, asked

    def __getattr__(self, name):
        self._asked.append(name)
        return getattr(self._unit, name)


class Units:
    """The units that the thread of a run opens from now on: asked has for
    each, in their order, the names of what it was asked for, and open is how
    many are open."""

    def __init__(self, run, monkeypatch):
        self.asked, self.open = [], 0
        for kind in ("reading", "writing"):
            monkeypatch.setattr(run.database, kind, self._seen(
                run, getattr(run.database, kind)))

    def _seen(self, run, units):
        @contextmanager
        def opened(*given):
            with units(*given) as unit:
                if threading.current_thread() is not run.itself._thread:
                    yield unit
                    return
                self.open += 1
                self.asked.append([])
                try:
                    yield _Told(unit, self.asked[-1])
                finally:
                    self.open -= 1
        return opened


class Runs:
    """A consolidation over a database, and what it is asked."""

    def __init__(self, database, settings_file, model=None, *,
                 release="0.5.0", log=None, segment=1880, clock=lambda: NOW,
                 **variables):
        self.database = database
        self.settings = SettingsReader(settings_file, variables)
        self.model = model or Model()
        self.log = log or Lines()
        self.waits = Waits()
        self.told = []
        self.memory = Memory(
            database, lambda: self.settings.read().day_start_hour, self.log)
        self.choices = Choices(self.settings, {"claude_code": self.model},
                               self.log, self.memory)
        self.itself = Consolidation(
            database, self.choices, functions(segment, PROFILE_TOKENS, clock),
            self.log, release, self.told.append, clock, self.waits)

    def start(self):
        self.itself.start()
        return self

    def stop(self):
        """Stop it as the service does."""
        self.itself.stop()
        self.model.stop()
        self.itself.join()

    def say(self, *texts, **shared):
        """Record messages, each under a key of its own."""
        with self.database.reading(60, lambda: False) as unit:
            count = unit.newest_message()
        return [record(self.memory, text, key=f"{count + place}", **shared)[0]
                for place, text in enumerate(texts, 1)]

    def ask(self, through=None, **more):
        """Ask for a run, up to the newest message where none is named."""
        if through is None:
            with self.database.reading(60, lambda: False) as unit:
                through = unit.newest_message()
        return self.itself.request_consolidation(**{
            "through": f"message:{through}", "time": AT,
            "requested_by": "user", **more})

    def status(self, given):
        """The state of a run, which every time holds to the tool's
        schema."""
        held = self.itself.consolidation_status(given["task_id"])
        jsonschema.validate(held, STATUS)
        return held

    def ended(self, given):
        """The state of a run once it has ended."""
        until = time.monotonic() + 60
        while (held := self.status(given))["state"] == "working":
            assert time.monotonic() < until, held
            time.sleep(0.002)
        return held

    def run(self, through=None, **more):
        """Ask for a run, and wait for its end."""
        return self.ended(self.ask(through, **more))

    def episodes(self):
        """Every episode, in the order it was written."""
        with self.database.reading(60, lambda: False) as unit:
            return [unit.episode(number) for number in
                    range(1, unit.newest_episode() + 1)]

    def read(self):
        """The messages that have an episode, by their numbers, one for each
        episode."""
        return sorted(number for episode in self.episodes()
                      for number in episode.messages)

    def loose(self):
        """The episodes about which no decision was kept, by their numbers, as
        the steps of every run say it."""
        with self.database.reading(60, lambda: False) as unit:
            read = unit.connection.execute
            left = {number for number, in read("SELECT id FROM episodes")}
            for answer, in read(
                    "SELECT answer FROM steps WHERE function = 'decide'"):
                held = json.loads(answer)
                left.difference_update(
                    held["episodes"] if held["answer"] else ())
        return sorted(left)
