"""Jobs: one operation a machine performs on a part, and the record of it.

A job is a print on a printer; a cut on a mill or a laser would be one the same
way. Each records its kind; the machine (its kind, its port, the board's
own identity when it is known, and the node it is pinned to, if any); the site
and the part it makes, when known (a piece made from a picture with that picture
and its camera); the input file it ran (its name, size and SHA-256); when it
started and finished; how it ended (``running``, ``done``,
``cancelled`` or ``failed``, with a reason); and how far it got.

**What a machine offers** is its kinds of operation. ``register`` adds one
(an ``Operation``) and ``operations(machine)`` lists what a kind of machine
offers: a printer offers ``print``. A mill would register ``mill`` the same
way, and its card would start ``mill`` jobs. The machine's own module does the
work -- ``firmware/devices.py``'s ``PrintJob`` streams a print -- and hands the
job here when it begins (``begin``) and when it ends (``end``).

**The store** is the state folder's ``jobs/``, one JSON file per job, readable
by this account alone. A job is written when it
begins, under an id no other job's file has (``apothecary/stamped.py``), and
again when it ends; in between, a read takes it from the machine's
own thread (``begin``'s ``live``), so its progress costs no writes. A job
written as running that no thread of this process holds was running when the
server stopped: it reads as failed and says so, and its file is left as it is.

**Listeners** (``LISTENERS``) hear each job as it begins and as it ends; the
site layer registers one that marks the machine's node busy while a job runs
on it, so a running job, not a hand-typed one, is what makes a printer busy.
**Where a machine stands** -- the site and node its port is pinned to, and the
parts a job there can name -- is asked of ``PLACES``, which the site layer
fills. This module imports nothing from the site layer or the firmware package
when it is imported.
"""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field

from . import surfaces
from .stamped import claim, stamp
from .state_folder import private_folder, state_dir, write_whole

OUTCOMES: Tuple[str, ...] = ("running", "done", "cancelled", "failed")
Outcome = Literal["running", "done", "cancelled", "failed"]

# What a job's id may be: it names the job's file.
JOB_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,119}$")

# What a job that was running when the server stopped says.
STOPPED = "the server stopped while it ran; how it ended was not recorded"


# --- the job ---------------------------------------------------------------------------


class JobMachine(BaseModel):
    """The machine a job ran on."""

    kind: str  # the kind of machine: "printer"
    port: str
    identity: Optional[str] = None  # the board's own (a MAC, a USB serial number), when known
    path: Optional[str] = None  # the node its port is pinned to, in the job's site


class JobInput(BaseModel):
    """The file a job ran."""

    name: str
    size: Optional[int] = None  # bytes
    sha256: Optional[str] = None
    file_id: Optional[str] = None  # the kept file it was, while it is kept


class JobPart(BaseModel):
    """The part or piece a job makes: a node of the job's site, or a registered part
    that stands nowhere in it, named by its name. A piece made from a picture also
    carries the picture and the camera that took it, as they were when the job
    began: kept in the job's record, not shown in its row."""

    path: str
    name: str  # the part it is built from, or the piece's own name
    picture: Optional[str] = None  # a made piece's picture, under the picture root
    camera: Optional[str] = None  # the camera that took that picture, when one did
    registered: bool = False  # a registered part, not a node of the site: its path is its name


class JobFacts(BaseModel):
    """A job without the machine's own words: what a list of jobs carries."""

    id: str
    kind: str
    machine: JobMachine
    site: Optional[str] = None
    part: Optional[JobPart] = None
    input: JobInput
    started_at: datetime
    finished_at: Optional[datetime] = None
    outcome: Outcome = "running"
    reason: Optional[str] = None
    progress: float = 0.0  # 0 to 1
    # What the kind adds: a print's lines sent and their total, its stage, each stage it
    # has been in and when it began (``stages``: ``{stage, from}``, oldest first), the
    # firmware.
    detail: Dict[str, Any] = Field(default_factory=dict)

    @property
    def running(self) -> bool:
        return self.outcome == "running"


class Job(JobFacts):
    """One operation a machine performs on a part."""

    log: List[str] = Field(default_factory=list)  # the tail of what the machine said


def new_id(started: datetime, port: str) -> str:
    """A job's id: when it started, to the millisecond, and the port it ran on. A job
    begun in the same millisecond on the same port is kept with ``-2`` after it
    (``begin``)."""
    slug = re.sub(r"[^A-Za-z0-9]+", "_", port).strip("_")
    return f"{stamp(started)}-{slug}"


# --- what a machine offers ------------------------------------------------------------------


@dataclass(frozen=True)
class Operation:
    """A kind of job, and the kind of machine that offers it."""

    kind: str  # the job's kind: "print"
    machine: str  # the kind of machine that offers it: "printer"
    label: str  # what a person calls it: "Print"
    inputs: Tuple[str, ...] = ()  # the file suffixes it runs
    busy: Optional[str] = None  # the status a running job gives its machine's node


