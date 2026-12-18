"""A word as ink: its letters read from a font's outlines, in millimetres.

The fonts are the Liberation fonts copied in under ``apothecary/fonts/liberation`` (its
README says where from, and their licence). ``FONTS`` names each as fontconfig does,
which is how a badge kept before named the font OpenSCAD's own ``text()`` drew it in.
Read here, a word is the same lines on every machine, its size is known before anything
renders, and its edges are lines a router could follow.

A word is laid out as OpenSCAD lays one out, so a word kept from before is drawn where
it was: letters ``size`` high by OpenSCAD's measure, which makes the font's em
``EM`` times ``size``; each letter the font's own advance from the last, closer or
farther for the pairs the font kerns; the word centred across on its advances, and up
and down on its ink.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Dict, List, NamedTuple, Tuple

from .ink import Ink
from .outline import glyph_lines

FOLDER = Path(__file__).parent.parent / "fonts" / "liberation"
# Each font a word is drawn in, as fontconfig names it, and its file.
FILES: Dict[str, str] = {
    "Liberation Sans:style=Bold": "LiberationSans-Bold.ttf",
    "Liberation Sans": "LiberationSans-Regular.ttf",
    "Liberation Serif:style=Bold": "LiberationSerif-Bold.ttf",
    "Liberation Serif:style=Italic": "LiberationSerif-Italic.ttf",
    "Liberation Mono:style=Bold": "LiberationMono-Bold.ttf",
}
FONTS = tuple(FILES)
# The font's em, as a multiple of a word's size: OpenSCAD's text() sets a size in points
# at 100 to the inch, and a point is a 72nd of one.
EM = 100 / 72


class Letter(NamedTuple):
    """One character of a word: what it is, its ink where it stands in the word, and
    whether the font draws it at all."""

    character: str
    ink: Ink
    drawn: bool


@lru_cache(maxsize=None)
def _font(name: str):
    from fontTools.ttLib import TTFont

    if name not in FILES:
        raise ValueError(f"{name!r} is no font a word is drawn in: {', '.join(FONTS)}")
    return TTFont(str(FOLDER / FILES[name]))


def drawn(name: str) -> List[str]:
    """Every character the font ``name`` has a shape for, in the order of their code
    points."""
    return [chr(code) for code in sorted(_font(name).getBestCmap())]


@lru_cache(maxsize=None)
def _kerned(name: str) -> Dict[Tuple[str, str], int]:
    """The pairs of glyphs the font draws closer or farther, and by how much, in its
    units: its ``kern`` table. Empty for a font with none (the Mono)."""
    font = _font(name)
    pairs: Dict[Tuple[str, str], int] = {}
    if "kern" in font:
        for table in font["kern"].kernTables:
            pairs.update(getattr(table, "kernTable", {}))
    return pairs


@lru_cache(maxsize=4096)
def _glyph(name: str, glyph: str):
    return glyph_lines(_font(name), glyph)


def letters(text: str, font: str, size: float) -> List[Letter]:
    """Each character of ``text`` in ``font``, its ink where it stands: the word about
    (0, 0), Y up. A character the font has no glyph for takes no room and has no ink,
    and says so (``drawn`` False). A space is drawn: it is room, and no ink."""
    face = _font(font)
    names = face.getBestCmap()
    advances = face["hmtx"].metrics
    scale = size * EM / face["head"].unitsPerEm
    placed: List[Tuple[str, str, float]] = []  # the character, its glyph, where it begins
    pen = 0.0
    before = None
    for character in text:
        glyph = names.get(ord(character))
        if glyph is None:
            placed.append((character, "", pen))
            continue
        if before is not None:
            pen += _kerned(font).get((before, glyph), 0)
        placed.append((character, glyph, pen))
        pen += advances[glyph][0]
        before = glyph
    lines = [(g, x, _glyph(font, g) if g else ()) for _, g, x in placed]
    ys = [y for _, _, glyph in lines for line in glyph for _, y in line]
    # Centred across on the advances, and up and down on the ink.
    dx = -pen / 2
    dy = -(max(ys) + min(ys)) / 2 if ys else 0.0
    out: List[Letter] = []
    for (character, glyph, x), (_, _, drawn) in zip(placed, lines, strict=True):
        ink = Ink(
            [[((px + x + dx) * scale, (py + dy) * scale) for px, py in line] for line in drawn]
        )
        out.append(Letter(character=character, ink=ink, drawn=bool(glyph)))
    return out


def ink(text: str, font: str, size: float) -> Ink:
    """The whole word's ink, about (0, 0)."""
    return Ink([line for letter in letters(text, font, size) for line in letter.ink.lines])
