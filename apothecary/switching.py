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

**While a job runs** a machine is not switched: what it is cutting or printing was
written for what it has. ``BUSY`` is who says a job runs on a machine; ``api.py``
registers it, so this module knows nothing of ports.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from . import as_built, rack
from .hierarchy import Assembly, find_node_by_path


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


PROVIDERS: List[Provider] = [Slots()]
"""Everyone who says what a machine is switched between, in the order it is listed."""

# Who says a job runs on a machine: ``(site, path)`` to why it is not switched now, or
# None. api.py registers the firmware's answer, as it does ``devices.FITTED_ON_PORT``.
Busy = Callable[[str, str], Optional[str]]
BUSY: List[Busy] = []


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
    """Why the machine at ``path`` is not switched now; None where it may be."""
    for answer in BUSY:
        why = answer(site_name, path)
        if why:
            return why
    return None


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
