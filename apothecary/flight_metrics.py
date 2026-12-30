"""What a wing or a frame comes to, as one document: ``flight/metrics/1``.

The figures follow from the parameters alone, so ``apothecary flight metrics`` computes the
document from a part at its preset and its overrides; nothing here renders or reads a mesh.
A figure is an ``airgap_metrics.Metric``: a key, a label, a value with its unit, a note.
The groups are a contract -- ``section`` and ``planform`` of ``airfoil_wing``, ``layout``
and ``arm`` of ``multirotor_frame`` -- and the figures inside one are open: a new figure is
a new key. They are geometry. Lift, drag and thrust are not among them (docs/flight.md).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Literal, Mapping, Optional

from pydantic import BaseModel, Field

from . import airfoils
from .airgap_metrics import Metric, MetricValue, format_value
from .gap_geometry import area
from .models.bought import INSERT_FIT
from .projects.parts import airfoil_wing, multirotor_frame

SCHEMA = "flight/metrics/1"

GroupId = Literal["section", "planform", "layout", "arm"]

INCH = 25.4
PROP_GAP = 10.0  # between the tips of two neighbouring propellers, mm


class Group(BaseModel):
    id: GroupId
    title: str
    metrics: List[Metric]


class FlightMetrics(BaseModel):
    """The document: the part, the parameters set over its defaults, and its groups."""

    model_config = {"populate_by_name": True}

    schema_: Literal["flight/metrics/1"] = Field(SCHEMA, alias="schema")
    part: str
    params: Dict[str, Any] = Field(default_factory=dict)
    groups: List[Group]

    def flat(self) -> Dict[str, MetricValue]:
        """Every figure by ``group.key``."""
        return {f"{g.id}.{m.key}": m.value for g in self.groups for m in g.metrics}


def _m(key: str, label: str, value: MetricValue, unit: str = "", note: str = "") -> Metric:
    return Metric(key=key, label=label, value=value, unit=unit, note=note)


def wing_groups(p: airfoil_wing.Params) -> List[Group]:
    """A whole wing's figures: this half and its mirror image."""
    root, tip, half = p.root_chord, p.tip_chord, p.span
    squares = root**2 + root * tip + tip**2
    # A section's area goes as its chord squared, and the chord goes evenly to the tip.
    unit = area(airfoils.outline(*p.digits, p.points, p.closed))
    bore = math.pi / 4 * (p.spar + INSERT_FIT) ** 2 * math.dist(*airfoil_wing.bore(p)) if p.spar else 0
    edge = 2 * airfoils.half_thickness(1.0, p.thickness / 100, p.closed)
    return [
        Group(
            id="section",
            title="Section",
            metrics=[
                _m("designation", "section", airfoils.designation(*p.digits)),
                _m("thickness_root", "greatest thickness at the root", p.thickness / 100 * root, "mm"),
                _m("thickness_tip", "greatest thickness at the tip", p.thickness / 100 * tip, "mm"),
                _m(
                    "edge_radius_tip",
                    "leading edge's radius at the tip",
                    1.1019 * (p.thickness / 100) ** 2 * tip,
                    "mm",
                    "1.1019 t^2 of the chord",
                ),
                _m("trailing_edge_tip", "trailing edge's thickness at the tip", edge * tip, "mm"),
            ],
        ),
        Group(
            id="planform",
            title="Planform (both halves)",
            metrics=[
                _m("span", "span", 2 * half, "mm"),
                _m("area", "area", half * (root + tip) / 100, "cm^2", "seen from above, before twist"),
                _m("aspect_ratio", "aspect ratio", 4 * half / (root + tip), "", "span^2 over area"),
                _m("taper", "taper", tip / root, "", "tip chord over root chord"),
                _m("mean_chord", "mean aerodynamic chord", 2 / 3 * squares / (root + tip), "mm"),
                _m(
                    "volume",
                    "volume",
                    2 * (unit * half * squares / 3 - bore) / 1000,
                    "cm^3",
                    "solid, less the bore; a print weighs its walls and its infill",
                ),
            ],
        ),
    ]


def second_moment(p: multirotor_frame.Params) -> float:
    """An arm's stiffness against bending up and down by its shape alone, mm^4: between its
    bolts, about its middle."""
    a, w = p.arm_size, p.arm_wall
    if p.arm == "tube":
        return (a**4 - (a - 2 * w) ** 4) / 12
    return (a**4 - (a - w) * (a - 2 * w) ** 3) / 12


def section_area(p: multirotor_frame.Params) -> float:
    """What an arm's section is made of between its bolts, mm^2."""
    a, w = p.arm_size, p.arm_wall
    if p.arm == "tube":
        return a**2 - (a - 2 * w) ** 2
    return a**2 - (a - w) * (a - 2 * w)


def frame_groups(p: multirotor_frame.Params) -> List[Group]:
    between = multirotor_frame.spacing(p)
    prop = between - PROP_GAP
    first, second = p.hub_bolts
    return [
        Group(
            id="layout",
            title="Layout",
            metrics=[
                _m("arms", "arms", p.arms),
                _m("wheelbase", "wheelbase", p.wheelbase, "mm"),
                _m("motor_spacing", "between neighbouring motors", between, "mm"),
                _m(
                    "largest_propeller",
                    "largest propeller",
                    prop,
                    "mm",
                    f"{PROP_GAP:g} mm between tips; {math.floor(prop / INCH)} inch",
                ),
            ],
        ),
        Group(
            id="arm",
            title="Arm",
            metrics=[
                _m("kind", "arms are", "square tube" if p.arm == "tube" else "printed I-beam"),
                _m("length", "length", p.arm_length, "mm"),
                _m(
                    "drill",
                    "bolts from its inner end",
                    ", ".join(
                        f"{x - p.arm_from:.1f}" for x in (first, second, p.leg_at, p.mount_bolt)
                    ),
                    "mm",
                    "two at the hub, the leg's, the mount's",
                ),
                _m("section_area", "section's area", section_area(p), "mm^2", "between bolts"),
                _m(
                    "second_moment",
                    "second moment of area",
                    second_moment(p),
                    "mm^4",
                    "against bending up and down; the material's stiffness multiplies it",
                ),
            ],
        ),
    ]


_GROUPS = {
    "airfoil_wing": (airfoil_wing.Params, wing_groups),
    "multirotor_frame": (multirotor_frame.Params, frame_groups),
}

PARTS = tuple(_GROUPS)


def metrics_of(part: str, params: Optional[Mapping[str, Any]] = None) -> FlightMetrics:
    """The document for ``part`` at ``params`` over its defaults; KeyError for another part,
    a pydantic ValidationError for values it refuses."""
    model, groups = _GROUPS[part]
    given = dict(params or {})
    return FlightMetrics(part=part, params=given, groups=groups(model(**given)))


def render_markdown(doc: FlightMetrics) -> str:
    """One table per group. A view of the document, which recomputes nothing."""
    out = [f"# {doc.part}", ""]
    if doc.params:
        out += ["At " + ", ".join(f"`{k}={v}`" for k, v in doc.params.items()), ""]
    for g in doc.groups:
        out += [f"## {g.title}", "", "| | | |", "|---|---|---|"]
        out += [f"| {m.label} (`{g.id}.{m.key}`) | {format_value(m)} | {m.note} |" for m in g.metrics]
        out.append("")
    return "\n".join(out).rstrip() + "\n"


__all__ = [
    "PARTS",
    "SCHEMA",
    "FlightMetrics",
    "metrics_of",
    "render_markdown",
    "second_moment",
    "section_area",
]
