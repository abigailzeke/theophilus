"""Carried. record_message with the conversation's own ID of a message:
the text compared exactly, and the ID's length."""

import pytest
from shared_support import at

from mindpalace import WriteRefusedError


def test_the_text_is_compared_exactly(palace):
    palace.record_message("s-1", at(2026, 12, 4), "user", "Hello.\x00",
                          conversation_id="m-1")
    assert palace.record_message(
        "s-1", at(2026, 12, 4), "user", "Hello.\x00",
        conversation_id="m-1").created is False
    for other in ("Hello.", "Hello. ", "hello.\x00"):
        with pytest.raises(WriteRefusedError):
            palace.record_message("s-1", at(2026, 12, 4), "user", other,
                                  conversation_id="m-1")


@pytest.mark.parametrize("conversation_id", ["m", "m" * 200, " ", "é" * 200])
def test_a_conversation_id_is_1_to_200_characters(palace, conversation_id):
    assert palace.record_message(
        "s-1", at(2026, 12, 4), "user", "Hello.",
        conversation_id=conversation_id).created
