"""What a part says of how it is cut, and what a toolpath records.

Everything is in millimetres, with the work zero at the stock's front-left top
corner: X to the right, Y to the back, Z up, so every cut goes to a negative Z.
That is where a person zeroes the router before a cut (``docs/cam.md``).

An operation may carry a ``name``: what a person calls it, and measures it by. A
named operation that is cut is a feature of the part a person measures with
calipers (``Feature``), and what it measures is fed back as the router's tool
allowance (``measured.py``).
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Dict, List, Literal, Optional, Tuple, Union

from pydantic import BaseModel, Field, model_validator

from ..firmware import grbl

# An operation's name, as a person calls it: a word or two, as typed in the page.
FEATURE_NAME = r"^[a-z][a-z ]{0,23}$"


class Tool(BaseModel):
    """One end mill, the only tool a toolpath here uses."""

    diameter: float = Field(6.0, gt=0, le=25)
    flutes: int = Field(2, ge=1, le=4)
    label: str = "6 mm two-flute end mill"


class Feeds(BaseModel):
    """Feeds and speed, each within the router's bounds (``grbl.FEED_MAX``,
    ``grbl.SPINDLE_MAX_RPM``): what the toolpath writes on every move."""

    cut: float = Field(800.0, gt=0, le=grbl.FEED_MAX)  # mm/min along a cut
    plunge: float = Field(300.0, gt=0, le=grbl.FEED_MAX)  # mm/min straight down
    rpm: int = Field(12000, gt=0, le=grbl.SPINDLE_MAX_RPM)


class Stock(BaseModel):
    """The blank the part is cut from, its front-left top corner the work zero."""

    x: float = Field(..., gt=0)
    y: float = Field(..., gt=0)
    thickness: float = Field(..., gt=0)


class Pocket(BaseModel):
    """A rectangular pocket, its front-left corner at (x, y), cut ``depth`` down: an
    inside size, measured along X."""

    kind: Literal["pocket"] = "pocket"
    x: float
    y: float
    w: float = Field(..., gt=0)
    h: float = Field(..., gt=0)
    depth: float = Field(..., gt=0)
    name: Optional[str] = Field(None, pattern=FEATURE_NAME)


class Hole(BaseModel):
    """A round hole at (x, y): bored in circles when it is wider than the tool,
    plunged when it is the tool's size. Bored, an inside size, measured across."""

    kind: Literal["hole"] = "hole"
    x: float
    y: float
    diameter: float = Field(..., gt=0)
    depth: float = Field(..., gt=0)
    name: Optional[str] = Field(None, pattern=FEATURE_NAME)


class Outline(BaseModel):
    """The part's outline, a ``w`` by ``h`` rectangle with its front-left corner at
    (x, y), cut around from outside ``depth`` down: through the stock when the depth
    reaches its thickness: an outside size, measured along X."""

    kind: Literal["outline"] = "outline"
    x: float = 0.0
    y: float = 0.0
    w: float = Field(..., gt=0)
    h: float = Field(..., gt=0)
    depth: float = Field(..., gt=0)
    name: Optional[str] = Field(None, pattern=FEATURE_NAME)


class Disc(BaseModel):
    """The part's outline as a circle of ``diameter`` centred at (x, y), cut around from
    outside ``depth`` down: an outside size, measured across."""

    kind: Literal["disc"] = "disc"
    x: float
    y: float
    diameter: float = Field(..., gt=0)
    depth: float = Field(..., gt=0)
    name: Optional[str] = Field(None, pattern=FEATURE_NAME)


class Groove(BaseModel):
    """A groove the tool's width, its centre along ``points`` -- two or more (x, y), a
    closed one ending where it began -- cut ``depth`` down: a stroke engraved, a smile's
    or a line's. Its width is the tool's whatever the router's allowance, so it is never
    a size a person measures."""

    kind: Literal["groove"] = "groove"
    points: List[Tuple[float, float]] = Field(..., min_length=2)
    depth: float = Field(..., gt=0)
    name: Optional[str] = Field(None, pattern=FEATURE_NAME)


Operation = Union[Pocket, Hole, Outline, Disc, Groove]


# --- on the rotary: round stock turned as A -------------------------------------------


class RoundStock(BaseModel):
    """Round stock held in the router's rotary, between its chuck and its tailstock. Its
    axis is the work's Y 0, Z 0, and X 0 is where it begins at the tailstock's end: the
    work zero the kit's manual has a person set, the bit's tip on the tailstock centre's
    point, then X moved to the stock. X runs toward the chuck."""

    kind: Literal["round"] = "round"
    diameter: float = Field(..., gt=0)
    length: float = Field(..., gt=0)


