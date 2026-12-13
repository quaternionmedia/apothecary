"""Pydantic models shared by the firmware CLI, API and GUI."""

from __future__ import annotations

import re
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Annotated, Dict, List, Literal, Optional

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    SerializeAsAny,
    computed_field,
    field_validator,
    model_validator,
)

# vendor:arch:board[:menu=value,...] -- e.g. arduino:avr:uno, esp32:esp32:esp32:FlashMode=qio
FQBN_RE = re.compile(r"^[A-Za-z0-9_.\-]+:[A-Za-z0-9_.\-]+:[A-Za-z0-9_.\-]+(:[A-Za-z0-9_.\-=,]+)?$")
# Serial device names on the platforms arduino-cli/esptool support.
PORT_RE = re.compile(r"^(/dev/[A-Za-z0-9_.\-/]+|COM[0-9]+)$")
USB_MAKE_RE = re.compile(r"^usb:[0-9a-f]{4}:[0-9a-f]{4}$")


def usb_make(vid: Optional[str], pid: Optional[str]) -> Optional[str]:
    """A USB bridge's make as a key, ``usb:1a86:7523``, whichever finder spelled its
    ids (arduino-cli's ``0x1A86``, pyserial's ``0x1a86``); None without both."""
    try:
        v, p = int((vid or "").strip(), 16), int((pid or "").strip(), 16)
    except ValueError:
        return None
    return f"usb:{v:04x}:{p:04x}"


def board_key(
    mac: Optional[str], serial_number: Optional[str], vid: Optional[str], pid: Optional[str]
) -> Optional[str]:
    """A board's one key, which a pin, a flash record and a bed reading are kept
    under: its MAC, else its USB bridge's serial number, else, for a bridge with no
    serial number (a CH340), the bridge's make. The first two are the board's own;
    the make is shared by two bridges of one model, so while two are plugged in it
    tells neither (``occupants.Occupant.shared``). None for a port with none of them."""
    mac = (mac or "").strip().lower()
    if mac:
        return mac
    serial_number = (serial_number or "").strip()
    if serial_number:
        return serial_number
    return usb_make(vid, pid)


# vendor:arch  (a platform/core id)
CORE_ID_RE = re.compile(r"^[A-Za-z0-9_.\-]+:[A-Za-z0-9_.\-]+$")


def validate_fqbn(value: str) -> str:
    if not FQBN_RE.match(value):
        raise ValueError(f"not a valid FQBN (vendor:arch:board): {value!r}")
    return value


def validate_port(value: str) -> str:
    if not PORT_RE.match(value):
        raise ValueError(f"not a serial port path: {value!r}")
    return value


# A serial port as a request field or query parameter: refused with a 422 by shape.
Port = Annotated[str, AfterValidator(validate_port)]


def validate_core_id(value: str) -> str:
    if not CORE_ID_RE.match(value):
        raise ValueError(f"not a core id (vendor:arch): {value!r}")
    return value


class BoardInfo(BaseModel):
    """A serial port a toolchain module found (arduino-cli's ``board list``, or the
    Rust module's pyserial), with any board arduino-cli matched to it."""

    port: str
    protocol: str = "serial"
    label: str = ""
    board_name: Optional[str] = None
    fqbn: Optional[str] = None
    vid: Optional[str] = None
    pid: Optional[str] = None
    serial_number: Optional[str] = None  # USB iSerial; generic on some bridges (CP2102: "0001")
    location: Optional[str] = None  # the USB socket it is in, where the finder says (pyserial does)
    found_by: Optional[str] = None  # the toolchain module that found the port, and listens to it


class KnownBoard(BaseModel):
    """A board an installed core knows how to target (``board listall``)."""

    name: str
    fqbn: str


class CoreInfo(BaseModel):
    """An installed or installable platform core (``core list``)."""

    id: str
    name: str = ""
    installed: Optional[str] = None
    latest: Optional[str] = None


