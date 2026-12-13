"""A first-layer ladder: strips of one first layer, each laid lower than the one before,
in one print.

A printer's first-layer offset (first_layer_offset.py) is found by looking at a first
layer and stepping the nozzle. One square a print finds one step, and a print's start
(the bed's wait, the probe) is most of its time, so finding the offset a step at a time
costs a start for each. The ladder lays every step in one print: strips side by side,
the first where the probe puts the nozzle, each after it a step lower. The strip whose
lines are pressed flat into one sheet names the offset to keep.

It is made from a kept slice of a one-layer part for the same printer: the slice's own
start (its heat, its homing, its probe, its prime) and its own end are kept as they
are, and its layers are replaced by the strips. Each strip pushes the plastic a first
layer of the slice's height asks for, whatever height it is laid at, which is what a
kept offset does: OrcaSlicer moves the nozzle by ``z_offset`` and pushes the same.

Pure: text in, text out.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Sequence, Tuple

LAYER = ";LAYER_CHANGE"
END = "; filament end gcode"
# The offsets a ladder lays unless told others, mm: where the probe puts the nozzle,
# then lower. None is higher: a nozzle that stands high is what a ladder is asked for.
STEPS: Tuple[float, ...] = (0.0, -0.05, -0.10, -0.15)
# The lowest a strip is laid, mm over where the probe puts the bed: under this the
# nozzle is on the bed and nothing can leave it.
LEAST_Z = 0.04


class LadderError(ValueError):
    """Why a ladder cannot be made of a file, or of the steps asked."""


@dataclass(frozen=True)
class Ladder:
    text: str
    strips: List[Tuple[float, float, float, float, float]]  # offset, x0, x1, y0, y1
    said: List[str]


def _fmt(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".")


def ladder(
    text: str,
    steps: Sequence[float] = STEPS,
    *,
    layer: float = 0.2,
    width: float = 0.45,
    filament: float = 1.75,
    flow: float = 0.98,
    at: Tuple[float, float] = (60.0, 60.0),
    strip: Tuple[float, float] = (16.0, 40.0),
    gap: float = 6.0,
    speed: float = 25.0,
    retract: float = 2.0,
) -> Ladder:
    """``text``, a kept slice, with its layers replaced by one strip for each of
    ``steps``, left to right from ``at``, each ``strip`` wide and long and ``gap`` apart."""
    lines = text.splitlines()
    first = next((i for i, line in enumerate(lines) if line.startswith(LAYER)), None)
    if first is None:
        raise LadderError("the file marks no layer: a ladder is made of a slicer's file")
    end = next((i for i, line in enumerate(lines) if line.startswith(END)), None)
    if end is None or end < first:
        raise LadderError("the file has no end block to keep")
    if not steps:
        raise LadderError("a ladder has at least one step")
    for off in steps:
        if layer + off < LEAST_Z - 1e-9:
            raise LadderError(
                f"a strip {abs(off):g} mm lower would be laid {layer + off:g} mm over where "
                f"the probe puts the bed, under the {LEAST_Z:g} mm a nozzle needs to push "
                "plastic out"
            )
    e_per_mm = width * layer / (math.pi * (filament / 2) ** 2) * flow
    wide, long = strip
    passes = int(wide // width) + 1
    body: List[str] = [LAYER, f";Z:{_fmt(layer)}", f";HEIGHT:{_fmt(layer)}", "G92 E0"]
    strips = []
    said = []
    for n, off in enumerate(steps):
        x0 = at[0] + n * (wide + gap)
        y0, y1 = at[1], at[1] + long
        z = layer + off
        strips.append((off, x0, x0 + (passes - 1) * width, y0, y1))
        body += [
            f"; strip {n + 1} of {len(steps)}: {_fmt(abs(off))} mm "
            f"{'lower than' if off < 0 else 'higher than' if off > 0 else 'as'} the probe "
            f"puts the nozzle{'' if off else ' (no offset)'}",
            f"G1 E-{_fmt(retract)} F1800",
            f"G1 Z{_fmt(layer + 0.6)} F600",
            f"G1 X{_fmt(x0)} Y{_fmt(y0)} F6000",
            f"G1 Z{_fmt(z)} F600",
            f"G1 E{_fmt(retract)} F1800",
            f"G1 F{_fmt(speed * 60)}",
        ]
        y = y0
        for k in range(passes):
            x = x0 + k * width
            if k:
                body.append(f"G1 X{_fmt(x)} E{e_per_mm * width:.5f}")
            y = y1 if y == y0 else y0
            body.append(f"G1 Y{_fmt(y)} E{e_per_mm * long:.5f}")
        said.append(
            f"strip {n + 1}, x {_fmt(x0)} to {_fmt(x0 + (passes - 1) * width)}: "
            + (
                f"{abs(off):g} mm lower"
                if off < 0
                else f"{off:g} mm higher"
                if off > 0
                else "as the probe puts it"
            )
        )
    body += [f"G1 E-{_fmt(retract)} F1800", f"G1 Z{_fmt(layer + 5)} F600"]
    out = lines[:first] + body + lines[end:]
    return Ladder(text="\n".join(out) + "\n", strips=strips, said=said)
