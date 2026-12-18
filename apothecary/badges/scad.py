"""A badge as OpenSCAD draws it: its plate, and its ink engraved.

The SCAD holds no rule of its own. The plate's edge, its hanging hole and the ink are
the closed lines the badge already has (``apothecary/badges/ink.py``), written as
polygons: the plate one polygon with its hole, the ink a polygon for each of its pieces
with that piece's holes. Nothing in it is a font's, so it renders the same on any
machine, and what it draws is what the badge's problems were read from.
"""

from __future__ import annotations

from typing import List

from apothecary.core import OpenSCADObject

from .badge import Badge
from .ink import Ink, Shape

# How far above the plate's top the cut that engraves it starts, mm: clear of the top
# face, so no face of the cut lies in it.
OVER = 1.0


def number(value: float) -> str:
    """A length as the SCAD writes it: to a tenth of a micrometre, no trailing noughts."""
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def polygon(shape: Shape) -> str:
    """One piece as OpenSCAD's ``polygon``: its points, and for a piece with holes the
    path round it and round each of them."""
    if not shape.holes:
        return f"polygon([{', '.join(f'[{number(x)}, {number(y)}]' for x, y in shape.outer)}]);"
    points: List[str] = []
    paths: List[str] = []
    for line in (shape.outer, *shape.holes):
        first = len(points)
        points.extend(f"[{number(x)}, {number(y)}]" for x, y in line)
        paths.append("[" + ", ".join(str(first + k) for k in range(len(line))) + "]")
    return f"polygon(points = [{', '.join(points)}], paths = [{', '.join(paths)}]);"


def flat(ink: Ink, indent: str) -> str:
    """The ink as a flat OpenSCAD shape: a polygon for each of its pieces."""
    drawn = [polygon(shape) for shape in ink.shapes()]
    if len(drawn) == 1:
        return f"{indent}{drawn[0]}"
    return "\n".join([f"{indent}union() {{", *(f"{indent}  {p}" for p in drawn), f"{indent}}}"])


class BadgeScad(OpenSCADObject):
    """The badge's SCAD, generated: read and downloaded, and never the source."""

    badge: Badge

    def render(self) -> str:
        badge = self.badge
        plate = badge.plate
        cx, cy = badge.middle
        engraved = badge.engraved()
        lines = [
            self._comment().rstrip("\n"),
            "// A badge, generated from its numbers (apothecary/badges). The plate's edge and",
            "// what is engraved in it are closed lines, written here as points: the ink is",
            "// every mark's, joined as its font fills it.",
            f"translate([{number(cx)}, {number(cy)}, 0])",
        ]
        if plate.edge == "square":
            solid = [
                "// The plate, and its hanging hole where it has one.",
                f"linear_extrude(height = {number(plate.thickness)})",
                flat(plate.face(), "  "),
            ]
        else:
            # A rounded or domed edge: the plate in steps from the bottom up, each a
            # layer of its top drawn in from the edge (Plate.steps).
            solid = [f"// The plate, its edge {plate.edge} {number(plate.edge_size)}, in steps.", "union() {"]
            for low, high, inset in plate.steps():
                solid += [
                    f"  translate([0, 0, {number(low)}])",
                    f"  linear_extrude(height = {number(high - low)})",
                    f"  offset(delta = -{number(inset)})" if inset else "",
                    flat(plate.face(), "    "),
                ]
            solid.append("}")
            solid = [line for line in solid if line]
        if not engraved:
            lines.extend(f"  {line}" if i else line for i, line in enumerate(solid))
            return "\n".join(line for line in lines if line)
        if badge.raised:
            lines.append("union() {")
            lines.extend(f"  {line}" for line in solid)
            lines.extend(
                [
                    f"  // The ink, raised {number(badge.depth)} above the top, in relief.",
                    f"  translate([0, 0, {number(plate.top)}])",
                    f"  linear_extrude(height = {number(badge.depth)})",
                    flat(engraved, "    "),
                    "}",
                ]
            )
            return "\n".join(line for line in lines if line)
        floor = plate.thickness - badge.depth
        lines.append("difference() {")
        lines.extend(f"  {line}" for line in solid)
        lines.extend(
            [
                f"  // The ink, engraved {number(badge.depth)} into the top.",
                f"  translate([0, 0, {number(floor)}])",
                f"  linear_extrude(height = {number(plate.top - floor + OVER)})",
                flat(engraved, "    "),
                "}",
            ]
        )
        return "\n".join(line for line in lines if line)
