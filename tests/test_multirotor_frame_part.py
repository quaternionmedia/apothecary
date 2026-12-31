"""The multirotor frame: its tracked SCAD is its Python, and its pieces go together."""

from __future__ import annotations

import math
import re

import pytest

from apothecary.gap_geometry import separation
from apothecary.meshes import bounds, read_mesh
from apothecary.projects.parts import multirotor_frame as mf
from apothecary.projects.parts.multirotor_frame import DEFAULT, Params
from apothecary.projects.parts.stl_renderer import geometry_scad, get_renderer, render_part

needs_openscad = pytest.mark.skipif(
    not get_renderer().is_available, reason="OpenSCAD not installed"
)

PIECES = {
    "top": {"piece": "top"},
    "bottom": {"piece": "bottom"},
    "tube": {"piece": "arm"},
    "ibeam": {"piece": "arm", "arm": "ibeam"},
    "mount": {"piece": "mount"},
    "leg": {"piece": "leg"},
}


def test_the_tracked_scad_is_the_code_at_its_defaults():
    """`apothecary parts render multirotor_frame -o
    parts/flight/multirotor_frame/multirotor_frame.scad` rewrites it."""
    assert DEFAULT.source_file.read_text(encoding="utf-8") == geometry_scad(DEFAULT, {})


@needs_openscad
@pytest.mark.parametrize("overrides", PIECES.values(), ids=PIECES.keys())
def test_each_piece_prints_on_the_bed_in_the_envelope_it_declares(tmp_path, overrides):
    result = render_part(DEFAULT, tmp_path / "piece.stl", params=overrides, timeout=120)
    assert result.success, result.stderr
    lo, hi = bounds(read_mesh(result.stl_path))
    declared = DEFAULT.get_bounds(overrides)
    assert list(lo) == pytest.approx(declared.min_point.to_list(), abs=0.01)
    assert list(hi) == pytest.approx(declared.max_point.to_list(), abs=0.01)
    assert lo[2] == pytest.approx(0, abs=0.01)


@pytest.mark.slow
@needs_openscad
@pytest.mark.parametrize("preset", ["printed_arms", "quad_250", "hex_550"])
def test_each_preset_renders_in_the_envelope_it_declares(tmp_path, preset):
    params = DEFAULT.preset(preset)
    result = render_part(DEFAULT, tmp_path / "frame.stl", params=params, timeout=240)
    assert result.success, result.stderr
    lo, hi = bounds(read_mesh(result.stl_path))
    declared = DEFAULT.get_bounds(params)
    assert list(lo) == pytest.approx(declared.min_point.to_list(), abs=0.01)
    assert list(hi) == pytest.approx(declared.max_point.to_list(), abs=0.01)


SETS = [{}, *(DEFAULT.presets[n].params for n in DEFAULT.presets), {"arms": 3}, {"layout": "plus"}]
SETS += [{"arms": 8, "wheelbase": 700, "plate": 150}]


@pytest.mark.parametrize("params", SETS)
def test_the_frame_stands_on_its_feet_with_its_motors_on_the_wheelbase(params):
    p = Params(**params)
    assert DEFAULT.get_bounds(params).min_point.z == pytest.approx(0, abs=1e-9)
    holes = {i.name: i.position for i in DEFAULT.interfaces(params)}
    centres = []
    for k in range(1, p.arms + 1):
        four = [holes[f"motor_{k}_{j}"] for j in range(1, 5)]
        centre = (sum(h.x for h in four) / 4, sum(h.y for h in four) / 4)
        assert math.hypot(*centre) == pytest.approx(p.wheelbase / 2)
        # Its bolts, across from one another: along the arm, then across it.
        assert math.dist(four[0].to_list(), four[2].to_list()) == pytest.approx(p.motor_bolts)
        assert math.dist(four[1].to_list(), four[3].to_list()) == pytest.approx(p.motor_bolts_across)
        centres.append(centre)
    assert math.dist(centres[0], centres[1]) == pytest.approx(mf.spacing(p))
    front = math.degrees(math.atan2(centres[0][1], centres[0][0]))
    assert front == pytest.approx(0 if p.layout == "plus" else 180 / p.arms, abs=1e-9)


