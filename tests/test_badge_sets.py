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
    apart = laid([(30, 30)] * 4, "grid", columns=2, gap=4, between_rows=12)
    assert apart == [(-17, 21), (17, 21), (-17, -21), (17, -21)]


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


def test_the_scad_of_a_batch_is_each_badge_s_own_and_of_a_joined_piece_one_solid():
    """A batch is each badge's own SCAD where it stands. A joined piece is every plate
    and join as one, and only then every badge's ink and hole cut from it, so an
    engraving where two plates overlap is not filled by the other."""
    joined = BadgeSet(badges=[disc(), slab(turn=30, at=(0, -8)), disc()], joined=True)
    scad = joined.geometry().render()
    assert scad.count("difference() {") == 1 and "rotate([0, 0, 30])" in scad
    assert scad.index("difference() {") < scad.index("union() {") < scad.index("ink, engraved")
    assert "linear_extrude(height = 0.6)" in scad and "text(" not in scad
    assert scad.count("ink, engraved") == 3 and "joined as one piece (tabs)" in scad
    x, y = joined.stands()[0]
    assert f"translate([{x:g}, " in scad
    batch = BadgeSet(badges=[disc(), disc()]).geometry().render()
    assert batch.count("difference() {") == 2 and "height = 0.6" not in batch
    assert "joined as one piece" not in batch


def thick(emoji: str, thickness: float) -> Stood:
    badge = Badge(plate=Plate.round(30, thickness), marks=[Emoji(emoji=emoji, size=18.6)], depth=1)
    return Stood(badge=badge)


def test_bars_join_neighbours_as_thick_as_the_thinner_plate_and_are_of_the_piece_s_edge():
    """A bar stands where a tab would, as wide as asked and as thick as the thinner of
    its two plates. The router goes round plates and bars as one edge; tabs are not of
    that edge, since the cut rises over them."""
    barred = BadgeSet(
        badges=[thick("😀", 3), thick("🤖", 5), thick("🚀", 4)],
        joined=True,
        join="bars",
        bar_width=6,
    )
    assert barred.joins() == [(0, 1), (1, 2)] and not barred.tabs()
    (first, t1), (second, t2) = barred.joining()
    assert (t1, t2) == (3, 4)
    x0, y0, x1, y1 = first.box()
    # Each end stops a millimetre inside its plate's round edge, which at the bar's
    # sides is farther back than on the line between the middles.
    assert (y0, y1) == (-3, 3)
    assert x1 - x0 == pytest.approx(34 - 2 * math.sqrt((15 - BITE) ** 2 - 3**2), abs=0.02)
    assert first.meet(barred.plate(0)).area() > 1 and first.meet(barred.plate(1)).area() > 1
    assert len(barred.edge().shapes()) == 1
    tabbed = BadgeSet(badges=[disc(), disc(), disc()], joined=True)
    assert len(tabbed.edge().shapes()) == 3 and tabbed.joining()[0][1] == 0.6
    assert BadgeSet(badges=[disc(), disc()], join="bars").joining() == []  # a batch


def test_plates_that_overlap_stand_into_one_another_and_need_no_join():
    """The layout stands each badge ``overlap`` into the next whatever the gap says. The
    plates are one shape, nothing joins them, and running together is not a problem
    here: it is the join asked for."""
    lapped = BadgeSet(
        badges=[disc(), disc(), disc()], gap=4, joined=True, join="overlap", overlap=6
    )
    assert lapped.places() == [(-24, 0), (0, 0), (24, 0)]
    assert lapped.joins() == [] and lapped.joining() == [] and not lapped.joined_ink()
    assert len(lapped.plates().shapes()) == 1 and len(lapped.edge().shapes()) == 1
    assert lapped.bounds().max_point.x == 78
    assert lapped.problems(nozzle=0.4) == []
    # The same plates in a batch are said to touch.
    assert kinds(BadgeSet(badges=[disc(), disc()], gap=-6).problems()) == ["touching"]


