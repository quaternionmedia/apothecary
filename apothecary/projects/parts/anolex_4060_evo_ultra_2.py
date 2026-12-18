"""AnoleX 4060-Evo Ultra 2 -- the router in the garage, drawn as the machine is.

A parametric model built from published dimensions (see
``parts/anolex_4060_evo_ultra_2/anolex_4060_evo_ultra_2.scad`` for which
numbers are specifications and which are taken from the maker's listed
footprint or chosen): the base of two side beams carrying the Y rails, the
T-slot table riding them, the gantry standing on the beams with the X carriage
on its cross beam and the Z plate on that, the trim router in its clamp, the
control box at the back. The table carries the work along Y under a tool that
stands still along Y (``BED_MOVES_Y``). The axes are parameters, so a site can
draw the machine with its table and tool where the last poll said they were.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from apothecary.models import BoundingBox3D, Color, Vector3D

from . import anolex_rotary_module as rotary
from .base import BasePart, Setup, Slot
from .skeleton import ROOT

# The model's frame, in mm, as the SCAD file states it. A site places the
# router by these: the table's top, and where the tool's (0, 0) is when the
# gantry is at its front stop.
FRAME = Vector3D(x=630.0, y=930.0, z=469.5)  # the base, and the Z motor's cap at the top
OVERALL = Vector3D(x=701.5, y=1021.5, z=469.5)  # with the X and Y motors past the frame
WORK = Vector3D(x=400.0, y=600.0, z=80.0)  # the working area, the maker's figure
TABLE = Vector3D(x=460.0, y=680.0, z=20.0)
TABLE_TOP_Z = 100.0
WORK_ORIGIN = Vector3D(
    x=(FRAME.x - WORK.x) / 2,
    y=(FRAME.y - TABLE.y) / 2 + (TABLE.y - WORK.y) / 2,
    z=TABLE_TOP_Z,
)
"""Where the working area starts in the model's frame: the tool at (0, 0, 0)
stands here, at the table's top, and the gantry carries it over the table."""
CONTROL_BOX = BoundingBox3D(
    min_point=Vector3D(x=215.0, y=810.0, z=0.0), max_point=Vector3D(x=415.0, y=910.0, z=90.0)
)
"""The controller's enclosure, in the model's frame: at the back of the base,
between the side beams, standing on the floor."""

# The gantry and what rides it, as the SCAD file builds them, with the axes at
# their defaults (``Params``): the tool over the middle of the table. A site
# models the machine's moving parts from these, where the part draws them, so
# its own render and the viewer's picture of the machine agree.
AXES = Vector3D(x=200.0, y=300.0, z=40.0)  # where the axes stand by default, in work coordinates
TOOL = WORK_ORIGIN + AXES
"""Where the tool's tip stands in the model's frame at the default axes."""
BED_MOVES_Y = AXES.y
"""The table carries Y: the tool stands still along Y this far into the working
area (as the frame has it, the middle of the table's travel), and the table is
moved so that the work's Y under the tool is the Y axis's."""
BEAM = Vector3D(x=40.0, y=FRAME.y, z=80.0)  # a side beam of the base, carrying a Y rail
BLOCK_HEIGHT = 28.0  # an HGH15 carriage block, over its rail's base
LEG = Vector3D(x=20.0, y=140.0, z=230.0)  # a gantry leg: a plate standing on its Y block
CROSS_BEAM = Vector3D(x=FRAME.x, y=40.0, z=120.0)  # the cross beam between the legs' tops
CARRIAGE = Vector3D(x=150.0, y=20.0, z=200.0)  # the X carriage plate on the beam's front face
CARRIAGE_DROP = 20.0  # how far the carriage plate hangs below the beam's underside
Z_PLATE = Vector3D(x=120.0, y=16.0, z=180.0)  # the Z plate riding the carriage's Z rails
CLAMP = Vector3D(x=100.0, y=60.0, z=40.0)  # the router clamp on the Z plate's front
CLAMP_BORE = 8.0  # the clamp's bore stands this far behind the clamp's centre line
COLLET = 8.0  # the collet nut and the tool's stick-out under the router's body
SPINDLE_DIAMETER = 65.0  # the trim router's body, in the 65 mm clamp
SPINDLE_LENGTH = 150.0
GANTRY_Y = (
    TOOL.y + CLAMP_BORE + CLAMP.y / 2 + Z_PLATE.y + CARRIAGE.y + BLOCK_HEIGHT + CROSS_BEAM.y / 2
)
"""The cross beam's centre line along Y: the X blocks, the carriage, the Z plate
and the clamp stand in front of it, and the tool at the clamp's bore."""
LEG_Z = BEAM.z + BLOCK_HEIGHT  # a leg's foot: on its block, on the rail on the beam
GANTRY_Z = LEG_Z + LEG.z - CROSS_BEAM.z  # the cross beam's underside


