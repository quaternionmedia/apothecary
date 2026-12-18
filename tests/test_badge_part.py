"""parts/badge: a face, a word or an emoji engraved in a plate, composed in the Badge
window.

It is built in Python from one mark on one plate (``apothecary/badges``), and says what
is wrong with it as drawn. A face is made on either machine, its cuts the strokes and
holes it is drawn from; a word is printed alone, its toolpath refused in words. The
faces and the word are the part's presets. Walkthrough page 57 goes through the same at
the command line."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient

from apothecary.api import app
from apothecary.badges import Emoji, Face, Plate, Word
from apothecary.cam import toolpath
from apothecary.cam.models import Disc, Groove, Hole
from apothecary.machine_plans import kinds_that_make
from apothecary.projects.parts import badge
from apothecary.projects.parts.badge import (
    DEFAULT,
    FACES,
    FONTS,
    PRESETS,
    Params,
    Refused,
    badge_of,
)
from apothecary.projects.parts.base import scad_variables
from apothecary.projects.parts.drafts import editable
from apothecary.projects.parts.stl_renderer import geometry_scad, sources_of

client = TestClient(app)


def test_it_is_built_in_python_and_its_tracked_scad_is_that_at_the_defaults():
    """What a reader, the registry and `/parts/badge/scad` see is what builds the STL:
    `apothecary parts render badge -o parts/badge/badge.scad` rewrites it. It is generated,
    so it is read and not edited, assigns nothing and asks OpenSCAD for no font."""
    assert DEFAULT.geometry({}) is not None and not editable(DEFAULT)
    text = DEFAULT.source_file.read_text(encoding="utf-8")
    assert text == geometry_scad(DEFAULT, {})
    assert scad_variables(DEFAULT.source_file) == set() and "text(" not in text
    assert geometry_scad(DEFAULT, {"face": "frown"}) != text
    # Its STL is stale once what draws it is newer: its ink, and the fonts it reads.
    package = Path(badge.__file__).parents[2]
    built = {
        path.relative_to(package).as_posix()
        for path in sources_of(DEFAULT)
        if package in path.parents
    }
    assert {
        "badges/ink.py",
        "badges/words.py",
        "emoji_outline.py",
        "fonts/liberation/LiberationSans-Bold.ttf",
        "fonts/noto-emoji/NotoEmoji[wght].ttf",
        "projects/parts/badge.py",
    } <= built


def test_its_fields_say_one_mark_on_one_plate_and_the_sixteen_it_had_are_as_they_were():
    """The sixteen fields a badge had are what they were, so a badge kept before is still
    drawn: a face as wide as its round plate, an emoji a share of it, a word in the
    middle of what its plate has right of the hanging hole. Two more say where a face's
    stroke starts to be heavy, and draw nothing."""
    assert list(Params.model_fields) == [
        "kind", "face", "emoji", "text", "font", "diameter", "width", "height", "text_size",
        "thickness", "depth", "stroke", "tool", "hang_hole", "skin", "stock_margin",
        "heavy_stroke", "heavy_gap",
    ]  # fmt: skip
    smile = badge_of(Params())
    assert smile.plate == Plate.round(80, 6) and smile.depth == 2
    assert smile.marks == [Face(face="smile", size=80, stroke=6)]
    word = badge_of(Params(kind="word", hang_hole=4))
    assert word.plate == Plate.rounded(120, 40, 6, 4)
    assert word.marks == [Word(text="HELLO", size=16, at=(4.0, 0.0))]
    assert badge_of(Params(kind="word")).marks[0].at == (0.0, 0.0)
    emoji = badge_of(Params(kind="emoji", diameter=60, hang_hole=3))
    assert emoji.plate == Plate.round(60, 6, 3)
    assert emoji.marks == [Emoji(emoji="🤖", size=badge.EMOJI * 60)]
    # Two badges a drawer keeps today, by the values it kept them with.
    for kept in (
        {"diameter": 50, "face": "wink"},
        {"depth": 0.6, "diameter": 12, "skin": 0.3, "stock_margin": 5, "stroke": 1,
         "thickness": 2, "tool": 1},
    ):  # fmt: skip
        values = DEFAULT.validate_overrides(kept)
        assert "polygon(" in geometry_scad(DEFAULT, values) and DEFAULT.cuts(values)


def test_its_presets_are_each_face_and_the_word():
    assert list(PRESETS) == [*FACES, "word"]
    for face, emoji in FACES.items():
        preset = PRESETS[face]
        assert preset.params == {"kind": "face", "face": face}
        assert preset.label.startswith(emoji) and len(preset.label) <= 12
    assert PRESETS["word"].params == {"kind": "word"}
    assert DEFAULT.preset("wink") == {"kind": "face", "face": "wink"}


def test_a_word_is_written_in_one_of_openscad_s_own_fonts_and_quoted_safely():
    assert Params().font in FONTS
    with pytest.raises(ValueError):
        Params(font="Comic Sans MS")
    for bad in ('say "hi"', "back\\slash", "two\nlines", ""):
        with pytest.raises(ValueError):
            Params(text=bad)


def test_engraved_never_through_the_plate():
    with pytest.raises(ValueError, match="goes through it"):
        Params(depth=6, thickness=6)


def test_its_envelope_is_the_face_or_the_word_s_plate():
    face = DEFAULT.get_bounds({"diameter": 90, "thickness": 5})
    assert (face.max_point.x, face.max_point.y, face.max_point.z) == (90, 90, 5)
    word = DEFAULT.get_bounds({"kind": "word", "width": 150, "height": 50})
    assert (word.max_point.x, word.max_point.y) == (150, 50)


def test_a_printer_and_a_router_make_it():
    assert kinds_that_make("badge") == ("printer", "router")


@pytest.mark.parametrize("face", list(FACES))
def test_each_face_s_cuts_are_its_eyes_its_mouth_and_its_strokes_then_the_face_around(face):
    cuts = DEFAULT.cuts({"face": face})
    ops = cuts.operations
    assert (
        isinstance(ops[-1], Disc)
        and ops[-1].diameter == 80
        and ops[-1].depth > cuts.stock.thickness
    )
    holes = [o for o in ops if isinstance(o, Hole)]
    grooves = [o for o in ops if isinstance(o, Groove)]
    assert len(holes) == (1 if face == "wink" else 2) + (1 if face == "open" else 0)
    assert (
        len(grooves)
        == {"open": 0, "smile": 1, "neutral": 1, "wink": 2, "frown": 1, "grin": 1}[face]
    )
    # Everything engraved lies inside the face, a stroke's half width in from its edge.
    r, cx = 40.0, cuts.stock.x / 2
    for g in grooves:
        assert g.depth == 2.0
        for x, y in g.points:
            assert math.hypot(x - cx, y - cx) + 3.0 < r
    for h in holes:
        assert h.diameter > cuts.tool.diameter  # bored, not plunged
        assert math.hypot(h.x - cx, h.y - cx) + h.diameter / 2 < r


def test_a_grin_is_closed_and_its_toolpath_goes_round_it():
    (grin,) = [o for o in DEFAULT.cuts({"face": "grin"}).operations if isinstance(o, Groove)]
    assert grin.points[0] == grin.points[-1]
    written = toolpath.write(DEFAULT.cuts({"face": "grin"}), "badge")
    assert written.messages == [] and [o.kind for o in written.operations] == [
        "hole",
        "hole",
        "groove",
        "disc",
    ]


def test_a_word_and_a_stroke_not_the_tool_s_width_are_refused_by_the_router():
    with pytest.raises(Refused, match="a word is printed, not cut"):
        DEFAULT.cuts({"kind": "word"})
    with pytest.raises(Refused, match="stroke 6 to cut it"):
        DEFAULT.cuts({"stroke": 4})


def test_a_face_s_toolpath_is_written_and_a_word_s_refused_in_its_words(tmp_path, monkeypatch):
    """Over HTTP: the badge at its defaults, a smile, is cut; a variant of it drawn as a
    word is refused, the part's own words in the answer. A badge is no calibration piece:
    its toolpath names nothing to measure."""
    from apothecary.projects.parts import variants

    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    face = client.post("/cam/cut", json={"part": "badge", "site": "garage", "router": "cnc_router"})
    assert face.status_code == 200, face.text
    assert [o["kind"] for o in face.json()["operations"]] == ["hole", "hole", "groove", "disc"]
    assert face.json()["features"] == []
    word = "0123456789abcdef01234567"
    monkeypatch.setattr(
        variants,
        "read_variant",
        lambda part, key, *a, **k: {"params": {"kind": "word"}} if key == word else None,
    )
    refused = client.post(
        "/cam/cut",
        json={"part": "badge", "site": "garage", "router": "cnc_router", "variant": word},
    )
    assert refused.status_code == 400
    assert refused.json()["detail"].startswith("badge: a word is printed, not cut")


def test_a_variant_kept_from_when_its_text_was_edited_is_still_cut_at_the_text_s_numbers(
    tmp_path, monkeypatch
):
    """The badge was once drawn from a SCAD the page edited, so a variant drawn then
    carries its numbers in that text and none on the side. The toolpath still reads them
    from it: a frown drawn then is a frown cut, and a word drawn then is refused. A
    variant drawn now carries its numbers as its parameters."""
    from apothecary.cam import service
    from apothecary.projects.parts import variants

    was = 'kind = "face";\nface = "smile";\ndiameter = 80;\nstroke = 6;\n'
    drafts = {
        "0123456789abcdef01234567": was.replace('face = "smile";', 'face = "frown";'),
        "76543210fedcba9876543210": was.replace('kind = "face";', 'kind = "word";'),
    }
    monkeypatch.setenv("APOTHECARY_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setattr(variants, "read_variant", lambda part, key, *a, **k: {"params": {}})
    monkeypatch.setattr(variants, "read_variant_draft", lambda part, key, *a, **k: drafts.get(key))
    _, params, cuts = service.part_cuts("badge", "0123456789abcdef01234567")
    assert params["face"] == "frown"
    (frown,) = [o for o in cuts.operations if isinstance(o, Groove)]
    assert (
        frown.points
        == [o for o in DEFAULT.cuts({"face": "frown"}).operations if isinstance(o, Groove)][
            0
        ].points
    )
    assert frown.points != [o for o in DEFAULT.cuts().operations if isinstance(o, Groove)][0].points
    with pytest.raises(service.CamError, match="badge: a word is printed, not cut"):
        service.part_cuts("badge", "76543210fedcba9876543210")
    # Its text is no longer what is edited: a draft of it is refused, saying so.
    with pytest.raises(ValueError, match="geometry is Python"):
        variants.make_variant(DEFAULT, {}, draft=was)


def test_a_face_is_sized_from_a_charm_to_a_sign_and_each_size_is_cut_as_drawn():
    """Each named size's numbers are a badge the model takes, and every face at that size
    is cut with nothing said against it: its eyes no narrower than its tool, its strokes
    the tool's width, a hanging hole bored through a small one, and the face cut around
    down to a skin where it is small enough to be thrown."""
    for name, diameter in badge.SIZES.items():
        numbers = badge.sized(diameter)
        Params(**numbers)
        assert numbers["stroke"] == numbers["tool"] <= badge.EYE * diameter / 2, name
        for face in FACES:
            cuts = DEFAULT.cuts({**numbers, "face": face})
            written = toolpath.write(cuts, "badge")
            assert written.messages == [], (name, face, written.messages)
            assert cuts.tool.diameter == numbers["tool"]
            assert cuts.step_down <= cuts.tool.diameter / 2
            around = cuts.operations[-1]
            assert isinstance(around, Disc)
            if numbers["skin"]:
                assert around.depth == pytest.approx(numbers["thickness"] - numbers["skin"])
            else:
                assert around.depth > numbers["thickness"]
            through = [
                o for o in cuts.operations if isinstance(o, Hole) and o.depth > cuts.stock.thickness
            ]
            assert len(through) == (1 if numbers["hang_hole"] else 0), (name, face)
    assert badge.sized(80.0) == {
        "diameter": 80.0,
        "tool": 6.0,
        "stroke": 6.0,
        "thickness": 6.0,
        "depth": 2.0,
        "hang_hole": 0.0,
        "skin": 0.0,
        "stock_margin": 10.0,
    }
    # A small tool is fed slower than the 6 mm.
    tiny, large = (DEFAULT.cuts(badge.sized(badge.SIZES[n])).feeds for n in ("tiny", "large"))
    assert tiny.cut < large.cut and tiny.plunge < large.plunge


def test_the_badge_window_holds_no_table_of_the_badge():
    """widgets/badge.js reads what a badge can be from the server: it names no face, no
    size and no font of the part, and none of a size's numbers."""
    source = (Path(badge.__file__).parents[2] / "static" / "widgets" / "badge.js").read_text(
        encoding="utf-8"
    )
    code = "\n".join(
        line for line in source.splitlines() if not line.lstrip().startswith(("*", "/*", "//"))
    )
    for name in (*badge.FACES, *badge.FACES.values(), *badge.SIZES, *badge.FONTS):
        assert not re.search(rf"[\"'`]{re.escape(name)}[\"'`]", code), name
    assert not re.search(r"(diameter|stroke|hang_hole|thickness):\s*[\d.]+", code)
    from apothecary import menu

    # The ring's faces are the part's own, and a size is no cell of the ring.
    assert [face for face, _ in menu.BADGE_FACES] == list(badge.FACES)
    assert not hasattr(menu, "BADGE_SIZES")


