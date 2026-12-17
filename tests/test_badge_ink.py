"""Ink (``apothecary/badges/ink.py``): closed lines, joined by a fill rule into shapes
that are drawn, measured and checked."""

from __future__ import annotations

import math

import pytest

from apothecary.badges.ink import PARTED, Ink, circle, stroke


def square(x: float, y: float, side: float, clockwise: bool = False):
    line = [(x, y), (x + side, y), (x + side, y + side), (x, y + side)]
    return line[::-1] if clockwise else line


def test_lines_that_overlap_are_one_shape_and_a_line_the_other_way_round_is_a_hole():
    """A font's rule: two lines the same way round that overlap are one shape, and one
    drawn the other way round inside another is a hole in it."""
    both = Ink([square(0, 0, 10), square(5, 5, 10)])
    (shape,) = both.shapes()
    assert not shape.holes and both.area() == pytest.approx(175)
    holed = Ink([square(0, 0, 10), square(4, 4, 2, clockwise=True)])
    (shape,) = holed.shapes()
    assert len(shape.holes) == 1 and holed.area() == pytest.approx(96)
    assert holed.holds((1, 1)) and not holed.holds((5, 5)) and not holed.holds((11, 1))
    # The other rule counts crossings, so the same two squares leave their overlap out.
    assert Ink([square(0, 0, 10), square(5, 5, 10)], rule="evenodd").area() == pytest.approx(150)
    with pytest.raises(ValueError, match="is no fill rule"):
        Ink([], rule="winding")


def test_ink_standing_in_a_hole_is_a_piece_of_its_own():
    ring = Ink([square(0, 0, 10), square(2, 2, 6, clockwise=True), square(4, 4, 2)])
    shapes = ring.shapes()
    assert sorted(len(s.holes) for s in shapes) == [0, 1]
    assert ring.area() == pytest.approx(100 - 36 + 4)
    assert len(ring.pieces()) == 2 and sum(p.area() for p in ring.pieces()) == pytest.approx(68)


def test_no_lines_and_lines_that_enclose_nothing_are_no_ink():
    for none in (Ink(), Ink([[(0, 0), (1, 1)]]), Ink([[(0, 0), (5, 0), (9, 0)]])):
        assert not none and none.shapes() == [] and none.box() is None and none.area() == 0
    assert not Ink().meet(Ink([square(0, 0, 1)])) and Ink().also(Ink([square(0, 0, 1)]))


def test_two_shapes_that_touch_at_a_point_are_drawn_apart():
    """Joined, two squares corner to corner are two shapes with a point in common, which a
    solid drawn from them shares as an edge of four faces. Parted, no point is shared,
    and what was lost is a hair along each edge."""
    touching = Ink([square(0, 0, 10), square(10, 10, 10)])
    a, b = touching.shapes()
    assert set(a.outer) & set(b.outer) == {(10.0, 10.0)}
    parted = touching.parted()
    a, b = parted.shapes()
    assert not set(a.outer) & set(b.outer)
    nearest = min(math.dist(p, q) for p in a.outer for q in b.outer)
    assert nearest == pytest.approx(2 * PARTED * math.sqrt(2), rel=0.01)
    assert touching.area() - parted.area() == pytest.approx(80 * PARTED, rel=0.01)


def test_two_inks_as_one_where_both_are_and_one_less_the_other():
    a, b = Ink([square(0, 0, 10)]), Ink([square(5, 0, 10, clockwise=True)])
    # Each is joined by its own rule first, so the way round either is drawn is no matter.
    assert a.also(b).area() == pytest.approx(150)
    assert a.meet(b).area() == pytest.approx(50) and a.meet(b).box() == (5, 0, 10, 10)
    assert a.less(b).area() == pytest.approx(50) and a.less(b).box() == (0, 0, 5, 10)
    assert not a.meet(Ink([square(20, 20, 1)]))


def test_ink_drawn_in_keeps_its_corners_and_a_round_tool_loses_what_is_narrower_than_it():
    """A square with a tab 0.3 wide: drawn in, it is a smaller square; opened by a tool
    0.4 across, the tab is gone and the square stays but for its corners' tips."""
    tabbed = Ink([square(0, 0, 10), [(10, 4), (15, 4), (15, 4.3), (10, 4.3)]])
    assert tabbed.area() == pytest.approx(101.5)
    assert tabbed.inset(1).box() == (1, 1, 9, 9)
    assert Ink([square(0, 0, 10)]).inset(-1).box() == (-1, -1, 11, 11)
    reached = tabbed.opened(0.4)
    # The tool's round nose goes a little way into the tab's mouth, and no farther: its
    # centre stops where it touches both corners of the mouth, 0.3 apart.
    nose = 0.2 - math.sqrt(0.2**2 - 0.15**2)
    assert reached.box()[2] == pytest.approx(10 + nose, abs=0.002)
    lost = tabbed.less(reached)
    tab = max(lost.pieces(), key=lambda piece: piece.area())
    assert tab.area() == pytest.approx(1.5, abs=0.05) and tab.box()[2] == pytest.approx(15)
    # A tool as wide as the tab reaches all of it.
    assert tabbed.less(tabbed.opened(0.29)).area() < 0.1


def test_ink_is_moved_and_turned_about_its_origin():
    ink = Ink([square(0, 0, 2)])
    assert ink.moved(3, -1).box() == (3, -1, 5, 1)
    assert ink.turned(90).box() == pytest.approx((-2, 0, 0, 2), abs=1e-4)
    assert ink.turned(360) is ink and ink.turned(90).area() == pytest.approx(4)


def test_a_circle_and_a_stroke_are_closed_lines_anticlockwise():
    """A circle in 96 pieces reaches its diameter along both axes. A stroke is what a
    round tool leaves between two points: as long as they are apart and a tool wider,
    and as wide as the tool, whichever way it runs."""
    ring = circle(1, 2, 6, 96)
    assert len(ring) == 96 and Ink([ring]).box() == pytest.approx((-2, -1, 4, 5), abs=1e-4)
    assert Ink([ring]).area() == pytest.approx(math.pi * 9, rel=0.001)
    for a, b in (((0, 0), (10, 0)), ((0, 0), (0, 10)), ((0, 0), (-6, -8)), ((3, 3), (4, 3))):
        line = stroke(a, b, 2, 96)
        length = math.dist(a, b)
        ink = Ink([line])
        assert ink.area() == pytest.approx(2 * length + math.pi, rel=0.002), (a, b)
        # Every corner of it is a tool's radius from the line between the two points.
        for x, y in line:
            along = ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / length**2
            nearest = (
                a[0] + (b[0] - a[0]) * min(1, max(0, along)),
                a[1] + (b[1] - a[1]) * min(1, max(0, along)),
            )
            assert math.dist((x, y), nearest) == pytest.approx(1, abs=1e-9)
    assert Ink([stroke((5, 5), (5, 5), 2, 96)]).area() == pytest.approx(math.pi, rel=0.001)
