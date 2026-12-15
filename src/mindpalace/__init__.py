"""Mind Palace, the long-term memory of Theophilus: an in-process library
that records every message of a conversation, consolidates each finished
session through model work that its host runs, and serves the result back
as a session's context and as retrieval. It is logic, prompts and a store
behind a port, with SQL in adapters alone, as docs/mind-palace.md designs
it.

    from datetime import datetime
    from mindpalace import MindPalace, generate_key

    key = generate_key()  # kept by the caller's key source
    with MindPalace(".mindpalace", key) as palace:
        palace.set_parties("Orrin", "Ana Lima")
        palace.record_message(
            "s-1", datetime.now().astimezone(), "user", "Good morning.",
            conversation_id="m-1")
"""

from .errors import (
    ClosedError,
    InvalidKeyError,
    MindPalaceError,
    NotFoundError,
    ReentryError,
    SchemaVersionError,
    StorageError,
    WriteRefusedError,
    WrongKeyError,
)
from .interface import Message, Part, Recorded, Row, Task
from .keys import generate_key
from .logic.retrieval import DESCRIPTION as RETRIEVE_DESCRIPTION
from .logic.retrieval import SCHEMA as RETRIEVE_SCHEMA
from .palace import MindPalace

__all__ = [
    "ClosedError",
    "InvalidKeyError",
    "Message",
    "MindPalace",
    "MindPalaceError",
    "NotFoundError",
    "Part",
    "RETRIEVE_DESCRIPTION",
    "RETRIEVE_SCHEMA",
    "ReentryError",
    "Recorded",
    "Row",
    "SchemaVersionError",
    "StorageError",
    "Task",
    "WriteRefusedError",
    "WrongKeyError",
    "generate_key",
]
