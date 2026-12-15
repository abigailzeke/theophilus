"""A real memory for the Tool server's tests: Mind Palace through the Memory
port's adapter, on a directory the test gives, with a key made for the
test, holding one made-up session, consolidated as Mind Palace's own tests
consolidate one, each task answered with a canned output: its EXTRACT, its
DECIDE and the UPDATE of the user's profile. Nothing in it is personal."""

import json
import secrets
from datetime import datetime, timedelta, timezone

from fakes import FakeSecretStore
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.memory import Message, Parties
from theophilus.ports.secret_store import MemoryKey

LARK_AND_ANA = Parties("Lark", "Ana Lima")
SESSION = "made-up-session-1"
AT = datetime(2026, 12, 3, 18, 15, tzinfo=timezone(timedelta(hours=8)))

MESSAGES = (
    ("user", "I bought a small sailing boat today and named her Wren. She "
             "is moored at Harlow Quay."),
    ("agent", "Wren is a fine name for a boat."),
)

# What the memory holds once the session is consolidated: the answer to a
# question only the memory can answer, the boat's name.
BOAT = "Wren"
EPISODES = ("Ana Lima bought a small sailing boat and named her Wren.",
            "Ana Lima's boat Wren is moored at Harlow Quay.")
EVENT = ("Ana Lima bought a small sailing boat, named her Wren, and moored "
         "her at Harlow Quay.")
FACT = "Ana Lima owns a small sailing boat named Wren, moored at Harlow Quay."
INDEX_LINE = "the user, who owns the sailing boat Wren"


def filled_memory(directory):
    """The memory on directory, named, holding the session consolidated;
    open, for the test to close."""
    memory = MindPalaceMemory(directory,
                              FakeSecretStore(MemoryKey(secrets.token_hex(32))))
    memory.set_parties(LARK_AND_ANA)
    for number, (sender, text) in enumerate(MESSAGES):
        memory.record_message(Message(SESSION, AT + timedelta(minutes=number),
                                      sender, text, f"{SESSION}-m{number}"))
    memory.begin_consolidation(SESSION)
    while (task := memory.next_task()) is not None:
        assert memory.complete_task(task.id, json.dumps(_answer(task))), \
            f"task {task.id} was refused"
    return memory


def _answer(task):
    """The canned output of a task, by the step its schema shows."""
    properties = task.schema["properties"]
    if "new_entities" in properties:
        episode = properties["episodes"]["items"]["properties"]
        message = episode["message"]["enum"][0]
        return {"new_entities": [], "episodes": [
            {"sentence": sentence, "kind": "happening", "entities": [2],
             "message": message, "when": None} for sentence in EPISODES]}
    if "events" in properties:
        event = properties["events"]["items"]["properties"]
        return {"events": [{"text": EVENT,
                            "episodes": event["episodes"]["items"]["enum"],
                            "entities": [2], "pairs": []}]}
    if "index_line" in properties:
        parts = [key for key in task.schema["required"] if key != "index_line"]
        return {**{key: [] for key in parts}, "facts": [FACT],
                "index_line": INDEX_LINE}
    raise AssertionError(f"no canned answer for task {task.id}")
