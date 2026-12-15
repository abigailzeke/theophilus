"""A small invented memory for the tests of retrieval, made through the
door: sessions recorded and consolidated by the runner, with outputs the
tests give in place of the model, and the ids of what they stored read
back by the inspection for tests.

    entities  1 Quill, 2 Jonah Price,
              3 Marta Kovač (also
              Marta), 4 Fenwick
    pairs     1 Quill and Jonah,
              2 Jonah and Marta,
              3 Jonah and Fenwick
    Mon 7     episodes apple and
              staff, of no event
    Tue 8     episode ache, of no
              event; event met, of
              the episode met, the
              whole day; event
              bakery, of the episode
              bakery
    Thu 10    event pottery; episode
              late, at 01:00 on Fri
              11, of no event
    Mar 2026  event moved, of the
              episode moved, the
              whole month

A row a correction replaced is replaced through the door, and a summary is
written by a rollup worked through it."""

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from session_fixtures import (
    CET,
    USER,
    Ent,
    Ep,
    Msg,
    Pair,
    Session,
    episode,
    profile,
)
from consolidation_runner import consolidate, resolve
from rollup_support import output, rolled_up

from mindpalace.logic.update import written_out


def at(day, hour=12, minute=0, month=12, year=2026):
    return datetime(year, month, day, hour, minute, tzinfo=CET)


def ids(found):
    return [row.id for row in found]


JONAH = profile(facts=["Jonah Price drives a van for the depot in "
                       "Fenwick."],
                index_line="A van driver at the depot in Fenwick.")
MARTA = profile(facts=["Marta Kovač runs the bakery on Mill Lane."],
                index_line="Jonah Price's neighbour, who runs the bakery "
                           "on Mill Lane.")
NEIGHBOURS = profile(facts=["Jonah Price and Marta Kovač are neighbours on "
                            "Orchard Row."],
                     index_line="Neighbours on Orchard Row.",
                     for_each_other=[])
HOME = profile(facts=["Jonah Price has lived in Fenwick since March "
                      "2026."],
               index_line="Jonah Price's home town.", for_each_other=[])

# The profiles as they are stored, written out.
JONAH_TEXT = written_out(JONAH, False)
MARTA_TEXT = written_out(MARTA, False)
NEIGHBOURS_TEXT = written_out(NEIGHBOURS, True)

WORLD = Session(
    id="w-1",
    segment_tokens=None,
    messages=[
        (at(7, 12, 30), "user", "Had an apple at lunch.", None),
        (at(7, 18, 5), "user", "The depot is short-staffed again. I moved "
         "to Fenwick in March, by the way.", None),
        (at(8, 19, 40), "user", "I've had a stomach ache all evening.",
         None),
        (at(8, 19, 45), "user", "Marta runs the bakery on Mill Lane, by the "
         "way. We met this morning.", None),
        (at(10, 20, 40), "user", "I start a pottery course on 9 January.",
         None),
        (at(11, 1, 0), "user", "I cannot sleep.", None),
    ],
    extract=[{
        "new_entities": [
            {"name": "Marta Kovač", "aliases": ["Marta"],
             "index_line": "Jonah Price's neighbour."},
            {"name": "Fenwick", "aliases": [],
             "index_line": "A market town."},
        ],
        "episodes": [
            episode("Jonah Price ate an apple at lunch.", [Ent(USER)],
                    Msg("apple")),
            episode("Jonah Price's depot is short-staffed.",
                    [Ent(USER)], Msg("short-staffed")),
            episode("Jonah Price has a stomach ache.",
                    [Ent(USER)], Msg("stomach")),
            episode("Jonah Price met his neighbour Marta Kovač.",
                    [Ent(USER), "Marta Kovač"], Msg("We met"),
                    "2026-12-08"),
            episode("Marta Kovač runs the bakery on Mill Lane.",
                    ["Marta Kovač"], Msg("bakery")),
            episode("Jonah Price starts a pottery course on 9 January "
                    "2027.", [Ent(USER)], Msg("pottery")),
            episode("Jonah Price cannot sleep.", [Ent(USER)],
                    Msg("sleep")),
            episode("Jonah Price moved to Fenwick.", [Ent(USER), "Fenwick"],
                    Msg("moved to Fenwick"), "2026-03"),
        ],
    }],
    decide=[{"events": [
        {"text": "Jonah Price met his neighbour Marta Kovač on 8 December "
                 "2026.",
         "episodes": [Ep("met his neighbour")],
         "entities": [Ent("Marta Kovač")],
         "pairs": [Pair(USER, "Marta Kovač")]},
        {"text": "Marta Kovač runs the bakery on Mill Lane.",
         "episodes": [Ep("runs the bakery")],
         "entities": [Ent("Marta Kovač")], "pairs": []},
        {"text": "Jonah Price starts a pottery course on 9 January 2027.",
         "episodes": [Ep("pottery course")], "entities": [Ent(USER)],
         "pairs": []},
        {"text": "Jonah Price moved to Fenwick in March 2026.",
         "episodes": [Ep("moved to Fenwick")], "entities": [Ent(USER)],
         "pairs": [Pair(USER, "Fenwick")]},
    ]}],
    update={
        USER: JONAH,
        "Marta Kovač": MARTA,
        f"{USER} & Marta Kovač": NEIGHBOURS,
        f"{USER} & Fenwick": HOME,
    },
)


