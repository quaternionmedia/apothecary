"""A machine switched between the states a person changes it to by hand.

Between two jobs a person changes a machine: another bit in the router, another nozzle on
the printer, the rotary axis bolted on or taken off. Each is something the machine is
fitted with, and the machine's part says which it has (``BasePart.slots``). This module
says, for one machine of a site, every such thing, what it is now and what it could be
switched to (``describe``), and switches one (``switch``).

Nothing here is written for one machine. What a machine has to switch is what its part
names, and what each can be switched to is worked out:

- a slot that can stand empty (``Slot.fitted``) is fitted, or not;
- a slot with numbers of its own (``Slot.params``) is each tool the site's rack holds for
  it (``apothecary/rack.py``), or as the part ships it;
- a slot with neither, a board, is not switched.

What a machine has besides its part's slots is said by a ``Provider``: one answers the
things it knows of a machine, checks a value for one and keeps it, by the keeper that
thing already has. ``PROVIDERS`` is every one, the slots' first.

**One act.** ``switch`` keeps what a thing is now. For a slot that is ``as_built.fit``:
the same record a machine's numbers are kept in, with a dated line, read by every
toolpath, slice, guard and window that reads what the machine is fitted with. A switch
records what a person did at the machine. It moves nothing and sends nothing to a board:
where a controller is set for what was fitted, the thing names the act that sets it
(``Slot.settle``) and the page offers that act, which is armed and pressed apart.

**A setup** is several things switched at once under a name: "rotary, 3 mm bit". A
machine's part ships some (``BasePart.setups``, each what fills some of its slots), and a
site keeps more of its own for a machine (``keep_setup``), taken from what the machine is
now. A setup names what it sets and leaves the rest. Switching to one takes its things
in the machine's own order, each checked as the machine then stands; one refused, those
kept before it are put back in that order, so a setup a machine cannot take whole
leaves it as it was.

**Where a site's setups are kept**: the state folder's ``setups/<site>.json``, written
whole, by the path the program builds the machine at. Machine state: never committed.

**While a job runs** a machine is not switched: what it is cutting or printing was
written for what it has. Who keeps a machine's numbers says a job runs on it
(``as_built.BUSY``, which ``api.py`` registers), so what it is fitted with is held by
whichever route it would be kept, and this module knows nothing of ports. A filament and
a plate are kept by their own keepers, which a running job does not read: their own
routes stay open, and a switch of them here waits with the rest.
"""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from . import as_built, rack, renames, surfaces
from .hierarchy import Assembly, find_node_by_path
from .state_folder import state_dir, write_whole

SETUP_ID = re.compile(r"^[a-z0-9][a-z0-9_\-]{0,39}$")
SETUP_NAME_MOST = 40
SETUPS_MOST = 24  # setups a site keeps for one machine
# One writing of a site's setups at a time: the file is read, changed and written whole.
_SETUPS = threading.RLock()


class Refused(ValueError):
    """A machine that is not switched, and why."""


class Option(BaseModel):
    """One thing a machine's ``Thing`` can be switched to. ``value`` is what the thing's
    keeper keeps for it; ``now`` whether the machine has it now."""

    id: str
    label: str
    words: str = ""
    value: Any = None
    now: bool = False


class Thing(BaseModel):
    """One thing of a machine that is switched by hand: what it is now, in words and as
    its keeper keeps it, and each thing it can be switched to. ``kind`` names the
    provider that keeps it. ``settle`` is the page's act that sets the machine's
    controller for it once it is switched in, where there is one, and ``needs`` what of
    the page needs it there."""

    id: str
    name: str
    kind: str
    feeds: str = ""
    now: str
    value: Any = None
    options: List[Option] = Field(default_factory=list)
    settle: Optional[str] = None
    needs: Tuple[str, ...] = ()
    # Whether what it is now can be kept as an option of it under a name
    # (``Provider.name_now``): a tool to the rack, a plate by its corners.
    names: bool = False
    # What the machine's controller said of it when last read, where it says anything
    # (``CONTROLLER``): ``set`` whether it is set for the thing, and ``gap`` the words
    # where that and what is fitted now disagree.
    controller: Optional[Dict[str, Any]] = None


