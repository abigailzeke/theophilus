"""The Provider port's adapter for Claude Code, against the real program in
the proof container, started as its agent account by the container's
launcher. Skipped unless THEOPHILUS_PROOF_CONTAINER names the running
container, as in

    THEOPHILUS_PROOF_CONTAINER=theophilus-proof pytest tests/theophilus

Each run uses the smallest model, at most three turns, and keeps the
account's connectors and plugins out. The two tests make four runs: a
first message, which looks for its conversation and then starts it, a
second message, and a memory prompt."""

import json
import os
import uuid

import pytest

from theophilus.adapters.outbound.child_process import ChildProcessRunner
from theophilus.adapters.outbound.claude_code import ClaudeCodeProvider
from theophilus.ports.provider import Submission
from theophilus.run_limits import Limits

CONTAINER = os.environ.get("THEOPHILUS_PROOF_CONTAINER")

pytestmark = pytest.mark.skipif(
    not CONTAINER, reason="needs the proof container: set "
                          "THEOPHILUS_PROOF_CONTAINER to its name")

CONTEXT = ("# The profile of Lark, the agent\n\nLark is a calm, brief agent.\n\n"
           "# The profile of Ana Lima, the user\n\nAna Lima lives in Westbury "
           "and likes old maps.")


def provider():
    runner = ChildProcessRunner(("docker", "exec", "-i", "-u", "theophilus",
                                 CONTAINER, "run-as-agent", "claude"))
    return ClaudeCodeProvider(runner, tool_server="http://127.0.0.1:8765/mcp",
                              permission_tool="approve", connectors=False,
                              model="haiku", max_turns=3,
                              limits=Limits(ceiling=120), timeout=120)


def test_two_messages_of_a_session_are_one_conversation():
    session = f"container-test-{uuid.uuid4()}"
    pieces = []
    first = provider().submit(Submission(
        session, CONTEXT, "Remember this made-up word for later: fernquill. "
                          "Then write one short sentence about rivers."),
        pieces.append)
    assert len(pieces) > 1 and "".join(pieces) == first.text
    assert 0 < first.context_tokens < first.context_window
    second = provider().submit(Submission(
        session, CONTEXT, "What was the made-up word, and in which town does "
                          "the user live? Answer in one short sentence."))
    assert "fernquill" in second.text.lower()
    assert "westbury" in second.text.lower()
    assert second.context_tokens > first.context_tokens


def test_a_memory_prompt_gives_an_answer_its_schema_describes():
    answer = provider().background(
        "Give the number of wheels a bicycle has.",
        {"type": "object", "properties": {"wheels": {"type": "integer"}},
         "required": ["wheels"], "additionalProperties": False})
    assert json.loads(answer.text) == {"wheels": 2}
    assert answer.usage["output_tokens"] > 0