def _tube(p: Params, heading: float):
    """An arm's outline seen from above."""
    c, s = math.cos(math.radians(heading)), math.sin(math.radians(heading))
    half = p.arm_size / 2
    square = [(p.arm_from, -half), (p.arm_to, -half), (p.arm_to, half), (p.arm_from, half)]
    return [(x * c - y * s, x * s + y * c) for x, y in square]


@pytest.mark.parametrize("params", SETS)
def test_neither_the_arms_nor_the_stacks_bolts_meet(params):
    p = Params(**params)
    arms = [_tube(p, a) for a in p.headings]
    assert separation(arms[0], arms[1]) > 0.5
    # An M3 nut is 5.5 across its flats, 6.4 across its corners.
    for x, y in mf.stack_holes(p):
        nut = [
            (x + 3.2 * math.cos(math.radians(60 * k)), y + 3.2 * math.sin(math.radians(60 * k)))
            for k in range(6)
        ]
        assert min(separation(nut, arm) for arm in arms) > 0


@pytest.mark.parametrize("params", SETS)
def test_an_arms_bolts_go_through_the_plates_the_leg_and_the_mount(params):
    p = Params(**params)
    inner, outer = p.hub_bolts
    assert p.arm_from < inner < outer < p.plate / 2
    assert p.plate / 2 < p.leg_at - p.sleeve / 2 < p.leg_at + p.sleeve / 2 < p.mount_from
    assert p.mount_from < p.mount_bolt < p.arm_to < p.motor_at - p.pad_r


@pytest.mark.parametrize(
    "params, says",
    [
        ({"arm_wall": 8}, "nothing inside"),
        ({"plate": 80}, r"needs 9\d"),
        ({"wheelbase": 260}, "a wheelbase of 272"),
        ({"bolt": 8}, "8 bolt"),
        ({"motor_bolts": 30}, "past the pad"),
        ({"shaft": 14}, "under its shaft"),
        ({"wire_hole": 45}, "hole for wires"),
        ({"strap": 50}, "strap's slots"),
        ({"leg": 20, "strut": 10}, "too short for struts"),
        ({"strut": 16, "leg": 100}, "two struts"),
        ({"arms": 8, "wheelbase": 200, "motor": 80}, "motors of 80"),
        ({"arms": 8, "arm_size": 40, "plate": 120, "wheelbase": 600}, "8 arms|bolts 10 apart"),
    ],
)
def test_values_that_do_not_go_together_are_refused_in_words(params, says):
    with pytest.raises(ValueError, match=says):
        Params(**params)


def test_the_wheelbase_a_refusal_names_is_enough():
    with pytest.raises(ValueError, match="a wheelbase of 272 or more") as refused:
        Params(wheelbase=260)
    named = float(re.search(r"wheelbase of (\d+)", str(refused.value))[1])
    Params(wheelbase=named + 1)
    with pytest.raises(ValueError):
        Params(wheelbase=named - 1)


def test_the_bolts_are_counted_and_only_a_tube_is_bought():
    count = {b.name: b.count for b in DEFAULT.bought({"arms": 6, "wheelbase": 550.0, "plate": 130.0})}
    assert count == {
        "hub bolt": 12,
        "sleeve bolt": 12,
        "stack bolt": 4,
        "motor bolt": 24,
        "motor": 6,
        "square tube": 6,
    }
    tube = DEFAULT.bought()[-1]
    assert (tube.diameter, tube.length) == (15, pytest.approx(Params().arm_length))
    assert "square tube" not in [b.name for b in DEFAULT.bought({"arm": "ibeam"})]
