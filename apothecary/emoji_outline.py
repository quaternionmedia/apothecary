"""An emoji as its outline: the closed lines round each of its shapes, in millimetres.

The shapes are read from Noto Emoji, the monochrome font copied in under
``apothecary/fonts/noto-emoji`` (its README says where from, and its licence). OpenSCAD's
own ``text()`` is not used: on a machine that also has a colour emoji font it is given
that one, which has no outlines, and draws nothing. Read here, an emoji draws the same
on every machine, and the same lines are what the router follows to cut it.

One emoji is one character of the font: 😀, 🤖, 🚀, ❤. A sequence that joins several, a
flag or a family, is refused, since the font builds those by rules this does not run.

``contours`` gives every closed line of the emoji, scaled so the emoji is ``across`` wide
or high, whichever is more, and centred on (0, 0), Y up. What they enclose is said by the
font's rule, which ``apothecary/badges/ink.py`` joins them by: a point is ink where the
lines wind round it a number of times that is not nought (``winds``).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List, Tuple

FONT = Path(__file__).parent / "fonts" / "noto-emoji" / "NotoEmoji[wght].ttf"
# The font, as its characters are asked for (``apothecary/characters.py``).
NAME = "Noto Emoji"
# Asks for the emoji's picture over its text form; the font needs neither.
VARIATION_SELECTORS = ("︎", "️")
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


def every() -> List[str]:
    """Every emoji the font draws, in the order of their code points."""
    return [chr(code) for code in sorted(_font().getBestCmap()) if code >= 0x2000 and _drawn(code)]


@lru_cache(maxsize=256)
def _drawn(code: int) -> Tuple[Tuple[Point, ...], ...]:
    """The glyph's closed lines in the font's own units, curves in straight pieces."""
    from apothecary.badges.outline import glyph_lines

    font = _font()
    return glyph_lines(font, font.getBestCmap()[code])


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


def winds(text: str, across: float, point: Point) -> int:
    """How many times the emoji's lines wind round ``point``: the font's own count."""
    turns = 0
    x, y = point
    for line in contours(text, across):
        for (x0, y0), (x1, y1) in zip(line, line[1:], strict=False):
            if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                turns += 1 if y1 > y0 else -1
    return turns
