"""A first-layer ladder: strips one first layer thick, each laid lower than the one
before it, so one print shows a printer's first layer at every step of its first-layer
offset (``apothecary/slicer/first_layer_ladder.py``, ``first_layer_offset.py``).

The part is the strips, all at one height, and declares the first layer as
``bed_shims`` prints it: the bed probed first, no brim and no skirt. The slice of it is
what steps the nozzle.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

from pydantic import BaseModel, Field

from apothecary.models import BoundingBox3D, Color, PrintSettings, Vector3D

from .base import BasePart
from .skeleton import ROOT

MM = {"unit": "mm"}
FIRST_LAYER = 0.2  # the printer profile's first layer, and the SCAD's `height`
NAME = "first_layer_ladder"


class Params(BaseModel):
    """The ladder's strips, the SCAD's variables of the same names."""

    steps: int = Field(4, ge=2, le=8, description="How many strips, the first as the probe puts it")
    strip_width: float = Field(
        16.0, ge=8, le=40, description="A strip across X", json_schema_extra=MM
    )
    strip_length: float = Field(
        40.0, ge=20, le=120, description="A strip along Y", json_schema_extra=MM
    )
    gap: float = Field(6.0, ge=4, le=20, description="Between two strips", json_schema_extra=MM)


class FirstLayerLadderPart(BasePart):
    """A row of strips, each a first layer thick."""

    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        p = Params(**(params or {}))
        return BoundingBox3D(
            min_point=Vector3D(x=0.0, y=0.0, z=0.0),
            max_point=Vector3D(
                x=p.steps * p.strip_width + (p.steps - 1) * p.gap, y=p.strip_length, z=FIRST_LAYER
            ),
        )


def create(root: Path) -> BasePart:
    return FirstLayerLadderPart(
        name=NAME,
        source_file=root / "parts" / NAME / f"{NAME}.scad",
        description="Strips one first layer thick, each laid lower than the last in one "
        "print: what a printer's first-layer offset is found from",
        params_model=Params,
        category="calibration",
        tags=["printer", "first layer", "calibration"],
        readme_path=root / "parts" / NAME / "README.md",
        preview_color=Color.from_hex("#5b8def"),
        # The first layer as bed_shims prints it: probed first, no brim, no skirt.
        print_settings=PrintSettings(
            nozzle_diameter=0.4,
            layer_height=FIRST_LAYER,
            brim_width=0.0,
            skirt_loops=0,
            levelling="probe-each-print",
        ),
    )


DEFAULT = create(ROOT)
