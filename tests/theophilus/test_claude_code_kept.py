"""What the adapter keeps of a run until it has ended: the events that are
read then, and no other, since an hour of writing gives an event for each
piece of text. Whatever is read of a run is the same as if every event had
been kept, on each recording there is."""

import json

import pytest

from test_claude_code import (
    LATER,
    PROMPT,
    RECORDINGS,
    SCHEMA,
    FakeRunner,
    events,
    provider,
    recorded,
)
from theophilus.adapters.outbound import claude_code
from theophilus.adapters.outbound.claude_code import _failure, _Outcome
from theophilus.ports.provider import CallFailed, Unavailable


@pytest.fixture
def kept(monkeypatch):
    """Runs a recording, and gives the outcome that the adapter made of
    it."""
    def outcome(name, **changed):
        made = []

        class Kept(_Outcome):
            def __init__(self, *given):
                super().__init__(*given)
                made.append(self)

        monkeypatch.setattr(claude_code, "_Outcome", Kept)
        # A conversation that is not found is begun by a second start.
        recording = {**recorded(name), **changed}
        adapter = provider(FakeRunner(recording, recording))
        try:
            adapter.background(PROMPT, SCHEMA) if name.startswith(
                "background") else adapter.submit(LATER)
        except (CallFailed, Unavailable):
            pass
        return made[0]
    return outcome


def named(event):
    """An event by what it is: its type, with its subtype or, for one of the
    stream's, that of what it carries."""
    inner = event.get("event") or {}
    return (event["type"], event.get("subtype") or inner.get("type"))


def test_a_run_keeps_what_is_read_once_it_has_ended_and_nothing_else(kept):
    name = "message-subagents-background"
    all_ = events(recorded(name))
    outcome = kept(name)
    assert {named(event) for event in outcome.events} == {
        ("system", "init"), ("assistant", None), ("result", "success"),
        ("stream_event", "message_start"), ("stream_event", "message_delta")}
    # Each in its order, and every one but the later starts, which begin
    # nothing.
    starts = [event for event in all_ if named(event) == ("system", "init")]
    assert len(starts) > 1
    assert outcome.events == [
        event for event in all_ if named(event) in {
            named(each) for each in outcome.events}
        and not any(event is later for later in starts[1:])]


def test_no_piece_of_text_and_no_tool_result_is_kept(kept):
    gone = {("stream_event", "content_block_delta"), ("user", None)}
    name = "message-ended-call-sigint"
    assert gone <= {named(event) for event in events(recorded(name))}
    assert not gone & {named(event) for event in kept(name).events}


def test_lines_that_are_no_events_are_kept(kept):
    said = ["Warning: slow disk", '["no", "event"]']
    name = "message-resumed"
    assert kept(name, stdout=[*said, *recorded(name)["stdout"]]).others == \
        said


@pytest.mark.parametrize("whose", ["the agent's", "a subagent's",
                                   "a memory prompt's"])
@pytest.mark.parametrize("carried", ["message_start", ["message_start"], 7,
                                     None],
                         ids=["a text", "a list", "a number", "nothing"])
def test_a_stream_event_that_carries_no_event_is_passed_over(carried, whose):
    prompt = whose == "a memory prompt's"
    recording = recorded("background" if prompt else "message-resumed")
    odd = json.dumps({
        "type": "stream_event", "event": carried, "parent_tool_use_id":
        "toolu_made01" if whose == "a subagent's" else None})
    first, *rest = recording["stdout"]
    adapter = provider(FakeRunner(
        recording, {**recording, "stdout": [first, odd, *rest]}))
    given = [[], []]
    asked = [adapter.background(PROMPT, SCHEMA) if prompt else
             adapter.submit(LATER, pieces.append) for pieces in given]
    assert asked[0] == asked[1] and given[0] == given[1]


def read(outcome):
    """All that is read of a run once it has ended."""
    result = outcome.result() or {}
    try:
        checked = outcome.checked("haiku")
    except (CallFailed, Unavailable) as error:
        checked = (type(error), str(error), error.reason,
                   getattr(error, "usage", None))
    return {"checked": checked, "text": outcome.text(),
            "context": outcome.context(result), "results": outcome.results(),
            "usage": outcome.usage(), "init": outcome.first("system", "init"),
            "assistant": outcome.main("assistant"),
            "subagent": outcome.subagent_model(),
            "not found": outcome.no_conversation(),
            "failure": _failure(result, outcome)}


@pytest.mark.parametrize("name", sorted(
    path.stem for path in RECORDINGS.glob("*.json")))
def test_what_is_read_of_a_run_is_as_if_every_event_were_kept(kept, name):
    outcome = kept(name)
    recording = recorded(name)
    assert read(outcome) == read(_Outcome(
        events(recording), [], recording["code"], recording["stderr"] or "",
        None, None))
