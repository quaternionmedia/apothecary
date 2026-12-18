"""A nested sheet's files (apothecary/planner/files.py): one toolpath for each sheet and
end mill, each piece's cuts where the piece lies, the hold, and the order of the cuts.
"""

from __future__ import annotations

import json
import math

import pytest
from click.testing import CliRunner

from apothecary.cam import toolpath
from apothecary.cam.models import Cuts, Disc, Groove, Hole, Outline, Pocket
from apothecary.cli.main import cli
from apothecary.planner import Filament, Machine, Piece, Plan, Sheet, Stock, ornaments
from apothecary.planner.example import ornament
from apothecary.planner.files import THROUGH, files, held_round, lines, moved, text
from apothecary.planner.models import Lay
from apothecary.planner.nesting import nest
from apothecary.planner.reading import cuts_of

ROUTER = Machine(name="router", kind="router", x=400, y=600)


def plan_of(*pieces, sheets, lay=None, machines=(ROUTER,)):
    return Plan(
        name="A job",
        pieces=list(pieces),
        stock=Stock(sheets=list(sheets), filament=[Filament(profile="PLA", grams=100)]),
        machines=list(machines),
        lay=lay or Lay(),
    )


def tree(count=1, size="small", **more):
    return Piece(
        part="badge",
        name=f"tree {size}",
        params={**ornament("🎄", size), **more},
        count=count,
        made="cut",
    )


def coupon(count=1):
    return Piece(part="router_coupon", name="coupon", count=count, made="cut")


def ply(x, y, thickness=2.0, **more):
    return Sheet(x=x, y=y, thickness=thickness, material="ply", **more)


def length(points):
    return sum(math.dist(a, b) for a, b in zip(points, points[1:], strict=False))


# --- which files -----------------------------------------------------------------------


def test_the_ornament_job_is_one_file_for_each_sheet_and_its_end_mill():
    found = files(ornaments())
    assert [(f.name, f.thickness, f.tool, f.pieces) for f in found.files] == [
        ("ornaments-2mm-sheet-1-1-2mm", 2.0, 2.0, 2),
        ("ornaments-3mm-sheet-2-1-3mm", 3.0, 3.0, 2),
        ("ornaments-6mm-sheet-3-1-6mm", 6.0, 6.0, 2),
    ]
    assert found.hold == "skin" and found.problems == []
    for file in found.files:
        assert (file.cuts.stock.x, file.cuts.stock.y, file.cuts.stock.thickness) == (
            300.0,
            200.0,
            file.thickness,
        )
        assert file.cuts.tool.diameter == file.tool


def test_a_sheet_whose_pieces_name_two_end_mills_is_two_files_the_widest_first():
    # A 30 mm tree cut with a 3 mm end mill, beside the 20 mm ones cut with a 2 mm.
    wide = tree(2, diameter=30.0, tool=3.0, hang_hole=3.0)
    found = files(plan_of(tree(3), wide, sheets=[ply(300, 200)]))
    assert [(f.tool, f.pieces) for f in found.files] == [(3.0, 2), (2.0, 3)]
    assert [f.name for f in found.files] == ["a-job-2mm-sheet-1-1-3mm", "a-job-2mm-sheet-1-1-2mm"]


def test_a_file_is_fed_no_harder_than_the_gentlest_of_its_pieces_asks(monkeypatch):
    from apothecary.planner import files as module

    plan = plan_of(tree(1), tree(1, diameter=24.0), sheets=[ply(300, 200)])
    real = module.cuts_of

    def one_gentler(piece, root=None):
        """The 24 mm tree's part asks for half the feed and half the pass."""
        cuts = real(piece) if root is None else real(piece, root)
        if piece.params["diameter"] != 24.0:
            return cuts
        feeds = cuts.feeds.model_copy(
            update={"cut": cuts.feeds.cut / 2, "plunge": cuts.feeds.plunge / 2}
        )
        return cuts.model_copy(update={"feeds": feeds, "step_down": cuts.step_down / 2})

    monkeypatch.setattr(module, "cuts_of", one_gentler)
    own = real(plan.pieces[0])
    file = files(plan).files[0]
    assert (file.cuts.feeds.cut, file.cuts.feeds.plunge) == (
        own.feeds.cut / 2,
        own.feeds.plunge / 2,
    )
    assert file.cuts.step_down == own.step_down / 2


