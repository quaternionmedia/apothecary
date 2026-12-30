"""Multirotor frame -- arms round a hub, a motor mount at the end of each and a leg under it.

Any count of arms from three to eight, on a circle the motors' centres stand on
(``wheelbase`` across). Two round plates clamp the arms between them, two bolts to an arm.
A mount and a leg each slide on to an arm by a sleeve and are held by a bolt through it. The
arms are bought square tube (``arm="tube"``) or printed as I-beams (``arm="ibeam"``) with a
solid block wherever a bolt goes through; everything else is the same for both.

What sets each number: the plates' inner bolts and the arms' inner ends clear the flight
controller's bolts, a square ``stack`` apart, so the top plate's four holes stand over
nothing; the arm stops short of the motor, so the motor's own bolts are reached from under
the pad; the leg stands midway between the hub and the mount. ``problems_of`` says which of
these a set of values breaks.

Built in Python from the scene's own solids (``geometry``), so the envelope, the bolt holes
and what is bought come from the same numbers; parts/flight/multirotor_frame/
multirotor_frame.scad is that solid at the defaults, rewritten by ``apothecary parts render
multirotor_frame -o parts/flight/multirotor_frame/multirotor_frame.scad``.

``piece`` draws the frame assembled, standing on its feet, z up and its front along x; or
one piece alone, lying as it prints. An arm lies along x, its motor's end away from the
hub, and its lengths are measured from the frame's axis.

The idea is a parametric quadcopter by Matteo Novelli (2016), which this shares no code or
shape with (docs/flight.md).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Literal, Mapping, Optional, Tuple

from pydantic import BaseModel, Field, model_validator

from apothecary.booleans import Difference, Hull, Union
from apothecary.core import OpenSCADObject
from apothecary.models import BoundingBox3D, Color, PrintSettings, Vector3D
from apothecary.models.bought import Bought
from apothecary.models.interfaces import BoltHole, InterfaceBase
from apothecary.primitives import Cube, Cylinder
from apothecary.projects.parts.base import BasePart, Preset
from apothecary.projects.parts.skeleton import ROOT
from apothecary.transforms import Rotate, Translate

MM = {"unit": "mm"}

FN = 16  # sides of a bolt's hole and of a strut's end
ROUND = 48  # sides of a plate and of a motor's pad
BOLT_FIT = 0.4  # how much wider a hole is drawn than its bolt, mm
EDGE = 6.0  # a bolt's centre from the edge or the end it holds, mm
BOLT_PITCH = 10.0  # the least between an arm's two bolts at the hub, mm
STACK_ROOM = 4.5  # between a stack bolt's centre and the nearest arm: half an M3 nut and a gap, mm
PAD_RIM = 2.0  # the pad's edge past the motor, mm
RIM = 1.0  # the least plastic round a hole, mm
BLOCK = 12.0  # an I-beam's solid length at each bolt, mm
STRAP_SLOT = 3.0  # across a battery strap's slot, mm
STRAP_ROOM = 2.0  # how much longer the slot is than the strap is wide, mm
CLEAR = 1.0  # how far a cut runs past what it cuts, mm


class Params(BaseModel):
    arms: int = Field(4, ge=3, le=8, description="arms, and motors")
    layout: Literal["x", "plus"] = Field(
        "x", description="the front between two arms (x), or along one (plus)"
    )
    wheelbase: float = Field(
        400.0,
        ge=120,
        le=1200,
        description="diameter of the circle the motors' centres stand on",
        json_schema_extra=MM,
    )
    arm: Literal["tube", "ibeam"] = Field(
        "tube", description="the arms: bought square tube, or I-beams printed with the rest"
    )
    arm_size: float = Field(
        15.0, ge=6, le=40, description="an arm's width and its height", json_schema_extra=MM
    )
    arm_wall: float = Field(
        2.0,
        ge=0.5,
        le=10,
        description="the tube's wall, or the I-beam's flanges and web",
        json_schema_extra=MM,
    )
    plate: float = Field(
        110.0, ge=50, le=400, description="diameter of the hub's plates", json_schema_extra=MM
    )
    plate_thickness: float = Field(3.0, ge=1, le=12, json_schema_extra=MM)
    stack: float = Field(
        30.5,
        ge=16,
        le=80,
        description="the flight controller's bolts, a square this far apart: 30.5 or 20 "
        "for most",
        json_schema_extra=MM,
    )
    wire_hole: float = Field(
        12.0,
        ge=0,
        le=60,
        description="diameter of the hole through both plates for wires, 0 for none",
        json_schema_extra=MM,
    )
    strap: float = Field(
        20.0,
        ge=0,
        le=60,
        description="width of the battery's strap, through two slots in the bottom plate, "
        "0 for none",
        json_schema_extra=MM,
    )
    motor: float = Field(
        28.0, ge=8, le=80, description="diameter of a motor", json_schema_extra=MM
    )
    motor_bolts: float = Field(
        19.0,
        ge=5,
        le=60,
        description="between the motor's two bolts in line with the arm",
        json_schema_extra=MM,
    )
    motor_bolts_across: float = Field(
        16.0,
        ge=5,
        le=60,
        description="between its two bolts across the arm",
        json_schema_extra=MM,
    )
    motor_bolt: float = Field(
        3.0, ge=1, le=8, description="the motor's bolts", json_schema_extra=MM
    )
    shaft: float = Field(
        8.0,
        ge=0,
        le=40,
        description="diameter of the hole under the motor's shaft, 0 for none",
        json_schema_extra=MM,
    )
    pad: float = Field(
        5.0, ge=2, le=15, description="thickness of the pad a motor stands on", json_schema_extra=MM
    )
    sleeve: float = Field(
        30.0,
        ge=12,
        le=100,
        description="how much of an arm a mount and a leg each hold",
        json_schema_extra=MM,
    )
    sleeve_wall: float = Field(3.0, ge=1, le=10, json_schema_extra=MM)
    sleeve_fit: float = Field(
        0.3,
        ge=0,
        le=2,
        description="how much wider a sleeve is than the arm in it",
        json_schema_extra=MM,
    )
    bolt: float = Field(
        3.0, ge=2, le=8, description="the frame's own bolts", json_schema_extra=MM
    )
    leg: float = Field(
        60.0,
        ge=20,
        le=300,
        description="from the ground to the underside of the hub",
        json_schema_extra=MM,
    )
    strut: float = Field(
        8.0,
        ge=3,
        le=20,
        description="a leg's struts, wide and thick",
        json_schema_extra=MM,
    )
    piece: Literal["assembly", "top", "bottom", "arm", "mount", "leg"] = Field(
        "assembly",
        description="what to draw: the frame standing assembled, or one piece as it prints",
    )

    @model_validator(mode="after")
    def _goes_together(self) -> "Params":
        problems = problems_of(self)
        if problems:
            raise ValueError("; ".join(problems))
        return self

    # ---- lengths along an arm, from the frame's axis ----

    @property
    def motor_at(self) -> float:
        return self.wheelbase / 2

    @property
    def pad_r(self) -> float:
        return self.motor / 2 + PAD_RIM

    @property
    def arm_from(self) -> float:
        """The arm's inner end: clear of the stack's bolts and of the arms beside it."""
        beside = self.arm_size / 2 / math.tan(math.pi / self.arms) + 1
        return max(self.stack / math.sqrt(2) + STACK_ROOM, beside)

    @property
    def arm_to(self) -> float:
        """The arm's outer end: against the mount's end wall, outside of which the pad is."""
        return self.motor_at - self.pad_r - self.sleeve_wall

    @property
    def arm_length(self) -> float:
        return self.arm_to - self.arm_from

    @property
    def hub_bolts(self) -> Tuple[float, float]:
        return self.arm_from + EDGE, self.plate / 2 - EDGE

    @property
    def mount_from(self) -> float:
        """Where the mount's sleeve begins; its bolt is halfway along it."""
        return self.arm_to - self.sleeve

    @property
    def mount_bolt(self) -> float:
        return self.arm_to - self.sleeve / 2

    @property
    def leg_at(self) -> float:
        """The leg's middle, and its bolt: midway between the hub and the mount."""
        return (self.plate / 2 + self.mount_from) / 2

    # ---- heights, and widths ----

    @property
    def arm_z(self) -> float:
        """The underside of the arms, on the bottom plate."""
        return self.leg + self.plate_thickness

    @property
    def bore(self) -> float:
        return self.arm_size + self.sleeve_fit

    @property
    def sleeve_across(self) -> float:
        return self.bore + 2 * self.sleeve_wall

    @property
    def strap_x(self) -> float:
        """The strap's slots' centres, either side of the axis: as far out as their corners
        stay a rim inside the arms' ends."""
        half = (self.strap + STRAP_ROOM) / 2
        room = (self.arm_from - RIM) ** 2 - half**2
        return math.sqrt(room) - STRAP_SLOT / 2 if room > 0 else 0.0

    @property
    def headings(self) -> List[float]:
        """Each arm's heading from the front, degrees."""
        first = 0.5 if self.layout == "x" else 0.0
        return [360 * (k + first) / self.arms for k in range(self.arms)]


