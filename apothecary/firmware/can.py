"""What a machine's port would refuse right now, as one answer per command.

Each refusal the seam makes is a predicate here that returns the reason (or None).
The routes and ``devices`` raise from the same predicates, and ``can_now`` reads
them to say, before a person presses anything, which commands would be refused and
why. A page greys a button from this answer, so what it greys and what the server
refuses cannot drift: ``tests/test_can_now.py`` runs each condition through both.

A verdict is ``{"ok": bool, "why": str | None, "kind": str | None}``. ``kind`` names
what stands in the way: ``armed`` (the control latch is down), ``held`` (a job or a
task holds the port), ``homed`` (a home the port has not shown its switch for),
``placed`` (a cut with the tool's place unknown), ``busy`` (another task runs),
``idle`` (nothing to act on), ``offline`` (no link, and the last poll said so),
``alarm`` (the controller is in alarm), ``kind`` (the wrong kind of machine),
``file`` (the file does not fit the machine), ``asked`` (an act that writes the board's
memory, not asked for by name) and ``plan`` (an experiment's figures that make no plan: its
ceiling or its longest time not stated, a target over the ceiling).

The emergency stop has no predicate: it is always ok.
"""

from __future__ import annotations

from typing import Any, Dict, NamedTuple, Optional

from . import gcode, grbl
from .toolchains import PortHeld, ToolchainError

_NAMES: Dict[Any, str] = {}


def who(port: str) -> str:
    """What a reason calls the machine on ``port``: the name of the machine its board is
    pinned to (``printer_1`` for a board pinned to ``printer_1.frame_system.mainboard``),
    else the port, for a board nothing is pinned to. A reason says which machine, as the
    windows do, and not which path the kernel gave its socket."""
    from . import devices
    from .bindings import same_device

    try:
        state = devices.get_state()
        stat = state.path.stat()
        key = (str(state.path), stat.st_mtime_ns, stat.st_size, port)
    except OSError:
        return port
    if key not in _NAMES:
        name = port
        try:
            device = state.cached_device(port)
            for pin in state.bindings():
                if same_device(pin.identity, port, device, pin.kind):
                    name = pin.path.split(".")[0]
        except Exception:  # a name is a courtesy: a reason is never lost for want of one
            name = port
        _NAMES.clear() if len(_NAMES) > 64 else None
        _NAMES[key] = name
    return _NAMES[key]


def holding(port: str, what: str, stage: Optional[str] = None) -> str:
    """The one wording of a job's hold: ``printer_1: a print holds the port (printing) --
    cancel it first``."""
    at = f" ({stage})" if stage else ""
    return f"{who(port)}: {what} holds the port{at} -- cancel it first"


class Refusal(NamedTuple):
    kind: str
    why: str

    def error(self) -> Exception:
        """The exception the seam raises for this refusal."""
        if self.kind == "armed":
            return gcode.ControlNotArmed(self.why)
        if self.kind in ("held", "busy"):
            return PortHeld(self.why)
        if self.kind == "offline":
            return ToolchainError(self.why)
        return ValueError(self.why)


def raise_for(why: Optional[str], kind: str) -> None:
    if why:
        raise Refusal(kind, why).error()


def raise_for_refusal(refusal: Optional[Refusal]) -> None:
    if refusal is not None:
        raise refusal.error()


# -- the predicates: a reason, or None ----------------------------------------------


def task_holds(port: str, active: Any) -> Optional[str]:
    """A running task (an upload, a flash) writes to ``port``. A compile or an install
    holds no port."""
    if active is not None and active.port == port:
        return f"{who(port)}: task {active.id} ({active.title}) holds the port"
    return None


def job_word(kind: Optional[str]) -> str:
    """What a machine of ``kind`` streams from here: a router a cut, another a print."""
    return "cut" if kind == grbl.MACHINE else "print"


def _streamed(job: Any) -> str:
    """The streamed job's own word, ``a print`` or ``a cut``."""
    return f"a {getattr(getattr(job, 'op', None), 'kind', None) or 'print'}"


