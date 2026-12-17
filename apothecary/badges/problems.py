"""What is wrong with a badge as drawn: each problem, and where it is.

A badge is drawn as asked. Nothing here refuses one, and no number is changed to suit
another: a badge with problems is still made. A ``Problem`` says what is wrong in words,
which of the badge's numbers would change it, which mark it is about, and where on the
plate it is, so a page can outline the controls and mark the place.

The kinds:

- ``merged``: two marks run into one another, or two parts of one mark do (a face's eye
  and its mouth, two letters).
- ``heavy``: a face's strokes are heavy for the face, so that it reads as a blob before
  anything runs together. Two rules say so, each with a number a person may set and
  each on as it starts: the stroke is wider than ``heavy_stroke`` of the face across,
  which as it starts is an eye's width; or a stroke stands closer to another part of
  the face than ``heavy_gap`` strokes, which as it starts is one. Nought turns either
  off.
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

Of a set of several badges (``set_problems``, ``apothecary/badges/sets.py``), each
badge's own problems are said with the badge they are of, and three more of the set:

- ``touching``: two badges' plates touch or run into one another. In a batch they are
  then one piece where they meet, and its mesh is not closed there.
- ``too_close``: two plates stand nearer than the tool that cuts them is wide, so it
  does not pass between them.
- ``off_bed``: the set is larger than the bed or the stock it is made on, where that
  size is named.

Every problem is read from the badge's ink (``apothecary/badges/ink.py``), the same
lines the badge is drawn from. A problem's ``fields`` name the badge's own numbers, as
``marks.0.size`` or ``plate.width``: a part that says a badge in fields of its own
names those instead.
"""

from __future__ import annotations

from collections import Counter
from typing import Iterable, List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, computed_field

from . import faces
from .badge import Badge
from .ink import Ink
from .marks import Face, Word

Kind = Literal[
    "merged",
    "heavy",
    "off_plate",
    "too_wide",
    "too_tall",
    "at_edge",
    "at_hole",
    "too_fine",
    "undrawn",
    "not_closed",
    "touching",
    "too_close",
    "off_bed",
]

# How close ink may come to the plate's edge or its hanging hole, mm, where no nozzle is
# named: what is left between them is then too thin to stand.
REACH = 0.4
# How much nearer than touching two parts count as run into one another, mm.
TOUCH = 0.001
# A line as wide as its tool is cut by it: only one narrower by more than this share is fine.
SPARE = 0.002
# A face's stroke is heavy past this share of the face across, as it starts: as wide as
# an eye. And two parts of a face are crowded closer than this many strokes.
HEAVY_STROKE = faces.EYE / 2
HEAVY_GAP = 1.0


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
    # Of a set of several badges: the badge it is about, by its place in the set's
    # badges, and the other badge of two. None: one badge alone, or the set as a whole.
    badge: Optional[int] = None
    other_badge: Optional[int] = None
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
    badge: Badge,
    nozzle: Optional[float] = None,
    tool: Optional[float] = None,
    heavy_stroke: float = HEAVY_STROKE,
    heavy_gap: float = HEAVY_GAP,
) -> List[Problem]:
    """What is wrong with ``badge`` as drawn, a mark at a time, then mark against mark.
    ``nozzle`` is the bore of the nozzle that prints it, ``tool`` the end mill that cuts
    it, each across in millimetres: the lines too fine for either are said where it is
    named. ``heavy_stroke`` and ``heavy_gap`` are where a face's stroke starts to be
    heavy (``HEAVY_STROKE``, ``HEAVY_GAP``); nought for either is never."""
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

        if isinstance(mark, Face):
            found.extend(_heavy(badge, i, parts, heavy_stroke, heavy_gap))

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


def _heavy(badge: Badge, i: int, parts, share: float, room: float) -> List[Problem]:
    """A face whose strokes are heavy for it: wider than ``share`` of the face across,
    or a stroke and another part of the face closer than ``room`` strokes and not yet
    run together (which is ``merged``). A face with no stroke, the open one, is never
    heavy."""
    mark, name = badge.marks[i], _called(badge, i)
    stroked = faces.strokes(mark.size / 2, mark.face)
    if not stroked:
        return []
    found: List[Problem] = []
    fields = _of(i, "stroke", "size")
    limit = share * mark.size
    if share and mark.stroke > limit * (1 + SPARE):
        drawn = Ink()
        for part in parts:
            if not _round(part, mark):
                drawn = drawn.also(part.ink)
        found.append(
            Problem(
                kind="heavy",
                says=f"the strokes of {name} are {mark.stroke:g} mm wide, heavy for a face "
                f"{mark.size:g} mm across: over {limit:g} mm they are wider than "
                + ("an eye" if abs(share - HEAVY_STROKE) < 1e-9 else f"{share:g} of the face"),
                fields=fields,
                mark=i,
                where=_where(badge, drawn),
            )
        )
    reach = room * mark.stroke
    if room:
        for k, a in enumerate(parts):
            for b in parts[k + 1 :]:
                if _round(a, mark) and _round(b, mark):
                    continue  # two holes: no stroke stands between them
                if a.ink.inset(-TOUCH).meet(b.ink):
                    continue  # run together already: that is said as merged
                near = a.ink.inset(-reach * (1 - SPARE)).meet(b.ink)
                if near:
                    between = near.also(b.ink.inset(-reach * (1 - SPARE)).meet(a.ink))
                    found.append(
                        Problem(
                            kind="heavy",
                            says=f"{a.name} and {b.name} of {name} stand closer than "
                            + ("a stroke is wide" if room == 1 else f"{room:g} strokes are wide")
                            + f", {mark.stroke:g} mm: they read as one",
                            fields=fields,
                            mark=i,
                            where=_where(badge, between),
                        )
                    )
    return found


