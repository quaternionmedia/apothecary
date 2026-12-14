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
A named cut of it keeps its name with the tile's letter after it, so each tile's size
is a feature a person measures by itself.
"""

from __future__ import annotations

from typing import Dict, List, Mapping, Optional, Tuple

from .models import (
    Cuts,
    Disc,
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
    plain,
)


def _named(name: Optional[str], letter: str, many: bool) -> Optional[str]:
    """A cut's name with its tile's letter, held to the length a name may be."""
    if name is None or not many:
        return name
    return f"{name[: 24 - 2].rstrip()} {letter}"


def _moved(op: Operation, dx: float, dy: float, letter: str, many: bool) -> Operation:
    name = _named(op.name, letter, many)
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
    for vary in (tile.across, tile.up):
        if vary is not None and vary.param not in known:
            raise ValueError(
                f"{vary.param} is no parameter of {part.name}: "
                f"{', '.join(sorted(known)) or 'it has none'}"
            )
    many = tile.columns * tile.rows > 1
    each: List[Tuple[Tile, Cuts]] = []
    for row in range(tile.rows):
        for column in range(tile.columns):
            varied: Dict[str, Value] = {}
            if tile.across is not None:
                varied[tile.across.param] = tile.across.values[column]
            if tile.up is not None:
                varied[tile.up.param] = tile.up.values[row]
            letter = chr(ord("a") + len(each))
            try:
                cuts = part.cuts({**params, **varied})
            except ValueError as exc:
                at = ", ".join(f"{k} {plain(v)}" for k, v in varied.items())
                raise ValueError(f"tile {letter}{f' ({at})' if at else ''}: {exc}") from exc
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
        operations += [_moved(op, dx, dy, placed.letter, many) for op in cuts.operations]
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
    laid = Tiled(columns=tile.columns, rows=tile.rows, gap=tile.gap, tiles=tiles)
    return whole, laid.model_copy(update={"words": laid.said()})