def print_holds(port: str, job: Any) -> Optional[str]:
    """A host print or cut is running on ``port``."""
    if job is not None and job.finished is None:
        return holding(port, _streamed(job), getattr(job, "stage", None))
    return None


def query_held(port: str, job: Optional[dict]) -> Optional[str]:
    """A report-only query waits behind a job that is not streamed (a bed reading); a
    streamed print or cut leaves the link to it."""
    from . import devices

    if job is not None and job.get("kind") not in devices.STREAMED:
        return holding(port, devices.what_holds(job), job.get("stage"))
    return None


def not_armed(port: str, armed: bool, saying: str = "control is not armed -- arm it first"):
    return None if armed else f"{who(port)}: {saying}"


def job_refusal(job: Optional[dict], cmd: str) -> Optional[str]:
    """What a job holding the port leaves a person to send: the stop always; while a
    streamed job runs, what its dialect allows; a probe keeps only the stop."""
    from .. import jobs
    from . import devices, dialects

    if not job or cmd in dialects.STOPS:
        return None
    op = jobs.operation(job.get("kind", ""))
    if op is not None and op.kind in devices.STREAMED:
        if dialects.BY_MACHINE[op.machine].job_allows.match(cmd):
            return None
    return holding(devices.port_of(job), devices.what_holds(job), job.get("stage"))


def misfit(file: Any, port: str, kind: Optional[str]) -> Optional[str]:
    """A kept file is for one kind of machine; ``kind`` is the one on ``port``."""
    if kind is None:
        return (
            f"{who(port)}: the board there has not said what kind of machine it drives -- "
            f"{file.name} is sent to the kind it was kept for alone"
        )
    if file.machine != kind:
        return (
            f"{file.name} was kept for a {file.machine}, and {who(port)} holds a {kind}: "
            f"it is never sent to a {kind}"
        )
    return None


def turns_unfitted(file: Any, port: str) -> Optional[str]:
    """A router's file that turns its rotary (A), where the machine on ``port`` has none
    fitted, as its site says (``devices.check_rotary``): what it would turn is not there."""
    from . import devices

    if file is None or getattr(file, "machine", None) != grbl.MACHINE:
        return None
    if not devices.file_turns(file.id):
        return None
    try:
        devices.check_rotary(port)
    except ValueError as exc:
        return f"{file.name} turns the rotary (A): {exc}"
    return None


def _differs(written: Any, fitted: Any) -> bool:
    if isinstance(written, (int, float)) and isinstance(fitted, (int, float)):
        return abs(float(written) - float(fitted)) > 1e-6
    return written != fitted


def written_for_another(file: Any, port: str) -> Optional[str]:
    """A file written for one tool or nozzle, where the machine on ``port`` has another
    fitted now, as its site says: its passes, feeds and lines were worked out for what
    is no longer there. Each slot the file's record names (``devices.written_for``) is
    set beside what fills it. A file nothing recorded, and a board pinned to no machine,
    have nothing said of them and are let through."""
    from . import devices

    if file is None:
        return None
    for slot, numbers in devices.written_for(file.id).items():
        fitted = devices.fitted_on_port(port, slot)
        if fitted is None:
            continue
        if not fitted.get("fitted", True):
            return (
                f"{file.name} was written for a {slot} the machine has not fitted now: fit "
                "it and switch the machine to it (Switch), or write the file again"
            )
        other = {k: v for k, v in numbers.items() if k in fitted and _differs(v, fitted[k])}
        if other:
            was = ", ".join(
                f"{k} {v:g}" if isinstance(v, float) else f"{k} {v}" for k, v in other.items()
            )
            now = ", ".join(
                f"{k} {fitted[k]:g}" if isinstance(fitted[k], float) else f"{k} {fitted[k]}"
                for k in other
            )
            return (
                f"{file.name} was written for a {slot} of {was}, and the machine has "
                f"{now} fitted now: switch the machine back to it (Switch), or write the "
                "file again for what is fitted"
            )
    return None


def file_problem(file: Any, file_id: str) -> Optional[str]:
    """A file that may not be sent at all, on any machine."""
    if file is None:
        return f"no such print file: {file_id}"
    if file.problems:
        return f"{file.name} may not be sent: " + "; ".join(file.problems[:3])
    if file.lines == 0:
        return f"{file.name} has nothing to send"
    return None


