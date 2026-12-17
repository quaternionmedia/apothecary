"""What is wrong with a badge as drawn: each problem, and where it is.

A badge is drawn as asked. Nothing here refuses one, and no number is changed to suit
another: a badge with problems is still made. A ``Problem`` says what is wrong in words,
which of the badge's numbers would change it, which mark it is about, and where on the
plate it is, so a page can outline the controls and mark the place.

The kinds:

- ``merged``: two marks run into one another, or two parts of one mark do (a face's eye
  and its mouth, two letters).
- ``off_plate``: a mark's ink leaves the plate. ``too_wide`` and ``too_tall`` say the
  same of a word, with its width or its height beside its plate's.
- ``at_edge``, ``at_hole``: ink comes closer to the plate's edge, or to its hanging
  hole, than ``REACH``, or than a nozzle's line where a nozzle is named. A hanging hole
  that breaks the plate's edge, or comes that close to it, is said the same way, of no
  mark.
- ``too_fine``: ink narrower than the nozzle that prints it, or than the tool that cuts
  it: a line of it, or a whole piece the tool does not go into.
- ``undrawn``: a character of a word its font has no shape for.
- ``not_closed``: the mesh rendered has an edge that two faces do not share
  (``mesh_problems``, from the render).

Every problem is read from the badge's ink (``apothecary/badges/ink.py``), the same
lines the badge is drawn from. A problem's ``fields`` name the badge's own numbers, as
``marks.0.size`` or ``plate.width``: a part that says a badge in fields of its own
names those instead.
"""

from __future__ import annotations

from collections import Counter
from typing import Iterable, List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, computed_field

from .badge import Badge
from .ink import Ink
from .marks import Face, Word

Kind = Literal[
    "merged",
    "off_plate",
    "too_wide",
    "too_tall",
    "at_edge",
    "at_hole",
    "too_fine",
    "undrawn",
    "not_closed",
]

# How close ink may come to the plate's edge or its hanging hole, mm, where no nozzle is
# named: what is left between them is then too thin to stand.
REACH = 0.4
# How much nearer than touching two parts count as run into one another, mm.
TOUCH = 0.001
# A line as wide as its tool is cut by it: only one narrower by more than this share is fine.
SPARE = 0.002


class Where(BaseModel):
    """A place on the badge: the box round it, in the badge's frame, millimetres."""

    min: Tuple[float, float]
    max: Tuple[float, float]

    @computed_field
    @property
    def at(self) -> Tuple[float, float]:
        """Its middle."""
        return (
            round((self.min[0] + self.max[0]) / 2, 3),
            round((self.min[1] + self.max[1]) / 2, 3),
        )


class Problem(BaseModel):
    """One thing wrong with a badge as drawn."""

    kind: Kind
    # What is wrong, in words.
    says: str
    # The numbers that would change it, most likely first.
    fields: List[str] = []
    # The mark it is about, by its place in the badge's marks, and the other mark of two
    # that run into one another. None: the badge as a whole.
    mark: Optional[int] = None
    other: Optional[int] = None
    # Whose problem it is, where it is one machine's alone.
    machine: Optional[Literal["printer", "router"]] = None
    where: Optional[Where] = None


def _where(badge: Badge, ink: Ink) -> Optional[Where]:
    box = ink.box()
    if box is None:
        return None
    cx, cy = badge.middle
    return Where(
        min=(round(box[0] + cx, 3), round(box[1] + cy, 3)),
        max=(round(box[2] + cx, 3), round(box[3] + cy, 3)),
    )


def _called(badge: Badge, i: int) -> str:
    """What a mark is called: "the face", or "mark 2, the word" where there are several."""
    kind = badge.marks[i].kind
    return f"the {kind}" if len(badge.marks) == 1 else f"mark {i + 1}, the {kind}"


def _of(i: int, *names: str) -> List[str]:
    return [f"marks.{i}.{name}" for name in names]


def _own_numbers(mark, i: int) -> List[str]:
    """The numbers of a mark that set how much room its ink takes."""
    if isinstance(mark, Face):
        return _of(i, "size", "stroke")
    if isinstance(mark, Word):
        return _of(i, "size", "text", "font")
    return _of(i, "size")


