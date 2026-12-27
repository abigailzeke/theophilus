"""The modules' panels as the dashboard has them: their definitions, and what
fills them. A module is a service installed with Theophilus, and each is
reached here through the Panel server port alone.

What a module lists is made into definitions by the rules that hold for every
panel (theophilus.panel_definitions.offered), each by the module's ID and its
own name, as almanac.tides. One that is refused is left out by itself, as is
the second of two of one ID, and left_out is told of it; and icon_refused is
told of one whose icon is refused, which stands without it. Both are told as a
list is taken in that is other than the one before, and at no other time.

What stands of the list last taken in is kept (theophilus.offered_file), so
that a module that cannot be reached at a start has its panels in their
places, each of which then says why it is empty. What is refused of it takes
no room there, however large it is. A module of which no list is known has one
panel, which says why, where it gave Theophilus a key to it at all: with none,
it has panels for nobody, and is a tool as any other.

offered gives all of this for one read of the dashboard, with the source that
fills these panels in that read, each for the day that it is by the clock as
the read begins. A module has the same few seconds in it for all of its panels
together: what one takes, those after it do not have, and once a module has
taken all of it, or gave no answer, no other panel of it is asked for. So
however slow one is, and however many panels it offers, it holds the read up
by no more than that, and no other module has any less. What a panel holds is
given on and kept nowhere."""

import threading
from collections.abc import Callable, Mapping
from dataclasses import asdict, replace
from datetime import date, datetime

from theophilus import panel_definitions
from theophilus.module_list import Module
from theophilus.offered_file import OfferedFile
from theophilus.panel_blocks import Given, NotFilled
from theophilus.panel_definitions import (
    SERVER,
    Definition,
    DefinitionRefused,
)
from theophilus.ports.module_server import KEY_MISSING, NO_ANSWER
from theophilus.ports.panel_server import (
    FAILED,
    Held,
    Offered,
    PanelServer,
    PanelsUnavailable,
)
from theophilus.tool_registry import MODULE, Entry, kind_and_name, tool_id

# Why a panel could not be filled: its module cannot be reached, or cannot
# say what it holds, with the port's word for why beside it.
SERVICE_UNAVAILABLE = "service_unavailable"

# Each panel's definition, by its ID, with the server that it is read from and
# what it is there.
_Made = dict[str, tuple[Definition, PanelServer, Offered]]


