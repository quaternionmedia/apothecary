"""Several badges as one thing to make (``apothecary/badges/sets.py``): how they are laid
out, moved and turned by hand, and joined by tabs."""

from __future__ import annotations

import math

import pytest

from apothecary.badges import Badge, Emoji, Plate, Word
from apothecary.badges.sets import BITE, BadgeSet, Stood, laid, neighbours


def disc(emoji: str = "🤖", **stood) -> Stood:
    badge = Badge(plate=Plate.round(30, 3), marks=[Emoji(emoji=emoji, size=18.6)], depth=1)
    return Stood(badge=badge, **stood)


def slab(hole: float = 3.0, **stood) -> Stood:
    badge = Badge(
        plate=Plate.rounded(60, 20, 3, hole), marks=[Word(text="GO", size=10, at=(4, 0))], depth=1
    )
    return Stood(badge=badge, **stood)


def test_boxes_are_laid_in_a_row_or_a_grid_read_as_a_page_about_their_middle():
    """A row runs along X. A grid fills as a page is read, the top row first, each column
    as wide as its widest box and each row as high as its highest, the gap between.
    Placed, the layout puts every one at the middle: its own place is all it has."""
    assert laid([(30, 30)] * 3, "row", gap=4) == [(-34, 0), (0, 0), (34, 0)]
    assert laid([(30, 30)] * 5, "grid", columns=3, gap=4) == [
        (-34, 17),
        (0, 17),
        (34, 17),
        (-34, -17),
        (0, -17),
    ]
    # Columns 20 and 40 wide, rows 20 and 30 high, 2 between: 62 by 52 in all.
    mixed = laid([(10, 10), (40, 20), (20, 30), (10, 10)], "grid", columns=2, gap=2)
    assert mixed == [(-21, 16), (11, 16), (-21, -11), (11, -11)]
    assert laid([(30, 30)] * 3, "placed") == [(0, 0)] * 3 and laid([], "row") == []
    assert laid([(30, 30)] * 2, "row", gap=-6) == [(-12, 0), (12, 0)]  # six into one another
    assert laid([(30, 30)] * 2, "grid", columns=9, gap=4) == laid([(30, 30)] * 2, "row", gap=4)


def test_a_tab_joins_each_badge_to_the_next_and_in_a_grid_to_the_one_below():
    assert neighbours(3) == [(0, 1), (1, 2)] and neighbours(1) == [] and neighbours(0) == []
    assert neighbours(5, "grid", columns=3) == [(0, 1), (0, 3), (1, 2), (1, 4), (3, 4)]
    assert neighbours(4, "grid", columns=2) == [(0, 1), (0, 2), (1, 3), (2, 3)]
    assert neighbours(3, "placed") == [(0, 1), (1, 2)]


def test_a_batch_is_the_badges_a_gap_apart_in_a_frame_of_their_own_box():
    """Separate badges, no tab: each stands by its middle in the set's frame, whose
    front-left corner is the box round them all."""
    batch = BadgeSet(badges=[disc("😀"), disc("🤖"), disc("🚀")], gap=4)
    assert batch.joins() == [] and not batch.tabs()
    assert batch.stands() == [(15, 15), (49, 15), (83, 15)]
    box = batch.bounds()
    assert (box.max_point.x, box.max_point.y, box.max_point.z) == (98, 30, 3)
    assert (box.min_point.x, box.min_point.y, box.min_point.z) == (0, 0, 0)
    assert batch.plates().area() == pytest.approx(3 * Plate.round(30, 3).outline().area())
    assert len(batch.plates().shapes()) == 3
    empty = BadgeSet()
    assert empty.stands() == [] and empty.bounds().max_point.x == 0


def test_a_badge_is_moved_and_turned_by_hand_and_the_set_s_box_follows():
    """In a row a badge's ``at`` is a nudge from where the row puts it; placed, it is the
    place. A badge turned is as wide and as high as its plate stands, and the row makes
    room for it."""
    nudged = BadgeSet(badges=[disc(), disc(at=(0, -8)), disc()], gap=4)
    assert nudged.places() == [(-34, 0), (0, -8), (34, 0)]
    assert nudged.bounds().max_point.y == 38 and nudged.stands()[1] == (49, 15)
    placed = BadgeSet(badges=[disc(at=(0, 0)), disc(at=(40, 10)), disc(at=(15, 42))], lay="placed")
    assert placed.places() == [(0, 0), (40, 10), (15, 42)]
    assert placed.stands() == [(15, 15), (55, 25), (30, 57)]
    level, upright = slab(), slab(turn=90)
    assert level.box() == pytest.approx((60, 20), abs=1e-3)
    assert upright.box() == pytest.approx((20, 60), abs=1e-3)
    row = BadgeSet(badges=[disc(), upright, disc()], gap=4)
    assert row.bounds().max_point.x == pytest.approx(30 + 4 + 20 + 4 + 30, abs=1e-3)
    assert row.bounds().max_point.y == pytest.approx(60, abs=1e-3)
    # Its plate's edge is where the badge stands, turned with it.
    assert row.plate(1).box() == pytest.approx((-10, -30, 10, 30), abs=1e-3)


