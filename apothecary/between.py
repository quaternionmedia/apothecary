"""What changed between a piece and the piece before it, read from what is kept.

A part is made, looked at, changed and made again. Whether the change helped is judged
at the machine, and what the change *was* is spread over five places: the two slices'
settings, the two kept files, the two jobs, the meshes their starts probed, and the
machine's tuning. ``between`` reads them together and says, for a piece and the one
before it:

- what each was and how it ended, and what was filed about it;
- the settings that differ, each with where its value came from;
- the kept files against each other, their comments left out: the same, or what
  differs by kind (temperatures, fan, the start, feed rates, plastic, layers);
- how long each stage of the job took, and the difference;
- what the start's order holds hot while it waits (the nozzle set past standby before
  the bed's wait or the probe), with the seconds the job's stages say it waited;
- the probed mesh of each, and how far it moved;
- what the tuning applied between the two slices, and a change proposed and not taken
  when the later one was sliced;
- findings: each a sentence, with what it rests on, the ordinary ones first;
- what is not kept, so cannot be said.

Nothing here judges better or worse: that is filed by the person who holds the piece.
It says what is so of the two, and what a difference between them cannot be put down
to. A cut is compared by its record's fields, its allowance and how its job ended.

Everything is computed when asked for, from the state folder. Nothing is stored.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

from pydantic import BaseModel, Field

from . import cabinet, jobs
from .cabinet import Drawer

SCHEMA = "part/between/1"
# Hotter than this, °C, a nozzle that waits loses plastic (slicer/compose.py's standby).
STANDBY_MOST = 170.0
# A stage's time is said to differ past this many seconds.
STAGE_SLACK_S = 15.0
# The most a mesh point moves between two probes of an unchanged bed before it is said.
MESH_SLACK_MM = 0.05

Basis = Literal["the settings", "the files", "the jobs", "the tuning", "the drawers"]


class PieceLine(BaseModel):
    """A piece in the comparison: which, how it ended, and what is filed about it."""

    id: str
    at: datetime
    said: str
    file_id: str
    outcome: Optional[str] = None
    reason: Optional[str] = None
    sent: Optional[int] = None
    total: Optional[int] = None
    stopped: Optional[str] = None  # where, in words
    filed: List[str] = Field(default_factory=list)  # each filing's line, the undone left out


class Difference(BaseModel):
    """One setting whose value differs, with where each value came from."""

    name: str
    before: Any = None
    after: Any = None
    origin_before: Optional[str] = None
    origin_after: Optional[str] = None
    source: Optional[str] = None  # the later value's


class FileKind(BaseModel):
    """What differs between the two files, of one kind."""

    kind: str
    before: str
    after: str


class Files(BaseModel):
    same: bool  # every command the same, in the same order
    lines_before: int
    lines_after: int
    differ: int = 0  # commands in one and not the other, counted both ways
    kinds: List[FileKind] = Field(default_factory=list)


class StageTime(BaseModel):
    stage: str
    before: Optional[float] = None  # seconds
    after: Optional[float] = None

    @property
    def longer(self) -> Optional[float]:
        if self.before is None or self.after is None:
            return None
        return self.after - self.before


class HotWait(BaseModel):
    """What a file's start holds hot while it waits, read from the order of its lines."""

    nozzle: float  # °C, as set before the wait
    through: List[str]  # "the bed's wait", "the probe"
    seconds: Optional[float] = None  # the job's stages for those waits, where kept


class MeshMove(BaseModel):
    range_before: Optional[float] = None
    range_after: Optional[float] = None
    moved_most: Optional[float] = None  # mm, the point that moved furthest
    middle_before: Optional[float] = None
    middle_after: Optional[float] = None


class Applied(BaseModel):
    setting: str
    before: Optional[float] = None
    after: float
    unit: str = ""
    at: datetime
    source: str  # the turn or look


class Finding(BaseModel):
    said: str
    basis: Basis


