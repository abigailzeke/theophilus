"""The memory's settings: their names, defaults and ranges, the checks of a
change, the settings read from the record and changed in it, and the
estimate of tokens that every limit is counted in.

The settings live in the database, one row of them, as the store's
SettingsRow gives it. A limit or a count the row leaves unset takes its
default here. The hour a day starts is always set, from 4 until it is
changed. It decides where the range of every episode and event starts and
ends, the period each belongs to and the days of every summary, and a
running task may have been told it in its prompt. So once an episode, an
event or a summary exists, and while a task is running, the hour is kept:
the same hour given again is no change, and any other is refused.

A token is estimated as four characters, rounded up, since an exact count
needs a model's tokeniser."""

from dataclasses import dataclass

from ..errors import WriteRefusedError
from ..store.port import Unit

CHARACTERS_PER_TOKEN = 4

DAY_START_HOUR = 4

# The largest limit a setting may hold: far beyond any model's context, so
# that a value can always be stored and counted.
MAXIMUM_TOKENS = 1_000_000

# The largest count of tasks a setting may hold.
MAXIMUM_TASKS = 1_000

# The smallest: a day's pass and its summary, which one request queues
# together or not at all.
MINIMUM_TASKS = 2

# The limits, in tokens, with their defaults. The overlap's default follows
# the segment's, and so is worked out, not fixed.
TOKENS = {
    # A segment of a session: one model call of consolidation.
    "segment_tokens": 15_000,
    # The last messages of the segment before, given as context only.
    "overlap_tokens": None,
    "agent_profile_tokens": 4_000,
    "user_profile_tokens": 4_000,
    # The profile of the relationship of the agent and the user.
    "parties_profile_tokens": 6_000,
    # The profile of every other entity and relationship.
    "profile_tokens": 2_000,
    # The lists of a session's starting context, each cut when read.
    "entity_index_tokens": 2_000,
    "day_summaries_tokens": 1_500,
    "yesterday_and_today_tokens": 6_000,
    "recent_messages_tokens": 5_000,
}

# The counts of tasks, with their defaults: the most tasks one request for
# rollups queues, each day's pass and each summary counted one.
COUNTS = {
    "rollup_max_tasks": 30,
}

# Every setting by name, in the order the settings are given and taken.
NAMES = ("day_start_hour",) + tuple(TOKENS) + tuple(COUNTS)


@dataclass(frozen=True)
class Settings:
    """The settings in force: the parties' entities, None until they are
    named, and each setting by name, with its default where it is
    unset."""
    agent: int | None
    user: int | None
    day_start_hour: int
    segment_tokens: int
    overlap_tokens: int
    agent_profile_tokens: int
    user_profile_tokens: int
    parties_profile_tokens: int
    profile_tokens: int
    entity_index_tokens: int
    day_summaries_tokens: int
    yesterday_and_today_tokens: int
    recent_messages_tokens: int
    rollup_max_tasks: int


def overlap_default(segment_tokens: int) -> int:
    """The overlap when it is unset: a tenth of the segment, rounded down,
    and at least 1."""
    return max(1, segment_tokens // 10)


def in_force(row) -> Settings:
    """The settings in force from the settings row: each value the row
    leaves unset at its default, the overlap's from the segment in force,
    and a count of tasks below the floor, as one stored before the floor
    was raised, at the floor."""
    values = {}
    for name in NAMES:
        value = getattr(row, name)
        if value is None:
            value = overlap_default(values["segment_tokens"]) \
                if name == "overlap_tokens" else _DEFAULTS[name]
        elif name in COUNTS:
            value = max(value, MINIMUM_TASKS)
        values[name] = value
    return Settings(agent=row.agent, user=row.user, **values)


def as_dict(settings: Settings) -> dict[str, int]:
    """Every setting by name, in the order of NAMES."""
    return {name: getattr(settings, name) for name in NAMES}


def checked(changes) -> dict[str, int | None]:
    """A change to the settings as the settings row takes it: each name
    one of NAMES, each value a whole number in its range, or None for its
    default. A limit or a count set to None is unset, and so follows its
    default; the hour set to None is 4. A dict is a TypeError otherwise,
    and so is a value that is not a whole number; an unknown name, or a
    value out of its range, is a ValueError. The first refusal is raised
    before anything is written."""
    if not isinstance(changes, dict):
        raise TypeError("the changes are a dict of settings by name")
    columns = {}
    for name, value in changes.items():
        if name not in NAMES:
            raise ValueError(f"no setting is named {name!r}; the settings "
                             f"are {', '.join(NAMES)}")
        if value is None:
            columns[name] = DAY_START_HOUR if name == "day_start_hour" \
                else None
            continue
        if not isinstance(value, int) or isinstance(value, bool):
            raise TypeError(f"{name} is a whole number, or None for its "
                            "default")
        low, high, unit = _RANGES[name]
        if not low <= value <= high:
            raise ValueError(f"{name} is {unit}, from {low} to {high:,}")
        columns[name] = value
    return columns


def read(unit: Unit) -> dict[str, int]:
    """Every setting in force by name, in the order of NAMES, read inside
    a unit the caller opened."""
    return as_dict(in_force(unit.settings()))


def change(unit: Unit, columns: dict[str, int | None]) -> None:
    """Writes a change that checked() gave, all of it or none, inside a
    unit the caller opened. A change of the hour a day starts is refused
    with WriteRefusedError once an episode, an event or a summary exists,
    and while a task is running."""
    hour = columns.get("day_start_hour")
    if hour is not None and hour != unit.settings().day_start_hour:
        if unit.has_dated_rows():
            raise WriteRefusedError(
                "the hour a day starts is kept once an episode, an event or "
                "a summary exists, since it decided their days")
        if unit.tasks_in(("running",)):
            raise WriteRefusedError(
                "the hour a day starts is kept while a task is running, "
                "since its prompt may give the hour")
    unit.change_settings(columns)


def tokens(text: str) -> int:
    """The estimated tokens of a text: one for every four characters,
    rounded up."""
    return -(-len(text) // CHARACTERS_PER_TOKEN)


_DEFAULTS = {"day_start_hour": DAY_START_HOUR} | TOKENS | COUNTS

_RANGES = (
    {"day_start_hour": (0, 23, "an hour")}
    | {name: (1, MAXIMUM_TOKENS, "a number of tokens") for name in TOKENS}
    | {name: (MINIMUM_TASKS, MAXIMUM_TASKS, "a number of tasks")
       for name in COUNTS})
