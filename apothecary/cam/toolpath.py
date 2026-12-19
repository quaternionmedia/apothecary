"""GRBL's dialect from a part's cuts: one tool, a depth per pass, feeds within the
router's bounds, and every operation named on the line before it so the cut
that streams it can say which it is in.

The work zero is the stock's front-left top corner; the tool travels at
``safe_z`` between cuts and plunges straight down into each. A pocket is cleared
in raster lines inset from its walls by the tool's radius, then its walls are
taken in one lap. A hole wider than the tool is bored in a circle; one the tool's
size, or smaller, is plunged, and the smaller one is said. An outline, or a disc,
is cut around from outside, the tool's radius beyond its edge. A groove is the tool's
centre along its points, there and back pass by pass, or round again where it is closed.

Every offset is the tool's radius as the router cuts with it: its diameter plus the
``allowance`` the router's measured correction gives (``measured.py``), none unless
one is given. A circle is written as chords, enough of them that none falls more
than ``SAG`` inside it, so a hole or a disc measures its size across.
"""

from __future__ import annotations

import math
from typing import List, Optional, Tuple

from ..firmware import grbl
from .models import (
    Bounds,
    Cuts,
    Disc,
    Feature,
    Groove,
    Hole,
    Operation,
    OperationSaid,
    Outline,
    Pocket,
    Toolpath,
)

# The router's rapid, the maker's figure, is the feed's bound (grbl.FEED_MAX).
RAPID = float(grbl.FEED_MAX)
CIRCLE_SEGMENTS = 36
# Millimetres: the most a circle's chord falls inside it, so it measures its size.
SAG = 0.01
SPIN_UP_S = 2.0
EPS = 1e-6


def fmt(value: float) -> str:
    """A number as the toolpath writes it: three decimals at most, none when whole."""
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def passes(depth: float, step_down: float) -> List[float]:
    """The Z of each pass to ``depth``: ``step_down`` at a time, the last to the depth."""
    out: List[float] = []
    z = 0.0
    while depth - (-z) > EPS:
        z = max(-depth, z - step_down)
        out.append(round(z, 3))
    return out


def circle(x: float, y: float, radius: float) -> List[Tuple[float, float]]:
    """A circle of ``radius`` about (x, y) as the points of its chords, the first again
    at the end: ``CIRCLE_SEGMENTS`` of them, or more where those would fall further
    than ``SAG`` inside it."""
    n = CIRCLE_SEGMENTS
    if radius > SAG:
        n = max(n, math.ceil(math.pi / math.acos(1 - SAG / radius)))
    return [
        (
            round(x + radius * math.cos(2 * math.pi * k / n), 3),
            round(y + radius * math.sin(2 * math.pi * k / n), 3),
        )
        for k in range(n + 1)
    ]


