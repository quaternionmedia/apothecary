"""What is wrong with a badge as drawn (``apothecary/badges/problems.py``): each kind
of problem, the numbers it names, the mark and the place. Nothing is refused, and a
badge with nothing wrong has nothing said of it."""

from __future__ import annotations

import pytest

from apothecary.badges import (
    Badge,
    Emoji,
    Face,
    Plate,
    Word,
    faces,
    mesh_problems,
    unshared_edges,
)

# A face at each size it is offered in, with the numbers that go with the size: across,
# its strokes and its tool, the plate's thickness, its hanging hole and the depth.
SIZED = ((12, 1, 2, 1.5, 0.6), (20, 2, 2, 2, 0.6), (40, 3, 3, 3, 1), (80, 6, 6, 0, 2))


def face(across=80.0, stroke=6.0, thickness=6.0, hole=0.0, depth=2.0, which="smile") -> Badge:
    return Badge(
        plate=Plate.round(across, thickness, hole),
        marks=[Face(face=which, size=across, stroke=stroke)],
        depth=depth,
    )


def word(text="HELLO", size=16.0, width=120.0, height=40.0, hole=0.0, **more) -> Badge:
    return Badge(
        plate=Plate.rounded(width, height, 6, hole),
        marks=[Word(text=text, size=size, **more)],
        depth=2,
    )


def kinds(found) -> list:
    return [problem.kind for problem in found]


@pytest.mark.parametrize("across, stroke, thickness, hole, depth", SIZED)
def test_nothing_is_said_of_a_face_at_a_size_it_is_offered_in(
    across, stroke, thickness, hole, depth
):
    for which in faces.FACES:
        badge = face(across, stroke, thickness, hole, depth, which)
        assert badge.problems(nozzle=0.4, tool=stroke) == [], which


def test_nothing_is_said_of_the_word_or_an_emoji_as_they_start():
    assert word().problems(nozzle=0.4) == []
    emoji = Badge(plate=Plate.round(80, 6), marks=[Emoji(emoji="🤖", size=49.6)], depth=2)
    assert emoji.problems(nozzle=0.4) == []


def test_a_face_made_smaller_by_its_diameter_alone_runs_together_and_off_its_plate():
    """The 80 mm face's strokes on a 12 mm face: each eye runs into the mouth, and the
    mouth leaves the plate. Each is said with the numbers that would change it and where
    it is, in the badge's frame: the plate's box from (0, 0)."""
    found = face(across=12).problems(nozzle=0.4)
    assert kinds(found) == ["merged", "merged", "heavy", "off_plate"]
    left, right, _, off = found
    assert left.says == "the left eye and the mouth of the face run into one another"
    assert right.says == "the right eye and the mouth of the face run into one another"
    assert left.fields == ["marks.0.stroke", "marks.0.size"] and left.mark == 0
    assert left.where.max[0] < 6 < right.where.min[0]  # either side of the middle
    assert 0 < left.where.min[1] < left.where.max[1] < 12
    assert left.where.at == pytest.approx((3.77, 7.0), abs=0.1)
    assert off.says == "the face leaves the plate"
    assert off.fields == ["marks.0.size", "marks.0.stroke", "plate.width", "plate.height"]
    assert off.where.min[1] < 0  # below the plate
    # A thinner stroke on the same face, and nothing is said.
    assert face(across=12, stroke=1, thickness=2, depth=0.6).problems(nozzle=0.4) == []


def test_a_word_wider_or_taller_than_its_plate_is_said_with_both_sizes():
    wide = word("HELLO WORLD AGAIN", size=20).problems(nozzle=0.4)
    assert kinds(wide) == ["too_wide"]
    assert wide[0].says == "the word is 299.2 mm wide and runs off its plate, 120 mm wide"
    assert wide[0].fields == ["marks.0.size", "marks.0.text", "plate.width", "marks.0.font"]
    both = word(size=30, height=20).problems(nozzle=0.4)
    assert kinds(both) == ["too_wide", "too_tall"]
    assert both[1].says == "the word is 29.5 mm high and runs off its plate, 20 mm high"
    assert both[1].fields == ["marks.0.size", "plate.height"]
    # Stood on end it is neither wide nor tall: it leaves the plate.
    assert kinds(word(turn=90).problems(nozzle=0.4)) == ["off_plate"]


