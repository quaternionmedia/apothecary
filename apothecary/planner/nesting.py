"""Cut pieces nested onto sheets, outline against outline.

Each cut piece has an outline: the circle or the rectangle its part's cuts cut it round
(``reading.Shape``). The tool cuts a kerf its own width outside the outline. Two pieces
are laid so that the plan's ``gap`` of sheet stands between their kerfs, and a kerf
stands the plan's ``margin`` in from the sheet's edge.

A piece is placed where it touches what is already laid, as far left as it goes and
then as far forward. Where it may stand is worked out from the outlines themselves: for
two convex outlines, the places one cannot stand beside the other are the outline of
their difference (the no-fit polygon). So round pieces settle into the hollows between
round pieces, which squares round them would not allow. A circle is laid as a polygon
that holds it, so two round pieces are never nearer than asked.

Settling into hollows is not always the closer way: on a sheet that holds an exact
number of rows, straight rows hold more. So the pieces are laid twice, once by their
outlines and once by the squares round them, and the laying that leaves fewer pieces
over, uses fewer sheets, and then reaches less far across them is kept.

The largest pieces are placed first, each on the first sheet of its thickness with room
for it. A piece is turned a quarter only on a sheet with no grain. Pieces made either
way are not placed: which way each goes is not settled here.

Clipper (``pyclipper``) joins and cuts the polygons, in whole numbers: ``SCALE`` of them
to a millimetre.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pyclipper
from pydantic import BaseModel

from ..projects.parts.skeleton import ROOT
from .models import Plan
from .reading import SAME, Held, Problem, Shape, held, mm

SCALE = 1000
# The sides of the polygon a circle is laid as.
SIDES = 48
# An offcut is said when it is at least this much each way.
KEEP = 20.0

Point = Tuple[int, int]
Polygon = List[Point]


class Placed(BaseModel):
    """One piece where it lies on a sheet: its middle from the sheet's front-left corner."""

    piece: int
    name: str
    x: float
    y: float
    turned: bool = False
    # Its outline as it lies, and the end mill that cuts it round.
    round: bool
    w: float
    h: float
    tool: float


class Offcut(BaseModel):
    """A rectangle of sheet no cut reaches, its front-left corner at (x0, y0)."""

    x0: float
    y0: float
    x: float
    y: float


class Nested(BaseModel):
    """One sheet with the pieces laid on it."""

    # The sheet by its place in the plan's sheets, and which of its ``count`` this is, from 1.
    sheet: int
    number: int
    x: float
    y: float
    thickness: float
    material: str
    placed: List[Placed] = []
    # The share of the sheet the pieces cover.
    used: float = 0.0
    offcuts: List[Offcut] = []


class LeftOver(BaseModel):
    """Pieces no sheet of their thickness had room left for."""

    piece: int
    name: str
    count: int


class Nest(BaseModel):
    """A plan's cut pieces on its sheets."""

    name: str
    # Each sheet a piece lies on, in the plan's order. A sheet nothing lies on is left out.
    sheets: List[Nested]
    # How many sheets of the plan nothing lies on.
    untouched: int
    left_over: List[LeftOver]
    # How many pieces are made either way, and so not placed.
    unsettled: int
    problems: List[Problem]


# --- outlines as polygons --------------------------------------------------------------


def _ring(shape: Shape, grow: float, turned: bool = False) -> Polygon:
    """``shape`` grown by ``grow`` on every side, about its middle, as a convex polygon
    going round anticlockwise. A circle's polygon holds the circle: its sides touch it."""
    if shape.round:
        radius = (shape.x / 2 + grow) / math.cos(math.pi / SIDES)
        return [
            (
                round(radius * math.cos(2 * math.pi * k / SIDES) * SCALE),
                round(radius * math.sin(2 * math.pi * k / SIDES) * SCALE),
            )
            for k in range(SIDES)
        ]
    w, h = (shape.y, shape.x) if turned else (shape.x, shape.y)
    half_w, half_h = round((w / 2 + grow) * SCALE), round((h / 2 + grow) * SCALE)
    return [(-half_w, -half_h), (half_w, -half_h), (half_w, half_h), (-half_w, half_h)]


def _hull(points: List[Point]) -> Polygon:
    """The convex polygon round ``points``, anticlockwise (Andrew's monotone chain)."""
    points = sorted(set(points))
    if len(points) < 3:
        return points

    def half(run: List[Point]) -> List[Point]:
        out: List[Point] = []
        for p in run:
            while (
                len(out) >= 2
                and (
                    (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                    - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])
                )
                <= 0
            ):
                out.pop()
            out.append(p)
        return out[:-1]

    return half(points) + half(points[::-1])


def no_fit(still: Polygon, moving: Polygon) -> Polygon:
    """Where ``moving``'s middle cannot stand while ``still`` stands with its middle at
    the origin: every difference of a point of one and a point of the other, which for
    two convex polygons is the polygon round the differences of their corners. On its
    edge the two touch."""
    return _hull([(a[0] - b[0], a[1] - b[1]) for a in still for b in moving])


