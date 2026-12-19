"""Several badges as one part, beside the single badge (``badge.py``).

``made`` says how: ``plate``, several marks engraved in one plate; ``batch``, separate
badges laid out for one job, a gap between them; ``joined``, separate badges held as one
piece. A batch is arranged here: the part lays its badges out and is one file of several
solids, which a printer is given whole.

One plate has ``marks``, each a face, a word or an emoji with its size, on a plate of
the set's own numbers. A batch and a joined piece are a grid of ``columns`` by ``rows``
cells (``cells``). A cell is the badge ``badges`` holds at its place, where it holds one:
the single badge's own fields, so every badge of a set can have its own numbers. Every
other cell is a small emoji badge, taking the next of ``emoji`` as ``fill`` says. Either list is laid in a
row, in a grid read as a page is, or placed, and each mark or badge has an ``at`` that
moves it from where the layout puts it and a ``turn`` about its own middle: a set is
arranged by hand as well as by rule.

Joined, ``join`` says by what, each a choice with its own numbers: ``tabs``, thin and
narrow at the bottom between neighbours, to be snapped or cut after; ``bars``, as thick
as the plates, so the piece stays one; ``overlap``, each plate standing into the next;
``runner``, a strip below each row with a stub up to each badge. ``pairs`` names the
badges a tab or a bar joins, as ``1-2 2-3``, where the layout's own neighbours are not
what is wanted.

It is built in Python from ``apothecary/badges`` (``made_of``), as the badge is, and
says what is wrong with it as drawn (``problems``): each badge's or mark's own problems,
badges that touch, a join finer than the nozzle, a tool that does not pass between two
plates, and a set larger than the bed or stock whose size it is handed.

On the router the set is cut from one piece of stock (``cuts``): each badge's or mark's
own engraving where it stands, turned with it, then the outline. A batch has each badge
cut round. A joined piece is cut as ``hold`` says: ``drawn``, the piece as it is drawn,
each plate cut round with the cut rising over every tab so the tab drawn is the tab
left, or once round the whole edge of bars, overlapping plates or a runner; or ``skin``,
each plate cut round down to a skin, which holds the pieces, the join not cut. A word is
not cut, as a single badge's is not.

A list has no editor in the page's Parameters: the lists are for the Badge window, and
at the command line ``-p`` takes either as JSON.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Literal, Mapping, Optional, Set, Tuple, Union

from pydantic import BaseModel, Field, field_validator, model_validator

from apothecary.badges import (
    Badge,
    BadgeSet,
    Emoji,
    Face,
    Plate,
    Problem,
    Stood,
    Word,
    laid,
    mesh_problems,
)
from apothecary.badges.marks import Mark
from apothecary.badges.marks import Path as PathMark
from apothecary.badges.sets import ringed
from apothecary.core import OpenSCADObject
from apothecary.models import BoundingBox3D, Color, PrintSettings

from . import badge as single
from .base import BasePart, Preset
from .skeleton import ROOT

MM = {"unit": "mm"}

Made = Literal["plate", "batch", "joined", "plates"]
# The most badges a set holds, and marks one plate holds.
MOST = 24


class OnePlate(BaseModel):
    """One plate of a batch of plates, composed by itself: its own middle word, its ring's
    emoji or letters in order, and their numbers. Written out place by place, as
    `⭐🌙🌸⭐🌙⭐`, one place of its ring is swapped alone."""

    kind: Literal["plate"] = "plate"
    centre: str = Field(
        "", max_length=60, description="Its middle word",
        json_schema_extra={"picks": "+Liberation Sans:style=Bold"},
    )  # fmt: skip
    ring: str = Field(
        "",
        max_length=96,
        description="The emoji or letters round its ring, in order, repeated to fill "
        "`ring_count`; empty for its middle word alone",
        json_schema_extra={"picks": "+Noto Emoji"},
    )
    ring_count: int = Field(
        0, ge=0, le=MOST, description="How many go round: 0 for each of the ring once"
    )
    ring_size: float = Field(12.0, gt=0, le=200, description="Each round its ring", json_schema_extra=MM)
    centre_size: float = Field(16.0, gt=0, le=200, description="Its middle word, high", json_schema_extra=MM)


class OneBadge(single.Params):
    """One badge of a set: the single badge's own fields, and where it stands. Its
    ``tool``, ``skin`` and ``stock_margin`` are the set's, which is cut as one."""

    at: Tuple[float, float] = Field(
        (0.0, 0.0), description="Moved this far from where the layout puts it"
    )
    turn: float = Field(0.0, description="Turned about its own middle, anticlockwise, degrees")


def _a_list(value: Any) -> Any:
    """A list given as JSON text, as ``-p`` hands it over, read as the list it says."""
    if not isinstance(value, str):
        return value
    try:
        read = json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError(f'a list as JSON, such as [{{"kind": "emoji"}}]: {exc}') from None
    if not isinstance(read, list):
        raise ValueError("a list as JSON: [ ... ]")
    return read


# A cell's badge where ``badges`` holds none: a small emoji badge. The set as it starts
# is a grid of one row of three, its emoji these; for one plate, three marks.
SMALL = {"diameter": 30.0, "thickness": 3.0, "depth": 1.0}
EMOJI = "😀🤖🚀"
# What joins one emoji's characters into one: a zero-width joiner, a variation selector,
# a skin's tone, and a keycap.
_JOINED_ON = {"\u200d", "\ufe0e", "\ufe0f", "\u20e3", *map(chr, range(0x1F3FB, 0x1F400))}


def each_emoji(text: str) -> List[str]:
    """The emoji ``text`` holds, in order: written together or apart by spaces, each
    with what joins its characters into one kept with it."""
    found: List[str] = []
    joining = False
    for ch in text:
        if ch.isspace() or ch == ",":
            joining = False
            continue
        if found and (joining or ch in _JOINED_ON):
            found[-1] += ch
            joining = ch == "\u200d"
            continue
        found.append(ch)
        joining = False
    return found

MARKS = [
    {"kind": "emoji", "emoji": "🚀", "size": 30.0},
    {"kind": "word", "text": "GO", "size": 18.0},
    {"kind": "face", "face": "grin", "size": 36.0, "stroke": 3.0},
]


