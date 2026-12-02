"""A printer's parking for the camera: where its head goes so a camera over the bed sees
the part, at the end of a print and every so many layers, kept for the printer, and what
its next slices are made with.

A camera looking down on a printer sees the head over the part while it prints, and the
gantry over the plate once a print ends. A printer whose profile names the start piece
``parking`` (compose.py) is parked clear of the part instead:

- **At the end**, its slices end (OrcaSlicer's ``machine_end_gcode``) by lifting the head
  ``lift`` mm over the part's top -- not to the top of the frame, where the gantry would
  stand under the camera -- and moving it to the park spot, holding there ``hold``
  seconds, then turning the heaters, the fan and the motors off as before.
- **Every ``every`` layers**, the slice is parked as OrcaSlicer wrote it (``parked``): at
  each such layer's change the filament is drawn back, the head lifted and moved to the
  park spot, held, and returned to exactly where it was, the filament pushed back -- so
  the slicer's own moves after it are as it wrote them. ``0`` parks at the end alone.

Each park says itself in the file: ``;CAMERA_PARKED`` once the head stands at the spot
(after ``M400``, which the board answers only when the moves are done), and
``;CAMERA_PARK_END`` once it is back. The job's stage is ``parked`` between the two
(``firmware/devices.py``), which the Workspace takes a frame at and alfred lines its
pictures against.

**The park spot** is the plate's front-left, ``SPOT_IN`` mm in from its left edge, with the
head over its back edge -- on a printer whose bed carries Y, the bed brought forward, the
part clear of the gantry -- unless one is kept: Park here keeps where the nozzle stands.

**Where it is kept**: the state folder's ``parking/<site>/<printer>.json``, written whole.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel

from ..firmware.devices import PARK_END_MARK, PARKED_MARK
from ..state_folder import state_dir, write_whole
from .profiles import PrinterProfile

MODULE = "orcaslicer"
PIECE = "parking"
NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.\-]{0,199}$")

# What the Print window's rows offer: how often, and how long the head holds.
EVERY = (0, 5, 10, 20)
HOLDS = (1.0, 2.0, 3.0, 5.0)
# The kept values' bounds, and what a printer parks with until one is kept.
EVERY_MOST = 100
LIFT = (1.0, 30.0)
HOLD = (0.5, 10.0)
DEFAULT_EVERY = 10
DEFAULT_LIFT = 5.0
DEFAULT_HOLD = 3.0
SPOT_IN = 5.0

# The marks a park writes: the streamer's (firmware/devices.py), which reads them.
PARK = ";CAMERA_PARK"
PARKED = PARKED_MARK
PARK_END = PARK_END_MARK


class Refused(ValueError):
    """Parking that is not kept, and why."""


class Kept(BaseModel):
    every: int = DEFAULT_EVERY
    at_end: bool = True
    # The park spot kept with Park here, the nozzle's coordinates; None for the default.
    x: Optional[float] = None
    y: Optional[float] = None
    lift: float = DEFAULT_LIFT
    hold: float = DEFAULT_HOLD
    at: Optional[datetime] = None


class KeptFile(BaseModel):
    site: str
    printer: str
    kept: Kept


def names(profile: PrinterProfile) -> bool:
    """Whether the printer's slices are parked for the camera."""
    return PIECE in profile.start.modules


def _path(site: str, printer: str) -> Path:
    if not NAME.match(site or "") or not NAME.match(printer or ""):
        raise Refused(f"no parking can be kept for {site!r}, {printer!r}")
    return state_dir() / "parking" / site / f"{printer}.json"


def kept(site: Optional[str], printer: Optional[str]) -> Optional[KeptFile]:
    """The parking kept for ``printer`` of ``site``; None where none was."""
    if not site or not printer:
        return None
    try:
        path = _path(site, printer)
    except Refused:
        return None
    if not path.is_file():
        return None
    return KeptFile.model_validate_json(path.read_text(encoding="utf-8"))