class Flats(BaseModel):
    """``faces`` flats round the stock, each turned to in turn (indexed): every flat the
    same distance from the axis, ``across`` twice that, from X ``x`` for ``length``. For an
    even number of flats, ``across`` is what calipers read between two opposite flats."""

    kind: Literal["flats"] = "flats"
    faces: int = Field(..., ge=2, le=12)
    across: float = Field(..., gt=0)
    x: float = Field(0.0, ge=0)
    length: float = Field(..., gt=0)
    name: Optional[str] = Field(None, pattern=FEATURE_NAME)


class OnFaces(BaseModel):
    """A part's own cuts made on each of ``faces`` flat faces, each turned to in turn
    (indexed). Every face stands ``across`` / 2 from the axis, as the flats that made it
    left it; on each, the part's zero is the face's front-left top corner, its X at
    ``x`` along the stock and its Y at the face's front edge. The cuts are any the flat
    toolpath makes (``Operation``)."""

    kind: Literal["on_faces"] = "on_faces"
    faces: int = Field(..., ge=1, le=12)
    across: float = Field(..., gt=0)
    x: float = Field(0.0, ge=0)
    operations: List[Operation] = Field(..., min_length=1)
    name: Optional[str] = Field(None, pattern=FEATURE_NAME)


class Ring(BaseModel):
    """A groove round the stock at X ``x``, ``depth`` into its round surface: the rotary
    turns once round while the tool stands still along X (wrapped)."""

    kind: Literal["ring"] = "ring"
    x: float = Field(..., ge=0)
    depth: float = Field(..., gt=0)
    name: Optional[str] = Field(None, pattern=FEATURE_NAME)


class Helix(BaseModel):
    """A groove wound round the stock from X ``x`` for ``length``, ``pitch`` along X each
    turn, ``depth`` into its round surface: X and A move together (wrapped)."""

    kind: Literal["helix"] = "helix"
    x: float = Field(..., ge=0)
    length: float = Field(..., gt=0)
    pitch: float = Field(..., gt=0)
    depth: float = Field(..., gt=0)
    name: Optional[str] = Field(None, pattern=FEATURE_NAME)


class Wrapped(BaseModel):
    """Lines engraved ``depth`` into the stock's round surface, each its points on the
    surface unrolled: X along the stock from ``x``, Y the distance round it, from the top
    at A 0 (wrapped). A line of one point is a plunge."""

    kind: Literal["wrapped"] = "wrapped"
    paths: List[List[Tuple[float, float]]] = Field(..., min_length=1)
    depth: float = Field(..., gt=0)
    x: float = Field(0.0, ge=0)
    name: Optional[str] = Field(None, pattern=FEATURE_NAME)


class Turned(BaseModel):
    """A profile turned: the rotary turns without stopping while the tool, over the axis,
    steps along X and Z follows ``profile``, each point a distance along the stock from
    ``x`` and the radius left there. The stock is roughed a pass at a time and each place
    is finished at its radius. ``pitch`` is how far along X each turn goes: the tool's
    stepover where none is given. A flat end mill reaches no hollow narrower than itself,
    and what it leaves proud is said."""

    kind: Literal["turned"] = "turned"
    x: float = Field(0.0, ge=0)
    profile: List[Tuple[float, float]] = Field(..., min_length=2)
    pitch: Optional[float] = Field(None, gt=0)
    name: Optional[str] = Field(None, pattern=FEATURE_NAME)

    @model_validator(mode="after")
    def _a_profile_runs_along(self) -> "Turned":
        along = [a for a, _ in self.profile]
        if along[0] < 0 or any(b <= a for a, b in zip(along, along[1:], strict=False)):
            raise ValueError("a profile's points run along the stock, each past the last, from 0")
        if any(r < 0 for _, r in self.profile):
            raise ValueError("a profile's radius is never less than nothing")
        return self


RotaryOperation = Union[Flats, OnFaces, Ring, Helix, Wrapped, Turned]