_OPERATIONS: Dict[str, Operation] = {}


def register(operation: Operation) -> Operation:
    """Offer ``operation`` on its kind of machine. A kind is one machine's."""
    had = _OPERATIONS.get(operation.kind)
    if had is not None and had != operation:
        raise ValueError(f"{operation.kind!r} is already offered by a {had.machine}")
    _OPERATIONS[operation.kind] = operation
    return operation


def operation(kind: str) -> Optional[Operation]:
    return _OPERATIONS.get(kind)


def operations(machine: Optional[str] = None) -> List[Operation]:
    """What a kind of machine offers, or every operation, in the order registered."""
    return [op for op in _OPERATIONS.values() if machine is None or op.machine == machine]


def machine_kinds() -> List[str]:
    """Every kind of machine that offers something, in the order first registered."""
    return list(dict.fromkeys(op.machine for op in _OPERATIONS.values()))


PRINT = register(
    Operation(
        kind="print",
        machine="printer",
        label="Print",
        inputs=(".gcode", ".gco", ".g"),
        busy="printing",
    )
)
# A router runs a file a CAM post wrote, streamed the same way (firmware/devices.py's
# PrintJob, in GRBL's dialect): a cut.
CUT = register(
    Operation(
        kind="cut",
        machine="router",
        label="Cut",
        inputs=(".nc", ".ngc", ".gcode", ".tap"),
        busy="running",
    )
)
# A printer's heater loop is experimented on (firmware/loops.py): a tune holds the port as
# a print does and takes no file. It registers here with the others, so what a printer
# offers does not depend on which module was imported first.
TUNE = register(Operation(kind="tune", machine="printer", label="Tune"))


# --- where a machine stands ------------------------------------------------------------------


class Place(BaseModel):
    """Where a machine's port is pinned, and the parts a job there can name."""

    site: str
    path: str
    parts: List[JobPart] = Field(default_factory=list)


# Each answers where the machine on a port stands, or None. The site layer
# (api.py) registers one; the first answer wins.
PLACES: List[Callable[[str], Optional[Place]]] = []


def place_of(port: str) -> Optional[Place]:
    for answer in PLACES:
        place = answer(port)
        if place is not None:
            return place
    return None


def part_at(place: Optional[Place], path: Optional[str]) -> Optional[JobPart]:
    """The part ``path`` names where the machine stands; ``None`` for none named.

    Raises ``ValueError`` for a part named on a machine pinned nowhere, or for
    one that is not a part or piece of its site.
    """
    if not path:
        return None
    if place is None:
        raise ValueError("this machine is pinned in no site, so no part of one can be named")
    found = next((p for p in place.parts if p.path == path), None)
    if found is None:
        raise ValueError(f"{path!r} is not a part or piece of {place.site}, nor a part's name")
    return found


# --- the store --------------------------------------------------------------------------


# The machines' threads, by job id: a running job's freshest state.
_LIVE: Dict[str, Callable[[], Job]] = {}
# The folder each running job began in, by job id. Its end is written there whatever the
# state folder is by then: a machine's thread that outlives a test (whose state folder it
# was) ends its job in the test's folder, never in the person's ~/.apothecary.
_BEGAN_IN: Dict[str, Path] = {}
LISTENERS: List[Callable[[Job], None]] = []
_LOCK = threading.Lock()


def jobs_dir() -> Path:
    return state_dir() / "jobs"


def _write(job: Job, folder: Optional[Path] = None) -> None:
    # Whole or not at all: a reader never meets half a job.
    write_whole((folder or jobs_dir()) / f"{job.id}.json", job.model_dump_json(indent=2))


def _tell(job: Job) -> None:
    for listener in LISTENERS:
        listener(job)
    surfaces.changed(JOBS, key=job.id, body=lambda: job.model_dump(mode="json", exclude={"log"}))


# What each running job's change was last told as, (its stage, its whole percent): a job
# says it has moved (``moved``) at every line it sends, and only a change of stage or of a
# whole percent is a change to a reader. No timer is kept; the job's own thread is the clock.
_TOLD: Dict[str, Tuple[Any, int]] = {}


def _where(job: Job) -> Tuple[Any, int]:
    return job.detail.get("stage"), int(job.progress * 100)


def moved(job_id: str, now: Callable[[], Job]) -> Optional[Dict[str, Any]]:
    """The running job ``job_id`` says it has moved: ``now`` is the job as it stands.
    Told to the readers of ``jobs`` when its stage has changed since it was last told, or
    its progress has passed another whole percent -- and only while a reader follows,
    when ``now`` is not called at all. The event sent, or None. It asks nothing of the
    machine: ``now`` is what the job's own thread already holds."""
    if job_id not in _LIVE or not surfaces.listening(JOBS):
        return None
    try:
        job = now()
        if not job.running or _TOLD.get(job_id) == _where(job):
            return None
        _TOLD[job_id] = _where(job)
        return surfaces.changed(
            JOBS, key=job_id, body=lambda: job.model_dump(mode="json", exclude={"log"})
        )
    except Exception:  # the job's own thread says it; relaying it is not worth its failure
        return None


