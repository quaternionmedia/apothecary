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
        "pawn": set(),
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
