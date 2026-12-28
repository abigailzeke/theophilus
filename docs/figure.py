"""How a figure of the readme is drawn: its colours, its shapes, and the SVG
they are written as. What a figure shows is not known here.

  a theme   The colours of a figure on a light page, or on a dark one. The
            same shapes are drawn in each.
  a box     A part: its name; what kind of thing it is, in a few words and by
            its colour; and where it keeps its state, after the mark of a
            store. One that is outside the figure's journey is dashed.
  a screen  The part the user sees, with tiles on it, or along its lane: what
            is said there and what is shown.
  a step    An arrow from the part that acts to the part it acts on, with the
            step's number on it. One that is taken only when it is needed is
            dashed.
  a lane    A line down from a part, along which time runs. A step across,
            from one lane to another, has its number and its words over its
            arrow, the number first whichever way the arrow goes. What a step
            gives back is an arrow with no number.
  a frame   Round the parts that run as one.

Where a part stands is said once, as it is drawn: each is given back as the
Area it has, and whatever is drawn after it, a box under it or a step from it,
is placed by that. So a part that grows, or is moved down, takes with it all
that hangs on it. One that is moved sideways does not take along every arrow
that ends on it, and is refused where one would then miss it.

A figure is WIDTH units wide and as high as what it holds, and has no ground
of its own, so that the page's shows. No text is smaller than SMALL: how large
that is on a phone is the phone's width over WIDTH, times SMALL. The file
stands alone. It holds no script and names no font, picture or style outside
itself, and its text is text, in the typeface of whoever reads it.

That typeface is one of FONT, and not known here, so each text is measured as
the widest of them, Noto Sans, is wide. NoRoom, which says what has not the
room it needs, is raised by a text that is wider or higher than its room, by a
number that would stand on a part or on another number, by a label that would
stand on any of these, on an arrow, on a lane, on a frame's edge or on another
label, and by an arrow that would miss its part or go through another. An arrow
passes behind a lane that it does not end on. Nothing else is refused: where
one part lies on another, the words of the lower one can run on under it, so a
figure whose words are changed is looked at."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field, replace
from html import escape
from math import ceil

WIDTH = 800

# The sizes of a figure's title, of a part's name and of every other text; and
# from one line to the next.
TITLE = 34
NAME = 30
SMALL = 25
LEADING = 32

FONT = ("-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', "
        "Helvetica, Arial, sans-serif")

# The space inside a box and inside a tile, between two runs of one line, from
# the mark of a store to its words, from a number to a step's words, and the
# least between those and anything else.
PAD = 16
TILE_PAD = 14
BETWEEN = 10
STORE = 25
BESIDE = 8
CLEAR = 4

# Half the width of a number's ground, and how far an arrow's head reaches
# back and to each side.
BADGE = 20
HEAD = 15
SPREAD = 8

# How wide a lane is, how far it runs on under its last arrow, and from an
# arrow across to the words over it.
LANE = 5
TAIL = 16
LIFT = 9

# From a frame to the parts in it, over them and under them; and from the line
# that joins some steps to the parts they all reach.
OVER = 38
UNDER = 20
DROP = 42

# The advance widths of Noto Sans and of its bold, in thousandths of the size,
# of the characters from the space to the tilde, which are all that a figure's
# words are written in.
_REGULAR = tuple(map(int, (
    "260 269 408 646 572 831 732 225 300 300 551 572 268 322 268 372 572 "
    "572 572 572 572 572 572 572 572 572 268 268 572 572 572 434 899 639 "
    "650 632 730 556 519 728 741 339 273 619 524 907 760 781 605 781 622 "
    "549 556 731 600 930 586 566 572 329 372 329 572 444 281 561 615 480 "
    "615 564 344 615 618 258 258 534 258 935 618 605 615 615 413 479 361 "
    "618 508 786 529 510 470 380 551 380 572").split()))
_BOLD = tuple(map(int, (
    "260 282 479 646 572 902 750 266 339 339 542 572 285 320 281 415 572 "
    "572 572 572 572 572 572 572 572 572 281 285 572 572 572 477 898 692 "
    "665 642 732 560 549 724 765 389 331 664 559 943 813 791 621 791 656 "
    "551 577 756 650 967 670 626 579 331 415 331 572 411 365 599 632 516 "
    "632 597 387 632 650 299 298 620 298 975 650 625 632 632 447 502 434 "
    "650 571 856 578 571 493 394 551 394 572").split()))

# What a dashed line, a line that joins another, bold words and a run after
# another are written with.
_DASHED = ' stroke-dasharray="9 7"'
_SQUARE = ' stroke-linecap="square"'
_HEAVY = ' font-weight="700"'
_APART = f' dx="{BETWEEN}"'

Point = tuple[float, float]


class NoRoom(ValueError):
    """Something has not the room it needs where it was to be drawn."""


@dataclass(frozen=True)
class Area:
    """Where something stands."""
    x: float
    y: float
    width: float
    height: float

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def bottom(self) -> float:
        return self.y + self.height

    @property
    def middle(self) -> float:
        """Half way down it."""
        return self.y + self.height / 2

    def meets(self, other: "Area") -> bool:
        """Whether the two share more than an edge."""
        return self.x < other.right and other.x < self.right and \
            self.y < other.bottom and other.y < self.bottom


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
        """How wide it is in the widest typeface it may be drawn in."""
        widths = _BOLD if self.bold else _REGULAR
        return sum(widths[ord(each) - 32] for each in self.words) \
            * self.size / 1000


@dataclass
class Lane:
    """What is known of a lane while its figure is drawn: the colours of its
    part, and how far down its last arrow is."""
    colours: Colours
    last: float


@dataclass
class Figure:
    """One figure, in one theme. Each shape is drawn over those before it, the
    lanes under all of them, the arrows across under those, and a frame under
    all. title says what the figure shows, in a line, and description in a
    sentence, to whoever cannot see it."""
    theme: Theme
    title: str
    description: str
    _frames: list[str] = field(default_factory=list)
    _behind: list[str] = field(default_factory=list)
    _shapes: list[str] = field(default_factory=list)
    # What stands where, for the look at the whole: the parts, the stretches
    # of the arrows, the numbers, the words outside every part, and the edges
    # of the frames.
    _parts: list[Area] = field(default_factory=list)
    _lines: list[Area] = field(default_factory=list)
    _numbers: list[Area] = field(default_factory=list)
    _labels: list[tuple[str, Area]] = field(default_factory=list)
    _edges: list[Area] = field(default_factory=list)
    # The colours of each box, and the lanes, each by where it begins.
    _colours: dict[Area, Colours] = field(default_factory=dict)
    _lanes: dict[Area, Lane] = field(default_factory=dict)
    # How high the figure is: as far down as anything in it.
    _foot: float = 0

    def heading(self) -> None:
        """Draw the title, at the top."""
        self._line(2, TITLE, WIDTH - 4,
                   Run(self.title, self.theme.ink, TITLE, True))

    # The parts. Each gives back where it stands.

    def screen(self, y: float, height: float, name: str, what: str) -> Area:
        """Draw the part the user sees, across the figure, with its name and
        what it is at its top, and room for its tiles under them."""
        colours = self.theme.kinds["screen"]
        area = Area(2, y, WIDTH - 4, height)
        self._rect(area, colours.ground, colours.edge)
        self._line(area.x + PAD, y + 39, area.width - 2 * PAD,
                   Run(name, colours.words, NAME, True),
                   Run(what, colours.words))
        return area

    def tile(self, colours: Colours, screen: Area, x: float, y: float,
             width: float, height: float, *rows: str, titled: bool = False,
             quoted: int = 0) -> Area:
        """Draw what a screen holds, x and y from its corner, line under line:
        with a title as the first of them, or with the first of them, as many
        as quoted, behind the bar of a quotation."""
        area = Area(screen.x + x, screen.y + y, width, height)
        self._rect(area, colours.ground, colours.edge, corner=12)
        self._parts.append(area)
        baselines = list(_rows(area, len(rows)))
        if quoted:
            self._rect(Area(area.x + TILE_PAD, baselines[0] - SMALL + 2, 4,
                            quoted * LEADING - 4), self.theme.step, corner=2)
        for row, (at, words) in enumerate(zip(baselines, rows)):
            begins = area.x + TILE_PAD * (2 if row < quoted else 1)
            self._line(begins, at, area.right - TILE_PAD - begins,
                       Run(words, colours.words, bold=titled and row == 0))
        return area

    def box(self, kind: str, x: float, y: float, width: float, height: float,
            name: str, *lines: str, kept: str | None = None,
            aside: bool = False) -> Area:
        """Draw a part of kind: its name; lines, the first of which says what
        kind of thing it is; and kept, where its state is. A box that is one
        line high has all of them on it. aside is of a part outside the
        journey."""
        colours = self.theme.kinds[kind]
        area = Area(x, y, width, height)
        self._rect(area, colours.ground, colours.edge, dashed=aside)
        self._parts.append(area)
        self._colours[area] = colours
        rows = [[Run(name, colours.words, NAME, True)],
                *([Run(line, colours.words)] for line in lines)]
        if height < 2 * LEADING:
            rows = [[run for row in rows for run in row]]
        room = width - 2 * PAD
        baselines = _rows(area, len(rows) + (kept is not None))
        for row, at in zip(rows, baselines):
            self._line(x + PAD, at, room, *row)
        if kept is not None:
            at = next(baselines)
            self._store(x + PAD + 1, at - 19, colours.words)
            self._line(x + PAD + STORE, at, room - STORE,
                       Run(kept, colours.words))
        return area

    def frame(self, first: float, last: float, middle: float, name: str,
              *what: str, sides: tuple[float, float] = (2, WIDTH - 2)
              ) -> Area:
        """Draw a frame between sides round the parts that stand from first
        down to last, with its name and what it is on its upper edge, about
        middle."""
        (x, right), y = sides, first - OVER
        area = Area(x, y, right - x, last + UNDER - y)
        self._rect(area, self.theme.frame, self.theme.line, corner=20,
                   onto=self._frames)
        self._edges += [Area(x, y, area.width, 0),
                        Area(x, area.bottom, area.width, 0),
                        Area(x, y, 0, area.height),
                        Area(right, y, 0, area.height)]
        runs = (Run(name, self.theme.on, bold=True),
                *(Run(words, self.theme.on) for words in what))
        room = _width(runs)
        tab = Area(middle - room / 2 - PAD, y - 21, room + 2 * PAD, 42)
        self._rect(tab, self.theme.quiet, corner=21)
        self._parts.append(tab)
        self._line(middle, y + 9, room, *runs, anchor="middle")
        return area

    def lane(self, part: Area, at: float, width: float = LANE) -> Area:
        """Draw the lane of a box, in its colour, about at from its left edge,
        or, below 0, from its right, down to the last arrow across that begins
        or ends on it. Gives back where it begins."""
        x = at + (part.x if at >= 0 else part.right)
        area = Area(x - width / 2, part.bottom, width, 0)
        self._lanes[area] = Lane(self._colours[part], part.bottom)
        return area

    # What the parts do.

    def across(self, number: int, acts: Area, on: Area, y: float, *says: str,
               at: float) -> None:
        """Draw a step from acts to on, each a lane or a box, straight across,
        at y. Its number and what it does stand over it, from at on."""
        self._crossing(acts, on, y)
        high = max(2 * BADGE, len(says) * LEADING)
        middle = y - LIFT - high / 2
        self._number(number, at + BADGE, middle)
        self._says(at + 2 * BADGE + BESIDE, middle, says, self.theme.ink)

    def reply(self, lane: Area, to: Area, *says: str) -> None:
        """Draw what a step gives back, which is no step of its own and has no
        number: from the lane of what the step acted on, to the middle of
        what is then shown, with its words before it."""
        self._crossing(lane, to, to.middle)
        self._says(lane.x - BESIDE, to.middle, says, self.theme.ink,
                   before=True)

    def meanwhile(self, lane: Area, y: float, *says: str, at: float) -> None:
        """Draw what is so of the part of a lane while time runs on, about y,
        from at on."""
        self._says(at, y, says, self._lanes[lane].colours.words)

    def step(self, number: int, acts: Area, on: Area, at: float, *says: str,
             between: tuple[Area, Area] | None = None, before: bool = False,
             always: bool = True) -> None:
        """Draw a step from acts to on, straight, at at from the first edge of
        acts, or, below 0, from its last. Its number stands on it in the
        middle between acts and on, or between the two of between, which it
        passes, and what it does stands after the number, or before it. always
        is of a step that every such journey takes."""
        ends = _ends(acts, on, at)
        self._arrow(ends, self.theme.step, dashed=not always)
        self._numbered(number, ends, between or (acts, on), says, before)

    def steps_on_all(self, acts: Area, parts: Sequence[tuple[Area, float]],
                     steps: Sequence[tuple[int, float, Sequence[str]]]
                     ) -> Area:
        """Draw steps from acts, each its number, where it begins from the
        left of acts and what it does, of which each acts on all of parts: they
        end on one line, and from that an arrow drops to each part, at its
        place from the part's left. Gives back where the line is."""
        begins = [acts.x + at for _, at, _ in steps]
        drops = [(part.x + at, part) for part, at in parts]
        level = min(part.y for part, _ in parts) - DROP
        across = [*begins, *(x for x, _ in drops)]
        line = Area(min(across), level, max(across) - min(across), 0)
        colour = self.theme.step
        self._arrow(((line.x, level), (line.right, level)), colour,
                    headed=False)
        for x, part in drops:
            self._arrow(((x, level), (x, part.y)), colour)
        for x, (number, _, says) in zip(begins, steps):
            ends = ((x, acts.bottom), (x, level))
            self._arrow(ends, colour, headed=False)
            self._numbered(number, ends, (acts, line), says, before=False)
        return line

    def aside(self, acts: Area, on: Area, at: float, *says: str) -> None:
        """Draw what acts does to on outside the journey, in words beside the
        arrow."""
        ends = _ends(acts, on, at)
        self._arrow(ends, self.theme.line, dashed=True)
        (x, from_y), (_, to_y) = ends
        self._says(x + BADGE, (from_y + to_y) / 2, says, self.theme.quiet)

    def key(self, under: Area) -> None:
        """Draw what the marks mean that no word beside them says, at the
        figure's foot, under its last part."""
        quiet, x, y = self.theme.quiet, 2.0, under.bottom + 44
        self._arrow(((x, y), (x + 56, y)), self.theme.step, dashed=True)
        x = self._told(x + 68, y, "only when needed")
        self._rect(Area(x, y - 14, 44, 28), "none", self.theme.line,
                   corner=8, dashed=True)
        x = self._told(x + 56, y, "outside this journey")
        self._store(x, y - 10, quiet)
        self._told(x + STORE + 3, y, "its state")
        self._foot = y + SMALL

    def svg(self) -> str:
        """Return the figure as a file that stands alone. Raises NoRoom where
        anything in it stands on what it should not."""
        self._look()
        lanes: list[str] = []
        for area, lane in self._lanes.items():
            self._rect(replace(area, height=lane.last + TAIL - area.y),
                       lane.colours.edge, corner=2, onto=lanes)
        return "\n".join([
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" '
            f'height="{self._foot:g}" viewBox="0 0 {WIDTH} {self._foot:g}" '
            f'role="img" aria-labelledby="title description" '
            f'font-family="{FONT}">',
            f'<title id="title">{escape(self.title)}</title>',
            f'<desc id="description">{escape(self.description)}</desc>',
            *self._frames, *self._behind, *lanes, *self._shapes, "</svg>",
            ""])

    def _look(self) -> None:
        """Look at the whole: no arrow goes through a part, and no number and
        no label stands on a part, on another of them or, a label, on an
        arrow, a lane or a frame's edge."""
        for line in self._lines:
            if any(line.meets(part) for part in self._parts):
                raise NoRoom(f"an arrow at {line.x:g}, {line.y:g} goes "
                             "through a part")
        for at, number in enumerate(self._numbers):
            if any(number.meets(each) for each in
                   [*self._parts, *self._numbers[:at]]):
                raise NoRoom(f"a number at {number.x:g}, {number.y:g} stands "
                             "on something else")
        lanes = [replace(area, height=lane.last - area.y)
                 for area, lane in self._lanes.items()]
        for at, (words, label) in enumerate(self._labels):
            others = [other for _, other in self._labels[:at]]
            if label.x < 0 or label.right > WIDTH or any(
                    label.meets(each) for each in
                    [*self._parts, *self._numbers, *self._lines, *lanes,
                     *self._edges, *others]):
                raise NoRoom(f"{words!r} is wider than the room it has")

    # What the shapes are made of.

    def _crossing(self, acts: Area, on: Area, y: float) -> None:
        """Draw an arrow straight across, at y, and take each lane it begins
        or ends on down to there."""
        begins, tip = (acts.right, on.x) if on.x > acts.x else \
            (acts.x, on.right)
        for area, lane in self._lanes.items():
            if area in (acts, on):
                lane.last = y
        self._arrow(((begins, y), (tip, y)), self.theme.step,
                    onto=self._behind)

    def _numbered(self, number: int, ends: tuple[Point, Point],
                  between: tuple[Area, Area], says: Sequence[str],
                  before: bool) -> None:
        """Draw a step's number on its arrow, in the middle between two areas,
        or as near to it as leaves the arrow's head whole, and what the step
        does."""
        (from_x, from_y), (to_x, to_y) = ends
        across, down = _sign(to_x - from_x), _sign(to_y - from_y)
        one, other = between
        middle_x = _middle((one.x, one.right), (other.x, other.right))
        middle_y = _middle((one.y, one.bottom), (other.y, other.bottom))
        head = HEAD + BADGE + 3
        x = _before(middle_x, to_x, across, head) if across else to_x
        y = _before(middle_y, to_y, down, head) if down else to_y
        self._number(number, x, y)
        self._says(x - BADGE - BESIDE if before else x + BADGE + BESIDE, y,
                   says, self.theme.ink, before)

    def _number(self, number: int, x: float, y: float) -> None:
        """Draw a step's number about a point."""
        area = Area(x - BADGE, y - BADGE, 2 * BADGE, 2 * BADGE)
        self._rect(area, self.theme.step, corner=BADGE)
        self._numbers.append(area)
        self._line(x, y + 9, area.width,
                   Run(str(number), self.theme.on, bold=True),
                   anchor="middle")

    def _says(self, x: float, middle: float, says: Sequence[str],
              colour: str, before: bool = False) -> None:
        """Draw what an arrow does, line under line about middle, from x or up
        to it."""
        at = middle + 9 - (len(says) - 1) * LEADING // 2
        for row, words in enumerate(says):
            run, baseline = Run(words, colour), at + row * LEADING
            room = x if before else WIDTH - x
            self._line(x, baseline, room, run,
                       anchor="end" if before else "start")
            begins = x - run.width() - CLEAR if before else x
            self._labels.append((words, Area(
                begins, baseline - SMALL + 6, run.width() + CLEAR, SMALL)))

    def _told(self, x: float, y: float, words: str) -> float:
        """Draw words of the key, and return where what follows begins."""
        run = Run(words, self.theme.quiet)
        self._line(x, y + 9, WIDTH - x, run)
        return x + run.width() + SMALL

    def _line(self, x: float, y: float, room: float, *runs: Run,
              anchor: str = "start") -> None:
        """Draw runs on one line, in the room it has."""
        over = _width(runs) - room
        if over > 0.01:
            raise NoRoom(f"{' '.join(run.words for run in runs)!r} is "
                         f"{ceil(over)} units wider than its room")
        spans = "".join(
            f'<tspan font-size="{run.size}" fill="{run.colour}"'
            f'{_HEAVY if run.bold else ""}{_APART if at else ""}>'
            f'{escape(run.words)}</tspan>' for at, run in enumerate(runs))
        self._shapes.append(f'<text x="{x:g}" y="{y:g}" '
                            f'text-anchor="{anchor}">{spans}</text>')

    def _rect(self, area: Area, ground: str, edge: str = "none",
              corner: int = 14, dashed: bool = False,
              onto: list[str] | None = None) -> None:
        """Draw a rectangle, onto the shapes or onto another list of them."""
        self._foot = max(self._foot, area.bottom + 2)
        (self._shapes if onto is None else onto).append(
            f'<rect x="{area.x:g}" y="{area.y:g}" width="{area.width:g}" '
            f'height="{area.height:g}" rx="{corner}" fill="{ground}" '
            f'stroke="{edge}" stroke-width="2"{_dashes(dashed)}/>')

    def _arrow(self, ends: tuple[Point, Point], colour: str,
               headed: bool = True, dashed: bool = False,
               onto: list[str] | None = None) -> None:
        """Draw a line across or down, onto the shapes or onto another list of
        them, with a head at its end, or with none where it joins another,
        whose corner it then fills."""
        shapes = self._shapes if onto is None else onto
        (from_x, from_y), (x, y) = ends
        across, down = _sign(x - from_x), _sign(y - from_y)
        base_x, base_y = (x - across * HEAD, y - down * HEAD) if headed \
            else (x, y)
        self._lines.append(Area(min(from_x, x), min(from_y, y),
                                abs(x - from_x), abs(y - from_y)))
        shapes.append(
            f'<path d="M{from_x:g},{from_y:g} L{base_x:g},{base_y:g}" '
            f'fill="none" stroke="{colour}" stroke-width="3"'
            f'{"" if headed else _SQUARE}{_dashes(dashed)}/>')
        if headed:
            shapes.append(
                f'<path d="M{x:g},{y:g} '
                f'L{base_x - down * SPREAD:g},{base_y - across * SPREAD:g} '
                f'L{base_x + down * SPREAD:g},{base_y + across * SPREAD:g} '
                f'z" fill="{colour}"/>')

    def _store(self, x: float, y: float, colour: str) -> None:
        """Draw the mark of a store."""
        self._shapes.append(
            f'<path d="M{x:g},{y + 4:g} v12 a8,4 0 0 0 16,0 v-12 '
            f'a8,4 0 0 0 -16,0 a8,4 0 0 0 16,0" fill="none" '
            f'stroke="{colour}" stroke-width="2"/>')


