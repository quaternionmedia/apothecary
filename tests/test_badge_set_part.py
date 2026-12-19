"""parts/badge_set: several badges as one part, beside the single badge: marks on one
plate, a batch of separate badges, or badges joined into one piece."""

from __future__ import annotations

import json
import math

import pytest
from click.testing import CliRunner

from apothecary.badges import Badge, BadgeSet, Emoji, Face, Word
from apothecary.cam import toolpath
from apothecary.cam.models import Disc, Groove, Hole
from apothecary.machine_plans import kinds_that_make
from apothecary.projects.parts import badge, badge_set
from apothecary.projects.parts.badge_set import (
    DEFAULT,
    PRESETS,
    Params,
    Refused,
    joined,
    made_of,
)
from apothecary.projects.parts.base import scad_variables
from apothecary.projects.parts.drafts import editable
from apothecary.projects.parts.params import applying
from apothecary.projects.parts.stl_renderer import geometry_scad, sources_of

SMALL = {"diameter": 30.0, "thickness": 3.0, "depth": 1.0}


def kinds(found) -> list:
    return [problem.kind for problem in found]


def said(params=None, **more) -> list:
    """The part's problems but the router's fineness: an emoji is finer than any tool at
    these sizes, which is the router's alone to hear."""
    found = DEFAULT.problems(params, **more)
    return [p for p in found if not (p.kind == "too_fine" and p.machine == "router")]


def test_it_is_a_part_beside_the_badge_built_in_python():
    """Its tracked SCAD is what its geometry generates at the defaults, as the badge's
    is, and it goes stale with what draws a badge."""
    assert DEFAULT.name == "badge_set" and DEFAULT.geometry({}) is not None
    assert not editable(DEFAULT)
    text = DEFAULT.source_file.read_text(encoding="utf-8")
    assert text == geometry_scad(DEFAULT, {})
    assert scad_variables(DEFAULT.source_file) == set() and "text(" not in text
    built = {path.name for path in sources_of(DEFAULT)}
    assert {"sets.py", "ink.py", "badge.py", "badge_set.py", "emoji_outline.py"} <= built
    # The Badge window composes the one badge or mark chosen of it, and the Set window
    # its list.
    assert "badge" in DEFAULT.tags and DEFAULT.is_a_set


def test_its_presets_are_each_way_of_making_it():
    assert list(PRESETS) == [
        "plate", "batch", "grid", "ring", "wreath", "wreaths", "tabs", "bars", "overlap",
        "runner",
    ]  # fmt: skip
    assert DEFAULT.preset("grid") == {"made": "batch", "columns": 4, "rows": 2, "emoji": "⭐🌙"}
    assert DEFAULT.preset("plate") == {"made": "plate"}
    assert DEFAULT.preset("runner") == {"made": "joined", "join": "runner"}
    assert all(len(preset.label) <= 12 for preset in PRESETS.values())
    sizes = {name: DEFAULT.get_bounds(DEFAULT.preset(name)).max_point for name in PRESETS}
    assert {n: (p.x, p.y, p.z) for n, p in sizes.items()} == {
        "plate": (160, 50, 4),
        "grid": (4 * 30 + 3 * 4, 2 * 30 + 4, 3),
        "ring": (100, 100, 4),
        "wreath": (100, 100, 4),
        "wreaths": (4 * 80 + 3 * 6, 80, 4),
        "batch": (98, 30, 3),
        "tabs": (98, 30, 3),
        "bars": (98, 30, 3),
        "overlap": (78, 30, 3),
        "runner": (98, 38, 3),
    }
    scads = {name: geometry_scad(DEFAULT, DEFAULT.preset(name)) for name in PRESETS}
    assert len(set(scads.values())) == len(PRESETS)


def test_one_plate_has_its_marks_laid_on_a_plate_of_the_set_s_own_numbers():
    """The marks are laid as badges are: in a row, each a footprint wide, a face the
    circle it is drawn for; a mark's ``at`` moves it from there and its turn turns it."""
    made = made_of(Params(made="plate"))
    assert isinstance(made, Badge) and made.depth == 1.2
    assert (made.plate.shape, made.plate.width, made.plate.height) == ("rounded", 160, 50)
    rocket, word, face = made.marks
    assert isinstance(rocket, Emoji) and isinstance(word, Word) and isinstance(face, Face)
    assert rocket.at[0] < word.at[0] < face.at[0] and rocket.at[1] == word.at[1] == 0
    assert made.problems(nozzle=0.4) == []
    nudged = Params(
        made="plate",
        marks=[
            {"kind": "emoji", "emoji": "🚀", "size": 30},
            {"kind": "word", "text": "GO", "size": 18, "at": [0, 6], "turn": 90},
        ],
    )
    first, second = made_of(nudged).marks
    assert second.at[1] == 6 and second.turn == 90
    level = made_of(
        nudged.model_copy(update={"marks": [nudged.marks[0], Word(text="GO", size=18)]})
    )
    # Stood on end the word takes less room along the row, so its neighbour stands nearer
    # the middle.
    assert abs(first.at[0]) < abs(level.marks[0].at[0])
    disc = made_of(Params(made="plate", plate="round", width=90))
    assert disc.plate.shape == "round" and disc.bounds().max_point.y == 90


