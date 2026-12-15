"""The API server's two routes for a session that could not be taken into
the memory, over real HTTP: the list, the
retry at the user's press, each refusal, the Host and Origin checks, and
two presses at once against a real memory (docs/mind-palace.md, 8.4 and
8.5)."""

import json
import secrets
import threading
import time

import pytest

from fakes import FakeLog, FakeMemory, FakeSecretStore
from log_support import requests_logged
from test_api_server import World, exchange
from test_failed_consolidations import (
    failed,
    said,
    updates_failed,
    wrapped_up,
)
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.secret_store import MemoryKey

LIST = "/api/unsaved-sessions"


def retry_path(session):
    return f"/api/unsaved-sessions/{session}/retry"


class Retries:
    """The memory's retry, with each session it was given kept."""

    def __init__(self, memory):
        self.memory = memory
        self.given = []

    def __call__(self, session):
        self.given.append(session)
        return self.memory.retry_consolidation(session)


def served(memory):
    retries = Retries(memory)
    world = World(memory=memory,
                  failed_consolidations=memory.failed_consolidations,
                  retry_consolidation=retries)
    world.retries = retries
    return world


@pytest.fixture
def world():
    made = served(FakeMemory())
    yield made
    made.server.stop()


def test_with_no_session_unsaved_the_list_is_empty(world):
    assert world.request("GET", LIST)[::2] == (200, {"sessions": []})


def test_a_session_whose_work_failed_is_listed_with_when_it_was_wrapped_up(
        world):
    failed(world.memory, "s-1")
    status, headers, data = world.request("GET", LIST)
    assert status == 200
    assert data == {"sessions": [{"id": "s-1",
                                  "wrapped_up_at":
                                  "2026-12-10T21:40:03+08:00"}]}
    assert headers["Content-Type"] == "application/json"
    assert headers["Cache-Control"] == "no-store"


def test_the_list_is_oldest_first(world):
    failed(world.memory, "s-2")
    failed(world.memory, "s-1")
    assert [session["id"] for session in
            world.request("GET", LIST)[2]["sessions"]] == ["s-2", "s-1"]


def test_a_session_whose_work_is_pending_is_not_listed(world):
    wrapped_up(world.memory, "s-1")
    world.memory.fail_task(world.memory.next_task().id, "failed once")
    assert world.request("GET", LIST)[2] == {"sessions": []}


def test_a_retry_makes_its_work_pending_and_takes_it_off_the_list(world):
    failed(world.memory, "s-1")
    assert world.request("POST", retry_path("s-1"), {})[::2] == \
        (200, {"id": "s-1"})
    assert world.retries.given == ["s-1"]
    assert world.request("GET", LIST)[2] == {"sessions": []}
    assert [(task.state, task.attempts) for task in world.memory.tasks] == \
        [("pending", 0)]


def test_a_session_that_fails_again_comes_back(world):
    failed(world.memory, "s-1")
    world.request("POST", retry_path("s-1"), {})
    task = world.memory.next_task()
    world.memory.fail_task(task.id, "failed")
    world.memory.fail_task(world.memory.next_task().id, "failed")
    assert [session["id"] for session in
            world.request("GET", LIST)[2]["sessions"]] == ["s-1"]


@pytest.mark.parametrize("arrange", ["never seen", "not wrapped up",
                                     "pending", "retried already"])
def test_a_retry_of_a_session_not_on_the_list_is_unknown_and_changes_nothing(
        world, arrange):
    memory = world.memory
    if arrange == "not wrapped up":
        memory.record_message(said("s-1", "Good morning.", "m-1"))
    elif arrange == "pending":
        wrapped_up(memory, "s-1")
    elif arrange == "retried already":
        failed(memory, "s-1")
        assert world.request("POST", retry_path("s-1"), {})[0] == 200
    before = [(task.state, task.attempts) for task in memory.tasks]
    status, _, data = world.request("POST", retry_path("s-1"), {})
    assert status == 404
    assert data["error"] == "unknown_session" and data["message"]
    assert [(task.state, task.attempts) for task in memory.tasks] == before


def test_a_session_id_is_read_with_its_percent_signs_decoded(world):
    failed(world.memory, "a b/c")
    assert world.request("POST", retry_path("a%20b%2Fc"), {})[::2] == \
        (200, {"id": "a b/c"})
    assert world.retries.given == ["a b/c"]


@pytest.mark.parametrize("ident", ["", "s" * 201, "s-%00", "%ff"],
                         ids=["empty", "too long", "a NUL", "not UTF-8"])