class DisplaySpec(BaseModel):
    """Where a sketch's screen sits on its part, for the viewer's screen-emulation mode.

    Coordinates are in the part's own OpenSCAD frame (millimetres, z-up), so
    a viewer places the screen at ``node.position + position`` in world
    space. ``normal`` is the direction the screen faces; ``up`` orients its
    text; ``size`` is width × height.
    """

    position: List[float] = Field(min_length=3, max_length=3)
    normal: List[float] = Field(default=[0.0, 0.0, 1.0], min_length=3, max_length=3)
    up: List[float] = Field(default=[0.0, 1.0, 0.0], min_length=3, max_length=3)
    size: List[float] = Field(min_length=2, max_length=2)


class SketchInfo(BaseModel):
    """A sketch discovered under ``parts/``, and the toolchain module that builds it.

    An Arduino sketch is a folder holding ``<folder>.ino`` -- arduino-cli's own
    layout rule. Another module's sketch is the folder its module recognises
    (a Cargo project, for Rust), with a ``firmware.json`` naming the module in
    ``toolchain``. The sidecar supplies defaults (``fqbn``, ``cores``,
    ``libraries``, ``note``) so the GUI and CLI can offer them without the
    user re-typing them for every build, plus what the viewer needs to show
    the board's console in the scene (``baud``, ``display``).

    ``name`` is what the sketch announces (``apothecary <name>: hello``) and
    what a scene node's ``sketch_ref`` names; two implementations of one
    sketch -- the Arduino ``esp32_blink`` and the Rust one -- share it. ``id``
    is ``<name>@<toolchain>`` -- ``esp32_blink@arduino``,
    ``esp32_blink@rust-esp32`` -- and is how the sketch is named everywhere a
    person reads it: the Bench, a board's Machine, the CLI, build folders and
    messages.
    """

    name: str
    path: Path
    ino: Optional[Path] = None  # an Arduino sketch's .ino; None for another module's
    toolchain: str = "arduino"  # the module that builds it (firmware/modules)
    id: str = ""  # unique among the sketches: <name>@<toolchain>
    language: str = "arduino"
    target: Optional[str] = None  # what a sketch with no FQBN builds for: its chip ("esp32")
    part: Optional[str] = None
    fqbn: Optional[str] = None
    cores: List[str] = Field(default_factory=list)
    libraries: List[str] = Field(default_factory=list)
    note: Optional[str] = None
    baud: int = 115200
    display: Optional[DisplaySpec] = None

    @model_validator(mode="after")
    def _id(self) -> "SketchInfo":
        if not self.id:
            self.id = sketch_id(self.name, self.toolchain)
        return self

    def to_json(self) -> dict:
        d = self.model_dump()
        d["path"] = str(self.path)
        d["ino"] = str(self.ino) if self.ino else None
        return d


ARDUINO = "arduino"


def sketch_id(name: str, toolchain: Optional[str]) -> str:
    """A sketch as a person reads it: its name, and the toolchain that builds it."""
    return f"{name}@{toolchain or ARDUINO}"


class ToolStatus(BaseModel):
    """One program a toolchain module runs, as found: where, and what it says it is."""

    name: str
    path: Optional[str] = None
    found_by: Optional[str] = None  # the env variable that named it, "tools dir", or "PATH"
    version: Optional[str] = None
    ok: bool = False


class ModuleStatus(BaseModel):
    """What a toolchain module says of itself: what it builds, its tools, its problems.
    A module with more to say subclasses it (Arduino's: ``ArduinoStatus``)."""

    id: str
    label: str
    languages: List[str] = Field(default_factory=list)
    families: List[str] = Field(default_factory=list)  # the board families it builds for
    ok: bool = False  # it can build and flash a sketch
    tools: List[ToolStatus] = Field(default_factory=list)
    problems: List[str] = Field(default_factory=list)
    install: Optional[str] = None  # the command that installs it
    can: List[str] = Field(default_factory=list)  # what it does: build, flash, find ports ...
    needs_board: bool = False  # a build names a board (an Arduino FQBN)
    installable: bool = True  # whether that command can install it on this machine

    def tool(self, name: str) -> ToolStatus:
        """One of its tools, by its name."""
        for tool in self.tools:
            if tool.name == name:
                return tool
        raise KeyError(name)


class SuggestedCore(BaseModel):
    """A core the Bench offers a one-click install for."""

    id: str
    label: str