class Between(BaseModel):
    schema_: Literal["part/between/1"] = Field(SCHEMA, alias="schema")
    part: str
    after: PieceLine
    before: Optional[PieceLine] = None
    settings: List[Difference] = Field(default_factory=list)
    files: Optional[Files] = None
    stages: List[StageTime] = Field(default_factory=list)
    hot_before: Optional[HotWait] = None
    hot_after: Optional[HotWait] = None
    # What each printer said of its temperatures, by stage, where its job kept them.
    temps_before: Dict[str, dict] = Field(default_factory=dict)
    temps_after: Dict[str, dict] = Field(default_factory=dict)
    mesh: Optional[MeshMove] = None
    applied: List[Applied] = Field(default_factory=list)
    waiting: Optional[str] = None  # a change proposed and not taken, in words
    findings: List[Finding] = Field(default_factory=list)
    not_kept: List[str] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


# ---- the pieces ------------------------------------------------------------------------


def _line(drawer: Drawer) -> PieceLine:
    job = drawer.job
    return PieceLine(
        id=drawer.id,
        at=drawer.at,
        said=drawer.said(),
        file_id=drawer.file.file_id,
        outcome=job.outcome if job else None,
        reason=job.reason if job else None,
        sent=job.sent if job else None,
        total=job.total if job else None,
        stopped=job.stopped.said() if job and job.stopped else None,
        filed=[f"{f.id} {f.kind}: {f.said}" for f in drawer.filed if f.undone is None],
    )


def before_of(drawer: Drawer, found: Sequence[Drawer]) -> Optional[Drawer]:
    """The piece made before ``drawer``: the newest earlier drawer among ``found`` made
    the same way on the same machine."""
    earlier = [
        d
        for d in found
        if d.at < drawer.at
        and d.made == drawer.made
        and d.machine.kind == drawer.machine.kind
        and (d.machine.path or d.machine.name) == (drawer.machine.path or drawer.machine.name)
    ]
    return max(earlier, key=lambda d: d.at) if earlier else None


# ---- the settings ----------------------------------------------------------------------


def _leaves(value: Any, at: str = "") -> Dict[str, Any]:
    """A record's values by their dotted names, the lists whole."""
    if isinstance(value, dict):
        out: Dict[str, Any] = {}
        for key, inner in value.items():
            out.update(_leaves(inner, f"{at}.{key}" if at else str(key)))
        return out
    return {at: value}


# A cut record's fields that name the record and not the cut.
_NOT_THE_CUT = ("file_id", "at", "name", "lines", "messages", "problems", "sha256")


def settings_between(after: Drawer, before: Drawer) -> List[Difference]:
    """The settings that differ: a print's by name, as its slice recorded each with its
    origin and source; a cut's by its record's fields."""
    if after.slice is not None and before.slice is not None:
        was = {s.name: s for s in before.slice.settings}
        now = {s.name: s for s in after.slice.settings}
        out = []
        for name in [*was, *(n for n in now if n not in was)]:
            a, b = was.get(name), now.get(name)
            if a is not None and b is not None and a.value == b.value:
                continue
            out.append(
                Difference(
                    name=name,
                    before=a.value if a else None,
                    after=b.value if b else None,
                    origin_before=a.origin if a else None,
                    origin_after=b.origin if b else None,
                    source=b.source if b else None,
                )
            )
        return out
    if after.cut is not None and before.cut is not None:
        was = _leaves(before.cut.model_dump(mode="json"))
        now = _leaves(after.cut.model_dump(mode="json"))
        return [
            Difference(name=name, before=was.get(name), after=now.get(name))
            for name in sorted({*was, *now})
            if was.get(name) != now.get(name)
            and not any(name == skip or name.endswith(f".{skip}") for skip in _NOT_THE_CUT)
        ]
    return []


# ---- the files -------------------------------------------------------------------------

_LAYER = ";LAYER_CHANGE"
_WORD = re.compile(r"([A-Z])\s*(-?\d*\.?\d+)")
_TEMPS = ("M104", "M109", "M140", "M190")
_FAN = ("M106", "M107")


def _commands(text: str) -> List[str]:
    from .firmware.gcode import strip_gcode

    return [line for line in (strip_gcode(raw) for raw in text.splitlines()) if line]