KINEMATICS = {
    "param": "piece",
    "fixed": "fixed",
    "rest": {"x": AXES.x, "y": AXES.y, "z": AXES.z},
    # Where the model's axes can stand (``Params``): a piece is moved no further.
    "range": {"x": [0.0, WORK.x], "y": [0.0, WORK.y], "z": [0.0, WORK.z]},
    "pieces": [
        # The table carries the work along Y: the work's Y under the tool grows as it
        # moves toward the front.
        {"piece": "table", "follows": {"y": -1.0}},
        {"piece": "x", "follows": {"x": 1.0}},
        {"piece": "z", "follows": {"x": 1.0, "z": 1.0}},
    ],
}
"""What moves with which axis, as the SCAD's ``piece`` draws them (``BasePart.kinematics``)."""


class Params(BaseModel):
    """Where the axes stand, whether the router is in its clamp, and the machine as it
    is built: its working area, its table and its base, the maker's figures by default."""

    x_axis: float = Field(200.0, ge=0, description="Tool X, in work coordinates (mm)")
    y_axis: float = Field(300.0, ge=0, description="Table Y: the work's Y under the tool (mm)")
    z_axis: float = Field(40.0, ge=0, description="Tool tip height above the table (mm)")
    work_x: float = Field(WORK.x, ge=100, le=1500, description="The working area along X (mm)")
    work_y: float = Field(WORK.y, ge=100, le=1500, description="The working area along Y (mm)")
    work_z: float = Field(
        WORK.z, ge=20, le=300, description="The working area along Z: the tool's travel (mm)"
    )
    table_x: float = Field(TABLE.x, ge=100, le=1600, description="The T-slot table, wide (mm)")
    table_y: float = Field(TABLE.y, ge=100, le=1600, description="The T-slot table, deep (mm)")
    frame_w: float = Field(FRAME.x, ge=200, le=1800, description="The base, wide (mm)")
    frame_d: float = Field(FRAME.y, ge=200, le=2400, description="The base, deep (mm)")
    tool_diameter: float = Field(
        6.0, ge=0.5, le=12, description="The end mill fitted, across (mm): every toolpath's"
    )
    tool_flutes: int = Field(2, ge=1, le=4, description="The end mill's flutes")
    tool_length: float = Field(
        20.0, ge=1, le=80, description="The end mill's cutting length (mm): no cut is deeper"
    )
    touch_plate: bool = Field(True, description="A touch plate, which Probe Z touches off on")
    with_router: bool = Field(True, description="The trim router in its clamp")
    with_rotary: bool = Field(
        False, description="The rotary axis, the maker's 4th axis module, bolted on the table"
    )
    rotary_x: float = Field(
        250.0, ge=0, le=1500, description="Where the rotary's chuck stands along X (mm)"
    )
    rotary_y: float = Field(
        300.0,
        ge=0,
        le=1500,
        description="Where the line the rotary turns about stands along Y (mm)",
    )
    rotary_stock: float = Field(
        40.0,
        gt=0,
        le=rotary.CHUCK_REVERSE_MM[1],
        description="The round stock the rotary holds, across (mm): a part cut on faces of it or wrapped round it",
    )
    rotary_stock_length: float = Field(
        120.0,
        gt=0,
        le=rotary.LENGTH_WITHOUT_TAILSTOCK_MM[1],
        description="The round stock the rotary holds, long (mm)",
    )
    piece: Literal["all", "fixed", "table", "x", "z"] = Field(
        "all",
        description="The whole machine, or one piece of it: what stands still, the table "
        "(Y), the X carriage and the Z motor (X), the Z slide with the clamp and the router "
        "(X and Z)",
    )

    @model_validator(mode="after")
    def _the_machine_holds_together(self) -> "Params":
        for axis in "xyz":
            at, most = getattr(self, f"{axis}_axis"), getattr(self, f"work_{axis}")
            if at > most:
                raise ValueError(
                    f"{axis}_axis {at:g} is past the working area's {most:g} mm along "
                    f"{axis.upper()}: an axis stands within its travel"
                )
        if self.table_x < self.work_x or self.table_y < self.work_y:
            raise ValueError(
                f"a table {self.table_x:g} by {self.table_y:g} mm is smaller than the working "
                f"area {self.work_x:g} by {self.work_y:g} cut on it: a larger table, or less travel"
            )
        if self.frame_w < self.table_x + 2 * BEAM.x:
            raise ValueError(
                f"a base {self.frame_w:g} mm wide does not hold a table {self.table_x:g} mm "
                f"wide between its two {BEAM.x:g} mm beams: a base of "
                f"{self.table_x + 2 * BEAM.x:g} mm or more"
            )
        if self.with_rotary and (self.rotary_x > self.work_x or self.rotary_y > self.work_y):
            raise ValueError(
                f"a rotary at X {self.rotary_x:g}, Y {self.rotary_y:g} stands past the working "
                f"area {self.work_x:g} by {self.work_y:g}: its chuck and its axis stand "
                "where the tool reaches"
            )
        if self.frame_d < self.table_y:
            raise ValueError(
                f"a base {self.frame_d:g} mm deep is shorter than its table, {self.table_y:g} mm"
            )
        return self