class ArduinoStatus(ModuleStatus):
    """The Arduino module's status: beside its tools, what only arduino-cli has."""

    config_file: Optional[str] = None  # the managed config arduino-cli is given, once it runs
    cores: List[CoreInfo] = Field(default_factory=list)  # what ``core list`` answers
    suggested_cores: List[SuggestedCore] = Field(default_factory=list)


class ToolchainStatus(BaseModel):
    """What ``apothecary firmware validate`` and ``GET /firmware/status`` report: where
    an install puts a tool, and every toolchain module's status, Arduino's first.
    Whether a module can build, its tools and its problems are that module's own."""

    tools_dir: str
    # Each in its module's own shape, and written out in it.
    toolchains: List[SerializeAsAny[ModuleStatus]] = Field(default_factory=list)

    def module(self, module_id: str) -> ModuleStatus:
        """One module's status, by its id."""
        for module in self.toolchains:
            if module.id == module_id:
                return module
        raise KeyError(module_id)


class TaskStatus(str, Enum):
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"


class FirmwareTask(BaseModel):
    """A background toolchain invocation whose output the GUI polls for."""

    id: str
    kind: str
    title: str
    command: List[str]
    port: Optional[str] = None  # the serial port it writes to (upload, flash); None holds none
    status: TaskStatus = TaskStatus.running
    returncode: Optional[int] = None
    started: datetime
    finished: Optional[datetime] = None
    lines: List[str] = Field(default_factory=list)

    def snapshot(self, since: int = 0) -> dict:
        """JSON view carrying only log lines from index ``since`` on."""
        d = self.model_dump(mode="json", exclude={"lines"})
        d["lines"] = self.lines[since:]
        d["next"] = len(self.lines)
        return d


# --- request bodies for the API --------------------------------------------


class ModuleInstallRequest(BaseModel):
    force: bool = False


class InstallRequest(BaseModel):
    version: str = "latest"
    force: bool = False
    cores: List[str] = Field(default_factory=list)
    libraries: List[str] = Field(default_factory=list)

    @field_validator("cores")
    @classmethod
    def _cores(cls, v: List[str]) -> List[str]:
        return [validate_core_id(c) for c in v]


class CoreInstallRequest(BaseModel):
    id: str

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        return validate_core_id(v)


class LibraryInstallRequest(BaseModel):
    names: List[str] = Field(min_length=1)

    @field_validator("names")
    @classmethod
    def _names(cls, v: List[str]) -> List[str]:
        for n in v:
            if not n.strip() or n.startswith("-"):
                raise ValueError(f"not a library name: {n!r}")
        return [n.strip() for n in v]


class CompileRequest(BaseModel):
    # The board an Arduino sketch is built for. A sketch of another module builds
    # for what its project names (a Rust sketch, its chip), and takes none.
    fqbn: Optional[str] = None

    @field_validator("fqbn")
    @classmethod
    def _fqbn(cls, v: Optional[str]) -> Optional[str]:
        return None if v is None else validate_fqbn(v)


class UploadRequest(CompileRequest):
    port: Port
    # A port whose board answered as a printer or a router is flashed only when this
    # asks for it: the flash replaces the firmware that runs the machine.
    replace_machine_firmware: bool = False


class FlashImage(BaseModel):
    offset: str = Field(pattern=r"^0x[0-9A-Fa-f]+$")
    path: str  # relative to the repository root; resolved and bounds-checked by the API


class EsptoolFlashRequest(BaseModel):
    port: Port
    chip: str = "auto"
    baud: int = Field(460800, ge=9600, le=2000000)
    erase: bool = False
    images: List[FlashImage] = Field(min_length=1)
    replace_machine_firmware: bool = False  # as UploadRequest's

    @field_validator("chip")
    @classmethod
    def _chip(cls, v: str) -> str:
        if not re.match(r"^[a-z0-9\-]+$", v):
            raise ValueError(f"not a chip name: {v!r}")
        return v


# --- devices: what is plugged in, what it is, and what should be running --------


