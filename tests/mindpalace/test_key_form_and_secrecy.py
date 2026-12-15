"""Carried. The key: its form, how it is checked, and that it goes
nowhere."""

import logging
import re
from datetime import datetime

import pytest

from mindpalace import (
    InvalidKeyError,
    MindPalace,
    MindPalaceError,
    generate_key,
)


def test_a_key_is_64_lowercase_hexadecimal_digits():
    assert re.fullmatch(r"[0-9a-f]{64}", generate_key())


def test_every_key_is_new():
    assert len({generate_key() for _ in range(200)}) == 200


@pytest.mark.parametrize("bad", [
    None, 42, b"\x00" * 32, bytes.fromhex("ab" * 32), "ab" * 31, "ab" * 33,
    "g" * 64, " " + "ab" * 32, "ab" * 32 + "\n", "",
    "x'" + "ab" * 31 + "'"])
def test_a_key_of_another_form_is_refused_before_anything_is_made(
        directory, bad):
    with pytest.raises(InvalidKeyError) as refused:
        MindPalace(directory, bad)
    assert isinstance(refused.value, MindPalaceError)
    assert isinstance(refused.value, ValueError)
    assert not directory.exists()
    if isinstance(bad, str) and bad.strip():
        assert bad.strip() not in str(refused.value)


def test_the_key_is_not_in_the_palaces_repr(palace, key):
    assert key not in repr(palace)
    palace.close()
    assert key not in repr(palace)


def test_the_key_is_not_logged(directory, key, caplog):
    caplog.set_level(logging.DEBUG)
    with MindPalace(directory, key) as palace:
        palace.record_message("s-1", _now(), "agent", "Nothing to log.")
    assert key not in caplog.text
    assert key.upper() not in caplog.text


def _now():
    return datetime.now().astimezone()
