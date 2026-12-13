"""The single-stroke alphabet a word is cut in (``apothecary/cam/letters.py``), and a word
cut round a bar on the rotary (``apothecary/projects/parts/rotary_text.py``)."""

from __future__ import annotations

import math
import re

import pytest

from apothecary.cam import letters, rotary
from apothecary.preview import SUBTRACTIVE, of
from apothecary.projects.parts.rotary_text import DEFAULT as TEXT
from apothecary.projects.parts.rotary_text import Params, paths


def test_every_letter_and_digit_is_strokes_within_its_cell():
    for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-.!?:'/":
        drawn = letters.GLYPHS[char]
        assert drawn, char
        for stroke in drawn:
            assert stroke
            for x, y in stroke:
                assert 0 <= x <= letters.WIDTH and 0 <= y <= letters.HEIGHT, char
    assert letters.GLYPHS[" "] == []


def test_a_word_is_its_letters_side_by_side_at_its_height():
    drawn = letters.strokes("hi", 12)  # a small letter is cut as its capital
    assert drawn[0] == [(0.0, 0.0), (0.0, 12.0)]  # H's left
    assert drawn[3][0] == (letters.ADVANCE * 2 + 2, 12.0)  # I's top bar, the next cell
    assert letters.width("HI", 6) == letters.ADVANCE + letters.WIDTH
    with pytest.raises(ValueError, match="no strokes for '#' 'é'"):
        letters.strokes("A#é", 6)


def test_a_word_round_a_bar_is_cut_where_it_is_drawn():
    """The toolpath and the drawing follow the same strokes: each stroke's start is a
    place the tool goes down, and a place a groove is drawn."""
    p = Params()
    cuts = TEXT.cuts()
    assert cuts.tool.diameter == p.stroke and "tool" in cuts.model_fields_set
    tp = rotary.write(cuts, "rotary_text")
    assert tp.messages == [] and tp.operations[0].cut
    r = p.diameter / 2
    per_mm = 180.0 / (math.pi * r)
    starts = []
    for path in paths(p):
        x, y = path[0]
        starts.append((round(p.x + x, 3), round(y * per_mm, 3)))
    walked = {"X": 0.0, "A": 0.0}
    plunged = set()
    for line in tp.lines:
        for k, v in re.findall(r"([XA])(-?\d+(?:\.\d+)?)", line):
            walked[k] = float(v)
        if re.match(r"^G1 Z[\d.]+ F", line):
            plunged.add((round(walked["X"], 3), round(walked["A"], 3)))
    assert set(starts) <= plunged
    scad = TEXT.geometry(p.model_dump()).render()
    centre = r - p.depth + p.stroke / 2
    for x, a in starts:
        y = round(centre * math.sin(math.radians(a)), 6)
        z = round(centre * math.cos(math.radians(a)), 6)
        assert re.search(rf"translate\(\[{x:g}\b[^\]]*\]\)", scad) or f"[{x}," in scad, (x, a)
        assert any(
            abs(float(m.group(1)) - y) < 1e-3 and abs(float(m.group(2)) - z) < 1e-3
            for m in re.finditer(
                rf"translate\(\[{re.escape(str(float(x)))}, (-?[\d.e-]+), (-?[\d.e-]+)\]\)", scad
            )
        ), (x, a)
    # Drawn onto the stock by the preview, every point fed through is the depth under it.
    drawn = of(tp.lines, SUBTRACTIVE)
    cut = drawn.kinds.index("cut")
    for k, kind in enumerate(drawn.kind_of):
        if kind == cut:
            for j in (0, 3):
                _, y, z = drawn.points[k * 6 + j : k * 6 + j + 3]
                assert math.hypot(y, z) == pytest.approx(r - p.depth, abs=1e-3)


def test_a_word_that_is_not_on_the_bar_is_refused_in_its_words():
    with pytest.raises(ValueError, match="past the stock's 60 mm"):
        Params(text="APOTHECARY", length=60)
    with pytest.raises(ValueError, match="no strokes for '#'"):
        Params(text="#1")
