"""What a plan holds, and what is wrong with it before anything is placed.

``held`` stands each piece at its part's numbers and asks the part its size, its cuts
and its own problems. It then compares the pieces with the plan's stock and machines.
Nothing is nested, so a check here is one a plan fails whatever the placing: a piece
with no sheet of its thickness, a piece larger than every sheet, more pieces than the
sheets have room for by area alone.

A plan with problems is still read: each is said, and nothing is refused.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, ValidationError

from ..projects.parts.skeleton import ROOT
from ..projects.registry import PartLoadError, part_named
from .models import Machine, Piece, Plan, Sheet

# Two thicknesses nearer than this are the same sheet.
SAME = 0.01

Kind = Literal[
    # The piece itself.
    "no_part",  # no part of that name
    "bad_numbers",  # the part refuses the piece's numbers
    "no_way",  # made either way, and neither way can make it
    # A piece cut on a router.
    "not_cut",  # the part declares no cuts, or refuses them at these numbers
    "no_router",  # the plan names no router
    "off_table",  # larger than every router's table
    "no_sheet",  # no sheet of its thickness
    "too_large",  # larger than every sheet of its thickness
    "sheets_short",  # by area alone, more pieces than the sheets of a thickness hold
    # A piece printed.
    "no_printer",  # the plan names no printer
    "off_bed",  # larger than every printer's bed
    "no_filament",  # the plan names no filament
    # What the piece's own part says is wrong with it as drawn.
    "of_the_part",
    # Nested (nesting.py): pieces the sheets of their thickness have no room left for.
    "left_over",
    # A sheet's files (files.py): a sheet larger than every router's table.
    "sheet_off_table",
]


class Problem(BaseModel):
    """One thing wrong with a plan."""

    kind: Kind
    # What is wrong, in words.
    says: str
    # The piece it is about, by its place in the plan's pieces. None: the plan as a whole.
    piece: Optional[int] = None
    # Of a part's own problem: the part's name for it.
    of_the_part: Optional[str] = None


class Shape(BaseModel):
    """A cut piece's outline, as its part's cuts cut it round: a circle ``x`` across, or
    a rectangle ``x`` by ``y``."""

    round: bool
    x: float
    y: float


class PieceRead(BaseModel):
    """A piece as its part answers for it."""

    name: str
    part: str
    count: int
    made: str
    # The ways it can be made, of those the plan asks for: "cut", "printed".
    ways: List[str] = []
    # Its size across, along X and Y, and its thickness. None where the part gives none.
    x: Optional[float] = None
    y: Optional[float] = None
    z: Optional[float] = None
    # Cut: the end mill its cuts name, across, and the thickness of the stock they name.
    tool: Optional[float] = None
    thickness: Optional[float] = None
    # Cut: its outline, which the sheet is cut round.
    outline: Optional[Shape] = None


class Thickness(BaseModel):
    """The cut pieces of one thickness against the sheets of it, by area alone."""

    thickness: float
    pieces: int
    # The area of the pieces' squares, and of the sheets, in square millimetres.
    needed: float
    sheets: int
    there: float


class Held(BaseModel):
    """What a plan holds."""

    name: str
    pieces: List[PieceRead]
    # How many pieces in all, and how many are cut and printed where that is settled.
    count: int
    cut: int
    printed: int
    # Each end mill the cut pieces name, across, the widest first.
    bits: List[float]
    thicknesses: List[Thickness]
    problems: List[Problem]


def _fits(x: float, y: float, sheet: Sheet) -> bool:
    """Whether a piece ``x`` by ``y`` lies on ``sheet``: as drawn, or turned a quarter
    where the sheet has no grain."""
    if x <= sheet.x and y <= sheet.y:
        return True
    return sheet.grain == "none" and y <= sheet.x and x <= sheet.y


def _on(x: float, y: float, machine: Machine) -> bool:
    """Whether a piece lies on a machine's table or bed, either way round."""
    return (x <= machine.x and y <= machine.y) or (y <= machine.x and x <= machine.y)


def mm(value: float) -> str:
    """A length in words: no more figures than it has."""
    return f"{value:g}"


def _outline(cuts, x: float, y: float) -> Shape:
    """A cut piece's outline: the last of its cuts that cuts it round, a circle or a
    rectangle. Its size ``x`` by ``y`` where its cuts cut nothing round."""
    for operation in reversed(cuts.operations):
        if operation.kind == "disc":
            return Shape(round=True, x=operation.diameter, y=operation.diameter)
        if operation.kind == "outline":
            return Shape(round=False, x=operation.w, y=operation.h)
    return Shape(round=False, x=x, y=y)


