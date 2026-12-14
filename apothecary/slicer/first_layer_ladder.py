"""A first-layer ladder: strips of one first layer, each laid lower than the one before,
in one print.

A printer's first-layer offset (first_layer_offset.py) is found by looking at a first
layer and stepping the nozzle. One square a print finds one step, and a print's start
(the bed's wait, the probe) is most of its time, so finding the offset a step at a time
costs a start for each. The ladder lays every step in one print: strips side by side,
the first where the probe puts the nozzle, each after it a step lower. The strip whose
lines are pressed flat into one sheet names the offset to keep.

The strips are a part, ``parts/first_layer_ladder``, drawn in OpenSCAD at one height and
sliced as any part is. ``stepped`` then lowers the nozzle strip by strip in the sliced
file: it finds the strips by where the first layer's plastic is laid along X, and sets
the nozzle's height for each before plastic is laid in it. The plastic pushed is the
slicer's own, the same for every strip, which is what a kept offset does: OrcaSlicer
moves the nozzle by ``z_offset`` and pushes the same.

Pure: text in, text out.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

LAYER = ";LAYER_CHANGE"
# The part a slice of which is stepped (apothecary/projects/parts/first_layer_ladder.py).
PART = "first_layer_ladder"
# How much lower each strip is laid than the one before it, mm: the first-layer row's step.
STEP = -0.05
# The lowest a strip is laid, mm over where the probe puts the bed: under this the
# nozzle is on the bed and nothing can leave it.
LEAST_Z = 0.04
# Plastic laid further apart than this along X is in another strip, mm. A strip's own
# lines are a line's width apart, and two strips at least the part's least gap.
APART = 2.0

_WORD = re.compile(r"([A-Z])\s*(-?\d*\.?\d+)")
_LAYER_Z = re.compile(r"^;Z:\s*([-+]?\d*\.?\d+)")


class LadderError(ValueError):
    """Why a ladder cannot be made of a file."""


@dataclass(frozen=True)
class Ladder:
    text: str
    strips: List[Tuple[float, float, float]]  # each strip's offset, and where it lies along X
    said: List[str]


def _fmt(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".")


def _move(line: str) -> Optional[Dict[str, float]]:
    """A G0 or G1 line's words, or None for any other line."""
    code = line.split(";", 1)[0].strip()
    head = code.split(None, 1)
    if not head or head[0].upper() not in ("G0", "G1"):
        return None
    return {m.group(1): float(m.group(2)) for m in _WORD.finditer(code.upper()[2:])}


def offset_said(off: float) -> str:
    if abs(off) < 1e-9:
        return "as the probe puts it"
    return f"{abs(off):g} mm {'lower' if off < 0 else 'higher'}"


def stepped(text: str, step: float = STEP) -> Ladder:
    """``text``, a slice of strips standing in a row along X, with the nozzle set
    ``step`` lower for each strip after the first, left to right. Only the first layer is
    read and changed. A slice whose first layer lies in one strip, or whose lowest strip
    would be laid on the bed, is refused."""
    lines = text.splitlines()
    marks = [i for i, line in enumerate(lines) if line.startswith(LAYER)]
    if not marks:
        raise LadderError("the file marks no layer: a ladder is made of a slicer's file")
    first = marks[0]
    end = marks[1] if len(marks) > 1 else len(lines)
    layer = next(
        (float(m.group(1)) for line in lines[first:end] for m in [_LAYER_Z.match(line)] if m), None
    )
    if layer is None:
        raise LadderError("the file does not say its first layer's height")
    # Where the first layer's plastic is laid along X: each line laid covers a stretch,
    # and stretches no further apart than APART are one strip.
    laid: List[Tuple[float, float]] = []
    x: Optional[float] = None
    for line in lines[first:end]:
        words = _move(line)
        if words is None:
            continue
        new = words.get("X", x)
        if words.get("E", 0) > 0 and ("X" in words or "Y" in words) and new is not None:
            was = new if x is None else x
            laid.append((min(was, new), max(was, new)))
        x = new
    if not laid:
        raise LadderError("the file's first layer lays no plastic")
    laid.sort()
    bands: List[List[float]] = [list(laid[0])]
    for lo, hi in laid[1:]:
        if lo - bands[-1][1] > APART:
            bands.append([lo, hi])
        else:
            bands[-1][1] = max(bands[-1][1], hi)
    if len(bands) < 2:
        raise LadderError(
            "the file's first layer lies in one strip: a ladder is a slice of strips "
            f"standing more than {APART:g} mm apart along X"
        )
    offsets = [k * step for k in range(len(bands))]
    low = layer + min(offsets)
    if low < LEAST_Z - 1e-9:
        raise LadderError(
            f"{len(bands)} strips {abs(step):g} mm apart would lay the lowest {low:g} mm over "
            f"where the probe puts the bed, under the {LEAST_Z:g} mm a nozzle needs to push "
            "plastic out: fewer strips"
        )

    def strip_of(at: float) -> int:
        return min(range(len(bands)), key=lambda k: max(bands[k][0] - at, at - bands[k][1], 0.0))

    out = lines[:first]
    x = None
    set_for: Optional[int] = None  # the strip the nozzle's height is set for
    for line in lines[first:end]:
        words = _move(line)
        if words is None:
            out.append(line)
            continue
        new = words.get("X", x)
        lays = words.get("E", 0) > 0 and ("X" in words or "Y" in words)
        if "Z" in words and not lays:
            # The slicer's own move in Z: down to the layer after a travel is down to
            # the strip's height, and any other leaves the height to be set again.
            if abs(words["Z"] - layer) < 1e-6 and new is not None:
                k = strip_of(new)
                out.append(
                    f"G1 Z{_fmt(layer + offsets[k])} ; strip {k + 1}, {offset_said(offsets[k])}"
                )
                set_for = k
            else:
                out.append(line)
                set_for = None
        else:
            if lays and new is not None:
                k = strip_of(new if x is None else (x + new) / 2)
                if set_for != k:
                    out.append(
                        f"G1 Z{_fmt(layer + offsets[k])} ; strip {k + 1}, {offset_said(offsets[k])}"
                    )
                    set_for = k
            out.append(line)
        x = new
    out += lines[end:]
    strips = [(offsets[k], bands[k][0], bands[k][1]) for k in range(len(bands))]
    said = [
        f"strip {k + 1}, x {_fmt(lo)} to {_fmt(hi)}: {offset_said(off)}"
        for k, (off, lo, hi) in enumerate(strips)
    ]
    return Ladder(
        text="\n".join(out) + ("\n" if text.endswith("\n") else ""), strips=strips, said=said
    )
