"""A plan of many pieces, read before anything is placed (apothecary/planner): the
ornament job, what each piece's part answers for it, and each thing wrong with a plan.
"""

from __future__ import annotations

import json

from click.testing import CliRunner

from apothecary.cli.main import cli
from apothecary.planner import (
    Filament,
    Machine,
    Piece,
    Plan,
    Sheet,
    Stock,
    held,
    lines,
    ornaments,
)
from apothecary.planner.example import ornament
from apothecary.planner.reading import _fits
from apothecary.projects.parts.badge import DEFAULT as BADGE

ROUTER = Machine(name="router", kind="router", x=400, y=600)
PRINTER = Machine(name="printer", kind="printer", x=220, y=220)
PLA = (Filament(profile="PLA", grams=100),)


def plan_of(*pieces, sheets=(), filament=PLA, machines=None):
    return Plan(
        name="a job",
        pieces=list(pieces),
        stock=Stock(sheets=list(sheets), filament=list(filament)),
        machines=[ROUTER, PRINTER] if machines is None else list(machines),
    )


def tree(made="cut", size="small", count=1):
    return Piece(part="badge", name="tree", params=ornament("🎄", size), count=count, made=made)


def kinds(found, kind=None):
    return [(p.kind, p.piece) for p in found.problems if kind is None or p.kind == kind]


def stops(found):
    """The problems that are the plan's own, without what a piece's part says of it."""
    return [(p.kind, p.piece) for p in found.problems if p.kind != "of_the_part"]


# --- the ornament job ------------------------------------------------------------------


def test_the_ornament_job_is_a_dozen_ornaments_half_cut_and_half_printed():
    found = held(ornaments())
    assert (found.count, found.cut, found.printed) == (12, 6, 6)
    assert [read.ways for read in found.pieces] == [["cut"]] * 3 + [["printed"]] * 3
    assert stops(found) == []


def test_each_ornament_is_a_badge_with_an_emoji_and_a_hole_to_hang_it_by():
    for piece in ornaments().pieces:
        numbers = BADGE.validate_overrides(piece.params)
        assert piece.part == "badge" and numbers["kind"] == "emoji"
        assert numbers["hang_hole"] > 0, piece.name


def test_the_three_sizes_need_three_end_mills_and_three_thicknesses_of_sheet():
    found = held(ornaments())
    assert found.bits == [6.0, 3.0, 2.0]
    assert [(row.thickness, row.pieces, row.sheets) for row in found.thicknesses] == [
        (2.0, 2, 1),
        (3.0, 2, 1),
        (6.0, 2, 1),
    ]
    # A printed piece names no end mill and no sheet.
    assert [(read.tool, read.thickness) for read in found.pieces[3:]] == [(None, None)] * 3


def test_a_plan_is_kept_as_json_and_read_back_the_same():
    plan = ornaments()
    assert Plan.model_validate_json(plan.model_dump_json()) == plan


def test_a_piece_is_as_large_as_its_part_says_at_its_numbers():
    found = held(
        plan_of(tree(size="medium"), sheets=[Sheet(x=100, y=100, thickness=3, material="ply")])
    )
    assert (found.pieces[0].x, found.pieces[0].y, found.pieces[0].z) == (40.0, 40.0, 3.0)


# --- a piece cut -----------------------------------------------------------------------


def test_a_cut_piece_with_no_sheet_of_its_thickness_is_said_by_its_place():
    sheet = Sheet(x=300, y=200, thickness=3, material="ply")
    found = held(plan_of(tree("printed"), tree("cut"), sheets=[sheet]))
    assert stops(found) == [("no_sheet", 1)]
    assert "no sheet is 2 mm thick" in found.problems[0].says
    assert found.pieces[1].ways == []


def test_a_piece_larger_than_every_sheet_of_its_thickness_is_said():
    small = Sheet(x=15, y=300, thickness=2, material="ply")
    assert stops(held(plan_of(tree(), sheets=[small]))) == [("too_large", 0)]
    large = Sheet(x=20, y=20, thickness=2, material="ply")
    assert stops(held(plan_of(tree(), sheets=[small, large]))) == []


def test_a_piece_is_turned_on_a_sheet_only_where_the_sheet_has_no_grain():
    plain = Sheet(x=80, y=120, thickness=10, material="ply")
    grained = plain.model_copy(update={"grain": "x"})
    assert _fits(120, 80, plain) and not _fits(120, 80, grained)
    assert _fits(80, 120, grained)
    # The router's coupon is 120 by 80: it lies on the plain sheet turned, and not on the other.
    coupon = Piece(part="router_coupon", made="cut")
    assert stops(held(plan_of(coupon, sheets=[plain]))) == []
    assert stops(held(plan_of(coupon, sheets=[grained]))) == [("too_large", 0)]


