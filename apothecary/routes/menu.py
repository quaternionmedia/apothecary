"""The two routes the ring speaks through: what are my options, and I chose one.

Who carries an action out is written down once, in `apothecary/menu.py`'s
`CARRIED_BY`; this module answers from it. An action nothing classifies is
refused with a 400 naming it, never answered with a 200 that did nothing.

**What the page knows about a board is carried beside the context, not inside
it.** `device` on a resolve says whether the node has a board pinned, whether
that board is a printer, whether its control latch is armed and what the server
would refuse of its port now (`can`, the answer its Machine's buttons are greyed
from); the resolver offers the device and control rings from that and nothing
else, each act the answer refuses greyed with its reason. `can` on a canvas
ring's resolve is the same kind of answer for Panels › Machine: the open
Machine's port's for its heater loops, the deck's for the knobs. The verbs on
those rings are the viewer's: the pages already have a handler for each, and
the intent route never opens a port.

**Which arrangement an intent is about is carried beside the intent, not inside
it.** Reading a site name out of `context.targets` would work for the canvas
ring and mean the wrong thing for a node ring, where the target is a dotted
path to a piece.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import layer_settings, sites
from ..circuits import record as circuit_record
from ..hierarchy import find_node_by_path
from ..menu import (
    FLOOR_MARK,
    Carries,
    ChoiceSeen,
    Context,
    Device,
    Found,
    Intent,
    LayerThings,
    MachineSeen,
    PartSeen,
    PictureContext,
    Pointing,
    Ring,
    RingTooFull,
    Shortcut,
    SwitchSeen,
    Verdict,
    carried_by,
    resolve,
    search_keys,
)
from . import lighting

router = APIRouter(prefix="/menu", tags=["menu"])


class ResolveRequest(BaseModel):
    """What the ring was opened on, which arrangement it was opened over, and
    what the page knows about the board under it, if any."""

    context: Context
    site: Optional[str] = None
    device: Optional[Device] = None
    picture: Optional[PictureContext] = None
    # The sketch of a part of its own that no board connected runs, when the ring
    # stands on such a piece: its Flash its sketch.
    sketch: Optional[str] = None
    # On the canvas ring, what the page knows would be refused now of Panels › Machine's
    # acts: the open Machine's port's answer for its heater loops, the deck's for the
    # knobs (apothecary/menu.py resolve). Told nothing, nothing there is greyed.
    can: Optional[Dict[str, Verdict]] = None
    # On the canvas ring, the machine in front, by its path: the one the Tool's windows
    # show. Panels › Machine › Switch has a cell for each of its setups and options.
    machine: Optional[str] = None
    # On the canvas ring, the piece selected, by its path: Panels › Part greys the cell
    # of a window that does not apply to it (apothecary/menu.py part_windows). Told
    # none, the ring is built for nothing selected.
    selected: Optional[str] = None


class SearchRequest(ResolveRequest):
    """A ring to resolve, and a query typed in it (rad's *typing in an open ring finds an
    item*). ``opener`` is the key that opens this ring, as keys.js names it (``m``,
    ``Shift+m``); ``shortcuts`` are the page's own keys, searched after the ring's options."""

    query: str
    opener: Optional[str] = None
    shortcuts: List[Shortcut] = []


class Chosen(BaseModel):
    """A chosen option, and the arrangement it applies to.

    The intent carries the address -- the cells pressed to reach the option --
    when the ring was the way in. It is echoed back, so a log of answers can be
    read as something a person could type again.
    """

    intent: Intent
    site: Optional[str] = None


class Carried(BaseModel):
    """What became of a chosen option.

    `did` is the point of this shape. A person who presses a wedge and sees
    nothing move has no way to tell "the viewer handles this" from "nothing
    handles this", and neither does a test. This says which. `added` names the
    piece the verb put in the site (Camera › Add here's camera), for the page
    to select, and the piece a Make made (Make all's first).
    """

    action: str
    carried_by: str
    did: str
    site: Optional[Dict[str, object]] = None
    address: Optional[str] = None
    added: Optional[str] = None


def _site(name: Optional[str]):
    """The arrangement by name, or None."""
    return sites.store.get(name) if name is not None else None


def _catalogue(name: Optional[str]) -> Dict[str, List[str]]:
    """The lists a ring is built from, read fresh on every call: the arrangements that
    exist now. What a site's pieces are grouped by the ring reads from the site itself
    (``facets.py``)."""
    return {"site_names": sorted(sites.store.names())}


def _pictures_known(
    site: Optional[str], told: Optional[PictureContext], context: Optional[Context] = None
) -> PictureContext:
    """What the page told about pictures, with what only the server knows put in:
    the site's made pieces, cameras and pinned printers, the vocabulary's words,
    the finders that can read the drawn view's picture, and -- on a ring opened on
    a camera -- that camera's device, from its record. A page cannot claim these,
    so it is never asked."""
    from ..api import printers_in, routers_in
    from ..menu import CameraSeen, Pointing
    from ..vision import cameras
    from ..vision import views as viewing
    from ..vocabulary import starter_words
    from .views import finders_for

    known = (told or PictureContext()).model_copy(deep=True)
    known.made = sorted(viewing.made_names(site)) if site else []
    known.camera_parts = sorted(cameras.names(site)) if site else []
    known.printers = printers_in(site) if site else []
    # A router is offered with its board or without: one with none is planned
    # (apothecary/machine_plans.py), so a cut part's Toolpath reaches it unplugged. A
    # printer is offered with its board alone, Print and Slice standing on every part's
    # ring: its plan is made in its own Machine.
    known.routers = sorted({*routers_in(site), *_planned(site, "router")}) if site else []
    target = context.targets[0] if context is not None and context.targets else ""
    if context is not None and context.pointing is Pointing.NODE and target in known.camera_parts:
        device = cameras.record(site, target).device
        known.here.camera = (
            CameraSeen(id=device.id, label=device.label) if device is not None else None
        )
    on_a_node = context is not None and context.pointing is Pointing.NODE
    known.part = _part_seen(site, target) if on_a_node and site else None
    known.words = starter_words().names()
    drawn = next((vw for vw in known.here.views if vw.id == known.here.drawn), None)
    if drawn is None and known.here.views:
        drawn = known.here.views[0]
    known.finders = finders_for(drawn.picture) if drawn is not None and drawn.picture else []
    return known


def _layer_things(site: Optional[str]) -> Optional[LayerThings]:
    """What the site has now that the world's layers have a finer row for: its cameras,
    the places with a picture pinned, the floor or a host still in the site, its machines
    and its printers (``machines.machines_of``). None for no site. The universe's printers
    and routers are parts with no board, so it has no machines here."""
    from ..site_names import UNIVERSE
    from ..vision import cameras
    from ..vision import views as viewing
    from .machines import machines_of

    if not site:
        return None
    try:
        built = sites.store.get(site)
    except KeyError:
        return None
    hosts = {vw.host for vw in viewing.store().views_at(site) if vw.host is not None}
    machines = [] if site == UNIVERSE else machines_of(built)
    return LayerThings(
        cameras=sorted(cameras.names(site)),
        places=sorted(h for h in hosts if h == "" or find_node_by_path(built, h) is not None),
        machines=[m["path"] for m in machines],
        printers=[m["path"] for m in machines if m["kind"] == "printer"],
    )


def _planned(site: str, kind: str) -> List[str]:
    """The site's machines of ``kind``, by the part each is drawn from."""
    from .machines import machines_of

    try:
        return [m["path"] for m in machines_of(sites.store.get(site), kind)]
    except KeyError:
        return []


def _part_seen(site: str, path: str) -> Optional[PartSeen]:
    """The part a node of ``site`` is drawn as, when it is one from the parts folder:
    whether its SCAD is its own to edit, its variants saved in git, whether it is a
    board, its presets, whether it is an end an adapter is made between, and whether it
    is a Stream Deck +, whose ring opens the Deck window."""
    from ..api import load_part_wrapper
    from ..projects.parts.drafts import editable
    from ..projects.parts.saved import GitError, NotInGit, list_trash, saved_names

    node = find_node_by_path(sites.store.get(site), path) if path else None
    if node is None or not node.part_ref:
        return None
    try:
        part = load_part_wrapper(node.part_ref)
    except HTTPException:
        return None
    own = editable(part)
    deleted: List[str] = []
    if own:
        # Its trash, which Part › Variants › Deleted holds.
        try:
            deleted = [v.name for v in list_trash(part)]
        except (GitError, NotInGit):
            deleted = []
    round_ends = [i for i in part.interfaces() if i.type in ("spigot", "socket")]
    return PartSeen(
        editable=own,
        variants=saved_names(part) if own else [],
        deleted=deleted,
        board="board" in part.tags,
        cuts=part.has_cuts,
        # A part whose SCAD is its source keeps its values in its text: none offered yet.
        presets=[] if own else list(part.presets),
        preset_labels={} if own else {n: p.label for n, p in part.presets.items() if p.label},
        end=len(round_ends) == 1,
        motion=part.has_motion,
        deck="streamdeck" in part.tags,
        badge="badge" in part.tags,
        set=part.is_a_set,
        circuit=part.name in circuit_record.parts(),
    )


def _windows_seen(site: Optional[str], path: Optional[str]) -> Dict[str, Verdict]:
    """Which of the Part's windows apply to the piece at ``path`` of ``site``
    (``part_windows``), from what the server knows of it: nothing a page tells. A path
    that names no piece of the site is nothing selected."""
    from ..menu import Pointing, part_windows

    try:
        assembly = _site(site)
    except KeyError:
        assembly = None
    node = find_node_by_path(assembly, path) if assembly is not None and path else None
    if node is None:
        return part_windows(None, None)
    on_it = Context(pointing=Pointing.NODE, targets=[path])
    return part_windows(path, node, _pictures_known(site, None, on_it))


def _machine_seen(site: Optional[str], path: Optional[str]) -> Optional[MachineSeen]:
    """The machine in front as the canvas ring offers it switched
    (``switching.describe``); None for no machine, or a piece that switches nothing."""
    from .. import switching

    if not site or not path:
        return None
    try:
        said = switching.describe(site, sites.store.get(site), sites.store.programmed(site), path)
    except (switching.Refused, KeyError):
        return None
    switches = [
        SwitchSeen(
            id=thing["id"],
            name=thing["name"],
            choices=[
                ChoiceSeen(id=o["id"], label=o["label"], now=o["now"]) for o in thing["options"]
            ],
        )
        for thing in said["things"]
    ]
    setups = [
        ChoiceSeen(id=s["id"], label=s["name"], now=s["now"])
        for s in said["setups"]
        if not s["why"]
    ]
    if not switches and not setups:
        return None
    return MachineSeen(
        path=path, name=said["name"], switches=switches, setups=setups, busy=said["busy"]
    )


def _carry_switch(chosen: Chosen, who: Carries) -> Carried:
    """Switch › a thing › an option, and Switch › Setups › a setup: the machine the cell
    names switched (``switch:<machine>:<thing>:<option>``, ``setup:<machine>:<setup>``),
    by the functions the switch routes call. The site answered is
    the site as it stands after, which the page draws. A refusal is a 4xx in the
    thing's own words; 409 while a job runs on the machine."""
    from .. import switching
    from ..api import site_payload

    action = chosen.intent.action
    name = _needs_site(chosen)
    verb, _, rest = action.partition(":")
    path, _, what = rest.partition(":")
    site, programmed = sites.store.get(name), sites.store.programmed(name)
    busy = switching.busy(name, path)
    if busy:
        raise HTTPException(status_code=409, detail=busy)
    try:
        if verb == "setup":
            said = switching.set_up(name, site, programmed, path, what)
            lines = said["switched"]
        else:
            thing, _, option = what.partition(":")
            said = switching.switch(name, site, programmed, path, thing, option=option)
            lines = [said["switched"]] if said["switched"]["was"] != said["switched"]["now"] else []
    except switching.Refused as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    did = f"{said['name']}: " + (
        "; ".join(f"{line['name']} is {line['now']}" for line in lines) or "as it was already"
    )
    settle = said.get("settle") or []
    if settle:
        did += (
            ". Its controller is set for this by an act of its own, which is armed and "
            "pressed in its Machine: nothing was sent to the board"
        )
    return Carried(
        action=action,
        carried_by=who.value,
        did=did,
        site=site_payload(site, sites.store.validator(name)(site)),
        address=chosen.intent.address,
    )


def _named(device: Optional[Device], context: Context) -> Optional[Device]:
    """A ring standing on a port is told the machine its board is pinned to, as a
    reason names it (firmware/can.py ``who``); a port nothing is pinned to keeps none."""
    from ..firmware.can import who

    if context.pointing != Pointing.DEVICE:
        return device
    port = device.port if device else (context.targets[0] if context.targets else "")
    if not port:
        return device
    name = who(port)
    if name == port:
        return device
    return (device or Device(port=port)).model_copy(update={"name": name})


@router.post("/resolve", response_model=Ring)
def resolve_ring(request: ResolveRequest) -> Ring:
    """Which options belong on the ring, given what it was opened on.

    Changes nothing, by construction: this calls the same pure function a test
    calls, with the lists filled in from what exists right now.
    """
    lists = _catalogue(request.site)
    try:
        return resolve(
            request.context,
            _site(request.site),
            site_names=lists["site_names"],
            device=_named(request.device, request.context),
            picture=_pictures_known(request.site, request.picture, request.context),
            sketch=request.sketch,
            can=request.can,
            rig=request.site in lighting.RIG_LOADERS,
            # Each layer's ring wears the colour set for it on this site, as the world does.
            colours=layer_settings.colours(request.site),
            # And View › Layers › Sets lists the sets of layers kept for it.
            sets=list(layer_settings.kept(request.site).sets),
            # Each world layer's ring lists its finer rows for what the site has now.
            things=_layer_things(request.site),
            machine=_machine_seen(request.site, request.machine),
            windows=_windows_seen(request.site, request.selected),
        )
    except RingTooFull as too_many:
        # A ring that cannot be built is a design problem, and the answer says so
        # rather than handing back a shorter ring that hides what it dropped.
        raise HTTPException(status_code=409, detail=str(too_many)) from None


@router.get("/windows", response_model=Dict[str, Verdict])
def windows_that_apply(site: Optional[str] = None, path: Optional[str] = None):
    """Which of the Part's windows apply to the piece at ``path`` of ``site``, and for
    each that does not, why: Motion, Feedback, the Badge and Circuit, by their window
    ids. The page asks as a piece is selected and greys each window that does not
    apply, in ⊞ Windows, a stack's + and the window itself; the rings grey their cells
    by the same answer (``apothecary.menu.part_windows``). With no path, or one that
    names no piece, the answer is for nothing selected."""
    return _windows_seen(site, path)


@router.post("/search", response_model=List[Found])
def search_ring(request: SearchRequest) -> List[Found]:
    """The ring ``/menu/resolve`` answers for the same request, searched: every option the
    query matches, in rad's order, with its address and the keys that reach it, then the
    page's own keys it matches. Changes nothing, as resolving changes nothing."""
    ring = resolve_ring(request)
    return search_keys(ring, request.query, request.opener, request.shortcuts)


def _needs_site(chosen: Chosen) -> str:
    if not chosen.site:
        raise HTTPException(
            status_code=400,
            detail=(
                f"{chosen.intent.action!r} is about one arrangement, and the "
                "intent did not say which. Send it as `site`."
            ),
        )
    return chosen.site


# What a person does with a piece once it is made, the steps after Make in the
# loop from a picture to a print (walkthrough/03-a-picture-to-a-print.md):
# adjust it in Selected, then print it from a printer's Machine, whose Print
# from here lists the site's pieces under "makes".
AFTER_MAKE = "Part › Edit adjusts it, and a printer's Machine prints it"
AFTER_MAKE_ALL = "Part › Edit adjusts each, and a printer's Machine prints it"


def _carry_picture(chosen: Chosen, who: Carries) -> Carried:
    """Make, Make all, Drop and a made piece's Word: a root structure added,
    removed or rebuilt, by the functions the view routes call. Every refusal is
    a 4xx naming its reason, so no picture intent reaches the 500 below. What a
    Make says ends with the steps after it, when it made something, and the piece
    it made -- Make all's first -- is ``added``, which the page selects, as it
    selects the camera Add here added: the steps it names are that piece's."""
    from ..api import site_payload
    from ..vision import views as viewing

    action = chosen.intent.action
    name = _needs_site(chosen)
    site = sites.store.get(name)
    verb, _, rest = action.partition(":")[2].partition(":")
    rest = rest.removesuffix(f":{FLOOR_MARK}")
    piece = chosen.intent.context.targets[0] if chosen.intent.context.targets else ""
    added = None  # the piece Make made, or Make all's first: the page selects it
    try:
        if verb == "make":
            view_id, _, index = rest.rpartition(":")
            if not view_id or not index.isdigit():
                raise HTTPException(
                    status_code=400,
                    detail=f"{action!r} names no view and shape: picture:make:<view>:<index>",
                )
            made, skipped, _beyond = viewing.make(name, site, view_id, int(index))
            did = f"made {', '.join(made) or 'nothing'}" + (
                f"; {skipped} already made" if skipped else ""
            )
            if made:
                did += f": {AFTER_MAKE}"
                added = made[0]
        elif verb == "make-all":
            if not rest:
                raise HTTPException(
                    status_code=400, detail=f"{action!r} names no view: picture:make-all:<view>"
                )
            made, skipped, beyond = viewing.make(name, site, rest, None)
            listed = f": {', '.join(made)}" if made else ""
            did = f"made {len(made)} piece(s){listed}; skipped {skipped} already made" + (
                f"; left {beyond} past the picture's horizon" if beyond else ""
            )
            if made:
                did += f"; {AFTER_MAKE_ALL}"
                added = made[0]
        elif verb == "drop":
            record = viewing.drop(name, site, piece)
            did = f"dropped {piece}; shape {record.shape_index} of its view reads as found again"
        elif verb == "word":
            if not rest:
                raise HTTPException(status_code=400, detail=f"{action!r} names no word")
            record = viewing.rebuild(name, site, piece, word=rest)
            did = f"{piece} is a {record.word} now, rebuilt where it stands"
        else:
            raise HTTPException(status_code=400, detail=f"{action!r} is no picture verb")
    except viewing.ViewNotFound as missing:
        raise HTTPException(status_code=404, detail=str(missing).strip('"')) from None
    except viewing.NotMade as missing:
        raise HTTPException(status_code=404, detail=str(missing).strip('"')) from None
    except viewing.CannotMake as refused:
        raise HTTPException(status_code=409, detail=str(refused)) from None
    except ValueError as refused:
        raise HTTPException(status_code=422, detail=str(refused)) from None
    return Carried(
        action=action,
        carried_by=who.value,
        did=did,
        site=site_payload(site, sites.store.validator(name)(site)),
        address=chosen.intent.address,
        added=added,
    )


def _carry_camera(chosen: Chosen, who: Carries) -> Carried:
    """Add here and Remove: a camera part added above a place or taken away, by the
    functions the camera routes call. Add here stands on a host (the ring's
    target) or, with ``@floor``, the floor; Remove names the camera by the ring's
    target. Every refusal is a 4xx naming its reason."""
    from ..api import site_payload
    from ..vision import cameras
    from .views import check_host

    action = chosen.intent.action
    name = _needs_site(chosen)
    target = chosen.intent.context.targets[0] if chosen.intent.context.targets else ""
    if action in ("camera:add-here", f"camera:add-here:{FLOOR_MARK}"):
        host = "" if action.endswith(f":{FLOOR_MARK}") else target
        if not host and not action.endswith(f":{FLOOR_MARK}"):
            raise HTTPException(
                status_code=400,
                detail=f"{action!r} stands on a structure the ring names, and it named none",
            )
        site = check_host(name, host)
        camera = cameras.add_here(name, site, host)
        place = host or "the floor"
        if cameras.over(name, site, host, camera.pose):
            did = (
                f"added {camera.name} above {place}, looking straight down: "
                "its Device says which of this browser's cameras it is"
            )
        else:
            did = (
                f"added {camera.name} outside {place}: no room is left above it, "
                f"so it is not one of {place}'s cameras"
            )
        added = camera.name
    elif action == "camera:remove":
        site = sites.store.get(name)
        try:
            cameras.remove(name, site, target)
        except cameras.CameraNotFound as missing:
            raise HTTPException(status_code=404, detail=str(missing).strip('"')) from None
        did = f"removed {target}; the pictures it took, and the pieces made from them, stay"
        added = None
    else:
        raise HTTPException(status_code=400, detail=f"{action!r} is no camera verb")
    return Carried(
        action=action,
        carried_by=who.value,
        did=did,
        site=site_payload(site, sites.store.validator(name)(site)),
        address=chosen.intent.address,
        added=added,
    )


# `async def`, one at a time on the event loop, as api.py's rule for routes that
# change a site says: a reset and a make both change the site in place.
@router.post("/intent", response_model=Carried)
async def carry_out(chosen: Chosen) -> Carried:
    """Carry out a chosen option, or say that the viewer does, or refuse."""
    from ..api import site_payload

    action = chosen.intent.action
    try:
        who = carried_by(action)
    except KeyError as unknown:
        raise HTTPException(status_code=400, detail=str(unknown).strip('"')) from None

    if who is Carries.VIEWER:
        return Carried(
            action=action,
            carried_by=who.value,
            did="nothing here; this one is about what is on screen",
            address=chosen.intent.address,
        )

    if action == "reset":
        name = _needs_site(chosen)
        rebuilt = sites.store.reset(name)
        return Carried(
            action=action,
            carried_by=who.value,
            did=f"rebuilt {name} from its factory",
            site=site_payload(rebuilt, sites.store.validator(name)(rebuilt)),
            address=chosen.intent.address,
        )

    if action.startswith("picture:"):
        return _carry_picture(chosen, who)

    if action.startswith("camera:"):
        return _carry_camera(chosen, who)

    if action.split(":", 1)[0] in ("switch", "setup"):
        return _carry_switch(chosen, who)

    # Reachable only by classifying an action as the server's and not writing
    # the arm that carries it out.
    raise HTTPException(
        status_code=500,
        detail=f"{action!r} is written down as the server's and has no arm here.",
    )
