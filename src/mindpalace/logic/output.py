"""A model's output: read as JSON, its usage added up, and the prompt of
the attempt that follows a refusal.

An output is one JSON value, alone or inside one code fence, with nothing
around it but white space:

  {"name": "Ana"}

  ```json
  {"name": "Ana"}
  ```

A fence is three or more backticks or tildes, with an optional info string
after them, such as json, and is closed by a line of the same character, at
least as many of them. A backtick fence's info string holds no backtick.

What a database could not keep is refused with the rest: NaN and Infinity,
which are not JSON; a key given twice in one object, since one of the two
would be lost; nesting deeper than DEPTH; a string holding a lone
surrogate, which is not text; and a number beyond a double's range, which
would be read as infinity.

A usage is the host's account of what a call cost, such as its tokens: a
JSON object, added up across a task's attempts."""

import json
import math
import re

from .checking import Reason, marked, shown

# The deepest an output may be nested, counting the outermost array or
# object as one. Python 3.11's reader of JSON goes no deeper than what is
# left of 1,000 calls, its callers' counted, so half of them are theirs.
DEPTH = 500

_FENCES = ("```", "~~~")

_LINE_END = re.compile(r"\r?\n")

# The most characters of a number a reason quotes.
_SHOWN = 50

_SURROGATE = re.compile("[\ud800-\udfff]")

_NOT_ALONE = ("the output must be one JSON value, alone or inside one code "
              "fence of backticks or tildes, with nothing outside it")

_TOO_DEEP = (f"the output is nested more than {DEPTH:,} deep; nest it less "
             "deeply")

_NOT_TEXT = ("a string in the output holds half of a surrogate pair, which "
             "is not text; give each character whole")


def parsed(text: str) -> tuple[object, list[Reason]]:
    """The JSON value of an output and no reason, or None and the one
    reason the output is refused. Since null is a JSON value, the reasons
    and not the value tell the two apart."""
    text = text.strip()
    if text.startswith(_FENCES):
        text = _unfenced(text)
        if text is None:
            return None, [Reason(_NOT_ALONE)]
    if _deeper_than(text, DEPTH):
        return None, [Reason(_TOO_DEEP)]
    try:
        value = json.loads(text, parse_constant=_constant, parse_int=_int,
                           parse_float=_float, object_pairs_hook=_object)
    except _Refused as refused:
        return None, [Reason(str(refused))]
    except json.JSONDecodeError as error:
        return None, [Reason(f"the output is not valid JSON: {error}; give "
                             "one JSON value, alone or inside one code "
                             "fence, with nothing outside it")]
    if _holds_a_lone_surrogate(value):
        return None, [Reason(_NOT_TEXT)]
    return value, []


def checked_usage(usage) -> dict | None:
    """A usage as JSON gives it back, its keys as strings, or None for
    none. One that is not a dict is a TypeError. One that JSON cannot
    write, NaN and infinity included, that is nested deeper than DEPTH,
    that holds a lone surrogate, or that holds a number beyond a double's
    range is a ValueError, so that it is refused before anything is
    written."""
    if usage is None:
        return None
    if not isinstance(usage, dict):
        raise TypeError("a usage is a dict")
    try:
        checked = json.loads(json.dumps(usage, allow_nan=False),
                             object_pairs_hook=_usage_object)
    except (TypeError, ValueError, RecursionError) as error:
        raise ValueError(f"a usage is plain JSON: {error}") from None
    if _deeper_than_json(checked, DEPTH):
        raise ValueError(f"a usage is nested more than {DEPTH:,} deep")
    if _holds_a_lone_surrogate(checked):
        raise ValueError("a usage holds half of a surrogate pair, which is "
                         "not text")
    if not _all_within_a_double(checked):
        raise ValueError("a usage holds a number beyond the range of a "
                         "double")
    return checked


def added_usage(total: dict | None, more: dict | None) -> dict | None:
    """Two usages added key by key: numbers summed, objects added in the
    same way, and any other value, such as a model's name, taken from the
    later. None adds nothing, and two of them make None. A sum beyond a
    double's range is a ValueError."""
    if more is None:
        return total
    if total is None:
        return dict(more)
    added = dict(total)
    pending = [(added, more)]
    while pending:
        into, adding = pending.pop()
        for key, value in adding.items():
            before = into.get(key)
            if isinstance(value, dict) and isinstance(before, dict):
                into[key] = dict(before)
                pending.append((into[key], value))
            elif _is_number(value) and _is_number(before):
                into[key] = _summed(key, before, value)
            else:
                into[key] = value
    return added


