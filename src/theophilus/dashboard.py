"""The dashboard: its panels, each as the App reads one, joined from the
panel definitions, what the modules offer, the tool registry, what the user
has chosen, and what fills each panel's source.

The panels are, in their default order: each one defined; then those that the
modules offer, each service installed with Theophilus by itself; then one for
every other registered tool, by the generic definition, in the registry's
order; then one for each tool the user has chosen to show that no source of
the registry names now, though it may name it again, as one of the
account's connectors after a restart. Those the user has put in an order
come first, in that order, and every other follows in the default one, so
that a tool added later stands last until it is moved. A panel is shown as
the user chose, or as its definition has it, and has the size the user
chose, or its definition's where the user chose none, or a word that is no
size here, as a later version may have kept.

Only a panel that is shown is filled, each time the dashboard is read, and
nothing of it is kept. What fills it gives its blocks; where its definition
asks for that, how many things in it wait for the user; and, of any panel
whose source knows it, the time that what it gives is of. One that cannot be
filled holds no block and says why in a word, and the others are filled all
the same.

This module joins, and knows none of what it joins from the inside: how a
tool is found, where a panel's data comes from, how a choice is kept, or what
a module is reached by. fill is handed to the class with its sources bound, so
that a source added later changes nothing here. What the modules offer is
asked for at each read, with what begins that one read of them: it is told
which panels are shown before any is filled, so that all of these can be asked
for side by side, and gives the sources that are for that read alone."""

from collections.abc import (
    Callable,
    Collection,
    Iterable,
    Mapping,
    Sequence,
)
from dataclasses import replace
from typing import Any, Protocol

from theophilus.panel_blocks import (
    QUESTIONS,
    Fitted,
    Given,
    NotFilled,
    fitted,
    is_moment,
    is_number,
)
from theophilus.panel_definitions import (
    OWN,
    SERVER,
    SIZES,
    Definition,
    Definitions,
)
from theophilus.tool_registry import NOT_SEEN, Entry, kind_and_name

# Why a panel could not be filled, for a failure that gives no word.
FAILED = "failed"

# What a panel that is hidden, or could not be filled, holds.
NOTHING = Fitted((), 0)

# What fills the panels of one source: given a panel's definition, and its
# tool's entry or None, returns what it holds, or raises.
Source = Callable[[Definition, Entry | None], Given]

# What the modules offer, for one read of the dashboard: the definitions of
# their panels, in order; and what begins that read, given the IDs of the
# panels that are shown, and returns the sources of it, by their names.
Offer = tuple[Sequence[Definition],
              Callable[[Collection[str]], Mapping[str, Source]]]


def no_modules() -> Offer:
    """What is offered where there is no module."""
    return (), lambda shown: {}


class ChoiceRefused(Exception):
    """A choice that its keeper does not write, since that would lose
    others it cannot read. reason is a word for why, and the message names
    nothing of what is kept."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class Choices(Protocol):
    """Where the user's choices are kept."""

    def read(self) -> Any:
        """Return what the user has chosen: an object whose shown holds
        whether each panel is shown, by its ID, for those chosen, whose
        order holds the IDs of panels in the order chosen, each once, and
        whose size holds a word for how large each is, by its ID, for those
        chosen, which may be none of SIZES."""
        ...

    def show(self, panel: str, shown: bool) -> None:
        """Keep whether the panel whose ID is panel is shown. Raises
        ChoiceRefused, or OSError, with every choice kept as it was."""
        ...

    def arrange(self, order: Sequence[str]) -> None:
        """Keep order, the IDs of panels, each once, in place of the order
        before. Raises what show does."""
        ...

    def resize(self, panel: str, size: str) -> None:
        """Keep size as that of the panel whose ID is panel. Raises what
        show does."""
        ...


def fill(sources: Mapping[str, Source], definition: Definition,
         tool: Entry | None, of_this_read: Mapping[str, Source]) -> Fitted:
    """Fill the panel of definition from its source, one of sources or of
    those of_this_read by its name, and return what fits the definition: the
    blocks, how many things wait for the user, and the time all this is of;
    and, of one of_this_read, which was asked before this, how long it took.

    That number is dropped, and counted, as a field that does not fit is,
    where the definition does not ask for it or it is no whole number.
    Nothing waiting is no number, with nothing dropped. The time is dropped,
    and counted, where it is no time with its offset, a date alone among
    those. No definition asks for it, since any reading may have one.

    That only the server's own panels ask the user is held as a definition
    is read, and here once more, whatever definition is given: the questions
    of any other source are dropped, and counted."""
    given = {**sources, **of_this_read}[definition.source](definition, tool)
    allowed = {kind: fields for kind, fields in definition.blocks.items()
               if kind != QUESTIONS or definition.source == OWN}
    found = fitted(given.blocks, allowed)
    count, miscounted = _waiting(given.count, definition.count)
    as_of, misdated = _moment(given.as_of)
    return replace(found, dropped=found.dropped + miscounted + misdated,
                   count=count, as_of=as_of, took=given.took)


