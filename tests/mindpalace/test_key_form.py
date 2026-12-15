"""The database key: made at full strength, and its form checked before
anything is made with it."""

import pytest

from mindpalace.errors import InvalidKeyError, MindPalaceError
from mindpalace.keys import check_key, generate_key

HEX = frozenset("0123456789abcdef")


def test_a_key_is_64_lowercase_hexadecimal_digits():
    key = generate_key()
    assert len(key) == 64
    assert set(key) <= HEX


def test_every_key_made_is_new():
    assert len({generate_key() for _ in range(20)}) == 20


def test_a_key_in_either_case_is_used_in_lowercase():
    key = "AB" * 32
    assert check_key(key) == "ab" * 32
    made = generate_key()
    assert check_key(made.upper()) == made
    assert check_key(made) == made


@pytest.mark.parametrize("key", [
    "a" * 63, "a" * 65, "", "g" * 64, " " + "a" * 63, "a" * 64 + "\n",
    "٣" * 64, b"a" * 64, None, 12, ["a" * 64]])
def test_a_key_of_another_form_is_refused(key):
    with pytest.raises(InvalidKeyError) as refused:
        check_key(key)
    assert isinstance(refused.value, ValueError)
    assert isinstance(refused.value, MindPalaceError)


def test_the_refusal_never_repeats_the_key():
    key = "f" * 63 + "z"
    with pytest.raises(InvalidKeyError) as refused:
        check_key(key)
    assert key not in str(refused.value)
    assert "f" * 10 not in repr(refused.value)
