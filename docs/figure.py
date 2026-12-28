"""How a figure of the readme is drawn: its colours, its shapes, and the SVG
they are written as. What a figure shows is not known here.

  a theme   The colours of a figure on a light page, or on a dark one. The
            same shapes are drawn in each.
  a box     A part: its name; what kind of thing it is, in a word or two and
            by its colour; and where it keeps its state, after the mark of a
            store. One that is outside the figure's journey is dashed.
  a screen  The part the user sees, with tiles on it: what is said there and
            what is shown.
  a step    An arrow from the part that acts to the part it acts on, with the
            step's number on it. One that is taken only when it is needed is
            dashed.
  a frame   Round the parts that run as one.

A figure is WIDTH units wide and as high as it is told, and has no ground of
its own, so that the page's shows. No text is smaller than SMALL: how large
that is on a phone is the phone's width over WIDTH, times SMALL. The file
stands alone. It holds no script and names no font, picture or style outside
itself, and its text is text, in the typeface of whoever reads it.

That typeface is not known here, so each text is measured as Arial is wide,
with ROOM to spare. One that is wider than the room it has raises Overflow, so
that words changed for a release are never drawn over an edge."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from html import escape

WIDTH = 800

# The sizes of a figure's title, of a part's name and of every other text; and
# from one line to the next.
TITLE = 34
NAME = 30
SMALL = 25
LEADING = 32

FONT = ("-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', "
        "Helvetica, Arial, sans-serif")

# Arial's advance widths, in thousandths of the size: of the characters from
# the space to the tilde, and of any other. How much wider bold is, and the
# room left for a typeface that is wider than Arial.
_WIDTHS = tuple(map(int, (
    "278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 556 556 "
    "556 556 556 556 556 556 556 556 278 278 584 584 584 556 1015 667 667 722 "
    "722 667 611 778 722 278 500 667 556 833 722 778 667 778 722 667 611 722 "
    "667 944 667 667 611 278 278 278 469 556 333 556 556 500 556 556 278 556 "
    "556 222 222 500 222 833 556 556 556 556 333 500 278 556 500 722 500 500 "
    "500 334 260 334 584").split()))
_OTHER = 556
_BOLD = 1.08
ROOM = 1.05

# The space inside a box and inside a tile, between two runs of one line, and
# from the mark of a store to its words.
PAD = 16
TILE_PAD = 14
BETWEEN = 10
STORE = 25

# Half the width of a badge, and how far an arrow's head reaches back and to
# each side.
BADGE = 20
HEAD = 15
SPREAD = 8

# What a dashed line, bold words and a run after another are written with.
_DASHED = ' stroke-dasharray="9 7"'
_HEAVY = ' font-weight="700"'
_APART = f' dx="{BETWEEN}"'

Point = tuple[int, int]


class Overflow(ValueError):
    """A text is wider than the room it has."""


@dataclass(frozen=True)
class Colours:
    """Of one kind of part: its ground, its edge and its words."""
    ground: str
    edge: str
    words: str


@dataclass(frozen=True)
class Theme:
    """The colours of a figure on one page. step is the journey's, and on that
    of the words on it. said and shown are of the tiles of a screen: what the
    user said, and what is shown to them."""
    ink: str
    quiet: str
    line: str
    frame: str
    step: str
    on: str
    said: Colours
    shown: Colours
    kinds: dict[str, Colours]


# The greens and the greys are the App's own (web/src/theme.css).
LIGHT = Theme(
    ink="#141b18", quiet="#4f5c57", line="#7b8984", frame="#f6f8f7",
    step="#1d3d30", on="#ffffff",
    said=Colours("#1d3d30", "#1d3d30", "#f2f7f4"),
    shown=Colours("#ffffff", "#7b8984", "#141b18"),
    kinds={
        "screen": Colours("#e1ece6", "#5b8a75", "#1d3d30"),
        "server": Colours("#e0f2fe", "#0284c7", "#0c4a6e"),
        "code": Colours("#fef3c7", "#b45309", "#78350f"),
        "library": Colours("#ede9fe", "#7c3aed", "#2e1065"),
        "record": Colours("#e0e7ff", "#6366f1", "#1e1b4b"),
        "agent": Colours("#ecfccb", "#4d7c0f", "#365314"),
        "folder": Colours("#f1f5f9", "#64748b", "#0f172a"),
        "outside": Colours("#ffedd5", "#ea580c", "#7c2d12"),
    })

DARK = Theme(
    ink="#e6ece9", quiet="#9eaca6", line="#6e7d77", frame="#12181c",
    step="#a6cdb8", on="#0e1f17",
    said=Colours("#264e3e", "#5b8a75", "#e9f2ed"),
    shown=Colours("#1f2825", "#6e7d77", "#e6ece9"),
    kinds={
        "screen": Colours("#14241c", "#5b8a75", "#c3d9cd"),
        "server": Colours("#0c2a3d", "#0ea5e9", "#bae6fd"),
        "code": Colours("#35260b", "#d97706", "#fde68a"),
        "library": Colours("#271c47", "#8b5cf6", "#ddd6fe"),
        "record": Colours("#1e2148", "#818cf8", "#c7d2fe"),
        "agent": Colours("#1f2e0d", "#84cc16", "#d9f99d"),
        "folder": Colours("#1c232d", "#8b98a9", "#d5dde6"),
        "outside": Colours("#3a1c0c", "#f97316", "#fed7aa"),
    })


@dataclass(frozen=True)
class Run:
    """Words of a line that are drawn alike."""
    words: str
    colour: str
    size: int = SMALL
    bold: bool = False

    def width(self) -> float:
        """How wide it may be drawn."""
        each = (_WIDTHS[ord(one) - 32] if " " <= one <= "~" else _OTHER
                for one in self.words)
        return sum(each) * self.size / 1000 * (_BOLD if self.bold else 1) \
            * ROOM


@dataclass
class Figure:
    """One figure, in one theme. Each shape is drawn over those before it.
    title says what the figure shows, and description tells all of it to
    whoever cannot see it."""
    theme: Theme
    height: int
    title: str
    description: str
    _shapes: list[str] = field(default_factory=list)

    def heading(self) -> None:
        """Draw the title, at the top."""
        self._line(2, TITLE, WIDTH, Run(self.title, self.theme.ink, TITLE,
                                        True))

    def frame(self, y: int, height: int, name: str, what: str,
              middle: int) -> None:
        """Draw a frame across the figure, with its name and what it is on
        its upper edge, about middle."""
        runs = (Run(name, self.theme.on, bold=True),
                Run(what, self.theme.on))
        room = _width(runs)
        self._rect(2, y, WIDTH - 4, height, self.theme.frame,
                   self.theme.line, corner=20)
        self._rect(middle - room / 2 - PAD, y - 21, room + 2 * PAD, 42,
                   self.theme.quiet, corner=21)
        self._line(middle, y + 9, room, *runs, anchor="middle")

    def box(self, kind: str, x: int, y: int, width: int, height: int,
            name: str, *lines: str, kept: str | None = None,
            aside: bool = False) -> None:
        """Draw a part of kind: its name; lines, the first of which says what
        kind of thing it is; and kept, where its state is. A box that is one
        line high has all of them on it. aside is of a part outside the
        journey."""
        colours = self.theme.kinds[kind]
        self._rect(x, y, width, height, colours.ground, colours.edge,
                   dashed=aside)
        rows = [[Run(name, colours.words, NAME, True)],
                *([Run(line, colours.words)] for line in lines)]
        if height < 2 * LEADING:
            rows = [[run for row in rows for run in row]]
        at = y + (height - (len(rows) + (kept is not None)) * LEADING) // 2 \
            + SMALL
        for row in rows:
            self._line(x + PAD, at, width - 2 * PAD, *row)
            at += LEADING
        if kept is not None:
            self._store(x + PAD + 1, at - 19, colours.words)
            self._line(x + PAD + STORE, at, width - 2 * PAD - STORE,
                       Run(kept, colours.words))

    def screen(self, y: int, height: int, name: str, what: str) -> None:
        """Draw the part the user sees, across the figure, with its name and
        what it is at its top, and room for its tiles under them."""
        colours = self.theme.kinds["screen"]
        self._rect(2, y, WIDTH - 4, height, colours.ground, colours.edge)
        self._line(2 + PAD, y + 39, WIDTH - 4 - 2 * PAD,
                   Run(name, colours.words, NAME, True),
                   Run(what, colours.words))

    def tile(self, colours: Colours, x: int, y: int, width: int, height: int,
             *rows: str, titled: bool = False, quoted: bool = False) -> None:
        """Draw what a screen holds, line under line: with a title as the
        first of them, or behind the bar of a quotation."""
        self._rect(x, y, width, height, colours.ground, colours.edge,
                   corner=12)
        begins = x + TILE_PAD
        if quoted:
            self._rect(begins, y + 11, 4, height - 22, self.theme.step,
                       corner=2)
            begins += TILE_PAD
        at = y + (height - len(rows) * LEADING) // 2 + SMALL
        for row, words in enumerate(rows):
            self._line(begins, at + row * LEADING,
                       x + width - TILE_PAD - begins,
                       Run(words, colours.words, bold=titled and row == 0))

    def step(self, number: int, points: Sequence[Point], badge: int,
             *says: str, before: bool = False, always: bool = True) -> None:
        """Draw a step along points, from the part that acts to the part it
        acts on, with its number on its last stretch, at badge down or across
        it, and what it does after that, or before it. always is of a step
        that every such journey takes."""
        colour, ink = self.theme.step, self.theme.ink
        self._path(points, colour, dashed=not always)
        (from_x, _), (x, y) = points[-2:]
        x, y = (x, badge) if from_x == x else (badge, y)
        self._rect(x - BADGE, y - BADGE, 2 * BADGE, 2 * BADGE, colour,
                   corner=BADGE)
        self._line(x, y + 9, 2 * BADGE,
                   Run(str(number), self.theme.on, bold=True),
                   anchor="middle")
        reach = BADGE + 8
        at = y + 9 - (len(says) - 1) * LEADING // 2
        for row, words in enumerate(says):
            self._line(x - reach if before else x + reach,
                       at + row * LEADING, WIDTH, Run(words, ink),
                       anchor="end" if before else "start")

    def joined(self, points: Sequence[Point]) -> None:
        """Draw a line that joins two steps, so that each reaches both of the
        parts they lead to."""
        self._path(points, self.theme.step, headed=False)

    def aside(self, points: Sequence[Point], says_at: Point,
              *says: str) -> None:
        """Draw what a part does outside the journey, in words from
        says_at."""
        self._path(points, self.theme.line, dashed=True)
        x, y = says_at
        for row, words in enumerate(says):
            self._line(x, y + row * LEADING, WIDTH - x,
                       Run(words, self.theme.quiet))

    def key(self, y: int, needed: bool = True) -> None:
        """Draw what the marks mean that no word beside them says. needed is
        whether the figure has a step that is not always taken."""
        quiet, x = self.theme.quiet, 2
        if needed:
            self._path([(x, y), (x + 56, y)], self.theme.step, dashed=True)
            x = self._told(x + 68, y, "only when needed")
        self._rect(x, y - 14, 44, 28, "none", self.theme.line, corner=8,
                   dashed=True)
        x = self._told(x + 56, y, "outside this journey")
        self._store(x, y - 10, quiet)
        self._told(x + STORE + 3, y, "its state")

    def svg(self) -> str:
        """Return the figure as a file that stands alone."""
        return "\n".join([
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" '
            f'height="{self.height}" viewBox="0 0 {WIDTH} {self.height}" '
            f'role="img" aria-labelledby="title description" '
            f'font-family="{FONT}">',
            f'<title id="title">{escape(self.title)}</title>',
            f'<desc id="description">{escape(self.description)}</desc>',
            *self._shapes, "</svg>", ""])

    # What the shapes are made of.

    def _told(self, x: float, y: float, words: str) -> float:
        """Draw words of the key, and return where what follows begins."""
        run = Run(words, self.theme.quiet)
        self._line(x, y + 9, WIDTH - x, run)
        return x + run.width() + SMALL

    def _line(self, x: float, y: float, room: float, *runs: Run,
              anchor: str = "start") -> None:
        """Draw runs on one line, in the room it has."""
        over = _width(runs) - room
        if over > 0:
            raise Overflow(f"{' '.join(run.words for run in runs)!r} is "
                           f"{over:.0f} units wider than its room")
        spans = "".join(
            f'<tspan font-size="{run.size}" fill="{run.colour}"'
            f'{_HEAVY if run.bold else ""}{_APART if at else ""}>'
            f'{escape(run.words)}</tspan>' for at, run in enumerate(runs))
        self._shapes.append(f'<text x="{x:g}" y="{y:g}" '
                            f'text-anchor="{anchor}">{spans}</text>')

    def _rect(self, x: float, y: float, width: float, height: float,
              ground: str, edge: str = "none", corner: int = 14,
              dashed: bool = False) -> None:
        self._shapes.append(
            f'<rect x="{x:g}" y="{y:g}" width="{width:g}" '
            f'height="{height:g}" rx="{corner}" fill="{ground}" '
            f'stroke="{edge}" stroke-width="2"{_dashes(dashed)}/>')

    def _path(self, points: Sequence[Point], colour: str,
              headed: bool = True, dashed: bool = False) -> None:
        """Draw a line through points, across or down between each two, with
        a head at the last."""
        *_, (from_x, from_y), (x, y) = points
        across, down = _sign(x - from_x), _sign(y - from_y)
        ends = (x - across * HEAD, y - down * HEAD) if headed else (x, y)
        path = " L".join(f"{at_x},{at_y}"
                         for at_x, at_y in [*points[:-1], ends])
        self._shapes.append(
            f'<path d="M{path}" fill="none" stroke="{colour}" '
            f'stroke-width="3"{_dashes(dashed)}/>')
        if headed:
            base_x, base_y = ends
            self._shapes.append(
                f'<path d="M{x},{y} '
                f'L{base_x - down * SPREAD},{base_y - across * SPREAD} '
                f'L{base_x + down * SPREAD},{base_y + across * SPREAD} z" '
                f'fill="{colour}"/>')

    def _store(self, x: float, y: float, colour: str) -> None:
        """Draw the mark of a store."""
        self._shapes.append(
            f'<path d="M{x:g},{y + 4:g} v12 a8,4 0 0 0 16,0 v-12 '
            f'a8,4 0 0 0 -16,0 a8,4 0 0 0 16,0" fill="none" '
            f'stroke="{colour}" stroke-width="2"/>')


def _dashes(dashed: bool) -> str:
    return _DASHED if dashed else ""


def _sign(number: int) -> int:
    return (number > 0) - (number < 0)


def _width(runs: Sequence[Run]) -> float:
    """How wide runs may be drawn on one line."""
    return sum(run.width() for run in runs) + BETWEEN * (len(runs) - 1)