def test_a_runner_is_a_strip_below_each_row_with_a_stub_up_into_each_badge():
    row = BadgeSet(
        badges=[disc(), disc(), disc()],
        joined=True,
        join="runner",
        runner_width=4,
        runner_off=5,
        stub_width=3,
    )
    runner = row.runner()
    x0, y0, x1, y1 = runner.box()
    # The strip runs the row's length, 5 below the plates and 4 wide; the stubs rise
    # from it a millimetre into each plate.
    assert (x0, x1) == (-49, 49) and y0 == pytest.approx(-15 - 5 - 4)
    assert y1 == pytest.approx(-15 + BITE, abs=0.2)
    assert len(runner.shapes()) == 1 and len(row.edge().shapes()) == 1
    for i in range(3):
        assert runner.meet(row.plate(i)).area() > 0.5
    assert row.joins() == [] and row.joining()[0][1] == 3
    assert row.bounds().max_point.y == pytest.approx(30 + 5 + 4)
    assert row.stands()[0] == (15, 24)  # the plates stand above the runner
    grid = BadgeSet(
        badges=[disc() for _ in range(5)], lay="grid", columns=3, joined=True, join="runner"
    )
    assert grid.rows() == [[0, 1, 2], [3, 4]] and len(grid.runner().shapes()) == 2
    # The rows stand apart by the runner and its room as well as the gap, so the upper
    # row's runner is clear of the lower row's plates.
    upper, lower = grid.places()[0][1], grid.places()[3][1]
    assert upper - lower == 30 + 4 + 4 + 4
    assert not grid.runner().meet(grid.plate(3).inset(BITE + 0.01))
    assert len(grid.edge().shapes()) == 2
    assert not BadgeSet(badges=[disc(), disc()], joined=True).runner()  # tabs: no runner


def test_a_join_finer_than_the_nozzle_and_a_runner_too_near_for_the_tool_are_said():
    bars = BadgeSet(badges=[disc(), disc()], joined=True, join="bars", bar_width=0.3)
    (fine,) = bars.problems(nozzle=0.4)
    assert fine.says == "the bars are 0.3 mm wide, finer than the 0.4 mm nozzle that prints them"
    assert fine.fields == ["bar_width"]
    stubs = BadgeSet(badges=[disc(), disc()], joined=True, join="runner", stub_width=0.3)
    assert stubs.problems(nozzle=0.4)[0].fields == ["stub_width"]
    near = BadgeSet(
        badges=[disc("😀"), disc("😀")], gap=8, joined=True, join="runner", runner_off=2
    )
    close = [p for p in near.problems(tool=3) if p.kind == "too_close"]
    (found,) = close
    assert found.says == (
        "the 3 mm tool does not pass between the runner and the badges, 2 mm apart"
    )
    assert found.fields == ["runner_off", "tool"] and found.machine == "router"
    assert not [p for p in near.problems(tool=2) if p.kind == "too_close"]


def kinds(found) -> list:
    return [problem.kind for problem in found]


def test_nothing_is_said_of_a_set_laid_a_gap_apart():
    for joined in (False, True):
        made = BadgeSet(badges=[disc("😀"), disc("🤖"), disc("🚀")], gap=4, joined=joined)
        assert made.problems(nozzle=0.4, bed=(220, 220)) == []