def test_a_cut_piece_needs_a_router_whose_table_holds_it():
    sheet = Sheet(x=300, y=200, thickness=2, material="ply")
    assert stops(held(plan_of(tree(), sheets=[sheet], machines=[PRINTER]))) == [("no_router", 0)]
    tiny = Machine(name="tiny", kind="router", x=10, y=10)
    assert stops(held(plan_of(tree(), sheets=[sheet], machines=[tiny]))) == [("off_table", 0)]


def test_a_part_that_is_not_cut_says_so_in_its_own_words():
    word = Piece(part="badge", name="word", params={"kind": "word"}, made="cut")
    found = held(plan_of(word))
    assert stops(found) == [("not_cut", 0)]
    assert "a word is printed, not cut" in found.problems[0].says
    printer_part = Piece(part="ender3", made="cut")
    assert "declares no cuts" in held(plan_of(printer_part)).problems[0].says


def test_more_pieces_than_the_sheets_hold_by_area_are_short_before_any_is_placed():
    sheet = Sheet(x=100, y=100, thickness=2, material="ply")
    assert kinds(held(plan_of(tree(count=25), sheets=[sheet])), "sheets_short") == []
    found = held(plan_of(tree(count=26), sheets=[sheet]))
    assert kinds(found, "sheets_short") == [("sheets_short", None)]
    assert (
        kinds(
            held(plan_of(tree(count=26), sheets=[sheet.model_copy(update={"count": 2})])),
            "sheets_short",
        )
        == []
    )


# --- a piece printed -------------------------------------------------------------------


def test_a_printed_piece_needs_a_printer_whose_bed_holds_it_and_filament():
    assert stops(held(plan_of(tree("printed"), machines=[ROUTER]))) == [("no_printer", 0)]
    tiny = Machine(name="tiny", kind="printer", x=10, y=10)
    assert stops(held(plan_of(tree("printed"), machines=[tiny]))) == [("off_bed", 0)]
    assert stops(held(plan_of(tree("printed"), filament=[]))) == [("no_filament", 0)]


# --- either way ------------------------------------------------------------------------


def test_a_piece_made_either_way_is_made_the_ways_that_work_and_only_they_are_said():
    sheet = Sheet(x=300, y=200, thickness=2, material="ply")
    both = held(plan_of(tree("either"), sheets=[sheet]))
    assert both.pieces[0].ways == ["cut", "printed"] and stops(both) == []
    # Counted neither as cut nor as printed while it could be either.
    assert (both.count, both.cut, both.printed) == (1, 0, 0)
    # And it takes no sheet of the plan's yet: which way it goes is not settled here.
    assert both.thicknesses == [] and both.bits == [2.0]

    one = held(plan_of(tree("either")))  # no sheet at all
    assert one.pieces[0].ways == ["printed"] and stops(one) == []
    assert (one.pieces[0].tool, one.pieces[0].thickness) == (None, None)
    assert one.bits == []

    none = held(plan_of(tree("either"), machines=[ROUTER]))
    assert [kind for kind, _ in stops(none)] == ["no_way", "no_sheet", "no_printer"]


# --- the piece itself ------------------------------------------------------------------


def test_a_piece_of_no_part_or_of_numbers_its_part_refuses_is_said_and_the_rest_is_read():
    found = held(
        plan_of(
            Piece(part="no_such_part"),
            Piece(part="badge", params={"diametre": 20}),
            Piece(part="badge", params={"diameter": -1}),
            Piece(part="badge", preset="nope"),
            tree("printed"),
        )
    )
    assert stops(found) == [
        ("no_part", 0),
        ("bad_numbers", 1),
        ("bad_numbers", 2),
        ("bad_numbers", 3),
    ]
    assert "diametre" in found.problems[1].says and "diameter" in found.problems[2].says
    assert "no preset 'nope'" in found.problems[3].says
    assert found.pieces[4].ways == ["printed"]