def problems_of(p: Params) -> List[str]:
    """What keeps a set of values from going together, each in words."""
    out = []
    hole = (p.bolt + BOLT_FIT) / 2
    inner, outer = p.hub_bolts
    if p.arm_size <= 2 * p.arm_wall:
        out.append(f"a {p.arm_size:g} arm with {p.arm_wall:g} walls has nothing inside")
    if p.arm_size < 2 * (hole + RIM):
        out.append(f"a {p.arm_size:g} arm is too narrow for a {p.bolt:g} bolt through it")
    if hole + RIM > EDGE or 2 * (hole + RIM) > BOLT_PITCH:
        out.append(f"a {p.bolt:g} bolt leaves less than {RIM:g} at an arm's end or between two")
    if outer - inner < BOLT_PITCH:
        out.append(
            f"a {p.plate:g} plate holds each arm by less than two bolts {BOLT_PITCH:g} apart: "
            f"it needs {2 * (inner + BOLT_PITCH + EDGE):.0f}"
        )
    room = p.mount_from - p.plate / 2
    if room < p.sleeve + 2:
        out.append(
            f"between the hub and the mount an arm shows {room:.0f}, and a leg's sleeve is "
            f"{p.sleeve:g}: a wheelbase of {p.wheelbase + 2 * (p.sleeve + 2 - room):.0f} or more"
        )
    elif p.leg_at - p.sleeve / 2 < p.sleeve_across / 2 / math.tan(math.pi / p.arms):
        out.append(f"the legs' sleeves on {p.arms} arms meet one another")
    if spacing(p) < 2 * p.pad_r + 1:
        out.append(f"{p.arms} motors of {p.motor:g} on a {p.wheelbase:g} circle meet one another")
    far = max(p.motor_bolts, p.motor_bolts_across) / 2 + (p.motor_bolt + BOLT_FIT) / 2
    near = min(p.motor_bolts, p.motor_bolts_across) / 2 - (p.motor_bolt + BOLT_FIT) / 2
    if far + RIM > p.pad_r:
        out.append(f"the motor's bolts reach past the pad of a {p.motor:g} motor")
    if near - RIM < p.shaft / 2:
        out.append(f"the motor's bolts meet the {p.shaft:g} hole under its shaft")
    if p.wire_hole / 2 + RIM > p.stack / math.sqrt(2) - hole:
        out.append(f"the {p.wire_hole:g} hole for wires meets the flight controller's bolts")
    if p.strap > 0 and p.strap_x - STRAP_SLOT / 2 < p.wire_hole / 2 + RIM:
        out.append(
            f"a {p.strap:g} strap's slots do not fit between the hole for wires and the arms"
        )
    if p.leg < p.sleeve_wall + 2 * p.strut:
        out.append(f"a leg of {p.leg:g} is too short for struts of {p.strut:g}")
    if p.sleeve < 2 * p.strut:
        out.append(f"a sleeve of {p.sleeve:g} is too short for two struts of {p.strut:g}")
    return out


