"""AnoleX 4th Axis Rotary Module -- the rotary axis sold for the router, as its maker has it.

The figures here are the maker's manual's for the kit
(``parts/anolex_rotary_module/manual.json`` says which page each is on): what the router's
controller must be set to for it, how far its chuck and tailstock hold, and where the line
it turns about stands. They were read from the manual and have not been checked at the
machine; ``governance/qm/project/bench-checklist.md`` has the checks. The firmware's settings write, the
jog's bounds and the rotary toolpaths read them from here, so a figure checked and
corrected is corrected once.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from pydantic import BaseModel, Field

from apothecary.models import BoundingBox3D, Color, Vector3D

from .base import BasePart
from .skeleton import ROOT

AXIS = "A"
"""The letter the router's controller turns it by: its own socket, A-Motor (page 05)."""

SETTINGS: Dict[int, float] = {
    103: 444.444,  # steps per degree: 50:1 x 200 steps x 16 microsteps / 360 (page 08)
    113: 3000.0,  # the most degrees a minute (page 09: 1000 as shipped, set to 3000)
    123: 200.0,  # degrees a second squared, as the console shows it (pages 10, 11)
}
"""The controller's settings for the axis, as the manual has a person type them. The
counted unit is the degree: Grbl counts A in what its steps per unit make it."""

STEPS_PER_DEGREE = SETTINGS[103]
RATE_MOST = SETTINGS[113]  # degrees a minute
CONTINUOUS = True
"""It turns without end: it has no limit switch or home, and the maker's sample job ends
at A 89010 degrees (page 15). A is never a position within a travel."""

AXIS_HEIGHT = 60.0  # the line it turns about, over the table it is bolted to (page 03)
BASE = Vector3D(x=410.0, y=125.0, z=10.0)  # the plate; its thickness is chosen (page 03)
OVERALL = Vector3D(x=446.0, y=125.0, z=100.0)  # with the tailstock's knob; the housing's top
CHUCK_FACE_X = 260.0  # the jaws' faces along the plate, in the SCAD's frame (chosen)
# As the SCAD draws them, chosen to look right: the chuck's body across, and how far a
# jaw stands out of it. A jaw upright is the highest thing drawn.
CHUCK_ACROSS = 80.0
JAW_OUT = 12.0
DRAWN_HEIGHT = AXIS_HEIGHT + CHUCK_ACROSS / 2 + JAW_OUT
AXIS_Y = BASE.y / 2
CHUCK_FORWARD_MM = (2.0, 37.0)  # what its jaws hold across, mounted forward
CHUCK_REVERSE_MM = (20.0, 67.0)  # and mounted reversed
LENGTH_WITH_TAILSTOCK_MM = (20.0, 195.0)
LENGTH_WITHOUT_TAILSTOCK_MM = (20.0, 260.0)
TAILSTOCK_HOLES, TAILSTOCK_STEP_MM = 5, 20.0
EJECTOR_PIN_MM = 30.0
WORK_ZERO = (
    "the bit's tip on the point of the tailstock's centre, so Y and Z stand on the line it "
    "turns about; X where the stock begins; then X, Y, Z and A zeroed (pages 10 to 13)"
)


class Params(BaseModel):
    """How far the chuck stands turned, the tailstock from it, and a stock between them."""

    a: float = Field(0.0, ge=0, le=360, description="How far the chuck stands turned (degrees)")
    tailstock_gap: float = Field(
        120.0,
        ge=LENGTH_WITH_TAILSTOCK_MM[0],
        le=LENGTH_WITH_TAILSTOCK_MM[1],
        description="From the chuck's jaws to the tailstock centre's point (mm)",
    )
    stock_diameter: float = Field(
        0.0,
        ge=0,
        le=CHUCK_REVERSE_MM[1],
        description="A round stock held between them, across; 0 for none (mm)",
    )


def create(root: Path) -> BasePart:
    return BasePart(
        name="anolex_rotary_module",
        source_file=root / "parts" / "anolex_rotary_module" / "anolex_rotary_module.scad",
        description="AnoleX 4th Axis Rotary Module: a 50:1 harmonic reducer turning a "
        "four-jaw chuck, with a tailstock, on a 410 x 125 mm plate bolted across the "
        "router's table, its axis 60 mm over it; the router turns it as A.",
        params_model=Params,
        category="tooling",
        tags=["router", "cnc", "anolex", "rotary", "4th axis"],
        readme_path=root / "parts" / "anolex_rotary_module" / "README.md",
        preview_color=Color(r=0.2, g=0.2, b=0.22),
        default_bounds=BoundingBox3D(
            min_point=Vector3D(x=0.0, y=0.0, z=0.0),
            max_point=Vector3D(x=BASE.x, y=BASE.y, z=DRAWN_HEIGHT),
        ),
    )


DEFAULT = create(ROOT)
