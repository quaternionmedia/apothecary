"""A slice: a part or a made piece, its G-code for a printer, kept where the Print card keeps a file.

**What is sliced** is a ``Target``: a registered part (by its name), or a node
of a site -- a part standing there, or a piece made from a picture -- which
the site layer answers (``TARGETS``, filled by apothecary/api.py; this module
imports nothing from the site layer). A part's STL is its own build
(``build_stl``, as ``/parts/{name}/stl/generate`` builds it); a piece's is its
node's render (as ``/sites/{name}/nodes/{path}/stl`` renders it).

**The printer** is a part that keeps a slicer profile (``profiles.py``): the
one a port's pin stands under, or a site's printer node, both answered by the
site layer (``PRINTERS``), or named by its part.

**A slice** chooses its module (``modules.chosen_id``), resolves its values
(``SlicerModule.settings``: the part's declared print settings, the printer's
profile filling the rest -- before anything is built, so a refusal costs
nothing), builds the STL, runs the module's steps in a folder of the slice's
own under the state folder, and reads what the slicer wrote.

**Where it is kept, and how long.** The G-code goes where the Print card's file
box keeps a file (``firmware/devices.save_print_file``: the state folder's
``prints/``, checked as an upload is), so Print follows Slice: the kept file is
in the Print card's list at once. Its slice record -- what was sliced, for
which printer, with which slicer, each value and where it came from, the
slicer's estimate, its errors and warnings, where the moves reach -- is the
state folder's ``slices/<file id>.json``, beside the file and kept as long as
the file is: a record whose file the Print card has forgotten is forgotten on
the next read. The slice's own folder is removed when it ends, whatever
happened (OrcaSlicer's whole configuration is in the G-code it wrote).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Protocol

from .. import preview
from ..firmware import devices
from ..meshes import MeshError, read_stl
from ..models.measures import MeasurePlan
from ..state_folder import private_folder, state_dir, write_whole
from . import (
    compose,
    filaments,
    first_layer_ladder,
    first_layer_offset,
    nozzle,
    parking,
    print_area,
    tuning,
)
from .models import Bounds, Estimate, Made, Setting, SlicedFor, SliceRecord, SlicerMessage
from .modules import Log, NotInstalled, SlicerError, chosen_id, get_module
from .profiles import Declared, PrinterProfile, load_part, load_profile, printers

FILE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,119}$")


class Runner(Protocol):
    """Where a slice runs: a task's (``firmware.tasks.Running``) or the CLI's
    (``Here``). ``run`` logs each line a process prints, and hands it to ``hear``."""

    def log(self, line: str) -> None: ...

    def run(
        self,
        argv: List[str],
        env: Optional[dict] = None,
        cwd: Optional[str] = None,
        hear: Optional[Callable[[str], None]] = None,
    ) -> int: ...


class Here:
    """A slice run in this process, as the CLI runs one: each line to ``log``."""

    def __init__(self, log: Log):
        self.log = log

    def run(self, argv, env=None, cwd=None, hear=None) -> int:
        from ..firmware.tasks import stream

        said = []

        def both(line: str) -> None:
            if said and hear is not None:  # the first line is the command, which stream logs
                hear(line)
            said.append(line)
            self.log(line)

        return stream(argv, both, env=env, cwd=cwd)


class SliceFailed(SlicerError):
    """A slice that ran and failed: what the slicer said, and the values it was given."""

    def __init__(self, message: str, messages: List[SlicerMessage], settings: List[Setting]):
        super().__init__(message)
        self.messages = messages
        self.settings = settings


@dataclass
class Target:
    """What is sliced: what it is, what it declares, and how its STL is had."""

    made: Made
    declared: Declared
    stl: Callable[[Log], bytes]  # its STL's bytes, built if need be
    plan: Optional[MeasurePlan] = None  # what a person reads of it printed, where it says


@dataclass
class Printer:
    """The printer a slice is for: where it stands, and the profile its part keeps."""

    at: SlicedFor
    profile: PrinterProfile


# The site layer answers these (apothecary/api.py registers each); the first
# answer wins. A target: a node of a site, by its path. A printer: the printer a
# port's pin stands under (port), or a site's printer node (site, path).
TARGETS: List[Callable[[str, str], Optional[Target]]] = []
PRINTERS: List[Callable[[Optional[str], Optional[str], Optional[str]], Optional[SlicedFor]]] = []


# --- what is sliced, and for which printer ---------------------------------------------



def _a_share_as_sliced(profiled, sliced) -> Optional[str]:
    """The number a slice's G-code holds for a setting its profile gives as a share.

    A profile may give a speed as "35%", a share of another setting, where the slicer's
    G-code says the speed it came to. The number is the one a lever steps, so it is the
    one kept. None where the profile gave no share, or the G-code gives one too."""
    if not isinstance(profiled, str) or not profiled.strip().endswith("%"):
        return None
    if isinstance(sliced, list):
        sliced = sliced[0] if sliced else None
    if sliced is None:
        return None
    text = str(sliced).strip()
    try:
        float(text)
    except ValueError:
        return None
    return text


def part_target(
    name: str,
    site: Optional[str] = None,
    path: Optional[str] = None,
    variant: Optional[str] = None,
) -> Target:
    """A registered part, built at its defaults as its own STL is; or, named by
    ``variant``, one of its variants from the variant cache, as a page drew it
    (SlicerError when the cache does not have it)."""
    part = load_part(name)
    if variant is not None:
        return _variant_target(part, name, site, path, variant)

    def stl(log: Log) -> bytes:
        from ..projects.parts.stl_renderer import build_stl

        result = build_stl(part)
        if not result.success or result.stl_path is None:
            raise SlicerError(f"the part {name}'s STL could not be built: {result.error_message}")
        log(f"STL: {result.stl_path}" + (" (up to date)" if result.skipped == "fresh" else ""))
        return Path(result.stl_path).read_bytes()

    return Target(
        made=Made(kind="part", name=name, site=site, path=path),
        declared=Declared.of(getattr(part, "print_settings", None), f"part {name}"),
        stl=stl,
        plan=part.measures(),
    )


def _variant_target(part, name: str, site, path, key: str) -> Target:
    from ..projects.parts.variants import KEY_PATTERN, read_variant, variant_paths

    record = read_variant(part, key) if KEY_PATTERN.match(key) else None
    if record is None:
        raise SlicerError(
            f"no variant {key!r} of the part {name} is cached: Apply it again, then slice"
        )
    found, _ = variant_paths(part, key)

    def stl(log: Log) -> bytes:
        try:
            data = found.read_bytes()
        except OSError:
            raise SlicerError(
                f"the variant {key} of {name} was let go of: Apply it again"
            ) from None
        log(f"STL: the variant {key} of {name}, from the variant cache")
        return data

    return Target(
        made=Made(
            kind="part",
            name=name,
            site=site,
            path=path,
            variant=key,
            params=dict(record.get("params") or {}),
            draft=record.get("draft"),
        ),
        declared=Declared.of(getattr(part, "print_settings", None), f"part {name}"),
        stl=stl,
        plan=part.measures(dict(record.get("params") or {})),
    )


def printer_named(part_name: Optional[str] = None) -> Printer:
    """A printer by its part's name; with none named, the one part that keeps a
    profile, when there is one."""
    if not part_name:
        found = printers()
        if len(found) != 1:
            raise SlicerError(
                "name the printer: "
                + (", ".join(found) if found else "no part keeps a slicer profile")
            )
        part_name = found[0]
    return Printer(at=SlicedFor(part=part_name, name=part_name), profile=load_profile(part_name))


def resolve(
    part: str,
    port: Optional[str] = None,
    site: Optional[str] = None,
    printer: Optional[str] = None,
    variant: Optional[str] = None,
) -> tuple[Target, Printer]:
    """What ``part`` names, and the printer: the one ``port``'s pin stands under,
    else ``site``'s printer node at ``printer`` -- with none named, the site's one
    printer that keeps a profile -- else the printer part ``printer``. In a
    printer's site, ``part`` is a node's path there first (a part standing in it,
    or a piece made from a picture), else a registered part's name. ``variant``
    is a cached variant of that part, which is what is sliced: the variant a
    page draws (a piece has none)."""
    at: Optional[SlicedFor] = None
    if port or site:
        for answer in PRINTERS:
            at = answer(port, site, printer)
            if at is not None:
                break
        if at is None:
            where = f"the port {port}" if port else (f"{printer} in {site}" if printer else site)
            raise SlicerError(f"{where}: no printer that keeps a slicer profile")
        chosen = Printer(at=at, profile=load_profile(at.part))
    else:
        chosen = printer_named(printer)
    target = None
    if chosen.at.site:
        for answer in TARGETS:
            target = answer(chosen.at.site, part)
            if target is not None:
                break
    if target is None:
        try:
            target = part_target(part)
        except SlicerError:
            if not chosen.at.site:
                raise
            raise SlicerError(
                f"{part!r} is no part or piece of {chosen.at.site}, and no part's name"
            ) from None
    if variant is not None:
        if target.made.kind != "part":
            raise SlicerError(
                f"{target.made.name} is a piece made from a picture: it has no variants to slice"
            )
        target = part_target(target.made.name, target.made.site, target.made.path, variant)
    return for_nozzle(target, chosen), chosen


def for_nozzle(target: Target, printer: Printer) -> Target:
    """``target`` as it is drawn for the nozzle fitted to ``printer``, where its part
    follows the nozzle (``BasePart.for_nozzle``, as the first-layer square does): built
    at the numbers and declaring the settings the part gives for that bore and the
    first layer the printer's slicer lays with it. ``target`` as it is for a piece, a
    variant a page drew, a part that follows no nozzle, or a printer whose nozzle and
    first layer are as the part ships with."""
    if target.made.kind != "part" or target.made.variant is not None:
        return target
    part = load_part(target.made.name)
    try:
        laid = nozzle.first_layer(printer.profile, printer.at.site, printer.at.path)
    except SlicerError:
        return target  # no slicer to ask, or a bore it has no machine for: the slice says so
    if laid["bore"] is None:
        return target
    given = part.for_nozzle(laid["bore"], laid["layer"])
    if given is None:
        return target
    params, settings = given
    own = getattr(part, "print_settings", None)
    if not params and own is not None and settings == own:
        return target
    name, bore = target.made.name, laid["bore"]

    def stl(log: Log) -> bytes:
        from ..projects.parts.stl_renderer import build_stl

        result = build_stl(part, params or None)
        if not result.success or result.stl_path is None:
            raise SlicerError(f"the part {name}'s STL could not be built: {result.error_message}")
        log(f"STL: {result.stl_path}, drawn for the {bore:g} mm nozzle fitted")
        return Path(result.stl_path).read_bytes()

    return Target(
        made=target.made.model_copy(update={"params": dict(params)}),
        declared=Declared.of(settings, f"part {name}, drawn for the {bore:g} mm nozzle fitted"),
        # The same shape at the same numbers is the STL the part has already.
        stl=stl if params else target.stl,
        plan=part.measures(params or None),
    )


# --- one slice -------------------------------------------------------------------------


def slices_dir() -> Path:
    return state_dir() / "slices"


def _work_dir() -> Path:
    folder = private_folder(slices_dir() / "work")
    return Path(tempfile.mkdtemp(prefix=f"{uuid.uuid4().hex[:8]}.", dir=folder))


def model_size(stl: bytes) -> Optional[List[float]]:
    """The size of the model in ``stl``, x, y, z in mm, rounded to a thousandth; None
    where it holds no mesh."""
    try:
        triangles = read_stl(stl)
    except MeshError:
        return None
    points = [point for triangle in triangles for point in triangle]
    if not points:
        return None
    return [round(max(p[i] for p in points) - min(p[i] for p in points), 3) for i in range(3)]


def asked_levelling(target: Target, levelling: Optional[str]) -> tuple:
    """The levelling a slice of ``target`` asks, and who asks it: the slice's own (the
    Print window's row), else what the part declares, else none (the printer's own)."""
    if levelling is not None:
        return levelling, "this slice"
    declared = target.declared.values.get("levelling")
    if declared is not None:
        return declared, f"{target.declared.by}, which declares it,"
    return None, "this slice"


def first_layer(target: Target, profile: PrinterProfile) -> dict:
    """What a slice of ``target`` levels and holds with where it asks neither (the
    Print window's rows left at their first choice): what the part declares, else
    the printer profile's -- its start's levelling piece, or homing alone; its
    adhesion is the slicer profile's own, which this does not read. ``by`` says
    whose each is: ``part`` or ``printer``."""
    declared = target.declared.values
    if declared.get("levelling") is not None:
        levelling = {"value": declared["levelling"], "by": "part"}
    else:
        named = [m for m in profile.start.modules if m in compose.LEVELLING]
        levelling = {"value": named[-1] if named else "home", "by": "printer"}
    held = {k: declared[k] for k in ("brim_width", "raft_layers") if declared.get(k) is not None}
    return {"levelling": levelling, "adhesion": {"by": "part" if held else "printer", **held}}


def slice_into(
    target: Target,
    printer: Printer,
    runner: Runner,
    slicer: Optional[str] = None,
    levelling: Optional[str] = None,
    adhesion: Optional[str] = None,
) -> SliceRecord:
    """Slice ``target`` for ``printer`` with the module chosen, keep the G-code
    where the Print card keeps a file, and record the slice beside it. ``levelling``
    is the start's levelling this slice asks over the profile's (compose.levelled),
    ``adhesion`` how its first layer holds over what the part declares
    (Declared.adhered)."""
    module = get_module(chosen_id(slicer, printer.profile))
    status = module.status()
    if not status.ok:
        raise NotInstalled(f"{module.label}: " + "; ".join(status.problems))
    for note in status.notes:
        runner.log(note)
    runner.log(
        f"Slicing {target.made.kind} {target.made.name} for {printer.at.name} "
        f"({printer.profile.file}) with {module.label} {status.tool.version}"
    )
    # The settings the printer's tuning holds, fed back from pieces it made, over its profile.
    # The filament loaded on the printer, where its profile chooses one, then the
    # settings its tuning holds for that filament, fed back from pieces it made.
    # The slicer's machine for the nozzle fitted to the printer, where that is not the
    # profile's own, before the filament, whose choices are that machine's.
    profile = nozzle.applied(printer.profile, printer.at.site, printer.at.path, module.id)
    profile = filaments.chosen(profile, printer.at.site, printer.at.path, module.id)
    profile = tuning.applied(profile, printer.at.site, printer.at.path, module.id)
    # The first-layer offset kept for the printer, where its profile's start names it.
    profile = first_layer_offset.applied(profile, printer.at.site, printer.at.path, module.id)
    # The plate kept for the printer, front-left to back-right, as its print area.
    profile = print_area.applied(profile, printer.at.site, printer.at.path, module.id)
    # Its end parked for the camera, where its profile's start names parking.
    profile = parking.applied(profile, printer.at.site, printer.at.path, module.id)
    profile = compose.levelled(profile, *asked_levelling(target, levelling))
    declared = target.declared.adhered(adhesion)
    resolved = module.settings(profile, declared, port=printer.at.port)
    if target.declared.note:
        resolved.settings.insert(
            0,
            Setting(
                name="print settings",
                value="none declared",
                origin="printer",
                source=target.declared.by,
                note=target.declared.note,
            ),
        )
    for setting in resolved.settings:
        runner.log(f"  {setting.name} = {setting.value!r}  [{setting.origin}: {setting.source}]")
    stl = target.stl(runner.log)
    size = model_size(stl)
    stl_sha256 = hashlib.sha256(stl).hexdigest()
    work = _work_dir()
    try:
        model = work / "model.stl"
        model.write_bytes(stl)
        plan = module.slice(model, resolved, work)
        said: List[str] = []  # what the slicer printed: its errors and warnings are read from it
        cwd = str(plan.cwd) if plan.cwd else None
        code = 0
        for argv in plan.steps:
            code = runner.run(argv, plan.env, cwd, hear=said.append)
            if code != 0:
                break
        output = module.result(work, said)
        messages = [SlicerMessage(**m) for m in output.messages]
        if code != 0 or output.gcode is None:
            errors = "; ".join(m.text for m in messages if m.level == "error")
            what = f"failed (exit {code})" if code != 0 else "wrote no G-code"
            raise SliceFailed(
                f"{module.label} {what}" + (f": {errors}" if errors else ""),
                messages,
                resolved.settings,
            )
        for setting in resolved.settings:
            # A value the profiles leave out is the slicer's own: as its G-code says it.
            if setting.value is None and setting.name in output.config:
                setting.value = output.config[setting.name]
                setting.source = f"{module.label} {status.tool.version}'s own, as its G-code's configuration says"
            elif (as_sliced := _a_share_as_sliced(setting.value, output.config.get(setting.name))) is not None:
                setting.note = (
                    f"the profile says {setting.value}; the slice's G-code says "
                    f"{as_sliced}, which is the value kept"
                )
                setting.value = as_sliced
        data = output.gcode.read_bytes()
        # A first-layer ladder: the nozzle set lower strip by strip, and what each strip
        # is said with the slice's values.
        if target.made.kind == "part" and target.made.name == first_layer_ladder.PART:
            try:
                laddered = first_layer_ladder.stepped(data.decode("utf-8"))
            except first_layer_ladder.LadderError as exc:
                raise SliceFailed(f"the ladder: {exc}", messages, resolved.settings) from exc
            data = laddered.text.encode("utf-8")
            for line in laddered.said:
                runner.log(f"  {line}")
            resolved.settings.append(
                Setting(
                    name="ladder",
                    value=[first_layer_ladder.offset_said(off) for off, _, _ in laddered.strips],
                    origin="apothecary",
                    source="apothecary/slicer/first_layer_ladder.py: the strips, left to right",
                    note="the strip pressed flat into one sheet names the first-layer offset "
                    "to keep in the first layer row",
                )
            )
        # Parked for the camera every so many layers, as kept for the printer.
        parks = parking.every_layers(printer.at.site, printer.at.path, profile)
        if parks is not None:
            text, did = parking.parked(data.decode("utf-8"), *parks)
            data = text.encode("utf-8")
            runner.log(
                f"Parked for the camera {did.parks} times, at layers "
                f"{', '.join(map(str, did.layers)) or 'none'}: about {did.seconds:g} s more"
            )
            for why in did.skipped:
                runner.log(f"  not parked at {why}")
            resolved.settings.append(
                Setting(
                    name="parking",
                    value=f"every {parks[0].every} layers",
                    origin="printer",
                    source=f"{parking.PIECE}: {printer.at.name}'s parking",
                    note=parking.words(*parks)
                    + f"; {did.parks} parks, about {did.seconds:g} s more",
                )
            )
        kept = devices.save_print_file(f"{target.made.name}.gcode", data, machine="printer")
        runner.log(f"Kept {kept.name} ({kept.lines} lines) for the Print card: {kept.id}")
        for problem in kept.problems:
            runner.log(f"  the Print card would refuse it: {problem}")
        record = SliceRecord(
            file_id=kept.id,
            name=kept.name,
            at=datetime.now(timezone.utc),
            slicer=module.id,
            slicer_label=module.label,
            slicer_version=status.tool.version,
            made=target.made,
            printer=printer.at,
            size=size,
            stl_sha256=stl_sha256,
            plan=target.plan,
            settings=resolved.settings,
            estimate=Estimate(**output.estimate) if output.estimate else None,
            messages=messages,
            bounds=gcode_bounds(output.gcode),
            lines=kept.lines,
            problems=kept.problems,
        )
        _write_record(record)
        if record.estimate and record.estimate.time:
            runner.log(
                f"{module.label} estimates {record.estimate.time}, "
                f"{record.estimate.filament_g or '?'} g of filament"
            )
        return record
    finally:
        shutil.rmtree(work, ignore_errors=True)


# --- the records ---------------------------------------------------------------------


def _write_record(record: SliceRecord) -> None:
    write_whole(slices_dir() / f"{record.file_id}.json", record.model_dump_json(indent=2))


def get_record(file_id: str) -> Optional[SliceRecord]:
    """The slice that made the kept file ``file_id``, while the file is kept."""
    if not FILE_ID_RE.match(file_id or ""):
        return None
    path = slices_dir() / f"{file_id}.json"
    if devices.print_file(file_id) is None:
        # The Print card forgot the file: the slice goes with it. G-code still in the
        # folder that is no kept file's keeps its slice's record.
        if not devices.holds_print_file(file_id):
            path.unlink(missing_ok=True)
        return None
    try:
        return SliceRecord(**json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return None


def records() -> List[SliceRecord]:
    """Every slice whose file is still kept, newest first."""
    folder = slices_dir()
    found = []
    if folder.is_dir():
        for path in folder.glob("*.json"):
            record = get_record(path.stem)
            if record is not None:
                found.append(record)
    return sorted(found, key=lambda r: r.at, reverse=True)


# --- where the moves reach ------------------------------------------------------------


def gcode_bounds(path: Path) -> Optional[Bounds]:
    """Where the extruding moves reach (both ends of each), in the printer's own
    coordinates, as the preview's interpreter reads them. None for a file that extrudes
    nothing."""
    try:
        handle = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return None
    with handle:
        box = preview.reach(handle, preview.ADDITIVE)
    return Bounds(min=box.min, max=box.max) if box is not None else None


# --- answers kept for a task -----------------------------------------------------------

ANSWERS_KEPT = 50
_ANSWERS: Dict[str, dict] = {}


def remember(task_id: str, answer: dict) -> None:
    _ANSWERS[task_id] = answer
    while len(_ANSWERS) > ANSWERS_KEPT:
        _ANSWERS.pop(next(iter(_ANSWERS)))


def answer_of(task_id: str) -> Optional[dict]:
    return _ANSWERS.get(task_id)
