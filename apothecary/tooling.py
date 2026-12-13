"""A machine's tool: the bit in a router, the nozzle on a printer, and what follows from it.

A machine's part names what it is fitted with (``BasePart.slots``). One of those is the
thing that touches the work: a router's end mill (the slot ``tool``), a printer's nozzle
(``nozzle``). It is changed more often than anything else on the machine, and more
follows from it than from anything else: a toolpath's passes and feeds and how deep it
may cut, a slice's machine and lines, and the corrections found with it.

``answer`` says, for one machine of a site, which slot that is, what fills it, what the
part ships it with, and what follows from it, each line with where it comes from. Asked
with ``filling``, it says what would follow were that fitted in its place: nothing is
kept by asking. Keeping is ``as_built.keep``, as any of the machine's numbers are kept;
the tools not fitted are on the site's rack (``apothecary/rack.py``).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import as_built, rack
from .hierarchy import Assembly, find_node_by_path

# The slot that is the machine's tool, by the kind of machine its part is.
TOOL_SLOT = {"router": "tool", "printer": "nozzle"}


class Refused(ValueError):
    """A machine with no tool to say, or a tool that is not one, and why."""


def _line(label: str, value: str, source: str, state: str = "ok") -> Dict[str, str]:
    return {"label": label, "value": value, "source": source, "state": state}


def _router(site: str, path: str, name: str, filled: Dict[str, Any]) -> List[Dict[str, str]]:
    from .cam import measured
    from .cam.models import Feeds
    from .cam.service import feed_share

    width, flutes = float(filled["diameter"]), int(filled["flutes"])
    share, base = feed_share(width), Feeds()
    lines = [
        _line(
            "Pass depth",
            f"no deeper than {width / 2:g} mm a pass",
            "half the tool's width (cam/service.py)",
        ),
        _line(
            "Feeds",
            f"cut {round(base.cut * share):g}, plunge {round(base.plunge * share):g} mm/min "
            f"where a part names none ({share:.0%} of its own)",
            f"in proportion to its width; {flutes} flute{'s' if flutes != 1 else ''}",
        ),
    ]
    if filled.get("length") is not None:
        lines.append(
            _line(
                "Deepest cut",
                f"{float(filled['length']):g} mm; a part cut deeper is refused",
                "the tool's cutting length",
            )
        )
    allowance, unapplied = measured.applied(site, measured.router_node(site, path), width, flutes)
    if allowance is not None:
        lines.append(_line("Allowance", f"{allowance.value:+.3f} mm", allowance.source))
    else:
        lines.append(
            _line(
                "Allowance",
                "none: the next toolpath is cut to the tool's width as said",
                unapplied or f"none measured for {name} yet: cut a 😮 and measure it (Feedback)",
                "warn" if unapplied else "ok",
            )
        )
    lines.append(
        _line(
            "Parts drawn for a tool",
            f"cut only where they name a {width:g} mm end mill",
            "a part that names its own tool is refused with another fitted",
        )
    )
    return lines


def _printer(
    site: str, path: str, part_ref: str, filled: Dict[str, Any], proposed: bool
) -> List[Dict[str, str]]:
    from .slicer import first_layer_offset, nozzle
    from .slicer.modules import SlicerError
    from .slicer.profiles import load_profile

    try:
        profile = load_profile(part_ref)
    except SlicerError as exc:
        return [_line("Slices", "none", str(exc), "warn")]
    said = nozzle.answer(profile, site, path, proposed=filled if proposed else None)
    bore = float(filled["diameter"])
    lines = []
    if said["refused"]:
        lines.append(_line("Slices", "refused", said["refused"], "refused"))
    else:
        lines.append(
            _line(
                "Slicer's machine",
                str(said["machine"]),
                said["chosen"] or f"{profile.file}: the profile's own, for {said['profile']:g} mm",
            )
        )
        lines.append(_line("Process", str(said["process"]), "the machine's own process"))
    if said["bores"]:
        lines.append(
            _line(
                "Bores the slicer has",
                ", ".join(f"{b:g}" for b in said["bores"]) + " mm",
                "the installed slicer's machines of this name",
            )
        )
    other = None if nozzle.same(bore, nozzle.shipped(part_ref)) else bore
    held = first_layer_offset.kept(site, path, other) if first_layer_offset.names(profile) else None
    if held is not None:
        note = f" ({held.kept.note})" if held.kept.note else ""
        lines.append(
            _line(
                "First-layer offset",
                f"{held.kept.offset:+.2f} mm: the nozzle {first_layer_offset.words(held.kept.offset)}",
                f"kept for a {bore:g} mm nozzle {held.kept.at:%Y-%m-%d %H:%M} UTC{note}",
            )
        )
    elif first_layer_offset.names(profile):
        lines.append(
            _line(
                "First-layer offset",
                "0: none kept for this bore",
                "found by printing a one-layer square, in the printer's Print window",
                "warn",
            )
        )
    lines.append(
        _line(
            "Parts drawn for a nozzle",
            f"sliced only where they declare {bore:g} mm, or none",
            "a part that declares another nozzle is refused, saying so",
        )
    )
    return lines


def answer(
    site_name: str, site: Assembly, path: str, filling: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """The tool of the machine at ``path``: its slot, what fills it, what its part ships
    it with, what follows from it, and the machine's dated record. With ``filling``,
    ``proposed`` is that tool read whole over the one fitted, and ``follows`` is what
    would follow from it."""
    node = find_node_by_path(site, path)
    if node is None:
        raise Refused(f"{site_name} has no piece at {path}")
    if not node.part_ref:
        raise Refused(f"{path} is built from no part, and has no tool")
    from .projects.parts.skeleton import ROOT
    from .projects.registry import part_named

    part = part_named(node.part_ref, ROOT)
    kind = getattr(part, "machine", None)
    slots = as_built.slots(node.part_ref, node.params)
    slot = next((s for s in slots if s["id"] == TOOL_SLOT.get(kind or "")), None)
    if slot is None:
        raise Refused(
            f"{path} is no machine with a tool of its own: a router has its end mill and "
            "a printer its nozzle"
        )
    filled = {k: v for k, v in slot["filled"].items() if k in slot["params"]}
    proposed = None
    if filling is not None:
        try:
            proposed = rack.checked(node.part_ref, slot["id"], {**filled, **filling})
        except rack.Refused as exc:
            raise Refused(str(exc)) from exc
    now = proposed if proposed is not None else filled
    name = node.name or path
    follows = (
        _router(site_name, path, name, now)
        if kind == "router"
        else _printer(site_name, path, node.part_ref, now, proposed is not None)
    )
    from .projects.parts.params import params_spec

    spec = {field.name: field for field in params_spec(part).fields}
    # Each of the slot's numbers as the Parameters window's control needs it (ParamField),
    # under the word the slot says it by.
    fields = [
        {"name": said, "param": held, "field": spec[held].model_dump(mode="json")}
        for said, held in slot["params"].items()
        if held in spec
    ]
    return {
        "site": site_name,
        "path": path,
        "name": name,
        "part": node.part_ref,
        "machine": kind,
        "slot": slot,
        "fields": fields,
        "filled": filled,
        "shipped": {
            k: v
            for k, v in as_built.fitted(node.part_ref, None, slot["id"]).items()
            if k in slot["params"]
        },
        "proposed": proposed,
        "follows": follows,
        "record": as_built.record(site_name, path),
    }