def test_ink_that_comes_near_the_plate_s_edge_is_said_and_how_near_is_the_nozzle_s():
    """A word 0.3 mm from its plate's end: within a 0.4 mm nozzle's line of it, and not
    within a 0.25 mm nozzle's."""
    near = word(width=74.04)
    (found,) = near.problems(nozzle=0.4)
    assert found.kind == "at_edge"
    assert found.says == "the word comes within 0.4 mm of the plate's edge"
    assert found.where.min[0] > 73.5  # at the plate's right end
    assert near.problems(nozzle=0.25) == []
    assert kinds(near.problems()) == ["at_edge"]  # no nozzle named: 0.4


def test_ink_at_the_hanging_hole_and_a_hole_at_the_plate_s_edge_are_said():
    into = face(across=12, stroke=1, thickness=2, hole=4, depth=0.6).problems(nozzle=0.4)
    assert kinds(into) == ["at_hole"]
    assert into[0].says == "the face runs into the hanging hole"
    assert into[0].fields[0] == "plate.hang_hole"
    tiny = Badge(plate=Plate.round(12, 2, 1.5), marks=[Emoji(emoji="🤖", size=7.44)], depth=0.6)
    assert "at_hole" in kinds(tiny.problems(nozzle=0.4))
    # A hole higher than its plate breaks the plate's edge, of no mark.
    (broken,) = word("A", size=3, width=40, height=6, hole=7).problems(nozzle=0.4)
    assert (broken.kind, broken.mark) == ("off_plate", None)
    assert broken.says == "the hanging hole breaks the plate's edge"
    assert broken.fields == ["plate.hang_hole", "plate.width", "plate.height"]
    (close,) = word("A", size=3, width=40, height=6, hole=5.5).problems(nozzle=0.4)
    assert close.says == "the hanging hole comes within 0.4 mm of the plate's edge"


def test_ink_finer_than_the_nozzle_or_the_tool_is_said_of_the_machine_it_matters_to():
    """A tiny emoji has lines a 0.4 mm nozzle does not lay and a 1 mm tool does not cut,
    each said of its machine. A stroke as wide as the tool is cut by it; one half as wide
    is not, and an eye narrower than the tool is a place too. A word is not cut, so no
    tool is too wide for it."""
    tiny = Badge(plate=Plate.round(12, 2), marks=[Emoji(emoji="🤖", size=7.44)], depth=0.6)
    found = tiny.problems(nozzle=0.4, tool=1)
    assert [(p.kind, p.machine) for p in found] == [("too_fine", "printer"), ("too_fine", "router")]
    assert found[0].says.startswith("the emoji is finer than the 0.4 mm nozzle that prints it in ")
    assert found[1].says.startswith("the emoji is finer than the 1 mm tool that cuts it in ")
    assert found[0].fields == ["marks.0.size"] and found[1].fields == ["marks.0.size", "tool"]
    assert tiny.problems() == []  # neither named, neither said
    assert face().problems(tool=6) == []
    (thin,) = face(stroke=3).problems(tool=6)
    assert thin.says == "the face is finer than the 6 mm tool that cuts it in 1 place"
    (eyes,) = [p for p in face(across=20, stroke=6).problems(tool=6) if p.kind == "too_fine"]
    assert eyes.says == "the face is finer than the 6 mm tool that cuts it in 2 places"
    assert word(size=4, width=40, height=12).problems(tool=6) == []


def test_a_face_s_strokes_heavy_for_it_are_said_before_anything_runs_together():
    """The 80 mm face's strokes on a 20 mm face: nothing runs together and nothing leaves
    the plate, and it reads as a blob. Two rules say so, each on as it starts: the
    stroke is wider than an eye, and the mouth stands closer to each eye than a stroke
    is wide. Each names the stroke and the face's size, is no machine's alone, and has
    its place."""
    found = face(across=20).problems(nozzle=0.4)
    assert kinds(found) == ["heavy", "heavy", "heavy"]
    wide, left, right = found
    assert wide.says == (
        "the strokes of the face are 6 mm wide, heavy for a face 20 mm across: over 3 mm "
        "they are wider than an eye"
    )
    assert left.says == (
        "the left eye and the mouth of the face stand closer than a stroke is wide, 6 mm: "
        "they read as one"
    )
    assert all(p.fields == ["marks.0.stroke", "marks.0.size"] for p in found)
    assert all(p.machine is None and p.mark == 0 for p in found)
    assert wide.where.max[1] < 10 < left.where.max[1]  # the mouth; up to the eye
    assert left.where.at[0] < 10 < right.where.at[0]
    # Each rule has its number, and nought turns it off.
    assert kinds(face(across=20).problems(heavy_stroke=0)) == ["heavy", "heavy"]
    assert kinds(face(across=20).problems(heavy_gap=0)) == ["heavy"]
    assert face(across=20).problems(heavy_stroke=0, heavy_gap=0) == []
    assert face(across=20).problems(heavy_stroke=0.4, heavy_gap=0.25) == []
    loose = face(across=60).problems(heavy_gap=3)
    assert kinds(loose) == ["heavy", "heavy"]
    assert "closer than 3 strokes are wide" in loose[0].says
    assert "wider than 0.05 of the face" in face().problems(heavy_stroke=0.05)[0].says