def test_what_a_tool_cannot_cut_is_refused_saying_what_would():
    with pytest.raises(Refused, match="narrower than the 6 mm tool: a tool of 3 mm or less"):
        DEFAULT.cuts({"diameter": 20})
    with pytest.raises(Refused, match="tool 2"):
        DEFAULT.cuts({"diameter": 20, "stroke": 2})
    with pytest.raises(Refused, match="the hanging hole is 2 mm across, narrower than the 6 mm"):
        DEFAULT.cuts({"hang_hole": 2})
    with pytest.raises(ValueError, match="leaves nothing cut"):
        Params(thickness=0.6, depth=0.2, skin=0.6)


def kinds(found) -> list:
    return [problem.kind for problem in found]


def test_a_badge_is_drawn_as_asked_and_what_is_wrong_is_said_in_its_own_fields():
    """Nothing is refused for how it would look. The 80 mm face's strokes on a 12 mm
    face are drawn, and the part says each eye runs into the mouth and the mouth leaves
    the plate, naming `stroke` and `diameter`. Every face at each size it is offered in
    has nothing said of it."""
    values = DEFAULT.validate_overrides({"diameter": 12})
    assert "polygon(" in geometry_scad(DEFAULT, values)
    found = DEFAULT.problems(values)
    assert kinds(found) == ["merged", "merged", "heavy", "off_plate"]
    assert found[0].says == "the left eye and the mouth of the face run into one another"
    assert found[0].fields == ["stroke", "diameter"] and found[3].fields == ["diameter", "stroke"]
    assert found[2].fields == ["stroke", "diameter"]
    assert found[0].where.at == pytest.approx((3.77, 7.0), abs=0.1)
    assert DEFAULT.problems() == [] and DEFAULT.has_problems
    for diameter in badge.SIZES.values():
        for face in FACES:
            assert DEFAULT.problems({**badge.sized(diameter), "face": face}) == [], (diameter, face)
    wide = DEFAULT.problems({"kind": "word", "text": "HELLO WORLD AGAIN", "text_size": 20})
    assert kinds(wide) == ["too_wide"] and wide[0].fields == ["text_size", "text", "width", "font"]
    tall = DEFAULT.problems({"kind": "word", "text_size": 60})
    assert kinds(tall) == ["too_wide", "too_tall"] and tall[1].fields == ["text_size", "height"]


