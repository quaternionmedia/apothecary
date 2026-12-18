"""A badge composed in the page: a round face drawn from circles and strokes, or a word
in a font, engraved in a plate. The Badge window picks one and types the word; the faces
and the word are also the part's presets, each its numbers over the part's defaults.

A face is made on either machine: printed, or cut on the router -- its eyes and an open
mouth bored, a smile, a frown, a line or a wink a groove the tool's width, then the face
cut around from outside (``cuts``), with the end mill the badge names (``tool``), so a
small face is cut with a small tool. A word is printed alone: OpenSCAD draws it in a
font's outlines, which the router's one end mill cannot follow, so its toolpath is
refused, saying so. The fonts offered are the Liberation family, which OpenSCAD's own
manual says it includes, so a word draws the same wherever the part renders.

A badge is made at any size from a charm to a sign. ``sized`` gives the numbers that go
with a face's diameter: the widest end mill its eyes take, a plate and an engraving in
proportion, a hole to hang it by, and a skin left under a small face so the router does
not throw it when it is cut free. ``SIZES`` names four of them, which the Badge window
offers.

Its SCAD places every hole and stroke as ``eyes_at``, ``mouth_at`` and ``strokes`` here
do, as shares of the face's radius, so what is cut is what is drawn.

An emoji is the third kind: any one emoji of Noto Emoji, on a face's round plate
(``apothecary/emoji_outline.py``). Its shapes are read from the font here and handed to
the SCAD as points, so it is printed as the emoji's shape engraved. The router cuts it as
the emoji's edges, the tool following each closed line of it, then the plate cut around.
The lines are the tool's width, so a tool that is wide for the emoji closes its detail.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Literal, Mapping, Optional, Set, Tuple

from pydantic import BaseModel, Field, field_validator, model_validator

from apothecary import emoji_outline
from apothecary.models import BoundingBox3D, Color, PrintSettings, Vector3D

from .base import BasePart, Preset
from .skeleton import ROOT

MM = {"unit": "mm"}

# Each face, and the emoji it is drawn after.
FACES: Dict[str, str] = {
    "open": "😮",
    "smile": "🙂",
    "neutral": "😐",
    "wink": "😉",
    "frown": "🙁",
    "grin": "😀",
}
# What each face is, as its preset says it.
FACE_WORDS: Dict[str, str] = {
    "open": "a face with its mouth open",
    "smile": "a smiling face",
    "neutral": "a face with a straight mouth",
    "wink": "a winking face",
    "frown": "a frowning face",
    "grin": "a grinning face",
}
Face = Literal["open", "smile", "neutral", "wink", "frown", "grin"]
# The fonts a word is drawn in: OpenSCAD's own, its Liberation family, as fontconfig names them.
FONTS = (
    "Liberation Sans:style=Bold",
    "Liberation Sans",
    "Liberation Serif:style=Bold",
    "Liberation Serif:style=Italic",
    "Liberation Mono:style=Bold",
)
Font = Literal[
    "Liberation Sans:style=Bold",
    "Liberation Sans",
    "Liberation Serif:style=Bold",
    "Liberation Serif:style=Italic",
    "Liberation Mono:style=Bold",
]

# Where the eyes and the mouth stand, as shares of the face's radius from its centre, as
# the SCAD places them: each eye out and up, an open mouth down; the eye's and the open
# mouth's diameters; the smile's arc, about the centre, and the frown's, below it.
EYE_OUT, EYE_UP, EYE = 0.35, 0.3, 0.3
MOUTH_DOWN, MOUTH = 0.4, 0.5
ARC, ARC_SEGMENTS = 0.55, 12
FROWN_DOWN = 0.95
LINE_HALF, LINE_DOWN = 0.3, 0.4
# What a word keeps clear of its plate's edge, in millimetres, and the share of a low
# plate's height it keeps where that is less.
WORD_MARGIN = 3.0
WORD_MARGIN_SHARE = 6
# A hanging hole: how far its edge is in from the plate's, at least, and what it keeps
# clear of a face's eyes.
HANG_EDGE = 1.0
HANG_CLEAR = 0.2
# An emoji, across, as a share of its plate's diameter.
EMOJI = 0.62
# The end mills a face is sized for, widest first, and the faces the Badge window offers
# by name, each its diameter.
TOOLS = (6.0, 3.0, 2.0, 1.0)
SIZES: Dict[str, float] = {"tiny": 12.0, "small": 20.0, "medium": 40.0, "large": 80.0}


def word_margin(height: float) -> float:
    """What a word keeps clear of its plate's edge: ``WORD_MARGIN``, or less on a low plate."""
    return min(WORD_MARGIN, height / WORD_MARGIN_SHARE)


