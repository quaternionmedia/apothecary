"""A badge composed in the page: a face, a word or an emoji engraved in a plate. The
Badge window picks one and types the word; the faces and the word are also the part's
presets, each its numbers over the part's defaults.

It is built in Python (``geometry``): its fields say one mark on one plate
(``badge_of``), and ``apothecary/badges`` draws that as closed lines of ink, engraved.
Its SCAD is what was generated, read and downloaded and not edited:
``parts/badge/badge.scad`` is that at the defaults, rewritten by ``apothecary parts
render badge -o parts/badge/badge.scad``. A word's letters are read from the Liberation
fonts copied in and an emoji's shapes from Noto Emoji, so either is drawn the same
wherever the part renders.

A badge is drawn as asked. What is wrong with it as drawn is said (``problems``), with
the fields that would change it and where on the plate it is, and it is still made: an
eye run into the mouth, ink off the plate or into the hanging hole, a word wider than
its plate, a line finer than the nozzle. What the router refuses, so a tool does not
break, stays refused (``cuts``).

A face is made on either machine: printed, or cut on the router -- its eyes and an open
mouth bored, a smile, a frown, a line or a wink a groove the tool's width, then the face
cut around from outside (``cuts``), with the end mill the badge names (``tool``), so a
small face is cut with a small tool. A word is printed alone: its toolpath is refused,
saying so. An emoji is cut as its edges, the tool following each closed line of it, then
the plate cut around; the lines are the tool's width, so a tool that is wide for the
emoji closes its detail.

A badge is made at any size from a charm to a sign. ``sized`` gives the numbers that go
with a face's diameter: the widest end mill its eyes take, a plate and an engraving in
proportion, a hole to hang it by, and a skin left under a small face so the router does
not throw it when it is cut free. ``SIZES`` names four of them, which the Badge window
offers.

Every eye, mouth and stroke is placed by ``eyes_at``, ``mouth_at`` and ``strokes``
(``apothecary/badges/faces.py``), as shares of the face's radius, for the ink and for
the cuts alike, so what is cut is what is drawn.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Literal, Mapping, Optional, Set, Tuple

from pydantic import BaseModel, Field, field_validator, model_validator

from apothecary import emoji_outline
from apothecary.badges import Badge, Emoji, Face, Plate, Problem, Word, mesh_problems
from apothecary.badges.faces import (  # noqa: F401  (the face's shares, said here too)
    ARC,
    ARC_SEGMENTS,
    EYE,
    EYE_OUT,
    EYE_UP,
    FACE_WORDS,
    FACES,
    FROWN_DOWN,
    LINE_DOWN,
    LINE_HALF,
    MOUTH,
    MOUTH_DOWN,
    eyes_at,
    mouth_at,
    strokes,
)
from apothecary.badges.marks import FaceName, FontName
from apothecary.badges.plates import HANG_EDGE, hang_edge  # noqa: F401
from apothecary.badges.words import FONTS  # noqa: F401
from apothecary.core import OpenSCADObject
from apothecary.models import BoundingBox3D, Color, PrintSettings

from .base import BasePart, Preset
from .skeleton import ROOT

MM = {"unit": "mm"}

# An emoji, across, as a share of its plate's diameter.
EMOJI = 0.62
# The end mills a face is sized for, widest first, and the faces the Badge window offers
# by name, each its diameter.
TOOLS = (6.0, 3.0, 2.0, 1.0)
SIZES: Dict[str, float] = {"tiny": 12.0, "small": 20.0, "medium": 40.0, "large": 80.0}


def hang_at(radius: float, hole: float) -> Tuple[float, float]:
    """A face's hanging hole's centre, from the face's centre: at the top, over the eyes."""
    return (0.0, round(radius - hang_edge(hole) - hole / 2, 3))


def word_from(hole: float) -> float:
    """Where a word's letters begin along its plate: past the hanging hole, where there
    is one, and its edge's room on each side of it."""
    return 2 * hang_edge(hole) + hole if hole else 0.0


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