@dataclass
class Machine:
    """The machine a switch is of: its site by name and as built, the site as the
    program builds it, and its node at ``path``."""

    site_name: str
    site: Assembly
    programmed: Assembly
    path: str
    node: Any

    @property
    def name(self) -> str:
        return self.node.name or self.path


class Provider:
    """Who knows some of what a machine is switched between, and keeps it."""

    kind = ""

    def things(self, machine: Machine) -> List[Thing]:
        raise NotImplementedError

    def checked(self, machine: Machine, thing: Thing, value: Any) -> Any:
        """``value`` as this thing's keeper would keep it; ``Refused`` in its own words
        where it would not. Nothing is kept."""
        raise NotImplementedError

    def keep(self, machine: Machine, thing: Thing, value: Any) -> None:
        """``value``, as ``checked`` answered it, kept as what the thing is now."""
        raise NotImplementedError

    def name_now(self, machine: Machine, thing: Thing, option_id: str, name: str) -> None:
        """What the thing is now kept as an option of it, under a name, so it is
        switched back to. ``Refused`` where the thing's options are not a person's."""
        raise Refused(f"{thing.name}'s options are not kept by name")

    def forget(self, machine: Machine, thing: Thing, option_id: str) -> bool:
        """An option a person kept by name let go. Whether there was one."""
        return False


def _said(value: Any) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def words(numbers: Dict[str, Any]) -> str:
    """A slot's numbers in words, each by what the slot says of it: ``diameter 3,
    flutes 1``."""
    return ", ".join(f"{name.replace('_', ' ')} {_said(value)}" for name, value in numbers.items())


