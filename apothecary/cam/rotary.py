"""GRBL's dialect for round stock on the router's rotary: indexed work, the rotary turned
to each face in turn and a flat cut made there.

The work zero is on the rotary's axis (Y 0, Z 0) with X 0 where the stock begins at the
tailstock's end, as the kit's manual has it set (``models.RoundStock``). Z is a distance
from the axis, so the stock's top is its radius. The tool travels at the stock's radius
and ``clearance`` over it, and the rotary turns only while the tool stands there: no line
turns A with the tool lower. Every operation is named on the line before it, as the flat
toolpath's are (``op i/n pass p/m: ...``), so the cut that streams it can say which it is
in, and each face is said before its cuts (``face k/n at A ...``).

- **Flats** are cut a pass at a time from the stock's surface to their distance from the
  axis, each pass a raster of lines along X across the chord the stock has at that
  depth, entered from beside the stock so the tool never plunges into it.
- **On faces**, a part's own cuts are made by the flat toolpath (``toolpath.py``) on each
  face, its zero at the face's front-left top corner. A cut that does not fit on the face
  is left out, saying so.

Wrapped work turns A while it cuts: a line on the stock's surface unrolled, X along the
stock and the distance round it turned into A by the radius. A move of X and A together
is a straight line on that unrolled surface, so it is written as one line. Its F is what
gives the cut feed along the surface at the depth cut, as Grbl counts degrees with
millimetres, and no more than the kit's rate in degrees.

- **A ring** is the rotary turned once round with the tool still along X.
- **A helix** is X and A moved together, ``pitch`` along X each turn.
- **Wrapped lines** are lines on the surface: a flat part's own cuts as their centre
  lines (``wrapped_of``), engraved to one depth, the part's Y turned into A round the top.
- **A profile turned** is a helix whose depth follows the profile: X, Z and A move
  together, the stock roughed a pass at a time and each place finished at its radius.
"""

from __future__ import annotations

import math
from typing import List, Optional, Tuple

from ..firmware import grbl
from ..projects.parts import anolex_rotary_module as kit
from . import toolpath
from .models import (
    Cuts,
    FacesOf,
    Flats,
    Helix,
    OnFaces,
    OperationSaid,
    Ring,
    RotaryCuts,
    RoundStock,
    Stock,
    Toolpath,
    Turned,
    WrapOf,
    Wrapped,
)
from .toolpath import EPS, fmt

# What a face's cuts may come to, inside the face's edges and short of the axis.
FACE_MARGIN = 0.5


def face_width(across: float, faces: int, diameter: float) -> float:
    """How wide each face is: the chord the round stock has at ``across`` / 2 from its
    axis, or less where the faces of a polygon meet before it."""
    r, h = diameter / 2, across / 2
    chord = 2 * math.sqrt(max(0.0, r * r - h * h))
    polygon = across * math.tan(math.pi / faces) if faces >= 3 else chord
    return min(chord, polygon)


def angles(faces: int) -> List[float]:
    """The A each face is turned to: the first at 0, then evenly round."""
    return [round(360.0 * k / faces, 3) for k in range(faces)]


class _RotaryWriter(toolpath.Writer):
    """The flat writer, with the rotary turned between faces at the clearance."""

    def __init__(self, cuts: RotaryCuts, allowance: float = 0.0):
        # The flat writer reads its stock, feeds, steps and safe height from a Cuts.
        r = cuts.stock.diameter / 2
        flat = Cuts(
            stock=Stock(x=cuts.stock.length, y=cuts.stock.diameter, thickness=r),
            tool=cuts.tool,
            feeds=cuts.feeds,
            step_down=cuts.step_down,
            stepover=cuts.stepover,
            safe_z=r + cuts.clearance,
        )
        super().__init__(flat, allowance)
        self.rotary = cuts
        self.travel = r + cuts.clearance  # where the tool stands while A turns
        # Round stock has no flat top: each plunge is fed from where the tool stands.
        self.top = None
        self.a = 0.0

    def clear(self) -> None:
        """The tool up to the clearance over the stock, in the file's own Z."""
        self.rapid(z=self.travel - self.origin[2])

    def turn(self, a: float) -> None:
        """The rotary turned to ``a``, the tool at the clearance first."""
        self.clear()
        if abs(a - self.a) > EPS:
            self.lines.append(f"G0 A{fmt(a)}")
            self.time_s += abs(a - self.a) / kit.RATE_MOST * 60.0
            self.a = a


