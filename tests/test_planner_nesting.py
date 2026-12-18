"""A plan's cut pieces nested onto its sheets, outline against outline
(apothecary/planner/nesting.py). The spacing is checked here from the pieces' own
circles and rectangles, not from the polygons the placing works in.
"""

from __future__ import annotations

import json
import math
from itertools import combinations

from click.testing import CliRunner

from apothecary.cli.main import cli
from apothecary.planner import Filament, Machine, Piece, Plan, Sheet, Stock, held, ornaments
from apothecary.planner.drawing import svg
from apothecary.planner.example import ornament
from apothecary.planner.models import Lay
from apothecary.planner.nesting import KEEP, Placed, lines, nest, no_fit

ROUTER = Machine(name="router", kind="router", x=400, y=600)
PRINTER = Machine(name="printer", kind="printer", x=220, y=220)
TOLERANCE = 0.005  # mm: the placing counts in thousandths


def plan_of(*pieces, sheets, lay=None):
    return Plan(
        name="a job",
        pieces=list(pieces),
        stock=Stock(sheets=list(sheets), filament=[Filament(profile="PLA", grams=100)]),
        machines=[ROUTER, PRINTER],
        lay=lay or Lay(),
    )


def tree(count=1, size="small", made="cut"):
    return Piece(part="badge", name="tree", params=ornament("🎄", size), count=count, made=made)


def coupon(count=1):
    """The router's coupon: a rectangle 120 by 80, cut with a 6 mm end mill from 10 mm."""
    return Piece(part="router_coupon", name="coupon", count=count, made="cut")


def ply(x, y, thickness=2.0, **more):
    return Sheet(x=x, y=y, thickness=thickness, material="ply", **more)


def between(a: Placed, b: Placed) -> float:
    """The sheet between two pieces' outlines, from their own circles and rectangles."""
    dx, dy = abs(a.x - b.x), abs(a.y - b.y)
    if a.round and b.round:
        return math.hypot(dx, dy) - a.w / 2 - b.w / 2
    if not a.round and not b.round:
        return math.hypot(max(dx - (a.w + b.w) / 2, 0), max(dy - (a.h + b.h) / 2, 0))
    disc, box = (a, b) if a.round else (b, a)
    return math.hypot(max(dx - box.w / 2, 0), max(dy - box.h / 2, 0)) - disc.w / 2


def laid_as_asked(nested, plan):
    """Every pair on a sheet has the gap between their kerfs, and every kerf stands the
    margin in from its sheet's edge. Returns how many pairs were checked."""
    gap, margin, pairs = plan.lay.gap, plan.lay.margin, 0
    for sheet in nested.sheets:
        for p in sheet.placed:
            reach_x, reach_y = p.w / 2 + p.tool + margin, p.h / 2 + p.tool + margin
            assert reach_x - TOLERANCE <= p.x <= sheet.x - reach_x + TOLERANCE, (p, sheet.x)
            assert reach_y - TOLERANCE <= p.y <= sheet.y - reach_y + TOLERANCE, (p, sheet.y)
        for a, b in combinations(sheet.placed, 2):
            assert between(a, b) >= a.tool + b.tool + gap - TOLERANCE, (a, b, between(a, b))
            pairs += 1
    return pairs


# --- what a piece's outline is ---------------------------------------------------------


def test_a_cut_piece_s_outline_is_what_its_part_s_cuts_cut_round():
    found = held(plan_of(tree(), coupon(), tree(made="printed"), sheets=[ply(300, 200)]))
    assert found.pieces[0].outline.model_dump() == {"round": True, "x": 20.0, "y": 20.0}
    assert found.pieces[1].outline.model_dump() == {"round": False, "x": 120.0, "y": 80.0}
    assert found.pieces[2].outline is None


def test_where_two_outlines_cannot_stand_is_the_outline_of_their_difference():
    square = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    wide = [(-3, -1), (3, -1), (3, 1), (-3, 1)]
    assert sorted(no_fit(square, wide)) == [(-4, -2), (-4, 2), (4, -2), (4, 2)]