class Params(BaseModel):
    """The set: how it is made, what it holds, how that is laid out, and what joins it."""

    made: Made = Field(
        "batch",
        description="Marks on one plate, a batch, badges joined, or a batch of plates each "
        "laid out as one plate is, a wreath its own middle word",
    )
    plates: List[Optional[OnePlate]] = Field(
        default_factory=list,
        max_length=MOST,
        description="A batch of plates' plates composed by themselves, each by its "
        "place, null where a plate is the set's own",
        examples=[[None, {"kind": "plate", "centre": "BEN", "ring": "🌸"}]],
    )
    centres: str = Field(
        "ONE, TWO, THREE, FOUR",
        max_length=400,
        description="A batch of plates' middle words, one for each plate in order, apart by "
        "commas; a plate past them takes the words' own middle word, or none",
        examples=["ANNA, BEN, CLEO, DEV"],
    )
    badges: List[Optional[OneBadge]] = Field(
        default_factory=list,
        max_length=MOST,
        description="A batch's or a joined piece's cells changed by hand, each by its "
        "place, with its own numbers; null where a cell is the grid's own",
        examples=[[{"kind": "emoji", "emoji": "⭐", **SMALL}, None, {"kind": "emoji", **SMALL}]],
    )
    rows: int = Field(1, ge=1, le=12, description="A batch's or a joined piece's rows of cells")
    emoji: str = Field(
        EMOJI,
        min_length=1,
        max_length=96,
        description="The emoji the grid's cells take in order, together or apart by spaces",
        examples=["⭐ 🌙"],
    )
    fill: Literal["cycle", "last"] = Field(
        "cycle",
        description="A cell past the emoji given: the emoji again from the first, or the "
        "last one again",
    )
    marks: List[Optional[Mark]] = Field(
        default_factory=lambda: Params._marks(MARKS),
        max_length=MOST,
        description="One plate's marks: each a face, a word, an emoji or a path. With "
        "`ring_word` or `centre_word`, the marks changed by hand, each by its place, null "
        "where a mark is the words' own",
        examples=[[{"kind": "emoji", "emoji": "⭐", "size": 24.0}, {"kind": "word", "text": "HI"}]],
    )
    ring_word: str = Field(
        "",
        max_length=200,
        description="One plate's ring: its letters or emoji round it in order, or the word "
        "whole, as `ring_of` says. With `centre_word`, the plate's marks are the two "
        "words'; both empty for the marks as listed",
        examples=["LOVE", "⭐🌙"],
        json_schema_extra={"picks": "+Noto Emoji"},
    )
    centre_word: str = Field(
        "",
        max_length=200,
        description="One plate's middle word, spaces and all, in a batch of plates the "
        "middle of a plate `centres` names none for; empty for a ring alone",
        examples=["HOME", "Family'27"],
        json_schema_extra={"picks": "+Liberation Sans:style=Bold"},
    )
    ring_of: Literal["letters", "word"] = Field(
        "letters",
        description="What goes round the ring: `ring_word`'s letters or emoji, or "
        "`ring_word` whole, repeated `ring_count` times",
    )
    ring_count: int = Field(
        0, ge=0, le=MOST,
        description="How many go round: the ring word's letters or emoji repeated in "
        "order to fill it, or the word that many times; 0 for each letter once, or the "
        "word eight times",
    )  # fmt: skip
    ring_size: float = Field(
        12.0, gt=0, le=200, description="Each mark round the ring, high or across",
        json_schema_extra=MM,
    )  # fmt: skip
    centre_size: float = Field(
        16.0, gt=0, le=200, description="The middle mark, high or across", json_schema_extra=MM
    )
    edge: Literal["square", "rounded", "domed"] = Field(
        "square",
        description="One plate's top edge: square, rounded over, or the top domed",
    )
    edge_size: float = Field(
        1.5, gt=0, le=20,
        description="A rounded edge's radius, or a dome's height in the middle",
        json_schema_extra=MM,
    )  # fmt: skip
    edge_cut: Literal["stairs", "ball"] = Field(
        "stairs",
        description="How the router cuts a rounded or domed edge: in stairs with the flat "
        "end mill fitted, or in fine passes with a ball-nose bit of `tool`'s width",
    )
    edge_step: float = Field(
        0.25, ge=0.05, le=2,
        description="How high each stair of a rounded or domed edge is on the router: a "
        "ball-nose's passes are half as high",
        json_schema_extra=MM,
    )  # fmt: skip
    marks_are: Literal["engraved", "raised"] = Field(
        "engraved",
        description="One plate's marks cut into it, or standing up from it in relief, "
        "`depth` high",
    )
    plate: Literal["round", "rounded"] = Field("rounded", description="One plate's shape")
    width: float = Field(
        160.0, ge=10, le=400, description="One plate, wide; a round one, across",
        json_schema_extra=MM,
    )  # fmt: skip
    height: float = Field(50.0, ge=6, le=400, description="One plate, high", json_schema_extra=MM)
    thickness: float = Field(
        4.0, ge=0.6, le=40, description="One plate's thickness", json_schema_extra=MM
    )
    depth: float = Field(
        1.2, gt=0, le=20, description="How deep one plate's marks are engraved",
        json_schema_extra=MM,
    )  # fmt: skip
    hang_hole: float = Field(
        0.0, ge=0, le=10, description="A hole through one plate to hang it by: 0 for none",
        json_schema_extra=MM,
    )  # fmt: skip
    lay: Literal["row", "grid", "ring", "placed"] = Field(
        "grid",
        description="In a row, in a grid read as a page is, round a ring, or each where its "
        "`at` says",
    )
    ring_radius: float = Field(
        0.0, ge=0, le=400,
        description="The ring's radius, to the middle of each round it: 0 for in from a "
        "round plate's rim by `gap`, or the least that holds them `gap` apart",
        json_schema_extra=MM,
    )  # fmt: skip
    ring_start: float = Field(
        90.0, ge=-360, le=360,
        description="Where the first round the ring stands, degrees: 90 is the top, the "
        "rest clockwise",
    )  # fmt: skip
    ring_face: Literal["outward", "upright", "inward"] = Field(
        "outward", description="Each round the ring turned: its top away from the middle, "
        "not turned, or toward the middle"
    )
    centre: bool = Field(True, description="On a ring, the first stands in the middle")
    columns: int = Field(3, ge=1, le=12, description="A grid's columns")
    gap: float = Field(
        4.0, ge=-50, le=100, description="Between one and the next", json_schema_extra=MM
    )
    join: Literal["tabs", "bars", "overlap", "runner"] = Field(
        "tabs", description="What joins the badges of a joined piece"
    )
    tab_width: float = Field(2.0, ge=0.2, le=20, description="A tab, wide", json_schema_extra=MM)
    tab_thickness: float = Field(
        0.6, ge=0.1, le=10, description="A tab, thick, from the bottom", json_schema_extra=MM
    )
    bar_width: float = Field(6.0, ge=0.2, le=50, description="A bar, wide", json_schema_extra=MM)
    overlap: float = Field(
        6.0, gt=0, le=100, description="How far each plate stands into the next",
        json_schema_extra=MM,
    )  # fmt: skip
    runner_width: float = Field(
        4.0, ge=0.4, le=30, description="The runner's strip, wide", json_schema_extra=MM
    )
    runner_off: float = Field(
        4.0, ge=0.2, le=50, description="How far the runner stands off the plates",
        json_schema_extra=MM,
    )  # fmt: skip
    stub_width: float = Field(
        3.0, ge=0.2, le=20, description="A stub from the runner to a badge, wide",
        json_schema_extra=MM,
    )  # fmt: skip
    pairs: str = Field(
        "",
        max_length=200,
        description="The badges a tab or a bar joins, as 1-2 2-3; the layout's own "
        "neighbours where left empty",
        examples=["1-3"],
    )
    tool: float = Field(
        3.0, ge=0.5, le=12, description="The router's end mill, across", json_schema_extra=MM
    )
    hold: Literal["drawn", "skin"] = Field(
        "drawn",
        description="How the router holds a joined piece: cut as drawn, its tabs left, or "
        "each plate cut round down to a skin",
    )
    skin: float = Field(
        0.0, ge=0, le=1,
        description="Left under what is cut round, so it stays in its stock: 0 cuts it "
        "free (the router's)",
        json_schema_extra=MM,
    )  # fmt: skip
    stock_margin: float = Field(
        8.0, ge=0, le=50, description="Stock beyond the set on every side (the router's)",
        json_schema_extra=MM,
    )  # fmt: skip
    heavy_stroke: float = Field(
        0.15, ge=0, le=1,
        description="On one plate, a face's strokes are said to be heavy past this share "
        "of the face across: 0 for never",
        examples=[0.05],
    )  # fmt: skip
    heavy_gap: float = Field(
        1.0, ge=0, le=5,
        description="On one plate, two parts of a face are said to be crowded closer than "
        "this many strokes: 0 for never",
        examples=[3.0],
    )  # fmt: skip

    @staticmethod
    def _marks(given: List[dict]) -> List[Any]:
        kinds = {"face": Face, "word": Word, "emoji": Emoji}
        return [kinds[m["kind"]](**m) for m in given]

    @field_validator("badges", "marks", "plates", mode="before")
    @classmethod
    def _a_list_as_json_too(cls, value: Any) -> Any:
        return _a_list(value)

    @field_validator("pairs")
    @classmethod
    def _pairs_as_they_are_written(cls, pairs: str) -> str:
        joined(pairs)  # ValueError, in words, for what is no pair
        return pairs

    @field_validator("emoji")
    @classmethod
    def _emoji_each_one(cls, emoji: str) -> str:
        if not each_emoji(emoji):
            raise ValueError("at least one emoji, such as 😀🤖🚀")
        return emoji

    @model_validator(mode="after")
    def _words_make_the_marks(self) -> "Params":
        # With words, the marks the part ships with are no marks changed by hand.
        if self.worded and self.marks == Params._marks(MARKS):
            self.marks = []
        return self

    @model_validator(mode="after")
    def _cells_at_most(self) -> "Params":
        if self.made == "plates" and self.columns * self.rows > MOST:
            raise ValueError(
                f"{self.columns * self.rows} plates: a set holds {MOST} at most, as columns "
                "by rows"
            )
        if self.made not in ("plate", "plates") and len(self.cells()) > MOST:
            raise ValueError(
                f"{len(self.cells())} cells: a set holds {MOST} at most, as columns by rows"
            )
        return self

    @property
    def worded(self) -> bool:
        """Whether a ring word or a middle word makes one plate's marks."""
        return bool(self.ring_word.strip() or self.centre_word.strip())

    def items(self) -> List[Any]:
        """One plate's marks: with a ring or a middle word, the words' own (``worded``),
        each replaced by the mark ``marks`` holds at its place; else the marks as listed."""
        if not self.worded:
            return [m for m in self.marks if m is not None]
        own = worded(self)
        count = max(len(own), len(self.marks))
        return [
            self.marks[i] if i < len(self.marks) and self.marks[i] is not None else own[i]
            for i in range(count)
            if i < len(own) or (i < len(self.marks) and self.marks[i] is not None)
        ]

    def cells(self) -> List[OneBadge]:
        """A batch's or a joined piece's badges, one for each cell of its grid: the badge
        ``badges`` holds at that place, or a small emoji badge taking the next emoji. A
        list longer than the grid adds its cells after it."""
        emoji = each_emoji(self.emoji)
        count = max(self.columns * self.rows, len(self.badges))
        out: List[OneBadge] = []
        for i in range(count):
            given = self.badges[i] if i < len(self.badges) else None
            if given is not None:
                out.append(given)
                continue
            which = emoji[i % len(emoji)] if self.fill == "cycle" else emoji[min(i, len(emoji) - 1)]
            out.append(OneBadge(kind="emoji", emoji=which, **SMALL))
        return out