def wrapped_feed(dx: float, da: float, radius: float, feed: float) -> float:
    """The F of a move of ``dx`` mm along X and ``da`` degrees together, at ``radius``
    from the axis, that cuts along the surface at ``feed`` mm a minute: Grbl moves by
    the length of (dx, da) as though degrees were millimetres. A turn is held to the
    kit's rate in degrees a minute, and the whole to the router's feed bound."""
    surface = math.hypot(dx, math.radians(da) * radius)
    if surface < EPS:
        return feed
    minutes = max(surface / feed, abs(da) / kit.RATE_MOST)
    return min(math.hypot(dx, da) / minutes, float(grbl.FEED_MAX))


def _wrapped_path(
    w: _RotaryWriter, path: List[Tuple[float, float]], depth: float, label: str, said: str
) -> int:
    """A line on the surface, unrolled (X, A), cut ``depth`` into it a pass at a time:
    turned to its start at the clearance, let down into the surface there, then along it
    pass by pass, there and back, or round again where it is closed."""
    r = w.rotary.stock.diameter / 2
    zs = [round(r + z, 3) for z in toolpath.passes(depth, w.cuts.step_down)]
    closed = path[0] == path[-1]
    w.origin = (0.0, 0.0, 0.0)
    w.turn(path[0][1])
    w.rapid(x=path[0][0], y=0.0)
    for n, z in enumerate(zs, 1):
        w.comment(f"{label} pass {n}/{len(zs)}: {said} to z {fmt(z)}")
        w.plunge(z)
        line = path if closed or n % 2 else path[::-1]
        for (x0, a0), (x1, a1) in zip(line[:-1], line[1:], strict=True):
            dx, da = x1 - x0, a1 - a0
            f = wrapped_feed(dx, da, z, w.cuts.feeds.cut)
            words = ["G1"]
            if abs(dx) > EPS:
                words.append(f"X{fmt(x1)}")
            if abs(da) > EPS:
                words.append(f"A{fmt(a1)}")
            words.append(f"F{fmt(round(f, 1))}")
            w.lines.append(" ".join(words))
            w.cut_mm += math.hypot(dx, math.radians(da) * z)
            w.time_s += math.hypot(dx, da) / f * 60.0
            w.at = (x1, w.at[1], w.at[2])
            w.a = a1
    w.clear()
    return len(zs)


def _ring(w: _RotaryWriter, op: Ring, label: str, messages: List[str]) -> Tuple[int, bool]:
    stock = w.rotary.stock
    said = f"ring at x {fmt(op.x)}"
    if op.x > stock.length + EPS or op.depth >= stock.diameter / 2:
        messages.append(f"{said}, {fmt(op.depth)} deep, is not on the stock: not cut")
        return 0, False
    start = w.a
    return _wrapped_path(w, [(op.x, start), (op.x, start + 360.0)], op.depth, label, said), True


def _helix(w: _RotaryWriter, op: Helix, label: str, messages: List[str]) -> Tuple[int, bool]:
    stock = w.rotary.stock
    said = f"helix from x {fmt(op.x)} for {fmt(op.length)}, {fmt(op.pitch)} a turn"
    if op.x + op.length > stock.length + EPS or op.depth >= stock.diameter / 2:
        messages.append(f"{said}, {fmt(op.depth)} deep, is not on the stock: not cut")
        return 0, False
    start = w.a
    path = [(op.x, start), (op.x + op.length, round(start + 360.0 * op.length / op.pitch, 3))]
    return _wrapped_path(w, path, op.depth, label, said), True


