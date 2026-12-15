"""Where the model's text comes from: a provider the host names, or a file
of outputs recorded for a case.

A source is opened for each case, on the case's memory, and asked for one
task's text at a time, with the task's name and attempt:

    "s1 extract 1"          a segment's EXTRACT
    "s1 decide 1"           its DECIDE
    "s1 update Ana Lima"    an entity's UPDATE
    "s1 update A & B"       a relationship's, the
                            names in alphabetical
                            order
    "decide day:20270111"   a day's pass, DECIDE
                            (day)
    "day:20270111 update    an UPDATE the pass
      Ana Lima"             queued
    "pattern week:20270111" a week's pattern step,
                            PATTERN
    "week:20270111 update   an UPDATE the step
      Ana Lima"             queued
    "rollup day:20270111"   a summary

A provider is a callable that is given a task's prompt and its schema and
gives the model's answer, {"text": ..., "usage": ...}, or a coroutine of
it, as the provider port's background call does. It is named on the
command line as MODULE:NAME. One that could not make the call raises
Unavailable. The set ships none: the host has the model.

A recording is a JSON file:

    {"case": "small-talk",
     "source": "hand-written",
     "outputs": {
       "s1 extract 1": [
         {"text": "{...}", "usage": {...}}]}}

Each name holds one entry for each attempt, in order. An entry is one of:

    {"text": "..."}     the model's text, given back
                        exactly as it was recorded
    {"json": {...}}     an output written by hand, in
                        which {"$message": "words"},
                        {"$entity": "Name"},
                        {"$episode": "words"} and
                        {"$event": "words"} stand for
                        the ID of the message of the
                        task's session, the entity, or
                        the live episode or event, that
                        holds them
    {"error": "..."}    a call that was made and failed

and may carry "usage", as the provider gave it. A run through a provider
saves "text" entries; a hand-written file may use either."""

import importlib
import inspect
import json
from datetime import datetime
from pathlib import Path

from .checks import all_messages


class Handed:
    """The task a call is for: its ID, its name, its attempt, from 1, and
    the session it belongs to, or None for a task of no session: a
    rollup, a day's pass, a week's pattern step and an UPDATE either
    queued."""

    def __init__(self, id, name, attempt, session):
        self.id, self.name, self.attempt, self.session = (id, name, attempt,
                                                          session)


class RecordingError(ValueError):
    """A recording that is not well formed, or not there."""


class ProviderError(ValueError):
    """A provider's name that names no callable."""


class Unavailable(Exception):
    """The source could not make the call: the task is released with no
    attempt counted, and the case stops with the reason, since the source
    will not answer within the run."""


def read_recording(path):
    try:
        recording = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise RecordingError(f"{path} cannot be read: {error}") from None
    if not isinstance(recording, dict) or \
            not isinstance(recording.get("case"), str) or \
            not isinstance(recording.get("outputs"), dict):
        raise RecordingError(f"{path} is not a recording: it needs case and "
                             "outputs")
    for name, entries in recording["outputs"].items():
        if not isinstance(entries, list) or not entries:
            raise RecordingError(f"{path}: {name} needs a list of entries")
        for entry in entries:
            if not isinstance(entry, dict) or \
                    len({"text", "json", "error"} & set(entry)) != 1 or \
                    set(entry) - {"text", "json", "error", "usage"}:
                raise RecordingError(
                    f"{path}: an entry of {name} holds one of text, json "
                    "or error, and may hold usage")
    return recording