def _one(token: str, size: float) -> Any:
    """A word or an emoji as a mark: an emoji the font draws, else a word."""
    from apothecary import emoji_outline

    try:
        emoji_outline.one(token)
        return Emoji(emoji=token, size=size)
    except ValueError:
        return Word(text=token, size=size)


def worded(p: "Params") -> List[Any]:
    """The marks the two words make: the middle word in the middle, first, and round it
    the ring word's letters or emoji, one mark each, repeated in order to fill
    ``ring_count`` where it is more than none, or the ring word whole ``ring_count`` times
    (eight for none). A ring word alone goes round with nothing in the middle, and a
    middle word alone stands with no ring."""
    ring, middle = p.ring_word.strip(), p.centre_word.strip()
    if not ring:
        return [_one(middle, p.centre_size)] if middle else []
    if p.ring_of == "letters":
        listed = each_emoji(ring)
        count = p.ring_count or len(listed)
        around = [_one(listed[i % len(listed)], p.ring_size) for i in range(count)]
    else:
        around = [_one(ring, p.ring_size) for _ in range(p.ring_count or 8)]
    return ([_one(middle, p.centre_size)] if middle else []) + around


def _held(listed: List[Any], i: int) -> bool:
    """Whether the item at place ``i`` was changed by hand: held in its list there."""
    return i < len(listed) and listed[i] is not None


def joined(pairs: str) -> Optional[List[Tuple[int, int]]]:
    """The pairs a text names, each counted from nought: ``1-2 2-3`` is (0, 1), (1, 2).
    None for no text: the layout's own neighbours."""
    words = pairs.replace(",", " ").split()
    if not words:
        return None
    found = []
    for word in words:
        match = re.fullmatch(r"(\d+)-(\d+)", word)
        if not match or "0" in (match.group(1), match.group(2)):
            raise ValueError(
                f"{word!r} is no pair of badges: two of their places joined by a dash, as 1-2"
            )
        found.append((int(match.group(1)) - 1, int(match.group(2)) - 1))
    return found


