"""Ink: what a mark puts on a plate, as closed lines in millimetres.

A face's eyes, a word's letters and an emoji's shapes are one thing here: closed lines,
and a rule that says what is inside them. A font's rule is ``nonzero``: a point is ink
where the lines wind round it a number of times that is not nought, so a line drawn the
other way round inside another is a hole in it, and two that overlap are one shape.

``Ink.shapes`` is the ink joined by its rule: each piece the line round it and the lines
round its holes, none crossing another. That is what is drawn, measured and checked, so
what is engraved is what was asked about. The joining, and every sum of two inks, is
Clipper's (``pyclipper``), which counts in whole numbers: ``SCALE`` of them to a
millimetre.

Two shapes that touch at one point are still two shapes, and a solid drawn from them has
an edge there that four faces share. ``Ink.parted`` draws the ink in from its edge by
``PARTED``, far less than anything prints or cuts, so they stand apart.
"""

from __future__ import annotations

import math
from typing import Iterable, List, NamedTuple, Optional, Sequence, Tuple

import pyclipper

Point = Tuple[float, float]
Line = List[Point]
Box = Tuple[float, float, float, float]

# Clipper's whole numbers to a millimetre: one is a tenth of a micrometre.
SCALE = 10_000
# How far ink is drawn in from its edge so that shapes touching at a point part, mm.
PARTED = 0.002
# An area under this is none, mm²: what rounding to whole numbers leaves.
NONE = 1e-6
# How far a round corner's straight pieces may stand off the arc they draw, mm.
ARC = 0.005

RULES = {"nonzero": pyclipper.PFT_NONZERO, "evenodd": pyclipper.PFT_EVENODD}


class Shape(NamedTuple):
    """One piece of ink: the line round it, anticlockwise, and the line round each hole
    in it, clockwise. Neither repeats its first point."""

    outer: Line
    holes: List[Line]


def _whole(line: Sequence[Point]) -> List[Tuple[int, int]]:
    return [(round(x * SCALE), round(y * SCALE)) for x, y in line]


def _mm(path) -> Line:
    return [(x / SCALE, y / SCALE) for x, y in path]


