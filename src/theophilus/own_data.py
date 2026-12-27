"""The server's own data for the dashboard: a read model of what the
server knows by itself, as what its six panels hold, and of a tool, as
what the generic one does.

  queue    the open items of the work queue, in the order asked, each as a
           question: its number and its revision, what it asks of the user,
           the answer the agent recommends and why; the file it is about,
           with its name, and, where it opens, its type, its size, when it
           was last changed, to the nanosecond, and, where it is one, its
           picture; when it was asked; and whether the user has answered it,
           which stands while the message that did is being answered and once
           that has a reply. Each that is not answered waits for the user, so
           this panel alone says how many things do: none once each is
           answered, though each is still open, and one of the ten there can
           be, until the agent settles it
  memory   how the memory's latest update stands and when it next is, and
           then when the memory was last updated, as
           conversation.memory_update gives them
  context  the share of the Model's context window that the open session
           uses, as of its last reply; then the two numbers it is made of,
           and when the memory is next updated by itself, or that it is
           unavailable; and that an update starts the context again. It is
           of the time of that reply
  usage    the share of the account's usage window that is spent, as the
           latest run reported it. It is of the time of that report
  subagents
           the subagents of the latest message's run that started any: how
           they stand together, by how many are at work and how many of the
           others failed, were stopped and finished, every one counted; then
           as many as a list holds, those at work first, in the order they
           started, and then those that have ended, the last to end first,
           each by its title, since when it works or when it ended, one word
           for how it stands, and, while it works, its latest step; then the
           last of those counts, where there is one more than a tile has room
           for; and how many are not listed, where there are more
  files    the newest files under outputs/, each by its name, when it was
           last changed, to the second, and its path; then, of one that
           opens, its type, its size, that time to the nanosecond, and its
           picture where it is one, and of any other why it does not, in one
           word

What each gives is one record, theophilus.panel_blocks.Given. The first
block of a panel is the one a glance at it shows, and each gives its blocks
in that order. Each is read when it is asked for, through what the class is
given, and nothing of it is kept. The context's and the usage's hold a
reading that was made before, and give the time it is of as they are handed
it, or none where that is not known; the others are of now. Where the server
has nothing yet, a panel says so: the memory's says that it has not been
updated, with its next update; each of the others holds one line of text.
What a file is, and why it does not open, is asked of theophilus.outputs,
whose word is given as it is. A file whose name leaves nothing to read is
left out of the files; one that is gone or cannot be opened is listed with
that word, and a question about it, which is given none, has its path and
its name alone; and one that is no picture, or is larger than a panel's may
be, has no picture. A path that no block takes is never given: its file is
listed by its name and its time, and a question about it has its name alone.
No model is called. Data that cannot be read raises NotFilled for a memory
that is unavailable, for a conversation that is, with the reason its record
gives, and for a queue that is unread, and whatever else was raised as it
is. An unavailable memory fails its own panel alone: the context is the
conversation's, which its record holds, and only when the memory is next
updated is the memory's to say."""

from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any

from theophilus.file_types import Found
from theophilus.outputs import changed_at, changed_exactly_at
from theophilus.panel_blocks import (
    GOOD,
    LIST,
    METER,
    MOST_ITEMS,
    PAIRS,
    QUESTIONS,
    STATUS,
    TEXT,
    TO_ANSWER,
    TO_COMMENT,
    TO_REVIEW,
    WAITING,
    WRONG,
    Given,
    NotFilled,
    is_path,
)
from theophilus.plain_text import one_line
from theophilus.ports.conversation import ConversationUnavailable
from theophilus.ports.files import OUTPUTS, Output
from theophilus.ports.memory import MemoryUnavailable
from theophilus.ports.provider import (
    DONE,
    FAILED,
    STOPPED,
    WORKING,
    Subagent,
    Usage,
)
from theophilus.ports.secret_store import MemoryKeyUnavailable
from theophilus.tool_registry import Entry
from theophilus.work_queue import (
    ANSWER,
    COMMENT,
    REVIEW,
    Item,
    QueueUnread,
)

# The panels, by their definitions' IDs.
QUEUE = "queue"
MEMORY = "memory"
CONTEXT = "context"
USAGE = "usage"
SUBAGENTS = "subagents"
FILES = "files"

# The most files of the files' panel, and the most characters, its dot
# among them, that the end of a file's name is taken for its extension by.
FILES_SHOWN = 5
EXTENSION_LENGTH = 16

# The largest picture a panel names, of a file listed or of one a question is
# about: its bytes, and its pixels a side. There is no smaller copy of a
# picture, so the App loads each file whole for a square of 40 points, and
# FILES_SHOWN of the largest the server opens, 8 MiB each, would be 40 MiB
# to a phone. The side bounds what a phone must hold of one once it is
# decoded, which its bytes do not tell.
PANEL_PICTURE_BYTES = 1024 * 1024
PANEL_PICTURE_SIDE = 2048

