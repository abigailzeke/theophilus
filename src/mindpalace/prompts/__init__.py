"""The prompts of model work: eighteen templates, each a text file here,
read and revised as text, with no logic in them. They ship with the
package, are read-only, and change only with a release.

A template's places are written {{name}}. A place that holds stored text
sits inside a block of its own name, such as <messages> and </messages>.
Every template is rendered strictly, those with no place included: every
place must be bound and every value used, or rendering fails before any
model is called, so a template and its code cannot drift apart unnoticed.

Stored text, the words a person or a model wrote, cannot pass for the
structure around it wherever a prompt or a part of a session's context
shows it. One rule, break_structure, makes it so where the text is
rendered: every tag that any template or any part uses is broken, and a
line that begins with #, a line that opens or closes a fence, and a line
of = or - under a line of text are each shown with a backslash before
them. The text is stored as it was written, and no task fails for it.

A value is laid out by code, and the stored text in it was made safe
where it was rendered, so render breaks in a value, by the same rule, the
tag of its own place alone: the value can neither end its block nor begin
another. A value is placed as it is: a place written inside a value is not
a place."""

import functools
import re
from collections.abc import Iterable
from importlib import resources

from ..ignorable import ranges, shows_nothing

# The templates, by name: each is <name>.txt here.
NAMES = (
    "extract",
    "select",
    "decide",
    "decide_corrections",
    "decide_corrections_given",
    "decide_day",
    "pattern",
    "update",
    "update_replaced",
    "update_replaced_given",
    "update_corrected",
    "update_corrected_given",
    "update_patterns",
    "update_patterns_given",
    "rollup_day",
    "rollup_week",
    "rollup_month",
    "rollup_year",
)

# The tags of the blocks of a session's context, which logic writes, and
# of the attachment it lists in a message's block.
_PART_TAGS = ("message", "summary", "attachment")

_PLACE = re.compile(r"\{\{([a-z_]+)\}\}")

# The name of a tag, opening or closing, as a template writes it.
_TAG = re.compile(r"</?([a-z_]+)")

# The start of the closing line of every prompt of a consolidation, which
# comes after every value placed in it.
_CLOSING = "\n\nNow return "

def _template(name: str) -> str:
    return resources.files(__name__).joinpath(f"{name}.txt").read_text(
        encoding="utf-8")


# Every tag that any template or any part of a session's context uses.
TAGS = frozenset(tag for name in NAMES
                 for tag in _TAG.findall(_template(name))) \
    | frozenset(_PART_TAGS)


def render(name: str, /, **values: str) -> str:
    """The template of this name with each of its places bound to the
    value of the same name, rendered strictly. An unknown name, a place
    with no value and a value with no place are each a ValueError; a value
    that is not a string is a TypeError."""
    if name not in NAMES:
        raise ValueError(f"no prompt is named {name!r}; the prompts are "
                         f"{', '.join(NAMES)}")
    return fill(_template(name), **values)


def fill(template: str, /, **values: str) -> str:
    """A template's text with each {{name}} replaced by values[name], every
    tag of the place's name in the value broken by break_structure. A
    place with no value and a value with no place are each a ValueError,
    naming them; a value that is not a string is a TypeError."""
    places = set(_PLACE.findall(template))
    unbound = sorted(places - set(values))
    unused = sorted(set(values) - places)
    if unbound or unused:
        raise ValueError(
            f"a prompt is rendered with every place bound and every value "
            f"used; unbound: {', '.join(unbound) or 'none'}; unused: "
            f"{', '.join(unused) or 'none'}")
    for name, value in values.items():
        if not isinstance(value, str):
            raise TypeError(f"the value of {name} is a string")
    return _PLACE.sub(lambda place: break_structure(
        values[place[1]], (place[1],), laid_out=True), template)


