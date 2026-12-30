"""The airfoil wing: its SCAD and its mirror draw one wing, and its bore stays inside it."""

from __future__ import annotations

import json
import math
import re

import pytest

from apothecary.fittings import readings
from apothecary.meshes import bounds, read_mesh
from apothecary.projects.parts import airfoil_wing as aw
from apothecary.projects.parts.airfoil_wing import DEFAULT, Params
from apothecary.projects.parts.stl_renderer import (
    get_renderer,
    render_part,
    run_openscad,
    scad_definitions,
)
from apothecary.projects.parts.texts import defaults_disagree

# Few stations and points: the skin's mesh, not the section, is what these render.
COARSE = {"sections": 4, "points": 12, "facets": 24}
LEANING = {
    **COARSE,
    "camber": 4,
    "camber_at": 30,
    "thickness": 15,
    "sweep": 25,
    "dihedral": 5,
    "washout": 4,
    "spar_at": 30,
}
CASES = {
    "default": COARSE,
    "leaning": LEANING,
    "closed": {**LEANING, "closed": True},
    "symmetrical": {**COARSE, "camber": 0, "spar": 0},
}

POINTS = r"\[\[.*?\]\]"
ECHO = re.compile(
    rf"ECHO: root = (?P<root>{POINTS}), tip = (?P<tip>{POINTS}), "
    r"bore_from = (?P<bore_from>\[.*?\]), bore_to = (?P<bore_to>\[.*?\])"
)

needs_openscad = pytest.mark.skipif(
    not get_renderer().is_available, reason="OpenSCAD not installed"
)


@needs_openscad
@pytest.mark.parametrize("overrides", CASES.values(), ids=CASES.keys())
def test_the_scad_and_the_mirror_place_the_same_corners(overrides):
    args = ["-o", "-", "--export-format=echo", "-D", "echo_shapes=true"]
    args += scad_definitions(DEFAULT.scad_overrides(DEFAULT.validate_overrides(overrides)))
    args.append(str(DEFAULT.source_file))
    code, out, err, stopped = run_openscad(
        get_renderer().openscad_path, args, DEFAULT.part_dir, 60
    )
    assert code == 0 and not stopped, err[-2000:]
    assert "WARNING" not in err and "ERROR" not in err, err[-2000:]
    said = {k: json.loads(v) for k, v in ECHO.search(out).groupdict().items()}
    p = Params(**overrides)
    start, end = aw.bore(p)
    # The echo prints six significant figures: 1e-3 mm on a 200 mm reach.
    for theirs, ours in (
        (said["root"], aw.ring(p, 0)),
        (said["tip"], aw.ring(p, 1)),
        ([said["bore_from"], said["bore_to"]], [start, end]),
    ):
        assert len(theirs) == len(ours)
        assert max(math.dist(a, b) for a, b in zip(theirs, ours, strict=True)) < 1e-3


def test_the_models_defaults_are_the_scads_literals():
    assert defaults_disagree(DEFAULT) == []


def _rendered(tmp_path, overrides, rest=False):
    values = DEFAULT.scad_overrides(DEFAULT.validate_overrides(overrides))
    values = {**values, **(DEFAULT.rest if rest else {})}
    result = render_part(DEFAULT, tmp_path / "wing.stl", params=values, timeout=120)
    assert result.success, result.stderr
    return read_mesh(result.stl_path)


@needs_openscad
@pytest.mark.parametrize("hand", ["left", "right"])
def test_the_envelope_and_the_bore_are_the_rendered_ones(tmp_path, hand):
    values = {**LEANING, "hand": hand, "facets": 48}
    triangles = _rendered(tmp_path, values)
    lo, hi = bounds(triangles)
    declared = DEFAULT.get_bounds(values)
    assert list(lo) == pytest.approx(declared.min_point.to_list(), abs=0.01)
    assert list(hi) == pytest.approx(declared.max_point.to_list(), abs=0.01)
    # The bore leans, so its ends are cut aslant; halfway along it, it is round.
    [spar] = DEFAULT.interfaces(values)
    middle = spar.position - spar.normal * (spar.depth / 2)
    halfway = spar.model_copy(update={"position": middle, "depth": 1.0})
    read = readings(halfway, triangles)
    assert read and all(r.holds() for r in read), read


@needs_openscad
@pytest.mark.parametrize("hand, out", [("left", -1), ("right", 1)])
def test_laid_down_each_half_reaches_to_its_own_side_and_rises_on_the_floor(tmp_path, hand, out):
    """Aft is +x, so from behind the left half reaches to -y; both rise by the dihedral."""
    values = {**COARSE, "hand": hand, "dihedral": 10}
    triangles = _rendered(tmp_path, values, rest=True)
    lo, hi = bounds(triangles)
    span = Params(**values).span
    assert (lo[1], hi[1]) == pytest.approx((-span, 0) if out < 0 else (0, span), abs=0.01)
    assert lo[2] == pytest.approx(0, abs=0.01)
    corners = [c for t in triangles for c in t]
    root = max(c[2] for c in corners if abs(c[1]) < 0.01)
    tip = max(c[2] for c in corners if abs(c[1] - out * span) < 0.01)
    assert tip - root > 0.8 * span * math.tan(math.radians(10))


def test_the_chords_stand_on_the_quarter_chords_line():
    """Sweep and dihedral move the quarter chord, and washout turns the tip about it, nose
    down: the leading edge falls and the trailing edge rises."""
    p = Params(camber=0, sweep=30, dihedral=10, washout=5, spar=0)
    tip = aw.ring(p, 1)
    nose, tail = tip[p.points], tip[0]
    x = p.span * math.tan(math.radians(30))
    y = p.span * math.tan(math.radians(10))
    assert math.dist(nose[:2], (x, y)) == pytest.approx(p.tip_chord / 4)
    assert nose[0] < x < tail[0] and nose[1] < y < tail[1]
    assert math.degrees(math.atan2(tail[1] - nose[1], tail[0] - nose[0])) == pytest.approx(5, abs=0.2)


@pytest.mark.parametrize(
    "overrides, says",
    [
        ({"spar": 14, "tip_chord": 130}, " 0 mm out"),
        ({"tip_chord": 50}, "160 mm out, where the chord is 50"),
        ({"spar": 9, "sweep": 45, "span": 60}, "leaves less than"),
    ],
)
def test_a_bore_that_would_break_the_skin_is_refused_saying_where(overrides, says):
    with pytest.raises(ValueError, match=says):
        Params(**overrides)


def test_a_leaning_bore_is_measured_as_long_as_it_is_cut():
    """9 mm across at the same tip passes upright, and swept 45 degrees does not."""
    Params(spar=9, tip_chord=110)
    with pytest.raises(ValueError):
        Params(spar=9, tip_chord=110, sweep=45)


def test_the_rod_is_bought_and_goes_in_the_bore():
    [rod], [spar] = DEFAULT.bought(), DEFAULT.interfaces()
    assert rod.goes_in == [spar.name] and rod.length == pytest.approx(spar.depth)
    assert DEFAULT.bought({"spar": 0}) == [] == DEFAULT.interfaces({"spar": 0})