def _wrapped(w: _RotaryWriter, op: Wrapped, label: str, messages: List[str]) -> Tuple[int, bool]:
    stock = w.rotary.stock
    r = stock.diameter / 2
    said = f"{len(op.paths)} line{'s' if len(op.paths) > 1 else ''} wrapped from x {fmt(op.x)}"
    xs = [op.x + p[0] for path in op.paths for p in path]
    ys = [p[1] for path in op.paths for p in path]
    if min(xs) < -EPS or max(xs) > stock.length + EPS or op.depth >= r:
        messages.append(f"{said}, {fmt(op.depth)} deep, is not on the stock: not cut")
        return 0, False
    if max(ys) - min(ys) > 2 * math.pi * r + EPS:
        messages.append(
            f"{said}: {fmt(max(ys) - min(ys))} mm round is more than once round stock "
            f"{fmt(stock.diameter)} mm across: not cut"
        )
        return 0, False
    per_mm = 180.0 / (math.pi * r)  # degrees a millimetre round the surface
    passes = 0
    for k, path in enumerate(op.paths, 1):
        unrolled = [(round(op.x + x, 3), round(y * per_mm, 3)) for x, y in path]
        if len(unrolled) == 1:
            unrolled = unrolled * 2  # a plunge where it stands
        passes += _wrapped_path(w, unrolled, op.depth, label, f"line {k}/{len(op.paths)} of {said}")
    return passes, True


# A turned profile is written in straight lines, each this much of a turn.
TURNED_STEP_DEG = 30.0
# What a flat end mill leaves proud of a profile before it is said.
PROUD_SAID = 0.05


def radius_on(profile: List[Tuple[float, float]], along: float) -> float:
    """A profile's radius at a distance along it, between its points."""
    if along <= profile[0][0]:
        return profile[0][1]
    for (a0, r0), (a1, r1) in zip(profile, profile[1:], strict=False):
        if along <= a1:
            return r0 + (r1 - r0) * (along - a0) / (a1 - a0)
    return profile[-1][1]


def tool_over(profile: List[Tuple[float, float]], along: float, tool_r: float) -> float:
    """How near the axis a flat end mill's bottom comes with its centre at ``along``: the
    most the profile stands anywhere under it, so nothing of the profile is cut away."""
    low, high = along - tool_r, along + tool_r
    reach = max(radius_on(profile, low), radius_on(profile, high))
    return max([reach] + [r for a, r in profile if low <= a <= high])