class DeviceInfo(BaseModel):
    """One detected serial port, enriched by an esptool probe when available."""

    port: str
    label: str = ""
    vid: Optional[str] = None
    pid: Optional[str] = None
    board_name: Optional[str] = None  # arduino-cli's match, if any
    fqbn: Optional[str] = None
    chip: Optional[str] = None  # e.g. ESP32-D0WD-V3
    revision: Optional[str] = None
    features: List[str] = Field(default_factory=list)
    crystal: Optional[str] = None
    mac: Optional[str] = None
    flash_size: Optional[str] = None
    flash_manufacturer: Optional[str] = None
    probed_at: Optional[datetime] = None
    serial_number: Optional[str] = None
    found_by: Optional[str] = None  # the toolchain module that found the port, and listens to it
    printer: Optional["PrinterInfo"] = None  # a G-code firmware answered M115 on this port

    @property
    def identity(self) -> str:
        """The board's key (``board_key``), which pins and flash records store; the
        port for a board with no key at all.

        A port name is the socket, not the board: the kernel may number the
        same printer ``/dev/ttyUSB0`` after a replug or a reboot and
        ``/dev/ttyUSB1`` before it, while its MAC, its bridge's serial number and
        its bridge's make stay.
        """
        return board_key(self.mac, self.serial_number, self.vid, self.pid) or self.port

    @property
    def names(self) -> set:
        """Every key a pin or a record of this board may hold, in lower case: its MAC
        and its bridge's serial number, and its bridge's make when the bridge has no
        serial number -- so a board probed after it was pinned by its make, or
        flashed before its MAC was read, is still the same board."""
        out = {(self.mac or "").strip().lower(), (self.serial_number or "").strip().lower()}
        if not (self.serial_number or "").strip():
            out.add(usb_make(self.vid, self.pid) or "")
        return out - {""}


class FlashRecord(BaseModel):
    """What Apothecary last put on a device -- the code that *should* be running."""

    identity: str  # the board's key at flash time (DeviceInfo.identity)
    port: str
    mac: Optional[str] = None
    sketch: Optional[str] = None  # its name, what it announces; None for a raw esptool flash
    sketch_id: Optional[str] = None  # which implementation of it (SketchInfo.id)
    toolchain: Optional[str] = None  # the module that built and flashed it
    target: Optional[str] = None  # what a sketch with no FQBN was built for (its chip)
    fqbn: Optional[str] = None
    images: List[str] = Field(default_factory=list)  # esptool: offset:path pairs
    build_sha256: Optional[str] = None  # of the uploaded .bin
    source_sha256: Optional[str] = None  # of the sketch sources at upload time
    flashed_at: datetime
    task_id: Optional[str] = None

    @model_validator(mode="after")
    def _named(self) -> "FlashRecord":
        # A record whose sketch is not named with its toolchain (no ``sketch_id``,
        # or one without ``@``) is an Arduino sketch's: name it ``<name>@arduino``.
        if self.sketch and (not self.sketch_id or "@" not in self.sketch_id):
            self.toolchain = self.toolchain or ARDUINO
            self.sketch_id = sketch_id(self.sketch, self.toolchain)
        return self


class ExpectedFirmware(BaseModel):
    """A FlashRecord compared with the repository as it is now."""

    record: Optional[FlashRecord] = None
    source_changed: bool = False  # sketch edited since it was flashed
    build_changed: bool = False  # a newer build exists that was never uploaded
    sketch_missing: bool = False  # the recorded sketch is no longer under parts/


class ListenResult(BaseModel):
    port: str
    baud: int
    seconds: float
    lines: List[str] = Field(default_factory=list)
    running_sketch: Optional[str] = None  # from an `apothecary <name>: hello` banner
    chip_line: Optional[str] = None  # from the blink sketch's `chip: ...` line


class ProbeRequest(BaseModel):
    port: Port


class ListenRequest(ProbeRequest):
    seconds: float = Field(3.0, ge=0.5, le=15)
    baud: int = Field(115200, ge=300, le=2000000)
    reset: bool = False  # probe first so the boot banner is captured


# --- printers: a G-code firmware (Marlin and kin) on a serial port ----------------


# The dialect a board answers in, as ``PrinterInfo.dialect`` carries it: Marlin's
# G-code on a printer (gcode.py), GRBL's on a router (grbl.py).
MARLIN = "marlin"
GRBL = "grbl"
# The kind of machine each dialect drives (apothecary/jobs.py's machine kinds): what a
# board's kind follows from, once it has answered in one.
MACHINE_OF = {MARLIN: "printer", GRBL: "router"}


