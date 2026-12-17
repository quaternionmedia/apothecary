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
printer is given whole and the router cuts from one piece of stock. Joined, a tab
stands between each badge and its neighbour: thin and narrow, at the bottom of the
plates, printed with them and snapped or cut after. A tab's ink is the strip between
the two badges' middles, less each plate drawn in by ``BITE``: it reaches that far into
each plate and no farther, so it never fills a hanging hole. Neighbours are each badge
and the next along a row, in a grid also the one below, and when placed each and the
next in the list; ``pairs`` names them outright instead.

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
from .scad import flat, number

Point = Tuple[float, float]
Lay = Literal["row", "grid", "placed"]

# How far a tab reaches into each plate it joins, mm.
BITE = 1.0


def laid(
    sizes: Sequence[Point], lay: str = "row", columns: int = 3, gap: float = 4.0
) -> List[Point]:
    """Where each of several boxes (wide, high) stands, by its middle, with the middle of
    them all at (0, 0): in a row along X, or a grid of ``columns`` filled as a page is
    read, each column as wide as its widest box and each row as high as its highest,
    ``gap`` between. ``placed``, every one is at (0, 0): its own place is all it has."""
    count = len(sizes)
    if lay == "placed" or not count:
        return [(0.0, 0.0)] * count
    across = count if lay == "row" else max(1, min(columns, count))
    down = math.ceil(count / across)
    wide = [max(sizes[i][0] for i in range(c, count, across)) for c in range(across)]
    high = [max(s[1] for s in sizes[r * across : (r + 1) * across]) for r in range(down)]
    whole_x = sum(wide) + gap * (across - 1)
    whole_y = sum(high) + gap * (down - 1)
    found: List[Point] = []
    for i in range(count):
        r, c = divmod(i, across)
        x = sum(wide[:c]) + gap * c + wide[c] / 2 - whole_x / 2
        y = whole_y / 2 - (sum(high[:r]) + gap * r + high[r] / 2)
        found.append((round(x, 4), round(y, 4)))
    return found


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
    joined: bool = Field(False, description="A tab between each badge and its neighbour")
    tab_width: float = Field(2.0, gt=0)
    tab_thickness: float = Field(0.6, gt=0)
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
        base = laid([s.box() for s in self.badges], self.lay, self.columns, self.gap)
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
        """The pairs of badges a tab stands between; none for a batch."""
        if not self.joined:
            return []
        if self.pairs is not None:
            return [tuple(sorted(pair)) for pair in self.pairs]
        return neighbours(len(self.badges), self.lay, self.columns)

    def tab(self, a: int, b: int) -> Ink:
        """The tab between badges ``a`` and ``b``: the strip between their middles, less
        each plate drawn in by ``BITE``. No ink where the two plates run together."""
        places = self.places()
        (ax, ay), (bx, by) = places[a], places[b]
        length = math.hypot(bx - ax, by - ay)
        if not length:
            return Ink()
        nx, ny = -(by - ay) / length * self.tab_width / 2, (bx - ax) / length * self.tab_width / 2
        strip = Ink(
            [[(ax - nx, ay - ny), (bx - nx, by - ny), (bx + nx, by + ny), (ax + nx, ay + ny)]]
        )
        return strip.less(self.plate(a).inset(BITE)).less(self.plate(b).inset(BITE))

    def tabs(self) -> Ink:
        """Every tab, as one."""
        ink = Ink()
        for a, b in self.joins():
            ink = ink.also(self.tab(a, b))
        return ink

    # -- the set in its own frame -------------------------------------------------------

    def box(self) -> Box:
        """The box round every plate and tab, about the middle of the layout."""
        box = self.plates().also(self.tabs()).box()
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
        thick = max((s.badge.plate.thickness for s in self.badges), default=0.0)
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
    ):
        """What is wrong with the set as drawn (``apothecary/badges/problems.py``)."""
        from .problems import set_problems

        return set_problems(self, nozzle=nozzle, tool=tool, bed=bed)


class SetScad(OpenSCADObject):
    """A set's SCAD, generated: each badge's own SCAD where it stands, and the tabs."""

    set: BadgeSet

    def render(self) -> str:
        made = self.set
        ox, oy = made.origin
        lines = [
            self._comment().rstrip("\n"),
            "// Several badges, generated from their numbers (apothecary/badges): each badge",
            "// where it stands, turned about its own middle"
            + (", and a tab between neighbours." if made.joined else "."),
        ]
        body: List[str] = []
        for stood, (x, y) in zip(made.badges, made.stands(), strict=True):
            cx, cy = stood.badge.middle
            body.append(
                f"translate([{number(x)}, {number(y)}, 0]) rotate([0, 0, {number(stood.turn)}])"
            )
            body.append(f"translate([{number(-cx)}, {number(-cy)}, 0]) {{")
            body.extend(f"  {line}" for line in stood.badge.geometry().render().splitlines())
            body.append("}")
        tabs = made.tabs()
        if tabs:
            body.append("// The tabs: thin, at the bottom, a little way into each plate.")
            body.append(f"translate([{number(ox)}, {number(oy)}, 0])")
            body.append(f"linear_extrude(height = {number(made.tab_thickness)})")
            body.append(flat(tabs, "  "))
        if made.joined:
            lines.append("union() {")
            lines.extend(f"  {line}" for line in body)
            lines.append("}")
        else:
            lines.extend(body)
        return "\n".join(line for line in lines if line)
