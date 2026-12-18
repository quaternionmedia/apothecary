"""The chess pieces of scad-chess, each a part whose shape is the source's own module."""

from __future__ import annotations

import re

import pytest
from pydantic import ValidationError
from rendered_parts import built_stl_fixture  # noqa: F401

from apothecary.meshes import read_mesh
from apothecary.projects.parts import chess
from apothecary.projects.parts.skeleton import ROOT
from apothecary.projects.registry import part_named

PARTS = {piece: part_named(f"chess_{piece}", ROOT) for piece in chess.PIECES}


def test_a_side_is_six_parts_each_registered_by_its_source_name():
    assert sorted(PARTS) == ["bishop", "king", "knight", "pawn", "queen", "rook"]
    for piece, part in PARTS.items():
        assert part.name == f"chess_{piece}"
        assert part.source_file == ROOT / "parts" / "chess" / part.name / f"{part.name}.scad"


@pytest.mark.parametrize("piece", chess.PIECES)
def test_a_piece_draws_nothing_of_its_own(piece):
    """Its SCAD uses the source's file and calls the source's module, once, and declares
    no module or shape of its own."""
    text = PARTS[piece].source_file.read_text()
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))
    assert f"use <../scad-chess/chess_{piece}.scad>" in code
    assert len(re.findall(rf"^{piece}\(scale, segments", code, re.M)) == 1
    for word in ("module ", "function ", "rotate_extrude", "import(", "cube(", "cylinder("):
        assert word not in code


@pytest.mark.parametrize("piece", chess.PIECES)
def test_a_piece_takes_the_numbers_its_scad_assigns(piece):
    part = PARTS[piece]
    assigned = set(re.findall(r"^(\w+) = ", part.source_file.read_text(), re.M))
    assert assigned == set(part.params_model.model_fields)
    assert part.validate_overrides({"scale": 2, "segments": 6}) == {"scale": 2.0, "segments": 6}


def test_each_piece_has_its_own_numbers_and_no_other():
    own = {
        piece: set(part.params_model.model_fields) - {"scale", "segments"}
        for piece, part in PARTS.items()
    }
    assert own == {
        # the pawn is turned on the rotary: its bar and its cut are among its numbers
        "pawn": {"bar", "tool", "toward_tailstock", "neck", "neck_length", "grip"},
        "bishop": set(),
        "king": set(),
        "rook": {"cutouts"},
        "knight": {"dfix"},
        "queen": {"rfix"},
    }


def test_a_scale_or_a_count_of_sides_out_of_range_is_refused():
    for bad in ({"scale": 0.1}, {"scale": 9}, {"segments": 2}, {"segments": 500}):
        with pytest.raises(ValidationError):
            PARTS["pawn"].params_model(**bad)
    with pytest.raises(ValidationError):
        PARTS["rook"].params_model(cutouts=1)


@pytest.mark.parametrize("piece", chess.PIECES)
def test_a_piece_is_as_large_as_its_scale(piece):
    part = PARTS[piece]
    one, two = part.get_bounds().size, part.get_bounds({"scale": 2}).size
    assert (two.x, two.y, two.z) == pytest.approx((2 * one.x, 2 * one.y, 2 * one.z))
    low = part.get_bounds({"scale": 2}).min_point
    assert low.z == pytest.approx(2 * chess.AT_ONE[piece][0][2])


def test_the_pieces_stand_in_the_order_of_their_height():
    tall = {piece: part.get_bounds().size.z for piece, part in PARTS.items()}
    assert sorted(tall, key=tall.get) == ["pawn", "knight", "bishop", "rook", "queen", "king"]


def test_a_piece_is_not_built_without_the_submodule(tmp_path):
    """A checkout made without its submodules says how to fetch them."""
    part = chess.create(tmp_path, "pawn")
    assert not part.submodule_initialized
    can, why = part.can_generate_stl()
    assert not can and "git submodule update --init" in why


@pytest.mark.parametrize("piece", chess.PIECES)
def test_a_piece_renders_at_the_size_its_part_says(piece, built_stl):
    """The box is measured, so a render holds it: an OpenSCAD that reads the source's
    SVG profiles at another size turns this red."""
    part = PARTS[piece]
    points = [p for triangle in read_mesh(built_stl(part)) for p in triangle]
    box = part.get_bounds()
    for axis, low, high in zip(
        range(3),
        (box.min_point.x, box.min_point.y, box.min_point.z),
        (box.max_point.x, box.max_point.y, box.max_point.z),
        strict=True,
    ):
        assert min(p[axis] for p in points) == pytest.approx(low, abs=0.01)
        assert max(p[axis] for p in points) == pytest.approx(high, abs=0.01)


# --- a piece's section through its axis, and the radius along it ------------------------


def test_an_exported_outline_is_read_as_its_points_turned_back_up():
    svg = '<svg><path d="\nM 0,0 L 2,0 L 2,-3\n L 0,-3 z\nM 5,1 L 6,1 L 6,2 z\n"/></svg>'
    assert chess._outlines(svg) == (
        ((0.0, 0.0), (2.0, 0.0), (2.0, 3.0), (0.0, 3.0)),
        ((5.0, -1.0), (6.0, -1.0), (6.0, -2.0)),
    )


def test_a_radius_is_the_farthest_a_section_reaches_at_a_height():
    cone = (((-4.0, 0.0), (4.0, 0.0), (0.0, 8.0)),)
    assert chess.radius_at(cone, 0.0) == 4.0
    assert chess.radius_at(cone, 4.0) == pytest.approx(2.0)
    assert chess.radius_at(cone, 8.0) == 0.0
    assert chess.radius_at(cone, 9.0) == 0.0 and chess.radius_at(cone, -1.0) == 0.0
    ring = cone + (((5.0, 3.0), (7.0, 3.0), (7.0, 5.0), (5.0, 5.0)),)
    assert chess.radius_at(ring, 4.0) == 7.0


