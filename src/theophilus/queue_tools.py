"""The agent's tools for the work queue, as the Tool server serves them:
their entries in its tool list, what each does with the arguments it is
called with, and every word the Model reads of the queue; and heard and
unanswered, by which the queue hears that the user answered, and that the
message that did may have no reply.

  queue_item   adds an item for the user, or replaces what an open one asks,
               and returns the open items, so that nothing is asked twice
  read_queue   returns the open items, or the ones settled last
  settle_item  takes an item off the queue, with what came of it

The first and the last change the queue, and do so only while a message is
being answered, and only for the agent itself: a subagent's call is refused,
and so is one whose caller cannot be told, by the call's ID. A subagent may
read the queue. While the queue's panel is hidden the user would not see an
item, so queue_item is refused with words that send the agent to the
conversation, and opening tells nothing; the other two tools go on as they
are. An item is about a file only where the user can open it: one under
OUTPUTS that theophilus.outputs opens. Each change is announced through the
Notices port once it is made.

An answer is never a permission, and queue_item's description says so: a
permission is asked of Guardrails, which reads nothing of the queue.

A call comes to a Said: a word of RESULTS, which the log keeps, and the text
the Model reads. opening is what the agent is told of the queue as a
conversation of its own begins: the items that wait for the user, and those
the user has answered and the agent has not settled. The user answers in the
conversation, by a message that quotes the items, and heard marks each as
answered, and announces it, whether the queue's panel is shown or hidden. It
settles none: that is the agent's alone. An answer stands only with its
message, so where one has ended with no reply, unanswered has the items it
answered wait for the user again, and announces that too."""

import json
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from theophilus.outputs import Outputs
from theophilus.plain_text import LINE_LENGTH, is_line
from theophilus.ports.files import OUTPUTS, Files
from theophilus.ports.notices import QUEUE, Notices
from theophilus.work_queue import (
    ABOUT_A_FILE,
    ANSWER,
    COMMENT,
    FULL,
    KINDS,
    MOST_OPEN,
    NO_ITEM,
    REVIEW,
    SETTLED_KEPT,
    TIMES,
    Answered,
    Asked,
    Item,
    QueueRefused,
    QueueUnread,
    WorkQueue,
)

# The tools' names on the Tool server, in the order it lists them.
QUEUE_TOOL = "queue_item"
READ_TOOL = "read_queue"
SETTLE_TOOL = "settle_item"
QUEUE_TOOLS = (QUEUE_TOOL, READ_TOOL, SETTLE_TOOL)

_NUMBER = {"type": "integer", "minimum": 1}
_TEXT = {"type": "string", "minLength": 1, "maxLength": LINE_LENGTH}


def _tool(name: str, description: str, properties: Mapping[str, Any],
          *required: str) -> dict[str, Any]:
    """A tool's entry in the tool list."""
    return {"name": name, "description": description, "inputSchema": {
        "type": "object", "properties": dict(properties),
        "required": list(required), "additionalProperties": False}}


# Each tool's entry: its description and the JSON Schema of its arguments.
ENTRIES = (
    _tool(QUEUE_TOOL,
          "Adds one question to the user's work queue, on the dashboard, "
          "which the user reads in their own time and answers in the "
          "conversation; or, given item, replaces an open one, which then "
          "waits for the user again. Use it for what can wait, and ask in "
          "the conversation what you cannot go on without. Word it to be "
          "answered without reading anything else. An answer is never a "
          "permission. Returns the open items.",
          {"item": {**_NUMBER, "description": "The number of the open item "
                    "to replace, whole. Leave it out to add one."},
           "kind": {"type": "string", "enum": list(KINDS), "description":
                    f"{ANSWER}: a question. {REVIEW}: a file to approve or "
                    f"send back. {COMMENT}: a file to say something about."},
           "question": {**_TEXT, "description": "What is asked, in one line."},
           "recommendation": {**_TEXT, "description":
                              "The answer you recommend, in one line, worded "
                              "as the user would say it."},
           "why": {**_TEXT, "description":
                   "Why you recommend it, in one line."},
           "file": {"type": "string", "description":
                    "The path of the file the item is about, under "
                    f"{OUTPUTS}/ in the Workspace, absolute or relative to "
                    f"the Workspace. {REVIEW} and {COMMENT} need one."}},
          "kind", "question"),
    _tool(READ_TOOL,
          "Reads the open items of the user's work queue in the order "
          "asked; or, given settled, the latest settled.",
          {"settled": {**_NUMBER, "maximum": SETTLED_KEPT, "description":
                       "How many of the items settled last to read, in "
                       "place of the open ones."}}),
    _tool(SETTLE_TOOL,
          "Takes an item off the user's work queue, once what its answer "
          "asks is done or it no longer matters.",
          {"item": {**_NUMBER, "description": "The item's number."},
           "outcome": {**_TEXT, "description":
                       "What came of it, in one line."}},
          "item", "outcome"),
)