def _code(line: str) -> str:
    return line.split(None, 1)[0].upper() if line.strip() else ""


def _words(line: str) -> Dict[str, float]:
    return {m.group(1): float(m.group(2)) for m in _WORD.finditer(line.upper().split(None, 1)[-1])}


class _Read(BaseModel):
    """One file, read for what a comparison says of it."""

    commands: List[str]
    layers: int
    start: List[str]  # the commands before the first layer, the temperatures among them
    temps: List[str]
    fan: List[str]
    feeds_first: Dict[str, int]  # the feed rates of the first layer's extruding moves
    plastic_first: float  # mm of filament the first layer's moves push
    plastic: float


def read_file(text: str) -> _Read:
    """A kept file read once: its commands, its layers, its start, and what its moves
    ask for. Feed rates are modal in G-code, so each extruding move is counted at the
    rate in force."""
    from .firmware.gcode import strip_gcode

    commands: List[str] = []
    start: List[str] = []
    temps: List[str] = []
    fan: List[str] = []
    feeds: Counter = Counter()
    layer, feed, first, total = 0, None, 0.0, 0.0
    relative = True
    last_e = 0.0
    for raw in text.splitlines():
        if raw.startswith(_LAYER):
            layer += 1
            continue
        line = strip_gcode(raw)
        if not line:
            continue
        commands.append(line)
        code = _code(line)
        if layer == 0:
            start.append(line)
        if code in _TEMPS:
            temps.append(line)
        elif code in _FAN:
            fan.append(line)
        elif code == "M83":
            relative = True
        elif code == "M82":
            relative = False
        elif code == "G92":
            last_e = _words(line).get("E", last_e)
        elif code in ("G0", "G1"):
            words = _words(line)
            if "F" in words:
                feed = words["F"]
            if "E" in words:
                pushed = words["E"] if relative else words["E"] - last_e
                last_e = words["E"]
                moves = any(axis in words for axis in "XY")
                if pushed > 0 and moves:
                    total += pushed
                    if layer == 1:
                        first += pushed
                        if feed is not None:
                            feeds[f"{feed:g}"] += 1
    return _Read(
        commands=commands,
        layers=layer,
        start=start,
        temps=temps,
        fan=fan,
        feeds_first=dict(feeds),
        plastic_first=round(first, 3),
        plastic=round(total, 3),
    )


def _feeds_said(feeds: Dict[str, int]) -> str:
    if not feeds:
        return "none"
    rates = sorted(feeds, key=lambda f: -feeds[f])
    return ", ".join(f"{float(r) / 60:g} mm/s ({feeds[r]} moves)" for r in rates[:4])


def files_between(after: _Read, before: _Read) -> Files:
    """The two files against each other, their comments left out."""
    same = after.commands == before.commands
    files = Files(same=same, lines_before=len(before.commands), lines_after=len(after.commands))
    if same:
        return files
    was, now = Counter(before.commands), Counter(after.commands)
    files.differ = sum(((was - now) + (now - was)).values())

    def others(read: _Read) -> List[str]:
        return [c for c in read.start if _code(c) not in _TEMPS]

    pairs: List[Tuple[str, str, str]] = [
        ("temperatures", "; ".join(before.temps) or "none", "; ".join(after.temps) or "none"),
        ("the fan", "; ".join(before.fan) or "none", "; ".join(after.fan) or "none"),
        ("the start", "\n".join(others(before)), "\n".join(others(after))),
        ("layers", str(before.layers), str(after.layers)),
        (
            "the first layer's feed rates",
            _feeds_said(before.feeds_first),
            _feeds_said(after.feeds_first),
        ),
        (
            "the first layer's plastic",
            f"{before.plastic_first:g} mm of filament",
            f"{after.plastic_first:g} mm of filament",
        ),
        ("plastic", f"{before.plastic:g} mm of filament", f"{after.plastic:g} mm of filament"),
    ]
    # The same commands in another order: said by the first place the two part.
    if not files.differ:
        at = next(
            i
            for i, (x, y) in enumerate(zip(before.commands, after.commands, strict=True))
            if x != y
        )
        files.kinds.append(
            FileKind(
                kind="the order of the start"
                if at < len(after.start)
                else "the order of its lines",
                before="; ".join(before.commands[at : at + 3]),
                after="; ".join(after.commands[at : at + 3]),
            )
        )
        return files
    for kind, a, b in pairs:
        if a == b:
            continue
        if kind in ("the start", "the fan", "temperatures"):
            # Said by how many lines differ: the lines themselves are the files'.
            a_lines, b_lines = (
                Counter(a.split("\n" if kind == "the start" else "; ")),
                Counter(b.split("\n" if kind == "the start" else "; ")),
            )
            only_a, only_b = (
                list((a_lines - b_lines).elements()),
                list((b_lines - a_lines).elements()),
            )
            if not only_a and not only_b:
                # The same lines in another order: said where the two first part.
                sep = "\n" if kind == "the start" else "; "
                was, now = a.split(sep), b.split(sep)
                at = next(i for i, (x, y) in enumerate(zip(was, now, strict=True)) if x != y)
                files.kinds.append(
                    FileKind(
                        kind=f"the order of {kind}",
                        before="; ".join(was[at : at + 3]),
                        after="; ".join(now[at : at + 3]),
                    )
                )
                continue
            a = "; ".join(only_a[:4]) or "nothing of its own"
            b = "; ".join(only_b[:4]) or "nothing of its own"
        files.kinds.append(FileKind(kind=kind, before=a, after=b))
    return files


