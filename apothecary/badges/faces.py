"""A face: eyes and a mouth, drawn after its emoji from circles and strokes.

Where each stands is a share of the face's radius from its centre. An eye and an open
mouth are round holes. A smile, a frown, a straight mouth and a winking eye are strokes:
what a round tool leaves when its centre runs along a line. ``eyes_at``, ``mouth_at`` and
``strokes`` say where, and are what both the ink (``apothecary/badges/marks.py``) and
the router's cuts are made from, so what is cut is what is drawn.
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

# Each face, and the emoji it is drawn after.
FACES: Dict[str, str] = {
    "open": "😮",
    "smile": "🙂",
    "neutral": "😐",
    "wink": "😉",
    "frown": "🙁",
    "grin": "😀",
}
# What each face is, in words.
FACE_WORDS: Dict[str, str] = {
    "open": "a face with its mouth open",
    "smile": "a smiling face",
    "neutral": "a face with a straight mouth",
    "wink": "a winking face",
    "frown": "a frowning face",
    "grin": "a grinning face",
}

# Shares of the face's radius: each eye out and up from the centre and its diameter; an
# open mouth down and its diameter; the smile's arc about the centre and the frown's
# below it, each in ARC_SEGMENTS chords; a straight mouth's half length and its drop.
EYE_OUT, EYE_UP, EYE = 0.35, 0.3, 0.3
MOUTH_DOWN, MOUTH = 0.4, 0.5
ARC, ARC_SEGMENTS = 0.55, 12
FROWN_DOWN = 0.95
LINE_HALF, LINE_DOWN = 0.3, 0.4

Point = Tuple[float, float]


def eyes_at(radius: float, face: str) -> Tuple[Point, ...]:
    """The centres of the eyes bored, from the face's centre: both, or the left alone
    where the right is winking (a stroke)."""
    left, right = (-EYE_OUT * radius, EYE_UP * radius), (EYE_OUT * radius, EYE_UP * radius)
    return (left,) if face == "wink" else (left, right)


def mouth_at(radius: float) -> Point:
    """An open mouth's centre, from the face's centre."""
    return (0.0, -MOUTH_DOWN * radius)


def _arc(cy: float, r: float, start: float, end: float) -> List[Point]:
    return [
        (
            round(r * math.cos(math.radians(start + (end - start) * k / ARC_SEGMENTS)), 3),
            round(cy + r * math.sin(math.radians(start + (end - start) * k / ARC_SEGMENTS)), 3),
        )
        for k in range(ARC_SEGMENTS + 1)
    ]


def mouth_strokes(radius: float, face: str) -> List[List[Point]]:
    """The mouth's strokes, the points each one's centre line runs through, from the
    face's centre. An open face has none: its mouth is a hole."""
    r = ARC * radius
    if face in ("smile", "wink"):
        return [_arc(0.0, r, 215, 325)]
    if face == "grin":
        arc = _arc(0.0, r, 200, 340)
        return [[*arc, arc[0]]]  # the arc closed by its chord: a mouth open wide
    if face == "frown":
        return [_arc(-FROWN_DOWN * radius, r, 55, 125)]
    if face == "neutral":
        return [
            [(-LINE_HALF * radius, -LINE_DOWN * radius), (LINE_HALF * radius, -LINE_DOWN * radius)]
        ]
    return []


def eye_strokes(radius: float, face: str) -> List[List[Point]]:
    """A winking eye's stroke, from the face's centre; none for a face that does not wink."""
    if face != "wink":
        return []
    half = EYE * radius / 2
    x, y = EYE_OUT * radius, EYE_UP * radius
    return [[(round(x - half, 3), round(y, 3)), (round(x + half, 3), round(y, 3))]]


def strokes(radius: float, face: str) -> List[List[Point]]:
    """Each stroke of the face, the points its centre line runs through, from the face's
    centre: the mouth's, then a winking eye's. An open face has none."""
    return [*mouth_strokes(radius, face), *eye_strokes(radius, face)]