def test_a_section_is_refused_without_the_submodule_or_for_no_piece(tmp_path):
    with pytest.raises(chess.NoSection, match="git submodule update --init"):
        chess.section("pawn", root=tmp_path)
    with pytest.raises(KeyError):
        chess.section("checker")
    with pytest.raises(ValueError):
        chess.profile("pawn", step=0)


@pytest.fixture(name="cut")
def cut_fixture():
    """Skips where no OpenSCAD is installed: a section is OpenSCAD's own cut."""
    from apothecary.projects.parts.stl_renderer import get_renderer

    if not get_renderer().is_available:
        pytest.skip("OpenSCAD not installed")


def test_the_pawns_profile_runs_from_its_foot_to_its_top_inside_its_box():
    box = PARTS["pawn"].get_bounds()
    line = chess.profile("pawn", step=0.1)
    assert line[0][0] == pytest.approx(box.min_point.z, abs=0.01)
    assert line[-1][0] == pytest.approx(box.max_point.z, abs=0.01)
    assert max(r for _, r in line) == pytest.approx(box.max_point.x, abs=0.01)
    assert all(z1 > z0 for (z0, _), (z1, _) in zip(line, line[1:], strict=False))


def test_the_pawns_profile_has_its_foot_its_collar_and_its_head():
    """Widest at the foot, a collar over a neck, and a head over a hollow: the hollow is
    what a bit as wide as it is tall cannot reach into."""
    line = chess.profile("pawn", step=0.1)
    foot = max(r for z, r in line if z < 2)
    neck = min(r for z, r in line if 8 < z < 16)
    collar = max(r for z, r in line if 15 < z < 19.5)
    hollow = min(r for z, r in line if 18 < z < 22)
    head = max(r for z, r in line if z > 20)
    assert foot == max(r for _, r in line)
    assert neck < collar and hollow < collar and hollow < head < collar < foot


def test_the_section_kept_is_what_openscad_cuts_now(cut):
    """The pawn's section is kept beside its SCAD and read with no OpenSCAD. Here it is
    cut again: a source, or an OpenSCAD, that cuts another shape turns this red."""
    import json

    kept = json.loads(chess.kept_path("pawn").read_text())
    assert kept == chess.kept_form("pawn"), (
        "the pawn's kept section is not what OpenSCAD cuts now: "
        "apothecary.projects.parts.chess.keep('pawn') writes it again"
    )


def test_a_kept_section_at_a_scale_is_what_openscad_cuts_at_that_scale(cut):
    """The source scales a piece whole, so the kept section is multiplied and not cut
    again: the two agree."""
    kept, now = chess.section("pawn", scale=2), chess.cut("pawn", scale=2)
    assert [len(line) for line in kept] <= [len(line) for line in now]
    for z in (0.5, 10.0, 30.0, 38.3, 45.9, 54.0):
        assert chess.radius_at(kept, z) == pytest.approx(chess.radius_at(now, z), abs=0.01)
    one = chess.profile("pawn", step=1.0)
    two = chess.profile("pawn", scale=2, step=2.0)
    assert len(one) == len(two)
    doubled = [2 * v for pair in one for v in pair]
    assert doubled == pytest.approx([v for pair in two for v in pair], abs=0.01)


def test_only_the_pawns_section_is_kept():
    """A section is of the piece whole, so only the piece that is a body alone has one
    kept. Another piece is cut when asked."""
    assert [piece for piece in chess.PIECES if chess.kept_path(piece).exists()] == ["pawn"]


def test_the_pawn_as_rendered_lies_inside_its_profile_and_reaches_it(built_stl):
    """The section and the render are two things OpenSCAD made of the same source: no
    point of the mesh is farther from the axis than the profile at its height, and the
    mesh reaches the profile at the foot, the collar and the head."""
    fine = chess.profile("pawn", step=0.01)
    foot = fine[0][0]
    radii = [r for _, r in fine]

    def told(z: float) -> float:
        """The profile at a height, to the hundredth either side of it."""
        k = round((z - foot) / 0.01)
        return max(radii[max(0, k - 2) : k + 3], default=0.0)

    points = {p for triangle in read_mesh(built_stl(PARTS["pawn"])) for p in triangle}
    assert len(points) > 1000
    for x, y, z in points:
        assert (x * x + y * y) ** 0.5 <= told(z) + 0.02
    for low, high in ((-0.1, 2.0), (16.5, 18.0), (22.0, 24.0)):
        band = [(x * x + y * y) ** 0.5 for x, y, z in points if low <= z <= high]
        assert max(band) == pytest.approx(max(r for z, r in fine if low <= z <= high), abs=0.05)


@pytest.mark.parametrize("piece", chess.PIECES)
def test_every_piece_is_cut_through_its_axis_from_its_foot(piece, cut):
    """The cut is one plane through the piece whole. It stands on the part's foot, and
    stops short of the top where the top is off that plane: the plane runs through one of
    the rook's cuts, and beside the knight's ears."""
    box = PARTS[piece].get_bounds()
    outlines = chess.cut(piece)
    top = max(z for line in outlines for _, z in line)
    assert min(z for line in outlines for _, z in line) == pytest.approx(box.min_point.z, abs=0.01)
    if piece in ("rook", "knight"):
        assert 0.8 * box.max_point.z < top < box.max_point.z - 1
    else:
        assert top == pytest.approx(box.max_point.z, abs=0.01)
