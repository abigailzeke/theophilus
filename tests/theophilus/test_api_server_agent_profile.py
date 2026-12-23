"""The memory's profile of the agent, through the API server, over real
HTTP: GET /api/agent-profile gives it as the memory keeps it, or says there
is none; a memory that cannot be used is 503, as for every other read of
it; it is held to the checks of every other route; and it is logged as a
request and as a read of the memory, with nothing of the profile. Last,
through the composition root and Mind Palace itself."""

import inspect
import json

import pytest

from fakes import FakeLog, FakeMemory
from log_support import requests_logged
from test_api_server import World
from test_composition import placed, request
from test_log_whole_path import named
from test_memory_contract import (
    AGENT_PROFILE as KEPT,
    LARK_AND_ANA,
    describe_the_agent,
)
from theophilus.adapters.inbound.api_server import (
    AGENT_PROFILE,
    ROUTES,
    ApiServer,
)
from theophilus.composition import Theophilus
from theophilus.ports.memory import Parties
from theophilus.user_settings import UserSettings

PATH = "/api/agent-profile"
PROFILE = ("## Facts\n\n- Rowan keeps Ines's diary.\n\n"
           "## State\n\nNothing recorded.\n\n"
           "## Essence\n\nNothing recorded.")


@pytest.fixture
def memory():
    made = FakeMemory()
    made.set_parties(Parties("Rowan", "Ines"))
    return made


@pytest.fixture
def world(memory):
    made = World([], agent_profile=memory.agent_profile, log=FakeLog())
    yield made
    made.server.stop()


def test_the_route_is_a_read_and_nothing_else():
    assert AGENT_PROFILE == PATH
    assert ROUTES[AGENT_PROFILE] == ("GET",)


def test_the_server_takes_the_read_as_it_takes_its_neighbours():
    given = inspect.signature(ApiServer).parameters
    assert given["agent_profile"].default is inspect.Parameter.empty
    assert given["agent_profile"].kind is given["day_start_hour"].kind


def test_with_none_kept_it_says_there_is_none(world):
    status, headers, data = world.request("GET", PATH)
    assert status == 200
    assert headers["Content-Type"] == "application/json"
    assert headers["Cache-Control"] == "no-store"
    assert data == {"profile": None}


def test_it_is_given_as_the_memory_keeps_it_and_alone(world, memory):
    memory.profile = PROFILE
    status, _, data = world.request("GET", PATH)
    assert (status, data) == (200, {"profile": PROFILE})


def test_it_is_read_from_the_memory_each_time(world, memory):
    memory.profile = PROFILE
    world.request("GET", PATH)
    memory.profile = PROFILE.replace("diary", "accounts")
    assert "accounts" in world.request("GET", PATH)[2]["profile"]


def test_a_memory_that_cannot_be_used_is_unavailable(world, memory):
    memory.close()
    status, _, data = world.request("GET", PATH)
    assert (status, data["error"]) == (503, "memory_unavailable")
    assert data["message"] == "The memory is unavailable."


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
def test_it_takes_a_read_alone(world, method):
    status, headers, data = world.request(method, PATH, {})
    assert (status, data["error"]) == (405, "method_not_allowed")
    assert headers["Allow"] == "GET"


def test_it_is_held_to_the_host_check(world):
    status, _, _ = world.request("GET", PATH,
                                 headers={"Host": "elsewhere.example"})
    assert status == 421


def test_each_read_is_logged_as_a_request_and_nothing_of_the_profile(
        world, memory):
    memory.profile = PROFILE
    world.request("GET", PATH)
    assert requests_logged(world.server.log) == [f"GET {PATH} 200"]
    logged = json.dumps([entry.fields for entry in world.server.log.entries],
                        default=str)
    assert "diary" not in logged and "Facts" not in logged


def test_through_the_composition_root_it_is_the_one_mind_palace_keeps(
        tmp_path):
    config = placed(tmp_path)
    config.settings_dir.mkdir(mode=0o700)
    UserSettings(config.settings_dir).save_names(LARK_AND_ANA)
    theophilus = Theophilus(config)
    theophilus.memory.set_parties(LARK_AND_ANA)
    # Before the start, so that no Worker takes a task answered here.
    describe_the_agent(theophilus.memory)
    theophilus.start()
    try:
        assert request(theophilus, "GET", PATH) == (200, {"profile": KEPT})
        read = named(theophilus, "api_server", "memory.agent_profile")
        assert [(entry.level, entry.fields) for entry in read] == [
            ("debug", {"present": True})]
    finally:
        theophilus.stop()
