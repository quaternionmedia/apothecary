"""A profile turned on the rotary: A turns without stopping while X steps and Z follows
the profile, and the pawn of scad-chess turned from a bar."""

from __future__ import annotations

import math
import re

import pytest
from pydantic import ValidationError

from apothecary import as_built, sites
from apothecary.cam import rotary, service
from apothecary.cam.models import CutFor, Flats, RotaryCuts, RoundStock, Tool, Turned
from apothecary.firmware import grbl
from apothecary.preview import SUBTRACTIVE, of
from apothecary.projects.parts import chess
from apothecary.projects.parts.chess_pawn import DEFAULT as PAWN

WORD = re.compile(r"([XYZAF])(-?\d+(?:\.\d+)?)")

# A bar 20 across turned to a foot, a waist and a head, with slopes between.
SHAPE = [(0.0, 9.0), (10.0, 9.0), (14.0, 4.0), (24.0, 4.0), (28.0, 7.0), (40.0, 7.0)]


def _turned(profile=SHAPE, tool=2.0, diameter=20.0, length=60.0, x=5.0, **more):
    return RotaryCuts(
        stock=RoundStock(diameter=diameter, length=length),
        tool=Tool(diameter=tool, flutes=2, label=f"{tool:g} mm end mill"),
        operations=[Turned(x=x, profile=profile, **more)],
        step_down=1.0,
    )


def _tips(lines):
    """Where the tool's tip is fed through, as the preview draws it onto the stock: its
    place along the bar and how far it stands from the axis."""
    drawn = of(lines, SUBTRACTIVE)
    cut = drawn.kinds.index("cut")
    return [
        (drawn.points[k * 6 + j], math.hypot(*drawn.points[k * 6 + j + 1 : k * 6 + j + 3]))
        for k, kind in enumerate(drawn.kind_of)
        if kind == cut
        for j in (0, 3)
    ]


def test_a_profile_is_turned_to_its_radius_and_never_inside_it():
    """Drawn onto the stock by the preview: no point the tip is fed through stands inside
    the profile anywhere under the tool, and along the flats the tip comes down to the
    radius drawn."""
    tp = rotary.write(_turned(), "shape")
    assert tp.messages == [] and tp.operations[0].kind == "turned" and tp.operations[0].cut
    tips = _tips(tp.lines)
    assert len(tips) > 1000
    for x, radius in tips:
        for under in (x - 1.0, x, x + 1.0):  # the tool is 2 across
            # a place and a height are each written to a thousandth
            assert radius >= rotary.radius_on(SHAPE, under - 5.0) - 5e-3
    for along, told in ((5.0, 9.0), (19.0, 4.0), (34.0, 7.0)):
        near = [radius for x, radius in tips if abs(x - 5.0 - along) < 0.5]
        assert min(near) == pytest.approx(told, abs=1e-3)


def test_the_stock_is_roughed_a_pass_at_a_time_and_only_where_something_is_left():
    tp = rotary.write(_turned(), "shape")
    levels = [
        float(m.group(1))
        for m in re.finditer(r"pass \d+/\d+: .* to z ([\d.]+)", "\n".join(tp.lines))
    ]
    assert levels == [9.0, 8.0, 7.0, 6.0, 5.0, 4.0] and tp.operations[0].passes == 6
    # The pass to 8 cuts nothing over the foot, which is finished at 9: it begins past it.
    text = "\n".join(tp.lines)
    third = text.split("pass 3/6")[1].split("pass 4/6")[0]
    xs = [float(v) for k, v in WORD.findall(third) if k == "X"]
    assert min(xs) > 5.0 + 10.0 - 1.0


def test_the_rotary_turns_one_way_without_stopping_and_is_not_unwound():
    """Every line that cuts turns A on. The file ends on the whole turn it is in, the
    chuck standing as it began, where a file of flats ends back at A 0."""
    tp = rotary.write(_turned(), "shape")
    a = 0.0
    for line in tp.lines:
        words = dict(WORD.findall(line))
        if "A" in words:
            assert float(words["A"]) >= a - 1e-6, line
            a = float(words["A"])
        elif line.startswith("G1 ") and "Z" in words and "X" not in words:
            continue  # the tool let down where a span begins
        else:
            assert not line.startswith("G1 "), line
    assert a > 360 * 20 and a % 360 == pytest.approx(0.0)
    assert tp.lines[-3] == f"G0 A{a:g}" or f"A{a:g}" in tp.lines[-4]
    flats = rotary.write(
        RotaryCuts(
            stock=RoundStock(diameter=30, length=80),
            operations=[Flats(faces=4, across=22, x=10, length=50)],
        )
    )
    assert flats.lines[-3:] == ["G0 A0", "M5", "M30"]


