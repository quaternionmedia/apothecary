# Firmware: programming boards from Apothecary

Parts are not only geometry. A footpedal has an Arduino in it; an RC snowplow
has an ESP32; the bench has a 3D printer whose mainboard already runs Marlin,
and the garage a CNC router whose controller runs Grbl_ESP32 ([the
router](cnc.md), the same seam in GRBL's dialect).
`apothecary firmware` and, in the viewer, the [Bench](#in-the-viewer-the-bench)
and each board's [Machine](#in-the-viewer-one-machine-per-board) install the
toolchains, keep sketches -- Arduino or [Rust](#rust-for-the-esp32) -- next to
the parts they belong to, compile and upload them, say what each connected
board is running, and, for a board Apothecary does not program,
[monitor it](#printers-boards-that-already-run-a-g-code-firmware) and let it
drive its node in the viewer.

Apothecary owns only the control plane. Building, flashing and talking to
serial ports are done by external engines, run as subprocesses (pyserial is
imported behind a swappable transport slot) and never modified:

| Engine | Used for | Installed by |
|---|---|---|
| [arduino-cli](https://arduino.github.io/arduino-cli/) | boards, cores, libraries, compile, upload, serial monitor | `apothecary firmware install` (checksum-verified download into `~/.apothecary/tools/`) |
| [esptool](https://github.com/espressif/esptool) | chip identification and raw binary flashing of Espressif chips | detected: on `PATH`, bundled with the `esp32:esp32` core, or as a Python module |
| [cargo](https://doc.rust-lang.org/cargo/) on Espressif's Xtensa Rust ([rustup](https://rustup.rs) managing it) | building a Rust sketch for the classic ESP32, offline | `apothecary firmware install --rust-esp32` (the toolchain's archives fetched and checked into `~/.apothecary/tools/rust-esp32/`) |
| [espflash](https://github.com/esp-rs/espflash) | flashing a Rust sketch's build to an ESP32, and asking its chip what it is | `apothecary firmware install --rust-esp32` (checksum-verified download) |
| [pyserial](https://pyserial.readthedocs.io/) | the byte transport under the G-code printer seam, and how the Rust module finds ports and listens to a board | a declared dependency (`uv sync`); see [Serial engines](#serial-engines) |

Each way of building is a **toolchain module** (`apothecary/firmware/modules/`):
it says what it builds -- its languages and board families -- finds its tools
(the variable naming one, then the tools dir, then `PATH`), reports their
status and what it can do, installs them, builds and flashes a sketch as steps
the task runner runs, and may find ports, listen to a board and ask its chip
what it is itself. Arduino (arduino-cli, esptool) and Rust for the ESP32 (cargo,
espflash) are the modules (`apothecary firmware validate` lists each); another
family or language -- the ESP32-C3 on stable Rust, AVR, the RP2040 -- is a module
of its own beside them, and the
Bench, the Machine, the routes and the CLI draw it without a change of their
own. `GET /firmware/toolchains` lists them; `GET /firmware/status` carries
them as `toolchains`, beside `tools_dir` (where an install puts a tool) and
`active_task` (the task running now). Each entry is its module's own: its
`ok`, its `tools` as found, its `problems`. What only Arduino has is in
Arduino's entry: its `config_file`, its `cores` and the `suggested_cores` the
Bench offers. `apothecary firmware validate --json-out` prints the same
`tools_dir` and `toolchains`.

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

[Configuration](configuration.md) lists every variable Apothecary reads.

The tools dir is under `$HOME` because sandboxed editors (the VS Code snap)
point `XDG_DATA_HOME` at a tree that disappears on the next editor update.

Every arduino-cli the seam starts gets `--config-file
~/.apothecary/tools/arduino-cli.yaml`, written from
`stays_local.ARDUINO_CLI_CONFIG`: no cloud board lookup, no update check, and
named package indexes only. Its environment carries no proxy variable and no
`ARDUINO_*` override, and `~/.arduino15/arduino-cli.yaml` is not read;
`apothecary firmware validate` names the file in use. The record is *Personal
data stays on the device, by construction*, a draft proposed for
`governance/qm/adr/` in [qm#121](https://github.com/quaternionmedia/qm/pull/121).

On Linux the serial port must be writable by your user: usually
`sudo usermod -aG dialout $USER` and a new login.

## Sketches live with their parts

A sketch is a folder holding a `.ino` of the same name (arduino-cli's layout
rule) anywhere under `parts/`, including nested category folders:

```
parts/footpedal/footpedal.ino
parts/esp32_blink/esp32_blink.ino
```

A sketch in a category folder is found the same way: a
`parts/rc/snowplow/controller/controller.ino` would be the sketch
`controller`.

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

A sketch that carries an arduino-cli *profile* (`sketch.yaml`, `sketch.json`)
is not built: a profile names where arduino-cli fetches a platform from, and
arduino-cli honours it over the command line, so it would outrank the managed
config.

A **Rust sketch** is a Cargo project in its part's folder, its `firmware.json`
naming its module:

```
parts/esp32_blink/rust/Cargo.toml          # [package] name = "esp32_blink"
parts/esp32_blink/rust/Cargo.lock          # the crates it is built from, vendored at install
parts/esp32_blink/rust/firmware.json       # {"toolchain": "rust-esp32", "chip": "esp32", ...}
parts/esp32_blink/rust/rust-toolchain.toml # channel = "esp" (the Xtensa Rust, as espup names it)
parts/esp32_blink/rust/.cargo/config.toml  # target xtensa-esp32-none-elf, build-std core
parts/esp32_blink/rust/src/main.rs         # esp-hal, no_std
```

Its name is its Cargo package's, and it is what the sketch announces, so the
Rust `esp32_blink` is the sketch `esp32_blink` to the scene -- a node that
expects `esp32_blink` matches a board running either build, and a board
running either is heard saying the same hello. **A sketch is always named
with its toolchain** -- `footpedal@arduino`, `esp32_blink@arduino`,
`esp32_blink@rust-esp32` -- in the Bench, a board's Machine (which says which
build a board should run), the CLI, build folders and task messages. On the
command line and in a route a name one sketch alone has still finds it
(`footpedal`); a name two share is refused with both ids. Its
`firmware.json` takes `note`, `baud` and `display` as an Arduino sketch's does,
and `chip` in place of an FQBN: the project says what it builds for, so a
build names no board. `Cargo.lock` is committed; an install vendors from it.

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

A Rust sketch's compile is `cargo build --release --offline` in its folder,
with crates.io replaced by the vendored crates; its upload builds, then
`espflash flash --skip-update-check --non-interactive --chip esp32 --port …`
writes that build. Neither takes `--fqbn`: the project names its chip.

`upload` always compiles first and flashes that build, never a stale binary.
The port is auto-detected only when exactly one board is connected; with
several it refuses to guess.

### In the viewer: the Bench

The **Bench** is the same toolchain in front of the world: a tab beside
Pictures (the ring's Panels › Tools › Bench; `/firmware` opens the viewer with it). It holds arduino-cli and esptool as installed,
with **Install** or **Update** (*force* downloads it again); every other
toolchain module under them -- Rust for the ESP32 (its cargo and espflash as
found) and the [Stream Deck +](stream-deck.md) (a Python package and the system's
hidapi; it builds nothing) -- each with its problems, what it can do and an **Install** of
its own (`POST /firmware/toolchains/{id}/install`; *force* fetches its tools again; the
Stream Deck's is refused and names what installs each tool); Panels ›
Bench › Install is a ring of the modules, one cell each, drawn from their
registry (Arduino's arduino-cli, Rust ESP32, and any added later), with the
slicer's, OrcaSlicer, after them ([the slicer](slicer.md#in-the-page)); the suggested
cores, each with **Install**; libraries typed and installed; the sketches
under `parts/`, each with the board its `firmware.json` names -- a Rust one
beside the Arduino ones, its row naming its language and chip; choosing it
chooses its module, and the board box goes, since it takes none -- **Compile**d,
or compiled and uploaded to a detected port after asking (**Compile &
upload**); **Raw flash** with esptool, one `offset path` a line, after asking;
and the task log -- the running task's output with **Cancel**, and the recent
tasks, each row showing its output again. Each is a task (`POST
/firmware/install`, `/cores/install`, `/libraries/install`,
`/sketches/{name}/compile` and `/upload`, `/esptool/flash`), and each verb is
a cell of Panels › Tools › Bench, acting on what the Bench has chosen. Its body is
filled the first time its tab is shown, so a page that never shows it asks
nothing of the toolchain. A board's own flashing is in its Machine
([below](#in-the-viewer-one-machine-per-board)); the Bench is for any sketch
and any port.

## Rust for the ESP32

The classic ESP32 -- the garage's `esp32_devkitc`, the ESP32 on the bench --
in Rust: [`esp-hal`](https://github.com/esp-rs/esp-hal), `no_std`, on
Espressif's Xtensa Rust toolchain, flashed with espflash.
`parts/esp32_blink/rust` says what the Arduino `esp32_blink` says, line for line
at 115200 baud: a blank line and `apothecary esp32_blink: hello` at boot, the
chip line read from the same eFuses the Arduino core reads (`chip: ESP32-D0WD-V3
rev 301, 2 core(s), 240 MHz, LED on GPIO 2`), `blink N` each time the LED on
GPIO 2 comes on, every 500 ms a toggle, and the hello again every ten blinks.

```bash
apothecary firmware install --rust-esp32        # once; --force fetches it all again
apothecary firmware validate                    # Rust for the ESP32: ✓ cargo, ✓ espflash, what it can do
```

`--rust-esp32` installs Rust for the ESP32 and nothing else; `apothecary
firmware install` with no flag, or with Arduino's (`--avr`, `--esp32`,
`--core`, `--library`, `--version`), installs arduino-cli and what they name,
and nothing of Rust's. `apothecary check`, `firmware validate` and the Bench's
toolchain card say which modules are installed and what each can do.

The install puts everything under `~/.apothecary/tools/rust-esp32/`
(`APOTHECARY_TOOLS_DIR` moves it), fetching each thing once, and touches
nothing outside it -- no `~/.cargo`, `~/.rustup` or `~/.espup`, no variable set
for the user:

1. **rustup**, `rustup-init` at a pinned version from `static.rust-lang.org`,
   checked against the `.sha256` published beside it, run with `CARGO_HOME`
   and `RUSTUP_HOME` in the tools dir and no toolchain of its own.
2. **The Xtensa toolchain**: four archives from where Espressif publishes
   them, each checked before it is opened, laid out as espup lays them out
   (espup itself is not used), and linked into the tools dir's rustup as the
   `esp` toolchain (`rustup toolchain link`):

   | Archive | From | Checked against | Pinned as |
   |---|---|---|---|
   | Xtensa Rust: rustc, cargo, the host's std | esp-rs/rust-build's GitHub release | the SHA-256 GitHub publishes for the asset (the release has no checksum file) | `XTENSA_RUST_VERSION`, the release `v<version>` |
   | rust-src, what build-std builds `core` from | the same release | the same | the same |
   | LLVM's libraries (libclang, for bindgen; a no_std build uses none of it) | espressif/llvm-project's GitHub release | the release's own `libs-clang-<version>-checksum.sha256` | `LLVM_VERSION`, the release tag |
   | GCC, the Xtensa linker | espressif/crosstool-NG's GitHub release | the release's own `crosstool-NG-esp-<version>-checksum.sha256` | `GCC_VERSION`, the release `esp-<version>` |

   The Rust archives are rust-installer dists: their components are copied as
   each one's `manifest.in` lists them, as their `install.sh` would, without
   running it. On Windows the Rust archive is one zip with rust-src inside.
   The export file -- the linker's folder and `LIBCLANG_PATH` -- is written
   beside them, as espup writes it.
3. **espflash**, from its GitHub release, checked against the SHA-256 GitHub
   publishes for it.
4. **The crates**: `cargo vendor` of every Rust sketch's `Cargo.lock`, with the
   `esp` toolchain's own library workspace (what `build-std` builds `core`
   from), into `vendor/`; cargo checks each crate against the lockfile.

Every build after that is offline: `cargo --offline` from the vendored crates,
rustup told not to install a toolchain it lacks (`RUSTUP_AUTO_INSTALL=0`),
espflash told not to look for updates, and no proxy, registry or source
override, compiler wrapper or GitHub token inherited. A Rust sketch added or a
`Cargo.lock` changed later says so in its module's status until the install
runs again, which vendors afresh and fetches nothing else.

**No build path in the image.** rustc is told to write every folder a build is
made in -- your home, the repository, the tools dir, the toolchain, the
vendored crates, the build's own folder -- another way (`--remap-path-prefix`),
and the build's last step, `python -m apothecary.firmware.image_paths`, reads
the ELF, debug information and all, and fails the build if any of those
folders is still in it; so no user name reaches a board.

**The pins move by hand.** Every version the install fetches is pinned in
`apothecary/firmware/rust_installer.py`, and moves only in a commit that bumps
it; that commit re-runs a real install and a real offline build of every Rust
sketch in a scratch tools dir and says what they did in its body -- the hosts
they reached, the build's result. A sketch's `Cargo.lock` is resolved against
the pinned toolchain, so a toolchain bump bumps the lockfiles too, when they
need it. No licence gate reads the crates: `license-check.yml` checks the
Python dependencies.

| Platform | The install |
|---|---|
| Linux x86_64, Linux arm64 | as above; needs a C compiler and linker for the build scripts (`build-essential`) |
| macOS on Apple Silicon | as above; needs the command-line tools (`xcode-select --install`) |
| Windows x64 | as above, with `.exe`s, the Rust zip and a PowerShell export file; needs the MSVC build tools |
| macOS on Intel, Windows on ARM | refused: Espressif publishes no Xtensa Rust for an Intel Mac, and no ARM64 Windows build of it or of espflash |

What the install reaches, and why, is the install-time list in
`apothecary/stays_local.py` (`TOOL_SOURCES`): `static.rust-lang.org`
(rustup-init), the GitHub hosts (espflash and Espressif's archives, the
checksum files their releases publish, and the digests GitHub publishes for
the rest), and `index.crates.io` and `static.crates.io` (`cargo vendor`). A
build or a flash reaches none of them.

**Ports, Rust's own.** Rust for the ESP32 needs no arduino-cli. Installed, it
finds ports itself through pyserial's port list (nothing is opened to make it)
and listens to a board through Apothecary's own monitor
(`apothecary/firmware/serial_monitor.py`, run as a process of its own, as
arduino-cli's monitor is: one holder per port, DTR and RTS held de-asserted so
listening does not reset the devkit), and asks the chip what it is with
`espflash board-info` when there is no esptool. A port two modules find is
the first one's -- Arduino's, when arduino-cli is there -- and is listened to
by it; a board's Machine says which module found it.

A flash is refused for a port whose board answered as a printer or a router: it would
replace the firmware that runs the machine, and a router's controller is the very
chip a devkit's sketch is built for. Replacing it is asked for by name,
`"replace_machine_firmware": true` in the request or `--replace-machine-firmware` at
the command line; a procedure's flash step never asks.

## Knowing what a board is running

`apothecary firmware devices` (and each board's Machine in the viewer) describe
each connected board from four independent sources:

| View | Source | What it tells you |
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

What a probe or an identification learns is kept under the port's name, and a
port's name moves: the kernel numbers ports in the order it meets them, so the
board on `/dev/ttyUSB0` today may be another one after a replug or a restart.
The record is therefore read in one place (`FirmwareState.cached_device`), and
counts only for the board the port holds now:

- Beside each record is kept what the serial engine's port list said of the
  port when the record was written: the bridge's vendor, product and serial
  number, and the USB socket it is in. The record counts while the list says
  the same; a board moved to another socket is asked again. The list is
  pyserial's, read in this process, so asking costs no process and a poll can
  afford it (`devices.ports_now`).
- **Another board on the port is a board nothing has probed or identified.**
  Its lines are checked in either dialect, it is asked what it is before
  anything else is sent to it, a pin stores its own identity, and a flash is
  not kept under the MAC of the board that left. The record is not thrown
  away: the board it was made of, back on that port, is known again.
- **A port with nothing on it keeps its record.** It says what board was last
  there, which is what marks an unplugged printer's node `offline`; nothing
  can be sent to a board that is not there.
- A record written before the list's word was kept beside it, or for a port
  the list did not hold, is compared by its own vendor, product and serial
  number, whichever finder spelled them (`0x1A86` is `0x1a86`).
- **What is held in memory for a board goes when another board takes its
  port**: its last poll, a print or bed reading of it that has finished, its
  link, its control latch and its comms log (`devices.forget_port`, the one
  place that names them). Each is read only after the port list
  (`gcode.PrinterLinks` and `ControlLatch` ask it before they answer), so the
  router on the printer's old port is shown no temperature, job or log of the
  printer's and is never found armed. A job still running is left to fail on
  its own once its board has gone. The same board found again keeps all of it.
- **A board unplugged lets go of its link.** The first reading of the port list
  that no longer finds it closes its idle link and drops its control latch
  (`devices._unplugged`). A link left open to a device that has gone keeps its
  device node, so the board plugged back in would come up under the next name,
  `/dev/ttyUSB1` for `/dev/ttyUSB0`, while nothing that polls notices. Its last
  poll and its comms log are kept for its return, and its first poll back opens
  the link again. A list that cannot be read closes nothing.

Two limits. Two bridges that say the same of themselves -- no serial number,
or a generic one -- are told apart by their socket, so one unplugged and its
twin plugged into the same socket is, to the port list, the same board. And a
port the list does not hold -- a motherboard's own UART, a simulated port --
keeps its record whatever is wired to it; there the modules' scan is the only
word, and `firmware devices` leaves out a record whose vendor, product or
serial number differ from the scan's.

A sketch that wants to be identified prints, at boot **and every few
seconds** (the monitor takes longer to attach than a boot banner lasts):

```
apothecary <sketch-name>: hello
```

`parts/esp32_blink/esp32_blink.ino` is the reference implementation. When the
observed name matches the expected record the device is marked green; a
mismatch is red.

`GET /firmware/devices/stream?port=…&baud=…` streams a board's serial output
(server-sent events). Starting any task stops every monitor first. Bytes are
paced at the baud rate, so bytes a bridge replays after delivering them (a
CP2102 does) are dropped, and three replays in a row reopen the port.

## Printers: boards that already run a G-code firmware

A 3D-printer mainboard running Marlin is a board Apothecary *monitors*, not
one it programs. It shows up in `devices` as an unmatched serial port;
`M115` tells it apart:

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

The identification is cached on the device, so `devices` and the viewer know
it is a printer from then on without touching the port -- for as long as the
port holds that board ([a record is one board's](#a-record-is-one-boards-not-its-ports)).
A poll (`M105`,
`M114`, `M27`, `M119`, and `M31` while printing) yields a `PrinterStatus`
whose `state` is one of the garage site's `PRINTER_STATUSES` (`idle`,
`printing`, `offline`), so a printer node can take it verbatim. The parsers
are written to Marlin's documented replies; RepRapFirmware, Klipper and
Prusa speak the same line protocol.

A poll made while a job streams to the machine (a print or a cut holds the
port) asks for less, because each exchange it makes is taken from the stream. A
printer's is `M105`, `M114` and `M119`: the card cannot be printing under a host's
job, so `M27` and `M31` say nothing and are not asked; the endstops are still read,
because the runout sensor answers with them and a print is when filament runs out. A
router's is the status report (`?`) alone, which is realtime and carries the
state, positions, pins, feed, overrides and spindle speed; the parser state (`$G`)
adds only the programmed spindle speed. What the poll did not ask for is the last
full poll's value, and `PrinterStatus.held` names each such field with when it was
read. The first poll after the job
ends is a full one and holds nothing. `can.card_printing` reads `sd_printing` from
the last poll, so a card that was seen printing still refuses a start.

**Reset is deliberate, never incidental.** Creality boards wire DTR to reset
and the kernel asserts DTR on every open, so Apothecary opens a printer's
port once, exclusively, and holds it (`firmware.gcode.PrinterLinks`); leaves
DTR asserted on close (`gcode.keep_dtr_on_close` clears `HUPCL`), so the
next open does not reboot the board; and reboots it only when asked
(`apothecary firmware printer --reset`, or `{"reset": true}` on
`POST /firmware/devices/identify`), which is how the boot banner is captured.
The first open after a board is plugged in does reset it.

**One holder per port.** Streaming a printer through `arduino-cli monitor`,
probing it with esptool or listening for a hello banner opens the port
through another process, evicts the held link and may reset the board, so
the viewer polls a printer instead of streaming it, and a printer's Machine
offers Poll and no Listen, Probe or flashing. Identifying or polling a port
closes any monitor on it, and while a board is being identified no stream may open on
its port (409, saying so): a devkit's Machine listening reconnects its stream by itself,
and the stream's open would close the link the question is asked on, so a printer taken
for a devkit until it answers was never heard. A devkit's Identify stops listening before
it asks `M115`. Uploading to a port releases only that port's
link. `POST /firmware/printers/release` drops the link when another program
(a slicer's USB print, OctoPrint) needs the port.

### A pin follows the board

The garage's one printer, printer_1, carries a `mainboard` node inside its
base (`printer_1.frame_system.mainboard`). Pin the real printer's port there
(`PUT /sites/{name}/nodes/{path}/device` with `{"identity": "/dev/ttyUSB1"}`,
or Pin in the viewer's Selected) and every poll writes the printer's `state`
(`offline` when a poll fails) into the `status` of **the nearest ancestor
that carries one**: the board has none, the printer above it does, so the
printer's mesh recolours with nobody editing it. A poll's `synced` list names
the node it drove and, when that differs from the pin, `via` names the board.
Nodes with no status anywhere up their path are left alone, and a hand-set
`maintenance` is never overridden by a poll. `GET /sites/{name}/devices`
returns the last poll on each binding (`printer_status`) and the ports whose
link is held (`printers`), and never opens a port itself. A pin talks to no
printer; the viewer polls a printer whose link is held once as it pins it, so
the node follows from then.

A board has one key, and a pin, a flash record and a bed reading are kept under
it (`models.board_key`): its MAC, else its USB bridge's serial number, else, for a
bridge with no serial number (a CH340), the bridge's make, `usb:1a86:7523`. So a pin
still holds when the kernel numbers the port differently after a replug: the router
pinned on `/dev/ttyUSB0` is found on `/dev/ttyUSB1`. The key is that of the board on
the port, never of one that held the port before. The row the pin answers with
carries what was stored, and the page's status line says it -- the key and the port
it was found on.

A make is the same for two bridges of one model. While two are plugged in it tells
neither: a pin or a flash made then is the port's, a pin by the make names no board
and its row says which ports it is on, and a flash kept under the make counts for
neither. A key
by make names no board with a serial number of its own, and none that answered as
another kind of machine than the pin's: the pin keeps the kind its board answered as
(`printer`, `router`), learning it the first time the board answers if it was
pinned before. A pin can be typed as a port, or a path that resolves to the same
device (`/dev/serial/by-id/…`, a udev name); it names the board on that port when
the board has no key of its own. A board probed after it was pinned or flashed by
its make, its MAC read, is the same board. No sketch is expected of a board that
answers as a printer or a router: nothing here flashes it.

A board pinned to one node and then to another is where it was pinned last. A pin
replaces only an earlier pin of its own node, so the board's pin elsewhere is kept,
listed in Panels › Site › Pinned and taken back from there; its port answers for the
newest pin: where the board stands (`GET /firmware/printers/where`, with the
machine's frame, its controller's travel and homing from the port's last poll:
[viewer.md](viewer.md#a-machines-frame)), the site `/firmware/monitor` opens on,
the place of a job it starts, and the printer a slice by its port is for.

### In the viewer: one Machine per board

A pinned board has one surface in the viewer, its **Machine**
(`apothecary/static/widgets/machine.js`), opened from the board's badge as a
tab beside Pictures and the Bench, in front; dragged by its tab anywhere in the
layout, it opens there again until the page's own layout is put back
([viewer.md](viewer.md#the-windows)). It is a focused system: its main
window is the board's head -- its link verbs, the control latch and pad,
⏹ E-STOP -- what the board is, its link and its state; its sections are
windows of their own, closed until asked for, and those of the board's kind
alone. A printer's are **Status** (hotend, bed, position, the SD print,
endstops and filament), **Temperature** (the chart), **Print** (the print
from here) and **Bed level**; a router's **Status**, **Cut** and **Table
map** ([docs/cnc.md](cnc.md#in-the-page)); a devkit's are **Sketch** -- what it should
run against what it was heard saying (its `apothecary <name>: hello`
banner), and what changed since it was flashed -- and **Flashing**. Both
kinds have the board's **one log**, **Log**: a printer's comms log, with the
one box that asks it for a report code (poll traffic hidden unless asked
for), or a devkit's serial output. It follows its end while it is scrolled to
it; scrolled up, it stays where the reader is. A section opens from ⊞ Windows or a
stack's +, by a verb that acts on it -- Poll opens Status, Query and Listen
a devkit's Sketch and the Log, Flash its Flashing, a print's or a slice's
verbs Print, the bed's Bed level -- by a link to the board (below), or with
every other one by Panels › Windows › Machine view. A refusal is said in the
log and in the status bar.

**Several boards at once.** One Machine is in front, its sections those windows;
another board's Machine opened, the one in front is **kept open** beside it, in a window
of its own (`kept-machine-1` to `-3`, a tab beside the Machine named for its machine, red
and 🔓 while it is armed, which takes the front from no window) holding its head -- link,
latch, ⏹ E-STOP, state -- and its control pad; its tab dragged out stands it beside the
other. A kept
Machine keeps polling, stays armed and follows its job, and a board's verbs on the ring
go to its own Machine wherever it stands, so a printer and a router are armed and driven
at once from one page. Its Machine opened again -- its badge, Device › Open -- brings it
in front, the one there kept in its place. A kept Machine closes by its window's ✕; with
three kept, the oldest closes to make room. A machine planned with no board holds
nothing to keep, and closes.

A devkit's port is opened only when asked. Opening its Machine shows what is
known of it and opens no port; **Listen** streams what the board says into
the log, and says that opening the port may reset the board; **Release**
closes it again. **Probe** asks esptool for the chip, its MAC and its flash
size, which resets the board. **Identify** listens a few seconds for the
hello and, pressed with none heard, asks `M115`, so a board pinned before it
was asked can turn out to be a printer; a printer's Identify asks `M115`.

The Flashing card is the Bench's form and task log for this one port: the
sketch it should run to start with (the last one flashed to it from here --
the Rust one, if that is what was flashed -- else the one its node is bound
by), the board's FQBN (none for a Rust sketch), **Compile**, and
**Compile & upload** after asking, the task's output in the card, then
Identify's listen for the hello -- never its `M115`, which is a person's to
press for. A printer keeps its own firmware and has no Flashing card.

Selected's Device section is one line for a pinned board -- its port and what
it is doing -- with **Open** (its Machine) and **Unpin**; for a piece with
nothing pinned, the detected ports to pin, Query and a box to pin by typed
identity. Query asks what a port's board is without pinning it: a printer's
`M115`, then a router's `$I`. A board that answers neither is named with both
objections, and one that sent nothing at all to either is said to have: a
controller switched off behind its powered USB bridge, held by its stop or hung. The badge over a board in the world opens its
Machine too.

Every drawer of a board -- its badge in the world, its badge in Site's tree,
Selected's line and its Machine -- reads one model of it
(`apothecary/static/boards.js`), which polls a printer at the interval its
Machine's head says while its Machine is open -- **poll**, off or every 1 to 10 s, off
meaning only when ⟳ Poll asks -- and every two seconds
for the world while no Machine is open on it and the server holds its link, so a
machine drawn in the world follows its board ([viewer.md](viewer.md#a-machines-frame)):
one poller per board, whatever draws it. The model scans for boards when a site
loads, when **Rescan** asks, and by itself when a board it watches goes quiet,
so a replugged board is found without a reload; it never scans on a timer. A board
that does not answer is asked less often: each quiet poll after the first doubles the
wait, up to a minute, since a poll opens its port and an open can reset it. Its log
says so, and the first poll it answers, **Poll** among them, sets the interval again.
Only the server's answer that the board is quiet counts: a request that fails, the
server restarting or a port that would not open, opened nothing, and the next poll
comes at the interval.

`/firmware/monitor?port=…` opens the viewer on the site the port is pinned
in with the Machine of the piece it is pinned to open, or, for a port
pinned nowhere, on the default site with its Machine open; either way the
Machine is a tab beside Pictures, as every Machine is. A link is a request:
it opens a printer's Status and Log, or a devkit's Sketch and Log. The
address carries `?machine=` while a Machine is open, so a reload opens it,
and those sections, again. `apothecary docs generate` writes all of it step
by step against the simulated printer into `docs/generated/printer-monitor/`,
which that command makes and the repository does not keep
([docs/README.md](README.md#generated));
[walkthrough 02](../walkthrough/02-the-bench-as-it-is.md) shows the boards
drawn where they sit.

Every device verb is also on the ring (Ctrl+right-click a piece, or `m`), whose
nine cells are numbered as a numeric keypad, so the digits pressed to reach
an option are its address; each device button shows its address in its
tooltip. Device holds Open (8), Poll (6), Flash (2), Query (4), Unpin (9),
Rescan (3), Link (1) and, on a printer, Control (7): Open is the board's
Machine and Flash opens it with its Flashing -- on a printer the Flash
cell holds its place and cannot be chosen -- and a devkit's Link ends with
Listen and Probe. A board's verbs from the ring -- Poll, Query, Flash, the
link's, Control's, the bed's, the print's -- go to its Machine, opened for it
when it is not. Inside a Machine the ring is its device ring, on its port,
titled by the machine the board is pinned to as a refusal names it (`printer_1`),
or by the port where it is pinned to none (`ttyACM0`), and the Machine's buttons
wear that ring's addresses. `POST /menu/resolve`
seats the options
(`apothecary/menu.py`); `POST /menu/intent` receives the choice. A control
verb from the ring goes through the same latch, allowlist and confirms as the
Machine's button for that verb; the ring never opens a port.

### A machine planned before its board is connected

A machine is a node drawn from a part that says it is one (`BasePart.machine`:
the Ender a printer, the AnoleX a router), whether or not a board is pinned to
it (`GET /sites/{name}/machines`). Everything that prepares a job asks its board
nothing, so a machine not connected -- none pinned, or one pinned and
unplugged -- opens its Machine all the same, from its badge, its ring or ⚙
View › Machine: its Print or Cut card alone, its head saying it is not
connected. What it makes is chosen there, its slice or toolpath written for it
by its node (`GET /sites/{name}/machines/{path}` answers its choices as
`/jobs/choices` does for a port), the file kept for its kind, and the file's
path drawn over the machine; a router's stands on its table from the working
area's front-left corner, its work zero being set at the machine. ▶ and every
control are its board's. **Keep as plan** keeps the part and the file as the
machine's plan (`PUT /sites/{name}/machines/{path}/plan`,
`apothecary/machine_plans.py`), refused for a file kept for another kind of
machine; the machine's Machine chooses them whenever it opens, its board
connected or not, unless another was chosen meanwhile. A part that says how it
is cut has Toolpath on its ring for a router with no board as for one with; a
printer's plan is made in its own Machine.

#### A machine renamed

A machine's **Name** in Selected is a field: a name typed there and Enter
renames it, and its path with it (`PUT /sites/{name}/machines/{path}/name`,
`apothecary/machine_names.py`); Panels › Machine › Rename takes a person to the field,
for the machine selected or the one whose Machine is open. Everything kept under
its old path moves to the new one: the boards pinned to it or inside it, its
plan, the filament loaded on it, its first-layer offset, its tuning documents
and a router's cut correction, its bed's mount and the places kept on it, and the
slices made for it, the jobs it ran and the drawers of the pieces it made. The
answer says what moved, and anything that could not, which is left where it was.
The rename is kept in the state folder (`renames/<site>.json`) and stood in the
site each time it is built, Reset included; what the program names by its own
words -- the tour's journeys, the Stream Deck's machine keys, the simulated
printer's pinned board -- follows it. A name is letters, digits, `_` and `-`, with
no dot, and not one a node beside it has; typing the program's own name back
keeps nothing renamed. Refused while the bench is at work (`GET
/firmware/busy`: a job, a bed reading, an armed port), since a job streaming
names its machine by the path it began with.

#### Its board pinned and not connected

A machine with a board pinned to it, at its node or beneath it, that no port
holds says why in its Machine's **Its board, not connected** card, read with no
port opened (`GET /sites/{name}/machines/{path}/missing`,
`apothecary/firmware/missing.py`). A board gets through four checks on its way
to being found, and the card shows each in that order, the first that fails
said as what to try and those after it not reached:

| Check | Read from | What fails it, and what to try |
|---|---|---|
| On USB | the kernel's USB list (`/sys/bus/usb/devices`) | no device with the pin's serial number, or of the pin's make: switch the machine on, seat the cable at both ends (a cable made only to charge carries no data), try a socket on the computer rather than a hub. Where the board was last found -- its port and its USB socket (`1-1.2`: a hub's socket 2) -- is said, and another board of its make with another serial number is named to pin in its place |
| A serial port | the ports the device's driver made | on USB with none: unplug it and plug it in again; brltty, a braille display service, takes CH340 bridges on some Linux systems. Where On USB was not read, it is never said to be on USB: none is listed, and what to try is On USB's |
| Open to this user | the port's permissions | the port's group (dialout) |
| Found by the scan | the newest port scan | the board came up after it: the card scans again by itself, once; a board that last answered as another kind of machine is said to be that machine's |

Beside them, every serial port plugged in now, with the node a pin names it
for. The card asks again every few seconds while it shows, and once the board
is found the machine's own Machine opens in its plan's place. Where the kernel
keeps no USB list, or neither a serial number nor a make is known of the pinned
board (a port typed by hand), On USB is read from the serial ports alone. The
simulated serial engine reads no USB: on a simulated server nothing is on USB,
so a board pinned there that it does not simulate stops at On USB, and the
computer's own boards are never read.

### Control, behind a latch

Disarmed, the default, nothing can heat or move the machine: the API refuses
control lines with `409`. What only turns something off or stops it goes all the
same, as the stop does: a heater's target to zero (`M104 S0`, `M140 S0`), the fan off,
a heat-and-wait broken (`M108`), the quickstop (`M410`), the card's pause, and a
router's spindle off (`M5`), hold and jog cancel. A latch that lapsed is never between
a person and the off switch, and none of these arms anything. The latch gates what is
asked next and stops nothing by lapsing: a print five hours long outlives it.
A printer's Machine's **⚙ Control** arms a per-port latch
held on the server; it lapses after five minutes without a command (each
accepted command renews it) and is dropped by a **Release** or a lost link.
**E-STOP** (`M112`; a router's `RESET`) is always accepted, latch or not, and
goes as the stop of whatever board is on the port, whichever word was sent. It
is written at once,
ahead of any exchange in flight (a homing, a bed probe), waiting for no `ok`:
a printer's "Printer halted" or a router's banner is its answer. A router's
reset is a realtime byte it acts on at once; a printer halts until it is
reset -- as soon as it reads the line when its firmware parses M112 early
(Marlin's `EMERGENCY_PARSER`), else after the moves it has queued. It disarms the
port's control as it goes, whether or not the line arrives, and the log says so:
what moves the machine next is armed again by a person.

Armed, the Machine's control pad -- heaters, motion, the SD print, leveling --
pops out into a loud window of its own beside the world: its tab and frame red,
headed with the printer it heats and moves and the time left, there whatever
tab is in front: a real machine is armed. Every arming pops it out, from the
Machine, the ring or another browser. Its **⇥ Put back**, or its window's ✕,
puts it back in the Machine's window; its **⧉ Pop out** pops
it out again, and the ring's Panels › Machine › Control pad does either. Disarmed, it
goes. The pad goes with its Machine -- closed by its ✕ or its kept window's, the oldest
kept Machine closed to make room, another site loaded, or the board unpinned or gone
from the site -- so the board is disarmed then, and the status bar says so. Another
board's Machine opened keeps this one open beside it with its pad, and disarms nothing.

Popped out, the pad has an **⏹ E-STOP** of its own in its head, the Machine's being in
another window. What interrupts -- Quickstop, Break wait, Stop jog, Hold and Resume --
is sent at once and is never held by a line in flight, while every other line waits its
turn behind the one in flight. An arm or a disarm that failed is drawn as the server says
the latch is, asked again, and never as what was asked for; with no answer the label is
marked *not confirmed*. An open Machine follows its port's latch whoever armed it or
let it go, with its polling off too. Once the status its cards are drawn from is more
than a few seconds old, the State card says how old and the values dim. A Machine is
its board's: its pinned board found on another port, it is opened again there.

However it was armed -- its Machine, the deck's two long presses, another browser -- and
whether or not its Machine is open, an armed machine says so on its badge in the world
and its row in Site, red, with the time its arm has left: the page asks for every port
armed every two seconds while it is in front (`GET /firmware/printers/armed`).

What can be sent is a bounded allowlist, `firmware.gcode.CONTROL_CODES`
(heaters and fan, homing, moves, extrude and retract, motors off, SD start,
pause and abort, mesh on and off, probing, break wait, quickstop), with heater,
travel, feed and extrusion caps beside it. Homing is one axis at a time as well as all: a printer's `G28` takes any
of X, Y and Z (`G28 X`), a router's `$H` is all three and `$HX`, `$HY` and `$HZ` one;
the pad's Home X, Home Y and Home Z each send their kind's line, and the ring's Home has
the same, the printer's with XY beside them. Out-of-bounds values are refused before they reach the port;
there is no EEPROM write and no firmware configuration. A jog is one act on the port
(`POST /firmware/printers/jog`, `devices.printer_jog`), whoever makes it, the page's
pad or the deck's knobs. A router's is GRBL's jog line, which changes no modal state. A
printer's is three lines (`G91`, `G1 …`, `G90`) with the link held from the first to
the last, so no other caller's line goes between them, and `G90` is sent whatever
became of the move, latch or no latch: the board is always left in absolute mode. A
move out of bounds sends none of the three. The travel cap
bounds each move, not where the head ends up: jogs one after another add up,
and the firmware's soft endstops (after a homing) are what keeps the head on
the machine.

An extrude is one relative `E` move with its own feed, `G1 E<mm> F<mm/min>`: at most
`gcode.EXTRUDE_MAX_MM` (10 mm) either way, at most `gcode.EXTRUDE_FEED_MAX` (300 mm/min),
the feed required so a print's faster one is never inherited, and no axis beside it. It
is the first line that moves the extruder, and it is armed like the rest. `M83` (extruder
moves are distances) is allowed beside it, since an `M82` a print leaves set would keep
`G91` from making `E` relative. Marlin's own refusal to extrude below its minimum
temperature is the only guard against a cold extrude: apothecary does not read the
hotend's temperature before sending the line.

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

`GET /firmware/printers/status` and `/info` carry `can`: for each command, whether the
server would take it from that port right now, as `{"ok", "why", "kind"}`. The commands
are `jog`, `home` (and `home.X`, `home.Y`, `home.Z` of a router), `off`, `heat`,
`spindle`, `unlock`, `control` (any line a running job does not allow), `print.start`,
`print.pause`, `print.resume`, `print.cancel`, `level.probe`, `level.read`, `reconnect`,
`reset`, `release`, `identify`, `listen`, `probe`, `query` and `flash`; `estop` is always
ok. `kind` says what stands in the way: `armed` (the latch is down), `held` (a job or a
task holds the port), `homed` (the port has not shown that axis's switch), `placed` (a
cut whose tool place is unknown), `busy` (another task runs), `idle` (no print to act
on), `offline` (no link, and the last poll said so), `alarm` (the controller is in
alarm; its own refusal, not the server's), `kind` (the other kind of machine, or a
machine's controller a flash would replace) and `file` (the file does not fit).

Every refusal the seam raises is a predicate in `firmware/can.py` that returns the
reason, and the routes raise from the same predicates `can_now` reads, so the answer
and the refusal are one check. A reason begins with the machine's name, the node its board is pinned to
(`printer_1`), and with the port only for a board nothing is pinned to; a job's hold is
worded one way wherever it is refused (`can.holding`). `tests/test_can_now.py` puts a simulated printer and
router in each condition and requires `ok: false` exactly where the route answers 4xx
or 5xx. A router's `home` is judged from the settings last read from its controller
(it does not ask for them again for a poll); a line the board objects to after it is
sent (a bound the dialect checks on the value) is not in the answer.

The Machine greys a button the answer refuses (`static/can.js`). A button names its
command in `data-can`; `applyCan(root, can)` sets `disabled` and `aria-disabled` and
puts `Disabled: <why>. <its own tip>` in its title, keeping its own tip and giving it
back when the command is ok again. The pad's buttons are tagged from the line they
send. What only the page knows -- a file kept for the other kind of machine, a send
from here under way -- is said in the same shape over the server's answer, and the
latch is counted down on the page, since it lapses with no event. A button a send in
flight holds (`data-busy`) stays held until both let go. The emergency stop is never
greyed: E-STOP and the pad's E-STOP. The pad's lines are named by the command the
server answers for a line a job treats the same way (`can.js` verbOfLine, held to the
dialects line by line by `tests/test_can_js.py`): Break wait and Hold go while a job
streams; Quickstop, Stop jog and the card's Pause do not -- the stream would go on --
and are greyed with the job's words; Resume moves the machine again and wants the latch.
One rule in `static/tokens.css` greys a disabled button everywhere, with the
not-allowed cursor whatever a widget's own rule for its buttons says.

The ring greys the same acts from the same answer. A ring opened on a board -- its
Machine's, or a piece's Device -- is told the answer beside the board (`can` on the
resolver's `Device`): the open Machine's, with what that page knows over it, else the
board's last poll with a lapsed latch counted down. `menu.CAN_VERBS` names, for each
act on a machine's ring, the command the server answers for it: the verb its button
names in `data-can`, or the one `verbOfLine` names its pad line by
(`tests/test_can_js.py` holds the two to each other act by act, and a new act with no
entry fails it). A print's or a cut's Pause, Resume and Abort are the job's while a job
from here runs and the line's otherwise, as the Machine carries them. Take turn and
Undo turn, the printer's tuning document's, are no machine ring's: they are a part's
piece's, under Part › View › Feedback ([cabinet.md](cabinet.md)). The canvas ring's Panels › Machine is told the same kind of answer beside its context
(`can` on the resolve): the heater loops' Read, Start, Cancel and Set gains as the
Loops window greys them (the open Machine's port's answer when that window is not
there, and refused with no printer's Machine open), and the knobs' as the deck answers
for them (`can.deck_can`, the first deck found; with none, each refused for that). An
act the answer refuses is greyed with the server's reason (`Option.why`); E-STOP never
is. A ring left open is greyed again from each answer the page applies after it opened
-- a latch let go, a print paused -- and stays where it is. A greyed
cell chosen anyway does nothing and says why on the status line, in the Machine's log
too when it is a verb of the Machine open ([the viewer](viewer.md#the-ring)).

Send reads `GET /firmware/printers/can-start` for the chosen file, so the page holds no
rule of its own for which file goes to which machine. The Bench's Compile & upload and
raw Flash read `can.flash` of the chosen port (the info of that port, asked once when it
is chosen and again after a task ends, never on a timer), and grey with its reason for
a machine's controller; the Bench's own reasons (no sketch, a task running) and the
Print window's (a slice running, for Slice; the file a job from here is sending, for its
✕) go through the same helper (`setReason`), so there is one way a button says why.

`M108` and `M410` are written ahead of an exchange in flight, as the stop is: each is
for a board busy with the line before it. The reply such a line is owed, and the reply
of a line whose `ok` did not come in time, is read off before the next exchange's own,
so one late `ok` does not make every reply after it the answer to the line before.

A stop sent to a port this server knows and holds no link to opens it and writes the
stop first: nothing is waited for and nothing asked before it.

Anything else a person may send by hand is *report-only*
(`firmware.gcode.QUERY_CODES`: `M503`, `M119`, `M20`, `M420 V`, `M122` …),
through `POST /firmware/printers/query` or
`apothecary firmware printer PORT --query M119`. A code not in that list is
refused before it reaches the port.

### Bed leveling

A bed reading is the port's dialect's (`firmware.dialects.Dialect.bed_reading`:
`gcode.read_bed` for Marlin, `grbl.probe_table` for GRBL), kept, listed and
drawn the same way whichever took it.

A printer's: **Read mesh** asks the board for its stored mesh (`M420 V`), the
probe offset (`M851`) and the temperatures and keeps the three as a *bed
reading*; it moves nothing and needs no latch. **Probe bed** homes and probes
(`G28`, `G29 V3`) and then reads; probed hot (`heat_c`, `soak_s`, `times`: Runs' Probe
hot), the bed is heated first (`M190`), held, probed up to twice, a reading each, and
turned off after (`M140 S0`), however the job ends. It is greyed, saying why, until the latch is armed, and runs as a job that
holds the port, during which polls answer from the last poll, queries and
control lines get `409`, and E-STOP still goes through. Readings are kept
under `~/.apothecary/leveling/` and drawn as a heatmap with the range, the
tilt (a least-squares plane) and each corner against the mean, and as a
relief over the printer's bed in the world. The corner buttons, greyed with
the probe until the latch is armed, move the nozzle to paper height at each
corner and are controls.
`firmware.gcode.parse_meshes` reads Marlin's printed grid and falls back to
the `G29 W` points an `M503` prints. At verbosity 3 Marlin's probe says where
each point lies as it probes it (`Bed X: .. Y: .. Z: ..`), and a probe's
reading keeps those points (`points`) and, when they are the grid's, the
first and last of them as where the grid lies (`area`, `gcode.probed_area`):
the relief is drawn there and a printer's shims are fitted there. A read of
the stored mesh says no place, and its grid is placed by estimate.
A print's start turns a stored mesh on only through the `stored-mesh` start
piece (`M420 S1` after `G28`; whether `G28` leaves a mesh on is the
firmware's, the bench checklist's D), named in the printer's slicer profile and refused unless the board's
newest reading is a probe under the profile's bound; `probe-each-print` probes
before each print instead ([the slicer's pieces](slicer.md#what-a-slice-is-composed-from)).

A router's is a **table map**, its Machine's Table map window where a
printer's has Bed level. A GRBL controller keeps no mesh, so **Probe table**
makes one: it is offered once the latch is armed, and runs as the same job. The spindle is turned
off (`M5`) and the machine homed (`$H`), so machine coordinates mean the
working area, which is the controller's own word, its maximum travel (`$$`),
and the tool stands at the top of Z. Then at each point of a grid inside the
working area -- three by three, 20 mm in from the edges, or the `grid` the
request names: rows and columns of two to nine, the inset, the probe's feed
-- a rapid there in machine coordinates at the top of Z (`G53 G0`, so a
person's work zero is neither used nor moved), a probe down (`G38.2`) as far
as the travel allows and no deeper than the dialect's 80 mm, at 200 mm/min
unless the grid says otherwise and never over the dialect's 500, and the lift
back to the top. The touches are the mesh, in machine coordinates, rows from
the front, with the same range, tilt and corners; the record says where the
grid lies from the working area's front-left corner (`area`), so the world
lays the relief where the points were probed, and keeps the controller's own
word on the last touch (`$#`) with the lines. The job's status says the
points done of the total (`points`) while it probes. The probe's lead must
close at every point -- clipped to the table, or the plate's whole surface
under the grid; a plate held at one point is the pad's Probe Z. A probe that
does not touch within the move alarms the controller (`ALARM:5`) and ends
the map there, saying so, with nothing kept. A stored mesh is Marlin's: Read
mesh is refused for a GRBL board before the port.

A reading is the board's that took it. It records that board's key -- its USB
bridge's serial number on the Ender; its maker's and product's ids for a bridge
with none, the router's CH340 -- and the kind of machine it drives, and a port's
readings are the readings of the board on it now (`firmware.occupants`), of its
kind: a printer's bed readings, a router's table maps. They follow the board
from port to port, and a router on a port a printer's readings were taken on is
listed none of them, nor wears one over its table; a printer's reading kept
under a bridge's shared key is never a router's. A file in the readings' folder
that names no board, or no kind of machine, is not a reading: it is listed for
nobody, as a file that does not parse is. A bed reading is refused on a board nothing has
identified as a printer or a router, before any of the reading is sent, on a
board with no key (no MAC, no serial number and no USB ids), and a stored mesh
on anything but a printer; and while two boards on the machine answer to one
key (two bridges of one make, neither with a serial number), it is refused on
both, since a reading kept then could not be told whose.

### Printing without an SD card

**Print from here** keeps a sliced G-code file on the host
(`~/.apothecary/prints/`) and checks it before anything is sent: a file that
saves settings (`M500`), factory-resets (`M502`), updates firmware (`M997`),
runs the firmware's autotune (`M303`, a heater loop's experiment, watched as one),
kills or restarts the board, or exceeds the heater caps is refused with the
reason. A kept file says the kind of machine it was kept for, and is sent to
that kind alone: Choose File keeps it for its Machine's kind, a slice for a
printer, a toolpath for a router. A description in the folder that says no kind
is no kept file's, as one that does not parse is none: it is not listed, and a
slice's record beside it says nothing of its kind. The same bytes kept again under the same name
for the same kind are the file already kept, now the newest: a toolpath or slice
written twice, or a file chosen twice, is one file in the card, with the newer
record (`devices.save_print_file`). A stream refuses a file of another kind, and any file for a
board that has not said what kind of machine it drives; the card lists another
kind's file with what it was kept for, and its ▶ stays refused. A file kept for a
router is checked in GRBL's terms too ([docs/cnc.md](cnc.md)). **Slice**, beside **makes**, slices the part or piece chosen there for
the printer and chooses the G-code it keeps, so Print follows Slice; a file a
slice made says what it was sliced from and for which printer ([the
slicer](slicer.md#in-the-page)). The file chosen follows the part under makes: a part named
there gives the newest file made of it for this kind of machine, or none, which says
Slice makes one, never a file made of another part. A file chosen by a person stays
chosen, and ▶ Print says it was made of another part than makes names. Each kept file's
row says when it was kept, so two of one name and length are told apart. The card shows each control once what it
needs holds, in the loop's order: makes and Choose File are the two ways in;
Slice is there once a part is chosen under makes, with a printer's levelling
row beside it (the next slice's: the part's own, probe first, or home only;
the ring's Print › Next slice › Levelling steps it) and its first layer row
(the printer's first-layer offset, kept as it is chosen), the files kept once there is
one, Keep as plan once a part or a file is chosen, a chosen file's ✕, the
preview and ▶ Print once a file is chosen, Pause and Abort while a print runs,
and Resume while it is paused. The window's first line says the step a person is
at and what is next: what to choose, Slice, ▶ Print -- and what it waits for, the
latch in the Machine's head or the server's reason -- the print streaming and where
its end goes. Under it, the printer's jobs, newest first; the row of one that made
a piece opens that piece's drawer in Part › Feedback, as Site's Jobs does. **Print** needs the latch and starts a job that sends one line per
`ok`; a line unanswered for thirty seconds (heat-and-wait and home excepted),
or answered with an error or a resend, ends the print. While it prints,
heaters, fan and break-wait stay available; motion, SD, homing, the bed and
release, reconnect, reset or upload on that port are refused. **Cancel** and
a failed line send the safe-off (`M104 S0`, `M140 S0`, `M107`, `M84`); E-STOP
ends the job with nothing more sent. A cancel breaks a heat-and-wait first (`M108`),
so the safe-off is the next thing the printer reads and not minutes behind a bed
still heating; behind a home or a probe it waits for that one line to end. Two
starts at once on one port are one job and one refusal. A board that restarts under
a print -- its power cycled while the print is paused, say -- is known by its boot
banner: the print fails there and no more of the file is sent to a board that is cold
and has no position.

**A server that stops ends its jobs first.** Shutting down, it cancels each print,
cut, bed reading and table map, waits for the safe-off, and sends the stop to a job
still behind a line its board has not answered after twenty seconds
(`devices.stop_jobs`). A server that dies with no chance to (power, a kill) leaves its
job kept as running: when that machine's port is next opened the job is ended as
failed and the safe-off sent then, unless the machine is plainly doing something
else, a printer printing from its card or a router that is not idle, which is left
alone and said. `GET /firmware/busy` lists what a restart would cut into, for whatever
restarts the server for a reason of its own. It is not a queue or a webcam, and the
slicing is OrcaSlicer's, behind the slicer's own seam; the *G-code printer
seam* record draws that line: a host for one print at a time, and no more
than that.

### A print is a job

Every print started from the card is a *job* (`apothecary/jobs.py`): one
operation a machine performs on a part. The job records its kind (`print`),
the printer (its port, the board's own identity, the node it is pinned to),
the site, the part or piece it makes when one is chosen on the card (the
**makes** drop-down lists the parts and pieces of the site the printer is
pinned in, then every part of the apothecary that stands nowhere in it, by its
name, so any part can be made wherever the machine is; a piece made from a picture is chosen there by **Print** on its own
ring, and its job keeps the picture and the camera it came from, in its record
and not its row), the file it ran (name, size, SHA-256), when it started and
finished, and how it ended -- done, cancelled or failed, with the reason; the
status line says when a print starts and when it ends, or that it failed and
why. A
running job is what marks the printer's node `printing`, from the moment it
starts; a hand-set `maintenance` is left alone. Jobs are kept under
`~/.apothecary/jobs/`, this account's alone.

The card's history is the printer's jobs (`GET /jobs?machine=PORT&kind=print`),
each with its JSON (`GET /jobs/{id}`, with the tail of what the firmware
said), and the viewer's **Site** lists the jobs of the site's machines, a row
opening its machine. `GET /jobs/choices?machine=PORT` says what a job there
would record and which parts it can name.

A kind of job belongs to a kind of machine: a printer offers `print`
(`jobs.PRINT`) and `tune` (a heater loop's experiment, below), and a mill or a
laser would register its own operation with `jobs.register` and start its jobs
from its own card in the same way.

### Heater loops

A printer's heaters are loops: a hotend's and the bed's PID, as the board
holds them. `apothecary/firmware/loops.py` reads, sets and experiments on them
through the seam's rules and adds none of its own; [Control loops](control-loops.md)
is the reference, the maths and the document of a loop with it.

- **Read** is `M503`, report-only, parsed for its `M301` and `M304` lines
  (`gcode.parse_gains`).
- **Set** is `M301 P.. I.. D..` (hotend 0) or `M304 P.. I.. D..` (the bed), a
  control line: the latch armed, each figure a plain decimal under the
  seam's own bound (`gcode.GAIN_MAX`, a typo's guard), no job on the port.
  The gains are read back by `M503` and compared. Set, not saved.
- **Save** is `M500`, the board's memory written. It is no control line and
  no query, a streamed file may not carry it, and the loop's save refuses it
  unless the request says `write_board_memory: true` in so many words; then
  as a gain line is.
- **An experiment** is a `tune` job that holds the port: a step of the target,
  the firmware's own autotune (`M303 E<n> S<target> C<cycles>`, sent by the job
  alone, never a control line, watched line by line with
  `GcodeLink.watch`), or a square wave of the target about an operating
  temperature. Each states a ceiling and a longest time, and ends -- done,
  over its ceiling, past its longest time, a cancel, the stop, the server
  stopping, a board that restarts or falls silent or goes, an objection --
  with the safe-off a cancelled print sends, the target read back; a target
  that does not read back off gets the stop. While one runs, polls answer from
  its readings, and queries and control lines get `409`, as under a bed reading.

`can_now` answers `tune.start`, `tune.cancel`, `tune.read`, `tune.set` and
`tune.save` from the predicates the routes raise from:
`/firmware/printers/loops/read`, `start`, `job`, `cancel`, `set`, `save`,
`experiments`, `document`, and `/firmware/loops/schema` and `validate`.

The simulated printer's heaters follow a thermal model when
`APOTHECARY_SIMULATED_HEATERS=model` (`gcode.SimulatedHeater`): a first-order
plus dead time plant from the heater's power to its rise over ambient, a PID
round it, and a relay autotune answering `M303`, on a clock
`APOTHECARY_SIMULATED_HEATER_SPEED` runs faster than real time. Otherwise a
heater sits at its target, as it always has. Its numbers are the simulator's
and no machine's.

## Serial engines

`apothecary serve` refuses `APOTHECARY_SERIAL_ENGINE=simulated` on a person's own state
folder: the simulated engine named by hand has neither `--simulated`'s folder nor its
banner. `apothecary serve --simulated` is the way to simulated machines, or a state folder
of its own named in `APOTHECARY_STATE_DIR`.

The byte transport under the G-code seam -- and under the Rust module's own
port list and monitor -- is an engine slot:

| Engine | What it is |
|---|---|
| `pyserial` | the default: any baud, every platform |
| `simulated` | an in-process pretend Marlin for `serve --simulated` and browser tests: any port opened through it answers with plausible, slowly moving values, and answers `G29` (at `V3`, with each point's place), `M420 V`, `M851` and `G30` with a slightly tilted bed; and, for the Rust module, the pretend devkits `APOTHECARY_SIMULATED_DEVKIT` names, each saying the hello of the sketch Apothecary last flashed to it |

`apothecary serve --simulated` is the way to try all of this with no board: an
idle simulated Ender pinned to printer_1's mainboard, a simulated ESP32
devkit and the scripted firmware tools, on a state folder of its own
(`.cache/simulated` in the checkout, kept between runs), with every port the
simulated engine's ([walkthrough 00](../walkthrough/00-getting-started.md)). By hand,
`APOTHECARY_SIMULATED_PRINTER=printing` starts the simulator mid-way through
an SD print; the default is a cold, idle machine. A port must still be
*detected*; on a machine with no boards the tests' scripted `arduino-cli`
supplies two:

```bash
ARDUINO_CLI=$(uv run python -c "from pathlib import Path; from apothecary.firmware.scripted import write_fake_arduino_cli; print(write_fake_arduino_cli(Path('/tmp/fake-arduino-cli')))") \
APOTHECARY_SERIAL_ENGINE=simulated APOTHECARY_SIMULATED_PRINTER=printing \
APOTHECARY_STATE_DIR=/tmp/apothecary-simulated uv run apothecary serve
```

## A stable device name

Pins need none, and Linux already names every bridge with a serial under
`/dev/serial/by-id/`. For a short name, a udev rule matches that serial
(`S/N` in `apothecary firmware devices`; the board's own in place of
`A1B2C3D4`):

```
# /etc/udev/rules.d/99-apothecary-printer.rules
SUBSYSTEM=="tty", ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6001", ATTRS{serial}=="A1B2C3D4", SYMLINK+="ender"
```

Then `sudo udevadm control --reload && sudo udevadm trigger`. arduino-cli
lists only kernel names, so the symlink is for the CLI and other programs.

## HTTP API

Every route is described at `/openapi.json`: the paths under `/firmware`, and
the site routes `/sites/{name}/devices`, `/sites/{name}/nodes/{path}/device`
and `/sites/{name}/machines` with the routes under it (a machine's choices, its
plan, and why its board is not connected).
Long-running actions (install, compile, upload, flash) return `202` with a
task; poll `GET /firmware/tasks/{id}?since=N` for new log lines. One task
runs at a time; a second request gets `409`.

Inputs that become command-line arguments are validated by shape (FQBN,
serial port path, core id, chip name) and never pass through a shell; sketch
names resolve only to discovered sketches. These routes run binaries and open
serial ports on the host, which is why the server listens on this machine only.

## Testing

The seam's tests run against a scripted fake `arduino-cli`, and the Rust
module's against a scripted `cargo` and `espflash`
(`apothecary/firmware/scripted.py`, which `serve --simulated` runs too), so CI
needs no toolchain, network or serial port. Each fake is a Python script named by its
tool's variable; Windows starts no program by its `#!` line, so there the seam gives a
script to the interpreter that line names (`runnable`, `apothecary/firmware/toolchains.py`).
The fakes in one folder are
one simulated bench: with `FAKE_DEVKIT` set, an ESP32 devkit on
`/dev/ttyFAKE2` runs whatever was last uploaded or flashed to it and says that
sketch's hello. The scripted cargo refuses a build that is not `--offline`. With
`APOTHECARY_SERIAL_ENGINE=simulated`, `APOTHECARY_SIMULATED_DEVKIT=/dev/ttyFAKE2`
names ports the Rust module finds, each a pretend devkit that says the hello of
what Apothecary last flashed to it -- how the loop is held with no arduino-cli.

```bash
uv run pytest tests/test_firmware_seam.py tests/test_firmware_api.py tests/test_firmware_devices.py tests/test_firmware_gcode.py
uv run pytest tests/test_firmware_modules.py tests/test_rust_installer.py
```

The G-code tests replay a transcript captured from a real Marlin board. Every
browser-test server runs the scripted `arduino-cli` and the simulated printer,
with its firmware state in a folder of its own, so no test opens a real port
or edits what is pinned in `~/.apothecary`. `tests/e2e/test_printer_ui.py`
holds the viewer and a printer's Machine to timing bounds, and the printer as
the world draws it to enclosing its board and its build volume;
`tests/e2e/test_bench.py` drives the Bench, and `tests/e2e/test_one_machine.py`
a board's Machine, its flashing and its port opened only by Listen.
`tests/e2e/test_the_firmware_loop.py` goes round the firmware loop twice
through the page -- the Arduino `esp32_blink` from the Bench, then the Rust one
from the board's Machine, each built, flashed and heard saying its hello --
against the simulated devkit, and again with Rust alone and no arduino-cli;
flashing the bench's own ESP32 is a step of
[the bench checklist](bench-checklist.md). Its first test
writes [walkthrough 05](../walkthrough/05-firmware.md), the loop as it is, with
pictures it takes as it goes; the browser suite alone runs it.
[The bench checklist](bench-checklist.md) is the seam against the real Ender
mainboard and ESP32, for what no test touches: heat, motion, levelling, a
print, the emergency stop, a real flash. What the Ender's board and bed
measured, which printer_1's slicer profile cites, is the dated
[Ender bench record](validation/2026-09-20-ender-bench.md).

The decision records are *Firmware toolchain seam*, whose toolchains are the
modules above, and *G-code printer seam*, drafts proposed for
`governance/qm/adr/` in [qm#121](https://github.com/quaternionmedia/qm/pull/121).
