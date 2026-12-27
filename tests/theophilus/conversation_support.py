"""What the tests of the conversation record share: a folder with a real
memory and a record, the two under keys of their own; a conversation of
several sessions; and all that the App reads of one, as the API server
answers it."""

import json
import shutil
import types
from dataclasses import fields
from datetime import datetime, timedelta, timezone
from functools import partial

import pytest

from test_failed_consolidations import NOTHING_FOUND, fails_for_good
from theophilus.adapters.outbound.key_file import (
    KeyExists,
    KeyFileSecretStore,
    create_conversation_key,
    create_memory_key,
)
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.adapters.outbound.sqlite_conversation import (
    FILE_NAME,
    SqliteConversation,
)
from theophilus.conversation import (
    earlier_page,
    file_shown,
    first_page,
    memory_update,
    updates_by_messages,
)
from theophilus.conversation_record import KeptMemory, ShownConversation
from theophilus.ports.conversation import RecordedMessage
from theophilus.ports.memory import Attachment, Message, Parties

NAMES = Parties("Wren", "Ilse Maran")
ZONE = timezone(timedelta(hours=8))
AT = datetime(2026, 12, 3, 9, 0, tzinfo=ZONE)

# A word of every kind of text a conversation holds, for a test to look for
# where none may be.
WORDS = ("Marzipan", "Bergamot", "Ilse Maran", "ferry-times", "s-first")


class Kept:
    """A folder with a memory and a record beside it, opened as a start
    opens them. names is what the names read gives."""

    def __init__(self, root, names=NAMES):
        self.root = root
        self.names = names
        root.mkdir(exist_ok=True)
        self.keys = KeyFileSecretStore(root / "memory.key",
                                       root / "conversation.key")
        for create, key, database in (
                (create_memory_key, self.keys.path, root / "palace.db"),
                (create_conversation_key, self.keys.conversation,
                 root / FILE_NAME)):
            try:
                create(key, database=database)
            except KeyExists:
                pass
        self.palace = MindPalaceMemory(root, self.keys)
        self.record = SqliteConversation(root, self.keys)
        self.file = self.record.path
        self.memory = KeptMemory(self.palace, self.record,
                                 names=lambda: self.names)
        self.shown = ShownConversation(self.record, self.palace)

    def again(self):
        """The same folder after a stop and a start."""
        self.close()
        return Kept(self.root, self.names)

    def close(self):
        self.palace.close()
        self.record.close()


@pytest.fixture(scope="session")
def _conversed(tmp_path_factory):
    """The folder of a memory that holds a conversation, and of no record,
    made once and copied for each test."""
    made = Kept(tmp_path_factory.mktemp("conversed") / "theo")
    converse(made.palace)
    made.close()
    return made.root


@pytest.fixture
def unfilled(_conversed, tmp_path):
    """A memory that holds a conversation, before the record is filled."""
    shutil.copytree(_conversed, tmp_path / "theo")
    made = Kept(tmp_path / "theo")
    yield made
    made.close()


@pytest.fixture
def kept(unfilled):
    """A memory that holds a conversation, and the record level with it."""
    unfilled.memory.bring_level()
    return unfilled


def said(session, minutes, text, id=None, sender="user", **more):
    """A message sent minutes after AT."""
    return Message(session, AT + timedelta(minutes=minutes), sender, text,
                   id, **more)


def recorded(session, minutes, text, place=1, **more):
    """A message of the user's sent minutes after AT, as the record keeps
    it, at place among those of its instant."""
    given = said(session, minutes, text, **more)
    return RecordedMessage(
        **{name: getattr(given, name)
           for name in type(given).__dataclass_fields__},
        id=given.conversation_id or f"r-{minutes}/{place}", place=place,
        name=NAMES.user)


def file(number, direction="sent", turn=None, minutes=0, **more):
    """A file recorded minutes after AT."""
    given = {"path": f"uploads/2026-12-03/{number:016x}.png",
             "name": f"ferry-times {number}.png", "media_type": "image/png",
             "bytes": 1000 + number, "width": 9, "height": 11, **more}
    return Attachment(f"{number:016x}", direction, given["path"],
                      given["name"], given["media_type"], given["bytes"],
                      AT + timedelta(minutes=minutes), turn,
                      given["width"], given["height"])


