"""A word round a bar: its letters' single strokes engraved wrapped round round stock on
the router's rotary. The word runs along the stock from ``x``, its letters standing round
it, centred on the top at A 0; each stroke is cut ``depth`` into the surface by an end
mill ``stroke`` across, which is the tool it is cut with (``apothecary/cam/letters.py``,
``apothecary/cam/rotary.py``).

It is drawn in Python from the same strokes its toolpath follows: the bar, and a groove
along each stroke, so what is drawn is what is cut. ``parts/rotary_text/rotary_text.scad``
is that drawing at the defaults, rewritten by
``apothecary parts render rotary_text -o parts/rotary_text/rotary_text.scad``.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from apothecary.booleans import Difference, Hull, Union
from apothecary.core import OpenSCADObject
from apothecary.models import BoundingBox3D, Color, Vector3D
from apothecary.primitives import Cylinder, Sphere
from apothecary.transforms import Rotate, Translate

from . import anolex_rotary_module as kit
from .base import BasePart
from .skeleton import ROOT

MM = {"unit": "mm"}
DRAWN_STEP_DEG = 10.0  # a stroke round the bar is drawn in pieces this many degrees at most


class Params(BaseModel):
    """The word, its size, the bar it is cut round and how deep."""

    text: str = Field("APOTHECARY", min_length=1, max_length=40, description="The word")
    height: float = Field(
        8.0, ge=3, le=40, description="The letters, high, round the bar", json_schema_extra=MM
    )
    diameter: float = Field(
        30.0,
        ge=10,
        le=kit.CHUCK_REVERSE_MM[1],
        description="The round stock, across",
        json_schema_extra=MM,
    )
    length: float = Field(
        120.0,
        ge=30,
        le=kit.LENGTH_WITH_TAILSTOCK_MM[1],
        description="The stock, long",
        json_schema_extra=MM,
    )
    x: float = Field(
        10.0,
        ge=0,
        le=200,
        description="Where the word begins, from the tailstock end",
        json_schema_extra=MM,
    )
    depth: float = Field(
        0.8, ge=0.2, le=3, description="How deep each stroke is", json_schema_extra=MM
    )
    stroke: float = Field(
        1.5,
        ge=0.5,
        le=6,
        description="The strokes, wide: the end mill they are cut with",
        json_schema_extra=MM,
    )

    @field_validator("text")
    @classmethod
    def _letters_it_has(cls, text: str) -> str:
        from apothecary.cam import letters

        missing = letters.unknown(text)
        if missing:
            raise ValueError(
                f"no strokes for {' '.join(repr(c) for c in missing)}: letters, digits, a "
                "space and - . ! ? : ' / are cut"
            )
        return text

    @model_validator(mode="after")
    def _the_word_is_on_the_bar(self) -> "Params":
        from apothecary.cam import letters

        long = letters.width(self.text, self.height)
        if self.x + long > self.length:
            raise ValueError(
                f"{self.text!r} at {self.height:g} high runs {long:g} mm from {self.x:g}: past the "
                f"stock's {self.length:g} mm"
            )
        if self.height > math.pi * self.diameter / 2:
            raise ValueError(
                f"letters {self.height:g} high are more than half round stock {self.diameter:g} mm across"
            )
        return self


def paths(p: Params) -> List[List[tuple]]:
    """The word's strokes on the surface unrolled: X along the stock from ``p.x``, Y round
    it, the letters centred on the top."""
    from apothecary.cam import letters

    return [
        [(round(x, 3), round(y - p.height / 2, 3)) for x, y in stroke]
        for stroke in letters.strokes(p.text, p.height)
    ]


def _on_bar(x: float, round_mm: float, surface: float, radius: float) -> Vector3D:
    """A point on the surface unrolled, ``round_mm`` round a surface ``surface`` from the
    axis, placed ``radius`` from it: the bar along X, its top at A 0 on +Z. The angle is
    the surface's, as the toolpath turns it (``rotary._wrapped``)."""
    a = round_mm / surface
    return Vector3D(x=x, y=radius * math.sin(a), z=radius * math.cos(a))


class RotaryTextPart(BasePart):
    """The bar, with a groove along each of the word's strokes."""

    def geometry(self, params: Mapping[str, Any]) -> OpenSCADObject:
        p = Params(**params)
        r = p.diameter / 2
        ball = p.stroke / 2
        centre = r - p.depth + ball  # a groove's round bottom the depth under the surface
        bar = Rotate(a=Vector3D(x=0, y=90, z=0), children=[Cylinder(h=p.length, r=r, fn=96)])
        grooves = []
        for path in paths(p):
            points = (
                [(p.x + x, y) for x, y in path]
                if len(path) > 1
                else [(p.x + path[0][0], path[0][1])] * 2
            )
            for (x0, y0), (x1, y1) in zip(points[:-1], points[1:], strict=True):
                turn = abs(y1 - y0) / r * 180 / math.pi
                pieces = max(1, math.ceil(turn / DRAWN_STEP_DEG))
                for k in range(pieces):
                    a = [x0 + (x1 - x0) * k / pieces, y0 + (y1 - y0) * k / pieces]
                    b = [x0 + (x1 - x0) * (k + 1) / pieces, y0 + (y1 - y0) * (k + 1) / pieces]
                    grooves.append(
                        Hull(
                            children=[
                                Translate(
                                    v=_on_bar(a[0], a[1], r, centre),
                                    children=[Sphere(r=ball, fn=12)],
                                ),
                                Translate(
                                    v=_on_bar(b[0], b[1], r, centre),
                                    children=[Sphere(r=ball, fn=12)],
                                ),
                            ]
                        )
                    )
        return Difference(children=[bar, Union(children=grooves)])

    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        p = Params(**(params or {}))
        r = p.diameter / 2
        return BoundingBox3D(
            min_point=Vector3D(x=0.0, y=-r, z=-r), max_point=Vector3D(x=p.length, y=r, z=r)
        )

    def cuts(self, params: Optional[Mapping[str, object]] = None):
        """The word's strokes, engraved wrapped round the stock with an end mill the
        strokes' width: a part that names its tool, so it is cut only where that is the
        one fitted, as a small badge is."""
        from apothecary.cam.models import RotaryCuts, RoundStock, Tool, Wrapped

        p = Params(**(params or {}))
        return RotaryCuts(
            stock=RoundStock(diameter=p.diameter, length=p.length),
            tool=Tool(diameter=p.stroke, flutes=2, label=f"{p.stroke:g} mm engraving end mill"),
            operations=[Wrapped(paths=paths(p), depth=p.depth, x=p.x, name=None)],
            step_down=p.depth,
        )


def create(root: Path) -> BasePart:
    return RotaryTextPart(
        name="rotary_text",
        source_file=root / "parts" / "rotary_text" / "rotary_text.scad",
        description="A word engraved round a bar on the router's rotary, in single strokes "
        "(Python parametric)",
        params_model=Params,
        category="coupon",
        tags=["router", "cnc", "rotary", "text", "python"],
        readme_path=root / "parts" / "rotary_text" / "README.md",
        preview_color=Color.from_hex("#d8b07a"),
    )


DEFAULT = create(ROOT)
