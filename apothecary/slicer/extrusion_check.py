"""A printer's extrusion, checked by hand and kept: how much filament it feeds when asked
for a length, and whether plastic comes at once after a retraction.

A slice asks the extruder for lengths of filament. Whether the printer feeds them is the
printer's: the board's steps for a millimetre, the gear's grip, a nozzle part blocked. A
first layer of thin, separate lines can be a nozzle standing high or a printer feeding
short, and only one of them is a slicer's to answer. The check tells them apart before a
part is printed:

- **Feed.** The filament is marked ``MARK`` mm above where it enters the extruder, the
  printer is asked for ``ASKED`` mm with its nozzle hot (the Print window's *Extrude 100
  mm*), and what is left to the mark is measured. What is left says what was fed.
- **Retraction.** The printer draws the filament back and returns it a few times at a
  print's own speeds (*Retract and return*), then feeds a little. Plastic that comes at
  once is said ``steady``; plastic that waits or comes thin is said ``hesitates``.

What is kept is what a person measured and saw, for the printer, with every check kept
before. Nothing is computed into a setting: a printer that feeds short is put right at
the printer.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from ..firmware import gcode
from ..state_folder import state_dir, write_whole

NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.\-]{0,199}$")
HISTORY = 50
NOTE_MOST = 200
# The length asked for, and where the filament is marked above the extruder's inlet, mm.
ASKED = 100.0
MARK = 120.0
# One move of the check, mm, and its feed, mm/min: slow, so a hot nozzle keeps up and
# what is measured is the extruder's and not the melt's.
MOVE = 10.0
FEED = 100
# A retraction and its return as a slice makes them, mm and mm/min, and how many.
# The retractions are the firmware's to send, at its own figures (devices.retract_check).
RETRACT = float(gcode.RETRACT_CHECK_MM)
RETRACT_FEED = gcode.RETRACT_CHECK_FEED
RETURN_FEED = gcode.RETURN_CHECK_FEED
CYCLES = gcode.RETRACT_CHECK_CYCLES
# The coldest a nozzle is fed through, °C: under it plastic does not melt, and the
# board refuses the move.
HOT = 180.0
# How far what is fed may be from what is asked and still be said to be what is asked:
# a ruler read against a mark is good to a millimetre or two in a hundred.
WITHIN = 0.03

Retraction = Literal["steady", "hesitates"]


class Refused(ValueError):
    """A check that is not kept, and why."""


class Kept(BaseModel):
    asked: float = ASKED
    mark: float = MARK
    left: float  # mm from the inlet to the mark after the feed
    retraction: Optional[Retraction] = None
    note: str = Field("", max_length=NOTE_MOST)
    at: datetime

    @property
    def fed(self) -> float:
        return round(self.mark - self.left, 2)

    @property
    def share(self) -> float:
        """What was fed against what was asked: 1 is all of it."""
        return self.fed / self.asked

    @property
    def feeds(self) -> bool:
        return abs(self.share - 1) <= WITHIN + 1e-9


class KeptFile(BaseModel):
    site: str
    printer: str
    kept: Kept
    before: List[Kept] = Field(default_factory=list)


def moves() -> List[str]:
    """The lines *Extrude 100 mm* sends, in order: E relative, then the length in moves."""
    return ["M83", *[f"G1 E{MOVE:g} F{FEED}"] * round(ASKED / MOVE)]


def cycles() -> List[str]:
    """The lines *Retract and return* comes to: the retractions, then a little fed to
    see. The firmware sends them as one act (``POST /firmware/printers/retract-check``);
    no hand-sent line goes as fast."""
    return ["M83", *gcode.retract_check_lines(), f"G1 E{MOVE:g} F{FEED}"]


def _path(site: str, printer: str) -> Path:
    if not NAME.match(site or "") or not NAME.match(printer or ""):
        raise Refused(f"no extrusion check can be kept for {site!r}, {printer!r}")
    return state_dir() / "extrusion" / site / f"{printer}.json"


def kept(site: Optional[str], printer: Optional[str]) -> Optional[KeptFile]:
    """The check kept for ``printer`` of ``site``; None where none was."""
    if not site or not printer:
        return None
    try:
        path = _path(site, printer)
    except Refused:
        return None
    if not path.is_file():
        return None
    return KeptFile.model_validate_json(path.read_text(encoding="utf-8"))


def keep(
    site: str,
    printer: str,
    left: Optional[float] = None,
    retraction: Optional[str] = None,
    note: str = "",
) -> KeptFile:
    """What was measured and seen, kept for ``printer``. ``left`` is the millimetres from
    the extruder's inlet to the mark after the feed. ``retraction`` is what the return
    showed. Either may be kept alone: the other stays as it was last kept."""
    path = _path(site, printer)
    if left is None and retraction is None:
        raise Refused(
            "nothing to keep: type what is left to the mark, or say what the return showed"
        )
    if retraction is not None and retraction not in ("steady", "hesitates"):
        raise Refused(f"the return is steady or hesitates, not {retraction!r}")
    if len(note) > NOTE_MOST:
        raise Refused(f"a note is at most {NOTE_MOST} characters, not {len(note)}")
    was = kept(site, printer)
    if left is None:
        if was is None:
            raise Refused(
                "what the return showed is kept with a feed: extrude 100 mm and type what "
                "is left to the mark first"
            )
        left = was.kept.left
    elif isinstance(left, bool) or not isinstance(left, (int, float)) or left != left:
        raise Refused(f"what is left to the mark is a number of mm, not {left!r}")
    elif not 0 <= left <= MARK:
        raise Refused(
            f"what is left to the mark is between 0 and {MARK:g} mm, not {left:g}: the "
            f"filament is marked {MARK:g} mm above the extruder's inlet"
        )
    seen = retraction if retraction is not None else (was.kept.retraction if was else None)
    now = Kept(
        left=round(float(left), 1),
        retraction=seen,
        # A note stays with the check until another is written.
        note=note or (was.kept.note if was else ""),
        at=datetime.now(timezone.utc),
    )
    found = KeptFile(
        site=site,
        printer=printer,
        kept=now,
        before=([was.kept, *was.before] if was else [])[:HISTORY],
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    write_whole(path, found.model_dump_json(indent=2))
    return found


def said(found: Optional[Kept]) -> str:
    """The check in a line: what was fed of what was asked, and what the return showed."""
    if found is None:
        return (
            "not checked: mark the filament 120 mm above the extruder's inlet, Extrude "
            "100 mm with the nozzle hot, and type what is left to the mark"
        )
    off = found.share - 1
    if found.feeds:
        feed = f"fed {found.fed:g} mm of {found.asked:g} asked: what is asked"
    else:
        feed = (
            f"fed {found.fed:g} mm of {found.asked:g} asked, {abs(off):.0%} "
            f"{'short' if off < 0 else 'over'}: every slice lays that much "
            f"{'too little' if off < 0 else 'too much'} plastic. Look at the extruder's grip "
            "on the filament and a nozzle part blocked, then the board's steps for E (M92)"
        )
    if found.retraction == "steady":
        feed += "; after retractions plastic came at once"
    elif found.retraction == "hesitates":
        feed += (
            "; after retractions plastic waited or came thin: the fast moves of a "
            "retraction lose filament. Look at the extruder's grip and the tube's seat"
        )
    else:
        feed += "; retraction not checked"
    return feed


def answer(site: Optional[str], printer: Optional[str]) -> dict:
    """What the Print window's row says and offers for ``printer``."""
    found = kept(site, printer)
    one = found.kept if found else None
    return {
        "kept": one.model_dump(mode="json") | {"fed": one.fed, "share": round(one.share, 4)}
        if one
        else None,
        "checked": one is not None,
        "feeds": bool(one and one.feeds),
        "sound": bool(one and one.feeds and one.retraction == "steady"),
        "said": said(one),
        "asked": ASKED,
        "mark": MARK,
        "hot": HOT,
        "moves": moves(),
        "cycles": cycles(),
    }