def with_reasons(prompt: str, reasons) -> str:
    """The prompt of a task's next attempt: the kind's own prompt, then
    the reasons the last output was refused, one to a line, then the
    request to return the whole output again, corrected. A refusal has at
    least one reason, and no reason is a ValueError."""
    if not reasons:
        raise ValueError("a refused output has at least one reason")
    listed = "\n".join(f"- {reason}" for reason in reasons)
    return (f"{prompt}\n\nThe previous output was refused, for these "
            f"reasons:\n{listed}\nReturn the whole output again, corrected.")


class _Refused(ValueError):
    """A reason found while the JSON is read, raised out of the reader."""


def _unfenced(text):
    """The body of the one code fence that text is, or None when text is
    not one fence alone."""
    lines = _LINE_END.split(text)
    opening = lines[0]
    mark = opening[0]
    width = len(opening) - len(opening.lstrip(mark))
    if mark == "`" and "`" in opening[width:]:
        return None

    def closes(line):
        line = line.strip()
        return len(line) >= width and line == mark * len(line)

    if len(lines) < 2 or not closes(lines[-1]):
        return None
    body = lines[1:-1]
    if any(closes(line) for line in body):
        return None
    return "\n".join(body)


def _deeper_than(text, depth):
    """Whether the arrays and objects of a JSON text are nested deeper than
    depth. Brackets inside a string are not counted. It is read before the
    JSON is, so that the reader never goes deeper than depth."""
    level, in_string, escaped = 0, False, False
    for character in text:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
        elif character == '"':
            in_string = True
        elif character in "[{":
            level += 1
            if level > depth:
                return True
        elif character in "]}":
            level -= 1
    return False


def _constant(name):
    raise _Refused(f"the output holds {name}, which is not JSON; give a "
                   "number")


def _int(text):
    """A whole number. One beyond a double's range is refused as other
    numbers are, since many readers of JSON hold every number as a
    double."""
    _within_range(text)
    return int(text)


def _float(text):
    """A number with a fraction or an exponent. One beyond a double's
    range would be read as infinity."""
    _within_range(text)
    return float(text)


def _within_range(text):
    """Refuses a number beyond a double's range, quoting it cut after
    _SHOWN characters."""
    if not math.isfinite(float(text)):
        if len(text) > _SHOWN:
            text = text[:_SHOWN] + "…"
        raise _Refused(f"the output holds the number {marked(text)}, which "
                       "is beyond the range of a double; give a smaller one")


def _object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise _Refused(f"an object in the output holds the key "
                           f"{_shown_key(key)} twice; give each key once")
        value[key] = item
    return value


def _shown_key(key):
    """A key as a reason quotes it: as JSON writes it, cut after _SHOWN
    characters with "…", marked."""
    if len(key) <= _SHOWN:
        return shown(key)
    return marked(json.dumps(key[:_SHOWN])[:-1] + '…"')


def _usage_object(pairs):
    """An object of a usage as JSON reads it back. Keys that JSON writes
    as the same text, such as 1 and "1", would lose one value."""
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"the key {key!r} is given twice once the keys "
                             "are written as text")
        value[key] = item
    return value


def _deeper_than_json(value, depth):
    """Whether the arrays and objects of a JSON value are nested deeper
    than depth, counting the outermost as one, read without recursion."""
    pending = [(value, 1)]
    while pending:
        item, level = pending.pop()
        if isinstance(item, (dict, list)):
            if level > depth:
                return True
            children = item.values() if isinstance(item, dict) else item
            pending.extend((child, level + 1) for child in children)
    return False


def _holds_a_lone_surrogate(value):
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            if _SURROGATE.search(item):
                return True
        elif isinstance(item, dict):
            stack.extend(item)
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return False


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _within_a_double(number):
    """Whether a number can be held as a finite double."""
    try:
        return math.isfinite(float(number))
    except OverflowError:
        return False


def _all_within_a_double(value):
    """Whether every number of a JSON value can be held as a finite
    double."""
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
        elif _is_number(item) and not _within_a_double(item):
            return False
    return True


def _summed(key, before, value):
    """Two numbers of a usage summed; a sum beyond a double's range is a
    ValueError."""
    try:
        total = before + value
    except OverflowError:
        total = math.inf
    if not _within_a_double(total):
        raise ValueError(f"two usages add up to a number beyond the range "
                         f"of a double, at the key {key!r}")
    return total
