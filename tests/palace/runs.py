"""What the tests of a run share: a provider that does as a test tells it, the
time that a run waits, which the test holds, and a consolidation over a memory
of the test's own, which it starts and stops as the service does. No model is
called, and every message is invented."""

import threading
import time
from collections import deque
from datetime import UTC, datetime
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
from support import Lines, record

STATUS = next(tool.result for tool in TOOLS
              if tool.name == "consolidation_status")

NOW = datetime(2026, 12, 7, 12, 30, tzinfo=UTC)
AT = "2026-12-07T20:30:00.000+08:00"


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
        return [int(line[1:line.index("]")]) for line in
                self.part("messages") if line.startswith("[")]


NOTHING = {"new_entities": [], "episodes": []}


def told_in(message, text="Ines spoke.", **changed):
    """An episode of an answer, about the user, who is entity 1."""
    return {"text": text, "other_phrasings": [], "kind": "said",
            "lasting": False, "said_by": "user", "from": None, "to": None,
            "entities": [1], "new_entities": [], "mentions": [],
            "subjects": [1], "named_subjects": [],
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


class Model(Provider):
    """A provider that answers each call with the next of its answers, and
    once they are used up with otherwise. An answer is an output, an error to
    raise, or a function of what was asked that gives either."""

    label = "The stand-in"

    def __init__(self, *answers, otherwise=each_told):
        self.answers = deque(answers)
        self.otherwise = otherwise
        self.asked = []
        self.usage = None
        self.named = "small"
        self._stopped = threading.Event()
        self._begun = threading.Semaphore(0)

    def ready(self):
        return True

    def models(self):
        return ()

    def complete(self, function, prompt, schema, deadline, model):
        if self._stopped.is_set():
            raise ProviderUnavailable("The service is stopping.")
        asked = Asked(function, prompt, schema, deadline, model)
        self.asked.append(asked)
        self._begun.release()
        answer = self.answers.popleft() if self.answers else self.otherwise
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
        """Wait until one call more has reached it."""
        assert self._begun.acquire(timeout=30)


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
            database, self.choices, functions(segment, clock), self.log,
            release, self.told.append, clock, self.waits)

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