# The window of the usage that has a name of its own, in seconds.
WEEK_SECONDS = 7 * 24 * 60 * 60

# How the memory's latest update stands, by the state memory_update gives:
# a tone, and the words a user reads.
STANDINGS = {None: (WAITING, "Not updated yet"),
             "pending": (WAITING, "Updating"),
             "done": (GOOD, "Updated"),
             "failed": (WRONG, "Update failed")}

# How a subagent stands, by its state: a tone, and the word a user reads. In
# the order in which they are counted, the first of these that any is in
# leading. One that was stopped has no tone: nothing more comes of it, and
# nothing failed.
SUBAGENT_STANDINGS = {WORKING: (WAITING, "Working"), FAILED: (WRONG, "Failed"),
                      STOPPED: (None, "Stopped"), DONE: (GOOD, "Finished")}

# The most counts that stand under the first: a small tile has one line for
# them, and on a phone no room there for a third.
COUNTS_UNDER = 2

# What an item of the work queue asks of the user, by its kind, in the words
# of a block of questions.
ASKS = {ANSWER: TO_ANSWER, REVIEW: TO_REVIEW, COMMENT: TO_COMMENT}

# The other words a user reads. NO_READING is said of the context and of the
# usage alike, and the week's bar in the App's Settings says the same, with no
# stop (web/src/lib/words.ts, usageNone): it is true before the first report
# and after a reset.
NO_ITEMS = "Nothing waiting."
LAST_UPDATE = "Last update"
NEXT_UPDATE = "Next update"
THIS_SESSION = "This session"
USED = "Used"
TOKENS_USED = "{:,} of {:,} tokens"
NEXT_MEMORY_UPDATE = "Next memory update"
MEMORY_DOWN = "The memory is unavailable"
UPDATE_RESETS = "Updating memory resets the context."
NO_READING = "No reading yet."
WEEK = "Week"
OTHER_WINDOW = "Current period"
NO_SUBAGENTS = "No recent subagents."
UNTITLED = "Subagent"
ONE_NOT_LISTED = "1 more is not listed."
NOT_LISTED = "{:,} more are not listed."
NO_FILES = "No files yet."
ONE_TOOL = "1 tool"
TOOLS = "{:,} tools"

# Why a panel could not be filled, for a memory that is unavailable, for a
# conversation record that is, and for a work queue that cannot be read.
MEMORY_UNAVAILABLE = "memory_unavailable"
CONVERSATION_UNAVAILABLE = "conversation_unavailable"
QUEUE_UNREAD = "queue_unread"

# What is raised for a memory that is unavailable.
_DOWN = (MemoryUnavailable, MemoryKeyUnavailable)


@contextmanager
def _read() -> Iterator[None]:
    """Raise NotFilled for what the memory, the conversation's record or the
    work queue raises when it cannot be read."""
    try:
        yield
    except _DOWN as error:
        raise NotFilled(MEMORY_UNAVAILABLE) from error
    except ConversationUnavailable as error:
        raise NotFilled(CONVERSATION_UNAVAILABLE, error.reason) from error
    except QueueUnread as error:
        raise NotFilled(QUEUE_UNREAD) from error