def footprint(mark) -> Tuple[float, float]:
    """The room a mark takes where marks are laid out: a face the circle it is drawn for,
    a word or an emoji the box round its ink once turned."""
    if isinstance(mark, Face):
        return (mark.size, mark.size)
    box = mark.ink().turned(mark.turn).box() or (0.0, 0.0, 0.0, 0.0)
    return (box[2] - box[0], box[3] - box[1])


def composed(p: Params, i: int) -> OnePlate:
    """Plate ``i`` of a batch of plates as it is composed: the plate ``plates`` holds at
    its place, or the set's own, its ring the set's first word and its middle word its
    own from ``centres``."""
    if i < len(p.plates) and p.plates[i] is not None:
        return p.plates[i]
    middles = [w.strip() for w in p.centres.split(",") if w.strip()]
    return OnePlate(
        centre=middles[i] if i < len(middles) else p.centre_word.strip(),
        ring=p.ring_word.strip(),
        ring_count=p.ring_count,
        ring_size=p.ring_size,
        centre_size=p.centre_size,
    )


def plate_of(p: Params, i: int) -> Params:
    """Plate ``i`` of a batch of plates: the set's own one plate, laid round a ring of
    its composed ring, its composed middle word in the middle (``composed``)."""
    one = composed(p, i)
    ring, middle = one.ring.strip(), one.centre.strip()
    p = p.model_copy(
        update={"ring_count": one.ring_count, "ring_size": one.ring_size, "centre_size": one.centre_size}
    )
    if not ring:
        # No ring: the plate is its middle word alone, standing in its middle.
        return Params(
            **{
                **p.model_dump(
                    exclude={"made", "lay", "centres", "badges", "marks", "ring_word", "centre_word", "plates"}
                ),
                "made": "plate",
                "lay": "placed",
                "marks": [{"kind": "word", "text": middle, "size": p.centre_size}] if middle else [],
            }
        )
    return Params(
        **{
            **p.model_dump(exclude={"made", "lay", "centres", "badges", "marks", "plates"}),
            "made": "plate",
            "lay": "ring",
            "ring_word": ring,
            "centre_word": middle,
        }
    )


def made_of(p: Params) -> Union[Badge, BadgeSet]:
    """What the fields say: one badge of several marks, or a set of badges."""
    if p.made == "plates":
        # Each plate laid out as one plate is, stood as a batch's badges are.
        plates = [made_of(plate_of(p, i)) for i in range(p.columns * p.rows)]
        return BadgeSet(
            badges=[Stood(badge=b) for b in plates],
            lay="grid" if p.lay == "ring" else p.lay,
            columns=p.columns,
            gap=p.gap,
        )
    if p.made == "plate":
        plate = (
            Plate.round(p.width, p.thickness, p.hang_hole)
            if p.plate == "round"
            else Plate.rounded(p.width, p.height, p.thickness, p.hang_hole)
        ).model_copy(update={"edge": p.edge, "edge_size": p.edge_size})
        given = p.items()
        sizes = [footprint(m) for m in given]
        if p.lay == "ring":
            middle = p.centre and bool(p.centre_word.strip()) if p.worded else p.centre
            radius = p.ring_radius
            if not radius and p.plate == "round" and sizes[1 if middle else 0 :]:
                # A round plate's ring stands in from its rim by the gap, as a coin's
                # letters do, where that holds them clear of the middle; else as close
                # in as holds them, which says what is wrong.
                reach = max(max(w, h) for w, h in sizes[1 if middle else 0 :])
                least = ringed(sizes, 0.0, p.gap, p.ring_start, middle, p.ring_face)[2]
                radius = max(least, p.width / 2 - reach / 2 - p.gap)
            base, turns, _ = ringed(sizes, radius, p.gap, p.ring_start, middle, p.ring_face)
        else:
            base, turns = laid(sizes, p.lay, p.columns, p.gap), [0.0] * len(given)
        marks = [
            mark.model_copy(
                update={"at": (x + mark.at[0], y + mark.at[1]), "turn": mark.turn + turned}
            )
            for mark, (x, y), turned in zip(given, base, turns, strict=True)
        ]
        return Badge(plate=plate, marks=marks, depth=p.depth, raised=p.marks_are == "raised")
    stood = [Stood(badge=single.badge_of(b), at=b.at, turn=b.turn) for b in p.cells()]
    lay, pairs = p.lay, joined(p.pairs)
    if p.lay == "ring":
        # Round a ring, each stands where the ring puts it, moved by its own at and
        # turned by its own turn as well; the ring's neighbours are joined round it.
        base, turns, _ = ringed(
            [s.box() for s in stood], p.ring_radius, p.gap, p.ring_start, p.centre, p.ring_face
        )
        stood = [
            s.model_copy(update={"at": (x + s.at[0], y + s.at[1]), "turn": s.turn + t})
            for s, (x, y), t in zip(stood, base, turns, strict=True)
        ]
        lay = "placed"
        if pairs is None:
            first = 1 if p.centre else 0
            ring = list(range(first, len(stood)))
            pairs = [(a, b) for a, b in zip(ring, ring[1:] + ring[:1], strict=True) if a != b]
            if p.centre and ring:
                pairs = [(0, first), *pairs]
    try:
        return BadgeSet(
            badges=stood,
            lay=lay,
            columns=p.columns,
            gap=p.gap,
            joined=p.made == "joined",
            join=p.join,
            tab_width=p.tab_width,
            tab_thickness=p.tab_thickness,
            bar_width=p.bar_width,
            overlap=p.overlap,
            runner_width=p.runner_width,
            runner_off=p.runner_off,
            stub_width=p.stub_width,
            pairs=pairs,
        )
    except ValueError as refused:
        # The set's own words, out of the model's report of them.
        lines = [line.strip() for line in str(refused).splitlines()]
        said = next((line for line in lines if line.startswith("Value error, ")), lines[0])
        raise ValueError(said.removeprefix("Value error, ").split(" [type=")[0]) from None


# Which fields apply (``BadgeSetPart.applies``): what Parameters shows. One plate has its
# own plate's numbers and its marks; a batch and a joined piece their badges; a joined
# piece its join, and of the join's numbers those of the join chosen.
OF_EVERY: Tuple[str, ...] = ("made", "lay", "tool", "skin", "stock_margin")
OF_MADE: Dict[str, Tuple[str, ...]] = {
    "plate": (
        "marks", "ring_word", "centre_word", "plate", "width", "height", "thickness", "depth", "hang_hole",
        "gap", "heavy_stroke", "heavy_gap", "marks_are", "edge",
    ),
    "batch": ("badges", "rows", "columns", "emoji", "fill", "gap"),
    "joined": ("badges", "rows", "columns", "emoji", "fill", "join", "hold"),
    "plates": (
        "plates", "ring_word", "centre_word", "centres", "rows", "columns", "gap", "plate", "width", "height",
        "thickness", "depth", "hang_hole", "marks_are", "ring_of", "ring_count",
        "ring_size", "centre_size", "ring_radius", "ring_start", "ring_face", "centre",
        "heavy_stroke", "heavy_gap", "edge",
    ),
}  # fmt: skip
OF_JOIN: Dict[str, Tuple[str, ...]] = {
    "tabs": ("gap", "tab_width", "tab_thickness", "pairs"),
    "bars": ("gap", "bar_width", "pairs"),
    "overlap": ("overlap",),
    "runner": ("gap", "runner_width", "runner_off", "stub_width"),
}