def test_an_id_no_session_can_have_is_unknown_and_asks_nothing(world,
                                                               ident):
    status, _, data = world.request("POST", retry_path(ident), {})
    assert (status, data["error"]) == (404, "unknown_session")
    assert world.retries.given == []


@pytest.mark.parametrize("body", [{"retry": True}, [], None, "", 0],
                         ids=["a key", "a list", "null", "a string", "0"])
def test_a_retry_whose_body_is_not_an_empty_object_is_refused(world, body):
    failed(world.memory, "s-1")
    status, _, data = world.request("POST", retry_path("s-1"),
                                    raw=json.dumps(body).encode())
    assert (status, data["error"]) == (400, "bad_request")
    assert world.retries.given == []
    assert [task.state for task in world.memory.tasks] == ["failed"]


def test_a_retry_with_no_json_body_is_refused(world):
    failed(world.memory, "s-1")
    assert world.request("POST", retry_path("s-1"))[0] == 415
    assert world.retries.given == []


@pytest.mark.parametrize("method, path, allowed", [
    ("POST", LIST, "GET"), ("PUT", LIST, "GET"), ("DELETE", LIST, "GET"),
    ("GET", retry_path("s-1"), "POST"), ("PUT", retry_path("s-1"), "POST"),
    ("DELETE", retry_path("s-1"), "POST")])
def test_any_other_method_is_405_with_allow(world, method, path, allowed):
    status, headers, data = world.request(method, path, {})
    assert status == 405 and data["error"] == "method_not_allowed"
    assert headers["Allow"] == allowed


@pytest.mark.parametrize("method, path", [("GET", LIST),
                                          ("POST", retry_path("s-1"))])
def test_a_host_not_on_the_list_is_refused(world, method, path):
    failed(world.memory, "s-1")
    status, _ = exchange(world.server, method, path,
                         [("Host", "theophilus.attacker.example")],
                         b"{}" if method == "POST" else None)
    assert status == 421
    assert world.retries.given == []


def test_a_retry_from_another_origin_is_refused(world):
    failed(world.memory, "s-1")
    port = world.server.address[1]
    status, data = exchange(world.server, "POST", retry_path("s-1"),
                            [("Host", f"127.0.0.1:{port}"),
                             ("Origin", "https://attacker.example")], b"{}")
    assert (status, data["error"]) == (403, "origin_refused")
    assert world.retries.given == []
    status, data = exchange(world.server, "POST", retry_path("s-1"),
                            [("Host", f"127.0.0.1:{port}"),
                             ("Origin", f"http://127.0.0.1:{port}")], b"{}")
    assert (status, data) == (200, {"id": "s-1"})


def test_a_memory_that_cannot_be_used_is_503(world):
    failed(world.memory, "s-1")
    world.memory.close()
    for method, path in (("GET", LIST), ("POST", retry_path("s-1"))):
        status, _, data = world.request(method, path,
                                        {} if method == "POST" else None)
        assert (status, data["error"]) == (503, "memory_unavailable")


def test_a_retry_is_logged_by_its_route_and_never_by_its_id(world):
    failed(world.memory, "s-secret")
    world.server.log = FakeLog()
    world.request("POST", retry_path("s-secret"), {})
    world.request("POST", retry_path("s-other"), {})
    log = requests_logged(world.server.log, 2)
    assert "POST /api/unsaved-sessions/<id>/retry 200" in log
    assert "POST /api/unsaved-sessions/<id>/retry 404" in log
    entries = repr(world.server.log.entries)
    assert "s-secret" not in entries and "s-other" not in entries


def test_two_presses_at_once_make_each_task_pending_once(tmp_path):
    memory = MindPalaceMemory(tmp_path / "memory", FakeSecretStore(
        MemoryKey(secrets.token_hex(32))))
    updates = updates_failed(memory)
    palace = memory._memory()
    retried = []
    retry_task = palace.retry_task

    def slow_retry(task):
        retried.append(task)
        time.sleep(0.05)
        retry_task(task)

    palace.retry_task = slow_retry
    world = served(memory)
    start = threading.Barrier(2)
    answers = []

    def press():
        start.wait()
        status, _, data = world.request("POST", retry_path("s-1"), {})
        answers.append((status, data.get("error") or data.get("id")))

    try:
        presses = [threading.Thread(target=press) for _ in range(2)]
        for thread in presses:
            thread.start()
        for thread in presses:
            thread.join(10)
        assert sorted(answers) == [(200, "s-1"), (404, "unknown_session")]
        assert sorted(retried) == sorted(updates)
    finally:
        world.server.stop()
        memory.close()