def _turned(w: _RotaryWriter, op: Turned, label: str, messages: List[str]) -> Tuple[int, bool]:
    stock = w.rotary.stock
    r = stock.diameter / 2
    tool_r = w.d / 2
    long = op.profile[-1][0] - op.profile[0][0]
    said = f"profile turned from x {fmt(op.x)} for {fmt(long)}"
    if op.x + op.profile[-1][0] > stock.length + EPS:
        messages.append(f"{said}: past the stock's {fmt(stock.length)} mm: not cut")
        return 0, False
    if long < 2 * tool_r - EPS:
        messages.append(f"{said}: shorter than the {fmt(w.cuts.tool.diameter)} mm tool: not cut")
        return 0, False
    if max(radius for _, radius in op.profile) > r + EPS:
        messages.append(
            f"{said}: stands {fmt(max(radius for _, radius in op.profile))} from the axis, past "
            f"stock {fmt(stock.diameter)} mm round: not cut"
        )
        return 0, False
    pitch = op.pitch or max(w.d * w.cuts.stepover, EPS)
    if pitch > w.d + EPS:
        messages.append(
            f"{said}: {fmt(pitch)} a turn leaves a ridge the {fmt(w.d)} mm tool misses: not cut"
        )
        return 0, False
    # The tool's centre, along the profile, a step of a turn at a time, and how near the
    # axis it may come at each.
    start, end = op.profile[0][0] + tool_r, op.profile[-1][0] - tool_r
    step = pitch * TURNED_STEP_DEG / 360.0
    count = max(1, math.ceil((end - start) / step - EPS))
    alongs = [start + (end - start) * i / count for i in range(count + 1)]
    floor = [min(r, tool_over(op.profile, a, tool_r)) for a in alongs]
    # What is left at a place is the lowest the tool's bottom came with that place under
    # it: every centre within the tool's radius of it.
    # A wall is cut to the nearest of these steps, so a place is held to the profile a
    # step either side of it.
    gap = (end - start) / count if end > start else tool_r
    reach = max(1, math.floor(tool_r / gap + EPS))
    proud = 0.0
    for k, a in enumerate(alongs):
        left = min(floor[max(0, k - reach) : k + reach + 1])
        drawn = max(tool_over(op.profile, a, gap), radius_on(op.profile, a))
        proud = max(proud, left - drawn)
    if proud > PROUD_SAID:
        messages.append(
            f"{said}: a hollow narrower than the {fmt(w.cuts.tool.diameter)} mm tool is left "
            f"up to {fmt(round(proud, 2))} mm proud"
        )
    depth = r - min(floor)
    if depth < EPS:
        messages.append(
            f"{said}: nothing stands proud of it on stock {fmt(stock.diameter)} mm round"
        )
        return 0, False
    levels = [round(r + z, 3) for z in toolpath.passes(depth, w.cuts.step_down)]
    w.origin = (0.0, 0.0, 0.0)
    before = r
    for n, level in enumerate(levels, 1):
        # Where this pass cuts: every place the last pass left above its own radius.
        cutting = [f < before - EPS for f in floor]
        spans, i = [], 0
        while i <= count:
            if not cutting[i]:
                i += 1
                continue
            j = i
            while j < count and cutting[j + 1]:
                j += 1
            spans.append((i, j))
            i = j + 1
        w.comment(f"{label} pass {n}/{len(levels)}: {said} to z {fmt(level)}")
        for i, j in spans:
            zs = [round(max(level, floor[k]), 3) for k in range(i, j + 1)]
            w.clear()
            w.rapid(x=round(op.x + alongs[i], 3), y=0.0)
            w.plunge(zs[0])
            # Once round where it begins and where it ends, so each span's ends are square.
            _turn_cut(w, None, zs[0], 360.0)
            for k in range(i + 1, j + 1):
                _turn_cut(w, round(op.x + alongs[k], 3), zs[k - i], TURNED_STEP_DEG)
            if j > i:
                _turn_cut(w, None, zs[-1], 360.0)
        before = level
    w.clear()
    return len(levels), True


def _turn_cut(w: _RotaryWriter, x: Optional[float], z: float, da: float) -> None:
    """One line of a turned cut: A on by ``da`` degrees, with X to ``x`` and Z to ``z``
    where they change, at the F that holds the cut feed along the surface."""
    x0, z0 = w.at[0], w.at[2]
    dx = 0.0 if x is None else x - x0
    a1 = round(w.a + da, 3)
    f = wrapped_feed(dx, da, max(z, z0), w.cuts.feeds.cut)
    words = ["G1"]
    if abs(dx) > EPS:
        words.append(f"X{fmt(x)}")
    if abs(z - z0) > EPS:
        words.append(f"Z{fmt(z)}")
    words += [f"A{fmt(a1)}", f"F{fmt(round(f, 1))}"]
    w.lines.append(" ".join(words))
    w.cut_mm += math.hypot(dx, math.radians(da) * max(z, z0), z - z0)
    w.time_s += math.hypot(dx, da) / f * 60.0
    w.at = (x0 + dx, w.at[1], z)
    w.a = a1


def _centre_lines(op, tool: float) -> List[List[Tuple[float, float]]]:
    """A flat cut as the lines its centre is engraved along: a pocket round its edge,
    never cleared."""
    if op.kind == "groove":
        return [list(op.points)]
    if op.kind in ("outline", "pocket"):
        corners = [
            (op.x, op.y),
            (op.x + op.w, op.y),
            (op.x + op.w, op.y + op.h),
            (op.x, op.y + op.h),
        ]
        return [corners + [corners[0]]]
    if op.kind == "hole" and op.diameter <= tool + EPS:
        return [[(op.x, op.y)]]
    return [toolpath.circle(op.x, op.y, op.diameter / 2)]