def test_a_batch_and_a_joined_piece_are_badges_each_with_its_own_numbers():
    """Each badge of the list is the single badge its own fields say, whatever its
    neighbours are: a face beside a word beside an emoji, each of its own size, moved
    and turned by its own ``at`` and ``turn``."""
    mixed = Params(
        made="batch",
        badges=[
            {"kind": "face", "face": "wink", "diameter": 40, "stroke": 3, "thickness": 3, "depth": 1},
            {"kind": "word", "text": "HI", "width": 50, "height": 20, "text_size": 10,
             "thickness": 2, "depth": 0.6, "turn": 90},
            {"kind": "emoji", "emoji": "⭐", **SMALL, "at": [0, -5]},
        ],
    )  # fmt: skip
    made = made_of(mixed)
    assert isinstance(made, BadgeSet) and not made.joined
    for item, stood in zip(mixed.badges, made.badges, strict=True):
        assert stood.badge == badge.badge_of(item) and (stood.at, stood.turn) == (
            item.at,
            item.turn,
        )
    assert [s.box() for s in made.badges] == [
        pytest.approx((40, 40), abs=1e-3),
        pytest.approx((20, 50), abs=1e-3),
        pytest.approx((30, 30), abs=1e-3),
    ]
    assert made.places()[2][1] == -5
    box = DEFAULT.get_bounds(mixed.model_dump())
    assert (box.max_point.x, box.max_point.z) == (40 + 4 + 20 + 4 + 30, 3)
    tabs = made_of(Params(made="joined", join="tabs", tab_width=3, tab_thickness=0.8, pairs="1-3"))
    assert tabs.joined and (tabs.join, tabs.tab_width, tabs.tab_thickness) == ("tabs", 3, 0.8)
    assert tabs.joins() == [(0, 2)]
    runner = made_of(
        Params(made="joined", join="runner", runner_width=5, runner_off=6, stub_width=2)
    )
    assert (runner.runner_width, runner.runner_off, runner.stub_width) == (5, 6, 2)
    assert made_of(Params(made="joined", join="overlap", overlap=9)).overlap == 9
    assert made_of(Params(made="joined", join="bars", bar_width=4)).bar_width == 4


def test_a_list_is_given_as_json_text_too_and_pairs_as_they_are_written():
    """``-p`` hands a value over as text: a list is read from JSON, and what is no list
    or no pair is refused in words."""
    given = json.dumps([{"kind": "emoji", "emoji": "⭐", **SMALL}])
    assert Params(badges=given).badges[0].emoji == "⭐"
    assert Params(marks='[{"kind": "word", "text": "HI"}]').marks[0].text == "HI"
    with pytest.raises(ValueError, match="a list as JSON"):
        Params(badges="⭐ ⭐")
    with pytest.raises(ValueError, match="a list as JSON"):
        Params(marks='{"kind": "word"}')
    assert joined("") is None and joined("1-2, 2-3") == [(0, 1), (1, 2)]
    for bad in ("1", "a-b", "0-1", "1-2-3"):
        with pytest.raises(ValueError, match="is no pair of badges"):
            Params(pairs=bad)
    with pytest.raises(ValueError, match="a set of 3 joins two different badges it has"):
        made_of(Params(made="joined", pairs="1-9"))
    run = CliRunner().invoke
    from apothecary.cli import cli

    out = run(
        cli,
        ["parts", "problems", "badge_set@batch", "-p", f"badges={given}", "-p", "columns=1",
         "--json-out"],
    )  # fmt: skip
    assert out.exit_code == 0, out.output
    assert [p["badge"] for p in json.loads(out.output)] == [0]


def test_the_fields_shown_are_those_of_the_way_it_is_made_and_the_join_chosen():
    shown = {name: set(applying(DEFAULT, DEFAULT.preset(name))) for name in PRESETS}
    every = {"made", "lay", "tool", "skin", "stock_margin"}
    grid = {"badges", "rows", "columns", "emoji", "fill"}
    assert shown["batch"] == every | grid | {"gap"}
    assert shown["plate"] == every | {
        "marks", "plate", "width", "height", "thickness", "depth", "hang_hole", "gap",
        "heavy_stroke", "heavy_gap", "columns", "ring_word", "centre_word", "marks_are", "edge",
    }  # fmt: skip
    joined_ = every | grid | {"join", "hold"}
    assert shown["tabs"] == joined_ | {"gap", "tab_width", "tab_thickness", "pairs"}
    assert shown["bars"] == joined_ | {"gap", "bar_width", "pairs"}
    assert shown["overlap"] == joined_ | {"overlap"}
    assert shown["runner"] == joined_ | {"gap", "runner_width", "runner_off", "stub_width"}
    assert "columns" in applying(DEFAULT, {"lay": "grid"})
    # Every field of the set is shown for some way of making it.
    seen = set().union(*shown.values()) | {"columns"}
    assert "ring_count" in applying(DEFAULT, {**DEFAULT.preset("ring"), "ring_of": "word"})
    assert seen | {"edge_size", "edge_cut", "edge_step"} == set(Params.model_fields)
    assert "edge_size" in applying(DEFAULT, {"made": "plate", "edge": "domed"})
    ring = set(applying(DEFAULT, DEFAULT.preset("ring")))
    assert {"ring_word", "centre_word", "ring_of", "ring_size", "centre_size", "ring_radius", "ring_start"} <= ring
    assert "ring_count" in ring and "ring_radius" not in shown["plate"]


def test_what_is_wrong_is_said_in_the_set_s_own_fields_with_the_mark_or_badge_it_is_of():
    """A mark's or a badge's problem names its list and says which by its place; plates
    that touch name the gap; nothing is refused."""
    values = DEFAULT.validate_overrides({"made": "batch", "gap": 0})
    assert "polygon(" in geometry_scad(DEFAULT, values)
    touch = [p for p in DEFAULT.problems(values) if p.kind == "touching"]
    assert len(touch) == 2 and touch[0].fields == ["gap", "badges"]
    assert (touch[0].badge, touch[0].other_badge) == (0, 1)
    lapped = DEFAULT.problems({"made": "joined", "join": "overlap"})
    assert "touching" not in kinds(lapped)
    small = DEFAULT.problems({"made": "plate", "width": 60})
    off = [p for p in small if p.kind == "off_plate"]
    assert off and off[0].fields == ["marks", "width", "height"] and off[0].mark == 0
    assert off[0].says == "mark 1, the emoji leaves the plate"
    fine = DEFAULT.problems({"made": "joined", "tab_width": 0.3})
    assert [p.fields for p in fine if p.kind == "too_fine" and p.machine == "printer"] == [
        ["tab_width"]
    ]
    assert said() == [] and DEFAULT.has_problems
    # What is left is the router's: each emoji finer than the tool the set names.
    assert {(p.kind, p.machine) for p in DEFAULT.problems()} == {("too_fine", "router")}


