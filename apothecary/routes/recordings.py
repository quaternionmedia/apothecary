"""A camera's recordings during a job: kept, listed, served and forgotten here.

While a job runs on a printer, the Workspace records each of its cameras whose
device is the browser's, a segment at a time (``static/widgets/working_space.js``),
and posts each segment here:

- ``POST /photos/recordings?site=&camera=&job=&seconds=`` keeps one segment of
  video the browser sends, after checking it is WebM or MP4 by its first bytes and
  not by its name. It is kept under the picture root's ``captures/``, beside the
  camera's frames, named for the moment it started and for its camera as a frame is
  (``TAKEN_BY``), and recorded with the job in the evidence log
  (``apothecary/evidence/recordings.py``). The camera must be one of the site's
  and the job one this server keeps, and the segment must have begun before the
  job ended (``AFTER_THE_END``): one that began after it is refused, 409 with
  ``job_ended`` (the job's end), and nothing is kept, so a page that went on
  recording a finished job adds nothing.
  A printer's recordings past their budget are forgotten, the oldest first, and
  named in the answer's ``forgotten``.
- ``GET /photos/recordings`` lists what is kept, newest first; ``site`` and ``job``
  narrow it. ``GET /photos/recordings/file?path=`` serves one, to this machine
  alone as every route is, by a path the list gave and no other.
- ``DELETE /photos/recordings/{path}`` forgets one, and ``DELETE
  /photos/recordings`` every one.

It stays on this machine; nothing is sent anywhere. The recordings are a surface,
``recordings``, as the pictures are, and said changed as one is kept or forgotten.
A recording never enters the pictures' list, which keeps still pictures alone, so
nothing that reads a picture opens one.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from .. import jobs, surfaces
from ..evidence.recordings import LONGEST
from ..picture_root import picture_root
from ..stamped import claim, stamp

router = APIRouter(tags=["photos"])

CAPTURES = "captures"
# Bytes one segment may be: the longest at the page's bitrate (1 Mbit/s) is about 52 MB.
RECORDING_MAX = 64 * 1024 * 1024
# Seconds after a job's end a segment may still say it began: its start is reckoned as
# its arrival less its length, which an upload's own time makes a little late.
AFTER_THE_END = 10.0
EBML_MAGIC = b"\x1a\x45\xdf\xa3"  # WebM, as Matroska begins
TYPES = {".webm": "video/webm", ".mp4": "video/mp4"}
NO_STORE = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


def _suffix_by_bytes(data: bytes) -> Optional[str]:
    """The suffix a recording's first bytes say it should have; None for anything else."""
    if data.startswith(EBML_MAGIC):
        return ".webm"
    if data[4:8] == b"ftyp":
        return ".mp4"
    return None


async def _recording_body(request: Request) -> bytes:
    """The segment the request carries, read no further than the limit."""
    too_large = HTTPException(
        status_code=413, detail=f"larger than {RECORDING_MAX // (1024 * 1024)} MB"
    )
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > RECORDING_MAX:
        raise too_large
    chunks: List[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > RECORDING_MAX:
            raise too_large
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=422, detail="an empty recording")
    return data


def _job_or_404(job_id: str) -> jobs.Job:
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"no job {job_id} is kept here")
    return job


def _subjects(site: str, job: jobs.Job) -> List[str]:
    """What the job's machine is filed under in the site: its node, else its port."""
    return [f"{site}:{job.machine.path or job.machine.port}"]


def entry(site: str, record: dict) -> dict:
    """A kept recording as the list and the surface give it."""
    return {
        "path": record["id"],
        "media": record.get("media", "video"),
        "source": {"site": site, "kind": "camera", "name": record["camera"]},
        "job": record.get("job"),
        "started_at": record["started_at"],
        "seconds": record["seconds"],
        "size": record["size"],
        "type": record["type"],
        "kept_by": "apothecary",
    }


def list_recordings(site: Optional[str] = None, job: Optional[str] = None) -> List[dict]:
    from ..evidence import log
    from ..evidence import recordings as evidence

    found: List[dict] = []
    for space in [site] if site else log.spaces():
        try:
            kept = evidence.kept(space)
        except ValueError:  # not a space's name
            continue
        found.extend(entry(space, r) for r in kept if job is None or r.get("job") == job)
    found.sort(key=lambda e: e["started_at"], reverse=True)
    return found


