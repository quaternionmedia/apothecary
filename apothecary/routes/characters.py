"""``GET /characters``: the characters a font draws, each with its name, and those a
query finds (``apothecary/characters.py``).

With no ``font``, the fonts there are. With one, its characters: all of them in the
font's order, or with ``q`` those whose Unicode name has every word of the query, best
first. ``limit`` and ``start`` take them a page at a time, and ``category`` one of the
emoji font's categories, or the emoji kept as ``recent`` or ``favourites``.

``/characters/kept`` is the emoji taken last and those marked as favourites, kept in
the state folder: ``POST .../took`` puts one first among the recent, and
``PUT .../favourites`` marks one or takes its mark off.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(tags=["parts"])


@router.get("/characters")
def characters_found(
    font: Optional[str] = Query(None, description="A font, as its row here names it."),
    q: str = Query("", max_length=80, description="Words of a character's name, or one pasted."),
    limit: int = Query(0, ge=0, le=5000, description="No more than this many; 0 for all."),
    start: int = Query(0, ge=0, description="From this place among those found."),
    category: str = Query(
        "", max_length=20, description="One of the font's categories, recent or favourites."
    ),
) -> Dict[str, Any]:
    """The fonts, or one font's characters and its categories: 404 for a font that is
    none of them or a category it does not have."""
    from .. import characters

    if font is None:
        return {"fonts": characters.fonts()}
    try:
        return {
            **characters.found(font, q, limit, start, category),
            "categories": characters.categories(font),
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None


class Took(BaseModel):
    character: str = Field(..., min_length=1, max_length=8)


class Favoured(BaseModel):
    character: str = Field(..., min_length=1, max_length=8)
    on: bool = True


@router.get("/characters/kept")
def characters_kept() -> Dict[str, Any]:
    """The emoji taken last, the latest first, and the favourites."""
    from .. import characters

    return characters.kept()


@router.post("/characters/kept/took")
def character_took(body: Took) -> Dict[str, Any]:
    """One emoji taken: first among the recent ones."""
    from .. import characters

    try:
        return characters.took(body.character)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.put("/characters/kept/favourites")
def character_favoured(body: Favoured) -> Dict[str, Any]:
    """One emoji marked as a favourite, or its mark taken off."""
    from .. import characters

    try:
        return characters.favour(body.character, body.on)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