def one(palace, sql, *parameters):
    [(found,)] = palace._query(sql, parameters)
    return found


def build_world(palace, key):
    """The world consolidated, and the ids of its rows by name."""
    consolidation, _, _ = consolidate(palace, WORLD)
    assert palace.consolidation(consolidation)["state"] == "done"

    def episode_id(words):
        return one(palace, "SELECT id FROM episodes WHERE instr(sentence, ?)",
                   words)

    def event_id(words):
        return one(palace, "SELECT id FROM events WHERE instr(text, ?)",
                   words)

    return SimpleNamespace(
        palace=palace, key=key, marta=3, fenwick=4, neighbours=2, home=3,
        apple=episode_id("apple"), staff=episode_id("short-staffed"),
        ache=episode_id("stomach"), met=episode_id("met his neighbour"),
        bakery=episode_id("runs the bakery"),
        pottery=episode_id("pottery"), late=episode_id("cannot sleep"),
        moved=episode_id("moved to Fenwick"),
        met_event=event_id("met his neighbour"),
        bakery_event=event_id("runs the bakery"),
        pottery_event=event_id("pottery"),
        moved_event=event_id("moved to Fenwick"))


@pytest.fixture
def world(palace, key):
    return build_world(palace, key)


# The sentences of a correction resolved: an event of two episodes, one of
# which a correction replaces, and the event replaced by one the correction
# joins.
WRONG = "Jonah Price goes to the pottery course on Tuesdays."
CLAY = "Jonah Price bought clay for the pottery course."
TUESDAYS = "Jonah Price's pottery course is on Tuesdays."
RIGHT = "Jonah Price goes to the pottery course on Wednesdays, not Tuesdays."
WEDNESDAYS = "Jonah Price's pottery course is on Wednesdays, not Tuesdays."


@pytest.fixture
def corrected(world):
    """The world with a correction resolved."""
    [wrong, clay], [tuesdays] = crowd(
        world.palace, [WRONG, CLAY], start=at(10, 20, 45),
        events=[(TUESDAYS, [WRONG, CLAY])])
    right, wednesdays = correct(world, "course on Tuesdays", RIGHT,
                                WEDNESDAYS)
    return SimpleNamespace(**vars(world), wrong=wrong, clay=clay,
                           tuesdays=tuesdays, right=right,
                           wednesdays=wednesdays)


_sessions = iter(range(2, 10_000))


def meet(palace, entities, sentence="Jonah Price wrote down some names."):
    """One more session consolidated through the door that brings in new
    entities, each a name, its other names and its index line, with one
    episode of the user that concerns them all, and no event. Gives their
    ids."""
    names = [name for name, _, _ in entities]
    session = Session(
        id=f"w-{next(_sessions)}", segment_tokens=None,
        messages=[(at(9, 5, 0), "user", "Some names.", None)],
        extract=[{"new_entities": [
            {"name": name, "aliases": list(others), "index_line": line}
            for name, others, line in entities],
            "episodes": [episode(sentence, [Ent(USER)] + names,
                                 Msg("Some names."))]}],
        decide=[{"events": []}], update={})
    consolidate(palace, session)
    return [one(palace, "SELECT id FROM entities WHERE name = ?", name)
            for name in names]


def change(palace, name, sentence, output, start=None):
    """One more session consolidated through the door: an episode of
    sentence that concerns the entity of name, an event of it that changes
    that entity, and its profile rewritten as output. Gives the event's
    id."""
    session = Session(
        id=f"w-{next(_sessions)}", segment_tokens=None,
        messages=[(start or at(9, 5, 30), "user", sentence, None)],
        extract=[{"new_entities": [], "episodes": [
            episode(sentence, [Ent(name)], Msg(sentence))]}],
        decide=[{"events": [{"text": sentence, "episodes": [Ep(sentence)],
                             "entities": [Ent(name)], "pairs": []}]}],
        update={name: output})
    consolidation, _, _ = consolidate(palace, session)
    assert palace.consolidation(consolidation)["state"] == "done"
    return one(palace, "SELECT id FROM events WHERE text = ?", sentence)


