"""What the tests of a session's context put in the memory.

Messages go through the door, and so do episodes, events, their
replacements and the days' summaries: happened() records a message for
each episode, at the time the test gives it, and drives the session's
consolidation with the runner, answering EXTRACT, SELECT, DECIDE and
UPDATE as the test says; summarised() works a rollup of the days. What no
operation of the door can write goes round it, through a second store
opened on the palace's directory: a name or a party that the door's checks
would refuse, and a write the adapter refuses behind logic."""

import itertools
from datetime import datetime
from typing import NamedTuple

from session_fixtures import CET, USER, Ent, episode
from consolidation_runner import NONE, Selection, beside, drive
from rollup_support import rolled_up

from mindpalace.logic.names import name_key
from mindpalace.store.port import Naming
from mindpalace.store.sqlite import driver

# The date of a message as EXTRACT gives it, to its day, its month or its
# year.
DATE_FORMS = {"day": "%Y-%m-%d", "month": "%Y-%m", "year": "%Y"}

# When the days are summarised: 23:00 on Thursday 10 December, when every
# day before it has ended.
SUMMARISED = datetime(2026, 12, 10, 23, 0, tzinfo=CET)

_diaries = itertools.count(1)


def at(day, hour=12, minute=0, second=0):
    """A time in December 2026, in Central Europe."""
    return datetime(2026, 12, day, hour, minute, second, tzinfo=CET)


class Happening(NamedTuple):
    """An episode as a test gives it: the time of the message it is said
    in, its sentence, when it happened, its kind, and the names of the
    entities it concerns. when is None for a moment at its message; "day",
    "month" or "year" for the whole day, month or year its message falls
    in; or a "when" as EXTRACT writes one, a date, a pair of dates or a
    stated time of day."""
    time: datetime
    sentence: str
    when: object = None
    kind: str = "happening"
    entities: tuple = (USER,)


class Joined(NamedTuple):
    """An event as a test gives it: its text, the sentences of the
    episodes it joins, the names of the entities and pairs it changed, and
    the text of the event it replaces, if any."""
    text: str
    sentences: tuple
    entities: tuple = (USER,)
    pairs: tuple = ()
    replaces: str | None = None


class New(NamedTuple):
    """A new entity as EXTRACT gives it."""
    name: str
    index_line: str
    aliases: tuple = ()


def happened(palace, session, happenings, events=(), profiles=None,
             new=(), replacing=None):
    """Records a message for each happening, at its time, and drives the
    session's consolidation through the door: its EXTRACT gives the new
    entities and each happening's episode, said in the happening's own
    message, at its moment or dated by it; each SELECT of a correction
    with a candidate replaces the live episode of the sentence replacing
    gives for the correction's sentence, or nothing; its DECIDE joins the
    events; and each UPDATE writes the profile profiles gives, by the name
    the runner gives the step, or one fact. The session is one segment.
    Gives the ids of the episodes, in the order of happenings."""
    said = [palace.record_message(session, happening.time, "user",
                                  happening.sentence).id
            for happening in happenings]
    consolidation = palace.begin_consolidation(session)
    new_names = {entity.name for entity in new}
    extract = {
        "new_entities": [{"name": entity.name,
                          "aliases": list(entity.aliases),
                          "index_line": entity.index_line}
                         for entity in new],
        "episodes": [episode(
            happening.sentence,
            [name if name in new_names else Ent(name)
             for name in happening.entities],
            message, _when(happening), happening.kind)
            for happening, message in zip(happenings, said)]}

    def answer(task, name):
        if name == "extract 1":
            return extract
        if name == "decide 1":
            return {"events": [{
                "text": event.text,
                "episodes": [episode_id(palace, sentence)
                             for sentence in event.sentences],
                "entities": [Ent(entity) for entity in event.entities],
                "pairs": [[Ent(first), Ent(second)]
                          for first, second in event.pairs]} | (
                {} if event.replaces is None else
                {"replaces": event_id(palace, event.replaces)})
                for event in events]}
        kind, _, owner = name.partition(" ")
        if kind == "select":
            if not replacing:
                return NONE
            return Selection(task.id, {
                correction: [{"answer": episode_id(palace, older)}]
                for correction, older in replacing.items()})
        assert kind == "update", f"{name}: a test's session is one segment"
        return (profiles or {}).get(owner) or _one_fact(owner)

    if consolidation is not None:
        drive(palace, consolidation, answer, session)
        assert palace.consolidation(consolidation)["state"] == "done"
    return [episode_id(palace, happening.sentence)
            for happening in happenings]


def episode_id(palace, sentence):
    [(id,)] = palace._query("SELECT id FROM episodes WHERE sentence = ?",
                            (sentence.strip(),))
    return id


def event_id(palace, text):
    [(id,)] = palace._query("SELECT id FROM events WHERE text = ?",
                            (text.strip(),))
    return id


def profile(facts, index_line, relationship=False):
    """An UPDATE's output: its facts, and nothing in its other parts."""
    output = {"facts": list(facts), "state": [], "essence": []}
    if relationship:
        output["for_each_other"] = []
    return output | {"index_line": index_line}


def diary(day):
    """The sentence of the row summarised() records on a day."""
    return f"Jonah Price kept a diary on {day:%A} {day.day}."


def summarised(palace, texts):
    """Writes the summary of each day of December that texts gives, by its
    date, through the door: a row of its own on each day, said at noon in
    a session of its own, so that the day holds something; then a rollup
    of the days due at SUMMARISED, each worked with its text, or a summary
    of its own for a day texts does not give. The clock is left at
    SUMMARISED."""
    happened(palace, f"s-diary-{next(_diaries)}", [
        Happening(at(day.day), diary(day)) for day in sorted(texts)])
    rolled_up(palace, "day", SUMMARISED, {
        f"day:{day:%Y%m%d}": {"summary": text}
        for day, text in texts.items()})


def renamed(palace, key, entity, name):
    """Gives an entity a name the door would refuse, as a memory might
    hold from before its checks: round the door."""
    with beside(palace, key) as unit:
        [held] = unit.entities([entity])
        unit.rename_entities([Naming(entity, name, name_key(name),
                                     held.other_names)])


def made_round(palace, key, entities=(), pairs=()):
    """Makes each entity, a New, as the host makes one, and each pair's
    relationship, by the two ids, lower first: round the door, which makes
    an entity only once the parties are named, and a relationship only
    when an event changes it."""
    with beside(palace, key) as unit:
        for entity in entities:
            unit.add_entity(entity.name, name_key(entity.name),
                            entity.aliases, entity.index_line, None)
        for first, second in pairs:
            unit.add_relationship(first, second, None)


def statement_round(palace, key, statement):
    """Runs one statement through a second store's own connection, as the
    SQLite adapter's tests run theirs: round the door and round the port,
    to show what the adapter refuses behind logic."""
    with beside(palace, key) as unit:
        with driver.translated():
            unit._rows(statement)


def _when(happening):
    """A happening's "when" as EXTRACT gives it: None for a moment at its
    message, the date of its message to its day, month or year, or what
    the test wrote out."""
    if isinstance(happening.when, str) and happening.when in DATE_FORMS:
        return happening.time.strftime(DATE_FORMS[happening.when])
    return happening.when


def _one_fact(owner):
    return profile([f"{owner} is in the record."], f"{owner}, recorded.",
                   relationship=" & " in owner)