def work_origin(p: Params) -> Vector3D:
    """Where the working area starts in the model's frame, at these numbers, as the SCAD
    places it: centred on the table, which is centred on the base."""
    return Vector3D(
        x=(p.frame_w - p.work_x) / 2,
        y=(p.frame_d - p.table_y) / 2 + (p.table_y - p.work_y) / 2,
        z=TABLE_TOP_Z,
    )


def kinematics_at(p: Params) -> Dict:
    """``KINEMATICS`` with the axes' ranges and rest of a machine built at these numbers."""
    return {
        **KINEMATICS,
        "rest": {"x": p.x_axis, "y": p.y_axis, "z": p.z_axis},
        "range": {"x": [0.0, p.work_x], "y": [0.0, p.work_y], "z": [0.0, p.work_z]},
    }


class Anolex4060EvoUltra2Part(BasePart):
    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        p = Params(**(params or {}))
        # The motors stand past the base as they do on the machine as shipped.
        over_x, over_y = OVERALL.x - FRAME.x, OVERALL.y - FRAME.y
        # The table rides out of the frame's front, or past its back, at the ends of Y.
        table_front = (p.frame_d - p.table_y) / 2 + p.work_y / 2 - p.y_axis
        return BoundingBox3D(
            min_point=Vector3D(x=0.0, y=min(0.0, table_front), z=0.0),
            max_point=Vector3D(
                x=p.frame_w + over_x,
                y=max(p.frame_d + over_y, table_front + p.table_y),
                z=OVERALL.z,
            ),
        )

    def machine_at(self, params: Optional[Dict] = None) -> Dict:
        p = Params(**(params or {}))
        return {
            "volume": Vector3D(x=p.work_x, y=p.work_y, z=p.work_z),
            "origin": work_origin(p),
            "kinematics": kinematics_at(p),
            # The tool stands over the middle of the table's travel (the SCAD's y_rest).
            "bed_moves_y": p.work_y / 2,
        }


