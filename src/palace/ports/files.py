"""What the ports over a plain file of the service's raise when the system
does not let it be read or written: the db port's own StorageUnavailable, so
that whatever the service stores fails in the same words."""

import errno
from collections.abc import Iterator
from contextlib import contextmanager

from palace.ports.db import (
    DISK_FULL,
    FAILED,
    NO_ACCESS,
    StorageUnavailable,
)

_WHY = {errno.ENOSPC: DISK_FULL, errno.EDQUOT: DISK_FULL,
        errno.EACCES: NO_ACCESS, errno.EPERM: NO_ACCESS,
        errno.EROFS: NO_ACCESS, errno.ENOENT: NO_ACCESS}


@contextmanager
def file_used(cannot: str) -> Iterator[None]:
    """Raise StorageUnavailable in place of an error of the system's. cannot
    says what could not be done, such as "its file cannot be read"."""
    try:
        yield
    except OSError as error:
        raise StorageUnavailable(_WHY.get(error.errno, FAILED),
                                 f"{cannot} ({error.strerror})") from error
