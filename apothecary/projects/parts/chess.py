"""The chess pieces of scad-chess, each a part: what the six wrappers share.

scad-chess is a submodule at ``parts/chess/scad-chess`` (CC BY 4.0; its README names its
makers). Each piece's shape is the source's own module, called by a small SCAD kept
here, ``parts/chess/chess_<piece>/chess_<piece>.scad``, which sets the numbers the
module takes: ``scale`` and ``segments``, and a piece's own. Nothing of a piece is drawn
a second time.

A piece's size is what OpenSCAD makes of the source's SVG profiles, so the bounds here
are measured from a render and not worked out: ``AT_ONE`` holds each piece's box at
``scale`` 1 and 64 ``segments``, as OpenSCAD 2026.09.27 rendered it.
``tests/test_chess.py`` renders each piece again and holds the box to it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple, Type

from pydantic import BaseModel, Field

from apothecary.models import BoundingBox3D, Color, Vector3D

from .base import BasePart

SUBMODULE = Path("parts") / "chess" / "scad-chess"
PIECES = ("pawn", "rook", "knight", "bishop", "queen", "king")

Box = Tuple[Tuple[float, float, float], Tuple[float, float, float]]

# Each piece's box at scale 1, 64 segments, in millimetres, as rendered.
AT_ONE: Dict[str, Box] = {
    "pawn": ((-10.106, -10.106, -0.051), (10.106, 10.106, 27.408)),
    "rook": ((-10.0, -10.0, 0.0), (10.0, 10.0, 36.331)),
    "knight": ((-10.0, -10.0, 0.0), (10.0, 12.302, 34.555)),
    "bishop": ((-9.954, -9.954, 0.0), (9.954, 9.954, 35.722)),
    "queen": ((-10.0, -10.0, 0.0), (10.0, 10.0, 40.867)),
    "king": ((-10.0, -10.0, 0.0), (10.0, 10.0, 48.26)),
}


class Params(BaseModel):
    """What every piece's module takes, each the SCAD's variable of the same name."""

    scale: float = Field(
        1.0,
        ge=0.5,
        le=4,
        description="Scale of the piece: 1 is the source's size, for a 32 mm square",
    )
    segments: int = Field(
        64, ge=3, le=128, description="Sides of the body: 4 square, 6 hexagonal, 64 round"
    )


class ChessPiece(BasePart):
    """One piece of scad-chess, at numbers set here."""

    piece: str = "pawn"

    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        scale = float((params or {}).get("scale", 1.0))
        low, high = AT_ONE[self.piece]
        return BoundingBox3D(
            min_point=Vector3D(x=low[0] * scale, y=low[1] * scale, z=low[2] * scale),
            max_point=Vector3D(x=high[0] * scale, y=high[1] * scale, z=high[2] * scale),
        )

    @property
    def submodule_initialized(self) -> bool:
        """Whether scad-chess is checked out: the piece's own SCAD file is there."""
        return (self.source_file.parents[1] / "scad-chess" / f"chess_{self.piece}.scad").exists()

    def can_generate_stl(self, openscad: Optional[Path] = None) -> Tuple[bool, str]:
        if not self.submodule_initialized:
            return False, "Submodule not initialized. Run: git submodule update --init --recursive"
        return super().can_generate_stl(openscad)


def create(root: Path, piece: str, params_model: Type[BaseModel] = Params) -> ChessPiece:
    """The part for ``piece``, its SCAD at ``parts/chess/chess_<piece>/``."""
    folder = root / "parts" / "chess" / f"chess_{piece}"
    return ChessPiece(
        name=f"chess_{piece}",
        piece=piece,
        source_file=folder / f"chess_{piece}.scad",
        description=f"A chess {piece}, from scad-chess: a profile revolved, at a scale and a "
        "number of sides",
        params_model=params_model,
        category="misc",
        tags=["chess", "game", "scad-chess"],
        readme_path=root / "parts" / "chess" / "README.md",
        preview_color=Color.from_hex("#d8b07a"),
    )