# --- a piece's cuts where it lies ------------------------------------------------------


def test_each_piece_s_cuts_are_its_part_s_own_moved_to_where_it_lies():
    plan = plan_of(tree(2), sheets=[ply(300, 200)], lay=Lay(hold="drawn"))
    own = cuts_of(plan.pieces[0])
    placed = nest(plan).sheets[0].placed
    file = files(plan).files[0]
    discs = [op for op in file.cuts.operations if isinstance(op, Disc)]
    assert sorted((d.x, d.y) for d in discs) == sorted((p.x, p.y) for p in placed)
    # Nothing is lost or added: every cut of the part, once for each piece.
    assert len(file.cuts.operations) == 2 * len(own.operations)
    # The hanging hole is where the part puts it from the tree's middle.
    own_disc = own.operations[-1]
    own_hole = next(op for op in own.operations if isinstance(op, Hole))
    off = (round(own_hole.x - own_disc.x, 3), round(own_hole.y - own_disc.y, 3))
    holes = [op for op in file.cuts.operations if isinstance(op, Hole)]
    assert sorted((round(h.x - off[0], 3), round(h.y - off[1], 3)) for h in holes) == sorted(
        (p.x, p.y) for p in placed
    )


def test_a_cut_is_turned_a_quarter_with_its_piece():
    middle, to = (10.0, 20.0), (100.0, 100.0)
    hole = moved(Hole(x=13, y=20, diameter=2, depth=1), middle, to, turned=True)
    assert (hole.x, hole.y) == (100.0, 103.0)  # 3 to the right becomes 3 behind
    groove = moved(Groove(points=[(10, 20), (10, 25)], depth=1), middle, to, turned=True)
    assert groove.points == [(100.0, 100.0), (95.0, 100.0)]
    pocket = moved(Pocket(x=10, y=20, w=6, h=2, depth=1), middle, to, turned=True)
    assert (pocket.x, pocket.y, pocket.w, pocket.h) == (98.0, 100.0, 2.0, 6.0)
    still = moved(Outline(x=4, y=17, w=12, h=6, depth=3), middle, to, turned=False)
    assert (still.x, still.y, still.w, still.h) == (94.0, 97.0, 12.0, 6.0)


def test_a_turned_coupon_is_cut_round_where_it_lies_turned():
    plan = plan_of(coupon(), sheets=[ply(300, 300, 10.0)], lay=Lay(hold="drawn"))
    p = nest(plan).sheets[0].placed[0]
    assert p.turned
    around = files(plan).files[0].cuts.operations[-1]
    assert isinstance(around, Outline) and (around.w, around.h) == (80.0, 120.0)
    assert (around.x + around.w / 2, around.y + around.h / 2) == (p.x, p.y)


def test_a_file_s_tool_stays_on_its_sheet_a_margin_in():
    for hold in ("skin", "tabs", "drawn"):
        plan = plan_of(tree(40), sheets=[ply(300, 200)], lay=Lay(hold=hold, margin=5))
        file = files(plan).files[0]
        bounds = toolpath.write(file.cuts, file.name).bounds
        assert bounds.min[0] >= 5 - 0.01 and bounds.min[1] >= 5 - 0.01, (hold, bounds)
        assert bounds.max[0] <= 300 - 5 + 0.01 and bounds.max[1] <= 200 - 5 + 0.01


@pytest.mark.parametrize("hold", ["skin", "tabs", "drawn"])
def test_every_file_of_the_ornament_job_is_in_the_router_s_dialect(hold):
    from apothecary.firmware import grbl

    plan = ornaments()
    plan.lay.hold = hold
    for file in files(plan).files:
        count, wrong = grbl.check_gcode(text(file))
        assert wrong == [] and count > 100, (file.name, wrong[:3])
        assert file.messages == []


# --- the hold --------------------------------------------------------------------------