def crowd(palace, sentences, *, start=None, dates=None, events=False,
          kind="happening", replacing=None):
    """One more session consolidated through the door: a message for each
    sentence, a minute apart from start, at 06:00 on Wed 9 Dec unless
    given; an episode of each sentence, of kind, said in its own message,
    at its moment or with the "when" dates gives for it, written as
    EXTRACT writes one; for each correction among them, the
    episode replacing gives for its sentence, by id, selected and replaced;
    and the events that events names, each changing the user, with the
    user's profile written as the world writes it. events is True for an
    event of each episode, whose text is its sentence, or a list of the
    events' texts, each with the sentences of its episodes and, when it
    replaces one, the id of the event it replaces. Gives the ids of the
    episodes and of the events, in order."""
    start = start or at(9, 6, 0)
    if events is True:
        events = [(sentence, [sentence]) for sentence in sentences]
    events = events or []
    messages = [(start + timedelta(minutes=number), "user",
                 f"Note {number}: {sentence}", None)
                for number, sentence in enumerate(sentences)]
    episodes = [episode(sentence, [Ent(USER)], Msg(f"Note {number}:"),
                        dates[number] if dates else None, kind=kind)
                for number, sentence in enumerate(sentences)]
    session = Session(id=f"w-{next(_sessions)}", segment_tokens=None,
                      messages=messages,
                      extract=[{"new_entities": [], "episodes": episodes}],
                      decide=[None], update={USER: JONAH},
                      select={sentence: [{"answer": older}] for
                              sentence, older in (replacing or {}).items()})

    def answer(task, name):
        if name != "decide 1":
            return None
        written = _written(palace, "episodes", "sentence")
        return {"events": [{"text": text,
                            "episodes": [written[sentence]
                                         for sentence in members],
                            "entities": [Ent(USER)], "pairs": []}
                           | ({"replaces": replaces[0]} if replaces else {})
                           for text, members, *replaces in events]}

    consolidation, _, _ = consolidate(palace, session, answer)
    assert palace.consolidation(consolidation)["state"] == "done"
    found = _written(palace, "episodes", "sentence")
    made = [found[sentence] for sentence in sentences]
    if not events:
        return made, []
    found = _written(palace, "events", "text")
    return made, [found[text] for text, *_ in events]


def _written(palace, table, column):
    """The rows of the latest task that wrote to table, by their text."""
    task = one(palace, f"SELECT max(task) FROM {table}")
    return {text: id for id, text in palace._query(
        f"SELECT id, {column} FROM {table} WHERE task = ?", (task,))}


# When every period of the world has ended: the last week of 2026 ends on
# Sunday 3 January 2027.
AFTER = datetime(2027, 1, 5, 12, 0, tzinfo=CET)


def summarised(palace, kind, texts, patterns=None):
    """Every period of a kind that holds something summarised through the
    door, at AFTER, with the finer periods it waits for: a rollup requested
    and each task worked with the text texts gives for its period, by ID,
    or a summary of its own, and each week's pattern step with the output
    patterns gives for its week, or no pattern, the user's profile written
    as the world writes it when a pattern step queues its UPDATE."""
    rolled_up(palace, kind, AFTER, {
        period: output(period, text) for period, text in texts.items()},
        patterns, {USER: JONAH})


def correct(world, words, sentence, text):
    """A correction resolved through the door: one more session, whose
    correction, of sentence, replaces the live episode whose sentence holds
    words, and whose DECIDE replaces the event that episode joined with a
    new one, of text, which the correction joins and which changes the
    user. Gives the ids of the correction and of the new event."""
    palace = world.palace
    wrong = resolve(palace, None, Ep(words))
    older = one(palace, "SELECT event FROM episodes WHERE id = ?", wrong)
    [right], [replacement] = crowd(
        palace, [sentence], start=at(10, 21, 0), kind="correction",
        replacing={sentence: wrong}, events=[(text, [sentence], older)])
    return right, replacement


def page_through(palace, arguments, limit=30, before=None):
    """Every page of a key from before, each called with before set to the
    more row that ended the page before it, until a page ends with
    none."""
    pages = []
    while True:
        page = palace.retrieve(**arguments, before=before, limit=limit)
        pages.append(page)
        if not page or page[-1].kind != "more":
            return pages
        before = page[-1].id


def read(pages):
    """The ids of the rows of pages, their more rows left out."""
    return [row.id for page in pages for row in page if row.kind != "more"]


def counts(page):
    found = {}
    for row in page:
        found[row.kind] = found.get(row.kind, 0) + 1
    return found
