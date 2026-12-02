"""The photo workflow from the browser: the pictures on this machine, a
picture a camera just took, and many pictures gathered.

`POST /photos` in `api.py` already looks at one picture on disk and builds
an arrangement from it; `apothecary photo gather` does the rest from the
command line. These routes give the world's page the same, and no more:

- ``GET /photos/pictures`` lists the pictures in the one folder pictures are
  read from (`APOTHECARY_PICTURE_ROOT`, see `apothecary/picture_root.py`) and
  its two sub-folders the browser fills: ``captures/``, where a camera's
  frames are kept, and ``uploads/``, where the pictures a person added from
  the browser are kept. Nothing outside that folder is ever listed or read.
- ``POST /photos/pictures?name=…`` keeps a picture the browser sends, after
  checking it is a picture by its first bytes and not by its name: a frame
  from a camera under ``captures/`` (named by the moment, and a camera part's
  by its camera too, which the listing reads back as ``camera``), or, with
  ``kept=upload``, a file a person chose under ``uploads/`` (named as the
  person named it). It stays on this machine; nothing is sent anywhere. With
  ``poll`` too, it is a frame the Workspace keeps with a printer's poll:
  recorded beside that poll (``apothecary/evidence/frames.py``), and never the
  camera's view.
- ``DELETE /photos/pictures/{path}`` forgets one kept picture and
  ``DELETE /photos/pictures`` forgets every kept picture: what the browser
  put under ``captures/`` and ``uploads/``, and only that. The folder's own
  pictures -- the ones a person named -- are never deleted from a page.
- ``POST /photos/gather`` takes in up to forty of those pictures at once,
  with what a person has already said in the same five sentences the
  answers file uses, and answers with the report, the groups, the questions
  worth asking, and -- when asked to -- the whole gathering built as one
  arrangement the world can open. A file that cannot be read is set aside
  with the reason, not a refusal of the rest.

A camera is a part standing in a site (``apothecary/vision/cameras.py``, its
routes ``apothecary/routes/cameras.py``). What a camera records during a job is
kept under ``captures/`` too, and listed by its own routes, never by these
(``apothecary/routes/recordings.py``).
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator

from .. import sites, surfaces
from ..gathering.looking import PICTURE_SUFFIXES
from ..picture_root import PictureRefused, picture_root, picture_within_root
from ..site_store import UnknownSiteError
from ..stamped import claim, stamp

router = APIRouter(tags=["photos"])

CAPTURES = "captures"
UPLOADS = "uploads"
# The folders the browser fills, and the only ones a page may empty.
KEPT = {"capture": CAPTURES, "upload": UPLOADS}
CAPTURE_MAX = 16 * 1024 * 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"


def _kept_as(path: Path, root: Path) -> Optional[str]:
    """``"capture"`` or ``"upload"`` for a picture the browser put here, else None."""
    if path.parent.parent != root:
        return None
    return next((kind for kind, folder in KEPT.items() if path.parent.name == folder), None)


# A frame a camera part took is named for the moment and for its camera:
# ``20261004T120000.123-garage--camera_1.png``, or ``…camera_1-2.png`` for a second
# frame in the same millisecond (``apothecary/stamped.py``). The name is how Pictures
# knows a picture's camera after the views that also say so are gone (a restart).
TAKEN_BY = re.compile(
    r"^\d{8}T\d{6}\.\d{3}-(?P<site>[A-Za-z0-9][A-Za-z0-9_-]*?)--(?P<camera>[A-Za-z0-9_]+)"
    r"(?:-\d+)?\.\w+$"
)


def _camera_of(path: Path, kept: Optional[str]) -> Optional[dict]:
    """The camera part a kept frame was taken by, by its name; None for any other picture."""
    taken = TAKEN_BY.match(path.name) if kept == "capture" else None
    return {"site": taken["site"], "name": taken["camera"]} if taken else None


def _taken(site: str, camera: str, path: Path) -> Optional[dict]:
    """Where a camera part stands as it keeps a frame, in the site's frame: its lens, its
    aim and its field of view, where its centre ray lands, and the frame's height for its
    width. None when the camera's site cannot be read."""
    from PIL import Image

    from ..vision import cameras

    try:
        stood = cameras.answer(cameras.record(site, camera), sites.store.get(site))
    except (cameras.CameraNotFound, UnknownSiteError):
        return None
    try:
        with Image.open(path) as picture:
            wide, tall = picture.size
        tallness = tall / wide if wide else 0.75
    except OSError:
        tallness = 0.75
    landing = stood["lands"]
    return {
        "at": stood["position"],
        "turn": stood["turn"],
        "tilt": stood["tilt"],
        "fov": stood["fov"],
        "lands": landing["point"] if landing else None,
        "tallness": round(tallness, 6),
    }


