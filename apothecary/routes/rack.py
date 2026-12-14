"""A site's rack of bits and nozzles, over HTTP (``apothecary/rack.py``).

- ``GET /sites/{s}/rack``: every tool kept on the rack. With ``?path=`` a machine's
  node, each says whether that machine takes it (``takes``: its part has that slot),
  whether it is the one fitted now (``fitted``), and for a router's bit the allowance
  that router keeps for it (``allowance``, ``cam/measured.py``), null where none is.
- ``PUT /sites/{s}/rack/{id}`` ``{name, part, slot, filling, note}``: a tool kept, or the
  one of that id replaced. 400 in the slot's own words where it is not one.
- ``DELETE /sites/{s}/rack/{id}``: taken off the rack, its photograph with it.
- ``PUT /sites/{s}/rack/{id}/photo``: the request's body kept as its photograph, by its
  ``Content-Type`` (JPEG, PNG or WebP). ``GET`` serves it, ``DELETE`` lets it go.

- ``GET /sites/{s}/nodes/{path}/tool``: the machine's tool (``apothecary/tooling.py``):
  its slot, what fills it, what its part ships it with, what follows from it and the
  machine's dated record. ``POST .../tool/follows`` ``{filling}``: the same for a tool
  asked about in its place, and nothing is kept.

Nothing here fits a tool to a machine: the page stages a rack tool's numbers on the
machine and Keep here keeps them (``PUT /sites/{s}/nodes/{path}/built``).
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .. import as_built, rack, sites, tooling
from ..hierarchy import find_node_by_path

router = APIRouter()


class ToolIn(BaseModel):
    name: str = Field(min_length=1, max_length=rack.NAME_MOST)
    part: str
    slot: str
    filling: Dict[str, Any] = Field(default_factory=dict)
    note: str = Field("", max_length=rack.NOTE_MOST)


def _allowance(site: str, path: Optional[str], tool: rack.Tool) -> Optional[Dict[str, Any]]:
    """The allowance the router at ``path`` keeps for this bit (``cam/measured.py``), by
    its diameter and flutes; None for a bit never measured on it, or no end mill."""
    if not path or tool.slot != "tool" or "diameter" not in tool.filling:
        return None
    from ..cam import measured

    kept, _unapplied = measured.applied(
        site, measured.router_node(site, path), tool.filling["diameter"], tool.filling.get("flutes")
    )
    return {"value": kept.value, "source": kept.source} if kept else None


def _row(
    site: str, tool: rack.Tool, part_ref: Optional[str], slots: list, path: Optional[str] = None
) -> Dict[str, Any]:
    slot = next((s for s in slots if s["id"] == tool.slot), None) if tool.part == part_ref else None
    return tool.model_dump(mode="json") | {
        "photo_url": f"/sites/{site}/rack/{tool.id}/photo" if tool.photo else None,
        "takes": slot is not None,
        "fitted": rack.fits(tool, part_ref, slot["filled"] if slot else None),
        "allowance": _allowance(site, path, tool) if slot is not None else None,
    }


def _answer(site: str, path: Optional[str] = None) -> Dict[str, Any]:
    part_ref, slots = None, []
    if path:
        node = find_node_by_path(sites.store.get(site), path)
        if node is None:
            raise HTTPException(status_code=404, detail=f"Node '{path}' not found in site '{site}'")
        part_ref = node.part_ref
        slots = as_built.slots(node.part_ref, node.params)
    return {
        "site": site,
        "path": path,
        "tools": [_row(site, tool, part_ref, slots, path) for tool in rack.tools(site)],
    }


@router.get("/sites/{site}/rack")
def site_rack(site: str, path: Optional[str] = None):
    """Every tool on the site's rack; with ``path``, as that machine takes them."""
    sites.store.get(site)
    return _answer(site, path)


@router.put("/sites/{site}/rack/{tool_id}")
def keep_tool(site: str, tool_id: str, body: ToolIn, path: Optional[str] = None):
    """Keep a tool on the rack, or replace the one of that id."""
    sites.store.get(site)
    try:
        rack.keep(site, tool_id, body.name, body.part, body.slot, body.filling, body.note)
    except rack.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _answer(site, path)


@router.delete("/sites/{site}/rack/{tool_id}")
def forget_tool(site: str, tool_id: str, path: Optional[str] = None):
    """Take a tool off the rack."""
    sites.store.get(site)
    if not rack.forget(site, tool_id):
        raise HTTPException(status_code=404, detail=f"{site}'s rack has no tool {tool_id!r}")
    return _answer(site, path)


@router.put("/sites/{site}/rack/{tool_id}/photo")
async def photograph_tool(site: str, tool_id: str, request: Request):
    """Keep the request's body as the tool's photograph."""
    sites.store.get(site)
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > rack.PHOTO_MOST:
        raise HTTPException(status_code=413, detail="a tool's photograph is at most 8 MB")
    media_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    data = await request.body()
    try:
        rack.photograph(site, tool_id, media_type, data)
    except rack.Refused as exc:
        missing = "has no tool" in str(exc)
        raise HTTPException(status_code=404 if missing else 400, detail=str(exc)) from exc
    return _answer(site)


@router.get("/sites/{site}/rack/{tool_id}/photo")
def tool_photo(site: str, tool_id: str):
    sites.store.get(site)
    found = rack.photo(site, tool_id)
    if found is None:
        raise HTTPException(status_code=404, detail=f"{tool_id} has no photograph")
    data, media_type = found
    return Response(
        content=data,
        media_type=media_type,
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/sites/{site}/rack/{tool_id}/photo")
def unphotograph_tool(site: str, tool_id: str):
    sites.store.get(site)
    if rack.unphotograph(site, tool_id) is None:
        raise HTTPException(status_code=404, detail=f"{site}'s rack has no tool {tool_id!r}")
    return _answer(site)


class Asked(BaseModel):
    """A tool asked about in place of the one fitted: the slot's numbers that differ."""

    filling: Dict[str, Any] = Field(default_factory=dict)


def _tool(site: str, path: str, filling: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    at = sites.store.get(site)
    if find_node_by_path(at, path) is None:
        raise HTTPException(status_code=404, detail=f"Node '{path}' not found in site '{site}'")
    try:
        return tooling.answer(site, at, path, filling)
    except tooling.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/sites/{site}/nodes/{path}/tool")
def machine_tool(site: str, path: str):
    """The machine's tool, what fills it and what follows from it."""
    return _tool(site, path, None)


@router.post("/sites/{site}/nodes/{path}/tool/follows")
def machine_tool_follows(site: str, path: str, body: Asked):
    """What would follow from another tool in its place. Nothing is kept."""
    return _tool(site, path, body.filling)
