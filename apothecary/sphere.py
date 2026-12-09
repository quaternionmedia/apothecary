"""The inside of a sphere: continents round a viewer who stands at its middle.

Pure arithmetic over names; nothing here reads the registry, a site or a viewer. The
universe (``universe.py``) names the continents and what stands on each, and draws what
comes back.

- A **continent** is a patch of the sphere that holds its members. Its **centre** is one
  **slot** of a Fibonacci lattice with more slots than continents (``slots_for``). Which
  slot is its name's (``slots_of``): every continent ranks every slot by a hash of its
  name and the slot, and the best-ranked pair of a continent and a free slot is taken
  until each has one. So a continent keeps its place when another comes or goes, unless
  that one takes its slot, or there come to be more continents than the lattice has
  room for and it grows.
- A member stands on a **cell** of its continent: a hexagonal lattice in the plane that
  touches the sphere at the centre, a ``pitch`` between neighbours, the cells nearest the
  centre taken first. A continent's **capital**, where it has one, takes the middle cell.
- **Which** cell (``seat``): members that are joined take neighbouring cells where the
  lattice allows, a member with the most joins first and each of the others beside those
  it is joined to; the rest take what is left, nearest the centre first.
- A continent's **reach** is how far its outermost cell is from its centre, with room
  for what stands there. The sphere's **radius** is the least at which every two
  continents' reaches stay a ``gap`` apart, measured round the sphere.
- A cell is laid on the sphere by its distance and bearing from the centre: it is as
  far from the centre round the sphere as it is in the plane, and neighbouring cells
  stay about a pitch apart.
- **Depth is distance.** A member's ``shell`` puts it a ``step`` farther from the
  middle for each rank, along its own ray: deeper things stand farther out.
- A member's **turn** stands its up (+z) along the ray toward the middle, in OpenSCAD's
  ``rotate([rx, ry, rz])`` order and degrees: the viewer looks down on it.

The same input gives the same places, whatever order the continents, the members and
the joins come in.
"""

from __future__ import annotations

import hashlib
import math
from typing import Dict, Iterable, List, Mapping, NamedTuple, Optional, Sequence, Set, Tuple

from .orbitals import Point, fibonacci_sphere, outward_turn

# Between two neighbouring cells' middles (mm).
PITCH = 300.0
# How much farther from the middle each rank of depth stands (mm).
STEP = 250.0
# Clear sphere kept between two continents' reaches (mm, round the sphere).
GAP = 150.0
# What a continent's outermost cell is given beyond its middle, in pitches: room for
# what stands on it.
MARGIN = 0.75
# The least radius, in pitches: one continent alone is still a patch ahead of the
# viewer, never wrapped round them.
LEAST_RADIUS = 4.0
# The widest a continent may be, as the angle from its centre to its reach (radians):
# the largest is seen whole in a view some fifty degrees high.
WIDEST = 0.42


# The fewest slots the lattice of continents has, and the share of them that may be
# taken before it doubles.
LEAST_SLOTS = 16
FULLEST = 0.75


class Continent(NamedTuple):
    """A continent's patch: its centre as a unit direction, and the angle from the
    centre to its reach."""

    centre: Point
    angle: float


class Place(NamedTuple):
    """Where a member stands: its continent, the cell it took, its point and its turn."""

    continent: str
    cell: int
    point: Point
    turn: Tuple[float, float, float]


def slots_for(count: int) -> int:
    """How many slots the lattice has for ``count`` continents: ``LEAST_SLOTS``, doubled
    until no more than ``FULLEST`` of them are taken."""
    slots = LEAST_SLOTS
    while count > FULLEST * slots:
        slots *= 2
    return slots


def slots_of(names: Iterable[str]) -> Dict[str, int]:
    """Which slot of the lattice each of ``names`` takes: of every pair of a name and a
    slot, ranked by a hash of the two, the first whose name has no slot and whose slot
    is free, until every name has one."""
    names = sorted(set(names))
    slots = slots_for(len(names))
    ranked = sorted(
        (hashlib.sha256(f"{name}\x00{slot}".encode()).digest(), name, slot)
        for name in names
        for slot in range(slots)
    )
    taken: Dict[str, int] = {}
    used: Set[int] = set()
    for _, name, slot in ranked:
        if name not in taken and slot not in used:
            taken[name] = slot
            used.add(slot)
    return taken


def hex_cells(count: int) -> List[Tuple[float, float]]:
    """The ``count`` cells of a hexagonal lattice of unit pitch nearest the origin, the
    nearest first, and of equally near the one first met going round from +x."""
    rings = 0
    while 3 * rings * (rings + 1) + 1 < count:
        rings += 1
    found = []
    for q in range(-rings, rings + 1):
        for r in range(max(-rings, -q - rings), min(rings, -q + rings) + 1):
            x, y = q + r / 2.0, r * math.sqrt(3.0) / 2.0
            found.append((round(math.hypot(x, y), 9), math.atan2(y, x) % (2 * math.pi), x, y))
    found.sort()
    return [(x, y) for _, _, x, y in found[:count]]


def _components(names: Sequence[str], joins: Mapping[str, Set[str]]) -> List[List[str]]:
    """``names`` in the pieces the joins make of them, each sorted by name."""
    left, pieces = set(names), []
    for name in names:
        if name not in left:
            continue
        piece, stack = {name}, [name]
        left.discard(name)
        while stack:
            for other in joins.get(stack.pop(), ()):
                if other in left:
                    left.discard(other)
                    piece.add(other)
                    stack.append(other)
        pieces.append(sorted(piece))
    return pieces