def _entry(path: Path, root: Path) -> dict:
    stat = path.stat()
    kept = _kept_as(path, root)
    return {
        "name": path.name,
        "path": path.relative_to(root).as_posix(),
        "size": stat.st_size,
        "taken_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
        "captured": kept == "capture",
        "kept": kept,
        "camera": _camera_of(path, kept),
    }


def _pictures_in(folder: Path) -> List[Path]:
    """The picture files directly in a folder: regular files, never a link elsewhere --
    and nothing at all from a folder that is itself a link elsewhere."""
    if folder.is_symlink() or not folder.is_dir():
        return []
    return [
        path
        for path in folder.iterdir()
        if path.is_file() and not path.is_symlink() and path.suffix.lower() in PICTURE_SUFFIXES
    ]


@router.get("/photos/pictures")
def list_pictures() -> List[dict]:
    """The pictures in the one folder, newest first: its own, its captures, its uploads."""
    root = picture_root()
    found: List[Path] = []
    for folder in (root, root / CAPTURES, root / UPLOADS):
        found.extend(_pictures_in(folder))
    found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return [_entry(p, root) for p in found]


def _suffix_by_bytes(data: bytes) -> Optional[str]:
    """The suffix a picture's first bytes say it should have; None for anything else."""
    head = data[:16]
    if head.startswith(PNG_MAGIC):
        return ".png"
    if head.startswith(JPEG_MAGIC):
        return ".jpg"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    if head.startswith(b"BM"):
        return ".bmp"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return ".tif"
    return None


def kept_folder(folder: Path) -> Path:
    """The folder, made, and the person's alone: what the browser sends is theirs.

    A folder that is a link elsewhere is not written into: what the browser
    keeps here is forgotten from here, and that must never reach past it."""
    if folder.is_symlink():
        raise HTTPException(
            status_code=409, detail=f"{folder.name}/ is a link elsewhere; nothing is kept there"
        )
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except (FileExistsError, NotADirectoryError):
        raise HTTPException(
            status_code=409,
            detail=(
                f"{folder.name} is a file in the picture folder, not a folder; "
                "nothing is kept there"
            ),
        ) from None
    try:
        os.chmod(folder, 0o700)
    except OSError:
        pass
    return folder


async def _picture_body(request: Request) -> bytes:
    """The picture the request carries, read no further than the limit: a body
    that says it is too large is refused before a byte of it is read, and one
    that grows past the limit is refused as it streams."""
    too_large = HTTPException(
        status_code=413, detail=f"larger than {CAPTURE_MAX // (1024 * 1024)} MB"
    )
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > CAPTURE_MAX:
        raise too_large
    chunks: List[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > CAPTURE_MAX:
            raise too_large
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=422, detail="an empty picture")
    return data


