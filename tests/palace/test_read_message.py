"""read_message: any message whole, and a long one in parts that never pass
a result's limit."""

import json

import pytest

from palace.core import limits
from palace.core.failures import Failure
from support import record, said


def _size(result):
    """The characters of a result as the client gives it to the model."""
    return len(json.dumps(result, ensure_ascii=False,
                          separators=(",", ":")))


def _whole(memory, id="message:1"):
    """The message's text, from all its parts, each held to the limit."""
    first = memory.read_message(id)
    results = [memory.read_message(id, part)
               for part in range(1, first["parts"] + 1)]
    for place, result in enumerate(results, 1):
        assert (result["part"], result["parts"]) == (place, first["parts"])
        assert result["message"]["cut"] is (first["parts"] > 1)
        assert _size(result) <= 32_000
        assert len(result["message"]["text"]) <= 24_000
    with pytest.raises(Failure, match="past the last"):
        memory.read_message(id, first["parts"] + 1)
    return "".join(result["message"]["text"] for result in results)


def test_a_text_of_one_part_is_not_cut(memory):
    text = "ab c" * 6_000
    record(memory, text)
    assert memory.read_message("message:1")["message"]["cut"] is False
    assert _whole(memory) == text


def test_a_text_one_character_longer_has_two_parts(memory):
    text = "ab c" * 6_000 + "d"
    record(memory, text)
    assert memory.read_message("message:1")["parts"] == 2
    assert _whole(memory) == text


def test_the_longest_message_is_read_whole(memory):
    text = "".join(f"Line {place}, of the longest letter.\n"
                   for place in range(40_000))[:limits.TEXT]
    assert len(text) == 1_000_000
    record(memory, text)
    assert memory.read_message("message:1")["parts"] == 42
    assert _whole(memory) == text


@pytest.mark.parametrize("character", ['"', "\n", "\\", "\x01", "\U0001f600"])
def test_a_message_of_what_is_escaped_is_cut_sooner_and_read_whole(
        memory, character):
    """Of quotes and line breaks alone, each of which is written as two
    characters, and of controls, each written as six."""
    text = character * 100_000
    record(memory, text)
    assert _whole(memory) == text


def test_the_room_that_the_rest_of_the_row_takes_is_counted(memory):
    """With the most that a name and attachments may take."""
    text = "\x01" * 50_000
    memory.record_message(**said(
        "k", text, name="\x01" * 200, attachments=[
            {"name": "\x01" * 255, "media_type": "\x01" * 100}] * 10))
    assert _whole(memory) == text


@pytest.mark.parametrize("id", ["message:2", f"message:{2 ** 63}",
                                "message:" + "9" * 5_000])
def test_an_id_that_no_message_has_is_unknown(memory, id):
    record(memory, "a")
    with pytest.raises(Failure) as failure:
        memory.read_message(id)
    assert failure.value.kind == "unknown_message"
    assert "search_text" in failure.value.message