def wrapped_of(cuts: Cuts, where: WrapOf) -> RotaryCuts:
    """A flat part's own cuts engraved wrapped round round stock: each as its centre line
    (a groove's points, an outline's or a pocket's edge, a disc's or a bored hole's
    circle, a plunged hole's point), ``where.depth`` deep, the part's X along the stock
    from ``where.x`` and its Y round it, centred on the top at A 0."""
    if where.x + cuts.stock.x > where.length + EPS:
        raise ValueError(
            f"the part is {fmt(cuts.stock.x)} long from x {fmt(where.x)}: past stock "
            f"{fmt(where.length)} mm long"
        )
    middle = cuts.stock.y / 2
    paths: List[List[Tuple[float, float]]] = []
    for op in cuts.operations:
        lines = _centre_lines(op, cuts.tool.diameter)
        paths += [[(x, round(y - middle, 3)) for x, y in line] for line in lines]
    return RotaryCuts(
        stock=RoundStock(diameter=where.diameter, length=where.length),
        tool=cuts.tool,
        feeds=cuts.feeds,
        operations=[Wrapped(paths=paths, depth=where.depth, x=where.x)],
        step_down=cuts.step_down,
        stepover=cuts.stepover,
    )


def _flats(w: _RotaryWriter, op: Flats, label: str, messages: List[str]) -> Tuple[int, bool]:
    stock = w.rotary.stock
    r = stock.diameter / 2
    h = op.across / 2
    where = f"{op.faces} flats {fmt(op.across)} across from x {fmt(op.x)} for {fmt(op.length)}"
    if h >= r - EPS:
        messages.append(
            f"{where}: no flat is cut {fmt(op.across)} across stock {fmt(stock.diameter)} mm round"
        )
        return 0, False
    if op.x + op.length > stock.length + EPS:
        messages.append(f"{where}: past the stock's {fmt(stock.length)} mm: not cut")
        return 0, False
    tool_r = w.d / 2
    x0, x1 = op.x + tool_r, op.x + op.length - tool_r
    if x1 < x0 - EPS:
        messages.append(f"{where}: shorter than the {fmt(w.cuts.tool.diameter)} mm tool: not cut")
        return 0, False
    depth = r - h
    zs = [round(r + z, 3) for z in toolpath.passes(depth, w.cuts.step_down)]
    step = max(w.d * w.cuts.stepover, EPS)
    w.origin = (0.0, 0.0, 0.0)
    for k, a in enumerate(angles(op.faces), 1):
        w.turn(a)
        w.comment(f"face {k}/{op.faces} at A {fmt(a)}")
        for n, z in enumerate(zs, 1):
            w.comment(
                f"{label} pass {n}/{len(zs)}: flat {k}/{op.faces} {fmt(op.across)} across to z {fmt(z)}"
            )
            # Across the chord the stock has at this depth, the tool's radius past each edge.
            half = math.sqrt(max(0.0, r * r - z * z)) + tool_r
            rows = max(1, math.ceil(2 * half / step - EPS)) + 1
            w.rapid(x=x0, y=round(-half - 1.0, 3))
            w.plunge(z)  # beside the stock: nothing is under the tool
            for i in range(rows):
                y = -half + 2 * half * i / (rows - 1)
                w.feed(y=round(y, 3))
                w.feed(x=x1 if i % 2 == 0 else x0)
            w.clear()
    return len(zs), True


def _reach(op) -> Optional[Tuple[float, float, float, float]]:
    """Where a flat cut reaches on its face, before the tool's radius: x0, y0, x1, y1."""
    if op.kind in ("pocket", "outline"):
        return op.x, op.y, op.x + op.w, op.y + op.h
    if op.kind in ("hole", "disc"):
        r = op.diameter / 2
        return op.x - r, op.y - r, op.x + r, op.y + r
    xs = [p[0] for p in op.points]
    ys = [p[1] for p in op.points]
    return min(xs), min(ys), max(xs), max(ys)


