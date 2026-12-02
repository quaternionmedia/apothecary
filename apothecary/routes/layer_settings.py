"""A site's layers as they were set: each layer's colour and opacity, kept for the site
(``apothecary/layer_settings.py``; docs/viewer.md, "Layers").

- ``GET /sites/{s}/layers`` reads what is set.
- ``PUT /sites/{s}/layers/{layer}`` ``{colour?, opacity?}`` sets one layer. A field left
  out stays as it was, and ``null`` puts it back to the table's own.
- ``DELETE /sites/{s}/layers`` puts every layer of the site back to the table's own.

Each answers with what the page draws the site's layers with: the table with the colours
set in their places (``layer_colours``), the opacities set (``layer_opacities``), the
facets in the same colours (``facets``) and the document as kept (``layer_settings``). A
refusal is a 422 that says why. A change is told on the surfaces' stream as ``layers``,
keyed by the site, its body the same answer, so another browser on the site draws it.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Union

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, StrictFloat, StrictInt, StrictStr

from .. import layer_settings, sites, surfaces

router = APIRouter(tags=["layers"])

LAYERS = "layers"


class LookIn(BaseModel):
    """What to set of one layer. A field left out stays as it was."""

    colour: Optional[StrictStr] = None
    opacity: Optional[Union[StrictInt, StrictFloat]] = None

    model_config = ConfigDict(extra="forbid")


def _answer(name: str) -> Dict[str, Any]:
    from ..api import part_category

    return {"site": name, **layer_settings.looks(name, sites.store.get(name), part_category)}


def _told(name: str) -> Dict[str, Any]:
    answer = _answer(name)
    surfaces.changed(LAYERS, key=name, body=answer)
    return answer


@router.get("/sites/{name}/layers")
def read_layers(name: str) -> Dict[str, Any]:
    """What is set of the site's layers, and the colours and opacities the page draws them
    in."""
    return _answer(name)


@router.put("/sites/{name}/layers/{layer}")
def set_layer(name: str, layer: str, body: LookIn) -> Dict[str, Any]:
    """One layer's colour, opacity or both, kept for the site."""
    sites.store.get(name)
    given = {field: getattr(body, field) for field in body.model_fields_set}
    try:
        layer_settings.set_look(name, layer, **given)
    except layer_settings.Refused as refused:
        raise HTTPException(status_code=422, detail=str(refused)) from None
    return _told(name)


@router.delete("/sites/{name}/layers")
def clear_layers(name: str) -> Dict[str, Any]:
    """Every layer of the site back to the table's own colour, drawn whole."""
    sites.store.get(name)
    try:
        layer_settings.clear(name)
    except layer_settings.Refused as refused:
        raise HTTPException(status_code=422, detail=str(refused)) from None
    return _told(name)


def _snapshot(words: Dict[str, str]) -> Dict[str, Any]:
    return _answer(words["site"])


surfaces.register(
    surfaces.Surface(
        name=LAYERS,
        frame="none",
        about="a site's layers as they were set: each one's colour and opacity",
        snapshot=_snapshot,
        takes=("site",),
        needs=("site",),
        tells=True,
        owner=__name__,
    )
)