def test_a_heavy_stroke_is_said_by_the_part_and_its_two_numbers_are_fields_of_its_own():
    """The 80 mm face made 20 mm by its diameter alone reads as a blob, and the part says
    so three times over: its strokes wider than an eye, and the mouth crowding each eye.
    Where each rule starts is a field, shown for a face, and nought turns it off."""
    heavy = [p for p in DEFAULT.problems({"diameter": 20}) if p.kind == "heavy"]
    assert len(heavy) == 3 and all(p.fields == ["stroke", "diameter"] for p in heavy)
    assert all(p.machine is None and p.where is not None for p in heavy)
    quiet = {"diameter": 20, "heavy_stroke": 0, "heavy_gap": 0}
    assert "heavy" not in kinds(DEFAULT.problems(quiet))
    assert len([p for p in DEFAULT.problems({"diameter": 20, "heavy_gap": 0}) if p.kind == "heavy"]) == 1
    assert {"heavy_stroke", "heavy_gap"} <= DEFAULT.applies({"kind": "face"})
    assert not {"heavy_stroke", "heavy_gap"} & DEFAULT.applies({"kind": "word"})
    assert Params().heavy_stroke == 0.15 and Params().heavy_gap == 1.0
    # They draw nothing and cut nothing.
    assert geometry_scad(DEFAULT, quiet) == geometry_scad(DEFAULT, {"diameter": 20})