class PrinterInfo(BaseModel):
    """What ``M115`` says a board is: firmware, machine, capabilities.

    Parsed from the ``KEY:value`` line and the ``Cap:NAME:0|1`` lines Marlin
    prints after it. ``uuid`` is the build's compiled-in id, shared by every
    board running the same build -- an identity of the firmware, not the
    board, so ``DeviceInfo.identity`` does not use it.
    """

    firmware_name: str
    machine_type: Optional[str] = None
    protocol_version: Optional[str] = None
    source_code_url: Optional[str] = None
    extruder_count: int = 1
    uuid: Optional[str] = None
    capabilities: dict = Field(default_factory=dict)  # Cap:AUTOREPORT_TEMP -> True
    baud: int = 115200
    boot_lines: List[str] = Field(default_factory=list)  # banner captured after the DTR reset
    identified_at: Optional[datetime] = None
    # The G-code dialect the board speaks: Marlin's on a printer (gcode.py), GRBL's on
    # a router (grbl.py). It decides how the board is polled and what may be typed at
    # it; the kind of machine it drives follows from it (``machine``).
    dialect: str = MARLIN

    @computed_field
    @property
    def machine(self) -> str:
        """The kind of machine the board drives (apothecary/jobs.py's machine kinds),
        read from its dialect alone: what decides which operations it offers and what
        its Machine shows. In the board's record and its JSON as any field is."""
        return MACHINE_OF.get(self.dialect, MACHINE_OF[MARLIN])


class Heater(BaseModel):
    actual: float
    target: float = 0.0
    power: Optional[int] = None  # PWM duty from the `@:` field


class Spindle(BaseModel):
    """A router's spindle: the speed its controller reports, the one programmed, and
    whether it is on (``M3``/``M4`` in the parser state)."""

    rpm: float = 0.0
    target: float = 0.0
    on: bool = False


class PrinterStatus(BaseModel):
    """One poll of a machine: a printer's temperatures, position, endstops and SD
    progress, or a router's controller state, positions, spindle and pins.

    ``state`` is drawn from the garage site's ``PRINTER_STATUSES`` (idle,
    printing, offline, maintenance) or, for a router, its ``ROUTER_STATUSES``
    (idle, running, hold, alarm, offline), so a node bound to this port can take
    it verbatim; ``heating`` is folded into ``printing``/``idle`` by whether
    an SD print is in progress. ``dialect`` says which fields a poll fills.
    """

    port: str
    polled_at: datetime
    state: str = "idle"
    hotends: List[Heater] = Field(default_factory=list)
    bed: Optional[Heater] = None
    position: Optional[dict] = None  # {"x":..,"y":..,"z":..,"e":..} from M114
    endstops: dict = Field(default_factory=dict)  # x_min -> "open" | "TRIGGERED"
    filament_present: Optional[bool] = None  # M119's `filament:` line, when a runout sensor exists
    sd_printing: bool = False
    sd_progress: Optional[float] = None  # 0..1, from M27
    print_time_s: Optional[int] = None  # from M31
    raw: List[str] = Field(default_factory=list)  # every line the poll received, for the log
    # A poll made while a job streams to the machine asks for temperatures and position
    # only (``gcode.poll_printer``): the fields it did not ask for are the last full
    # poll's, each named here with when it was read, e.g. {"endstops": <time>}.
    held: Dict[str, datetime] = Field(default_factory=dict)
    synced: List[dict] = Field(default_factory=list)  # scene nodes this poll updated (api.py)
    job: Optional[dict] = None  # a long exchange holding the port (a bed probe): kind, stage, since
    poll: Optional[str] = None  # its id in the evidence log (apothecary/evidence), when kept there
    # A router's poll (grbl.py): the controller's own state word (Idle, Run, Hold:0,
    # Jog, Alarm, Home ...), its positions in machine and work coordinates and the
    # offset between them, the spindle, the feed, the input pins the report says
    # are on (X, Y, Z limits, P probe, D door, H hold), the alarm's number while
    # it is in one, and the feed, rapid and spindle overrides, each a percentage.
    dialect: str = MARLIN
    machine_state: Optional[str] = None
    work_position: Optional[dict] = None
    work_offset: Optional[dict] = None
    spindle: Optional[Spindle] = None
    feed: Optional[float] = None
    pins: List[str] = Field(default_factory=list)
    alarm: Optional[int] = None
    alarm_text: Optional[str] = None  # the alarm in the dialect's words
    overrides: Optional[dict] = None
    # What the machine's state asks of a person, so it is read from the state and not
    # from a line of the log. ``refused``: the last control line this port refused or its
    # board objected to -- {"command", "said", "at"} -- until one goes. ``todo``: what must
    # be done before the machine moves again, in the dialect's words (a router in alarm).
    # ``homing``: for each axis of a router, which way a home will seek, how fast and how
    # far, and whether its switch has been seen and the axis jogged that way (grbl.py).
    refused: Optional[dict] = None
    todo: List[str] = Field(default_factory=list)
    homing: Optional[List[dict]] = None
    # Where the tool is in the machine's own working volume, each axis counted up from
    # its low end: what a scene places the tool by. A printer's is its position; a
    # router's is worked out from its machine position, each axis by the way its
    # controller says it homes and how far it travels (grbl.in_volume). ``work_origin``
    # is where a router's work zero stands in the same volume, and ``travel`` the volume
    # as the controller has it. None while a router's settings have not been read.
    tool_position: Optional[dict] = None
    work_origin: Optional[dict] = None
    travel: Optional[dict] = None
    # A router's settings for its rotary as last read, beside the kit's: ``set`` and a row
    # for each of $103, $113, $123 (``grbl.rotary_set``). None until its settings are read.
    rotary: Optional[dict] = None

    @property
    def heating(self) -> bool:
        return any(h.target > 0 and h.actual < h.target - 3 for h in [*self.hotends, self.bed] if h)


