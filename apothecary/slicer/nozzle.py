"""The nozzle fitted to a printer, and the slicer's machine that goes with it.

A printer's part names its nozzle among what it is fitted with (``BasePart.slots``, the
slot ``nozzle``), and a printer standing in a site keeps the one fitted to it as it keeps
any number of its own (``apothecary/as_built.py``). Its slicer profile names OrcaSlicer's
machine for one bore: ``Creality Ender-3 0.4 nozzle``. OrcaSlicer ships that machine once
for each bore it knows, the same name with another figure, each naming the process that
goes with it (``default_print_profile``).

So a slice follows the nozzle fitted (``applied``): where its bore is the profile's own,
the profile as it is; where it is another, the machine of that name for that bore and
that machine's own process, read from the installed release, said with why. A bore the
release has no such machine for is refused, saying the bores it has. Line widths, layer
heights' bounds and the filaments offered are the machine's, so they follow.

What is kept by bore (the first-layer offset, ``first_layer_offset.py``) asks ``bore``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List, Optional

from .modules import SlicerError
from .profiles import PrinterProfile

MODULE = "orcaslicer"
SLOT = "nozzle"
# OrcaSlicer's name for a machine with one bore: "Creality Ender-3 0.4 nozzle".
MACHINE = re.compile(r"^(?P<stem>.+) (?P<bore>\d+(?:\.\d+)?) nozzle$")
EPS = 1e-6


def fitted(site: Optional[str], printer: Optional[str]) -> Optional[dict]:
    """What fills the nozzle slot of ``printer`` in ``site``: its ``diameter`` and
    ``material``. None for a printer in no site, or whose part names no nozzle."""
    if not site or not printer:
        return None
    from .. import as_built, sites
    from ..hierarchy import find_node_by_path

    try:
        node = find_node_by_path(sites.store.get(site), printer)
    except (KeyError, ValueError):
        return None
    if node is None or not node.part_ref:
        return None
    try:
        return as_built.fitted(node.part_ref, node.params, SLOT)
    except (KeyError, ValueError):
        return None


def shipped(part_name: str) -> Optional[float]:
    """The bore of the nozzle ``part_name`` ships with; None where it names none."""
    from .. import as_built

    try:
        filled = as_built.fitted(part_name, None, SLOT)
    except (KeyError, ValueError):
        return None
    return float(filled["diameter"]) if filled else None


def own(profile: PrinterProfile) -> Optional[float]:
    """The bore the profile's own machine is for, read from its name; None where the
    name says none."""
    named = MACHINE.match(str((profile.sections.get(MODULE) or {}).get("machine") or ""))
    return float(named["bore"]) if named else None


def bore(profile: PrinterProfile, site: Optional[str], printer: Optional[str]) -> Optional[float]:
    """The bore of the nozzle on ``printer``: the one fitted to it in ``site``, else the
    one its part ships with. None where its part names no nozzle."""
    filled = fitted(site, printer)
    return float(filled["diameter"]) if filled else shipped(profile.part)


def same(a: Optional[float], b: Optional[float]) -> bool:
    return a is not None and b is not None and abs(a - b) < EPS


def _resources(resources: Optional[Path]) -> Path:
    if resources is not None:
        return resources
    from .modules import get_module

    return get_module(MODULE)._resources()  # type: ignore[attr-defined]


def bores(profile: PrinterProfile, resources: Optional[Path] = None) -> List[float]:
    """Every bore the installed release has the profile's machine for, smallest first."""
    from .modules.orcaslicer import vendor_index

    section = profile.sections.get(MODULE) or {}
    named = MACHINE.match(str(section.get("machine") or ""))
    if not named:
        return []
    index = vendor_index(_resources(resources), section.get("vendor"))
    found = []
    for name, path in index.items():
        other = MACHINE.match(name)
        if other and other["stem"] == named["stem"] and "machine" in path.parts:
            found.append(float(other["bore"]))
    return sorted(found)