class Slots(Provider):
    """What a machine's part says it is fitted with (``BasePart.slots``), kept among the
    machine's numbers (``apothecary/as_built.py``)."""

    kind = "slot"

    def things(self, machine: Machine) -> List[Thing]:
        part_ref = machine.node.part_ref
        out = []
        racked = [t for t in rack.tools(machine.site_name) if t.part == part_ref]
        for slot in as_built.slots(part_ref, machine.node.params):
            empties, said = slot["fitted"] is not None, slot["params"]
            if not empties and not said:
                continue  # a board: the pin says which, and nothing here switches it
            filled = slot["filled"]
            numbers = {name: filled[name] for name in said}
            value = {**numbers, **({"fitted": filled["fitted"]} if empties else {})}
            options: List[Option] = []
            for tool in racked:
                if tool.slot != slot["id"]:
                    continue
                options.append(
                    Option(
                        id=f"rack:{tool.id}",
                        label=tool.name,
                        words=words(tool.filling),
                        value={**tool.filling, **({"fitted": True} if empties else {})},
                    )
                )
            if empties:
                options.append(Option(id="on", label="Fitted", value={"fitted": True}))
                options.append(Option(id="off", label="Not fitted", value={"fitted": False}))
            else:
                shipped = as_built.fitted(part_ref, None, slot["id"]) or {}
                own = {name: shipped[name] for name in said}
                options.append(
                    Option(id="shipped", label="As shipped", words=words(own), value=own)
                )
            for option in options:
                option.now = all(value.get(k) == v for k, v in option.value.items())
            # A rack tool fitted is the thing now, and "Fitted" or "As shipped" beside it
            # says the same of it less exactly: one option is the one now.
            exact = [o for o in options if o.now and o.id.startswith("rack:")]
            if exact:
                for option in options:
                    option.now = option is exact[0]
            if not any(o.now for o in options):
                options.insert(
                    0,
                    Option(id="kept", label="As kept", words=words(numbers), value=value, now=True),
                )
            if empties and not filled["fitted"]:
                now = "not fitted"
            else:
                named = next((o.label for o in options if o.now and o.id.startswith("rack:")), None)
                now = " · ".join(x for x in (named, words(numbers)) if x) or "fitted"
            out.append(
                Thing(
                    id=slot["id"],
                    name=slot["name"],
                    kind=self.kind,
                    feeds=slot["feeds"],
                    now=now,
                    value=value,
                    options=options,
                    settle=slot.get("settle"),
                    needs=tuple(slot.get("needs") or ()),
                    names=bool(said),
                )
            )
        return out

    def _slot(self, machine: Machine, thing: Thing):
        part = as_built.part_of(machine.node.part_ref)
        return part, next(s for s in part.slots if s.id == thing.id)

    def checked(self, machine: Machine, thing: Thing, value: Any) -> Dict[str, Any]:
        part, slot = self._slot(machine, thing)
        if not isinstance(value, dict):
            raise Refused(f"{slot.name} is switched to what fills it, its numbers by name")
        takes = {**slot.params, **({"fitted": slot.fitted} if slot.fitted else {})}
        unknown = sorted(set(value) - set(takes))
        if unknown:
            raise Refused(f"{slot.name} takes {', '.join(sorted(takes))}, not {', '.join(unknown)}")
        # What is not said stays as it is on the machine: a rotary switched on stands
        # where it was bolted, and one number of a tool changed leaves the others.
        whole = {**(thing.value or {}), **value}
        try:
            part.validate_overrides({takes[name]: v for name, v in whole.items()})
        except ValueError as exc:
            raise Refused(f"{slot.name}: {exc}") from exc
        return whole

    def keep(self, machine: Machine, thing: Thing, value: Any) -> None:
        try:
            as_built.fit(
                machine.site_name, machine.site, machine.programmed, machine.path, thing.id, value
            )
        except as_built.Refused as exc:
            raise Refused(str(exc)) from exc

    def name_now(self, machine: Machine, thing: Thing, option_id: str, name: str) -> None:
        # A tool fitted is kept by name on the site's rack, where the Tool's windows
        # keep one: the rack is the tools a slot is switched to.
        _part, slot = self._slot(machine, thing)
        numbers = {k: v for k, v in (thing.value or {}).items() if k in slot.params}
        try:
            rack.keep(machine.site_name, option_id, name, machine.node.part_ref, thing.id, numbers)
        except rack.Refused as exc:
            raise Refused(str(exc)) from exc

    def forget(self, machine: Machine, thing: Thing, option_id: str) -> bool:
        tool = rack.get(machine.site_name, option_id.removeprefix("rack:"))
        if tool is None or tool.part != machine.node.part_ref or tool.slot != thing.id:
            return False
        return rack.forget(machine.site_name, tool.id)


def _profile(machine: Machine):
    """The slicer profile the machine's part keeps; None for a machine that slices
    nothing."""
    from .slicer.modules import SlicerError
    from .slicer.profiles import load_profile

    try:
        return load_profile(machine.node.part_ref)
    except (SlicerError, KeyError, LookupError, ValueError):
        return None


