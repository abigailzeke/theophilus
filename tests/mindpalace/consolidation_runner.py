"""A runner that drives a consolidation through the door: it takes each task
with next_task, answers it with an output the test supplies, and gives it
back with complete_task, until no task is pending.

An output may be text, sent as it is, or a JSON value whose markers, from
session_fixtures.py, are turned into ids first: a message
through read_messages, and an entity, an episode or an event through
retrieve, which gives only live rows. A SELECT's output is a marker too:
the page a fixture session gives for the correction whose sentence holds
its words, read once the task's input is, or "none" when the session gives
none.

A task is named as the tests name it: "extract 1", "select 1", "decide
1", "update Jonah Price", or "update Jonah Price & Fenwick" for a
relationship."""

import json
import re
from contextlib import contextmanager
from typing import NamedTuple

from session_fixtures import (
    AGENT,
    USER,
    Ent,
    Ep,
    Ev,
    Msg,
    Pair,
)

from mindpalace.store import open_store


# A selection that replaces nothing.
NONE = {"answer": "none"}

# S3's first DECIDE as it is answered while no correction is resolved
# before it: its correction is an episode like any other, and the event it
# makes replaces nothing.
S3_FIRST_DECIDE = {"events": [
    {"text": "Jonah Price moved to Fenwick in February 2026, not in March "
             "2026 as recorded before.",
     "episodes": [Ep("in February 2026")], "entities": [Ent(USER)],
     "pairs": [Pair(USER, "Fenwick")]}]}


def none_selected(task, name):
    """S3 with no correction resolved: each SELECT answered "none", its
    first DECIDE with no event replaced, and every other step left to the
    fixture."""
    if name.startswith("select"):
        return NONE
    return S3_FIRST_DECIDE if name == "decide 1" else None


class Selection(NamedTuple):
    """A SELECT's output as a fixture session gives it: by words of each
    correction's sentence, one output for each page of its selection. It
    is resolved once the task's correction and page are read."""
    task: int
    select: dict


def record(palace, session):
    """Names the parties, records a fixture session's messages, each with a
    conversation ID, and sets the segment size it is consolidated with."""
    palace.set_parties(AGENT, USER)
    for number, (time, sender, text, job) in enumerate(session.messages):
        palace.record_message(session.id, time, sender, text, job=job,
                              conversation_id=f"{session.id}-m{number + 1}")
    palace.set_settings({"segment_tokens": session.segment_tokens})


def resolve(palace, session, value):
    """A JSON value with each marker turned into the id it names. Each
    marker names exactly one row."""
    if isinstance(value, Selection):
        return resolve(palace, session, _selected(palace, value))
    if isinstance(value, Msg):
        found = [message.id for message in palace.read_messages(limit=1000)
                 if message.session == session and value.words in
                 message.text]
        assert len(found) == 1, f"{value} names {len(found)} messages"
        return found[0]
    if isinstance(value, Ent):
        return _one([row for row in palace.retrieve(entity=value.name)
                     if row.kind == "entity"], value)
    if isinstance(value, Ep):
        return _one(_holding(palace, "episode", value.words), value)
    if isinstance(value, Ev):
        return _one(_holding(palace, "event", value.words), value)
    if isinstance(value, dict):
        return {key: resolve(palace, session, item)
                for key, item in value.items()}
    if isinstance(value, list):
        return [resolve(palace, session, item) for item in value]
    return value


def _selected(palace, selection):
    """The output a fixture session gives a SELECT: the page its selections
    give for the correction whose sentence holds their words, or "none"
    when they give none."""
    _, input = task_input(palace, selection.task)
    [(sentence,)] = palace._query("SELECT sentence FROM episodes "
                                  "WHERE id = ?", (input["correction"],))
    found = [pages for words, pages in selection.select.items()
             if words in sentence]
    assert len(found) <= 1, f"{sentence!r} is given {len(found)} selections"
    return found[0][input["page"] - 1] if found else NONE


def _holding(palace, kind, words):
    """The live rows of a kind whose own text holds the words, from every
    page of a retrieval by them."""
    found, before = [], None
    while True:
        page = palace.retrieve(words=words, before=before)
        found += [row for row in page if row.kind == kind
                  and words in _recorded(row)]
        if not page or page[-1].kind != "more":
            return found
        before = page[-1].id


def _recorded(row):
    """A row's text as it was recorded: without the range in words that
    begins the text of a row whose range is not a moment."""
    if row.time is None:
        return re.sub(r"^\([^)]*\) ", "", row.text, count=1)
    return row.text


def _one(found, marker):
    assert len(found) == 1, f"{marker} names {len(found)} rows"
    return int(found[0].id.partition(":")[2])


def as_output(palace, session, value):
    """What complete_task is given: text as it is, or a JSON value with its
    markers resolved, written as JSON."""
    if isinstance(value, str):
        return value
    return json.dumps(resolve(palace, session, value), ensure_ascii=False)


def task_input(palace, task):
    """A task's kind and input, as the inspection reads them."""
    [(kind, input)] = palace._query(
        "SELECT kind, input FROM tasks WHERE id = ?", (task,))
    return kind, json.loads(input)


