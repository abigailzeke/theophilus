"""How a failure of the database is given as the memory's own, in one place for
every function that rests on it."""

from collections.abc import Iterator
from contextlib import contextmanager

from palace.core.failures import (
    OUT_OF_TIME,
    STORAGE_UNAVAILABLE,
    Failure,
)
from palace.ports.db import OutOfTime, StorageUnavailable

# What follows a failure of the storage, for the model that reads it.
GO_ON = (" Go on without it, tell the user that the memory cannot be read "
         "at present, and try again later.")


def waiting() -> bool:
    """A caller that never goes."""
    return False


@contextmanager
def stored(then: str = "") -> Iterator[None]:
    """Give a failure of the database as the memory's own, with what to do
    then."""
    try:
        yield
    except StorageUnavailable as error:
        raise Failure(STORAGE_UNAVAILABLE,
                      f"The memory is unavailable: {error}.{then}",
                      error.reason) from error


@contextmanager
def read(late: str, waited: str | None = None, then: str = GO_ON
         ) -> Iterator[None]:
    """The same for a read, which is told late when its time ran out, or
    waited, where it is given, when that time went in waiting. then is what
    to do where the database fails."""
    try:
        with stored(then):
            yield
    except OutOfTime as error:
        raise Failure(OUT_OF_TIME, waited if waited and error.waited
                      else late) from error
