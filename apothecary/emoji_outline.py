"""An emoji as its outline: the closed lines round each of its shapes, in millimetres.

The shapes are read from Noto Emoji, the monochrome font copied in under
``apothecary/fonts/noto-emoji`` (its README says where from, and its licence). OpenSCAD's
own ``text()`` is not used: on a machine that also has a colour emoji font it is given
that one, which has no outlines, and draws nothing. Read here, an emoji draws the same
on every machine, and the same lines are what the router follows to cut it.

One emoji is one character of the font: 😀, 🤖, 🚀, ❤. A sequence that joins several, a
flag or a family, is refused, since the font builds those by rules this does not run.

``contours`` gives every closed line of the emoji, scaled so the emoji is ``across`` wide
or high, whichever is more, and centred on (0, 0), Y up. ``Filled`` sorts them for a
shape to be filled as the font fills it, by which way round each line is drawn.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List, Tuple

FONT = Path(__file__).parent / "fonts" / "noto-emoji" / "NotoEmoji[wght].ttf"
# Asks for the emoji's picture over its text form; the font needs neither.
VARIATION_SELECTORS = ("︎", "️")
# Straight pieces a curve is drawn in.
PIECES = 6

Point = Tuple[float, float]


class NoSuchEmoji(ValueError):
    """What is no one emoji of the font, and why."""


@lru_cache(maxsize=1)
def _font():
    from fontTools.ttLib import TTFont

    return TTFont(str(FONT))


def one(text: str) -> int:
    """The code point of the one emoji ``text`` is; NoSuchEmoji, in words, where it is
    none, several, or one the font does not draw."""
    bare = "".join(c for c in (text or "").strip() if c not in VARIATION_SELECTORS)
    if not bare:
        raise NoSuchEmoji("no emoji is given: one emoji, as 🤖")
    if len(bare) > 1:
        raise NoSuchEmoji(
            f"{text!r} is {len(bare)} characters: one emoji, and not a flag, a family or "
            "another joined from several"
        )
    code = ord(bare)
    if code < 0x2000 or code not in _font().getBestCmap() or not _drawn(code):
        raise NoSuchEmoji(f"{text!r} is no emoji Noto Emoji draws")
    return code


@lru_cache(maxsize=256)
def _drawn(code: int) -> Tuple[Tuple[Point, ...], ...]:
    """The glyph's closed lines in the font's own units, curves in straight pieces."""
    from fontTools.pens.basePen import BasePen

    font = _font()
    glyphs = font.getGlyphSet()

    class Lines(BasePen):
        def __init__(self):
            super().__init__(glyphs)
            self.done: List[List[Point]] = []
            self.line: List[Point] = []

        def _moveTo(self, pt):
            self.line = [pt]

        def _lineTo(self, pt):
            self.line.append(pt)

        def _curveToOne(self, b, c, d):
            a = self.line[-1]
            for k in range(1, PIECES + 1):
                t = k / PIECES
                u = 1 - t
                self.line.append(
                    (
                        u**3 * a[0] + 3 * u * u * t * b[0] + 3 * u * t * t * c[0] + t**3 * d[0],
                        u**3 * a[1] + 3 * u * u * t * b[1] + 3 * u * t * t * c[1] + t**3 * d[1],
                    )
                )

        def _closePath(self):
            if len(self.line) > 2:
                self.done.append(self.line)
            self.line = []

        _endPath = _closePath

    pen = Lines()
    glyphs[font.getBestCmap()[code]].draw(pen)
    return tuple(tuple(line) for line in pen.done)


def contours(text: str, across: float) -> List[List[Point]]:
    """Every closed line of the emoji ``text``, each ending where it began: the emoji
    ``across`` mm wide or high, whichever is more, centred on (0, 0), Y up."""
    lines = _drawn(one(text))
    if not lines:
        raise NoSuchEmoji(f"{text!r} has no shape in Noto Emoji")
    xs = [x for line in lines for x, _ in line]
    ys = [y for line in lines for _, y in line]
    scale = across / max(max(xs) - min(xs), max(ys) - min(ys))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    out: List[List[Point]] = []
    for line in lines:
        points = [(round((x - cx) * scale, 3), round((y - cy) * scale, 3)) for x, y in line]
        # Points closer than a five-hundredth of the emoji are one point: a curve's
        # pieces brought together, and detail finer than anything draws or cuts.
        least = (across / 500) ** 2
        kept = [points[0]]
        for point in points[1:]:
            if (point[0] - kept[-1][0]) ** 2 + (point[1] - kept[-1][1]) ** 2 > least:
                kept.append(point)
        if kept[0] != kept[-1]:
            kept.append(kept[0])
        if len(kept) > 3:
            out.append(kept)
    return out


def _signed(line: List[Point]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(line, line[1:], strict=False)) / 2


def _inside(point: Point, line: List[Point]) -> bool:
    """Whether ``point`` lies within the closed ``line``, by the crossings of a ray."""
    x, y = point
    within = False
    for (x0, y0), (x1, y1) in zip(line, line[1:], strict=False):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            within = not within
    return within


def _beside(line: List[Point]) -> List[Point]:
    """Points a hair to each side of the closed ``line``, off the middle of each edge."""
    out: List[Point] = []
    for (x0, y0), (x1, y1) in zip(line, line[1:], strict=False):
        length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        if length < 0.01:
            continue
        hair = min(0.02, length / 4)
        nx, ny = -(y1 - y0) / length * hair, (x1 - x0) / length * hair
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        out += [(mx + nx, my + ny), (mx - nx, my - ny)]
    return out


def _box(line: List[Point]) -> Tuple[float, float, float, float]:
    xs, ys = [x for x, _ in line], [y for _, y in line]
    return min(xs), min(ys), max(xs), max(ys)


def _together(boxes: List[Tuple[float, float, float, float]], deep: int) -> List[List[int]]:
    """Every ``deep`` of the lines whose boxes all overlap one another, by their
    places in ``boxes``: the lines that could all lie over one point."""

    def overlap(i: int, j: int) -> bool:
        a, b = boxes[i], boxes[j]
        return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

    found: List[List[int]] = []

    def grow(chosen: List[int], start: int) -> None:
        if len(chosen) == deep:
            found.append(list(chosen))
            return
        for k in range(start, len(boxes)):
            if all(overlap(k, c) for c in chosen):
                grow([*chosen, k], k + 1)

    grow([], 0)
    return found


# The deepest the lines one way round and the lines the other way may both lie over a
# point and the emoji still be drawn as a shape.
DEEPEST = 5


class Filled:
    """An emoji for a shape to be filled, as the font fills it.

    The font's rule is that a point is ink where its lines wind round it a number of
    times that is not nought: more lines one way round it than the other. ``one_way``
    and ``other_way`` are the lines of each way. ``layers`` says it without counting,
    for a program that only joins and cuts shapes: for each depth k from 1, the sets of
    k lines one way that could all lie over a point, and the sets of k the other way.
    Ink is, for any k, where some set of one way all cover the point and no set of the
    other way does."""

    def __init__(self, text: str, across: float):
        lines = contours(text, across)
        self.one_way = [line[:-1] for line in lines if _signed(line) > 0]
        self.other_way = [line[:-1] for line in lines if _signed(line) <= 0]
        a = [line for line in lines if _signed(line) > 0]
        b = [line for line in lines if _signed(line) <= 0]
        # How deep both ways lie over one point at once, read beside every edge, where
        # the count changes: one more than that is how many layers say all of it.
        both = 0
        for line in lines:
            for point in _beside(line):
                both = max(
                    both,
                    min(sum(_inside(point, x) for x in a), sum(_inside(point, x) for x in b)),
                )
        if both + 1 > DEEPEST:
            raise NoSuchEmoji(
                f"{text!r} is drawn {both + 1} lines deep, past the {DEEPEST} a shape is "
                "filled from: it is cut as its edges, and not printed"
            )
        boxes_a, boxes_b = [_box(x) for x in a], [_box(x) for x in b]
        self.layers = [(_together(boxes_a, k), _together(boxes_b, k)) for k in range(1, both + 2)]

    def ink(self, point: Point) -> bool:
        """Whether ``point`` is ink, read from the layers as a drawing program would."""
        a = [[*line, line[0]] for line in self.one_way]
        b = [[*line, line[0]] for line in self.other_way]
        for sets_a, sets_b in self.layers:
            in_a = any(all(_inside(point, a[i]) for i in group) for group in sets_a)
            in_b = any(all(_inside(point, b[i]) for i in group) for group in sets_b)
            if in_a != in_b:
                return True
        return False


def winds(text: str, across: float, point: Point) -> int:
    """How many times the emoji's lines wind round ``point``: the font's own count."""
    turns = 0
    x, y = point
    for line in contours(text, across):
        for (x0, y0), (x1, y1) in zip(line, line[1:], strict=False):
            if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                turns += 1 if y1 > y0 else -1
    return turns
