# Firmware: programming boards from Apothecary

A footpedal has an Arduino in it, and an RC snowplow has an ESP32. The bench has a 3D
printer whose mainboard already runs Marlin. The garage has a CNC router whose
controller runs Grbl_ESP32 ([the router](cnc.md) is the same seam in GRBL's dialect).

`apothecary firmware` at the command line, and the [Bench](#in-the-viewer-the-bench) and
each board's [Machine](#in-the-viewer-one-machine-per-board) in the viewer:

- install the toolchains;
- keep sketches, Arduino or [Rust](#rust-for-the-esp32), next to their parts;
- compile and upload them;
- say what each connected board is running;
- [monitor](#printers-boards-that-already-run-a-g-code-firmware) a board Apothecary does
  not program, and let it drive its node in the viewer.

> [!CAUTION]
> This page flashes real boards and drives a real printer. Heaters, motors and a router's bit are real. Stay at the machine, with a hand
> near its own power switch. [The README's caution](../README.md) says the rest, and that
> the code comes with no warranty and no liability.

Apothecary owns only the control plane. External engines build, flash and talk to serial
ports. They run as subprocesses and are never modified. pyserial alone is imported,
behind a swappable transport slot.

| Engine | Used for | Installed by |
|---|---|---|
| [arduino-cli](https://arduino.github.io/arduino-cli/) | boards, cores, libraries, compile, upload, serial monitor | `apothecary firmware install` (checksum-verified download into `~/.apothecary/tools/`) |
| [esptool](https://github.com/espressif/esptool) | chip identification and raw binary flashing of Espressif chips | detected: on `PATH`, bundled with the `esp32:esp32` core, or as a Python module |
| [cargo](https://doc.rust-lang.org/cargo/) on Espressif's Xtensa Rust ([rustup](https://rustup.rs) managing it) | building a Rust sketch for the classic ESP32, offline | `apothecary firmware install --rust-esp32` |
| [espflash](https://github.com/esp-rs/espflash) | flashing a Rust sketch's build to an ESP32, and asking its chip what it is | `apothecary firmware install --rust-esp32` |
| [pyserial](https://pyserial.readthedocs.io/) | the byte transport under the G-code printer seam, and how the Rust module finds ports and listens to a board | a declared dependency (`uv sync`); see [Serial engines](#serial-engines) |

**Toolchain modules.** Each way of building is a toolchain module
(`apothecary/firmware/modules/`): Arduino (arduino-cli, esptool) and Rust for the ESP32
(cargo, espflash). A module says what it builds, finds its tools (by the variable naming
one, then the tools dir, then `PATH`), reports their status, installs them, and builds
and flashes a sketch as steps the task runner runs. It may also find ports, listen to a
board and ask its chip what it is.

- `GET /firmware/toolchains` lists the modules.
- `GET /firmware/status` carries them as `toolchains`, beside `tools_dir` (where an
  install puts a tool) and `active_task` (the task running now).
- `apothecary firmware validate --json-out` prints the same `tools_dir` and
  `toolchains`.

Each entry holds its module's `ok`, its `tools` as found and its `problems`. Arduino's
entry alone holds `config_file`, `cores` and the `suggested_cores` the Bench offers.

## Setup

```bash
apothecary firmware install --esp32            # arduino-cli + the ESP32 core: parts/esp32_blink; start here
apothecary firmware install --avr              # the AVR core: parts/footpedal, on an Uno, Nano or Mega
apothecary firmware install --rust-esp32       # Rust for the classic ESP32; see below
apothecary firmware validate                   # each module and what it can do; exit 1 if arduino-cli is unusable
apothecary firmware boards                     # the boards connected now (--all: every board the installed cores target)
apothecary firmware cores --install rp2040:rp2040   # more cores; index URLs are added for you
apothecary firmware libraries --install FastLED --install "Control Surface@2.1.2"
```

| Variable | Meaning | Default |
|---|---|---|
| `APOTHECARY_TOOLS_DIR` | where Apothecary installs toolchains | `~/.apothecary/tools` |
| `APOTHECARY_STATE_DIR` | flash records, cached probes, bed readings, kept prints | `~/.apothecary` |
| `ARDUINO_CLI` | explicit path to an arduino-cli binary (checked first; `none` means none) | — |
| `CARGO`, `ESPFLASH` | explicit paths to the cargo and espflash a Rust sketch is built and flashed with (checked first; `none` means none) | — |
| `APOTHECARY_SERIAL_ENGINE` | byte transport for the printer seam and the Rust module's ports: `pyserial` or `simulated` | `pyserial` |
| `APOTHECARY_SIMULATED_DEVKIT` | with the simulated engine, the ports the Rust module finds, each a pretend devkit (comma-separated) | — |

[Configuration](configuration.md) lists every variable Apothecary reads. The tools dir
is under `$HOME`, never `XDG_DATA_HOME`.

**arduino-cli's config.** Every arduino-cli the seam starts gets `--config-file
~/.apothecary/tools/arduino-cli.yaml`, written from `stays_local.ARDUINO_CLI_CONFIG`.
The config allows no cloud board lookup, no update check, and named package indexes
only. The environment carries no proxy variable and no `ARDUINO_*` override, and
`~/.arduino15/arduino-cli.yaml` is not read. `apothecary firmware validate` names the
file in use.

On Linux the serial port must be writable by the user who runs Apothecary. That usually
takes `sudo usermod -aG dialout $USER` and a new login.

## Sketches live with their parts

A sketch is a folder holding a `.ino` of the same name. It can be anywhere under
`parts/`, including nested category folders:

```
parts/footpedal/footpedal.ino
parts/esp32_blink/esp32_blink.ino
```

An optional `firmware.json` beside the `.ino` supplies defaults:

```json
{
  "fqbn": "esp32:esp32:esp32",
  "cores": ["esp32:esp32"],
  "libraries": ["FastLED", "Control Surface@2.1.2"],
  "note": "Classic ESP32 devkits; use esp32:esp32:esp32s3 for an S3."
}
```

| Field | Purpose |
|---|---|
| `fqbn` | default board (`vendor:arch:board[:option=value,…]`); `--fqbn` or the GUI overrides it |
| `cores` | cores the sketch needs (informational; install with `firmware install --core`) |
| `libraries` | libraries to install, `Name` or `Name@Version` |
| `note` | shown under the sketch in the Bench and in a board's Flashing card |

A sketch that carries an arduino-cli *profile* (`sketch.yaml`, `sketch.json`) is not
built, since a profile would outrank the managed config.

A **Rust sketch** is a Cargo project in its part's folder. Its `firmware.json` names its
module:

```
parts/esp32_blink/rust/Cargo.toml          # [package] name = "esp32_blink"
parts/esp32_blink/rust/Cargo.lock          # the crates it is built from, vendored at install
parts/esp32_blink/rust/firmware.json       # {"toolchain": "rust-esp32", "chip": "esp32", ...}
parts/esp32_blink/rust/rust-toolchain.toml # channel = "esp" (the Xtensa Rust, as espup names it)
parts/esp32_blink/rust/.cargo/config.toml  # target xtensa-esp32-none-elf, build-std core
parts/esp32_blink/rust/src/main.rs         # esp-hal, no_std
```

A Rust sketch's name is its Cargo package's, and it is what the sketch announces.

**A sketch is always named with its toolchain**: `footpedal@arduino`,
`esp32_blink@arduino`, `esp32_blink@rust-esp32`. On the command line and in a route, a
name only one sketch has still finds it (`footpedal`). A name two sketches share is
refused with both ids.

A Rust sketch's `firmware.json` takes `note`, `baud` and `display` as an Arduino
sketch's does, and `chip` in place of an FQBN, so a build names no board. `Cargo.lock`
is committed, and an install vendors from it.

Build output goes to `.cache/firmware/<sketch id>/` (git-ignored), never into `parts/`.

## Build and upload

```bash
apothecary firmware sketches                 # what was found
apothecary firmware compile esp32_blink@arduino   # FQBN from firmware.json
apothecary firmware upload esp32_blink@arduino    # compile, then upload the fresh build
apothecary firmware upload footpedal --fqbn arduino:avr:nano:cpu=atmega328old -p /dev/ttyUSB1
apothecary firmware flash-bin /dev/ttyUSB0 0x0:.cache/firmware/esp32_blink@arduino/esp32_blink.ino.merged.bin --chip esp32
apothecary firmware compile esp32_blink@rust-esp32               # cargo build --release --offline
apothecary firmware upload esp32_blink@rust-esp32 -p /dev/ttyUSB0  # build, then espflash flash
```

A Rust sketch's compile is `cargo build --release --offline` in its folder, with
crates.io replaced by the vendored crates. Its upload builds, then `espflash flash
--skip-update-check --non-interactive --chip esp32 --port …` writes that build. Neither
takes `--fqbn`, because the project names its chip.

`upload` always compiles first and flashes that build, never a stale binary. The port is
auto-detected only when exactly one board is connected. With several, `upload` refuses
to guess.

### In the viewer: the Bench

The **Bench** is the same toolchain in the viewer. Choose Panels › Tools › Bench on the
ring, or open `/firmware`. [Walkthrough 05](../walkthrough/05-firmware.md) shows a
sketch chosen, built, flashed and heard through it.

| The Bench holds | Its controls |
|---|---|
| arduino-cli and esptool as installed | **Install** or **Update**; *force* downloads arduino-cli again |
| Every other toolchain module: Rust for the ESP32, and the [Stream Deck +](stream-deck.md) | **Install** (`POST /firmware/toolchains/{id}/install`); *force* fetches its tools again. The Stream Deck's install is refused, naming what installs each tool |
| The suggested cores | **Install** |
| Libraries | typed and installed |
| The sketches under `parts/` | **Compile**, and **Compile & upload** to a detected port, after asking |
| Raw flash with esptool | one `offset path` a line, after asking |
| The task log | the running task's output with **Cancel**, and the recent tasks |

Each act is a task (`POST /firmware/install`, `/cores/install`, `/libraries/install`,
`/sketches/{name}/compile` and `/upload`, `/esptool/flash`). Each verb is also a cell of
Panels › Tools › Bench. Panels › Bench › Install is a ring of the modules, with the
slicer's cell after them ([the slicer](slicer.md#in-the-page)). A board's own flashing
is in its [Machine](#in-the-viewer-one-machine-per-board).

## Rust for the ESP32

Rust on the classic ESP32 (the garage's `esp32_devkitc`, the ESP32 on the bench) is
[`esp-hal`](https://github.com/esp-rs/esp-hal), `no_std`, on Espressif's Xtensa Rust
toolchain, flashed with espflash.

`parts/esp32_blink/rust` says what the Arduino `esp32_blink` says, line for line at
115200 baud.

```bash
apothecary firmware install --rust-esp32        # once; --force fetches it all again
apothecary firmware validate                    # Rust for the ESP32: ✓ cargo, ✓ espflash, what it can do
```

`--rust-esp32` installs Rust for the ESP32 and nothing else. `apothecary firmware
install` with no flag, or with Arduino's flags (`--avr`, `--esp32`, `--core`,
`--library`, `--version`), installs nothing of Rust's. `apothecary check` and `firmware
validate` say which modules are installed.

The install puts everything under `~/.apothecary/tools/rust-esp32/`
(`APOTHECARY_TOOLS_DIR` moves it) and fetches each thing once. It touches nothing
outside that folder: no `~/.cargo`, `~/.rustup` or `~/.espup`, and no variable set for
the user.

The install fetches, each checked before it is opened:

- `rustup-init`, at a pinned version from `static.rust-lang.org`, checked against the
  `.sha256` published beside it. It runs with `CARGO_HOME` and `RUSTUP_HOME` in the
  tools dir.
- Xtensa Rust and rust-src from esp-rs/rust-build's GitHub release
  (`XTENSA_RUST_VERSION`), LLVM's libraries from espressif/llvm-project's
  (`LLVM_VERSION`) and GCC, the Xtensa linker, from espressif/crosstool-NG's
  (`GCC_VERSION`). Each is checked against its release's checksum file, or the SHA-256
  GitHub publishes for the asset where the release has none. They are linked into the
  tools dir's rustup as the `esp` toolchain (`rustup toolchain link`). espup is not
  used.
- espflash, from its GitHub release, checked against the SHA-256 GitHub publishes for
  it.
- The crates: `cargo vendor` puts every Rust sketch's `Cargo.lock` into `vendor/`, with
  the `esp` toolchain's own library workspace. cargo checks each crate against the
  lockfile.

**Every build after that is offline.** cargo runs `--offline` from the vendored crates,
rustup installs no toolchain it lacks (`RUSTUP_AUTO_INSTALL=0`), and espflash looks for
no updates. No proxy, registry or source override, compiler wrapper or GitHub token is
inherited. A Rust sketch added or a `Cargo.lock` changed later says so in its module's
status until the install runs again, which vendors afresh and fetches nothing else.

**No build path in the image.** rustc remaps the home folder, the repository, the tools
dir, the toolchain, the vendored crates and the build's own folder
(`--remap-path-prefix`). The build's last step, `python -m
apothecary.firmware.image_paths`, fails the build if any of them is still in the ELF.

**The pins move by hand.** Every version the install fetches is pinned in
`apothecary/firmware/rust_installer.py`. No licence gate reads the crates:
`license-check.yml` checks the Python dependencies.

| Platform | The install |
|---|---|
| Linux x86_64, Linux arm64 | as above; needs a C compiler and linker for the build scripts (`build-essential`) |
| macOS on Apple Silicon | as above; needs the command-line tools (`xcode-select --install`) |
| Windows x64 | as above, with `.exe`s, the Rust zip and a PowerShell export file; needs the MSVC build tools |
| macOS on Intel, Windows on ARM | refused: Espressif publishes no Xtensa Rust for an Intel Mac, and no ARM64 Windows build of it or of espflash |

**What the install reaches** is the install-time list in `apothecary/stays_local.py`
(`TOOL_SOURCES`): `static.rust-lang.org`, the GitHub hosts, and `index.crates.io` and
`static.crates.io` for `cargo vendor`. A build or a flash reaches none of them.

**Ports, Rust's own.** Rust for the ESP32 needs no arduino-cli. Installed:

- It finds ports through pyserial's port list. Nothing is opened to make the list.
- It listens to a board through Apothecary's own monitor
  (`apothecary/firmware/serial_monitor.py`), a process of its own. There is one holder
  per port, and DTR and RTS are held de-asserted so listening does not reset the devkit.
- It asks the chip what it is with `espflash board-info` when there is no esptool.

A port two modules find is the first one's (Arduino's, when arduino-cli is there).

**A flash is refused for a port whose board answered as a printer or a router.** A
router's controller is the very chip a devkit's sketch is built for. Replacing a
machine's firmware is asked for by name: `"replace_machine_firmware": true` in the
request, or `--replace-machine-firmware` at the command line. A procedure's flash step
never asks.

## Knowing what a board is running

`apothecary firmware devices`, and each board's Machine in the viewer, describe each
connected board from four independent sources:

| View | Source | What it says |
|---|---|---|
| Detected | each toolchain module's own finding: `arduino-cli board list`, or the Rust module's pyserial port list | serial port, USB bridge VID:PID and serial number, any board arduino-cli matched, which module found it |
| Probed | `esptool flash_id`, else `espflash board-info` | chip model and revision, MAC, flash size, crystal; cached per port, for the board on it; **resets the board** |
| Expected | Apothecary's own flash record | the sketch last uploaded to that MAC (or port), with its FQBN, time, and the SHA-256 of both the binary and the sources, plus drift flags: *source edited since*, *newer build never uploaded*, *sketch gone* |
| Observed | the finding module's monitor: `arduino-cli monitor`, or Apothecary's own pyserial monitor for Rust | the sketch that announces itself over serial |

```bash
apothecary firmware probe /dev/ttyUSB0             # identify the chip
apothecary firmware listen /dev/ttyUSB0 --reset    # a few seconds of serial; names the running sketch
```

### A record is one board's, not its port's

What a probe or an identification learns is kept under the port's name, and a port's
name moves. So the record is read in one place (`FirmwareState.cached_device`), and
counts only for the board the port holds now.

- **The port list's word is kept beside each record**: the bridge's vendor, product and
  serial number, and its USB socket (`devices.ports_now`, pyserial's list). The record
  counts while the list says the same.
- **Another board on the port is a board nothing has probed or identified.** It is asked
  what it is, in either dialect, before anything else is sent to it.
- **A port with nothing on it keeps its record**, which is what marks an unplugged
  printer's node `offline`.
- **What is held in memory for a board goes when another board takes its port**
  (`devices.forget_port`): its last poll, a finished print or bed reading, its link, its
  control latch and its comms log. So the router on the printer's old port is never
  found armed. A job still running is left to fail on its own.
- **A board unplugged lets go of its link.** The first reading of the port list that no
  longer finds the board closes its idle link and drops its control latch
  (`devices._unplugged`). Its last poll and comms log are kept. A list that cannot be
  read closes nothing.

**Two limits.** Two bridges that say the same of themselves (no serial number, or a
generic one) are told apart by their socket alone. A port the list does not hold (a
motherboard's own UART, a simulated port) keeps its record whatever is wired to it.

**The hello.** A sketch that wants to be identified prints this line at boot **and every
few seconds**:

```
apothecary <sketch-name>: hello
```

`parts/esp32_blink/esp32_blink.ino` is the reference implementation.

`GET /firmware/devices/stream?port=…&baud=…` streams a board's serial output
(server-sent events). Starting any task stops every monitor first. Bytes a bridge
replays (a CP2102 does) are dropped, and three replays in a row reopen the port.

## Printers: boards that already run a G-code firmware

A 3D-printer mainboard running Marlin is a board Apothecary *monitors*, not one it
programs. It shows up in `devices` as an unmatched serial port, and `M115` tells it
apart:

```bash
apothecary firmware printer /dev/ttyUSB1        # identify (M115) and poll once
```

```
/dev/ttyUSB1   vid=0x0403 pid=0x6001  (unmatched)
    printer: Marlin TH3D UFW 2.94a (Jan 17 2025 11:35:34) · TH3D EZABL  @ 115200 baud
    state: idle
    temps: T0: 22.6/0°C  bed: 24.2/0°C
    position: X0.00 Y0.00 Z0.00 E0.00
    endstops: x_min=open  y_min=TRIGGERED  z_min=open
    filament: present
```

The identification is cached for as long as the port holds that board ([a record is one
board's](#a-record-is-one-boards-not-its-ports)).

**A poll** (`M105`, `M114`, `M27`, `M119`, and `M31` while printing) yields a
`PrinterStatus`. Its `state` is one of the garage site's `PRINTER_STATUSES` (`idle`,
`printing`, `offline`).

**A poll during a job asks for less.** A printer's poll is `M105`, `M114` and `M119`
(the runout sensor answers with the endstops). A router's poll is the status report
(`?`) alone, without the parser state (`$G`).

What the poll did not ask for is the last full poll's value, and `PrinterStatus.held`
names each such field with when it was read. `can.card_printing` reads `sd_printing`
from the last poll, so a card that was seen printing still refuses a start.

**Reset is deliberate, never incidental.** Creality boards wire DTR to reset, and the
kernel asserts DTR on every open. So Apothecary:

- opens a printer's port once, exclusively, and holds it
  (`firmware.gcode.PrinterLinks`);
- leaves DTR asserted on close (`gcode.keep_dtr_on_close` clears `HUPCL`), so the next
  open does not reboot the board;
- reboots the board only when asked (`apothecary firmware printer --reset`, or
  `{"reset": true}` on `POST /firmware/devices/identify`), which is how the boot banner
  is captured.

The first open after a board is plugged in does reset it.

**One holder per port.** Streaming a printer through `arduino-cli monitor`, probing it
with esptool or listening for a hello banner opens the port through another process,
which evicts the held link and may reset the board. So a printer's Machine offers Poll
and no Listen, Probe or flashing.

- Identifying or polling a port closes any monitor on it.
- While a board is being identified, no stream may open on its port (409, saying so).
- A devkit's Identify stops listening before it asks `M115`.
- Uploading to a port releases only that port's link.
- `POST /firmware/printers/release` drops the link when another program (a slicer's USB
  print, OctoPrint) needs the port.

### A pin follows the board

The garage's one printer, printer_1, carries a `mainboard` node inside its base
(`printer_1.frame_system.mainboard`). Pin the real printer's port there with `PUT
/sites/{name}/nodes/{path}/device` and `{"identity": "/dev/ttyUSB1"}`, or with Pin in
the viewer's Selected.

**A poll drives the nearest status.** Every poll writes the printer's `state` (`offline`
when a poll fails) into the `status` of **the nearest ancestor that carries one**: the
printer above the board.

- A poll's `synced` list names the node it drove. When that differs from the pin, `via`
  names the board.
- Nodes with no status anywhere up their path are left alone.
- A hand-set `maintenance` is never overridden by a poll.
- `GET /sites/{name}/devices` returns the last poll on each binding (`printer_status`)
  and the ports whose link is held (`printers`). It never opens a port itself.
- A pin talks to no printer.

**A board has one key.** A pin, a flash record and a bed reading are kept under it
(`models.board_key`). The key is the board's MAC, else its USB bridge's serial number,
else the bridge's make (`usb:1a86:7523`, a CH340). So a pin still holds after a replug.
The key is that of the board on the port, never of one that held the port before.

**A make is the same for two bridges of one model.** While two are plugged in:

- a pin or a flash made then is the port's;
- a pin by the make names no board, and its row says which ports the make is on;
- a flash kept under the make counts for neither.

A key by make names no board with a serial number of its own, and no board that answered
as another kind of machine than the pin's (`printer`, `router`).

A pin can be typed as a port, or as a path that resolves to the same device
(`/dev/serial/by-id/…`, a udev name). It names the board on that port when the board has
no key of its own.

**A board pinned to one node and then to another is where it was pinned last.** A pin
replaces only an earlier pin of its own node. The board's pin elsewhere is kept, and
listed in Panels › Site › Pinned. The board's port answers for the newest pin: where the
board stands (`GET /firmware/printers/where`,
[viewer.md](viewer.md#a-machines-frame)), the site `/firmware/monitor` opens on, the
place of a job it starts, and the printer a slice by its port is for.

### In the viewer: one Machine per board

A pinned board has one surface in the viewer, its **Machine**
(`apothecary/static/widgets/machine.js`, [viewer.md](viewer.md#the-windows)). Its badge
in the world opens it. [Walkthrough 05](../walkthrough/05-firmware.md) shows a devkit's
Machine, and [walkthrough 02](../walkthrough/02-the-bench-as-it-is.md) the boards drawn
where they sit.

The Machine's main window is the board's head: its link verbs, the control latch and
pad, ⏹ E-STOP and the board's state. Its sections are windows of their own.

| Board | Its sections |
|---|---|
| A printer | **Status**, **Temperature**, **Print** and **Bed level** |
| A router | **Status**, **Cut** and **Table map** ([docs/cnc.md](cnc.md#in-the-page)) |
| A devkit | **Sketch** and **Flashing** |
| Every kind | **Log**: a printer's comms log with the box that asks for a report code, or a devkit's serial output |

A section opens from ⊞ Windows, by a verb that acts on it, by a link to the board, or
with every other section by Panels › Windows › Machine view.

**Several boards at once.** Opening another board's Machine keeps the one in front open
in a window of its own (`kept-machine-1` to `-3`). A kept Machine keeps polling, stays
armed (its tab wears 🔓) and follows its job. With three kept, the oldest closes.

**A devkit's port is opened only when asked.** Opening its Machine opens no port.

- **Listen** streams what the board says into the log. Opening the port may reset the
  board. **Release** closes the port again.
- **Probe** asks esptool for the chip, its MAC and its flash size, which resets the
  board.
- **Identify** listens a few seconds for the hello. Pressed with none heard, it asks
  `M115`, as a printer's Identify does.

**The Flashing card** is the Bench's form and task log for this one port. After an
upload it listens for the hello and never asks `M115`. A printer has no Flashing card.

**The piece's Device window**, opened under Selected when a piece that holds a board is
selected ([viewer.md](viewer.md#the-pieces-own-windows)), has **Open** and **Unpin** for
a pinned board. For a piece
with nothing pinned it has the detected ports to pin, a box to pin by typed identity,
and Query, which asks what a port's board is without pinning it: a printer's `M115`,
then a router's `$I`.

**One model of a board** (`apothecary/static/boards.js`) is read by its badges,
Selected's line and its Machine, with one poller per board.

- With the board's Machine open, a printer is polled at the interval the head's **poll**
  says: off (only when ⟳ Poll asks), or every 1 to 10 s.
- With no Machine open and the link held by the server, the model polls every two
  seconds ([viewer.md](viewer.md#a-machines-frame)).
- The model scans for boards when a site loads, when **Rescan** asks, and when a board
  it watches goes quiet, never on a timer.
- Each quiet poll after the first doubles the wait, up to a minute. The first poll the
  board answers sets the interval again.

**A link to a board.** `/firmware/monitor?port=…` opens the viewer on the site the port
is pinned in, or the default site, with that board's Machine open. The address carries
`?machine=` while a Machine is open. `apothecary docs generate` writes the Machine step
by step into `docs/generated/printer-monitor/` ([docs/README.md](README.md#generated)).

**The ring.** Every device verb is also on the ring (Ctrl+right-click a piece, or `m`),
at the digits of its address ([the ring](viewer.md#the-ring)).

Device holds Open (8), Poll (6), Flash (2), Query (4), Unpin (9), Rescan (3), Link (1)
and, on a printer, Control (7). On a printer the Flash cell holds its place and cannot
be chosen. A devkit's Link ends with Listen and Probe. A board's verbs from the ring go
to its Machine, which is opened for the verb.

`POST /menu/resolve` seats the options (`apothecary/menu.py`), and `POST /menu/intent`
receives the choice. A control verb from the ring goes through the same latch, allowlist
and confirms as the Machine's button for that verb. The ring never opens a port.

### A machine planned before its board is connected

A machine is a node drawn from a part that says it is one (`BasePart.machine`: the Ender
is a printer, the AnoleX a router), whether or not a board is pinned to it (`GET
/sites/{name}/machines`). Everything that prepares a job asks the board nothing. So a
machine that is not connected opens its Machine all the same. The Machine holds its
Print or Cut card alone, and its head says it is not connected. [Walkthrough
24](../walkthrough/24-a-cut-from-the-card.md) shows a toolpath kept as a router's plan.

- What the machine makes is chosen there, and its slice or toolpath is written for it by
  its node. `GET /sites/{name}/machines/{path}` answers its choices as `/jobs/choices`
  does for a port.
- The file is kept for the machine's kind. A router's path is drawn on its table from
  the working area's front-left corner.
- ▶ and every control belong to the board.

**Keep as plan** keeps the part and the file as the machine's plan (`PUT
/sites/{name}/machines/{path}/plan`, `apothecary/machine_plans.py`). It is refused for a
file kept for another kind of machine. The Machine chooses the planned part and file
whenever it opens, unless another was chosen meanwhile.

#### A machine renamed

A machine's **Name** in Selected is a field. Type a name there and press Enter to rename
the machine, and its path with it (`PUT /sites/{name}/machines/{path}/name`,
`apothecary/machine_names.py`). Panels › Machine › Rename goes to the field.

Everything kept under the old path moves to the new one:

- the boards pinned to the machine or inside it;
- its plan;
- the filament loaded on it, and its first-layer offset;
- its tuning documents, and a router's cut correction;
- its bed's mount and the places kept on it;
- the slices made for it, the jobs it ran and the drawers of the pieces it made;
- the look kept for each of its finer rows in Layers, and each set's tick of one
  ([Finer rows](viewer.md#finer-rows)).

The answer says what moved, and anything that could not, which is left where it was.

The rename is kept in the state folder (`renames/<site>.json`) and stood in the site
each time the site is built, Reset included. What the program names by its own words
follows the rename: the tour's journeys, the Stream Deck's machine keys, the simulated
printer's pinned board.

A name is letters, digits, `_` and `-`, with no dot, and not one a node beside it has.
Typing the program's own name back keeps nothing renamed. A rename is refused while the
bench is at work (`GET /firmware/busy`: a job, a bed reading, an armed port).

#### Its board pinned and not connected

A machine can have a board pinned to it, at its node or beneath it, that no port holds.
Its Machine says why in the **Its board, not connected** card, read with no port opened
(`GET /sites/{name}/machines/{path}/missing`, `apothecary/firmware/missing.py`). The
card shows four checks in order, and says what to try for the first that fails.

| Check | Read from | What fails it |
|---|---|---|
| On USB | the kernel's USB list (`/sys/bus/usb/devices`) | No device has the pin's serial number, or is of the pin's make |
| A serial port | the ports the device's driver made | The device is on USB with no port |
| Open to this user | the port's permissions | The port's group (dialout) |
| Found by the scan | the newest port scan | The board came up after the scan. The card scans again by itself, once |

Where the kernel keeps no USB list, or neither a serial number nor a make is known of
the pinned board (a port typed by hand), On USB is read from the serial ports alone.

### Control, behind a latch

Disarmed is the default, and disarmed nothing can heat or move the machine: the API
refuses control lines with `409`. [Walkthrough
27](../walkthrough/27-the-deck-jogging-the-machines.md) shows arming, a jog and the
stop, and [walkthrough 31](../walkthrough/31-what-the-router-needs.md) what stops work
at a router.

**What only turns something off or stops it goes all the same**, as the stop does:

- a heater's target to zero (`M104 S0`, `M140 S0`), and the fan off;
- a heat-and-wait broken (`M108`), and the quickstop (`M410`);
- the card's pause;
- a router's spindle off (`M5`), hold and jog cancel.

None of these arms anything. The latch gates what is asked next and stops nothing by
lapsing: a print five hours long outlives it.

**Arming.** A printer's Machine's **⚙ Control** arms a per-port latch held on the
server. The latch lapses after five minutes without a command, and each accepted command
renews it. A **Release** or a lost link drops it.

**E-STOP** (`M112`; a router's `RESET`) is always accepted, latch or not. It goes as the
stop of whatever board is on the port, whichever word was sent. It is written at once,
ahead of any exchange in flight (a homing, a bed probe), and waits for no `ok`: a
printer's "Printer halted" or a router's banner is its answer.

- A router's reset is a realtime byte the router acts on at once.
- A printer halts until it is reset. It halts as soon as it reads the line when its
  firmware parses M112 early (Marlin's `EMERGENCY_PARSER`), else after the moves it has
  queued.

E-STOP disarms the port's control as it goes, whether or not the line arrives, and the
log says so. What moves the machine next is armed again by hand.

**The control pad, armed.** The Machine's control pad holds heaters, motion, the SD
print and leveling. Every arming, from the Machine, the ring or another browser, pops
the pad out into a loud window of its own, which goes when the port is disarmed.

- **⇥ Put back**, or the window's ✕, puts the pad back in the Machine's window. **⧉ Pop
  out**, or the ring's Panels › Machine › Control pad, pops it out again.
- Popped out, the pad has an **⏹ E-STOP** of its own.
- What interrupts (Quickstop, Break wait, Stop jog, Hold and Resume) is sent at once and
  is never held by a line in flight. Every other line waits its turn.
- The pad goes with its Machine: closed, closed as the oldest kept Machine, another site
  loaded, or the board unpinned or gone from the site. The board is disarmed then.
  Opening another board's Machine disarms nothing.

**What the page shows is what the server says.** A failed arm or disarm is drawn as the
server says the latch is. An armed machine says so on its badge in the world and its row
in Site, whoever armed it. The page asks for every armed port every two seconds while it
is in front (`GET /firmware/printers/armed`).

**What can be sent is a bounded allowlist**, `firmware.gcode.CONTROL_CODES`: heaters and
fan, homing, moves, extrude and retract, motors off, SD start, pause and abort, mesh on
and off, probing, break wait, quickstop. Heater, travel, feed and extrusion caps stand
beside it. Out-of-bounds values are refused before they reach the port. There is no
EEPROM write and no firmware configuration.

**Homing** is one axis at a time as well as all. A printer's `G28` takes any of X, Y and
Z (`G28 X`). A router's `$H` is all three, and `$HX`, `$HY` and `$HZ` are one each.

**A jog** is one act on the port (`POST /firmware/printers/jog`, `devices.printer_jog`),
whoever makes it, the page's pad or the deck's knobs.

- A router's jog is GRBL's jog line, which changes no modal state.
- A printer's jog is three lines (`G91`, `G1 …`, `G90`). The link is held from the first
  to the last, so no other caller's line goes between them. `G90` is sent whatever
  became of the move, latch or no latch, so the board is always left in absolute mode.
- A move out of bounds sends none of the three.

The travel cap bounds each move, not where the head ends up. The firmware's soft
endstops (after a homing) are what keeps the head on the machine.

**An extrude** is one relative `E` move with its own feed, `G1 E<mm> F<mm/min>`. It is
at most `gcode.EXTRUDE_MAX_MM` (10 mm) either way, at most `gcode.EXTRUDE_FEED_MAX` (300
mm/min), and no axis goes beside it. The feed is required, so a print's faster one is
never inherited. The one thing faster is the printer's
[retraction check](slicer.md#a-printers-extrusion-check), which no hand sends: `POST
/firmware/printers/retract-check` has the server say `M83` and send the retractions as
one act on the held link, so a length is never read as a place the extruder goes to
(`devices.retract_check`). It is armed like the rest. `M83` is allowed beside it, since an `M82` a
print leaves set would keep `G91` from making `E` relative. Marlin's own refusal to
extrude below its minimum temperature is the only guard against a cold extrude:
apothecary does not read the hotend's temperature before sending the line.

```
POST /firmware/printers/control  {"port": …, "armed": true, "ttl_s": 300}
GET  /firmware/printers/control?port=…                               → armed, and the seconds left
GET  /firmware/printers/armed                                        → every port armed, and its seconds left
POST /firmware/printers/command  {"port": …, "command": "M140 S60"}   → 409 unless armed
POST /firmware/printers/jog      {"port": …, "axis": "X", "mm": -5, "feed": 3000}  → one relative move
GET  /firmware/printers/can-start?port=…&file_id=…                  → would that file be started now, and if not why
GET  /firmware/busy                                                  → what a restart would cut into
```

#### What a command would be refused for

`GET /firmware/printers/status` and `/info` carry `can`. For each command, `can` says
whether the server would take it from that port right now, as `{"ok", "why", "kind"}`.

The commands are `jog`, `home` (and `home.X`, `home.Y`, `home.Z` of a router), `off`,
`heat`, `spindle`, `unlock`, `control` (any line a running job does not allow),
`print.start`, `print.pause`, `print.resume`, `print.cancel`, `level.probe`,
`level.read`, `reconnect`, `reset`, `release`, `identify`, `listen`, `probe`, `query`
and `flash`. `estop` is always ok.

| `kind` | What stands in the way |
|---|---|
| `armed` | the latch is down |
| `held` | a job or a task holds the port |
| `homed` | the port has not shown that axis's switch |
| `placed` | a cut whose tool place is unknown |
| `busy` | another task runs |
| `idle` | no print to act on |
| `offline` | no link, and the last poll said so |
| `alarm` | the controller is in alarm; its own refusal, not the server's |
| `kind` | the other kind of machine, or a machine's controller a flash would replace |
| `file` | the file does not fit |

**The answer and the refusal are one check.** Every refusal the seam raises is a
predicate in `firmware/can.py` that returns the reason, and the routes raise from the
same predicates `can_now` reads. A reason begins with the machine's name, the node its
board is pinned to (`printer_1`), or with the port for a board nothing is pinned to.

Two things the answer does not hold. A router's `home` is judged from the settings last
read from its controller, which are not asked for again for a poll. A line the board
objects to after it is sent is not in the answer.

**The Machine and the ring grey what the answer refuses.** A button names its command in
`data-can`, and `applyCan(root, can)` (`static/can.js`) disables it with `Disabled:
<why>` in its title. `menu.CAN_VERBS` names the command for each act on a machine's
ring, and a greyed cell carries the server's reason (`Option.why`).

- E-STOP and the pad's E-STOP are never greyed.
- Break wait and Hold go while a job streams. Quickstop, Stop jog and the card's Pause
  do not, since the stream would go on. Resume moves the machine again and wants the
  latch.
- Take turn and Undo turn are on no machine ring ([cabinet.md](cabinet.md)).
- The heater loops' cells are greyed as [the Loops
  window](control-loops.md#the-loops-window) says, and the deck's knobs as the deck
  answers for them (`can.deck_can`).
- Send reads `GET /firmware/printers/can-start` for the chosen file. The Bench's Compile
  & upload and raw Flash read `can.flash` of the chosen port.

**Lines written ahead.** `M108` and `M410` are written ahead of an exchange in flight,
as the stop is. The reply such a line is owed, and the reply of a line whose `ok` did
not come in time, is read off before the next exchange's own.

A stop sent to a port this server knows and holds no link to opens the port and writes
the stop first. Nothing is waited for and nothing asked before it.

**Report-only codes.** Anything else sent by hand is *report-only*
(`firmware.gcode.QUERY_CODES`: `M503`, `M119`, `M20`, `M420 V`, `M122` …), through `POST
/firmware/printers/query` or `apothecary firmware printer PORT --query M119`. A code not
in that list is refused before it reaches the port.

### The caution, before a machine's first arming

The first time a machine's control is armed from the page, its Machine shows the
**Caution** card in place of arming: what a machine can do, staying at it with a hand
near its own power switch, and that the code comes with no warranty and no liability.
The words are `apothecary/caution.py`, the ones `serve` prints and [the
README](../README.md) opens on.

- **I have read this. Arm control** keeps that the caution was read, then arms.
- **Not now** closes the card. Control stays disarmed, and the next arming shows the
  card again.

The server keeps the acknowledgement with the board, by the key a pin uses, so a
machine asks once, from whichever page. Another board asks for itself. A simulated
machine asks too. `DELETE /firmware/printers/cautioned?port=` forgets it, and
`GET` on the same path says the caution and whether it was read.

The card is a notice on the page. The latch is not held by it: the Stream Deck's long
press and `POST /firmware/printers/control` arm as before.

### Bed leveling

A bed reading is taken by the port's dialect (`firmware.dialects.Dialect.bed_reading`:
`gcode.read_bed` for Marlin, `grbl.probe_table` for GRBL), and kept under
`~/.apothecary/leveling/` the same way whichever took it. [Walkthrough
53](../walkthrough/53-a-bed-levelled-in-the-page.md) shows a bed read and levelled in
the page, and [walkthrough 19](../walkthrough/19-the-router.md) a router's table probed.

A printer's reading is taken in one of these ways:

- **Read mesh** asks the board for its stored mesh (`M420 V`), the probe offset (`M851`)
  and the temperatures, and keeps the three as a *bed reading*. It moves nothing and
  needs no latch.
- **Probe bed** homes and probes (`G28`, `G29 V3`) and then reads. It needs the latch,
  and runs as a job that holds the port. During the job, polls answer from the last
  poll, queries and control lines get `409`, and E-STOP still goes through.
- **Probed hot** (`heat_c`, `soak_s`, `times`), the bed is heated first (`M190`), held,
  and probed up to twice, with a reading each. It is turned off after (`M140 S0`),
  however the job ends.
- **The corner buttons** move the nozzle to paper height at each corner. They are
  controls and need the latch.

A reading carries the range, the tilt (a least-squares plane) and each corner against
the mean.

`firmware.gcode.parse_meshes` reads Marlin's printed grid and falls back to the `G29 W`
points an `M503` prints. A probe's reading keeps the points Marlin says at verbosity 3
as `points`. When they are the grid's, it keeps the first and last as where the grid
lies (`area`, `gcode.probed_area`), where a printer's shims are fitted. A read of the
stored mesh says no place, and its grid is placed by estimate.

A print's start turns a stored mesh on only through the `stored-mesh` start piece (`M420
S1` after `G28`), which is refused unless the board's newest reading is a probe under
the slicer profile's bound. `probe-each-print` probes before each print instead ([the
slicer's pieces](slicer.md#what-a-slice-is-composed-from)).

**A router's reading is a table map.** A GRBL controller keeps no mesh, so **Probe
table**, in the Table map window, makes one. It needs the latch, and runs as the same
job:

1. The spindle is turned off (`M5`) and the machine homed (`$H`). The working area is
   the controller's maximum travel (`$$`).
2. The tool goes to each point of a grid inside the working area by a rapid in machine
   coordinates at the top of Z (`G53 G0`, so the work zero is neither used nor moved).
3. It probes down (`G38.2`) as far as the travel allows and no deeper than the dialect's
   80 mm. The feed is 200 mm/min unless the grid says otherwise, and never over the
   dialect's 500.
4. It lifts back to the top.

The grid is three by three, 20 mm in from the edges, unless the request names a `grid`:
rows and columns of two to nine, the inset, the probe's feed.

The touches are the mesh, in machine coordinates, rows from the front. The record says
where the grid lies from the working area's front-left corner (`area`), and keeps the
controller's word on the last touch (`$#`). The job's status says the points done of the
total (`points`).

The probe's lead must close at every point: clipped to the table, or to a plate whose
whole surface is under the grid. A probe that does not touch within the move alarms the
controller (`ALARM:5`) and ends the map there, with nothing kept.

**A reading belongs to the board that took it.** It records that board's
[key](#a-pin-follows-the-board) and the kind of machine it drives. A port's readings are
those of the board on it now (`firmware.occupants`), of its kind, so readings follow the
board from port to port and a printer's reading is never a router's. A file in the
readings' folder that names no board, or no kind of machine, is not a reading.

**What is refused.**

- A bed reading on a board nothing has identified as a printer or a router, before any
  of the reading is sent.
- A bed reading on a board with no key (no MAC, no serial number and no USB ids).
- A stored mesh on anything but a printer: Read mesh is refused for a GRBL board before
  the port.
- A bed reading on either board while two boards on the machine answer to one key (two
  bridges of one make, neither with a serial number).

### Printing without an SD card

**Print from here** keeps a sliced G-code file on the host (`~/.apothecary/prints/`) and
checks it before anything is sent. [Walkthrough
03](../walkthrough/03-a-picture-to-a-print.md) shows a piece sliced and printed from the
card, and [walkthrough 54](../walkthrough/54-a-print-that-stopped.md) a print cancelled.
A file is refused, with the reason, if it:

- saves settings (`M500`), factory-resets (`M502`) or updates firmware (`M997`);
- runs the firmware's autotune (`M303`, a heater loop's experiment, watched as one);
- kills or restarts the board;
- exceeds the heater caps.

**A kept file says the kind of machine it was kept for**, and is sent to that kind
alone. Choose File keeps a file for its Machine's kind. A slice is kept for a printer, a
toolpath for a router.

- The same bytes kept again under the same name for the same kind are the file already
  kept, now the newest (`devices.save_print_file`).
- A stream refuses a file of another kind, and any file for a board that has not said
  what kind of machine it drives.
- A file kept for a router is checked in GRBL's terms too ([docs/cnc.md](cnc.md)).

**The card's controls** are makes, Choose File, Slice, a printer's levelling row (the
part's own, probe first, or home only; also the ring's Print › Next slice › Levelling),
the first layer row (the printer's first-layer offset), the files kept, Keep as plan, a
chosen file's ✕, the preview, ▶ Print, Pause, Abort and Resume, over the printer's jobs.

**Slice** slices the part or piece chosen under **makes** for the printer and chooses
the G-code it keeps ([the slicer](slicer.md#in-the-page)). A part named under makes
gives the newest file made of it for this kind of machine, never a file made of another
part.

**Print** needs the latch and starts a job that sends one line per `ok`. A line
unanswered for thirty seconds (heat-and-wait and home excepted), or answered with an
error or a resend, ends the print.

- While it prints, heaters, fan and break-wait stay available. Motion, SD, homing, the
  bed and release, reconnect, reset or upload on that port are refused.
- Where the last print from here stopped short and nothing is filed about its piece,
  the Print window says so over ▶ Print: which part, where it stopped, and that Part ›
  Feedback files what it showed before a file is printed again. Stopped on its first
  layer with no first-layer offset kept, it says that too. It is a word, not a refusal:
  ▶ Print still prints. It goes once a look, a reading or a note is filed.
- A print keeps what its printer says of its temperatures with the stage it is in
  (`detail.stages[].temps`): what the nozzle and the bed read as the stage began and
  as it last said, the least and the most between, and what each was set to. A wait
  for heat and a probe say them about once a second. No line is sent to ask for them.
- **Cancel** and a failed line send the safe-off (`M104 S0`, `M140 S0`, `M107`, `M84`).
  E-STOP ends the job with nothing more sent.
- A print stopped or held while it lays plastic first draws the plastic back 2 mm and
  raises the nozzle 5 mm, straight up from where it is, then puts absolute mode back
  (`G91`, `G1 E-2`, `G1 Z5`, `G90`): a hot nozzle left on the part melts into it.
  **Pause** does that once and **Resume** undoes it before the file goes on. A cancel
  does it before the safe-off, unless a pause already has. Nothing is moved in the
  plane. It is not done in a file's start, before its first layer, while the head is
  parked for the camera, or in a file that marks no layers. The plastic is drawn back
  only where the file has said its E is relative (`M83`).
- A cancel breaks a heat-and-wait first (`M108`), so the safe-off is the next thing the
  printer reads. Behind a home or a probe, the cancel waits for that one line to end.
- Two starts at once on one port are one job and one refusal.
- A board that restarts under a print is known by its boot banner. The print fails
  there, and no more of the file is sent.

**A server that stops ends its jobs first.** Shutting down, it cancels each print, cut,
bed reading and table map, and waits for the safe-off. It sends the stop to a job still
behind a line its board has not answered after twenty seconds (`devices.stop_jobs`).

A server that dies with no chance to do so (power, a kill) leaves its job kept as
running. When that machine's port is next opened, the job is ended as failed and the
safe-off is sent then. The exception is a machine plainly doing something else, a
printer printing from its card or a router that is not idle. That machine is left alone.

Print from here is not a queue or a webcam, and the slicing is OrcaSlicer's. It is a
host for one print at a time (the *G-code printer seam* record).

### A print is a job

Every print started from the card is a *job* (`apothecary/jobs.py`): one operation a
machine performs on a part. The job records:

- its kind (`print`);
- the printer: its port, the board's own identity, the node it is pinned to;
- the site;
- the part or piece it makes, when one is chosen on the card;
- the file it ran: name, size, SHA-256;
- when it started and finished;
- how it ended: done, cancelled or failed, with the reason.

**makes** lists the parts and pieces of the site the printer is pinned in, then every
other part of the apothecary. The job of a piece made from a picture keeps the picture
and the camera it came from.

A running job is what marks the printer's node `printing`. A hand-set `maintenance` is
left alone. Jobs are kept under `~/.apothecary/jobs/`, this account's alone.

- `GET /jobs?machine=PORT&kind=print` lists the printer's jobs, the card's history.
- `GET /jobs/{id}` is a job's JSON, with the tail of what the firmware said.
- `GET /jobs/choices?machine=PORT` says what a job there would record and which parts it
  can name.

A printer offers `print` (`jobs.PRINT`) and `tune` (a heater loop's experiment, below).
Another kind of machine registers its own operation with `jobs.register`.

### Heater loops

A printer's heaters are loops: a hotend's and the bed's PID, as the board holds them.
`apothecary/firmware/loops.py` reads, sets and experiments on them through the seam's
rules and adds none of its own. [Control loops](control-loops.md#through-the-machine) is
the reference, with [the simulated heaters](control-loops.md#the-simulated-board).

- **Read** is `M503`, report-only, parsed for its `M301` and `M304` lines
  (`gcode.parse_gains`).
- **Set** is a control line, each figure under `gcode.GAIN_MAX`. Set, not saved.
- **Save** is `M500`. It is no control line and no query, and a streamed file may not
  carry it.
- **An experiment** is a `tune` job that holds the port. The firmware's autotune
  (`M303`) is sent by the job alone, never as a control line, and watched with
  `GcodeLink.watch`. While it runs, polls answer from its readings, and queries and
  control lines get `409`.

## Serial engines

The byte transport under the G-code seam, and under the Rust module's own port list and
monitor, is an engine slot:

| Engine | What it is |
|---|---|
| `pyserial` | the default: any baud, every platform |
| `simulated` | an in-process pretend Marlin for `serve --simulated` and browser tests: any port opened through it answers with plausible, slowly moving values, and answers `G29` (at `V3`, with each point's place), `M420 V`, `M851` and `G30` with a slightly tilted bed; and, for the Rust module, the pretend devkits `APOTHECARY_SIMULATED_DEVKIT` names, each saying the hello of the sketch Apothecary last flashed to it |

`apothecary serve` refuses `APOTHECARY_SERIAL_ENGINE=simulated` on the real state
folder. The way to simulated machines is `apothecary serve --simulated`, or a state
folder of its own named in `APOTHECARY_STATE_DIR`.

`apothecary serve --simulated` runs on a state folder of its own (`.cache/simulated` in
the checkout, kept between runs), with every port from the simulated engine
([walkthrough 00](../walkthrough/00-getting-started.md)).

By hand, `APOTHECARY_SIMULATED_PRINTER=printing` starts the simulator mid-way through an
SD print. The default is a cold, idle machine. A port must still be *detected*. On a
machine with no boards, the tests' scripted `arduino-cli` supplies two:

```bash
ARDUINO_CLI=$(uv run python -c "from pathlib import Path; from apothecary.firmware.scripted import write_fake_arduino_cli; print(write_fake_arduino_cli(Path('/tmp/fake-arduino-cli')))") \
APOTHECARY_SERIAL_ENGINE=simulated APOTHECARY_SIMULATED_PRINTER=printing \
APOTHECARY_STATE_DIR=/tmp/apothecary-simulated uv run apothecary serve
```

## A stable device name

Pins need none, and Linux already names every bridge with a serial under
`/dev/serial/by-id/`. For a short name, a udev rule matches that serial (`S/N` in
`apothecary firmware devices`; put the board's own in place of `A1B2C3D4`):

```
# /etc/udev/rules.d/99-apothecary-printer.rules
SUBSYSTEM=="tty", ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6001", ATTRS{serial}=="A1B2C3D4", SYMLINK+="ender"
```

Then run `sudo udevadm control --reload && sudo udevadm trigger`. arduino-cli lists only
kernel names, so the symlink is for the CLI and other programs.

## HTTP API

Every route is described at `/openapi.json`: the paths under `/firmware`, and the site
routes `/sites/{name}/devices`, `/sites/{name}/nodes/{path}/device` and
`/sites/{name}/machines` with the routes under it (a machine's choices, its plan, and
why its board is not connected).

Long-running actions (install, compile, upload, flash) return `202` with a task. Poll
`GET /firmware/tasks/{id}?since=N` for new log lines. One task runs at a time, and a
second request gets `409`.

Inputs that become command-line arguments are validated by shape (FQBN, serial port
path, core id, chip name) and never pass through a shell. Sketch names resolve only to
discovered sketches. These routes run binaries and open serial ports on the host, and
the server listens on this machine only.

## Testing

The tests run against scripted tools (`apothecary/firmware/scripted.py`) and the
simulated engine:

```bash
uv run pytest tests/test_firmware_seam.py tests/test_firmware_api.py tests/test_firmware_devices.py tests/test_firmware_gcode.py
uv run pytest tests/test_firmware_modules.py tests/test_rust_installer.py
```

`tests/test_can_now.py` and `tests/test_can_js.py` hold the refusals, and
`tests/e2e/test_printer_ui.py`, `test_bench.py`, `test_one_machine.py` and
`test_the_firmware_loop.py` (which writes [walkthrough
05](../walkthrough/05-firmware.md)) hold the page. [The bench
checklist](../governance/qm/project/bench-checklist.md) is the seam against the real machines, with the dated
[Ender bench record](../governance/qm/project/validation/2026-09-20-ender-bench.md). The decision records are
*Firmware toolchain seam*, *G-code printer seam* and *Personal data stays on the device,
by construction*, drafts proposed for `governance/qm/adr/` in
[qm#121](https://github.com/quaternionmedia/qm/pull/121).