class Filament(Provider):
    """The filament loaded on a machine whose slices choose one: kept for the printer
    (``slicer/filaments.py``), and every slice made for it is made with it."""

    kind = "filament"

    def _choices(self, machine: Machine, profile) -> Tuple[list, Optional[str]]:
        """The filaments the machine can load with the nozzle fitted to it, and why none
        are listed where the slicer that names them is not here."""
        from .slicer import filaments, nozzle
        from .slicer.modules import SlicerError

        try:
            applied = nozzle.applied(profile, machine.site_name, machine.path, nozzle.MODULE)
            return filaments.choices(applied), None
        except SlicerError as exc:  # NotInstalled is one
            return [], str(exc)

    def things(self, machine: Machine) -> List[Thing]:
        from .slicer import filaments

        profile = _profile(machine)
        if profile is None or not filaments.chooses(profile):
            return []
        found, why = self._choices(machine, profile)
        kept = filaments.loaded(machine.site_name, machine.path)
        own = next((c.name for c in found if c.profile_default), None)
        now = kept.loaded.filament if kept else own
        options = [
            Option(
                id=choice.name,
                label=choice.name,
                words=" · ".join(
                    x
                    for x in (
                        choice.type,
                        f"{choice.nozzle_temperature} °C" if choice.nozzle_temperature else None,
                    )
                    if x
                ),
                value=choice.name,
                now=choice.name == now,
            )
            for choice in found
        ]
        if now and not any(o.now for o in options):
            options.insert(0, Option(id=now, label=now, value=now, now=True))
        return [
            Thing(
                id="filament",
                name="Filament",
                kind=self.kind,
                feeds="Every slice made for this printer is made with the filament loaded "
                "on it: its temperatures and its flow. The choices are those the slicer has "
                "for the nozzle fitted." + (f" {why}" if why else ""),
                now=(now or "none said") if kept else f"{now or 'none'}, the profile's own",
                value=now,
                options=options,
            )
        ]

    def checked(self, machine: Machine, thing: Thing, value: Any) -> str:
        if not isinstance(value, str) or not value:
            raise Refused("Filament is switched to a filament by its name")
        profile = _profile(machine)
        found, why = self._choices(machine, profile)
        if why:
            raise Refused(why)
        names = [c.name for c in found]
        if value not in names:
            raise Refused(
                f"{value!r} is no filament {machine.name} can load with the nozzle fitted: "
                + ", ".join(names)
            )
        return value

    def keep(self, machine: Machine, thing: Thing, value: Any) -> None:
        from .slicer import filaments, nozzle
        from .slicer.modules import SlicerError

        try:
            profile = nozzle.applied(
                _profile(machine), machine.site_name, machine.path, nozzle.MODULE
            )
            filaments.load(profile, machine.site_name, machine.path, value, "switched")
        except (filaments.Refused, SlicerError) as exc:
            raise Refused(str(exc)) from exc


class Plate(Provider):
    """The plate on a machine that slices: its corners as kept for the printer
    (``bed_shims.keep_position``), which its slices are laid on, and the plates a person
    kept by name to change it for (``bed_shims.plates``)."""

    kind = "plate"

    @staticmethod
    def _size(plate: Optional[dict]) -> str:
        from . import bed_shims

        said = bed_shims.plate_json(plate or {}) or {}
        if "width" not in said:
            return ""
        return f"{said['width']:g} x {said['depth']:g} mm"

    def things(self, machine: Machine) -> List[Thing]:
        from . import bed_shims

        if _profile(machine) is None:
            return []
        site, path = machine.site_name, machine.path
        plate = bed_shims.positions(site, path).get("plate") or {}
        named, on = bed_shims.plates(site, path), bed_shims.plate_named(site, path)
        options = [
            Option(id=k, label=v.get("name") or k, words=self._size(v), value=k, now=k == on)
            for k, v in named.items()
        ]
        size = self._size(plate)
        if on:
            now = f"{named[on].get('name') or on} · {size}"
        elif size:
            now = f"{size}, kept with Here and not named"
        else:
            now = "no plate kept: the profile's own area"
        return [
            Thing(
                id="plate",
                name="Plate",
                kind=self.kind,
                feeds="Every slice made for this printer is laid on the plate kept for it, "
                "between its two corners. A plate named is switched back to without its "
                "corners being found again.",
                now=now,
                value=on,
                options=options,
                names=bool(size),
            )
        ]

    def checked(self, machine: Machine, thing: Thing, value: Any) -> str:
        from . import bed_shims

        named = bed_shims.plates(machine.site_name, machine.path)
        if not isinstance(value, str) or value not in named:
            raise Refused(
                f"{machine.name} keeps no plate {value!r}: it keeps {', '.join(named) or 'none'}"
            )
        if thing.names and thing.value is None:
            # Its corners were found by hand, the nozzle stood over each: another plate
            # put in their place would lose them.
            raise Refused(
                f"the plate on {machine.name} now has corners kept and no name: name it "
                "first, so it is switched back to"
            )
        return value

    def keep(self, machine: Machine, thing: Thing, value: Any) -> None:
        from . import bed_shims

        try:
            bed_shims.use_plate(machine.site_name, machine.path, value)
        except bed_shims.ShimError as exc:
            raise Refused(str(exc)) from exc

    def name_now(self, machine: Machine, thing: Thing, option_id: str, name: str) -> None:
        from . import bed_shims

        try:
            bed_shims.name_plate(machine.site_name, machine.path, option_id, name)
        except bed_shims.ShimError as exc:
            raise Refused(str(exc)) from exc

    def forget(self, machine: Machine, thing: Thing, option_id: str) -> bool:
        from . import bed_shims

        return bed_shims.forget_plate(machine.site_name, machine.path, option_id)


