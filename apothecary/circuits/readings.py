"""What a person read at a board, filed in the state folder.

A **reading** is one check taken once: the number read, or the word for what was seen,
and the outcome of the check that is. A number is read as the outcome whose range holds
it; a number no outcome covers is refused, since the check's ranges are then wrong and a
diagnosis from it would be too.

Readings are filed under a **subject**: the board they were taken on, by the name a
person gives it. Two boards of one part are two subjects. The newest reading of a check
that is not undone is the one that counts; the ones before it are kept.

``~/.apothecary/circuits/<subject>.json`` holds them, with the part whose circuit they
were read against.
"""

from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Union

from pydantic import BaseModel, Field

from ..state_folder import state_dir, write_whole
from .models import Check, Circuit

SUBJECT = r"^[a-z0-9][a-z0-9_.-]{0,63}$"
_LOCK = threading.RLock()


class Refused(ValueError):
    """A reading that cannot be filed, said for a person."""


class Reading(BaseModel):
    """One check taken once."""

    id: str
    at: datetime
    check: str
    outcome: str
    value: Optional[float] = None
    note: str = ""
    undone: bool = False

    def said(self, check: Optional[Check] = None) -> str:
        read = (
            f"{self.value:g} {check.unit}".strip() + ", "
            if self.value is not None and check
            else ""
        )
        note = f" ({self.note})" if self.note else ""
        return f"{self.check}: {read}{self.outcome}{note}"


class Filed(BaseModel):
    """A subject's readings, and the part whose circuit they were read against."""

    subject: str = Field(..., pattern=SUBJECT)
    part: str
    readings: List[Reading] = Field(default_factory=list)


def folder() -> Path:
    return state_dir() / "circuits"


def _file(subject: str) -> Path:
    if not re.match(SUBJECT, subject):
        raise Refused(f"{subject!r} is no name for a board: lower-case letters, digits, _ . and -")
    return folder() / f"{subject}.json"


def subjects() -> List[str]:
    """Every board readings are filed under."""
    if not folder().is_dir():
        return []
    return sorted(p.stem for p in folder().glob("*.json"))


def filed(subject: str) -> Optional[Filed]:
    """What is filed under ``subject``, or None where nothing is."""
    path = _file(subject)
    try:
        return Filed.model_validate(json.loads(path.read_text(encoding="utf-8")))
    except OSError:
        return None
    except ValueError as exc:
        raise Refused(f"{path.name} does not read as readings: {exc}") from exc


def taken(subject: str) -> List[Reading]:
    """``subject``'s readings, oldest first, undone ones among them."""
    found = filed(subject)
    return list(found.readings) if found is not None else []


def current(readings: List[Reading]) -> Dict[str, Reading]:
    """The reading of each check that counts: its newest not undone."""
    out: Dict[str, Reading] = {}
    for reading in readings:
        if not reading.undone:
            out[reading.check] = reading
    return out


def read_as(check: Check, said: Union[str, float]) -> Reading:
    """What ``said`` is of ``check``, not yet filed: a number read as the outcome whose
    range holds it, or an outcome by its name."""
    text = str(said).strip()
    named = check.outcome(text.lower())
    if named is not None:
        return Reading(id="", at=datetime.now(timezone.utc), check=check.name, outcome=named.name)
    names = ", ".join(o.name for o in check.outcomes)
    if not check.unit:
        raise Refused(f"{check.name} shows one of: {names}")
    try:
        value = float(text)
    except ValueError:
        raise Refused(f"{check.name} is read in {check.unit}, or as one of: {names}") from None
    held = [o for o in check.outcomes if o.holds(value)]
    if not held:
        raise Refused(
            f"{check.name} read {value:g} {check.unit}, which none of its outcomes covers ({names})"
        )
    return Reading(
        id="", at=datetime.now(timezone.utc), check=check.name, outcome=held[0].name, value=value
    )


def take(
    circuit: Circuit,
    subject: str,
    check: str,
    said: Union[str, float],
    note: str = "",
    at: Optional[datetime] = None,
) -> Reading:
    """File one reading of ``check`` under ``subject``."""
    found = circuit.check(check)
    if found is None:
        have = ", ".join(c.name for c in circuit.checks)
        raise Refused(f"{circuit.part}'s circuit has no check {check} ({have})")
    reading = read_as(found, said)
    with _LOCK:
        held = filed(subject) or Filed(subject=subject, part=circuit.part)
        if held.part != circuit.part:
            raise Refused(
                f"{subject}'s readings were taken against {held.part}'s circuit, not {circuit.part}'s"
            )
        when = at or reading.at
        reading = reading.model_copy(
            update={"id": f"r{len(held.readings) + 1}", "at": when, "note": note.strip()}
        )
        held.readings.append(reading)
        write_whole(_file(subject), held.model_dump_json(indent=2))
    return reading


def undo(subject: str, reading_id: str) -> Reading:
    """Mark one reading undone: it is kept, and counts for nothing."""
    with _LOCK:
        held = filed(subject)
        found = next((r for r in held.readings if r.id == reading_id), None) if held else None
        if held is None or found is None:
            raise Refused(f"{subject} has no reading {reading_id}")
        found.undone = True
        write_whole(_file(subject), held.model_dump_json(indent=2))
    return found
