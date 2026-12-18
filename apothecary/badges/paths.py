"""A path: the shapes an SVG path's data draws, as closed lines for a mark.

A path's data is SVG's ``d``: ``M 0 0 L 10 0 L 5 8 Z`` and the rest of its commands,
absolute or relative (``M L H V C S Q T A Z``). Each subpath is a closed line, its curves
drawn as short straight pieces. What is inside them is said by SVG's own ``nonzero``
rule, a font's, so a subpath drawn the other way round inside another is a hole in it.

An SVG file is read for every ``d`` it holds, in order (``of_svg``), each path's data one
after the other. Its transforms, strokes and fills are not read: a path is its outline.

SVG's Y runs down the page and a plate's Y up, so a path is turned over as it is read.
``lines`` stands it about its own middle and scales it so its wider side is ``size``.
"""

from __future__ import annotations

import math
import re
from typing import List, Tuple

Point = Tuple[float, float]

# Straight pieces a curve or an arc is drawn in.
PIECES = 24
# How many numbers each command takes.
TAKES = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
_TOKEN = re.compile(r"[MLHVCSQTAZmlhvcsqtaz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_D = re.compile(r"""\sd\s*=\s*(["'])(.*?)\1""", re.S)


def _arc(start: Point, rx: float, ry: float, phi: float, large: bool, sweep: bool, end: Point):
    """An elliptical arc as SVG draws it, its points after ``start``."""
    if rx == 0 or ry == 0 or start == end:
        return [end]
    rx, ry = abs(rx), abs(ry)
    cos, sin = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    dx, dy = (start[0] - end[0]) / 2, (start[1] - end[1]) / 2
    x1, y1 = cos * dx + sin * dy, -sin * dx + cos * dy
    grow = (x1 * x1) / (rx * rx) + (y1 * y1) / (ry * ry)
    if grow > 1:
        rx, ry = rx * math.sqrt(grow), ry * math.sqrt(grow)
    top = rx * rx * ry * ry - rx * rx * y1 * y1 - ry * ry * x1 * x1
    root = math.sqrt(max(0.0, top / (rx * rx * y1 * y1 + ry * ry * x1 * x1)))
    if large == sweep:
        root = -root
    cx1, cy1 = root * rx * y1 / ry, -root * ry * x1 / rx
    cx = cos * cx1 - sin * cy1 + (start[0] + end[0]) / 2
    cy = sin * cx1 + cos * cy1 + (start[1] + end[1]) / 2

    def angle(ux, uy, vx, vy):
        a = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
        return a

    a0 = angle(1, 0, (x1 - cx1) / rx, (y1 - cy1) / ry)
    da = angle((x1 - cx1) / rx, (y1 - cy1) / ry, (-x1 - cx1) / rx, (-y1 - cy1) / ry)
    if not sweep and da > 0:
        da -= 2 * math.pi
    elif sweep and da < 0:
        da += 2 * math.pi
    out = []
    for k in range(1, PIECES + 1):
        t = a0 + da * k / PIECES
        x, y = rx * math.cos(t), ry * math.sin(t)
        out.append((cos * x - sin * y + cx, sin * x + cos * y + cy))
    out[-1] = end
    return out


def _bezier(points: List[Point]) -> List[Point]:
    """A Bézier curve's points after its first, of any degree."""
    out = []
    for k in range(1, PIECES + 1):
        t = k / PIECES
        level = list(points)
        while len(level) > 1:
            level = [
                (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                for a, b in zip(level, level[1:], strict=False)
            ]
        out.append(level[0])
    return out


def subpaths(d: str) -> List[List[Point]]:
    """The closed lines ``d`` draws, as the page reads them: Y down. A subpath left open
    is closed. ValueError, in words, for data that is no path."""
    tokens = _TOKEN.findall(d)
    if not tokens or not tokens[0].isalpha() or tokens[0].upper() != "M":
        raise ValueError("a path's data begins with M, as M 0 0 L 10 0 L 5 8 Z")
    found: List[List[Point]] = []
    line: List[Point] = []
    at: Point = (0.0, 0.0)
    begun: Point = (0.0, 0.0)
    last_control: Point = at
    last = ""
    i = 0

    def close() -> None:
        nonlocal line
        if len(line) > 2:
            found.append(line)
        line = []

    command = ""
    while i < len(tokens):
        if tokens[i].isalpha():
            command = tokens[i]
            i += 1
            if command in "Zz":
                close()
                at = begun
                last = "Z"
                continue
        elif not command:
            raise ValueError(f"{tokens[i]!r} comes before any command")
        upper = command.upper()
        count = TAKES[upper]
        numbers = tokens[i : i + count]
        if len(numbers) < count or any(n.isalpha() for n in numbers):
            raise ValueError(f"{command} takes {count} numbers")
        i += count
        n = [float(v) for v in numbers]
        rel = command.islower()
        ox, oy = at if rel else (0.0, 0.0)
        if upper == "M":
            close()
            at = (ox + n[0], oy + n[1])
            begun = at
            line = [at]
            command = "l" if rel else "L"  # numbers after a move are lines
        elif upper in "LHV":
            if upper == "L":
                at = (ox + n[0], oy + n[1])
            elif upper == "H":
                at = ((at[0] if rel else 0.0) + n[0], at[1])
            else:
                at = (at[0], (at[1] if rel else 0.0) + n[0])
            line.append(at)
        elif upper in "CS":
            if upper == "C":
                c1 = (ox + n[0], oy + n[1])
                c2, end = (ox + n[2], oy + n[3]), (ox + n[4], oy + n[5])
            else:
                c1 = (2 * at[0] - last_control[0], 2 * at[1] - last_control[1]) if last in "CS" else at
                c2, end = (ox + n[0], oy + n[1]), (ox + n[2], oy + n[3])
            line.extend(_bezier([at, c1, c2, end]))
            last_control, at = c2, end
        elif upper in "QT":
            if upper == "Q":
                c1, end = (ox + n[0], oy + n[1]), (ox + n[2], oy + n[3])
            else:
                c1 = (2 * at[0] - last_control[0], 2 * at[1] - last_control[1]) if last in "QT" else at
                end = (ox + n[0], oy + n[1])
            line.extend(_bezier([at, c1, end]))
            last_control, at = c1, end
        else:  # A
            end = (ox + n[5], oy + n[6])
            line.extend(_arc(at, n[0], n[1], n[2], bool(n[3]), bool(n[4]), end))
            at = end
        if upper not in "CSQT":
            last_control = at
        last = upper
    close()
    if not found:
        raise ValueError("the path draws no closed shape: three points at least, as M 0 0 L 10 0 L 5 8 Z")
    return found


def lines(d: str, size: float) -> List[List[Point]]:
    """The path's closed lines about its own middle, Y up, its wider side ``size``."""
    drawn = subpaths(d)
    xs = [x for line in drawn for x, _ in line]
    ys = [y for line in drawn for _, y in line]
    wide, high = max(xs) - min(xs), max(ys) - min(ys)
    if max(wide, high) <= 0:
        raise ValueError("the path draws nothing with any size")
    scale = size / max(wide, high)
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    return [[((x - mx) * scale, (my - y) * scale) for x, y in line] for line in drawn]


def of_svg(text: str) -> str:
    """Every path's data an SVG file holds, one after the other. ValueError for none."""
    found = [d.strip() for _, d in _D.findall(text) if d.strip()]
    if not found:
        raise ValueError("the file holds no path with data (d=\"M ...\")")
    return " ".join(found)