class Replay:
    """Outputs recorded for each case, from a folder of recordings named
    for their cases, or one recording file. A replay is never unavailable:
    a recording that ends too soon stops its case alone."""

    describe = "replayed"
    unavailable = None

    def __init__(self, path):
        self.path = Path(path)
        self.outputs = {}
        self.used = set()
        self.palace = None

    def strays(self, names):
        """The recordings of the folder that no case of those named has,
        each by its file's name; none when the path is one file."""
        if not self.path.is_dir():
            return []
        return sorted(path.name for path in self.path.glob("*.json")
                      if path.stem not in names)

    def open(self, case, palace):
        self.palace = palace
        self.used = set()
        file = self.path / f"{case['name']}.json" if self.path.is_dir() \
            else self.path
        if not file.is_file():
            raise RecordingError(f"{self.path} holds no recording of "
                                 f"{case['name']}: there is no {file.name}")
        recording = read_recording(file)
        if recording["case"] != case["name"]:
            raise RecordingError(f"{file} is a recording of "
                                 f"{recording['case']}, not {case['name']}")
        self.outputs = recording["outputs"]

    async def call(self, prompt, schema, handed):
        entries = self.outputs.get(handed.name, [])
        if len(entries) < handed.attempt:
            raise Unavailable(f"the recording ends too soon: it holds no "
                              f"output for {handed.name}, attempt "
                              f"{handed.attempt}")
        self.used.add((handed.name, handed.attempt))
        entry = entries[handed.attempt - 1]
        if "error" in entry:
            raise RuntimeError(entry["error"])
        if "text" in entry:
            text = entry["text"]
        else:
            try:
                text = json.dumps(self._resolved(entry["json"], handed),
                                  ensure_ascii=False)
            except RecordingError as error:
                # A fault of the recording, not a call that failed.
                raise Unavailable(str(error)) from None
        return {"text": text, "usage": entry.get("usage")}

    def unused(self):
        """The recorded outputs that no task of the run asked for: a task's
        name when it was never asked for, and with an attempt when the task
        was, but not for that attempt."""
        listed = []
        for name, entries in self.outputs.items():
            asked = {attempt for used, attempt in self.used if used == name}
            if not asked:
                listed.append(name)
                continue
            listed += [f"{name}, attempt {attempt}"
                       for attempt in range(1, len(entries) + 1)
                       if attempt not in asked]
        return sorted(listed)

    def close(self):
        self.palace = None

    def _resolved(self, value, handed):
        """A hand-written output with its markers made IDs."""
        if isinstance(value, dict):
            if set(value) == {"$message"}:
                return self._message(value, handed)
            if set(value) == {"$entity"}:
                return self._entity(value)
            if set(value) == {"$episode"}:
                return self._one(self.palace._query(
                    "SELECT id FROM episodes WHERE replaced_by IS NULL "
                    "AND instr(lower(sentence), lower(?))",
                    (value["$episode"],)), value)
            if set(value) == {"$event"}:
                return self._one(self.palace._query(
                    "SELECT id FROM events WHERE replaced_by IS NULL "
                    "AND instr(lower(text), lower(?))",
                    (value["$event"],)), value)
            return {key: self._resolved(item, handed)
                    for key, item in value.items()}
        if isinstance(value, list):
            return [self._resolved(item, handed) for item in value]
        return value

    def _message(self, marker, handed):
        """The message of the task's session that holds the words, read
        through read_messages."""
        words = marker["$message"].casefold()
        return self._one([(message.id,) for message in
                          all_messages(self.palace)
                          if message.session == handed.session
                          and words in message.text.casefold()], marker)

    def _entity(self, marker):
        """The entity of the name, read through retrieve, which finds an
        entity by its name's key as the memory makes it."""
        try:
            rows = self.palace.retrieve(entity=marker["$entity"], limit=2)
        except ValueError as error:
            raise RecordingError(f"the marker {json.dumps(marker)} names no "
                                 f"one entity: {error}") from None
        found = [(int(row.id.split(":")[1]),) for row in rows[:1]
                 if row.kind == "entity"]
        return self._one(found, marker)

    @staticmethod
    def _one(found, marker):
        if len(found) != 1:
            raise RecordingError(f"the marker {json.dumps(marker)} names "
                                 f"{len(found)} rows, not one")
        return found[0][0]


class Live:
    """A provider the host names: one call for each task. Its answer is
    handed to the memory unread, which parses and checks it. When the
    provider could not make a call, unavailable holds the task and the
    reason, and the run ends with that case."""

    def __init__(self, provider, name):
        self.provider = provider
        self.describe = f"live, through the provider {name}"
        self.unavailable = None

    def open(self, case, palace):
        self.unavailable = None

    async def call(self, prompt, schema, handed):
        try:
            answer = self.provider(prompt, schema)
            if inspect.isawaitable(answer):
                answer = await answer
        except Unavailable as error:
            self.unavailable = f"{handed.name}: {error}"
            raise
        return answer

    def unused(self):
        return []

    def close(self):
        pass


def provider_named(name):
    """The callable a provider's name, MODULE:NAME, names, imported."""
    module, colon, attribute = name.partition(":")
    if not colon or not module or not attribute:
        raise ProviderError(f"a provider is named as MODULE:NAME, such as "
                            f"host.models:background, not {name!r}")
    try:
        found = importlib.import_module(module)
    except ImportError as error:
        raise ProviderError(f"the provider {name} cannot be imported: "
                            f"{error}") from None
    for part in attribute.split("."):
        try:
            found = getattr(found, part)
        except AttributeError:
            raise ProviderError(f"the provider {name} names nothing: "
                                f"{module} has no {attribute}") from None
    if not callable(found):
        raise ProviderError(f"the provider {name} is not callable")
    return found


class Recorder:
    """Keeps every output a source gives, so that a run can be saved as a
    recording and replayed with no model."""

    def __init__(self, case, describe):
        self.recording = {"case": case, "source": describe,
                          "made": datetime.now().astimezone().isoformat(
                              timespec="seconds"),
                          "outputs": {}}

    def keep(self, handed, entry):
        self.recording["outputs"].setdefault(handed.name, []).append(entry)

    def save(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{self.recording['case']}.json"
        path.write_text(json.dumps(self.recording, ensure_ascii=False,
                                   indent=2) + "\n", encoding="utf-8")
        return path
