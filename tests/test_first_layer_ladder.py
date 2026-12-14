"""A first-layer ladder (apothecary/slicer/first_layer_ladder.py): a slice of strips
standing in a row, the nozzle set lower for each strip after the first."""

from __future__ import annotations

import re

import pytest

from apothecary import between
from apothecary.projects.parts import first_layer_ladder as part
from apothecary.slicer import first_layer_ladder as fl


def _strip(x: float) -> str:
    """One strip as a slicer lays it: a travel lifted, down to the layer, its lines."""
    return (
        f"G1 Z.6 F9000\nG1 X{x} Y10\nG1 Z.2\nG1 E4 F2400\nG1 F1800\n"
        f"G1 X{x} Y50 E1.5\nG1 X{x + 0.45} Y50 E.02\nG1 X{x + 0.45} Y10 E1.5\n"
        f"G1 X{x + 16} Y10 E.6\nG1 E-4 F3600\n"
    )


def _slice(strips=(60, 82, 104, 126), layers: int = 1) -> str:
    body = "".join(_strip(x) for x in strips)
    more = ";LAYER_CHANGE\n;Z:0.4\nG1 Z.4\nG1 X60 Y10 E1\n" if layers > 1 else ""
    return (
        "G28\nM109 S220\nG1 Z0.28 F240\nG1 X2 Y140 E10 F1500 ; prime\nM83\n"
        ";LAYER_CHANGE\n;Z:0.2\n;HEIGHT:0.2\n" + body + more + "; filament end gcode\nM104 S0\n"
    )


def _laid_at(made) -> dict:
    """The heights plastic is laid at in the first layer, by the strip it is laid in."""
    text = made.text
    lines = text.splitlines()
    first = lines.index(";LAYER_CHANGE")
    z = x = None
    out: dict = {}
    for line in lines[first:]:
        if line.startswith(";LAYER_CHANGE") and line is not lines[first] and out:
            break
        words = fl._move(line)
        if words is None:
            continue
        new = words.get("X", x)
        if "Z" in words and not words.get("E", 0) > 0:
            z = words["Z"]
        if words.get("E", 0) > 0 and ("X" in words or "Y" in words):
            k = next(i for i, (_, lo, hi) in enumerate(made.strips) if lo - 0.01 <= new <= hi + 0.01)
            out.setdefault(k, set()).add(z)
        x = new
    return out


def test_each_strip_is_laid_a_step_lower_than_the_one_before_it():
    made = fl.stepped(_slice())
    assert made.said == [
        "strip 1, x 60 to 76: as the probe puts it",
        "strip 2, x 82 to 98: 0.05 mm lower",
        "strip 3, x 104 to 120: 0.1 mm lower",
        "strip 4, x 126 to 142: 0.15 mm lower",
    ]
    assert list(_laid_at(made).values()) == [{0.2}, {0.15}, {0.1}, {0.05}]
    # The slicer's own move down to the layer is the move down to the strip's height.
    assert "G1 Z.2" not in made.text.splitlines()
    assert made.text.count("G1 Z0.15 ; strip 2, 0.05 mm lower") == 1
    # The lifts between strips, the start, the end and the plastic are the slicer's own.
    was, now = between.read_file(_slice()), between.read_file(made.text)
    assert (now.plastic_first, now.start, len(now.commands)) == (
        was.plastic_first,
        was.start,
        len(was.commands),
    )
    assert made.text.count("G1 Z.6 F9000") == 4 and made.text.endswith("M104 S0\n")


def test_a_height_is_set_before_plastic_is_laid_where_the_slicer_moved_no_z():
    """A slice with no lift between two strips: the height is set before the first line
    of the strip all the same."""
    flat = _slice().replace("G1 Z.6 F9000\nG1 X82 Y10\nG1 Z.2\n", "G1 X82 Y10\n")
    made = fl.stepped(flat)
    lines = made.text.splitlines()
    at = lines.index("G1 X82 Y50 E1.5")
    assert lines[at - 1] == "G1 Z0.15 ; strip 2, 0.05 mm lower"
    assert list(_laid_at(made).values()) == [{0.2}, {0.15}, {0.1}, {0.05}]


def test_only_the_first_layer_is_stepped():
    made = fl.stepped(_slice(layers=2))
    after = made.text[made.text.index(";Z:0.4") :]
    assert "G1 Z.4\nG1 X60 Y10 E1\n" in after and "strip" not in after


def test_what_is_no_ladder_is_refused():
    with pytest.raises(fl.LadderError, match="lies in one strip"):
        fl.stepped(_slice(strips=(60,)))
    with pytest.raises(fl.LadderError, match="marks no layer"):
        fl.stepped("G28\nG1 X1 E1\n")
    with pytest.raises(fl.LadderError, match="lays no plastic"):
        fl.stepped(";LAYER_CHANGE\n;Z:0.2\nG1 X5 Y5\n")
    with pytest.raises(fl.LadderError, match="under the 0.04 mm a nozzle needs.*fewer strips"):
        fl.stepped(_slice(strips=(20, 42, 64, 86, 108, 130)))
    assert len(fl.stepped(_slice(strips=(20, 42, 64, 86)), step=-0.05).strips) == 4


def test_the_part_is_strips_in_a_row_and_declares_the_first_layer_a_shim_s_is():
    ladder = part.DEFAULT
    box = ladder.get_bounds()
    assert (box.max_point.x, box.max_point.y, box.max_point.z) == (82.0, 40.0, 0.2)
    wide = ladder.get_bounds({"steps": 3, "strip_width": 20, "gap": 8})
    assert wide.max_point.x == 76.0
    declared = ladder.print_settings
    assert (declared.levelling, declared.brim_width, declared.skirt_loops) == (
        "probe-each-print",
        0.0,
        0,
    )
    scad = ladder.source_file.read_text(encoding="utf-8")
    assert re.search(r"^steps = 4;", scad, re.M) and "cube([strip_width, strip_length, height])" in scad
    # The part's least gap keeps two strips further apart than the slice is read by.
    assert part.Params.model_fields["gap"].metadata[0].ge > fl.APART