def _area(profile: PrinterProfile) -> Tuple[float, float, float, float]:
    """The plate the profile slices on, x0, y0, x1, y1: its ``printable_area``, as the
    plate kept for the printer sets it (print_area.py), else 0, 0, 220, 220."""
    held = ((profile.sections.get(MODULE) or {}).get("set") or {}).get("machine", {})
    corners = (held.get("printable_area") or {}).get("value")
    try:
        points = [tuple(float(v) for v in c.split("x")) for c in corners]
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        return min(xs), min(ys), max(xs), max(ys)
    except (TypeError, ValueError, AttributeError):
        return 0.0, 0.0, 220.0, 220.0


def spot(profile: PrinterProfile, held: Optional[Kept]) -> Tuple[float, float, bool]:
    """Where the head parks, and whether it was kept (False: the default)."""
    if held is not None and held.x is not None and held.y is not None:
        return held.x, held.y, True
    x0, _, _, y1 = _area(profile)
    return x0 + SPOT_IN, y1, False


def keep(
    profile: PrinterProfile,
    site: str,
    printer: str,
    *,
    every: Optional[int] = None,
    at_end: Optional[bool] = None,
    x: Optional[float] = None,
    y: Optional[float] = None,
    default_spot: bool = False,
    lift: Optional[float] = None,
    hold: Optional[float] = None,
) -> KeptFile:
    """What is named kept for ``printer`` of ``site``, over what was: its next slices are
    parked with it. ``default_spot`` forgets a spot kept, for the plate's front-left."""
    if not names(profile):
        raise Refused(
            f"{profile.file} names no start piece {PIECE!r}: the printer's slices are not "
            "parked, so no parking is kept for it"
        )
    now = (kept(site, printer) or KeptFile(site=site, printer=printer, kept=Kept())).kept
    changes: Dict[str, object] = {}
    if every is not None:
        if isinstance(every, bool) or not isinstance(every, int) or not 0 <= every <= EVERY_MOST:
            raise Refused(
                f"parking every so many layers is a whole number 0 to {EVERY_MOST}, not {every!r}"
            )
        changes["every"] = every
    if at_end is not None:
        changes["at_end"] = bool(at_end)
    if default_spot:
        changes.update(x=None, y=None)
    elif x is not None or y is not None:
        if x is None or y is None:
            raise Refused("a park spot is both x and y, in mm")
        x0, y0, x1, y1 = _area(profile)
        if not (x0 - 1e-6 <= x <= x1 + 1e-6 and y0 - 1e-6 <= y <= y1 + 1e-6):
            raise Refused(
                f"the park spot {x:g}, {y:g} is off the plate the printer slices on, "
                f"{x0:g}, {y0:g} to {x1:g}, {y1:g}"
            )
        changes.update(x=round(float(x), 2), y=round(float(y), 2))
    for name, value, (low, high) in (("lift", lift, LIFT), ("hold", hold, HOLD)):
        if value is None:
            continue
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not low <= value <= high
        ):
            raise Refused(f"a park's {name} is {low:g} to {high:g}, not {value!r}")
        changes[name] = round(float(value), 1)
    record = KeptFile(
        site=site,
        printer=printer,
        kept=now.model_copy(update={**changes, "at": datetime.now(timezone.utc)}),
    )
    write_whole(_path(site, printer), record.model_dump_json(indent=2))
    return record


def words(held: Kept, where: Tuple[float, float, bool]) -> str:
    """Parking said in a line: when, where and for how long."""
    x, y, own = where
    when = (
        f"every {held.every} layers" + (" and at the end" if held.at_end else "")
        if held.every
        else ("at the end" if held.at_end else "never")
    )
    if when == "never":
        return "never parked for the camera"
    spot_said = f"at {x:g}, {y:g}" + ("" if own else " (the plate's front-left)")
    return f"parked {when}, {spot_said}, {held.lift:g} mm over the part, held {held.hold:g} s"