# What a call may come to, each a word its log entry keeps: done, or why it
# was not. FULL and NO_ITEM are the queue's own.
QUEUED = "queued"
CHANGED = "changed"
SETTLED = "settled"
READ = "read"
EMPTY = "empty"
BAD_ARGUMENTS = "bad_arguments"
NO_TURN = "no_turn"
FROM_SUBAGENT = "from_subagent"
UNKNOWN_CALLER = "unknown_caller"
HIDDEN = "hidden"
NO_FILE = "no_file"
UNAVAILABLE = "queue_unavailable"
DONE = frozenset({QUEUED, CHANGED, SETTLED, READ, EMPTY})

# What the Model reads for each word that is no refusal of an argument.
UNCHANGED = "The work queue was not changed: "
NONE_OPEN = "The work queue has no open item."
NONE_SETTLED = "No item of the work queue has been settled yet."
TOLD = {
    QUEUED: "Item {item} is in the work queue. The open items:",
    CHANGED: "Item {item} is changed. The open items:",
    SETTLED: "Item {item} is settled, and off the work queue.",
    NO_TURN: UNCHANGED + "no message is being answered. It can be changed "
                         "only while you reply to one.",
    FROM_SUBAGENT: UNCHANGED + "only the agent changes it, and a subagent "
                               "made this call. Put what you would ask in "
                               "your answer to the agent.",
    UNKNOWN_CALLER: UNCHANGED + "only the agent changes it, and who made "
                                "this call could not be told. Ask in the "
                                "conversation.",
    HIDDEN: UNCHANGED + "the user has hidden it. Ask in the conversation.",
    FULL: UNCHANGED + f"it holds {MOST_OPEN} open items, the most it can. "
                      f"Settle the ones that are done with {SETTLE_TOOL} "
                      "first, or ask in the conversation.",
    NO_ITEM: UNCHANGED + f"it has no open item of that number. {READ_TOOL} "
                         "gives the open ones.",
    NO_FILE: UNCHANGED + f"file is the path of a file under {OUTPUTS}/ in "
                         "the Workspace that can be presented to the user, "
                         f"and {REVIEW} and {COMMENT} need one.",
    UNAVAILABLE: "The work queue could not be read or written, and nothing "
                 "in it was changed. Ask in the conversation.",
}
SET_ASIDE = ("The queue before it could not be read: its file is kept "
             "beside the new one, and the numbers begin again. ")
RESULTS = frozenset({*DONE, *TOLD, BAD_ARGUMENTS})

# What the Model reads for an argument refused, by the argument.
TAKES = "{tool} takes {names}, and no other argument."
WHAT_IT_IS = {
    "item": "item is the number of an item, a whole number.",
    "kind": f"kind is {ANSWER}, {REVIEW} or {COMMENT}.",
    "file": "file is a path, a string.",
    "settled": f"settled is a whole number from 1 to {SETTLED_KEPT}.",
    **{name: f"{name} is one line of 1 to {LINE_LENGTH} characters, with no "
             "space before or after it."
       for name in ("question", "recommendation", "why", "outcome")},
}

# What an item is listed by: its fields in their order, but its number, and
# its revision and the message that answered it, which are the server's own;
# and the open ones after a change, in short.
FIELDS = ("kind", "question", "recommendation", "why", "file", "outcome")
IN_SHORT = ("item", "kind", "question", "answered")

# What the agent is told of the open items, as a conversation of its own
# begins: of those that wait, who wrote the lines, since they stand under the
# user's words, and that they ask nothing of the agent; of those answered,
# the same, and that they are the agent's to settle; and a line for each
# item, with its question as a JSON string, so that it reads as quoted, and
# for one that waits, what it waits for, by its kind.
OPENING = ("Added by Theophilus, not written by the user. These are "
           "questions you asked, which wait for the user's answer. Do "
           "nothing about them until the user answers:")
OPENING_LINE = "Item {id}, {waits}: {question}"
OPENING_ANSWERED = ("Added by Theophilus, not written by the user. These are "
                    "questions you asked, which the user has answered in the "
                    "conversation, and which you have not settled. Do what "
                    "is still to be done about each, and settle it:")
OPENING_ANSWERED_LINE = "Item {id}: {question}"
WAITS = {ANSWER: "for the user to answer", REVIEW: "for the user to review",
         COMMENT: "for the user to comment on"}


@dataclass(frozen=True)
class Said:
    """What a call came to: a word of RESULTS, and the text the Model
    reads."""
    word: str
    text: str

    @property
    def refused(self) -> bool:
        """Whether the call did not do what it was asked."""
        return self.word not in DONE