class Params(BaseModel):
    """The badge: one mark on one plate, and what the router cuts it with."""

    kind: Literal["face", "word", "emoji"] = Field(
        "face", description="A face, a word, or an emoji"
    )
    face: FaceName = Field("smile", description="The face, drawn after its emoji")
    emoji: str = Field(
        "🤖",
        min_length=1,
        max_length=4,
        description="The emoji, on an emoji's round plate",
        examples=["🚀"],
        json_schema_extra={"picks": emoji_outline.NAME},
    )
    text: str = Field(
        "HELLO",
        min_length=1,
        max_length=24,
        description="The word, on a word's plate",
        json_schema_extra={"picks": "@font"},
    )
    font: FontName = Field("Liberation Sans:style=Bold", description="The word's font")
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
    heavy_stroke: float = Field(
        0.15,
        ge=0,
        le=1,
        description="A face's strokes are said to be heavy past this share of the face "
        "across: an eye's width as it starts, 0 for never",
        examples=[0.05],
    )
    heavy_gap: float = Field(
        1.0,
        ge=0,
        le=5,
        description="Two parts of a face are said to be crowded closer than this many "
        "strokes: 0 for never",
        examples=[3.0],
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


# Which fields apply to which kind (``BadgePart.applies``): what Parameters shows. A face
# and an emoji are cut on the router as well as printed, so each has the toolpath's
# three; a word is printed alone.
OF_EVERY_KIND: Tuple[str, ...] = ("kind", "thickness", "depth", "hang_hole")
OF_A_CUT: Tuple[str, ...] = ("tool", "skin", "stock_margin")
# What is said of a face's strokes, each a number a person sets.
OF_A_STROKE: Tuple[str, ...] = ("heavy_stroke", "heavy_gap")
OF_KIND: Dict[str, Tuple[str, ...]] = {
    "face": ("face", "diameter", "stroke", *OF_A_CUT, *OF_A_STROKE),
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


# Why the router does not cut a word (``cuts``), said wherever a word is offered to it.
WORD_NOT_CUT = (
    "a word is printed, not cut: its letters are a font's outlines, which the router's "
    "one end mill cannot follow -- choose a face to cut, or make the word on a printer"
)
# The fields a surface composing a badge leads with, by kind: the rest of the kind's are
# set in Parameters.
LED_WITH: Dict[str, Tuple[str, ...]] = {
    "face": ("diameter", "tool", "hang_hole"),
    "emoji": ("emoji", "diameter", "hang_hole"),
    "word": ("text", "font", "text_size", "width", "height", "hang_hole"),
}
# Each kind, as a control surface names it.
KIND_LABELS: Dict[str, str] = {"face": "🙂 Face", "word": "✎ Word", "emoji": "🤖 Emoji"}


def composing() -> Dict[str, Any]:
    """What a badge can be, for a surface that composes one and holds no table of its
    own: each kind with the fields that apply to it (``OF_KIND``, with those of every
    kind), those of them it leads with (``LED_WITH``) and whether the router cuts it; each face with its emoji and its words; each
    size by name with the numbers ``sized`` gives it; the fonts a word is drawn in; and
    an emoji's share of its plate."""
    return {
        "part": "badge",
        "kinds": [
            {
                "name": kind,
                "label": KIND_LABELS[kind],
                "fields": [*OF_EVERY_KIND, *fields],
                "shown": list(LED_WITH[kind]),
                "cut": kind != "word",
                "not_cut": WORD_NOT_CUT if kind == "word" else None,
            }
            for kind, fields in OF_KIND.items()
        ],
        "faces": [
            {"name": face, "emoji": emoji, "words": FACE_WORDS[face]}
            for face, emoji in FACES.items()
        ],
        "sizes": [{"name": name, **sized(across)} for name, across in SIZES.items()],
        "sized_for": "face",
        "fonts": list(FONTS),
        "emoji_share": EMOJI,
    }


def badge_of(p: Params) -> Badge:
    """The badge the fields say: one mark on one plate. A face is as wide as its round
    plate; an emoji is ``EMOJI`` of its round plate across; a word stands in the middle
    of what its plate has right of the hanging hole."""
    if p.kind == "word":
        return Badge(
            plate=Plate.rounded(p.width, p.height, p.thickness, p.hang_hole),
            marks=[
                Word(
                    text=p.text,
                    font=p.font,
                    size=p.text_size,
                    at=(word_from(p.hang_hole) / 2, 0.0),
                )
            ],
            depth=p.depth,
        )
    plate = Plate.round(p.diameter, p.thickness, p.hang_hole)
    if p.kind == "emoji":
        return Badge(
            plate=plate, marks=[Emoji(emoji=p.emoji, size=EMOJI * p.diameter)], depth=p.depth
        )
    return Badge(
        plate=plate, marks=[Face(face=p.face, size=p.diameter, stroke=p.stroke)], depth=p.depth
    )


# The part's field for each of a badge's own numbers (``Problem.fields``), by kind: a
# face and an emoji are sized by their plate's diameter, a word by its letters.
_FIELD: Dict[str, Dict[str, str]] = {
    "face": {
        "marks.0.size": "diameter",
        "marks.0.stroke": "stroke",
        "plate.width": "diameter",
        "plate.height": "diameter",
    },
    "emoji": {"marks.0.size": "diameter", "plate.width": "diameter", "plate.height": "diameter"},
    "word": {
        "marks.0.size": "text_size",
        "marks.0.text": "text",
        "marks.0.font": "font",
        "plate.width": "width",
        "plate.height": "height",
    },
}
_FIELD_OF_ANY = {"plate.hang_hole": "hang_hole", "plate.thickness": "thickness", "depth": "depth"}


class BadgePart(BasePart):
    """A face, a word or an emoji engraved in a plate: printed, or a face or an emoji cut
    on the router."""

    def geometry(self, params: Mapping[str, Any]) -> OpenSCADObject:
        return badge_of(Params(**params)).geometry()

    def applies(self, params: Optional[Mapping[str, object]] = None) -> Set[str]:
        """The fields of the kind chosen, and those every kind has (``OF_KIND``)."""
        return {*OF_EVERY_KIND, *OF_KIND[Params(**(params or {})).kind]}

    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        return badge_of(Params(**(params or {}))).bounds()

    def composing(self, params: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        """What a badge can be (``composing``): the same whatever its numbers."""
        return composing()

    def problems(
        self,
        params: Optional[Mapping[str, Any]] = None,
        nozzle: Optional[float] = None,
        mesh=None,
        bed: Optional[Tuple[float, float]] = None,
    ) -> List[Problem]:
        """What is wrong with the badge as drawn at ``params``, each naming the part's
        own fields: read from its ink, for the nozzle that prints it (``nozzle``, across;
        the part's own where none is named) and the end mill it names (``tool``). With
        ``mesh``, the triangles it rendered to, what is wrong with that too."""
        p = Params(**(params or {}))
        bore = nozzle or (self.print_settings.nozzle_diameter if self.print_settings else None)
        names = {**_FIELD[p.kind], **_FIELD_OF_ANY, "tool": "tool"}
        found = badge_of(p).problems(
            nozzle=bore, tool=p.tool, heavy_stroke=p.heavy_stroke, heavy_gap=p.heavy_gap
        )
        if mesh is not None:
            found = [*found, *mesh_problems(mesh)]
        box = self.get_bounds(p.model_dump()).max_point
        if bed is not None and (box.x > bed[0] + 1e-6 or box.y > bed[1] + 1e-6):
            found.append(
                Problem(
                    kind="off_bed",
                    says=f"the plate is {box.x:g} by {box.y:g} mm, larger than the "
                    f"{bed[0]:g} by {bed[1]:g} mm it is made on",
                    fields=["plate.width", "plate.height"],
                )
            )
        return [
            problem.model_copy(
                update={
                    "fields": list(dict.fromkeys(names[f] for f in problem.fields if f in names))
                }
            )
            for problem in found
        ]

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
            raise Refused(WORD_NOT_CUT)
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


def emoji_lines(p: Params) -> List[List[Tuple[float, float]]]:
    """The emoji's closed lines on its plate, about the plate's centre, each ending
    where it began: the emoji ``EMOJI`` of the plate's diameter across."""
    return Emoji(emoji=p.emoji, size=EMOJI * p.diameter).lines()


def create(root: Path) -> BasePart:
    return BadgePart(
        name="badge",
        source_file=root / "parts" / "badge" / "badge.scad",
        description="A face, a word or an emoji engraved in a plate: printed, or a face or an "
        "emoji cut on the router (Python parametric)",
        params_model=Params,
        category="misc",
        tags=["badge", "emoji", "text", "router", "cnc", "python"],
        readme_path=root / "parts" / "badge" / "README.md",
        preview_color=Color.from_hex("#f2c230"),
        # printer_1's nozzle and layers; three lines to a wall.
        print_settings=PrintSettings(
            nozzle_diameter=0.4, layer_height=0.2, wall_thickness=1.2, tolerance=0.2
        ),
        presets=PRESETS,
        # Drawn by apothecary/badges from the fonts copied in.
        built_from=("badges", "emoji_outline.py", "fonts"),
    )


DEFAULT = create(ROOT)