def print_start_blocked(
    port: str, printing: Any, leveling: Any, tuning: Any = None
) -> Optional[str]:
    """A job already has the machine: a print, a bed reading, a loop's experiment."""
    for running in (printing, leveling):
        if running and running.finished is None:
            what = running.op.kind if running is printing else "bed reading"
            return holding(port, f"a {what}", running.stage)
    return tune_holds(port, tuning)


def level_start_blocked(
    port: str, leveling: Any, printing: Any, tuning: Any = None
) -> Optional[str]:
    running = leveling
    if running and running.finished is None:
        return holding(port, running.what, running.stage)
    if printing and printing.finished is None:
        return holding(port, _streamed(printing), printing.stage)
    return tune_holds(port, tuning)


def tune_holds(port: str, tuning: Any) -> Optional[str]:
    """A loop's experiment holds the port (firmware/loops.py)."""
    if tuning is not None and tuning.finished is None:
        return holding(port, tuning.what, tuning.stage)
    return None


# The board's memory, written by M500, only when the caller says so in these words.
SAVE_FLAG = "write_board_memory"


def save_unasked(port: str, asked: bool) -> Optional[str]:
    if asked:
        return None
    return (
        f"{who(port)}: M500 writes the board's memory, and the gains with it: it is sent only when "
        f"asked for by name ({SAVE_FLAG})"
    )


def card_printing(port: str, last: Any) -> Optional[str]:
    if last is not None and last.sd_printing:
        return f"{who(port)}: the card is printing -- pause or abort that first"
    return None


def controller_flash(port: str, kind: Optional[str], firmware: Optional[str], replace: bool):
    """A flash would replace the firmware that runs a machine."""
    from .devices import REPLACE_FLAG

    if kind is None or replace:
        return None
    return (
        f"{who(port)} holds a {kind}'s controller ({firmware or 'its firmware'}): a flash replaces "
        f"the firmware that runs the {kind}. Not flashed. To replace it on purpose, ask for it "
        f"by name ({REPLACE_FLAG})"
    )


# -- the answer ------------------------------------------------------------------------

OK: Dict[str, Any] = {"ok": True, "why": None, "kind": None}


def _no(kind: str, why: str) -> Dict[str, Any]:
    return {"ok": False, "why": why, "kind": kind}


def _verdict(refusal: Optional[Refusal]) -> Dict[str, Any]:
    return dict(OK) if refusal is None else _no(*refusal)


# A line of each kind of command, in each dialect, to put to ``job_refusal``: a job
# lets some through (a heater, a spindle) and not others.
LINES = {
    "jog": {"printer": "G91", "router": "$J=G91 G21 X1 F1000"},
    "home": {"printer": "G28", "router": "$H"},
    "off": {"printer": "M104 S0", "router": "M5"},
    "heat": {"printer": "M104 S200"},
    "spindle": {"router": "M3 S1000"},
    "unlock": {"router": "$X"},
    # A held controller run again (GRBL's cycle start): it moves the machine, so it takes
    # the latch, as Pause's stop does not.
    "resume": {"router": "RESUME"},
    # What interrupts and goes with the latch down (each dialect's `always`), as a job
    # treats it: a printer's break and a router's hold go while a job streams; a quick
    # stop and a jog cancelled do not (the stream would go on), nor a card's pause.
    "interrupt": {"printer": "M108", "router": "HOLD"},
    "quickstop": {"printer": "M410", "router": "JOG-CANCEL"},
    "card.pause": {"printer": "M25"},
    "control": {"printer": "M84", "router": "G0 X0 Y0"},
    # A loop's gains set (firmware/loops.py): a printer's alone.
    "gains": {"printer": "M301 P1 I1 D1"},
}
AXES = "XYZ"


class Facts(NamedTuple):
    """What the answer is read from, gathered once."""

    port: str
    task: Any  # the task running now, or None
    armed: bool
    link: Any
    job: Optional[dict]  # the job holding the link
    printing: Any
    leveling: Any
    last: Any  # the last poll
    kind: Optional[str]  # "printer" / "router" / None
    firmware: Optional[str]
    tuning: Any = None  # a loop's experiment on the port (firmware/loops.py)