class ModulePanels:
    """The panels of the modules, each with its server, in the modules' order.

    file: keeps what each module last listed.
    clock: the time, whose date is today.
    seconds: a monotonic clock, for how long a module takes; and within, how
        many seconds one has in a read of the dashboard, for all its panels.
    agent: returns the agent's name, or None while it has none.
    left_out, icon_refused: told of a panel, by its ID on the dashboard."""

    def __init__(self, servers: Mapping[Module, PanelServer],
                 file: OfferedFile, *, clock: Callable[[], datetime],
                 seconds: Callable[[], float], within: float,
                 agent: Callable[[], str | None],
                 left_out: Callable[[str], None],
                 icon_refused: Callable[[str], None]) -> None:
        self._servers = dict(servers)
        self._file = file
        self._clock = clock
        self._seconds = seconds
        self._within = within
        self._agent = agent
        self._left_out = left_out
        self._icon_refused = icon_refused
        # Held while a list is taken in, so that of two reads at once one
        # makes the definitions and writes the file.
        self._lock = threading.Lock()
        kept = file.read()
        self._offered = {
            module.id: tuple(Offered(**panel) for panel in kept[module.id])
            for module in self._servers if module.id in kept}
        self._made = self._definitions()
        if self._offered.keys() != kept.keys():
            self._keep()

    def take_in(self) -> Mapping[str, PanelsUnavailable]:
        """Take in what each module lists now, and keep it where that is
        another. Return why nothing is known of a module's, by its ID, for
        each of which that is so."""
        listed, missed = {}, {}
        for module, server in self._servers.items():
            try:
                listed[module.id] = server.panels()
            except PanelsUnavailable as error:
                missed[module.id] = error
        with self._lock:
            offered = {**self._offered, **listed}
            if offered != self._offered:
                self._offered = offered
                self._made = self._definitions()
                self._keep()
            return {id: error for id, error in missed.items()
                    if id not in offered}

    def offered(self) -> tuple[tuple[Definition, ...],
                               Mapping[str, Callable[..., Given]]]:
        """Return what the modules offer now, for one read of the dashboard:
        the definition of each of their panels, and the source that fills them
        in that read, by its name."""
        missed = self.take_in()
        made = self._made
        read = _Read(self._clock().date(), made, self._seconds, self._within)
        definitions = []
        for module in self._servers:
            definitions += [definition for definition, *_ in made.values()
                            if definition.tool == _tool(module)]
            if module.id in missed and \
                    missed[module.id].reason != KEY_MISSING:
                definitions.append(read.missed(module, missed[module.id]))
        if definitions:
            agent = self._agent()
            definitions = [panel_definitions.said_by(definition, agent)
                           for definition in definitions]
        return tuple(definitions), {SERVER: read.given}

    def _definitions(self) -> _Made:
        """Make the definitions of what each module offered, and tell of what
        is refused."""
        made: _Made = {}
        for module, server in self._servers.items():
            for panel in self._offered.get(module.id, ()):
                id = f"{module.id}.{panel.name}"
                try:
                    if id in made:
                        raise DefinitionRefused(f"{id}: another has this ID")
                    definition = panel_definitions.offered(
                        panel.says, id=id, title=panel.title,
                        icon=panel.icon, tool=_tool(module),
                        service=module.title, read_tool=kind_and_name)
                except DefinitionRefused:
                    self._left_out(id)
                    continue
                if definition.icon is None and panel.icon is not None:
                    self._icon_refused(id)
                made[id] = definition, server, panel
        return made

    def _keep(self) -> None:
        """Keep what stands of what each module offered."""
        self._file.keep({module.id: [
            asdict(panel if definition.icon is not None else
                   replace(panel, icon=None))
            for definition, _, panel in self._made.values()
            if definition.tool == _tool(module)]
            for module in self._servers if module.id in self._offered})


class _Read:
    """What fills the modules' panels in one read of the dashboard, for the
    day day. Each module has within seconds in it, by the clock seconds."""

    def __init__(self, day: date, made: _Made, seconds: Callable[[], float],
                 within: float) -> None:
        self._day = day
        self._made = made
        self._seconds = seconds
        self._within = within
        # Why a panel of which nothing is known holds nothing, by its ID.
        self._missed: dict[str, PanelsUnavailable] = {}
        # What is left of its seconds to each module that was asked.
        self._left: dict[PanelServer, float] = {}

    def missed(self, module: Module, error: PanelsUnavailable) -> Definition:
        """Return the one panel of a module of which none is known, which is
        to say why."""
        definition = panel_definitions.unreached(_tool(module), module.title)
        self._missed[definition.id] = error
        return definition

    def given(self, definition: Definition, tool: Entry | None) -> Given:
        """The source of these panels: return what one holds, or raise
        NotFilled."""
        try:
            return Given(self._held(definition.id).blocks)
        except PanelsUnavailable as error:
            raise NotFilled(FAILED) if error.reason == FAILED else NotFilled(
                SERVICE_UNAVAILABLE, error.reason, error.why) from None

    def _held(self, id: str) -> Held:
        """Return what a panel holds, in what is left to its module, or raise
        PanelsUnavailable, or NotFilled where nothing is."""
        if id in self._missed:
            raise self._missed[id]
        _, server, panel = self._made[id]
        left = self._left.get(server, self._within)
        if left <= 0:
            raise NotFilled(SERVICE_UNAVAILABLE, NO_ANSWER)
        began = self._seconds()
        try:
            return server.read(panel, self._day, left)
        except PanelsUnavailable as error:
            if error.reason == NO_ANSWER:
                left = 0
            raise
        finally:
            self._left[server] = left - (self._seconds() - began)


def _tool(module: Module) -> str:
    """The ID of a module as a tool of the agent's."""
    return tool_id(MODULE, module.id)
