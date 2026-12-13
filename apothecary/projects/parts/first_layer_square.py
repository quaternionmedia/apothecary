"""A one-layer square: what a printer's first layer is read from, for its first-layer
offset (``apothecary/slicer/first_layer_offset.py``).

The square is one first layer thick, and declares the first layer as ``bed_shims`` prints
it: the bed probed first, no brim and no skirt. So what it shows is the layer a shim's
is, and an offset found on it is the one a shim is printed with.

It is drawn for the nozzle that prints it (``for_nozzle``). An offset is kept for each
bore, so the square is sliced on any: it declares the bore fitted to its printer and is
as thick as the first layer that printer's slicer lays with it. As shipped that is a
0.4 mm nozzle and a 0.2 mm layer.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from pydantic import BaseModel, Field

from apothecary.models import BoundingBox3D, Color, PrintSettings, Vector3D

from .base import BasePart
from .skeleton import ROOT

MM = {"unit": "mm"}
FIRST_LAYER = 0.2  # the printer profile's first layer, and the SCAD's `height`


NOZZLE = 0.4  # the nozzle it is drawn for as shipped


class Params(BaseModel):
    """The square's side and how thick it is, the SCAD's variables of the same names."""

    size: float = Field(50.0, ge=20, le=150, description="The square's side", json_schema_extra=MM)
    height: float = Field(
        FIRST_LAYER,
        ge=0.04,
        le=0.8,
        description="One first layer: the printer's, with the nozzle that prints it",
        json_schema_extra=MM,
    )


def _settings(bore: float, layer: float) -> PrintSettings:
    """The first layer as bed_shims prints it: probed first, no brim, no skirt."""
    return PrintSettings(
        nozzle_diameter=bore,
        layer_height=layer,
        brim_width=0.0,
        skirt_loops=0,
        levelling="probe-each-print",
    )


class FirstLayerSquarePart(BasePart):
    """One square, a first layer thick."""

    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        p = Params(**(params or {}))
        return BoundingBox3D(
            min_point=Vector3D(x=0.0, y=0.0, z=0.0),
            max_point=Vector3D(x=p.size, y=p.size, z=p.height),
        )

    def for_nozzle(
        self, bore: float, layer: Optional[float] = None
    ) -> Tuple[Dict[str, float], PrintSettings]:
        """The square for a nozzle of ``bore``: one first layer of that printer thick
        (``layer``, the shipped 0.2 mm where none is said), declaring that bore."""
        layer = FIRST_LAYER if layer is None else float(layer)
        params = {} if abs(layer - FIRST_LAYER) < 1e-9 else {"height": layer}
        return params, _settings(bore, layer)


def create(root: Path) -> BasePart:
    return FirstLayerSquarePart(
        name="first_layer_square",
        source_file=root / "parts" / "first_layer_square" / "first_layer_square.scad",
        description="A square one first layer thick, printed with the bed probed first: "
        "what a printer's first-layer offset is read from",
        params_model=Params,
        category="calibration",
        tags=["printer", "first layer", "calibration"],
        readme_path=root / "parts" / "first_layer_square" / "README.md",
        preview_color=Color.from_hex("#5b8def"),
        print_settings=_settings(NOZZLE, FIRST_LAYER),
    )


DEFAULT = create(ROOT)
