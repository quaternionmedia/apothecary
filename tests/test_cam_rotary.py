"""Toolpaths for the router's rotary: indexed work on round stock, the rotary turned to each
face and a flat cut made there. ``apothecary/cam/rotary.py``; the rotary coupon is
``apothecary/projects/parts/rotary_coupon.py``; ``docs/cam.md``, On the rotary.
"""

from __future__ import annotations

import math
import re

import pytest
from fastapi.testclient import TestClient

from apothecary import as_built, sites
from apothecary.api import app
from apothecary.cam import rotary, service
from apothecary.cam.models import (
    CutFor,
    Cuts,
    FacesOf,
    Flats,
    Hole,
    Outline,
    Pocket,
    RotaryCuts,
    RoundStock,
    Stock,
)
from apothecary.firmware import grbl
from apothecary.preview import SUBTRACTIVE, of
from apothecary.projects.parts.rotary_coupon import DEFAULT as COUPON

client = TestClient(app)
WORD = re.compile(r"([XYZAF])(-?\d+(?:\.\d+)?)")


def _walk(lines):
    """Each line with where the tool stands after it: x, y, z, a."""
    at = {"X": 0.0, "Y": 0.0, "Z": 0.0, "A": 0.0}
    for line in lines:
        before = dict(at)
        if line.startswith(("G0", "G1")):
            for k, v in WORD.findall(line):
                if k != "F":
                    at[k] = float(v)
        yield line, before, dict(at)


def test_the_rotary_turns_only_with_the_tool_clear_of_the_stock_and_plunges_beside_it():
    cuts = COUPON.cuts()
    tp = rotary.write(cuts, "rotary_coupon")
    r = cuts.stock.diameter / 2
    turns = 0
    for line, before, after in _walk(tp.lines):
        if after["A"] != before["A"]:
            turns += 1
            assert line.startswith("G0 A") and before["Z"] >= r + cuts.clearance - 1e-6, line
        if (
            line.startswith("G1 Z")
            and "X" not in line
            and "Y" not in line
            and after["Z"] < before["Z"]
        ):
            # A plunge: into a flat's pass, beside the stock; into a face's hole, on the face.
            on_face = abs(after["Z"] - (11.0 - 1.5)) < 1e-6
            chord = math.sqrt(max(0.0, r * r - after["Z"] ** 2))
            assert on_face or abs(after["Y"]) >= chord + cuts.tool.diameter / 2, line
    assert turns == 2 * cuts.operations[0].faces  # round once for the flats, once for the holes
    assert tp.lines[-3:] == ["G0 A0", "M5", "M30"]
    assert [(o.kind, o.cut) for o in tp.operations] == [("flats", True), ("on_faces", True)]
    assert "(face 2/4 at A 90)" in tp.lines
    assert tp.messages == []
    # Kept for a router, it is a file that turns the rotary, and nothing in it is refused.
    assert grbl.file_turns(tp.lines) and grbl.check_gcode("\n".join(tp.lines))[1] == []


@pytest.mark.parametrize("faces", [3, 4, 6])
def test_no_cut_reaches_into_the_bar_the_flats_leave(faces):
    """Every point the tool's tip is fed through, drawn onto the stock by the preview,
    is in what some flat takes away: none is inside the bar that is left."""
    cuts = COUPON.cuts({"faces": faces, "hole": 0})
    across = cuts.operations[0].across
    drawn = of(rotary.write(cuts, "rotary_coupon").lines, SUBTRACTIVE)
    normals = [(math.sin(math.radians(a)), math.cos(math.radians(a))) for a in rotary.angles(faces)]
    cut = drawn.kinds.index("cut")
    tips = [
        drawn.points[k * 6 + j : k * 6 + j + 3]
        for k, kind in enumerate(drawn.kind_of)
        if kind == cut
        for j in (0, 3)
    ]
    assert tips
    for x, y, z in tips:
        taken = max(y * s + z * c for s, c in normals)
        assert taken >= across / 2 - 1e-3, (x, y, z)


def test_a_flat_part_s_own_cuts_are_made_on_each_face_and_those_off_it_are_said():
    part = Cuts(
        stock=Stock(x=40, y=20, thickness=5),
        operations=[
            Pocket(x=5, y=4, w=20, h=10, depth=1.5),
            Outline(x=0, y=0, w=40, h=20, depth=5),  # through a face is to the axis
        ],
    )
    cuts = rotary.on_faces_of(part, FacesOf(faces=4, across=30, diameter=40, length=60, x=10))
    assert [op.kind for op in cuts.operations] == ["flats", "on_faces"]
    tp = rotary.write(cuts, "plate")
    assert [o.cut for o in tp.operations] == [True, True]
    assert len(tp.messages) == 1 and "the outline" in tp.messages[0] and "not cut" in tp.messages[0]
    # The pocket on each face: its floor 1.5 under the face, 15 over the axis.
    floors = {line for line in tp.lines if line.startswith("G1 Z13.5")}
    assert floors
    assert sum(line.startswith("(face ") for line in tp.lines) == 8
    with pytest.raises(ValueError, match="past stock 45 mm long"):
        rotary.on_faces_of(part, FacesOf(faces=4, across=30, diameter=40, length=45, x=10))