PROVIDERS: List[Provider] = [Slots(), Filament(), Plate()]
"""Everyone who says what a machine is switched between, in the order it is listed."""

# What a machine's controller last said of a thing: ``(site, path, thing id)`` to
# ``{set, rows}`` as its poll has it, or None where it says nothing of it or was not read.
# Read from the polls kept; nothing is asked of a board.
Controller = Callable[[str, str, str], Optional[Dict[str, Any]]]
CONTROLLER: List[Controller] = []


def _controller(found: "Machine", thing: Thing) -> Optional[Dict[str, Any]]:
    """What the controller last said of ``thing``, with the gap between that and what is
    fitted now in words: a thing switched in on a controller not set for it."""
    if not thing.settle:
        return None
    for answer in CONTROLLER:
        said = answer(found.site_name, found.path, thing.id)
        if said is None:
            continue
        fitted = not isinstance(thing.value, dict) or bool(thing.value.get("fitted", True))
        gap = None
        if fitted and not said.get("set"):
            gap = (
                f"{thing.name} is fitted and the controller, as last read, is not set for "
                "it: arm its control and set it"
            )
        return {**said, "gap": gap}
    return None


def busy(site_name: str, path: str) -> Optional[str]:
    """Why the machine at ``path`` is not switched now; None where it may be. It is who
    keeps a machine's numbers that says (``as_built.BUSY``), so a switch and Selected's
    Keep here are held by the same word."""
    return as_built.busy(site_name, path)


def machine(site_name: str, site: Assembly, programmed: Assembly, path: str) -> Machine:
    node = find_node_by_path(site, path)
    if node is None:
        raise Refused(f"{site_name} has no piece at {path}")
    if not node.part_ref:
        raise Refused(f"{path} is built from no part, and has nothing that is switched")
    return Machine(site_name, site, programmed, path, node)


def things(found: Machine) -> List[Tuple[Provider, Thing]]:
    """Every thing of the machine that is switched, each with who keeps it. An id two
    providers both answer is the first's."""
    out: List[Tuple[Provider, Thing]] = []
    seen = set()
    for provider in PROVIDERS:
        for thing in provider.things(found):
            if thing.id not in seen:
                seen.add(thing.id)
                thing.controller = _controller(found, thing)
                out.append((provider, thing))
    return out


def describe(site_name: str, site: Assembly, programmed: Assembly, path: str) -> Dict[str, Any]:
    """The machine at ``path`` as it is switched: each thing, what it is now and what it
    can be switched to, why it is not switched now where a job runs on it (``busy``), and
    its dated record."""
    found = machine(site_name, site, programmed, path)
    part = as_built.part_of(found.node.part_ref)
    return {
        "site": site_name,
        "path": path,
        "name": found.name,
        "part": found.node.part_ref,
        "machine": getattr(part, "machine", None),
        "things": [thing.model_dump(mode="json") for _provider, thing in things(found)],
        "setups": setups(found),
        "busy": busy(site_name, path),
        "record": as_built.record(site_name, path),
    }


def _thing(found: Machine, thing_id: str) -> Tuple[Provider, Thing]:
    every = things(found)
    for provider, thing in every:
        if thing.id == thing_id:
            return provider, thing
    names = ", ".join(thing.id for _p, thing in every) or "nothing"
    raise Refused(f"{found.name} has no {thing_id} to switch: it has {names}")


