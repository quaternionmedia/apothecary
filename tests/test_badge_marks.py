"""Marks, plates and the badge they make (``apothecary/badges``): a face, a word and an
emoji as ink about their own centre, a plate's edge and hole, and the SCAD drawn from
them."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from apothecary.badges import Badge, Emoji, Face, Ink, Plate, Word, faces, words
from apothecary.badges.scad import number, polygon
from apothecary.emoji_outline import contours
from apothecary.projects.parts.base import scad_variables


def test_a_face_is_its_eyes_and_its_mouth_each_a_part_by_name():
    """Each face's parts, as its holes and strokes say them: two eyes, or one and a
    stroke where it winks; a mouth, a hole where it is open."""
    for face in faces.FACES:
        parts = Face(face=face, size=80, stroke=6).parts()
        assert [p.name for p in parts] == ["the left eye", "the right eye", "the mouth"], face
        assert all(part.ink for part in parts), face
    r = 40.0
    left, right, mouth = Face(face="open", size=80, stroke=6).parts()
    (x, y), _ = faces.eyes_at(r, "open")
    eye = faces.EYE * r / 2
    assert left.ink.box() == pytest.approx((x - eye, y - eye, x + eye, y + eye), abs=1e-4)
    assert mouth.ink.area() == pytest.approx(math.pi * (faces.MOUTH * r / 2) ** 2, rel=0.001)
    # A winking eye is a stroke as long as an eye is wide, and the stroke's width more.
    _, wink, _ = Face(face="wink", size=80, stroke=6).parts()
    assert wink.ink.box() == pytest.approx((14 - 6 - 3, 12 - 3, 14 + 6 + 3, 12 + 3), abs=1e-3)


def test_a_face_s_strokes_are_as_wide_as_its_stroke_along_the_lines_its_cuts_follow():
    """The mouth's ink lies within half a stroke of the line the router's groove runs
    along, and reaches that far from it: what is cut is what is drawn."""
    for stroke in (6.0, 2.0):
        mark = Face(face="smile", size=80, stroke=stroke)
        (line,) = faces.mouth_strokes(40.0, "smile")
        mouth = mark.parts()[-1].ink
        length = sum(math.dist(a, b) for a, b in zip(line, line[1:], strict=False))
        assert mouth.area() == pytest.approx(
            length * stroke + math.pi * stroke**2 / 4, rel=0.01
        )
        (shape,) = mouth.shapes()
        for point in shape.outer:
            nearest = min(
                _to_segment(point, a, b) for a, b in zip(line, line[1:], strict=False)
            )
            assert nearest <= stroke / 2 + 1e-3


def _to_segment(p, a, b) -> float:
    t = ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / math.dist(a, b) ** 2
    t = min(1.0, max(0.0, t))
    return math.dist(p, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))


# The box round each word as OpenSCAD's own text() drew it with these fonts installed
# (size, halign and valign "center", measured from its render): the letters read here
# stand where it put them, so a word kept from before is drawn where it was.
AS_OPENSCAD_DREW = [
    ("Liberation Sans:style=Bold", "HELLO", 16, (-36.166, -7.866, 36.718, 7.866)),
    ("Liberation Sans", "AVATAR To go", 12, (-53.386, -7.460, 52.718, 7.464)),
    ("Liberation Serif:style=Bold", "gypsy fjord", 20, (-66.786, -12.844, 67.206, 12.844)),
    ("Liberation Serif:style=Italic", "Wolf, 2026!", 9, (-28.113, -5.731, 28.387, 5.731)),
    ("Liberation Mono:style=Bold", "HI MOM", 16, (-38.509, -7.539, 38.932, 7.543)),
]


@pytest.mark.parametrize("font, text, size, box", AS_OPENSCAD_DREW)
def test_a_word_stands_where_openscad_s_text_drew_it(font, text, size, box):
    assert words.ink(text, font, size).box() == pytest.approx(box, abs=0.01)
    assert Word(text=text, font=font, size=size).ink().box() == pytest.approx(box, abs=0.01)


def test_a_word_is_its_letters_each_the_font_s_advance_from_the_last_and_kerned():
    """Each letter is a part by its place and its character; a space takes room and has
    no ink. A pair the font kerns stands closer than its advances, and the Mono kerns
    none."""
    mark = Word(text="HI MOM", font="Liberation Sans:style=Bold", size=16)
    names = [part.name for part in mark.parts()]
    assert names[0] == "the 1st letter, 'H'" and names[2] == "the 4th letter, 'M'"
    assert len(names) == 5 and len(mark.letters()) == 6
    boxes = [part.ink.box() for part in mark.parts()]
    assert all(a[2] < b[0] for a, b in zip(boxes, boxes[1:], strict=False))  # left to right

    def width(text: str, font: str) -> float:
        box = words.ink(text, font, 20).box()
        return box[2] - box[0]

    sans, mono = "Liberation Sans:style=Bold", "Liberation Mono:style=Bold"
    apart = width("A", sans) + width("V", sans)
    assert width("AV", sans) < apart - 1.0  # the pair is drawn into one another's room
    assert width("HH", sans) > 2 * width("H", sans)  # and a pair it does not kern is not
    assert words.ink("AV", mono, 20).box()[2] == pytest.approx(
        -words.ink("VA", mono, 20).box()[0], abs=0.8
    )
    with pytest.raises(ValueError, match="is no font a word is drawn in"):
        words.letters("A", "Comic Sans MS", 10)


def test_a_character_the_font_has_no_shape_for_is_left_out_and_named():
    mark = Word(text="A☃B☃", font="Liberation Mono:style=Bold", size=10)
    assert mark.undrawn() == ["☃"]
    assert [part.name for part in mark.parts()] == ["the 1st letter, 'A'", "the 3rd letter, 'B'"]
    assert Word(text="A B").undrawn() == []


def test_an_emoji_is_the_font_s_lines_as_wide_as_asked():
    mark = Emoji(emoji="🚀", size=30)
    assert mark.lines() == contours("🚀", 30)
    box = mark.ink().box()
    assert max(box[2] - box[0], box[3] - box[1]) == pytest.approx(30, abs=0.01)
    (part,) = mark.parts()
    assert part.name == "the emoji"
    with pytest.raises(ValueError, match="is 2 characters: one emoji"):
        Emoji(emoji="hi")


def test_a_mark_is_turned_about_its_own_centre_then_stood_at_its_place():
    level = Word(text="HELLO", size=16)
    stood = Word(text="HELLO", size=16, at=(10, -5), turn=90)
    x0, y0, x1, y1 = level.ink().box()
    assert stood.placed().box() == pytest.approx((10 - y1, -5 + x0, 10 - y0, -5 + x1), abs=1e-3)
    assert stood.placed().area() == pytest.approx(level.ink().area(), rel=1e-4)
    assert [p.name for p in stood.placed_parts()] == [p.name for p in level.parts()]


def test_a_round_plate_and_a_rounded_one_reach_their_size_and_bore_their_hole():
    """A round plate's edge reaches its diameter along both axes, a rectangle's its width
    and height, its corners a quarter of its height round and never more than 6. The
    hanging hole is at a round plate's top and a rectangle's left end, its edge as far in
    from the plate's as its own radius, and at least 1."""
    disc = Plate.round(80, 6)
    assert disc.outline().box() == pytest.approx((-40, -40, 40, 40), abs=1e-4)
    assert disc.outline().area() == pytest.approx(math.pi * 1600, rel=0.001)
    assert disc.hole_at() is None and not disc.hole()
    slab = Plate.rounded(120, 40, 6)
    assert slab.corner == 6 and Plate.rounded(120, 12, 3).corner == 3
    assert slab.outline().box() == pytest.approx((-60, -20, 60, 20), abs=1e-4)
    assert slab.outline().area() == pytest.approx(4800 - (4 - math.pi) * 36, rel=0.001)
    assert Plate.round(80, 6, 6).hole_at() == (0.0, 34.0)
    assert Plate.round(20, 2, 2).hole_at() == (0.0, 8.0)
    assert Plate.round(12, 2, 1.5).hole_at() == (0.0, 4.25)
    holed = Plate.rounded(120, 40, 6, 4)
    assert holed.hole_at() == (-56.0, 0.0)
    assert holed.face().area() == pytest.approx(
        holed.outline().area() - math.pi * 4, rel=0.001
    )
    (shape,) = holed.face().shapes()
    assert len(shape.holes) == 1


