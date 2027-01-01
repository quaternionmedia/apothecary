"""A camera's recordings during a job, and the budget they live under.

While a job runs on a printer, the Workspace records each of the printer's cameras
whose device is the browser's, a segment at a time, and posts each one with the
job's id (``POST /photos/recordings?site=&camera=&job=&seconds=``). The route keeps
the segment under the picture root's ``captures/``, beside the camera's frames, and
records it here, in the space's ``recordings/`` files: its path, its camera, the job,
when it started and how long it runs, its size and type, and the subjects the job's
machine is filed under.

A recording is video alone. Each segment is a file that plays alone, with a header
of its own, so a reader can take any one of them without the rest.

A segment runs ``SEGMENT_S`` seconds unless ``APOTHECARY_RECORDING_SEGMENT_S`` says
another length, 2 to 300 (``segment_seconds``): the page records each camera that long,
then starts its next segment. A segment may measure up to ``LONGEST`` when it arrives,
its setting and ``SEGMENT_LATE``.

Each printer's recordings live under a size budget of their own, ``DEFAULT_BUDGET``
unless the space's ``recording-budgets.json`` names another for it, apart from the
frames kept with its polls (``frames.py``), so a long recording never forgets the
frames that evidence rests on. Past it the oldest are forgotten first. A forgotten
recording is a record too, so the log says where it went.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from ..state_folder import write_whole
from . import log

DEFAULT_BUDGET = 10 * 10**9  # bytes a printer's recordings may take: 10 GB
BUDGETS = "recording-budgets.json"
SEGMENT_S = 60  # seconds a segment runs, unless the setting below says another
SEGMENT_ENV = "APOTHECARY_RECORDING_SEGMENT_S"
SEGMENT_RANGE = (2, 300)
# How much longer than its setting a segment may measure, in seconds: the page measures
# it from the recorder's start to its stop, which adds the stop's own milliseconds, and
# a hidden tab's timers run late, a browser holding them back up to a minute, twice.
SEGMENT_LATE = 120
LONGEST = SEGMENT_RANGE[1] + SEGMENT_LATE  # seconds a kept segment may say it runs


def segment_seconds() -> int:
    """How long the page records a segment before it starts the next: ``SEGMENT_S``,
    or ``APOTHECARY_RECORDING_SEGMENT_S`` when that is a whole number of seconds in
    ``SEGMENT_RANGE``."""
    try:
        asked = int(os.environ.get(SEGMENT_ENV, "").strip())
    except ValueError:
        return SEGMENT_S
    least, most = SEGMENT_RANGE
    return asked if least <= asked <= most else SEGMENT_S


def keep(
    site: str,
    camera: str,
    path: str,
    size: int,
    kind: str,
    job: str,
    subjects: List[str],
    started_at: datetime,
    seconds: float,
) -> dict:
    """``path`` (under the picture root) recorded as ``camera``'s segment of ``job``."""
    at = datetime.now(timezone.utc)
    record = {
        "id": path,
        "media": "video",
        "camera": camera,
        "job": job,
        "started_at": started_at.isoformat(),
        "seconds": round(float(seconds), 3),
        "at": at.isoformat(),
        "size": size,
        "type": kind,
        "subjects": list(subjects),
    }
    log.append(site, log.RECORDINGS, record, at)
    return record


def forgotten(site: str, path: str, why: str, at: Optional[datetime] = None) -> None:
    at = at or datetime.now(timezone.utc)
    log.append(site, log.RECORDINGS, {"id": path, "at": at.isoformat(), "forgotten": why}, at)


# The recordings a space keeps, as last read, and the files (name, mtime, size) they
# were read from: the files are read again only when one has changed or another has come.
_READ: Dict[str, Tuple[tuple, List[dict]]] = {}
_READING = threading.Lock()


def _files(site: str) -> tuple:
    folder = log.space_dir(site) / log.RECORDINGS
    try:
        found = sorted(folder.glob("*.jsonl"))
        return (str(folder), *((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in found))
    except OSError:
        return (str(folder),)


def kept(site: str) -> List[dict]:
    """Every recording of a space not since forgotten, oldest first."""
    signature = _files(site)
    with _READING:
        held = _READ.get(signature[0])
        if held is not None and held[0] == signature:
            return [dict(r) for r in held[1]]
    live: Dict[str, dict] = {}
    for record in log.read(site, log.RECORDINGS).records:
        if record.get("forgotten"):
            live.pop(record["id"], None)
        else:
            live[record["id"]] = record
    found = sorted(live.values(), key=lambda r: r["started_at"])
    with _READING:
        _READ[signature[0]] = (signature, found)
    return [dict(r) for r in found]


def find(path: str) -> Optional[Tuple[str, dict]]:
    """The space and the record of the recording kept at ``path``, or None."""
    for site in log.spaces():
        for record in kept(site):
            if record["id"] == path:
                return site, record
    return None


def budget(site: str, subject: str) -> int:
    try:
        named = json.loads((log.space_dir(site) / BUDGETS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        named = {}
    value = named.get(subject) if isinstance(named, dict) else None
    return int(value) if isinstance(value, (int, float)) and value > 0 else DEFAULT_BUDGET


def set_budget(site: str, subject: str, size: int) -> None:
    path = log.space_dir(site) / BUDGETS
    try:
        named = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        named = {}
    named[subject] = int(size)
    write_whole(path, json.dumps(named, indent=2) + "\n")


def over_budget(site: str, subject: str) -> List[dict]:
    """The recordings to forget so ``subject``'s fit its budget, the oldest first."""
    mine = [r for r in kept(site) if subject in r.get("subjects", [])]
    total = sum(int(r.get("size", 0)) for r in mine)
    limit = budget(site, subject)
    going: List[dict] = []
    for record in mine:
        if total <= limit:
            break
        going.append(record)
        total -= int(record.get("size", 0))
    return going