def test_each_badge_s_own_problems_are_said_of_that_badge_where_it_stands():
    """A 12 mm face with 6 mm strokes, second of two and turned a quarter: its three
    problems name badge 2, its numbers by its place in the set, and a place in the set's
    frame. Turned, its mouth leaves its plate to the right and not below."""
    from apothecary.badges import Face

    blob = Stood(
        badge=Badge(plate=Plate.round(12, 6), marks=[Face(size=12, stroke=6)], depth=2), turn=90
    )
    made = BadgeSet(badges=[disc(), blob], gap=4)
    found = made.problems(nozzle=0.4)
    assert kinds(found) == ["merged", "merged", "heavy", "off_plate"]
    assert all(p.badge == 1 and p.mark == 0 for p in found)
    assert found[0].says == ("badge 2: the left eye and the mouth of the face run into one another")
    assert found[0].fields == ["badges.1.marks.0.stroke", "badges.1.marks.0.size"]
    middle = made.stands()[1]
    assert middle == (40, 15)
    off = found[3].where
    assert off.min[0] > middle[0] and off.max[0] > middle[0] + 6  # past its plate's right edge
    assert off.min[1] < middle[1] < off.max[1]
    # The same face alone and level leaves its plate below.
    alone = blob.badge.problems(nozzle=0.4)[3].where
    assert alone.min[1] < 0 and alone.min[0] < 6 < alone.max[0]


def test_badges_that_touch_or_run_together_are_said_of_both():
    """In a batch, plates that meet are one piece there and the mesh is not closed, which
    is why a batch keeps a gap. Joined, plates that run together are said too."""
    (touch,) = BadgeSet(badges=[disc(), disc()], gap=0).problems(nozzle=0.4)
    assert touch.kind == "touching" and (touch.badge, touch.other_badge) == (0, 1)
    assert touch.says.startswith("badges 1 and 2 touch: separate badges are one piece")
    assert touch.fields == ["gap", "badges.0.at", "badges.1.at"]
    assert touch.where.at == pytest.approx((30, 15), abs=0.01)
    (run,) = BadgeSet(badges=[disc(), disc()], gap=-6, joined=True).problems(nozzle=0.4)
    assert run.says == "badges 1 and 2 run into one another"
    assert BadgeSet(badges=[disc(), disc()], gap=0.5).problems(nozzle=0.4) == []


def test_a_tool_that_does_not_pass_between_two_plates_is_the_router_s_to_hear():
    made = BadgeSet(badges=[disc("😀"), disc("😀")], gap=4)
    close = [p for p in made.problems(tool=6) if p.kind == "too_close"]
    (found,) = close
    assert found.says == "the 6 mm tool does not pass between badges 1 and 2"
    assert found.machine == "router" and found.fields[:2] == ["gap", "tool"]
    assert 30 < found.where.at[0] < 34
    assert "too_close" not in kinds(made.problems(tool=3))
    assert "too_close" not in kinds(made.problems(nozzle=0.4))  # no tool named
    wide = BadgeSet(badges=[disc("😀"), disc("😀")], gap=6)
    assert "too_close" not in kinds(wide.problems(tool=6))  # as wide as the gap, it passes


def test_tabs_finer_than_the_nozzle_and_a_set_larger_than_its_bed_are_said():
    thin = BadgeSet(badges=[disc(), disc()], joined=True, tab_width=0.3)
    (fine,) = thin.problems(nozzle=0.4)
    assert (fine.kind, fine.machine, fine.fields) == ("too_fine", "printer", ["tab_width"])
    assert fine.says == "the tabs are 0.3 mm wide, finer than the 0.4 mm nozzle that prints them"
    assert thin.problems() == []  # no nozzle named
    assert BadgeSet(badges=[disc(), disc()], tab_width=0.3).problems(nozzle=0.4) == []  # a batch
    row = BadgeSet(badges=[disc() for _ in range(8)], gap=4)
    (off,) = row.problems(bed=(220, 220))
    assert off.kind == "off_bed" and off.fields == ["lay", "columns", "gap"]
    assert off.says == "the set is 268 by 30 mm, larger than the 220 by 220 mm it is made on"
    assert row.problems() == [] and row.problems(bed=(300, 300)) == []
    grid = BadgeSet(badges=[disc() for _ in range(8)], gap=4, lay="grid", columns=4)
    assert grid.problems(bed=(220, 220)) == []
