"""The server's own data for the dashboard: a read model of what the
server knows by itself, as the blocks of its five panels, and of a tool,
as those of the generic one.

  queue    the open items of the work queue, in the order asked, each by
           what is asked, the answer the agent recommends, what is to be
           done with it and the file it is about, and when it was asked
  memory   how the memory's latest update stands and when it next is, and
           then when the memory was last updated, as
           conversation.memory_update gives them
  context  the share of the Model's context window that the open session
           uses, as of its last reply; then the two numbers it is made of,
           and when the memory is next updated by itself; and that an
           update starts the context again
  usage    the share of the account's usage window that is spent, as the
           latest run reported it
  files    the newest files under outputs/, each by its name, when it was
           last changed, and its picture where it is one

The first block of a panel is the one a glance at it shows, and each gives
its blocks in that order. Each is read when it is asked for, through what
the class is given, and nothing of it is kept. Where the server has nothing
yet, a panel says so: the memory's says that it has not been updated, with
its next update; each of the others holds one line of text. A file whose
name leaves nothing to read is left out, and one that is no picture, that
cannot be opened, that is larger than a list's picture may be, or whose path
no block takes is listed without a picture. No model is called. Data that
cannot be read raises NotFilled for a memory that is unavailable and for a
queue that is unread, and whatever else was raised as it is. An unavailable
memory fails the context's panel as it does its own, since which session is
open is the memory's to say."""

from collections.abc import Callable, Mapping, Sequence
from pathlib import PurePosixPath
from typing import Any

from theophilus.outputs import changed_at
from theophilus.panel_blocks import (
    GOOD,
    LIST,
    METER,
    PAIRS,
    STATUS,
    TEXT,
    WAITING,
    WRONG,
    NotFilled,
    is_path,
)
from theophilus.plain_text import one_line
from theophilus.ports.files import OUTPUTS, Output
from theophilus.ports.memory import MemoryUnavailable
from theophilus.ports.provider import Usage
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
FILES = "files"

# The most files of the files' panel, and the most characters, its dot
# among them, that the end of a file's name is taken for its extension by.
FILES_SHOWN = 5
EXTENSION_LENGTH = 16

# The largest picture a list names: its bytes, and its pixels a side. There
# is no smaller copy of a picture, so the App loads each file whole for a
# square of 40 points, and FILES_SHOWN of the largest the server opens, 8
# MiB each, would be 40 MiB to a phone. The side bounds what a phone must
# hold of one once it is decoded, which its bytes do not tell.
LIST_PICTURE_BYTES = 1024 * 1024
LIST_PICTURE_SIDE = 2048

# The window of the usage that has a name of its own, in seconds.
WEEK_SECONDS = 7 * 24 * 60 * 60

# How the memory's latest update stands, by the state memory_update gives:
# a tone, and the words a user reads.
STANDINGS = {None: (WAITING, "Not updated yet"),
             "pending": (WAITING, "Updating"),
             "done": (GOOD, "Updated"),
             "failed": (WRONG, "Update failed")}

# What an item of the work queue is for, by its kind.
ASKS = {ANSWER: "To answer", REVIEW: "To review", COMMENT: "To comment on"}

# The other words a user reads.
NO_ITEMS = "Nothing waiting."
LAST_UPDATE = "Last update"
NEXT_UPDATE = "Next update"
THIS_SESSION = "This session"
USED = "Used"
TOKENS_USED = "{:,} of {:,} tokens"
NEXT_MEMORY_UPDATE = "Next memory update"
UPDATE_RESETS = "Updating memory resets the context."
NO_READING = "No reading yet."
WEEK = "Week"
OTHER_WINDOW = "Current period"
NO_USAGE = "No usage reported yet."
NO_FILES = "No files yet."
ONE_TOOL = "1 tool"
TOOLS = "{:,} tools"

# Why a panel could not be filled, for a memory that is unavailable and for
# a work queue that cannot be read.
MEMORY_UNAVAILABLE = "memory_unavailable"
QUEUE_UNREAD = "queue_unread"

# What fills a panel: its blocks, each a JSON object.
Blocks = list[dict[str, Any]]