def facts_of(port: str, state=None, links=None, runner=None) -> Facts:
    from . import devices, loops
    from .tasks import get_task_runner

    state = state or devices.get_state()
    links = links or gcode.get_printer_links()
    link = links.get(port)
    cached = state.cached_device(port)
    return Facts(
        port=port,
        task=(runner or get_task_runner()).active,
        armed=links.control.armed(port),
        link=link,
        job=link.job if link is not None else None,
        printing=devices.print_job(port),
        leveling=devices.leveling_job(port),
        last=devices.last_statuses().get(port),
        kind=devices.machine_kind(cached),
        firmware=cached.printer.firmware_name if cached and cached.printer else None,
        tuning=loops.tuning_job(port),
    )


def _offline(f: Facts) -> Optional[Refusal]:
    if f.link is None and f.last is not None and f.last.state == "offline":
        return Refusal(
            "offline", f"{who(f.port)}: no printer link -- the last poll said it is offline"
        )
    return None


def _kind_has(f: Facts, verb: str) -> Optional[Refusal]:
    """A verb a dialect has no line for: a hotend's on a router, a spindle's on a printer."""
    lines = LINES[verb]
    if f.kind is not None and f.kind not in lines:
        return Refusal("kind", f"{who(f.port)}: a {f.kind} has no {verb}")
    return None


def _line(f: Facts, verb: str) -> str:
    lines = LINES[verb]
    return lines.get(f.kind or "") or next(iter(lines.values()))


def line_refusal(f: Facts, verb: str, off: bool = False) -> Optional[Refusal]:
    """What stands between a person and a control line of ``verb``, in the order the
    seam asks: a task on the port, the latch, a job, the link."""
    why = task_holds(f.port, f.task)
    if why:
        return Refusal("held", why)
    why = _kind_has(f, verb)
    if why:
        return why
    if not off:
        why = not_armed(f.port, f.armed)
        if why:
            return Refusal("armed", why)
    why = job_refusal(f.job, _line(f, verb))
    if why:
        return Refusal("held", why)
    return _offline(f)


def home_refusal(f: Facts, axes: str = "") -> Optional[Refusal]:
    why = line_refusal(f, "home")
    if why:
        return why
    if f.kind == grbl.MACHINE and f.link is not None:
        said = grbl.home_problem(f.link, "$H" + axes, read=False)
        if said:
            return Refusal("homed", said)
    return None


def jog_refusal(f: Facts) -> Optional[Refusal]:
    why = line_refusal(f, "jog")
    if why:
        return why
    if f.last is not None and f.last.dialect == grbl.DIALECT and f.last.machine_state == "Alarm":
        # The controller's own refusal, not the server's: nothing moves, a jog included.
        return Refusal("alarm", f"{who(f.port)}: in alarm -- nothing moves until Unlock or a home")
    return None


def start_refusal(f: Facts, file: Any = None, file_id: Optional[str] = None):
    """The checks of ``devices.start_print``; the file's too when one is named."""
    if file_id is not None:
        why = file_problem(file, file_id)
        if why:
            return Refusal("file", why)
    why = task_holds(f.port, f.task)
    if why:
        return Refusal("held", why)
    why = not_armed(
        f.port, f.armed, "a job heats, turns and moves the machine -- arm control first"
    )
    if why:
        return Refusal("armed", why)
    why = print_start_blocked(f.port, f.printing, f.leveling, f.tuning)
    if why:
        return Refusal("held", why)
    why = _offline(f)
    if why:
        return why
    why = card_printing(f.port, f.last)
    if why:
        return Refusal("held", why)
    if file is not None:
        why = (
            misfit(file, f.port, f.kind)
            or turns_unfitted(file, f.port)
            or written_for_another(file, f.port)
        )
        if why:
            return Refusal("file", why)
    if f.kind == grbl.MACHINE and f.link is not None:
        why = grbl.not_placed(f.link)
        if why:
            return Refusal("placed", f"{who(f.port)}: {why}")
    return None


