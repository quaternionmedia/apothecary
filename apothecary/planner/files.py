"""A nested sheet's files: one toolpath for each sheet and end mill, its cuts in order.

A file holds one end mill (``apothecary.cam.models.Cuts``), so a sheet whose pieces name
several is cut as several files. Each piece's own cuts, as its part declares them, are
moved to where the piece lies, and turned with it.

The cut that frees a piece, its cut round, is made as the plan's ``hold`` says. ``skin``
stops it short of the sheet's underside. ``tabs`` takes it through but for a few places
where sheet is left standing. ``drawn`` leaves it as the part draws it.

The cuts are ordered by three rules. A piece's inner cuts are made before it is cut
round. Small pieces are cut round before large ones. And the next cut is the nearest
one left. More than one order keeps them: every inner cut of the sheet first and then
each piece cut round, or one piece finished before the next is started. Each is written,
and the one whose toolpath travels least between cuts is kept (``Toolpath.rapid_mm``, which
counts each lift and plunge with the way across). The travel is also said for the cuts
in the order the pieces were laid and their parts declare, so the saving is a number
read.

Nothing here knows a router's fitted end mill or its measured allowance: those are a
site's, and a file is fitted to its router when it is sent.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel

from ..cam import toolpath
from ..cam.models import Cuts, Disc, Feeds, Groove, Hole, Operation, Stock, Tool
from ..projects.parts.skeleton import ROOT
from .models import Lay, Plan
from .nesting import Nest, Nested, Placed, nest
from .reading import Held, Problem, cuts_of, held, mm

# How far below the sheet's underside a cut through goes.
THROUGH = 0.5

Point = Tuple[float, float]


class SheetFile(BaseModel):
    """One file: one sheet's pieces of one end mill."""

    # The file's name, with no ending.
    name: str
    # The sheet by its place in the plan's sheets, and which of its count, from 1.
    sheet: int
    number: int
    thickness: float
    tool: float
    pieces: int
    cuts: Cuts
    # Along every cut, along every rapid, and the time at the feeds written.
    length_mm: float
    rapid_mm: float
    time_s: float
    # Along every rapid with the same cuts in the order the pieces were laid.
    laid_rapid_mm: float
    # What the toolpath left out or changed, and why.
    messages: List[str] = []


class Files(BaseModel):
    """A plan's files, in the order of its sheets, the widest end mill of a sheet first."""

    name: str
    hold: str
    files: List[SheetFile]
    problems: List[Problem]


# --- a piece's cuts where it lies ------------------------------------------------------


def _around(cuts: Cuts) -> Optional[int]:
    """Which of a part's cuts cuts it round: the last disc or outline. None where none does."""
    for place in range(len(cuts.operations) - 1, -1, -1):
        if cuts.operations[place].kind in ("disc", "outline"):
            return place
    return None


def _middle(cuts: Cuts, around: Optional[int]) -> Point:
    """The piece's middle in its part's own stock: its cut round's, or the stock's."""
    if around is None:
        return (cuts.stock.x / 2, cuts.stock.y / 2)
    op = cuts.operations[around]
    if isinstance(op, Disc):
        return (op.x, op.y)
    return (op.x + op.w / 2, op.y + op.h / 2)


def moved(op: Operation, middle: Point, to: Point, turned: bool) -> Operation:
    """``op`` of a piece whose middle is ``middle`` in its own stock, moved so the middle
    is at ``to``, and turned a quarter anticlockwise about it where ``turned``."""

    def at(x: float, y: float) -> Point:
        dx, dy = x - middle[0], y - middle[1]
        if turned:
            dx, dy = -dy, dx
        return (round(to[0] + dx, 3), round(to[1] + dy, 3))

    if isinstance(op, (Hole, Disc)):
        x, y = at(op.x, op.y)
        return op.model_copy(update={"x": x, "y": y})
    if isinstance(op, Groove):
        return op.model_copy(update={"points": [at(x, y) for x, y in op.points]})
    # A rectangle by its front-left corner: where its corners go, and the least of them.
    corners = [at(op.x, op.y), at(op.x + op.w, op.y + op.h)]
    x, y = min(c[0] for c in corners), min(c[1] for c in corners)
    w, h = (op.h, op.w) if turned else (op.w, op.h)
    return op.model_copy(update={"x": x, "y": y, "w": w, "h": h})