class RotaryCuts(BaseModel):
    """The cuts that make a part from round stock on the rotary, in the order they are
    made. ``clearance`` is how far over the stock the tool travels, and where it stands
    while the rotary turns."""

    stock: RoundStock
    tool: Tool = Field(default_factory=Tool)
    feeds: Feeds = Field(default_factory=Feeds)
    operations: List[RotaryOperation] = Field(default_factory=list)
    step_down: float = Field(2.0, gt=0)
    stepover: float = Field(0.5, gt=0, le=1)
    clearance: float = Field(5.0, gt=0)

    def deepest(self) -> float:
        """The deepest any cut goes into the stock, from its round surface: what the end
        mill's cutting length is held to."""
        r = self.stock.diameter / 2
        out = 0.0
        for op in self.operations:
            if isinstance(op, Flats):
                out = max(out, r - op.across / 2)
            elif isinstance(op, (Ring, Helix, Wrapped)):
                out = max(out, op.depth)
            elif isinstance(op, Turned):
                out = max(out, r - min(radius for _, radius in op.profile))
            else:
                face = max((o.depth for o in op.operations), default=0.0)
                out = max(out, r - op.across / 2 + face)
        return out


class FacesOf(BaseModel):
    """Where a flat part's own cuts are made on the rotary (``rotary.on_faces_of``): on
    each of ``faces`` faces ``across`` apart, of round stock ``diameter`` across and
    ``length`` long, the part's zero at X ``x``. Flats are cut first where ``flats``, so the
    faces are there to cut on."""

    faces: int = Field(..., ge=1, le=12)
    across: float = Field(..., gt=0)
    diameter: float = Field(..., gt=0)
    length: float = Field(..., gt=0)
    x: float = Field(0.0, ge=0)
    flats: bool = True


class WrapOf(BaseModel):
    """Where a flat part's own cuts are engraved wrapped round round stock on the rotary
    (``rotary.wrapped_of``): ``depth`` into stock ``diameter`` across and ``length``
    long, the part's X 0 at ``x`` along it, the part's Y round it, centred on the top."""

    diameter: float = Field(..., gt=0)
    length: float = Field(..., gt=0)
    x: float = Field(0.0, ge=0)
    depth: float = Field(1.0, gt=0)


class Cuts(BaseModel):
    """The cuts that make a part from its stock, in the order they are made."""

    stock: Stock
    tool: Tool = Field(default_factory=Tool)
    feeds: Feeds = Field(default_factory=Feeds)
    operations: List[Operation] = Field(default_factory=list)
    step_down: float = Field(2.0, gt=0)  # the most a pass takes, in Z
    stepover: float = Field(0.5, gt=0, le=1)  # of the tool's diameter, between raster lines
    safe_z: float = Field(5.0, gt=0)  # where the tool travels between cuts
    # How far over the stock's top, z 0, the tool comes down fast before it is plunged:
    # the plunge's slow feed is for material, not air.
    approach: float = Field(0.5, ge=0)


# --- tiles: a part's cuts laid several times across one piece of stock (tiles.py) ------

# The most tiles in one file: a letter each, and room in a cut's name for it.
MOST = 24
PARAM = r"^[a-z][a-z0-9_]{0,39}$"

Value = Union[bool, int, float, str]


class Vary(BaseModel):
    """One of the part's parameters, and the value each column or each row is cut at."""

    param: str = Field(..., pattern=PARAM)
    values: List[Value] = Field(..., min_length=1, max_length=MOST)


class TileOf(BaseModel):
    """How a part's cuts are tiled: ``columns`` along X by ``rows`` along Y, ``gap`` mm
    between tiles; ``across`` varies a parameter by column and ``up`` another by row."""

    columns: int = Field(1, ge=1, le=MOST)
    rows: int = Field(1, ge=1, le=MOST)
    gap: float = Field(4.0, ge=0, le=100)
    across: Optional[Vary] = None
    up: Optional[Vary] = None
    # What every tile is cut at, over the part's own numbers: a parameter and its value.
    every: Dict[str, Value] = Field(default_factory=dict, max_length=12)

    @model_validator(mode="after")
    def _fits(self) -> "TileOf":
        for name in self.every:
            if not re.match(PARAM, name):
                raise ValueError(f"{name!r} is no parameter's name")
            if name in {v.param for v in (self.across, self.up) if v is not None}:
                raise ValueError(f"{name} is set for every tile and varied: one or the other")
        if self.columns * self.rows > MOST:
            raise ValueError(
                f"{self.columns} by {self.rows} is {self.columns * self.rows} tiles: "
                f"{MOST} at most in one file"
            )
        for vary, count, along in (
            (self.across, self.columns, "columns"),
            (self.up, self.rows, "rows"),
        ):
            if vary is not None and len(vary.values) != count:
                raise ValueError(
                    f"{vary.param} has {len(vary.values)} values for {count} {along}: "
                    "one value for each"
                )
        if self.across and self.up and self.across.param == self.up.param:
            raise ValueError(f"{self.across.param} is varied across and up: one parameter each way")
        return self