PRESETS: Dict[str, Preset] = {
    "plate": Preset(
        params={"made": "plate"},
        description="several marks engraved in one plate",
        label="▭ One plate",
    ),
    "batch": Preset(
        params={"made": "batch"},
        description="separate badges laid out for one job, a gap between them",
        label="⁞ Batch",
    ),
    "grid": Preset(
        params={"made": "batch", "columns": 4, "rows": 2, "emoji": "⭐🌙"},
        description="a batch of four by two, its cells taking the emoji in order",
        label="⊞ Grid",
    ),
    "ring": Preset(
        params={
            "made": "plate", "plate": "round", "width": 100, "lay": "ring",
            "ring_word": "LOVE", "centre_word": "HOME", "centre_size": 12, "edge": "rounded",
        },  # fmt: skip
        description="a ring word's letters round a round plate, a middle word in its "
        "middle",
        label="◯ Ring",
    ),
    "wreath": Preset(
        params={
            "made": "plate", "plate": "round", "width": 100, "lay": "ring",
            "ring_word": "⭐", "centre_word": "WISH", "ring_of": "word", "ring_count": 8, "ring_size": 14,
            "centre_size": 12,
        },  # fmt: skip
        description="an emoji round a round plate eight times, a word in the middle",
        label="❀ Wreath",
    ),
    "wreaths": Preset(
        params={
            "made": "plates", "plate": "round", "width": 80, "columns": 4, "rows": 1,
            "ring_word": "⭐🌙", "ring_count": 6, "ring_size": 9, "centre_size": 10,
            "centres": "ONE, TWO, THREE, FOUR", "gap": 6, "tool": 1,
        },  # fmt: skip
        description="a row of four wreaths, the same emoji round each, a word of its own "
        "in each middle",
        label="⁘ Wreaths",
    ),
    **{
        join: Preset(
            params={"made": "joined", "join": join},
            description=f"badges joined into one piece by {words}",
            label=f"⧉ {join.capitalize()}",
        )
        for join, words in (
            ("tabs", "thin tabs, to be snapped or cut after"),
            ("bars", "bars as thick as the plates"),
            ("overlap", "their plates standing into one another"),
            ("runner", "a runner below each row"),
        )
    },
}


# The set's own fields that lay it out, which a surface composing a set offers beside
# its list (``BadgeSetPart.set_of``): those of them that apply at its numbers.
LAYOUT: Tuple[str, ...] = (
    "made", "ring_word", "centre_word", "centres", "lay", "columns", "rows", "emoji", "fill", "ring_of", "ring_count",
    "ring_size", "centre_size", "ring_radius", "ring_start", "ring_face", "centre", "gap",
    "marks_are", "edge", "edge_size", "join", "hold",
)  # fmt: skip
# What `+` adds: a small emoji badge, or an emoji mark.
NEW_BADGE: Dict[str, Any] = {"kind": "emoji", "emoji": "⭐", **SMALL}
NEW_MARK: Dict[str, Any] = {"kind": "emoji", "emoji": "⭐", "size": 24.0}
# Which of a mark's fields apply to each kind; its place and its turn are every kind's.
OF_A_MARK: Dict[str, Tuple[str, ...]] = {
    "face": ("face", "size", "stroke"),
    "word": ("text", "font", "size"),
    "emoji": ("emoji", "size"),
    "path": ("d", "size"),
}


def label_of(item: Any) -> str:
    """What a badge or a mark is called in a list: its emoji, its word, or the emoji its
    face is drawn after."""
    if item.kind == "word":
        return item.text
    if item.kind == "path":
        return "✎"
    if item.kind == "plate":
        return item.centre or item.ring[:2] or "·"
    return item.emoji if item.kind == "emoji" else single.FACES[item.face]


def composing(made: str) -> Dict[str, Any]:
    """What one item of the set can be: a badge of a batch or a joined piece is the
    single badge less what the set cuts it with, and one plate's mark a face, a word or
    an emoji at a size. Every field of an item is shown where it is composed: Parameters
    has no editor for a list. A batch of plates' item is a plate, its own middle word,
    ring and numbers."""
    whole = single.composing()
    if made == "plates":
        fields = ["centre", "ring", "ring_count", "ring_size", "centre_size"]
        return {
            **whole,
            "part": "badge_set",
            "of_a_set": True,
            "kinds": [
                {"name": "plate", "label": "◎ Plate", "fields": ["kind", *fields], "shown": fields,
                 "cut": True, "not_cut": None}
            ],  # fmt: skip
            "faces": [],
            "sizes": [],
            "sized_for": None,
        }
    if made != "plate":
        cut = set(single.OF_A_CUT)
        kinds = []
        for kind in whole["kinds"]:
            fields = [name for name in kind["fields"] if name not in cut]
            # Its kind is chosen by the kinds' own buttons, not shown as a field.
            shown = [name for name in fields if name != "kind"]
            kinds.append({**kind, "fields": fields, "shown": shown})
        return {**whole, "part": "badge_set", "of_a_set": True, "kinds": kinds}
    # Every mark of one plate is cut: a word's letters as grooves the end mill follows
    # (cuts), as a face's and an emoji's lines are.
    kinds = [
        {
            **kind,
            "fields": list(OF_A_MARK[kind["name"]]),
            "shown": list(OF_A_MARK[kind["name"]]),
            "cut": True,
            "not_cut": None,
        }
        for kind in whole["kinds"]
    ]
    # A path is one plate's mark alone: an SVG path's data, or an SVG file's, cut as an
    # emoji's lines are.
    kinds.append(
        {
            "name": "path",
            "label": "◇ Path",
            "fields": list(OF_A_MARK["path"]),
            "shown": list(OF_A_MARK["path"]),
            "cut": True,
            "not_cut": None,
        }
    )
    return {
        **whole,
        "part": "badge_set",
        "of_a_set": True,
        "kinds": kinds,
        "sizes": [],
        "sized_for": None,
    }


