"""The orbitals: composition depth, dense shells, a lattice over a sphere and an outward
turn."""

import math

import pytest

from apothecary.orbitals import (
    composition_depths,
    dense_shells,
    fibonacci_sphere,
    outward_turn,
    turn_matrix,
    turned,
)


def test_depth_zero_is_built_from_nothing_and_each_level_is_one_more_than_its_deepest():
    depths = composition_depths(
        {"screw": [], "bracket": ["screw"], "arm": ["bracket", "screw"], "rig": ["arm", "screw"]}
    )
    assert depths == {"screw": 0, "bracket": 1, "arm": 2, "rig": 3}


def test_a_child_that_is_not_a_name_given_is_dropped():
    assert composition_depths({"a": ["ghost"], "b": ["a"]}) == {"a": 0, "b": 1}


@pytest.mark.parametrize(
    "children",
    [
        {"a": ["a"]},
        {"a": ["b"], "b": ["a"]},
        {"a": ["b"], "b": ["c"], "c": ["a"], "d": ["a"]},
    ],
)
def test_a_cycle_terminates_and_gives_the_same_depths_every_time(children):
    first = composition_depths(children)
    assert set(first) == set(children)
    assert all(d >= 0 for d in first.values())
    assert composition_depths(dict(reversed(list(children.items())))) == first


def test_shells_are_dense_so_a_depth_nothing_has_leaves_no_empty_shell():
    shells = dense_shells({"a": 0, "b": 3, "c": 3, "d": 7})
    assert shells == {"a": 0, "b": 1, "c": 1, "d": 2}


def test_the_lattice_has_n_points_all_on_the_sphere():
    points = fibonacci_sphere(50, 7.0)
    assert len(points) == 50
    assert all(math.isclose(math.hypot(*p), 7.0) for p in points)
    assert fibonacci_sphere(0, 1.0) == []


@pytest.mark.parametrize(
    "point",
    [(1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1), (3, -4, 5), (-2, -2, -7), (0.1, 0.0, -9)],
)
def test_the_outward_turn_takes_up_along_the_ray(point):
    turn = outward_turn(point)
    up = turned(turn, (0, 0, 1))
    length = math.hypot(*point)
    for got, want in zip(up, (c / length for c in point), strict=True):
        assert got == pytest.approx(want, abs=1e-9)


def test_the_origin_turns_nothing_and_a_turn_is_a_rotation():
    assert outward_turn((0, 0, 0)) == (0.0, 0.0, 0.0)
    m = turn_matrix((20, 35, -70))
    for row in m:
        assert math.hypot(*row) == pytest.approx(1.0)
    det = (
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    )
    assert det == pytest.approx(1.0)


def test_a_turn_about_z_is_openscads():
    # rotate([0, 0, 90]) takes x to y
    assert turned((0, 0, 90), (1, 0, 0)) == pytest.approx((0, 1, 0), abs=1e-12)
    # rotate([90, 0, 0]) takes y to z
    assert turned((90, 0, 0), (0, 1, 0)) == pytest.approx((0, 0, 1), abs=1e-12)
