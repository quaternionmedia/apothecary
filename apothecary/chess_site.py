"""A chess board as a site: ``chess``.

A board of 8 by 8 squares at scad-chess's own 32 mm, and the full set of 32 pieces on
their squares as a game starts: each piece the part of its kind (parts/chess), at the
part's own numbers. White stands on ranks 1 and 2, nearest the front; black on 7 and 8,
turned to face white. The board is the light slab and the dark squares on it, drawn from
primitives; nothing of it is a part.

The Site window lists the pieces of one kind as one row with a count, as
``chess_pawn ×16``, opened a page at a time: no list has a row for each of the 32.

Frame: millimetres, as every site is. The board's front-left corner is the origin, a1 the
dark square there, and its top at ``BOARD_TOP``.
"""

from __future__ import annotations

from typing import List

from .booleans import Union
from .hierarchy import Assembly, LayoutReport, LayoutViolation, Site, Structure, Substructure
from .models.bounds import BoundingBox3D
from .models.vectors import Vector3D
from .primitives import Cube
from .projects.parts import (
    chess_bishop,
    chess_king,
    chess_knight,
    chess_pawn,
    chess_queen,
    chess_rook,
)
from .transforms import Translate

# What the page calls the site.
SITE = "Chess"
# A square, as scad-chess's chess_set.scad lays one side.
SQUARE = 32.0
# The slab's thickness, and how far the dark squares stand on it.
SLAB = 4.0
INLAY = 0.6
BOARD_TOP = SLAB + INLAY
# The back rank, from the a-file to the h-file.
BACK = ("rook", "knight", "bishop", "queen", "king", "bishop", "knight", "rook")
FILES = "abcdefgh"
# Each kind of piece, its part.
PARTS = {
    "pawn": chess_pawn.DEFAULT,
    "rook": chess_rook.DEFAULT,
    "knight": chess_knight.DEFAULT,
    "bishop": chess_bishop.DEFAULT,
    "queen": chess_queen.DEFAULT,
    "king": chess_king.DEFAULT,
}


def _board() -> Assembly:
    """The board: a light slab 8 squares across and the dark squares inlaid on it."""
    across = 8 * SQUARE
    dark = [
        Translate(v=Vector3D(x=f * SQUARE, y=r * SQUARE, z=0.0), children=[Cube(size=Vector3D(x=SQUARE, y=SQUARE, z=INLAY))])
        for r in range(8)
        for f in range(8)
        if (f + r) % 2 == 0
    ]
    return Structure(
        "board",
        position=Vector3D(),
        footprint=BoundingBox3D(
            min_point=Vector3D(), max_point=Vector3D(x=across, y=across, z=BOARD_TOP)
        ),
        substructures=[
            Substructure(
                "light",
                base=Cube(size=Vector3D(x=across, y=across, z=SLAB)),
                footprint=BoundingBox3D(
                    min_point=Vector3D(), max_point=Vector3D(x=across, y=across, z=SLAB)
                ),
            ),
            Substructure(
                "dark",
                position=Vector3D(z=SLAB),
                base=Union(children=dark),
                footprint=BoundingBox3D(
                    min_point=Vector3D(), max_point=Vector3D(x=across, y=across, z=INLAY)
                ),
            ),
        ],
    )


def _piece(colour: str, kind: str, file: int, rank: int) -> Assembly:
    """One piece of ``kind`` on its square, black turned to face white."""
    part = PARTS[kind]
    node = Structure(
        f"{colour}_{kind}_{FILES[file]}{rank + 1}",
        position=Vector3D(x=(file + 0.5) * SQUARE, y=(rank + 0.5) * SQUARE, z=BOARD_TOP),
        footprint=part.get_bounds(),
        part_ref=part.name,
    )
    if colour == "black":
        node.turn = Vector3D(x=0.0, y=0.0, z=180.0)
    return node


def pieces() -> List[Assembly]:
    """The 32 pieces as a game starts: each side's back rank and its pawns."""
    found: List[Assembly] = []
    for colour, back, front in (("white", 0, 1), ("black", 7, 6)):
        found += [_piece(colour, kind, f, back) for f, kind in enumerate(BACK)]
        found += [_piece(colour, "pawn", f, front) for f in range(8)]
    return found


def create_chess_site() -> Assembly:
    return Site(SITE, structures=[_board(), *pieces()])


def validate_chess(site: Assembly) -> LayoutReport:
    """A piece off the board says so; the board is where the pieces stand."""
    across = 8 * SQUARE
    off = [
        child.name
        for child in site.children
        if child.part_ref
        and not (0 <= child.position.x <= across and 0 <= child.position.y <= across)
    ]
    if not off:
        return LayoutReport()
    return LayoutReport(
        violations=[
            LayoutViolation(
                kind="off_board",
                message=f"{', '.join(off)} stand off the board",
                structures=off,
            )
        ]
    )