def spacing(p: Params) -> float:
    """Between two neighbouring motors' centres: the chord between two arms."""
    return p.wheelbase * math.sin(math.pi / p.arms)


# ---- the scene's solids, in millimetres --------------------------------------------------


def _at(x: float, y: float, z: float, *children: OpenSCADObject) -> OpenSCADObject:
    return Translate(v=Vector3D(x=x, y=y, z=z), children=list(children))


def _turned(x: float, y: float, z: float, *children: OpenSCADObject) -> OpenSCADObject:
    return Rotate(a=Vector3D(x=x, y=y, z=z), children=list(children))


def _box(x0: float, x1: float, across: float, z0: float, z1: float) -> OpenSCADObject:
    """A box from x0 to x1 and z0 to z1, ``across`` wide about the arm's middle."""
    return _at(
        x0, -across / 2, z0, Cube(size=Vector3D(x=x1 - x0, y=across, z=z1 - z0), center=False)
    )


def _hole(d: float, x: float, y: float, z0: float, z1: float) -> OpenSCADObject:
    """A hole up through z0 to z1, drawn round its circle: never smaller than ``d``."""
    r = d / 2 / math.cos(math.pi / FN)
    return _at(x, y, z0 - CLEAR, Cylinder(h=z1 - z0 + 2 * CLEAR, r=r, fn=FN))


