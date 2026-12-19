"""Several badges as one thing to make: a batch of separate badges laid out for one job,
or badges joined into one piece by tabs.

A set is badges (``apothecary/badges/badge.py``), each whole: its own plate, marks and
depth. ``lay`` says how they stand: in a ``row`` along X, in a ``grid`` of ``columns``
read as a page is, the top row first, or ``placed``, each where its ``at`` says.
``gap`` is what is left between one badge's box and the next. Each badge's ``at`` moves
it from where the layout puts it, so in a row or a grid it is a nudge and when placed
it is the place itself; ``turn`` turns a badge about its own middle. Nothing a person
designing a set would want to move is fixed here.

A batch is the badges alone, a gap between them: separate solids in one file, which a
printer is given whole and the router cuts from one piece of stock. Joined, the badges
are one piece, and ``join`` says by what:

- ``tabs``: a tab between each badge and its neighbour, thin and narrow, at the bottom
  of the plates, printed with them and snapped or cut after.
- ``bars``: a bar between neighbours as thick as the thinner of the two plates, so the
  piece stays one: a banner, a chain.
- ``overlap``: nothing between them. The layout stands each badge ``overlap`` into the
  next, and their plates run together.
- ``runner``: a strip below each row with a stub up to each badge, as parts on a sprue.

A tab's or a bar's ink is the strip between the two badges' middles, less each plate
drawn in by ``BITE``: it reaches that far into each plate and no farther, so it never
fills a hanging hole. Neighbours are each badge and the next along a row, in a grid also
the one below, and when placed each and the next in the list; ``pairs`` names them
outright instead. A joined piece is drawn as every plate and join as one, less every
badge's ink and hanging hole, so what one badge has engraved where two plates overlap is
not filled by the other.

The set's frame is its own box: the box round every plate and tab, its front-left
corner at (0, 0, 0). Marks on one shared plate are not a set: that is one ``Badge`` with
several marks, which ``laid`` places the same way.
"""

from __future__ import annotations

import math
from typing import List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, Field, model_validator

from apothecary.core import OpenSCADObject
from apothecary.models import BoundingBox3D, Vector3D

from .badge import Badge
from .ink import Box, Ink
from .scad import OVER, flat, number

Point = Tuple[float, float]
Lay = Literal["row", "grid", "placed"]
Join = Literal["tabs", "bars", "overlap", "runner"]

# How far a tab reaches into each plate it joins, mm.
BITE = 1.0


def laid(
    sizes: Sequence[Point],
    lay: str = "row",
    columns: int = 3,
    gap: float = 4.0,
    between_rows: Optional[float] = None,
) -> List[Point]:
    """Where each of several boxes (wide, high) stands, by its middle, with the middle of
    them all at (0, 0): in a row along X, or a grid of ``columns`` filled as a page is
    read, each column as wide as its widest box and each row as high as its highest,
    ``gap`` between, and ``between_rows`` between one row and the next where that is
    other than the gap. ``placed``, every one is at (0, 0): its own place is all it has."""
    count = len(sizes)
    if lay == "placed" or not count:
        return [(0.0, 0.0)] * count
    rise = gap if between_rows is None else between_rows
    across = count if lay == "row" else max(1, min(columns, count))
    down = math.ceil(count / across)
    wide = [max(sizes[i][0] for i in range(c, count, across)) for c in range(across)]
    high = [max(s[1] for s in sizes[r * across : (r + 1) * across]) for r in range(down)]
    whole_x = sum(wide) + gap * (across - 1)
    whole_y = sum(high) + rise * (down - 1)
    found: List[Point] = []
    for i in range(count):
        r, c = divmod(i, across)
        x = sum(wide[:c]) + gap * c + wide[c] / 2 - whole_x / 2
        y = whole_y / 2 - (sum(high[:r]) + rise * r + high[r] / 2)
        found.append((round(x, 4), round(y, 4)))
    return found