def test_a_heavy_stroke_is_said_by_each_badge_s_own_numbers_and_one_plate_s_by_the_set_s():
    blob = {"kind": "face", "diameter": 20, "stroke": 6, "thickness": 3, "depth": 1}
    found = DEFAULT.problems({"badges": [blob, {**blob, "heavy_stroke": 0, "heavy_gap": 0}]})
    heavy = [p for p in found if p.kind == "heavy"]
    assert len(heavy) == 3 and {p.badge for p in heavy} == {0}
    assert heavy[0].fields == ["badges"] and heavy[0].says.startswith("badge 1: the strokes")
    marks = [{"kind": "face", "size": 20, "stroke": 6}]
    plate = {"made": "plate", "marks": marks, "width": 60}
    assert len([p for p in DEFAULT.problems(plate) if p.kind == "heavy"]) == 3
    quiet = {**plate, "heavy_stroke": 0, "heavy_gap": 0}
    assert "heavy" not in kinds(DEFAULT.problems(quiet))


def test_a_set_larger_than_the_bed_it_is_handed_is_said():
    eight = [{"kind": "emoji", **SMALL}] * 8
    row = {"badges": eight, "lay": "row"}
    (off,) = said(row, bed=(220, 220))
    assert off.kind == "off_bed" and off.fields == ["lay", "columns", "gap"]
    assert off.says == "the set is 268 by 30 mm, larger than the 220 by 220 mm it is made on"
    assert said(row) == [] and said(row, bed=(300, 300)) == []
    assert said({**row, "lay": "grid", "columns": 4}, bed=(220, 220)) == []
    (plate,) = [p for p in said({"made": "plate"}, bed=(120, 120)) if p.kind == "off_bed"]
    assert plate.says == "the plate is 160 by 50 mm, larger than the 120 by 120 mm it is made on"
    assert plate.fields == ["width", "height"]
    corner = [((0, 0, 0), (1, 0, 0), (0, 1, 0)), ((0, 0, 0), (0, 1, 0), (0, 0, 1))]
    assert kinds(said(mesh=corner)) == ["not_closed"]
    assert badge_set.footprint(Face(size=36, stroke=3)) == (36, 36)


def test_the_bed_reaches_the_problems_by_the_route_and_the_command(monkeypatch):
    """`bed=X,Y` on the route and `--bed X,Y` at the command line; or `site`, whose
    pinned printer's bed is taken. What is no two lengths is refused in words, and so is
    a site with no printer to take a bed from."""
    from fastapi.testclient import TestClient

    from apothecary import api
    from apothecary.cli import cli

    client = TestClient(api.app)
    eight = json.dumps({"badges": [{"kind": "emoji", **SMALL}] * 8, "lay": "row"})
    small = client.get("/parts/badge_set/problems", params={"params": eight, "bed": "220,220"})
    assert small.status_code == 200 and small.json()["bed"] == [220, 220]
    assert small.json()["bed_of"] == "as given"
    assert "off_bed" in [p["kind"] for p in small.json()["problems"]]
    roomy = client.get("/parts/badge_set/problems", params={"params": eight, "bed": "300,300"})
    assert "off_bed" not in [p["kind"] for p in roomy.json()["problems"]]
    none = client.get("/parts/badge_set/problems", params={"params": eight})
    assert none.json()["bed"] is None and "off_bed" not in [
        p["kind"] for p in none.json()["problems"]
    ]
    for bad in ("220", "a,b", "220,220,250", "0,220"):
        refused = client.get("/parts/badge_set/problems", params={"bed": bad})
        assert refused.status_code == 422 and "bed wants X,Y" in refused.json()["detail"], bad
    monkeypatch.setattr(
        api,
        "pinned_build_volume",
        lambda site, printer=None: ((220, 220, 250), "printer_1 in garage"),
    )
    pinned = client.get("/parts/badge_set/problems", params={"params": eight, "site": "garage"})
    assert pinned.json()["bed"] == [220, 220] and pinned.json()["bed_of"] == "printer_1 in garage"
    assert "off_bed" in [p["kind"] for p in pinned.json()["problems"]]
    monkeypatch.setattr(
        api,
        "pinned_build_volume",
        lambda site, printer=None: (None, ("no printer is pinned in x", "pin one")),
    )
    unpinned = client.get("/parts/badge_set/problems", params={"site": "x"})
    assert unpinned.status_code == 422 and "no printer is pinned in x" in unpinned.json()["detail"]
    # The single badge is said the same way.
    one = client.get("/parts/badge/problems", params={"bed": "60,60"})
    assert [(p["kind"], p["fields"]) for p in one.json()["problems"]] == [("off_bed", ["diameter"])]
    run = CliRunner().invoke
    out = run(cli, ["parts", "problems", "badge", "--bed", "60,60"])
    assert out.output.splitlines()[0] == (
        "off_bed: the plate is 80 by 80 mm, larger than the 60 by 60 mm it is made on"
    )
    assert (
        run(cli, ["parts", "problems", "badge", "--bed", "300,300"])
        .output.strip()
        .endswith("nothing is wrong with it as drawn")
    )
    assert "--bed wants X,Y" in run(cli, ["parts", "problems", "badge", "--bed", "60"]).output


# --- on the router ---------------------------------------------------------------------


def closed(op) -> bool:
    return isinstance(op, Groove) and op.points[0] == op.points[-1]


def far(op, centre) -> list:
    """How far each point of a groove is from ``centre``."""
    return [math.dist(point, centre) for point in op.points]


