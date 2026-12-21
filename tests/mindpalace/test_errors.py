"""The errors the caller sees, with the standard bases it catches them by,
and the values that cross the interface."""

import dataclasses
from datetime import datetime, timezone

import pytest

from mindpalace import errors
from mindpalace.interface import Message, Part, Recorded, Row, Task

BASES = {
    errors.InvalidKeyError: ValueError,
    errors.ReentryError: RuntimeError,
    errors.NotFoundError: KeyError,
}

ERRORS = (errors.InvalidKeyError, errors.WrongKeyError,
          errors.SchemaVersionError, errors.ClosedError, errors.ReentryError,
          errors.WriteRefusedError, errors.StorageError, errors.NotFoundError)


@pytest.mark.parametrize("error", ERRORS, ids=lambda error: error.__name__)
def test_every_error_is_a_mind_palace_error(error):
    assert issubclass(error, errors.MindPalaceError)
    assert issubclass(error, BASES.get(error, Exception))


def test_only_three_errors_carry_a_standard_base_of_their_own():
    standard = (ValueError, RuntimeError, KeyError, LookupError)
    assert {error for error in ERRORS if issubclass(error, standard)} == \
        set(BASES)


def test_an_unknown_id_is_shown_without_quotes():
    error = errors.NotFoundError("no task has the id 12")
    assert str(error) == "no task has the id 12"
    assert str(errors.NotFoundError()) == ""
    with pytest.raises(KeyError):
        raise error


VALUES = {
    Recorded: (12, True, "s-1", datetime(2026, 12, 4, tzinfo=timezone.utc),
               "Hello.", ()),
    Message: (12, "m-1", "s-1", datetime(2026, 12, 4, tzinfo=timezone.utc),
              "user", "Hello.", None),
    Task: (3, "extract", "Read these messages.", {"type": "object"}, 1),
    Part: ("the agent's profile", "stable", "Orrin is an agent."),
    Row: ("event:12", "event", None, "Ana Lima moved to York."),
}


@pytest.mark.parametrize("kind", VALUES, ids=lambda kind: kind.__name__)
def test_a_value_of_the_interface_is_frozen(kind):
    value = kind(*VALUES[kind])
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(value, dataclasses.fields(kind)[0].name, 99)
    assert value == kind(*VALUES[kind])
