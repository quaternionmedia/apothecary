"""A part's cuts laid as tiles across one piece of stock, each tile able to differ.

``tiled`` asks the part for its cuts once per tile, ``columns`` along X by ``rows`` along
Y, and lays them ``gap`` apart on stock that holds them all. A tile may differ from its
neighbours: ``across`` names one of the part's parameters and a value for each column,
``up`` another and a value for each row. So one file cuts a face at three depths, or
three faces at two sizes, and what each tile was cut at is kept with it.

The result is one flat ``Cuts``. A toolpath is written from it as from any part's, and
the rotary takes it as it takes one: on faces of round stock the columns lie along the
stock, and wrapped round it the rows go round it (``rotary.on_faces_of``,
``rotary.wrapped_of``). A part that is cut on the rotary by its own cuts is not tiled.

A tile is lettered in the order it is cut, a to x, front row first and left to right.
Where tiles differ, a named cut keeps its name with its tile's letter after it, so each
tile's size is a feature a person measures by itself. Where they are alike, tile a's
cuts alone keep their names: one tile is measured, and the others are measured between.

``spacings`` is what is measured between tiles: from a point on tile a to the same
point on the tile beside it and on the tile behind it. The tool cuts both points the same,
so its width does not count, and the spacing says how far the axis moved. Wrapped round
the rotary the rows go round the stock, and the spacing round it is measured straight
across with calipers, a chord of the stock, with the stock itself across.
"""

from __future__ import annotations

import math
from typing import Dict, List, Mapping, Optional, Tuple

from .models import (
    Cuts,
    Disc,
    Feature,
    Groove,
    Hole,
    Operation,
    Outline,
    Pocket,
    Stock,
    Tile,
    Tiled,
    TileOf,
    Value,
    WrapOf,
    plain,
)


def _as_asked(part, name: str, value: Value) -> Value:
    """A number given for a parameter that is text, as text: the page's box reads 42 as
    a number, and a word of digits is still a word."""
    field = part.params_model.model_fields.get(name) if part.params_model else None
    if field is not None and field.annotation is str and isinstance(value, (int, float)):
        if not isinstance(value, bool):
            return plain(value)
    return value


def _lies(cuts: Cuts) -> list:
    """Where a tile's cuts lie and how large, whatever their depth or name: what two
    tiles must share for the same edge of the same cut to be a tile's pitch apart."""
    return [
        cuts.stock.x,
        cuts.stock.y,
        *(op.model_dump(exclude={"depth", "name"}) for op in cuts.operations),
    ]


def _why(exc: ValueError) -> str:
    """A part's refusal in its own words: a value its model refuses, without the
    model's preamble."""
    errors = getattr(exc, "errors", None)
    if callable(errors):
        said = [str(e.get("msg", "")).removeprefix("Value error, ") for e in errors()]
        if said and all(said):
            return "; ".join(said)
    return str(exc)


def _named(name: Optional[str], letter: str, many: bool, differ: bool) -> Optional[str]:
    """A cut's name on its tile: as it is on one tile alone; with its tile's letter,
    held to the length a name may be, where tiles differ; and on tile a alone where
    they are alike."""
    if name is None or not many:
        return name
    if not differ:
        return name if letter == "a" else None
    return f"{name[: 24 - 2].rstrip()} {letter}"


def _moved(op: Operation, dx: float, dy: float, letter: str, many: bool, differ: bool) -> Operation:
    name = _named(op.name, letter, many, differ)
    if isinstance(op, Groove):
        points: List[Tuple[float, float]] = [
            (round(x + dx, 3), round(y + dy, 3)) for x, y in op.points
        ]
        return op.model_copy(update={"points": points, "name": name})
    assert isinstance(op, (Pocket, Hole, Outline, Disc))
    return op.model_copy(update={"x": round(op.x + dx, 3), "y": round(op.y + dy, 3), "name": name})


