"""A refusal of the names says which name: Naming's own refusals, and the
memory's refusal of a name another entity holds, each with its field,
"agent" or "user", through Naming and over PUT /api/names, against the
fake memory and against a real Mind Palace, whose own words name an entity
by its ID and are never passed on."""

import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from functools import partial

import pytest

from fakes import FakeMemory, FakeSecretStore
from test_api_server import World
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.memory import (
    MemoryUnavailable,
    Message,
    NameTaken,
    Parties,
    Row,
)
from theophilus.ports.secret_store import MemoryKey
from theophilus.adapters.inbound.api_server import NAMES_REFUSED
from theophilus.use_cases.naming import (
    ONE_NAME,
    TAKEN,
    NameRefused,
    TakenName,
    naming,
)

AT = datetime(2026, 12, 10, 9, 30, tzinfo=timezone(timedelta(hours=8)))
LARK_AND_ANA = Parties("Lark", "Ana Lima")


class Saved:
    def __init__(self, names=None):
        self.names = names

    def save(self, names):
        self.names = names


def real_memory(directory):
    """A real memory whose parties are Lark and Ana Lima, and which holds
    an entity named Wren besides them, written by a session's wrap-up."""
    memory = MindPalaceMemory(directory, FakeSecretStore(
        MemoryKey(secrets.token_hex(32))))
    memory.set_parties(LARK_AND_ANA)
    memory.record_message(Message("s-1", AT, "user",
                                  "My sister Wren keeps bees."))
    memory.begin_consolidation("s-1")
    task = memory.next_task()
    episode = task.schema["properties"]["episodes"]["items"]
    [message] = episode["properties"]["message"]["enum"]
    assert memory.complete_task(task.id, json.dumps({
        "new_entities": [{"name": "Wren", "aliases": ["Birdie"],
                          "index_line": "Ana Lima's sister"}],
        "episodes": [{"sentence": "Wren keeps bees.", "kind": "happening",
                      "entities": ["Wren"], "message": message,
                      "when": None}]}))
    return memory


@pytest.fixture
def memory(tmp_path):
    made = real_memory(tmp_path / "memory")
    yield made
    made.close()


def refused(memory, agent, user, saved=LARK_AND_ANA):
    with pytest.raises(NameTaken) as raised:
        naming(Parties(agent, user), memory=memory,
               save_names=Saved().save, names=lambda: saved)
    return raised.value


# Naming's own refusals.


@pytest.mark.parametrize("field", ["agent", "user"])
@pytest.mark.parametrize("name", ["", "  ", "Lark\x07", "a" * 81,
                                  "Lark "])
def test_a_name_naming_refuses_says_which(field, name):
    given = {"agent": "Lark", "user": "Ana Lima", field: name}
    with pytest.raises(NameRefused) as raised:
        naming(Parties(**given), memory=FakeMemory(), save_names=Saved().save)
    assert raised.value.field == field
    assert isinstance(raised.value, ValueError)
    assert str(raised.value).startswith(f"the {field}'s name ")


@pytest.mark.parametrize("agent, user", [
    ("Lark", "LARK"), ("Lark", " lark "), ("Ana  Lima", "ana lima"),
    ("ﬁn", "fin"), ("Ｌａｒｋ", "Lark")])
def test_two_names_the_memory_would_hold_for_one_are_refused_first(agent,
                                                                   user):
    memory = FakeMemory()
    with pytest.raises(NameRefused) as raised:
        naming(Parties(agent, user), memory=memory, save_names=Saved().save)
    assert raised.value.field is None
    assert str(raised.value) == ONE_NAME
    assert memory.parties is None


# The memory's refusal of a name another entity holds, over a real memory.


def test_the_memorys_own_words_name_an_entity_by_its_id(memory):
    with pytest.raises(NameTaken) as raised:
        memory.set_parties(Parties("Wren", "Ana Lima"))
    assert re.search(r"entity, [0-9]+", str(raised.value))


def test_the_agents_name_taken_says_the_agents_in_plain_words(memory):
    taken = refused(memory, "Wren", "Ana Lima")
    assert isinstance(taken, TakenName)
    assert taken.field == "agent"
    assert str(taken) == TAKEN["agent"]
    assert not re.search(r"[0-9]", str(taken))


def test_the_users_name_taken_says_the_users(memory):
    assert refused(memory, "Lark", "Wren").field == "user"


def test_a_name_changed_only_in_case_is_not_the_one_taken(memory):
    assert refused(memory, "LARK", "wren").field == "user"


def test_both_changed_and_the_agents_held_says_the_agents(memory):
    assert refused(memory, "Wren", "Ana Moreau").field == "agent"


def test_both_changed_and_the_users_held_says_the_users(memory):
    assert refused(memory, "Orrin", "Wren").field == "user"


def test_the_agent_taking_the_users_name_and_the_user_a_held_one(memory):
    assert refused(memory, "Ana Lima", "Wren").field == "user"


def test_the_user_taking_the_agents_name_and_the_agent_a_held_one(memory):
    assert refused(memory, "Wren", "Lark").field == "agent"