def test_a_hanging_hole_that_reaches_what_is_drawn_is_said_and_the_badge_still_drawn():
    """A hole into the eyes, into an emoji or through its plate's edge was refused
    before the badge was drawn. Each is now drawn, with what is wrong said."""
    eyes = DEFAULT.validate_overrides({**badge.sized(12.0), "hang_hole": 4})
    assert geometry_scad(DEFAULT, eyes)
    (found,) = DEFAULT.problems(eyes)
    assert found.says == "the face runs into the hanging hole"
    assert found.fields == ["hang_hole", "diameter", "stroke"]
    # The smallest size with an emoji: its hole and the emoji's top are in one place.
    tiny = DEFAULT.validate_overrides({**badge.sized(12.0), "kind": "emoji"})
    assert "at_hole" in kinds(DEFAULT.problems(tiny))
    (plate,) = DEFAULT.problems(
        {"kind": "word", "text": "A", "text_size": 3, "width": 40, "height": 6, "hang_hole": 7}
    )
    assert plate.says == "the hanging hole breaks the plate's edge" and plate.mark is None
    assert plate.fields == ["hang_hole", "width", "height"]


def test_what_is_too_fine_is_said_for_the_part_s_nozzle_and_the_tool_it_names():
    """The nozzle is the part's own, 0.4 mm, or the one named; the tool is the badge's
    `tool`. A 20 mm face with the 6 mm tool has eyes the tool does not go into, which is
    also what its cuts refuse."""
    tiny = {**badge.sized(12.0), "kind": "emoji", "hang_hole": 0}
    found = DEFAULT.problems(tiny)
    assert [(p.kind, p.machine) for p in found] == [("too_fine", "printer"), ("too_fine", "router")]
    assert "0.4 mm nozzle" in found[0].says and found[0].fields == ["diameter"]
    assert "1 mm tool" in found[1].says and found[1].fields == ["diameter", "tool"]
    assert "0.8 mm nozzle" in DEFAULT.problems(tiny, nozzle=0.8)[0].says
    (eyes,) = [p for p in DEFAULT.problems({"diameter": 20}) if p.kind == "too_fine"]
    assert (eyes.machine, eyes.fields) == ("router", ["diameter", "stroke", "tool"])
    with pytest.raises(Refused, match="narrower than the 6 mm tool"):
        DEFAULT.cuts({"diameter": 20})