def hang_edge(hole: float) -> float:
    """How far a hanging hole's edge is in from the plate's: as far as its own radius."""
    return max(HANG_EDGE, hole / 2)


def hang_at(radius: float, hole: float) -> Tuple[float, float]:
    """A face's hanging hole's centre, from the face's centre: at the top, over the eyes."""
    return (0.0, round(radius - hang_edge(hole) - hole / 2, 3))


def sized(diameter: float) -> Dict[str, float]:
    """The numbers that go with a face ``diameter`` across, so it is made as drawn on
    either machine: the widest end mill its eyes take, its strokes that wide, a plate and
    an engraving in proportion, a hole to hang a face under 50 mm by, a skin left under
    it so it stays in its stock when cut around, and stock for the tool to go round it."""
    eye = EYE * diameter / 2
    # No wider than an eye, which it bores, or a tenth of the face, which its strokes cross.
    tool = next((t for t in TOOLS if t <= min(eye, diameter / 10) + 1e-9), TOOLS[-1])
    small = diameter < 50
    hole = (
        0.0 if not small else max(tool, 3.0 if diameter >= 25 else 2.0 if diameter >= 15 else 1.5)
    )
    return {
        "diameter": diameter,
        "tool": tool,
        "stroke": tool,
        "thickness": 6.0 if not small else 3.0 if diameter >= 25 else 2.0,
        "depth": 2.0 if not small else 1.0 if diameter >= 25 else 0.6,
        "hang_hole": hole,
        "skin": 0.3 if small else 0.0,
        "stock_margin": 10.0 if not small else max(5.0, 2 * tool),
    }


def eyes_at(radius: float, face: str) -> Tuple[Tuple[float, float], ...]:
    """The centres of the eyes bored, from the face's centre: both, or the left alone
    where the right is winking (a stroke)."""
    left, right = (-EYE_OUT * radius, EYE_UP * radius), (EYE_OUT * radius, EYE_UP * radius)
    return (left,) if face == "wink" else (left, right)


def mouth_at(radius: float) -> Tuple[float, float]:
    """An open mouth's centre, from the face's centre."""
    return (0.0, -MOUTH_DOWN * radius)


def _arc(cy: float, r: float, start: float, end: float) -> List[Tuple[float, float]]:
    return [
        (
            round(r * math.cos(math.radians(start + (end - start) * k / ARC_SEGMENTS)), 3),
            round(cy + r * math.sin(math.radians(start + (end - start) * k / ARC_SEGMENTS)), 3),
        )
        for k in range(ARC_SEGMENTS + 1)
    ]


def strokes(radius: float, face: str) -> List[List[Tuple[float, float]]]:
    """Each stroke of the face, the points its centre line runs through, from the face's
    centre: the mouth's, and a winking eye's. An open face has none."""
    r = ARC * radius
    out: List[List[Tuple[float, float]]] = []
    if face in ("smile", "wink"):
        out.append(_arc(0.0, r, 215, 325))
    elif face == "grin":
        arc = _arc(0.0, r, 200, 340)
        out.append([*arc, arc[0]])  # the arc closed by its chord: a mouth open wide
    elif face == "frown":
        out.append(_arc(-FROWN_DOWN * radius, r, 55, 125))
    elif face == "neutral":
        out.append(
            [(-LINE_HALF * radius, -LINE_DOWN * radius), (LINE_HALF * radius, -LINE_DOWN * radius)]
        )
    if face == "wink":
        half = EYE * radius / 2
        x, y = EYE_OUT * radius, EYE_UP * radius
        out.append([(round(x - half, 3), round(y, 3)), (round(x + half, 3), round(y, 3))])
    return out


