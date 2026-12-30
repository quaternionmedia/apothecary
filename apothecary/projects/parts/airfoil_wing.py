"""Airfoil wing -- half a wing, lofted from its root to its tip on a NACA four-digit section.

The part is its SCAD, ``parts/flight/airfoil_wing/airfoil_wing.scad``; this module mirrors
its stations and its bore, on ``apothecary.projects.airfoils``' section, for what Python has to know
without OpenSCAD -- the envelope, the bore a rod goes in, what is refused, the figures
``apothecary flight metrics`` says -- and ``tests/test_airfoil_wing_part.py`` holds the two
together through the SCAD's ``-D echo_shapes=true``.

The frame is the print's: the root's section on the bed, x aft from its quarter chord, y up
as it flies, z out along the span. That is a left half; the right one is its mirror image
in y. Each chord stands on the quarter chord's line, which leans by ``sweep`` and
``dihedral``, and is turned about it by its share of ``washout``.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Literal, Mapping, Optional, Tuple

from pydantic import BaseModel, Field, model_validator

from apothecary.gap_geometry import inside, to_boundary
from apothecary.models import BoundingBox3D, Color, PrintSettings, Vector3D
from apothecary.models.bought import INSERT_FIT, Bought
from apothecary.models.interfaces import InterfaceBase, Socket
from apothecary.projects import airfoils
from apothecary.projects.parts.base import BasePart, Preset
from apothecary.projects.parts.skeleton import ROOT

MM = {"unit": "mm"}
DEG = {"unit": "deg"}
PERCENT = {"unit": "%"}

Point3 = Tuple[float, float, float]

PIVOT = 0.25  # the quarter chord, as the SCAD's `pivot`
SKIN = 0.8  # the least left between the bore and a surface, mm: two lines of a 0.4 nozzle


class Params(BaseModel):
    """The SCAD's top-level assignments, with its defaults."""

    camber: float = Field(
        2.0,
        ge=0,
        le=9,
        description="greatest height of the camber line, in hundredths of the chord: a NACA "
        "number's first digit",
        json_schema_extra=PERCENT,
    )
    camber_at: float = Field(
        40.0,
        ge=10,
        le=90,
        description="where along the chord the camber is greatest: ten times a NACA number's "
        "second digit",
        json_schema_extra=PERCENT,
    )
    thickness: float = Field(
        12.0,
        ge=4,
        le=30,
        description="greatest thickness, in hundredths of the chord: a NACA number's last two "
        "digits",
        json_schema_extra=PERCENT,
    )
    closed: bool = Field(
        False,
        description="the trailing edge brought to a point; off, as published, it is about a "
        "400th of the chord thick at 12 %",
    )
    root_chord: float = Field(
        120.0, ge=10, le=500, description="the chord at the root", json_schema_extra=MM
    )
    tip_chord: float = Field(
        90.0, ge=10, le=500, description="the chord at the tip", json_schema_extra=MM
    )
    span: float = Field(
        160.0,
        ge=10,
        le=600,
        description="from the root to the tip: half the wing's",
        json_schema_extra=MM,
    )
    sweep: float = Field(
        0.0,
        ge=-45,
        le=45,
        description="how far the quarter chord's line leans aft",
        json_schema_extra=DEG,
    )
    dihedral: float = Field(
        0.0, ge=-15, le=30, description="how far the wing rises to its tip", json_schema_extra=DEG
    )
    washout: float = Field(
        2.0,
        ge=-10,
        le=10,
        description="how far the tip is turned nose down from the root",
        json_schema_extra=DEG,
    )
    hand: Literal["left", "right"] = Field(
        "left", description="which half it is, seen from behind"
    )
    spar: float = Field(
        5.0,
        ge=0,
        le=30,
        description="diameter of the rod the bore takes, 0 for none",
        json_schema_extra=MM,
    )
    spar_at: float = Field(
        25.0,
        ge=10,
        le=60,
        description="where along the chord the bore runs, on the camber line",
        json_schema_extra=PERCENT,
    )
    sections: int = Field(
        17,
        ge=2,
        le=121,
        description="stations the skin is drawn through, the root and the tip among them",
    )
    points: int = Field(48, ge=8, le=200, description="points along each surface")
    facets: int = Field(48, ge=12, le=180, multiple_of=12, description="sides of the bore")

    @model_validator(mode="after")
    def _drawable(self) -> "Params":
        problem = bore_problem(self)
        if problem:
            raise ValueError(problem)
        return self

    @property
    def digits(self) -> Tuple[float, float, float]:
        """The section's camber, where it is greatest and its thickness, of the chord."""
        return self.camber / 100, self.camber_at / 100, self.thickness / 100

    def chord(self, s: float) -> float:
        """The chord at the share ``s`` of the way out."""
        return self.root_chord + (self.tip_chord - self.root_chord) * s


def _placed(p: Params, q: airfoils.Point, s: float) -> Point3:
    """A point of the section on a chord of one, at the share ``s`` of the way out, in the
    left half's print frame: the SCAD's ``placed``."""
    a, z = math.radians(p.washout * s), p.span * s
    x, y = (q[0] - PIVOT) * p.chord(s), q[1] * p.chord(s)
    return (
        x * math.cos(a) - y * math.sin(a) + z * math.tan(math.radians(p.sweep)),
        x * math.sin(a) + y * math.cos(a) + z * math.tan(math.radians(p.dihedral)),
        z,
    )