def _on_faces(w: _RotaryWriter, op: OnFaces, label: str, messages: List[str]) -> Tuple[int, bool]:
    stock = w.rotary.stock
    r, h = stock.diameter / 2, op.across / 2
    wide = face_width(op.across, max(op.faces, 3), stock.diameter)
    where = f"cuts on {op.faces} face{'s' if op.faces > 1 else ''} {fmt(op.across)} across"
    if h >= r - EPS:
        messages.append(
            f"{where}: no face stands {fmt(h)} from the axis of stock {fmt(stock.diameter)} mm round"
        )
        return 0, False
    tool_r = w.d / 2
    fit = []
    for o in op.operations:
        x0, y0, x1, y1 = _reach(o)
        outside = o.kind in ("outline", "disc")
        grow = tool_r if outside else 0.0
        inside = (
            x0 - grow >= -EPS
            and op.x + x1 + grow <= stock.length + EPS
            and y0 - grow >= FACE_MARGIN - EPS
            and y1 + grow <= wide - FACE_MARGIN + EPS
            and o.depth < h - FACE_MARGIN
        )
        if inside:
            fit.append(o)
        else:
            messages.append(
                f"{where}: the {o.kind} reaching {fmt(x0)},{fmt(y0)} to {fmt(x1)},{fmt(y1)}, "
                f"{fmt(o.depth)} deep, is not on a face {fmt(wide)} wide and {fmt(h)} over the axis: not cut"
            )
    if not fit:
        return 0, False
    passes = 0
    for k, a in enumerate(angles(op.faces), 1):
        w.origin = (0.0, 0.0, 0.0)
        w.turn(a)
        # The face's front-left top corner: its X at op.x, its Y at the face's front edge.
        w.origin = (op.x, -wide / 2, h)
        w.at = (w.at[0] - op.x, w.at[1] + wide / 2, w.at[2] - h)
        w.comment(f"face {k}/{op.faces} at A {fmt(a)}")
        for j, o in enumerate(fit, 1):
            n, _ = toolpath.FLAT_CUTS[o.kind](w, o, f"{label} cut {j}/{len(fit)}", messages)
            passes += n
        w.at = (w.at[0] + op.x, w.at[1] - wide / 2, w.at[2] + h)
        w.origin = (0.0, 0.0, 0.0)
    return passes, True


def on_faces_of(cuts: Cuts, where: FacesOf) -> RotaryCuts:
    """A flat part's own cuts made on each of ``where.faces`` faces of round stock: its
    tool, feeds and steps as it says them, its operations on every face, the flats that
    make the faces cut first where ``where.flats``. Its stock is the face; the length its
    cuts need along X is held to the stock's."""
    if where.x + cuts.stock.x > where.length + EPS:
        raise ValueError(
            f"the part is {fmt(cuts.stock.x)} long from x {fmt(where.x)}: past stock "
            f"{fmt(where.length)} mm long"
        )
    operations: List = []
    if where.flats:
        operations.append(
            Flats(faces=where.faces, across=where.across, x=where.x, length=cuts.stock.x)
        )
    operations.append(
        OnFaces(faces=where.faces, across=where.across, x=where.x, operations=cuts.operations)
    )
    return RotaryCuts(
        stock=RoundStock(diameter=where.diameter, length=where.length),
        tool=cuts.tool,
        feeds=cuts.feeds,
        operations=operations,
        step_down=cuts.step_down,
        stepover=cuts.stepover,
    )