def test_a_printer_and_a_router_make_it_and_a_batch_is_each_badge_engraved_and_cut_round():
    """One piece of stock, the set's box and its margin on every side. Each badge's own
    engraving stands where the badge does, then each badge is cut round, through."""
    assert kinds_that_make("badge_set") == ("printer", "router")
    cuts = DEFAULT.cuts({"made": "batch"})
    assert (cuts.stock.x, cuts.stock.y, cuts.stock.thickness) == (98 + 16, 30 + 16, 3)
    assert cuts.tool.diameter == 3 and cuts.step_down == 1.5
    discs = [op for op in cuts.operations if isinstance(op, Disc)]
    assert [(d.x, d.y, d.diameter, d.depth) for d in discs] == [
        (23, 23, 30, 3.5),
        (57, 23, 30, 3.5),
        (91, 23, 30, 3.5),
    ]
    assert cuts.operations[-3:] == discs  # cut round last
    grooves = [op for op in cuts.operations if isinstance(op, Groove)]
    own = [len(badge.emoji_lines(b)) for b in Params().cells()]
    assert len(grooves) == sum(own) and all(closed(g) and g.depth == 1 for g in grooves)
    # Each badge's lines are inside its own plate.
    at = 0
    for count, disc in zip(own, discs, strict=True):
        for groove in grooves[at : at + count]:
            assert max(far(groove, (disc.x, disc.y))) < 15
        at += count
    written = toolpath.write(cuts, "badge_set")
    assert written.messages == [] and len(written.operations) == len(cuts.operations)
    assert DEFAULT.cuts({"made": "batch", "skin": 0.3}).operations[-1].depth == pytest.approx(2.7)


def test_a_badge_moved_and_turned_is_engraved_where_it_stands_turned_with_it():
    """The middle badge turned a quarter and nudged: its engraving is the single badge's
    own, turned about its middle and standing where the badge does."""
    star = {"kind": "emoji", "emoji": "⭐", **SMALL}
    rocket = {"kind": "emoji", "emoji": "🚀", **SMALL, "turn": 90, "at": [0, 5]}
    cuts = DEFAULT.cuts({"badges": [star, rocket, star]})
    alone = [
        op
        for op in badge.DEFAULT.cuts(
            {"kind": "emoji", "emoji": "🚀", **SMALL, "stock_margin": 0}
        ).operations
        if isinstance(op, Groove)
    ]
    stars = len(badge.emoji_lines(badge.Params(**star)))
    turned = cuts.operations[stars : stars + len(alone)]
    centre = (8 + 30 + 4 + 15, 8 + 15 + 5)  # the margin, its place in the row, the nudge
    disc = [op for op in cuts.operations if isinstance(op, Disc)][1]
    assert (disc.x, disc.y) == pytest.approx(centre)
    for was, now in zip(alone, turned, strict=True):
        for (x, y), (u, v) in zip(was.points, now.points, strict=True):
            # A quarter turn anticlockwise about the badge's middle, (15, 15) alone.
            assert (u, v) == pytest.approx((centre[0] - (y - 15), centre[1] + (x - 15)), abs=2e-3)


def test_joined_by_tabs_each_plate_is_cut_round_with_the_cut_rising_over_every_tab():
    """The tool's middle goes round each plate a radius off it. Between tabs it goes
    through; over a tab it stops at the tab's top, so the tab drawn is the tab left. The
    end badges have one tab and the middle one two."""
    cuts = DEFAULT.cuts({"made": "joined", "join": "tabs"})
    assert not [op for op in cuts.operations if isinstance(op, Disc)]
    arcs = [op for op in cuts.operations if isinstance(op, Groove) and not closed(op)]
    assert [round(a.depth, 3) for a in arcs] == [3.5, 2.4, 3.5, 2.4, 3.5, 2.4, 3.5, 2.4]
    centres = [(23, 23), (23, 23), (57, 23), (57, 23), (57, 23), (57, 23), (91, 23), (91, 23)]
    for arc, centre in zip(arcs, centres, strict=True):
        assert far(arc, centre) == pytest.approx([16.5] * len(arc.points), abs=2e-3)
    # The first badge's tab is toward the second: its shallow arc straddles +X, as wide
    # as the tab and the tool together.
    over = arcs[1]
    angles = [math.degrees(math.atan2(y - 23, x - 23)) for x, y in over.points]
    half = math.degrees(math.asin((1 + 1.5) / 16.5))
    assert (min(angles), max(angles)) == pytest.approx((-half, half), abs=0.01)
    # And the deep arc is all the rest of the way round.
    around = [math.degrees(math.atan2(y - 23, x - 23)) % 360 for x, y in arcs[0].points]
    assert (min(around), max(around)) == pytest.approx((half, 360 - half), abs=0.01)
    written = toolpath.write(cuts, "badge_set")
    assert written.messages == [] and len(written.operations) == len(cuts.operations)
    wide = DEFAULT.cuts({"made": "joined", "join": "tabs", "tab_thickness": 1.0, "skin": 0.2})
    depths = {
        round(op.depth, 3) for op in wide.operations if isinstance(op, Groove) and not closed(op)
    }
    assert depths == {2.8, 2.0}  # down to the skin, and to the tab's top


def test_joined_by_bars_overlap_or_a_runner_the_tool_goes_once_round_the_whole_edge():
    for join in ("bars", "overlap", "runner"):
        values = {"made": "joined", "join": join}
        cuts = DEFAULT.cuts(values)
        made = made_of(Params(**values))
        around = cuts.operations[-1]
        engraved = [op for op in cuts.operations[:-1]]
        assert closed(around) and around.depth == 3.5, join
        assert all(closed(op) and op.depth == 1 for op in engraved), join
        assert not [op for op in cuts.operations if isinstance(op, Disc)]
        # Every point of it is the tool's radius outside the piece's edge.
        ox, oy = made.origin
        edge = made.edge()
        outside = edge.inset(-1.5 - 0.02, rounded=True)
        inside = edge.inset(-1.5 + 0.02, rounded=True)
        for x, y in around.points[::7]:
            point = (x - 8 - ox, y - 8 - oy)
            assert outside.holds(point) and not inside.holds(point), (join, point)
        assert toolpath.write(cuts, "badge_set").messages == []
    assert DEFAULT.cuts({"made": "joined", "join": "runner"}).stock.y == 38 + 16