def test_its_problems_are_served_beside_its_parameters():
    """`GET /parts/badge/problems`: the values as Parameters stages them, and each
    problem with its fields and its place. A part that says none answers none, values the
    model refuses are 422, and a variant the cache does not hold is 404."""
    none = client.get("/parts/badge/problems")
    assert none.status_code == 200
    assert none.json() == {
        "part": "badge",
        "params": {},
        "says": True,
        "mesh": None,
        "bed": None,
        "bed_of": None,
        "problems": [],
    }
    small = client.get("/parts/badge/problems", params={"params": json.dumps({"diameter": 12})})
    assert small.status_code == 200 and small.json()["params"] == {"diameter": 12.0}
    first = small.json()["problems"][0]
    assert first["kind"] == "merged" and first["fields"] == ["stroke", "diameter"]
    assert first["mark"] == 0 and first["machine"] is None
    assert set(first["where"]) == {"min", "max", "at"} and len(first["where"]["at"]) == 2
    # An emoji at its defaults is finer than the 6 mm tool it names, and than a 2 mm nozzle.
    emoji = json.dumps({"kind": "emoji"})
    own = client.get("/parts/badge/problems", params={"params": emoji})
    assert [p["machine"] for p in own.json()["problems"]] == ["router"]
    coarse = client.get("/parts/badge/problems", params={"params": emoji, "nozzle": 2})
    assert [p["machine"] for p in coarse.json()["problems"]] == ["printer", "router"]
    assert client.get("/parts/rotary_text/problems").json()["says"] is False
    assert client.get("/parts/badge/problems", params={"params": "{"}).status_code == 400
    assert client.get("/parts/badge/problems", params={"params": "[1]"}).status_code == 400
    through = client.get("/parts/badge/problems", params={"params": json.dumps({"depth": 9})})
    assert through.status_code == 422 and "goes through it" in through.json()["detail"]
    unknown = client.get("/parts/badge/problems", params={"params": json.dumps({"radius": 9})})
    assert unknown.status_code == 422 and "unknown parameter(s): radius" in unknown.json()["detail"]
    missing = client.get("/parts/badge/problems", params={"variant": "0123456789abcdef01234567"})
    assert missing.status_code == 404 and "is cached" in missing.json()["detail"]
    assert client.get("/parts/no_such_part/problems").status_code == 404