def test_stock_the_rotary_cannot_hold_is_refused():
    wide = RotaryCuts(stock=RoundStock(diameter=70, length=50), operations=[])
    with pytest.raises(ValueError, match="wider than the rotary's chuck holds"):
        rotary.write(wide)
    long_ = RotaryCuts(stock=RoundStock(diameter=30, length=300), operations=[])
    with pytest.raises(ValueError, match="longer than the rotary holds"):
        rotary.write(long_)
    flat = RotaryCuts(
        stock=RoundStock(diameter=30, length=50),
        operations=[Flats(faces=4, across=31, length=20)],
    )
    tp = rotary.write(flat)
    assert tp.operations[0].cut is False and "no flat is cut" in tp.messages[0]


@pytest.fixture
def garage(tmp_path, monkeypatch):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store._sites.pop("garage", None)
    yield sites.store.get("garage")
    sites.store._sites.pop("garage", None)


def test_a_rotary_toolpath_is_written_only_for_a_router_with_its_rotary_fitted(garage):
    where = CutFor(name="cnc_router", site="garage", path="cnc_router")
    with pytest.raises(service.CamError, match="no rotary axis fitted"):
        service.cut_into("rotary_coupon", where)
    refused = client.post(
        "/cam/cut",
        json={
            "part": "router_coupon",
            "site": "garage",
            "router": "cnc_router",
            "faces": {"faces": 4, "across": 30, "diameter": 40, "length": 160},
        },
    )
    assert refused.status_code == 400 and "no rotary axis fitted" in refused.json()["detail"]
    as_built.fit(
        "garage", garage, sites.store.programmed("garage"), "cnc_router", "rotary", {"fitted": True}
    )
    record = service.cut_into("rotary_coupon", where)
    assert record.stock.kind == "round" and record.stock.diameter == 30
    assert record.problems == [] and [o.kind for o in record.operations] == ["flats", "on_faces"]
    from apothecary.firmware import devices

    assert devices.file_turns(record.file_id)
    # A flat part's own cuts on faces, through the route: the router coupon's pocket
    # is wider than a face, and is said; its holes are made on each.
    faced = client.post(
        "/cam/cut",
        json={
            "part": "router_coupon",
            "site": "garage",
            "router": "cnc_router",
            "faces": {"faces": 4, "across": 30, "diameter": 40, "length": 160},
        },
    )
    assert faced.status_code == 200, faced.text
    said = faced.json()
    assert said["stock"]["kind"] == "round"
    assert any("not on a face" in m for m in said["messages"])
    twice = client.post(
        "/cam/cut",
        json={
            "part": "rotary_coupon",
            "site": "garage",
            "router": "cnc_router",
            "faces": {"faces": 4, "across": 22, "diameter": 30, "length": 80},
        },
    )
    assert twice.status_code == 400 and "on the rotary already" in twice.json()["detail"]


def test_the_end_mill_s_cutting_length_holds_for_round_stock_too():
    cuts = COUPON.cuts({"diameter": 50, "across": 8, "length": 80})
    assert cuts.deepest() == pytest.approx(25 - 4 + 1.5)
    assert Hole  # the coupon's holes are flat cuts made on a face


def test_a_ring_and_a_helix_are_cut_wrapped_round_the_stock_at_their_depth():
    """X and A move together on one line each, the tool let down into the surface where
    each begins; drawn onto the stock by the preview, every point fed through stands the
    depth under its surface, the ring at its X and the helix wound along its length."""
    from apothecary.cam.models import Helix, Ring

    cuts = RotaryCuts(
        stock=RoundStock(diameter=30, length=80),
        operations=[Ring(x=10, depth=1), Helix(x=20, length=40, pitch=10, depth=1)],
    )
    tp = rotary.write(cuts, "grooves")
    assert tp.messages == [] and [o.cut for o in tp.operations] == [True, True]
    assert any(re.match(r"^G1 A360 F\d", line) for line in tp.lines)
    assert any(re.match(r"^G1 X60 A1800 F\d", line) for line in tp.lines)
    drawn = of(tp.lines, SUBTRACTIVE)
    cut = drawn.kinds.index("cut")
    tips = [
        drawn.points[k * 6 + j : k * 6 + j + 3]
        for k, kind in enumerate(drawn.kind_of)
        if kind == cut
        for j in (0, 3)
    ]
    assert len(tips) > 2 * 360 / 5  # the ring and five turns, in chords
    for x, y, z in tips:
        assert math.hypot(y, z) == pytest.approx(14.0, abs=1e-3)
        assert x == pytest.approx(10.0) or 20.0 - 1e-6 <= x <= 60.0 + 1e-6
    # A groove past the stock, or deeper than its radius, is said and not cut.
    past = rotary.write(
        RotaryCuts(stock=RoundStock(diameter=30, length=80), operations=[Ring(x=90, depth=1)])
    )
    assert past.operations[0].cut is False and "not on the stock" in past.messages[0]


