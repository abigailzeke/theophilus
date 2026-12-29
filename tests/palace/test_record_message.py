"""record_message: what it keeps, what it refuses, and what a key that is
held already is answered."""

import json
import threading

import pytest

from palace.core.failures import Failure
from support import record, said

NOTE = {"name": "plan.pdf", "media_type": "application/pdf"}


def _refused(host, **arguments):
    answer = host.call("record_message", **arguments)
    assert answer.status == 200
    told = json.loads(answer.failure)
    assert set(told) == {"kind", "message"}
    return told["kind"]


def test_a_message_is_recorded_and_read_as_it_was_given(host, agent):
    given = said("k-1", "Two lines,\n\x00 and a nul \U0001f600",
                 name="In\xeas", sender="agent",
                 attachments=[NOTE, {**NOTE, "name": "b"}])
    assert host.call("record_message", **given).held == {
        "message_id": "message:1", "created": True,
        "name_refused": False}
    assert agent.call("read_message", id="message:1").held == {
        "message": {
            "id": "message:1", "time": given["time"], "sender": "agent",
            "name": given["name"], "text": given["text"], "cut": False,
            "attachments": given["attachments"]},
        "part": 1, "parts": 1}


@pytest.mark.parametrize("given, returned", [
    ("2026-12-07T18:15:00+08:00", "2026-12-07T18:15:00.000+08:00"),
    ("2026-12-07t18:15:00.1239z", "2026-12-07T18:15:00.123+00:00"),
    ("2026-12-07T18:15:00.5-03:30", "2026-12-07T18:15:00.500-03:30"),
    ("0001-01-02T00:00:00+00:00", "0001-01-02T00:00:00.000+00:00"),
    ("9999-12-31T23:59:59.999Z", "9999-12-31T23:59:59.999+00:00")])
def test_a_time_comes_back_at_the_offset_it_was_given_with(memory, given,
                                                           returned):
    record(memory, "a", time=given)
    assert memory.read_message("message:1")["message"]["time"] == returned


@pytest.mark.parametrize("changed", [
    {"time": "2027-01-01T00:00:00Z"}, {"name": "Someone else"},
    {"attachments": [NOTE]}, {}])
def test_a_message_sent_again_is_the_one_first_recorded(host, agent,
                                                        changed):
    """Whatever its time and its sender's name are the second time."""
    first = said("k", "The same words", attachments=[NOTE])
    host.call("record_message", **first)
    again = host.call("record_message", **{**first, **changed})
    assert again.held == {"message_id": "message:1", "created": False,
                          "name_refused": False}
    message = agent.call("read_message", id="message:1").held["message"]
    assert (message["time"], message["name"]) == (first["time"],
                                                  first["name"])
    assert host.call("record_message", **said("k2", "The next")).held == {
        "message_id": "message:2", "created": True,
        "name_refused": False}


@pytest.mark.parametrize("changed", [
    {"text": "Other words"}, {"sender": "agent"}, {"attachments": []},
    {"attachments": [NOTE, NOTE]},
    {"attachments": [{**NOTE, "media_type": "text/plain"}]}])
def test_a_key_held_by_another_message_is_a_conflict(host, agent, changed):
    first = said("k", "The words", attachments=[NOTE])
    host.call("record_message", **first)
    assert _refused(host, **{**first, **changed}) == "key_conflict"
    assert agent.call("read_message", id="message:1").held["message"][
        "text"] == "The words"


def test_the_log_is_in_the_order_its_messages_arrived(memory):
    """And never in that of their times."""
    ids = [memory.record_message(**said(str(day), "a", time=(
        f"2026-12-{day:02}T12:00:00Z")))["message_id"] for day in (9, 7, 8)]
    assert ids == ["message:1", "message:2", "message:3"]


@pytest.mark.parametrize("changed", [
    {"key": ""}, {"key": "k" * 201}, {"key": 5},
    {"time": "2026-12-07"}, {"time": "2026-12-07T18:15:00"},
    {"time": "2026-12-07 18:15:00Z"}, {"time": "2026-02-30T18:15:00Z"},
    {"time": "2026-12-07T18:15:60Z"}, {"time": "2026-12-07T24:00:00Z"},
    {"time": "2026-12-07T18:15:00+24:00"},
    {"time": "2026-12-07T18:15:00+08:60"},
    {"time": "0001-01-01T00:00:00Z"}, {"time": "0000-01-01T00:00:00Z"},
    {"time": "9999-12-31T23:00:00-08:00"}, {"time": 5},
    {"sender": "system"}, {"name": ""}, {"name": "n" * 201},
    {"name": "Ines\n"}, {"name": "Ines\u2028Ro"},
    {"text": ""}, {"text": "a" * 1_000_001}, {"text": None},
    {"text": "\udc00"},
    {"text": "", "attachments": []}, {"attachments": [NOTE] * 11},
    {"attachments": [{"name": "a"}]}, {"attachments": [{**NOTE, "size": 1}]},
    {"attachments": [{**NOTE, "name": "n" * 256}]},
    {"attachments": [{**NOTE, "name": "a\nb"}]},
    {"attachments": [{**NOTE, "media_type": "t" * 101}]},
    {"attachments": NOTE}, {"job": "first_words"}])
def test_a_message_that_does_not_fit_is_an_invalid_argument(host, agent,
                                                            changed):
    assert _refused(host, **{**said("k", "The words"), **changed}) == \
        "invalid_argument"
    assert "no message" in agent.call("read_message", id="message:1").failure


@pytest.mark.parametrize("missing", ["key", "time", "sender", "name", "text"])
def test_every_field_but_the_attachments_is_needed(host, missing):
    given = said("k", "The words")
    del given[missing]
    assert _refused(host, **given) == "invalid_argument"


def test_the_largest_of_everything_is_taken(host):
    given = said("k" * 200, "\U0001f600" * 1_000_000, name="n" * 200,
                 attachments=[{"name": "n" * 255, "media_type": "t" * 100}
                              ] * 10)
    assert host.call("record_message", **given).held["created"]


def test_the_longest_message_fits_a_body_even_when_all_of_it_is_escaped(
        host):
    given = said("k", "\x01" * 1_000_000)
    assert host.call("record_message", **given).held["created"]


def test_a_text_may_be_empty_with_an_attachment(memory):
    record(memory, "", attachments=[NOTE])
    assert memory.read_message("message:1")["parts"] == 1


def test_one_key_sent_many_times_at_once_is_one_message(memory, database):
    ready, made = threading.Barrier(8), []

    def send():
        ready.wait()
        made.append(memory.record_message(**said("k", "At once")))

    threads = [threading.Thread(target=send) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(each["created"] for each in made) == [False] * 7 + [True]
    assert {each["message_id"] for each in made} == {"message:1"}


def test_what_a_refusal_undoes_is_nothing_of_the_messages_before(memory):
    record(memory, "Kept")
    memory.record_message(**said("k", "Kept too"))
    with pytest.raises(Failure):
        memory.record_message(**said("k", "Refused"))
    assert [row["text"] for row in memory.search_text("kept")["rows"]] == \
        ["Kept", "Kept too"]