def test_held_by_a_skin_each_plate_is_cut_round_down_to_it_and_the_join_is_not_cut():
    for join in ("tabs", "bars", "overlap", "runner"):
        cuts = DEFAULT.cuts({"made": "joined", "join": join, "hold": "skin", "skin": 0.3})
        discs = [op for op in cuts.operations if isinstance(op, Disc)]
        assert len(discs) == 3 and all(d.depth == pytest.approx(2.7) for d in discs), join
        assert all(closed(op) for op in cuts.operations if isinstance(op, Groove))
    with pytest.raises(Refused, match="held by a skin of 0"):
        DEFAULT.cuts({"made": "joined", "hold": "skin"})


def test_one_plate_s_marks_are_engraved_where_they_stand_and_the_plate_cut_round():
    """A face and an emoji on one round plate with a hanging hole: the face's eyes bored
    and its mouth a groove, the emoji's lines grooves, the hole through, then the plate
    cut round. A plate with rounded corners is cut round by a groove along its edge."""
    marks = [
        {"kind": "face", "face": "smile", "size": 30, "stroke": 3},
        {"kind": "emoji", "emoji": "⭐", "size": 24},
    ]
    values = {"made": "plate", "plate": "round", "width": 90, "marks": marks, "hang_hole": 4}
    cuts = DEFAULT.cuts(values)
    assert (cuts.stock.x, cuts.stock.y, cuts.stock.thickness) == (106, 106, 4)
    holes = [op for op in cuts.operations if isinstance(op, Hole)]
    eyes, hang = holes[:2], holes[2]
    made = made_of(Params(**values))
    face_at = (53 + made.marks[0].at[0], 53 + made.marks[0].at[1])
    assert [(h.x, h.y) for h in eyes] == [
        pytest.approx((face_at[0] - 0.35 * 15, face_at[1] + 0.3 * 15)),
        pytest.approx((face_at[0] + 0.35 * 15, face_at[1] + 0.3 * 15)),
    ]
    assert hang.depth == 4.5 and (hang.x, hang.y) == (53, 53 + 45 - 2 - 2)
    assert isinstance(cuts.operations[-1], Disc) and cuts.operations[-1].diameter == 90
    assert toolpath.write(cuts, "badge_set").messages == []
    slab = DEFAULT.cuts({**values, "plate": "rounded", "width": 100, "height": 50, "hang_hole": 0})
    around = slab.operations[-1]
    assert closed(around) and around.depth == 4.5
    xs, ys = [x for x, _ in around.points], [y for _, y in around.points]
    assert (min(xs), max(xs)) == pytest.approx((8 - 1.5, 108 + 1.5), abs=0.01)
    assert (min(ys), max(ys)) == pytest.approx((8 - 1.5, 58 + 1.5), abs=0.01)


def test_a_cut_set_names_what_is_measured_of_it_its_plate_across_and_its_hole():
    """A wreath's toolpath names its plate, measured across, and a hanging hole bored: what
    the measured row of its cabinet takes to keep the tool's allowance. A hole the tool
    plunges is the tool's own size and is not named; each plate of a batch has its letter."""
    wreath = {**DEFAULT.preset("wreath"), "tool": 1.0}
    assert [(f.name, f.side, f.size) for f in toolpath.write(DEFAULT.cuts(wreath)).features] == [
        ("plate", "outside", wreath["width"])
    ]
    holed = toolpath.write(DEFAULT.cuts({**wreath, "hang_hole": 4})).features
    assert [(f.name, f.side, f.size) for f in holed] == [
        ("hole", "inside", 4),
        ("plate", "outside", wreath["width"]),
    ]
    plunged = toolpath.write(DEFAULT.cuts({**wreath, "hang_hole": 1})).features
    assert [f.name for f in plunged] == ["plate"]
    row = toolpath.write(DEFAULT.cuts(DEFAULT.preset("wreaths"))).features
    assert [f.name for f in row] == ["plate a", "plate b", "plate c", "plate d"]


def test_what_the_router_does_not_cut_is_refused_of_the_mark_or_badge_it_is():
    """One plate's word is cut along its letters' outlines, as the badges plan decided a
    word is cut; a badge's word, the single badge's, is still refused."""
    plate = DEFAULT.cuts({"made": "plate"}).operations
    grooved = [op for op in plate if isinstance(op, Groove) and closed(op)]
    assert len(grooved) > 3
    word = {"kind": "word", "width": 50, "height": 20, "text_size": 10, "thickness": 3, "depth": 1}
    with pytest.raises(Refused, match="badge 2: a word is printed, not cut"):
        DEFAULT.cuts({"badges": [{"kind": "emoji", **SMALL}, word]})
    thin = {"kind": "emoji", "diameter": 30.0, "thickness": 2.0, "depth": 1.0}
    with pytest.raises(Refused, match="badges 2 and 3 mm thick are not cut from one piece"):
        DEFAULT.cuts({"badges": [{"kind": "emoji", **SMALL}, thin]})
    face = {"kind": "face", "diameter": 30, "stroke": 2, "thickness": 3, "depth": 1}
    with pytest.raises(Refused, match="badge 1: a face's strokes are 2 mm wide"):
        DEFAULT.cuts({"badges": [face]})
    crowded = {"made": "joined", "tab_width": 20, "tool": 6, "pairs": "1-2 1-3"}
    three = [{"kind": "emoji", **SMALL, "at": at} for at in ([0, 0], [0, 0], [-34, 20])]
    with pytest.raises(Refused, match="badge 1: its tabs leave no room to cut round it"):
        DEFAULT.cuts({**crowded, "badges": three})
    assert issubclass(Refused, ValueError)


