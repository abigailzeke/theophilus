"""The whole path against the real provider: Theophilus wired by the
composition root on a temporary directory, with Claude Code in the proof
container, started as its agent account by the container's launcher.
Skipped unless THEOPHILUS_PROOF_CONTAINER names the running container, as
in

    THEOPHILUS_PROOF_CONTAINER=theophilus-proof pytest tests/theophilus

It makes three runs: a first message, which looks for its conversation and
then starts it, and, after a restart, a second message. Each run uses the
smallest model, at most three turns, and keeps the account's connectors and
plugins out."""

import os

import pytest

from test_composition import environment, request
from theophilus.composition import Theophilus, configuration

CONTAINER = os.environ.get("THEOPHILUS_PROOF_CONTAINER")

pytestmark = pytest.mark.skipif(
    not CONTAINER, reason="needs the proof container: set "
                          "THEOPHILUS_PROOF_CONTAINER to its name")


def test_after_a_restart_the_agent_answers_knowing_the_first_message(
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
        status, sent = request(theophilus, "POST", "/api/messages", {
            "id": "container-1", "text": "Remember this made-up word for "
                                         "later: fernquill. Then write one "
                                         "short sentence about rivers."})
        first, *pieces, answered, (last, reply) = sent
        assert (first[0], answered[0]) == ("recorded", "recorded")
        assert last == "reply" and len(pieces) > 1
        assert "".join(data["text"] for _, data in pieces) == reply["text"]
        assert 0 < reply["context_tokens"] < reply["context_window"]
    finally:
        theophilus.stop()
    restarted = Theophilus(config)
    restarted.start()
    try:
        status, sent = request(restarted, "POST", "/api/messages", {
            "id": "container-2", "text": "What was the made-up word? Answer "
                                         "in one short sentence."})
        assert sent[-1][0] == "reply"
        assert "fernquill" in sent[-1][1]["text"].lower()
        read = request(restarted, "GET", "/api/messages")[1]
        assert len(read["messages"]) == 4
    finally:
        restarted.stop()