def test_joined_a_tab_stands_between_neighbours_a_little_way_into_each_plate():
    """A tab is as wide as asked, spans the gap, and reaches ``BITE`` into each plate
    and no farther. It follows a badge that is moved."""
    joined = BadgeSet(badges=[disc(), disc(), disc()], gap=4, joined=True, tab_width=2)
    assert joined.joins() == [(0, 1), (1, 2)]
    tab = joined.tab(0, 1)
    x0, y0, x1, y1 = tab.box()
    assert (y0, y1) == (-1, 1)
    # The plates' edges are at -19 and -15 on the line between their middles.
    assert x0 == pytest.approx(-19 - BITE, abs=0.05) and x1 == pytest.approx(-15 + BITE, abs=0.05)
    assert tab.area() == pytest.approx((4 + 2 * BITE) * 2, rel=0.03)
    # It is in each plate it joins, so plate and tab are one solid and not two that touch.
    assert tab.meet(joined.plate(0)).area() > 1 and tab.meet(joined.plate(1)).area() > 1
    assert not tab.meet(joined.plate(2))
    assert len(joined.tabs().shapes()) == 2
    assert not BadgeSet(badges=[disc(), disc()], gap=4).tabs()  # a batch has none
    moved = BadgeSet(badges=[disc(), disc(at=(6, 20))], gap=4, joined=True)
    (ax, ay), (bx, by) = moved.places()
    middle = ((ax + bx) / 2, (ay + by) / 2)
    assert moved.tab(0, 1).holds(middle)
    assert math.hypot(bx - ax, by - ay) > 34  # farther apart than the row put them
    # The tabs change the set's box only where they stand outside the plates: here not.
    assert joined.bounds().max_point.x == 98


def test_a_tab_never_fills_a_hanging_hole_and_plates_run_together_need_none():
    """Two word plates end to end, each with its hole on the line between their middles:
    the tab stops a millimetre into each plate, short of the hole. Plates that overlap
    have no tab between them."""
    ended = BadgeSet(badges=[slab(), slab()], gap=3, joined=True)
    tab = ended.tab(0, 1)
    assert tab and not tab.meet(ended.badges[1].badge.plate.hole().moved(*ended.places()[1]))
    overlapped = BadgeSet(badges=[disc(), disc()], gap=-6, joined=True)
    assert not overlapped.tab(0, 1) and len(overlapped.plates().shapes()) == 1


def test_the_pairs_joined_can_be_named_outright():
    three = [disc(at=(0, 0)), disc(at=(40, 10)), disc(at=(15, 42))]
    ring = BadgeSet(badges=three, lay="placed", joined=True, pairs=[(0, 1), (2, 1), (0, 2)])
    assert ring.joins() == [(0, 1), (1, 2), (0, 2)] and len(ring.tabs().shapes()) == 3
    assert BadgeSet(badges=three, lay="placed", joined=True, pairs=[]).joins() == []
    assert BadgeSet(badges=three, lay="placed", pairs=[(0, 1)]).joins() == []  # a batch
    for bad in ([(0, 0)], [(0, 3)], [(-1, 1)]):
        with pytest.raises(ValueError, match="joins two different badges it has"):
            BadgeSet(badges=three, joined=True, pairs=bad)


def test_the_scad_is_each_badge_where_it_stands_and_the_tabs_as_one_piece():
    joined = BadgeSet(badges=[disc(), slab(turn=30, at=(0, -8)), disc()], joined=True)
    scad = joined.geometry().render()
    assert scad.count("rotate([0, 0, ") == 3 and "rotate([0, 0, 30])" in scad
    assert "union() {" in scad and "linear_extrude(height = 0.6)" in scad
    assert "text(" not in scad
    x, y = joined.stands()[0]
    assert f"translate([{x:g}, " in scad
    batch = BadgeSet(badges=[disc(), disc()]).geometry().render()
    assert "union() {" not in batch.split("difference")[0] and "height = 0.6" not in batch