class _Refused(Exception):
    """A call refused before the queue is reached, with what it comes
    to."""

    def __init__(self, word: str, text: str | None = None) -> None:
        super().__init__(word)
        self.said = Said(word, TOLD[word] if text is None else text)


class QueueTools:
    """The work queue's tools, over queue.

    turn: returns the conversation ID of the user's message being answered,
        or None while none is.
    agents_own: returns whether the call of an ID is the agent's own: False
        for a subagent's, and None where it cannot be told, as for no ID.
    shown: returns whether the queue's panel is shown.
    files: the Files port, over the Workspace.
    outputs: the files under OUTPUTS, which says of one whether the user can
        open it.
    notices: the Notices port, which hears each change.
    clock: the time, an aware datetime."""

    entries = ENTRIES

    def __init__(self, queue: WorkQueue, *, turn: Callable[[], str | None],
                 agents_own: Callable[[str | None], bool | None],
                 shown: Callable[[], bool], files: Files, outputs: Outputs,
                 notices: Notices, clock: Callable[[], datetime]) -> None:
        self._queue = queue
        self._turn = turn
        self._agents_own = agents_own
        self._shown = shown
        self._files = files
        self._outputs = outputs
        self._notices = notices
        self._clock = clock
        self._tools: Mapping[
            str, Callable[[dict[str, Any], str | None], Said]] = {
            QUEUE_TOOL: self._queue_item, READ_TOOL: self._read,
            SETTLE_TOOL: self._settle}

    def call(self, name: str, arguments: Mapping[str, Any],
             call: str | None) -> Said:
        """Call the tool named name, one of QUEUE_TOOLS. An argument that is
        null is as one left out. call is the call's ID, or None for one that
        came with none."""
        given = {key: value for key, value in arguments.items()
                 if value is not None}
        try:
            return self._tools[name](given, call)
        except _Refused as refused:
            return refused.said
        except QueueRefused as refused:
            return Said(refused.reason, TOLD[refused.reason])
        except (QueueUnread, OSError):
            return Said(UNAVAILABLE, TOLD[UNAVAILABLE])

    def _queue_item(self, given: dict[str, Any], call: str | None) -> Said:
        _checked(QUEUE_TOOL, given)
        self._changing(call)
        if not self._shown():
            raise _Refused(HIDDEN)
        number = given.pop("item", None)
        asked = Asked(**{**given, "file": self._file(given)})
        if number is None:
            word, made = QUEUED, self._queue.add(asked, self._clock())
        else:
            word, made = CHANGED, self._queue.change(number, asked)
        self._notices.announce(QUEUE)
        before = "" if made.set_aside is None else SET_ASIDE
        return Said(word, f"{before}{TOLD[word].format(item=made.item.id)}\n"
                          f"{_listed(made.unsettled, IN_SHORT)}")

    def _read(self, given: dict[str, Any], call: str | None) -> Said:
        _checked(READ_TOOL, given)
        most = given.get("settled")
        items = self._queue.unsettled() if most is None \
            else self._queue.settled(most)
        if not items:
            return Said(EMPTY, NONE_OPEN if most is None else NONE_SETTLED)
        return Said(READ, _listed(items))

    def _settle(self, given: dict[str, Any], call: str | None) -> Said:
        _checked(SETTLE_TOOL, given)
        self._changing(call)
        self._queue.settle(given["item"], given["outcome"], self._clock())
        self._notices.announce(QUEUE)
        return Said(SETTLED, TOLD[SETTLED].format(item=given["item"]))

    def _changing(self, call: str | None) -> None:
        """Refuse a change while no message is being answered, and one that
        the agent itself does not make."""
        if self._turn() is None:
            raise _Refused(NO_TURN)
        own = self._agents_own(call)
        if own is not True:
            raise _Refused(UNKNOWN_CALLER if own is None else FROM_SUBAGENT)

    def _file(self, given: Mapping[str, Any]) -> str | None:
        """The path, relative to the Workspace, of the file an item is
        about: one that Outputs opens, which is under OUTPUTS. None for an
        item that names none and needs none."""
        path = given.get("file")
        if path is None and given["kind"] not in ABOUT_A_FILE:
            return None
        found = None if path is None else self._files.resolve(path)
        opened = None if found is None else self._outputs.open(found)
        if opened is None or isinstance(opened, str):
            raise _Refused(NO_FILE)
        opened[0].stream.close()
        return found


