"""The NACA four-digit equations against published ordinates.

The tables are the UIUC airfoil coordinates database's (m-selig.ae.illinois.edu/ads):
``naca2412.dat`` and ``naca4412.dat``, the ordinates of the NACA's own reports at their
stations, to four places; and ``n0012.dat``, a computed 0012, to seven.
"""

from __future__ import annotations

import math

import pytest

from apothecary.projects import airfoils

# x and the half thickness, as fractions of the chord.
N0012 = [
    (0.0005839, 0.0042603),
    (0.0052468, 0.0125011),
    (0.0369127, 0.0311559),
    (0.1101628, 0.0484567),
    (0.3003177, 0.0600172),
    (0.5120819, 0.0521620),
    (0.7429917, 0.0323294),
    (0.9045085, 0.0139143),
    (1.0, 0.00126),
]

# x, and the upper and the lower surface there, as hundredths of the chord.
N2412 = [
    (1.25, 2.15, -1.65),
    (2.5, 2.99, -2.27),
    (5, 4.13, -3.01),
    (7.5, 4.96, -3.46),
    (10, 5.63, -3.75),
    (15, 6.61, -4.10),
    (20, 7.26, -4.23),
    (25, 7.67, -4.22),
    (30, 7.88, -4.12),
    (40, 7.80, -3.80),
    (50, 7.24, -3.34),
    (60, 6.36, -2.76),
    (70, 5.18, -2.14),
    (80, 3.75, -1.50),
    (90, 2.08, -0.82),
    (95, 1.14, -0.48),
]
N4412 = [
    (1.25, 2.44, -1.43),
    (2.5, 3.39, -1.95),
    (5, 4.73, -2.49),
    (7.5, 5.76, -2.74),
    (10, 6.59, -2.86),
    (15, 7.89, -2.88),
    (20, 8.80, -2.74),
    (25, 9.41, -2.50),
    (30, 9.76, -2.26),
    (40, 9.80, -1.80),
    (50, 9.19, -1.40),
    (60, 8.14, -1.00),
    (70, 6.69, -0.65),
    (80, 4.89, -0.39),
    (90, 2.71, -0.22),
    (95, 1.47, -0.16),
]
# How far the hand-worked tables stand from their own equations, in hundredths of the chord.
TABLE = 0.03


def _height(points, x):
    """A surface's height at ``x``, between the two points either side of it."""
    points = sorted(points)
    for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    raise AssertionError(f"nothing at {x}")


@pytest.mark.parametrize("x, y", N0012)
def test_the_thickness_is_the_published_one(x, y):
    assert airfoils.half_thickness(x, 0.12) == pytest.approx(y, abs=1e-6)


@pytest.mark.parametrize("name, table", [("2412", N2412), ("4412", N4412)])
def test_a_cambered_sections_surfaces_are_the_published_ones(name, table):
    pairs = [airfoils.surfaces(x, *airfoils.digits(name)) for x in airfoils.stations(400)]
    for x, upper, lower in table:
        assert 100 * _height([q[0] for q in pairs], x / 100) == pytest.approx(upper, abs=TABLE), x
        assert 100 * _height([q[1] for q in pairs], x / 100) == pytest.approx(lower, abs=TABLE), x


def test_the_camber_line_is_greatest_where_its_digit_says_and_is_smooth_there():
    m, p, _ = airfoils.digits("4412")
    assert airfoils.camber_line(p, m, p) == pytest.approx((0.04, 0.0))
    assert airfoils.camber_line(p - 1e-9, m, p) == pytest.approx((0.04, 0.0), abs=1e-7)
    assert airfoils.camber_line(0, m, p)[0] == 0
    assert airfoils.camber_line(1, m, p)[0] == pytest.approx(0)


def test_the_published_trailing_edge_is_open_and_the_closed_one_a_point():
    m, p, t = airfoils.digits("2412")
    assert airfoils.half_thickness(1, t) == pytest.approx(0.00126)
    assert airfoils.half_thickness(1, t, closed=True) == pytest.approx(0, abs=1e-12)
    opened, closed = airfoils.outline(m, p, t, 20), airfoils.outline(m, p, t, 20, closed=True)
    assert (len(opened), len(closed)) == (41, 40)
    assert opened[0] != pytest.approx(opened[-1])
    assert closed[0] == pytest.approx((1, 0))
    assert min(math.dist(a, b) for a, b in zip(closed, closed[1:] + closed[:1], strict=True)) > 1e-4


def test_an_outline_runs_anticlockwise_from_the_trailing_edge_over_the_top():
    q = airfoils.outline(0.02, 0.4, 0.12, 30)
    twice = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, q[1:] + q[:1], strict=True))
    assert twice > 0
    assert q[30] == pytest.approx((0, 0)) and q[15][1] > 0 > q[45][1]


@pytest.mark.parametrize("name", ["2412", "NACA 2412", "naca2412"])
def test_a_designation_reads_as_its_digits(name):
    assert airfoils.digits(name) == (0.02, 0.4, 0.12)
    assert airfoils.designation(*airfoils.digits(name)) == "NACA 2412"


def test_digits_keep_their_leading_noughts():
    """0020 is a section 20 % thick, and not the number 20."""
    assert airfoils.digits("0020") == (0.0, 0.0, 0.2)
    assert airfoils.designation(0, 0.4, 0.06) == "NACA 0006"
    assert airfoils.designation(0.025, 0.4, 0.12).startswith("2.5 % camber")


@pytest.mark.parametrize("name", ["20", "23012", "2400", "2012", "0412", "24x2", ""])
def test_what_is_no_four_digit_section_is_refused(name):
    with pytest.raises(ValueError):
        airfoils.digits(name)
