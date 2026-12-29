"""The failures a function of the memory ends in.

Each has a kind, which a host acts on, and a message. A function of the
agent's words its message for the model: what is wrong, and what to do
next. No message holds a value it was given, nor anything that is stored,
but for a LIMIT_REACHED, which gives the agent the moments to choose from, an
UNKNOWN_NAME, which gives it the names that are nearest, and an
INVALID_ARGUMENT for a name that several people have, which gives it the line
of each. A character that
cannot be seen is named by its code point."""

INVALID_ARGUMENT = "invalid_argument"
KEY_CONFLICT = "key_conflict"
NOTHING_TO_CONSOLIDATE = "nothing_to_consolidate"
UNKNOWN_MESSAGE = "unknown_message"
UNKNOWN_TASK = "unknown_task"
UNKNOWN_RECORD = "unknown_record"
VERSION_CONFLICT = "version_conflict"
LIMIT_REACHED = "limit_reached"
UNKNOWN_NAME = "unknown_name"
SETTING_FIXED = "setting_fixed"
SETTINGS_UNREADABLE = "settings_unreadable"
BUSY = "busy"
OUT_OF_TIME = "out_of_time"
STORAGE_UNAVAILABLE = "storage_unavailable"


class Failure(Exception):
    """A function did nothing, for a reason of one of the kinds above.
    reason, in one word, says more of a STORAGE_UNAVAILABLE."""

    def __init__(self, kind: str, message: str,
                 reason: str | None = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.reason = reason


def invalid(message: str) -> Failure:
    return Failure(INVALID_ARGUMENT, message)
