"""NACA four-digit sections: the published equations, and the outline drawn from them.

A section stands on a chord of length one, its leading edge at the origin and its trailing
edge at ``(1, 0)``, y up. Its digits are its camber ``m`` and where along the chord the
camber is greatest ``p``, and its thickness ``t``, each a fraction of the chord: NACA 2412
is ``m = 0.02``, ``p = 0.4``, ``t = 0.12``. The equations are those of Jacobs, Ward and
Pinkerton, *The characteristics of 78 related airfoil sections from tests in the
variable-density wind tunnel*, NACA Report 460 (1933):

    y_t = 5 t (0.2969 sqrt(x) - 0.1260 x - 0.3516 x^2 + 0.2843 x^3 - 0.1015 x^4)
    y_c = m / p^2 (2 p x - x^2)                        ahead of p
    y_c = m / (1 - p)^2 (1 - 2 p + 2 p x - x^2)        behind it

and the thickness is laid off square to the camber line, at ``theta = atan(dy_c / dx)``:
``(x - y_t sin theta, y_c + y_t cos theta)`` above, the other way below.

As published the trailing edge stands about a hundredth of ``t`` each side of the camber line, not
at a point. ``closed`` swaps the last coefficient for -0.1036, which brings it to one.

``tests/test_airfoils.py`` holds these to the published ordinates.
"""

from __future__ import annotations

import math
import re
from typing import List, Tuple

Point = Tuple[float, float]

# The thickness equation's coefficients, of sqrt(x), x, x^2, x^3 and x^4.
THICKNESS = (0.2969, -0.1260, -0.3516, 0.2843, -0.1015)
CLOSED = -0.1036

DIGITS = re.compile(r"(?:NACA\s*)?(\d)(\d)(\d\d)", re.I)


def digits(name: str) -> Tuple[float, float, float]:
    """``(m, p, t)`` of a four-digit designation, as fractions of the chord: ``2412`` or
    ``NACA 2412``. ValueError for anything else, a section with no thickness, or a
    camber with nowhere to be greatest (``2012``)."""
    found = DIGITS.fullmatch(name.strip())
    if not found:
        raise ValueError(f"{name!r} is not four digits, as NACA 2412 is")
    m, p, t = int(found[1]) / 100, int(found[2]) / 10, int(found[3]) / 100
    if t == 0:
        raise ValueError(f"{name!r} has no thickness")
    if (m == 0) != (p == 0):
        raise ValueError(f"{name!r}: a camber and where it is greatest are both 0 or neither")
    return m, p, t


def half_thickness(x: float, t: float, closed: bool = False) -> float:
    """``y_t``: how far each surface stands from the camber line at ``x``."""
    a, b, c, d, e = THICKNESS
    e = CLOSED if closed else e
    return 5 * t * (a * math.sqrt(x) + x * (b + x * (c + x * (d + x * e))))


def camber_line(x: float, m: float, p: float) -> Point:
    """``(y_c, dy_c / dx)`` at ``x``."""
    if m == 0:
        return 0.0, 0.0
    if x < p:
        return m / p**2 * (2 * p * x - x * x), 2 * m / p**2 * (p - x)
    k = m / (1 - p) ** 2
    return k * (1 - 2 * p + 2 * p * x - x * x), 2 * k * (p - x)


def surfaces(x: float, m: float, p: float, t: float, closed: bool = False) -> Tuple[Point, Point]:
    """The upper and the lower surface's points laid off from the camber line at ``x``."""
    y_t = half_thickness(x, t, closed)
    y_c, slope = camber_line(x, m, p)
    theta = math.atan(slope)
    dx, dy = y_t * math.sin(theta), y_t * math.cos(theta)
    return (x - dx, y_c + dy), (x + dx, y_c - dy)


def stations(points: int) -> List[float]:
    """``points + 1`` places along the chord, close together at both edges, where the
    section bends most: equal steps round a half circle on the chord."""
    return [(1 - math.cos(math.pi * i / points)) / 2 for i in range(points + 1)]


def outline(m: float, p: float, t: float, points: int, closed: bool = False) -> List[Point]:
    """The section as a polygon, anticlockwise: over the top from the trailing edge to the
    leading edge, and back underneath. ``2 points + 1`` corners, one fewer when ``closed``,
    whose two surfaces end on one."""
    pairs = [surfaces(x, m, p, t, closed) for x in stations(points)]
    upper = [pair[0] for pair in reversed(pairs)]
    lower = [pair[1] for pair in pairs[1:]]
    return upper + (lower[:-1] if closed else lower)


def designation(m: float, p: float, t: float) -> str:
    """The four digits of a section, or its fractions where they are no whole digits."""
    whole = (m * 100, p * 10 if m else 0.0, t * 100)
    if all(abs(v - round(v)) < 1e-9 for v in whole):
        return "NACA {}{}{:02d}".format(*(round(v) for v in whole))
    return f"{m * 100:g} % camber at {p * 100:g} %, {t * 100:g} % thick"


__all__ = [
    "camber_line",
    "designation",
    "digits",
    "half_thickness",
    "outline",
    "stations",
    "surfaces",
]