def ring(p: Params, s: float) -> List[Point3]:
    """The section's corners at the share ``s`` of the way out, as the SCAD's ``ring``."""
    return [_placed(p, q, s) for q in airfoils.outline(*p.digits, p.points, p.closed)]


def shares(p: Params) -> List[float]:
    """Where each station stands, as shares of the span."""
    return [k / (p.sections - 1) for k in range(p.sections)]


def bore(p: Params) -> Tuple[Point3, Point3]:
    """The bore's ends: on the camber line at ``spar_at``, at the root and at the tip."""
    at = p.spar_at / 100
    q = (at, airfoils.camber_line(at, *p.digits[:2])[0])
    return _placed(p, q, 0.0), _placed(p, q, 1.0)


def bore_problem(p: Params) -> Optional[str]:
    """What the bore breaks through, or nothing: at each station, how near its centre the
    skin comes. A bore that leans is cut there longer than it is wide, and is measured by
    its longer half."""
    if p.spar == 0:
        return None
    start, end = bore(p)
    length = math.dist(start, end)
    half = (p.spar + INSERT_FIT) / 2 * length / p.span
    tightest = (math.inf, 0.0)
    for s in shares(p):
        at = tuple(a + (b - a) * s for a, b in zip(start[:2], end[:2], strict=True))
        skin = [(x, y) for x, y, _ in ring(p, s)]
        near, _ = to_boundary([at], skin)[0]
        tightest = min(tightest, (near if inside(at, skin) else -near, s))
    near, s = tightest
    if near >= half + SKIN:
        return None
    return (
        f"a {p.spar:g} rod at {p.spar_at:g} % of the chord leaves less than {SKIN:g} of wing "
        f"round it {p.span * s:.0f} mm out, where the chord is {p.chord(s):.0f}"
    )


class AirfoilWingPart(BasePart):
    """Half a wing on a NACA section, its envelope and its bore from the mirror."""

    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        p = Params(**(params or {}))
        up = -1 if p.hand == "right" else 1
        corners = [(x, up * y, z) for s in shares(p) for x, y, z in ring(p, s)]
        return BoundingBox3D.from_points([Vector3D(x=x, y=y, z=z) for x, y, z in corners])

    def interfaces(self, params: Optional[Mapping[str, Any]] = None) -> List[InterfaceBase]:
        p = Params(**(params or {}))
        if p.spar == 0:
            return []
        up = -1 if p.hand == "right" else 1
        (x0, y0, z0), (x1, y1, z1) = bore(p)
        return [
            Socket(
                name="spar",
                position=Vector3D(x=x0, y=up * y0, z=z0),
                normal=Vector3D(x=x0 - x1, y=up * (y0 - y1), z=z0 - z1),
                diameter=p.spar + INSERT_FIT,
                depth=math.dist((x0, y0, z0), (x1, y1, z1)),
                source="drawn",
                notes="runs through to the tip",
            )
        ]

    def bought(self, params: Optional[Mapping[str, Any]] = None) -> List[Bought]:
        p = Params(**(params or {}))
        if p.spar == 0:
            return []
        return [
            Bought(
                name="spar rod",
                count=1,
                diameter=p.spar,
                length=math.dist(*bore(p)),
                goes_in=["spar"],
                notes="this half's length; one rod through both halves is twice it, where the "
                "bores are in line: no sweep and no dihedral",
            )
        ]


PRESETS = {
    "naca_0012": Preset(
        description="NACA 0012, symmetrical: a tail, or a section to check against",
        params={"camber": 0.0, "thickness": 12.0},
    ),
    "naca_4412": Preset(
        description="NACA 4412, twice the default's camber: more lift, slower",
        params={"camber": 4.0, "camber_at": 40.0, "thickness": 12.0},
    ),
    "swept": Preset(
        description="swept 25 degrees with 3 of dihedral, on a thinner tip",
        params={"sweep": 25.0, "dihedral": 3.0, "tip_chord": 80.0},
    ),
}


def create(metadata_root: Path) -> AirfoilWingPart:
    folder = metadata_root / "parts" / "flight"
    return AirfoilWingPart(
        name="airfoil_wing",
        source_file=folder / "airfoil_wing" / "airfoil_wing.scad",
        description="Half a wing on a NACA four-digit section, tapered, swept, raised and "
        "twisted by its parameters, bored for a rod",
        params_model=Params,
        category="rc",
        tags=["rc", "flight", "wing", "airfoil", "naca"],
        readme_path=folder / "README.md",
        preview_color=Color.from_hex("#6FA8DC"),
        print_settings=PrintSettings(
            nozzle_diameter=0.4, layer_height=0.2, wall_thickness=SKIN, tolerance=0.2
        ),
        rest={"print": False},
        presets=PRESETS,
    )


DEFAULT = create(ROOT)

__all__ = ["DEFAULT", "AirfoilWingPart", "PRESETS", "Params", "bore", "create", "ring", "shares"]
