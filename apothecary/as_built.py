"""A site's pieces as they are built: the numbers a person keeps for one piece, in one site.

A part's source says how it is shipped: its SCAD and its wrapper's defaults. A piece
standing in a site is one of that part as somebody built it, and it changes: a router
gets a longer table, a printer another plate, a pedal is made wider. The numbers kept
for a piece are its part's parameters where they are not the part's own, kept in the
state folder, ``built/<site>.json``, by the path the program builds the piece at, and
stood in the site each time it is built (``stand``), as a node's name and a camera are
(``apothecary/renames.py``).

A machine is also fitted with things that are changed on it: its tool, its spindle, its
probe, its board. Its part says which (``BasePart.slots``), each as shipped, and what
fills one is kept here too (``fit``), where it is not the part's own. Every keeping,
fitting and letting go is written in the piece's record with its date (``record``): what
it was, and what it is now.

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
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pydantic_core import to_jsonable_python

from . import renames, surfaces
from .hierarchy import Assembly, find_node_by_path
from .state_folder import state_dir, write_whole

# The surface that says a machine was switched (``apothecary/switching.py`` declares it):
# what it is fitted with kept or let go here, a filament loaded, a plate put on it.
SWITCHES = "switches"


def told(site: str, path: str) -> None:
    """Say that what the machine at ``path`` of ``site`` has was changed, to every page
    following the ``switches`` surface: each then reads the machine again instead of
    holding what it read before. Said by whoever keeps it; nothing where no server
    declared the surface (a command writing the state folder by itself)."""
    if SWITCHES in surfaces.names():
        surfaces.changed(SWITCHES, key=site, body={"site": site, "path": path})


class Refused(ValueError):
    """Numbers that are not kept, and why."""


class Busy(RuntimeError):
    """A machine whose numbers are not kept now, and why: a job runs on it."""


# Who says a machine is at work: ``(site, path)`` to why its numbers are not kept now,
# or None. api.py registers the firmware's answer (a job streaming to its board, a bed
# reading, a heater experiment), so nothing here knows of ports. What a machine is
# cutting or printing was written for what it has, and the guards its lines pass read
# these numbers as they go.
BUSY: List[Callable[[str, str], Optional[str]]] = []


def busy(site: str, path: str) -> Optional[str]:
    """Why what is kept for the piece at ``path`` is not changed now; None where it may be."""
    for answer in BUSY:
        why = answer(site, path)
        if why:
            return why
    return None


# One keeping at a time: each reads the site's file, changes one piece in it and writes
# it whole, and two at once would write over one another.
_KEEPING = threading.RLock()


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
    ``part`` they are numbers of and when they were ``kept``, and its dated record
    (``log``). None where nothing is."""
    return _all(site).get(renames.written(site, path))


def pieces(site: str) -> Dict[str, Dict[str, Any]]:
    """Every piece of ``site`` kept at numbers of its own, by the path the program builds
    it at: its record."""
    return _all(site)


def _part(ref: str):
    from .projects.parts.skeleton import ROOT
    from .projects.registry import part_named

    return part_named(ref, ROOT)


def part_of(ref: str):
    """The part a piece is built from, by its name in the registry."""
    return _part(ref)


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


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write(site_name: str, pieces: Dict[str, Dict[str, Any]]) -> None:
    write_whole(_file(site_name), json.dumps({"pieces": pieces}, indent=2, sort_keys=True))


def _noted(record: Dict[str, Any], what: str, was: Any, now: Any) -> None:
    """A line of the piece's dated record: what changed, what it was and what it is."""
    record.setdefault("log", []).append({"at": _now(), "what": what, "was": was, "now": now})


def record(site: str, path: str) -> list:
    """The piece's dated record, oldest first: each keeping, fitting and letting go."""
    return list((kept(site, path) or {}).get("log") or [])