# --- the hold --------------------------------------------------------------------------


def _path(op: Operation, tool: float) -> List[Point]:
    """Where the tool's middle goes round ``op``, a disc or an outline: closed, the
    first point again at the end."""
    if isinstance(op, Disc):
        return toolpath.circle(op.x, op.y, (op.diameter + tool) / 2)
    r = tool / 2
    return [
        (op.x - r, op.y - r),
        (op.x + op.w + r, op.y - r),
        (op.x + op.w + r, op.y + op.h + r),
        (op.x - r, op.y + op.h + r),
        (op.x - r, op.y - r),
    ]


def _stretch(path: List[Point], start: float, end: float) -> List[Point]:
    """The part of the closed ``path`` from ``start`` to ``end`` along it, in
    millimetres from its first point. Either may be past the path's length: the path
    goes round again."""
    corners = path[:-1]
    lengths = [math.dist(a, b) for a, b in zip(path, path[1:], strict=False)]
    whole = sum(lengths)
    span = end - start
    start %= whole
    # Each corner's place along the path, twice round.
    along, places = 0.0, []
    for k in range(2 * len(corners) + 1):
        places.append(along)
        along += lengths[k % len(corners)]

    def at(where: float) -> Point:
        for k in range(len(places) - 1):
            if where <= places[k + 1]:
                a, b = corners[k % len(corners)], corners[(k + 1) % len(corners)]
                t = (where - places[k]) / (places[k + 1] - places[k])
                return (round(a[0] + (b[0] - a[0]) * t, 3), round(a[1] + (b[1] - a[1]) * t, 3))
        return corners[0]

    out = [at(start)]
    for k, place in enumerate(places):
        if start < place < start + span and corners[k % len(corners)] != out[-1]:
            out.append(corners[k % len(corners)])
    last = at(start + span)
    if last != out[-1]:
        out.append(last)
    return out


def held_round(op: Operation, tool: float, thickness: float, lay: Lay) -> List[Operation]:
    """The cut round ``op`` as ``lay.hold`` says. ``skin``: the same cut, stopped
    ``lay.skin`` above the underside, and no more than half the sheet. ``tabs``: grooves
    along the tool's path, through between the tabs and down to each tab's top over
    it. ``drawn``: as it is."""
    if lay.hold == "drawn":
        return [op]
    if lay.hold == "skin":
        return [op.model_copy(update={"depth": round(thickness - min(lay.skin, thickness / 2), 3)})]
    path = _path(op, tool)
    whole = sum(math.dist(a, b) for a, b in zip(path, path[1:], strict=False))
    # The tool's middle lifts over a tab for the tab's length and the tool's own width.
    over = lay.tab_width + tool
    count = lay.tabs
    while count > 1 and count * over >= whole * 0.5:
        count -= 1  # tabs for no more than half the way round
    over = min(over, whole * 0.5)
    top = round(thickness - min(lay.tab_thickness, thickness / 2), 3)
    out: List[Operation] = []
    for k in range(count):
        tab_from = whole * (k + 0.5) / count - over / 2
        next_from = whole * (k + 1.5) / count - over / 2
        out.append(Groove(points=_stretch(path, tab_from, tab_from + over), depth=top))
        out.append(
            Groove(points=_stretch(path, tab_from + over, next_from), depth=thickness + THROUGH)
        )
    return out


# --- order -----------------------------------------------------------------------------


class _Piece:
    """A piece on a sheet, as its file reads it."""

    def __init__(self, placed: Placed, inner: List[Operation], around: List[Operation]):
        self.placed, self.inner, self.around = placed, inner, around
        self.area = placed.w * placed.h