def test_where_a_stroke_turns_heavy_is_each_face_s_own_and_an_open_face_s_never():
    """A stroke exactly an eye wide is not heavy, and a hair more is. By the gap, the grin
    is said first and the frown last. A face with no stroke is never heavy, however its
    numbers stand, and two eyes are never crowded by a stroke that is not between them."""
    assert face(across=40).problems() == []  # 6 of 40: an eye's width exactly
    assert kinds(face(across=39).problems(heavy_gap=0)) == ["heavy"]

    def crowded(which: str, share: float) -> bool:
        badge = face(across=40, stroke=share * 40, which=which)
        return bool(badge.problems(heavy_stroke=0))

    first = {}
    for which in ("grin", "wink", "smile", "neutral", "frown"):
        first[which] = next(s / 1000 for s in range(80, 260, 2) if crowded(which, s / 1000))
    assert first == pytest.approx(
        {"grin": 0.114, "wink": 0.134, "smile": 0.158, "neutral": 0.184, "frown": 0.20},
        abs=0.003,
    )
    assert face(across=20, which="open").problems() == []
    assert "the left eye and the right eye" not in " ".join(
        p.says for p in face(across=20).problems()
    )


def test_a_character_the_font_has_no_shape_for_is_said():
    (found,) = word("A☃B").problems()
    assert found.kind == "undrawn" and found.fields == ["marks.0.text", "marks.0.font"]
    assert found.says == "Liberation Sans has no shape for '☃': it is left out of the word"


def test_two_marks_that_run_into_one_another_are_said_of_both():
    badge = Badge(
        plate=Plate.round(80, 6),
        marks=[Face(face="open", size=40, stroke=3), Emoji(emoji="🚀", size=30, at=(0, 2))],
        depth=2,
    )
    found = [p for p in badge.problems() if p.other is not None]
    (both,) = found
    assert both.kind == "merged" and (both.mark, both.other) == (0, 1)
    assert both.says == "mark 1, the face and mark 2, the emoji run into one another"
    assert both.fields == ["marks.0.at", "marks.0.size", "marks.1.at", "marks.1.size"]
    apart = Badge(
        plate=Plate.rounded(120, 40, 6),
        marks=[Emoji(emoji="🚀", size=24, at=(-40, 0)), Word(text="GO", size=14, at=(20, 0))],
        depth=2,
    )
    assert apart.problems(nozzle=0.4) == []


TETRAHEDRON = [
    ((0, 0, 0), (1, 0, 0), (0, 1, 0)),
    ((0, 0, 0), (0, 1, 0), (0, 0, 1)),
    ((0, 0, 0), (0, 0, 1), (1, 0, 0)),
    ((1, 0, 0), (0, 0, 1), (0, 1, 0)),
]


def test_a_mesh_with_an_edge_two_faces_do_not_share_is_not_closed():
    """A closed mesh has two faces at every edge. One face gone leaves three edges with
    one; two solids met along an edge leave it with four."""
    assert unshared_edges(TETRAHEDRON) == [] and mesh_problems(TETRAHEDRON) == []
    opened = TETRAHEDRON[:-1]
    assert sorted(n for _, _, n in unshared_edges(opened)) == [1, 1, 1]
    (found,) = mesh_problems(opened)
    assert found.kind == "not_closed" and found.mark is None
    assert found.says == (
        "the mesh rendered is not closed: 3 edges of it are not shared by two faces"
    )
    assert (found.where.min, found.where.max) == ((0, 0), (1, 1))
    # A second tetrahedron on the other side of the edge along Z.
    twin = [tuple((-x, -y, z) for x, y, z in face) for face in TETRAHEDRON]
    (edge,) = unshared_edges([*TETRAHEDRON, *twin])
    assert edge == ((0, 0, 0), (0, 0, 1), 4)
    (one,) = mesh_problems([*TETRAHEDRON, *twin])
    assert "1 edge of it is not shared" in one.says
