"""The chess pawn of scad-chess (``chess.py`` says what the six pieces share)."""

from __future__ import annotations

from . import chess
from .skeleton import ROOT

Params = chess.TurnedParams

DEFAULT = chess.create(ROOT, "pawn", Params)
