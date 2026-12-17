"""Devices: what is plugged in, what it is, what should be running, and what it says.

Views of one board, kept separate so the GUI can show where they disagree:

* **Detected** -- each toolchain module's own finding (``scan_ports``):
  ``arduino-cli board list`` for Arduino, pyserial's port list for Rust. A
  port two find is the first one's, and is listened to by it.
* **Probed** -- ``esptool flash_id``: chip model, revision, MAC, flash size.
  Resets the board afterwards, which is what makes the boot banner appear.
* **Expected** -- the ``FlashRecord`` Apothecary wrote when it last uploaded
  to that MAC (or port), compared against the sketch as it is *now*.
* **Observed** -- serial output via the monitor of the module that found the
  port (``arduino-cli monitor``, or Apothecary's own pyserial monitor for
  Rust, ``serial_monitor.py``); a sketch that prints ``apothecary <name>:
  hello`` at boot identifies itself.
* **Identified** -- for a board running a G-code firmware (a printer's
  mainboard, a router's controller), ``M115`` then ``$I`` over a held-open link
  (``gcode.py``, ``grbl.py``): firmware name, machine type, capabilities, and
  the dialect it answered in. Cached like a probe; polled for temperatures,
  positions and progress afterwards.

Records live in the state folder's ``firmware-state.json``
(``apothecary/state_folder.py`` says where the folder is): machine state, not
repository state, so it is never committed. A print streamed from here is a job
(``apothecary/jobs.py``), kept beside them.

A probe's or an identification's record is kept under its port's name, and a
port's name moves: the kernel numbers ports in the order it meets them. So the
record is read in one place, ``FirmwareState.cached_device``, and counts only
for the board the port list finds on that port now; any other board there is
one nothing has probed or identified.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import subprocess
import threading
import time
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Callable, Dict, Iterator, List, Optional, Tuple

try:  # the state file's cross-process lock
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None
try:
    import msvcrt
except ImportError:
    msvcrt = None

from .. import jobs, state_folder, surfaces
from ..preview import Preview, for_machine
from ..preview import of as preview_of
from ..preview.moves import split_comments
from ..preview.process import OPERATION_COMMENT
from ..projects.parts.skeleton import ROOT
from ..stamped import claim, stamp
from ..stays_local import subprocess_env
from . import can, dialects, gcode, grbl, occupants, readings, serial_monitor
from .models import (
    PRINT_FILE_ID,
    USB_MAKE_RE,
    BedReading,
    BoardInfo,
    DeviceInfo,
    ExpectedFirmware,
    FlashRecord,
    LevelingRecord,
    ListenResult,
    ManualBinding,
    PrinterInfo,
    PrinterQueryResult,
    PrintFile,
    SketchInfo,
    TableGrid,
    usb_make,
)
from .sketches import find_sketch
from .toolchains import (
    ArduinoCli,
    Esptool,
    PortHeld,
    ToolchainError,
    get_esptool,
)

BANNER_RE = re.compile(r"apothecary\s+([A-Za-z0-9_.\-]+):\s*hello")
CHIP_LINE_RE = re.compile(r"^chip:\s+(.+)$")
ESP_VENDORS = ("esp32", "esp8266")  # arduino-cli vendor prefixes esptool can talk to


def is_espressif_fqbn(fqbn: str) -> bool:
    return fqbn.split(":", 1)[0] in ESP_VENDORS


# --- which board holds a port now ----------------------------------------------------

# The serial engine's own port list (pyserial's, read in this process: nothing is
# opened and no process is started) is cheap enough for a poll to ask. It is kept
# this long, so the several questions one poll asks are one reading, gone before
# the next poll and long before a hand can swap two boards.
PORTS_TTL = 0.5
_PORTS: Optional[tuple] = None  # (monotonic time, {port: BoardInfo})


def ports_now() -> Dict[str, BoardInfo]:
    """What the serial engine's port list finds on each port right now. A port
    found holding another board than it last held forgets the last one first
    (``forget_port``); a port it no longer finds lets go of its link
    (``_unplugged``)."""
    global _PORTS
    now = time.monotonic()
    if _PORTS and now - _PORTS[0] < PORTS_TTL:
        return _PORTS[1]
    try:
        listed = {b.port: b for b in serial_monitor.list_ports()}
    except (ToolchainError, OSError):
        _PORTS = (now, {})  # a list that cannot be read finds nothing: all is kept
        return {}
    _PORTS = (now, listed)
    _notice(listed)
    return listed


# --- a port that changes hands ---------------------------------------------------------

# What the port list last found on each port, kept while the port is empty: a board
# unplugged and plugged back in is the same board, and keeps what is held for it;
# another board found there is told nothing of the last one's.
_HELD_BY: Dict[str, dict] = {}
_HELD_LOCK = threading.Lock()


def _notice(listed: Dict[str, BoardInfo]) -> None:
    changed = []
    with _HELD_LOCK:
        for port, board in listed.items():
            was, now = _HELD_BY.get(port), _sighting(board)
            _HELD_BY[port] = now
            if was is not None and was != now:
                changed.append(port)
        emptied = [port for port in _HELD_BY if port not in listed]
    for port in changed:
        forget_port(port)
    for port in emptied:
        _unplugged(port)


def _unplugged(port: str) -> None:
    """The port list no longer finds the board it found on ``port``: an idle link to
    it is closed and its latch dropped. A link left open to a device that has gone
    holds its device node, so the board plugged back in comes up under the next
    name (``/dev/ttyUSB1`` for ``/dev/ttyUSB0``), and nothing else notices while
    nothing polls it. Its last poll and its log are kept for its return; a job's
    link is the job's, which fails on its own."""
    try:
        gcode.get_printer_links().close(port)
    except PortHeld:
        pass


gcode.PORT_LIST_READ = ports_now


def forget_port(port: str) -> None:
    """Let go of everything held in memory for the board that was on ``port``: its
    last poll, a job of it that has finished, its link, its control latch and its
    comms log. Every cache this package keys by a port is named here. A job still
    running is left to fail on its own, its board gone; the records on disk are
    ``FirmwareState``'s, which reads them against the port list itself."""
    _LAST_STATUS.pop(port, None)
    readings.forget(port)
    for held in (_PRINTS, _LEVELING):
        job = held.get(port)
        if job is not None and job.finished is not None:
            held.pop(port, None)
    gcode.get_printer_links().forget(port)


def board_on(port: str) -> Optional[BoardInfo]:
    """The board the port list finds on ``port`` right now, under that name or
    another name of the same device node (a udev name, ``/dev/serial/by-id/...``);
    None when it finds nothing there."""
    listed = ports_now()
    if port in listed or not port.startswith("/"):
        return listed.get(port)
    real = os.path.realpath(port)
    return next((b for name, b in listed.items() if os.path.realpath(name) == real), None)


def _usb_id(value: Optional[str]):
    """A USB vendor or product id as a number: arduino-cli writes ``0x1A86`` where
    pyserial writes ``0x1a86``. One that is no number is compared as written."""
    text = (value or "").strip().lower()
    try:
        return int(text, 16) if text else None
    except ValueError:
        return text


def usb_identity(board) -> tuple:
    """What tells one USB bridge from another, whichever module read it: vendor,
    product and serial number. Two of one model with no serial number, or with the
    generic one, are the same here; the port list's own word, which names the
    socket too, tells those apart (``FirmwareState.cached_device``)."""
    serial_number = (board.serial_number or "").strip().lower()
    return (_usb_id(board.vid), _usb_id(board.pid), serial_number)


def _sighting(board: BoardInfo) -> dict:
    """What the port list says of a port, as it is kept beside the port's record."""
    return {
        "vid": board.vid,
        "pid": board.pid,
        "serial_number": board.serial_number,
        "location": board.location,
    }


# --- persistent state -------------------------------------------------------------


def state_file() -> Path:
    return state_folder.state_dir() / "firmware-state.json"


class _StateLock:
    """One writer at a time across threads *and* processes: the server and a CLI
    command (`firmware printer`, `upload`) both write the state file, and two
    read-modify-writes interleaved would drop each other's pins."""

    def __init__(self, path: Path):
        self.path = path
        self._thread = threading.Lock()
        self._fd: Optional[int] = None

    def __enter__(self):
        self._thread.acquire()
        try:
            state_folder.private_folder(self.path.parent)
            self._fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
            if fcntl is not None:
                fcntl.flock(self._fd, fcntl.LOCK_EX)
            elif msvcrt is not None:  # pragma: no cover - Windows
                msvcrt.locking(self._fd, msvcrt.LK_LOCK, 1)
        except BaseException:
            self._thread.release()
            raise
        return self

    def __exit__(self, *exc):
        try:
            if self._fd is not None:
                if fcntl is not None:
                    fcntl.flock(self._fd, fcntl.LOCK_UN)
                elif msvcrt is not None:  # pragma: no cover - Windows
                    msvcrt.locking(self._fd, msvcrt.LK_UNLCK, 1)
                os.close(self._fd)
                self._fd = None
        finally:
            self._thread.release()


class FirmwareState:
    """Flash records, cached probes and node bindings: one JSON file, read fresh on every use."""

    def __init__(self, path: Optional[Path] = None):
        self.path = path or state_file()
        self._lock = _StateLock(self.path.with_suffix(".lock"))

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            data = {}
        except (OSError, json.JSONDecodeError):
            # Never written over: the next save would have erased every pin and
            # flash record in it. Kept beside the new file for the person.
            aside = self.path.with_name(f"{self.path.name}.unreadable-{int(time.time())}")
            try:
                self.path.replace(aside)
            except OSError:
                pass
            data = {}
        data.setdefault("flashes", [])
        data.setdefault("devices", {})
        data.setdefault("seen", {})
        data.setdefault("bindings", [])
        data.setdefault("plates", {})
        data.setdefault("cautioned", {})
        return data

    def _save(self, data: dict) -> None:
        state_folder.write_whole(self.path, json.dumps(data, indent=2, default=str))

    def plate(self, board: str) -> Optional[float]:
        """The touch plate's thickness kept for ``board``, in mm; None when none is."""
        value = self._load()["plates"].get(board)
        return float(value) if value is not None else None

    def set_plate(self, board: str, mm: float) -> None:
        with self._lock:
            data = self._load()
            data["plates"][board] = round(float(mm), 2)
            self._save(data)

    def cautioned(self, board: str) -> Optional[str]:
        """When the caution was acknowledged for ``board``; None when it never was."""
        return self._load()["cautioned"].get(board)

    def set_cautioned(self, board: str, read: bool = True) -> None:
        """Keep that the caution was acknowledged for ``board``, or forget that it was."""
        with self._lock:
            data = self._load()
            if read:
                data["cautioned"].setdefault(board, datetime.now(timezone.utc).isoformat())
            else:
                data["cautioned"].pop(board, None)
            self._save(data)

    def record_flash(self, record: FlashRecord) -> None:
        with self._lock:
            data = self._load()
            data["flashes"].append(record.model_dump(mode="json"))
            data["flashes"] = data["flashes"][-200:]
            self._save(data)

    def flashes(self) -> List[FlashRecord]:
        return [FlashRecord(**f) for f in self._load()["flashes"]]

    def last_flash(self, device: DeviceInfo) -> Optional[FlashRecord]:
        """The newest record of what was flashed to ``device``: one kept under any of
        its keys, as a pin is told (``bindings.same_device``). A key by make shared
        with a twin on the machine now names neither, and counts for neither."""
        from .bindings import same_device

        make = None if (device.serial_number or "").strip() else usb_make(device.vid, device.pid)
        shared = make is not None and any(
            other != device.port and occupants.key_of(seen) == make
            for other, seen in ports_now().items()
        )
        newest: Optional[FlashRecord] = None
        for rec in self.flashes():
            if shared and rec.identity.lower() == make:
                continue
            if same_device(rec.identity, device.port, device):
                if newest is None or rec.flashed_at >= newest.flashed_at:
                    newest = rec
        return newest

    def flashed_to(self, port: str) -> Optional[FlashRecord]:
        """The newest record of a flash made through ``port``, whichever board took it:
        what a simulated devkit, which is its port, runs."""
        records = [rec for rec in self.flashes() if rec.port == port]
        return max(records, key=lambda rec: rec.flashed_at, default=None)

    def last_found(
        self, identity: str
    ) -> Tuple[Optional[str], Optional[DeviceInfo], Optional[dict]]:
        """Where the board ``identity`` names was last found: the port, its record
        there and what the port list said of that port; Nones for a board never
        found. Read whether or not it is plugged in now (``cached_device`` is not)."""
        data = self._load()
        wanted = identity.strip().lower()
        for port, raw in data["devices"].items():
            try:
                device = DeviceInfo(**raw)
            except (TypeError, ValueError):
                continue
            if wanted in device.names or port == identity:
                return port, device, data["seen"].get(port)
        for port, seen in data["seen"].items():
            if wanted == (seen.get("serial_number") or "").strip().lower():
                return port, None, seen
        return None, None, None

    def remember_device(self, device: DeviceInfo) -> None:
        """Keep ``device`` as the record of the board on its port, beside what the
        port list says holds the port at this moment (``board_on``): the record is
        that board's, and counts for no other (``cached_device``)."""
        seen = board_on(device.port)
        kind = machine_kind(device)
        with self._lock:
            data = self._load()
            data["devices"][device.port] = device.model_dump(mode="json")
            if seen is not None:
                data["seen"][device.port] = _sighting(seen)
            else:
                data["seen"].pop(device.port, None)
            # A pin of this board learns the kind of machine its board answered as, the
            # first time it answers: a board answering as another kind later is another.
            if kind is not None:
                from .bindings import same_device

                for pin in data["bindings"]:
                    if pin.get("kind") is None and same_device(
                        pin["identity"], device.port, device
                    ):
                        pin["kind"] = kind
            self._save(data)

    def cached_device(self, port: str) -> Optional[DeviceInfo]:
        """The record of the board on ``port``; None when there is none, or when the
        port list finds another board on the port now.

        A record is kept under a port's name, and the name is the socket's turn in
        a queue, not the board: so it is read only here, and counts while the port
        list says of the port what it said when the record was written. A record
        written without that (before it was kept, or for a port the list did not
        hold) is compared by its own vendor, product and serial number. A port the
        list finds nothing on keeps its record: it says what board was last there,
        which is what marks an unplugged printer's node offline, and nothing can be
        sent to a board that is not there.
        """
        data = self._load()
        raw = data["devices"].get(port)
        if not raw:
            return None
        device = DeviceInfo(**raw)
        now = board_on(port)
        if now is None:
            return device
        seen = data["seen"].get(port)
        if seen is not None:
            return device if seen == _sighting(now) else None
        return device if usb_identity(device) == usb_identity(now) else None

    # -- node bindings: a device the user pinned to a (site, node path) ----------

    def set_binding(
        self, site: str, path: str, identity: str, kind: Optional[str] = None
    ) -> ManualBinding:
        """Pin ``identity`` to the node, its board of ``kind`` when that is known;
        replaces any earlier pin for that node, and goes after every other pin, so
        the pins are kept in the order they were made."""
        binding = ManualBinding(
            site=site,
            path=path,
            identity=identity,
            bound_at=datetime.now(timezone.utc),
            kind=kind,
        )
        with self._lock:
            data = self._load()
            data["bindings"] = [
                b for b in data["bindings"] if not (b["site"] == site and b["path"] == path)
            ]
            data["bindings"].append(binding.model_dump(mode="json"))
            self._save(data)
        return binding

    def clear_binding(self, site: str, path: str) -> bool:
        """Drop the pin for the node; ``False`` if there was none."""
        with self._lock:
            data = self._load()
            before = len(data["bindings"])
            data["bindings"] = [
                b for b in data["bindings"] if not (b["site"] == site and b["path"] == path)
            ]
            if len(data["bindings"]) == before:
                return False
            self._save(data)
            return True

    def move_bindings(self, site: str, old: str, new: str) -> List[str]:
        """Each pin of ``site`` to the node ``old`` or to anything inside it, pinned to
        the same place under ``new`` instead (a node renamed, ``apothecary/renames.py``),
        in its order and with when it was made; the paths it is pinned to now."""
        moved: List[str] = []
        with self._lock:
            data = self._load()
            for b in data["bindings"]:
                path = b.get("path") or ""
                if b.get("site") != site or not (path == old or path.startswith(old + ".")):
                    continue
                b["path"] = new + path[len(old) :]
                moved.append(b["path"])
            if moved:
                self._save(data)
        return moved

    def bindings(self, site: Optional[str] = None) -> List[ManualBinding]:
        rows = [ManualBinding(**b) for b in self._load()["bindings"]]
        return [b for b in rows if site is None or b.site == site]