def _running(f: Facts) -> Optional[Refusal]:
    if f.printing is None or f.printing.finished is not None:
        return Refusal("idle", f"{who(f.port)}: no {job_word(f.kind)} is running")
    return None


def _resume_refusal(f: Facts) -> Optional[Refusal]:
    running = _running(f)
    if running:
        return running
    why = not_armed(f.port, f.armed, "resuming moves the machine -- arm control first")
    return Refusal("armed", why) if why else None


def level_refusal(f: Facts, probe: bool) -> Optional[Refusal]:
    why = task_holds(f.port, f.task)
    if why:
        return Refusal("held", why)
    why = level_start_blocked(f.port, f.leveling, f.printing, f.tuning)
    if why:
        return Refusal("held", why)
    if probe:
        why = not_armed(f.port, f.armed, "probing moves the machine -- arm control first")
        if why:
            return Refusal("armed", why)
    why = _offline(f)
    if why:
        return why
    if not probe and f.kind == grbl.MACHINE:
        return Refusal(
            "kind",
            f"{who(f.port)}: a stored mesh is a printer's to read, and this is a router, "
            "whose reading probes the table",
        )
    return None


def _port_free(f: Facts, also_print: bool = False) -> Optional[Refusal]:
    why = task_holds(f.port, f.task)
    if why:
        return Refusal("held", why)
    if also_print:
        why = print_holds(f.port, f.printing)
        if why:
            return Refusal("held", why)
        why = gcode.job_holds_link(f.port, f.job)
        if why:
            return Refusal("held", why)
    return None


def _release(f: Facts) -> Optional[Refusal]:
    why = gcode.job_holds_link(f.port, f.job)
    return Refusal("held", why) if why else None


def _query(f: Facts) -> Optional[Refusal]:
    why = task_holds(f.port, f.task)
    if why:
        return Refusal("held", why)
    why = query_held(f.port, f.job)
    return Refusal("held", why) if why else None


def tune_refusal(f: Facts) -> Optional[Refusal]:
    """The checks of ``loops.start``: a task on the port, a machine that is no printer, the
    latch, another job on the port, no link, the card printing."""
    why = task_holds(f.port, f.task)
    if why:
        return Refusal("held", why)
    if f.kind is not None and f.kind != "printer":
        return Refusal("kind", f"{who(f.port)}: a {f.kind} has no heater loop")
    why = not_armed(f.port, f.armed, "an experiment heats the machine -- arm control first")
    if why:
        return Refusal("armed", why)
    why = tune_holds(f.port, f.tuning) or print_start_blocked(f.port, f.printing, f.leveling)
    if why:
        return Refusal("held", why)
    why = gcode.job_holds_link(f.port, f.job)
    if why:
        return Refusal("held", why)
    why = _offline(f)
    if why:
        return why
    why = card_printing(f.port, f.last)
    return Refusal("held", why) if why else None


def tune_cancel_refusal(f: Facts) -> Optional[Refusal]:
    return _tune_running(f)


def _tune_running(f: Facts) -> Optional[Refusal]:
    if f.tuning is None or f.tuning.finished is not None:
        return Refusal("idle", f"{who(f.port)}: no experiment is running")
    return None


def read_refusal(f: Facts) -> Optional[Refusal]:
    """The gains read (M503, a printer's report-only query)."""
    if f.kind is not None and f.kind != "printer":
        return Refusal("kind", f"{who(f.port)}: a {f.kind} has no heater loop")
    return _query(f)


def save_refusal(f: Facts, asked: bool = False) -> Optional[Refusal]:
    """M500: not unless asked for by name, and then as a gain line is."""
    why = save_unasked(f.port, asked)
    if why:
        return Refusal("asked", why)
    return line_refusal(f, "gains")


