"""The inside of a sphere (apothecary/sphere.py): continents on a lattice round a viewer
at the middle, each member on a cell of its continent, joined members neighbours, depth
as distance, and every member turned to face the middle."""

from __future__ import annotations

import itertools
import math

import pytest

from apothecary.orbitals import fibonacci_sphere, turned
from apothecary.sphere import (
    FULLEST,
    GAP,
    LEAST_RADIUS,
    LEAST_SLOTS,
    PITCH,
    STEP,
    WIDEST,
    hex_cells,
    inward_turn,
    lay_out,
    seat,
    slots_for,
    slots_of,
)


def _angle(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True)) / (math.hypot(*a) * math.hypot(*b))
    return math.acos(max(-1.0, min(1.0, dot)))


def _world(count: int, each: int):
    return [(f"c{i:02d}", [f"c{i:02d}-m{j:02d}" for j in range(each)], None) for i in range(count)]


# --- the cells ---------------------------------------------------------------------------


def test_the_cells_are_a_hexagonal_lattice_nearest_the_middle_first():
    cells = hex_cells(19)
    assert cells[0] == (0.0, 0.0)
    far = [math.hypot(*cell) for cell in cells]
    assert far == sorted(far)
    assert far[1:7] == pytest.approx([1.0] * 6)
    assert len(set(cells)) == 19
    for a, b in itertools.combinations(cells, 2):
        assert math.dist(a, b) >= 1.0 - 1e-9


@pytest.mark.parametrize("count", [0, 1, 2, 7, 8, 20, 100])
def test_there_are_as_many_cells_as_asked_for(count):
    assert len(hex_cells(count)) == count


# --- who takes which ---------------------------------------------------------------------


def test_every_member_takes_a_cell_of_its_own_and_the_nearest_are_taken():
    seats = seat([f"m{i}" for i in range(11)])
    assert sorted(seats.values()) == list(range(11))


def test_a_capital_takes_the_middle_cell():
    seats = seat(["a", "b", "site-x", "c"], capital="site-x")
    assert seats["site-x"] == 0


def test_joined_members_take_neighbouring_cells():
    members = [f"m{i:02d}" for i in range(15)]
    joins = [("m03", "m11"), ("m07", "m01"), ("m07", "m09"), ("m07", "m14")]
    seats = seat(members, joins, capital="m00")
    cells = hex_cells(len(members))
    for a, b in joins:
        assert math.dist(cells[seats[a]], cells[seats[b]]) == pytest.approx(1.0)


def test_a_member_joined_to_six_has_all_six_beside_it():
    members = ["hub", *(f"m{i}" for i in range(6)), *(f"x{i}" for i in range(5))]
    seats = seat(members, [("hub", f"m{i}") for i in range(6)])
    cells = hex_cells(len(members))
    for i in range(6):
        assert math.dist(cells[seats["hub"]], cells[seats[f"m{i}"]]) == pytest.approx(1.0)


def test_a_join_to_a_name_that_is_no_member_seats_nothing():
    assert seat(["a", "b"], [("a", "elsewhere")]) == seat(["a", "b"])


def test_the_seats_are_the_same_whatever_order_the_members_and_joins_come_in():
    members = [f"m{i:02d}" for i in range(12)]
    joins = [("m03", "m11"), ("m07", "m01"), ("m07", "m09")]
    first = seat(members, joins)
    assert seat(reversed(members), [(b, a) for a, b in reversed(joins)]) == first


# --- the sphere --------------------------------------------------------------------------


def test_each_continents_centre_is_a_slot_of_the_lattice_and_no_two_share_one():
    _, patches, _ = lay_out(_world(9, 3))
    lattice = fibonacci_sphere(slots_for(9))
    centres = [patches[f"c{i:02d}"].centre for i in range(9)]
    assert all(centre in lattice for centre in centres)
    assert len(set(centres)) == 9


def test_the_lattice_has_room_to_spare_and_doubles_when_it_fills():
    assert slots_for(0) == slots_for(1) == slots_for(12) == LEAST_SLOTS
    assert slots_for(13) == 2 * LEAST_SLOTS
    assert slots_for(1000) >= 1000 / FULLEST
    for count in (1, 12, 13, 40):
        taken = slots_of(f"n{i}" for i in range(count))
        assert len(set(taken.values())) == count
        assert all(0 <= slot < slots_for(count) for slot in taken.values())


