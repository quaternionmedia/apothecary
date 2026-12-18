"""The chess rook of scad-chess (``chess.py`` says what the six pieces share)."""

from __future__ import annotations

from pydantic import Field

from . import chess
from .skeleton import ROOT


class Params(chess.Params):
    """The rook's numbers: the pieces' own, and one of its own."""

    cutouts: int = Field(6, ge=2, le=12, description="Cuts in the rim")


DEFAULT = chess.create(ROOT, "rook", Params)