class PrinterQueryRequest(ProbeRequest):
    command: str = Field(min_length=2, max_length=16)


class PrinterControlArmRequest(ProbeRequest):
    armed: bool = True
    ttl_s: float = Field(300.0, ge=10, le=3600)


class PrinterControlRequest(ProbeRequest):
    command: str = Field(min_length=2, max_length=80)


class PrinterJogRequest(ProbeRequest):
    """One relative move of one axis: so many mm (signed) at a feed in mm/min. Bounded
    again by the port's dialect, as the lines it becomes are."""

    # A is a router's rotary, and ``mm`` its turn in degrees, bounded by its dialect.
    axis: Literal["X", "Y", "Z", "A", "x", "y", "z", "a"]
    mm: float = Field(ge=-600, le=600)
    feed: int = Field(ge=10, le=12000)


class PlateRequest(ProbeRequest):
    """A touch plate's thickness as measured, in mm (grbl.PLATE_MAX_MM at most)."""

    thickness_mm: float = Field(gt=0, le=50)


class PrinterQueryResult(BaseModel):
    port: str
    command: str
    lines: List[str] = Field(default_factory=list)
    queried_at: datetime


class BedReading(BaseModel):
    """What a dialect's reading of its bed holds, before the board's and the port's
    words go on it (``LevelingRecord``): a printer's stored mesh as Marlin prints
    it, or a router's table probed at each point of a grid (``grbl.probe_table``)."""

    method: str  # "probe" (G29 then read), "read" (M420 V only), "G38.2" (a router's table)
    mesh: List[List[float]] = Field(default_factory=list)  # rows from the front, each left to right
    subdivided: Optional[List[List[float]]] = None
    stats: dict = Field(default_factory=dict)  # gcode.mesh_stats
    leveling_on: Optional[bool] = None  # Marlin's: whether the mesh is applied
    probe_offset: Optional[dict] = None  # Marlin's: M851
    hotend_c: Optional[float] = None
    bed_c: Optional[float] = None
    # Where the grid lies, min and max x and y in mm from the front-left corner, so the
    # relief is drawn and the plane fitted where it was probed: a router's in its working
    # area (mpos + travel); a printer's from the points its probe said it touched
    # (`points`), and without them none, its grid placed by estimate.
    area: Optional[dict] = None
    # A printer's probe's points as Marlin said them (G29 V3): x and y where the probe
    # stood, in bed coordinates, and the height read; none for a read of the stored mesh.
    points: Optional[List[List[float]]] = None
    lines: List[str] = Field(default_factory=list)  # everything the firmware said, for the log