def name_now(found: Machine, thing_id: str, option_id: str, name: str) -> None:
    """What ``thing_id`` of the machine is now kept as an option of it, under
    ``option_id`` and a name, by its keeper."""
    provider, thing = _thing(found, thing_id)
    if not thing.names:
        raise Refused(f"{thing.name} as it is now is not kept by name")
    provider.name_now(found, thing, option_id, name)


def forget_option(found: Machine, thing_id: str, option_id: str) -> bool:
    """An option of ``thing_id`` a person kept by name let go. Whether there was one."""
    provider, thing = _thing(found, thing_id)
    return provider.forget(found, thing, option_id)


def _is(now: Any, value: Any) -> bool:
    """Whether a thing that is ``now`` is at ``value``: each number ``value`` says, for
    one kept by name."""
    if isinstance(value, dict) and isinstance(now, dict):
        return all(now.get(k) == v for k, v in value.items())
    return now == value


def _setups_file(site_name: str) -> Path:
    if not renames.SITE_NAME.match(site_name or ""):
        raise Refused(f"no setups are kept for a site called {site_name!r}")
    return state_dir() / "setups" / f"{site_name}.json"


def _kept_setups(site_name: str) -> Dict[str, Dict[str, Any]]:
    """Every machine of the site's kept setups, by the path the program builds it at."""
    try:
        held = json.loads(_setups_file(site_name).read_text(encoding="utf-8"))
    except (OSError, ValueError, Refused):
        return {}
    machines = held.get("machines") if isinstance(held, dict) else None
    return {str(k): v for k, v in (machines or {}).items() if isinstance(v, dict)}


def _shipped_setups(found: Machine) -> Dict[str, Dict[str, Any]]:
    part = as_built.part_of(found.node.part_ref)
    return {
        name: {
            "name": setup.label or name,
            "description": setup.description,
            "sets": {slot: dict(filling) for slot, filling in setup.fits.items()},
        }
        for name, setup in getattr(part, "setups", {}).items()
    }


def _set_to(thing: Thing, value: Any) -> str:
    """What a setup sets ``thing`` to, in words: a slot's numbers in the slot's own
    order, and whether it is fitted said as a thing is said now."""
    if not isinstance(value, dict):
        return _said(value)
    order = list(thing.value) if isinstance(thing.value, dict) else []
    numbers = {k: value[k] for k in [*order, *value] if k in value and k != "fitted"}
    if value.get("fitted") is False:
        return "not fitted"
    return words(numbers) or "fitted"


def setups(found: Machine) -> List[Dict[str, Any]]:
    """The machine's setups, its part's first and then the site's own, oldest first: what
    each sets by thing, that in words, whether the machine is at it now, and why it
    cannot be switched to where it names something the machine has not."""
    have = {thing.id: thing for _provider, thing in things(found)}
    kept = _kept_setups(found.site_name).get(renames.written(found.site_name, found.path)) or {}
    out = []
    for source, held in (("part", _shipped_setups(found)), ("kept", kept)):
        for setup_id, setup in held.items():
            held_sets = setup.get("sets") or {}
            # In the machine's own order, which is the order they are switched in.
            sets = {t: held_sets[t] for t in have if t in held_sets}
            sets.update({t: v for t, v in held_sets.items() if t not in have})
            missing = [thing for thing in sets if thing not in have]
            said = "; ".join(
                f"{have[thing].name}: {_set_to(have[thing], value)}"
                for thing, value in sets.items()
                if thing in have
            )
            out.append(
                {
                    "id": setup_id,
                    "name": setup.get("name") or setup_id,
                    "description": setup.get("description") or "",
                    "from": source,
                    "sets": sets,
                    "words": said,
                    "now": not missing
                    and all(_is(have[thing].value, value) for thing, value in sets.items()),
                    "why": f"{found.name} has no {', '.join(missing)}" if missing else None,
                    "kept": setup.get("kept"),
                }
            )
    return out


def _setups_one_at_a_time(writer):
    def held(*args, **kwargs):
        with _SETUPS:
            return writer(*args, **kwargs)

    held.__doc__, held.__name__ = writer.__doc__, writer.__name__
    return held