class OwnData:
    """The server's own panels, read through what it is given.

    queue: returns the work queue's items that are not settled, in the order
        asked.
    update: returns how the memory's latest update stands, as
        conversation.memory_update does.
    context: returns how many tokens of the Model's context window the open
        session uses and that window's size, as its last reply gave them,
        each None where it is not known.
    next_update: returns the time at which the memory is next updated by
        itself, as update gives it, or None; asked for apart, since update
        reads the conversation for the rest.
    usage: returns the account's latest Usage, or None.
    newest: given how many, returns the newest files under outputs/, the
        newest first.
    is_picture: given one of those, and the most bytes and the most pixels
        a side, returns whether it is a picture that can be opened and is
        within both."""

    def __init__(self, *, queue: Callable[[], Sequence[Item]],
                 update: Callable[[], Mapping[str, Any]],
                 context: Callable[[], tuple[int | None, int | None]],
                 next_update: Callable[[], str | None],
                 usage: Callable[[], Usage | None],
                 newest: Callable[[int], Sequence[Output]],
                 is_picture: Callable[[Output, int, int], bool]) -> None:
        self._queue = queue
        self._update = update
        self._context = context
        self._next_update = next_update
        self._usage = usage
        self._newest = newest
        self._is_picture = is_picture
        self._panels: Mapping[str, Callable[[], Blocks]] = {
            QUEUE: self._asked, MEMORY: self._memory,
            CONTEXT: self._session, USAGE: self._used, FILES: self._files}

    def read(self, panel: str) -> Blocks:
        """Return the blocks of the panel whose ID is panel, read now."""
        return self._panels[panel]()

    def _asked(self) -> Blocks:
        try:
            items = self._queue()
        except QueueUnread as error:
            raise NotFilled(QUEUE_UNREAD) from error
        if not items:
            return [{"kind": TEXT, "text": NO_ITEMS}]
        return [{"kind": LIST, "items": [
            {"title": item.question, "note": item.recommendation,
             "detail": ASKS[item.kind] if item.file is None else
             _name_shown(item.file, f"{ASKS[item.kind]}: "),
             "time": item.asked.isoformat()} for item in items]}]

    def _memory(self) -> Blocks:
        try:
            update = self._update()
        except (MemoryUnavailable, MemoryKeyUnavailable) as error:
            raise NotFilled(MEMORY_UNAVAILABLE) from error
        tone, text = STANDINGS[update["latest"]]
        last, upcoming = update["updated_at"], update["next_update_at"]
        blocks: Blocks = [{"kind": STATUS, "tone": tone, "text": text}]
        if upcoming is not None:
            blocks[0].update(note=NEXT_UPDATE, time=upcoming)
        if last is not None:
            blocks.append({"kind": PAIRS, "pairs": [
                {"name": LAST_UPDATE, "time": last}]})
        return blocks

    def _session(self) -> Blocks:
        try:
            tokens, window = self._context()
            # One number without the other is no share, as in the App.
            if tokens is None or window is None or tokens < 0 or window <= 0:
                return [{"kind": TEXT, "text": NO_READING}]
            upcoming = self._next_update()
        except (MemoryUnavailable, MemoryKeyUnavailable) as error:
            raise NotFilled(MEMORY_UNAVAILABLE) from error
        pairs = [{"name": USED, "value": TOKENS_USED.format(tokens, window)}]
        if upcoming is not None:
            pairs.append({"name": NEXT_MEMORY_UPDATE, "time": upcoming})
        return [{"kind": METER, "label": THIS_SESSION,
                 "share": min(tokens / window, 1.0)},
                {"kind": PAIRS, "pairs": pairs},
                {"kind": TEXT, "text": UPDATE_RESETS}]

    def _used(self) -> Blocks:
        usage = self._usage()
        if usage is None:
            return [{"kind": TEXT, "text": NO_USAGE}]
        return [{"kind": METER,
                 "label": WEEK if usage.window == WEEK_SECONDS
                 else OTHER_WINDOW,
                 "share": usage.used,
                 "resets_at": usage.resets_at.isoformat(
                     timespec="seconds")}]

    def _files(self) -> Blocks:
        newest = self._newest(FILES_SHOWN)
        if not newest:
            return [{"kind": TEXT, "text": NO_FILES}]
        named = [(_name_shown(output.path), output) for output in newest]
        return [{"kind": LIST, "items": [
            {"title": name, "time": changed_at(output),
             **self._picture(output)}
            for name, output in named if name]}]

    def _picture(self, output: Output) -> dict[str, str]:
        """The picture of a file, by its path under outputs/, or nothing for
        a file that has none to show."""
        path = output.path.removeprefix(f"{OUTPUTS}/")
        return {"picture": path} if is_path(path) and self._is_picture(
            output, LIST_PICTURE_BYTES, LIST_PICTURE_SIDE) else {}


def _name_shown(path: str, before: str = "") -> str:
    """The name of the file at path as one line, after before, with its
    extension where it is cut; or "" for a name that leaves nothing to read,
    as one of spaces alone, with nothing before it."""
    named = PurePosixPath(path)
    extension = len(named.suffix)
    return one_line(before + named.name,
                    extension if extension <= EXTENSION_LENGTH else 0)


def tool_blocks(tool: Entry | None) -> Blocks:
    """The blocks of the generic panel: how many tools a registered tool
    offers, as a line that stands under its state, which is the panel's; or
    none where that is not known."""
    if tool is None or tool.tools is None:
        return []
    count = len(tool.tools)
    return [{"kind": TEXT, "text": ONE_TOOL if count == 1
             else TOOLS.format(count)}]
