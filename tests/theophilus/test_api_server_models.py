"""The models through the API server, over real HTTP: the read that gives
each role's choices, the user's choice and the model it last ran on; the
write that sets a role's choice; their refusals and their log entries,
held to the checks of the other routes; and a message, or the first words,
whose model the provider refused."""

import http.client
import json
import time

import pytest

from fakes import FakeLog
from test_api_server_first_words import Gate, made  # noqa: F401
from log_support import requests_logged
from test_api_server import World, events, exchange
from theophilus.adapters.inbound.api_server import MODELS, ROUTES
from theophilus.ports.provider import (
    CONVERSATION,
    MEMORY,
    ROLES,
    SUBAGENTS,
    ModelChoice,
    ModelUnavailable,
)

CHOICES = (ModelChoice(None, "Default"), ModelChoice("fable", "Fable"),
           ModelChoice("sonnet", "Sonnet"), ModelChoice("opus", "Opus"),
           ModelChoice("haiku", "Haiku"))
CHOICES_SHOWN = [{"name": None, "label": "Default"},
                 {"name": "fable", "label": "Fable"},
                 {"name": "sonnet", "label": "Sonnet"},
                 {"name": "opus", "label": "Opus"},
                 {"name": "haiku", "label": "Haiku"}]


class Store:
    """The user's choices as User settings keeps them, and the models each
    role last ran on, as the composition root holds them."""

    def __init__(self, chosen=None, used=None, defaults=None):
        self.chosen = dict(chosen or {})
        self.used = dict(used or {})
        self.defaults = defaults or {}
        self.set = []

    def choose(self, role, model):
        self.set.append((role, model))
        if model is None:
            self.chosen.pop(role, None)
        else:
            self.chosen[role] = model

    def given(self):
        return dict(model_choices={role: (lambda: CHOICES) for role in ROLES},
                    chosen_models=lambda: dict(self.chosen),
                    choose_model=self.choose,
                    model_defaults=self.defaults,
                    models_used=lambda: dict(self.used))


@pytest.fixture
def store():
    return Store({CONVERSATION: "opus"}, {MEMORY: "claude-haiku-5-5"})


@pytest.fixture
def world(store):
    made = World([], **store.given())
    yield made
    made.server.stop()


def put(world, body, headers=None):
    return world.request("PUT", "/api/models", body, headers)


def test_the_route_takes_a_read_and_a_write():
    assert ROUTES[MODELS] == ("GET", "PUT")


def test_the_read_gives_each_roles_choices_choice_and_last_model(world):
    status, headers, data = world.request("GET", "/api/models")
    assert status == 200
    assert headers["Content-Type"] == "application/json"
    assert headers["Cache-Control"] == "no-store"
    assert data == {"models": [
        {"role": "conversation", "choices": CHOICES_SHOWN, "chosen": "opus",
         "default": None, "last_used": None},
        {"role": "memory", "choices": CHOICES_SHOWN, "chosen": None,
         "default": None, "last_used": "claude-haiku-5-5"},
        {"role": "subagents", "choices": CHOICES_SHOWN, "chosen": None,
         "default": None, "last_used": None}]}


def test_the_read_says_what_default_means_on_this_deployment():
    """The model the deployment gives a role for "Default", and null where
    it gives none."""
    store = Store(defaults={CONVERSATION: "haiku", MEMORY: "haiku",
                            SUBAGENTS: None})
    world = World([], **store.given())
    try:
        _, _, data = world.request("GET", "/api/models")
        assert [(role["role"], role["default"]) for role in data["models"]] \
            == [("conversation", "haiku"), ("memory", "haiku"),
                ("subagents", None)]
        _, _, data = put(world, {"role": "memory", "model": "opus"})
        assert data["models"][1]["default"] == "haiku"
    finally:
        world.server.stop()


def test_the_write_sets_a_roles_choice_and_answers_as_the_read(world,
                                                                store):
    status, _, data = put(world, {"role": "subagents", "model": "haiku"})
    assert status == 200
    assert store.set == [(SUBAGENTS, "haiku")]
    assert data == world.request("GET", "/api/models")[2]
    assert [role["chosen"] for role in data["models"]] == \
        ["opus", None, "haiku"]


def test_null_sets_a_role_back_to_default(world, store):
    status, _, data = put(world, {"role": "conversation", "model": None})
    assert status == 200
    assert store.set == [(CONVERSATION, None)]
    assert data["models"][0]["chosen"] is None


@pytest.mark.parametrize("body", [
    {}, {"role": "conversation"}, {"model": "opus"},
    {"role": "conversation", "model": "opus", "more": 1},
    {"role": "dashboard", "model": "opus"}, {"role": None, "model": "opus"},
    {"role": "conversation", "model": 3},
    {"role": "conversation", "model": ["opus"]},
    ["conversation", "opus"], "opus", None])