def write(cuts: RotaryCuts, name: str = "part", allowance: float = 0.0) -> Toolpath:
    """The toolpath for ``cuts`` on the rotary, as ``toolpath.write`` writes a flat
    part's: a header saying the stock and the zero, the spindle started, each operation
    announced, and the rotary standing at the end as it began: back at A 0, or on to
    the whole turn it is in where it has gone round more than once."""
    stock = cuts.stock
    if stock.diameter > kit.CHUCK_REVERSE_MM[1] + EPS:
        raise ValueError(
            f"stock {fmt(stock.diameter)} mm round is wider than the rotary's chuck holds "
            f"({fmt(kit.CHUCK_REVERSE_MM[1])} mm, its jaws reversed)"
        )
    if stock.length > kit.LENGTH_WITHOUT_TAILSTOCK_MM[1] + EPS:
        raise ValueError(
            f"stock {fmt(stock.length)} mm long is longer than the rotary holds "
            f"({fmt(kit.LENGTH_WITHOUT_TAILSTOCK_MM[1])} mm without its tailstock)"
        )
    w = _RotaryWriter(cuts, allowance)
    messages: List[str] = []
    said: List[OperationSaid] = []
    t, f = cuts.tool, cuts.feeds
    w.comment(f"apothecary toolpath: {name}, on the rotary")
    w.comment(f"tool: {t.label}, {fmt(t.diameter)} mm, {t.flutes} flutes")
    if abs(allowance) > EPS:
        w.comment(f"allowance: {allowance:+.3f} mm on the tool's diameter, measured")
    w.comment(
        f"stock: {fmt(stock.diameter)} mm round, {fmt(stock.length)} long, zero on its axis "
        "at its tailstock end: the bit's tip on the tailstock centre's point, then X to the stock"
    )
    w.comment(
        f"feeds: cut {fmt(f.cut)}, plunge {fmt(f.plunge)} mm/min, {f.rpm} rpm; "
        f"{fmt(cuts.step_down)} mm a pass; A turns at Z {fmt(w.travel)}"
    )
    w.lines += ["G21", "G90", "G17", "G54"]
    w.clear()
    w.lines.append(f"M3 S{f.rpm}")
    w.lines.append(f"G4 P{fmt(toolpath.SPIN_UP_S)}")
    w.time_s += toolpath.SPIN_UP_S
    total = len(cuts.operations)
    for i, op in enumerate(cuts.operations, 1):
        label = f"op {i}/{total}"
        before = len(w.lines)
        if isinstance(op, Flats):
            n, cut = _flats(w, op, label, messages)
            words = (
                f"{op.faces} flats {fmt(op.across)} across, from x {fmt(op.x)} for {fmt(op.length)}"
            )
        elif isinstance(op, Ring):
            n, cut = _ring(w, op, label, messages)
            words = f"ring at x {fmt(op.x)}, {fmt(op.depth)} deep"
        elif isinstance(op, Helix):
            n, cut = _helix(w, op, label, messages)
            words = (
                f"helix from x {fmt(op.x)} for {fmt(op.length)}, {fmt(op.pitch)} a turn, "
                f"{fmt(op.depth)} deep"
            )
        elif isinstance(op, Wrapped):
            n, cut = _wrapped(w, op, label, messages)
            words = f"{len(op.paths)} lines wrapped from x {fmt(op.x)}, {fmt(op.depth)} deep"
        elif isinstance(op, Turned):
            n, cut = _turned(w, op, label, messages)
            words = (
                f"profile turned from x {fmt(op.x)} for {fmt(op.profile[-1][0] - op.profile[0][0])}"
            )
        else:
            n, cut = _on_faces(w, op, label, messages)
            words = f"{len(op.operations)} cuts on each of {op.faces} faces {fmt(op.across)} across, from x {fmt(op.x)}"
        said.append(
            OperationSaid(
                index=i, kind=op.kind, words=words, passes=n, lines=len(w.lines) - before, cut=cut
            )
        )
    # Back to A 0, or where the rotary has gone round more than once, on to the whole
    # turn it is in: the chuck stands as it began, and nothing is unwound.
    w.turn(0.0 if abs(w.a) <= 360.0 + EPS else math.ceil(w.a / 360.0 - EPS) * 360.0)
    # A face's cuts are said once, not once a face.
    messages = list(dict.fromkeys(messages))
    w.lines.append("M5")
    w.lines.append("M30")
    return Toolpath(
        lines=w.lines,
        operations=said,
        length_mm=round(w.cut_mm, 1),
        rapid_mm=round(w.rapid_mm, 1),
        time_s=round(w.time_s, 1),
        bounds=None,
        messages=messages,
        features=[],
    )