SLOTS = (
    Slot(
        id="tool",
        name="End mill",
        feeds="Every toolpath written for this router is cut with it: its width, a pass no "
        "deeper than half of it, and feeds slower the smaller it is. No cut goes deeper "
        "than its cutting length. The tool's allowance is kept for its diameter, so "
        "another tool is calibrated again.",
        params={"diameter": "tool_diameter", "flutes": "tool_flutes", "length": "tool_length"},
    ),
    Slot(
        id="spindle",
        name="Trim router",
        feeds="Drawn in its clamp. With none fitted the router cuts nothing: Toolpath is "
        "refused, saying so.",
        fitted="with_router",
        needs=("toolpath",),
    ),
    Slot(
        id="touch_plate",
        name="Touch plate",
        feeds="Probe Z touches the tool off on it. Its thickness is kept for the board, in "
        "its Machine.",
        fitted="touch_plate",
        needs=("probe-z",),
    ),
    Slot(
        id="rotary",
        name="Rotary axis",
        feeds=f"Turns the stock as {rotary.AXIS}, in degrees, about a line along X "
        f"{rotary.AXIS_HEIGHT:g} mm over the table, at the Y it is bolted at. A jog of "
        f"{rotary.AXIS}, a file that turns it and a rotary toolpath need it fitted. The "
        "controller is set for it in Upgrade a machine.",
        params={
            "chuck_x": "rotary_x",
            "axis_y": "rotary_y",
            "stock": "rotary_stock",
            "stock_length": "rotary_stock_length",
        },
        fitted="with_rotary",
        part="anolex_rotary_module",
        needs=("turn",),
        settle="control:rotary-settings",
    ),
    Slot(
        id="controller",
        name="Controller",
        feeds="The board its port is pinned to, and what Flash a board flashes.",
        at="frame_system.controller",
        part="anolex_grbl_esp32",
    ),
)
"""What the router is fitted with, that is changed on it (``BasePart.slots``)."""

SETUPS = {
    "flat": Setup(
        fits={"rotary": {"fitted": False}},
        description="Work clamped flat on the table: the rotary axis off it.",
        label="Flat table",
    ),
    "rotary": Setup(
        fits={"rotary": {"fitted": True}},
        description="Round stock held in the rotary axis, bolted on the table where it "
        "was last kept.",
        label="Rotary",
    ),
}
"""The ways the router is set up that ship with it (``BasePart.setups``)."""


def create(root: Path) -> BasePart:
    return Anolex4060EvoUltra2Part(
        name="anolex_4060_evo_ultra_2",
        source_file=root / "parts" / "anolex_4060_evo_ultra_2" / "anolex_4060_evo_ultra_2.scad",
        description="AnoleX 4060-Evo Ultra 2: a desktop CNC router cutting 400 x 600 x 80 mm -- "
        "the base and its Y rails, the T-slot table, the gantry, the X carriage and the Z "
        "plate, the trim router in its clamp, the control box at the back -- from published "
        "dimensions.",
        params_model=Params,
        category="machine",
        machine="router",
        bed_moves_y=BED_MOVES_Y,
        kinematics=KINEMATICS,
        slots=SLOTS,
        setups=SETUPS,
        tags=["router", "cnc", "anolex", "grbl"],
        readme_path=root / "parts" / "anolex_4060_evo_ultra_2" / "README.md",
        preview_color=Color(r=0.72, g=0.74, b=0.78),
        default_bounds=BoundingBox3D(min_point=Vector3D(), max_point=OVERALL),
    )


DEFAULT = create(ROOT)