def applied(
    profile: PrinterProfile,
    site: Optional[str],
    printer: Optional[str],
    module: str,
    resources: Optional[Path] = None,
    proposed: Optional[dict] = None,
) -> PrinterProfile:
    """``profile`` with the machine and process its next slice takes for the nozzle
    fitted to ``printer``. The profile as it is where the bore fitted is its own, where
    nothing says what is fitted, or the slice is by another slicer module. Refused where
    the installed release has no machine of that name for the bore. ``proposed`` is a
    nozzle asked about in place of the one fitted: what a slice would take were it."""
    if module != MODULE:
        return profile
    filled = proposed if proposed is not None else fitted(site, printer)
    mine = own(profile)
    if filled is None or mine is None or same(float(filled["diameter"]), mine):
        return profile
    from .modules.orcaslicer import flatten, vendor_index

    wanted = float(filled["diameter"])
    section = json.loads(json.dumps(profile.sections.get(MODULE) or {}))
    stem = MACHINE.match(section["machine"])["stem"]  # type: ignore[index]
    machine = f"{stem} {wanted:g} nozzle"
    index = vendor_index(_resources(resources), section.get("vendor"))
    whose = f"{site}'s {printer}"
    has_it = "would have" if proposed is not None else "has"
    if machine not in index or "machine" not in index[machine].parts:
        has = ", ".join(f"{b:g}" for b in bores(profile, resources)) or "none"
        raise SlicerError(
            f"{whose} {has_it} a {wanted:g} mm nozzle fitted, and OrcaSlicer has no machine "
            f"{machine!r}: it has {stem} for {has} mm. Fit one of those (Tool), or name "
            f"a machine for {wanted:g} in {profile.file}"
        )
    flat, _chain = flatten(index, machine, "machine")
    process = flat.get("default_print_profile")
    if not isinstance(process, str) or process not in index:
        raise SlicerError(
            f"OrcaSlicer's machine {machine!r} names no process of its own "
            f"(default_print_profile {process!r}): none is chosen for {whose}'s "
            f"{wanted:g} mm nozzle"
        )
    section["machine"], section["process"] = machine, process
    section["machine_chosen"] = (
        f"for the {wanted:g} mm nozzle fitted to {whose}; the profile's own is for {mine:g} mm"
    )
    return profile.model_copy(update={"sections": {**profile.sections, MODULE: section}})


def first_layer(
    profile: PrinterProfile,
    site: Optional[str],
    printer: Optional[str],
    resources: Optional[Path] = None,
) -> dict:
    """The first layer ``printer`` lays with the nozzle fitted to it, as its slicer
    draws it: the ``bore``, the first layer's height (``layer``) and its line's width
    (``width``), mm, read from the process a slice takes for that bore
    (``initial_layer_print_height``, ``initial_layer_line_width``). What is drawn for a
    first layer, a square or a ladder's strips, is drawn to these. ``layer`` and
    ``width`` are None where the process states none."""
    from .modules.orcaslicer import flatten, vendor_index

    took = applied(profile, site, printer, MODULE, resources).sections.get(MODULE) or {}
    index = vendor_index(_resources(resources), took.get("vendor"))
    flat, _chain = flatten(index, str(took.get("process")), "process")

    def number(key: str) -> Optional[float]:
        value = flat.get(key)
        value = value[0] if isinstance(value, list) and value else value
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    return {
        "bore": bore(profile, site, printer),
        "layer": number("initial_layer_print_height"),
        "width": number("initial_layer_line_width"),
        "process": took.get("process"),
    }


def answer(
    profile: PrinterProfile,
    site: Optional[str],
    printer: Optional[str],
    resources: Optional[Path] = None,
    proposed: Optional[dict] = None,
) -> dict:
    """What the Tool window says of a printer's nozzle and its slices: the nozzle fitted
    (or ``proposed`` in its place), the bore the profile is for, the machine and process
    a slice takes, the bores the release has, and why not where a slice would be
    refused."""
    filled = proposed if proposed is not None else fitted(site, printer)
    out: dict = {
        "fitted": filled,
        "profile": own(profile),
        "bores": [],
        "machine": (profile.sections.get(MODULE) or {}).get("machine"),
        "process": (profile.sections.get(MODULE) or {}).get("process"),
        "chosen": None,
        "refused": None,
    }
    try:
        out["bores"] = bores(profile, resources)
        took = applied(profile, site, printer, MODULE, resources, proposed).sections
        took = took.get(MODULE) or {}
        out.update(
            machine=took.get("machine"),
            process=took.get("process"),
            chosen=took.get("machine_chosen"),
        )
    except SlicerError as exc:
        out["refused"] = str(exc)
    return out
