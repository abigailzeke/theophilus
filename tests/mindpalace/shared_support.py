"""The helpers the carried tests share: a time in Singapore, and the files
of a palace's directory."""

from datetime import datetime, timedelta, timezone

SGT = timezone(timedelta(hours=8))


def at(year, month, day, hour=12, minute=0, tz=SGT):
    return datetime(year, month, day, hour, minute, tzinfo=tz)


def files(directory):
    """Every file of the directory, by name, with its bytes."""
    return {path.name: path.read_bytes()
            for path in sorted(directory.iterdir())}
