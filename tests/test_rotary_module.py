"""The router's rotary axis as its maker has it: the kit's figures, which the firmware and
the toolpaths read, and the part drawn alone and on the router's table.

``apothecary/projects/parts/anolex_rotary_module.py``; the manual's profile is
``parts/anolex_rotary_module/manual.json``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from apothecary.projects.parts import anolex_4060_evo_ultra_2 as anolex
from apothecary.projects.parts import anolex_rotary_module as rotary

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "parts" / "anolex_rotary_module"


def test_the_steps_per_degree_are_the_reducer_and_the_driver_s():
    """444.444 is 50:1 of a 200-step motor at 16 microsteps, over a turn: A counts degrees."""
    assert rotary.STEPS_PER_DEGREE == pytest.approx(50 * 200 * 16 / 360, abs=0.001)
    assert rotary.AXIS == "A" and rotary.CONTINUOUS


def test_the_figures_here_are_the_manual_s_as_its_profile_has_them():
    manual = json.loads((FOLDER / "manual.json").read_text(encoding="utf-8"))
    shown = manual["settings_shown"]["values"]
    for number, value in rotary.SETTINGS.items():
        assert shown[f"${number}"] == value
    said = manual["dimensions"]
    assert said["axis_height_mm"] == rotary.AXIS_HEIGHT
    assert [said["base_mm"]["long"], said["base_mm"]["wide"]] == [rotary.BASE.x, rotary.BASE.y]
    assert manual["attention"]["clamped_mm"]["forward"] == list(rotary.CHUCK_FORWARD_MM)
    assert manual["attention"]["length_mm"]["with_tailstock"] == list(
        rotary.LENGTH_WITH_TAILSTOCK_MM
    )
    assert manual["source"]["checked_at_the_machine"] is False


def test_the_scad_draws_it_at_the_wrapper_s_figures():
    scad = (FOLDER / "anolex_rotary_module.scad").read_text(encoding="utf-8")

    def number(name: str) -> float:
        return float(re.search(rf"^{name} = ([\d.]+);", scad, re.M).group(1))

    assert number("axis_height") == rotary.AXIS_HEIGHT
    assert number("housing_h") == rotary.OVERALL.z
    # The chuck's jaws stand where the wrapper says: the plate, less the housing and chuck.
    assert rotary.BASE.x - number("housing_l") - number("chuck_l") == rotary.CHUCK_FACE_X


def test_the_router_draws_it_on_its_table_only_when_it_is_fitted():
    scad = (ROOT / "parts" / "anolex_4060_evo_ultra_2" / "anolex_4060_evo_ultra_2.scad").read_text()
    assert "use <../anolex_rotary_module/anolex_rotary_module.scad>" in scad
    table = scad[scad.index("module anolex_table()") : scad.index("module anolex_base_fittings()")]
    assert "if (with_rotary)" in table and "anolex_rotary_module(gap = " in table
    assert "stock = rotary_stock" in table  # the stock it holds, drawn in its chuck
    assert anolex.Params().with_rotary is False
    with pytest.raises(ValueError, match="stands past the working area"):
        anolex.Params(with_rotary=True, rotary_y=700)
    # Not fitted, where it would stand is no matter.
    assert anolex.Params(with_rotary=False, rotary_y=700).rotary_y == 700
