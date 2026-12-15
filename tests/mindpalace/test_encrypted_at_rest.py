"""Carried. The evidence that palace.db is encrypted: no recorded byte is
in the files in clear, a wrong key is refused while the palace is open,
and the key is written nowhere."""

import pytest
from shared_support import at, files

from mindpalace import MindPalace, WrongKeyError, generate_key

WORDS = "Quillback fourteen lanterns over Tanjong Rhu, said Ottoline Vasquez."
SESSION = "session-marmalade-0042"


def test_no_byte_of_a_recorded_message_is_in_the_files_in_clear(
        directory, key):
    with MindPalace(directory, key) as palace:
        palace.record_message(SESSION, at(2026, 12, 4), "user", WORDS)
        while_open = files(directory)
    after_close = files(directory)

    assert "palace.db-wal" in while_open
    assert set(after_close) == {"palace.db"}
    for snapshot in (while_open, after_close):
        for name, content in snapshot.items():
            for secret in (WORDS, "Quillback", "Ottoline", SESSION,
                           "2026-12-04T12:00:00.000+08:00"):
                assert secret.encode() not in content, (name, secret)
                assert secret.encode("utf-16-le") not in content, name


def test_a_wrong_key_is_refused_while_the_palace_is_open(directory, key):
    with MindPalace(directory, key) as palace:
        palace.record_message(SESSION, at(2026, 12, 4), "user", WORDS)
        with pytest.raises(WrongKeyError):
            MindPalace(directory, generate_key())
        assert palace.record_message(
            SESSION, at(2026, 12, 4), "agent", "Still here.").id == 2


def test_the_key_is_written_nowhere(directory, key):
    with MindPalace(directory, key) as palace:
        palace.record_message(SESSION, at(2026, 12, 4), "user", WORDS)
        while_open = files(directory)
    for snapshot in (while_open, files(directory)):
        for name, content in snapshot.items():
            assert key.encode() not in content, name
            assert key.upper().encode() not in content, name
            assert bytes.fromhex(key) not in content, name