def test_a_turned_line_holds_the_feed_and_the_kits_rate_and_the_controller_takes_the_file():
    tp = rotary.write(_turned(), "shape")
    at = {"X": 0.0, "Z": 0.0, "A": 0.0}
    for line in tp.lines:
        words = {k: float(v) for k, v in WORD.findall(line)}
        if line.startswith("G1 ") and "A" in words:
            da, dx = words["A"] - at["A"], words.get("X", at["X"]) - at["X"]
            minutes = math.hypot(dx, da) / words["F"]
            assert da / minutes <= rotary.kit.RATE_MOST + 1.0, line
        if line.startswith(("G0", "G1")):
            at.update({k: v for k, v in words.items() if k != "F"})
    count, problems = grbl.check_gcode("\n".join(tp.lines))
    assert problems == [] and count > 1000


def test_a_hollow_narrower_than_the_tool_is_left_proud_and_said():
    groove = [(0.0, 8.0), (10.0, 8.0), (10.5, 5.0), (12.5, 5.0), (13.0, 8.0), (25.0, 8.0)]
    wide = rotary.write(_turned(groove, tool=6.0), "groove")
    assert wide.operations[0].cut is False or "left up to 3 mm proud" in wide.messages[0]
    fits = rotary.write(_turned(groove, tool=1.0), "groove")
    assert fits.messages == []
    near = [radius for x, radius in _tips(fits.lines) if abs(x - 5.0 - 11.5) < 0.4]
    assert min(near) == pytest.approx(5.0, abs=1e-3)


@pytest.mark.parametrize(
    "cuts, why",
    [
        (_turned(length=40.0), "past the stock"),
        (_turned(diameter=16.0), "past stock 16 mm round"),
        (_turned([(0.0, 5.0), (1.5, 5.0)]), "shorter than the 2 mm tool"),
        (_turned(pitch=3.0), "leaves a ridge"),
        (_turned([(0.0, 10.0), (30.0, 10.0)]), "nothing stands proud"),
    ],
)
def test_a_profile_that_cannot_be_turned_is_said_and_not_cut(cuts, why):
    tp = rotary.write(cuts, "shape")
    assert tp.operations[0].cut is False and why in tp.messages[0]
    assert not any(line.startswith("G1 ") for line in tp.lines)


def test_a_profile_runs_along_the_stock_from_nothing():
    for bad in (
        [(0.0, 5.0)],
        [(0.0, 5.0), (0.0, 4.0)],
        [(3.0, 5.0), (2.0, 4.0)],
        [(0.0, -1.0), (2.0, 1.0)],
    ):
        with pytest.raises(ValidationError):
            Turned(profile=bad)
    assert _turned().deepest() == pytest.approx(6.0)


@pytest.fixture
def garage(tmp_path, monkeypatch):
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    sites.store._sites.pop("garage", None)
    yield sites.store.get("garage")
    sites.store._sites.pop("garage", None)


# --- the pawn of scad-chess, turned from a bar ------------------------------------------


def test_the_pawn_is_turned_from_a_bar_a_little_wider_with_a_1_mm_end_mill():
    cuts = PAWN.cuts()
    line = chess.profile("pawn", step=0.1)
    tall = line[-1][0] - line[0][0]
    assert cuts.stock.diameter == 22.0 and cuts.tool.diameter == 1.0 and cuts.step_down == 0.5
    (turned,) = cuts.operations
    # The foot is the bar's end; over the head a neck 4 across and 3 long, then the grip.
    assert turned.profile[0] == (0.0, pytest.approx(line[0][1], abs=1e-3))
    assert turned.profile[-1] == (pytest.approx(tall + 3.0, abs=1e-3), 2.0)
    assert cuts.stock.length == pytest.approx(tall + 3.0 + 20.0, abs=1e-3)
    assert min(r for _, r in turned.profile) == 2.0


def test_the_end_that_faces_the_tailstock_is_a_number_of_the_pawn():
    base = PAWN.cuts().operations[0].profile
    head = PAWN.cuts({"toward_tailstock": "head"}).operations[0].profile
    wide = max(r for _, r in base)
    # Base first: widest at the bar's end. Head first: a stub under the centre, the head,
    # and the foot last before the neck under the base.
    assert base[0][1] == pytest.approx(wide, abs=0.05)
    assert head[0] == (0.0, 2.0) and head[1] == (3.0, 2.0)
    assert [a for a, r in head if r == pytest.approx(wide, abs=1e-3)][0] > 25.0
    assert head[-1][0] == pytest.approx(base[-1][0] + 3.0, abs=0.01)