def test_a_skin_stops_the_cut_round_short_of_the_sheet_s_underside():
    for size, thickness in (("small", 2.0), ("large", 6.0)):
        plan = plan_of(tree(1, size), sheets=[ply(300, 200, thickness)], lay=Lay(skin=0.4))
        around = files(plan).files[0].cuts.operations[-1]
        assert isinstance(around, Disc) and around.depth == thickness - 0.4
    # A skin is never more than half the sheet.
    disc = Disc(x=50, y=50, diameter=20, depth=9)
    assert held_round(disc, 2.0, 1.0, Lay(skin=2.0))[0].depth == 0.5


def test_drawn_leaves_the_cut_round_as_the_part_draws_it():
    # The badge leaves a small face a skin of its own, and cuts a large one through.
    small = files(plan_of(tree(1), sheets=[ply(300, 200)], lay=Lay(hold="drawn")))
    assert small.files[0].cuts.operations[-1].depth == cuts_of(tree()).operations[-1].depth
    large = plan_of(tree(1, "large"), sheets=[ply(300, 200, 6.0)], lay=Lay(hold="drawn"))
    assert files(large).files[0].cuts.operations[-1].depth == 6.0 + 0.5


@pytest.mark.parametrize(
    "op, way_round",
    [
        (Disc(x=100, y=100, diameter=80, depth=6.5), math.pi * 86),
        (Outline(x=40, y=40, w=120, h=80, depth=6.5), 2 * (126 + 86)),
    ],
)
def test_tabs_are_left_standing_and_the_rest_is_cut_through(op, way_round):
    lay = Lay(hold="tabs", tabs=3, tab_width=4.0, tab_thickness=1.0)
    cut = held_round(op, 6.0, 6.0, lay)
    assert all(isinstance(g, Groove) for g in cut) and len(cut) == 6
    over, through = cut[0::2], cut[1::2]
    # Over a tab the tool's middle goes the tab's length and the tool's width, 1 mm up.
    assert [(g.depth, round(length(g.points), 1)) for g in over] == [(5.0, 10.0)] * 3
    assert {g.depth for g in through} == {6.0 + THROUGH}
    # The grooves join end to end, all the way round, and nothing is cut twice.
    assert all(a.points[-1] == b.points[0] for a, b in zip(cut, cut[1:], strict=False))
    assert cut[-1].points[-1] == cut[0].points[0]
    assert sum(length(g.points) for g in cut) == pytest.approx(way_round, rel=0.005)
    # The tabs are spread evenly: equal stretches of through cut between them.
    assert len({round(length(g.points), 1) for g in through}) == 1


def test_tabs_take_no_more_than_half_the_way_round_a_small_piece():
    disc = Disc(x=20, y=20, diameter=8, depth=2.5)
    cut = held_round(disc, 2.0, 2.0, Lay(hold="tabs", tabs=12, tab_width=4.0))
    over = [g for g in cut if g.depth < 2.0]
    whole = sum(length(g.points) for g in cut)
    assert 1 <= len(over) < 12 and sum(length(g.points) for g in over) <= whole * 0.5 + 0.01
    # A tab stands no higher than half the sheet.
    assert held_round(disc, 2.0, 2.0, Lay(hold="tabs", tab_thickness=5.0))[0].depth == 1.0


# --- the order of the cuts -------------------------------------------------------------


def pieces_in(file, plan):
    """For each cut of ``file``, which placed piece it is nearest: its piece."""
    placed = nest(plan).sheets[0].placed

    def where(op):
        if isinstance(op, Groove):
            return op.points[0]
        return (op.x, op.y)

    return [
        min(range(len(placed)), key=lambda n: math.dist(where(op), (placed[n].x, placed[n].y)))
        for op in file.cuts.operations
    ]


def test_a_piece_s_inner_cuts_are_made_before_it_is_cut_round():
    plan = plan_of(tree(6), tree(3, diameter=30.0), sheets=[ply(300, 200)])
    file = files(plan).files[0]
    whose = pieces_in(file, plan)
    seen_round = set()
    for op, piece in zip(file.cuts.operations, whose, strict=True):
        if isinstance(op, Disc):
            seen_round.add(piece)
        else:
            assert piece not in seen_round, "an inner cut after its piece was cut round"
    assert len(seen_round) == 9


def test_small_pieces_are_cut_round_before_large_ones():
    plan = plan_of(tree(3, diameter=30.0), tree(6), sheets=[ply(300, 200)])
    file = files(plan).files[0]
    assert [op.diameter for op in file.cuts.operations if isinstance(op, Disc)] == [20.0] * 6 + [
        30.0
    ] * 3


