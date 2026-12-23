"""The failures a function of the memory ends in.

Each has a kind, which a host acts on, and a message. A function of the
agent's words its message for the model: what is wrong, and what to do
next. No message holds a value it was given."""

INVALID_ARGUMENT = "invalid_argument"
KEY_CONFLICT = "key_conflict"
UNKNOWN_MESSAGE = "unknown_message"
STORAGE_UNAVAILABLE = "storage_unavailable"


class Failure(Exception):
    """A function did nothing, for a reason of one of the kinds above."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message


def invalid(message: str) -> Failure:
    return Failure(INVALID_ARGUMENT, message)
