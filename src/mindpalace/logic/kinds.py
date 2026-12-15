"""The registry of the kinds of task, by name: the one place that knows
which kinds exist. The queue is given it, and a task is queued only of a
kind it holds.

It is empty until the kinds of consolidation and of rollups are
registered here, each once."""

from .tasks import Kind

KINDS: dict[str, Kind] = {}


def register(kind: Kind) -> Kind:
    """Adds a kind to KINDS and gives it back. A kind that is not a Kind is
    a TypeError; one with no name, or a name another kind holds, is a
    ValueError. The same kind registered again changes nothing."""
    if not isinstance(kind, Kind):
        raise TypeError("a kind of task is a Kind")
    if not isinstance(kind.name, str) or not kind.name.strip():
        raise ValueError("a kind of task has a name")
    if KINDS.get(kind.name, kind) is not kind:
        raise ValueError(f"a kind of task named {kind.name!r} is registered")
    KINDS[kind.name] = kind
    return kind