def ringed(
    sizes: Sequence[Point],
    radius: float = 0.0,
    gap: float = 4.0,
    start: float = 90.0,
    centre: bool = True,
    face: str = "outward",
) -> Tuple[List[Point], List[float], float]:
    """Several boxes (wide, high) round a circle, by their middles about (0, 0): with
    ``centre``, the first in the middle and the rest round it, else all round. The first
    round the circle stands at ``start`` degrees (90 is the top), the rest clockwise and
    evenly apart, as a word is read round a coin. Each is turned to ``face``: ``outward``,
    its top away from the middle; ``inward``, toward it; ``upright``, not turned.

    ``radius`` 0 is the least that holds them: the boxes round it ``gap`` apart, and each
    clear of the middle box by the gap in its own direction, as far as the middle box
    reaches that way, so a long word in the middle leaves room above and below it. Each
    place, each turn in degrees, and the radius."""
    count = len(sizes)
    if not count:
        return [], [], 0.0
    middle = sizes[0] if centre else None
    around = list(sizes[1:] if centre else sizes)
    if not around:
        return [(0.0, 0.0)], [0.0], 0.0
    reach = max(max(w, h) for w, h in around)
    if radius <= 0:
        n = len(around)
        spaced = (reach + gap) / (2 * math.sin(math.pi / n)) if n > 1 else 0.0
        clear = 0.0
        if middle:
            for i in range(n):
                a = math.radians(start - 360.0 * i / n)
                towards = abs(math.cos(a)) * middle[0] / 2 + abs(math.sin(a)) * middle[1] / 2
                clear = max(clear, towards + reach / 2 + gap)
        radius = round(max(spaced, clear, reach / 2 + gap), 4)
    places: List[Point] = [(0.0, 0.0)] if middle else []
    turns: List[float] = [0.0] if middle else []
    for i in range(len(around)):
        angle = start - 360.0 * i / len(around)
        a = math.radians(angle)
        places.append((round(radius * math.cos(a), 4), round(radius * math.sin(a), 4)))
        turned = {"outward": angle - 90.0, "inward": angle + 90.0}.get(face, 0.0)
        turns.append(round(turned % 360.0, 4))
    return places, turns, radius


def neighbours(count: int, lay: str = "row", columns: int = 3) -> List[Tuple[int, int]]:
    """The pairs a tab joins: each and the next along a row, in a grid also each and the
    one below it, and when placed each and the next in the list."""
    if lay != "grid":
        return [(i, i + 1) for i in range(count - 1)]
    across = max(1, min(columns, count))
    pairs = [(i, i + 1) for i in range(count - 1) if (i + 1) % across]
    return sorted([*pairs, *((i, i + across) for i in range(count - across))])


class Stood(BaseModel):
    """One badge of a set: the badge, how far it is moved from where the layout puts it,
    and how far it is turned about its own middle."""

    badge: Badge
    at: Point = Field((0.0, 0.0), description="Moved this far from where the layout puts it")
    turn: float = Field(0.0, description="Turned about its own middle, anticlockwise, degrees")

    def box(self) -> Point:
        """How wide and how high the badge stands once turned."""
        x0, y0, x1, y1 = self.badge.plate.outline().turned(self.turn).box()
        return (x1 - x0, y1 - y0)