# --- the ornament job ------------------------------------------------------------------


def test_the_ornament_job_s_cut_pieces_lie_two_to_a_sheet_of_their_thickness():
    plan = ornaments()
    nested = nest(plan)
    assert [(s.thickness, [p.name for p in s.placed]) for s in nested.sheets] == [
        (2.0, ["🎄 small", "🎄 small"]),
        (3.0, ["⭐ medium", "⭐ medium"]),
        (6.0, ["🔔 large", "🔔 large"]),
    ]
    assert (nested.untouched, nested.left_over, nested.unsettled, nested.problems) == (0, [], 0, [])
    assert laid_as_asked(nested, plan) == 3


def test_the_first_piece_stands_its_kerf_and_the_margin_in_from_the_front_left_corner():
    first = nest(ornaments()).sheets[0].placed[0]
    # A 20 mm tree, a 2 mm end mill and a 5 mm margin: 10 + 2 + 5.
    assert (first.x, first.y, first.tool) == (17.0, 17.0, 2.0)
    wider = ornaments()
    wider.lay = Lay(gap=2, margin=12)
    assert nest(wider).sheets[0].placed[0].x == 24.0


# --- outline against outline -----------------------------------------------------------


def test_many_round_pieces_keep_the_gap_between_kerfs_and_the_margin_at_the_edge():
    plan = plan_of(tree(40), tree(12, "medium"), sheets=[ply(300, 200), ply(300, 200, 3.0)])
    nested = nest(plan)
    assert [len(s.placed) for s in nested.sheets] == [40, 12] and not nested.left_over
    assert laid_as_asked(nested, plan) == 40 * 39 // 2 + 12 * 11 // 2


def test_a_wider_gap_is_kept_and_none_lets_two_kerfs_touch():
    for gap in (0.0, 2.0, 7.5):
        plan = plan_of(tree(12), sheets=[ply(300, 200)], lay=Lay(gap=gap, margin=5))
        nested = nest(plan)
        laid_as_asked(nested, plan)
        a, b = nested.sheets[0].placed[:2]
        # The second touches the first: no farther than asked, by the polygon's slack.
        assert between(a, b) - (a.tool + b.tool + gap) < 0.1


def test_round_pieces_settle_into_the_hollows_and_reach_less_far_than_rows_of_squares():
    # A tree's square with its kerf and half a gap each side is 26 mm, the first 17 in.
    # A 200 mm sheet holds seven up, so sixty in rows are nine columns: 17 + 8 * 26 + 12.
    plan = plan_of(tree(60), sheets=[ply(300, 200)])
    nested = nest(plan)
    assert len(nested.sheets[0].placed) == 60 and laid_as_asked(nested, plan)
    assert max(p.x + p.w / 2 + p.tool for p in nested.sheets[0].placed) < 237 - 10


def test_where_straight_rows_hold_more_than_the_hollows_do_the_rows_are_kept():
    # Four across and four up exactly: rows hold sixteen, and the hollows two fewer.
    plan = plan_of(tree(30), sheets=[ply(10 + 4 * 26 + 6, 10 + 4 * 26)])
    nested = nest(plan)
    assert len(nested.sheets[0].placed) == 16 and nested.left_over[0].count == 14
    assert laid_as_asked(nested, plan)
    assert sorted({p.x for p in nested.sheets[0].placed}) == [17.0, 43.0, 69.0, 95.0]


def test_round_and_square_pieces_of_several_end_mills_share_a_sheet():
    disc = Piece(
        part="badge",
        name="large",
        params={**ornament("🔔", "large"), "thickness": 10.0},
        count=3,
        made="cut",
    )
    plan = plan_of(disc, coupon(2), sheets=[ply(400, 300, 10.0)])
    nested = nest(plan)
    assert sorted(p.name for p in nested.sheets[0].placed) == ["coupon"] * 2 + ["large"] * 3
    assert laid_as_asked(nested, plan) == 10
    # The largest are placed first, whatever the plan's order.
    assert [p.name for p in nested.sheets[0].placed][:2] == ["coupon", "coupon"]