def converse(memory, more=0):
    """Record a conversation in memory: six sessions wrapped up, the first
    three done, the fourth failed and the next two waiting behind it, and
    one that is open; with first words, messages of one instant, replies
    with no ID, files both ways, one message of a file alone, and files
    that wait. more adds as many messages to the open session."""
    memory.set_parties(NAMES)
    memory.record_message(said("s-first", 0, "Hello. I am Wren.",
                               "first_words", "agent", job="first_words"))
    for number in range(25):
        exchanged(memory, "s-first", 1 + number,
                  f"Marzipan or nougat for the ferry? ({number})")
    ended(memory, "s-first", "user", NOTHING_FOUND)

    # Six messages of one instant, two of them with no ID.
    for number in range(2):
        memory.record_message(said("s-instant", 60, f"At once {number}.",
                                   f"i-{number}"))
        memory.record_message(said("s-instant", 60, f"And at once {number}.",
                                   sender="agent"))
        memory.record_message(said("s-instant", 60, f"Once more {number}.",
                                   f"j-{number}"))
    ended(memory, "s-instant", "schedule", NOTHING_FOUND)

    sent = [memory.record_attachment(file(n, minutes=90)) for n in (1, 2)]
    memory.record_message(said("s-files", 91, "Both ferries, please.", "f-1",
                               attachments=tuple(reversed(sent))))
    presented = [memory.record_attachment(file(
        n, "presented", "f-1", 92, path=f"outputs/{n}.md",
        name=f"Bergamot {n}.md", media_type="text/markdown", width=None,
        height=None)) for n in (3, 4)]
    memory.record_message(said("s-files", 93, "Here they are.",
                               sender="agent", attachments=tuple(presented)))
    alone = memory.record_attachment(file(5, minutes=94))
    memory.record_message(said("s-files", 95, "", "f-2",
                               attachments=(alone,)))
    # Wrapped up with nobody kept, as before the memory kept who asked.
    ended(memory, "s-files", None, NOTHING_FOUND)

    exchanged(memory, "s-failed", 120, "The hotel in Trieste?")
    memory.begin_consolidation("s-failed", "schedule")
    fails_for_good(memory, memory.next_task())
    for number, session in enumerate(("s-behind", "s-later")):
        exchanged(memory, session, 150 + number, "And the tickets?")
        memory.begin_consolidation(session, "user")

    for number in range(20):
        exchanged(memory, "s-open", 200 + number, f"Question {number}.")
    for number in range(more):
        memory.record_message(said("s-open", 300 + number / 100,
                                   f"Bergamot {number}.", f"x-{number}"))
    memory.record_attachment(file(6, minutes=230))
    memory.record_attachment(file(7, "presented", "s-open-219", 231,
                                  path="outputs/7.png"))


def exchanged(memory, session, minutes, text):
    """Record a message of the user's and its reply, which has no ID."""
    memory.record_message(said(session, minutes, text,
                               f"{session}-{minutes}"))
    memory.record_message(said(session, minutes + 0.5, f"Reply to: {text}",
                               sender="agent"))


def ended(memory, session, by, answer):
    """Wrap a session up, and finish its update."""
    memory.begin_consolidation(session, by)
    while (task := memory.next_task()) is not None:
        assert memory.complete_task(task.id, answer)


def reads(shown, memory):
    """What the read model reads, as the composition root joins it. shown may
    be the memory itself, which is asked for the latest updates by its
    messages."""
    made = types.SimpleNamespace(
        open_session=shown.open_session, read_messages=shown.read_messages,
        consolidation_state=shown.consolidation_state,
        consolidation_begun=shown.consolidation_begun,
        consolidation_requested_by=shown.consolidation_requested_by,
        failed_consolidations=memory.failed_consolidations,
        day_start_hour=memory.day_start_hour,
        next_day_start=lambda hour: AT.replace(hour=hour))
    made.latest_updates = partial(updates_by_messages, made) \
        if shown is memory else shown.latest_updates
    return made


def read_by_the_app(shown, memory):
    """All that the App reads of a conversation, as text: the open
    session's messages, every page before them, how the latest update
    stands, and every file of a message or that waits."""
    given = reads(shown, memory)
    session = shown.open_session()
    messages = [message for message in shown.read_messages(1000)
                if message.session == session]
    page = first_page(given, messages)
    pages = [page]
    while page["before"] is not None:
        skip, _, anchor = page["before"].partition(":")
        page = earlier_page(given, anchor, int(skip))
        pages.append(page)
    files = [held and file_shown(held) for held in (
        shown.attachment(f"{number:016x}") for number in range(1, 13))]
    return json.dumps([session, [repr(shape(message)) for message
                                 in messages], pages, memory_update(given),
                       files], indent=1)


def shape(message):
    """A message as the Memory port gives one, whatever holds it, but for its
    number, which is of the store that holds it."""
    return Message(**{field.name: getattr(message, field.name)
                      for field in fields(Message) if field.compare})
