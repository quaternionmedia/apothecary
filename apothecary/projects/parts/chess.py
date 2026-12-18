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

A piece's profile is read the same way, from OpenSCAD and not from the SVG: ``section``
has OpenSCAD cut the piece through its axis and reads the outline it writes, so the
shape and the size are the ones rendered whatever the SVG's units and transforms.
``profile`` is the radius along the axis that a turned cut follows.

A section cut is **kept** beside the piece's SCAD, ``chess_<piece>.section.json``, at
``scale`` 1, as the boxes are kept here: ``keep`` has OpenSCAD cut it and writes it, and
``section`` reads what is kept, at any scale, with no OpenSCAD. A piece with no section
kept is cut when asked, and that needs OpenSCAD. ``tests/test_chess.py`` cuts each kept
section again and holds the file to it.
"""

from __future__ import annotations

import json
import re
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Type

from pydantic import BaseModel, Field

from apothecary.models import BoundingBox3D, Color, Vector3D

from .base import BasePart
from .skeleton import ROOT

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


# --- a piece's section through its axis, as OpenSCAD cuts it ---------------------------

# The sides the body is given for a section: enough that the cut is the profile's own
# curve, with a vertex of every ring on the plane cut.
SECTION_SEGMENTS = 128
SECTION_TIMEOUT_S = 60.0

Outline = Tuple[Tuple[float, float], ...]


class NoSection(RuntimeError):
    """A piece's section could not be read: no OpenSCAD, no submodule, or a failed run."""


def _outlines(svg: str) -> Tuple[Outline, ...]:
    """The closed lines of an SVG as OpenSCAD exports a 2D shape: one path, each line a
    move and straight lines. OpenSCAD writes Y downward, so it is turned back up."""
    found = []
    for path in re.findall(r'<path d="([^"]*)"', svg):
        for line in path.split("M")[1:]:
            pairs = re.findall(r"(-?[\d.]+(?:e-?\d+)?),(-?[\d.]+(?:e-?\d+)?)", line)
            if len(pairs) >= 3:
                found.append(tuple((float(x), -float(y)) for x, y in pairs))
    return tuple(found)


@lru_cache(maxsize=32)
def _section(source: str, stamp: float, piece: str, scale: float) -> Tuple[Outline, ...]:
    from .stl_renderer import get_renderer, run_openscad

    executable = get_renderer().openscad_path
    if executable is None:
        raise NoSection(f"chess_{piece}: its section is cut by OpenSCAD, and none is installed")
    with tempfile.TemporaryDirectory(prefix="chess-section-") as folder:
        scad, out = Path(folder) / "section.scad", Path(folder) / "section.svg"
        scad.write_text(
            f"use <{Path(source).as_posix()}>\n"
            f"projection(cut = true) rotate([-90, 0, 0]) {piece}({scale!r}, {SECTION_SEGMENTS});\n"
        )
        code, _, stderr, stopped = run_openscad(
            Path(executable), ["-o", str(out), str(scad)], Path(folder), SECTION_TIMEOUT_S
        )
        if code != 0 or not out.exists():
            raise NoSection(
                f"chess_{piece}: OpenSCAD did not cut its section ({stopped or code}): "
                f"{stderr.strip()[-300:]}"
            )
        outlines = _outlines(out.read_text())
    if not outlines:
        raise NoSection(f"chess_{piece}: OpenSCAD cut a section with no outline in it")
    return outlines


def cut(piece: str, scale: float = 1.0, root: Path = ROOT) -> Tuple[Outline, ...]:
    """``piece`` cut through its axis by OpenSCAD, now: each closed line of the cut as
    points (x, z) in millimetres, x across the piece from its axis and z up from its foot.
    It is the piece whole, so a rook's cup and a knight's horse are in it. Kept for the
    run, and cut again when the source's file changes."""
    if piece not in PIECES:
        raise KeyError(f"no chess piece is called {piece}")
    source = root / SUBMODULE / f"chess_{piece}.scad"
    if not source.exists():
        raise NoSection(
            f"chess_{piece}: {SUBMODULE.as_posix()} is not checked out. Run: git submodule "
            "update --init --recursive"
        )
    return _section(str(source), source.stat().st_mtime, piece, float(scale))


def kept_path(piece: str, root: Path = ROOT) -> Path:
    """Where a piece's section is kept: beside its SCAD."""
    return root / "parts" / "chess" / f"chess_{piece}" / f"chess_{piece}.section.json"


def _thinned(outline: Outline) -> List[List[float]]:
    """An outline to a thousandth of a millimetre, a point that repeats the last left out."""
    points: List[List[float]] = []
    for x, z in outline:
        point = [round(x, 3) + 0.0, round(z, 3) + 0.0]
        if not points or point != points[-1]:
            points.append(point)
    return points


def kept_form(piece: str, root: Path = ROOT) -> Dict[str, object]:
    """What ``keep`` writes for ``piece``: OpenSCAD's cut of it now, at scale 1."""
    return {
        "piece": piece,
        "scale": 1,
        "segments": SECTION_SEGMENTS,
        "says": "the piece cut through its axis by OpenSCAD: closed lines of [x, z] in mm. "
        "Written by apothecary.projects.parts.chess.keep, never by hand",
        "outlines": [_thinned(outline) for outline in cut(piece, 1.0, root)],
    }


def keep(piece: str, root: Path = ROOT) -> Path:
    """Have OpenSCAD cut ``piece`` and keep the cut beside its SCAD."""
    path = kept_path(piece, root)
    path.write_text(json.dumps(kept_form(piece, root), separators=(",", ":")) + "\n")
    return path


def section(piece: str, scale: float = 1.0, root: Path = ROOT) -> Tuple[Outline, ...]:
    """``piece`` cut through its axis, as ``cut`` says it: the section kept for it, at
    ``scale``, or OpenSCAD's cut now where none is kept. The source scales a piece whole,
    so a kept section at another scale is the same points that much farther out."""
    if piece not in PIECES:
        raise KeyError(f"no chess piece is called {piece}")
    path = kept_path(piece, root)
    if not path.exists():
        return cut(piece, scale, root)
    kept = json.loads(path.read_text())
    return tuple(tuple((x * scale, z * scale) for x, z in outline) for outline in kept["outlines"])


def radius_at(outlines: Tuple[Outline, ...], z: float) -> float:
    """How far from the axis a section reaches at height ``z``: 0 where nothing is cut."""
    reach = 0.0
    for outline in outlines:
        for (x0, z0), (x1, z1) in zip(outline, outline[1:] + outline[:1], strict=True):
            low, high = min(z0, z1), max(z0, z1)
            if not low <= z <= high:
                continue
            if high - low < 1e-12:
                reach = max(reach, abs(x0), abs(x1))
            else:
                reach = max(reach, abs(x0 + (x1 - x0) * (z - z0) / (z1 - z0)))
    return reach


def profile(
    piece: str, scale: float = 1.0, step: float = 0.5, root: Path = ROOT
) -> List[Tuple[float, float]]:
    """The radius of ``piece`` along its axis, from its foot to its top: (z, radius) every
    ``step`` millimetres and at the top itself. What a turned cut follows."""
    if step <= 0:
        raise ValueError("a profile is stepped by more than nothing")
    outlines = section(piece, scale, root)
    foot = min(z for outline in outlines for _, z in outline)
    top = max(z for outline in outlines for _, z in outline)
    count = int((top - foot) / step)
    heights = [foot + k * step for k in range(count + 1)]
    if top - heights[-1] > 1e-9:
        heights.append(top)
    return [(round(z, 4), round(radius_at(outlines, z), 4)) for z in heights]