def test_a_render_the_cache_holds_has_its_mesh_read_for_its_problems(tmp_path, monkeypatch):
    """With `variant`, the render's values are the ones asked about and its mesh is
    read: an edge of it two faces do not share is a problem of its own."""
    from apothecary.meshes import write_stl
    from apothecary.projects.parts import variants

    key = "0123456789abcdef01234567"
    corner = [((0, 0, 0), (1, 0, 0), (0, 1, 0)), ((0, 0, 0), (0, 1, 0), (0, 0, 1))]
    stl = tmp_path / f"{key}.stl"
    write_stl(corner, stl)
    monkeypatch.setattr(
        variants, "read_variant", lambda part, k, *a, **kw: {"params": {"diameter": 12}}
    )
    monkeypatch.setattr(variants, "variant_paths", lambda part, k, *a, **kw: (stl, stl))
    answer = client.get("/parts/badge/problems", params={"variant": key})
    assert answer.status_code == 200 and answer.json()["mesh"] == key
    assert answer.json()["params"] == {"diameter": 12.0}
    assert [p["kind"] for p in answer.json()["problems"]] == [
        "merged", "merged", "heavy", "off_plate", "not_closed",
    ]  # fmt: skip
    assert "4 edges of it are not shared by two faces" in answer.json()["problems"][-1]["says"]


def test_apothecary_parts_problems_says_them_at_the_command_line():
    from apothecary.cli import cli as main

    run = CliRunner().invoke
    small = run(main, ["parts", "problems", "badge", "-p", "diameter=12"])
    assert small.exit_code == 0, small.output
    assert small.output.splitlines()[:3] == [
        "merged: the left eye and the mouth of the face run into one another",
        "    change stroke, diameter",
        "    at 3.326,6.899 to 4.223,7.106",
    ]
    assert "off_plate: the face leaves the plate" in small.output
    fine = run(main, ["parts", "problems", "badge"])
    assert fine.output.strip() == "badge: nothing is wrong with it as drawn" and fine.exit_code == 0
    word = run(main, ["parts", "problems", "badge@word", "-p", "text_size=60", "--json-out"])
    assert [p["kind"] for p in json.loads(word.output)] == ["too_wide", "too_tall"]
    coarse = run(main, ["parts", "problems", "badge", "-p", "kind=emoji", "--nozzle", "2"])
    assert coarse.output.startswith("too_fine (printer): the emoji is finer than the 2 mm nozzle")
    other = run(main, ["parts", "problems", "rotary_text"])
    assert other.output.strip() == "rotary_text does not say what is wrong with it as drawn"
    refused = run(main, ["parts", "problems", "badge", "-p", "depth=9"])
    assert refused.exit_code != 0 and "goes through it" in refused.output


