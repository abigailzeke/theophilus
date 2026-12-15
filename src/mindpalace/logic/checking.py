"""Checking a model's output: the reasons it is refused, and the checks
the kinds of task share.

Code checks only what can be decided in code: the output's structure,
that every ID it names was in its prompt, and bounds on times and lengths.
Whether the wording is good is the prompt's concern, measured by the
evaluation set, and never checked here. Every text a model writes has
something to show, by the rule a name is held to, and holds no NUL.

A reason is one plain sentence. It names its place in the output by its
path, such as episodes[2].when, and says what to do instead, since the
next attempt's prompt repeats it to the model. A value a reason quotes
from the output or the prompt, a sentence, a name, a key or a JSON value,
is marked where the reason is written: the repeated prompt shows it, and
the rule kept as the task's error, which the host may show, gives "…" in
its place, since it may hold the user's words. The marks are two
characters of Unicode's private use area, taken out of the value first.

A value is marked as prompts.break_structure shows stored text, since the
repeated prompt carries it: it can neither close a block, open one nor
start a heading. The code's own words in a reason, which name tags on
purpose, are left as they are. A key is quoted as JSON, as any JSON value
is, so that a NUL or a line break in a key is never shown raw."""

import json

from ..prompts import break_structure
from .names import has_line_break, shows_nothing

# The most reasons given, so that a repeated prompt stays readable.
LIMIT = 20

# The most characters of an index line, the one line that says who or what
# an entity or a relationship is, counted once its ends are trimmed.
INDEX_LINE_LENGTH = 200

# What a rule gives in place of each value its reason quotes.
LEFT_OUT = "…"

# The character no text a model writes may hold: a database or a host may
# read it as the end of the text.
NUL = "\x00"

_OPEN, _CLOSE = "\ue000", "\ue001"


def marked(value) -> str:
    """A value quoted from the output or the prompt, as text, marked, and
    shown by the one rule of stored text."""
    return f"{_OPEN}{break_structure(_unmarked(str(value)))}{_CLOSE}"


def shown(item) -> str:
    """A JSON value of the output as a reason shows it, marked."""
    return marked(json.dumps(item))


def quoted(text: str, length: int = 50) -> str:
    """A text as a reason quotes it: on one line, in double quotes, cut
    after length characters with "…", marked."""
    text = " ".join(text.split())
    if len(text) > length:
        text = text[:length].rstrip() + "…"
    return marked(f'"{text}"')


class Reason(str):
    """A reason as the model is given it, each value shown, with rule: the
    same sentence with each value left out."""

    rule: str

    def __new__(cls, text: str):
        reason = super().__new__(cls, _unmarked(text))
        reason.rule = _rule(text)
        return reason


def rule(reason: str) -> str:
    """The rule a reason states, with each value it quotes left out. A
    reason that quotes nothing is its own rule."""
    if isinstance(reason, Reason):
        return reason.rule
    return _rule(reason)


class Reasons:
    """The reasons an output is refused, in the order they are found."""

    def __init__(self):
        self._found: list[Reason] = []

    def add(self, text: str) -> None:
        self._found.append(Reason(text))

    def __bool__(self) -> bool:
        return bool(self._found)

    def as_list(self) -> list[Reason]:
        """The reasons, at most LIMIT of them, then one that says how many
        more there are."""
        if len(self._found) <= LIMIT:
            return list(self._found)
        more = len(self._found) - LIMIT
        return self._found[:LIMIT] + [Reason(
            f"and {more} more reasons like these; correct the whole output")]


def is_id(value) -> bool:
    """An integer, and not true or false, which JSON keeps apart from
    numbers."""
    return type(value) is int


def is_text(value) -> bool:
    """A string that holds more than white space."""
    return isinstance(value, str) and bool(value.strip())


def same_keys(value, path: str, required, reasons: Reasons) -> bool:
    """Whether value is a JSON object with exactly the keys required, in
    any order; a reason for each key missing and for those extra
    otherwise."""
    if not isinstance(value, dict):
        reasons.add(f"{path} must be a JSON object with the keys "
                    f"{_listed(required)}")
        return False
    missing = [key for key in required if key not in value]
    extra = [key for key in value if key not in required]
    if missing:
        reasons.add(f"{path} is missing {_listed(missing)}")
    if extra:
        reasons.add(f"{path} has {marked(_listed(extra, json.dumps))}, "
                    f"which is not one of its keys, {_listed(required)}; "
                    "leave it out")
    return not missing and not extra


def a_text(value, path: str, reasons: Reasons, blank: str) -> bool:
    """Whether value is a text a model wrote that the memory may keep and
    show: a string with something to show, by the rule a name is held to,
    that holds no NUL. A reason that names the field otherwise: blank,
    the field's own, for a value that is not a string or shows nothing,
    or the one no_nul gives."""
    if not isinstance(value, str) or shows_nothing(value):
        reasons.add(blank)
        return False
    return no_nul(value, path, reasons)


def no_nul(text: str, path: str, reasons: Reasons) -> bool:
    """Whether a text holds no NUL; a reason that names the field
    otherwise, which never quotes the text, so that no NUL reaches the
    next prompt."""
    if NUL in text:
        reasons.add(f"{path} holds a NUL character; write it without one")
        return False
    return True


def a_list(value, path: str, reasons: Reasons, what: str) -> bool:
    """Whether value is a JSON array; a reason otherwise, naming what it
    should hold."""
    if isinstance(value, list):
        return True
    reasons.add(f"{path} must be a JSON array of {what}")
    return False


def index_line(value, path: str, reasons: Reasons) -> bool:
    """Whether value is an index line: a text a model wrote, with
    something to show and no NUL, on one line, of at most
    INDEX_LINE_LENGTH characters once its ends are trimmed; a reason
    otherwise."""
    if not a_text(value, path, reasons,
                  f"{path} must be one line saying who or what this is, a "
                  "string that holds more than white space"):
        return False
    if has_line_break(value):
        reasons.add(f"{path} must be one line, with no line break")
        return False
    length = len(value.strip())
    if length > INDEX_LINE_LENGTH:
        reasons.add(f"{path} is {length} characters long, and may be at "
                    f"most {INDEX_LINE_LENGTH}; shorten it")
        return False
    return True


def _rule(text):
    found, start = [], 0
    while (opening := text.find(_OPEN, start)) >= 0:
        closing = text.find(_CLOSE, opening + 1)
        if closing < 0:
            break
        found += [text[start:opening], LEFT_OUT]
        start = closing + 1
    found.append(text[start:])
    return _unmarked("".join(found))


def _unmarked(text):
    return text.replace(_OPEN, "").replace(_CLOSE, "")


def _listed(keys, written=lambda key: f'"{key}"'):
    """Keys in a list a sentence gives, each in double quotes, or written
    as written gives it."""
    keys = [written(key) for key in keys]
    if len(keys) == 1:
        return keys[0]
    return ", ".join(keys[:-1]) + " and " + keys[-1]