def _round(part, mark) -> bool:
    """Whether a part of a face is a hole and no stroke: an eye that does not wink, an
    open mouth."""
    box = part.ink.box()
    if box is None:
        return True
    wide, high = box[2] - box[0], box[3] - box[1]
    across = faces.MOUTH if part.name == "the mouth" else faces.EYE
    return abs(wide - high) < 1e-6 and abs(wide - across * mark.size / 2) < 1e-6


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


def set_problems(
    made,
    nozzle: Optional[float] = None,
    tool: Optional[float] = None,
    bed: Optional[Tuple[float, float]] = None,
    rules: Optional[Sequence[dict]] = None,
) -> List[Problem]:
    """What is wrong with a set of badges as drawn (a ``BadgeSet``): each badge's own
    problems, said of that badge and placed in the set's frame, then badge against
    badge, then the set against its bed. ``bed`` is how wide and how deep the bed or the
    stock it is made on is, in millimetres; nothing is said of it where none is named.
    ``rules`` are each badge's own numbers for what is heavy, in the badges' order."""
    found: List[Problem] = []
    stands = made.stands()
    for i, stood in enumerate(made.badges):
        cx, cy = stood.badge.middle
        own = rules[i] if rules else {}
        for problem in problems(stood.badge, nozzle=nozzle, tool=tool, **own):
            where = problem.where
            if where is not None:
                corners = Ink(
                    [
                        [
                            (where.min[0] - cx, where.min[1] - cy),
                            (where.max[0] - cx, where.min[1] - cy),
                            (where.max[0] - cx, where.max[1] - cy),
                            (where.min[0] - cx, where.max[1] - cy),
                        ]
                    ]
                )
                xs, ys = zip(*corners.turned(stood.turn).moved(*stands[i]).lines[0], strict=True)
                where = Where(
                    min=(round(min(xs), 3), round(min(ys), 3)),
                    max=(round(max(xs), 3), round(max(ys), 3)),
                )
            found.append(
                problem.model_copy(
                    update={
                        "badge": i,
                        "where": where,
                        "says": f"badge {i + 1}: {problem.says}",
                        "fields": [f if f == "tool" else f"badges.{i}.{f}" for f in problem.fields],
                    }
                )
            )

    ox, oy = made.origin

    def placed(ink: Ink) -> Optional[Where]:
        box = ink.box()
        if box is None:
            return None
        return Where(
            min=(round(box[0] + ox, 3), round(box[1] + oy, 3)),
            max=(round(box[2] + ox, 3), round(box[3] + oy, 3)),
        )

    plates = [made.plate(i) for i in range(len(made.badges))]
    overlapped = made.joined and made.join == "overlap"
    for i in range(len(plates)):
        for j in range(i + 1, len(plates)):
            both = plates[i].inset(-TOUCH).meet(plates[j])
            pair = {"badge": i, "other_badge": j}
            moved = [f"badges.{i}.at", f"badges.{j}.at"]
            if both:
                if overlapped:
                    continue  # plates that run together are the join asked for
                found.append(
                    Problem(
                        kind="touching",
                        says=f"badges {i + 1} and {j + 1} run into one another"
                        if made.joined
                        else f"badges {i + 1} and {j + 1} touch: separate badges are one "
                        "piece where they meet, and its mesh is not closed there",
                        fields=["gap", *moved],
                        where=placed(both),
                        **pair,
                    )
                )
            elif tool:
                reach = tool / 2 * (1 - SPARE)
                narrow = plates[i].inset(-reach).meet(plates[j].inset(-reach))
                if narrow:
                    found.append(
                        Problem(
                            kind="too_close",
                            says=f"the {tool:g} mm tool does not pass between badges {i + 1} "
                            f"and {j + 1}",
                            fields=["gap", "tool", *moved],
                            machine="router",
                            where=placed(narrow),
                            **pair,
                        )
                    )
    if made.joined:
        # The join's own width against the nozzle, and a runner's room against the tool.
        width, name, field = {
            "tabs": (made.tab_width, "tabs", "tab_width"),
            "bars": (made.bar_width, "bars", "bar_width"),
            "runner": (made.stub_width, "runner's stubs", "stub_width"),
            "overlap": (None, "", ""),
        }[made.join]
        ink = made.joined_ink()
        if width and nozzle and width < nozzle * (1 - SPARE) and ink:
            found.append(
                Problem(
                    kind="too_fine",
                    says=f"the {name} are {width:g} mm wide, finer than the {nozzle:g} mm "
                    "nozzle that prints them",
                    fields=[field],
                    machine="printer",
                    where=placed(ink),
                )
            )
        if made.join == "runner" and tool and made.runner_off < tool * (1 - SPARE) and ink:
            found.append(
                Problem(
                    kind="too_close",
                    says=f"the {tool:g} mm tool does not pass between the runner and the "
                    f"badges, {made.runner_off:g} mm apart",
                    fields=["runner_off", "tool"],
                    machine="router",
                    where=placed(ink),
                )
            )
    if bed is not None:
        box = made.bounds().max_point
        if box.x > bed[0] + 1e-6 or box.y > bed[1] + 1e-6:
            found.append(
                Problem(
                    kind="off_bed",
                    says=f"the set is {box.x:g} by {box.y:g} mm, larger than the "
                    f"{bed[0]:g} by {bed[1]:g} mm it is made on",
                    fields=["lay", "columns", "gap"],
                    where=Where(min=(0.0, 0.0), max=(round(box.x, 3), round(box.y, 3))),
                )
            )
    return found