# --- the grid ------------------------------------------------------------------------


def test_a_batch_is_a_grid_of_columns_by_rows_whose_cells_take_the_emoji_in_order():
    """Three emoji are not written into the part: the cells are the grid's, each taking
    the next emoji, again from the first once they run out, or the last one again."""
    assert [c.emoji for c in Params().cells()] == ["😀", "🤖", "🚀"]
    grid = Params(columns=4, rows=3, emoji="⭐ 🌙")
    assert len(grid.cells()) == 12 and [c.emoji for c in grid.cells()[:5]] == list("⭐🌙⭐🌙⭐")
    last = Params(columns=4, rows=1, emoji="⭐🌙", fill="last")
    assert [c.emoji for c in last.cells()] == list("⭐🌙🌙🌙")
    made = made_of(grid)
    assert isinstance(made, BadgeSet) and len(made.badges) == 12
    box = DEFAULT.get_bounds(grid.model_dump())
    assert (box.max_point.x, box.max_point.y) == (4 * 30 + 3 * 4, 3 * 30 + 2 * 4)
    items = DEFAULT.set_of({"columns": 4, "rows": 3})["items"]
    assert len(items) == 12 and items[11]["label"] == "🚀"


def test_a_cell_changed_by_hand_is_held_at_its_place_and_the_rest_stay_the_grid_s():
    star = {"kind": "face", "face": "wink", "diameter": 30, "stroke": 2, "thickness": 3}
    p = Params(columns=2, rows=2, emoji="⭐", badges=[None, None, star])
    assert [c.kind for c in p.cells()] == ["emoji", "emoji", "face", "emoji"]
    # Changing the emoji leaves the cell changed by hand as it is.
    q = Params(**{**p.model_dump(), "emoji": "🌙"})
    assert [c.emoji for c in q.cells()][:2] == ["🌙", "🌙"] and q.cells()[2].face == "wink"
    # A list longer than the grid adds its cells after it.
    assert len(Params(columns=1, badges=[star] * 3).cells()) == 3
    as_json = json.dumps([None, star])
    assert Params(badges=as_json).cells()[1].kind == "face"


def test_a_grid_of_more_cells_than_a_set_holds_is_refused_in_words():
    with pytest.raises(ValueError, match="25 cells: a set holds 24 at most"):
        Params(columns=5, rows=5)
    with pytest.raises(ValueError, match="at least one emoji"):
        Params(emoji=" , ")
    assert len(Params(columns=12, rows=2).cells()) == 24
    # One plate's marks are its own list: no grid of cells.
    assert Params(made="plate", columns=12, rows=12).made == "plate"


def test_each_emoji_keeps_what_joins_its_characters_with_it():
    assert badge_set.each_emoji("😀🤖🚀") == ["😀", "🤖", "🚀"]
    assert badge_set.each_emoji("⭐ 🌙, ☕") == ["⭐", "🌙", "☕"]
    family = "👩‍👩‍👧"
    assert badge_set.each_emoji(f"{family}👍🏽❤️") == [family, "👍🏽", "❤️"]


def test_the_grid_is_given_at_the_command_line():
    from apothecary.cli import cli

    out = CliRunner().invoke(
        cli,
        ["parts", "problems", "badge_set", "-p", "columns=2", "-p", "rows=2", "-p", "emoji=⭐",
         "--json-out"],
    )  # fmt: skip
    assert out.exit_code == 0, out.output
    assert {p["badge"] for p in json.loads(out.output)} == {0, 1, 2, 3}


# --- a ring ----------------------------------------------------------------------------


def test_a_ring_word_s_letters_go_round_the_middle_word():
    """The Ring preset: LOVE's letters round the ring, each turned to face out, the first
    at the top and the rest clockwise, and HOME in the middle of one round plate."""
    ring = DEFAULT.preset("ring")
    assert (ring["ring_word"], ring["centre_word"]) == ("LOVE", "HOME")
    assert ring["lay"] == "ring" and ring["made"] == "plate"
    made = made_of(Params(**ring))
    said = [(m.text, round(m.at[0], 1), round(m.at[1], 1), round(m.turn)) for m in made.marks]
    assert said == [
        ("HOME", 0, 0, 0), ("L", 0, 40.1, 0), ("O", 40.1, 0, 270), ("V", 0, -40.1, 180),
        ("E", -40.1, 0, 90),
    ]  # fmt: skip
    assert [p.kind for p in DEFAULT.problems(ring) if p.machine is None] == []
    wreath = made_of(Params(**DEFAULT.preset("wreath"))).marks
    assert [m.kind for m in wreath] == ["word"] + ["emoji"] * 8 and wreath[0].text == "WISH"
    upright = made_of(Params(**ring, ring_face="upright"))
    assert {m.turn for m in upright.marks} == {0}
    turned = made_of(Params(**{**ring, "ring_start": 0, "ring_radius": 30}))
    assert (round(turned.marks[1].at[0], 3), round(turned.marks[1].at[1], 3)) == (30, 0)