@_setups_one_at_a_time
def keep_setup(
    found: Machine,
    setup_id: str,
    name: str,
    only: Optional[List[str]] = None,
    description: str = "",
) -> List[Dict[str, Any]]:
    """The machine as it is now kept as a setup of this site's, under ``setup_id``: every
    thing it switches, or ``only`` those named. One of that id kept before is replaced.
    The machine's setups."""
    if not SETUP_ID.match(setup_id or ""):
        raise Refused(f"a setup's id is lower-case letters, digits, - and _, not {setup_id!r}")
    name = (name or "").strip()
    if not name or len(name) > SETUP_NAME_MOST:
        raise Refused(f"a setup has a name of 1 to {SETUP_NAME_MOST} characters")
    if setup_id in _shipped_setups(found):
        raise Refused(
            f"{found.node.part_ref} ships a setup called {setup_id}: keep this one under another id"
        )
    have = {thing.id: thing for _provider, thing in things(found)}
    # A thing with nothing to switch back to, a plate never named, is left out of a
    # setup of everything, and refused where it is asked for by name.
    chosen = [t for t in have if have[t].value is not None] if only is None else list(only)
    unknown = [thing for thing in chosen if thing not in have]
    if unknown or not chosen:
        raise Refused(
            f"{found.name} switches {', '.join(have) or 'nothing'}"
            + (f", not {', '.join(unknown)}" if unknown else ": a setup sets one of them at least")
        )
    unnamed = [have[thing].name for thing in chosen if have[thing].value is None]
    if unnamed:
        raise Refused(
            f"{', '.join(unnamed)} as it is now has no name to be switched back to: keep it "
            "by name first"
        )
    machines = _kept_setups(found.site_name)
    key = renames.written(found.site_name, found.path)
    mine = dict(machines.get(key) or {})
    if setup_id not in mine and len(mine) >= SETUPS_MOST:
        raise Refused(f"{found.name} keeps {SETUPS_MOST} setups, and takes no more")
    mine[setup_id] = {
        "name": name,
        "description": (description or "").strip()[:200],
        "sets": {thing: have[thing].value for thing in chosen},
        "kept": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    machines[key] = mine
    write_whole(
        _setups_file(found.site_name), json.dumps({"machines": machines}, indent=2, sort_keys=True)
    )
    return setups(found)


@_setups_one_at_a_time
def forget_setup(found: Machine, setup_id: str) -> bool:
    """A setup this site keeps for the machine let go. Whether there was one: a setup
    the part ships is the part's, and stays."""
    machines = _kept_setups(found.site_name)
    key = renames.written(found.site_name, found.path)
    mine = dict(machines.get(key) or {})
    if mine.pop(setup_id, None) is None:
        return False
    machines[key] = mine
    write_whole(
        _setups_file(found.site_name), json.dumps({"machines": machines}, indent=2, sort_keys=True)
    )
    return True


def set_up(
    site_name: str, site: Assembly, programmed: Assembly, path: str, setup_id: str
) -> Dict[str, Any]:
    """The machine at ``path`` switched to one of its setups: every thing it sets, in the
    machine's order, those kept put back where a later one is refused, so one the
    machine cannot take whole leaves it as it was (its record has both lines).
    The machine as it is switched now, with ``switched`` a line for each thing that
    changed and ``settle`` the acts that set its controller for what was switched in."""
    found = machine(site_name, site, programmed, path)
    setup = next((s for s in setups(found) if s["id"] == setup_id), None)
    if setup is None:
        names = ", ".join(s["id"] for s in setups(found)) or "none"
        raise Refused(f"{found.name} has no setup {setup_id!r}: it has {names}")
    if setup["why"]:
        raise Refused(f"{setup['name']} is not switched to: {setup['why']}")
    why = busy(site_name, path)
    if why:
        raise Refused(f"{found.name} is not switched now: {why}")
    before = {thing.id: (provider, thing) for provider, thing in things(found)}
    # Each thing in the machine's own order, checked as the machine then stands and
    # kept: what one thing may be can follow from another before it, as the filaments a
    # printer loads follow from its nozzle. One refused, those kept before it are put
    # back as they were, last first, and the refusal is the answer.
    checked: Dict[str, Any] = {}
    kept: List[str] = []
    try:
        for thing_id, value in setup["sets"].items():
            provider, thing = _thing(found, thing_id)
            checked[thing_id] = provider.checked(found, thing, value)
            if not _is(thing.value, checked[thing_id]):
                provider.keep(found, thing, checked[thing_id])
                kept.append(thing_id)
    except Refused:
        # Put back in the order they were switched: what one may be follows from the one
        # before it, so the nozzle goes back before the filament that needs it. One that
        # will not go back is left and the rest still tried; the refusal answered is the
        # one that stopped the setup.
        for thing_id in kept:
            provider, was = before[thing_id]
            try:
                provider.keep(found, _thing(found, thing_id)[1], was.value)
            except Refused:
                continue
        raise
    after = {thing.id: thing for _provider, thing in things(found)}
    said = describe(site_name, site, programmed, path)
    said["setup"] = setup_id
    said["switched"] = [
        {"thing": t, "name": after[t].name, "was": before[t][1].now, "now": after[t].now}
        for t in checked
        if before[t][1].now != after[t].now
    ]
    said["settle"] = [
        after[line["thing"]].settle
        for line in said["switched"]
        if after[line["thing"]].settle
        and (
            not isinstance(after[line["thing"]].value, dict)
            or after[line["thing"]].value.get("fitted", True)
        )
    ]
    return said


def _value(thing: Thing, option: Optional[str], value: Any) -> Any:
    if (option is None) == (value is None):
        raise Refused(f"{thing.name} is switched to one of its options by id, or to a value")
    if option is None:
        return value
    chosen = next((o for o in thing.options if o.id == option), None)
    if chosen is None:
        ids = ", ".join(o.id for o in thing.options)
        raise Refused(f"{thing.name} has no option {option!r}: it has {ids}")
    return chosen.value


def switch(
    site_name: str,
    site: Assembly,
    programmed: Assembly,
    path: str,
    thing_id: str,
    option: Optional[str] = None,
    value: Any = None,
) -> Dict[str, Any]:
    """One thing of the machine at ``path`` switched: to one of its options by id, or to
    a ``value`` its keeper takes. Kept by its keeper, for everyone, with a dated line.
    Nothing moves and nothing is sent to a board. The machine as it is switched now
    (``describe``), with ``switched`` naming the thing, what it was and what it is, and
    ``settle`` the act that sets the controller for it where it was switched in and has
    one. ``Refused`` where a job runs on the machine, or the thing does not take that."""
    found = machine(site_name, site, programmed, path)
    provider, thing = _thing(found, thing_id)
    why = busy(site_name, path)
    if why:
        raise Refused(f"{found.name} is not switched now: {why}")
    checked = provider.checked(found, thing, _value(thing, option, value))
    provider.keep(found, thing, checked)
    _provider, now = _thing(found, thing_id)
    said = describe(site_name, site, programmed, path)
    said["switched"] = {"thing": thing_id, "name": thing.name, "was": thing.now, "now": now.now}
    fitted_now = not isinstance(now.value, dict) or now.value.get("fitted", True)
    said["settle"] = now.settle if now.settle and fitted_now and now.now != thing.now else None
    return said


def _snapshot(asked: Dict[str, str]) -> Dict[str, Any]:
    """The ``switches`` surface read: the machine at ``path`` of ``site`` as it is
    switched, as ``describe`` answers."""
    from . import sites

    name = asked["site"]
    return describe(name, sites.store.get(name), sites.store.programmed(name), asked["path"])


surfaces.register(
    surfaces.Surface(
        name=as_built.SWITCHES,
        frame="none",
        about="what a machine is switched between by hand, what each thing is now and its "
        "setups; told when anything of a machine is kept",
        snapshot=_snapshot,
        takes=("site", "path"),
        needs=("site", "path"),
        tells=True,
        owner=__name__,
    )
)