def tiled(part, params: Mapping[str, object], tile: TileOf) -> Tuple[Cuts, Tiled]:
    """``part``'s cuts at ``params`` laid as ``tile`` says, and what was laid. ValueError,
    in words for a person, where a parameter varied is none of the part's, the part
    refuses a tile's numbers, the part is cut on the rotary by its own cuts, or the tiles
    do not share a tool and a thickness of stock."""
    known = set(part.params_model.model_fields) if part.params_model is not None else set()
    for name in tile.every:
        if name not in known:
            raise ValueError(
                f"{name} is no parameter of {part.name}: "
                f"{', '.join(sorted(known)) or 'it has none'}"
            )
    params = {**params, **{k: _as_asked(part, k, v) for k, v in tile.every.items()}}
    for vary in (tile.across, tile.up):
        if vary is not None and vary.param not in known:
            raise ValueError(
                f"{vary.param} is no parameter of {part.name}: "
                f"{', '.join(sorted(known)) or 'it has none'}"
            )
    many = tile.columns * tile.rows > 1
    differ = tile.across is not None or tile.up is not None
    each: List[Tuple[Tile, Cuts]] = []
    for row in range(tile.rows):
        for column in range(tile.columns):
            varied: Dict[str, Value] = {}
            if tile.across is not None:
                varied[tile.across.param] = _as_asked(
                    part, tile.across.param, tile.across.values[column]
                )
            if tile.up is not None:
                varied[tile.up.param] = _as_asked(part, tile.up.param, tile.up.values[row])
            letter = chr(ord("a") + len(each))
            try:
                cuts = part.cuts({**params, **varied})
            except ValueError as exc:
                at = ", ".join(f"{k} {plain(v)}" for k, v in varied.items())
                raise ValueError(f"tile {letter}{f' ({at})' if at else ''}: {_why(exc)}") from exc
            if not isinstance(cuts, Cuts):
                raise ValueError(
                    "it is cut on the rotary by its own cuts, which say where: "
                    "a flat part's cuts are tiled"
                )
            each.append(
                (Tile(letter=letter, column=column + 1, row=row + 1, x=0, y=0, varied=varied), cuts)
            )
    first = each[0][1]
    for placed, cuts in each[1:]:
        if cuts.tool != first.tool:
            raise ValueError(
                f"tile {placed.letter} is cut with a {cuts.tool.label} and tile a with a "
                f"{first.tool.label}: one file is cut with one tool"
            )
        if abs(cuts.stock.thickness - first.stock.thickness) > 1e-6:
            raise ValueError(
                f"tile {placed.letter} is cut from stock {cuts.stock.thickness:g} mm thick "
                f"and tile a from {first.stock.thickness:g}: the tiles are one piece of stock"
            )
    # A column is as wide as its widest tile and a row as deep as its deepest, so tiles
    # of different sizes stand in lines.
    wide = [max(c.stock.x for t, c in each if t.column == n + 1) for n in range(tile.columns)]
    deep = [max(c.stock.y for t, c in each if t.row == n + 1) for n in range(tile.rows)]
    lefts = [round(sum(wide[:n]) + n * tile.gap, 3) for n in range(tile.columns)]
    fronts = [round(sum(deep[:n]) + n * tile.gap, 3) for n in range(tile.rows)]
    operations: List[Operation] = []
    tiles: List[Tile] = []
    for placed, cuts in each:
        dx, dy = lefts[placed.column - 1], fronts[placed.row - 1]
        tiles.append(placed.model_copy(update={"x": dx, "y": dy}))
        operations += [_moved(op, dx, dy, placed.letter, many, differ) for op in cuts.operations]
    whole = first.model_copy(
        update={
            "stock": Stock(
                x=round(lefts[-1] + wide[-1], 3),
                y=round(fronts[-1] + deep[-1], 3),
                thickness=first.stock.thickness,
            ),
            "operations": operations,
            # The gentlest of the tiles' feeds and steps, so no tile is cut harder
            # than it asked to be.
            "feeds": first.feeds.model_copy(
                update={
                    "cut": min(c.feeds.cut for _, c in each),
                    "plunge": min(c.feeds.plunge for _, c in each),
                }
            ),
            "step_down": min(c.step_down for _, c in each),
            "stepover": min(c.stepover for _, c in each),
            "safe_z": max(c.safe_z for _, c in each),
        }
    )
    laid = Tiled(
        columns=tile.columns,
        rows=tile.rows,
        gap=tile.gap,
        tiles=tiles,
        # A spacing is measured only between tiles whose cuts lie alike: the same
        # edge of the same cut is then exactly a pitch apart, and no other way.
        pitch_x=lefts[1] if tile.columns > 1 and _lies(each[0][1]) == _lies(each[1][1]) else None,
        pitch_y=(
            fronts[1]
            if tile.rows > 1 and _lies(each[0][1]) == _lies(each[tile.columns][1])
            else None
        ),
        every=dict(tile.every),
    )
    return whole, laid.model_copy(update={"words": laid.said()})


def chord(round_mm: float, diameter: float) -> float:
    """Straight across between two points ``round_mm`` apart round stock ``diameter``
    across, measured on its surface."""
    return diameter * math.sin(round_mm / diameter)


def spacings(laid: Tiled, wrap: Optional[WrapOf] = None) -> List[Feature]:
    """What is measured between the tiles of a toolpath: the spacing across, tile a to
    the tile beside it, and up, tile a to the tile behind it. Wrapped round the rotary
    the rows go round the stock: that spacing is ``round``, a chord of the stock, and the
    stock across is measured with it."""
    out: List[Feature] = []
    same = "the same edge of the same cut on each, so the tool's width does not count"
    beside = next((t.letter for t in laid.tiles if t.column == 2 and t.row == 1), None)
    behind = next((t.letter for t in laid.tiles if t.column == 1 and t.row == 2), None)
    if laid.pitch_x is not None and beside:
        out.append(
            Feature(
                name="across",
                side="spacing",
                axis="X",
                size=laid.pitch_x,
                words=f"across: from tile a to tile {beside} along X, {same}, {laid.pitch_x:g} mm",
            )
        )
    # More than a quarter of the way round, a reading straight across tells little of
    # the turn, and past half way it tells nothing: no spacing round is named there.
    far = (
        wrap is not None and laid.pitch_y is not None and laid.pitch_y > wrap.diameter * math.pi / 4
    )
    if laid.pitch_y is not None and behind and not far:
        if wrap is None:
            out.append(
                Feature(
                    name="up",
                    side="spacing",
                    axis="Y",
                    size=laid.pitch_y,
                    words=f"up: from tile a to tile {behind} along Y, {same}, {laid.pitch_y:g} mm",
                )
            )
        else:
            straight = round(chord(laid.pitch_y, wrap.diameter), 3)
            out.append(
                Feature(
                    name="round",
                    side="spacing",
                    axis="A",
                    size=straight,
                    words=f"round: from tile a to tile {behind} straight across with "
                    f"calipers, {same}: {laid.pitch_y:g} mm round stock "
                    f"{wrap.diameter:g} mm across is {straight:g} mm straight",
                )
            )
            out.append(
                Feature(
                    name="stock",
                    side="stock",
                    size=wrap.diameter,
                    words=f"stock: the round stock across where the tiles are, "
                    f"{wrap.diameter:g} mm",
                )
            )
    return out