def plate(p: Params, top: bool) -> OpenSCADObject:
    """A hub plate on the bed: the arms' bolts and the hole for wires through both, the
    flight controller's bolts through the top one, the strap's slots through the bottom."""
    t = p.plate_thickness
    cuts = [
        _turned(0, 0, a, *[_hole(p.bolt + BOLT_FIT, x, 0, 0, t) for x in p.hub_bolts])
        for a in p.headings
    ]
    if p.wire_hole > 0:
        cuts.append(_hole(p.wire_hole, 0, 0, 0, t))
    if top:
        cuts += [_hole(p.bolt + BOLT_FIT, x, y, 0, t) for x, y in stack_holes(p)]
    elif p.strap > 0:
        half = STRAP_SLOT / 2
        cuts += [
            _box(x - half, x + half, p.strap + STRAP_ROOM, -CLEAR, t + CLEAR)
            for x in (-p.strap_x, p.strap_x)
        ]
    disc = Cylinder(h=t, r=p.plate / 2, fn=ROUND, comment=f"{'top' if top else 'bottom'} plate")
    return Difference(children=[disc, *cuts])


def stack_holes(p: Params) -> List[Tuple[float, float]]:
    half = p.stack / 2
    return [(half, half), (-half, half), (-half, -half), (half, -half)]


def arm(p: Params) -> OpenSCADObject:
    """An arm along x, its underside on z = 0, drilled for each bolt."""
    a, w, x0, x1 = p.arm_size, p.arm_wall, p.arm_from, p.arm_to
    bolts = [*p.hub_bolts, p.leg_at, p.mount_bolt]
    holes = [_hole(p.bolt + BOLT_FIT, x, 0, 0, a) for x in bolts]
    if p.arm == "tube":
        inside = _box(x0 - CLEAR, x1 + CLEAR, a - 2 * w, w, a - w)
        return Difference(children=[_box(x0, x1, a, 0, a), inside, *holes])
    blocks = [_box(max(x0, x - BLOCK / 2), min(x1, x + BLOCK / 2), a, 0, a) for x in bolts]
    beam = Union(
        children=[
            _box(x0, x1, a, 0, w),
            _box(x0, x1, a, a - w, a),
            _box(x0, x1, w, 0, a),
            *blocks,
        ]
    )
    return Difference(children=[beam, *holes])


def mount(p: Params) -> OpenSCADObject:
    """A motor's mount where it stands on its arm, the arm's underside on z = 0: a sleeve,
    a wall across its end, and outside the wall the pad, its top level with the sleeve's."""
    w, across = p.sleeve_wall, p.sleeve_across
    low, high = -p.sleeve_fit / 2 - w, p.arm_size + p.sleeve_fit / 2 + w
    x0, x1, at = p.mount_from, p.arm_to, p.motor_at
    under = high - p.pad
    solid = Union(
        children=[
            _box(x0, x1 + w, across, low, high),
            _box(x1, at, min(across, 2 * p.pad_r), under, high),
            _at(at, 0, under, Cylinder(h=p.pad, r=p.pad_r, fn=ROUND)),
        ]
    )
    cuts = [
        _box(x0 - CLEAR, x1, p.bore, low + w, high - w),
        _hole(p.bolt + BOLT_FIT, p.mount_bolt, 0, low, high),
        *[_hole(p.motor_bolt + BOLT_FIT, x, y, under, high) for x, y in motor_holes(p)],
    ]
    if p.shaft > 0:
        cuts.append(_hole(p.shaft, at, 0, under, high))
    return Difference(children=[solid, *cuts])


def motor_holes(p: Params) -> List[Tuple[float, float]]:
    """The motor's bolts, along its arm and across it."""
    along, across = p.motor_bolts / 2, p.motor_bolts_across / 2
    at = p.motor_at
    return [(at + along, 0.0), (at, across), (at - along, 0.0), (at, -across)]


