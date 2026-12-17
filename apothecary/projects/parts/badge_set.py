"""Several badges as one part, beside the single badge (``badge.py``).

``made`` says how: ``plate``, several marks engraved in one plate; ``batch``, separate
badges laid out for one job, a gap between them; ``joined``, separate badges held as one
piece. A batch is arranged here: the part lays its badges out and is one file of several
solids, which a printer is given whole.

One plate has ``marks``, each a face, a word or an emoji with its size, on a plate of
the set's own numbers. A batch and a joined piece have ``badges``, each the single
badge's own fields, so every badge of a set has its own numbers. Either list is laid in a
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

A list has no editor in the page's Parameters: the lists are for the Badge window, and
at the command line ``-p`` takes either as JSON.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Literal, Mapping, Optional, Set, Tuple, Union

from pydantic import BaseModel, Field, field_validator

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
from apothecary.core import OpenSCADObject
from apothecary.models import BoundingBox3D, Color, PrintSettings

from . import badge as single
from .base import BasePart, Preset
from .skeleton import ROOT

MM = {"unit": "mm"}

Made = Literal["plate", "batch", "joined"]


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


# The set as it starts: three small emoji badges, and for one plate three marks.
SMALL = {"diameter": 30.0, "thickness": 3.0, "depth": 1.0}
BADGES = [{"kind": "emoji", "emoji": emoji, **SMALL} for emoji in "😀🤖🚀"]
MARKS = [
    {"kind": "emoji", "emoji": "🚀", "size": 30.0},
    {"kind": "word", "text": "GO", "size": 18.0},
    {"kind": "face", "face": "grin", "size": 36.0, "stroke": 3.0},
]


class Params(BaseModel):
    """The set: how it is made, what it holds, how that is laid out, and what joins it."""

    made: Made = Field("batch", description="Marks on one plate, a batch, or badges joined")
    badges: List[OneBadge] = Field(
        default_factory=lambda: [OneBadge(**b) for b in BADGES],
        max_length=24,
        description="A batch's or a joined piece's badges, each with its own numbers",
        examples=[[{"kind": "emoji", "emoji": "⭐", **SMALL}, {"kind": "emoji", **SMALL}]],
    )
    marks: List[Mark] = Field(
        default_factory=lambda: Params._marks(MARKS),
        max_length=24,
        description="One plate's marks: each a face, a word or an emoji",
        examples=[[{"kind": "emoji", "emoji": "⭐", "size": 24.0}, {"kind": "word", "text": "HI"}]],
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
    lay: Literal["row", "grid", "placed"] = Field(
        "row", description="In a row, in a grid read as a page is, or each where its `at` says"
    )
    columns: int = Field(2, ge=1, le=12, description="A grid's columns")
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

    @field_validator("badges", "marks", mode="before")
    @classmethod
    def _a_list_as_json_too(cls, value: Any) -> Any:
        return _a_list(value)

    @field_validator("pairs")
    @classmethod
    def _pairs_as_they_are_written(cls, pairs: str) -> str:
        joined(pairs)  # ValueError, in words, for what is no pair
        return pairs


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


def made_of(p: Params) -> Union[Badge, BadgeSet]:
    """What the fields say: one badge of several marks, or a set of badges."""
    if p.made == "plate":
        plate = (
            Plate.round(p.width, p.thickness, p.hang_hole)
            if p.plate == "round"
            else Plate.rounded(p.width, p.height, p.thickness, p.hang_hole)
        )
        base = laid([footprint(m) for m in p.marks], p.lay, p.columns, p.gap)
        marks = [
            mark.model_copy(update={"at": (x + mark.at[0], y + mark.at[1])})
            for mark, (x, y) in zip(p.marks, base, strict=True)
        ]
        return Badge(plate=plate, marks=marks, depth=p.depth)
    try:
        return BadgeSet(
            badges=[Stood(badge=single.badge_of(b), at=b.at, turn=b.turn) for b in p.badges],
            lay=p.lay,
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
            pairs=joined(p.pairs),
        )
    except ValueError as refused:
        # The set's own words, out of the model's report of them.
        lines = [line.strip() for line in str(refused).splitlines()]
        said = next((line for line in lines if line.startswith("Value error, ")), lines[0])
        raise ValueError(said.removeprefix("Value error, ").split(" [type=")[0]) from None


# Which fields apply (``BadgeSetPart.applies``): what Parameters shows. One plate has its
# own plate's numbers and its marks; a batch and a joined piece their badges; a joined
# piece its join, and of the join's numbers those of the join chosen.
OF_EVERY: Tuple[str, ...] = ("made", "lay", "tool")
OF_MADE: Dict[str, Tuple[str, ...]] = {
    "plate": (
        "marks", "plate", "width", "height", "thickness", "depth", "hang_hole", "gap",
        "heavy_stroke", "heavy_gap",
    ),
    "batch": ("badges", "gap"),
    "joined": ("badges", "join"),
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
        if p.made == "joined":
            said.update(OF_JOIN[p.join])
        return said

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
            rules = [{"heavy_stroke": b.heavy_stroke, "heavy_gap": b.heavy_gap} for b in p.badges]
            found = made.problems(nozzle=bore, tool=p.tool, bed=bed, rules=rules)
        if mesh is not None:
            found = [*found, *mesh_problems(mesh)]
        return [
            problem.model_copy(update={"fields": _fields(p, problem.fields)}) for problem in found
        ]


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
        tags=["badges", "emoji", "text", "python"],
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