class OwnData:
    """The server's own panels, read through what it is given.

    queue: returns the work queue's items that are not settled, in the order
        asked.
    update: returns how the memory's latest update stands, as
        conversation.memory_update does.
    context: returns how many tokens of the Model's context window the open
        session uses and that window's size, as its last reply gave them,
        and the time of that reply, each None where it is not known.
    next_update: returns the time at which the memory is next updated by
        itself, as update gives it, or None; asked for apart, since update
        reads the conversation for the rest.
    usage: returns the account's latest Usage, or None.
    subagents: returns the session of the latest message's run that started
        any subagent, or None, and those subagents, in the order they
        started, each title and step one line, as LatestSubagents.read does.
    newest: given how many, returns the newest files under outputs/, the
        newest first.
    file_at: given the path of a file under outputs/, relative to the
        Workspace, returns that file, or None when it is not there or cannot
        be opened.
    found: given a file of either, returns what its bytes are, or the word
        for why it is not opened, as Outputs.found does."""

    def __init__(self, *, queue: Callable[[], Sequence[Item]],
                 update: Callable[[], Mapping[str, Any]],
                 context: Callable[[], tuple[int | None, int | None,
                                             datetime | None]],
                 next_update: Callable[[], str | None],
                 usage: Callable[[], Usage | None],
                 subagents: Callable[[], tuple[str | None,
                                               Sequence[Subagent]]],
                 newest: Callable[[int], Sequence[Output]],
                 file_at: Callable[[str], Output | None],
                 found: Callable[[Output], Found | str]) -> None:
        self._queue = queue
        self._update = update
        self._context = context
        self._next_update = next_update
        self._usage = usage
        self._subagents = subagents
        self._newest = newest
        self._file_at = file_at
        self._found = found
        self._panels: Mapping[str, Callable[[], Given]] = {
            QUEUE: self._asked, MEMORY: self._memory,
            CONTEXT: self._session, USAGE: self._used,
            SUBAGENTS: self._delegated, FILES: self._files}

    def read(self, panel: str) -> Given:
        """Return what the panel whose ID is panel holds, read now."""
        return self._panels[panel]()

    def _asked(self) -> Given:
        with _read():
            items = self._queue()
        if not items:
            return Given([{"kind": TEXT, "text": NO_ITEMS}])
        return Given([{"kind": QUESTIONS, "items": [
            {"number": item.id, "revision": item.revision,
             "asks": ASKS[item.kind], "question": item.question,
             "suggestion": item.recommendation, "why": item.why,
             **self._about(item.file), "time": item.asked.isoformat(),
             "answered": None if item.answered is None else True}
            for item in items]}],
            count=sum(item.answered is None for item in items))

    def _memory(self) -> Given:
        with _read():
            update = self._update()
        tone, text = STANDINGS[update["latest"]]
        last, upcoming = update["updated_at"], update["next_update_at"]
        blocks: list[dict[str, Any]] = [
            {"kind": STATUS, "tone": tone, "text": text}]
        if upcoming is not None:
            blocks[0].update(note=NEXT_UPDATE, time=upcoming)
        if last is not None:
            blocks.append({"kind": PAIRS, "pairs": [
                {"name": LAST_UPDATE, "time": last}]})
        return Given(blocks)

    def _session(self) -> Given:
        with _read():
            tokens, window, replied_at = self._context()
        # One number without the other is no share, as in the App.
        if tokens is None or window is None or tokens < 0 or window <= 0:
            return Given([{"kind": TEXT, "text": NO_READING}])
        return Given([{"kind": METER, "label": THIS_SESSION,
                       "share": min(tokens / window, 1.0)},
                      {"kind": PAIRS, "pairs": [
                          {"name": USED,
                           "value": TOKENS_USED.format(tokens, window)},
                          *self._upcoming()]},
                      {"kind": TEXT, "text": UPDATE_RESETS}],
                     as_of=_as_of(replied_at))

    def _upcoming(self) -> list[dict[str, str]]:
        """When the memory is next updated by itself, as a pair: none where
        that is not known, and one that says so where the memory, which
        alone can tell, is unavailable."""
        try:
            upcoming = self._next_update()
        except _DOWN:
            return [{"name": NEXT_MEMORY_UPDATE, "value": MEMORY_DOWN}]
        return [] if upcoming is None else \
            [{"name": NEXT_MEMORY_UPDATE, "time": upcoming}]

    def _used(self) -> Given:
        usage = self._usage()
        if usage is None:
            return Given([{"kind": TEXT, "text": NO_READING}])
        return Given([{"kind": METER,
                       "label": WEEK if usage.window == WEEK_SECONDS
                       else OTHER_WINDOW,
                       "share": usage.used,
                       "resets_at": usage.resets_at.isoformat(
                           timespec="seconds")}],
                     as_of=_as_of(usage.read_at))

    def _delegated(self) -> Given:
        _, subagents = self._subagents()
        if not subagents:
            return Given([{"kind": TEXT, "text": NO_SUBAGENTS}])
        working = [each for each in subagents if each.state == WORKING]
        ended = sorted((each for each in subagents if each.state != WORKING),
                       key=lambda each: each.ended_at, reverse=True)
        counts = _counted(subagents)
        blocks = [_together(subagents, counts), {"kind": LIST, "items": [
            _subagent_shown(each)
            for each in [*working, *ended][:MOST_ITEMS]]}]
        blocks += [{"kind": TEXT, "text": f"{count}."}
                   for count in list(counts.values())[1 + COUNTS_UNDER:]]
        more = len(subagents) - MOST_ITEMS
        if more > 0:
            blocks.append({"kind": TEXT, "text": ONE_NOT_LISTED if more == 1
                           else NOT_LISTED.format(more)})
        return Given(blocks)

    def _files(self) -> Given:
        newest = self._newest(FILES_SHOWN)
        if not newest:
            return Given([{"kind": TEXT, "text": NO_FILES}])
        named = [(_name_shown(output.path), output) for output in newest]
        return Given([{"kind": LIST, "items": [
            {"title": name, "time": changed_at(output),
             **self._opened(output)}
            for name, output in named if name]}])

    def _about(self, path: str | None) -> dict[str, Any]:
        """The file a question is about: its name, where that leaves
        something to read; and, where a block takes its path, that path under
        outputs/, and what a press opens, but never why it opens nothing.
        Nothing for a question about none."""
        if path is None:
            return {}
        name, shown = _name_shown(path), _path_shown(path)
        named = {"file_name": name} if name else {}
        if shown is None:
            return named
        output = self._file_at(path)
        opened = {} if output is None else self._opened(output)
        opened.pop("refused", None)
        return {"file": shown, **named, **opened}

    def _opened(self, output: Output) -> dict[str, Any]:
        """What a press on a file opens: its path under outputs/; and, where
        it can be opened, its type, its size, when it was last changed, to
        the nanosecond, and its picture, that path again, where it is one
        that a panel shows; or, where it cannot, why, in one word. Nothing
        for a file whose path no block takes."""
        path = _path_shown(output.path)
        if path is None:
            return {}
        found = self._found(output)
        if isinstance(found, str):
            return {"file": path, "refused": found}
        return {"file": path, "media_type": found.media_type,
                "bytes": found.bytes, "changed": changed_exactly_at(output),
                **({"picture": path} if _is_shown_small(found) else {})}