class Params(BaseModel):
    """The badge, each field the SCAD's variable of the same name."""

    kind: Literal["face", "word", "emoji"] = Field(
        "face", description="A face, a word, or an emoji"
    )
    face: Face = Field("smile", description="The face, drawn after its emoji")
    emoji: str = Field(
        "🤖", min_length=1, max_length=4, description="The emoji, on an emoji's round plate"
    )
    text: str = Field(
        "HELLO", min_length=1, max_length=24, description="The word, on a word's plate"
    )
    font: Font = Field("Liberation Sans:style=Bold", description="The word's font")
    diameter: float = Field(
        80.0, ge=10, le=200, description="The face, across", json_schema_extra=MM
    )
    width: float = Field(
        120.0, ge=10, le=220, description="A word's plate, wide", json_schema_extra=MM
    )
    height: float = Field(
        40.0, ge=6, le=120, description="A word's plate, high", json_schema_extra=MM
    )
    text_size: float = Field(
        16.0, ge=2, le=80, description="The word's letters, high", json_schema_extra=MM
    )
    thickness: float = Field(
        6.0, ge=0.6, le=40, description="The plate's thickness", json_schema_extra=MM
    )
    depth: float = Field(
        2.0,
        gt=0,
        le=20,
        description="How deep the face or the word is engraved",
        json_schema_extra=MM,
    )
    stroke: float = Field(
        6.0,
        ge=0.4,
        le=12,
        description="A face's strokes, wide: the router cuts them its tool's width",
        json_schema_extra=MM,
    )
    tool: float = Field(
        6.0,
        ge=0.5,
        le=12,
        description="The router's end mill, across: a small face takes a small one",
        json_schema_extra=MM,
    )
    hang_hole: float = Field(
        0.0,
        ge=0,
        le=10,
        description="A hole through the plate to hang it by, across: 0 for none",
        json_schema_extra=MM,
    )
    skin: float = Field(
        0.0,
        ge=0,
        le=1,
        description="Left under a face cut around, so a small one stays in its stock: "
        "0 cuts it free (the router's)",
        json_schema_extra=MM,
    )
    stock_margin: float = Field(
        10.0,
        ge=0,
        le=50,
        description="Stock beyond the face on every side (the router's)",
        json_schema_extra=MM,
    )

    @field_validator("text")
    @classmethod
    def _one_line_of_plain_words(cls, text: str) -> str:
        # Checked here, not as the schema's pattern, which the page reads as a choice.
        bad = [c for c in ('"', "\\", "\n") if c in text]
        if bad or not text.strip():
            raise ValueError(
                "a word is one line, with no double quote or backslash: "
                + (f"it has {', '.join(repr(c) for c in bad)}" if bad else "it is blank")
            )
        return text

    @field_validator("emoji")
    @classmethod
    def _one_emoji_the_font_draws(cls, emoji: str) -> str:
        emoji_outline.one(emoji)  # NoSuchEmoji, a ValueError, says why
        return emoji

    @model_validator(mode="after")
    def _engraved_not_through(self) -> "Params":
        if self.depth >= self.thickness:
            raise ValueError(
                f"engraved {self.depth:g} mm into a {self.thickness:g} mm plate goes through it: "
                "a shallower depth, or a thicker plate"
            )
        if self.skin >= self.thickness:
            raise ValueError(
                f"a skin of {self.skin:g} mm under a {self.thickness:g} mm plate leaves "
                "nothing cut: a thinner skin, or a thicker plate"
            )
        return self

    @model_validator(mode="after")
    def _the_hanging_hole_clear_of_what_is_drawn(self) -> "Params":
        hole = self.hang_hole
        if not hole:
            return self
        if self.kind == "emoji":
            r = self.diameter / 2
            if hang_at(r, hole)[1] - hole / 2 < EMOJI * r + HANG_CLEAR:
                raise ValueError(
                    f"a {hole:g} mm hanging hole reaches the emoji on a {self.diameter:g} mm "
                    "plate: a smaller hole, or a wider plate"
                )
        elif self.kind == "face":
            r = self.diameter / 2
            low = hang_at(r, hole)[1] - hole / 2
            eyes = (EYE_UP + EYE / 2) * r + HANG_CLEAR
            if low < eyes:
                most = r - eyes - hang_edge(hole) if hole / 2 <= HANG_EDGE else (r - eyes) / 1.5
                raise ValueError(
                    f"a {hole:g} mm hanging hole reaches the eyes of a {self.diameter:g} mm "
                    f"face: a hole of {max(most, 0):.1f} mm or less, or a wider face"
                )
        elif 2 * hang_edge(hole) + hole > min(self.height, self.width / 2):
            raise ValueError(
                f"a {hole:g} mm hanging hole does not fit a plate {self.width:g} by "
                f"{self.height:g} mm: a smaller hole, or a larger plate"
            )
        return self


