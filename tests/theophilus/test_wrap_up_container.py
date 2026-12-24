"""A wrap-up against the real provider: Theophilus wired by the composition
root on a temporary directory, with Claude Code in the proof
container, started as its agent account by the container's launcher. Skipped
unless THEOPHILUS_PROOF_CONTAINER names the running container, as in

    THEOPHILUS_PROOF_CONTAINER=theophilus-proof pytest tests/theophilus

Two messages tell the agent something made up; "New session" wraps the
session up; the Worker runs its consolidation's tasks through the Model;
and, after a restart, the agent answers the first message of the new
session knowing what the first one said. Every run uses the smallest
model, at most three turns, and keeps the account's connectors and
plugins out: about six calls of the Model in all. The new session's
stored context is read last, for what the consolidation wrote."""

import os
import time

import pytest

import mindpalace
from clocks import palace_of
from test_composition import environment, request
from test_wrap_up_whole_path import said
from theophilus.composition import Theophilus, configuration

CONTAINER = os.environ.get("THEOPHILUS_PROOF_CONTAINER")

pytestmark = pytest.mark.skipif(
    not CONTAINER, reason="needs the proof container: set "
                          "THEOPHILUS_PROOF_CONTAINER to its name")


def consolidated(theophilus, seconds=600):
    """Waits until no task is pending or running, and gives each task's
    kind and state, oldest first."""
    ends = time.monotonic() + seconds
    while time.monotonic() < ends:
        listed = [(task["kind"], task["state"]) for task in
                  reversed(palace_of(theophilus).tasks())]
        if listed and all(state in ("done", "failed")
                          for _, state in listed):
            return listed
        time.sleep(1)
    raise AssertionError("the consolidation did not end in time")


def test_after_new_session_the_agent_answers_knowing_the_first_session(
        tmp_path):
    config = configuration(environment(
        tmp_path,
        THEOPHILUS_PROVIDER_COMMAND=f"docker exec -i -u theophilus "
                                    f"{CONTAINER} run-as-agent claude "
                                    f"--max-turns 3",
        THEOPHILUS_MODEL="haiku", THEOPHILUS_CONNECTORS="off"))
    theophilus = Theophilus(config)
    theophilus.start()
    try:
        assert request(theophilus, "PUT", "/api/names",
                       {"agent": "Lark", "user": "Ana Lima"})[0] == 200
        said(theophilus, "c-1", "A made-up fact for later: my neighbour "
                                "Orla keeps three tortoises named Severn, "
                                "Tamar and Exe. Reply in one sentence.")
        said(theophilus, "c-2", "Orla is teaching them to come to a green "
                                "whistle. Reply in one sentence.")
        first = request(theophilus, "GET", "/api/messages")[1]["session"]
        assert request(theophilus, "POST", "/api/new-session", {}) == \
            (200, {"wrapped_up": first})
        listed = consolidated(theophilus)
        assert listed[0] == ("extract", "done")
        assert all(state == "done" for _, state in listed)
    finally:
        theophilus.stop()
    with mindpalace.MindPalace(config.memory_dir,
                               config.memory_key_file.read_text()) as palace:
        assert all(task["state"] == "done" for task in palace.tasks())
    restarted = Theophilus(config)
    restarted.start()
    try:
        reply = said(restarted, "c-3", "What are my neighbour's tortoises "
                                       "called? Answer in one short "
                                       "sentence.")
        assert all(name in reply["text"]
                   for name in ("Severn", "Tamar", "Exe"))
        later = request(restarted, "GET", "/api/messages")[1]
        assert later["session"] != first and len(later["messages"]) == 2
    finally:
        restarted.stop()
    # The new session's context, as it was stored at its first call, holds
    # what the consolidation wrote: the recent messages would hold the
    # first session's words even had nothing been consolidated.
    assert consolidated_into(config, later["session"])


def consolidated_into(config, session):
    """Whether the session's stored context holds, among today's rows, an
    episode about Orla: only the consolidation writes one, whatever words
    the Model chose and whether or not it made Orla an entity."""
    with mindpalace.MindPalace(config.memory_dir,
                               config.memory_key_file.read_text()) as palace:
        parts = {part.name: part.text
                 for part in palace.build_context(session)}
    days = parts["yesterday and today"]
    return any("[episode:" in line and "Orla" in line
               for line in days.splitlines())