def test_a_hanging_hole_is_bored_where_the_plate_has_it():
    """The cuts bore the hole where the plate is drawn with it: at a face's top, its edge
    as far in from the plate's as its own radius and at least 1."""
    assert badge.hang_at(10.0, 2.0) == (0.0, 8.0) == Plate.round(20, 2, 2).hole_at()
    assert badge.hang_at(40.0, 6.0) == (0.0, 34.0) == Plate.round(80, 6, 6).hole_at()
    assert badge.HANG_EDGE == 1.0 and badge.hang_edge(6) == 3.0
    # A word's letters begin past its hole: the hole, and its edge's room either side.
    assert badge.word_from(0) == 0 and badge.word_from(4) == 8.0 and badge.word_from(1) == 3.0


def test_an_emoji_is_a_third_kind_cut_as_its_edges_then_the_plate_around():
    """Any one emoji of the font on a face's round plate: each closed line of it a groove
    the tool follows, at the depth, within the plate; then the plate cut around."""
    from apothecary import emoji_outline

    p = Params(kind="emoji", emoji="🚀", diameter=60)
    cuts = DEFAULT.cuts(p.model_dump())
    lines = emoji_outline.contours("🚀", badge.EMOJI * 60)
    grooves = [op for op in cuts.operations if isinstance(op, Groove)]
    assert len(grooves) == len(lines) and isinstance(cuts.operations[-1], Disc)
    assert all(g.points[0] == g.points[-1] and g.depth == p.depth for g in grooves)
    centre = p.stock_margin + 30
    for g in grooves:
        assert all(math.hypot(x - centre, y - centre) < 30 for x, y in g.points)
    written = toolpath.write(cuts, "badge")
    assert all(op.cut for op in written.operations), written.messages
    assert DEFAULT.get_bounds(p.model_dump()).max_point.x == 60
    # No stroke to match: the lines are the tool's width whatever stroke says.
    assert DEFAULT.cuts({"kind": "emoji", "stroke": 2}).tool.diameter == 6
    with pytest.raises(ValueError, match="is 2 characters: one emoji"):
        Params(kind="emoji", emoji="hi")
    # A hole that reaches the emoji is drawn, and said: it is a problem, not a refusal.
    assert "at_hole" in kinds(DEFAULT.problems({"kind": "emoji", "diameter": 40, "hang_hole": 8}))


def test_an_emoji_s_ink_is_drawn_as_points_and_nothing_is_handed_over_on_the_side():
    """An emoji's shapes reach OpenSCAD as polygons in the SCAD the part generates, read
    from the font here and joined by its rule: no value goes beside the file, and an
    emoji drawn many lines deep is drawn like any other."""
    robot = {"kind": "emoji", "emoji": "🤖", "diameter": 40}
    assert DEFAULT.scad_overrides(robot) == robot
    drawn = geometry_scad(DEFAULT, robot)
    assert drawn.count("polygon(") > 5 and "emoji" not in drawn
    assert geometry_scad(DEFAULT, {**robot, "emoji": "🚀"}) != drawn
    assert geometry_scad(DEFAULT, {"kind": "emoji", "emoji": "📓", "diameter": 200})


def test_a_problem_names_only_fields_that_apply_to_the_kind_drawn():
    """What a problem says to change is something Parameters shows for that kind: each
    field it names applies at those numbers (``BadgePart.applies``)."""
    for params in (
        {"diameter": 12},
        {"diameter": 20},
        {**badge.sized(12.0), "hang_hole": 4},
        {"kind": "word", "text_size": 60, "hang_hole": 6},
        {"kind": "word", "text": "A", "text_size": 3, "width": 40, "height": 6, "hang_hole": 7},
        {**badge.sized(12.0), "kind": "emoji"},
    ):
        values = DEFAULT.validate_overrides(params)
        found = DEFAULT.problems(values)
        assert found, params
        for problem in found:
            assert set(problem.fields) <= DEFAULT.applies(values), (params, problem.kind)