# --- placing ---------------------------------------------------------------------------


class _Laid:
    """A piece laid on a sheet, as the placing reads it."""

    def __init__(self, key: tuple, ring: Polygon, x: int, y: int):
        self.key, self.ring, self.x, self.y = key, ring, x, y


def _where(reach: Tuple[int, int, int, int], forbidden: List[Polygon]) -> Optional[Point]:
    """The place a piece's middle goes: inside ``reach`` (x0, y0, x1, y1), in none of
    the ``forbidden`` polygons, as far left as there is and then as far forward. None
    where there is no such place."""
    x0, y0, x1, y1 = reach
    if x1 < x0 or y1 < y0:
        return None
    if not forbidden:
        return (x0, y0)
    if x1 == x0 or y1 == y0:
        # No room to move one way: the places left are along a line, or one point.
        ends = {(x0, y0), (x1, y1)}
        for polygon in forbidden:
            for a, b in zip(polygon, polygon[1:] + polygon[:1], strict=True):
                ends.update(_crossing(a, b, (x0, y0), (x1, y1)))
        free = [p for p in ends if all(pyclipper.PointInPolygon(p, f) != 1 for f in forbidden)]
        return min(free) if free else None
    clipper = pyclipper.Pyclipper()
    clipper.AddPath([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], pyclipper.PT_SUBJECT, True)
    clipper.AddPaths(forbidden, pyclipper.PT_CLIP, True)
    free = clipper.Execute(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    corners = [tuple(p) for path in free for p in path]
    return min(corners) if corners else None


def _crossing(a: Point, b: Point, c: Point, d: Point) -> List[Point]:
    """Where the edge a-b crosses the line c-d, which runs along X or along Y."""
    if c[0] == d[0]:  # along Y, at x = c[0]
        if a[0] == b[0] or not min(a[0], b[0]) <= c[0] <= max(a[0], b[0]):
            return []
        y = a[1] + (b[1] - a[1]) * (c[0] - a[0]) / (b[0] - a[0])
        return [(c[0], round(y))] if min(c[1], d[1]) <= y <= max(c[1], d[1]) else []
    if a[1] == b[1] or not min(a[1], b[1]) <= c[1] <= max(a[1], b[1]):
        return []
    x = a[0] + (b[0] - a[0]) * (c[1] - a[1]) / (b[1] - a[1])
    return [(round(x), c[1])] if min(c[0], d[0]) <= x <= max(c[0], d[0]) else []


def _area(shape: Shape) -> float:
    return math.pi * shape.x**2 / 4 if shape.round else shape.x * shape.y


def _offcuts(sheet: Nested) -> List[Offcut]:
    """The rectangles of ``sheet`` no kerf reaches: all of it to the right of the
    pieces, and what is behind them. Each at least ``KEEP`` both ways."""
    right = max(p.x + p.w / 2 + p.tool for p in sheet.placed)
    back = max(p.y + p.h / 2 + p.tool for p in sheet.placed)
    found = [
        Offcut(x0=right, y0=0.0, x=sheet.x - right, y=sheet.y),
        Offcut(x0=0.0, y0=back, x=right, y=sheet.y - back),
    ]
    return [
        Offcut(x0=round(o.x0, 2), y0=round(o.y0, 2), x=round(o.x, 2), y=round(o.y, 2))
        for o in found
        if o.x >= KEEP and o.y >= KEEP
    ]


def nest(plan: Plan, found: Optional[Held] = None, root: Path = ROOT) -> Nest:
    """``plan``'s cut pieces laid on its sheets. ``found`` is the plan as read, read
    here where none is given. A piece no sheet has room for is left over and said. Laid
    by outlines and by the squares round them, and the closer of the two kept."""
    found = found or held(plan, root)
    return min((lay(plan, found, squares) for squares in (False, True)), key=_reach)


def _reach(nested: Nest) -> Tuple[int, int, float]:
    """How close a laying is, the least the closest: the pieces left over, the sheets
    used, and how far across those sheets the kerfs reach."""
    return (
        sum(over.count for over in nested.left_over),
        len(nested.sheets),
        sum(max(p.x + p.w / 2 + p.tool for p in sheet.placed) for sheet in nested.sheets),
    )


def lay(plan: Plan, found: Held, squares: bool) -> Nest:
    """One laying of ``plan``'s cut pieces: by their outlines, or with ``squares`` by
    the square round each."""
    gap, margin = plan.lay.gap, plan.lay.margin
    # Every sheet there is, in the plan's order, with what is laid on it.
    sheets = [
        Nested(
            sheet=place, number=copy + 1, x=s.x, y=s.y, thickness=s.thickness, material=s.material
        )
        for place, s in enumerate(plan.stock.sheets)
        for copy in range(s.count)
    ]
    laid: Dict[int, List[_Laid]] = {n: [] for n in range(len(sheets))}
    no_fits: Dict[tuple, Polygon] = {}

    # Each cut piece once for each of its count, the largest first, then in the plan's order.
    pieces = [
        (place, read)
        for place, read in enumerate(found.pieces)
        if read.ways == ["cut"] and read.outline is not None
    ]
    pieces.sort(key=lambda item: (-_area(item[1].outline), item[0]))
    left: Dict[int, int] = {}

    for place, read in pieces:
        shape, tool = read.outline, read.tool
        # What it is laid by: its outline, or the square round it.
        around = shape.model_copy(update={"round": False}) if squares else shape
        for _ in range(read.count):
            for n, sheet in enumerate(sheets):
                if abs(sheet.thickness - read.thickness) >= SAME:
                    continue
                grain = plan.stock.sheets[sheet.sheet].grain
                turns = [False] + ([True] if grain == "none" and shape.x != shape.y else [])
                best: Optional[Tuple[Point, bool]] = None
                for turned in turns:
                    w, h = (shape.y, shape.x) if turned else (shape.x, shape.y)
                    # A kerf's outer edge stands the margin in from the sheet's edge.
                    edge_x = round((w / 2 + tool + margin) * SCALE)
                    edge_y = round((h / 2 + tool + margin) * SCALE)
                    reach = (
                        edge_x,
                        edge_y,
                        round(sheet.x * SCALE) - edge_x,
                        round(sheet.y * SCALE) - edge_y,
                    )
                    key = (around.round, shape.x, shape.y, turned, tool)
                    # Each outline grown by its kerf and half the gap: touching, they
                    # leave the gap between the two kerfs.
                    ring = _ring(around, tool + gap / 2, turned)
                    forbidden = []
                    for other in laid[n]:
                        if (other.key, key) not in no_fits:
                            no_fits[(other.key, key)] = no_fit(other.ring, ring)
                        forbidden.append(
                            [(x + other.x, y + other.y) for x, y in no_fits[(other.key, key)]]
                        )
                    at = _where(reach, forbidden)
                    if at is not None and (best is None or at < best[0]):
                        best = (at, turned)
                if best is None:
                    continue
                (x, y), turned = best
                key = (around.round, shape.x, shape.y, turned, tool)
                laid[n].append(_Laid(key, _ring(around, tool + gap / 2, turned), x, y))
                w, h = (shape.y, shape.x) if turned else (shape.x, shape.y)
                sheet.placed.append(
                    Placed(
                        piece=place,
                        name=read.name,
                        x=round(x / SCALE, 3),
                        y=round(y / SCALE, 3),
                        turned=turned,
                        round=shape.round,
                        w=w,
                        h=h,
                        tool=tool,
                    )
                )
                break
            else:
                left[place] = left.get(place, 0) + 1

    for sheet in sheets:
        if sheet.placed:
            covered = sum(_area(Shape(round=p.round, x=p.w, y=p.h)) for p in sheet.placed)
            sheet.used = round(covered / (sheet.x * sheet.y), 4)
            sheet.offcuts = _offcuts(sheet)

    left_over = [
        LeftOver(piece=place, name=found.pieces[place].name, count=count)
        for place, count in sorted(left.items())
    ]
    return Nest(
        name=plan.name,
        sheets=[sheet for sheet in sheets if sheet.placed],
        untouched=sum(1 for sheet in sheets if not sheet.placed),
        left_over=left_over,
        unsettled=sum(read.count for read in found.pieces if len(read.ways) > 1),
        problems=[
            Problem(
                kind="left_over",
                piece=over.piece,
                says=(
                    f"{over.name}: {over.count} left over, with no room on a "
                    f"{mm(found.pieces[over.piece].thickness)} mm sheet"
                ),
            )
            for over in left_over
        ],
    )


def lines(nested: Nest) -> List[str]:
    """``nested`` in words, a line each, as the command prints it."""
    said: List[str] = []
    for sheet in nested.sheets:
        count = len(sheet.placed)
        said.append(
            f"{mm(sheet.thickness)} mm {sheet.material}, {mm(sheet.x)} by {mm(sheet.y)} mm, "
            f"sheet {sheet.number}: {count} {'piece' if count == 1 else 'pieces'}, "
            f"{sheet.used:.0%} of it"
        )
        for p in sheet.placed:
            turned = ", turned" if p.turned else ""
            said.append(f"  {p.name} at {mm(p.x)}, {mm(p.y)}{turned}")
        for o in sheet.offcuts:
            said.append(f"  left: {mm(o.x)} by {mm(o.y)} mm from {mm(o.x0)}, {mm(o.y0)}")
    if nested.untouched:
        said.append(f"{nested.untouched} {'sheet' if nested.untouched == 1 else 'sheets'} not used")
    if nested.unsettled:
        said.append(f"{nested.unsettled} made either way, not placed")
    for problem in nested.problems:
        said.append(problem.says)
    if not nested.sheets and not nested.problems:
        said.append("nothing to cut")
    return said
