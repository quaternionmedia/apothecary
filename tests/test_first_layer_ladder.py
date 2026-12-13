"""A first-layer ladder (apothecary/slicer/first_layer_ladder.py): a kept slice's start
and end kept as they are, its layers replaced by strips each laid lower than the last."""

from __future__ import annotations

import re

import pytest

from apothecary import between
from apothecary.slicer import first_layer_ladder as fl

SLICE = """M140 S60
M104 S150 ; standby
G28
G1 X2 Y10 F3000
M190 S60
G29 V3
M104 S220
M109 S220
G1 Z0.28 F240
G1 Y140 E10 F1500 ; prime
G90
M83
;LAYER_CHANGE
;Z:0.2
G1 Z.2
G1 X100 Y100 E5 F1800
;LAYER_CHANGE
G1 X110 Y100 E5
; filament end gcode
G1 Z5 F600
M104 S0
M84
"""


def test_the_slice_s_start_and_end_are_kept_and_its_layers_are_the_strips():
    made = fl.ladder(SLICE)
    lines = made.text.splitlines()
    first = lines.index(";LAYER_CHANGE")
    assert lines[:first] == SLICE.splitlines()[:12]
    end = lines.index("; filament end gcode")
    assert lines[end:] == SLICE.splitlines()[18:]
    assert "G1 X100 Y100 E5 F1800" not in lines and "G1 X110 Y100 E5" not in lines
    read = between.read_file(made.text)
    assert read.layers == 1 and between.hot_wait(read.start) is None
    assert made.said == [
        "strip 1, x 60 to 75.75: as the probe puts it",
        "strip 2, x 82 to 97.75: 0.05 mm lower",
        "strip 3, x 104 to 119.75: 0.1 mm lower",
        "strip 4, x 126 to 141.75: 0.15 mm lower",
    ]


def test_each_strip_is_laid_at_its_height_with_a_first_layer_s_plastic():
    made = fl.ladder(SLICE)
    body = made.text[made.text.index(";LAYER_CHANGE") : made.text.index("; filament end")]
    laid = [float(z) for z in re.findall(r"^G1 Z([\d.]+) F600\n(?=G1 E2 F1800)", body, re.M)]
    assert laid == [0.2, 0.15, 0.1, 0.05]
    # The plastic of a 0.2 mm layer 0.45 mm wide, whatever height the strip is laid at.
    per_mm = 0.45 * 0.2 / (3.141592653589793 * 0.875**2) * 0.98
    passes = [float(e) for e in re.findall(r"^G1 Y(?:60|100) E([\d.]+)$", body, re.M)]
    assert len(passes) == 4 * 36 and all(e == pytest.approx(40 * per_mm, abs=1e-4) for e in passes)
    # Between strips the plastic is drawn back and the nozzle lifted over what is laid.
    assert body.count("G1 E-2 F1800\nG1 Z0.8 F600") == 4
    xs = [float(x) for x in re.findall(r"X([\d.]+)", body)]
    ys = [float(y) for y in re.findall(r"Y([\d.]+)", body)]
    assert (min(xs), max(xs), min(ys), max(ys)) == (60.0, 141.75, 60.0, 100.0)
    assert re.findall(r"^G1 F(\d+)$", body, re.M) == ["1500"] * 4


def test_a_strip_is_not_laid_on_the_bed_and_a_file_must_be_a_slicer_s():
    with pytest.raises(fl.LadderError, match="under the 0.04 mm a nozzle needs"):
        fl.ladder(SLICE, steps=(0.0, -0.2))
    assert fl.ladder(SLICE, steps=(0.0, -0.16)).strips[-1][0] == -0.16
    with pytest.raises(fl.LadderError, match="marks no layer"):
        fl.ladder("G28\nG1 X1\n")
    with pytest.raises(fl.LadderError, match="no end block"):
        fl.ladder(";LAYER_CHANGE\nG1 X1 E1\n")
    with pytest.raises(fl.LadderError, match="at least one step"):
        fl.ladder(SLICE, steps=())
