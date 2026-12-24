"""The settings port: what the core asks of the settings, and what it is
given. The module settings is its adapter, over the variables and the
settings file."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

# What a value is set by.
BY_DEFAULT = "default"
BY_FILE = "file"
BY_VARIABLE = "variable"


@dataclass(frozen=True)
class Setting:
    """One setting as it is at a moment: the value that holds, its default,
    and what the value is set by, one of the words above."""

    value: Any
    default: Any
    set_by: str


class SettingsUnreadable(Exception):
    """The settings file has a fault. line is that of the first, or None
    where it has none, as in a file that cannot be read."""

    def __init__(self, line: int | None) -> None:
        super().__init__()
        self.line = line


class DoesNotFit(Exception):
    """A value is none that its setting takes. The message says, as a
    sentence, what it takes."""


class Held(Protocol):
    """The settings as they are at one moment."""

    provider: str
    # The model of that provider, or None for the provider's own.
    model: str | None

    def setting(self, name: str) -> Setting | None:
        """The setting of a name, or None where the name is no setting's."""
        ...


class Settings(Protocol):
    """The service's settings. A change is in force at the next read."""

    def read(self) -> Held:
        """The settings that hold, whatever faults they have."""
        ...

    def read_whole(self) -> Held:
        """The same, for what is not done while the settings file has a
        fault. Raises SettingsUnreadable."""
        ...

    def change(self, changes: Mapping[str, Any]) -> Sequence[str]:
        """Set each of these settings that the file holds to a value, or for
        None to its default, all of them or none, and return the names of
        those that this changed. A model is that of the provider that is
        then the current one. Raises DoesNotFit, SettingsUnreadable, and the
        db port's StorageUnavailable where the file cannot be written."""
        ...
