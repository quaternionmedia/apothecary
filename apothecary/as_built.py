"""A site's pieces as they are built: the numbers a person keeps for one piece, in one site.

A part's source says how it is shipped: its SCAD and its wrapper's defaults. A piece
standing in a site is one of that part as somebody built it, and it changes: a router
gets a longer table, a printer another plate, a pedal is made wider. The numbers kept
for a piece are its part's parameters where they are not the part's own, kept in the
state folder, ``built/<site>.json``, by the path the program builds the piece at, and
stood in the site each time it is built (``stand``), as a node's name and a camera are
(``apothecary/renames.py``).

A piece's numbers are its node's ``params`` (``apothecary/hierarchy.py``): what the site
says of it over the part's defaults, with what is kept here over that. Its footprint is
the part's bounds at them, and a machine's working volume and where it starts are the
part's at them (``BasePart.machine_at``), so what is drawn, what a toolpath or a slice
is checked against and what moves all follow the piece as built. Nothing here writes the
part: a kept number is this piece's, in this site.

Machine state: never committed.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from . import renames
from .hierarchy import Assembly, find_node_by_path
from .state_folder import state_dir, write_whole


class Refused(ValueError):
    """Numbers that are not kept, and why."""


def _file(site: str) -> Path:
    if not renames.SITE_NAME.match(site or ""):
        raise Refused(f"no numbers are kept for a site called {site!r}")
    return state_dir() / "built" / f"{site}.json"


def _all(site: str) -> Dict[str, Dict[str, Any]]:
    try:
        held = json.loads(_file(site).read_text(encoding="utf-8"))
    except (OSError, ValueError, Refused):
        return {}
    pieces = held.get("pieces") if isinstance(held, dict) else None
    return {str(k): v for k, v in pieces.items() if isinstance(v, dict)} if pieces else {}


def kept(site: str, path: str) -> Optional[Dict[str, Any]]:
    """What is kept for the piece at ``path`` (as it is named now): its ``params``, the
    ``part`` they are numbers of and when they were ``kept``. None where nothing is."""
    return _all(site).get(renames.written(site, path))


def pieces(site: str) -> Dict[str, Dict[str, Any]]:
    """Every piece of ``site`` kept at numbers of its own, by the path the program builds
    it at: its record."""
    return _all(site)


def _part(ref: str):
    from .projects.parts.skeleton import ROOT
    from .projects.registry import part_named

    return part_named(ref, ROOT)


def apply(node: Assembly, params: Dict[str, Any], own: Optional[Assembly] = None) -> None:
    """``node`` stood at ``params`` over what the site says of it: its ``params``, its
    footprint and, for a machine, its working volume and where that starts. ``own`` is
    the node as the program builds it, which the numbers are laid over."""
    part = _part(node.part_ref)
    base = dict((own.params if own is not None else node.params) or {})
    node.params = {**base, **params} or None
    bounds = part.get_bounds(node.params or {})
    if bounds is not None:
        node.footprint = bounds
    elif own is not None:
        node.footprint = own.footprint
    machine = part.machine_at(node.params or {})
    if machine is not None and node.build_volume is not None:
        node.build_volume = machine["volume"]
        node.build_origin = machine["origin"]
    elif own is not None:
        node.build_volume, node.build_origin = own.build_volume, own.build_origin


def keep(
    site_name: str, site: Assembly, programmed: Assembly, path: str, params: Dict[str, Any]
) -> Dict[str, Any]:
    """``params`` kept for the piece at ``path`` and stood in ``site``: the whole of what
    is kept for it, replacing what was. ``programmed`` is the site as the program builds
    it, with nothing kept stood in it (``SiteStore.programmed``). The part checks them as it checks any
    (``validate_overrides``), and they are kept as it read them, without those that are
    the part's own."""
    node = find_node_by_path(site, path)
    if node is None:
        raise Refused(f"{site_name} has no piece at {path}")
    if not node.part_ref:
        raise Refused(
            f"{path} is built from no part: its numbers are the site's own, and none are kept"
        )
    part = _part(node.part_ref)
    try:
        checked = part.validate_overrides(params)
    except ValueError as exc:
        raise Refused(f"{node.part_ref}: {exc}") from exc
    if part.params_model is not None:
        defaults = part.params_model().model_dump()
        checked = {k: v for k, v in checked.items() if defaults.get(k) != v}
    if not checked:
        was = forget(site_name, site, programmed, path)
        return was or {"params": {}, "part": node.part_ref, "kept": None}
    record = {
        "part": node.part_ref,
        "params": checked,
        "kept": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    pieces = _all(site_name)
    pieces[renames.written(site_name, path)] = record
    write_whole(_file(site_name), json.dumps({"pieces": pieces}, indent=2, sort_keys=True))
    apply(node, checked, find_node_by_path(programmed, path))
    return record


def forget(
    site_name: str, site: Assembly, programmed: Assembly, path: str
) -> Optional[Dict[str, Any]]:
    """What is kept for the piece at ``path`` let go, and the piece stood as the program
    builds it. What was kept, or None where nothing was."""
    pieces = _all(site_name)
    was = pieces.pop(renames.written(site_name, path), None)
    if was is None:
        return None
    write_whole(_file(site_name), json.dumps({"pieces": pieces}, indent=2, sort_keys=True))
    node, own = find_node_by_path(site, path), find_node_by_path(programmed, path)
    if node is not None and own is not None:
        node.params, node.footprint = own.params, own.footprint
        node.build_volume, node.build_origin = own.build_volume, own.build_origin
    return was


def stand(site_name: str, site: Assembly) -> None:
    """Every piece of ``site`` stood at the numbers kept for it. A record whose piece is
    gone, or is built from another part now, or whose numbers its part no longer takes,
    is left where it is and not stood: the site is built as the program has it."""
    for written, record in _all(site_name).items():
        node = find_node_by_path(site, renames.current(site_name, written))
        if node is None or node.part_ref != record.get("part"):
            continue
        try:
            checked = _part(node.part_ref).validate_overrides(record.get("params") or {})
        except ValueError:
            continue
        apply(node, checked)