@router.post("/photos/pictures", status_code=201)
def keep_picture(
    data: bytes = Depends(_picture_body),
    name: str = Query("capture", min_length=1, max_length=120),
    kept: str = Query("capture", pattern="^(capture|upload)$"),
    site: Optional[str] = Query(None, max_length=64),
    host: Optional[str] = Query(None, max_length=400),
    camera: Optional[str] = Query(None, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$"),
    poll: Optional[str] = Query(None, pattern=r"^\d{8}T\d{6}\.\d{3}-[A-Za-z0-9_.-]{1,64}$"),
):
    """Keep a picture the browser sends: a camera's frame under captures/, named by the
    moment (and a camera part's by its site and name, ``TAKEN_BY``), or
    (``kept=upload``) a file a person chose under uploads/, named as they named it. A
    picture by its first bytes, whatever its name says.

    With ``site`` and ``host`` (``""`` is the floor), the picture is kept and pinned
    there as a view in one request, and the answer carries the view: nothing is
    found in it yet, since Find shapes is a step of its own. With ``site`` and
    ``camera`` -- a camera part of that site, Take picture -- it is kept and
    becomes that camera's view, lying where the camera looks (or nowhere, at a
    wall or the sky) and keeping how the camera stood. A host that cannot hold a
    view, or a camera that is not there, is refused before anything is kept.

    With ``site``, ``camera`` and ``poll`` -- the Workspace keeping a frame
    set with a printer's poll -- it is kept and named as Take picture names it,
    recorded as evidence beside that poll, and is not the camera's view. The
    printer's kept frames past its budget are forgotten, the oldest first, and
    named in the answer's ``forgotten``. A poll this server no longer holds is
    refused before anything is kept, and one let go of while the frame was written
    is refused as it is recorded, the frame taken away again.

    The body is read on the event loop; the write of up to 16 MB runs in the threadpool."""
    suffix = _suffix_by_bytes(data)
    if suffix is None:
        raise HTTPException(
            status_code=415,
            detail="not a picture (PNG, JPEG, GIF, WebP, BMP or TIFF, judged by its first bytes)",
        )
    if host is not None and camera is not None:
        raise HTTPException(
            status_code=422,
            detail="a camera's picture lies where the camera looks: give the camera, or a "
            "host, not both",
        )
    pinning = site is not None
    if poll is not None and (camera is None or not pinning or kept != "capture"):
        raise HTTPException(
            status_code=422, detail="a frame kept with a poll names its site and its camera"
        )
    if pinning != (host is not None or camera is not None):
        raise HTTPException(
            status_code=422,
            detail="to pin a picture as it is kept, give the site and a host, or the site "
            "and the camera that took it",
        )
    if pinning and camera is not None:
        from .views import camera_or_404

        camera_or_404(site, camera)
        if poll is not None:
            from ..evidence import frames as evidence_frames

            if not evidence_frames.holds(site, poll):
                raise _not_held(site, poll)
    elif pinning:
        from .views import check_host

        check_host(site, host)
    root = picture_root()
    # "--" is a camera part's mark in a frame's name (TAKEN_BY): no other picture has it.
    stem = re.sub(r"-{2,}", "-", re.sub(r"[^A-Za-z0-9_-]+", "_", Path(name).stem)).strip("_")[:60]
    if pinning and camera is not None and kept == "capture":
        stem = f"{site}--{camera}"
    # A name of its own, never another picture's: ``-2``, ``-3``… after it when taken.
    if kept == "upload":
        path = claim(kept_folder(root / UPLOADS), stem or "picture", suffix)
    else:
        at = datetime.now(timezone.utc)
        path = claim(kept_folder(root / CAPTURES), f"{stamp(at)}-{stem or 'capture'}", suffix)
    path.write_bytes(data)
    entry = _entry(path, root)
    from ..vision.views import store

    store().kept_again(entry["path"])
    surfaces.changed(PICTURES, key=entry["path"], body={"kept": entry})
    if poll is not None:
        try:
            entry["evidence"] = evidence_frames.keep(
                site, camera, entry["path"], entry["size"], poll, taken=_taken(site, camera, path)
            )
        except evidence_frames.NotHeld:
            path.unlink(missing_ok=True)  # let go of while the frame was written
            raise _not_held(site, poll) from None
        entry["forgotten"] = _over_budget(root, site, entry["evidence"]["subjects"])
        return entry
    if pinning:
        from .views import pin_picture, take_picture, view_answer_in

        try:
            view = (
                take_picture(site, camera, entry["path"])
                if camera is not None
                else pin_picture(site, host, entry["path"])
            )
            entry["view"] = view_answer_in(site, view)
        except (HTTPException, UnknownSiteError, PictureRefused) as refused:
            # Kept, and not pinned: the picture is the person's either way.
            entry["view"], entry["not_pinned"] = None, getattr(refused, "detail", str(refused))
    return entry


def _not_held(site: str, poll: str) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=f"poll {poll} is not one of {site}'s this server still holds: "
        "a frame is kept with a poll it has just answered",
    )