def answer(profile: PrinterProfile, site: Optional[str], printer: Optional[str]) -> dict:
    """What the Print window's parking rows show: whether the printer's slices are parked,
    as kept or by default, and the rows' choices."""
    held = (
        (kept(site, printer).kept if kept(site, printer) else Kept()) if names(profile) else Kept()
    )
    where = spot(profile, held)
    return {
        "named": names(profile),
        "every": held.every,
        "at_end": held.at_end,
        "x": where[0],
        "y": where[1],
        "spot_kept": where[2],
        "lift": held.lift,
        "hold": held.hold,
        "kept_at": held.at.isoformat() if held.at else None,
        "words": words(held, where),
        "choices": {"every": list(EVERY), "hold": list(HOLDS)},
    }


def end_gcode(held: Kept, where: Tuple[float, float, bool]) -> str:
    """OrcaSlicer's ``machine_end_gcode`` for a print that ends parked: lifted ``lift`` mm
    over the part's top (OrcaSlicer's own placeholders), moved to the spot, held, then the
    heaters, the fan and the motors off, as Creality's own end does."""
    x, y, _ = where
    return "\n".join(
        [
            f"{{if max_layer_z < printable_height}}G1 Z{{z_offset+min(max_layer_z+{held.lift:g}, "
            "printable_height)} F600 ; lifted clear of the part{endif}",
            f"G1 X{x:g} Y{y:g} F{{travel_speed*60}} ; parked for the camera",
            "M400 ; there",
            PARKED,
            f"G4 P{round(held.hold * 1000)} ; held for the camera",
            "M140 S0 ; turn off heatbed",
            "M104 S0 ; turn off temperature",
            "M107 ; turn off fan",
            "M84 X Y E ; disable motors",
        ]
    )


def applied(
    profile: PrinterProfile, site: Optional[str], printer: Optional[str], module: str
) -> PrinterProfile:
    """``profile`` with its end parked for the camera (``machine_end_gcode``), where its
    profile names the piece and parking at the end is kept or the default; the profile
    as it is otherwise, or for another slicer module."""
    if module != MODULE or not names(profile):
        return profile
    found = kept(site, printer)
    held = found.kept if found else Kept()
    if not held.at_end:
        return profile
    where = spot(profile, held)
    section = json.loads(json.dumps(profile.sections.get(MODULE) or {}))
    whose = f"{site}'s {printer}" if site and printer else "a printer in no site"
    section.setdefault("set", {}).setdefault("machine", {})["machine_end_gcode"] = {
        "value": end_gcode(held, where),
        "source": f"{PIECE}: {whose}'s parking"
        + (
            f", kept {held.at:%Y-%m-%d %H:%M} UTC in its Print window"
            if held.at
            else ", as by default"
        ),
        "note": words(held, where),
    }
    return profile.model_copy(update={"sections": {**profile.sections, MODULE: section}})


# --- every so many layers ------------------------------------------------------------------

_SETTING = re.compile(r"^; (\w+) = (.*)$")
_WORD = re.compile(r"([A-Z])(-?\d*\.?\d+)")


@dataclass
class Parked:
    """What parking a slice did: how many parks, at which layers, and what was not."""

    parks: int
    layers: List[int]
    seconds: float
    skipped: List[str]


def _config(text: str) -> Dict[str, str]:
    """OrcaSlicer's settings, as its G-code's closing block says them."""
    found: Dict[str, str] = {}
    for line in text[-200_000:].splitlines():
        m = _SETTING.match(line)
        if m:
            found[m.group(1)] = m.group(2).strip()
    return found


def _number(config: Dict[str, str], name: str, fallback: float) -> float:
    try:
        return float(config.get(name, "").split(",")[0])
    except ValueError:
        return fallback