def _waiting(given: object, asked: bool) -> tuple[int | None, int]:
    """Return how many things wait for the user, as a source gave it, or
    None, and how many numbers were dropped, one or none."""
    if given is None or (type(given) is int and given == 0):
        return None, 0
    return (given, 0) if asked and is_number(given) else (None, 1)


def _moment(given: object) -> tuple[str | None, int]:
    """Return the time that what a source gave is of, as it gave it, or
    None, and how many times were dropped, one or none."""
    return (given, 0) if given is None or is_moment(given) else (None, 1)


class Dashboard:
    """The dashboard's panels.

    definitions: the panels defined, and the generic definition.
    registry: returns every registered tool's entry.
    unseen: given the ID of a tool the registry does not hold now, returns
        the entry of one it may hold again, with its state, or None.
    choices: keeps which panels the user has chosen to show or to hide, in
        what order, and in what size.
    modules: returns what the modules offer now, for one read; no_modules,
        where there is none.
    fill: fills a panel, given its definition, its tool's entry or None, and
        the sources that are for one read: fill, above, with the others
        bound."""

    def __init__(self, definitions: Definitions, *,
                 registry: Callable[[], Iterable[Entry]],
                 unseen: Callable[[str], Entry | None],
                 choices: Choices, modules: Callable[[], Offer],
                 fill: Callable[[Definition, Entry | None,
                                 Mapping[str, Source]], Fitted]) -> None:
        self._definitions = definitions
        self._registry = registry
        self._unseen = unseen
        self._choices = choices
        self._modules = modules
        self._fill = fill

    def read(self) -> dict[str, Any]:
        """Return {"panels": [...]}, every panel in order, shown or hidden,
        each {"id", "title", "mark", "lead", "size", "rows", "tool", "kind",
        "state", "shown", "failure", "count", "as_of", "blocks"}, and what one
        that a module offers has beside those.

        mark, lead and rows are the definition's, passed on and not read here.
        size is one of SIZES: the user's, or the definition's where the user
        has chosen none that is one. tool is the ID of the tool it shows, or
        None; kind where that tool comes from, one of the registry's KINDS, by
        its ID for a tool that neither the registry nor unseen knows; and state
        that tool's, one of the registry's, NOT_SEEN for such a tool: each None
        for a panel that shows no tool. The state is None for one that a
        module offers too, whose failure says how that stands. failure is
        None, or a word for why it could not be filled, and then "reason",
        where there is one, is a word for why that is, and "why", where that
        was given one, a sentence for it, one line; count, how many
        things in it wait for the user, from 1, or None where nothing does,
        where its definition does not ask, or where its source was asked and
        gave no number that can be read; as_of, the time that what it holds
        is of, as its source gave it, or None where it gave none that can be
        read, as for what is of now; and blocks, those that fit, or [] where
        it has nothing to say. A panel that is hidden, or that could not be
        filled, has a count and a time of None and no block.

        One that a module offers has "service", the module's title; "icon",
        the address of a picture of its own, whole in it, where it has one;
        and "empty", two lines, what it says while it holds nothing and what
        the user can do then, where it says so. Each is absent where it is
        not said, and never None, as "reason" and "why" are.

        Nothing tells a number that cannot be read from nothing waiting, so
        a source outside the server may not count until that has a word of
        its own."""
        chosen = self._choices.read()
        offered, begun = self._modules()
        places = {id: at for at, id in enumerate(chosen.order)}
        # Those with no place stay last, and as they are listed.
        listed = sorted(self._listed(chosen.shown, offered), key=lambda pair:
                        places.get(pair[0].id, len(places)))
        shown = {definition.id for definition, _ in listed
                 if chosen.shown.get(definition.id, definition.shown)}
        sources = begun(shown)
        return {"panels": [self._panel(definition, tool,
                                       chosen.size.get(definition.id),
                                       definition.id in shown, sources)
                           for definition, tool in listed]}

    def show(self, panel: str, shown: bool) -> bool:
        """Show or hide the panel whose ID is panel, as the user's choice.
        Returns whether there is such a panel now; with none, nothing is
        kept. Raises what Choices.show does."""
        if not self._has(panel):
            return False
        self._choices.show(panel, shown)
        return True

    def resize(self, panel: str, size: str) -> bool:
        """Give the panel whose ID is panel size, one of SIZES, as the user's
        choice. Returns whether there is such a panel now; with none, nothing
        is kept. Raises what Choices.resize does."""
        if not self._has(panel):
            return False
        self._choices.resize(panel, size)
        return True

    def arrange(self, order: Sequence[str]) -> bool:
        """Put the panels whose IDs are order, each once, first and in that
        order, as the user's choice. Returns whether each is a panel's now;
        with one that is not, nothing is kept. Raises what Choices.arrange
        does.

        No ID is the default order whole, with nothing kept of the order
        before. With any, an ID of the order before that no panel has now is
        kept in its place, after the one it followed, or after the last of
        order where that one is left out: whoever arranges the panels has no
        such ID to give, and its panel may be back, as one of the account's
        connectors is once a run names it."""
        chosen = self._choices.read()
        offered, _ = self._modules()
        listed = {definition.id for definition, _ in
                  self._listed(chosen.shown, offered)}
        if not listed.issuperset(order):
            return False
        kept, at = list(order), 0
        for id in chosen.order if kept else ():
            if id in kept:
                at = kept.index(id) + 1
            elif id in listed:
                at = len(kept)
            else:
                kept.insert(at, id)
                at += 1
        self._choices.arrange(kept)
        return True

    def shown(self, panel: str) -> bool:
        """Whether the panel defined whose ID is panel is shown now, by the
        user's choice or by default. No panel is filled for it, and no module
        is asked what it offers."""
        chosen = self._choices.read().shown
        return any(chosen.get(panel, definition.shown)
                   for definition in self._definitions.panels
                   if definition.id == panel)

    def _has(self, panel: str) -> bool:
        """Whether there is a panel now whose ID is panel."""
        offered, _ = self._modules()
        return any(definition.id == panel for definition, _ in
                   self._listed(self._choices.read().shown, offered))

    def _listed(self, chosen: Mapping[str, bool],
                offered: Sequence[Definition]
                ) -> list[tuple[Definition, Entry | None]]:
        """Every panel's definition, those offered among them, in the default
        order, with its tool's entry."""
        held = {entry.id: entry for entry in self._registry()}

        def entry_of(id: str | None) -> Entry | None:
            return None if id is None else held.get(id) or self._unseen(id)

        defined = (*self._definitions.panels, *offered)
        named = {definition.tool for definition in defined}
        tools = [entry for entry in held.values() if entry.id not in named]
        tools += [entry for id, shown in chosen.items()
                  if shown and id not in held and id not in named
                  and (entry := entry_of(id)) is not None]
        return [*((definition, entry_of(definition.tool))
                  for definition in defined),
                *((self._definitions.of_tool(entry.id, entry.title), entry)
                  for entry in tools)]

    def _panel(self, definition: Definition, tool: Entry | None,
               size: str | None, shown: bool,
               sources: Mapping[str, Source]) -> dict[str, Any]:
        """Return a panel as read gives it: size is the word that the user
        chose for it, or None; and sources, those that are for this read."""
        kind, state = _kind_and_state(definition, tool)
        return {"id": definition.id, "title": definition.title,
                "mark": definition.mark, "lead": definition.lead,
                "size": size if size in SIZES else definition.size,
                "rows": definition.rows,
                "tool": definition.tool, "kind": kind, "state": state,
                "shown": shown,
                **_said(service=definition.service, icon=definition.icon,
                        empty=definition.empty),
                **(self._filled(definition, tool, sources) if shown else
                   _holding(NOTHING))}

    def _filled(self, definition: Definition, tool: Entry | None,
                sources: Mapping[str, Source]) -> dict[str, Any]:
        """Return what a panel holds and no failure, or nothing and why."""
        try:
            return _holding(self._fill(definition, tool, sources))
        except NotFilled as error:
            return _holding(NOTHING, error.reason, error.cause, error.why)
        except Exception:
            return _holding(NOTHING, FAILED)


def _holding(held: Fitted, failure: str | None = None,
             cause: str | None = None,
             why: str | None = None) -> dict[str, Any]:
    """The members of a panel that say what it holds, or why it could not be
    filled, with "reason" and "why" among them only where that has one."""
    return {"failure": failure, **_said(reason=cause, why=why),
            "count": held.count, "as_of": held.as_of,
            "blocks": list(held.blocks)}


def _said(**members: Any) -> dict[str, Any]:
    """The members of a panel that are absent where they are not said."""
    return {name: list(value) if isinstance(value, tuple) else value
            for name, value in members.items() if value is not None}


def _kind_and_state(definition: Definition, tool: Entry | None
                    ) -> tuple[str | None, str | None]:
    """The kind and the state of the tool that a definition shows, as its
    entry tells them; for one with no entry, which a definition alone names,
    by an ID that was read as it was made, the ID's kind and NOT_SEEN; or None
    and None for no tool. A panel that a module offers says by itself how the
    module stands, and has no state of it."""
    if definition.tool is None:
        return None, None
    kind, state = (kind_and_name(definition.tool)[0], NOT_SEEN) \
        if tool is None else (tool.kind, tool.state)
    return kind, None if definition.source == SERVER else state
