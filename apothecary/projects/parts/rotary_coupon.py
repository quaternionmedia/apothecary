"""The rotary coupon: flats round a round bar, and a hole in each, cut on the router's
rotary. Its SCAD draws the bar the cuts leave; this wrapper says the cuts that make it
(``cuts``), which the rotary's toolpath is written from (``apothecary/cam/rotary.py``).

It is the rotary's first piece, as the router coupon is the router's. The flats are cut
with the rotary turned to each in turn, and the holes are a part's own cuts made on each
face. Across two opposite flats, as calipers read it, is twice the flats' distance from
the axis: more than designed says the work zero's Z stands above the axis, a pair of
flats unequal says its Y is off the axis, and flats not square to each other say the
rotary turns more or less than it is told (``$103``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Mapping, Optional

from pydantic import BaseModel, Field, model_validator

from apothecary.models import BoundingBox3D, Color, Vector3D

from . import anolex_rotary_module as kit
from .base import BasePart
from .skeleton import ROOT

MM = {"unit": "mm"}


class Params(BaseModel):
    """The coupon's sizes, each the SCAD's variable of the same name."""

    diameter: float = Field(
        30.0,
        ge=10,
        le=kit.CHUCK_REVERSE_MM[1],
        description="The round stock, across",
        json_schema_extra=MM,
    )
    length: float = Field(
        80.0,
        ge=30,
        le=kit.LENGTH_WITH_TAILSTOCK_MM[1],
        description="The stock, long",
        json_schema_extra=MM,
    )
    faces: int = Field(4, ge=2, le=12, description="How many flats round it")
    across: float = Field(
        22.0, ge=5, le=58, description="Across two opposite flats", json_schema_extra=MM
    )
    flat_x: float = Field(
        10.0,
        ge=0,
        le=100,
        description="Where the flats begin, from the tailstock end",
        json_schema_extra=MM,
    )
    flat_length: float = Field(
        50.0, ge=10, le=180, description="The flats, long", json_schema_extra=MM
    )
    hole: float = Field(
        6.0,
        ge=0,
        le=10,
        description="A hole in each flat, across; 0 for none",
        json_schema_extra=MM,
    )
    hole_depth: float = Field(
        1.5, ge=0.5, le=5, description="The holes, deep", json_schema_extra=MM
    )

    @model_validator(mode="after")
    def _a_coupon_holds_together(self) -> "Params":
        if self.across >= self.diameter:
            raise ValueError(
                f"flats {self.across:g} across cut nothing from stock {self.diameter:g} mm round"
            )
        if self.flat_x + self.flat_length > self.length:
            raise ValueError(
                f"flats from {self.flat_x:g} for {self.flat_length:g} run past the stock's "
                f"{self.length:g} mm"
            )
        return self


class RotaryCouponPart(BasePart):
    """A round bar with flats and a hole in each, cut on the rotary."""

    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        p = Params(**(params or {}))
        r = p.diameter / 2
        return BoundingBox3D(
            min_point=Vector3D(x=0.0, y=-r, z=-r), max_point=Vector3D(x=p.length, y=r, z=r)
        )

    def cuts(self, params: Optional[Mapping[str, object]] = None):
        """The flats first, each turned to in turn, then a hole in the middle of each
        flat, the part's own cut made on each face. The holes are measured for nothing;
        the flats are measured across, as the module's docstring says."""
        from apothecary.cam.models import Flats, Hole, OnFaces, RotaryCuts, RoundStock

        p = Params(**(params or {}))
        operations = [
            Flats(faces=p.faces, across=p.across, x=p.flat_x, length=p.flat_length, name="flats")
        ]
        if p.hole > 0:
            from apothecary.cam.rotary import face_width

            wide = face_width(p.across, max(p.faces, 3), p.diameter)
            operations.append(
                OnFaces(
                    faces=p.faces,
                    across=p.across,
                    x=p.flat_x,
                    operations=[
                        Hole(x=p.flat_length / 2, y=wide / 2, diameter=p.hole, depth=p.hole_depth)
                    ],
                )
            )
        return RotaryCuts(
            stock=RoundStock(diameter=p.diameter, length=p.length), operations=operations
        )


def create(root: Path) -> BasePart:
    return RotaryCouponPart(
        name="rotary_coupon",
        source_file=root / "parts" / "rotary_coupon" / "rotary_coupon.scad",
        description="A round bar with flats and a hole in each, cut on the router's rotary",
        params_model=Params,
        category="coupon",
        tags=["router", "cnc", "coupon", "test", "rotary"],
        readme_path=root / "parts" / "rotary_coupon" / "README.md",
        preview_color=Color.from_hex("#d8b07a"),
    )


DEFAULT = create(ROOT)