def hot_wait(start: Sequence[str]) -> Optional[HotWait]:
    """What a start holds hot while it waits: the nozzle's temperature as last set
    before the bed's wait (M190) or a probe (G29), where that is past standby."""
    nozzle: Optional[float] = None
    hot: Optional[float] = None
    through: List[str] = []
    for line in start:
        code = _code(line)
        if code in ("M104", "M109"):
            nozzle = _words(line).get("S", nozzle)
        elif code in ("M190", "G29") and nozzle is not None and nozzle > STANDBY_MOST:
            what = "the bed's wait" if code == "M190" else "the probe"
            if what not in through:
                through.append(what)
            hot = nozzle
    return HotWait(nozzle=hot, through=through) if hot is not None and through else None


# ---- the jobs --------------------------------------------------------------------------


def stage_seconds(drawer: Drawer) -> Dict[str, float]:
    """How long each stage of the drawer's job took, in seconds, by its name, from the
    job as it is kept. A stage entered twice (heating, before and after a probe) is
    named apart: ``heating``, then ``heating (2)``."""
    if drawer.job is None:
        return {}
    job = jobs.get(drawer.job.id)
    stages = (job.detail or {}).get("stages") if job else None
    if not stages:
        return {}
    ends = [datetime.fromisoformat(s["from"]) for s in stages[1:]]
    if job.finished_at is not None:
        ends.append(job.finished_at)
    out: Dict[str, float] = {}
    seen: Counter = Counter()
    for stage, end in zip(stages, ends, strict=False):
        name = str(stage["stage"])
        seen[name] += 1
        key = name if seen[name] == 1 else f"{name} ({seen[name]})"
        out[key] = round((end - datetime.fromisoformat(stage["from"])).total_seconds(), 1)
    return out


def stage_temps(drawer: Drawer) -> Dict[str, dict]:
    """What the printer said of its temperatures in each stage of the drawer's job, by
    the stage's name as ``stage_seconds`` names it. Empty where the job kept none."""
    if drawer.job is None:
        return {}
    job = jobs.get(drawer.job.id)
    out: Dict[str, dict] = {}
    seen: Counter = Counter()
    for stage in ((job.detail or {}).get("stages") if job else None) or []:
        name = str(stage["stage"])
        seen[name] += 1
        if stage.get("temps"):
            out[name if seen[name] == 1 else f"{name} ({seen[name]})"] = stage["temps"]
    return out