def seat(
    members: Iterable[str],
    joins: Iterable[Tuple[str, str]] = (),
    capital: Optional[str] = None,
) -> Dict[str, int]:
    """Which cell of ``hex_cells`` each of ``members`` takes.

    ``capital``, when it is a member, takes the middle cell. The members ``joins`` pair
    are seated first, the largest joined group first: its member with the most joins
    takes the free cell nearest the middle, and each of the others, by how near the
    first it is joined, the free cell nearest those it is joined to that are seated.
    The rest take the free cells left, nearest the middle first, by name."""
    names = sorted(set(members))
    cells = hex_cells(len(names))
    known = set(names)
    joined: Dict[str, Set[str]] = {}
    for a, b in joins:
        if a in known and b in known and a != b and capital not in (a, b):
            joined.setdefault(a, set()).add(b)
            joined.setdefault(b, set()).add(a)
    free = list(range(len(names)))
    taken: Dict[str, int] = {}
    if capital in known:
        taken[capital] = 0
        free.remove(0)

    def take(name: str) -> None:
        beside = [cells[taken[other]] for other in sorted(joined.get(name, ())) if other in taken]
        cell = min(
            free,
            key=lambda i: (round(sum(math.dist(cells[i], at) for at in beside), 9), i),
        )
        taken[name] = cell
        free.remove(cell)

    groups = [g for g in _components([n for n in names if n in joined], joined) if len(g) > 1]
    for group in sorted(groups, key=lambda g: (-len(g), g[0])):
        first = min(group, key=lambda n: (-len(joined[n]), n))
        order, seen = [first], {first}
        for name in order:
            for other in sorted(joined[name]):
                if other not in seen:
                    seen.add(other)
                    order.append(other)
        for name in order:
            take(name)
    for name in names:
        if name not in taken:
            take(name)
    return taken


def _across(centre: Point) -> Tuple[Point, Point]:
    """Two unit directions across ``centre``, at right angles to it and to each other."""
    ref = (0.0, 0.0, 1.0) if abs(centre[2]) < 0.9 else (1.0, 0.0, 0.0)
    u = (
        centre[1] * ref[2] - centre[2] * ref[1],
        centre[2] * ref[0] - centre[0] * ref[2],
        centre[0] * ref[1] - centre[1] * ref[0],
    )
    length = math.sqrt(sum(c * c for c in u))
    u = (u[0] / length, u[1] / length, u[2] / length)
    v = (
        centre[1] * u[2] - centre[2] * u[1],
        centre[2] * u[0] - centre[0] * u[2],
        centre[0] * u[1] - centre[1] * u[0],
    )
    return u, v


def _angle(a: Point, b: Point) -> float:
    return math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b, strict=True)))))


def inward_turn(point: Point) -> Tuple[float, float, float]:
    """The turn that takes +z to the direction from ``point`` to the origin."""
    return outward_turn((-point[0], -point[1], -point[2]))


def lay_out(
    continents: Sequence[Tuple[str, Sequence[str], Optional[str]]],
    joins: Iterable[Tuple[str, str]] = (),
    shell_of: Optional[Mapping[str, int]] = None,
    pitch: float = PITCH,
    step: float = STEP,
    gap: float = GAP,
) -> Tuple[float, Dict[str, Continent], Dict[str, Place]]:
    """The sphere's radius, each continent's patch and each member's place.

    ``continents`` is each continent's name, its members and its capital (a member, or
    None); a member is named once, on one continent.
    ``joins`` pairs members; a pair on two continents seats neither. ``shell_of`` is
    each member's rank of depth, 0 where it is not given."""
    shell_of = shell_of or {}
    joins = list(joins)
    slot = slots_of(name for name, _, _ in continents)
    lattice = fibonacci_sphere(slots_for(len(continents)))
    continents = sorted(continents, key=lambda continent: continent[0])
    centres = [lattice[slot[name]] for name, _, _ in continents]
    seats: Dict[str, Dict[str, int]] = {}
    reach: Dict[str, float] = {}
    for name, members, capital in continents:
        seats[name] = seat(members, joins, capital)
        cells = hex_cells(len(seats[name]))
        farthest = max((math.hypot(*cell) for cell in cells), default=0.0)
        reach[name] = (farthest + MARGIN) * pitch
    radius = LEAST_RADIUS * pitch
    names = [name for name, _, _ in continents]
    for i, a in enumerate(names):
        radius = max(radius, reach[a] / WIDEST)
        for j in range(i + 1, len(names)):
            apart = _angle(centres[i], centres[j])
            if apart > 0:
                radius = max(radius, (reach[a] + reach[names[j]] + gap) / apart)
    patches: Dict[str, Continent] = {}
    places: Dict[str, Place] = {}
    for index, name in enumerate(names):
        centre = centres[index]
        patches[name] = Continent(centre, reach[name] / radius)
        u, v = _across(centre)
        cells = hex_cells(len(seats[name]))
        for member, cell in seats[name].items():
            x, y = cells[cell]
            far = math.hypot(x, y) * pitch / radius
            bearing = math.atan2(y, x)
            along = tuple(math.cos(bearing) * u[k] + math.sin(bearing) * v[k] for k in range(3))
            out = radius + shell_of.get(member, 0) * step
            point = tuple(
                out * (math.cos(far) * centre[k] + math.sin(far) * along[k]) for k in range(3)
            )
            places[member] = Place(name, cell, point, inward_turn(point))
    return radius, patches, places