def _fine(ink: Ink, width: float) -> Ink:
    """What of ``ink`` a round tool ``width`` across does not reach: every piece of it
    the tool does not go into at all, and of a piece it does go into each line it leaves,
    where that is at least as large as the tool's own square. A corner's tip is smaller
    than that, and is no line."""
    tool = width * (1 - SPARE)
    lines = []
    for piece in ink.pieces():
        reached = piece.opened(tool)
        if not reached:
            lines.extend(piece.lines)
            continue
        for lost in piece.less(reached).pieces():
            if lost.area() >= width * width:
                lines.extend(lost.lines)
    return Ink(lines)


def problems(
    badge: Badge, nozzle: Optional[float] = None, tool: Optional[float] = None
) -> List[Problem]:
    """What is wrong with ``badge`` as drawn, a mark at a time, then mark against mark.
    ``nozzle`` is the bore of the nozzle that prints it, ``tool`` the end mill that cuts
    it, each across in millimetres: the lines too fine for either are said where it is
    named."""
    found: List[Problem] = []
    plate = badge.plate
    edge = plate.outline()
    hole = plate.hole()
    reach = nozzle or REACH
    placed = [mark.placed() for mark in badge.marks]

    # The hanging hole against the plate's own edge: a plate too small for its hole.
    if hole:
        broken = bool(hole.less(edge))
        near = hole.less(edge.inset(reach))
        if near:
            found.append(
                Problem(
                    kind="off_plate" if broken else "at_edge",
                    says="the hanging hole breaks the plate's edge"
                    if broken
                    else f"the hanging hole comes within {reach:g} mm of the plate's edge",
                    fields=["plate.hang_hole", "plate.width", "plate.height"],
                    where=_where(badge, near),
                )
            )

    for i, mark in enumerate(badge.marks):
        name, ink = _called(badge, i), placed[i]
        own = _own_numbers(mark, i)

        if isinstance(mark, Word):
            for character in mark.undrawn():
                found.append(
                    Problem(
                        kind="undrawn",
                        says=f"{mark.font.split(':')[0]} has no shape for {character!r}: "
                        "it is left out of the word",
                        fields=_of(i, "text", "font"),
                        mark=i,
                    )
                )

        # Two parts of the mark that run into one another: a word's letters each with the
        # next, a face's eyes and mouth each with every other.
        parts = mark.placed_parts()
        pairs = (
            zip(parts, parts[1:], strict=False)
            if isinstance(mark, Word)
            else ((a, b) for k, a in enumerate(parts) for b in parts[k + 1 :])
        )
        for a, b in pairs:
            both = a.ink.inset(-TOUCH).meet(b.ink)
            if both:
                found.append(
                    Problem(
                        kind="merged",
                        says=f"{a.name} and {b.name} of {name} run into one another",
                        fields=_of(i, "stroke", "size") if isinstance(mark, Face) else own,
                        mark=i,
                        where=_where(badge, both),
                    )
                )

        # Ink off the plate; else ink that comes too near its edge.
        off = ink.less(edge)
        if off:
            found.extend(_off_plate(badge, i, ink, off))
        else:
            near = ink.less(edge.inset(reach))
            if near:
                found.append(
                    Problem(
                        kind="at_edge",
                        says=f"{name} comes within {reach:g} mm of the plate's edge",
                        fields=[*own, "plate.width", "plate.height"],
                        mark=i,
                        where=_where(badge, near),
                    )
                )

        if hole:
            near = ink.meet(hole.inset(-reach))
            if near:
                through = bool(ink.meet(hole))
                found.append(
                    Problem(
                        kind="at_hole",
                        says=f"{name} runs into the hanging hole"
                        if through
                        else f"{name} comes within {reach:g} mm of the hanging hole",
                        fields=["plate.hang_hole", *own, "plate.width", "plate.height"],
                        mark=i,
                        where=_where(badge, near),
                    )
                )

        for width, machine, by in (
            (nozzle, "printer", "nozzle that prints it"),
            # A word is not cut, so no tool is too wide for it.
            (None if isinstance(mark, Word) else tool, "router", "tool that cuts it"),
        ):
            if not width:
                continue
            fine = _fine(ink, width)
            if fine:
                places = len(fine.pieces())
                found.append(
                    Problem(
                        kind="too_fine",
                        says=f"{name} is finer than the {width:g} mm {by} in {places} "
                        f"place{'' if places == 1 else 's'}",
                        fields=[*own, *(["tool"] if machine == "router" else [])],
                        mark=i,
                        machine=machine,
                        where=_where(badge, fine),
                    )
                )

    for i in range(len(badge.marks)):
        for j in range(i + 1, len(badge.marks)):
            both = placed[i].inset(-TOUCH).meet(placed[j])
            if both:
                found.append(
                    Problem(
                        kind="merged",
                        says=f"{_called(badge, i)} and {_called(badge, j)} run into one another",
                        fields=[*_of(i, "at", "size"), *_of(j, "at", "size")],
                        mark=i,
                        other=j,
                        where=_where(badge, both),
                    )
                )
    return found


