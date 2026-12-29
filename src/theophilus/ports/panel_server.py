"""The Panel server port: the interface to the panels of one module, a service
installed with Theophilus, by which the dashboard has them.

A module says what each of its panels is, and gives what one holds of one day
at a time. What it says is given on as it came, and held to nothing here but
how many panels there are and how long the address of one is: what a panel may
be, and what it may hold, is the dashboard's to say. Nothing is ever changed in
a module through this port.

With what a panel holds, and with why that cannot be read, comes took: how
many seconds passed from the moment that the module was asked for it until its
answer had come, or until the time of a read was over where none did. It is
that panel's own, however many are asked for beside it, and only what asks the
module knows it: whoever has a use for it takes it from here, and nobody works
it out again. It is None where the module was not asked, as with no key to it,
and where nothing can tell, as of a read that was under way at the end."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol, runtime_checkable

from theophilus.ports.module_server import (
    KEY_MISSING,
    KEY_REFUSED,
    NO_ANSWER,
    NOT_UNDERSTOOD,
)

# Why panels cannot be read, beside the reasons for which a module cannot be
# reached, whose key here is Theophilus's own to it: the module cannot use
# what it keeps; or it met a fault of its own.
STORE_UNAVAILABLE = "store_unavailable"
FAILED = "failed"
REASONS = (NO_ANSWER, KEY_MISSING, KEY_REFUSED, NOT_UNDERSTOOD,
           STORE_UNAVAILABLE, FAILED)

# The most panels that a module has: any past them are not taken. And the most
# bytes of the address of one: 1 KiB.
MOST_PANELS = 20
MOST_URI = 1024


@dataclass(frozen=True)
class Offered:
    """A panel as its module offers it. uri is its address there, and name its
    ID among the module's own; title is what the user calls it, and icon the
    address of its icon, each None where the module says none; and says holds
    whatever else the module says of it as a panel, by the names that it has
    there: its day among them, the template of the addresses that it is read
    by."""
    uri: str
    name: str
    title: str | None = None
    icon: str | None = None
    says: Mapping[str, Any] = field(default_factory=dict)

    @property
    def addressed(self) -> bool:
        """Whether its address is of MOST_URI bytes at the most. One whose
        address is longer is left out by whoever takes what is offered."""
        return len(self.uri.encode("utf-8", "surrogatepass")) <= MOST_URI


@dataclass(frozen=True)
class Held:
    """What a panel holds of a day: its blocks, none for a day with nothing;
    and how long it took, by which no two are told apart."""
    blocks: Sequence[Any]
    took: float | None = field(default=None, compare=False)


class PanelsUnavailable(Exception):
    """A module's panels, or what one holds, cannot be read. module is its ID,
    reason one of REASONS, and why the module's own sentence for it, as it
    gave it, beside STORE_UNAVAILABLE alone, or None; and took is how long it
    took to find that of what one holds. The message is the reason, and holds
    nothing of what the module answered."""

    def __init__(self, module: str, reason: str, why: str | None = None,
                 took: float | None = None) -> None:
        super().__init__(reason)
        self.module = module
        self.reason = reason
        self.why = why
        self.took = took


@runtime_checkable
class PanelServer(Protocol):
    """The Panel server port, of one module."""

    def panels(self) -> tuple[Offered, ...]:
        """Return the panels that the module offers, in its order and
        MOST_PANELS of them at the most, as it last listed them, though it
        cannot be reached now. The module is not asked for it. Raises
        PanelsUnavailable while it never listed any."""
        ...

    def read(self, panel: Offered, day: date) -> Callable[[], Held]:
        """Begin to ask the module, with Theophilus's key to it as it is now,
        for what a panel holds of a day, and return at once what gives the
        answer. That waits for it no longer than a read may take from this
        call on, and raises PanelsUnavailable where there is none. So several
        panels are asked for side by side, each with the whole of its time.
        While a panel is being read for a day the module is not asked for the
        same again: whoever calls this meanwhile is given the answer of that
        read, and waits for no more than is left of it. Once it is told that
        the panel may hold something other, a read that began before that is
        given to nobody who calls this after."""
        ...
