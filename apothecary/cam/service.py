"""A part's toolpath written for a router, kept where the Cut card keeps a file,
and recorded beside it: the slicer's ``slice_into`` on the subtractive side. A
router with a measured correction kept for its tool has every toolpath written
with it (``measured.applied``)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from ..firmware import devices
from ..slicer.profiles import load_part
from ..state_folder import state_dir
from . import measured, rotary, tiles, toolpath
from .models import CutFor, CutRecord, FacesOf, RotaryCuts, TileOf, WrapOf


class CamError(Exception):
    """Why no toolpath was written: the part, its variant, or its cuts."""


def cuts_dir() -> Path:
    return state_dir() / "cuts"


def part_cuts(name: str, variant: Optional[str] = None):
    """The part named, and its cuts at its defaults or at the parameters of the
    cached variant ``variant`` (the one a page drew) -- its record's, or where it has none
    the top-level values of the draft it was drawn from. CamError when the part does
    not say how it is cut, the variant is not cached, or the part refuses to be cut at
    those numbers (a ValueError from its ``cuts``, its words kept)."""
    part = load_part(name)
    params: Dict[str, object] = {}
    if variant is not None:
        from ..projects.parts import variants

        record = (
            variants.read_variant(part, variant) if variants.KEY_PATTERN.match(variant) else None
        )
        if record is None:
            raise CamError(
                f"no variant {variant!r} of the part {name} is cached: Apply it again, then Toolpath"
            )
        params = dict(record.get("params") or {})
        if not params and part.params_model is not None:
            # A variant drawn from a draft of the part's text carries its values in that
            # text, not on the side: those the part's model names are read from it, so a
            # number changed in the text is the number cut. An edit of its body is drawn
            # and not cut.
            from ..projects.parts.assignments import literal_values

            draft = variants.read_variant_draft(part, variant)
            if draft is not None:
                named = set(part.params_model.model_fields)
                params = {k: v for k, v in literal_values(draft).items() if k in named}
    if not part.has_cuts:
        raise CamError(f"the part {name} does not say how it is cut: it has no cuts to write")
    try:
        cuts = part.cuts(params)
    except ValueError as exc:  # the part refuses these numbers, saying why
        raise CamError(f"{name}: {exc}") from exc
    return part, params, cuts


def feed_share(width: float) -> float:
    """The share of a part's feeds a tool ``width`` across is fed at: in proportion to
    the tool a part's cuts are written for, and never under a quarter."""
    from .models import Tool

    return max(min(1.0, width / Tool().diameter), 0.25)


def _machine_node(site, path: str):
    """The machine a node at ``path`` is part of: itself, or the nearest node above it,
    whose part names what it is fitted with (its slots). A Machine opened on a router's
    board asks with the board's path, the pin's; what is fitted is the router's. The node
    at ``path`` where none above names slots."""
    from .. import as_built
    from ..hierarchy import find_node_by_path

    parts = path.split(".")
    for end in range(len(parts), 0, -1):
        node = find_node_by_path(site, ".".join(parts[:end]))
        if node is not None and node.part_ref and as_built.slots(node.part_ref, node.params):
            return node
    return find_node_by_path(site, path)


# Where the board on a port is pinned: ``port`` to its site's name and its machine's path,
# or None. api.py registers the pins' answer, so a toolpath asked with a port alone is
# written for the machine that port drives.
MACHINE_ON_PORT: List[Callable[[str], Optional[Tuple[str, str]]]] = []


def at_its_machine(router: CutFor) -> CutFor:
    """``router`` with the site and node its port is pinned to, where it names a port
    and no node: the tool fitted to that machine is then the one a toolpath is cut
    with. As it is where it names a node, or its port is pinned nowhere."""
    if not router.port or (router.site and router.path):
        return router
    for answer in MACHINE_ON_PORT:
        found = answer(router.port)
        if found is not None:
            return router.model_copy(update={"site": found[0], "path": found[1]})
    return router


def fitted_to(cuts, router: CutFor):
    """``cuts`` as ``router`` cuts them: with the end mill fitted to it
    (``apothecary/as_built.py``, its part's ``tool`` slot), a pass no deeper than half
    the tool and its feeds slower the smaller it is, and no cut deeper than the tool's
    cutting length, which is refused. A part that names its own tool
    (a badge sized for a small one) is cut only where that is the tool fitted, and
    refused otherwise, saying which. A router with no spindle fitted cuts nothing.
    Unchanged for a router that is no piece of a site, or whose part names no tool."""
    if not router.site or not router.path:
        return cuts
    from .. import as_built, sites
    from .models import Feeds, Tool

    node = _machine_node(sites.store.get(router.site), router.path)
    ref, numbers = (node.part_ref, node.params) if node is not None else (None, None)
    spindle = as_built.fitted(ref, numbers, "spindle")
    if spindle is not None and not spindle["fitted"]:
        raise CamError(
            f"{router.name} has no trim router fitted, and cuts nothing: fit one "
            "(Upgrade a machine), then Toolpath"
        )
    if isinstance(cuts, RotaryCuts):
        rotary = as_built.fitted(ref, numbers, "rotary")
        if rotary is None or not rotary["fitted"]:
            raise CamError(
                f"it is cut on the rotary, and {router.name} has no rotary axis fitted: fit "
                "it (Upgrade a machine), then Toolpath"
            )
    tool = as_built.fitted(ref, numbers, "tool")
    if tool is None:
        return cuts
    width, flutes = float(tool["diameter"]), int(tool["flutes"])
    reach = tool.get("length")
    deepest = (
        cuts.deepest()
        if isinstance(cuts, RotaryCuts)
        else max((op.depth for op in cuts.operations), default=0.0)
    )
    if reach is not None and deepest > float(reach) + 1e-6:
        raise CamError(
            f"it is cut {deepest:g} mm deep, and the end mill fitted to {router.name} cuts "
            f"{float(reach):g} mm: fit a longer one (Tool), or cut it shallower"
        )
    named = "tool" in cuts.model_fields_set
    if named and abs(cuts.tool.diameter - width) > 1e-6:
        raise CamError(
            f"it is drawn for a {cuts.tool.diameter:g} mm end mill, and {router.name} has a "
            f"{width:g} mm one fitted: fit a {cuts.tool.diameter:g} mm (Upgrade a machine), "
            f"or draw it for {width:g}"
        )
    if named:
        return cuts
    share = feed_share(width)
    return cuts.model_copy(
        update={
            "tool": Tool(
                diameter=width,
                flutes=flutes,
                label=f"{width:g} mm {_FLUTES.get(flutes, f'{flutes}-flute')} end mill",
            ),
            "step_down": min(cuts.step_down, width / 2),
            "feeds": cuts.feeds
            if "feeds" in cuts.model_fields_set
            else Feeds(
                cut=round(cuts.feeds.cut * share),
                plunge=round(cuts.feeds.plunge * share),
                rpm=cuts.feeds.rpm,
            ),
        }
    )