@pytest.mark.parametrize(
    "dx, da, radius, surface_speed",
    [(0.0, 360.0, 20.0, 300.0), (40.0, 720.0, 14.0, 800.0), (50.0, 0.0, 14.0, 800.0)],
)
def test_a_wrapped_move_cuts_along_the_surface_at_the_feed_and_turns_within_the_kit(
    dx, da, radius, surface_speed
):
    """Grbl moves by the length of (X, A) as though degrees were millimetres: the F
    written gives the surface the cut feed, unless the turn would go faster than the
    kit's rate, which holds it."""
    f = rotary.wrapped_feed(dx, da, radius, surface_speed)
    minutes = math.hypot(dx, da) / f
    surface = math.hypot(dx, math.radians(da) * radius)
    turning = abs(da) / minutes
    assert turning <= rotary.kit.RATE_MOST + 1e-6
    assert surface / minutes == pytest.approx(surface_speed) or turning == pytest.approx(
        rotary.kit.RATE_MOST
    )


def test_a_flat_part_s_own_cuts_are_engraved_wrapped_round_the_stock_true_to_size():
    """The 😮's cuts as their centre lines on the stock's surface: its face's circle,
    drawn onto the stock by the preview and unrolled again, stands 30 mm round its
    centre, every point the depth under the surface."""
    from apothecary.cam.models import WrapOf
    from apothecary.projects.parts.router_emoji import DEFAULT as EMOJI

    cuts = rotary.wrapped_of(EMOJI.cuts(), WrapOf(diameter=40, length=120, x=20, depth=1))
    tp = rotary.write(cuts, "router_emoji")
    assert tp.messages == [] and tp.operations[0].cut
    assert sum(line.startswith("(op 1/1 pass 1/1: line ") for line in tp.lines) == 4
    drawn = of(tp.lines, SUBTRACTIVE)
    cut = drawn.kinds.index("cut")
    tips = [
        drawn.points[k * 6 + j : k * 6 + j + 3]
        for k, kind in enumerate(drawn.kind_of)
        if kind == cut
        for j in (0, 3)
    ]
    face = []
    for x, y, z in tips:
        assert math.hypot(y, z) == pytest.approx(19.0, abs=1e-3)
        round_ = math.atan2(y, z) * 20.0  # the distance round the surface, from the top
        face.append(math.hypot(x - (20 + 40), round_))
    assert max(face) == pytest.approx(30.0, abs=0.05)
    # More than once round the stock is said and not cut.
    narrow = rotary.wrapped_of(EMOJI.cuts(), WrapOf(diameter=15, length=120, x=20, depth=1))
    said = rotary.write(narrow)
    assert said.operations[0].cut is False and "more than once round" in said.messages[0]


def test_a_part_is_engraved_wrapped_through_the_route_only_on_a_rotary(garage):
    body = {
        "part": "router_emoji",
        "site": "garage",
        "router": "cnc_router",
        "wrap": {"diameter": 40, "length": 120, "x": 20, "depth": 1},
    }
    refused = client.post("/cam/cut", json=body)
    assert refused.status_code == 400 and "no rotary axis fitted" in refused.json()["detail"]
    as_built.fit(
        "garage", garage, sites.store.programmed("garage"), "cnc_router", "rotary", {"fitted": True}
    )
    done = client.post("/cam/cut", json=body)
    assert done.status_code == 200, done.text
    assert done.json()["operations"][0]["kind"] == "wrapped"
    both = client.post(
        "/cam/cut",
        json={**body, "faces": {"faces": 4, "across": 30, "diameter": 40, "length": 120}},
    )
    assert both.status_code == 400 and "not both" in both.json()["detail"]


def test_a_word_is_cut_only_with_the_end_mill_it_names(garage):
    """The word's strokes are its tool's width: with the router's 6 mm end mill fitted, it
    is refused, saying which to fit."""
    as_built.fit(
        "garage", garage, sites.store.programmed("garage"), "cnc_router", "rotary", {"fitted": True}
    )
    where = CutFor(name="cnc_router", site="garage", path="cnc_router")
    with pytest.raises(service.CamError, match="drawn for a 1.5 mm end mill"):
        service.cut_into("rotary_text", where)
    as_built.fit(
        "garage",
        sites.store.get("garage"),
        sites.store.programmed("garage"),
        "cnc_router",
        "tool",
        {"diameter": 1.5},
    )
    record = service.cut_into("rotary_text", where)
    assert record.tool.diameter == 1.5 and record.operations[0].kind == "wrapped"
