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
it has panels for nobody, and is a tool as any other. Whatever is raised as a
module is asked for its list is why, and costs no other module anything.

offered gives all of this for one read of the dashboard, with what begins that
read of them. All of the panels that are shown are then asked for side by
side, each for the day that it is by the clock as the read begins, and each
with the whole time of a read, before any of them is waited for. So the read is
held up by no more than that time, however many panels there are and however
many modules, and one that hangs, or whose read raises whatever it may, costs
no other anything. That a panel which several reads of the dashboard ask for at
once is read once for all of them is its server's to see to. What a panel holds
is given on, with how long it took as its server says that, and kept
nowhere."""

import threading
from collections.abc import Callable, Collection, Mapping
from dataclasses import asdict, replace
from datetime import date, datetime
from functools import partial
from typing import NoReturn

from theophilus import panel_definitions
from theophilus.module_list import Module
from theophilus.offered_file import OfferedFile
from theophilus.panel_blocks import Given, NotFilled
from theophilus.panel_definitions import (
    SERVER,
    Definition,
    DefinitionRefused,
)
from theophilus.ports.module_server import KEY_MISSING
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
    agent: returns the agent's name, or None while it has none.
    left_out, icon_refused: told of a panel, by its ID on the dashboard."""

    def __init__(self, servers: Mapping[Module, PanelServer],
                 file: OfferedFile, *, clock: Callable[[], datetime],
                 agent: Callable[[], str | None],
                 left_out: Callable[[str], None],
                 icon_refused: Callable[[str], None]) -> None:
        self._servers = dict(servers)
        self._file = file
        self._clock = clock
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

    def take_in(self) -> Mapping[str, Exception]:
        """Take in what each module lists now, and keep it where that is
        another. Return why nothing is known of a module's, by its ID, for
        each of which that is so."""
        listed, missed = {}, {}
        for module, server in self._servers.items():
            try:
                listed[module.id] = server.panels()
            except Exception as error:
                missed[module.id] = error
        with self._lock:
            offered = {**self._offered, **listed}
            if offered != self._offered:
                self._offered = offered
                self._made = self._definitions()
                self._keep()
            return {id: error for id, error in missed.items()
                    if id not in offered}

    def standing(self, module: Module) -> int:
        """How many panels a module has: those of the list last taken in that
        are kept, and none that is left out."""
        return sum(definition.tool == _tool(module)
                   for definition, *_ in self._made.values())

    def offered(self) -> tuple[tuple[Definition, ...], Callable[
            [Collection[str]], Mapping[str, Callable[..., Given]]]]:
        """Return what the modules offer now, for one read of the dashboard:
        the definition of each of their panels, and what begins that read,
        given the IDs of the panels that are shown, and returns the source
        that fills them in it, by its name."""
        missed = self.take_in()
        made = self._made
        read = _Read(self._clock().date(), made)
        definitions = []
        for module in self._servers:
            definitions += [definition for definition, *_ in made.values()
                            if definition.tool == _tool(module)]
            if module.id in missed and not _keyless(missed[module.id]):
                definitions.append(read.missed(module, missed[module.id]))
        if definitions:
            agent = self._agent()
            definitions = [panel_definitions.said_by(definition, agent)
                           for definition in definitions]
        return tuple(definitions), read.begun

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
                    if not panel.addressed:
                        raise DefinitionRefused(f"{id}: its address is too "
                                                f"long")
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
    day day."""

    def __init__(self, day: date, made: _Made) -> None:
        self._day = day
        self._made = made
        # Why a panel of which nothing is known holds nothing, by its ID.
        self._missed: dict[str, Exception] = {}
        # What gives what each panel that was asked for holds, by its ID.
        self._asked: dict[str, Callable[[], Held]] = {}

    def missed(self, module: Module, error: Exception) -> Definition:
        """Return the one panel of a module of which none is known, which is
        to say why."""
        definition = panel_definitions.unreached(_tool(module), module.title)
        self._missed[definition.id] = error
        return definition

    def begun(self, shown: Collection[str]
              ) -> Mapping[str, Callable[..., Given]]:
        """Ask for each of these panels whose ID is among shown, all of them
        before any is waited for, and return the source that gives what each
        holds, by its name."""
        self._asked = {id: self._ask(server, panel)
                       for id, (_, server, panel) in self._made.items()
                       if id in shown}
        return {SERVER: self._given}

    def _ask(self, server: PanelServer, panel: Offered
             ) -> Callable[[], Held]:
        """Begin to ask for one panel, and return what gives the answer. What
        that raises as it begins is raised as the answer is taken, where it is
        this panel's alone, as whatever is raised later is."""
        try:
            return server.read(panel, self._day)
        except Exception as error:
            return partial(_raise, error)

    def _given(self, definition: Definition, tool: Entry | None) -> Given:
        """The source of these panels: return what one holds, or raise
        NotFilled."""
        try:
            if definition.id in self._missed:
                raise self._missed[definition.id]
            held = self._asked[definition.id]()
            return Given(held.blocks, took=held.took)
        except PanelsUnavailable as error:
            raise (NotFilled(FAILED, took=error.took)
                   if error.reason == FAILED else
                   NotFilled(SERVICE_UNAVAILABLE, error.reason, error.why,
                             error.took)) from None


def _keyless(error: Exception) -> bool:
    """Whether what a module is missed by is that it gave Theophilus no key."""
    return isinstance(error, PanelsUnavailable) and \
        error.reason == KEY_MISSING


def _raise(error: Exception) -> NoReturn:
    raise error


def _tool(module: Module) -> str:
    """The ID of a module as a tool of the agent's."""
    return tool_id(MODULE, module.id)