_FLUTES = {1: "single-flute", 2: "two-flute", 3: "three-flute", 4: "four-flute"}


def cut_into(
    name: str,
    router: CutFor,
    variant: Optional[str] = None,
    faces: Optional[FacesOf] = None,
    wrap: Optional[WrapOf] = None,
    tile: Optional[TileOf] = None,
) -> CutRecord:
    """Write the part's toolpath for ``router``, with the end mill fitted to it and the
    allowance kept for it and that tool where one is, keep it as a cut file and record
    it. With ``faces``, a flat part's own cuts are made on faces of round stock on the
    rotary (``rotary.on_faces_of``); with ``wrap``, they are engraved wrapped round it
    (``rotary.wrapped_of``). With ``tile``, the part's cuts are laid as tiles across one
    piece of stock first, each tile at its own numbers (``tiles.tiled``), and the rotary
    takes the tiles as it takes one part's cuts."""
    router = at_its_machine(router)
    part, params, cuts = part_cuts(name, variant)
    laid = None
    if tile is not None:
        try:
            cuts, laid = tiles.tiled(part, params, tile)
        except ValueError as exc:
            raise CamError(f"{name}: {exc}") from exc
    if faces is not None and wrap is not None:
        raise CamError(f"{name}: on faces, or wrapped round the stock, not both")
    if faces is not None or wrap is not None:
        if isinstance(cuts, RotaryCuts):
            raise CamError(f"{name} is cut on the rotary already: its own cuts say where")
        try:
            cuts = rotary.on_faces_of(cuts, faces) if faces else rotary.wrapped_of(cuts, wrap)
        except ValueError as exc:
            raise CamError(f"{name}: {exc}") from exc
    try:
        cuts = fitted_to(cuts, router)
    except CamError as exc:
        raise CamError(f"{name}: {exc}") from exc
    allowance, unapplied = measured.applied(
        router.site, router.path, cuts.tool.diameter, cuts.tool.flutes
    )
    writer = rotary.write if isinstance(cuts, RotaryCuts) else toolpath.write
    try:
        written = writer(cuts, name, allowance=allowance.value if allowance else 0.0)
    except ValueError as exc:  # the rotary refuses a stock it cannot hold, saying why
        raise CamError(f"{name}: {exc}") from exc
    if unapplied:
        written.messages.append(unapplied)
    if laid is not None and all(op.cut for op in written.operations):
        # What is measured between the tiles first, then what is measured of one. Tiles
        # left uncut have nothing between them to measure.
        written.features = [*tiles.spacings(laid, wrap), *written.features]
    kept = devices.save_print_file(
        f"{name}-{router.name}.nc", toolpath.text(written).encode("utf-8"), machine="router"
    )
    record = CutRecord(
        file_id=kept.id,
        name=kept.name,
        at=datetime.now(timezone.utc),
        part=name,
        variant=variant,
        params=params,
        router=router,
        stock=cuts.stock,
        tool=cuts.tool,
        feeds=cuts.feeds,
        operations=written.operations,
        lines=kept.lines,
        length_mm=written.length_mm,
        time_s=written.time_s,
        bounds=written.bounds,
        messages=written.messages,
        problems=kept.problems,
        features=written.features,
        allowance=allowance,
        tiled=laid,
    )
    folder = cuts_dir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{record.file_id}.json").write_text(
        record.model_dump_json(indent=2), encoding="utf-8"
    )
    return record


def get_record(file_id: str) -> Optional[CutRecord]:
    path = cuts_dir() / f"{file_id}.json"
    if not path.is_file():
        return None
    return CutRecord.model_validate(json.loads(path.read_text(encoding="utf-8")))


def records() -> List[CutRecord]:
    """Every toolpath recorded, newest first, those whose file is still kept."""
    folder = cuts_dir()
    if not folder.is_dir():
        return []
    kept = {f.id for f in devices.print_files()}
    found = []
    for path in folder.glob("*.json"):
        try:
            record = CutRecord.model_validate(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
        if record.file_id in kept:
            found.append(record)
    return sorted(found, key=lambda r: r.at, reverse=True)