class _Writer:
    """Lines as they are written, and what they add up to."""

    def __init__(self, cuts: Cuts, allowance: float = 0.0):
        self.cuts = cuts
        # The diameter every offset is made with: the tool's, and the router's allowance.
        self.d = cuts.tool.diameter + allowance
        self.lines: List[str] = []
        # Where the tool is taken to be before the first line: at the work zero, so
        # the first line lifts it to the safe height whatever it stood at.
        self.at: Tuple[float, float, float] = (0.0, 0.0, 0.0)
        self.cut_mm = 0.0
        self.rapid_mm = 0.0
        self.time_s = 0.0
        self.low: Optional[List[float]] = None
        self.high: Optional[List[float]] = None
        # Where the cuts' own zero stands in the file's coordinates: none for a flat part;
        # on the rotary, a face's front-left top corner (``rotary.py``).
        self.origin: Tuple[float, float, float] = (0.0, 0.0, 0.0)
        # The stock's top in the cuts' own Z, where nothing stands above it; None where the
        # writer knows no such plane, and every plunge is fed from where the tool is.
        self.top: Optional[float] = 0.0

    def comment(self, text: str) -> None:
        self.lines.append(f"({text.replace('(', '[').replace(')', ']')})")

    def _move(self, code: str, x, y, z, feed: Optional[float]) -> None:
        nx, ny, nz = (
            self.at[0] if x is None else x,
            self.at[1] if y is None else y,
            self.at[2] if z is None else z,
        )
        if (nx, ny, nz) == self.at:
            return  # already there: no line for a move that moves nothing
        words = [code]
        ox, oy, oz = self.origin
        if x is not None:
            words.append(f"X{fmt(x + ox)}")
        if y is not None:
            words.append(f"Y{fmt(y + oy)}")
        if z is not None:
            words.append(f"Z{fmt(z + oz)}")
        if feed is not None:
            words.append(f"F{fmt(feed)}")
        self.lines.append(" ".join(words))
        dist = math.dist(self.at, (nx, ny, nz))
        if feed is None:
            self.rapid_mm += dist
            self.time_s += dist / RAPID * 60.0
        else:
            self.cut_mm += dist
            self.time_s += dist / feed * 60.0
            r = self.d / 2
            for px, py, pz in ((self.at[0], self.at[1], self.at[2]), (nx, ny, nz)):
                point = [px - r, py - r, pz]
                top = [px + r, py + r, pz]
                self.low = (
                    point
                    if self.low is None
                    else [min(a, b) for a, b in zip(self.low, point, strict=True)]
                )
                self.high = (
                    top
                    if self.high is None
                    else [max(a, b) for a, b in zip(self.high, top, strict=True)]
                )
        self.at = (nx, ny, nz)

    def rapid(self, x=None, y=None, z=None) -> None:
        self._move("G0", x, y, z, None)

    def feed(self, x=None, y=None, z=None) -> None:
        self._move("G1", x, y, z, self.cuts.feeds.cut)

    def plunge(self, z: float) -> None:
        # Down through the air over the stock at the rapid rate, and fed from just above it.
        if self.top is not None:
            near = self.top + self.cuts.approach
            if self.at[2] > near + EPS and z < near:
                self.rapid(z=near)
        self._move("G1", None, None, z, self.cuts.feeds.plunge)

    def up(self) -> None:
        self.rapid(z=self.cuts.safe_z)


def _pocket(w: _Writer, op: Pocket, label: str, messages: List[str]) -> Tuple[int, bool]:
    d = w.d
    r = d / 2
    x0, x1, y0, y1 = op.x + r, op.x + op.w - r, op.y + r, op.y + op.h - r
    if x1 - x0 < -EPS or y1 - y0 < -EPS:
        messages.append(
            f"pocket {fmt(op.w)} x {fmt(op.h)} at {fmt(op.x)},{fmt(op.y)} is narrower than "
            f"the {fmt(w.cuts.tool.diameter)} mm tool: not cut"
        )
        return 0, False
    zs = passes(op.depth, w.cuts.step_down)
    step = max(d * w.cuts.stepover, EPS)
    rows = max(1, math.ceil((y1 - y0) / step - EPS)) + 1
    for n, z in enumerate(zs, 1):
        w.comment(
            f"{label} pass {n}/{len(zs)}: pocket {fmt(op.w)} x {fmt(op.h)} at {fmt(op.x)},{fmt(op.y)} to z {fmt(z)}"
        )
        if n == 1:
            w.up()
            w.rapid(x=x0, y=y0)
        else:
            w.feed(x=x0, y=y0)
        w.plunge(z)
        for i in range(rows):
            y = y0 + (y1 - y0) * (i / (rows - 1) if rows > 1 else 0)
            w.feed(y=round(y, 3))
            w.feed(x=x1 if i % 2 == 0 else x0)
        # The walls, one lap from the corner the raster ended near.
        for cx, cy in ((x1, y1), (x1, y0), (x0, y0), (x0, y1), (x1, y1)):
            w.feed(x=cx, y=cy)
    w.up()
    return len(zs), True


def _bored(w: _Writer, op: Hole) -> bool:
    """Whether a hole is bored in a circle, wider than the tool as it cuts; else plunged."""
    return op.diameter > w.cuts.tool.diameter + EPS and op.diameter - w.d > 2 * EPS


def _hole(w: _Writer, op: Hole, label: str, messages: List[str]) -> Tuple[int, bool]:
    d = w.cuts.tool.diameter
    zs = passes(op.depth, w.cuts.step_down)
    where = f"hole {fmt(op.diameter)} mm at {fmt(op.x)},{fmt(op.y)}"
    if not _bored(w, op):
        if op.diameter < d - EPS:
            messages.append(f"{where} is smaller than the {fmt(d)} mm tool: bored to the tool")
        w.up()
        w.rapid(x=op.x, y=op.y)
        for n, z in enumerate(zs, 1):
            w.comment(f"{label} pass {n}/{len(zs)}: {where} plunged to z {fmt(z)}")
            w.plunge(z)
        w.up()
        return len(zs), True
    ring = circle(op.x, op.y, (op.diameter - w.d) / 2)
    w.up()
    w.rapid(x=ring[0][0], y=ring[0][1])
    for n, z in enumerate(zs, 1):
        w.comment(f"{label} pass {n}/{len(zs)}: {where} bored to z {fmt(z)}")
        w.plunge(z)
        for px, py in ring[1:]:
            w.feed(x=px, y=py)
    w.up()
    return len(zs), True


