"""The chess queen of scad-chess (``chess.py`` says what the six pieces share)."""

from __future__ import annotations

from pydantic import Field

from . import chess
from .skeleton import ROOT


class Params(chess.Params):
    """The queen's numbers: the pieces' own, and one of its own."""

    rfix: float = Field(
        15.0, ge=0, le=360, description="The crown turned about the axis, in degrees"
    )


DEFAULT = chess.create(ROOT, "queen", Params)
