"""A plan as data: its pieces, its stock and its machines.

A plan is written by a person or a page and kept as JSON. Nothing in it is worked out:
``reading.held`` does that.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

# How a piece is made: cut from sheet on a router, printed, or whichever the plan finds.
Made = Literal["cut", "printed", "either"]

# The most of one piece, and the most pieces, a plan names.
MOST_OF_ONE = 200
MOST_PIECES = 200


class Piece(BaseModel):
    """One part at one set of numbers, made ``count`` times."""

    part: str = Field(..., pattern=r"^[a-z][a-z0-9_]{0,63}$")
    # What the piece is called in the plan's own words. The part's name where none is given.
    name: Optional[str] = Field(None, min_length=1, max_length=40)
    # One of the part's presets, which ``params`` go over.
    preset: Optional[str] = None
    params: Dict[str, Any] = Field(default_factory=dict)
    count: int = Field(1, ge=1, le=MOST_OF_ONE)
    made: Made = "either"


class Sheet(BaseModel):
    """Sheet a router cuts pieces from: ``count`` sheets of one size and thickness."""

    x: float = Field(..., gt=0)
    y: float = Field(..., gt=0)
    thickness: float = Field(..., gt=0)
    material: str = Field(..., min_length=1, max_length=40)
    count: int = Field(1, ge=1, le=100)
    # The axis the grain runs along. A piece is not turned on a sheet with a grain.
    grain: Literal["none", "x", "y"] = "none"


class Filament(BaseModel):
    """Filament a printer may use: a profile's name and the grams there are of it."""

    profile: str = Field(..., min_length=1, max_length=60)
    grams: float = Field(..., gt=0)


class Stock(BaseModel):
    """What a plan may use. Nothing is kept between plans: a plan names its own."""

    sheets: List[Sheet] = Field(default_factory=list)
    filament: List[Filament] = Field(default_factory=list)


class Machine(BaseModel):
    """A machine the plan may use, by its size: a router's table or a printer's bed."""

    name: str = Field(..., min_length=1, max_length=40)
    kind: Literal["router", "printer"]
    x: float = Field(..., gt=0)
    y: float = Field(..., gt=0)


class Lay(BaseModel):
    """How cut pieces are laid on a sheet and held in it: the sheet left standing between
    two cuts and between a cut and the sheet's edge, and what holds a piece cut round."""

    gap: float = Field(2.0, ge=0, le=50)
    margin: float = Field(5.0, ge=0, le=100)
    # What holds a piece in its sheet once it is cut round. ``skin``: the cut stops
    # ``skin`` above the sheet's underside. ``tabs``: the cut goes through but for
    # ``tabs`` places, each ``tab_width`` long, where it leaves ``tab_thickness`` standing.
    # ``drawn``: the piece is cut round as its own part draws it.
    hold: Literal["skin", "tabs", "drawn"] = "skin"
    skin: float = Field(0.3, gt=0, le=2)
    tabs: int = Field(3, ge=1, le=12)
    tab_width: float = Field(4.0, gt=0, le=30)
    tab_thickness: float = Field(1.0, gt=0, le=10)


class Plan(BaseModel):
    """One job of many pieces."""

    name: str = Field(..., min_length=1, max_length=60)
    pieces: List[Piece] = Field(default_factory=list, max_length=MOST_PIECES)
    stock: Stock = Field(default_factory=Stock)
    machines: List[Machine] = Field(default_factory=list)
    lay: Lay = Field(default_factory=Lay)
