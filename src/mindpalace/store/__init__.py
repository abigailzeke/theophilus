"""The store's adapters by name, and opening one.

An adapter's module is loaded only inside open_store(), so that importing
the port, or any module of logic, loads no database driver."""

from .port import Store

# Every adapter, by the name that selects it when the memory is opened.
ADAPTERS = ("sqlite",)


def open_store(name: str, directory, key: str) -> Store:
    """The store named, opened on its directory with key. A name that is
    not a string is a TypeError, and one no adapter has a ValueError."""
    if not isinstance(name, str):
        raise TypeError("an adapter's name is a string")
    if name == "sqlite":
        from .sqlite import SqliteStore
        return SqliteStore(directory, key)
    raise ValueError(f"no adapter is named {name!r}; the adapters are "
                     f"{', '.join(ADAPTERS)}")