def _cut(
    part, numbers: Dict[str, Any], read: PieceRead, plan: Plan
) -> Tuple[List[Problem], Optional[float], Optional[float]]:
    """What stops a piece being cut, with the end mill and the thickness its cuts name."""
    if not part.has_cuts:
        return (
            [Problem(kind="not_cut", says=f"{read.name}: {part.name} declares no cuts")],
            None,
            None,
        )
    try:
        cuts = part.cuts(numbers)
    except ValueError as refused:
        return [Problem(kind="not_cut", says=f"{read.name}: {refused}")], None, None
    if cuts is None:
        return (
            [
                Problem(
                    kind="not_cut", says=f"{read.name}: {part.name} gives no cuts at its numbers"
                )
            ],
            None,
            None,
        )
    tool, thickness = cuts.tool.diameter, cuts.stock.thickness
    found: List[Problem] = []
    routers = [m for m in plan.machines if m.kind == "router"]
    x, y = read.x or cuts.stock.x, read.y or cuts.stock.y
    read.outline = _outline(cuts, x, y)
    if not routers:
        found.append(Problem(kind="no_router", says=f"{read.name}: the plan names no router"))
    elif not any(_on(x, y, router) for router in routers):
        found.append(
            Problem(
                kind="off_table",
                says=f"{read.name}: {mm(x)} by {mm(y)} mm is larger than every router's table",
            )
        )
    sheets = [s for s in plan.stock.sheets if abs(s.thickness - thickness) < SAME]
    if not sheets:
        found.append(
            Problem(kind="no_sheet", says=f"{read.name}: no sheet is {mm(thickness)} mm thick")
        )
    elif not any(_fits(x, y, sheet) for sheet in sheets):
        found.append(
            Problem(
                kind="too_large",
                says=(
                    f"{read.name}: {mm(x)} by {mm(y)} mm is larger than every "
                    f"{mm(thickness)} mm sheet"
                ),
            )
        )
    return found, tool, thickness


def _printed(read: PieceRead, plan: Plan) -> List[Problem]:
    """What stops a piece being printed."""
    found: List[Problem] = []
    printers = [m for m in plan.machines if m.kind == "printer"]
    if not printers:
        found.append(Problem(kind="no_printer", says=f"{read.name}: the plan names no printer"))
    elif read.x and read.y and not any(_on(read.x, read.y, p) for p in printers):
        found.append(
            Problem(
                kind="off_bed",
                says=(
                    f"{read.name}: {mm(read.x)} by {mm(read.y)} mm is larger than every "
                    "printer's bed"
                ),
            )
        )
    if not plan.stock.filament:
        found.append(Problem(kind="no_filament", says=f"{read.name}: the plan names no filament"))
    return found


def _own(part, numbers: Dict[str, Any], read: PieceRead) -> List[Problem]:
    """What the piece's part says is wrong with it as drawn, for the ways it is made. A
    problem that is one machine's alone is left out where the piece is not made on it."""
    machines = {"cut": "router", "printed": "printer"}
    made_on = {machines[way] for way in read.ways}
    found = []
    for problem in part.problems(numbers):
        whose = getattr(problem, "machine", None)
        if whose is not None and whose not in made_on:
            continue
        found.append(
            Problem(
                kind="of_the_part",
                says=f"{read.name}: {problem.says}",
                of_the_part=str(problem.kind),
            )
        )
    return found


def cuts_of(piece: Piece, root: Path = ROOT):
    """The cuts ``piece``'s part declares at the piece's numbers
    (``apothecary.cam.models.Cuts``). For a piece already read as cut: a part that is
    not there, or refuses, raises as it did when read."""
    part = part_named(piece.part, root)
    asked = {**(part.preset(piece.preset) if piece.preset else {}), **piece.params}
    return part.cuts(part.validate_overrides(asked))


def _piece(piece: Piece, plan: Plan, root: Path) -> Tuple[PieceRead, List[Problem]]:
    read = PieceRead(
        name=piece.name or piece.part, part=piece.part, count=piece.count, made=piece.made
    )
    try:
        part = part_named(piece.part, root)
    except (KeyError, PartLoadError):
        return read, [Problem(kind="no_part", says=f"{read.name}: no part is named {piece.part}")]
    try:
        asked = {**(part.preset(piece.preset) if piece.preset else {}), **piece.params}
        numbers = part.validate_overrides(asked)
    except KeyError as unknown:
        return read, [Problem(kind="bad_numbers", says=f"{read.name}: {unknown.args[0]}")]
    except ValidationError as refused:
        first = refused.errors()[0]
        where = ".".join(str(step) for step in first["loc"]) or part.name
        return read, [Problem(kind="bad_numbers", says=f"{read.name}: {where}: {first['msg']}")]
    except ValueError as refused:
        return read, [Problem(kind="bad_numbers", says=f"{read.name}: {refused}")]

    box = part.get_bounds(numbers or None)
    if box is not None:
        read.x, read.y, read.z = (round(v, 3) for v in (box.width, box.height, box.depth))

    asked_ways = ["cut", "printed"] if piece.made == "either" else [piece.made]
    stops: Dict[str, List[Problem]] = {}
    if "cut" in asked_ways:
        stops["cut"], read.tool, read.thickness = _cut(part, numbers, read, plan)
    if "printed" in asked_ways:
        stops["printed"] = _printed(read, plan)
    read.ways = [way for way in asked_ways if not stops[way]]

    found: List[Problem] = []
    if not read.ways and piece.made == "either":
        found.append(Problem(kind="no_way", says=f"{read.name}: neither cut nor printed"))
    if not read.ways:
        found.extend(problem for way in asked_ways for problem in stops[way])
    if "cut" not in read.ways and piece.made == "either":
        # Its cuts are not the plan's while it cannot be cut.
        read.tool = read.thickness = read.outline = None
    found.extend(_own(part, numbers, read))
    return read, found