def test_the_word_goes_round_whole_and_an_emoji_is_an_emoji():
    words = {
        **DEFAULT.preset("ring"), "ring_word": "🌍", "centre_word": "EARTH", "ring_of": "word",
        "ring_count": 6,
    }  # fmt: skip
    marks = made_of(Params(**words)).marks
    assert [type(m).__name__ for m in marks] == ["Word"] + ["Emoji"] * 6
    assert marks[0].text == "EARTH" and {m.emoji for m in marks[1:]} == {"🌍"}
    alone = {**words, "ring_word": "STARS", "centre_word": "", "ring_of": "letters", "ring_count": 0}
    alone = made_of(Params(**alone)).marks
    assert [m.text for m in alone] == list("STARS")  # a ring word alone: nothing in the middle
    assert all(math.hypot(*m.at) > 1 for m in alone)
    # Many emoji round, repeated in order to fill the count: one swapped in the list
    # changes every place it stands.
    listed = {**DEFAULT.preset("ring"), "ring_word": "🌙⭐🌸", "centre_word": "DREAM", "ring_count": 7}
    around = [m.emoji for m in made_of(Params(**listed)).marks[1:]]
    assert around == list("🌙⭐🌸🌙⭐🌸🌙")
    swapped = [m.emoji for m in made_of(Params(**{**listed, "ring_word": "🌙❤🌸"})).marks[1:]]
    assert swapped == list("🌙❤🌸🌙❤🌸🌙")
    # The ring word's emoji may stand apart by spaces, and the middle word keeps its own.
    spaced = made_of(Params(**{**listed, "ring_word": "🌙 ⭐ 🌸", "centre_word": "SWEET DREAMS"}))
    assert [m.emoji for m in spaced.marks[1:]] == around
    assert spaced.marks[0].text == "SWEET DREAMS"
    # A middle word alone stands with no ring.
    middle = made_of(Params(**{**listed, "ring_word": ""})).marks
    assert [type(m).__name__ for m in middle] == ["Word"] and middle[0].text == "DREAM"


def test_each_character_is_changed_by_itself_and_a_path_stands_in_for_one():
    """Each mark the words make is an item of its own: one changed by hand is held at
    its place, the rest stay the words'. A path is one of a mark's kinds."""
    ring = DEFAULT.preset("ring")
    star = {"kind": "path", "size": 10}
    said = DEFAULT.set_of({**ring, "marks": [None, None, star, {"kind": "word", "text": "o", "size": 20}]})
    assert said["grid"] is True
    assert [(i["label"], i["held"]) for i in said["items"]] == [
        ("HOME", False), ("L", False), ("✎", True), ("o", True), ("E", False),
    ]  # fmt: skip
    assert "path" in [k["name"] for k in said["composing"]["kinds"]]


def test_every_mark_of_one_plate_is_said_to_be_cut_a_word_included():
    """One plate's word is cut as grooves, so the Badge window offers it for the router."""
    said = DEFAULT.set_of(DEFAULT.preset("ring"))
    assert {k["name"]: (k["cut"], k["not_cut"]) for k in said["composing"]["kinds"]} == {
        "face": (True, None), "emoji": (True, None), "word": (True, None), "path": (True, None),
    }  # fmt: skip


def test_raised_marks_stand_above_the_plate_and_the_router_refuses_them():
    ring = {**DEFAULT.preset("ring"), "marks_are": "raised", "depth": 1.5}
    assert DEFAULT.get_bounds(ring).max_point.z == 4 + 1.5
    scad = geometry_scad(DEFAULT, DEFAULT.validate_overrides(ring))
    assert "union() {" in scad and "raised 1.5 above the top" in scad
    assert "difference() {" not in scad
    with pytest.raises(ValueError, match="raised marks are printed, not cut"):
        DEFAULT.cuts(ring)
    assert "difference() {" in geometry_scad(DEFAULT, DEFAULT.validate_overrides(DEFAULT.preset("ring")))


def test_a_batch_round_a_ring_is_joined_round_it():
    ring = {"made": "joined", "lay": "ring", "columns": 4, "rows": 2, "join": "bars"}
    made = made_of(Params(**ring))
    assert made.joins() == [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (1, 7)]
    middle, top = made.places()[0], made.places()[1]
    assert middle == (0, 0) and top[0] == 0 and top[1] > 30


# --- a batch of plates -----------------------------------------------------------------


def test_a_row_of_wreaths_shares_its_ring_and_gives_each_its_own_word():
    """The preset wreaths: four round plates, each a ring of the set's emoji round a word
    of its own from `centres`; the ring's emoji changed once changes every plate."""
    wreaths = DEFAULT.preset("wreaths")
    made = made_of(Params(**wreaths))
    middles = [s.badge.marks[0].text for s in made.badges]
    assert middles == ["ONE", "TWO", "THREE", "FOUR"]
    rings = {"".join(m.emoji for m in s.badge.marks[1:]) for s in made.badges}
    assert rings == {"⭐🌙" * 3}
    swapped = made_of(Params(**{**wreaths, "ring_word": "🌸"}))
    assert {m.emoji for s in swapped.badges for m in s.badge.marks[1:]} == {"🌸"}
    bare = made_of(Params(**{**wreaths, "ring_word": ""}))
    assert [[m.text for m in s.badge.marks] for s in bare.badges] == [["ONE"], ["TWO"], ["THREE"], ["FOUR"]]
    assert all(s.badge.marks[0].at == (0, 0) for s in bare.badges)
    fewer = made_of(Params(**{**wreaths, "centres": "ANNA, BEN"}))
    assert [len(s.badge.marks) for s in fewer.badges] == [7, 7, 6, 6]
    said = DEFAULT.set_of(wreaths)
    assert (said["field"], said["item"]) == ("plates", "plate")
    assert [i["label"] for i in said["items"]] == ["ONE", "TWO", "THREE", "FOUR"]
    assert {"ring_word", "centre_word", "centres", "columns", "rows"} <= set(applying(DEFAULT, wreaths))
    assert [p.kind for p in DEFAULT.problems(wreaths) if p.machine is None] == []