def _dashes(dashed: bool) -> str:
    return _DASHED if dashed else ""


def _sign(number: float) -> int:
    return (number > 0) - (number < 0)


def _width(runs: Sequence[Run]) -> float:
    """How wide runs are on one line."""
    return sum(run.width() for run in runs) + BETWEEN * (len(runs) - 1)


def _rows(area: Area, many: int) -> Iterator[float]:
    """The baselines of many lines of text in the middle of area. Raises
    NoRoom where they are higher than it."""
    if many * LEADING > area.height:
        raise NoRoom(f"{many} lines are higher than the part at {area.x:g}, "
                     f"{area.y:g}")
    first = area.y + (area.height - many * LEADING) // 2 + SMALL
    return iter([first + row * LEADING for row in range(many)])


def _ends(acts: Area, on: Area, at: float) -> tuple[Point, Point]:
    """Where a straight arrow leaves acts and reaches on, at at from the first
    edge of acts, or, below 0, from its last. Raises NoRoom where it would
    miss on."""
    x = at + (acts.x if at >= 0 else acts.right)
    y = at + (acts.y if at >= 0 else acts.bottom)
    if on.y >= acts.bottom or on.bottom <= acts.y:
        falls = on.y >= acts.bottom
        ends = ((x, acts.bottom if falls else acts.y),
                (x, on.y if falls else on.bottom))
        hits = on.x <= x <= on.right
    else:
        follows = on.x >= acts.right
        ends = ((acts.right if follows else acts.x, y),
                (on.x if follows else on.right, y))
        hits = on.y <= y <= on.bottom
    if not hits:
        raise NoRoom(f"an arrow from {ends[0]} misses the part it acts on")
    return ends


def _middle(one: tuple[float, float], other: tuple[float, float]) -> float:
    """The middle of the gap between two stretches of one line."""
    first, second = sorted((one, other))
    return (first[1] + second[0]) / 2


def _before(middle: float, tip: float, way: int, head: float) -> float:
    """middle, or, where that is nearer than head to the tip of an arrow that
    goes way, as far from the tip as that."""
    return min(middle * way, tip * way - head) * way