def park_block(
    layer: int,
    at: Tuple[float, float, float],
    where: Tuple[float, float],
    held: Kept,
    retract: float,
    retract_speed: float,
    deretract_speed: float,
    travel_speed: float,
    height: float,
) -> List[str]:
    """One park at ``layer``'s change, from ``at`` (x, y, z) to ``where`` and back."""
    x, y, z = at
    px, py = where
    travel = f"F{travel_speed * 60:.0f}"
    return [
        f"{PARK} layer {layer}: clear of the part for the camera",
        f"G1 E-{retract:.2f} F{retract_speed * 60:.0f}",
        f"G1 Z{min(z + held.lift, height):.3f} F600",
        f"G1 X{px:.3f} Y{py:.3f} {travel}",
        "M400",
        PARKED,
        f"G4 P{round(held.hold * 1000)}",
        f"G1 X{x:.3f} Y{y:.3f} {travel}",
        f"G1 Z{z:.3f} F600",
        f"G1 E{retract:.2f} F{deretract_speed * 60:.0f}",
        PARK_END,
    ]


def parked(text: str, held: Kept, where: Tuple[float, float, bool]) -> Tuple[str, Parked]:
    """``text``, a slice as OrcaSlicer wrote it, with a park before every ``every``-th
    layer's change after the first ``every`` layers. A park needs to know where the head
    is (an absolute X, Y and Z since the start) and relative extrusion (``M83``): at a
    layer where either is not so it is left out, and said."""
    if not held.every:
        return text, Parked(0, [], 0.0, [])
    config = _config(text)
    retract = _number(config, "retraction_length", 4.0) or 4.0
    retract_speed = _number(config, "retraction_speed", 40.0) or 40.0
    deretract_speed = _number(config, "deretraction_speed", 0.0) or retract_speed
    travel_speed = _number(config, "travel_speed", 150.0) or 150.0
    height = _number(config, "printable_height", 250.0) or 250.0
    out: List[str] = []
    layers = 0
    absolute, relative_e = True, False
    pos: Dict[str, Optional[float]] = {"X": None, "Y": None, "Z": None}
    done: List[int] = []
    skipped: List[str] = []
    seconds = 0.0
    px, py, _ = where
    for line in text.splitlines():
        if line.startswith(";LAYER_CHANGE"):
            layers += 1
            if layers > 1 and (layers - 1) % held.every == 0:
                at = (pos["X"], pos["Y"], pos["Z"])
                if None in at or not absolute or not relative_e:
                    why = (
                        "where the head is is not known"
                        if None in at
                        else "the moves are relative"
                        if not absolute
                        else "the extrusion is absolute"
                    )
                    skipped.append(f"layer {layers}: {why}")
                else:
                    out.extend(
                        park_block(
                            layers, at, (px, py), held, retract, retract_speed,
                            deretract_speed, travel_speed, height,
                        )
                    )  # fmt: skip
                    done.append(layers)
                    away = math.hypot(px - at[0], py - at[1])
                    seconds += held.hold + 2 * away / travel_speed + 2 * held.lift / 10.0 + 1.0
        out.append(line)
        code = line.split(";", 1)[0].strip().upper()
        if not code:
            continue
        word = code.split()[0]
        if word == "G90":
            absolute = True
        elif word == "G91":
            absolute = False
        elif word == "M83":
            relative_e = True
        elif word == "M82":
            relative_e = False
        elif word == "G28":
            # Homed: where it stands is the board's to say, not the file's.
            pos = {"X": None, "Y": None, "Z": None}
        elif word in ("G0", "G1", "G2", "G3", "G92"):
            for axis, value in _WORD.findall(code[len(word) :]):
                if axis in pos:
                    if word == "G92" or absolute:
                        pos[axis] = float(value)
                    elif pos[axis] is not None:
                        pos[axis] = pos[axis] + float(value)
    ending = "\n" if text.endswith("\n") else ""
    return "\n".join(out) + ending, Parked(len(done), done, round(seconds, 1), skipped)


def every_layers(
    site: Optional[str], printer: Optional[str], profile: PrinterProfile
) -> Optional[Tuple[Kept, Tuple[float, float, bool]]]:
    """What a slice for the printer is parked with every so many layers, or None where its
    profile names no parking or it parks at the end alone."""
    if not names(profile):
        return None
    found = kept(site, printer)
    held = found.kept if found else Kept()
    if not held.every:
        return None
    return held, spot(profile, held)