def _through(w: _Writer, kind: str, depth: float, messages: List[str]) -> List[float]:
    """The passes of a cut around the part, to ``depth`` or a millimetre into the
    spoilboard, whichever is less, and said where it is the spoilboard."""
    floor = w.cuts.stock.thickness + 1.0  # a millimetre into the spoilboard, and no more
    if depth > floor + EPS:
        messages.append(
            f"{kind} depth {fmt(depth)} is below the stock's {fmt(w.cuts.stock.thickness)} mm: "
            f"cut to {fmt(floor)}, a millimetre into the spoilboard"
        )
        depth = floor
    return passes(depth, w.cuts.step_down)


def _outline(w: _Writer, op: Outline, label: str, messages: List[str]) -> Tuple[int, bool]:
    r = w.d / 2
    zs = _through(w, "outline", op.depth, messages)
    corners = [
        (op.x - r, op.y - r),
        (op.x + op.w + r, op.y - r),
        (op.x + op.w + r, op.y + op.h + r),
        (op.x - r, op.y + op.h + r),
        (op.x - r, op.y - r),
    ]
    w.up()
    w.rapid(x=corners[0][0], y=corners[0][1])
    for n, z in enumerate(zs, 1):
        w.comment(
            f"{label} pass {n}/{len(zs)}: outline {fmt(op.w)} x {fmt(op.h)} at {fmt(op.x)},{fmt(op.y)} to z {fmt(z)}"
        )
        w.plunge(z)
        for cx, cy in corners[1:]:
            w.feed(x=cx, y=cy)
    w.up()
    return len(zs), True


def _disc(w: _Writer, op: Disc, label: str, messages: List[str]) -> Tuple[int, bool]:
    zs = _through(w, "disc", op.depth, messages)
    ring = circle(op.x, op.y, (op.diameter + w.d) / 2)
    w.up()
    w.rapid(x=ring[0][0], y=ring[0][1])
    for n, z in enumerate(zs, 1):
        w.comment(
            f"{label} pass {n}/{len(zs)}: disc {fmt(op.diameter)} mm at {fmt(op.x)},{fmt(op.y)} to z {fmt(z)}"
        )
        w.plunge(z)
        for px, py in ring[1:]:
            w.feed(x=px, y=py)
    w.up()
    return len(zs), True


def _strokes(op: Groove) -> str:
    n = len(op.points) - 1
    return f"{n} stroke{'' if n == 1 else 's'}"


def _groove(w: _Writer, op: Groove, label: str, messages: List[str]) -> Tuple[int, bool]:
    zs = _through(w, "groove", op.depth, messages)
    closed = op.points[0] == op.points[-1]
    start = op.points[0]
    w.up()
    w.rapid(x=start[0], y=start[1])
    for n, z in enumerate(zs, 1):
        w.comment(
            f"{label} pass {n}/{len(zs)}: groove of {_strokes(op)} from "
            f"{fmt(start[0])},{fmt(start[1])} to z {fmt(z)}"
        )
        w.plunge(z)
        # An open groove goes back the way it came on the next pass; a closed one round again.
        line = op.points if closed or n % 2 else op.points[::-1]
        for px, py in line[1:]:
            w.feed(x=px, y=py)
    w.up()
    return len(zs), True


# The writer and each flat cut's own, as the rotary makes them on a face (``rotary.py``).
Writer = _Writer
FLAT_CUTS = {
    "pocket": _pocket,
    "hole": _hole,
    "outline": _outline,
    "disc": _disc,
    "groove": _groove,
}


