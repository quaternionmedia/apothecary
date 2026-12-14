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

What turns A while it cuts (a pattern wrapped round the stock) is the next kind of work,
and is not written here yet.
"""

from __future__ import annotations

import math
from typing import List, Optional, Tuple

from ..projects.parts import anolex_rotary_module as kit
from . import toolpath
from .models import (
    Cuts,
    FacesOf,
    Flats,
    OnFaces,
    OperationSaid,
    RotaryCuts,
    RoundStock,
    Stock,
    Toolpath,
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
    announced, and the rotary back at A 0 at the end."""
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
        else:
            n, cut = _on_faces(w, op, label, messages)
            words = f"{len(op.operations)} cuts on each of {op.faces} faces {fmt(op.across)} across, from x {fmt(op.x)}"
        said.append(
            OperationSaid(
                index=i, kind=op.kind, words=words, passes=n, lines=len(w.lines) - before, cut=cut
            )
        )
    w.turn(0.0)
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