def can_now(port: str, state=None, links=None, runner=None) -> Dict[str, Dict[str, Any]]:
    """Per command, whether the server would take it from ``port`` right now."""
    f = facts_of(port, state, links, runner)
    answer = {
        "estop": dict(OK),
        "release": _verdict(_release(f)),
        "jog": _verdict(jog_refusal(f)),
        "home": _verdict(home_refusal(f)),
        "off": _verdict(line_refusal(f, "off", off=True)),
        "heat": _verdict(line_refusal(f, "heat")),
        "spindle": _verdict(line_refusal(f, "spindle")),
        "unlock": _verdict(line_refusal(f, "unlock")),
        "resume": _verdict(line_refusal(f, "resume")),
        "interrupt": _verdict(line_refusal(f, "interrupt", off=True)),
        "quickstop": _verdict(line_refusal(f, "quickstop", off=True)),
        "card.pause": _verdict(line_refusal(f, "card.pause", off=True)),
        "control": _verdict(line_refusal(f, "control")),
        "print.start": _verdict(start_refusal(f)),
        "print.pause": _verdict(_running(f)),
        "print.cancel": _verdict(_running(f)),
        "print.resume": _verdict(_resume_refusal(f)),
        "level.probe": _verdict(level_refusal(f, probe=True)),
        "level.read": _verdict(level_refusal(f, probe=False)),
        "reconnect": _verdict(_port_free(f, also_print=True)),
        "reset": _verdict(_port_free(f, also_print=True)),
        "identify": _verdict(_port_free(f)),
        "listen": _verdict(_port_free(f)),
        "probe": _verdict(_port_free(f)),
        "query": _verdict(_query(f)),
        "flash": _verdict(flash_refusal(f)),
        "tune.start": _verdict(tune_refusal(f)),
        "tune.cancel": _verdict(tune_cancel_refusal(f)),
        "tune.read": _verdict(read_refusal(f)),
        "tune.set": _verdict(line_refusal(f, "gains")),
        "tune.save": _verdict(save_refusal(f)),
    }
    if f.kind == grbl.MACHINE:
        for axis in AXES:
            answer[f"home.{axis}"] = _verdict(home_refusal(f, axis))
    return answer


def flash_refusal(f: Facts, replace: bool = False) -> Optional[Refusal]:
    """A flash: no task running anywhere, no job holding the port's link, and not
    over a machine's controller."""
    if f.task is not None:
        return Refusal("busy", f"task {f.task.id} ({f.task.title}) is still running")
    why = gcode.job_holds_link(f.port, f.job)
    if why:
        return Refusal("held", why)
    why = controller_flash(f.port, f.kind, f.firmware, replace)
    return Refusal("kind", why) if why else None


def can_start(port: str, file_id: str, state=None, links=None, runner=None) -> Dict[str, Any]:
    """Whether the kept file ``file_id`` could be started on ``port`` now."""
    from . import devices

    f = facts_of(port, state, links, runner)
    return _verdict(start_refusal(f, devices.print_file(file_id), file_id))


def can_tune(
    port: str, figures: Dict[str, Any], state=None, links=None, runner=None
) -> Dict[str, Any]:
    """Whether an experiment of these figures (``loops.planned``'s) could be started on
    ``port`` now: what ``tune.start`` answers of the machine, then whether the figures make
    a plan, kind ``plan``; with the plan (``loops.plan_view``) when it could. Nothing is
    asked of the port."""
    from . import loops

    refusal = tune_refusal(facts_of(port, state, links, runner))
    if refusal is not None:
        return {**_verdict(refusal), "plan": None}
    made, why = loops.planned(**figures)
    if made is None:
        return {**_no("plan", f"{who(port)}: {why}"), "plan": None}
    return {**dict(OK), "plan": loops.plan_view(made)}


# -- a deck's answer: the Stream Deck +'s knobs and its window's controls ------------------
# The deck's routes (firmware/deck_api.py) raise from these predicates, and ``deck_can``
# reads them, so the Deck window greys what its routes would refuse, as a Machine does a
# port's. A deck's ``kind``s: ``name`` (no deck's name), ``found`` (no such deck),
# ``offline`` (the deck cannot be opened or is not answering), ``idle`` (the knobs are
# not started), ``kind`` (a real deck, which reports for itself) and ``machine`` (no
# machine of the deck's on that port). Asking opens nothing.