class LevelingRecord(BedReading):
    """One reading of a machine's bed: the mesh, what it means, and the conditions --
    a printer's bed, or a router's table map."""

    id: str
    port: str  # where it was taken; whose it is is ``board``
    # The board that took it, by its key (occupants.key_of), and the kind of machine
    # it drives: a reading is listed for that board alone, wherever it is plugged in.
    board: str = Field(min_length=1)
    machine: str = Field(min_length=1)
    at: datetime
    firmware: Optional[str] = None
    note: Optional[str] = None


class TableGrid(BaseModel):
    """A router's table map: the grid of points probed, inside the working area."""

    rows: int = Field(3, ge=2, le=9)  # front to back
    cols: int = Field(3, ge=2, le=9)  # left to right
    inset: float = Field(20.0, ge=0, le=250)  # mm in from the working area's edges
    feed: int = Field(200, ge=10, le=500)  # the probe's, mm/min; the dialect caps it too


class LevelingRequest(ProbeRequest):
    probe: bool = True  # False: read the stored mesh without probing (a printer's)
    note: Optional[str] = Field(None, max_length=200)
    grid: Optional[TableGrid] = None  # a router's grid; left out, three by three
    # Probe hot, a printer's: the bed heated to this first (M190) and held this long, then
    # probed `times` over, and turned off after; none, probed as it stands.
    heat_c: Optional[float] = Field(None, gt=0, le=130)
    soak_s: float = Field(0.0, ge=0, le=3600)
    times: int = Field(1, ge=1, le=2)


class PrintFile(BaseModel):
    """A G-code file kept on the host, ready to stream to a printer."""

    id: str
    name: str
    size: int
    sha256: Optional[str] = None  # of its bytes; None when its description has none
    lines: int  # the lines that would be sent: comments and blanks dropped
    uploaded_at: datetime
    problems: List[str] = Field(default_factory=list)  # why it may not be sent, if it may not
    # The kind of machine it was kept for, "printer" or "router": it is sent to that
    # kind alone.
    machine: str = Field(min_length=1)


# A kept print file's id: its keeping time and its name's stem, so never a dot first
# (no hidden file, no "." or ".."), and no separator.
PRINT_FILE_ID = r"^[A-Za-z0-9_][A-Za-z0-9_.\-]{0,119}$"


class PrintRequest(ProbeRequest):
    file_id: str = Field(..., pattern=PRINT_FILE_ID)
    # The part or piece the print makes: a node's path in the printer's site.
    part: Optional[str] = Field(None, pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.\-]{0,199}$")


class PrinterIdentifyRequest(ProbeRequest):
    baud: int = Field(115200, ge=300, le=2000000)
    reset: bool = False  # reboot the board to capture its banner -- never mid-print
    # Ask only a board nothing here knows to be printing (a printer's Pin asks once);
    # one that may be busy is refused, 409, with why, and nothing is sent.
    if_idle: bool = False


# --- bindings: which board is which scene node -----------------------------------