def test_the_order_kept_is_the_one_of_the_rule_keeping_orders_that_travels_least():
    plan = plan_of(tree(12), sheets=[ply(300, 200)])
    file = files(plan).files[0]
    written = toolpath.write(file.cuts, file.name)
    assert (file.rapid_mm, file.length_mm, file.time_s) == (
        written.rapid_mm,
        written.length_mm,
        written.time_s,
    )
    # Every order tried cuts the same cuts, and none of them travels less.
    from apothecary.planner import files as module

    tried = []
    real = module.orders

    def spy(pieces, step_down):
        tried.extend(real(pieces, step_down))
        return tried[-3:]

    module.orders = spy
    try:
        files(plan)
    finally:
        module.orders = real
    assert len(tried) == 3
    shared = file.cuts.model_dump(exclude={"operations"})
    travels = [toolpath.write(Cuts(operations=o, **shared), "x").rapid_mm for o in tried]
    assert file.rapid_mm == min(travels) and len(set(travels)) > 1
    key = lambda op: json.dumps(op.model_dump(), sort_keys=True)  # noqa: E731
    assert all(sorted(map(key, o)) == sorted(map(key, file.cuts.operations)) for o in tried)


def test_many_pieces_ordered_travel_less_than_in_the_order_they_were_laid():
    plan = plan_of(tree(24), sheets=[ply(300, 200)])
    file = files(plan).files[0]
    assert file.rapid_mm < file.laid_rapid_mm * 0.95


# --- problems, words and the command ---------------------------------------------------


def test_a_sheet_larger_than_every_router_s_table_is_said_and_its_file_still_written():
    small = Machine(name="small", kind="router", x=100, y=100)
    found = files(plan_of(tree(), sheets=[ply(300, 200)], machines=[small]))
    assert [p.kind for p in found.problems] == ["sheet_off_table"]
    assert (
        "2 mm sheet, 300 by 200 mm, is larger than every router's table" in found.problems[0].says
    )
    assert len(found.files) == 1
    turned = Machine(name="turned", kind="router", x=200, y=300)
    assert files(plan_of(tree(), sheets=[ply(300, 200)], machines=[turned])).problems == []


def test_files_are_said_a_file_at_a_time_with_the_travel_both_ways():
    found = files(ornaments())
    said = lines(found)
    assert said[0] == "held by skin"
    file = found.files[0]
    assert said[1] == (
        f"ornaments-2mm-sheet-1-1-2mm: 2 pieces, a 2 mm end mill, {round(file.length_mm)} mm of "
        f"cut, {max(1, round(file.time_s / 60))} min"
    )
    assert said[2] == (
        f"  travel between cuts {round(file.rapid_mm)} mm, "
        f"{round(file.laid_rapid_mm)} mm in the order laid"
    )
    printed = Piece(part="badge", params=ornament("🎄", "small"), made="printed")
    assert lines(files(plan_of(printed, sheets=[ply(300, 200)]))) == ["nothing to cut"]


def test_the_command_writes_a_file_for_each_and_takes_another_hold(tmp_path):
    run = CliRunner()
    file = tmp_path / "ornaments.json"
    file.write_text(ornaments().model_dump_json(), encoding="utf-8")
    out = tmp_path / "cut"
    said = run.invoke(cli, ["plan", "files", str(file), "--out", str(out)])
    assert said.exit_code == 0, said.output
    assert said.output.splitlines() == lines(files(ornaments()))
    found = files(ornaments())
    assert sorted(p.name for p in out.iterdir()) == sorted(f"{f.name}.gcode" for f in found.files)
    first = (out / f"{found.files[0].name}.gcode").read_text(encoding="utf-8")
    assert first == text(found.files[0]) and first.startswith("(apothecary toolpath: ornaments-")

    tabs = run.invoke(cli, ["plan", "files", str(file), "--hold", "tabs", "--json-out"])
    answer = json.loads(tabs.output)
    assert answer["hold"] == "tabs"
    tabbed = ornaments()
    tabbed.lay.hold = "tabs"
    assert answer == files(tabbed).model_dump(mode="json")