def _off_plate(badge: Badge, i: int, ink: Ink, off: Ink) -> List[Problem]:
    """A mark whose ink leaves the plate. Of a word that stands level it is said as its
    width, its height or both beside the plate's."""
    mark, plate, name = badge.marks[i], badge.plate, _called(badge, i)
    where = _where(badge, off)
    found: List[Problem] = []
    if isinstance(mark, Word) and not mark.turn % 180:
        x0, y0, x1, y1 = ink.box()
        if x0 < -plate.width / 2 or x1 > plate.width / 2:
            found.append(
                Problem(
                    kind="too_wide",
                    says=f"{name} is {x1 - x0:.1f} mm wide and runs off its plate, "
                    f"{plate.width:g} mm wide",
                    fields=[*_of(i, "size", "text"), "plate.width", *_of(i, "font")],
                    mark=i,
                    where=where,
                )
            )
        if y0 < -plate.height / 2 or y1 > plate.height / 2:
            found.append(
                Problem(
                    kind="too_tall",
                    says=f"{name} is {y1 - y0:.1f} mm high and runs off its plate, "
                    f"{plate.height:g} mm high",
                    fields=[*_of(i, "size"), "plate.height"],
                    mark=i,
                    where=where,
                )
            )
    return found or [
        Problem(
            kind="off_plate",
            says=f"{name} leaves the plate",
            fields=[*_own_numbers(mark, i), "plate.width", "plate.height"],
            mark=i,
            where=where,
        )
    ]


Triangle = Sequence[Sequence[float]]


def unshared_edges(triangles: Iterable[Triangle]) -> List[Tuple[tuple, tuple, int]]:
    """Every edge of a mesh that is not shared by exactly two of its faces: its two ends,
    and how many faces have it. None, for a mesh that is closed."""
    count: Counter = Counter()
    for a, b, c in triangles:
        a, b, c = tuple(a), tuple(b), tuple(c)
        for u, v in ((a, b), (b, c), (c, a)):
            count[(u, v) if u < v else (v, u)] += 1
    return [(u, v, n) for (u, v), n in count.items() if n != 2]


def mesh_problems(triangles: Iterable[Triangle]) -> List[Problem]:
    """What is wrong with a badge's mesh as rendered: ``not_closed`` where an edge of it
    is not shared by two faces, with the box round every such edge. The mesh is in the
    badge's frame already."""
    edges = unshared_edges(triangles)
    if not edges:
        return []
    xs = [p[0] for u, v, _ in edges for p in (u, v)]
    ys = [p[1] for u, v, _ in edges for p in (u, v)]
    return [
        Problem(
            kind="not_closed",
            says=f"the mesh rendered is not closed: {len(edges)} "
            f"edge{'' if len(edges) == 1 else 's'} of it "
            f"{'is' if len(edges) == 1 else 'are'} not shared by two faces",
            where=Where(
                min=(round(min(xs), 3), round(min(ys), 3)),
                max=(round(max(xs), 3), round(max(ys), 3)),
            ),
        )
    ]