def _ends(op: Operation, step_down: float) -> Tuple[Point, Point]:
    """Where the tool starts ``op`` and where it leaves it."""
    if isinstance(op, Groove):
        first, last = op.points[0], op.points[-1]
        # An open groove goes back the way it came on every second pass.
        back = len(toolpath.passes(op.depth, step_down)) % 2 == 0
        return first, (first if back else last)
    return (op.x, op.y), (op.x, op.y)


def _nearest_first(pieces: List[_Piece], start: Point) -> List[_Piece]:
    """``pieces`` each the nearest to the one before it, the first the nearest to ``start``."""
    left, out, here = list(pieces), [], start
    while left:
        nearest = min(left, key=lambda p: math.dist(here, (p.placed.x, p.placed.y)))
        left.remove(nearest)
        out.append(nearest)
        here = (nearest.placed.x, nearest.placed.y)
    return out


def _chain(ops: List[Operation], here: Point, step_down: float) -> Tuple[List[Operation], Point]:
    """``ops`` each the one that starts nearest to where the last ended, from ``here``;
    and where the last ends."""
    left = [(op, *_ends(op, step_down)) for op in ops]
    out: List[Operation] = []
    while left:
        nearest = min(left, key=lambda item: math.dist(here, item[1]))
        left.remove(nearest)
        out.append(nearest[0])
        here = nearest[2]
    return out, here


def _small_first(pieces: List[_Piece], here: Point) -> List[_Piece]:
    """``pieces`` the small before the large, and of one size each the nearest to the last."""
    by_size: Dict[float, List[_Piece]] = {}
    for piece in pieces:
        by_size.setdefault(round(piece.area, 3), []).append(piece)
    out: List[_Piece] = []
    for size in sorted(by_size):
        out.extend(_nearest_first(by_size[size], here))
        here = (out[-1].placed.x, out[-1].placed.y)
    return out


def orders(pieces: List[_Piece], step_down: float) -> List[List[Operation]]:
    """Three orders of the cuts of ``pieces``, each keeping the rules: a piece's inner
    cuts before it is cut round, the small cut round before the large, the next piece
    the nearest left.

    The first makes every piece's inner cuts while the sheet is whole, each the nearest
    to the last, then cuts each piece round. The second finishes a piece, its inner cuts
    each the nearest to the last and then its cut round, before it starts the next. The
    third does the same with a piece's inner cuts in the order its part declares."""
    inner, here = _chain([op for piece in pieces for op in piece.inner], (0.0, 0.0), step_down)
    whole_sheet = inner + [
        op for piece in _small_first([p for p in pieces if p.around], here) for op in piece.around
    ]
    by_piece: List[Operation] = []
    as_declared: List[Operation] = []
    here = (0.0, 0.0)
    for piece in _small_first(pieces, here):
        chained, _ = _chain(piece.inner, here, step_down)
        by_piece.extend([*chained, *piece.around])
        as_declared.extend([*piece.inner, *piece.around])
        here = (piece.placed.x, piece.placed.y)
    return [whole_sheet, by_piece, as_declared]


def as_laid(pieces: List[_Piece]) -> List[Operation]:
    """The same cuts in the order the pieces were laid, each piece whole before the next."""
    return [op for piece in pieces for op in (*piece.inner, *piece.around)]


# --- the files -------------------------------------------------------------------------


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "plan"


