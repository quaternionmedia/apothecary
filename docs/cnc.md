# The router: an AnoleX 4060-Evo Ultra 2 beside the Ender

The garage has two machines that make things: printer_1, a Creality Ender 3, and
cnc_router, an AnoleX 4060-Evo Ultra 2, a desktop CNC router. Both are polled over a
held link, driven while a control latch is armed, and run a streamed job. The printer's
half is [firmware.md](firmware.md#printers-boards-that-already-run-a-g-code-firmware).
This page is the router's, and says where the two differ. [Walkthrough page
19](../walkthrough/19-the-router.md) runs what this page describes.

> [!CAUTION]
> This page drives a real router. Heaters, motors and a router's bit are real. Stay at the machine, with a hand
> near its own power switch. [The README's caution](../README.md) says the rest, and that
> the code comes with no warranty and no liability.

## The machine

[`parts/anolex_4060_evo_ultra_2`](../parts/anolex_4060_evo_ultra_2/README.md) is the
router as a part: a moving-table machine cutting 400 x 600 x 80 mm, with an 800 W trim
router (8,000 to 24,000 rpm, set by a dial on the router, started and stopped by the
controller) and the control box at the back of the base. Its README has its rails,
screws, steppers and clamp.

The part's SCAD says which numbers are the maker's specifications and which are taken
from its listed footprint or chosen. The axes are parameters, so the garage draws the
tool where a poll says it is.

**In the garage** (`apothecary/example_hierarchy.py`) the router stands on a steel stand
of its own, `cnc_stand`, beside storage. Its working area is its `build_volume`. The
tool's (0, 0, 0) is on the table at the working area's front-left corner, its
`build_origin`.

**Inside**, it is built as printer_1 is:

| Node | What it is |
|---|---|
| `cnc_router.frame_system` | the control box |
| `cnc_router.frame_system.controller` | the board the port is pinned to, drawn as the board it is assumed to be ([`parts/boards/anolex_grbl_esp32`](../parts/boards/anolex_grbl_esp32/README.md): the maker publishes no drawing of it, and the board's README says what is assumed) |
| `cnc_router.gantry_system` | the gantry on the Y rails, its legs and cross beam |
| `z_carriage_system`, inside the gantry | the X carriage plate, the Z plate, the clamp and the spindle in it |

Each is placed from the part's own constants, where the part draws it at its default
axes. Stepped into, the router is its part, whole, with the control box and the gantry
drawn inside it, each a double-click further in ([viewer.md](viewer.md#the-world)).

`ROUTER_STATUSES` are the words the router's node takes: `idle`, `running`, `hold`,
`alarm` and `offline` from its polls, and `maintenance` by hand.

### The machine's size, and changing it

The part is the router as it is shipped. The router standing in a site is one such
router as somebody built it, and it changes: a longer table, more travel, a wider base.
Its numbers *as built* are kept for that piece, in that site, and nothing in the part's
source is changed.

**Keep here.** Select `cnc_router`, open its numbers (Part › Edit), and set what it is
built with: `work_x`, `work_y` and `work_z`, its working area; `table_x` and `table_y`,
its table; `frame_w` and `frame_d`, its base. Apply draws them in this tab to look at.
**⇩ Keep here** keeps what is staged for this piece, in this site
(`PUT /sites/{site}/nodes/{path}/built`, `apothecary/as_built.py`). From then on:

- the router is drawn at its numbers for everyone who opens the site, its table and its
  moving pieces with it;
- its footprint, its working volume and where that starts are the part's at those
  numbers, so a toolpath, the table map and the tool's place are read against the
  machine as built;
- its axes go as far as its working area, and the tool stands over the middle of the
  table's travel;
- Selected says, under the working area's size, that it is kept for this piece and what
  the part as shipped is.

**The part's own** lets the numbers go, and the router stands as its part is shipped.
The numbers are kept in the state folder, `built/<site>.json`, by the piece's path, and
stood in the site each time it is built, so they outlast a restart. The part refuses
numbers that do not hold together, in its own words: a table smaller than the working
area cut on it, a base too narrow for its table.

**The controller's travel.** Once the router's board is plugged in and polled, the working
volume drawn is its controller's travel, `$130` to `$132`, whatever is kept. Selected
says so, and says what the part and the piece say where they differ. A controller whose
own travel is wrong is set from a GRBL terminal. Apothecary sends no `$` setting but the
rotary's three ([The rotary axis](#the-rotary-axis)).

**What it is fitted with.** A machine's part names what is changed on it, its slots
(`BasePart.slots`): the router's end mill, its trim router, its touch plate, its rotary and its
controller; the printer's nozzle, its bed probe and its mainboard. What fills a slot is
among the machine's numbers, so it is set in Parameters and kept with **⇩ Keep here**
like its size: `tool_diameter`, `tool_flutes` and `tool_length`, the printer's
`nozzle_diameter` and `nozzle_material`, and a tick for each thing it has
(`with_router`, `touch_plate`, `with_rotary`, the printer's `probe`). Selected lists each slot under
**Fitted**, with what fills it, whether that is kept here, and in its title what follows
from it. `GET /sites/{site}/nodes/{path}/slots` answers the same, with the machine's
dated record: every keeping and letting go, what it was and what it is now.

- **The end mill** cuts every toolpath written for the router: its width, a pass no
  deeper than half of it, and feeds slower the smaller it is. Its cutting length is how
  far down it cuts, 20 mm as shipped. A part whose deepest cut is past that is refused,
  saying both depths. The tool's allowance is kept for its diameter, so another tool is
  calibrated again. A part drawn for a tool
  of its own, as a small badge is, is refused where another is fitted, saying which
  to fit or what to draw it for.
- **No trim router fitted**: the router is drawn without one, Toolpath is greyed in
  its Cut window and refused by the server, each saying so.
- **No touch plate**: Probe Z to plate is greyed. **No bed probe**: a printer's Probe
  bed is greyed.

A board swapped for another kind of board is not kept by the page yet. Its slot names
the piece and the part it is built from.

Any piece built from a part keeps numbers of its own the same way: a coupon cut wider, a
pedal made longer. The printer has one more number: the plate a slice is laid on is
kept with **Here** in Bed › Fixes ([docs/bed-shims.md](bed-shims.md)).

### The rotary axis

The maker sells a 4th axis for this router, its rotary module
([`parts/anolex_rotary_module`](../parts/anolex_rotary_module/README.md)). It is a
four-jaw chuck on a 50:1 harmonic reducer, with a tailstock, on a 410 × 125 mm plate. The
plate is bolted across the table, so the line it turns about runs along X, 60 mm over
the table. Its cable goes into the control box's A-Motor socket, and the controller turns
it as **A**, in degrees: at `$103=444.444` steps a degree, 50:1 of a 200-step motor at 16
microsteps. It has no switch and no home, and it turns without end. The maker's sample job
ends at A 89010°. Its figures are its manual's, read from the maker's own folder and kept
as a profile (`parts/anolex_rotary_module/manual.json`); the kit's wrapper
(`apothecary/projects/parts/anolex_rotary_module.py`) holds those the code reads. None has
been checked at the machine.

It is among what the router is fitted with: the slot **rotary**, `with_rotary` in
Parameters, off as the router is shipped. Fitted, it is kept with where it is bolted:
`rotary_x`, where its chuck's jaws stand along X, and `rotary_y`, where its axis stands
along Y, both in work coordinates. The router draws it on its table, riding Y with it. A
rotary whose chuck or axis stands past the working area is refused, in the part's words.
The Switch window fits it and takes it off in one act, alone or as the *Rotary* and
*Flat table* setups ([switching.md](switching.md)).
It is fitted in **Upgrade a machine**, which is the journey for a machine that changed.
Its **Numbers** stage has `with_rotary` and where the rotary stands typed in Parameters,
and **Keep** keeps them. Its **Axis** stage, the fifth, is in every upgrade and says to
go on where no axis changed. Where the rotary is what changed, it opens the router's
Machine: plug the rotary into A-Motor, arm, press **Set for the rotary**, turn A 90° and
watch the chuck turn a quarter, then put the bit's tip on the tailstock centre's point
and zero X, Y, Z and A there, as the kit's manual does.

**Its turn, as the controller says it.** A status report names no axis. It carries as
many numbers as the build has axes, in Grbl_ESP32's order, X, Y, Z, A, B, C. The bench's
controller says four whether or not a rotary is plugged in. Each is kept by its letter
(`grbl.AXES`): the position, the work position and the offset carry `a`, in degrees,
and the work position is the machine's less the offset on every axis both say. The
Machine window says A beside X, Y and Z where the rotary is fitted, `A89010.0°`. Where
none is fitted it says nothing of it. The tool's place in the working volume, the table
map and the toolpath preview count X, Y and Z only, the axes measured in millimetres.

**Turned by hand, zeroed, and the controller set for it.** Three lines turn the rotary or
set the controller for it, and each goes as every line that moves the machine does: with
the latch armed, no job holding the port, within its bounds. Each also needs the machine
the board is pinned to to have its rotary fitted, as its site keeps it: a board pinned to
no machine, or to one with none fitted, is refused, saying so, before anything is sent.
The check is the server's, asked in any dialect and of a port nothing has identified yet
(`devices.check_rotary`, which asks what `api.py` registers on `FITTED_ON_PORT`).

- **A turn**, `$J=G91 G21 A<degrees> F<degrees a minute>`, the jog the pad and the deck
  send (`POST /firmware/printers/jog` with `axis` `A`): at most a turn, 360°, and no
  faster than the kit's rate, 3000° a minute. A turn rides no move of X, Y or Z, and
  no `G0` or `G1` typed turns A: a file does, which is checked as a file is.
- **A zero**, `G10 L20 P1 A0`, as X, Y and Z are zeroed, alone or with them.
- **The controller set for it**, `ROTARY-SETTINGS`. It writes `$103=444.444`,
  `$113=3000.000` and `$123=200.000`, the kit's manual's figures as the kit's wrapper
  holds them, and no other line; never a figure a caller sends. It goes only while the
  controller says `Idle`, then reads `$$` back and holds each to what was written: a
  controller that keeps another figure is said to, and the act is not taken as done.
  `grbl.rotary_set` says whether settings as read are the kit's. This is the one settings
  write apothecary makes. Every other setting is typed at a GRBL terminal.

A typed `$103=…`, a setting after the act's name, a second line folded into one, a turn
to a place rather than by a distance, and a zero that is not here are each refused
(`tests/test_firmware_rotary.py`).

**On the page.** Armed, a router with its rotary fitted has a **Rotary** group on its
pad. It is not there where none is fitted. **turn** chooses how far and which way a turn
goes, −90° to +90°, and **Turn A** turns it at the pad's F, held to 3000° a minute.
**A zero here** zeroes it. **Set for the rotary** writes the controller's three settings,
and the line beside it says whether the controller is set for the rotary as last read
(`rotary` on a poll, `grbl.rotary_set`): *not set for it: $103 reads 100, the kit's
444.444*, then *the controller is set for it*. On the ring, the router's Control › Jog
has **A**, which turns it by the turn the pad has chosen, and Control › Zero has
**A here** and **Set rotary**. Where no rotary is fitted, each is greyed and says so: the
rotary slot's `needs` is `turn`.
The Stream Deck's fourth knob is the router's A on Jog, and turns it where it is fitted
([docs/stream-deck.md](stream-deck.md)).

**Toolpaths for it.** apothecary's own CAM writes rotary work from round stock, indexed
(flats, a part's cuts on faces), wrapped (rings, a helix, a part's outlines, a word) and
turned (a profile),
from the Cut window's rotary row or a part's own rotary cuts:
[docs/cam.md](cam.md#on-the-rotary). The rotary coupon is its first piece.

**A file that turns it.** A kept file with an A word in any line's command turns the
rotary (`grbl.file_turns`; a comment that names A turns nothing). It is kept for a router as
any file is, and is started, and ▶ Cut offered, only where the site says the machine has
its rotary fitted (`can.turns_unfitted`, as `devices.check_rotary` asks). A turn in a file
is not held to a turn: the maker's own sample turns A to 89010°. The preview draws it
wrapped onto the stock ([docs/toolpath-preview.md](toolpath-preview.md#a-file-that-turns-the-rotary)).

## The controller and its dialect

The 4060-Evo Ultra 2's controller is an ESP32 running Grbl_ESP32, which reports as `Grbl
1.3a`. It is reached over USB. Its own web page reaches it over WiFi too, which
Apothecary does not use: nothing leaves this machine.

The controller speaks GRBL's dialect of G-code. grbl 1.1 on an Arduino, FluidNC and
grblHAL speak it too, and every sender (UGS, Candle, bCNC, LightBurn) understands it: a
line out, `ok` or `error:N` back, and a few single characters the controller acts on at
once, outside the line queue. `apothecary/firmware/grbl.py` is that dialect. It shares
`gcode.py`'s held link, comms log, control latch and registry of links with the
printer's, so a router's port is opened, kept and released exactly as a printer's is.

| | A printer (Marlin, `gcode.py`) | The router (GRBL, `grbl.py`) |
|---|---|---|
| Identified by | `M115` | `$I`; a GRBL controller answers `M115` with `error:20`, so Marlin's is tried first and GRBL's when nothing Marlin answers; a board answering neither is refused with both objections |
| Polled by | `M105`, `M114`, `M27`, `M119`, `M31` | the realtime `?` (a status report, no `ok`) and `$G` (the modal words) |
| Its state | `idle`, `printing`, `offline` | the controller's own word (`Idle`, `Run`, `Jog`, `Home`, `Hold:0`, `Door`, `Alarm`), folded to `idle`, `running`, `hold`, `alarm`, `offline` |
| What a poll carries | temperatures, position, endstops, filament, SD progress | machine and work position and the offset between them, the spindle's speed and whether it is on, the feed, the input pins on (limits, probe, door, hold), the alarm's number, the overrides |
| Typed while armed | heaters, fan, homing, bounded jogs, SD pause/resume/abort, the bed | homing (`$H`), unlock (`$X`), jogs (`$J=`), bounded moves, the spindle on at a speed (`M3 S`) and off, work zero here (`G10 L20 P1`), a probe down (`G38.2`), a move in machine coordinates (`G53 G0`: the tool to the top of Z, a table map's points), and the realtime `HOLD`, `RESUME`, `JOG-CANCEL` |
| The bounds | hotend 300 °C, bed 130 °C, a move 300 mm, feed 12000 | a move 600 mm, feed 4000 mm/min (the maker's figure for X and Y), the spindle 24000 rpm, a probe 80 mm deep at 500 mm/min at most |
| The stop | `M112`, always accepted | `RESET`, the soft reset (`0x18`), always accepted: everything halts, the queue empties, the spindle is off, and a reset in motion leaves the controller in alarm until unlocked or homed |
| Report-only queries | `M503`, `M119`, `M20`, `M420 V` ... | `$$` (settings), `$#` (offsets, the probe's last touch), `$G`, `$I`, `$N`, `?` |
| A bed reading | Read mesh, Probe bed; the mesh as a heatmap, and as a relief over the bed in the world | a table map: Probe table probes a grid inside the working area down to the touch plate (`G38.2`); the touches are kept, listed and drawn as a printer's reading is; Read mesh is refused for a GRBL board ([firmware.md](firmware.md#bed-leveling)) |
| A streamed job | a print, from the slicer's G-code | a cut, from a CAM post's `.nc`, `.ngc`, `.gcode` or `.tap`, refused for a `$` line, a tool change (`M6`), a stop (`M0`, `M1`), a spindle over the cap, a code GRBL does not take (a printer's `M117`, `G29`), or a dwell over a minute (`G4 P` is seconds to GRBL, milliseconds to Marlin); kept for a router, and sent to nothing else; a pause holds the controller (`!`) so it stops where it is, a cancel holds and resets; a line is answered when queued, so the host counts the planner's room from the status report (`Bf:`) and never blocks the port on a full one, and the cut is done when the controller is idle again after its last line (`finishing`) |
| Its job's word | `print`, the node `printing` | `cut`, the node `running` (`apothecary/jobs.py`) |

**Machine coordinates** on a Grbl machine count from the switches it homes to, axis by
axis:

- An axis that homes toward its maximum counts down from that switch. It is at `mpos +
  travel` in the working volume. The AnoleX's Y and Z are of this kind.
- An axis that homes toward its minimum (its bit of `$23` set) counts up from that
  switch, and is where it says it is. The AnoleX's X is of this kind: homed, it reads X
  0.9.

**What a poll carries of the tool's place:**

| Field | What it is |
|---|---|
| the machine position | as the controller counts it |
| the work position | as the work zero gives it |
| `tool_position` | the tool in the working volume, each axis counted up from its low end, worked out from the controller's own `$23` and `$130` to `$132` (`grbl.in_volume`) |
| `work_origin` | the work zero in the same volume |
| `travel` | the volume |

The world and the Machine place the tool, and a file's zero, by those. The polls mean
the table only once the machine has been homed. Before that the controller counts from
wherever it stood at power on.

**The table carries Y** (the part's `bed_moves_y`, as the Ender's bed does). The tool's
mark stands still along Y, and the working volume, the table map and a file's path ride
under it ([viewer.md](viewer.md#a-machines-frame)).

**The world draws the router, and the printer, as its pieces**, as the part's
`kinematics` says: what stands still, and each of what moves. Those are the AnoleX's
table, X carriage and Z slide, and the Ender's bed, X gantry and hotend carriage. Each
piece is rendered once at the part's own axes (`POST /parts/{ref}/stl/generate` with its
`piece`). As the tool's mark tweens toward each poll, each piece is moved with it by how
far its axes stand from the part's, within the part's range. So the machine moves as the
real one does, a poll behind it.

Until a poll carries `tool_position` no tool is drawn, and the working volume is the
controller's `travel` once it has said it.

**The same routes serve both machines**: `POST /firmware/devices/identify`, `GET
/firmware/printers/status`, `/printers/control`, `/printers/command`, `/printers/query`
and `/printers/queries?port=` (the dialect's list), `/printers/prints` and
`/printers/print`. The `printers` in their paths is the G-code machine seam's, which a
router is in.

A poll is kept in the evidence log as a printer's is
(`apothecary/evidence/printers.py`). The router's state, the controller's word, both
positions, the spindle and the pins are kept as observations of `garage:cnc_router` and
its `#spindle:main`, by `router poll: ?, $G`.

`apothecary firmware printer PORT` identifies a router and polls it once. It says the
controller's word, the spindle and the work position. `--query '$G'` and the other GRBL
queries work there.

**Which dialect a port is driven in is what the board on it answered as.** A port's name
moves between boards, so the router can come up on the port the printer held yesterday.
The printer's record does not count for it
([docs/firmware.md](firmware.md#a-record-is-one-boards-not-its-ports)), so the router is
a board nothing has identified. A line either dialect has is taken, `--query '$I'`
reaches it, and it is asked what it is before a control line or a stop goes.

Its stop is then its own. A stop asked in either word goes as `RESET`. So a printer's
`M112`, which a GRBL controller answers `error:20` and goes on cutting, is never what
reaches it. The same holds the other way round: a printer on a port the router held is
sent `M112` for a `RESET`.

### A home is proved first

A home drives an axis at the seek rate (`$25`) until its limit switch closes, for up to
one and a half times its travel. Nothing else stops it. It goes toward the table if the
axis is wired the other way round, and into its end stop if the switch says nothing.

So `$H`, `$HX`, `$HY` and `$HZ` are sent only for axes the open port has shown two
things of (`grbl.check_home`), whoever asks: the pad, the ring, the deck, or Probe
table's own home.

- **Its switch**, reported on and then off again in the status report's pins. Press the
  switch by hand for two seconds while the Machine polls, and let go. With hard limits
  on (`$21=1`) that puts the controller in alarm (`ALARM:1`), which Unlock or the home
  clears.
- **Which way it goes.** Jog the axis a millimetre the way the controller says it homes
  (`$23`), and watch the tool. For Z that is the way it must rise.

A home that is not proved is refused before the port, in words: which way the axis will
seek, how fast and how far at most, from the controller's own settings, and which of the
two is missing. What a port showed is kept while it is open and gone when it is opened
again, a replug or the controller's power included. The simulated router has no switch
for a hand to press, and its homes are held to none of this.

### A cut needs the tool placed

After its power is cycled, a controller reports its machine position as zero wherever
the tool stands, and the work zero it kept is an offset from that. A cut's coordinates
are only as true as the last home, or the last work zero set here.

So a cut is refused (`grbl.not_placed`) until each axis has, on the open port, been
homed (`$H`, or its own `$HX`, `$HY`, `$HZ`) or given a work zero (`G10 L20 P1`, or the
touch plate's Z).

What a port showed is gone:

- when the port is opened again;
- at a banner nothing here asked for (the controller's power cycled, its button
  pressed);
- at a reset in motion (`ALARM:3`, the controller's own word that its position may be
  lost).

A reset this server sent to a controller standing still keeps it. While an axis is not
placed, the poll's `todo` says which and since when, and the Machine's Needs you card
shows it. The simulated router is held to none of this.

### What a cut leaves

- **Done.** A cut is done when its controller is idle again after its last line. A cut
  that is done sends `M5`, so a file that never says it does not leave the spindle
  turning.
- **Failed.** A cut whose controller ends in alarm, or is still running when a move's
  time has run out, failed. It is held and reset as a cancelled cut is.
- **Paused.** A pause that lands while a line waits for room in the planner keeps that
  line. Resumed, the cut sends it and then the rest. Room that never comes within a
  move's time fails the cut, and no line is left out. A hold or a resume typed at a cut
  is the cut's own pause and resume.
- **Restarted.** A controller that restarts under a cut is known by its banner, and the
  cut fails there.
- **A table map can be stopped.** The stop, or the server stopping, holds and resets the
  router under it, and no further point is probed.

### What the state asks of a person

What stops the work is in the machine's state, for the page, the deck and a program
alike, and not only in a line of the log. A poll (`GET /firmware/printers/status`)
carries:

| Field | What it says |
|---|---|
| `refused` | the last control line the port refused or its board objected to, with why and when, until a line goes. A printer's poll carries it too |
| `todo` | what must be done before the machine moves again. A controller in alarm takes no jog until Unlock (`$X`) or a home |
| `homing` | for each axis, which way a home will seek, how fast and how far, and whether its switch has been seen and the axis jogged that way |

The Machine shows `refused` and `todo` in a **Needs you** card, which is there only
while there is something. It shows `homing` beside the Home buttons, each axis with what
to do first. A Home not yet proved is greyed, with the controller's own figures for it
in its tip (`can`, docs/firmware.md). So is a jog while the controller is in alarm.

### The plate's thickness

The touch plate is a puck the bit comes down on. The touch is called the plate's
thickness, so that Z 0 is the stock's top under it. The thickness is measured by hand:
the maker's nominal figure is 19 mm, and its manual's own example measures 19.08
([manual.json](../parts/anolex_4060_evo_ultra_2/manual.json), the Z probe). It is kept
for the machine's board (`GET` and `PUT /firmware/printers/plate`), and is the nominal
until one is kept. The pad's **plate** field holds it.

**Probe Z to plate** is one control line, `PROBE-PLATE Z<thickness> D<depth> F<feed>`.
It is bounded as a probe is, and by a plate of 50 mm at most.

1. The bit comes down the depth at most, until it touches.
2. The touch is written to the work zero as the plate's thickness (`G10 L20 P1
   Z<thickness>`).
3. The bit lifts 5 mm.

The manual's sender sets the touch with `G92`, which a soft reset forgets. A stop here
is a soft reset, so the zero is written where **Z zero here** writes it, and a stop does
not take it. A probe that touches nothing sets nothing and says so, with the controller
in alarm as after any probe that finds nothing.

The pad's *How to zero Z with the touch plate* is the manual's procedure with one step
added. The clip is touched to the plate by hand first, to see **Pins on** show the probe
before the bit is trusted to stop on it.

## Simulated

`APOTHECARY_SERIAL_ENGINE=simulated` answers every port as the simulated Ender. The
ports `APOTHECARY_SIMULATED_ROUTER` names (comma-separated) answer as the simulated
router instead, a pretend Grbl_ESP32 (`grbl.SimulatedRouter`). The simulated router:

- homes, unlocks, jogs and moves;
- queues its moves and dwells fifteen deep, as Grbl's planner holds them. A line is
  answered `ok` once queued, and the queue runs in its own time. Each move takes the
  time its distance and feed say (`APOTHECARY_SIMULATED_SPEED` scales it, `0` skips it).
  A line that finds the queue full waits for room;
- holds and resumes, runs its spindle, and takes a work zero;
- probes a plate 20 mm under the tool;
- answers `$I`, `$$`, `$#`, `$G` and `?`;
- goes into alarm on a reset in motion or a move past its travel;
- has a fourth axis, A, as the bench's build does: a rotary in degrees, with no switch
  and no travel, which a home leaves where it stands. Its `$103` and `$113` are not set
  for the maker's rotary until they are written (`$113` at 1000, as the kit's manual
  says it is shipped).

It starts idle with the tool over the middle of the table, as the part draws it.
`APOTHECARY_SIMULATED_ROUTER_STATE=alarm` starts it as a real one powers up with homing
enabled, in alarm until homed.

`tests/test_firmware_grbl.py` holds the dialect against it. The test says that the
simulated router's replies follow grbl 1.1's interface and Grbl_ESP32's report code
rather than a recording of the garage's router.

## In the page

A board identified as a router has a router's Machine. It has the same window and head
as a printer's: how often it polls, ⟳ Poll (`?` and `$G`), Reconnect, `$I`, Reboot,
Release, ⚙ Control and ⏹ E-STOP, which is the soft reset.

**Status** has the router's own cards: the state and the controller's word, the tool in
the work zero and in machine coordinates, the spindle, the feed and the overrides, and
the input pins on.

**The control pad**, armed, holds:

| Group | Controls |
|---|---|
| Motion | the jog pad (`$J=` at the feed set), Home `$H`, Home X, Y and Z (`$HX`, `$HY`, `$HZ`), Unlock `$X`, Top of Z, Go to zero, Stop jog |
| Spindle | On at a speed, Off |
| Zero and probe | XYZ zero here, Z zero here, Probe Z down a depth |
| Cut | Resume, Hold, Abort |

**Table map** is where a printer's Bed level is. Probe table, armed, takes the map with
the probe's lead clipped to the table, and the card says how many points are done. The
window shows the map kept as a printer's reading is shown, with where the grid lies and
each map in its history. The world lays the map shown over the table
([firmware.md](firmware.md#bed-leveling)).

**Cut**, *Cut from here*, is a printer's Print with a router's words, in the loop's
order:

1. What it makes, and its Toolpath ([docs/cam.md](cam.md)) where a printer has Slice.
2. The file, kept and checked, or a CAM post's.
3. ▶ Cut, Pause (a hold), Resume, Cancel (a hold and a reset).
4. The cut's progress with the operation it is in, what the file holds, and the router's
   jobs.

Each control is there once what it needs holds: Toolpath once a part is chosen, ▶ Cut
once a file is, Hold and Abort while a cut runs, Resume while it is held ([walkthrough
page 24](../walkthrough/24-a-cut-from-the-card.md) pictures each).

**The Cut window measures nothing.** A toolpath that names what to measure says so as it
is written. The 😮 of `parts/router_emoji`, cut to calibrate the router, is one. The
piece it cut is measured in its part's cabinet, Part › Feedback, which opens on it at
the cut's end. **measured** takes what the piece measures, and Keep keeps the tool's
allowance it makes for the router's next toolpaths
([docs/cam.md](cam.md#measured-by-hand-fed-back); [walkthrough page
56](../walkthrough/56-a-router-calibrated-by-a-face.md) pictures it).

**GRBL's own words.** A line the controller refuses (`error:15`) or an alarm it raises
(`ALARM:3`) is said in GRBL's words beside the line in the log, in the refusal the
status line carries, in the reason a job that stopped gives, and in the state card. A
cut that would leave the travel stops where it would, as `ALARM:2`, so the tool is
zeroed with the cut's depth under it.

**The ring's Control** on a router is its own (`menu.router_control_options`): Home
(All, X, Y, Z), Unlock, Jog (with Stop jog), Spindle, Zero (with Probe Z), Cut, Stop,
Arm.

**In the world.** The router's badge in the world and its row on Site's tree say 🪚 and
its state, its spindle while it turns and the cut's progress. Its hour in the Workspace
charts the spindle. Its marks stand on the table: the working area, the table and the
tool, placed from the controller's machine coordinates and the working area.

`apothecary serve --simulated` pins the router's controller to the simulated router on
`/dev/ttyFAKE3`, beside the printer's pin. `tests/e2e/test_router_ui.py` walks the
Machine against it.

## Not built

- **The rotary, at the machine.** Every figure of the kit is its manual's, and nothing of
  it has turned the real rotary: the steps per degree, the direction +A turns, the axis's
  height and where the chuck stands are checked in [the bench
  checklist](../governance/qm/project/bench-checklist.md#the-rotary-axis).
- **The rotary in the world.** The rotary is drawn on the table where it is bolted, and rides
  Y with it. Its chuck does not turn with A: a machine's pieces move by translation only
  (`moveKinematic`), and a piece that turns needs an axis and a pivot in the part's
  kinematics.
- **More axes, and other rotaries.** A status's fourth number is read as A, and any after it
  as B and C (`grbl.AXES`), but only A is shown, turned, zeroed or set, and only for the
  AnoleX kit, whose figures the code reads from its wrapper. Another rotary, or a B or C, is
  a part of its own with its figures, a slot naming its letter, and the guards asking for
  the letter rather than A alone.
- **A rotary that replaces Y.** The kit plugs into its own socket here. A rotary on a Y
  socket, turning as Y, would need every place that reads Y as millimetres to know.
- **A turned profile, at the machine.** The CAM writes one ([cam.md](cam.md#on-the-rotary)),
  and nothing has cut it. What the controller does with a line that moves X, Z and A
  together is checked at the bench.
- **X zero here.** The pad zeroes XYZ, Z or A; the kit's manual zeroes X alone once
  the bar is in.

- **The bench, past the first answer.** The real controller identifies itself as `Grbl
  1.3a · Grbl_ESP32` at 115200 baud, `Idle`, behind a CH340 bridge (`0x1A86:0x7523`)
  with no USB serial number. So its pin is kept under the bridge's make,
  `usb:1a86:7523`, and follows it from port to port. What `$I` and `$$` hold, whether
  opening the port resets it and which way it homes are confirmed in section I of [the
  bench checklist](../governance/qm/project/bench-checklist.md#i-the-router-the-anolex-4060-evo-ultra-2). The
  first replies are kept as the Ender's are
  (`governance/qm/project/validation/2026-09-20-ender-bench.md`).
- **Single-axis homing on the real controller.** `$HX`, `$HY` and `$HZ` are Grbl 1.1's.
  The allowlist takes them, the pad sends them, and the simulated router homes only the
  axis named. Whether this Grbl_ESP32 build takes them is confirmed in section I of [the
  bench checklist](../governance/qm/project/bench-checklist.md#i-the-router-the-anolex-4060-evo-ultra-2).
- **A toolpath from geometry.** The toolpath is written from the cuts a part declares
  ([docs/cam.md](cam.md)), not from a mesh. A file a CAM post wrote (Easel, Carbide
  Create, Fusion) is kept and streamed as it is.
- **WiFi.** The controller's own web page (ESP3D) and its SD card are not used. The seam
  is serial, and nothing leaves this machine.
