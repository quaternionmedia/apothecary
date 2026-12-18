"""A badge: a plate, the marks engraved in it, and how deep.

Its frame is the plate's: the plate's box from (0, 0, 0), its top at z = thickness, so
the middle of the plate is at half its width and half its height. A mark's place is
measured from that middle.

``ink`` is every mark's ink as one. ``geometry`` is the badge as OpenSCAD draws it
(``apothecary/badges/scad.py``), and ``problems`` what is wrong with it as drawn
(``apothecary/badges/problems.py``): each is read from the same ink, so what is drawn,
what is checked and what is said are one thing.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from pydantic import BaseModel, Field

from apothecary.models import BoundingBox3D, Vector3D

from .ink import Ink
from .marks import Mark
from .plates import Plate


class Badge(BaseModel):
    """Marks engraved ``depth`` into a plate, or ``raised`` that high above it."""

    plate: Plate = Field(default_factory=Plate)
    marks: List[Mark] = Field(default_factory=list)
    depth: float = Field(2.0, gt=0, description="How deep the marks are engraved")
    raised: bool = Field(
        False, description="The marks stand up from the plate in relief, `depth` high"
    )

    @property
    def middle(self) -> Tuple[float, float]:
        """The middle of the plate, in the badge's frame."""
        return (self.plate.width / 2, self.plate.height / 2)

    def ink(self) -> Ink:
        """Every mark's ink as one, from the middle of the plate. Each mark is joined by
        its own font's rule first: two fonts need not draw the same way round."""
        ink = Ink()
        for mark in self.marks:
            ink = ink.also(mark.placed())
        return ink

    def engraved(self) -> Ink:
        """What is cut into the plate: the ink, its pieces that touch drawn apart."""
        return self.ink().parted()

    def bounds(self) -> BoundingBox3D:
        return BoundingBox3D(
            min_point=Vector3D(x=0.0, y=0.0, z=0.0),
            max_point=Vector3D(
                x=self.plate.width,
                y=self.plate.height,
                z=self.plate.thickness + (self.depth if self.raised and self.marks else 0.0),
            ),
        )

    def geometry(self):
        """The badge as an OpenSCAD object."""
        from .scad import BadgeScad

        return BadgeScad(badge=self)

    def problems(
        self, nozzle: Optional[float] = None, tool: Optional[float] = None, **rules: float
    ):
        """What is wrong with the badge as drawn (``apothecary/badges/problems.py``).
        ``rules`` are the numbers a person may set for it: ``heavy_stroke``,
        ``heavy_gap``."""
        from .problems import problems

        return problems(self, nozzle=nozzle, tool=tool, **rules)