def _over_budget(root: Path, site: str, subjects: List[str]) -> List[str]:
    """The frames kept with polls that ``subjects``' budgets no longer hold, forgotten
    as Pictures forgets one: the file, then its views; each recorded as forgotten."""
    from ..evidence import frames as evidence_frames
    from ..vision.views import store

    gone: List[str] = []
    for subject in subjects:
        for record in evidence_frames.over_budget(site, subject):
            try:
                _kept_picture(root, record["id"]).unlink()
            except (HTTPException, FileNotFoundError):
                pass  # forgotten already, by a person or another purge
            store().forget_picture(record["id"])
            evidence_frames.forgotten(site, record["id"], f"over {subject}'s budget")
            gone.append(record["id"])
    return gone


# The sizes a picture is served at, along its longer edge: a row of Pictures, a mat, a large mat.
PICTURE_SIZES = (256, 512, 1024, 2048)
# No picture enters the browser's disk cache: reuse is in the page's memory only.
NO_STORE = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


@router.get("/photos/pictures/file")
def picture_file(
    path: str = Query(..., min_length=1, max_length=400),
    px: Optional[int] = Query(None, ge=1, le=100_000),
):
    """One picture from the folder, by the relative path the listing gave.

    With ``px``, no larger than the smallest of ``PICTURE_SIZES`` that holds it
    along its longer edge (the largest when none does), turned upright as the
    finder sees it: the pixels a mat or a card draws. A JPEG is decoded at a
    reduced size first, so a large photograph costs little. Never cached. A ``HEAD``
    answers its type and length alone, as a renderer asks before it fetches."""
    import mimetypes

    from fastapi.responses import FileResponse, Response

    from ..api import PICTURE_TYPES

    root = picture_root()
    asked = Path(path)
    settled = picture_within_root(asked if asked.is_absolute() else root / asked)
    guessed, _ = mimetypes.guess_type(settled.name)
    kind = guessed if guessed in PICTURE_TYPES else None
    if kind is None or not _is_a_picture(settled):
        # A file that is not a picture is not served, whatever folder it is in.
        raise HTTPException(status_code=415, detail=f"{settled.name} is not a picture")
    if px is None:
        return FileResponse(settled, media_type=kind, headers=NO_STORE)
    edge = next((size for size in PICTURE_SIZES if size >= px), PICTURE_SIZES[-1])
    body, kind = _smaller(settled, edge)
    return Response(content=body, media_type=kind, headers=NO_STORE)


# HEAD is the GET's own answer, headers alone; a route of its own, and out of the schema,
# so the GET's operation is listed once.
@router.head("/photos/pictures/file", include_in_schema=False)
def picture_file_head(
    path: str = Query(..., min_length=1, max_length=400),
    px: Optional[int] = Query(None, ge=1, le=100_000),
):
    return picture_file(path, px)


def _smaller(path: Path, edge: int):
    """The picture at most ``edge`` along its longer edge, upright: (bytes, media type)."""
    import io

    from PIL import Image, ImageOps

    with Image.open(path) as opened:
        jpeg = opened.format == "JPEG"
        if jpeg:
            opened.draft("RGB", (edge, edge))
        upright = ImageOps.exif_transpose(opened)
        upright.thumbnail((edge, edge))
        out = io.BytesIO()
        if jpeg:
            upright.convert("RGB").save(out, format="JPEG", quality=85)
            return out.getvalue(), "image/jpeg"
        if upright.mode not in ("RGB", "RGBA", "L", "LA"):
            upright = upright.convert("RGBA")
        upright.save(out, format="PNG")
        return out.getvalue(), "image/png"


def _is_a_picture(path: Path) -> bool:
    """Judged by its first bytes, not its name."""
    try:
        with path.open("rb") as f:
            return _suffix_by_bytes(f.read(16)) is not None
    except OSError:
        return False