def test_a_continents_slot_is_its_names_whatever_order_the_names_come_in():
    names = [f"site:{n}" for n in ("garage", "theatre", "datum_core")] + ["kind:Things"]
    assert slots_of(reversed(names)) == slots_of(names)
    assert lay_out([(n, [f"{n}-m"], None) for n in reversed(names)]) == lay_out(
        [(n, [f"{n}-m"], None) for n in names]
    )


def test_a_continent_added_moves_none_but_one_whose_slot_it_takes():
    names = [f"c{i}" for i in range(10)]
    before = slots_of(names)
    for new in ("attic", "kind:Tools", "site:shed"):
        after = slots_of([*names, new])
        moved = [n for n in names if after[n] != before[n]]
        # Only a continent that lost its slot to the new one, or to one so moved.
        assert len(moved) <= 2, (new, moved)
        if moved:
            assert before[moved[0]] in {after[new], *(after[m] for m in moved)}
    assert sum(slots_of([*names, n])[names[0]] == before[names[0]] for n in "abcdefgh") >= 6


def test_no_two_continents_reaches_come_nearer_than_the_gap():
    world = [
        ("big", [f"b{i}" for i in range(40)], None),
        ("mid", [f"m{i}" for i in range(12)], None),
        *_world(6, 2),
    ]
    radius, patches, _ = lay_out(world)
    for a, b in itertools.combinations(patches.values(), 2):
        clear = (_angle(a.centre, b.centre) - a.angle - b.angle) * radius
        assert clear >= GAP - 1e-6


def test_no_continent_is_wider_than_the_widest_and_one_alone_is_still_ahead():
    radius, patches, _ = lay_out([("only", [f"m{i}" for i in range(60)], None)])
    assert patches["only"].angle <= WIDEST + 1e-9
    radius, patches, _ = lay_out([("only", ["m"], None)])
    assert radius == pytest.approx(LEAST_RADIUS * PITCH)


def test_a_member_stands_within_its_continents_patch():
    world = _world(7, 9)
    _, patches, places = lay_out(world)
    for name, members, _ in world:
        for member in members:
            assert places[member].continent == name
            assert _angle(places[member].point, patches[name].centre) < patches[name].angle


def test_a_cell_beside_the_middle_one_is_a_pitch_from_it_round_the_sphere():
    radius, _, places = lay_out([("c", ["a", "b"], "a")])
    assert places["a"].cell == 0 and places["b"].cell == 1
    assert _angle(places["a"].point, places["b"].point) * radius == pytest.approx(PITCH)


def test_depth_is_distance_each_shell_a_step_farther_along_its_own_ray():
    world = [("c", ["a", "b", "d"], None)]
    radius, _, flat = lay_out(world)
    _, _, deep = lay_out(world, shell_of={"a": 0, "b": 1, "d": 3})
    for name, shell in (("a", 0), ("b", 1), ("d", 3)):
        assert math.hypot(*deep[name].point) == pytest.approx(radius + shell * STEP)
        assert _angle(deep[name].point, flat[name].point) == pytest.approx(0.0, abs=1e-7)


def test_no_two_members_stand_nearer_than_a_pitch_allows():
    world = _world(8, 12)
    radius, _, places = lay_out(world)
    for a, b in itertools.combinations(places.values(), 2):
        # A chord is shorter than its arc, by little at this size.
        assert math.dist(a.point, b.point) > 0.95 * PITCH


@pytest.mark.parametrize("point", [(1, 0, 0), (0, 0, 1), (0, 0, -1), (3, -4, 5), (-2, -2, -7)])
def test_the_inward_turn_takes_up_along_the_ray_to_the_middle(point):
    up = turned(inward_turn(point), (0, 0, 1))
    length = math.hypot(*point)
    for got, want in zip(up, (-c / length for c in point), strict=True):
        assert got == pytest.approx(want, abs=1e-9)


def test_every_member_faces_the_middle():
    _, _, places = lay_out(_world(5, 4), shell_of={"c00-m01": 2})
    for place in places.values():
        up = turned(place.turn, (0, 0, 1))
        length = math.hypot(*place.point)
        assert sum(u * -p / length for u, p in zip(up, place.point, strict=True)) == pytest.approx(
            1.0
        )


def test_the_layout_is_the_same_each_time_and_whatever_order_the_members_come_in():
    world = _world(6, 5)
    joins = [("c00-m00", "c00-m03"), ("c02-m01", "c02-m04")]
    first = lay_out(world, joins)
    again = lay_out([(n, list(reversed(m)), c) for n, m, c in world], list(reversed(joins)))
    assert again == first


def test_a_join_across_two_continents_seats_neither():
    world = _world(2, 4)
    assert lay_out(world, [("c00-m00", "c01-m00")]) == lay_out(world)