def test_what_a_piece_s_part_says_is_wrong_is_said_for_the_machine_that_makes_it():
    sheet = Sheet(x=300, y=200, thickness=2, material="ply")
    # At this size the 🎄 has lines finer than its end mill: the router's problem alone.
    assert [
        (p.kind, p.machine) for p in BADGE.problems(BADGE.validate_overrides(tree().params))
    ] == [("too_fine", "router")]
    cut = held(plan_of(tree("cut"), sheets=[sheet]))
    assert [(p.kind, p.of_the_part, p.piece) for p in cut.problems] == [
        ("of_the_part", "too_fine", 0)
    ]
    assert cut.problems[0].says.startswith("tree: ")
    assert held(plan_of(tree("printed"))).problems == []


# --- in words, and at the command line -------------------------------------------------


def test_a_plan_is_said_a_line_to_a_piece_with_what_is_wrong_last():
    plan = ornaments()
    said = lines(held(plan), plan)
    assert said[0] == "ornaments: 12 pieces, 6 cut and 6 printed"
    assert said[1] == (
        "  2 x 🎄 small, a badge 20 by 20 by 2 mm: cut with a 2 mm end mill from 2 mm sheet"
    )
    assert said[4] == "  2 x 🎁 small, a badge 20 by 20 by 2 mm: printed"
    assert "end mills: 6 mm, 3 mm, 2 mm" in said
    assert "router: cnc_router, 400 by 600 mm" in said

    clean = plan_of(tree("printed"))
    assert lines(held(clean), clean)[-1] == "nothing wrong, before anything is placed"


def test_the_command_writes_the_example_and_reads_it_back(tmp_path):
    run = CliRunner()
    written = run.invoke(cli, ["plan", "example"])
    assert written.exit_code == 0, written.output
    assert Plan.model_validate_json(written.output) == ornaments()

    file = tmp_path / "ornaments.json"
    file.write_text(written.output, encoding="utf-8")
    read = run.invoke(cli, ["plan", "read", str(file)])
    assert read.exit_code == 0, read.output
    assert read.output.splitlines() == lines(held(ornaments()), ornaments())

    as_json = run.invoke(cli, ["plan", "read", str(file), "--json-out"])
    assert json.loads(as_json.output) == held(ornaments()).model_dump(mode="json")
    assert "🎄 small" in as_json.output


def test_a_plan_with_problems_is_read_and_a_file_that_is_no_plan_is_refused(tmp_path):
    run = CliRunner()
    wrong = tmp_path / "wrong.json"
    wrong.write_text(plan_of(tree("cut")).model_dump_json(), encoding="utf-8")
    read = run.invoke(cli, ["plan", "read", str(wrong)])
    assert read.exit_code == 0 and "tree: no sheet is 2 mm thick" in read.output

    no_plan = tmp_path / "no.json"
    no_plan.write_text('{"name": "x", "pieces": [{"part": "badge", "count": 0}]}', encoding="utf-8")
    refused = run.invoke(cli, ["plan", "read", str(no_plan)])
    assert refused.exit_code != 0
    assert "is no plan: pieces.0.count" in refused.output


# --- the reference page ----------------------------------------------------------------


def test_the_reference_page_names_every_field_and_every_problem_of_the_planner():
    """docs/planner.md is where a plan's fields, each answer's and each problem are
    said: one added to the code and not to the page is one nobody is told of."""
    import re
    from pathlib import Path
    from typing import get_args

    from apothecary.planner import files, models, nesting, reading

    page = (Path(__file__).resolve().parents[1] / "docs" / "planner.md").read_text(encoding="utf-8")
    named = set(re.findall(r"[a-z_0-9]+", " ".join(re.findall(r"`([^`]+)`", page))))
    asked = [models.Plan, models.Piece, models.Sheet, models.Filament, models.Machine, models.Lay]
    answered = [
        reading.Held, reading.PieceRead, reading.Shape, reading.Thickness, reading.Problem,
        nesting.Nest, nesting.Nested, nesting.Placed, nesting.Offcut, nesting.LeftOver,
        files.Files, files.SheetFile,
    ]  # fmt: skip
    missing = [
        f"{model.__name__}.{field}"
        for model in (*asked, *answered)
        for field in model.model_fields
        if field not in named
    ]
    missing += [kind for kind in get_args(reading.Kind) if kind not in named]
    missing += [model.__name__ for model in answered if f"`{model.__name__}`" not in page]
    assert not missing, missing
    # And what a plan starts at, where the page says a number.
    lay = models.Lay()
    for said in (f"{lay.gap:g} mm", f"{lay.margin:g} mm", f"{lay.skin:g} mm", f"`{lay.hold}`"):
        assert said in page, said
