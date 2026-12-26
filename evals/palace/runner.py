"""A case of extract, run: its messages are recorded in a memory of its own,
in a folder that goes with it, and each of its days is a run of the service's
own consolidation. What a day before them left is written by the same way, out
of an answer that the case gives. The checks are then made on what the memory
holds.

The set is of extract alone, and here is where a run is made for it."""

import re
import tempfile
import time
from collections import namedtuple
from pathlib import Path

from palace.core.answers import EXTRACT
from palace.core.choices import Choices
from palace.core.consolidation import Consolidation, in_utc
from palace.core.extract import Extract
from palace.core.memory import Memory
from palace.outbound.sqlite import SqliteDatabase
from palace.settings import SettingsReader

from .sources import NOTHING, Replay

# An episode as a check sees it. about has the names of the people and of the
# mentions that it is about, and names those of all that it names. what has
# what stood beside each of its mentions once its day was read, and things what
# the model said in it that one is, though code may not have kept it.
Episode = namedtuple("Episode", "text kind lasting said_by begins ends names "
                                "mentions about messages what things")

# What a check is given: the episodes of each day that a model read, and the
# names of the people that the memory made of all.
Held = namedtuple("Held", "days people")

# What came of a case: whether each check passed, by its name, or why the run
# did not complete; and why an answer that passed none was refused.
Outcome = namedtuple("Outcome", "passed failure refused", defaults=((),))


class _Silent:
    def add(self, kind, **facts):
        pass


def run(case, provider):
    """Run a case, with provider for the days that a model reads. A segment
    is as large as the service has it where nobody sets it."""
    with tempfile.TemporaryDirectory() as folder:
        database = SqliteDatabase(Path(folder) / "memory.db",
                                  lambda: "5e" * 32)
        database.open()
        try:
            days, count = [], 0
            for day in case.days:
                # A given day whose message is read in parts has its answer in
                # the first of them.
                read = provider if day.answer is None else Replay(
                    [_in_its_form(day.answer)], NOTHING)
                count = _say(database, day.messages, count)
                failure = _consolidated(database, folder, read,
                                        day.messages[-1][0], count)
                if failure:
                    return Outcome({}, failure)
                if day.answer is None:
                    days.append(_episodes(database))
            with database.reading(60, lambda: False) as unit:
                people = [each.profile.name for each in unit.entities()
                          if each.role is None]
        finally:
            database.close()
    held = Held(days, people)
    return Outcome({check.name: bool(check.holds(held))
                    for check in case.checks}, None)


def _in_its_form(answer):
    """An answer that a case gives, in the form of the code it is run on, by
    the schema of extract alone: what a thing is stands beside its name, or,
    where there is no place for it, in the text, in which it is marked."""
    beside = "things" in EXTRACT["properties"]["episodes"]["items"][
        "properties"]

    def of(episode):
        text = re.sub(r"\{(.*?)\}", "" if beside else r"\1", episode["text"])
        return {name: value for name, value in {**episode, "text": text
                                                }.items()
                if beside or name != "things"}

    return {**answer, "episodes": list(map(of, answer["episodes"]))}


def _say(database, messages, count):
    memory = Memory(database, lambda: 4)
    for sent, sender, name, text in messages:
        count += 1
        memory.record_message(str(count), sent, sender, name, text)
    return count


def _consolidated(database, folder, provider, sent, through):
    """Consolidate the messages up to this one, and return why that failed,
    or None."""
    settings = SettingsReader(Path(folder) / "settings.json", {})
    choices = Choices(settings, {"claude_code": provider}, _Silent(),
                      Memory(database, lambda: 4))
    faults = []
    consolidation = Consolidation(
        database, choices, [Extract(settings.read().segment_tokens, in_utc)],
        _Silent(), "evaluation", faults.append)
    consolidation.start()
    try:
        task = consolidation.request_consolidation(
            f"message:{through}", sent, "user")["task_id"]
        while (state := consolidation.consolidation_status(task))[
                "state"] == "working":
            time.sleep(0.01)
    finally:
        consolidation.stop()
        consolidation.join()
    if faults:
        raise faults[0]
    if state["set_aside"]:
        return "a message could not be read"
    return state["failure"] and state["failure"]["message"]


def _episodes(database):
    """The episodes of the last run, each beside the answer it is out of."""
    with database.reading(60, lambda: False) as unit:
        last = unit.last_run().number
        held = [each for each in map(unit.episode, range(
            1, unit.newest_episode() + 1)) if each.run == last]
        said = [each for stored in unit.stored(last, "extract")
                if stored.step.answer for each in stored.step.answer[
                    "episodes"]]
    return [Episode(
        each.text, each.kind, each.lasting, each.said_by, each.told_from,
        each.told_to, {*each.names.values(), *each.mentions},
        {*each.mentions},
        {each.names[number] for number, about in each.entities.items()
         if about} | {name for name, about in each.mentions.items() if about},
        each.messages, getattr(each, "what", {}),
        {thing["name"]: thing["what"] for thing in answered.get("things", ())}
        ) for each, answered in zip(held, said, strict=True)]


