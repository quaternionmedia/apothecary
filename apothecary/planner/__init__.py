"""A plan: one job of many pieces of several parts, worked out before anything is made.

A job makes one part (``apothecary.jobs``). A plan names many pieces, the sheets and the
filament they may be made from, and the machines that make them. ``models`` is the plan
as data, ``reading`` says what a plan holds and what is wrong with it before anything is
placed, ``example`` is the worked example, a job of emoji ornaments, ``nesting`` lays
the cut pieces on their sheets, ``drawing`` draws them there, and ``files`` writes a
toolpath for each sheet.

Nothing here starts anything: governance/qm/project/plans/job-planner-2026-12-17.md has
the slices that do.
"""

from .example import ornaments
from .models import Filament, Machine, Piece, Plan, Sheet, Stock
from .reading import Held, PieceRead, Problem, Thickness, held, lines

__all__ = [
    "Filament",
    "Held",
    "Machine",
    "Piece",
    "PieceRead",
    "Plan",
    "Problem",
    "Sheet",
    "Stock",
    "Thickness",
    "held",
    "lines",
    "ornaments",
]