# The HTTP answer each kind of a deck's refusal is.
DECK_STATUS = {"name": 422, "found": 404, "offline": 503, "idle": 409, "kind": 409, "machine": 422}


def deck_refusal(deck_id: str, tried: bool = True) -> Optional[Refusal]:
    """What stands between a route and the deck ``deck_id``, found without opening it: a
    name no deck has, the deck library or the HID library missing, a deck not found, or
    -- with ``tried`` -- one whose last opening failed, while none has worked since (a
    route opens it again: the failure is what was learned the last time)."""
    from . import deck as decks

    if not decks.ID_RE.match(deck_id):
        return Refusal("name", f"not a deck's name: {deck_id!r}")
    found = decks.get_decks()
    if found.opened(deck_id) is not None:
        return None
    try:
        listed = found.list()
    except decks.DeckUnavailable as exc:
        return Refusal("offline", str(exc))
    if not any(info.id == deck_id for info in listed):
        return Refusal("found", f"no deck {deck_id!r}: GET /firmware/decks lists what is found")
    failed = found.failed(deck_id) if tried else None
    return Refusal("offline", failed) if failed else None


def mended(deck_id: str) -> None:
    """An open deck lost on USB opened again if it is back, as every route that names it
    does first (``deck_api._deck``); one that is closed is not opened."""
    from . import deck as decks

    deck = decks.get_decks().opened(deck_id)
    if deck is not None and not deck.alive():
        try:
            deck.mend()
        except decks.DeckUnavailable:
            pass  # not back yet: ``deck_lost`` says so


def deck_lost(deck_id: str) -> Optional[Refusal]:
    """An open deck that is not answering on USB: nothing can be drawn on it until it is
    back, so knobs are not started on it."""
    from . import deck as decks

    deck = decks.get_decks().opened(deck_id)
    if deck is not None and not deck.alive():
        return Refusal(
            "offline",
            f"{deck_id} is not answering on USB: it is looked for, and drawn again when it is back",
        )
    return None


def knobs_idle(deck_id: str) -> Optional[Refusal]:
    """The knobs are not started on ``deck_id``: there is nothing to choose for."""
    from . import deck_control

    if deck_control.running(deck_id) is None:
        return Refusal(
            "idle",
            f"the knobs are not started on {deck_id}: POST /firmware/decks/{deck_id}/control "
            'with {"on": true} starts them',
        )
    return None


def real_deck(deck_id: str) -> Optional[Refusal]:
    """A real deck reports its own events: none is given to it from here."""
    from . import deck as decks

    found = decks.get_decks()
    deck = found.opened(deck_id)
    simulated = deck.info.simulated if deck is not None else None
    if simulated is None:
        try:
            simulated = any(i.id == deck_id and i.simulated for i in found.list())
        except decks.DeckUnavailable:
            return None  # the deck's own refusal says why, first
    if not simulated:
        return Refusal("kind", f"{deck_id} is a real deck: it reports for itself")
    return None


def not_here(deck_id: str, port: str) -> Optional[Refusal]:
    """No machine of the knobs' is on ``port``: they cannot be pointed at it."""
    from . import deck_control

    controller = deck_control.running(deck_id)
    why = controller.not_here(port) if controller is not None else None
    return Refusal("machine", why) if why else None


def deck_can(deck_id: str, port: Optional[str] = None) -> Dict[str, Dict[str, Any]]:
    """Per control of the Deck window, whether its route would take it now: the knobs
    started and stopped, the machine, step and screen they are given, an event given to a
    simulated deck; with ``port``, whether the knobs could be pointed at the machine whose
    board is there (a Control pad's Knobs here)."""
    mended(deck_id)
    found = deck_refusal(deck_id)
    idle = knobs_idle(deck_id)
    answer = {
        "knobs.start": _verdict(found or (deck_lost(deck_id) if idle else None)),
        "knobs.stop": _verdict(found),
        "knobs.machine": _verdict(idle),
        "knobs.step": _verdict(idle),
        "knobs.screen": _verdict(idle),
        "inject": _verdict(found or real_deck(deck_id)),
    }
    if port is not None:
        answer["here"] = _verdict(idle or not_here(deck_id, port))
    return answer