class Tile(BaseModel):
    """One tile as it was cut: its letter, its column and row from 1, where its own zero
    lies on the stock, and what it was cut at where that differs from the others."""

    letter: str
    column: int
    row: int
    x: float
    y: float
    varied: Dict[str, Value] = Field(default_factory=dict)


class Tiled(BaseModel):
    """What a tiled toolpath records: how it was tiled and each tile of it."""

    columns: int
    rows: int
    gap: float
    tiles: List[Tile]
    # From a point on tile a to the same point on the next tile along X, and along Y;
    # None where there is one column, or one row.
    pitch_x: Optional[float] = None
    pitch_y: Optional[float] = None
    every: Dict[str, Value] = Field(default_factory=dict)  # what every tile was cut at
    words: str = ""  # said(), kept with the record for the page

    def said(self) -> str:
        """One line for the file's messages: the tiles and what differs between them."""
        head = f"tiled {self.columns} by {self.rows}, {self.gap:g} mm apart"
        if self.every:
            head += ", every tile " + ", ".join(f"{k} {plain(v)}" for k, v in self.every.items())
        if not any(t.varied for t in self.tiles):
            return f"{head}: {len(self.tiles)} alike"
        each = "; ".join(
            f"{t.letter} " + ", ".join(f"{k} {plain(v)}" for k, v in t.varied.items())
            for t in self.tiles
        )
        return f"{head}: {each}"


def plain(value: Value) -> str:
    """A varied value as a person reads it."""
    return f"{value:g}" if isinstance(value, float) else str(value)


class OperationSaid(BaseModel):
    """One operation as the toolpath wrote it: its words, its passes, its lines."""

    index: int
    kind: str
    words: str
    passes: int
    lines: int
    cut: bool  # False when it was left out, with why in the toolpath's messages


class Feature(BaseModel):
    """A size of the part as cut that a person measures: a named operation's, inside
    (a pocket, a hole bored) or outside (an outline, a disc), as designed."""

    name: str
    # A spacing is between the same point on two tiles, which the tool's width does not
    # reach: it says how far an axis moved. The stock is round stock across, measured
    # for a spacing round it.
    side: Literal["inside", "outside", "spacing", "stock"]
    size: float  # mm, as designed: across a hole or a disc, along X for a rectangle
    words: str  # what to measure, as a person reads it
    axis: Optional[Literal["X", "Y", "A"]] = None  # the axis a spacing is of


class Allowance(BaseModel):
    """What the toolpath added to the tool's diameter in every offset it made, and
    where that came from: the router's measured correction (``measured.py``)."""

    value: float  # mm, on the tool's diameter
    origin: Literal["measured"] = "measured"
    source: str


class Bounds(BaseModel):
    """Where the tool goes, work coordinates, the tool's radius included."""

    min: List[float]
    max: List[float]


class Toolpath(BaseModel):
    """What ``toolpath.write`` made of a part's cuts."""

    lines: List[str]
    operations: List[OperationSaid]
    length_mm: float  # along every cut, feeds and plunges
    rapid_mm: float  # along every rapid
    time_s: float  # at the feeds written, rapids at the router's own rapid
    bounds: Optional[Bounds] = None
    messages: List[str] = Field(default_factory=list)  # what was left out or changed, and why
    features: List[Feature] = Field(default_factory=list)  # what a person measures of it


class CutFor(BaseModel):
    """The router a toolpath was written for: its node, and the port it was pinned to."""

    name: str
    site: Optional[str] = None
    path: Optional[str] = None
    port: Optional[str] = None


class CutRecord(BaseModel):
    """A toolpath kept beside the file the Cut card streams (``file_id``): what made it."""

    file_id: str
    name: str
    at: datetime
    part: str
    variant: Optional[str] = None  # the cached variant the page drew, when it was one
    params: Dict[str, object] = Field(default_factory=dict)
    router: CutFor
    stock: Union[Stock, RoundStock]
    tool: Tool
    feeds: Feeds
    operations: List[OperationSaid]
    lines: int  # the lines the Cut card would send
    length_mm: float
    time_s: float
    bounds: Optional[Bounds] = None
    messages: List[str] = Field(default_factory=list)
    problems: List[str] = Field(default_factory=list)  # the Cut card's: why it may not be sent
    features: List[Feature] = Field(default_factory=list)  # what a person measures of the piece
    allowance: Optional[Allowance] = None  # the router's correction it was written with
    tiled: Optional[Tiled] = None  # how it was tiled, and each tile, where it was