def test_a_body_of_another_shape_is_refused_and_nothing_saved(world, store,
                                                              body):
    status, _, data = world.request("PUT", "/api/models",
                                    raw=json.dumps(body).encode())
    assert status == 400
    assert data["error"] == "bad_request"
    assert "role" in data["message"] and "model" in data["message"]
    assert store.set == []


@pytest.mark.parametrize("model", ["claude-opus-9", "default", "best",
                                   "Opus", ""])
def test_a_model_not_among_the_choices_is_refused(world, store, model):
    status, _, data = put(world, {"role": "memory", "model": model})
    assert (status, data["error"]) == (400, "unknown_model")
    assert data["message"] == ("That model is not one of the choices for "
                               "this role.")
    assert store.set == []


@pytest.mark.parametrize("method", ["POST", "DELETE", "PATCH"])
def test_another_method_is_refused(world, store, method):
    status, headers, data = world.request(method, "/api/models",
                                          {"role": "memory", "model": None})
    assert (status, data["error"]) == (405, "method_not_allowed")
    assert headers["Allow"] == "GET, PUT"
    assert store.set == []


def test_a_host_not_on_the_list_is_refused(world, store):
    body = json.dumps({"role": "memory", "model": "haiku"}).encode()
    for method, sent in (("GET", None), ("PUT", body)):
        status, data = exchange(world.server, method, "/api/models",
                                [("Host", "evil.example")], sent)
        assert (status, data["error"]) == (421, "host_refused")
    assert store.set == []


def test_a_write_from_another_origin_is_refused(world, store):
    port = world.server.address[1]
    status, _, data = put(world, {"role": "memory", "model": "haiku"},
                          {"Origin": "http://evil.example"})
    assert (status, data["error"]) == (403, "origin_refused")
    status, _, _ = put(world, {"role": "memory", "model": "haiku"},
                       {"Origin": f"http://localhost:{port}"})
    assert status == 200
    assert store.set == [(MEMORY, "haiku")]


def test_a_body_not_sent_as_json_or_without_its_length_is_refused(world,
                                                                  store):
    connection = http.client.HTTPConnection(*world.server.address,
                                            timeout=10)
    connection.request("PUT", "/api/models",
                       body=b'{"role": "memory", "model": null}',
                       headers={"Content-Type": "text/plain"})
    response = connection.getresponse()
    assert response.status == 415
    response.read()
    connection.close()
    status, data = exchange(world.server, "PUT", "/api/models",
                            [("Host", f"127.0.0.1:{world.server.address[1]}"),
                             ("Content-Type", "application/json")])
    assert (status, data["error"]) == (411, "length_required")
    assert store.set == []


def test_each_request_is_logged_as_the_other_routes_are(store):
    log = FakeLog()
    world = World([], log=log, **store.given())
    try:
        world.request("GET", "/api/models")
        put(world, {"role": "memory", "model": "haiku"})
        put(world, {"role": "memory", "model": "claude-opus-9"})
        assert requests_logged(log, 3) == [
            "GET /api/models 200", "PUT /api/models 200",
            "PUT /api/models 400"]
        levels = [(entry.level, entry.fields.get("kind"))
                  for entry in log.entries if entry.name == "request"]
        assert levels == [("debug", None), ("info", None),
                          ("warning", "unknown_model")]
    finally:
        world.server.stop()


# A model the provider refused.


class Refusing:
    """The Provider port, whose every submission's model is refused."""

    def __init__(self, model):
        self.model = model

    def submit(self, submission, on_text=None):
        raise ModelUnavailable(self.model)

    def background(self, prompt, schema):
        raise ModelUnavailable(self.model)

    def models(self):
        return CHOICES


def test_a_message_whose_model_was_refused_says_so_naming_it():
    world = World(Refusing("opus"))
    try:
        status, sent = world.send("Hello.")
        assert status == 200
        assert sent[-1] == ("error", {
            "error": "model_unavailable",
            "message": "The model opus is not available."})
    finally:
        world.server.stop()


@pytest.mark.parametrize("model", [None, "two words", "-p"])
def test_a_model_of_no_models_shape_is_not_named(model):
    world = World(Refusing(model))
    try:
        _, sent = world.send("Hello.")
        assert sent[-1] == ("error", {"error": "model_unavailable",
                                      "message": "The model is not "
                                                 "available."})
    finally:
        world.server.stop()


def test_the_first_words_whose_model_was_refused_say_so_naming_it(made):
    gate = Gate(error=ModelUnavailable("sonnet"))
    world = made(gate, names=None)
    assert world.names()[0] == 200
    assert gate.waiting.wait(10)
    watch = world.later("GET", "/api/first-words")
    time.sleep(0.3)
    gate.open()
    status, sent = watch()
    assert status == 200
    assert sent[-1] == ("error", {
        "error": "model_unavailable",
        "message": "The model sonnet is not available, so the agent's "
                   "first words were not written."})
    assert world.ended()
    assert world.memory.messages == []