class BadgeSetPart(BasePart):
    """Marks on one plate, a batch of badges, or badges joined into one piece."""

    def geometry(self, params: Mapping[str, Any]) -> OpenSCADObject:
        return made_of(Params(**params)).geometry()

    def get_bounds(self, params: Optional[Dict] = None) -> BoundingBox3D:
        return made_of(Params(**(params or {}))).bounds()

    def applies(self, params: Optional[Mapping[str, object]] = None) -> Set[str]:
        """The fields of the way it is made, of its layout and of the join chosen."""
        p = Params(**(params or {}))
        said = {*OF_EVERY, *OF_MADE[p.made]}
        if p.lay == "grid":
            said.add("columns")
        if p.lay == "ring":
            said.update(("ring_radius", "ring_start", "ring_face", "centre"))
        if p.made == "plate" and p.worded:
            said.update(("ring_of", "ring_count", "ring_size", "centre_size"))
        if p.made in ("plate", "plates") and p.edge != "square":
            said.update(("edge_size", "edge_cut", "edge_step"))
        if p.made == "joined":
            said.update(OF_JOIN[p.join])
        return said

    def composing(self, params: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        """What one item of the set can be at ``params`` (``composing``)."""
        return composing(Params(**(params or {})).made)

    def set_of(self, params: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
        """The set at ``params``: one plate's marks or the badges of a batch or a joined
        piece, each with the box it stands in, in the set's frame (its box's front-left
        corner is the origin); the pairs a tab or a bar joins; and what a surface needs
        to compose it."""
        from .params import model_fields

        p = Params(**(params or {}))
        made = made_of(p)
        applies = self.applies(p.model_dump())
        if isinstance(made, Badge):
            mx, my = made.middle
            boxes = []
            for mark in made.marks:
                wide, high = footprint(mark)
                x, y = mark.at[0] + mx, mark.at[1] + my
                boxes.append((x - wide / 2, y - high / 2, x + wide / 2, y + high / 2))
            given, size, pairs = p.items(), (made.plate.width, made.plate.height), []
            seen: Dict[str, Any] = {}
            for model in (Face, Word, Emoji, PathMark):
                for field in model_fields(model):
                    seen.setdefault(field.name, field)
            fields = [field for name, field in seen.items() if name != "kind"]
        else:
            ox, oy = made.origin
            boxes = []
            for i in range(len(made.badges)):
                x0, y0, x1, y1 = made.plate(i).box()
                boxes.append((x0 + ox, y0 + oy, x1 + ox, y1 + oy))
            x0, y0, x1, y1 = made.box()
            if p.made == "plates":
                # A plate is chosen by its middle word and composed in the Badge window:
                # its own middle word, ring and numbers, held at its place once changed.
                given = [composed(p, i) for i in range(len(made.badges))]
                size, pairs, fields = (x1 - x0, y1 - y0), [], model_fields(OnePlate)
            else:
                given, size, pairs = p.cells(), (x1 - x0, y1 - y0), made.joins()
                fields = model_fields(OneBadge)
        return {
            "part": self.name,
            "field": {"plate": "marks", "plates": "plates"}.get(p.made, "badges"),
            "item": {"plate": "mark", "plates": "plate"}.get(p.made, "badge"),
            "items": [
                {
                    "index": i,
                    "label": label_of(item),
                    "kind": item.kind,
                    "at": list(getattr(item, "at", (0.0, 0.0))),
                    "turn": getattr(item, "turn", 0.0),
                    "min": [round(box[0], 3), round(box[1], 3)],
                    "max": [round(box[2], 3), round(box[3], 3)],
                    "middle": [round((box[0] + box[2]) / 2, 3), round((box[1] + box[3]) / 2, 3)],
                    # The item whole, as the part makes it; a cell of a grid also says
                    # whether it was changed by hand.
                    "given": item.model_dump(mode="json"),
                    "held": _held(
                        {"plate": p.marks, "plates": p.plates}.get(p.made, p.badges), i
                    ),
                }
                for i, (item, box) in enumerate(zip(given, boxes, strict=True))
            ],
            # A batch's or a joined piece's items are its grid's cells, and one plate's
            # marks from words are the words': as many as those make, none added or
            # removed by itself, and one changed held at its place.
            "grid": p.made != "plate" or p.worded,
            # One plate's marks as the part ships them: a list staged as these holds no
            # mark changed by hand, where the words make the marks.
            "shipped": [m.model_dump(mode="json") for m in Params._marks(MARKS)]
            if p.made == "plate"
            else None,
            "box": [round(size[0], 3), round(size[1], 3)],
            "pairs": [[a, b] for a, b in pairs],
            "new": dict(NEW_MARK if p.made == "plate" else NEW_BADGE),
            "most": MOST,
            "layout": [name for name in LAYOUT if name in applies],
            "fields": [field.model_dump(mode="json") for field in fields],
            "composing": composing(p.made),
        }

    def problems(
        self,
        params: Optional[Mapping[str, Any]] = None,
        nozzle: Optional[float] = None,
        mesh=None,
        bed: Optional[Tuple[float, float]] = None,
    ) -> List[Problem]:
        """What is wrong with the set as drawn at ``params``, each naming the part's own
        fields: read from its ink, for the nozzle that prints it and the end mill it
        names, and against the bed or stock ``bed`` (wide, deep) where one is handed in.
        A problem of one mark or one badge says which by its place in the list, and names
        the list. With ``mesh``, what is wrong with the render too."""
        p = Params(**(params or {}))
        bore = nozzle or (self.print_settings.nozzle_diameter if self.print_settings else None)
        made = made_of(p)
        if isinstance(made, Badge):
            found = made.problems(
                nozzle=bore, tool=p.tool, heavy_stroke=p.heavy_stroke, heavy_gap=p.heavy_gap
            )
            wide, high = made.plate.width, made.plate.height
            if bed is not None and (wide > bed[0] + 1e-6 or high > bed[1] + 1e-6):
                found.append(
                    Problem(
                        kind="off_bed",
                        says=f"the plate is {wide:g} by {high:g} mm, "
                        f"larger than the {bed[0]:g} by {bed[1]:g} mm it is made on",
                        fields=["width", "height"],
                    )
                )
        else:
            rules = (
                [{"heavy_stroke": p.heavy_stroke, "heavy_gap": p.heavy_gap}] * len(made.badges)
                if p.made == "plates"
                else [{"heavy_stroke": b.heavy_stroke, "heavy_gap": b.heavy_gap} for b in p.cells()]
            )
            found = made.problems(nozzle=bore, tool=p.tool, bed=bed, rules=rules)
        if mesh is not None:
            found = [*found, *mesh_problems(mesh)]
        return [
            problem.model_copy(update={"fields": _fields(p, problem.fields)}) for problem in found
        ]

    def cuts(self, params: Optional[Mapping[str, object]] = None):
        """The set from one piece of stock: its box and ``stock_margin`` on every side,
        the work zero at the stock's front-left top corner. Each badge's or mark's own
        engraving where it stands, then what is cut round: each badge of a batch, a
        joined piece as ``hold`` says, one plate its own edge; through, or down to
        ``skin``. A word is refused, as a single badge's is, and so are badges of
        different thickness, which one piece of stock does not make."""
        from apothecary.cam.models import Cuts, Disc, Feeds, Groove, Hole, Stock, Tool

        p = Params(**(params or {}))
        ball = p.edge != "square" and p.edge_cut == "ball" and p.made in ("plate", "plates")
        tool = Tool(
            diameter=p.tool,
            label=f"{p.tool:g} mm ball-nose end mill" if ball else f"{p.tool:g} mm two-flute end mill",
        )
        if p.made in ("plate", "plates") and p.edge != "square" and p.plate != "round":
            raise Refused(
                f"a {p.edge} edge is cut on round plates: plate round, or a square edge on "
                "the router and this one printed"
            )
        if p.made == "plate" and p.marks_are == "raised":
            raise Refused(
                "raised marks are printed, not cut: the router would clear the plate round "
                "them, and it has no cut that clears an area"
            )
        made = made_of(p)
        m = p.stock_margin
        operations: list = []

        def own(what: str, fields: Mapping[str, object]) -> list:
            """One badge's own engraving and hanging hole, about its middle: the single
            badge's cuts but the cut round it. A refusal is said of ``what``."""
            asked = {**fields, "tool": p.tool, "skin": 0.0, "stock_margin": 0.0}
            try:
                cut = single.DEFAULT.cuts(asked)
            except ValueError as refused:
                said = (
                    str(refused).splitlines()[-1]
                    if "validation error" in str(refused)
                    else str(refused)
                )
                raise Refused(f"{what}: {said}") from None
            return [op for op in cut.operations if not isinstance(op, Disc)]

        if isinstance(made, Badge):
            plate = made.plate
            # A domed plate is cut from stock as thick as its top.
            thickness = plate.top
            cx, cy = m + plate.width / 2, m + plate.height / 2
            through = thickness - p.skin if p.skin else thickness + 0.5
            for i, mark in enumerate(made.marks):
                to = (cx + mark.at[0], cy + mark.at[1])
                if isinstance(mark, (Emoji, PathMark, Word)):
                    # Its lines, grooved: an emoji's and a path's, and a word's letters'
                    # outlines, as the badges plan decided a word is cut.
                    lines = (
                        [line for part in mark.parts() for line in part.ink.lines]
                        if isinstance(mark, Word)
                        else mark.lines()
                    )
                    ops = [
                        Groove(
                            points=[
                                (round(x, 3), round(y, 3))
                                for x, y in (line if line[0] == line[-1] else [*line, line[0]])
                            ],
                            depth=p.depth,
                        )
                        for line in lines
                    ]
                    operations += _stood(ops, (0.0, 0.0), mark.turn, to)
                else:
                    fields = {
                        "kind": "face", "face": mark.face, "diameter": mark.size,
                        "stroke": mark.stroke, "thickness": thickness, "depth": p.depth,
                    }  # fmt: skip
                    r = mark.size / 2
                    operations += _stood(own(f"mark {i + 1}", fields), (r, r), mark.turn, to)
            # Engraved under a dome, each mark ends under the flat top, as it is printed.
            rise = plate.top - plate.thickness
            if rise:
                operations = [op.model_copy(update={"depth": round(op.depth + rise, 3)}) for op in operations]
            operations += _edge_passes(plate, (cx, cy), p, ball)
            if plate.hang_hole:
                if plate.hang_hole < p.tool - 1e-6:
                    raise Refused(
                        f"the hanging hole is {plate.hang_hole:g} mm across, narrower than the "
                        f"{p.tool:g} mm tool: a hole of {p.tool:g} mm or more, or a smaller tool"
                    )
                hx, hy = plate.hole_at()
                operations.append(
                    Hole(x=round(cx + hx, 3), y=round(cy + hy, 3), diameter=plate.hang_hole,
                         depth=thickness + 0.5, name="hole")
                )  # fmt: skip
            if plate.shape == "round":
                # Named, so the toolpath's record says it is measured across.
                operations.append(
                    Disc(x=cx, y=cy, diameter=plate.width, depth=through, name="plate")
                )
            else:
                operations += _round_a_free_edge(plate.outline(), p.tool, through, (cx, cy))
            wide, deep = plate.width, plate.height
        else:
            # A batch of plates is cut from stock as thick as their tops, a dome's too.
            thick = sorted(
                {s.badge.plate.top if p.made == "plates" else s.badge.plate.thickness for s in made.badges}
            )
            if len(thick) != 1:
                raise Refused(
                    f"badges {' and '.join(f'{t:g}' for t in thick)} mm thick are not cut "
                    "from one piece of stock: one thickness for all, or a batch for each"
                )
            thickness = thick[0]
            through = thickness - p.skin if p.skin else thickness + 0.5
            stands = [(x + m, y + m) for x, y in made.stands()]
            if p.made == "plates":
                if p.plate != "round":
                    raise Refused(
                        "a batch of plates is cut round each plate, which the router does "
                        "for round plates: plate round, or one plate at a time"
                    )
                for i, stood in enumerate(made.badges):
                    # Each plate's own cuts, less its cut round, where the plate stands.
                    asked = {
                        **plate_of(p, i).model_dump(),
                        "skin": 0.0, "stock_margin": 0.0,
                    }  # fmt: skip
                    try:
                        cut = self.cuts(asked)
                    except ValueError as refused:
                        raise Refused(f"plate {i + 1}: {refused}") from None
                    r = stood.badge.plate.width / 2
                    inner = [
                        op for op in cut.operations
                        if not (isinstance(op, Disc) and abs(op.diameter - 2 * r) < 1e-6)
                    ]  # fmt: skip
                    operations += _stood(inner, (r, r), stood.turn, stands[i])
            for i, (item, stood) in enumerate(
                zip([] if p.made == "plates" else p.cells(), made.badges, strict=False)
            ):
                fields = item.model_dump(exclude={"at", "turn", "tool", "skin", "stock_margin"})
                r = stood.badge.plate.width / 2
                operations += _stood(own(f"badge {i + 1}", fields), (r, r), stood.turn, stands[i])
            ox, oy = made.origin
            if not made.joined or p.hold == "skin":
                if made.joined and not p.skin:
                    raise Refused(
                        "held by a skin of 0, the pieces are cut free and nothing holds them: "
                        "a skin, or hold `drawn`"
                    )
                for i, stood in enumerate(made.badges):
                    # Named by its letter, as a tile is, so each is measured by itself.
                    operations.append(
                        Disc(x=stands[i][0], y=stands[i][1], diameter=stood.badge.plate.width,
                             depth=through, name=f"plate {chr(97 + i)}")
                    )  # fmt: skip
            elif made.join == "tabs":
                over = thickness - made.tab_thickness
                for i, stood in enumerate(made.badges):
                    radius = stood.badge.plate.width / 2 + p.tool / 2
                    half = math.degrees(
                        math.asin(min(1.0, (made.tab_width / 2 + p.tool / 2) / radius))
                    )
                    toward = sorted(
                        math.degrees(
                            math.atan2(
                                stands[b if a == i else a][1] - stands[i][1],
                                stands[b if a == i else a][0] - stands[i][0],
                            )
                        )
                        % 360
                        for a, b in made.joins()
                        if i in (a, b)
                    )
                    if not toward:
                        operations.append(
                            Disc(x=stands[i][0], y=stands[i][1],
                                 diameter=stood.badge.plate.width, depth=through)
                        )  # fmt: skip
                        continue
                    for k, angle in enumerate(toward):
                        following = toward[(k + 1) % len(toward)] + (
                            360 if k + 1 == len(toward) else 0
                        )
                        if following - half <= angle + half:
                            raise Refused(
                                f"badge {i + 1}: its tabs leave no room to cut round it with "
                                f"the {p.tool:g} mm tool: fewer or narrower tabs, or a smaller tool"
                            )
                        operations.append(
                            Groove(points=_arc(stands[i], radius, angle + half, following - half),
                                   depth=through)
                        )  # fmt: skip
                        operations.append(
                            Groove(points=_arc(stands[i], radius, angle - half, angle + half),
                                   depth=over)
                        )  # fmt: skip
            else:
                operations += _round_a_free_edge(made.edge(), p.tool, through, (ox + m, oy + m))
            box = made.bounds().max_point
            wide, deep = box.x, box.y
        share = min(1.0, p.tool / 6.0)
        return Cuts(
            stock=Stock(x=wide + 2 * m, y=deep + 2 * m, thickness=thickness),
            tool=tool,
            feeds=Feeds(
                cut=round(800.0 * max(share, 0.25)), plunge=round(300.0 * max(share, 0.25))
            ),
            operations=operations,
            step_down=min(2.0, p.tool / 2),
        )


def _edge_passes(plate, centre: Tuple[float, float], p: "Params", ball: bool) -> list:
    """A round plate's rounded or domed edge, cut from its stock's top: for each step of
    the plate's edge (Plate.steps), the band of stock outside that step's height is cut
    down to it, round after round of the tool outward to the step below. The flat end
    mill leaves stairs of `edge_step`; a ball-nose takes steps half as high, its round
    end smoothing what is between them. None for a square edge."""
    from apothecary.cam.models import Disc

    if plate.edge == "square":
        return []
    high = p.edge_step / (2 if ball else 1)
    count = max(2, math.ceil(plate.edge_size / high))
    steps = [s for s in plate.steps(count) if s[2] or s[0] == 0]
    radius = plate.width / 2
    reach = 0.8 * p.tool
    found = []
    for (_low, top, inset), (_, _, inner) in zip(steps, steps[1:], strict=False):
        depth = round(plate.top - top, 3)
        if depth <= 0:
            continue
        ring = radius - inner
        while ring < radius - inset + reach / 2:
            found.append(Disc(x=centre[0], y=centre[1], diameter=round(2 * ring, 3), depth=depth))
            ring += reach
    return sorted(found, key=lambda d: d.depth)


class Refused(ValueError):
    """A set the router does not cut, saying why."""


# How far apart the points of a cut round a plate stand, in degrees at most.
ARC_STEP = 5.0


def _arc(centre: Tuple[float, float], radius: float, start: float, end: float) -> List[tuple]:
    """Points round ``centre`` at ``radius`` from angle ``start`` to ``end``, degrees,
    anticlockwise, ``ARC_STEP`` apart at most."""
    steps = max(1, math.ceil((end - start) / ARC_STEP))
    return [
        (
            round(
                centre[0] + radius * math.cos(math.radians(start + (end - start) * k / steps)), 3
            ),
            round(
                centre[1] + radius * math.sin(math.radians(start + (end - start) * k / steps)), 3
            ),
        )
        for k in range(steps + 1)
    ]


def _stood(operations, centre: Tuple[float, float], turn: float, to: Tuple[float, float]):
    """Operations drawn about ``centre`` turned ``turn`` degrees about it and moved so
    that it stands at ``to``."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))

    def at(x: float, y: float) -> Tuple[float, float]:
        dx, dy = x - centre[0], y - centre[1]
        return (round(to[0] + dx * c - dy * s, 3), round(to[1] + dx * s + dy * c, 3))

    moved = []
    for op in operations:
        if hasattr(op, "points"):
            moved.append(op.model_copy(update={"points": [at(x, y) for x, y in op.points]}))
        else:
            x, y = at(op.x, op.y)
            moved.append(op.model_copy(update={"x": x, "y": y}))
    return moved


def _round_a_free_edge(edge, tool: float, depth: float, shift: Tuple[float, float]) -> list:
    """Cuts round an edge of any shape: a closed groove along the edge set out by the
    tool's radius, and one along each opening in it the tool goes into."""
    from apothecary.cam.models import Groove

    grooves = []
    for shape in edge.inset(-tool / 2, rounded=True).shapes():
        for line in (shape.outer, *shape.holes):
            points = [(round(x + shift[0], 3), round(y + shift[1], 3)) for x, y in line]
            grooves.append(Groove(points=[*points, points[0]], depth=depth))
    return grooves


def _fields(p: Params, named: List[str]) -> List[str]:
    """The part's own fields for a badge's or a set's numbers: a mark's or a badge's
    number is its list's, one plate's are the set's own, and a gap between plates that
    overlap is the overlap."""
    own = {"plate.width": "width", "plate.height": "height", "plate.hang_hole": "hang_hole"}
    out: List[str] = []
    for name in named:
        if name.startswith(("marks.", "badges.")):
            name = name.split(".")[0]
        elif name == "gap" and p.made == "joined" and p.join == "overlap":
            name = "overlap"
        name = own.get(name, name)
        if name in Params.model_fields and name not in out:
            out.append(name)
    return out


def create(root: Path) -> BasePart:
    return BadgeSetPart(
        name="badge_set",
        source_file=root / "parts" / "badge_set" / "badge_set.scad",
        description="Several badges as one part: marks on one plate, a batch, or badges "
        "joined into one piece (Python parametric)",
        params_model=Params,
        category="misc",
        tags=["badge", "badges", "emoji", "text", "router", "cnc", "python"],
        readme_path=root / "parts" / "badge_set" / "README.md",
        preview_color=Color.from_hex("#f2c230"),
        # printer_1's nozzle and layers; three lines to a wall.
        print_settings=PrintSettings(
            nozzle_diameter=0.4, layer_height=0.2, wall_thickness=1.2, tolerance=0.2
        ),
        presets=PRESETS,
        built_from=("badges", "emoji_outline.py", "fonts", "projects/parts/badge.py"),
    )


DEFAULT = create(ROOT)