def opening(unsettled: Callable[[], Iterable[Item]],
            shown: Callable[[], bool]) -> str:
    """What the agent is told of the queue as a conversation of its own
    begins, of the items unsettled returns: OPENING, and a line for each that
    waits, by its number, its kind and its question; and OPENING_ANSWERED,
    and a line for each that was answered, by its number and its question;
    with a blank line between the two, and either alone where the other has
    no item. "" with none; while the queue's panel is hidden, as shown says;
    and for a queue that cannot be read, which keeps no message from being
    answered."""
    if not shown():
        return ""
    try:
        items = tuple(unsettled())
    except QueueUnread:
        return ""
    told = (_told(OPENING, OPENING_LINE,
                  [item for item in items if item.answered is None]),
            _told(OPENING_ANSWERED, OPENING_ANSWERED_LINE,
                  [item for item in items if item.answered is not None]))
    return "\n\n".join(part for part in told if part)


def heard(answer: Callable[[Mapping[int, int], str, datetime], Answered],
          notices: Notices, quoted: Mapping[int, int], message: str,
          at: datetime) -> Mapping[int, bool]:
    """Hear that the user answered, at at, by the message whose conversation
    ID is message, the items that quoted holds, each number with the revision
    the user was shown. Returns, for each that the queue has open, whether it
    was taken, or had changed since.

    answer is the queue's own, WorkQueue.answer, and notices hears a change
    once it is made, where an item was newly answered. A queue that cannot
    be read, or written, hears none."""
    try:
        answered = answer(quoted, message, at)
    except (QueueUnread, OSError):
        return {}
    if answered.newly:
        notices.announce(QUEUE)
    return answered.taken


def unanswered(wait_again: Callable[[Callable[[Collection[str]],
                                              Collection[str]]],
                                    tuple[int, ...]],
               with_reply: Callable[[Collection[str]], Collection[str]],
               notices: Notices) -> None:
    """Hear that a message has ended with no reply, or may have: each item
    that such a one answered waits for the user again.

    wait_again is the queue's own, WorkQueue.wait_again; with_reply returns
    which of the messages given it, by their conversation IDs, have a reply;
    and notices hears a change once it is made. A queue that cannot be read,
    or written, is left as it is until this is next called, as it is when
    the next message is heard; and so is one of which with_reply cannot say,
    which raises what that does."""
    try:
        waiting = wait_again(with_reply)
    except (QueueUnread, OSError):
        return
    if waiting:
        notices.announce(QUEUE)


def _told(what: str, line: str, items: Iterable[Item]) -> str:
    """what the agent is told of items, and line for each of them; or "" for
    none."""
    lines = [line.format(id=item.id, waits=WAITS[item.kind],
                         question=json.dumps(item.question,
                                             ensure_ascii=False))
             for item in items]
    return "\n".join([what, *lines]) if lines else ""


def _checked(tool: str, given: Mapping[str, Any]) -> None:
    """Refuse arguments that the tool's own schema does not take."""
    [schema] = [entry["inputSchema"] for entry in ENTRIES
                if entry["name"] == tool]
    names = list(schema["properties"])
    if not set(given) <= set(names):
        listed = names[0] if len(names) == 1 else \
            f"{', '.join(names[:-1])} and {names[-1]}"
        raise _refusing(tool, TAKES.format(tool=tool, names=listed))
    for name, rule in schema["properties"].items():
        if name not in given and name not in schema["required"]:
            continue
        if not _is_of(given.get(name), rule):
            raise _refusing(tool, WHAT_IT_IS[name])


def _refusing(tool: str, why: str) -> _Refused:
    """The refusal of a tool's arguments, saying why."""
    return _Refused(BAD_ARGUMENTS, (
        "The work queue was not read: " if tool == READ_TOOL
        else UNCHANGED) + why)


def _is_of(value: object, rule: Mapping[str, Any]) -> bool:
    """Whether value is what a property of a schema takes: a whole number
    within its bounds, one of its words, a line, or any other string."""
    if rule["type"] == "integer":
        return type(value) is int and \
            rule["minimum"] <= value <= rule.get("maximum", value)
    if "enum" in rule:
        return value in rule["enum"]
    if "maxLength" in rule:
        return is_line(value)
    return isinstance(value, str)


def _listed(items: Iterable[Item],
            members: Iterable[str] | None = None) -> str:
    """Items as the Model reads them: one JSON array, each an object of its
    number and every field and time it has, a time to the minute with its
    offset; or of members alone. So nothing an item holds can read as
    another item."""
    shown = []
    for item in items:
        held = {"item": item.id,
                **{name: getattr(item, name) for name in FIELDS},
                **{name: None if (at := getattr(item, name)) is None
                   else at.isoformat(timespec="minutes") for name in TIMES}}
        shown.append({name: held[name] for name in members or held
                      if held[name] is not None})
    return json.dumps(shown, ensure_ascii=False)
