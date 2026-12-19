"""A path mark: an SVG path's data read as closed lines (apothecary/badges/paths.py)."""

from __future__ import annotations

import math

import pytest

from apothecary.badges import Path, paths
from apothecary.badges.sets import ringed


def test_every_command_of_a_path_is_read_and_a_hole_is_a_hole():
    square = "M 0 0 H 20 V 20 H 0 Z m 5 5 v 10 h 10 v -10 z"
    assert [len(line) for line in paths.subpaths(square)] == [4, 4]
    holed = Path(d=square, size=20)
    assert holed.ink().area() == pytest.approx(400 - 100)
    curves = "M 0 0 C 10 -10 20 -10 30 0 S 50 10 60 0 Q 30 30 0 0 Z"
    assert len(paths.subpaths(curves)[0]) > 3 * paths.PIECES
    disc = Path(d="M 0 0 A 10 10 0 1 0 20 0 A 10 10 0 1 0 0 0 Z", size=20)
    assert disc.ink().area() == pytest.approx(math.pi * 100, rel=0.01)
    assert Path(d="M0 0 L10 0 L5 8 L 5 9 T 0 0 Z", size=8).ink().area() > 0


def test_a_path_is_stood_about_its_middle_its_wider_side_its_size_y_turned_up():
    tall = Path(d="M 100 100 L 110 100 L 110 140 Z", size=20)
    x0, y0, x1, y1 = tall.ink().box()
    assert (round(x1 - x0, 6), round(y1 - y0, 6)) == (5, 20)
    assert (round(x0 + x1, 6), round(y0 + y1, 6)) == (0, 0)
    # SVG's Y runs down: the point lowest on the page, (110, 140), is the plate's lowest.
    low = min(tall.lines()[0], key=lambda p: p[1])
    assert low == (2.5, -10)


def test_what_is_no_path_is_refused_in_words_and_a_file_gives_its_paths():
    for bad, said in (("L 1 2", "begins with M"), ("M 0 0 L 1", "takes 2 numbers"), ("M 0 0 L 1 1", "no closed shape")):
        with pytest.raises(ValueError, match=said):
            paths.subpaths(bad)
    svg = '<svg><g><path id="a" d="M0 0 L1 0 L0 1 Z"/><path d=\'M2 2 L3 2 L2 3Z\'/></g></svg>'
    assert paths.of_svg(svg) == "M0 0 L1 0 L0 1 Z M2 2 L3 2 L2 3Z"
    with pytest.raises(ValueError, match="holds no path"):
        paths.of_svg("<svg><rect/></svg>")


def test_a_ring_holds_its_boxes_apart_and_clear_of_the_middle():
    places, turns, radius = ringed([(40, 16)] + [(10, 12)] * 4, gap=4)
    assert places[0] == (0, 0) and turns == [0, 0, 270, 180, 90]
    # Clear of the middle box in each mark's own direction: at the sides, its half width.
    assert radius == pytest.approx(40 / 2 + 6 + 4, abs=1e-3)
    _, _, tall = ringed([(16, 40)] + [(10, 12)] * 4, gap=4)
    assert tall == pytest.approx(40 / 2 + 6 + 4, abs=1e-3)
    _, _, two = ringed([(40, 16)] + [(10, 12)] * 2, gap=4)
    assert two == pytest.approx(16 / 2 + 6 + 4, abs=1e-3)  # above and below: room
    many, _, r = ringed([(10, 10)] * 24, centre=False, gap=2)
    assert math.dist(many[0], many[1]) >= 12 - 1e-3 and r > 0
    assert ringed([]) == ([], [], 0.0)
