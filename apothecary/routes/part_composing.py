"""``GET /parts/{name}/composing`` and ``GET /parts/{name}/set``: what a part composed in
the page can be, and a part that is a set of items, for a set of its values.

``composing`` answers what a surface that composes the part offers and holds no table
of: its kinds, each with the fields that apply to it, and what else is chosen from a
few (``BasePart.composing``). ``set`` answers a part that is a set (``BasePart.set_of``):
its list's field, each item with its label, its own move and turn and the box it stands
in, the pairs joined, and an item's fields as controls. Either answers ``null`` under
its own name for a part that says nothing of the kind, which is most of them.

Nothing here runs OpenSCAD.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import ValidationError

router = APIRouter(tags=["parts"])

VALUES = Query(
    None,
    max_length=20_000,
    description="The part's values as JSON, as Parameters stages them; its own where left out.",
)


def _at(name: str, params: Optional[str]):
    """The part, and its values as its model reads them: 400 for params that are no JSON
    object, 422 for values the model refuses."""
    from ..api import load_part_wrapper

    part = load_part_wrapper(name)
    try:
        given = json.loads(params) if params else {}
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"params is not JSON: {exc}") from None
    if not isinstance(given, dict):
        raise HTTPException(status_code=400, detail="params is a JSON object of the part's values")
    try:
        return part, part.validate_overrides(given)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.get("/parts/{name}/composing")
def part_composing(name: str, params: Optional[str] = VALUES) -> Dict[str, Any]:
    """What the part can be, for a surface that composes it."""
    part, values = _at(name, params)
    return {"part": part.name, "composing": part.composing(values)}


@router.get("/parts/{name}/set")
def part_set(name: str, params: Optional[str] = VALUES) -> Dict[str, Any]:
    """The part as a set of items at these values: where each stands."""
    part, values = _at(name, params)
    try:
        return {"part": part.name, "params": values, "set": part.set_of(values)}
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