def feature(w: _Writer, op: Operation) -> Optional[Feature]:
    """What a person measures of a named operation once it is cut: a hole bored or a
    disc across, a pocket or an outline along X. None for one with no name, or a hole
    plunged, or a groove, each the tool's size whatever the router's allowance."""
    if op.name is None or isinstance(op, Groove):
        return None
    if isinstance(op, Hole):
        if not _bored(w, op):
            return None
        side, size, how = "inside", op.diameter, "the hole across"
    elif isinstance(op, Disc):
        side, size, how = "outside", op.diameter, "the disc across"
    elif isinstance(op, Pocket):
        side, size, how = "inside", op.w, "the pocket along X"
    else:
        side, size, how = "outside", op.w, "the outline along X"
    return Feature(name=op.name, side=side, size=size, words=f"{op.name}: {how}, {fmt(size)} mm")


def write(cuts: Cuts, name: str = "part", allowance: float = 0.0) -> Toolpath:
    """The toolpath for ``cuts``: GRBL's dialect, one line per move, each operation
    announced in a comment the streaming cut reads (``op i/n pass p/m: ...``). Every
    offset is made with the tool's diameter and ``allowance`` (mm), the router's
    measured correction, which the header says where it is not none."""
    w = _Writer(cuts, allowance)
    features: List[Feature] = []
    messages: List[str] = []
    said: List[OperationSaid] = []
    t, s, f = cuts.tool, cuts.stock, cuts.feeds
    w.comment(f"apothecary toolpath: {name}")
    w.comment(f"tool: {t.label}, {fmt(t.diameter)} mm, {t.flutes} flutes")
    if abs(allowance) > EPS:
        w.comment(f"allowance: {allowance:+.3f} mm on the tool's diameter, measured")
    w.comment(
        f"stock: {fmt(s.x)} x {fmt(s.y)} x {fmt(s.thickness)} mm, zero at its front-left top corner"
    )
    w.comment(
        f"feeds: cut {fmt(f.cut)}, plunge {fmt(f.plunge)} mm/min, {f.rpm} rpm; {fmt(cuts.step_down)} mm a pass"
    )
    w.lines += ["G21", "G90", "G17", "G54"]
    w.up()
    w.lines.append(f"M3 S{f.rpm}")
    w.lines.append(f"G4 P{fmt(SPIN_UP_S)}")
    w.time_s += SPIN_UP_S
    total = len(cuts.operations)
    for i, op in enumerate(cuts.operations, 1):
        label = f"op {i}/{total}"
        before = len(w.lines)
        if isinstance(op, Pocket):
            n, cut = _pocket(w, op, label, messages)
            words = (
                f"pocket {fmt(op.w)} x {fmt(op.h)} at {fmt(op.x)},{fmt(op.y)}, {fmt(op.depth)} deep"
            )
        elif isinstance(op, Hole):
            n, cut = _hole(w, op, label, messages)
            words = f"hole {fmt(op.diameter)} mm at {fmt(op.x)},{fmt(op.y)}, {fmt(op.depth)} deep"
        elif isinstance(op, Disc):
            n, cut = _disc(w, op, label, messages)
            words = f"disc {fmt(op.diameter)} mm at {fmt(op.x)},{fmt(op.y)}, {fmt(op.depth)} deep"
        elif isinstance(op, Groove):
            n, cut = _groove(w, op, label, messages)
            (x0, y0) = op.points[0]
            words = (
                f"groove of {_strokes(op)}{' closed' if op.points[0] == op.points[-1] else ''}"
                f" from {fmt(x0)},{fmt(y0)}, {fmt(op.depth)} deep"
            )
        else:
            n, cut = _outline(w, op, label, messages)
            words = f"outline {fmt(op.w)} x {fmt(op.h)} at {fmt(op.x)},{fmt(op.y)}, {fmt(op.depth)} deep"
        found = feature(w, op) if cut else None
        if found is not None and all(f.name != found.name for f in features):
            features.append(found)
        said.append(
            OperationSaid(
                index=i, kind=op.kind, words=words, passes=n, lines=len(w.lines) - before, cut=cut
            )
        )
    w.up()
    w.lines.append("M5")
    w.rapid(x=0.0, y=0.0)
    w.lines.append("M30")
    bounds = (
        Bounds(min=[round(v, 3) for v in w.low], max=[round(v, 3) for v in w.high])
        if w.low
        else None
    )
    return Toolpath(
        lines=w.lines,
        operations=said,
        length_mm=round(w.cut_mm, 1),
        rapid_mm=round(w.rapid_mm, 1),
        time_s=round(w.time_s, 1),
        bounds=bounds,
        messages=messages,
        features=features,
    )


def text(toolpath: Toolpath) -> str:
    """The file, one line each, as the Cut card keeps it."""
    return "\n".join(toolpath.lines) + "\n"