def leg(p: Params) -> OpenSCADObject:
    """A leg where it stands on its arm, the arm's underside on z = 0: a sleeve, and two
    struts from under its ends to one foot, all flush on one side to lie on the bed."""
    w, across, r = p.sleeve_wall, p.sleeve_across, p.strut / 2
    low, high = -p.sleeve_fit / 2 - w, p.arm_size + p.sleeve_fit / 2 + w
    x0, x1 = p.leg_at - p.sleeve / 2, p.leg_at + p.sleeve / 2

    def end(x: float, z: float) -> OpenSCADObject:
        lying = _turned(-90, 0, 0, Cylinder(h=p.strut, r=r, fn=FN))
        return _at(x, -across / 2, z, lying)

    foot = end(p.leg_at, r - p.arm_z)
    solid = Union(
        children=[
            _box(x0, x1, across, low, high),
            Hull(children=[end(x0 + r, low), foot]),
            Hull(children=[end(x1 - r, low), foot]),
        ]
    )
    cuts = [
        _box(x0 - CLEAR, x1 + CLEAR, p.bore, low + w, high - w),
        _hole(p.bolt + BOLT_FIT, p.leg_at, 0, low, high),
    ]
    return Difference(children=[solid, *cuts])


def assembly(p: Params) -> OpenSCADObject:
    """The frame on its feet, everything printed or cut for it where it goes."""
    on_an_arm = _at(0, 0, p.arm_z, arm(p), mount(p), leg(p))
    return Union(
        children=[
            _at(0, 0, p.leg, plate(p, top=False)),
            _at(0, 0, p.arm_z + p.arm_size, plate(p, top=True)),
            *[_turned(0, 0, a, on_an_arm) for a in p.headings],
        ]
    )


def as_it_prints(p: Params) -> OpenSCADObject:
    """``piece`` alone, on the bed at the origin's height and centred along x."""
    if p.piece in ("top", "bottom"):
        return plate(p, top=p.piece == "top")
    if p.piece == "arm":
        middle = (p.arm_from + p.arm_to) / 2
        if p.arm == "tube":
            return _at(-middle, 0, 0, arm(p))
        # On its side: the flanges stand up and the web bridges between them.
        return _at(-middle, 0, p.arm_size / 2, _turned(-90, 0, 0, arm(p)))
    if p.piece == "mount":
        # Its motor's face on the bed.
        top = p.arm_size + p.sleeve_fit / 2 + p.sleeve_wall
        return _at(-p.motor_at, 0, top, _turned(180, 0, 0, mount(p)))
    return _at(-p.leg_at, 0, p.sleeve_across / 2, _turned(90, 0, 0, leg(p)))


# ---- where a solid's corners are -----------------------------------------------------------


def corners(o: OpenSCADObject) -> List[Vector3D]:
    """The corners that bound a solid of this module's: a difference's are its first
    child's, whose cuts here never take a whole side away."""
    if isinstance(o, Cube):
        s = o.size
        return [Vector3D(x=x, y=y, z=z) for x in (0, s.x) for y in (0, s.y) for z in (0, s.z)]
    if isinstance(o, Cylinder):
        around = [2 * math.pi * k / o.fn for k in range(o.fn)]
        return [
            Vector3D(x=o.r * math.cos(a), y=o.r * math.sin(a), z=z)
            for a in around
            for z in (0, o.h)
        ]
    children = o.children[:1] if isinstance(o, Difference) else o.children
    found = [c for child in children for c in corners(child)]
    if isinstance(o, Translate):
        return [c + o.v for c in found]
    if isinstance(o, Rotate):
        return [_rotated(c, o.a) for c in found]
    return found


def _rotated(c: Vector3D, a: Vector3D) -> Vector3D:
    """Turned about x and then z, the two this module turns by."""
    sx, cx = math.sin(math.radians(a.x)), math.cos(math.radians(a.x))
    sz, cz = math.sin(math.radians(a.z)), math.cos(math.radians(a.z))
    y, z = c.y * cx - c.z * sx, c.y * sx + c.z * cx
    return Vector3D(x=c.x * cz - y * sz, y=c.x * sz + y * cz, z=z)


