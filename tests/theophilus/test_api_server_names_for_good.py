"""The names are for good: once both are confirmed, PUT
/api/names with other names is refused with 409 and "names_confirmed", and
nothing changes in the Settings file or the memory; the same names again
are answered as before; names Naming refuses are refused as ever; and of
two confirmations at once, as from two devices at the first start, the
first wins and the second is refused (docs/theophilus.md, 5.1 and 5.3)."""

import threading
import time

from fakes import FakeMemory
from test_api_server import World
from test_composition import placed, request
from theophilus.adapters.inbound.api_server import TOLD_NAMES_CONFIRMED
from theophilus.composition import Theophilus
from theophilus.ports.memory import Parties
from theophilus.use_cases.naming import naming

LARK = Parties("Lark", "Ana Lima")


def put(world, agent, user):
    return world.request("PUT", "/api/names",
                         {"agent": agent, "user": user})[::2]


def test_other_names_are_refused_once_confirmed_and_nothing_changes():
    world = World(names=None)
    try:
        assert put(world, "Lark", "Ana Lima")[0] == 200
        assert world.saved.names == LARK
        for agent, user in (("Quill", "Ana Lima"), ("Lark", "Ines"),
                            ("Quill", "Ines")):
            assert put(world, agent, user) == (409, {
                "error": "names_confirmed", "message": TOLD_NAMES_CONFIRMED})
        assert world.saved.names == LARK
        assert world.memory.parties == LARK
        # The names that stand are read as before.
        assert world.request("GET", "/api/names")[2]["agent"] == "Lark"
    finally:
        world.server.stop()


def test_the_same_names_again_are_answered_as_before():
    world = World(names=None)
    try:
        assert put(world, "Lark", "Ana Lima")[0] == 200
        status, data = put(world, "  Lark ", "Ana Lima ")
        assert status == 200
        assert (data["agent"], data["user"]) == ("Lark", "Ana Lima")
    finally:
        world.server.stop()


def test_names_naming_refuses_are_refused_as_ever_once_confirmed():
    world = World()
    try:
        status, data = put(world, "Lark", "")
        assert (status, data["error"], data["field"]) == (
            400, "names_refused", "user")
    finally:
        world.server.stop()


def test_of_two_at_once_the_first_wins_and_the_second_is_refused():
    memory = FakeMemory()
    world = World(names=None, memory=memory)
    entered = threading.Event()

    def slow(parties):
        entered.set()
        time.sleep(0.4)
        naming(parties, memory=memory, save_names=world.saved.save)
    world.server.naming = slow
    answers = {}
    try:
        first = threading.Thread(target=lambda: answers.setdefault(
            "first", put(world, "Lark", "Ana Lima")))
        first.start()
        assert entered.wait(5)
        second = put(world, "Quill", "Ines")
        first.join(10)
        assert answers["first"][0] == 200
        assert second == (409, {"error": "names_confirmed",
                                "message": TOLD_NAMES_CONFIRMED})
        assert world.saved.names == LARK
    finally:
        world.server.stop()


def test_the_composition_root_keeps_the_names_for_good(tmp_path):
    theophilus = Theophilus(placed(tmp_path))
    theophilus.start()
    try:
        assert request(theophilus, "PUT", "/api/names",
                       {"agent": "Lark", "user": "Ana"})[0] == 200
        status, data = request(theophilus, "PUT", "/api/names",
                               {"agent": "Quill", "user": "Ana"})
        assert (status, data["error"]) == (409, "names_confirmed")
        assert request(theophilus, "GET", "/api/names")[1]["agent"] == "Lark"
    finally:
        theophilus.stop()