def test_both_changed_and_the_agents_an_earlier_name_says_neither(memory):
    # Birdie is an earlier name of Wren's, which the memory does not count
    # against a name; the search finds Wren by it all the same, and finds
    # Wren by the user's new name too, so it cannot say whose is taken.
    taken = refused(memory, "Birdie", "Wren")
    assert taken.field is None and str(taken) == TAKEN[None]
    # The memory took Birdie for the agent: it was the user's.
    memory.set_parties(Parties("Birdie", "Ana Lima"))


def test_with_no_names_saved_neither_is_told(memory):
    # A search would find Lark's own entity as well as Wren's.
    for agent, user in (("Wren", "Ana Lima"), ("Lark", "Wren")):
        taken = refused(memory, agent, user, saved=None)
        assert taken.field is None and str(taken) == TAKEN[None]


def test_nothing_is_saved_when_a_name_is_taken(memory):
    saved = Saved(LARK_AND_ANA)
    with pytest.raises(TakenName):
        naming(Parties("Wren", "Ana Lima"), memory=memory,
               save_names=saved.save, names=lambda: saved.names)
    assert saved.names == LARK_AND_ANA


# Where the search cannot tell.


class Refusing(FakeMemory):
    """The fake, refusing every naming as the memory refuses a name
    another entity holds, with the memory's words; a search by one of the
    names held finds an entity, and one by any other finds none."""

    def __init__(self, held=(), unavailable=False):
        super().__init__()
        self.held = set(held)
        self.unavailable = unavailable

    def set_parties(self, parties):
        raise NameTaken("that name is held by another entity, 7")

    def retrieve(self, search):
        if self.unavailable:
            raise MemoryUnavailable("the memory is closed")
        if search.entity in self.held:
            return (Row("entity:7", "entity", None, search.entity),)
        return ()


@pytest.mark.parametrize("held, field", [
    ({"Wren"}, "agent"), ({"Orrin"}, "user"), (set(), "user"),
    ({"Wren", "Orrin"}, None)])
def test_with_both_changed_only_a_search_that_finds_none_tells(held, field):
    taken = refused(Refusing(held), "Wren", "Orrin")
    assert taken.field == field and str(taken) == TAKEN[field]


def test_a_memory_that_cannot_search_says_neither():
    taken = refused(Refusing(unavailable=True), "Wren", "Ana Moreau")
    assert taken.field is None and str(taken) == TAKEN[None]


# Over PUT /api/names.


def served(memory, saved=LARK_AND_ANA):
    world = World(memory=memory, names=saved)
    world.server.naming = partial(naming, memory=memory,
                                  save_names=world.saved.save,
                                  names=lambda: world.saved.names)
    return world


def put(world, agent, user):
    return world.request("PUT", "/api/names", {"agent": agent,
                                               "user": user})[::2]


def test_a_name_taken_is_409_with_its_field_and_no_id(memory):
    # Confirmed names are for good: the route takes the names as
    # at a first start, while Naming reads the names saved before.
    world = served(memory)
    world.server.names = lambda: None
    try:
        assert put(world, "Wren", "Ana Lima") == (409, {
            "error": "name_taken", "message": TAKEN["agent"],
            "field": "agent"})
        assert put(world, "Lark", "Wren") == (409, {
            "error": "name_taken", "message": TAKEN["user"],
            "field": "user"})
    finally:
        world.server.stop()


@pytest.mark.parametrize("field", ["agent", "user"])
def test_a_name_refused_is_400_with_its_field(field):
    world = served(FakeMemory())
    try:
        given = {"agent": "Lark", "user": "Ana Lima", field: "\u0007"}
        status, data = put(world, given["agent"], given["user"])
        assert (status, data["error"], data["field"]) == \
            (400, "names_refused", field)
        assert data["message"] == f"the {field}'s name holds a control " \
                                  "character"
    finally:
        world.server.stop()


def test_a_refusal_about_neither_name_has_no_field():
    world = served(FakeMemory())
    try:
        assert put(world, "Lark", "lark") == (400, {
            "error": "names_refused", "message": ONE_NAME})
    finally:
        world.server.stop()


def test_the_memorys_words_never_reach_the_app():
    world = World(names=None)

    def bare(parties):
        raise NameTaken("that name is held by another entity, 7")

    world.server.naming = bare
    try:
        assert put(world, "Wren", "Ana Lima") == (409, {
            "error": "name_taken", "message": TAKEN[None]})
    finally:
        world.server.stop()


@pytest.mark.parametrize("error", [
    ValueError("the agent and the user are two entities, whose names differ "
               "by more than case and white space"),
    TypeError("a party's name is a string")])
def test_a_refusal_that_did_not_come_from_naming_is_told_in_the_servers_words(
        error):
    world = World()

    def refusing(parties):
        raise error

    world.server.naming = refusing
    try:
        assert put(world, "Lark", "Ana Lima") == (400, {
            "error": "names_refused", "message": NAMES_REFUSED})
    finally:
        world.server.stop()
