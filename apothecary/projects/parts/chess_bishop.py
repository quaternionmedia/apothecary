"""The chess bishop of scad-chess (``chess.py`` says what the six pieces share)."""

from __future__ import annotations

from . import chess
from .skeleton import ROOT

Params = chess.Params

DEFAULT = chess.create(ROOT, "bishop")
