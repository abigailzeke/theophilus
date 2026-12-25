"""Why an answer was refused, as the next attempt is told."""

from collections.abc import Iterable
from typing import NamedTuple

from palace.core import limits
from palace.core.limits import tokens

_REFUSED = ("Your last answer was refused, for these reasons. Answer again, "
            "whole.")


class Reason(NamedTuple):
    """Something that is wrong with an answer, as a sentence for the model on
    one line, with what is stored quoted in it; and the number of a person
    whose line it gives, or None."""

    text: str
    person: int | None = None


def told(reasons: Iterable[Reason]) -> tuple[str, frozenset[int]]:
    """What a prompt says of the reasons, as many of them as REASONS tokens
    take and nothing where there are none, and the numbers of the people whose
    lines are in it."""
    lines, numbers = [_REFUSED], set()
    for reason in reasons:
        if tokens("\n".join([*lines, f"- {reason.text}"])) > limits.REASONS:
            break
        lines.append(f"- {reason.text}")
        if reason.person is not None:
            numbers.add(reason.person)
    return "\n".join(lines) if len(lines) > 1 else "", frozenset(numbers)