def _waited(hot: Optional[HotWait], stages: Dict[str, float]) -> Optional[HotWait]:
    """``hot`` with the seconds its waits took, from the job's stages: the first heating
    is the bed's wait, and probing the probe."""
    if hot is None:
        return None
    took = [
        stages.get("heating") if "the bed's wait" in hot.through else None,
        stages.get("probing") if "the probe" in hot.through else None,
    ]
    known = [t for t in took if t is not None]
    return hot.model_copy(update={"seconds": round(sum(known), 1) if known else None})


def mesh_between(after: Drawer, before: Drawer) -> Optional[MeshMove]:
    a = (before.job.levelled or {}) if before.job else {}
    b = (after.job.levelled or {}) if after.job else {}
    if not a and not b:
        return None
    move = MeshMove(range_before=a.get("mesh_range"), range_after=b.get("mesh_range"))
    was, now = a.get("mesh"), b.get("mesh")

    def middle(mesh) -> Optional[float]:
        if not mesh or not mesh[len(mesh) // 2]:
            return None
        row = mesh[len(mesh) // 2]
        return float(row[len(row) // 2])

    move.middle_before, move.middle_after = middle(was), middle(now)
    if (
        was
        and now
        and len(was) == len(now)
        and all(len(x) == len(y) for x, y in zip(was, now, strict=True))
    ):
        move.moved_most = round(
            max(
                abs(float(y) - float(x))
                for r, s in zip(was, now, strict=True)
                for x, y in zip(r, s, strict=True)
            ),
            3,
        )
    return move


# ---- the tuning ------------------------------------------------------------------------


def _tuning_of(drawer: Drawer):
    from .slicer import tuning

    if drawer.slice is None or not drawer.filament or not drawer.process:
        return None
    applies = tuning.AppliesTo(filament=drawer.filament, process=drawer.process)
    return tuning.load(drawer.machine.site, drawer.machine.path, applies, drawer.machine.part or "")


def tuning_between(after: Drawer, before: Optional[Drawer]) -> Tuple[List[Applied], Optional[str]]:
    """What the printer's tuning applied between the two slices, and the change that was
    proposed and not taken when the later one was sliced."""
    from .slicer import tuning

    doc = _tuning_of(after)
    if doc is None or after.slice is None:
        return [], None
    sliced = after.slice.at
    since = before.slice.at if before is not None and before.slice is not None else None
    applied = [
        Applied(
            setting=c.setting,
            before=c.before,
            after=c.after,
            unit=c.unit,
            at=c.at,
            source=entry.id,
        )
        for entry in tuning.entries(doc.turns, doc.looks)
        for c in entry.applied
        if c.at <= sliced and (since is None or c.at > since)
    ]
    waiting = None
    earlier = [e for e in tuning.entries(doc.turns, doc.looks) if e.at <= sliced]
    if earlier:
        last = earlier[-1]
        taken_then = [c for c in last.applied if c.at <= sliced]
        moves = [p for p in last.proposed if p.applies and p.new is not None]
        if moves and not taken_then:
            said = ", ".join(f"{p.setting} {p.used:g} to {p.new:g}" for p in moves)
            waiting = f"{last.id} proposed {said}, and it was not taken when this piece was sliced"
    return applied, waiting


# ---- in words --------------------------------------------------------------------------


def _value(v: Any) -> str:
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)
    return "none" if v is None else str(v)


def _nozzle_through(temps: Dict[str, dict], through: Sequence[str]) -> str:
    """What the nozzle read through a start's waits, from the job's kept temperatures."""
    names = [
        n for n, t in (("heating", "the bed's wait"), ("probing", "the probe")) if t in through
    ]
    read = [temps[n] for n in names if n in temps and temps[n].get("nozzle_least") is not None]
    if not read:
        return "What the nozzle read through them is not kept."
    low = min(t["nozzle_least"] for t in read)
    high = max(t["nozzle_most"] for t in read)
    return f"The nozzle read {low:g} to {high:g} °C through them."


def _bed_began(temps: Dict[str, dict]) -> Optional[float]:
    first = (temps.get("heating") or {}).get("first") or {}
    return first.get("bed")


def _findings(b: Between, after: Drawer, before: Optional[Drawer]) -> List[Finding]:
    out: List[Finding] = []

    def say(said: str, basis: Basis) -> None:
        out.append(Finding(said=said, basis=basis))

    if before is None:
        say("No piece of this part was made before it on this machine.", "the drawers")
    if b.files is not None and b.files.same:
        say(
            "The two files are the same, their comments apart: nothing a slice changed "
            "is between these two pieces. A difference between them is the machine's, "
            "the material's or the room's.",
            "the files",
        )
    elif b.files is not None and not b.files.differ:
        k = b.files.kinds[0]
        say(
            f"The files hold the same commands in another order. Where they part, "
            f"{k.kind} was {k.before}, and is {k.after}.",
            "the files",
        )
    elif b.files is not None:
        kinds = "; ".join(f"{k.kind}: {k.before} before, {k.after} now" for k in b.files.kinds)
        say(
            f"The files differ in {b.files.differ} commands" + (f": {kinds}." if kinds else "."),
            "the files",
        )
    for d in b.settings:
        where = f" ({d.source})" if d.source and d.origin_after == "measured" else ""
        say(f"{d.name}: {_value(d.before)} before, {_value(d.after)} now{where}.", "the settings")
    for a in b.applied:
        was = f"{a.before:g}" if a.before is not None else "the profile's"
        say(
            f"{a.source} moved {a.setting} from {was} to {a.after:g}"
            f"{' ' + a.unit if a.unit else ''} between the two slices.",
            "the tuning",
        )
    if b.waiting:
        say(f"{b.waiting}: Take turn in Part › Feedback takes it.", "the tuning")
    hot = b.hot_after
    if hot is not None:
        took = f" Those took {hot.seconds:g} s" if hot.seconds is not None else ""
        longer = ""
        if hot.seconds is not None and b.hot_before and b.hot_before.seconds is not None:
            more = hot.seconds - b.hot_before.seconds
            if abs(more) >= STAGE_SLACK_S:
                longer = f", {abs(more):g} s {'longer' if more > 0 else 'shorter'} than before"
        say(
            f"Its start sets the nozzle to {hot.nozzle:g} °C before "
            f"{' and '.join(hot.through)}, so plastic is held hot while they run."
            f"{took}{longer}{'.' if took else ''} " + _nozzle_through(b.temps_after, hot.through),
            "the files" if hot.seconds is None else "the jobs",
        )
    began, began_before = _bed_began(b.temps_after), _bed_began(b.temps_before)
    if began is not None:
        against = f"; before, at {began_before:g} °C" if began_before is not None else ""
        reached = (b.temps_after.get("heating") or {}).get("last") or {}
        to = (
            f" and its wait ended at {reached['bed']:g} °C of {reached['bed_to']:g}"
            if reached.get("bed") is not None and reached.get("bed_to")
            else ""
        )
        say(f"The bed began at {began:g} °C{to}{against}.", "the jobs")
    first = b.temps_after.get("first layer") or {}
    if first.get("bed_least") is not None and (first.get("last") or {}).get("bed_to"):
        target = first["last"]["bed_to"]
        if target - first["bed_least"] >= 2:
            say(
                f"Through the first layer the bed read {first['bed_least']:g} to "
                f"{first['bed_most']:g} °C against {target:g} set.",
                "the jobs",
            )
    for s in b.stages:
        if (
            s.longer is not None
            and abs(s.longer) >= STAGE_SLACK_S
            and not s.stage.startswith(("first layer", "printing", "cancel", "starting"))
        ):
            say(
                f"{s.stage} took {s.after:g} s, {abs(s.longer):g} s "
                f"{'longer' if s.longer > 0 else 'shorter'} than before.",
                "the jobs",
            )
    m = b.mesh
    if m is not None and m.moved_most is not None:
        ranges = (
            f" Its range was {m.range_before:g} mm, and is {m.range_after:g} mm."
            if m.range_before is not None and m.range_after is not None
            else ""
        )
        verb = "moved by" if m.moved_most > MESH_SLACK_MM else "is within"
        say(
            f"The mesh the start probed {verb} {m.moved_most:g} mm at the point that "
            f"moved most.{ranges}",
            "the jobs",
        )
    if after.slice is not None:
        z = next((s for s in after.slice.settings if s.name == "z_offset"), None)
        if z is not None and z.origin != "measured":
            say(
                "No first-layer offset is kept for the printer: the first layer is laid "
                "at the height the probe puts the nozzle.",
                "the settings",
            )
    ended = b.after
    if before is not None and b.before is not None and ended.sent and b.before.sent:
        if ended.outcome == b.before.outcome and ended.sent != b.before.sent:
            say(
                f"It stopped after {ended.sent} of {ended.total} lines"
                f"{' (' + ended.stopped + ')' if ended.stopped else ''}; the piece before "
                f"after {b.before.sent}. A print stopped sooner is not by that a worse one.",
                "the jobs",
            )
    for which, line in (("this piece", b.after), ("the piece before", b.before)):
        if line is not None and not line.filed:
            say(
                f"Nothing is filed about {which}, so whether it came out better or worse "
                "is not kept: a look or a reading in Part › Feedback keeps it.",
                "the drawers",
            )
    # What a person can act on first: a change waiting, the nozzle's height never set,
    # nothing filed. Then what is so of the two, in the order it was read.
    first = (
        "No piece of this part was made before it",
        "it was not taken when this piece was sliced",
        "No first-layer offset is kept",
        "Nothing is filed about this piece",
    )
    lead = [f for mark in first for f in out if mark in f.said]
    return lead + [f for f in out if f not in lead]


NOT_KEPT = (
    "the nozzle's and the bed's temperatures while the start waited and probed",
    "how long each layer took",
    "the room: its temperature, a draught, how long the plate had been clean",
    "the spool: which one, and how long it had been open",
)


def between(after: Drawer, before: Optional[Drawer] = None) -> Between:
    """``after`` against ``before``, or against the piece made before it."""
    from .firmware import devices

    if before is None:
        before = before_of(after, cabinet.drawers(after.part))
    b = Between(part=after.part, after=_line(after), before=_line(before) if before else None)
    stages_after = stage_seconds(after)
    b.temps_after = stage_temps(after)

    def text_of(drawer: Drawer) -> Optional[str]:
        if drawer.made != "print":
            return None
        try:
            path = devices.prints_dir() / f"{drawer.file.file_id}.gcode"
            return path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None

    now_text = text_of(after)
    now = read_file(now_text) if now_text is not None else None
    if now is not None:
        b.hot_after = _waited(hot_wait(now.start), stages_after)
    if before is not None:
        b.settings = settings_between(after, before)
        stages_before = stage_seconds(before)
        b.temps_before = stage_temps(before)
        b.stages = [
            StageTime(stage=name, before=stages_before.get(name), after=stages_after.get(name))
            for name in [*stages_before, *(s for s in stages_after if s not in stages_before)]
        ]
        was_text = text_of(before)
        was = read_file(was_text) if was_text is not None else None
        if now is not None and was is not None:
            b.files = files_between(now, was)
            b.hot_before = _waited(hot_wait(was.start), stages_before)
        b.mesh = mesh_between(after, before)
    b.applied, b.waiting = tuning_between(after, before)
    b.findings = _findings(b, after, before)
    b.not_kept = list(NOT_KEPT) if after.made == "print" else []
    if b.temps_after and b.not_kept:
        b.not_kept = b.not_kept[1:]
    if after.made == "print" and now is None:
        b.not_kept.insert(0, "this piece's file, which is no longer kept")
    return b


def said(b: Between) -> List[str]:
    """The comparison in lines, for a terminal."""
    lines = [f"{b.part} {b.after.id}: {b.after.said}"]
    if b.before is not None:
        lines.append(f"against {b.before.id}: {b.before.said}")
    lines.extend(f"- {f.said} [{f.basis}]" for f in b.findings)
    if b.stages:
        lines.append("stages, seconds (before, now):")
        lines.extend(
            f"  {s.stage}: {'-' if s.before is None else format(s.before, 'g')}, "
            f"{'-' if s.after is None else format(s.after, 'g')}"
            for s in b.stages
        )
    if b.not_kept:
        lines.append("not kept, so not said: " + "; ".join(b.not_kept))
    return lines