# --- sheets ----------------------------------------------------------------------------


def test_a_second_sheet_is_opened_only_when_the_first_is_full():
    sheet = ply(100, 100, count=3)
    few = nest(plan_of(tree(4), sheets=[sheet]))
    assert ([len(s.placed) for s in few.sheets], few.untouched) == ([4], 2)
    plan = plan_of(tree(14), sheets=[sheet])
    many = nest(plan)
    assert [s.number for s in many.sheets] == [1, 2] and many.untouched == 1
    assert sum(len(s.placed) for s in many.sheets) == 14
    assert len(many.sheets[0].placed) > len(many.sheets[1].placed)
    laid_as_asked(many, plan)


def test_a_piece_lies_only_on_a_sheet_of_its_own_thickness():
    plan = plan_of(tree(2), tree(2, "medium"), sheets=[ply(100, 100, 3.0), ply(100, 100, 2.0)])
    nested = nest(plan)
    assert [(s.sheet, s.thickness, {p.w for p in s.placed}) for s in nested.sheets] == [
        (0, 3.0, {40.0}),
        (1, 2.0, {20.0}),
    ]


def test_pieces_the_sheets_have_no_room_for_are_left_over_and_said():
    nested = nest(plan_of(tree(40), sheets=[ply(100, 100)]))
    placed = len(nested.sheets[0].placed)
    assert 0 < placed < 40
    assert [(o.piece, o.name, o.count) for o in nested.left_over] == [(0, "tree", 40 - placed)]
    assert [(p.kind, p.piece) for p in nested.problems] == [("left_over", 0)]
    assert nested.problems[0].says == f"tree: {40 - placed} left over, with no room on a 2 mm sheet"


def test_a_piece_is_turned_a_quarter_only_on_a_sheet_with_no_grain():
    # The coupon is 120 by 80, with a 6 mm kerf and a 5 mm margin each side: only turned here.
    narrow = dict(x=110, y=150, thickness=10.0)
    turned = nest(plan_of(coupon(), sheets=[ply(**narrow)]))
    p = turned.sheets[0].placed[0]
    assert (p.turned, p.w, p.h) == (True, 80.0, 120.0)
    grained = nest(plan_of(coupon(), sheets=[ply(**narrow, grain="y")]))
    # Reading the plan already says it is larger than the sheet, so there is nothing to lay.
    assert grained.sheets == [] and grained.left_over == []
    assert [
        p.kind for p in held(plan_of(coupon(), sheets=[ply(**narrow, grain="y")])).problems
    ] == ["too_large"]
    # Where it lies either way it is laid the way that reaches least far across.
    either = nest(plan_of(coupon(), sheets=[ply(300, 300, 10.0)])).sheets[0].placed[0]
    assert either.turned and either.x < 60
    # On the same sheet with a grain it stays as drawn.
    grained = nest(plan_of(coupon(), sheets=[ply(300, 300, 10.0, grain="x")])).sheets[0].placed[0]
    assert (grained.turned, grained.w, grained.h) == (False, 120.0, 80.0)


def test_a_piece_that_exactly_fills_what_the_margins_leave_is_placed():
    # 20 across, a 2 mm kerf and a 5 mm margin each side: 34 mm, and no room to move.
    assert len(nest(plan_of(tree(), sheets=[ply(34, 34)])).sheets[0].placed) == 1
    assert nest(plan_of(tree(), sheets=[ply(33.9, 34)])).sheets == []
    # A strip one piece deep: the pieces go along it, a kerf and the gap apart.
    plan = plan_of(tree(5), sheets=[ply(200, 34)])
    strip = nest(plan)
    assert len(strip.sheets[0].placed) == 5 and laid_as_asked(strip, plan) == 10
    assert {p.y for p in strip.sheets[0].placed} == {17.0}