class MultirotorFramePart(BasePart):
    """The frame, built from the scene's solids."""

    def geometry(self, params: Mapping[str, Any]) -> OpenSCADObject:
        p = Params(**params)
        return assembly(p) if p.piece == "assembly" else as_it_prints(p)

    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        return BoundingBox3D.from_points(corners(self.geometry(params or {})))

    def interfaces(self, params: Optional[Mapping[str, Any]] = None) -> List[InterfaceBase]:
        """Where the flight controller and each motor bolt on, on the frame assembled."""
        p = Params(**(params or {}))
        if p.piece != "assembly":
            return []
        up = Vector3D(x=0, y=0, z=1)
        top = p.arm_z + p.arm_size + p.plate_thickness
        found = [
            BoltHole(
                name=f"stack_{k + 1}",
                position=Vector3D(x=x, y=y, z=top),
                normal=up,
                diameter=p.bolt + BOLT_FIT,
                source="drawn",
            )
            for k, (x, y) in enumerate(stack_holes(p))
        ]
        z = p.arm_z + p.arm_size + p.sleeve_fit / 2 + p.sleeve_wall
        for i, heading in enumerate(p.headings):
            turn = Vector3D(x=0, y=0, z=heading)
            found += [
                BoltHole(
                    name=f"motor_{i + 1}_{k + 1}",
                    position=_rotated(Vector3D(x=x, y=y, z=z), turn),
                    normal=up,
                    diameter=p.motor_bolt + BOLT_FIT,
                    source="drawn",
                )
                for k, (x, y) in enumerate(motor_holes(p))
            ]
        return found

    def bought(self, params: Optional[Mapping[str, Any]] = None) -> List[Bought]:
        """The whole frame's, whichever piece is drawn. Lengths are what a bolt goes
        through: the one to buy is the next longer that takes its nut or the motor's thread."""
        p = Params(**(params or {}))
        n = p.arms
        through = "goes through this much, and takes a nut"
        found = [
            Bought(
                name="hub bolt",
                count=2 * n,
                diameter=p.bolt,
                length=p.arm_size + 2 * p.plate_thickness,
                notes=through,
            ),
            Bought(
                name="sleeve bolt",
                count=2 * n,
                diameter=p.bolt,
                length=p.sleeve_across,
                notes=through,
            ),
            Bought(
                name="stack bolt",
                count=4,
                diameter=p.bolt,
                notes="with a standoff each, as long as the flight controller needs",
            ),
            Bought(
                name="motor bolt",
                count=4 * n,
                diameter=p.motor_bolt,
                notes=f"goes through a {p.pad:g} pad, then as far as the motor's maker allows",
            ),
            Bought(name="motor", count=n, diameter=p.motor),
        ]
        if p.arm == "tube":
            found.append(
                Bought(
                    name="square tube",
                    count=n,
                    diameter=p.arm_size,
                    length=p.arm_length,
                    notes=f"{p.arm_size:g} square with a {p.arm_wall:g} wall, drilled where "
                    "`piece=arm` draws its holes",
                )
            )
        return found


PRESETS = {
    "printed_arms": Preset(
        description="the arms printed as I-beams: nothing bought but bolts and motors",
        params={"arm": "ibeam"},
    ),
    "quad_250": Preset(
        description="a small quadcopter for 5 inch propellers: 10 mm tube, 28 mm motors on a "
        "16 mm square of M3 bolts turned to the arm, a 20 mm stack",
        params={
            "wheelbase": 250.0,
            "arm_size": 10.0,
            "arm_wall": 1.0,
            "plate": 84.0,
            "stack": 20.0,
            "wire_hole": 8.0,
            "strap": 12.0,
            "motor": 28.0,
            "motor_bolts": 22.6,
            "motor_bolts_across": 22.6,
            "sleeve": 20.0,
            "leg": 40.0,
            "strut": 6.0,
        },
    ),
    "hex_550": Preset(
        description="six arms on a 550 mm circle",
        params={"arms": 6, "wheelbase": 550.0, "plate": 130.0},
    ),
}


def create(metadata_root: Path) -> MultirotorFramePart:
    folder = metadata_root / "parts" / "flight"
    return MultirotorFramePart(
        name="multirotor_frame",
        source_file=folder / "multirotor_frame" / "multirotor_frame.scad",
        description="A multirotor's frame, three to eight arms of square tube or printed "
        "I-beam between two plates, a motor mount and a leg on each (Python parametric)",
        params_model=Params,
        category="rc",
        tags=["rc", "flight", "multirotor", "quadcopter", "frame", "python"],
        readme_path=folder / "README.md",
        preview_color=Color.from_hex("#5E8C61"),
        print_settings=PrintSettings(
            nozzle_diameter=0.4, layer_height=0.2, wall_thickness=1.2, tolerance=0.3
        ),
        presets=PRESETS,
    )


DEFAULT = create(ROOT)

__all__ = [
    "DEFAULT",
    "MultirotorFramePart",
    "PRESETS",
    "Params",
    "arm",
    "assembly",
    "create",
    "leg",
    "motor_holes",
    "mount",
    "plate",
    "problems_of",
    "spacing",
    "stack_holes",
]