# Which fields apply to which kind (``BadgePart.applies``): what Parameters shows. A face
# and an emoji are cut on the router as well as printed, so each has the toolpath's
# three; a word is printed alone.
OF_EVERY_KIND: Tuple[str, ...] = ("kind", "thickness", "depth", "hang_hole")
OF_A_CUT: Tuple[str, ...] = ("tool", "skin", "stock_margin")
OF_KIND: Dict[str, Tuple[str, ...]] = {
    "face": ("face", "diameter", "stroke", *OF_A_CUT),
    "emoji": ("emoji", "diameter", *OF_A_CUT),
    "word": ("text", "font", "width", "height", "text_size"),
}


PRESETS: Dict[str, Preset] = {
    **{
        face: Preset(
            params={"kind": "face", "face": face},
            description=f"{FACE_WORDS[face]}, {emoji}: printed, or cut on the router",
            label=f"{emoji} {face.capitalize()}",
        )
        for face, emoji in FACES.items()
    },
    "word": Preset(
        params={"kind": "word"},
        description="a word on a plate, in a font: printed; the router cuts a face",
        label="✎ Word",
    ),
}


class Refused(ValueError):
    """A badge the router does not cut, saying why."""


class BadgePart(BasePart):
    """A face or a word engraved in a plate, printed, or a face cut on the router."""

    def applies(self, params: Optional[Mapping[str, object]] = None) -> Set[str]:
        """The fields of the kind chosen, and those every kind has (``OF_KIND``)."""
        return {*OF_EVERY_KIND, *OF_KIND[Params(**(params or {})).kind]}

    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        p = Params(**(params or {}))
        x, y = (p.width, p.height) if p.kind == "word" else (p.diameter, p.diameter)
        return BoundingBox3D(
            min_point=Vector3D(x=0.0, y=0.0, z=0.0),
            max_point=Vector3D(x=x, y=y, z=p.thickness),
        )

    def cuts(self, params: Optional[Mapping[str, object]] = None):
        """A face from its stock: the face's square plus its margin on every side, the work
        zero at the stock's front-left top corner. The eyes and an open mouth bored to the
        depth, each stroke a groove to it, a hanging hole bored through, then the face cut
        around: through, or down to its skin. The tool is the badge's own (``tool``), a
        pass no deeper than half its width, fed slower the smaller it is. A word is
        refused, and a stroke other than the tool's width, and an eye or a hanging hole
        narrower than the tool, each saying what would cut it."""
        from apothecary.cam.models import Cuts, Disc, Feeds, Groove, Hole, Stock, Tool

        p = Params(**(params or {}))
        tool = Tool(diameter=p.tool, label=f"{p.tool:g} mm two-flute end mill")
        if p.kind == "word":
            raise Refused(
                "a word is printed, not cut: its letters are a font's outlines, which the "
                "router's one end mill cannot follow -- choose a face to cut, or make the word "
                "on a printer"
            )
        if p.kind == "emoji":
            return self._emoji_cuts(p, tool)
        if abs(p.stroke - tool.diameter) > 1e-6:
            raise Refused(
                f"a face's strokes are {p.stroke:g} mm wide and the router cuts them its "
                f"{tool.diameter:g} mm tool's width: stroke {tool.diameter:g} to cut it, or "
                f"tool {p.stroke:g}"
            )
        r = p.diameter / 2
        if EYE * r < tool.diameter - 1e-6:
            raise Refused(
                f"the eyes of a {p.diameter:g} mm face are {EYE * r:g} mm across, narrower than "
                f"the {tool.diameter:g} mm tool: a tool of {EYE * r:g} mm or less, or a face "
                f"{2 * tool.diameter / EYE:g} mm or more across"
            )
        if p.hang_hole and p.hang_hole < tool.diameter - 1e-6:
            raise Refused(
                f"the hanging hole is {p.hang_hole:g} mm across, narrower than the "
                f"{tool.diameter:g} mm tool: a hole of {tool.diameter:g} mm or more, or a "
                "smaller tool"
            )
        cx = cy = p.stock_margin + r
        operations = [
            Hole(x=round(cx + ex, 3), y=round(cy + ey, 3), diameter=EYE * r, depth=p.depth)
            for ex, ey in eyes_at(r, p.face)
        ]
        if p.face == "open":
            mx, my = mouth_at(r)
            operations.append(
                Hole(x=round(cx + mx, 3), y=round(cy + my, 3), diameter=MOUTH * r, depth=p.depth)
            )
        for line in strokes(r, p.face):
            operations.append(
                Groove(
                    points=[(round(cx + x, 3), round(cy + y, 3)) for x, y in line], depth=p.depth
                )
            )
        if p.hang_hole:
            hx, hy = hang_at(r, p.hang_hole)
            operations.append(
                Hole(
                    x=round(cx + hx, 3),
                    y=round(cy + hy, 3),
                    diameter=p.hang_hole,
                    depth=p.thickness + 0.5,
                )
            )
        around = p.thickness - p.skin if p.skin else p.thickness + 0.5
        operations.append(Disc(x=cx, y=cy, diameter=p.diameter, depth=around))
        side = p.diameter + 2 * p.stock_margin
        # A small tool takes less at a pass and is fed slower: the defaults are the 6 mm's.
        share = min(1.0, tool.diameter / 6.0)
        return Cuts(
            stock=Stock(x=side, y=side, thickness=p.thickness),
            tool=tool,
            feeds=Feeds(
                cut=round(800.0 * max(share, 0.25)), plunge=round(300.0 * max(share, 0.25))
            ),
            operations=operations,
            step_down=min(2.0, tool.diameter / 2),
        )

    def _emoji_cuts(self, p: "Params", tool):
        """An emoji from its stock: each closed line of it a groove the tool follows, a
        hanging hole bored through, then the plate cut around, as a face is."""
        from apothecary.cam.models import Cuts, Disc, Feeds, Groove, Hole, Stock

        r = p.diameter / 2
        cx = cy = p.stock_margin + r
        operations: list = [
            Groove(points=[(round(cx + x, 3), round(cy + y, 3)) for x, y in line], depth=p.depth)
            for line in emoji_lines(p)
        ]
        if p.hang_hole:
            if p.hang_hole < tool.diameter - 1e-6:
                raise Refused(
                    f"the hanging hole is {p.hang_hole:g} mm across, narrower than the "
                    f"{tool.diameter:g} mm tool: a hole of {tool.diameter:g} mm or more, or a "
                    "smaller tool"
                )
            hx, hy = hang_at(r, p.hang_hole)
            operations.append(
                Hole(
                    x=round(cx + hx, 3),
                    y=round(cy + hy, 3),
                    diameter=p.hang_hole,
                    depth=p.thickness + 0.5,
                )
            )
        around = p.thickness - p.skin if p.skin else p.thickness + 0.5
        operations.append(Disc(x=cx, y=cy, diameter=p.diameter, depth=around))
        side = p.diameter + 2 * p.stock_margin
        share = min(1.0, tool.diameter / 6.0)
        return Cuts(
            stock=Stock(x=side, y=side, thickness=p.thickness),
            tool=tool,
            feeds=Feeds(
                cut=round(800.0 * max(share, 0.25)), plunge=round(300.0 * max(share, 0.25))
            ),
            operations=operations,
            step_down=min(2.0, tool.diameter / 2),
        )

    def scad_overrides(self, params: Mapping[str, object]) -> Dict[str, object]:
        """The params, and for an emoji its shapes as the SCAD draws them, about the
        plate's centre: its lines by the way round each is drawn, and the layers that
        say what is ink (``emoji_outline.Filled``)."""
        out = dict(params)
        p = Params(**params)
        if p.kind == "emoji":
            filled = emoji_outline.Filled(p.emoji, EMOJI * p.diameter)
            out["emoji_one_way"] = [[list(pt) for pt in line] for line in filled.one_way]
            out["emoji_other_way"] = [[list(pt) for pt in line] for line in filled.other_way]
            out["emoji_layers"] = [[a, b] for a, b in filled.layers]
        return out


def emoji_lines(p: Params) -> List[List[Tuple[float, float]]]:
    """The emoji's closed lines on its plate, about the plate's centre: the emoji
    ``EMOJI`` of the plate's diameter across."""
    return emoji_outline.contours(p.emoji, EMOJI * p.diameter)


def create(root: Path) -> BasePart:
    return BadgePart(
        name="badge",
        source_file=root / "parts" / "badge" / "badge.scad",
        description="A face or a word engraved in a plate: printed, or a face cut on the router",
        params_model=Params,
        category="misc",
        tags=["badge", "emoji", "text", "router", "cnc"],
        readme_path=root / "parts" / "badge" / "README.md",
        preview_color=Color.from_hex("#f2c230"),
        # printer_1's nozzle and layers; three lines to a wall.
        print_settings=PrintSettings(
            nozzle_diameter=0.4, layer_height=0.2, wall_thickness=1.2, tolerance=0.2
        ),
        presets=PRESETS,
    )


DEFAULT = create(ROOT)
