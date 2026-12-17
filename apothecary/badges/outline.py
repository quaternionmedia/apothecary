"""A font's glyph as its closed lines, in the font's own units.

A font draws a glyph as closed lines, straight and curved, and says what is inside them
by a rule (``apothecary/badges/ink.py``). Read here with fontTools, every curve comes out
in ``PIECES`` straight pieces, so an emoji's shapes and a word's letters are the same
thing from here on: points, in the order the font drew them.
"""

from __future__ import annotations

from typing import List, Tuple

# Straight pieces a curve is drawn in.
PIECES = 6

Point = Tuple[float, float]


def glyph_lines(font, name: str) -> Tuple[Tuple[Point, ...], ...]:
    """The closed lines of the glyph ``name`` of ``font`` (a fontTools ``TTFont``), in the
    font's units, each in the order and the way round the font draws it. A line of two
    points or fewer encloses nothing and is left out."""
    from fontTools.pens.basePen import BasePen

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
    glyphs[name].draw(pen)
    return tuple(tuple(line) for line in pen.done)
