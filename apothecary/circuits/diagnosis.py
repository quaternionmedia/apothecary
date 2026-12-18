"""What the readings say is wrong with a board, and the check to take next.

A reading **rules out** a failure mode that says something of its check and does not
allow the outcome read. A mode silent about a check is left as it was by any reading of
it. What is not ruled out **remains**.

The check to take **next** is one not yet taken that could rule out at least one mode
that remains, whatever it shows or for some of what it may show. Checks are offered in
the order of the power they are taken in (``models.POWER_ORDER``): everything worth
taking with the power off before anything with it on, and a cable plugged in last. Among
those of one power, the one whose outcomes rule out the most on average is first, then
the record's own order. A check that **needs** another to have shown something is held
back until it has, and says what it waits for. The check it waits for is offered in its
place where it has not been taken, though it rules out nothing itself.

A reading may also **confirm** places of the record: what the record inferred is then a
reading's.

Nothing here is derived from the circuit: the modes are a person's, and a failure nobody
wrote is not among what remains. Where every mode is ruled out, that is said.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from .models import POWER_ORDER, Check, Circuit, Mode
from .readings import Reading, current


class Ruled(BaseModel):
    """A mode ruled out, and the reading that did it."""

    mode: str
    reading: str
    check: str
    outcome: str
    words: str


class Next(BaseModel):
    """The check to take next, and what each thing it may show would rule out."""

    check: str
    power: str
    words: str
    would: Dict[str, List[str]] = Field(default_factory=dict)
    # The checks that wait for this one, where that is why it is taken.
    waited_by: List[str] = Field(default_factory=list)


class Held(BaseModel):
    """A check not offered yet, and what it waits for."""

    check: str
    words: str


class Diagnosis(BaseModel):
    """What a board's readings say of its failure modes."""

    part: str
    remain: List[str] = Field(default_factory=list)
    ruled: List[Ruled] = Field(default_factory=list)
    next: Optional[Next] = None
    held: List[Held] = Field(default_factory=list)
    confirmed: List[str] = Field(default_factory=list)
    words: List[str] = Field(default_factory=list)


def _rules_out(mode: Mode, check: str, outcome: str) -> bool:
    allowed = mode.allows.get(check)
    return allowed is not None and outcome not in allowed


def _waits(circuit: Circuit, check: Check, read: Dict[str, Reading]) -> Optional[str]:
    """What ``check`` waits for before it is offered, or None where nothing."""
    for needed, outcomes in check.needs.items():
        got = read.get(needed)
        wanted = " or ".join(outcomes)
        if got is None:
            return f"{check.name} waits for {needed} to read {wanted}"
        if got.outcome not in outcomes:
            return f"{check.name} is not taken while {needed} reads {got.outcome}: it waits for {wanted}"
    return None


def diagnose(circuit: Circuit, readings: List[Reading]) -> Diagnosis:
    """``circuit``'s failure modes read against ``readings``."""
    read = {name: r for name, r in current(readings).items() if circuit.check(name)}
    ordered = sorted(read.values(), key=lambda r: (r.at, r.id))
    ruled: List[Ruled] = []
    remain: List[Mode] = []
    for mode in circuit.modes:
        by = next((r for r in ordered if _rules_out(mode, r.check, r.outcome)), None)
        if by is None:
            remain.append(mode)
            continue
        allowed = " or ".join(mode.allows[by.check])
        ruled.append(
            Ruled(
                mode=mode.name,
                reading=by.id,
                check=by.check,
                outcome=by.outcome,
                words=f"{mode.title}: ruled out, {by.check} read {by.outcome} and it allows {allowed}",
            )
        )

    confirmed: List[str] = []
    for check in circuit.checks:
        got = read.get(check.name)
        if check.confirms is not None and got is not None and got.outcome == check.confirms.outcome:
            for ref in check.confirms.places:
                placed = circuit.place(ref)
                if placed is not None and placed[0] not in confirmed:
                    confirmed.append(placed[0])

    held: List[Held] = []
    offered: List[tuple] = []
    order_of = {c.name: n for n, c in enumerate(circuit.checks)}
    waited: Dict[str, List[str]] = {}
    for check in circuit.checks:
        if check.name in read:
            continue
        would = {
            o.name: [m.name for m in remain if _rules_out(m, check.name, o.name)]
            for o in check.outcomes
        }
        if not any(would.values()):
            continue
        waits = _waits(circuit, check, read)
        if waits is not None:
            held.append(Held(check=check.name, words=waits))
            for needed in check.needs:
                if needed not in read:
                    waited.setdefault(needed, []).append(check.name)
            continue
        mean = sum(len(v) for v in would.values()) / len(check.outcomes)
        offered.append((POWER_ORDER.index(check.power), -mean, order_of[check.name], check, would))
    # A check that is only waited for: offered where nothing holds it back in turn, and
    # what holds it back waited for in its place.
    already = {t[3].name for t in offered}
    pending = list(waited)
    while pending:
        name = pending.pop(0)
        check = circuit.check(name)
        if check is None or name in already or name in read:
            continue
        already.add(name)
        if _waits(circuit, check, read) is None:
            offered.append((POWER_ORDER.index(check.power), 0.0, order_of[name], check, {}))
            continue
        for needed in check.needs:
            if needed not in read:
                waited.setdefault(needed, []).extend(waited[name])
                pending.append(needed)
    following: Optional[Next] = None
    if len(remain) > 1 and offered:
        _, _, _, check, would = min(offered, key=lambda t: t[:3])
        following = Next(
            check=check.name,
            power=check.power,
            words=check.words,
            would={k: v for k, v in would.items() if v},
            waited_by=[] if any(would.values()) else sorted(set(waited.get(check.name, []))),
        )

    words: List[str] = []
    if not circuit.modes:
        words.append("No failure mode is written for this board.")
    elif not remain:
        words.append(
            "Every failure mode written for this board is ruled out: what is wrong is none of them."
        )
    elif len(remain) == 1:
        only = remain[0]
        words.append(f"One remains: {only.title}. {only.fix}")
    else:
        words.append(f"{len(remain)} of {len(circuit.modes)} remain.")
    if following is not None:
        power = {"off": "power off", "on": "power on", "cabled": "a cable plugged in"}
        why = f" ({' and '.join(following.waited_by)} waits for it)" if following.waited_by else ""
        words.append(f"Next, {power[following.power]}: {following.check}{why}. {following.words}")
    elif len(remain) > 1 and held:
        words.append("Nothing more is offered until a check that is waited for is taken.")
    elif len(remain) > 1:
        words.append("No check written for this board separates what remains.")
    return Diagnosis(
        part=circuit.part,
        remain=[m.name for m in remain],
        ruled=ruled,
        next=following,
        held=held,
        confirmed=confirmed,
        words=words,
    )
