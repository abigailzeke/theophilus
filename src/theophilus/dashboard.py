"""The dashboard: its panels, each as the App reads one, joined from the
panel definitions, the tool registry, what the user has chosen, and what
fills each panel's source.

The panels are, in their default order: each one defined; then one for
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
tool is found, where a panel's data comes from, or how a choice is kept.
fill is handed to the class with its sources bound, so that a source added
later changes nothing here."""

from collections.abc import Callable, Iterable, Mapping, Sequence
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
         tool: Entry | None) -> Fitted:
    """Fill the panel of definition from its source, one of sources by its
    name, and return what fits the definition: the blocks, how many things
    wait for the user, and the time all this is of.

    That number is dropped, and counted, as a field that does not fit is,
    where the definition does not ask for it or it is no whole number.
    Nothing waiting is no number, with nothing dropped. The time is dropped,
    and counted, where it is no time with its offset, a date alone among
    those. No definition asks for it, since any reading may have one.

    That only the server's own panels ask the user is held as a definition
    is read, and here once more, whatever definition is given: the questions
    of any other source are dropped, and counted."""
    given = sources[definition.source](definition, tool)
    allowed = {kind: fields for kind, fields in definition.blocks.items()
               if kind != QUESTIONS or definition.source == OWN}
    found = fitted(given.blocks, allowed)
    count, miscounted = _waiting(given.count, definition.count)
    as_of, misdated = _moment(given.as_of)
    return replace(found, dropped=found.dropped + miscounted + misdated,
                   count=count, as_of=as_of)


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
    fill: fills a panel, given its definition and its tool's entry or None:
        fill, above, with its sources bound."""

    def __init__(self, definitions: Definitions, *,
                 registry: Callable[[], Iterable[Entry]],
                 unseen: Callable[[str], Entry | None],
                 choices: Choices,
                 fill: Callable[[Definition, Entry | None], Fitted]) -> None:
        self._definitions = definitions
        self._registry = registry
        self._unseen = unseen
        self._choices = choices
        self._fill = fill

    def read(self) -> dict[str, Any]:
        """Return {"panels": [...]}, every panel in order, shown or hidden,
        each {"id", "title", "mark", "lead", "size", "rows", "tool", "kind",
        "state", "shown", "failure", "count", "as_of", "blocks"}.

        mark, lead and rows are the definition's, passed on and not read
        here. size is one of SIZES: the user's, or the definition's where the
        user has chosen none that is one. tool is the ID of the tool it
        shows, or None; kind where that tool comes from, one of the
        registry's KINDS, by its ID for a tool that neither the registry nor
        unseen knows; and state that tool's, one of the registry's, NOT_SEEN
        for such a tool: each None for a panel that shows no tool, and for no
        other. failure is
        None, or a word for why it could not be filled, and then "reason",
        where there is one, is a word for why that is; count, how many
        things in it wait for the user, from 1, or None where nothing does,
        where its definition does not ask, or where its source was asked and
        gave no number that can be read; as_of, the time that what it holds
        is of, as its source gave it, or None where it gave none that can be
        read, as for what is of now; and blocks, those that fit, or [] where
        it has nothing to say. A panel that is hidden, or that could not be
        filled, has a count and a time of None and no block.

        Nothing tells a number that cannot be read from nothing waiting, so
        a source outside the server may not count until that has a word of
        its own."""
        chosen = self._choices.read()
        places = {id: at for at, id in enumerate(chosen.order)}
        # Those with no place stay last, and as they are listed.
        listed = sorted(self._listed(chosen.shown), key=lambda pair:
                        places.get(pair[0].id, len(places)))
        return {"panels": [self._panel(definition, tool, chosen)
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
        listed = {definition.id for definition, _ in
                  self._listed(chosen.shown)}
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
        user's choice or by default. No panel is filled for it."""
        chosen = self._choices.read().shown
        return any(chosen.get(panel, definition.shown)
                   for definition in self._definitions.panels
                   if definition.id == panel)

    def _has(self, panel: str) -> bool:
        """Whether there is a panel now whose ID is panel."""
        return any(definition.id == panel for definition, _ in
                   self._listed(self._choices.read().shown))

    def _listed(self, chosen: Mapping[str, bool]
                ) -> list[tuple[Definition, Entry | None]]:
        """Every panel's definition, in the default order, with its tool's
        entry."""
        held = {entry.id: entry for entry in self._registry()}

        def entry_of(id: str | None) -> Entry | None:
            return None if id is None else held.get(id) or self._unseen(id)

        defined = self._definitions.panels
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
               chosen: Any) -> dict[str, Any]:
        """Return a panel as read gives it, by what Choices.read returned."""
        shown = chosen.shown.get(definition.id, definition.shown)
        size = chosen.size.get(definition.id)
        kind, state = _kind_and_state(definition.tool, tool)
        return {"id": definition.id, "title": definition.title,
                "mark": definition.mark, "lead": definition.lead,
                "size": size if size in SIZES else definition.size,
                "rows": definition.rows,
                "tool": definition.tool, "kind": kind, "state": state,
                "shown": shown,
                **(self._filled(definition, tool) if shown else
                   _holding(NOTHING))}

    def _filled(self, definition: Definition,
                tool: Entry | None) -> dict[str, Any]:
        """Return what a panel holds and no failure, or nothing and why."""
        try:
            return _holding(self._fill(definition, tool))
        except NotFilled as error:
            return _holding(NOTHING, error.reason, error.cause)
        except Exception:
            return _holding(NOTHING, FAILED)


def _holding(held: Fitted, failure: str | None = None,
             cause: str | None = None) -> dict[str, Any]:
    """The members of a panel that say what it holds, or why it could not be
    filled, with "reason" among them only where that has a cause."""
    return {"failure": failure,
            **({} if cause is None else {"reason": cause}),
            "count": held.count, "as_of": held.as_of,
            "blocks": list(held.blocks)}


def _kind_and_state(id: str | None, tool: Entry | None
                    ) -> tuple[str | None, str | None]:
    """The kind and the state of the tool whose ID is id, as its entry tells
    them; for one with no entry, which a definition alone names, by an ID
    that was read as it was made, the ID's kind and NOT_SEEN; or None and
    None for no tool."""
    if id is None:
        return None, None
    if tool is None:
        return kind_and_name(id)[0], NOT_SEEN
    return tool.kind, tool.state