def test_a_row_of_wreaths_is_cut_from_one_piece_each_plate_its_own_cuts_and_round():
    wreaths = DEFAULT.preset("wreaths")
    cuts = DEFAULT.cuts(wreaths)
    assert (cuts.stock.x, cuts.stock.y) == (338 + 16, 80 + 16)
    rounds = [op for op in cuts.operations if isinstance(op, Disc) and op.diameter == 80]
    assert [(d.x, d.y) for d in rounds] == [(48, 48), (134, 48), (220, 48), (306, 48)]
    each = [
        DEFAULT.cuts({**badge_set.plate_of(Params(**wreaths), i).model_dump(), "stock_margin": 0})
        for i in range(4)
    ]
    assert len(cuts.operations) == sum(len(one.operations) for one in each)
    with pytest.raises(Refused, match="the router does for round plates"):
        DEFAULT.cuts({**wreaths, "plate": "rounded"})
    with pytest.raises(ValueError, match="30 plates: a set holds 24 at most"):
        Params(**{**wreaths, "columns": 6, "rows": 5})



# --- the edge ----------------------------------------------------------------------------


def test_a_plate_s_edge_is_square_rounded_or_domed_and_its_marks_follow_its_top():
    """A rounded edge steps in round a quarter circle at the top; a domed top rises
    `edge_size` in the middle, so the set is that much higher, and the marks are cut from
    above it down to their depth under the flat top."""
    from apothecary.badges import Plate

    rounded = Plate.round(80, 4).model_copy(update={"edge": "rounded", "edge_size": 2}).steps()
    assert rounded[0] == (0, 2, 0) and rounded[-1][1:] == (4, 2)
    insets = [step[2] for step in rounded]
    assert insets == sorted(insets)
    domed = Plate.round(80, 4).model_copy(update={"edge": "domed", "edge_size": 2})
    assert domed.top == 6 and domed.steps()[0] == (0, 4, 0)
    assert max(step[1] for step in domed.steps()) <= 6
    wreaths = DEFAULT.preset("wreaths")
    for edge, high in (("square", 4), ("rounded", 4), ("domed", 5.5)):
        assert DEFAULT.get_bounds({**wreaths, "edge": edge}).max_point.z == high
    scad = geometry_scad(DEFAULT, DEFAULT.validate_overrides({**DEFAULT.preset("ring"), "edge": "rounded"}))
    assert "its edge rounded 1.5, in steps" in scad and "offset(delta = -" in scad



def test_the_router_cuts_a_rounded_or_domed_edge_in_stairs_or_with_a_ball_nose():
    """A round plate's edge is cut from the stock's top, step by step, shallow first: in
    stairs of `edge_step` with the flat end mill, or twice as many with a ball-nose. A
    dome's stock is as thick as its top, and its marks end under the flat top. A
    rounded rectangle's edge is refused in words."""
    ring = {**DEFAULT.preset("ring"), "tool": 1, "edge_size": 2}
    flat = DEFAULT.cuts({**ring, "edge": "rounded"})
    passes = [op for op in flat.operations if isinstance(op, Disc) and op.diameter < 100]
    depths = [d.depth for d in passes]
    assert depths == sorted(depths) and depths[0] == 0.25 and max(depths) <= 2
    assert all(98 - 4 <= d.diameter <= 100 for d in passes)
    assert flat.tool.label == "1 mm two-flute end mill"
    domed = DEFAULT.cuts({**ring, "edge": "domed"})
    assert domed.stock.thickness == 6
    square = DEFAULT.cuts({**ring, "edge": "square"})
    under = [op.depth for op in domed.operations if isinstance(op, Groove)]
    assert under and set(under) == {op.depth + 2 for op in square.operations if isinstance(op, Groove)}
    ball = DEFAULT.cuts({**ring, "edge": "domed", "edge_cut": "ball"})
    assert ball.tool.label == "1 mm ball-nose end mill"
    count = lambda cuts: len([op for op in cuts.operations if isinstance(op, Disc)])  # noqa: E731
    assert count(ball) > count(domed)
    with pytest.raises(Refused, match="a rounded edge is cut on round plates"):
        DEFAULT.cuts({**ring, "plate": "rounded", "edge": "rounded"})
    wreaths = DEFAULT.cuts({**DEFAULT.preset("wreaths"), "edge": "domed"})
    assert wreaths.stock.thickness == 4 + 1.5


def test_one_plate_of_a_row_is_composed_by_itself_and_held_at_its_place():
    """A plate composed in the Badge window is held in `plates` at its place: its own
    middle word, and its ring written out place by place, so one place is swapped alone.
    The other plates go on taking the set's ring and the names in `centres`."""
    wreaths = DEFAULT.preset("wreaths")
    ben = {"kind": "plate", "centre": "BEN", "ring": "⭐🌙🍀⭐🌙⭐", "ring_size": 9, "centre_size": 10}
    asked = {**wreaths, "plates": [None, ben], "ring_word": "🌸"}
    made = made_of(Params(**asked))
    rings = [[m.emoji for m in s.badge.marks[1:]] for s in made.badges]
    assert rings[1] == list("⭐🌙🍀⭐🌙⭐")
    assert {e for i, r in enumerate(rings) if i != 1 for e in r} == {"🌸"}
    assert [s.badge.marks[0].text for s in made.badges] == ["ONE", "BEN", "THREE", "FOUR"]
    said = DEFAULT.set_of(asked)
    assert [(i["label"], i["held"]) for i in said["items"]] == [
        ("ONE", False), ("BEN", True), ("THREE", False), ("FOUR", False),
    ]  # fmt: skip
    assert said["items"][0]["given"] == {
        "kind": "plate", "centre": "ONE", "ring": "🌸", "ring_count": 6, "ring_size": 9.0,
        "centre_size": 10.0,
    }  # fmt: skip
    assert [k["name"] for k in said["composing"]["kinds"]] == ["plate"]
    picks = {f["name"]: f["picks"] for f in said["fields"] if f["picks"]}
    assert picks == {"centre": "+Liberation Sans:style=Bold", "ring": "+Noto Emoji"}
    bare = made_of(Params(**{**wreaths, "plates": [{"kind": "plate", "centre": "ZED"}]}))
    assert [m.text for m in bare.badges[0].badge.marks] == ["ZED"]