def test_a_piece_made_either_way_is_not_placed_and_is_counted():
    nested = nest(plan_of(tree(3, made="either"), tree(2), sheets=[ply(300, 200)]))
    assert (len(nested.sheets[0].placed), nested.unsettled) == (2, 3)


# --- what is used and what is left ------------------------------------------------------


def test_a_sheet_s_share_used_is_its_pieces_own_area():
    nested = nest(plan_of(tree(2), sheets=[ply(100, 100)]))
    assert nested.sheets[0].used == round(2 * math.pi * 10**2 / 100**2, 4)


def test_an_offcut_is_a_rectangle_no_kerf_reaches_and_a_sliver_is_not_said():
    plan = plan_of(tree(2), sheets=[ply(300, 200)])
    sheet = nest(plan).sheets[0]
    right, back = sheet.offcuts
    # Past the pieces' kerfs, the whole depth of the sheet. Behind them, as wide as they reach.
    assert (right.x0, right.y0, right.x, right.y) == (29.0, 0.0, 271.0, 200.0)
    assert (back.x0, back.x) == (0.0, 29.0) and back.y0 + back.y == 200.0
    for offcut in sheet.offcuts:
        for p in sheet.placed:
            clear_x = offcut.x0 >= p.x + p.w / 2 + p.tool - TOLERANCE
            clear_y = offcut.y0 >= p.y + p.h / 2 + p.tool - TOLERANCE
            assert clear_x or clear_y
    sliver = nest(plan_of(tree(), sheets=[ply(29 + KEEP - 1, 29 + KEEP - 1)])).sheets[0]
    assert sliver.offcuts == []


# --- in words, drawn, and at the command line ------------------------------------------


def test_a_nest_is_said_a_sheet_at_a_time_with_each_piece_s_place():
    said = lines(nest(ornaments()))
    assert said[0] == "2 mm birch plywood, 300 by 200 mm, sheet 1: 2 pieces, 1% of it"
    assert said[1] == "  🎄 small at 17, 17"
    assert said[3] == "  left: 271 by 200 mm from 29, 0"
    full = lines(nest(plan_of(tree(40), tree(2, made="either"), sheets=[ply(100, 100, count=1)])))
    assert full[-2] == "2 made either way, not placed" and "left over" in full[-1]
    assert lines(nest(plan_of(tree(made="printed"), sheets=[ply(100, 100)]))) == [
        "1 sheet not used",
        "nothing to cut",
    ]


def test_the_drawing_has_a_sheet_and_each_piece_with_its_kerf_and_its_emoji():
    nested = nest(ornaments())
    drawn = svg(nested)
    assert drawn.count('class="sheet"') == 3
    assert drawn.count('class="piece"') == 6 and drawn.count('class="kerf"') == 6
    assert drawn.count(">🔔</text>") == 2
    assert drawn.count('class="offcut"') == sum(len(s.offcuts) for s in nested.sheets)
    # The first tree, 17 from the sheet's front-left corner, 10 mm and its 2 mm kerf across.
    assert '<circle class="kerf" cx="17" cy="17" r="12"' in drawn


def test_the_command_nests_a_plan_s_file_and_draws_it(tmp_path):
    run = CliRunner()
    file = tmp_path / "ornaments.json"
    file.write_text(ornaments().model_dump_json(), encoding="utf-8")
    said = run.invoke(cli, ["plan", "nest", str(file)])
    assert said.exit_code == 0, said.output
    assert said.output.splitlines() == lines(nest(ornaments()))

    picture = tmp_path / "ornaments.svg"
    as_json = run.invoke(cli, ["plan", "nest", str(file), "--json-out", "--svg", str(picture)])
    assert json.loads(as_json.output) == nest(ornaments()).model_dump(mode="json")
    assert picture.read_text(encoding="utf-8") == svg(nest(ornaments()))

    full = tmp_path / "full.json"
    full.write_text(plan_of(tree(40), sheets=[ply(100, 100)]).model_dump_json(), encoding="utf-8")
    over = run.invoke(cli, ["plan", "nest", str(full)])
    assert over.exit_code == 0 and "left over" in over.output