def test_a_pawn_wider_than_its_bar_or_longer_than_the_rotary_holds_is_refused():
    with pytest.raises(ValueError, match="wider than a bar 18 mm across"):
        PAWN.cuts({"bar": 18})
    with pytest.raises(ValueError, match="the rotary holds 195"):
        PAWN.cuts({"scale": 3.3, "bar": 67, "grip": 100, "toward_tailstock": "head"})
    with pytest.raises(ValidationError, match="shorter than the 6 mm end mill"):
        PAWN.cuts({"tool": 6})


@pytest.mark.parametrize("toward", ["base", "head"])
def test_the_pawns_toolpath_never_cuts_inside_the_pawn(toward):
    """The file as the preview draws it against the profile OpenSCAD cut: no point the
    tip is fed through stands inside the pawn, and the tip reaches its foot's width and
    its neck."""
    cuts = PAWN.cuts({"tool": 2, "toward_tailstock": toward})
    tp = rotary.write(cuts, "chess_pawn")
    assert tp.operations[0].cut
    along = cuts.operations[0].profile
    tips = _tips(tp.lines)
    for x, radius in tips[:: max(1, len(tips) // 4000)]:
        assert radius >= rotary.radius_on(along, x) - 5e-3
    assert min(radius for _, radius in tips) == pytest.approx(2.0, abs=1e-3)
    assert max(radius for _, radius in tips) == pytest.approx(max(r for _, r in along), abs=0.05)


def test_a_1_mm_end_mill_leaves_only_the_crease_under_the_head_proud():
    """Every hollow of the pawn but one is as wide as a 1 mm end mill. The crease between
    its collar and its head is narrower at its bottom, and the toolpath says how much is
    left there."""
    one = rotary.write(PAWN.cuts(), "chess_pawn").messages
    six = rotary.write(PAWN.cuts({"tool": 6, "neck_length": 6}), "chess_pawn").messages
    proud = [float(re.search(r"up to ([\d.]+) mm proud", m[0]).group(1)) for m in (one, six)]
    assert len(one) == 1 and 0.3 < proud[0] < 0.7 < proud[1]


def test_the_pawn_is_cut_only_with_the_end_mill_it_names(garage):
    as_built.fit(
        "garage", garage, sites.store.programmed("garage"), "cnc_router", "rotary", {"fitted": True}
    )
    where = CutFor(name="cnc_router", site="garage", path="cnc_router")
    with pytest.raises(service.CamError, match="drawn for a 1 mm end mill"):
        service.cut_into("chess_pawn", where)
    as_built.fit(
        "garage",
        sites.store.get("garage"),
        sites.store.programmed("garage"),
        "cnc_router",
        "tool",
        {"diameter": 1.0},
    )
    record = service.cut_into("chess_pawn", where)
    assert record.tool.diameter == 1.0 and record.operations[0].kind == "turned"
    assert record.stock.diameter == 22.0 and not record.problems


def test_the_simulated_router_runs_the_pawns_file_to_its_end():
    """Every line is taken, none raises an alarm, and the rotary ends on the whole turn
    the file ends on, the tool up over the bar. Its trace never has the tool lower than
    the pawn's neck."""
    tp = rotary.write(PAWN.cuts({"tool": 2}), "chess_pawn")
    sim = grbl.SimulatedRouter("SIM", 115200)
    sim.time_scale = 0.0
    assert sim._reply("G10 L20 P1 X0 Y0 Z0 A0") == ["ok"]  # the zero, on the axis
    for line in tp.lines:
        if line.startswith("("):
            continue
        assert sim._reply(line) == ["ok"], line
    sim._settle()
    status = grbl.parse_status(sim._status())
    last = [float(v) for line in tp.lines for k, v in WORD.findall(line) if k == "A"][-1]
    assert status["machine_state"] == "Idle" and status["wpos"]["a"] == pytest.approx(last)
    assert last % 360 == pytest.approx(0.0) and last > 360 * 100
    assert status["wpos"]["z"] == pytest.approx(11.0 + 5.0)
    fed = [block for block in sim.trace if not block["rapid"]]
    assert len(fed) > 2000
    assert min(block["end"]["z"] for block in fed) == pytest.approx(2.0)