MAC_RE = re.compile(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$")
USB_SERIAL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{2,63}$")  # an FTDI's A1B2C3D4, a CP210x's


def validate_identity(value: str) -> str:
    """A ``DeviceInfo.identity``: a MAC or a USB bridge's make (each normalised to
    lower case), a serial port, or a USB bridge's serial number."""
    v = value.strip()
    if MAC_RE.match(v.lower()) or USB_MAKE_RE.match(v.lower()):
        return v.lower()
    if PORT_RE.match(v):
        return v
    if USB_SERIAL_RE.match(v):
        return v
    raise ValueError(
        f"not a device identity (MAC, serial port, USB serial number or usb:vid:pid): {value!r}"
    )


class ManualBinding(BaseModel):
    """A device the user pinned to a scene node, overriding the by-sketch rule."""

    site: str
    path: str  # dotted node path, as GET /sites/{name}/nodes/{path}/stl addresses it
    identity: str  # the board's key (DeviceInfo.identity), or a port typed by hand
    bound_at: datetime
    # The kind of machine its board answered as ("printer", "router"), once it has:
    # a board on the pin's port that answers as another kind is another board.
    kind: Optional[str] = None


class NodeBinding(BaseModel):
    """One scene node that (could) have a board, and which board that is right now.

    ``binding_source`` says how ``device`` was chosen: ``manual`` (pinned by
    the user), ``sketch`` (the last board Apothecary flashed this node's
    sketch onto), or ``None`` when nothing has been flashed yet. ``device``
    is ``None`` when the chosen board is not currently plugged in;
    ``note`` says why.
    """

    path: str
    name: str
    part_ref: Optional[str] = None
    sketch_ref: Optional[str] = None
    sketch: Optional[str] = None  # resolved sketch name
    baud: int = 115200
    display: Optional[DisplaySpec] = None
    binding_source: Optional[str] = None  # "manual" | "sketch" | None
    identity: Optional[str] = None
    device: Optional[DeviceInfo] = None
    expected: Optional[ExpectedFirmware] = None
    candidates: List[str] = Field(default_factory=list)  # other ports running the same sketch
    printer_status: Optional[PrinterStatus] = None  # last poll of a bound printer, if any
    note: Optional[str] = None


class DeviceAttachRequest(BaseModel):
    identity: str

    @field_validator("identity")
    @classmethod
    def _identity(cls, v: str) -> str:
        return validate_identity(v)


# DeviceInfo names PrinterInfo before it is defined; finish the model now that it is.
DeviceInfo.model_rebuild()


# --- a heater loop's requests (firmware/loops.py) ------------------------------------------


class LoopRequest(ProbeRequest):
    """Which loop of the printer on ``port``: a hotend by its number, or the bed."""

    heater: Literal["hotend", "bed"] = "hotend"
    index: int = Field(0, ge=0, le=7)


class LoopPlanRequest(LoopRequest):
    """An experiment on a loop as a page has it so far, to ask whether it would start
    (``can.can_tune``): its ceiling and its longest time may not be stated yet, and the
    answer says so; every bound is ``firmware.loops.plan``'s to say."""

    kind: Literal["step", "autotune", "perturbation"]
    ceiling_c: Optional[float] = None
    max_duration_s: Optional[float] = None
    sample_period_s: Optional[float] = None
    base_c: Optional[int] = None
    step_c: Optional[int] = None
    settle_s: Optional[float] = None
    after_s: Optional[float] = None
    target_c: Optional[int] = None
    cycles: Optional[int] = None
    centre_c: Optional[int] = None
    amplitude_c: Optional[int] = None
    period_s: Optional[float] = None
    periods: Optional[int] = None


class LoopExperimentRequest(LoopRequest):
    """An experiment on a loop. The ceiling and the longest it may run are said by the
    caller, every time; what each kind takes is ``firmware.loops.plan``'s."""

    kind: Literal["step", "autotune", "perturbation"]
    ceiling_c: float = Field(..., gt=0)
    max_duration_s: float = Field(..., gt=0)
    sample_period_s: float = Field(1.0, ge=0.5, le=10)
    base_c: Optional[int] = None  # a step's temperature before it
    step_c: Optional[int] = None  # and how far it steps
    settle_s: Optional[float] = None  # the time at the first target before the step or the wave
    after_s: Optional[float] = None  # a step's time after it
    target_c: Optional[int] = None  # an autotune's target
    cycles: Optional[int] = None  # an autotune's cycles
    centre_c: Optional[int] = None  # a perturbation's middle
    amplitude_c: Optional[int] = None  # its half swing
    period_s: Optional[float] = None  # its period
    periods: Optional[int] = None  # how many


class LoopGainsRequest(LoopRequest):
    kp: float = Field(..., ge=0)
    ki: float = Field(..., ge=0)
    kd: float = Field(..., ge=0)


class LoopSaveRequest(ProbeRequest):
    # The board's memory is written only when this says so, in these words.
    write_board_memory: bool = False


class LoopDocumentRequest(BaseModel):
    experiment_id: str = Field(..., pattern=r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,119}$")
    rule: Optional[str] = "simc"
    kind: Literal["p", "pi", "pid"] = "pi"
    closed_loop_time: Optional[float] = Field(None, gt=0)
    read_board: bool = False  # the gains the board holds read now (M503), as on_machine