def _file(plan: Plan, sheet: Nested, placed: List[Placed], root: Path) -> SheetFile:
    pieces: List[_Piece] = []
    declared: List[Cuts] = []
    for p in placed:
        cuts = cuts_of(plan.pieces[p.piece], root)
        declared.append(cuts)
        around = _around(cuts)
        middle = _middle(cuts, around)
        here = [moved(op, middle, (p.x, p.y), p.turned) for op in cuts.operations]
        pieces.append(
            _Piece(
                p,
                [op for place, op in enumerate(here) if place != around],
                held_round(here[around], cuts.tool.diameter, sheet.thickness, plan.lay)
                if around is not None
                else [],
            )
        )
    first = declared[0]
    shared = dict(
        stock=Stock(x=sheet.x, y=sheet.y, thickness=sheet.thickness),
        tool=Tool(**first.tool.model_dump()),
        # The gentlest of the pieces' own: no piece is cut harder than its part asks.
        feeds=Feeds(
            cut=min(c.feeds.cut for c in declared),
            plunge=min(c.feeds.plunge for c in declared),
            rpm=first.feeds.rpm,
        ),
        step_down=min(c.step_down for c in declared),
        stepover=min(c.stepover for c in declared),
        safe_z=max(c.safe_z for c in declared),
    )
    name = (
        f"{_slug(plan.name)}-{mm(sheet.thickness)}mm-sheet-{sheet.sheet + 1}-{sheet.number}"
        f"-{mm(first.tool.diameter)}mm"
    ).replace(".", "p")
    # Each order that keeps the rules is written, and the one that travels least is kept.
    tried = [Cuts(operations=order, **shared) for order in orders(pieces, shared["step_down"])]
    cuts, written = min(
        ((c, toolpath.write(c, name)) for c in tried), key=lambda pair: pair[1].rapid_mm
    )
    laid = toolpath.write(Cuts(operations=as_laid(pieces), **shared), name)
    return SheetFile(
        name=name,
        sheet=sheet.sheet,
        number=sheet.number,
        thickness=sheet.thickness,
        tool=first.tool.diameter,
        pieces=len(placed),
        cuts=cuts,
        length_mm=written.length_mm,
        rapid_mm=written.rapid_mm,
        time_s=written.time_s,
        laid_rapid_mm=laid.rapid_mm,
        messages=written.messages,
    )


def files(
    plan: Plan, nested: Optional[Nest] = None, found: Optional[Held] = None, root: Path = ROOT
) -> Files:
    """``plan``'s files: for each sheet a piece lies on, one for each end mill its
    pieces name, the widest first. ``nested`` is the plan nested, done here where none
    is given."""
    found = found or held(plan, root)
    nested = nested or nest(plan, found, root)
    routers = [m for m in plan.machines if m.kind == "router"]
    out: List[SheetFile] = []
    problems: List[Problem] = []
    for sheet in nested.sheets:
        fits = any(
            (sheet.x <= r.x and sheet.y <= r.y) or (sheet.y <= r.x and sheet.x <= r.y)
            for r in routers
        )
        if routers and not fits:
            problems.append(
                Problem(
                    kind="sheet_off_table",
                    says=(
                        f"the {mm(sheet.thickness)} mm sheet, {mm(sheet.x)} by {mm(sheet.y)} mm, "
                        "is larger than every router's table"
                    ),
                )
            )
        for tool in sorted({p.tool for p in sheet.placed}, reverse=True):
            out.append(_file(plan, sheet, [p for p in sheet.placed if p.tool == tool], root))
    return Files(name=plan.name, hold=plan.lay.hold, files=out, problems=problems)


def text(file: SheetFile) -> str:
    """``file`` as the lines a router is sent."""
    return toolpath.text(toolpath.write(file.cuts, file.name))


def _time(seconds: float) -> str:
    minutes = max(1, round(seconds / 60))
    return f"{minutes} min"


def lines(found: Files) -> List[str]:
    """``found`` in words, a line each, as the command prints it."""
    said = [f"held by {found.hold}"] if found.files else ["nothing to cut"]
    for file in found.files:
        said.append(
            f"{file.name}: {file.pieces} {'piece' if file.pieces == 1 else 'pieces'}, "
            f"a {mm(file.tool)} mm end mill, {round(file.length_mm)} mm of cut, "
            f"{_time(file.time_s)}"
        )
        said.append(
            f"  travel between cuts {round(file.rapid_mm)} mm, "
            f"{round(file.laid_rapid_mm)} mm in the order laid"
        )
        said.extend(f"  {message}" for message in file.messages)
    said.extend(problem.says for problem in found.problems)
    return said
