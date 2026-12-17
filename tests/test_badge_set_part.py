"""parts/badge_set: several badges as one part, beside the single badge: marks on one
plate, a batch of separate badges, or badges joined into one piece."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from apothecary.badges import Badge, BadgeSet, Emoji, Face, Word
from apothecary.projects.parts import badge, badge_set
from apothecary.projects.parts.badge_set import DEFAULT, PRESETS, Params, joined, made_of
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
    assert "badge" not in DEFAULT.tags  # the Badge window composes the single badge


def test_its_presets_are_each_way_of_making_it():
    assert list(PRESETS) == ["plate", "batch", "tabs", "bars", "overlap", "runner"]
    assert DEFAULT.preset("plate") == {"made": "plate"}
    assert DEFAULT.preset("runner") == {"made": "joined", "join": "runner"}
    assert all(len(preset.label) <= 12 for preset in PRESETS.values())
    sizes = {name: DEFAULT.get_bounds(DEFAULT.preset(name)).max_point for name in PRESETS}
    assert {n: (p.x, p.y, p.z) for n, p in sizes.items()} == {
        "plate": (160, 50, 4),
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

    out = run(cli, ["parts", "problems", "badge_set@batch", "-p", f"badges={given}", "--json-out"])
    assert out.exit_code == 0, out.output
    assert [p["badge"] for p in json.loads(out.output)] == [0]


def test_the_fields_shown_are_those_of_the_way_it_is_made_and_the_join_chosen():
    shown = {name: set(applying(DEFAULT, DEFAULT.preset(name))) for name in PRESETS}
    every = {"made", "lay", "tool"}
    assert shown["batch"] == every | {"badges", "gap"}
    assert shown["plate"] == every | {
        "marks", "plate", "width", "height", "thickness", "depth", "hang_hole", "gap",
        "heavy_stroke", "heavy_gap",
    }  # fmt: skip
    joined_ = every | {"badges", "join"}
    assert shown["tabs"] == joined_ | {"gap", "tab_width", "tab_thickness", "pairs"}
    assert shown["bars"] == joined_ | {"gap", "bar_width", "pairs"}
    assert shown["overlap"] == joined_ | {"overlap"}
    assert shown["runner"] == joined_ | {"gap", "runner_width", "runner_off", "stub_width"}
    assert "columns" in applying(DEFAULT, {"lay": "grid"})
    # Every field of the set is shown for some way of making it.
    seen = set().union(*shown.values()) | {"columns"}
    assert seen == set(Params.model_fields)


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
    row = {"badges": eight}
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
