"""The icon of a panel that somebody else drew: the shapes of an SVG, written
anew.

What is taken is geometry alone, on a grid of 24: the elements of SHAPES,
within groups or not, and of each its numbers, its points or its form, every
one held to the characters that such a value has. Whatever else they say of
themselves, their colours, their fill and the width of their lines among it,
is passed over. What is given is a new file made of those shapes, in their
order: the grid, no fill, and lines of one width with round ends. Not a byte
of the old file is in it but those values, so nothing that a file could say or
do beside its shapes is anywhere after this, and every icon is drawn in the
same line.

A file is refused whole that is over MOST bytes, is no UTF-8 or no XML, or has
a document type, so that no entity is ever expanded; whose root is no svg of
SVG's namespace on that grid; that has any other element, a script, a style, a
link and a picture among them, one within a shape, or a text; or a transform,
which would change a line's width; one with a value of another form or a shape
without one that it needs; and one with no shape, which would draw nothing.

This module knows no other of the package."""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from xml.parsers import expat

# The most bytes of a file: 8 KiB.
MOST = 8192

_SVG = "http://www.w3.org/2000/svg"
_GRID = "0 0 24 24"
_ROOT = (f'<svg xmlns="{_SVG}" viewBox="{_GRID}" fill="none" stroke="#000" '
         f'stroke-width="1.75" stroke-linecap="round" '
         f'stroke-linejoin="round">')

# A number: digits, with a sign and a point where it has them, and no
# exponent. And the form of a path: its letters and its numbers, from a move.
_NUMBER = re.compile(r"[+-]?(?:[0-9]+|[0-9]*\.[0-9]+)")
_FORM = re.compile(r"[Mm][MmZzLlHhVvCcSsQqTtAa0-9+\-., ]*")


def _is_number(value: str) -> bool:
    return _NUMBER.fullmatch(value) is not None


def _are_numbers(value: str) -> bool:
    """Whether value is numbers, with spaces and commas between them."""
    numbers = value.replace(",", " ").split(" ")
    return any(numbers) and all(map(_is_number, filter(None, numbers)))


def _is_form(value: str) -> bool:
    return _FORM.fullmatch(value) is not None


@dataclass(frozen=True)
class _Shape:
    """What is taken of an element: the check of each value, by its name, and
    those that it needs."""
    values: Mapping[str, Callable[[str], bool]]
    needs: frozenset[str]


def _of_numbers(needs: str, others: str) -> _Shape:
    """A shape whose values are numbers, each list of their names in one."""
    return _Shape(dict.fromkeys([*needs.split(), *others.split()],
                                _is_number), frozenset(needs.split()))


SHAPES: Mapping[str, _Shape] = {
    "path": _Shape({"d": _is_form}, frozenset({"d"})),
    "polyline": _Shape({"points": _are_numbers}, frozenset({"points"})),
    "polygon": _Shape({"points": _are_numbers}, frozenset({"points"})),
    "circle": _of_numbers("r", "cx cy"),
    "ellipse": _of_numbers("rx ry", "cx cy"),
    "line": _of_numbers("", "x1 y1 x2 y2"),
    "rect": _of_numbers("width height", "x y rx ry"),
}


class _Refused(Exception):
    """A file that no icon is made of."""


def icon_of(svg: bytes) -> bytes | None:
    """Return the icon that a file's shapes make, as a file of its own, or
    None for one that is refused."""
    if len(svg) > MOST:
        return None
    reading = _Reading()
    parser = expat.ParserCreate(namespace_separator=" ")
    parser.StartDoctypeDeclHandler = reading.refuse
    parser.StartElementHandler = reading.begins
    parser.EndElementHandler = reading.ends
    parser.CharacterDataHandler = reading.says
    try:
        parser.Parse(svg.decode("utf-8"), True)
    except (UnicodeDecodeError, expat.ExpatError, _Refused):
        return None
    if not reading.shapes:
        return None
    return f"{_ROOT}{''.join(reading.shapes)}</svg>".encode("ascii")


@dataclass
class _Reading:
    """The shapes of a file as it is read, each written anew, and the
    elements that are open, the innermost last."""
    shapes: list[str] = field(default_factory=list)
    _within: list[str] = field(default_factory=list)

    def refuse(self, *given: object) -> None:
        raise _Refused

    def begins(self, name: str, values: dict[str, str]) -> None:
        space, _, element = name.rpartition(" ")
        if space != _SVG or "transform" in values:
            raise _Refused
        if not self._within:
            if element != "svg" or values.get("viewBox") != _GRID:
                raise _Refused
        elif self._within[-1] in SHAPES:
            raise _Refused
        elif element in SHAPES:
            self.shapes.append(_anew(element, values))
        elif element != "g":
            raise _Refused
        self._within.append(element)

    def ends(self, name: str) -> None:
        self._within.pop()

    def says(self, text: str) -> None:
        if text.strip(" \t\r\n"):
            raise _Refused


def _anew(element: str, values: Mapping[str, str]) -> str:
    """Write a shape of its own values alone, in their order here."""
    shape = SHAPES[element]
    held = {name: values[name] for name in shape.values if name in values}
    if not shape.needs <= held.keys() or \
            not all(shape.values[name](held[name]) for name in held):
        raise _Refused
    return "".join([f"<{element}", *(f' {name}="{value}"'
                                     for name, value in held.items()), "/>"])