def _kept_picture(root: Path, given: str) -> Path:
    """The kept picture ``given`` names -- ``captures/x.png``, ``uploads/y.jpg``, or a
    bare name under captures/ -- or 404. Only a regular file directly in one of the
    two folders the browser fills; the folder's own pictures are a person's."""
    parts = given.replace("\\", "/").split("/")
    if len(parts) == 1:
        parts = [CAPTURES, parts[0]]
    if len(parts) != 2 or parts[0] not in KEPT.values() or not parts[1] or parts[1].startswith("."):
        raise HTTPException(status_code=404, detail="no such kept picture")
    path = root / parts[0] / parts[1]
    if (
        path.parent.is_symlink()
        or path.is_symlink()
        or not path.is_file()
        or path.suffix.lower() not in PICTURE_SUFFIXES
    ):
        raise HTTPException(status_code=404, detail="no such kept picture")
    return path


@router.delete("/photos/pictures")
def forget_kept_pictures(kept: str = Query("all", pattern="^(all|capture|upload)$")):
    """Forget every picture the browser put here -- the captures, the uploads, or both.

    Never the folder's own pictures: those a person named, and only a person
    removes. A link inside the folders is left alone too; only regular files
    directly in them go."""
    from ..vision.views import store

    root = picture_root()
    folders = [KEPT[kept]] if kept != "all" else list(KEPT.values())
    forgotten: List[str] = []
    unpinned: List[str] = []
    for folder in folders:
        for path in _pictures_in(root / folder):
            try:
                path.unlink()
            except FileNotFoundError:
                continue  # gone since it was listed: another purge, or the person
            forgotten.append(f"{folder}/{path.name}")
            unpinned.extend(store().forget_picture(forgotten[-1]))
    if forgotten:
        surfaces.changed(PICTURES, body={"forgotten": forgotten})
    return {"forgotten": forgotten, "left": len(_pictures_in(root)), "unpinned": unpinned}


@router.delete("/photos/pictures/{path:path}")
def forget_picture(path: str):
    """Forget one kept picture (``captures/…`` or ``uploads/…``; a bare name is a capture).

    Only what the browser put here: the folder's own pictures are a person's.
    Its views are unpinned, every site's; pieces made from it stay, marked forgotten."""
    from ..vision.views import store

    root = picture_root()
    kept = _kept_picture(root, path)
    kept.unlink()
    forgotten = kept.relative_to(root).as_posix()
    surfaces.changed(PICTURES, key=forgotten, body={"forgotten": [forgotten]})
    return {"forgotten": forgotten, "unpinned": store().forget_picture(forgotten)}


# Every pair is compared, so the work grows as the square: forty pictures is 780 pairs.
GATHER_MOST = 40


class GatherRequest(BaseModel):
    pictures: List[str] = Field(..., min_length=2)
    finder: str = "plain"
    answers: str = ""  # the five sentences, as the answers file has them
    most: int = Field(8, ge=1, le=40)
    build: bool = False  # also build the whole gathering as one arrangement
    name: str = "gathering"

    @field_validator("name")
    @classmethod
    def _a_name(cls, value: str) -> str:
        """The rule POST /photos names an arrangement by: one rule, whichever route builds it."""
        from ..api import RESERVED_NAMES, SAFE_NAME

        if not SAFE_NAME.match(value):
            raise ValueError("a name is letters, digits, - and _, up to 64, starting alphanumeric")
        if value in RESERVED_NAMES:
            raise ValueError(f"{value!r} is the address of a route under /photos/")
        return value