def _as_of(time: datetime | None) -> str | None:
    """The time a reading is of, as a panel is given with it, to the
    millisecond, as a message's is; or None for one that is not known."""
    return None if time is None else time.isoformat(timespec="milliseconds")


def _counted(subagents: Sequence[Subagent]) -> dict[str, str]:
    """How many of the subagents are in each of the states there is any in,
    in words, by SUBAGENT_STANDINGS and in its order."""
    return {state: f"{count:,} {word.lower()}"
            for state, (_, word) in SUBAGENT_STANDINGS.items()
            if (count := sum(each.state == state for each in subagents))}


def _together(subagents: Sequence[Subagent],
              counts: Mapping[str, str]) -> dict[str, Any]:
    """How the subagents stand together, as a status, by their counts: how
    many are in the first of the states, and under it how many are in each of
    the next COUNTS_UNDER. Where there is no other: when the last of them
    ended, if each has finished; and the title of one that is alone at
    work."""
    first, *others = counts
    # A status has a tone always: of those that were stopped it is WAITING.
    status = {"kind": STATUS, "tone": SUBAGENT_STANDINGS[first][0] or WAITING,
              "text": counts[first]}
    if others:
        status["note"] = ", ".join(
            counts[state] for state in others[:COUNTS_UNDER])
    elif first == DONE:
        status["time"] = max(each.ended_at for each in subagents).isoformat(
            timespec="milliseconds")
    elif first == WORKING and len(subagents) == 1:
        status["note"] = subagents[0].title or UNTITLED
    return status


def _subagent_shown(subagent: Subagent) -> dict[str, Any]:
    """A subagent as an item of a list. Its step is of now, and is given
    only while it works."""
    tone, word = SUBAGENT_STANDINGS[subagent.state]
    note, time = (subagent.step, subagent.started_at) \
        if subagent.state == WORKING else (None, subagent.ended_at)
    return {"title": subagent.title or UNTITLED, "note": note,
            "detail": word, "time": time.isoformat(timespec="milliseconds"),
            "tone": tone}


def _is_shown_small(found: Found) -> bool:
    """Whether a file is a picture no larger than a panel's may be."""
    return found.width is not None and found.height is not None and \
        found.bytes <= PANEL_PICTURE_BYTES and \
        max(found.width, found.height) <= PANEL_PICTURE_SIDE


def _path_shown(path: str) -> str | None:
    """The path of a file under outputs/ as a block holds it, without that
    folder's name; or None for one that no block takes."""
    shown = path.removeprefix(f"{OUTPUTS}/")
    return shown if is_path(shown) else None


def _name_shown(path: str) -> str:
    """The name of the file at path as one line, with its extension where
    it is cut; or "" for a name that leaves nothing to read, as one of spaces
    alone."""
    named = PurePosixPath(path)
    extension = len(named.suffix)
    return one_line(named.name,
                    extension if extension <= EXTENSION_LENGTH else 0)


def tool_given(tool: Entry | None) -> Given:
    """What the generic panel holds: how many tools a registered tool
    offers, as a line that stands under its state, which is the panel's; or
    no block where that is not known."""
    if tool is None or tool.tools is None:
        return Given([])
    count = len(tool.tools)
    return Given([{"kind": TEXT, "text": ONE_TOOL if count == 1
                   else TOOLS.format(count)}])