def test_a_badge_s_ink_is_every_mark_s_as_one_each_joined_by_its_own_rule():
    """A face's lines run anticlockwise and a font's clockwise. Laid over one another
    they are still ink where either is: each mark is joined by its own rule before the
    two are one."""
    face = Face(face="open", size=40, stroke=3)
    emoji = Emoji(emoji="🚀", size=30)
    badge = Badge(plate=Plate.round(80, 6), marks=[face, emoji], depth=2)
    both, a, b = badge.ink(), face.placed(), emoji.placed()
    assert a.meet(b)  # they do overlap
    assert both.area() == pytest.approx(a.area() + b.area() - a.meet(b).area(), rel=1e-4)
    assert both.area() > max(a.area(), b.area())
    assert badge.middle == (40, 40)
    box = badge.bounds()
    assert (box.min_point.x, box.min_point.y, box.min_point.z) == (0, 0, 0)
    assert (box.max_point.x, box.max_point.y, box.max_point.z) == (80, 80, 6)
    assert not Badge(plate=Plate.round(80, 6)).ink()


def test_the_scad_is_the_plate_and_the_ink_as_points_and_names_no_font():
    """The badge's SCAD holds polygons of points and nothing a machine has to have
    installed: no text(), no font, no variable. What is engraved is the ink drawn in a
    hair, cut from above the top down to the depth."""
    badge = Badge(plate=Plate.rounded(120, 40, 6, 4), marks=[Word()], depth=2)
    scad = badge.geometry().render()
    code = "\n".join(line for line in scad.splitlines() if not line.lstrip().startswith("//"))
    assert "text(" not in code and "font" not in code
    assert scad_variables(Path("badge.scad"), text=scad) == set()
    assert "translate([60, 20, 0])" in scad and "difference() {" in scad
    assert "linear_extrude(height = 6)" in scad
    assert "translate([0, 0, 4])" in scad and "linear_extrude(height = 3)" in scad
    assert scad.count("polygon(") == 1 + len(badge.engraved().shapes())
    assert "paths = " in scad  # the plate's hole, and a letter's
    assert badge.engraved().area() < badge.ink().area()
    # Nothing engraved: the plate alone, and nothing cut from it.
    blank = Badge(plate=Plate.round(20, 2)).geometry().render()
    assert "difference" not in blank and blank.count("polygon(") == 1


def test_a_length_is_written_to_a_tenth_of_a_micrometre_and_a_piece_with_its_holes():
    assert [number(v) for v in (40.0, 2.5, -0.00001, 1 / 3, 12.34567)] == [
        "40",
        "2.5",
        "0",
        "0.3333",
        "12.3457",
    ]
    ring = Ink([[(0, 0), (4, 0), (4, 4), (0, 4)], [(1, 1), (1, 3), (3, 3), (3, 1)]])
    (shape,) = ring.shapes()
    text = polygon(shape)
    assert text.startswith("polygon(points = [") and "paths = [[0, 1, 2, 3], [4, 5, 6, 7]]" in text
    (solid,) = Ink([[(0, 0), (4, 0), (4, 4)]]).shapes()
    assert polygon(solid).startswith("polygon([[") and "paths" not in polygon(solid)
