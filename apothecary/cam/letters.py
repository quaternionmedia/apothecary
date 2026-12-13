"""An alphabet of single strokes: each letter the lines a tool's centre follows, so a word
is cut with one end mill, as a font's outlines are not.

Drawn here, for this repository, MIT: capitals A to Z, the digits and a little
punctuation, each on a grid ``WIDTH`` wide and ``HEIGHT`` high, its baseline at 0. A
small letter is cut as its capital. A line of one point is a dot, a plunge. Plain by
design: every stroke straight, nothing a tool's width cannot follow at the size a word
is cut.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

Point = Tuple[float, float]
Stroke = List[Point]

WIDTH, HEIGHT = 4, 6
ADVANCE = 6  # from one letter's left to the next's: the letter and a gap of two

_O = [(1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)]
_P = [(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)]

GLYPHS: Dict[str, List[Stroke]] = {
    "A": [[(0, 0), (2, 6), (4, 0)], [(1, 3), (3, 3)]],
    "B": [
        [(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)],
        [(3, 3), (4, 2), (4, 1), (3, 0), (0, 0)],
    ],
    "C": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1)]],
    "D": [[(0, 0), (0, 6), (2, 6), (4, 4), (4, 2), (2, 0), (0, 0)]],
    "E": [[(4, 6), (0, 6), (0, 0), (4, 0)], [(0, 3), (3, 3)]],
    "F": [[(4, 6), (0, 6), (0, 0)], [(0, 3), (3, 3)]],
    "G": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 3), (2, 3)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(1, 6), (3, 6)], [(2, 6), (2, 0)], [(1, 0), (3, 0)]],
    "J": [[(4, 6), (4, 1), (3, 0), (1, 0), (0, 1)]],
    "K": [[(0, 0), (0, 6)], [(4, 6), (0, 2)], [(1, 3), (4, 0)]],
    "L": [[(0, 6), (0, 0), (4, 0)]],
    "M": [[(0, 0), (0, 6), (2, 3), (4, 6), (4, 0)]],
    "N": [[(0, 0), (0, 6), (4, 0), (4, 6)]],
    "O": [_O],
    "P": [_P],
    "Q": [_O, [(2, 2), (4, 0)]],
    "R": [_P, [(2, 3), (4, 0)]],
    "S": [
        [
            (4, 5),
            (3, 6),
            (1, 6),
            (0, 5),
            (0, 4),
            (1, 3),
            (3, 3),
            (4, 2),
            (4, 1),
            (3, 0),
            (1, 0),
            (0, 1),
        ]
    ],
    "T": [[(0, 6), (4, 6)], [(2, 6), (2, 0)]],
    "U": [[(0, 6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 6)]],
    "V": [[(0, 6), (2, 0), (4, 6)]],
    "W": [[(0, 6), (1, 0), (2, 4), (3, 0), (4, 6)]],
    "X": [[(0, 0), (4, 6)], [(0, 6), (4, 0)]],
    "Y": [[(0, 6), (2, 3), (4, 6)], [(2, 3), (2, 0)]],
    "Z": [[(0, 6), (4, 6), (0, 0), (4, 0)]],
    "0": [_O, [(0, 1), (4, 5)]],
    "1": [[(1, 5), (2, 6), (2, 0)], [(1, 0), (3, 0)]],
    "2": [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (0, 0), (4, 0)]],
    "3": [
        [(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (1, 3)],
        [(3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)],
    ],
    "4": [[(3, 0), (3, 6), (0, 2), (4, 2)]],
    "5": [[(4, 6), (0, 6), (0, 3), (3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]],
    "6": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)]],
    "7": [[(0, 6), (4, 6), (1, 0)]],
    "8": [
        [(1, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (1, 3)],
        [(1, 3), (0, 2), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3)],
    ],
    "9": [[(4, 3), (1, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0), (0, 1)]],
    " ": [],
    "-": [[(1, 3), (3, 3)]],
    ".": [[(2, 0)]],
    "!": [[(2, 6), (2, 2)], [(2, 0)]],
    "?": [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (2, 3), (2, 2)], [(2, 0)]],
    ":": [[(2, 4)], [(2, 1)]],
    "'": [[(2, 6), (2, 4)]],
    "/": [[(0, 0), (4, 6)]],
}


def unknown(text: str) -> List[str]:
    """The characters of ``text`` the alphabet has no strokes for."""
    return sorted({c for c in text if c.upper() not in GLYPHS})


def width(text: str, height: float) -> float:
    """How long ``text`` runs at a cap height of ``height``, from its first letter's left
    to its last letter's right."""
    if not text:
        return 0.0
    return ((len(text) - 1) * ADVANCE + WIDTH) * height / HEIGHT


def strokes(text: str, height: float) -> List[Stroke]:
    """``text`` as the lines its strokes run along, in millimetres: X along the line of
    letters from 0, Y up from the baseline to ``height``. ValueError for a character the
    alphabet has no strokes for, naming it."""
    missing = unknown(text)
    if missing:
        raise ValueError(
            f"no strokes for {' '.join(repr(c) for c in missing)}: letters, digits, a space "
            "and - . ! ? : ' / are cut"
        )
    scale = height / HEIGHT
    out: List[Stroke] = []
    for k, char in enumerate(text.upper()):
        for stroke in GLYPHS[char]:
            out.append(
                [(round((k * ADVANCE + x) * scale, 3), round(y * scale, 3)) for x, y in stroke]
            )
    return out