class Ink:
    """Closed lines, and the rule that says what is inside them (``nonzero``, a font's,
    or ``evenodd``). The lines are as they were given: they may cross and overlap.
    ``shapes`` is what they enclose."""

    def __init__(self, lines: Iterable[Sequence[Point]] = (), rule: str = "nonzero"):
        if rule not in RULES:
            raise ValueError(f"{rule!r} is no fill rule: {' or '.join(RULES)}")
        self.lines: List[Line] = [[(float(x), float(y)) for x, y in line] for line in lines]
        self.rule = rule
        self._joined: Optional[list] = None

    def __repr__(self) -> str:
        return f"Ink({len(self.lines)} lines, {self.area():.3f} mm²)"

    # -- what the lines enclose ---------------------------------------------------------

    def _tree(self):
        """Clipper's own answer for the lines joined by the rule: a tree of outlines."""
        paths = [path for path in (_whole(line) for line in self.lines) if len(path) > 2]
        if not paths:
            return None
        clipper = pyclipper.Pyclipper()
        try:
            clipper.AddPaths(paths, pyclipper.PT_SUBJECT, True)
        except pyclipper.ClipperException:  # every line of it encloses nothing
            return None
        return clipper.Execute2(pyclipper.CT_UNION, RULES[self.rule], RULES[self.rule])

    def _paths(self) -> list:
        """The joined ink as Clipper holds it: outlines one way round, holes the other."""
        if self._joined is None:
            tree = self._tree()
            self._joined = pyclipper.PolyTreeToPaths(tree) if tree is not None else []
        return self._joined

    def shapes(self) -> List[Shape]:
        """The ink joined by its rule, a ``Shape`` for each piece: none overlaps another,
        though two may touch at a point (``parted`` draws them apart)."""
        tree = Ink(_mm(path) for path in self._paths())._tree()
        found: List[Shape] = []

        def walk(nodes) -> None:
            for node in nodes:
                found.append(
                    Shape(outer=_mm(node.Contour), holes=[_mm(h.Contour) for h in node.Childs])
                )
                for hole in node.Childs:
                    walk(hole.Childs)  # ink standing in a hole is a piece of its own

        if tree is not None:
            walk(tree.Childs)
        return found

    def pieces(self) -> List["Ink"]:
        """Each piece of the joined ink as an ink of its own."""
        return [Ink([shape.outer, *shape.holes]) for shape in self.shapes()]

    def area(self) -> float:
        """The area of the ink, mm²."""
        return sum(pyclipper.Area(path) for path in self._paths()) / SCALE**2

    def box(self) -> Optional[Box]:
        """The box round the ink, (x0, y0, x1, y1), or None where there is none."""
        points = [point for path in self._paths() for point in path]
        if not points:
            return None
        xs, ys = [x for x, _ in points], [y for _, y in points]
        return (min(xs) / SCALE, min(ys) / SCALE, max(xs) / SCALE, max(ys) / SCALE)

    def __bool__(self) -> bool:
        return self.area() > NONE

    def holds(self, point: Point) -> bool:
        """Whether ``point`` is ink: inside an outline and in none of its holes."""
        x, y = round(point[0] * SCALE), round(point[1] * SCALE)
        winds = 0
        for path in self._paths():
            if pyclipper.PointInPolygon((x, y), path):
                winds += 1 if pyclipper.Orientation(path) else -1
        return winds != 0

    # -- the ink somewhere else ---------------------------------------------------------

    def moved(self, dx: float, dy: float) -> "Ink":
        """The same ink ``dx`` along X and ``dy`` along Y."""
        return Ink(([(x + dx, y + dy) for x, y in line] for line in self.lines), self.rule)

    def turned(self, degrees: float) -> "Ink":
        """The same ink turned ``degrees`` anticlockwise about (0, 0)."""
        if not degrees % 360:
            return self
        c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        return Ink(
            ([(x * c - y * s, x * s + y * c) for x, y in line] for line in self.lines), self.rule
        )

    # -- two inks -----------------------------------------------------------------------

    def _with(self, other: "Ink", how: int) -> "Ink":
        mine, theirs = self._paths(), other._paths()
        if not mine:
            return Ink(_mm(path) for path in theirs) if how == pyclipper.CT_UNION else Ink()
        if not theirs:
            return Ink() if how == pyclipper.CT_INTERSECTION else Ink(_mm(p) for p in mine)
        clipper = pyclipper.Pyclipper()
        clipper.AddPaths(mine, pyclipper.PT_SUBJECT, True)
        clipper.AddPaths(theirs, pyclipper.PT_CLIP, True)
        out = clipper.Execute(how, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
        return Ink(_mm(path) for path in out)

    def also(self, other: "Ink") -> "Ink":
        """This ink and ``other``, as one."""
        return self._with(other, pyclipper.CT_UNION)

    def meet(self, other: "Ink") -> "Ink":
        """Where this ink and ``other`` both are."""
        return self._with(other, pyclipper.CT_INTERSECTION)

    def less(self, other: "Ink") -> "Ink":
        """This ink where ``other`` is not."""
        return self._with(other, pyclipper.CT_DIFFERENCE)

    # -- drawn in, and out --------------------------------------------------------------

    def inset(self, by: float, rounded: bool = False) -> "Ink":
        """The ink drawn in from its edge by ``by`` mm; out, where ``by`` is negative.
        Corners stay sharp, or with ``rounded`` are the arcs a round tool leaves."""
        paths = self._paths()
        if not paths or not by:
            return Ink(_mm(path) for path in paths)
        offset = pyclipper.PyclipperOffset(miter_limit=4.0, arc_tolerance=ARC * SCALE)
        offset.AddPaths(
            paths,
            pyclipper.JT_ROUND if rounded else pyclipper.JT_MITER,
            pyclipper.ET_CLOSEDPOLYGON,
        )
        return Ink(_mm(path) for path in offset.Execute(-by * SCALE))

    def parted(self) -> "Ink":
        """The ink drawn in by ``PARTED``: pieces that touched at a point stand apart, and
        a solid drawn from it has two faces at every edge."""
        return self.inset(PARTED)

    def opened(self, width: float) -> "Ink":
        """What of the ink a round tool ``width`` across reaches from inside it: the ink
        less every part narrower than the tool, and its corners rounded to it."""
        return self.inset(width / 2, rounded=True).inset(-width / 2, rounded=True)


def circle(cx: float, cy: float, diameter: float, pieces: int) -> Line:
    """A circle ``diameter`` across about (cx, cy), in ``pieces`` straight pieces, the
    first corner along +X: anticlockwise."""
    r = diameter / 2
    return [
        (cx + r * math.cos(2 * math.pi * k / pieces), cy + r * math.sin(2 * math.pi * k / pieces))
        for k in range(pieces)
    ]


def stroke(a: Point, b: Point, width: float, pieces: int) -> Line:
    """What a round tool ``width`` across leaves when its centre goes from ``a`` to ``b``:
    the line round a circle at each end and all between, each circle as ``circle`` draws
    it. Anticlockwise."""
    if a == b:
        return circle(a[0], a[1], width, pieces)
    along = math.atan2(b[1] - a[1], b[0] - a[0])
    step = 2 * math.pi / pieces
    r = width / 2

    def half(centre: Point, facing: float) -> Line:
        # The corners of the circle about ``centre`` on its side toward ``facing``, in
        # order anticlockwise from a quarter turn before it.
        start = facing - math.pi / 2
        corners = []
        for k in range(pieces):
            if math.cos(k * step - facing) >= -1e-12:
                # A hair on, so the corner a quarter turn before it sorts first, not last.
                corners.append(((k * step - start + 1e-9) % (2 * math.pi), k))
        return [
            (centre[0] + r * math.cos(k * step), centre[1] + r * math.sin(k * step))
            for _, k in sorted(corners)
        ]

    return [*half(b, along), *half(a, along + math.pi)]