# The jobs, as a surface (apothecary/surfaces.py): read from the store, said changed as each
# begins and ends, and as a running one's stage changes or its progress passes a whole percent.
JOBS = "jobs"


def _jobs_kept(words: Dict[str, str]) -> Dict[str, Any]:
    found = list_jobs(site=words.get("site"), machine=words.get("port"))
    return {"jobs": [job.model_dump(mode="json", exclude={"log"}) for job in found]}


surfaces.register(
    surfaces.Surface(
        name=JOBS,
        frame="none",
        about="what the machines ran and run, running first, then the newest",
        snapshot=_jobs_kept,
        takes=("site", "port"),
        tells=True,
        owner=__name__,
    )
)


def begin(job: Job, live: Callable[[], Job]) -> Job:
    """A machine began ``job``: written as running; ``live`` answers it fresh until it ends.

    The job is kept under its id, or under its id with ``-2``, ``-3``… after it when
    another job has that id (two begun in one millisecond on one port): ``job`` takes
    the id it is kept under, so the machine holding it ends the job it began."""
    if operation(job.kind) is None:
        kinds = ", ".join(op.kind for op in operations()) or "none"
        raise ValueError(f"no machine offers {job.kind!r}; the kinds are {kinds}")
    if not JOB_ID_RE.match(job.id):
        raise ValueError(f"{job.id!r} is not a job id")
    if not job.running:
        raise ValueError("a job begins running")
    with _LOCK:
        folder = private_folder(jobs_dir())
        kept = claim(folder, job.id, ".json")
        job.id = kept.name.removesuffix(".json")
        try:
            _write(job, folder)
        except BaseException:
            kept.unlink(missing_ok=True)
            raise
        _BEGAN_IN[job.id] = folder
        _LIVE[job.id] = live
        _TOLD[job.id] = _where(job)
    _tell(job)
    return job


def end(job: Job) -> Job:
    """A machine ended ``job``: written as it ended, in the folder it began in, and no longer
    read from its thread. One this process did not begin ends in the state folder as it is."""
    if job.running:
        raise ValueError("a job ends done, cancelled or failed")
    with _LOCK:
        _write(job, _BEGAN_IN.pop(job.id, None))
        _LIVE.pop(job.id, None)
        _TOLD.pop(job.id, None)
    _tell(job)
    return job


def _as_read(job: Job) -> Job:
    live = _LIVE.get(job.id)
    if live is not None:
        fresh = live()
        if fresh is not None:
            return fresh
    if job.running:
        return job.model_copy(update={"outcome": "failed", "reason": STOPPED})
    return job


def _read(path: Path) -> Optional[Job]:
    try:
        return Job(**json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return None


def get(job_id: str) -> Optional[Job]:
    """One job, with what its machine said, or ``None``."""
    if not JOB_ID_RE.match(job_id or ""):
        return None
    job = _read(jobs_dir() / f"{job_id}.json")
    return _as_read(job) if job is not None else None


def _same_machine(job: JobFacts, port: str, identity: Optional[str]) -> bool:
    """A machine is the board's own identity when both sides know it, else its port."""
    if identity and job.machine.identity:
        return job.machine.identity == identity
    return job.machine.port == port


def list_jobs(
    site: Optional[str] = None,
    machine: Optional[str] = None,
    identity: Optional[str] = None,
    kind: Optional[str] = None,
) -> List[Job]:
    """Jobs, running ones first, then the newest first: of a site, of the machine on a
    port (``identity`` is the board's own, when known), of a kind."""
    folder = jobs_dir()
    found: List[Job] = []
    if folder.is_dir():
        for path in folder.glob("*.json"):
            job = _read(path)
            if job is None:
                continue
            job = _as_read(job)
            if site is not None and job.site != site:
                continue
            if machine is not None and not _same_machine(job, machine, identity):
                continue
            if kind is not None and job.kind != kind:
                continue
            found.append(job)
    found.sort(key=lambda j: j.started_at, reverse=True)
    found.sort(key=lambda j: not j.running)  # stable: the running ones first, newest first
    return found


def orphaned(machine: str, identity: Optional[str] = None) -> List[Job]:
    """The jobs of the machine on a port that are kept as running and that no thread
    here runs: a server stopped under them, and what ends a job -- a printer's heaters
    off, a router's spindle off -- was never sent. As kept, still running, for the
    one that opens the port next to end."""
    folder = jobs_dir()
    found: List[Job] = []
    if folder.is_dir():
        for path in sorted(folder.glob("*.json")):
            job = _read(path)
            if job is None or not job.running or job.id in _LIVE:
                continue
            if _same_machine(job, machine, identity):
                found.append(job)
    return found