def _thicknesses(pieces: List[PieceRead], plan: Plan) -> List[Thickness]:
    """The pieces cut and no other way, by thickness, against the sheets of each."""
    by: Dict[float, List[PieceRead]] = {}
    for read in pieces:
        if read.ways == ["cut"] and read.thickness is not None:
            by.setdefault(read.thickness, []).append(read)
    found = []
    for thickness in sorted(by):
        sheets = [s for s in plan.stock.sheets if abs(s.thickness - thickness) < SAME]
        found.append(
            Thickness(
                thickness=thickness,
                pieces=sum(read.count for read in by[thickness]),
                needed=round(
                    sum(read.count * (read.x or 0) * (read.y or 0) for read in by[thickness]), 3
                ),
                sheets=sum(s.count for s in sheets),
                there=round(sum(s.count * s.x * s.y for s in sheets), 3),
            )
        )
    return found


def held(plan: Plan, root: Path = ROOT) -> Held:
    """What ``plan`` holds: each piece as its part answers for it, the end mills and
    the sheet the cut pieces need, and every problem found before anything is placed."""
    pieces: List[PieceRead] = []
    problems: List[Problem] = []
    for place, piece in enumerate(plan.pieces):
        read, found = _piece(piece, plan, root)
        pieces.append(read)
        problems.extend(problem.model_copy(update={"piece": place}) for problem in found)
    thicknesses = _thicknesses(pieces, plan)
    for row in thicknesses:
        if row.sheets and row.needed > row.there:
            problems.append(
                Problem(
                    kind="sheets_short",
                    says=(
                        f"the {mm(row.thickness)} mm pieces cover more than the "
                        f"{mm(row.thickness)} mm sheet there is, before any is placed"
                    ),
                )
            )
    return Held(
        name=plan.name,
        pieces=pieces,
        count=sum(read.count for read in pieces),
        cut=sum(read.count for read in pieces if read.ways == ["cut"]),
        printed=sum(read.count for read in pieces if read.ways == ["printed"]),
        bits=sorted(
            {read.tool for read in pieces if read.tool and "cut" in read.ways}, reverse=True
        ),
        thicknesses=thicknesses,
        problems=problems,
    )


def _made(read: PieceRead) -> str:
    if not read.ways:
        return "not made"
    if read.ways == ["cut"]:
        return f"cut with a {mm(read.tool)} mm end mill from {mm(read.thickness)} mm sheet"
    if read.ways == ["printed"]:
        return "printed"
    return "cut or printed"


def lines(found: Held, plan: Plan) -> List[str]:
    """``found`` in words, a line each, as the command prints it."""
    said = [f"{found.name}: {found.count} pieces, {found.cut} cut and {found.printed} printed"]
    for read in found.pieces:
        size = f" {mm(read.x)} by {mm(read.y)} by {mm(read.z)} mm" if read.x else ""
        said.append(f"  {read.count} x {read.name}, a {read.part}{size}: {_made(read)}")
    if found.bits:
        said.append("end mills: " + ", ".join(f"{mm(bit)} mm" for bit in found.bits))
    for row in found.thicknesses:
        share = f"{row.needed / row.there:.0%} of it by area" if row.there else "none of it there"
        said.append(
            f"{mm(row.thickness)} mm sheet: {row.pieces} pieces on {row.sheets} "
            f"{'sheet' if row.sheets == 1 else 'sheets'}, {share}"
        )
    for filament in plan.stock.filament:
        said.append(f"filament: {mm(filament.grams)} g of {filament.profile}")
    for machine in plan.machines:
        said.append(f"{machine.kind}: {machine.name}, {mm(machine.x)} by {mm(machine.y)} mm")
    if found.problems:
        said.append(f"{len(found.problems)} wrong:")
        said.extend(f"  {problem.says}" for problem in found.problems)
    else:
        said.append("nothing wrong, before anything is placed")
    return said
