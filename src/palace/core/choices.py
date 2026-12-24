"""What the user chooses of the memory in the App: the provider of its model,
the model, and the hour a day starts.

The host reads and changes them by read_settings and change_settings, which
rest on the settings and on the providers, and for the hour on the memory too,
which keeps it from its first episode on, whatever the settings say later.
Both answer whether the memory opens or not: while it does not, the hour alone
cannot be changed. Whatever calls a model asks chosen, as it begins, for the
provider and the model to call. None of the three calls one."""

from collections.abc import Mapping, Sequence
from contextlib import nullcontext
from dataclasses import dataclass
from typing import Any

from palace.core.episodes import KeptHour
from palace.core.failures import (
    SETTING_FIXED,
    SETTINGS_UNREADABLE,
    STORAGE_UNAVAILABLE,
    UNKNOWN_NAME,
    Failure,
    invalid,
)
from palace.core.memory import Memory
from palace.ports.db import DayStart, Gone, StorageUnavailable
from palace.ports.log import Log
from palace.ports.provider import Provider
from palace.ports.settings import (
    BY_DEFAULT,
    BY_FILE,
    BY_VARIABLE,
    DoesNotFit,
    Held,
    Setting,
    Settings,
    SettingsUnreadable,
)

_HOUR = "day_start_hour"

# The settings that the App shows and changes, in the order they are given.
CHOICES = ("provider", "model", _HOUR)

# What a value can be set by.
SET_BY = (BY_DEFAULT, BY_FILE, BY_VARIABLE)

_UNCHANGED = "Nothing was changed."


@dataclass(frozen=True)
class Chosen:
    """What a call of a model is made with: the provider, with the name that
    the settings have it by, and the name of its model, or None for the
    provider's own."""

    name: str
    provider: Provider
    model: str | None


class Choices:
    """The user's choices, held in settings. providers are those of this
    release, by their names. log is told of a change by the names of what it
    changed. memory is asked each time for the hour a day starts that it
    keeps, and whether that of the settings may still change."""

    def __init__(self, settings: Settings, providers: Mapping[str, Provider],
                 log: Log, memory: Memory) -> None:
        self._settings = settings
        self._providers = providers
        self._log = log
        self._memory = memory

    def chosen(self) -> Chosen:
        """The provider and the model that are chosen now. Raises Failure
        while the settings file has a fault, since no model is called
        then."""
        try:
            held = self._settings.read_whole()
        except SettingsUnreadable as error:
            raise _unreadable(error, "No model is called until it is "
                                     "mended.") from error
        return self._made(held)

    def running(self) -> Chosen:
        """The same, whatever faults the file has: what it gave last holds
        then, by which it can be told what a call would be made with, and by
        which none is made."""
        return self._made(self._settings.read())

    def _made(self, held: Held) -> Chosen:
        return Chosen(held.provider, self._providers[held.provider],
                      held.model)

    def day_start(self) -> DayStart:
        """The hour a day starts by the settings, and what gives it."""
        hour = self._settings.read().setting(_HOUR)
        return DayStart(hour.value, hour.set_by)

    def read_settings(self, *, gone: Gone = lambda: False) -> dict[str, Any]:
        """The choices as they are, and the providers there are to choose
        from."""
        return self._shown(self._memory.read_kept_hour(gone=gone))

    def _shown(self, kept: KeptHour) -> dict[str, Any]:
        held = self._settings.read()
        rows = []
        for name in CHOICES:
            setting = held.setting(name)
            changeable = self._fixed(name, setting, kept) is None
            if name == _HOUR and kept.start is not None:
                setting = Setting(kept.start.hour, setting.default,
                                  kept.start.set_by)
            rows.append({"name": name, "value": setting.value,
                         "default": setting.default,
                         "set_by": setting.set_by, "changeable": changeable})
        return {"settings": rows, "providers": [
            {"name": name, "label": provider.label, "ready": provider.ready(),
             "models": [{"name": model.name, "label": model.label}
                        for model in provider.models()]}
            for name, provider in self._providers.items()]}

    def change_settings(self, changes: Mapping[str, Any]) -> dict[str, Any]:
        """Set each of the choices named to its value, or for None to its
        default, all of them or none, and return them as read_settings
        does. What the memory says of the hour stays so until the hour is
        changed, where it is among them."""
        with self._memory.hold_kept_hour() if _HOUR in changes else \
                nullcontext(self._memory.read_kept_hour()) as kept:
            changed = self._changed(changes, kept)
        if changed:
            self._log.add("settings_changed", settings=list(changed))
        return self._shown(kept)

    def _changed(self, changes: Mapping[str, Any],
                 kept: KeptHour) -> Sequence[str]:
        """Make the changes, and return the names of what they changed."""
        held = self._settings.read()
        for name, value in changes.items():
            setting = held.setting(name)
            if setting is None:
                raise Failure(UNKNOWN_NAME,
                              f"There is a name among the changes that is no "
                              f"setting. Those that can be changed here are "
                              f"{', '.join(CHOICES)}. {_UNCHANGED}")
            fixed = self._fixed(name, setting, kept)
            if fixed:
                raise Failure(SETTING_FIXED, f"{fixed} {_UNCHANGED}")
            if name == "provider":
                self._see_ready(setting.default if value is None else value)
        try:
            return self._settings.change(changes)
        except DoesNotFit as error:
            raise invalid(f"{error} {_UNCHANGED}") from error
        except SettingsUnreadable as error:
            raise _unreadable(error, _UNCHANGED) from error
        except StorageUnavailable as error:
            raise Failure(STORAGE_UNAVAILABLE,
                          f"The settings cannot be changed: {error}.",
                          error.reason) from error

    def _fixed(self, name: str, setting: Setting,
               kept: KeptHour) -> str | None:
        """Why a setting cannot be changed here, or None where it can."""
        if name not in CHOICES:
            return (f"{name} is set on the machine that the service runs on, "
                    f"and not here.")
        if name == _HOUR and not kept.may_change:
            return (f"{name} can change until the memory holds its first "
                    f"episode, and not while a consolidation runs.")
        if setting.set_by == BY_VARIABLE:
            return (f"{name} is set by a variable that the service is "
                    f"started with, and not here.")
        return None

    def _see_ready(self, name: Any) -> None:
        """Refuse a provider that lacks what a call needs. What is no
        provider's name is refused as a value that does not fit."""
        if isinstance(name, str) and name in self._providers and \
                not self._providers[name].ready():
            raise invalid(f"provider is one that is ready, and this one "
                          f"lacks an address, which is set on the machine "
                          f"that the service runs on. {_UNCHANGED}")


def _unreadable(error: SettingsUnreadable, then: str) -> Failure:
    where = "It cannot be read." if error.line is None else \
        f"Line {error.line} is the first that is wrong."
    return Failure(SETTINGS_UNREADABLE,
                   f"The settings file has to be mended, or removed for the "
                   f"defaults. {where} {then}")