@router.post("/photos/recordings", status_code=201)
def keep_recording(
    data: bytes = Depends(_recording_body),
    site: str = Query(..., min_length=1, max_length=64),
    camera: str = Query(..., pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$"),
    job: str = Query(..., min_length=1, max_length=120),
    seconds: float = Query(..., gt=0, le=LONGEST),
):
    """Keep one segment of a camera's recording of a job: under captures/, named for
    when it started (``seconds`` before it arrived) and for its camera, and recorded
    with the job. Video alone, by its first bytes; a camera that is not the site's or
    a job this server does not keep is refused before anything is kept."""
    from ..evidence import recordings as evidence
    from .pictures import kept_folder  # the folder rule is the pictures'
    from .views import camera_or_404

    suffix = _suffix_by_bytes(data)
    if suffix is None:
        raise HTTPException(
            status_code=415, detail="not a recording (WebM or MP4, judged by its first bytes)"
        )
    camera_or_404(site, camera)
    kept_job = _job_or_404(job)
    if kept_job.site is not None and kept_job.site != site:
        raise HTTPException(
            status_code=422, detail=f"job {job} ran in {kept_job.site}, not in {site}"
        )
    started = datetime.now(timezone.utc) - timedelta(seconds=seconds)
    ended = kept_job.finished_at
    if ended is not None and ended.tzinfo is None:
        ended = ended.replace(tzinfo=timezone.utc)
    if ended is not None and started > ended + timedelta(seconds=AFTER_THE_END):
        # `job_ended` tells this refusal from the folder's own 409: the page ends a
        # recording on this one alone.
        return JSONResponse(
            status_code=409,
            content={
                "detail": (
                    f"job {job} ended at {ended.isoformat(timespec='seconds')}, before "
                    "this segment began: a job is recorded while it runs"
                ),
                "job_ended": ended.isoformat(),
            },
        )
    root = picture_root()
    path = claim(kept_folder(root / CAPTURES), f"{stamp(started)}-{site}--{camera}", suffix)
    path.write_bytes(data)
    relative = path.relative_to(root).as_posix()
    record = evidence.keep(
        site,
        camera,
        relative,
        len(data),
        TYPES[suffix],
        kept_job.id,
        _subjects(site, kept_job),
        started,
        seconds,
    )
    answer = entry(site, record)
    surfaces.changed(RECORDINGS, key=relative, body={"kept": answer})
    answer["forgotten"] = _over_budget(root, site, record["subjects"])
    return answer


def _forget(root: Path, site: str, path: str, why: str) -> None:
    from ..evidence import recordings as evidence

    try:
        (root / path).unlink()
    except FileNotFoundError:
        pass  # forgotten already, by a person or another purge
    evidence.forgotten(site, path, why)


def _over_budget(root: Path, site: str, subjects: List[str]) -> List[str]:
    from ..evidence import recordings as evidence

    gone: List[str] = []
    for subject in subjects:
        for record in evidence.over_budget(site, subject):
            _forget(root, site, record["id"], f"over {subject}'s budget")
            gone.append(record["id"])
    if gone:
        surfaces.changed(RECORDINGS, body={"forgotten": gone})
    return gone


@router.get("/photos/recordings")
def recordings(
    site: Optional[str] = Query(None, max_length=64),
    job: Optional[str] = Query(None, max_length=120),
) -> List[dict]:
    """The recordings kept, newest first: every site's, or ``site``'s, of ``job``."""
    return list_recordings(site, job)


def _kept_recording(given: str):
    """The space, record and file of a kept recording by the path the list gave, or 404.
    Only a regular file directly under captures/ that the log keeps as a recording."""
    from ..evidence import recordings as evidence

    parts = given.replace("\\", "/").split("/")
    found = evidence.find(given) if len(parts) == 2 and parts[0] == CAPTURES else None
    if found is None or parts[1].startswith("."):
        raise HTTPException(status_code=404, detail="no such recording")
    path = picture_root() / CAPTURES / parts[1]
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        raise HTTPException(status_code=404, detail="no such recording")
    return found[0], found[1], path


@router.get("/photos/recordings/file")
def recording_file(path: str = Query(..., min_length=1, max_length=400)):
    """One kept recording's bytes, by the path the list gave. Never cached. A ``HEAD``
    answers its type and length alone, as a renderer asks before it fetches."""
    from fastapi.responses import FileResponse

    _site, record, file = _kept_recording(path)
    return FileResponse(file, media_type=record["type"], headers=NO_STORE)


# HEAD is the GET's own answer, headers alone (a FileResponse sends no body to a HEAD); a
# route of its own, and out of the schema, so the GET's operation is listed once.
@router.head("/photos/recordings/file", include_in_schema=False)
def recording_file_head(path: str = Query(..., min_length=1, max_length=400)):
    return recording_file(path)


@router.delete("/photos/recordings")
def forget_recordings():
    """Forget every recording kept here."""
    root = picture_root()
    gone = []
    for each in list_recordings():
        _forget(root, each["source"]["site"], each["path"], "forgotten by a person")
        gone.append(each["path"])
    if gone:
        surfaces.changed(RECORDINGS, body={"forgotten": gone})
    return {"forgotten": gone}


@router.delete("/photos/recordings/{path:path}")
def forget_recording(path: str):
    """Forget one recording."""
    site, record, _file = _kept_recording(path)
    _forget(picture_root(), site, record["id"], "forgotten by a person")
    surfaces.changed(RECORDINGS, key=record["id"], body={"forgotten": [record["id"]]})
    return {"forgotten": record["id"]}


# The recordings, as a surface (apothecary/surfaces.py): listed as GET /photos/recordings
# lists them, and said changed as one is kept or forgotten here.
RECORDINGS = "recordings"

surfaces.register(
    surfaces.Surface(
        name=RECORDINGS,
        frame="none",
        about="a camera's recordings during a job, newest first: each segment's job, camera, "
        "start and length; kept and forgotten",
        snapshot=lambda words: {"recordings": list_recordings(words.get("site"), words.get("job"))},
        takes=("site", "job"),
        tells=True,
        owner=__name__,
    )
)