class BadgeSet(BaseModel):
    """Badges for one job: a batch, or joined by tabs."""

    badges: List[Stood] = Field(default_factory=list)
    lay: Lay = "row"
    columns: int = Field(3, ge=1)
    gap: float = Field(
        4.0, description="Between one badge's box and the next; less than 0 overlaps them"
    )
    joined: bool = Field(False, description="One piece, by what ``join`` says")
    join: Join = "tabs"
    tab_width: float = Field(2.0, gt=0)
    tab_thickness: float = Field(0.6, gt=0)
    bar_width: float = Field(6.0, gt=0)
    overlap: float = Field(6.0, gt=0, description="How far each plate stands into the next")
    runner_width: float = Field(4.0, gt=0)
    runner_off: float = Field(4.0, gt=0, description="How far the runner stands off the plates")
    stub_width: float = Field(3.0, gt=0)
    pairs: Optional[List[Tuple[int, int]]] = Field(
        None,
        description="The badges a tab joins, by their places in the list; the layout's own neighbours where left out",
    )

    @model_validator(mode="after")
    def _pairs_name_badges_it_has(self) -> "BadgeSet":
        for a, b in self.pairs or []:
            if a == b or not (0 <= a < len(self.badges) and 0 <= b < len(self.badges)):
                raise ValueError(
                    f"a tab between badges {a + 1} and {b + 1}: a set of {len(self.badges)} "
                    "joins two different badges it has"
                )
        return self

    # -- where each badge stands, about the middle of the layout ------------------------

    def places(self) -> List[Point]:
        """Each badge's middle: where the layout puts it, moved by its own ``at``."""
        gap = -self.overlap if self.joined and self.join == "overlap" else self.gap
        # A runner lies below its row: the next row stands clear of it by the gap.
        rise = (
            gap + self.runner_off + self.runner_width
            if self.joined and self.join == "runner"
            else None
        )
        base = laid([s.box() for s in self.badges], self.lay, self.columns, gap, rise)
        return [(x + s.at[0], y + s.at[1]) for (x, y), s in zip(base, self.badges, strict=True)]

    def _stood(self, ink: Ink, i: int, place: Point) -> Ink:
        return ink.turned(self.badges[i].turn).moved(*place)

    def plate(self, i: int) -> Ink:
        """Badge ``i``'s plate edge where it stands."""
        return self._stood(self.badges[i].badge.plate.outline(), i, self.places()[i])

    def plates(self) -> Ink:
        """Every plate's edge where it stands, as one."""
        ink = Ink()
        for i in range(len(self.badges)):
            ink = ink.also(self.plate(i))
        return ink

    def joins(self) -> List[Tuple[int, int]]:
        """The pairs of badges a tab or a bar stands between; none for a batch, for
        plates that overlap and for a runner."""
        if not self.joined or self.join not in ("tabs", "bars"):
            return []
        if self.pairs is not None:
            return [tuple(sorted(pair)) for pair in self.pairs]
        return neighbours(len(self.badges), self.lay, self.columns)

    def _strip(self, a: int, b: int, width: float) -> Ink:
        """What stands between badges ``a`` and ``b``, ``width`` wide: the strip between
        their middles, less each plate drawn in by ``BITE``. No ink where the two plates
        run together."""
        places = self.places()
        (ax, ay), (bx, by) = places[a], places[b]
        length = math.hypot(bx - ax, by - ay)
        if not length:
            return Ink()
        nx, ny = -(by - ay) / length * width / 2, (bx - ax) / length * width / 2
        strip = Ink(
            [[(ax - nx, ay - ny), (bx - nx, by - ny), (bx + nx, by + ny), (ax + nx, ay + ny)]]
        )
        return strip.less(self.plate(a).inset(BITE)).less(self.plate(b).inset(BITE))

    def tab(self, a: int, b: int) -> Ink:
        """The tab between badges ``a`` and ``b``."""
        return self._strip(a, b, self.tab_width)

    def tabs(self) -> Ink:
        """Every tab, as one; no ink unless the join is tabs."""
        ink = Ink()
        if self.joined and self.join == "tabs":
            for a, b in self.joins():
                ink = ink.also(self.tab(a, b))
        return ink

    def rows(self) -> List[List[int]]:
        """The badges row by row, by their places in the list: one row, or a grid's."""
        count = len(self.badges)
        if self.lay != "grid":
            return [list(range(count))] if count else []
        across = max(1, min(self.columns, count))
        return [list(range(r, min(r + across, count))) for r in range(0, count, across)]

    def runner(self) -> Ink:
        """The runner: a strip below each row, ``runner_off`` clear of the plates, and a
        stub from it up to each badge, ``BITE`` into its plate. No ink unless the join is
        a runner."""
        ink = Ink()
        if not (self.joined and self.join == "runner"):
            return ink
        places = self.places()
        for row in self.rows():
            boxes = [self.plate(i).box() for i in row]
            top = min(box[1] for box in boxes) - self.runner_off
            low = top - self.runner_width
            x0, x1 = min(box[0] for box in boxes), max(box[2] for box in boxes)
            ink = ink.also(Ink([[(x0, low), (x1, low), (x1, top), (x0, top)]]))
            for i in row:
                cx, cy = places[i]
                half = self.stub_width / 2
                stub = Ink([[(cx - half, low), (cx + half, low), (cx + half, cy), (cx - half, cy)]])
                ink = ink.also(stub.less(self.plate(i).inset(BITE)))
        return ink

    def joining(self) -> List[Tuple[Ink, float]]:
        """Every join of the piece as ink and how thick it stands: the tabs at their own
        thickness, a bar as thick as the thinner of its two plates, the runner as thick
        as the thinnest plate. Nothing for a batch or for plates that overlap."""
        if not self.joined:
            return []
        thick = [s.badge.plate.thickness for s in self.badges]
        if self.join == "tabs":
            return [(self.tabs(), self.tab_thickness)] if self.tabs() else []
        if self.join == "bars":
            bars = [
                (self._strip(a, b, self.bar_width), min(thick[a], thick[b]))
                for a, b in self.joins()
            ]
            return [(ink, t) for ink, t in bars if ink]
        if self.join == "runner":
            return [(self.runner(), min(thick))] if self.runner() else []
        return []

    def joined_ink(self) -> Ink:
        """Every join's ink, as one."""
        ink = Ink()
        for part, _ in self.joining():
            ink = ink.also(part)
        return ink

    def edge(self) -> Ink:
        """The piece's edge as the router goes round it: every plate, and every join that
        is as thick as a plate. Tabs are not of it: the cut rises over them."""
        ink = self.plates()
        if self.joined and self.join != "tabs":
            ink = ink.also(self.joined_ink())
        return ink

    # -- the set in its own frame -------------------------------------------------------

    def box(self) -> Box:
        """The box round every plate and tab, about the middle of the layout."""
        box = self.plates().also(self.joined_ink()).box()
        return box or (0.0, 0.0, 0.0, 0.0)

    @property
    def origin(self) -> Point:
        """Where the middle of the layout is in the set's frame: its box's front-left
        corner is (0, 0)."""
        x0, y0, _, _ = self.box()
        return (-x0, -y0)

    def stands(self) -> List[Point]:
        """Each badge's middle in the set's frame."""
        ox, oy = self.origin
        return [(round(x + ox, 4), round(y + oy, 4)) for x, y in self.places()]

    def bounds(self) -> BoundingBox3D:
        x0, y0, x1, y1 = self.box()
        # As high as the highest badge: a dome or raised marks stand over its plate.
        thick = max((s.badge.bounds().max_point.z for s in self.badges), default=0.0)
        return BoundingBox3D(
            min_point=Vector3D(x=0.0, y=0.0, z=0.0),
            max_point=Vector3D(x=round(x1 - x0, 4), y=round(y1 - y0, 4), z=thick),
        )

    def geometry(self) -> OpenSCADObject:
        """The set as an OpenSCAD object."""
        return SetScad(set=self)

    def problems(
        self,
        nozzle: Optional[float] = None,
        tool: Optional[float] = None,
        bed: Optional[Point] = None,
        rules: Optional[Sequence[dict]] = None,
    ):
        """What is wrong with the set as drawn (``apothecary/badges/problems.py``)."""
        from .problems import set_problems

        return set_problems(self, nozzle=nozzle, tool=tool, bed=bed, rules=rules)