def with_section(prompt: str, heading: str, instructions: str,
                 given: str) -> str:
    """A rendered prompt with a section that only some tasks need, added
    in two pieces: its instructions before heading, the first heading of
    the prompt's own input, which comes before any value placed in it; and
    its input before the closing line, which begins "Now return" and comes
    after every value. Nothing a value holds can therefore move either
    piece, and a prompt without the section stays as its template gives
    it. A prompt without the heading, or without the closing line, is a
    ValueError."""
    head, found, tail = prompt.partition(heading)
    if not found:
        raise ValueError("the prompt does not hold the heading given")
    prompt = f"{head}\n\n{instructions.rstrip()}{heading}{tail}"
    head, found, tail = prompt.rpartition(_CLOSING)
    if not found:
        raise ValueError("the prompt has no closing line")
    return f"{head}\n\n{given.rstrip()}{_CLOSING}{tail}"


def break_structure(text: str, tags: Iterable[str] = TAGS,
                    laid_out: bool = False) -> str:
    """Stored text as a prompt or a part shows it, so that it reads as the
    text it is and never as the structure around it. Every tag of the
    names given, by default every tag that any template or any part uses,
    opening or closing, in any case, with any characters that show
    nothing, by the one test of ignorable.py, after its < and about its /,
    and any but white space inside its name, is broken with a backslash after its <: </message becomes <\\/message,
    which a model still reads as a tag broken, and nothing as a block's
    end. A name is matched whole, so a word that only begins with one, as
    <daydream> begins with day, is no tag of it, and is left as it is.
    Each line whose first character that shows something is #, or that
    opens or closes a fence, three or more backticks or tildes, is shown
    with a backslash before that character, so that it starts no heading
    and hides nothing after it in a block of code; and so is each line of
    = alone or of - alone, past what shows nothing, under a line that shows
    something, so that it makes no heading of that line. The first line of
    a text sits under a line of the code's own, such as a block's opening
    tag. A line ends at a line break of any kind.

    Text that code laid out, laid_out, has its tags broken and its lines
    left as they are: the headings of a profile written out, or a value of
    a template, are the code's own."""
    text = _tags(frozenset(tags)).sub(r"<\\", text)
    if laid_out:
        return text
    shown, under_text = [], True
    for line in text.splitlines(keepends=True):
        found = _opening().match(line) or (
            under_text and _underline().fullmatch(line) or None)
        under_text = not shows_nothing(line)
        if found is not None:
            mark = found.start("mark")
            line = f"{line[:mark]}\\{line[mark:]}"
        shown.append(line)
    return "".join(shown)


@functools.cache
def _tags(names: frozenset[str]) -> re.Pattern:
    """The < of each tag of these names, as break_structure finds them:
    none when no name is given."""
    if not names:
        return re.compile(r"(?!)")
    inside, spacing = f"{_nothing(False)}*", f"{_nothing()}*"
    spelled = "|".join(inside.join(re.escape(letter) for letter in name)
                       for name in sorted(names))
    # A name is whole: the character after it continues no word, so that
    # <daydream> is no tag of day.
    return re.compile(rf"<(?={spacing}/?{spacing}(?:{spelled})(?!\w))",
                      re.IGNORECASE)


@functools.cache
def _nothing(white_space: bool = True) -> str:
    """A class of the characters that show nothing, by the one test of
    ignorable.py, which a model reads past about a tag's / or before a
    heading's #; without white space, as inside a tag's name."""
    return "[" + "".join(f"{re.escape(chr(low))}-{re.escape(chr(high))}"
                         for low, high in ranges(white_space)) + "]"


@functools.cache
def _opening() -> re.Pattern:
    """A line whose first character that shows something is #, or begins
    three backticks or three tildes, the mark."""
    inside = f"{_nothing(False)}*"
    return re.compile(rf"{_nothing()}*(?P<mark>#|`{inside}`{inside}`|"
                      rf"~{inside}~{inside}~)")


@functools.cache
def _underline() -> re.Pattern:
    """A line of = alone or of - alone, past what shows nothing, from the
    first of them, the mark."""
    nothing = f"{_nothing()}*"
    return re.compile(rf"{nothing}(?P<mark>(?:={nothing})+|(?:-{nothing})+)")
