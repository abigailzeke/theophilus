"""A request that waits: what the user asked of the agent for good, and no
instruction holds yet. It is its episode, and is settled by the agent, once
the user has said what is to become of it."""

from typing import Any

from palace.core.failures import UNKNOWN_RECORD, Failure, invalid
from palace.core.ids import EPISODE, number_of, shown_id
from palace.core.references import Names, shown
from palace.ports.db import Episode, Unit


def request_number(id: str, name: str) -> int:
    number = number_of(EPISODE, id)
    if number is None:
        raise invalid(f"{name} is the ID of a pending request, such as "
                      f"{shown_id(EPISODE, 31)}, as read_instructions gives "
                      f"it.")
    return number


def no_request(name: str) -> Failure:
    return Failure(UNKNOWN_RECORD, f"{name} is the ID of no request that was "
                                   f"left to be settled. Nothing was changed. "
                                   f"Take the ID of a pending request from "
                                   f"read_instructions.")


def request_row(unit: Unit, episode: Episode, names: Names
                ) -> dict[str, Any]:
    """A request that waits, which this episode is. Where an event holds it
    the text is the event's, so that one that was taken back since, or asked
    for otherwise, is read as such."""
    return {"id": shown_id(EPISODE, episode.number),
            "day": episode.day.isoformat(),
            "text": shown(episode.text if episode.event is None else
                          unit.event(episode.event).text, names)}