def owner_name(palace, input):
    """The name of the profile an UPDATE rewrites, as the fixtures name
    it."""
    if "entity" in input:
        return palace._query("SELECT name FROM entities WHERE id = ?",
                             (input["entity"],))[0][0]
    [(first, second)] = palace._query(
        "SELECT a.name, b.name FROM relationships "
        "JOIN entities AS a ON a.id = entity_a "
        "JOIN entities AS b ON b.id = entity_b WHERE relationships.id = ?",
        (input["relationship"],))
    return f"{first} & {second}"


def step_name(palace, task):
    """What a task is, as the tests name it."""
    kind, input = task_input(palace, task)
    if kind == "update":
        return f"update {owner_name(palace, input)}"
    return f"{kind} {input['segment']}"


def fixture(session):
    """An answer that gives the fixture session's good output for each
    step: for a SELECT, the page its selections give for the correction,
    or "none"."""
    def answer(task, name):
        kind, _, rest = name.partition(" ")
        if kind == "update":
            return session.update[rest]
        if kind == "select":
            return Selection(task.id, session.select)
        return getattr(session, kind)[int(rest) - 1]
    return answer


class Several(list):
    """Outputs for one step, one for each time it is taken, the last again
    for every later time."""


def answers(outputs, otherwise=None):
    """An answer that gives the output named for a step, by its name, and
    for any other step what otherwise gives, or a failed test when there is
    no otherwise."""
    given = {name: list(output) if isinstance(output, Several) else [output]
             for name, output in outputs.items()}

    def answer(task, name):
        if name in given:
            waiting = given[name]
            return waiting.pop(0) if len(waiting) > 1 else waiting[0]
        if otherwise is None:
            raise AssertionError(f"no output is given for {name}")
        return otherwise(task, name)
    return answer


def drive(palace, consolidation, answer, session=None, until=None):
    """Takes and answers tasks until none is pending, or until the task
    named until is handed out, which is then given back, running. Gives
    the trace, each task taken by its name with the consolidation's state
    after it was answered, and that task, or None."""
    trace = []
    while (task := palace.next_task()) is not None:
        name = step_name(palace, task.id)
        if name == until:
            return trace, task
        output = as_output(palace, session, answer(task, name))
        palace.complete_task(task.id, output)
        trace.append((name, palace.consolidation(consolidation)["state"]))
    return trace, None


def consolidate(palace, session, answer=None, until=None):
    """Records a fixture session, begins its consolidation and drives it,
    answering each step with answer(task, name), or with the fixture's good
    output where answer gives None or is not given. Gives the
    consolidation, the trace and the task named until, or None."""
    record(palace, session)
    consolidation = palace.begin_consolidation(session.id)
    good = fixture(session)

    def chosen(task, name):
        output = answer(task, name) if answer is not None else None
        return good(task, name) if output is None else output

    trace, task = drive(palace, consolidation, chosen, session.id, until)
    return consolidation, trace, task


@contextmanager
def beside(palace, key):
    """A unit of a second store opened on the palace's directory, for a
    write no operation of the door can make, such as a state that one task
    at a time leaves unreachable, or one the adapter refuses behind logic:
    committed when the block ends."""
    store = open_store("sqlite", palace.directory, key)
    try:
        with store.write() as unit:
            yield unit
    finally:
        store.close()


def tables(palace):
    """Every table of the memory's own, as the database lists them, so that
    a snapshot of "nothing was half written" takes in a table added later
    too: all but those of full-text search, which follow the others and
    whose bytes depend on the order rows were written in."""
    return [name for (name,) in palace._query(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name NOT LIKE '%\\_fts%' ESCAPE '\\' ORDER BY name")]


def reasons(palace, task):
    """The reasons kept for a task's next attempt."""
    [(stored,)] = palace._query("SELECT reasons FROM tasks WHERE id = ?",
                                (task,))
    return json.loads(stored)


def listed(palace, task):
    """A task as the door lists it."""
    [found] = [row for row in palace.tasks(limit=1000) if row["id"] == task]
    return found


def section(prompt, tag):
    """The real input in a block of a prompt, after any example's."""
    return prompt.rsplit(f"<{tag}>\n", 1)[1].split(f"\n</{tag}>", 1)[0]


_MESSAGE_ID = re.compile(r'^<message id="(\d+)"', re.MULTILINE)


def message_ids(prompt):
    """The ids of the messages an EXTRACT's prompt gives to extract from,
    in order."""
    return [int(id) for id in _MESSAGE_ID.findall(section(prompt,
                                                          "messages"))]


# Words a rule's own wording holds, which an output may hold too: the keys
# of the outputs' schemas, which a rule names in its path, and the values a
# rule lists as the ones allowed.
RULE_WORDS = {"new_entities", "name", "aliases", "index_line", "episodes",
              "sentence", "kind", "entities", "message", "when", "from",
              "events", "text", "pairs", "facts", "state", "essence",
              "for_each_other", "happening", "correction"}


def no_words_in_the_error(palace, task, sent):
    """The error the door lists for a refused output holds no string of the
    output sent and no entity's name, which the prompt shows."""
    error = listed(palace, task)["error"]
    assert error.startswith("the output was refused: ")
    names = [name for (name,) in palace._query("SELECT name FROM entities")]
    for text in _strings(sent) + names:
        text = text.strip()
        if len(text) > 2 and text not in RULE_WORDS:
            assert not re.search(rf"(?<!\w){re.escape(text)}(?!\w)",
                                 error), (text, error)


def _strings(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [found for key, item in value.items()
                for found in [key] + _strings(item)]
    if isinstance(value, list):
        return [found for item in value for found in _strings(item)]
    return []
