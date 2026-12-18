"""A mark: one face, word, emoji or path, with a size, a place on its plate and a turn.

Whatever its kind, a mark is ink (``apothecary/badges/ink.py``): closed lines about the
mark's own centre, with what is inside said by its font's rule. A face's holes and
strokes are closed lines too, and so is a path's data (``paths.py``), so the four kinds
are one thing from here on. ``placed``
is the ink where the mark stands: turned about its centre, then moved to ``at``, which
is measured from the middle of the plate.

A mark's ``parts`` are the pieces it is drawn from, each named: a face's eyes and its
mouth, a word's letters, an emoji whole. Two parts that run into one another are
something a person wants to hear of by name.
"""

from __future__ import annotations

from typing import Annotated, List, Literal, NamedTuple, Tuple, Union

from pydantic import BaseModel, Field, field_validator

from apothecary import emoji_outline

from . import faces, paths, words
from .ink import Ink, circle, stroke

# Straight pieces a circle is drawn in: an eye, and each end of a stroke.
CIRCLE = 96

FaceName = Literal["open", "smile", "neutral", "wink", "frown", "grin"]
FontName = Literal[
    "Liberation Sans:style=Bold",
    "Liberation Sans",
    "Liberation Serif:style=Bold",
    "Liberation Serif:style=Italic",
    "Liberation Mono:style=Bold",
]


class Part(NamedTuple):
    """One piece a mark is drawn from: what a person calls it, and its ink about the
    mark's own centre."""

    name: str
    ink: Ink


class _Mark(BaseModel):
    at: Tuple[float, float] = Field(
        (0.0, 0.0), description="Its centre, from the middle of the plate"
    )
    turn: float = Field(0.0, description="Turned about its centre, anticlockwise, degrees")

    def parts(self) -> List[Part]:
        raise NotImplementedError

    def ink(self) -> Ink:
        """All of the mark's ink, about its own centre and not turned."""
        return Ink([line for part in self.parts() for line in part.ink.lines])

    def _stood(self, ink: Ink) -> Ink:
        return ink.turned(self.turn).moved(*self.at)

    def placed(self) -> Ink:
        """The mark's ink where it stands on its plate, from the middle of the plate."""
        return self._stood(self.ink())

    def placed_parts(self) -> List[Part]:
        """Each part's ink where it stands on the plate."""
        return [Part(part.name, self._stood(part.ink)) for part in self.parts()]


class Face(_Mark):
    """A face ``size`` across: the plate it is drawn for, where it is alone on one."""

    kind: Literal["face"] = "face"
    face: FaceName = "smile"
    size: float = Field(80.0, gt=0, description="The face, across")
    stroke: float = Field(6.0, gt=0, description="Its strokes, wide")

    def parts(self) -> List[Part]:
        r = self.size / 2
        eyes = faces.eyes_at(r, self.face)
        found = [
            Part(name, Ink([circle(x, y, faces.EYE * r, CIRCLE)]))
            for name, (x, y) in zip(("the left eye", "the right eye"), eyes, strict=False)
        ]
        for line in faces.eye_strokes(r, self.face):
            found.append(Part("the right eye", self._stroked(line)))
        if self.face == "open":
            x, y = faces.mouth_at(r)
            found.append(Part("the mouth", Ink([circle(x, y, faces.MOUTH * r, CIRCLE)])))
        for line in faces.mouth_strokes(r, self.face):
            found.append(Part("the mouth", self._stroked(line)))
        return found

    def _stroked(self, line) -> Ink:
        return Ink(
            [stroke(a, b, self.stroke, CIRCLE) for a, b in zip(line, line[1:], strict=False)]
        )


class Word(_Mark):
    """A word, its letters ``size`` high as OpenSCAD's ``text()`` measures a size."""

    kind: Literal["word"] = "word"
    text: str = Field("HELLO", min_length=1, json_schema_extra={"picks": "@font"})
    font: FontName = "Liberation Sans:style=Bold"
    size: float = Field(16.0, gt=0, description="The letters, high")

    def letters(self) -> List[words.Letter]:
        return words.letters(self.text, self.font, self.size)

    def parts(self) -> List[Part]:
        return [
            Part(f"the {nth(i + 1)} letter, {letter.character!r}", letter.ink)
            for i, letter in enumerate(self.letters())
            if letter.ink.lines
        ]

    def undrawn(self) -> List[str]:
        """The characters of the word the font has no glyph for, each once, in order."""
        return list(dict.fromkeys(x.character for x in self.letters() if not x.drawn))


class Emoji(_Mark):
    """One emoji of Noto Emoji, ``size`` across: wide or high, whichever is more."""

    kind: Literal["emoji"] = "emoji"
    emoji: str = Field("🤖", json_schema_extra={"picks": emoji_outline.NAME})
    size: float = Field(49.6, gt=0, description="The emoji, across")

    @field_validator("emoji")
    @classmethod
    def _one_emoji_the_font_draws(cls, emoji: str) -> str:
        emoji_outline.one(emoji)  # NoSuchEmoji, a ValueError, says why
        return emoji

    def lines(self) -> List[List[Tuple[float, float]]]:
        """The emoji's closed lines as the font draws them, each ending where it began:
        what the router's tool follows."""
        return emoji_outline.contours(self.emoji, self.size)

    def parts(self) -> List[Part]:
        return [Part("the emoji", Ink(self.lines()))]


class Path(_Mark):
    """The shapes an SVG path's data draws, ``size`` across: wide or high, whichever is
    more. An SVG file's paths are its data, one after the other (``paths.of_svg``)."""

    kind: Literal["path"] = "path"
    d: str = Field(
        "M 0 -10 L 3 -3 L 10 -3 L 4 2 L 6 9 L 0 5 L -6 9 L -4 2 L -10 -3 L -3 -3 Z",
        min_length=1,
        max_length=20000,
        description="An SVG path's data, or an SVG file's paths",
        json_schema_extra={"picks": "svg"},
    )
    size: float = Field(24.0, gt=0, description="The path, across")

    @field_validator("d")
    @classmethod
    def _a_path_that_draws(cls, d: str) -> str:
        paths.subpaths(d)  # ValueError, in words, for data that is no path
        return d

    def lines(self) -> List[List[Tuple[float, float]]]:
        return paths.lines(self.d, self.size)

    def parts(self) -> List[Part]:
        return [Part("the path", Ink(self.lines()))]


Mark = Annotated[Union[Face, Word, Emoji, Path], Field(discriminator="kind")]


def nth(n: int) -> str:
    """1st, 2nd, 3rd, 4th: a letter's place in its word."""
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return str(n) + {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