def _values(part, params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Every parameter of ``part`` at ``params``: its defaults with them over."""
    if part.params_model is None:
        return dict(params or {})
    return part.params_model(**(params or {})).model_dump()


def slots(part_ref: Optional[str], params: Optional[Dict[str, Any]]) -> list:
    """Each slot of a machine built from ``part_ref`` and standing at ``params`` (its
    node's): its part's slot, what fills it, and whether that is this machine's own or
    as the part ships it."""
    if not part_ref:
        return []
    part = _part(part_ref)
    now, shipped = _values(part, params), _values(part, None)
    out = []
    for slot in part.slots:
        filled = slot.filled(now)
        own = filled != slot.filled(shipped)
        out.append({**slot.model_dump(), "filled": filled, "from": "kept" if own else "part"})
    return out


def fitted(
    part_ref: Optional[str], params: Optional[Dict[str, Any]], slot_id: str
) -> Optional[Dict[str, Any]]:
    """What fills ``slot_id`` of a machine built from ``part_ref`` and standing at
    ``params``. None where its part names no such slot."""
    return next((s["filled"] for s in slots(part_ref, params) if s["id"] == slot_id), None)


def fit(
    site_name: str,
    site: Assembly,
    programmed: Assembly,
    path: str,
    slot_id: str,
    filling: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """``filling`` kept as what fills ``slot_id`` of the machine at ``path``: whether it
    is fitted and its numbers, as the slot says them, or with ``None`` the slot as its
    part ships it. They are kept as the machine's own numbers are (``keep``), beside
    the rest of what is kept for it. What is kept for the machine is answered."""
    node = find_node_by_path(site, path)
    if node is None:
        raise Refused(f"{site_name} has no piece at {path}")
    if not node.part_ref:
        raise Refused(f"{path} is built from no part, and has nothing fitted to keep")
    part = _part(node.part_ref)
    slot = next((s for s in part.slots if s.id == slot_id), None)
    if slot is None:
        names = ", ".join(s.id for s in part.slots) or "none"
        raise Refused(f"{node.part_ref} has no {slot_id} to fit: it has {names}")
    said = {**slot.params, **({"fitted": slot.fitted} if slot.fitted else {})}
    unknown = sorted(set(filling or {}) - set(said))
    if unknown:
        takes = ", ".join(sorted(said)) or "nothing to set"
        raise Refused(f"{slot.name} takes {takes}, not {', '.join(unknown)}")
    now = dict((kept(site_name, path) or {}).get("params") or {})
    for held in slot.names():
        now.pop(held, None)
    now.update({said[name]: value for name, value in (filling or {}).items()})
    return keep(site_name, site, programmed, path, now)


def keep(
    site_name: str, site: Assembly, programmed: Assembly, path: str, params: Dict[str, Any]
) -> Dict[str, Any]:
    """``params`` kept for the piece at ``path`` and stood in ``site``: the whole of the
    numbers kept for it, replacing what were. ``programmed`` is the site as the program
    builds it, with nothing kept stood in it (``SiteStore.programmed``). The part checks
    them as it checks any (``validate_overrides``), and they are kept as it read them,
    without those that are the part's own. What a machine is fitted with is among them.
    Its dated record stays."""
    why = busy(site_name, path)
    if why:
        # By whichever route the numbers came: a switch, Selected's Keep here, a slot's own.
        raise Busy(f"{path}'s numbers are not kept now: {why}")
    with _KEEPING:
        return _keep(site_name, site, programmed, path, params)


def _keep(
    site_name: str, site: Assembly, programmed: Assembly, path: str, params: Dict[str, Any]
) -> Dict[str, Any]:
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
    # Kept as their numbers: a list's items changed by hand come back as models.
    checked = to_jsonable_python(checked)
    if part.params_model is not None:
        defaults = part.params_model().model_dump(mode="json")
        checked = {k: v for k, v in checked.items() if defaults.get(k) != v}
    pieces = _all(site_name)
    key = renames.written(site_name, path)
    held = pieces.get(key) or {"part": node.part_ref, "params": {}, "kept": None}
    was = dict(held.get("params") or {})
    held["part"], held["params"] = node.part_ref, checked
    held["kept"] = _now() if checked else None
    # Its dated record: each slot whose filling changed by its name, the rest as numbers.
    before, after = _values(part, was), _values(part, checked)
    of_slots = {name for slot in part.slots for name in slot.names()}
    for slot in part.slots:
        if slot.filled(before) != slot.filled(after):
            _noted(held, slot.name, slot.filled(before), slot.filled(after))
    plain = lambda values: {k: v for k, v in values.items() if k not in of_slots}  # noqa: E731
    if plain(was) != plain(checked):
        _noted(held, "its numbers", plain(was), plain(checked))
    pieces[key] = held
    _write(site_name, pieces)
    apply(node, checked, find_node_by_path(programmed, path))
    told(site_name, path)
    return held


def forget(
    site_name: str, site: Assembly, programmed: Assembly, path: str
) -> Optional[Dict[str, Any]]:
    """The numbers kept for the piece at ``path`` let go, and the piece stood at its
    part's own, as it is fitted among them. Its record says they were let go. The numbers
    that were kept, or None where none were."""
    why = busy(site_name, path)
    if why:
        raise Busy(f"{path}'s numbers are not let go now: {why}")
    was = (kept(site_name, path) or {}).get("params") or None
    if was is None:
        return None
    keep(site_name, site, programmed, path, {})
    return was


def stand(site_name: str, site: Assembly) -> None:
    """Every piece of ``site`` stood at the numbers kept for it and as it is fitted. A
    record whose piece is gone, or is built from another part now, or whose numbers its
    part no longer takes, is left where it is and not stood: the site is built as the
    program has it."""
    for written, held in _all(site_name).items():
        node = find_node_by_path(site, renames.current(site_name, written))
        if node is None or node.part_ref != held.get("part"):
            continue
        try:
            checked = _part(node.part_ref).validate_overrides(held.get("params") or {})
        except ValueError:
            continue
        apply(node, checked)