_STATE: Optional[FirmwareState] = None


def get_state() -> FirmwareState:
    global _STATE
    if _STATE is None:
        _STATE = FirmwareState()
    return _STATE


# --- hashes: what was built, what is in the tree ------------------------------------


def source_sha256(sketch: SketchInfo) -> str:
    """Hash of every source file of the sketch, as its toolchain module names them:
    its folder's files but the sidecar, build output, and any sketch nested in it
    (the Rust ``esp32_blink`` inside the Arduino one's folder is not its source)."""
    from .modules import module_for
    from .sketches import nested_sketch_folders

    h = hashlib.sha256()
    for f in module_for(sketch).source_files(sketch, nested_sketch_folders(sketch, ROOT)):
        h.update(str(f.relative_to(sketch.path)).encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def build_binary(sketch: SketchInfo, build_dir: Path) -> Optional[Path]:
    """What a build of ``sketch`` in ``build_dir`` wrote to flash, its module says where."""
    from .modules import module_for

    return module_for(sketch).artifact(sketch, build_dir)


def file_sha256(path: Optional[Path]) -> Optional[str]:
    if not path or not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_flash_record(
    port: str,
    sketch: Optional[SketchInfo],
    fqbn: Optional[str],
    build_dir: Optional[Path] = None,
    images: Optional[List[str]] = None,
    task_id: Optional[str] = None,
    state: Optional[FirmwareState] = None,
) -> FlashRecord:
    state = state or get_state()
    cached = state.cached_device(port)
    mac = cached.mac if cached else None
    return FlashRecord(
        # The key a pin made now would store: the board's, from its record or the
        # scan, or the port while a twin of its bridge is on the machine.
        identity=stable_identity(port, state),
        port=port,
        mac=mac,
        sketch=sketch.name if sketch else None,
        sketch_id=sketch.id if sketch else None,
        toolchain=sketch.toolchain if sketch else None,
        target=sketch.target if sketch and not fqbn else None,
        fqbn=fqbn,
        images=images or [],
        build_sha256=file_sha256(build_binary(sketch, build_dir)) if sketch and build_dir else None,
        source_sha256=source_sha256(sketch) if sketch else None,
        flashed_at=datetime.now(timezone.utc),
        task_id=task_id,
    )


def expected_firmware(
    device: DeviceInfo, build_root: Path, state: Optional[FirmwareState] = None
) -> ExpectedFirmware:
    state = state or get_state()
    if device.printer is not None:
        # A board that answers as a printer or a router runs its own G-code firmware,
        # which nothing here flashes: whatever a devkit on its port was last flashed
        # with is not what it should run.
        return ExpectedFirmware()
    record = state.last_flash(device)
    if record is None:
        return ExpectedFirmware()
    out = ExpectedFirmware(record=record)
    if record.sketch:
        sketch = find_sketch(record.sketch_id or record.sketch, ROOT)
        if sketch is None:
            out.sketch_missing = True
        else:
            if record.source_sha256 and source_sha256(sketch) != record.source_sha256:
                out.source_changed = True
            current = file_sha256(build_binary(sketch, build_root / sketch.id))
            if current and record.build_sha256 and current != record.build_sha256:
                out.build_changed = True
    return out


# --- detected + probed -------------------------------------------------------------


# ``arduino-cli board list`` takes ~2 s; the viewer's board model, a Machine
# and the Bench each ask for it, often within a second of one another. A short-lived cache of the raw scan (cached probes are merged
# afresh each call) turns those into one scan. Long enough to coalesce a
# page's requests, short enough that a replug shows on the next click. Its age
# counts from when the scan ended: a scan as long as this would otherwise be
# stale before anyone could read it.
SCAN_TTL = 2.0
_SCAN: Optional[tuple] = None  # (monotonic time, cli, boards)


def _scan_modules():
    """Every toolchain module's ports, each port the first finder's (``found_by``).

    A module that finds none (not installed, or it does not) is passed over;
    when none finds any, the first one's refusal is the answer -- arduino-cli's
    "not installed", when Rust is not installed either.
    """
    from .modules import modules

    found: Dict[str, BoardInfo] = {}
    refusals: List[ToolchainError] = []
    answered = False
    for module in modules():
        try:
            boards = module.ports()
        except ToolchainError as exc:
            refusals.append(exc)
            continue
        if boards is None:
            continue
        answered = True
        for b in boards:
            if b.port not in found:
                found[b.port] = b.model_copy(update={"found_by": module.id})
    if not answered:
        if refusals:
            raise refusals[0]
        raise ToolchainError(
            "nothing finds ports: install arduino-cli (`apothecary firmware install`) or "
            "Rust for the ESP32 (`apothecary firmware install --rust-esp32`)"
        )
    return sorted(found.values(), key=lambda b: b.port)


def scan_ports(cli: Optional[ArduinoCli] = None, fresh: bool = False, any_age: bool = False):
    """The ports the toolchain modules find; with ``cli``, that arduino-cli's alone.
    ``any_age`` takes the newest scan however old it is, and scans only when there
    is none."""
    global _SCAN
    key = cli if cli is not None else "modules"
    now = time.monotonic()
    if not fresh and _SCAN and _SCAN[1] is key and (any_age or now - _SCAN[0] < SCAN_TTL):
        return _SCAN[2]
    if cli is not None:
        boards = [b.model_copy(update={"found_by": "arduino"}) for b in cli.board_list()]
    else:
        boards = _scan_modules()
    _SCAN = (time.monotonic(), key, boards)
    return boards


def found_by(port: str) -> Optional[str]:
    """The module that found ``port`` in the latest scan (a fresh one if there is none)."""
    try:
        boards = _SCAN[2] if _SCAN else scan_ports()
    except ToolchainError:
        return None
    return next((b.found_by for b in boards if b.port == port), None)


def detected_devices(
    cli: Optional[ArduinoCli] = None,
    state: Optional[FirmwareState] = None,
    fresh: bool = False,
    any_age: bool = False,
) -> List[DeviceInfo]:
    """Every serial port the toolchain modules find, merged with the record of the
    board on it: a record of another board (``FirmwareState.cached_device``, and
    here the scan's own vendor, product and serial number) is left out.

    ``fresh`` bypasses the short scan cache (an explicit rescan button); ``cli``
    asks that arduino-cli alone. ``any_age`` reads the newest scan however old,
    starting none once one has been made, which the ring's machines need at once:
    a board on a port the serial engine's list found and no longer finds is left
    out, unplugged since, and a board plugged in since is not there until the next
    scan, which the page's board model asks for as it polls.
    """
    state = state or get_state()
    devices: List[DeviceInfo] = []
    boards = scan_ports(cli, fresh, any_age=True) if any_age else scan_ports(cli, fresh)
    if any_age:
        listed = ports_now()
        with _HELD_LOCK:
            seen = set(_HELD_BY)
        boards = [b for b in boards if b.port in listed or b.port not in seen]
    for b in boards:
        info = DeviceInfo(
            port=b.port,
            label=b.label,
            vid=b.vid,
            pid=b.pid,
            board_name=b.board_name,
            fqbn=b.fqbn,
            serial_number=b.serial_number,
            found_by=b.found_by,
        )
        cached = state.cached_device(b.port)
        if cached and usb_identity(cached) == usb_identity(b):
            info = info.model_copy(
                update={
                    k: getattr(cached, k)
                    for k in (
                        "chip",
                        "revision",
                        "features",
                        "crystal",
                        "mac",
                        "flash_size",
                        "flash_manufacturer",
                        "probed_at",
                        "printer",
                    )
                }
            )
        devices.append(info)
    return devices


def probe_device(
    port: str,
    cli: Optional[ArduinoCli] = None,
    esptool: Optional[Esptool] = None,
    state: Optional[FirmwareState] = None,
) -> DeviceInfo:
    """Identify the chip on ``port`` with esptool and cache the answer.

    A board arduino-cli already matched to a non-Espressif core is returned
    as-is: esptool would only confuse an AVR by talking to it. With no esptool,
    the module that found the port asks, if it can (Rust: ``espflash
    board-info``).
    """
    esptool = esptool or get_esptool()
    state = state or get_state()
    base = next((d for d in detected_devices(cli, state) if d.port == port), None)
    if base is None:
        raise ToolchainError(f"no board detected on {port}")
    if base.fqbn and not is_espressif_fqbn(base.fqbn):
        return base
    if base.printer is not None:
        return base  # a printer mainboard; esptool would only reset it
    if esptool.is_available:
        fields = esptool.probe(port)
        fields.pop("raw", None)
    else:
        fields = _probe_by_module(port, base.found_by)
    device = base.model_copy(update={**fields, "probed_at": datetime.now(timezone.utc)})
    state.remember_device(device)
    return device


# --- identified: a G-code firmware ----------------------------------------------------


def _probe_by_module(port: str, finder: Optional[str]) -> dict:
    """The chip on ``port``, asked by the module that found it, else by any that can."""
    from .modules import modules

    ordered = sorted(modules(), key=lambda m: m.id != finder)
    for module in ordered:
        fields = module.probe(port)
        if fields is not None:
            return fields
    raise ToolchainError("esptool is not available; install the esp32 core to get its bundled copy")


def known_printing(port: str) -> Optional[str]:
    """Why the board on ``port`` may be printing, from what is known here without
    asking it: a print streamed from here still running, a job on it running, or its
    newest poll saying it prints (an SD print). None when nothing says so -- which is
    not the same as idle: a board nobody has polled says nothing."""
    streaming = print_job(port)
    if streaming is not None and streaming.finished is None:
        return f"a print of {streaming.file.name} from here is running on it"
    running = next((j for j in jobs.list_jobs(machine=port) if j.running), None)
    if running is not None:
        return f"its {running.kind} job {running.id} is running"
    last = last_statuses().get(port)
    if last is not None and last.state == "printing":
        return "its last poll said it is printing"
    return None


def identify_printer(
    port: str,
    baud: int = 115200,
    cli: Optional[ArduinoCli] = None,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
    reset: bool = False,
) -> DeviceInfo:
    """Ask ``M115``, then ``$I``, on ``port`` and cache the answer on the device.

    Opens (and keeps) the printer link; a serial stream on that port (a
    devkit's Machine listening) is closed first so only one process reads it. ``reset`` reboots the
    board deliberately to capture its boot banner -- never do that mid-print.
    Raises ``ToolchainError`` when nothing G-code answers.
    """
    state = state or get_state()
    links = links or gcode.get_printer_links()
    base = next((d for d in detected_devices(cli, state) if d.port == port), None)
    if base is None:
        raise ToolchainError(f"no board detected on {port}")
    # While it is asked, no serial stream may take the port: a devkit's Machine listening
    # reconnects its stream by itself, and the stream's open closes this link, so the
    # board's answer -- after the reset opening the port gives it -- would reach nobody.
    with _IDENTIFYING_LOCK:
        _IDENTIFYING.add(port)
    try:
        get_streams().close(port)
        link = links.open(port, baud)
        try:
            info = _identify(link, reset)
        except ToolchainError:
            if link.job is None:  # a job's link is the job's to let go of
                links.close(port)
            raise
    finally:
        with _IDENTIFYING_LOCK:
            _IDENTIFYING.discard(port)
    device = base.model_copy(update={"printer": info})
    state.remember_device(device)
    return device


# The ports being asked what they are (``identify_printer``), which a stream may not take.
_IDENTIFYING: set = set()
_IDENTIFYING_LOCK = threading.Lock()


def identifying(port: str) -> bool:
    """Whether ``port`` is being asked what it is now: a stream opened on it would close
    the link the question is asked on."""
    with _IDENTIFYING_LOCK:
        return port in _IDENTIFYING


def _identify(link: gcode.GcodeLink, reset: bool) -> PrinterInfo:
    """What answers on the link: Marlin's ``M115`` first, and when nothing Marlin
    answers, GRBL's ``$I``. A GRBL controller answers ``M115`` with ``error:20``, a
    Marlin board ``$I`` with an unknown-command echo, so each is harmless to the
    other. When neither answers, the refusal names both questions and each one's
    objection, and says so when the board sent nothing at all to either."""
    heard = link.heard
    try:
        return gcode.identify_printer(link, reset=reset)
    except ToolchainError as marlin_said:
        try:
            info = grbl.identify_router(link)
        except ToolchainError as grbl_said:
            raise ToolchainError(
                _neither_answered(link.port, marlin_said, grbl_said, silent=link.heard == heard)
            ) from None
        _annotated(link, info.dialect)
        return info


def _neither_answered(port: str, marlin_said: Exception, grbl_said: Exception, silent: bool) -> str:
    """Why ``port`` is neither a printer nor a router: both questions and what each
    met, the port named once."""
    said = "; ".join(str(e).removeprefix(f"{port}: ") for e in (marlin_said, grbl_said))
    if silent:
        return (
            f"{port} sent nothing at all to a printer's M115 or a router's $I ({said}): "
            "a board answers neither while its machine is switched off, held by its stop, "
            "or hung until its power is cycled"
        )
    return f"{port} answered neither a printer's M115 nor a router's $I ({said})"


def _annotated(link: gcode.GcodeLink, dialect: Optional[str]) -> gcode.GcodeLink:
    """The link keeping the dialect's words beside what the board says (a GRBL
    controller's error and alarm numbers); a printer's link has none."""
    link.annotate = dialects.by_word(dialect).explain
    return link


def dialect_of(port: str, state: Optional[FirmwareState] = None) -> Optional[str]:
    """The G-code dialect the board on ``port`` was identified as speaking, or None
    for a port nothing has identified: a port another board holds now is one."""
    cached = (state or get_state()).cached_device(port)
    return cached.printer.dialect if cached is not None and cached.printer is not None else None


def dialect_for(port: str, state: Optional[FirmwareState] = None) -> dialects.Dialect:
    """The dialect the board on ``port`` is driven in; Marlin's for a port nothing
    has identified."""
    return dialects.by_word(dialect_of(port, state))


def normalise_control(port: str, command: str, state: Optional[FirmwareState] = None) -> str:
    """``command`` as the port's dialect would send it; a port not yet identified
    takes a line either dialect allows. ValueError when neither does."""
    dialect = dialect_of(port, state)
    if dialect is None:
        return dialects.either(command, "normalise_control")
    return dialects.by_word(dialect).normalise_control(command)


def normalise_query(port: str, command: str, state: Optional[FirmwareState] = None) -> str:
    """``command`` as a report-only query of the port's dialect; a port not yet
    identified takes a query either dialect has. ValueError when neither does."""
    dialect = dialect_of(port, state)
    if dialect is None:
        return dialects.either(command, "normalise_query")
    return dialects.by_word(dialect).normalise_query(command)


def emergency_stop_for(port: str, state: Optional[FirmwareState] = None) -> str:
    """The port's dialect's stop: Marlin's ``M112``, GRBL's soft reset."""
    return dialect_for(port, state).stop


def is_emergency_stop(command: str) -> bool:
    """Whether ``command`` is a stop in either dialect: the one line that goes
    whatever holds the port."""
    return " ".join(command.strip().upper().split()) in dialects.STOPS


def query_codes(
    port: Optional[str] = None, state: Optional[FirmwareState] = None
) -> Dict[str, str]:
    """The report-only queries a port's dialect accepts; Marlin's for no port."""
    return dialect_for(port, state).query_codes if port else dialects.MARLIN.query_codes


def _poll(
    link: gcode.GcodeLink, dialect: Optional[str], wait: Optional[float], streaming: bool = False
) -> gcode.PrinterStatus:
    return dialects.by_word(dialect).poll(link, wait=wait, streaming=streaming)


# What a poll made while a job streams does not ask for (``gcode.poll_printer``,
# ``grbl.poll_router``): a printer's card progress, a router's programmed spindle
# speed. A printer's endstops and runout sensor are read on every poll.
UNREAD_WHILE_STREAMING = (
    "sd_printing",
    "sd_progress",
    "print_time_s",
    "spindle.target",
)


def _hold_unread(status: gcode.PrinterStatus, last: Optional[gcode.PrinterStatus]) -> None:
    """Carry the last poll's value of each field this poll did not ask for, and say when
    it was read (``PrinterStatus.held``): the first poll after the job is a full one,
    which asks for them all again and holds none."""
    if last is None:
        return
    grbl_poll = status.dialect == grbl.DIALECT
    for name in UNREAD_WHILE_STREAMING:
        if name == "spindle.target":
            if not grbl_poll or last.spindle is None or status.spindle is None:
                continue
            status.spindle.target = last.spindle.target
        elif grbl_poll or last.dialect != status.dialect:
            continue
        else:
            setattr(status, name, copy.deepcopy(getattr(last, name)))
        status.held[name] = last.held.get(name, last.polled_at)


def known_device(port: str, state: Optional[FirmwareState] = None) -> Optional[DeviceInfo]:
    """What is known about the board on ``port``: its remembered record (an
    identified printer, a probed chip), else the current scan's entry.

    The remembered record first, because a poll asks every couple of
    seconds and a port scan is a process; the scan only for a port nothing
    has talked to yet, or one another board holds now -- whose record is not
    this board's (``FirmwareState.cached_device``).
    """
    state = state or get_state()
    cached = state.cached_device(port)
    if cached is not None:
        return cached
    try:
        return next((d for d in detected_devices(state=state) if d.port == port), None)
    except ToolchainError:
        return None


REPLACE_FLAG = "replace_machine_firmware"


def not_a_machines_controller(
    port: str, replace: bool = False, state: Optional[FirmwareState] = None
) -> None:
    """ValueError when the board on ``port`` answered as a printer or a router and
    ``replace`` was not asked for: a sketch flashed to a machine's controller replaces
    the firmware that runs the machine, and a router's is the very chip a devkit's
    sketch is built for. Every flash from here -- a sketch uploaded, raw images
    written, a procedure's flash -- asks first; replacing a machine's firmware is
    asked for by name."""
    known = (state or get_state()).cached_device(port)
    firmware = known.printer.firmware_name if known is not None and known.printer else None
    can.raise_for(can.controller_flash(port, machine_kind(known), firmware, replace), "kind")


def machine_kind(device: Optional[DeviceInfo]) -> Optional[str]:
    """The kind of machine a board drives, as ``apothecary/jobs.py`` registers
    kinds: ``printer`` for one that answered as a Marlin printer, ``router`` for
    one that answered as a GRBL controller, else none."""
    return device.printer.machine if device is not None and device.printer is not None else None


def stable_identity(identity: str, state: Optional[FirmwareState] = None) -> str:
    """The key of the board on a port -- the one there now, or the one last there
    when the port is empty -- else ``identity``.

    A pin made by port would break the next time the kernel numbered the port
    differently; the board's key does not (``models.board_key``): its MAC, its
    bridge's serial number, or the make of a bridge with neither (a CH340). A make
    another bridge on the machine shares tells neither, so that board is pinned by
    its port, and never by what another board left under that port's name.
    """
    if not identity.startswith("/") and not identity.upper().startswith("COM"):
        return identity  # already a key
    device = known_device(identity, state)
    if device is None or device.identity == device.port:
        return identity
    if USB_MAKE_RE.match(device.identity):
        on_port = occupants.on_port(identity, state)
        if on_port is None or on_port.shared:
            return identity
    return device.identity


# Who wants to know a printer's state after each poll: api.py registers the
# site sync here, so this package never imports the site layer. A listener
# returns the nodes it touched; they ride along on ``PrinterStatus.synced``.
StatusListener = Callable[[gcode.PrinterStatus], List[dict]]
STATUS_LISTENERS: List[StatusListener] = []
# What the machine the board on a port drives is fitted with, by slot: api.py registers
# it, as it does the site sync. ``(port, slot)`` to what fills the slot (``fitted`` among
# it), or None where the port is pinned to no machine or its part has no such slot.
FittedOnPort = Callable[[str, str], Optional[dict]]
FITTED_ON_PORT: List[FittedOnPort] = []


# What a kept file was written for, by slot: api.py registers the toolpath's and the
# slice's records, as it does the site's answers. A file's id to the numbers of each slot
# it was written with (``{"tool": {"diameter": 6.0, "flutes": 2}}``), or None for a file
# nothing recorded: one a person uploaded.
WrittenFor = Callable[[str], Optional[Dict[str, Dict[str, object]]]]
WRITTEN_FOR: List[WrittenFor] = []


def written_for(file_id: str) -> Dict[str, Dict[str, object]]:
    """What the kept file ``file_id`` was written for, by slot (``WRITTEN_FOR``); empty
    where nothing recorded it."""
    for answer in WRITTEN_FOR:
        said = answer(file_id)
        if said:
            return said
    return {}


def fitted_on_port(port: str, slot: str) -> Optional[dict]:
    """What fills ``slot`` of the machine on ``port``, as the site says (``FITTED_ON_PORT``);
    None where nothing says."""
    for answer in FITTED_ON_PORT:
        filled = answer(port, slot)
        if filled is not None:
            return filled
    return None


def check_rotary(port: str) -> None:
    """``ValueError`` unless the machine on ``port`` has its rotary fitted: a line that turns
    A, zeroes it, or sets the controller for it goes to a machine a site says has one. A
    board pinned to no machine has nothing said of it, and is refused the same."""
    filled = fitted_on_port(port, "rotary")
    if filled is None:
        raise ValueError(
            f"{port}: no machine this board drives says it has a rotary axis: pin the board "
            "to its machine, and fit the rotary in Upgrade a machine"
        )
    if not filled.get("fitted"):
        raise ValueError(
            f"{port}: the machine has no rotary axis fitted: fit it in Upgrade a machine "
            "(Parameters, with_rotary) before A is turned"
        )


_LAST_STATUS: Dict[str, gcode.PrinterStatus] = {}


def last_statuses() -> Dict[str, gcode.PrinterStatus]:
    """The newest poll per port, for views that must not touch the port themselves;
    of the board on each port now (``ports_now`` has let go of any other's)."""
    ports_now()
    return dict(_LAST_STATUS)


def notify_status(status: gcode.PrinterStatus) -> gcode.PrinterStatus:
    _LAST_STATUS[status.port] = status
    readings.record(status)  # what a graph of it draws (firmware/readings.py)
    for listener in STATUS_LISTENERS:
        status.synced.extend(listener(status) or [])
    surfaces.changed(MACHINE_STATUS, key=status.port, body=lambda: _as_shown(status))
    return status


# The machines' last polls, as a surface (apothecary/surfaces.py): read from what is kept,
# and said changed at each poll, whoever made it. Nothing is polled for a reader.
MACHINE_STATUS = "machine_status"


def _as_shown(status: gcode.PrinterStatus) -> dict:
    return status.model_dump(mode="json", exclude={"raw", "synced"})


def _polls_kept(words: Dict[str, str]) -> Dict[str, dict]:
    kept = last_statuses()
    return {port: _as_shown(s) for port, s in kept.items() if words.get("port") in (None, port)}


surfaces.register(
    surfaces.Surface(
        name=MACHINE_STATUS,
        frame="bed_mm",
        about="each port's last poll, its tool where it stands in the machine's volume",
        snapshot=_polls_kept,
        takes=("port",),
        tells=True,
        owner=__name__,
    )
)


def printer_status(
    port: str,
    baud: Optional[int] = None,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
) -> gcode.PrinterStatus:
    """One poll over the held link; opens it if it is not yet open.

    ``baud`` defaults to what the cached identification used. A port never
    identified is identified first, so a viewer can poll straight away.
    Every poll is handed to ``STATUS_LISTENERS`` (the site sync).
    """
    state = state or get_state()
    links = links or gcode.get_printer_links()
    link = links.get(port)
    opened = link is None
    if link is None:
        cached = state.cached_device(port)
        rate = baud or (cached.printer.baud if cached and cached.printer else 115200)
        if not (cached and cached.printer):
            identify_printer(port, rate, state=state, links=links)
            link = links.get(port)
        else:
            get_streams().close(port)
            link = _annotated(links.open(port, rate), cached.printer.dialect)
    assert link is not None
    job = _live_job(port, link.job)
    if job is not None and job.get("kind") not in STREAMED:
        # A probe holds the firmware for minutes; a poll now would only queue
        # behind it. Say what is happening instead.
        return _last_status_with(port, job)
    try:
        # Between two streamed lines is where a host polls; a line the
        # firmware is slow to answer (heating) is not worth queueing behind.
        status = _poll(
            link, dialect_of(port, state), wait=0.5 if job else None, streaming=bool(job)
        )
        if job:
            _hold_unread(status, _LAST_STATUS.get(port))
    except gcode.LinkBusy:
        return _last_status_with(port, _live_job(port, link.job) or job)
    except ToolchainError as exc:
        if link.job is not None:
            # One lost reply mid-print is not a dead board. Closing the link
            # here would kill the print under its thread and leave the heaters
            # on; a board that really went away fails the job's own next write.
            return _last_status_with(port, _live_job(port, link.job))
        links.close(port)  # a wedged idle link is worse than a reopen on the next poll
        status = gcode.offline_status(port, str(exc))
    job = _live_job(port, link.job)
    if job is not None and job.get("kind") in STREAMED:
        status.job = job
        if status.state == "idle":
            status.state = busy_word(job["kind"])  # the card is idle; the host is not
    if opened and status.state != "offline":
        _end_orphans(port, link, status, state)
    status.refused = refused(port, links)
    if status.tool_position is None and status.dialect != grbl.DIALECT and status.position:
        # A printer's position is in its bed's coordinates already.
        status.tool_position = {k: status.position[k] for k in "xyz" if k in status.position}
    return notify_status(status)


# The jobs that stream a file over the link: a print (Marlin) and a cut (GRBL).
STREAMED = ("print", "cut")
# The jobs whose machine is made safe when one is found running with nothing running it:
# those streamed, and a loop's experiment (firmware/loops.py), which heats.
MADE_SAFE = (*STREAMED, "tune")


def busy_word(kind: str) -> str:
    """The status a node takes while a job of ``kind`` runs on it: printing, running."""
    op = jobs.operation(kind)
    return op.busy if op is not None and op.busy else kind


def _live_job(port: str, job: Optional[dict]) -> Optional[dict]:
    """The link's announced job, fresh from the stream when one is running."""
    if job is not None and job.get("kind") in STREAMED:
        running = _PRINTS.get(port)
        if running is not None and running.finished is None:
            return running.snapshot()
    return job


def _last_status_with(port: str, job: dict) -> gcode.PrinterStatus:
    last = _LAST_STATUS.get(port)
    status = (
        last.model_copy(update={"polled_at": datetime.now(timezone.utc), "raw": []})
        if last
        else gcode.PrinterStatus(port=port, polled_at=datetime.now(timezone.utc))
    )
    status.job = dict(job)
    status.synced = []
    status.refused = refused(port)
    if job.get("kind") in STREAMED and status.state == "idle":
        status.state = busy_word(job["kind"])
    return status


def printer_reconnect(
    port: str,
    baud: Optional[int] = None,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
) -> gcode.PrinterStatus:
    """Drop the held link and open a fresh one (no reset), then poll.

    The remedy for a wedged port or a board that was replugged: the comms
    log is kept across the reopen so the printer's Machine shows the whole story.
    """
    state = state or get_state()
    links = links or gcode.get_printer_links()
    links.close(port)
    return printer_status(port, baud, state=state, links=links)


def printer_reset(
    port: str,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
) -> List[str]:
    """Reboot the board on purpose (DTR pulse) and return its boot banner.

    Never do this mid-print; the API and pages ask before calling it.
    """
    state = state or get_state()
    links = links or gcode.get_printer_links()
    if links.get(port) is None:
        printer_status(port, state=state, links=links)
    link = links.get(port)
    if link is None:
        raise ToolchainError(f"{port}: no printer link (is it a G-code printer?)")
    return link.reset()  # refused by the link itself while a job holds it


def _plate_board(port: str, state: FirmwareState) -> str:
    """What a plate's thickness is kept under: the board on ``port`` by its serial number,
    else its bridge's make, as a pin is; the port's name for a board nothing is known of."""
    device = known_device(port, state)
    if device is not None and device.serial_number:
        return device.serial_number
    if device is not None and device.vid and device.pid:
        return (
            f"usb:{device.vid.lower().removeprefix('0x')}:{device.pid.lower().removeprefix('0x')}"
        )
    return port


def plate(port: str, state: Optional[FirmwareState] = None) -> dict:
    """The touch plate of the router on ``port``: its thickness as measured and kept, else
    the maker's nominal figure, and which of the two it is."""
    state = state or get_state()
    kept = state.plate(_plate_board(port, state))
    return {
        "port": port,
        "thickness_mm": kept if kept is not None else grbl.PLATE_NOMINAL_MM,
        "measured": kept is not None,
        "nominal_mm": grbl.PLATE_NOMINAL_MM,
        "max_mm": grbl.PLATE_MAX_MM,
        "source": "parts/anolex_4060_evo_ultra_2/manual.json, the Z probe (the maker's manual, page 27)",
    }


def set_plate(port: str, mm: float, state: Optional[FirmwareState] = None) -> dict:
    """Keep the plate's measured thickness for the board on ``port``."""
    if not 0 < mm <= grbl.PLATE_MAX_MM:
        raise ValueError(f"a plate of {mm:g} mm: more than 0 and at most {grbl.PLATE_MAX_MM:g} mm")
    state = state or get_state()
    state.set_plate(_plate_board(port, state), mm)
    return plate(port, state)


# The last control line each port refused, or its board objected to, kept until one
# goes: a poll carries it (``PrinterStatus.refused``), so what stopped a person is in the
# machine's state for the page, the deck and a program alike, not only in a line of the
# log. It is kept with the links (``PrinterLinks.refused``).


def refused(port: str, links: Optional[gcode.PrinterLinks] = None) -> Optional[dict]:
    """The last control line ``port`` refused, with why and when; None once one went."""
    said = (links or gcode.get_printer_links()).refused.get(port)
    return dict(said) if said else None


def printer_control(
    port: str,
    command: str,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
) -> PrinterQueryResult:
    """``_control``, keeping what it refused: the latch not armed, a line out of its
    bounds, a home not proved, a job holding the port, the board's own objection."""
    kept = (links or gcode.get_printer_links()).refused
    try:
        result = _control(port, command, state, links)
    except (ValueError, ToolchainError) as exc:
        if not is_emergency_stop(command):
            kept[port] = {
                "command": " ".join(command.strip().upper().split()),
                "said": str(exc),
                "at": datetime.now(timezone.utc).isoformat(),
            }
        raise
    kept.pop(port, None)
    return result


def _control(
    port: str,
    command: str,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
) -> PrinterQueryResult:
    """One allowlisted control line, only while the port's latch is armed; the stop
    always, as the stop of whatever is on the port.

    Renews the latch on success. A stop disarms it first, whatever then becomes of
    the line, so what moves the machine next is armed again by a person. The link is
    opened (and the port identified) on first use like a poll would.
    """
    state = state or get_state()
    links = links or gcode.get_printer_links()
    # A stop, in either dialect's word, is the one line that always goes, and goes as
    # the stop of whatever is on the port: a printer's M112 asked of a router is its
    # soft reset, a router's RESET asked of a printer is M112. Anything else is a
    # ValueError when not allowed or out of bounds, in the port's dialect when it is
    # known; a port identified below (its first use) is asked again in its own.
    stop = is_emergency_stop(command)
    cmd = (
        " ".join(command.strip().upper().split())
        if stop
        else normalise_control(port, command, state)
    )
    # The rotary is turned, zeroed or set only on a machine a site says has one: asked
    # in any dialect, and of a port nothing has identified yet, since a printer has none.
    if not stop and grbl.turns(cmd):
        check_rotary(port)
    # What only turns something off or stops it goes with the latch down, as the
    # stop does: a latch that lapsed is never between a person and the off switch.
    off = not stop and turns_off(port, cmd, state)
    if stop and links.control.armed(port):
        links.control.disarm(port)
        links.log_for(port).add("sys", "control disarmed by the stop", "control")
    if not stop and not off:
        can.raise_for(can.not_armed(port, links.control.armed(port)), "armed")
    held = links.get(port)
    if held is not None and held.job is not None:
        _job_allows(held.job, cmd)
    if stop and links.get(port) is None:
        _open_for_stop(port, state, links)
    if links.get(port) is None:
        printer_status(port, state=state, links=links)
    link = links.get(port)
    if link is None:
        raise ToolchainError(f"{port}: no printer link (is it a G-code printer?)")
    dialect = dialect_for(port, state)
    cmd = dialect.stop if stop else normalise_control(port, command, state)
    running = _PRINTS.get(port)
    streaming = running is not None and running.finished is None
    if stop:
        if streaming:
            running.cancel(quiet=True)  # the board halts; nothing more is sent
        reading = _LEVELING.get(port)
        if reading is not None and reading.finished is None:
            reading.cancel(quiet=True)
        for tuning in _tuning():
            if tuning.port == port:
                tuning.cancel(quiet=True)  # the board halts, its heaters off; nothing more is sent
    if streaming and cmd in ("HOLD", "RESUME"):
        # A hold typed at a cut is the cut's pause, and a resume its resume: the job
        # that streams is told, so it neither feeds a held controller nor stays
        # paused over one that runs again.
        running.pause() if cmd == "HOLD" else running.resume()
        lines: List[str] = []
    else:
        lines = dialect.control(link, cmd)
    if not stop and not off:
        links.control.renew(port)
    return PrinterQueryResult(
        port=port, command=cmd, lines=lines, queried_at=datetime.now(timezone.utc)
    )


def turns_off(port: str, cmd: str, state: Optional[FirmwareState] = None) -> bool:
    """Whether the normalised ``cmd`` only turns something off or stops it, in the
    port's dialect (``Dialect.always``); in either's, for a port nothing has
    identified."""
    dialect = dialect_of(port, state)
    asked = [dialects.by_word(dialect)] if dialect else list(dialects.BY_WORD.values())
    return any(d.always.match(cmd) for d in asked)


def _open_for_stop(port: str, state: FirmwareState, links: gcode.PrinterLinks) -> None:
    """The link of a port this server knows and does not hold, opened for a stop:
    nothing is waited for and nothing asked first, so the stop is the first line the
    board reads. A port nothing here has identified is left to be identified."""
    cached = state.cached_device(port)
    if cached is None or cached.printer is None:
        return
    get_streams().close(port)
    try:
        _annotated(links.open(port, cached.printer.baud, settle=False), cached.printer.dialect)
    except (ToolchainError, OSError):
        pass  # the ordinary way says why it could not be opened


def printer_jog(
    port: str,
    axis: str,
    mm: float,
    feed: int,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
) -> PrinterQueryResult:
    """One relative move of ``axis`` by ``mm`` at ``feed``, as one act on the port,
    in its dialect; needs the latch armed, and is bounded as its lines are.

    A router's is GRBL's jog, one line that changes no modal state. A printer's is
    three lines -- relative, the move, absolute -- sent with the link held from the
    first to the last, so no other hand's line goes between them, and the last is
    sent whatever became of the move: a jog never leaves the printer taking the
    next absolute move as a distance, and two jogs at once never make one's
    distance the other's coordinate. Every caller that jogs -- the page's pad, the
    deck's knobs -- comes through here."""
    state = state or get_state()
    links = links or gcode.get_printer_links()
    axis = axis.strip().upper()
    turning = axis == "A" and dialect_of(port, state) == grbl.DIALECT
    if axis not in ("X", "Y", "Z") and not turning:
        raise ValueError(f"a jog moves X, Y or Z, or a router's rotary A, not {axis!r}")
    distance = f"{round(float(mm), 2):g}"
    if dialect_of(port, state) == grbl.DIALECT:
        return printer_control(port, f"$J=G91 G21 {axis}{distance} F{int(feed)}", state, links)
    move = normalise_control(port, f"G1 {axis}{distance} F{int(feed)}", state)  # bounded first
    can.raise_for(can.not_armed(port, links.control.armed(port)), "armed")
    if links.get(port) is None:
        printer_status(port, state=state, links=links)
    link = links.get(port)
    if link is None:
        raise ToolchainError(f"{port}: no printer link (is it a G-code printer?)")
    if dialect_of(port, state) == grbl.DIALECT:  # identified just now, as a router
        return printer_control(port, f"$J=G91 G21 {axis}{distance} F{int(feed)}", state, links)
    with link.together(wait=JOG_WAIT_S):
        printer_control(port, "G91", state, links)
        try:
            result = printer_control(port, move, state, links)
        finally:
            # Absolute again, latch or no latch, refusal or none: sent as the
            # dialect's own line, since it moves nothing.
            try:
                dialects.MARLIN.control(link, "G90")
            except ToolchainError as exc:
                link.log.add("sys", f"G90 after a jog was not answered: {exc}", "control")
    return result


JOG_WAIT_S = 2.0  # how long a jog waits for the link behind another exchange


def retract_check(
    port: str,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
) -> PrinterQueryResult:
    """A printer's retractions and returns, as a slice makes them, then a little fed to
    see: one act on the port, with the latch armed. Its retractions are faster than a
    hand-sent line may be (``gcode.EXTRUDE_FEED_MAX``), so they are sent from here and
    from nowhere else: ``M83`` first, on the link held from the first line to the last,
    so no other hand's line goes between and each length is a distance, never a place
    the extruder is sent to. A printer's alone."""
    state = state or get_state()
    links = links or gcode.get_printer_links()
    if dialect_of(port, state) == grbl.DIALECT:
        raise ValueError("a router has no extruder to retract")
    can.raise_for(can.not_armed(port, links.control.armed(port)), "armed")
    if links.get(port) is None:
        printer_status(port, state=state, links=links)
    link = links.get(port)
    if link is None:
        raise ToolchainError(f"{port}: no printer link (is it a G-code printer?)")
    if dialect_of(port, state) == grbl.DIALECT:  # identified just now, as a router
        raise ValueError("a router has no extruder to retract")
    with link.together(wait=JOG_WAIT_S):
        printer_control(port, "M83", state, links)
        # The check's own lines, bounded where they are written and not by the
        # hand-sent bound they are faster than.
        gcode.send_retract_check(link)
        return printer_control(
            port, f"G1 E{gcode.EXTRUDE_MAX_MM:g} F{RETRACT_CHECK_FEED_AFTER}", state, links
        )


RETRACT_CHECK_FEED_AFTER = 100  # mm/min, the little fed after the retractions


# What a person may still send while a job holds the port: the stop always; while a
# streamed job runs, what its dialect allows (``Dialect.job_allows``); a probe keeps
# only the stop.
WHAT_HOLDS = {"print": "a print", "cut": "a cut"}


def what_holds(job: dict) -> str:
    """What the job holding the port is called in a refusal: a print, a cut, a bed
    reading or a table map (``LevelingJob.what``)."""
    return job.get("what") or WHAT_HOLDS.get(job.get("kind"), "a bed reading")


def _job_allows(job: dict, cmd: str) -> None:
    can.raise_for(can.job_refusal(job, cmd), "held")


def port_of(job: dict) -> str:
    return str(job.get("port", "?"))


# --- bed leveling: a job that holds the port for minutes, and its records ---------------
# A reading is the port's dialect's (``Dialect.bed_reading``): a printer's stored mesh,
# read or probed first (``gcode.read_bed``); a router's table, Z probed at a grid of
# points (``grbl.probe_table``). Kept the same way, listed and drawn by the same route.


def leveling_dir() -> Path:
    return state_folder.state_dir() / "leveling"


def leveling_records(port: Optional[str] = None) -> List[LevelingRecord]:
    """Every saved reading, newest first; given a port, the readings of the board on
    it now (``readings_of``): a printer's bed readings, a router's table maps. A file
    that does not parse, or names no board or no kind of machine, is no reading."""
    folder = leveling_dir()
    if not folder.is_dir():
        return []
    records: List[LevelingRecord] = []
    for path in folder.glob("*.json"):
        try:
            records.append(LevelingRecord(**json.loads(path.read_text(encoding="utf-8"))))
        except (OSError, ValueError):
            continue
    if port is not None:
        records = readings_of(occupants.on_port(port), records)
    return sorted(records, key=lambda r: r.at, reverse=True)


def readings_of(
    board: Optional[occupants.Occupant], records: List[LevelingRecord]
) -> List[LevelingRecord]:
    """The readings that are ``board``'s: those kept under its key by a board of its
    kind -- a printer's bed readings, a router's table maps; a bridge's ``usb:`` key
    is one make's, and a printer's reading under it is never a router's. Nothing for
    a board not yet identified as either kind, or one whose key another board on the
    machine shares."""
    if board is None or board.kind is None or board.shared:
        return []
    return [rec for rec in records if board.owns(rec.board) and rec.machine == board.kind]


def leveling_record(record_id: str) -> Optional[LevelingRecord]:
    return next((r for r in leveling_records() if r.id == record_id), None)


def _save_leveling(record: LevelingRecord) -> Path:
    """Keep ``record`` under its id, or its id with ``-2``, ``-3``… after it when another
    reading has that id (two in one millisecond); the record takes the id it is kept under."""
    kept = claim(state_folder.private_folder(leveling_dir()), record.id, ".json")
    record.id = kept.name.removesuffix(".json")
    kept.write_text(record.model_dump_json(indent=2), encoding="utf-8")
    return kept


def _as_record(
    port: str, reading: BedReading, note: Optional[str], state: Optional[FirmwareState] = None
) -> LevelingRecord:
    """The reading as the board's record: whose it is (``occupants``: the board's key
    and the kind of machine it drives), when, and what it answered as. Raises
    ``ToolchainError`` when the port no longer holds a board with both."""
    cached = (state or get_state()).cached_device(port)
    board = occupants.on_port(port, state)
    if board is None or not board.key or board.kind is None:
        raise ToolchainError(f"{port}: no board with a key and a kind to keep the reading under")
    at = datetime.now(timezone.utc)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", port).strip("_")
    return LevelingRecord(
        id=f"{stamp(at)}-{slug}",  # with -2 after it, if need be, when it is kept
        port=port,
        board=board.key,
        machine=board.kind,
        at=at,
        firmware=cached.printer.firmware_name if cached and cached.printer else None,
        note=note,
        **reading.model_dump(),
    )


class LevelingJob:
    """The dialect's reading -- a printer's bed homed, probed and read, a router's
    table probed point by point -- then saved: on a thread, announcing its stage on
    the link, and while probing how many points are done."""

    def __init__(
        self,
        port: str,
        probe: bool,
        note: Optional[str],
        links: gcode.PrinterLinks,
        dialect: dialects.Dialect = dialects.MARLIN,
        grid: Optional[TableGrid] = None,
        heat_c: Optional[float] = None,
        soak_s: float = 0.0,
        times: int = 1,
    ):
        self.port, self.probe, self.note, self.links = port, probe, note, links
        self.dialect = dialect
        # Probe hot: the bed heated to heat_c and held soak_s before it is probed, times
        # over, and turned off after.
        self.heat_c, self.soak_s, self.times = heat_c, soak_s, times
        self.records: List[LevelingRecord] = []
        # A table map's grid (three by three, left out), and the points done of its
        # total, known before the port is touched; a printer's mesh is its firmware's.
        self.grid = grid or (TableGrid() if dialect.stored_mesh is None else None)
        self.what = "a table map" if dialect.stored_mesh is None else "a bed reading"
        self.stage = "starting"
        self.points: Optional[dict] = (
            {"done": 0, "total": self.grid.rows * self.grid.cols} if self.grid else None
        )
        self.started = datetime.now(timezone.utc)
        self.finished: Optional[datetime] = None
        self.error: Optional[str] = None
        self.record: Optional[LevelingRecord] = None
        self.link: Optional[gcode.GcodeLink] = None
        self._cancelled = False
        self.thread = threading.Thread(target=self._run, daemon=True, name=f"leveling-{port}")

    def snapshot(self) -> dict:
        return {
            "kind": "leveling",
            "what": self.what,
            "port": self.port,
            "probe": self.probe,
            "stage": self.stage,
            "points": dict(self.points) if self.points else None,
            "since": self.started.isoformat(),
            "finished": self.finished.isoformat() if self.finished else None,
            "error": self.error,
            "record_id": self.record.id if self.record else None,
            "record_ids": [r.id for r in self.records],
            "heat_c": self.heat_c,
            "soak_s": self.soak_s,
            "times": self.times,
            "running": self.finished is None,
        }

    def cancel(self, quiet: bool = False) -> None:
        """Send nothing more: the reading ends at its next step, failed. A router is
        held and reset, which stops a probe where it is and turns the spindle off
        (``quiet``: the stop already did). A printer's probe is its firmware's own
        and runs out; nothing heats for it."""
        if self.finished is not None or self._cancelled:
            return
        self._cancelled = True
        link = self.links.get(self.port)
        if link is not None:
            link.stopped = f"{self.what} was stopped"  # until ``_run`` lets go
        if link is None or quiet or self.dialect is not dialects.GRBL:
            return
        for name in ("HOLD", "RESET"):
            try:
                link.realtime(
                    grbl.REALTIME[name], now=True, label=name, timeout=0.3, origin="control"
                )
            except ToolchainError:
                pass

    def _stage(self, word: str, points: Optional[dict] = None) -> None:
        if self._cancelled and word not in ("failed", "saved"):
            raise ToolchainError(f"{self.port}: {self.what} was stopped")
        self.stage = word
        if points is not None:
            self.points = dict(points)
        if self.link is not None:
            self.link.job = self.snapshot()

    def _run(self) -> None:
        link = self.links.get(self.port)
        if link is None:
            self.error, self.finished = "no link", datetime.now(timezone.utc)
            return
        self.link = link
        link.job = self.snapshot()
        try:
            if self.heat_c is not None:
                self._heat(link)
            for n in range(self.times):
                reading = self.dialect.bed_reading(
                    link, probe=self.probe, grid=self.grid, stage=self._stage
                )
                record = _as_record(self.port, reading, self._note(n))
                _save_leveling(record)
                self.records.append(record)
                self.record = record  # named by the id it is kept under, never before it is kept
                link.log.add("sys", f"{self.what} saved: {self.record.id}", "control")
            self._stage("saved")
        except (ToolchainError, ValueError) as exc:
            self.error = str(exc)
            self._stage("failed")
            link.log.add("sys", f"{self.what} failed: {exc}", "control")
        finally:
            self.finished = datetime.now(timezone.utc)
            link.job = None
            link.stopped = None
            if self.heat_c is not None:
                self._bed_off(link)

    def _heat(self, link: gcode.GcodeLink) -> None:
        """The bed to ``heat_c``, waited for (M190), then held ``soak_s`` so the plate
        settles through, the seconds counted as points."""
        self._stage("heating")
        link.command(f"M190 S{self.heat_c:g}", timeout=LEVELING_HEAT_TIMEOUT_S, origin="control")
        total = int(round(self.soak_s))
        self._stage("soaking", {"done": 0, "total": total})
        for done in range(1, total + 1):
            time.sleep(1.0)
            self._stage("soaking", {"done": done, "total": total})

    def _bed_off(self, link: gcode.GcodeLink) -> None:
        """The bed heated for the reading turned off, however the reading ended."""
        try:
            link.command("M140 S0", timeout=10.0, origin="control")
            link.log.add("sys", "the bed heated for the reading turned off", "control")
        except ToolchainError as exc:
            link.log.add(
                "sys", f"the bed heated for the reading was not turned off: {exc}", "control"
            )

    def _note(self, n: int) -> Optional[str]:
        """A reading's note: what was said of it, and, probed hot, how and which of the run."""
        if self.heat_c is None and self.times == 1:
            return self.note
        said = []
        if self.heat_c is not None:
            said.append(f"heated {self.heat_c:g} C, soaked {self.soak_s:g} s")
        if self.times > 1:
            said.append(f"{n + 1} of {self.times}")
        if self.note:
            said.append(self.note)
        return ", ".join(said)


_LEVELING: Dict[str, LevelingJob] = {}


# How long a bed heated for its reading may take to reach its temperature (M190).
LEVELING_HEAT_TIMEOUT_S = 900.0


def leveling_job(port: str) -> Optional[LevelingJob]:
    ports_now()  # a port that changed hands has let go of the last board's
    return _LEVELING.get(port)


def start_leveling(
    port: str,
    probe: bool = True,
    note: Optional[str] = None,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
    grid: Optional[TableGrid] = None,
    heat_c: Optional[float] = None,
    soak_s: float = 0.0,
    times: int = 1,
) -> LevelingJob:
    """Begin a bed reading on ``port`` in its dialect: a printer's mesh, probed
    (``probe``) or read as stored; a router's table, probed at ``grid``. A probe
    needs the control latch armed. Probe hot, a printer's: with ``heat_c`` the bed is
    heated to it and held ``soak_s`` first, probed ``times`` over (a reading each), and
    turned off after, however the job ends.

    Raises ``ControlNotArmed`` for a probe with the latch down, ``PortHeld`` when
    a job already holds the port, ``ToolchainError`` when it is not a G-code
    machine, or a stored mesh is asked of a board that keeps none.
    """
    state = state or get_state()
    links = links or gcode.get_printer_links()
    with _STARTING:
        return _start_leveling(port, probe, note, state, links, grid, heat_c, soak_s, times)


def _start_leveling(
    port: str,
    probe: bool,
    note: Optional[str],
    state: FirmwareState,
    links: gcode.PrinterLinks,
    grid: Optional[TableGrid],
    heat_c: Optional[float] = None,
    soak_s: float = 0.0,
    times: int = 1,
) -> LevelingJob:
    if heat_c is not None and not probe:
        raise ValueError("a bed heated for its reading is probed: a stored mesh is read cold")
    if heat_c is not None and not 0 < heat_c <= gcode.BED_MAX_C:
        raise ValueError(f"a bed is heated to over 0 and at most {gcode.BED_MAX_C} degC")
    if not 1 <= times <= 2 or (times > 1 and not probe):
        raise ValueError("a bed is probed once or twice in one reading")
    can.raise_for(
        can.level_start_blocked(port, _LEVELING.get(port), _PRINTS.get(port), _tuning_on(port)),
        "held",
    )
    if probe:
        can.raise_for(
            can.not_armed(
                port, links.control.armed(port), "probing moves the machine -- arm control first"
            ),
            "armed",
        )
    if links.get(port) is None:
        printer_status(port, state=state, links=links)
    if links.get(port) is None:
        raise ToolchainError(f"{port}: no printer link (is it a G-code printer?)")
    # Asked once the link is open, so the board has said what it is: the reading is
    # the kind's it answered as -- a printer's bed, a router's table.
    board = occupants.on_port(port, state)
    if board is None or board.kind is None:
        raise ToolchainError(
            f"{port}: a bed reading is a printer's or a router's, and {port} holds no board "
            "known as either"
        )
    if not board.key:
        raise ToolchainError(
            f"{port}: a reading is kept under its board's key, and the board on {port} has "
            "no key: no MAC, no serial number and no USB ids"
        )
    if board.shared:
        raise ToolchainError(
            f"{port}: another board on this machine answers to {board.key} as well, so a "
            "reading kept now could not be told whose: unplug the other first"
        )
    dialect = dialects.BY_MACHINE[board.kind]
    if heat_c is not None and dialect.stored_mesh is None:
        raise ToolchainError(
            f"{port}: a bed heated to be probed is a printer's, and {port} holds a {board.kind}"
        )
    if not probe and dialect.stored_mesh is None:
        # The mesh (M420 V), the probe offset (M851) and the temperatures are Marlin's
        # lines; a GRBL controller answers each error:20, and keeps no mesh: its reading
        # probes the table.
        raise ToolchainError(
            f"{port}: a stored mesh is a printer's to read, and {port} holds a {board.kind}, "
            "whose reading probes the table"
        )
    job = LevelingJob(
        port,
        probe,
        note,
        links,
        dialect=dialect,
        grid=grid,
        heat_c=heat_c,
        soak_s=soak_s,
        times=times,
    )
    _LEVELING[port] = job
    job.thread.start()
    return job


# --- host printing: a file streamed over the held link, one line per ok --------------


def prints_dir() -> Path:
    return state_folder.state_dir() / "prints"


def _print_meta_path(file_id: str) -> Path:
    return prints_dir() / f"{file_id}.json"


def _print_file_path(file_id: str) -> Path:
    return prints_dir() / f"{file_id}.gcode"


def save_print_file(name: str, data: bytes, machine: str) -> PrintFile:
    """Keep an uploaded file for a kind of machine (``machine``) and say what it holds;
    ``problems`` says why it may not be sent. The same bytes under the same name for the
    same kind are the file already kept, kept again now: a toolpath or slice written
    twice, or a file chosen twice, is one file, the newest."""
    if machine not in dialects.BY_MACHINE:
        raise ValueError(f"no kind of machine is called {machine!r}")
    at = datetime.now(timezone.utc)
    digest = hashlib.sha256(data).hexdigest()
    shown = Path(name).name[:120]
    for same in print_files():
        if shown and (same.sha256, same.name, same.machine) == (digest, shown, machine):
            same = same.model_copy(update={"uploaded_at": at})
            state_folder.write_whole(_print_meta_path(same.id), same.model_dump_json(indent=2))
            return same
    text = data.decode("utf-8", "replace")
    total, problems = dialects.by_machine(machine).check_file(text)
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", Path(name).name).strip("_.") or "print"
    stem = re.sub(r"\.(gcode|gco|g|txt)$", "", stem, flags=re.IGNORECASE)[:60]
    # Its own id, though another file of the same name was kept in the same millisecond.
    kept = claim(state_folder.private_folder(prints_dir()), f"{stamp(at)}-{stem}", ".gcode")
    file_id = kept.name.removesuffix(".gcode")
    kept.write_text(text, encoding="utf-8")
    meta = PrintFile(
        id=file_id,
        name=shown or file_id,
        size=len(data),
        sha256=digest,
        lines=total,
        uploaded_at=at,
        problems=problems,
        machine=machine,
    )
    _print_meta_path(file_id).write_text(meta.model_dump_json(indent=2), encoding="utf-8")
    return meta


@lru_cache(maxsize=32)
def file_turns(file_id: str) -> bool:
    """Whether the kept file ``file_id`` turns a rotary (``grbl.file_turns``)."""
    with open(_print_file_path(file_id), encoding="utf-8", errors="replace") as handle:
        return grbl.file_turns(handle)


@lru_cache(maxsize=4)
def _preview_of_file(file_id: str, machine: str) -> Preview:
    with open(_print_file_path(file_id), encoding="utf-8", errors="replace") as handle:
        return preview_of(handle, for_machine(machine))


def print_preview(file_id: str, machine: str) -> Optional[Preview]:
    """A kept file's toolpath as ``machine`` would run it, or None for no such file; a
    kept file does not change, so the last few are kept. KeyError for a kind of machine
    that has no process."""
    for_machine(machine)
    if print_file(file_id) is None:
        return None
    return _preview_of_file(file_id, machine)


def print_files() -> List[PrintFile]:
    """Every kept file, newest first. A description that does not parse, or says no
    kind of machine, is no kept file's."""
    folder = prints_dir()
    if not folder.is_dir():
        return []
    files: List[PrintFile] = []
    for path in folder.glob("*.json"):
        try:
            meta = PrintFile(**json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
        if _print_file_path(meta.id).is_file():
            files.append(meta)
    return sorted(files, key=lambda f: f.uploaded_at, reverse=True)


def _is_print_id(file_id: str) -> bool:
    """Whether ``file_id`` has a kept file's shape: an id of any other names no file."""
    return re.fullmatch(PRINT_FILE_ID, file_id) is not None


def print_file(file_id: str) -> Optional[PrintFile]:
    if not _is_print_id(file_id):
        return None
    path = _print_meta_path(file_id)
    if not path.is_file() or not _print_file_path(file_id).is_file():
        return None
    try:
        return PrintFile(**json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


def holds_print_file(file_id: str) -> bool:
    """Whether the files' folder holds G-code under ``file_id``, a kept file's or not:
    one whose description does not parse, or says no kind of machine, is still there."""
    return _is_print_id(file_id) and _print_file_path(file_id).is_file()


def delete_print_file(file_id: str) -> bool:
    """Forget a kept file; refused while a print streams it."""
    if not _is_print_id(file_id):
        return False
    for job in _PRINTS.values():
        if job.file.id == file_id and job.finished is None:
            raise PortHeld(f"{file_id}: a print is streaming it")
    found = False
    for path in (_print_meta_path(file_id), _print_file_path(file_id)):
        if path.is_file():
            path.unlink()
            found = True
    return found


# What is sent when a print stops short, in this order, each on its own and
# none of them fatal: the heaters off, the fan off, the motors free. No move in the
# plane -- a nozzle parked blind is worse than one left over where it stopped.
PRINT_SAFE_OFF = ("M104 S0", "M140 S0", "M107", "M84")
# A print stopped or held while it lays plastic first draws the plastic back and raises
# the nozzle off the part, straight up from where it is: a hot nozzle left touching the
# part melts into it, and the next homing starts from inside it. The moves are relative
# and the file's absolute mode is put back after, whatever the lines between answered.
# The plastic is drawn back only where the file has said its E is relative (M83): under
# an absolute E the same line would be a move to a place.
PRINT_LIFT_MM = 5
PRINT_RETRACT_MM = 2


def lift_lines(retract: bool) -> Tuple[str, ...]:
    """What raises the nozzle off the part where a print stops or is held."""
    drawn = (f"G1 E-{PRINT_RETRACT_MM} F1800",) if retract else ()
    return ("G91", *drawn, f"G1 Z{PRINT_LIFT_MM} F600", "G90")


def lower_lines(retract: bool) -> Tuple[str, ...]:
    """What puts the nozzle back on the part where a held print goes on: the lift undone,
    then the plastic it drew back."""
    pushed = (f"G1 E{PRINT_RETRACT_MM} F1800",) if retract else ()
    return ("G91", f"G1 Z-{PRINT_LIFT_MM} F600", *pushed, "G90")
PRINT_PROGRESS_EVERY = 20  # lines between announcements on the link
# What a printer is doing while a line is in flight, said as the job's stage: a wait for
# heat (M109, M190), homing (G28), probing the bed (G29); then, by the layers the slicer
# marks (`;LAYER_CHANGE`), the first layer and the rest. Before a marked file's first
# layer, a line that is none of these keeps the stage it is in -- `starting`, the job's
# own word, until the start's first heating, homing or probing -- as setting a
# temperature, levelling on and the purge are part of the start, not printing; after it,
# and throughout a file that marks no layers, such a line is the running stage,
# `printing`. A router's stage is its running stage throughout.
PRINT_PHASES = {"M109": "heating", "M190": "heating", "G28": "homing", "G29": "probing"}
FIRST_LAYER = "first layer"
# A park for the camera (slicer/parking.py), said in the file: the head at its spot, after
# the board has answered that its moves are done, until it is back. Its stage is
# ``parked``, which the Workspace takes a frame at and alfred lines its pictures against.
PARKED = "parked"
PARKED_MARK = ";CAMERA_PARKED"
PARK_END_MARK = ";CAMERA_PARK_END"
# The most stages a job's record keeps, the newest: a print's are its start's few, its
# layers' two and each pause, far fewer.
STAGES_KEPT = 200


PRINT_LOG_EVERY = 500  # lines between progress notes in the comms log


def layer_mark(raw: str) -> bool:
    """Whether a file's line marks a layer, as the slicer writes it: ``;LAYER_CHANGE`` at the
    start of the line. A file marks its layers when one of its lines does; the same test
    counts them."""
    return raw.startswith(";LAYER_CHANGE")


def print_phase(cmd: str) -> Optional[str]:
    """The stage a printer is in while ``cmd`` is in flight, or None for a line that is
    no heating, homing or probing."""
    word = cmd.split(maxsplit=1)[0].upper() if cmd else ""
    return PRINT_PHASES.get(word)


class PrintJob:
    """Stream a kept file over the link, one line per ``ok``, on a thread.

    ``ok`` is the flow control: the firmware answers it when it has queued
    the line, so its planner stays fed and the host never runs ahead of it.
    Pausing stops the feed (the firmware finishes what it has queued; a router
    is also held, ``!``, so it stops where it is); cancelling stops it and
    sends ``PRINT_SAFE_OFF`` to a printer, or holds and resets a router, which
    empties its queue and turns the spindle off. Between two lines the link is
    free, which is where polls and a temperature change go.

    The stream is a job (``apothecary/jobs.py``): a print on a printer, a cut
    on a router, by ``kind``. ``job`` is what it records from the start -- the
    machine, where it is pinned, the part it makes, the file it runs --
    ``current()`` the job as it stands now, and ``record`` the job as it ended.
    """

    def __init__(
        self,
        port: str,
        file: PrintFile,
        links: gcode.PrinterLinks,
        place: Optional[jobs.Place] = None,
        part: Optional[jobs.JobPart] = None,
        identity: Optional[str] = None,
        sha256: Optional[str] = None,
        firmware: Optional[str] = None,
        kind: str = "print",
    ):
        self.port, self.file, self.links = port, file, links
        self.op = jobs.operation(kind)
        if self.op is None:
            raise ValueError(f"no machine offers a {kind!r}")
        self.dialect = dialects.BY_MACHINE[self.op.machine]
        self.grbl = self.op.machine == grbl.MACHINE
        # A router's planner room, counted as a sender counts it; a printer's `ok` is
        # its flow control.
        self._room = grbl.PlannerRoom() if self.grbl else None
        self._paused_from: Optional[str] = None
        self._pauses = 0  # pauses landed: one during a wait for room is why it gave up
        self.running_stage = self.op.busy or kind
        # The stages a job runs in: a pause holds any of them.
        self.running_stages = {self.running_stage, "finishing"}
        if not self.grbl:
            self.running_stages |= set(PRINT_PHASES.values()) | {FIRST_LAYER, PARKED}
        # Each stage the job has been in and when it began, by this server's clock: the
        # first is the job's start.
        self.started = datetime.now(timezone.utc)
        self._stage = "starting"
        self.stages: List[dict] = [{"stage": self._stage, "from": self.started.isoformat()}]
        # Held while a stage is decided: the line in flight's never lands over a pause's or
        # a cancel's said in the same instant.
        self._staging = threading.Lock()
        # Held through a whole pause or resume -- its stage, the feed's gate and a router's
        # HOLD or RESUME, which is written and not waited on -- so two said at once (a double
        # tap) land one after the other, never one inside the other. A cancel never takes
        # it: a stop is never held behind a control.
        self._controls = threading.RLock()
        self.sent = 0
        self.total = file.lines
        self.current: Optional[str] = None
        # The operation the file says it is in (`(op i/n pass p/m: ...)`, as
        # apothecary.cam writes one before each): a cut names it as it streams.
        self.operation: Optional[str] = None
        self.finished: Optional[datetime] = None
        self.error: Optional[str] = None
        self.firmware = firmware
        self.job = jobs.Job(
            id=jobs.new_id(self.started, port),
            kind=self.op.kind,
            machine=jobs.JobMachine(
                kind=self.op.machine,
                port=port,
                identity=identity,
                path=place.path if place is not None else None,
            ),
            site=place.site if place is not None else None,
            part=part,
            input=jobs.JobInput(name=file.name, size=file.size, sha256=sha256, file_id=file.id),
            started_at=self.started,
            detail=self._detail(),
        )
        self.record: Optional[jobs.Job] = None  # the job as it ended
        self._go = threading.Event()
        self._go.set()
        self._stop = threading.Event()
        self._quiet = False
        # Whether the print is laying plastic (past its start, not parked for the
        # camera), whether its file has said its E is relative, and whether the nozzle
        # stands lifted off the part by a hold (lift_lines).
        self._laying = False
        self._e_relative: Optional[bool] = None
        self._lifted = False
        self._lift_said: List[str] = []
        self.thread = threading.Thread(target=self._run, daemon=True, name=f"{kind}-{port}")

    @property
    def stage(self) -> str:
        return self._stage

    @stage.setter
    def stage(self, word: str) -> None:
        if getattr(self, "_stage", None) != word:
            self._stage = word
            self.stages.append({"stage": word, "from": datetime.now(timezone.utc).isoformat()})
            del self.stages[:-STAGES_KEPT]

    def _detail(self) -> dict:
        detail = {
            "sent": self.sent,
            "total": self.total,
            "stage": self.stage,
            "stages": [dict(s) for s in self.stages],
        }
        if self.firmware:
            detail["firmware"] = self.firmware
        return detail

    def progress(self) -> float:
        return (self.sent / self.total) if self.total else 0.0

    def now(self) -> jobs.Job:
        """The job as it stands: its progress and stage, or how it ended."""
        if self.record is not None:
            return self.record
        return self.job.model_copy(update={"progress": self.progress(), "detail": self._detail()})

    def snapshot(self) -> dict:
        elapsed = ((self.finished or datetime.now(timezone.utc)) - self.started).total_seconds()
        return {
            "kind": self.op.kind,
            "port": self.port,
            "job_id": self.job.id,
            "part": self.job.part.path if self.job.part is not None else None,
            "file_id": self.file.id,
            "name": self.file.name,
            "stage": self.stage,
            "sent": self.sent,
            "total": self.total,
            "progress": (self.sent / self.total) if self.total else 0.0,
            "current": self.current,
            "operation": self.operation,
            "since": self.started.isoformat(),
            "finished": self.finished.isoformat() if self.finished else None,
            "elapsed_s": round(elapsed, 1),
            "error": self.error,
            "record_id": self.record.id if self.record else None,
            "running": self.finished is None,
        }

    def pause(self) -> None:
        # A router's lines are answered when queued, so a cut whose last line is sent
        # is still running on the controller (``finishing``): it is held the same.
        with self._controls:
            with self._staging:
                if self.finished is not None or self.stage not in self.running_stages:
                    return
                self._paused_from = self.stage
                self._pauses += 1
                self._go.clear()
                self.stage = "paused"
            self._realtime("HOLD")  # a router stops where it is; a printer finishes its queue
            self._announce()

    def resume(self) -> None:
        with self._controls:
            with self._staging:
                if self.finished is not None or self.stage != "paused":
                    return
                self.stage = self._paused_from or self.running_stage
            self._realtime("RESUME")
            self._go.set()
            self._announce()

    def _realtime(self, name: str) -> None:
        """One of GRBL's realtime characters, written at once and not waited on: GRBL answers
        neither a hold nor a resume, and a read here would only hold the controls longer
        and take a status report meant for the poll. Nothing on a printer."""
        link = self.links.get(self.port)
        if self.grbl and link is not None:
            try:
                link.realtime(
                    grbl.REALTIME[name], now=True, label=name, timeout=0, origin=self.op.kind
                )
            except ToolchainError:
                pass  # the stream's own next line says whether the board is still there

    def _timeout(self, cmd: str) -> float:
        return self.dialect.line_timeout(cmd)

    def _heard(self, lines: List[str]) -> None:
        """The temperatures a printer said while a line was in flight, kept with the
        stage it is in: what the nozzle and the bed read as the stage began and as it
        last said, the least and the most between, and what each was set to. A wait
        for heat and a probe say them once a second, and they were read and dropped."""
        if self.grbl or not self.stages:
            return
        for line in lines:
            if not gcode.is_temperature_line(line):
                continue
            said = gcode.parse_m105(line)
            hot = said["hotends"][0] if said["hotends"] else None
            bed = said["bed"]
            now = {
                "nozzle": hot.actual if hot else None,
                "nozzle_to": hot.target if hot else None,
                "bed": bed.actual if bed else None,
                "bed_to": bed.target if bed else None,
            }
            kept = self.stages[-1].setdefault("temps", {"said": 0, "first": now})
            kept["said"] += 1
            kept["last"] = now
            for key in ("nozzle", "bed"):
                if now[key] is None:
                    continue
                low, high = kept.get(f"{key}_least"), kept.get(f"{key}_most")
                kept[f"{key}_least"] = now[key] if low is None else min(low, now[key])
                kept[f"{key}_most"] = now[key] if high is None else max(high, now[key])

    def _aside(self, link: gcode.GcodeLink, lines: Tuple[str, ...]) -> None:
        """``lines`` sent each on its own, none of them fatal, and what was said kept for
        the job's log: the mode put back is tried whatever the move before it answered."""
        for cmd in lines:
            try:
                said = link.command(cmd, timeout=20.0, origin=self.op.kind, quiet=True)
                self._lift_said += [f"> {cmd}", *said]
            except ToolchainError as exc:
                self._lift_said.append(f"({cmd} not answered: {exc})")

    def _lift(self, link: gcode.GcodeLink) -> None:
        """The nozzle raised off the part, once, where a printer is laying plastic."""
        if self.grbl or not self._laying or self._lifted:
            return
        self._lifted = True
        self._aside(link, lift_lines(bool(self._e_relative)))

    def _lower(self, link: gcode.GcodeLink) -> None:
        """A lift undone, as a held print goes on."""
        if not self._lifted:
            return
        self._lifted = False
        self._aside(link, lower_lines(bool(self._e_relative)))

    def _interrupted(self) -> bool:
        """Whether the job was paused or stopped: what a wait on the controller watches."""
        return self._stop.is_set() or not self._go.is_set()

    def _turn_for(self, link: gcode.GcodeLink, cmd: str) -> bool:
        """Wait until ``cmd`` may be sent: the job not paused, and on a router the
        planner with room for it. False once the job is stopped. A pause that lands
        while the line waits for room keeps the line, which waits out the pause and
        asks for room again; room that never comes within a move's time is the
        job's failure, never a line left out."""
        while True:
            while not self._go.wait(0.2):
                if self._stop.is_set():
                    return False
                # Held while it lays plastic: the nozzle off the part until it goes on.
                self._lift(link)
            if self._stop.is_set():
                return False
            self._lower(link)
            pauses = self._pauses
            if self._room is None or self._room.wait(link, cmd, self._interrupted):
                return True
            # A pause that landed during the wait gave it up, though a resume may
            # have followed before this line: the line waits out the pause, if any
            # is left, and asks again.
            if not self._interrupted() and self._pauses == pauses:
                raise ToolchainError(
                    f"{self.port}: the planner had no room for {cmd} within "
                    f"{grbl.JOB_MOVE_TIMEOUT_S:.0f}s: the cut is stopped there"
                )

    def _same_boot(self, link: gcode.GcodeLink, boots: int) -> None:
        """ToolchainError once the board has said its boot banner since the job began:
        it restarted, cold and with no position, and the rest of the file is not for
        the board it now is."""
        if link.restarts != boots and not self._stop.is_set():
            raise ToolchainError(
                f"{self.port}: the board restarted under the {self.op.kind} (its boot "
                f"banner arrived after line {self.sent} of {self.total}): nothing more "
                "of the file is sent"
            )

    def cancel(self, quiet: bool = False) -> None:
        """Stop feeding; ``quiet`` skips the safe-off (the board is already halted). It waits
        for no pause or resume in progress: the emergency stop cancels the job before it
        sends the stop, and a stop must go at once."""
        if self.finished is None:
            self._quiet = quiet
            with self._staging:
                self.stage = "cancelling"
                self._stop.set()
            self._go.set()  # a paused print must wake to notice
            self._announce()
            link = self.links.get(self.port)
            if not quiet and not self.grbl and link is not None:
                # A printer waiting on its bed or nozzle answers nothing until it is
                # hot: the wait is broken at once, so the safe-off is next and not
                # minutes behind it. Harmless to a board that is not waiting.
                try:
                    link.ahead("M108", origin=self.op.kind)
                except ToolchainError:
                    pass  # the safe-off says what the board still answers

    def _announce(self) -> None:
        link = self.links.get(self.port)
        if link is not None and (self.finished is None):
            link.job = self.snapshot()
            # Told to the jobs' readers when the stage or the whole percent has changed.
            jobs.moved(self.job.id, self.now)

    def _end(self, outcome: str, tail: List[str], start: Optional[dict] = None) -> jobs.Job:
        """The job as it ended, kept; a store that cannot be written does not stop the end.
        ``start`` is what the board said of its levelling before the first layer."""
        if outcome == "failed":
            reason = self.error
        elif outcome == "cancelled":
            if self._quiet:
                reason = "stopped by the emergency stop"
            elif self.grbl:
                reason = "cancelled; held and reset, spindle off"
            else:
                reason = "cancelled; heaters and fan off, motors free"
        else:
            reason = None
        self.record = self.job.model_copy(
            update={
                "finished_at": datetime.now(timezone.utc),
                "outcome": outcome,
                "reason": reason,
                "progress": self.progress(),
                "detail": self._detail() | ({"start": start} if start else {}),
                "log": tail,
            }
        )
        try:
            jobs.end(self.record)
        except (OSError, ValueError) as exc:
            link = self.links.get(self.port)
            if link is not None:
                link.log.add("sys", f"{self.op.kind} not recorded: {exc}", self.op.kind)
        return self.record

    def _run(self) -> None:
        link = self.links.get(self.port)
        if link is None:
            self.error = "no link"
            self.stage = "failed"
            self._end("failed", [])
            self.finished = self.record.finished_at
            return
        tail: List[str] = []
        # What the board answered before the first layer: the start's levelling said.
        start: List[str] = []
        starting = True
        layers = 0  # the layers the slicer has marked so far
        parked = False  # the head held clear of the part for the camera (slicer/parking.py)
        outcome = "done"
        kind = self.op.kind
        try:
            text = _print_file_path(self.file.id).read_text(encoding="utf-8")
            link.log.add("sys", f"{kind} started: {self.file.name} ({self.total} lines)", kind)
            # A printer's file that marks its layers is in its start until the first, and a
            # pause holds it there as in any stage it runs in.
            marked = not self.grbl and any(layer_mark(line) for line in text.splitlines())
            with self._staging:
                if marked:
                    self.running_stages.add("starting")
                else:
                    self.stage = self.running_stage
            self._announce()
            boots = link.restarts
            for raw in text.splitlines():
                if layer_mark(raw):
                    starting = False
                    layers += 1
                # A park for the camera (slicer/parking.py): ``parked`` from where the head
                # stands at its spot until it is back.
                if not self.grbl and raw.startswith(PARKED_MARK):
                    parked = True
                elif not self.grbl and raw.startswith(PARK_END_MARK):
                    parked = False
                for said in split_comments(raw)[1]:
                    if OPERATION_COMMENT.match(said):
                        self.operation = said
                        self._announce()
                cmd = gcode.strip_gcode(raw)
                if not cmd:
                    continue
                self._laying = not self.grbl and layers >= 1 and not parked
                if not self._turn_for(link, cmd):
                    outcome = "cancelled"
                    break
                if not self.grbl:
                    word = cmd.split(None, 1)[0].upper()
                    if word in ("M82", "M83"):
                        self._e_relative = word == "M83"
                    now = PARKED if parked else print_phase(cmd)
                    if now is None and not (marked and layers == 0):
                        now = FIRST_LAYER if layers == 1 else self.running_stage
                    with self._staging:
                        moved = (
                            now is not None
                            and now != self.stage
                            and self.stage not in ("paused", "cancelling")
                            and not self._stop.is_set()
                        )
                        if moved:
                            self.stage = now
                    if moved:
                        self._announce()
                link.sweep()
                self._same_boot(link, boots)
                self.current = cmd
                lines = link.command(cmd, timeout=self._timeout(cmd), origin=kind, quiet=True)
                self._heard(lines)
                tail = (tail + [f"> {cmd}", *lines])[-200:]
                if starting:
                    # Heating's reports and the busy lines a probe says are none of it,
                    # and a long wait for the bed would fill the start's room first.
                    said = [
                        s
                        for s in lines
                        if not (gcode.is_temperature_line(s) or gcode.BUSY_RE.match(s))
                    ]
                    start += said[: max(0, START_SAID_MOST - len(start))]
                self.sent += 1
                self._same_boot(link, boots)
                if self.sent % PRINT_PROGRESS_EVERY == 0 or self.sent == self.total:
                    self._announce()
                if self.sent % PRINT_LOG_EVERY == 0:
                    link.log.add("sys", f"{kind}: {self.sent}/{self.total} lines sent", kind)
                # Let a poll take the link between lines: a moment when one waits for
                # it, since the next line would take the lock back the instant it is
                # let go; a tick otherwise.
                time.sleep(0.02 if link.waiters else 0.001)
            else:
                if self.grbl:
                    # The router is finished when its controller is idle again.
                    self.stage = "finishing"
                    self._announce()
                    ended = grbl.await_idle(link, self._stop.is_set)
                if self._stop.is_set():
                    outcome = "cancelled"
                else:
                    if self.grbl:
                        if ended != "idle":
                            raise ToolchainError(
                                f"{self.port}: every line was sent and the controller is "
                                f"{ended}: the cut did not finish"
                            )
                        # Idle with every line run: a file that never said M5 does not
                        # leave the spindle turning behind a cut recorded as done.
                        tail = (tail + ["> M5", *link.command("M5", timeout=10.0, origin=kind)])[
                            -200:
                        ]
                    self.stage = "done"
            if outcome == "cancelled":
                self.stage = "cancelled"
        except (ToolchainError, ValueError, OSError) as exc:
            if self._stop.is_set():
                # Stopped, and the line in flight ended with the stop: the board
                # halted or reset under it, as it was asked to.
                outcome, self.stage = "cancelled", "cancelled"
            else:
                outcome = "failed"
                self.error = str(exc)
                self.stage = "failed"
        if outcome != "done" and not self._quiet:
            # Stopped while it lays plastic: the nozzle off the part before the heat goes.
            self._lift(link)
            tail = (tail + self._lift_said + safe_off(link, self.op.machine, kind))[-200:]
        ended = self._end(outcome, tail, None if self.grbl else levelled_by(start)).finished_at
        link.log.add(
            "sys",
            f"{kind} {outcome}: {self.file.name}, {self.sent}/{self.total} lines"
            + (f" -- {self.error}" if self.error else ""),
            kind,
        )
        link.job = None
        self.finished = ended  # last: a snapshot that says "not running" names the record


# The board's answers kept from a print's start, before its first layer, its heaters'
# reports and busy lines left out: a probe of a 5 x 5 grid at verbosity 3 says a few lines
# a point, its mesh and offset a few more.
START_SAID_MOST = 400


def levelled_by(lines: List[str]) -> Optional[dict]:
    """What a print's start had the board say of its levelling (compose.SAID_LINES):
    whether levelling was on, the probe's offset, the mesh it follows and its range, and
    where its probe said the grid lies. The mesh is kept as a bed reading keeps one
    (``LevelingRecord.mesh``: its rows as the board printed them), so the bed a print was
    laid on is read beside the bed readings. None when it said none of them."""
    on = gcode.parse_leveling_state(lines)
    offset = gcode.parse_probe_offset(lines)
    meshes = gcode.parse_meshes(lines)
    points = gcode.parse_probed_points(lines)
    if on is None and offset is None and not meshes and not points:
        return None
    mesh = meshes[0] if meshes else []
    said: dict = {"leveling_on": on, "probe_offset": offset}
    if mesh:
        said["mesh_range"] = gcode.mesh_stats(mesh).get("range")
        said["mesh"] = mesh
    if points:
        said["area"] = gcode.probed_area(points, mesh)
        said["points"] = len(points)
    return said


def safe_off(link: gcode.GcodeLink, machine: str, origin: str) -> List[str]:
    """What ends a job that did not end done, sent to its machine; what was said.
    A router is held and reset: the hold stops the tool where it is, the reset
    empties the queue and turns the spindle off, and says so in the banner it
    answers with. A printer is sent ``PRINT_SAFE_OFF``, every line of it tried: a
    hotend left on because the fan line before it timed out is the failure this
    exists to prevent."""
    said: List[str] = []
    if machine == grbl.MACHINE:
        for name in ("HOLD", "RESET"):
            try:
                heard = link.realtime(
                    grbl.REALTIME[name], now=True, label=name, timeout=1.0, origin=origin
                )
                said += [f"> {name}", *heard]
            except ToolchainError as exc:
                said.append(f"({name} not answered: {exc})")
    else:
        for cmd in PRINT_SAFE_OFF:
            try:
                said += link.command(cmd, timeout=10.0, origin=origin)
            except ToolchainError as exc:
                said.append(f"({cmd} not answered: {exc})")
    return said


_PRINTS: Dict[str, PrintJob] = {}
# One start at a time: whether a job holds the port is asked and answered as one act,
# so two starts at once are one job and one refusal, never two files on one port. Every
# kind of job takes it to start: a print or a cut, a bed reading, a loop's experiment
# (firmware/loops.py, as ``STARTING``).
_STARTING = threading.Lock()
STARTING = _STARTING


def at_work(links: Optional[gcode.PrinterLinks] = None) -> List[str]:
    """What a machine here is doing, or is about to be asked to do, that a restart of
    this server would cut into; empty when it would cut into nothing. A print or a
    cut streaming, a bed reading or a table map under way, and each port whose control
    is armed: a person armed it to move the machine, and a home or a jog sent by hand
    is a line in flight with no job to show for it. What restarts a server for a
    reason of its own asks this first (``GET /firmware/busy``)."""
    links = links or gcode.get_printer_links()
    said = [
        f"{job.port}: a {job.op.kind} is {job.stage}"
        for job in list(_PRINTS.values())
        if job.finished is None
    ]
    said += [
        f"{job.port}: {job.what} is {job.stage}"
        for job in list(_LEVELING.values())
        if job.finished is None
    ]
    said += [f"{job.port}: {job.what} is {job.stage}" for job in _tuning()]
    said += [f"{port}: control is armed" for port in links.control.armed_ports()]
    return said


def _tuning() -> list:
    """The loop experiments running (firmware/loops.py), which import this module."""
    from . import loops

    return loops.running()


def _tuning_on(port: str):
    from . import loops

    return loops.tuning_job(port)


def stop_jobs(timeout: float = 20.0) -> List[str]:
    """Every job this process runs, ended as its own cancel ends it -- a printer's
    heaters and fan off and its motors free, a router held and reset, its spindle
    off -- and waited for; what was done, a line a job. For the server as it
    stops: a job's thread dies with the process, and without this what the job
    turned on stays on with nothing left to turn it off. A job still behind a line
    its board has not answered when ``timeout`` runs out is sent the stop itself."""
    said: List[str] = []
    streaming = [job for job in list(_PRINTS.values()) if job.finished is None]
    reading = [job for job in list(_LEVELING.values()) if job.finished is None]
    tuning = _tuning()
    for job in (*streaming, *reading, *tuning):
        job.cancel()
    end = time.monotonic() + timeout
    for job in (*streaming, *reading, *tuning):
        job.thread.join(max(0.0, end - time.monotonic()))
        what = job.op.kind if isinstance(job, PrintJob) else job.what
        if not job.thread.is_alive():
            said.append(f"{job.port}: {what} stopped with the server, and made safe")
            continue
        try:
            printer_control(job.port, emergency_stop_for(job.port))
            said.append(f"{job.port}: {what} did not end in {timeout:.0f}s: the stop was sent")
        except (ValueError, ToolchainError) as exc:
            said.append(f"{job.port}: {what} did not end, and the stop was not sent: {exc}")
    return said


def _end_orphans(
    port: str, link: gcode.GcodeLink, status: gcode.PrinterStatus, state: FirmwareState
) -> None:
    """The jobs kept as running on this machine that nothing runs (a server died under
    them), ended as failed now that its port is open again, and the machine made
    safe as their own end would have made it -- unless it is plainly doing something
    else: a printer printing from its card is left alone, and a router that is not
    idle is not reset under whatever moves it; an idle one's spindle is turned off."""
    cached = state.cached_device(port)
    for job in jobs.orphaned(port, cached.identity if cached is not None else None):
        op = jobs.operation(job.kind)
        did = "nothing was sent"
        if op is not None and op.kind in MADE_SAFE:
            if op.machine == grbl.MACHINE:
                if status.state == "idle":
                    try:
                        link.command("M5", timeout=10.0, origin=op.kind)
                        did = "the spindle was turned off (M5)"
                    except ToolchainError as exc:
                        did = f"M5 was not answered: {exc}"
                else:
                    did = f"the router is {status.state} and was sent nothing"
            elif status.sd_printing:
                did = "the printer is printing from its card and was sent nothing"
            else:
                safe_off(link, op.machine, op.kind)
                did = "heaters and fan were turned off and the motors freed"
        said = f"{jobs.STOPPED}; when its port was next opened, {did}"
        try:
            jobs.end(
                job.model_copy(
                    update={
                        "finished_at": datetime.now(timezone.utc),
                        "outcome": "failed",
                        "reason": said,
                    }
                )
            )
        except (OSError, ValueError):
            pass
        link.log.add("sys", f"{job.kind} {job.id}: {said}", job.kind)


def jobs_ports() -> List[str]:
    """Every port a job, a reading or a heater experiment was started on and is kept for,
    running or ended."""
    from . import loops

    return list({*_PRINTS, *_LEVELING, *loops.tuning_ports()})


def tuning_on(port: str):
    """The heater experiment on ``port``, running or ended; None where none was begun."""
    return _tuning_on(port)


def print_job(port: str) -> Optional[PrintJob]:
    ports_now()  # a port that changed hands has let go of the last board's
    return _PRINTS.get(port)


def _file_fits(file: PrintFile, port: str, kind: Optional[str]) -> None:
    """ValueError unless ``file`` was kept for the kind of machine on ``port``: a
    printer's file on a router homes it with G28 and waits out its millisecond dwells
    as seconds, and a router's on a printer cuts into the bed."""
    can.raise_for(can.misfit(file, port, kind), "file")


def _sha256_of(file: PrintFile) -> str:
    """The kept file's hash: from its description when it carries one, else from its
    bytes."""
    if file.sha256:
        return file.sha256
    digest = hashlib.sha256()
    with _print_file_path(file.id).open("rb") as kept:
        for block in iter(lambda: kept.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def start_print(
    port: str,
    file_id: str,
    part: Optional[str] = None,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
) -> PrintJob:
    """Begin streaming a kept file to ``port`` -- a print on a printer, a cut on a
    router -- as a job; needs the latch armed.

    ``part`` is the path of the part or piece the job makes, in the site the
    machine is pinned in (``apothecary/jobs.py``'s ``part_at``); the job
    records it, with where the machine stands and the file it runs.

    Raises ``ValueError`` when the file is unknown or refused, or the part is
    not one of the printer's site, ``ControlNotArmed`` with the latch down,
    ``PortHeld`` when a job (a print, a bed reading, the card) already has the
    machine, and ``ToolchainError`` when the port is not a printer.
    """
    state = state or get_state()
    links = links or gcode.get_printer_links()
    with _STARTING:
        return _start_print(port, file_id, part, state, links)


def _start_print(
    port: str,
    file_id: str,
    part: Optional[str],
    state: FirmwareState,
    links: gcode.PrinterLinks,
) -> PrintJob:
    file = print_file(file_id)
    can.raise_for(can.file_problem(file, file_id), "file")
    place = jobs.place_of(port)
    chosen = jobs.part_at(place, part)
    can.raise_for(
        can.not_armed(
            port,
            links.control.armed(port),
            "a job heats, turns and moves the machine -- arm control first",
        ),
        "armed",
    )
    can.raise_for(
        can.print_start_blocked(port, _PRINTS.get(port), _LEVELING.get(port), _tuning_on(port)),
        "held",
    )
    if links.get(port) is None:
        printer_status(port, state=state, links=links)
    link = links.get(port)
    if link is None:
        raise ToolchainError(f"{port}: no printer link (is it a G-code printer?)")
    can.raise_for(can.card_printing(port, _LAST_STATUS.get(port)), "held")
    cached = state.cached_device(port)
    _file_fits(file, port, machine_kind(cached))
    can.raise_for(can.turns_unfitted(file, port), "file")
    can.raise_for(can.written_for_another(file, port), "file")
    if machine_kind(cached) == grbl.MACHINE:
        unplaced = grbl.not_placed(link)
        if unplaced:
            can.raise_for(f"{port}: {unplaced}", "placed")
    job = PrintJob(
        port,
        file,
        links,
        place=place,
        part=chosen,
        identity=cached.identity if cached is not None else None,
        sha256=_sha256_of(file),
        firmware=cached.printer.firmware_name if cached and cached.printer else None,
        kind=jobs.CUT.kind if machine_kind(cached) == grbl.MACHINE else jobs.PRINT.kind,
    )
    # Kept before it holds anything: a job that cannot be written never starts.
    jobs.begin(job.job, live=job.now)
    _PRINTS[port] = job
    link.job = job.snapshot()
    job.thread.start()
    return job


def printer_query(
    port: str,
    command: str,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
) -> PrinterQueryResult:
    """One allowlisted report code over the held link (opened and identified on first use)."""
    state = state or get_state()
    links = links or gcode.get_printer_links()
    cmd = normalise_query(port, command, state)  # ValueError for anything that is not a report
    held = links.get(port)
    can.raise_for(can.query_held(port, held.job if held is not None else None), "held")
    if links.get(port) is None:
        printer_status(port, state=state, links=links)  # identifies + opens; offline if it cannot
    link = links.get(port)
    if link is None:
        raise ToolchainError(f"{port}: no printer link (is it a G-code printer?)")
    cmd = normalise_query(port, command, state)  # in the dialect the port speaks
    lines = dialect_for(port, state).query(link, cmd)
    return PrinterQueryResult(
        port=port, command=cmd, lines=lines, queried_at=datetime.now(timezone.utc)
    )


def port_of_board(identity: str) -> Optional[str]:
    """The port the board a pin names is on now: by its serial number, its make
    (``usb:vvvv:pppp``) or a port typed as the pin, among the newest scan's devices (as a
    pin's row finds its board, starting no scan) and then the serial engine's port list.
    None where no port holds it."""
    key = identity.strip()

    def names(port: str, serial: Optional[str], vid, pid) -> bool:
        if key.startswith("/"):
            return os.path.realpath(key) == os.path.realpath(port)
        if key.lower().startswith("usb:"):
            return usb_make(vid, pid) == key.lower()
        return (serial or "").strip().lower() == key.lower()

    try:
        scanned = detected_devices(any_age=True)
    except ToolchainError:
        scanned = []
    listed = sorted(ports_now().items())
    held = set(p for p, _ in listed)
    for d in scanned:
        if names(d.port, d.serial_number, d.vid, d.pid) and (not held or d.port in held):
            return d.port
    for port, board in listed:
        if names(port, board.serial_number, board.vid, board.pid):
            return port
    return None


def nozzle_at(
    port: str,
    state: Optional[FirmwareState] = None,
    links: Optional[gcode.PrinterLinks] = None,
) -> dict:
    """Where the nozzle on ``port`` stands, as its board says it (``M114``), and the axes
    homed since the board started (``GcodeLink.homed``): ``{x, y, z, homed}``."""
    links = links or gcode.get_printer_links()
    said = printer_query(port, "M114", state=state, links=links)
    at = gcode.parse_m114(said.lines)
    if at is None:
        raise ToolchainError(f"{port}: M114 said no position ({' | '.join(said.lines)[:200]})")
    link = links.get(port)
    return {**at, "homed": sorted(link.homed) if link is not None else []}


# --- observed: serial -------------------------------------------------------------


class SerialStreams:
    """Open serial monitors, one per port, stoppable as a group: arduino-cli's, or
    the Rust module's own (``serial_monitor.py``), as ``listener_argv`` says.

    Uploads and probes need the port; ``stop_all()`` is called before any
    task starts so a devkit's Machine listening never blocks a flash -- it
    listens again when the task ends.
    """

    def __init__(self):
        self._procs: Dict[str, subprocess.Popen] = {}
        self._lock = threading.Lock()

    def open(self, port: str, baud: int, cli: Optional[ArduinoCli] = None) -> subprocess.Popen:
        argv = cli.monitor_argv(port, baud) if cli is not None else listener_argv(port, baud)
        with self._lock:
            self._kill(port)
            proc = subprocess.Popen(
                argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",  # ROM bootloaders chatter at other baud rates: garbage, not fatal
                bufsize=1,
                env=subprocess_env(),
            )
            self._procs[port] = proc
            return proc

    def close(self, port: str) -> None:
        with self._lock:
            self._kill(port)

    def stop_all(self) -> None:
        with self._lock:
            for port in list(self._procs):
                self._kill(port)

    def _kill(self, port: str) -> None:
        proc = self._procs.pop(port, None)
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()

    @property
    def open_ports(self) -> List[str]:
        with self._lock:
            return [p for p, proc in self._procs.items() if proc.poll() is None]


def listener_argv(port: str, baud: int) -> List[str]:
    """How ``port`` is listened to: by the module that found it, else by the first
    that can listen at all -- arduino-cli's monitor, or Apothecary's own pyserial
    monitor for Rust (``serial_monitor.py``)."""
    from .modules import modules

    finder = found_by(port)
    for module in sorted(modules(), key=lambda m: m.id != finder):
        argv = module.monitor_argv(port, baud)
        if argv is not None:
            return argv
    raise ToolchainError(
        "nothing can listen to the board: install arduino-cli (`apothecary firmware "
        "install`) or Rust for the ESP32 (`apothecary firmware install --rust-esp32`)"
    )


_STREAMS: Optional[SerialStreams] = None


def get_streams() -> SerialStreams:
    global _STREAMS
    if _STREAMS is None:
        _STREAMS = SerialStreams()
    return _STREAMS


def classify_lines(lines: List[str]) -> dict:
    running = None
    chip_line = None
    for line in lines:
        m = BANNER_RE.search(line)
        if m:
            running = m.group(1)
        m = CHIP_LINE_RE.match(line.strip())
        if m:
            chip_line = m.group(1).strip()
    return {"running_sketch": running, "chip_line": chip_line}


def listen(
    port: str,
    seconds: float = 3.0,
    baud: int = 115200,
    cli: Optional[ArduinoCli] = None,
    streams: Optional[SerialStreams] = None,
) -> ListenResult:
    """Capture ``seconds`` of serial output and say which sketch announced itself."""
    streams = streams or get_streams()
    # The window is counted from the first line received, not from process
    # start: arduino-cli spends a second or two on port discovery first.
    stop = threading.Event()
    lines: List[str] = []
    started = time.time()
    first_line_at: Optional[float] = None
    for item in stream_lines(port, baud, cli, streams, keepalive=0.5, stop=stop):
        now = time.time()
        if item is not None:
            lines.append(item)
            if not item.startswith("[apothecary:"):
                first_line_at = first_line_at or now
        heard_for = now - first_line_at if first_line_at is not None else 0.0
        if heard_for >= seconds or now - started >= seconds + 5:
            stop.set()
    tail = [ln for ln in lines if ln.strip()][-200:]
    return ListenResult(port=port, baud=baud, seconds=seconds, lines=tail, **classify_lines(tail))


REPLAY_MARKER = "[apothecary: serial replay detected -- reopening port]"


def _pump(fd: int, port: str):
    """Read ``fd`` in 4 KB chunks on a thread and hand them over a queue.

    ``select()`` only works on sockets on Windows, so the portable way to wait
    on a pipe with a timeout is a blocking reader thread; it ends when the
    monitor process closes its end (EOF or error puts ``b""`` on the queue).
    """
    import queue

    q: "queue.Queue[bytes]" = queue.Queue()

    def reader():
        try:
            while True:
                raw = os.read(fd, 4096)
                q.put(raw)
                if not raw:
                    return
        except OSError:
            q.put(b"")

    threading.Thread(target=reader, daemon=True, name=f"serial-pump-{port}").start()
    return q


def stream_lines(
    port: str,
    baud: int = 115200,
    cli: Optional[ArduinoCli] = None,
    streams: Optional[SerialStreams] = None,
    keepalive: float = 5.0,
    stop: Optional[threading.Event] = None,
    max_reopens: int = 3,
) -> Iterator[Optional[str]]:
    """Yield serial lines until ``stop`` is set or the monitor exits (a task took the port).

    Yields ``None`` after ``keepalive`` seconds of silence so an SSE writer can
    send a comment and notice a vanished client even when the board is quiet.

    Replay guard: some USB-UART bridges (a CP2102 under a realtime kernel, for
    one) occasionally hand back bytes they already delivered -- a few
    lines, or the same buffer thousands of times a second, with bytes lost in
    between. Genuine output cannot outrun the wire, so a token bucket refilled
    at the baud rate arbitrates: a chunk that overdraws the bucket is a
    replay and is dropped; a run of them means the port is wedged and the
    monitor is reopened (which clears it), with a marker line so the reader
    knows what happened. Real bursts fit comfortably -- the bucket holds the
    bridge's whole buffer several times over.
    """
    import queue

    streams = streams or get_streams()
    wire_rate = baud / 10.0  # bytes/s: 8 data bits + start + stop
    bucket_cap = (
        1024.0  # about twice a CP210x buffer; refills at wire rate, so legit output never waits
    )
    reopens = 0
    while True:
        proc = streams.open(port, baud, cli)
        assert proc.stdout is not None
        chunks = _pump(proc.stdout.fileno(), port)
        buf = ""
        quiet_since = time.time()
        tokens, refilled_at = bucket_cap, time.time()
        dropped_since, dropped = time.time(), 0
        recent = b""  # last few KB delivered, for spotting small verbatim replays
        replay = False
        try:
            while proc.poll() is None and not (stop and stop.is_set()):
                try:
                    raw = chunks.get(timeout=0.5)
                except queue.Empty:
                    if time.time() - quiet_since >= keepalive:
                        quiet_since = time.time()
                        yield None
                    continue
                if not raw:
                    break
                now = time.time()
                elapsed = now - refilled_at
                tokens = min(bucket_cap, tokens + elapsed * wire_rate)
                refilled_at = now
                # A small replay fits the bucket, but it is a verbatim repeat of
                # bytes just delivered, arriving in less time than the wire needs
                # to carry it. A sketch genuinely repeating itself at full wire
                # speed would take at least len(raw)/wire_rate seconds to do so.
                verbatim = len(raw) >= 8 and raw in recent and elapsed * wire_rate < len(raw) * 0.5
                recent = (recent + raw)[-4096:]
                if verbatim or len(raw) > tokens:
                    # Replayed bytes. Drop them; a run of drops means the port is wedged.
                    if now - dropped_since > 2.0:
                        dropped_since, dropped = now, 0
                    dropped += 1
                    if dropped >= 3:
                        replay = True
                        break
                    continue
                tokens -= len(raw)
                quiet_since = now
                buf += raw.decode("utf-8", "replace")
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    yield line.rstrip("\r")
        finally:
            if streams._procs.get(port) is proc:
                streams.close(port)
        if not replay or (stop and stop.is_set()):
            return
        reopens += 1
        yield REPLAY_MARKER
        if reopens > max_reopens:
            yield "[apothecary: giving up -- replug the board or check the USB-UART bridge]"
            return
        time.sleep(0.5)
