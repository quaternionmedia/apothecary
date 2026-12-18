"""A plate: what a badge's marks are engraved in.

Round, or a rectangle with rounded corners, with a thickness, and a hole to hang it by
where one is asked for: at the top of a round plate, at the left end of a rectangle.
Its outline and its hole are ink (``apothecary/badges/ink.py``), about the middle of the
plate, so a mark is checked against the same lines the plate is drawn from.
"""

from __future__ import annotations

import math
from typing import Literal, Optional, Tuple

from pydantic import BaseModel, Field

from .ink import Ink, circle

# Straight pieces a circle is drawn in: a round plate, a corner's four quarters, a hole.
CIRCLE = 96
# A hanging hole's edge is this far in from the plate's at least, or its own radius.
HANG_EDGE = 1.0
# A rectangle's corner: a quarter of its height, and no more than this.
CORNER = 6.0


def hang_edge(hole: float) -> float:
    """How far a hanging hole's edge is in from the plate's: as far as its own radius."""
    return max(HANG_EDGE, hole / 2)


class Plate(BaseModel):
    """A plate ``width`` by ``height``; a round one is as wide as it is high."""

    shape: Literal["round", "rounded"] = "round"
    width: float = Field(80.0, gt=0)
    height: float = Field(80.0, gt=0)
    thickness: float = Field(6.0, gt=0)
    hang_hole: float = Field(0.0, ge=0, description="A hole to hang it by, across: 0 for none")

    @classmethod
    def round(cls, diameter: float, thickness: float, hang_hole: float = 0.0) -> "Plate":
        return cls(
            shape="round", width=diameter, height=diameter, thickness=thickness, hang_hole=hang_hole
        )

    @classmethod
    def rounded(
        cls, width: float, height: float, thickness: float, hang_hole: float = 0.0
    ) -> "Plate":
        return cls(
            shape="rounded", width=width, height=height, thickness=thickness, hang_hole=hang_hole
        )

    @property
    def corner(self) -> float:
        """A rectangle's corner radius."""
        return min(self.height / 4, CORNER)

    def outline(self) -> Ink:
        """The plate's edge, about its middle."""
        if self.shape == "round":
            return Ink([circle(0.0, 0.0, self.width, CIRCLE)])
        c, w, h = self.corner, self.width / 2, self.height / 2
        quarter = CIRCLE // 4
        line = []
        # Each corner's quarter circle in turn, anticlockwise from the right side's top.
        for k, (cx, cy) in enumerate(
            ((w - c, h - c), (c - w, h - c), (c - w, c - h), (w - c, c - h))
        ):
            for i in range(quarter + 1):
                a = math.pi / 2 * (k + i / quarter)
                line.append((cx + c * math.cos(a), cy + c * math.sin(a)))
        return Ink([line])

    def hole_at(self) -> Optional[Tuple[float, float]]:
        """The hanging hole's centre, from the middle of the plate; None with no hole."""
        if not self.hang_hole:
            return None
        inside = hang_edge(self.hang_hole) + self.hang_hole / 2
        if self.shape == "round":
            return (0.0, round(self.width / 2 - inside, 3))
        return (round(inside - self.width / 2, 3), 0.0)

    def hole(self) -> Ink:
        """The hanging hole; no ink with none."""
        at = self.hole_at()
        return Ink([circle(at[0], at[1], self.hang_hole, CIRCLE)]) if at else Ink()

    def face(self) -> Ink:
        """The plate's top: all within its edge and outside its hole."""
        return self.outline().less(self.hole())
