"""``GET /parts/{name}/problems``: what is wrong with a part as drawn, for a set of its
values.

A part that says its problems (``BasePart.problems``) is answered with each one: what is
wrong in words, the part's own fields that would change it, the mark it is about, the
machine it matters to, and the box round its place in the part's frame. A part that says
none is answered with an empty list. Nothing is refused for having problems: a part with
problems is still drawn and still made.

Nothing here runs OpenSCAD. With ``variant`` naming a render the cache holds, the values
are that render's where none are given, and its mesh is read too: an edge of it that two
faces do not share is a problem of its own. With a bed, ``bed=X,Y`` or the printer pinned
in ``site``, a part larger than it is said.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import ValidationError

router = APIRouter(tags=["parts"])


@router.get("/parts/{name}/problems")
def part_problems(
    name: str,
    params: Optional[str] = Query(
        None,
        max_length=10_000,
        description="The part's values as JSON, as Parameters stages them; its own where "
        "left out.",
    ),
    variant: Optional[str] = Query(
        None,
        description="A render the cache holds, by its key: its mesh is read, and its "
        "values are used where params gives none.",
    ),
    nozzle: Optional[float] = Query(
        None,
        gt=0,
        le=2,
        description="The bore of the nozzle that prints it, mm; the part's own where "
        "left out.",
    ),
    bed: Optional[str] = Query(
        None,
        max_length=40,
        description="How wide and how deep the bed or the stock it is made on is, as X,Y "
        "in mm.",
    ),
    site: Optional[str] = Query(
        None, description="A site: the bed is its pinned printer's, where bed gives none."
    ),
    printer: Optional[str] = Query(
        None, description="With site: the path of the printer there, where it has several."
    ),
) -> Dict[str, Any]:
    """The part's problems at these values: 400 for params that are no JSON object, 404
    for a variant the cache does not hold, 422 for values the part's model refuses."""
    from ..api import load_part_wrapper, pinned_build_volume
    from ..meshes import MeshError, read_mesh
    from ..projects.parts import variants

    part = load_part_wrapper(name)
    try:
        given = json.loads(params) if params else {}
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"params is not JSON: {exc}") from None
    if not isinstance(given, dict):
        raise HTTPException(status_code=400, detail="params is a JSON object of the part's values")
    size, bed_of = None, None
    if bed:
        try:
            size = tuple(float(v) for v in bed.split(","))
        except ValueError:
            size = ()
        if len(size) != 2 or min(size) <= 0:
            raise HTTPException(status_code=422, detail="bed wants X,Y: two lengths in mm")
        bed_of = "as given"
    elif site is not None:
        volume, where = pinned_build_volume(site, printer)
        if volume is None:
            raise HTTPException(status_code=422, detail=f"{where[0]}: {where[1]}, or give bed=X,Y")
        size, bed_of = (volume[0], volume[1]), where
    mesh = None
    if variant is not None:
        record = (
            variants.read_variant(part, variant) if variants.KEY_PATTERN.match(variant) else None
        )
        if record is None:
            raise HTTPException(
                status_code=404,
                detail=f"no variant {variant!r} of the part {part.name} is cached: Apply it again",
            )
        if not given:
            given = dict(record.get("params") or {})
        try:
            mesh = read_mesh(variants.variant_paths(part, variant)[0])
        except (OSError, MeshError) as exc:
            raise HTTPException(status_code=404, detail=f"variant {variant!r}: {exc}") from None
    try:
        values = part.validate_overrides(given)
        found = part.problems(values, nozzle=nozzle, mesh=mesh, bed=size)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {
        "part": part.name,
        "params": values,
        "says": part.has_problems,
        "mesh": variant if mesh is not None else None,
        "bed": list(size) if size else None,
        "bed_of": bed_of,
        "problems": [problem.model_dump(mode="json") for problem in found],
    }