@router.post("/photos/gather")
def gather_pictures(body: GatherRequest):
    """Which of these pictures are of the same thing, what to ask, and the arrangement."""
    from ..gathering import as_text, gather, whole_gathering
    from ..gathering.judgement import (
        CannotRead,
        PeopleDisagree,
        read_answers,
        unknown_names,
    )
    from ..gathering.looking import look_at_each, set_aside_unopened
    from ..gathering.questions import worth_asking
    from ..vision import build as build_arrangement
    from ..vision import get as get_finder
    from ..vision.shelf import shelf

    if len(body.pictures) > GATHER_MOST:
        raise HTTPException(
            status_code=422,
            detail=f"{len(body.pictures)} pictures at once is too many: every pair is "
            f"compared, so {GATHER_MOST} is the most. Gather them in smaller piles.",
        )
    root = picture_root()
    paths = []
    for rel in body.pictures:
        asked = Path(rel)
        paths.append(picture_within_root(asked if asked.is_absolute() else root / asked))
    try:
        finder = get_finder(body.finder)
    except KeyError:
        raise HTTPException(status_code=400, detail=f"no finder named {body.finder!r}") from None
    looked = look_at_each(finder, paths)
    clash = looked.clash()
    if clash:
        name, found = clash
        where = ", ".join(f.name for f in found)
        raise HTTPException(
            status_code=409, detail=f"two pictures are called {name!r} ({where}); rename one"
        )
    said = []
    if body.answers.strip():
        try:
            said = read_answers(body.answers, where="the answers")
        except (CannotRead, PeopleDisagree) as trouble:
            raise HTTPException(status_code=422, detail=str(trouble)) from None
    strangers = unknown_names(said, looked.names())
    if strangers:
        raise HTTPException(
            status_code=422,
            detail=f"you named picture(s) that are not here: {', '.join(strangers)}",
        )
    try:
        result = gather(looked.pictures, paths=looked.paths, answers=said)
    except PeopleDisagree as trouble:
        raise HTTPException(status_code=422, detail=str(trouble)) from None
    result = set_aside_unopened(result, looked, said)

    # Ranked once: the report, the questions and the count held back all read it.
    ranked = worth_asking(result, most=len(result.kinships) or 1)
    asked = ranked[: body.most]
    answer: dict = {
        "report": as_text(result, questions=ranked),
        "clusters": [c.model_dump() for c in result.clusters],
        "readings": [
            {k: (str(v) if isinstance(v, Path) else v) for k, v in r.model_dump().items()}
            for r in result.readings
        ],
        "set_aside": result.set_aside,
        "overruled": result.overruled,
        "questions": [
            {
                "left": q.left,
                "right": q.right,
                "settles": q.settles,
                "sentence": q.sentence(),
                "worth": q.worth(),
                "because": q.because,
                "against": q.against,
                "answers": [line[2:] for line in q.answer_lines()],
            }
            for q in asked
        ],
        "withheld": len(ranked) - len(asked),
        "site": None,
    }
    if body.build:
        by_name = {p.name: (p, path) for p, path in zip(looked.pictures, looked.paths, strict=True)}
        built = {
            r.picture: build_arrangement(by_name[r.picture][0], picture_path=by_name[r.picture][1])
            for r in result.readings
            if r.readable and r.picture in by_name
        }
        if not built:
            raise HTTPException(
                status_code=422, detail="nothing could be read from any of these pictures"
            )
        stock = shelf()
        if body.name in sites.store.names() and body.name not in stock:
            # The same rule as POST /photos: a gathering never covers over a
            # site that did not come from pictures (the garage, the universe).
            raise HTTPException(
                status_code=409,
                detail=f"{body.name!r} is already the name of an arrangement that did not "
                "come from a picture. Choose another name rather than covering it over.",
            )
        together = whole_gathering(result, built, name=body.name)
        stock.put(together)
        sites.store.add(
            together.site.name, stock.factory(together.site.name), stock.checker(together.site.name)
        )
        answer["site"] = together.site.name
    gathered = {"gathered": [r.picture for r in result.readings], "site": answer["site"]}
    surfaces.changed(PICTURES, body=gathered)
    return answer


# The pictures, as a surface (apothecary/surfaces.py): listed as GET /photos/pictures lists
# them, and said changed as one is kept or forgotten here and as a pile is gathered.
PICTURES = "pictures"

surfaces.register(
    surfaces.Surface(
        name=PICTURES,
        frame="none",
        about="the pictures in the picture root, newest first; kept, forgotten and gathered",
        snapshot=lambda words: {"pictures": list_pictures()},
        tells=True,
        owner=__name__,
    )
)


# A camera's recordings during a job are kept beside its frames, under the same rules for
# the folder; their routes are their own module's (apothecary/routes/recordings.py).
from .recordings import router as _recordings_router  # noqa: E402

router.include_router(_recordings_router)