class SetScad(OpenSCADObject):
    """A set's SCAD, generated. A batch is each badge's own SCAD where it stands. A
    joined piece is every plate and join as one, less every badge's ink and hole."""

    set: BadgeSet

    def render(self) -> str:
        made = self.set
        lines = [
            self._comment().rstrip("\n"),
            "// Several badges, generated from their numbers (apothecary/badges): each badge",
            "// where it stands, turned about its own middle"
            + (f", joined as one piece ({made.join})." if made.joined else "."),
        ]
        lines.extend(self._joined() if made.joined else self._batch())
        return "\n".join(line for line in lines if line)

    def _stand(self, i: int) -> str:
        x, y = self.set.stands()[i]
        turn = number(self.set.badges[i].turn)
        return f"translate([{number(x)}, {number(y)}, 0]) rotate([0, 0, {turn}])"

    def _batch(self) -> List[str]:
        body: List[str] = []
        for i, stood in enumerate(self.set.badges):
            cx, cy = stood.badge.middle
            body.append(self._stand(i))
            body.append(f"translate([{number(-cx)}, {number(-cy)}, 0]) {{")
            body.extend(f"  {line}" for line in stood.badge.geometry().render().splitlines())
            body.append("}")
        return body

    def _joined(self) -> List[str]:
        made = self.set
        ox, oy = made.origin
        top = max((s.badge.plate.thickness for s in made.badges), default=0.0)
        body = ["difference() {", "  union() {"]
        for i, stood in enumerate(made.badges):
            body.append(f"    {self._stand(i)}")
            body.append(f"    linear_extrude(height = {number(stood.badge.plate.thickness)})")
            body.append(flat(stood.badge.plate.outline(), "      "))
        for ink, thick in made.joining():
            body.append(f"    // A join, {number(thick)} thick.")
            body.append(f"    translate([{number(ox)}, {number(oy)}, 0])")
            body.append(f"    linear_extrude(height = {number(thick)})")
            body.append(flat(ink, "      "))
        body.append("  }")
        for i, stood in enumerate(made.badges):
            badge = stood.badge
            ink, hole = badge.engraved(), badge.plate.hole()
            if ink:
                floor = badge.plate.thickness - badge.depth
                body.append(
                    f"  // Badge {i + 1}'s ink, engraved {number(badge.depth)} into its top."
                )
                body.append(f"  {self._stand(i)} translate([0, 0, {number(floor)}])")
                body.append(f"  linear_extrude(height = {number(top - floor + OVER)})")
                body.append(flat(ink, "    "))
            if hole:
                body.append(f"  {self._stand(i)} translate([0, 0, {number(-OVER)}])")
                body.append(f"  linear_extrude(height = {number(top + 2 * OVER)})")
                body.append(flat(hole, "    "))
        body.append("}")
        return body
