"""The chess knight of scad-chess (``chess.py`` says what the six pieces share)."""

from __future__ import annotations

from pydantic import Field

from . import chess
from .skeleton import ROOT


class Params(chess.Params):
    """The knight's numbers: the pieces' own, and one of its own."""

    dfix: float = Field(
        1.0,
        ge=0.8,
        le=1.2,
        description="The horse's width against its base, for a body of few sides",
    )


DEFAULT = chess.create(ROOT, "knight", Params)
