# The slicer

The slicer turns a part, or a piece made from a picture, into G-code for the pinned
printer. The G-code is kept where the Print card keeps a file, so Print follows Slice.
A slice runs from the server, the command line and the page. Slicing writes files only:
nothing here opens a serial port or sends anything to a printer.

## Installing it

```bash
uv run apothecary slicer install     # the pinned OrcaSlicer, into the tools dir
uv run apothecary slicer status      # each slicer: what it slices, where it is, its version
```

`apothecary slicer install` fetches the release pinned in
`apothecary/slicer/orcaslicer_installer.py` from OrcaSlicer's GitHub releases and
nowhere else. OrcaSlicer publishes no checksum file, so the download is checked, before
it is opened, against the SHA-256 GitHub publishes for the asset. That digest must be
the one pinned beside the version.

| This machine | What an install is |
|---|---|
| Linux x86_64, arm64 | The release's AppImage, run as it is; its `resources/profiles` extracted beside it, since OrcaSlicer's own profiles are read at each slice. Where there is no FUSE the image is extracted whole and `squashfs-root/AppRun` runs. |
| macOS, Intel or Apple Silicon | `OrcaSlicer.app` copied out of the universal disk image, attached read-only and detached whatever happened |
| Windows x64, arm64 | The machine's portable zip, unpacked: `orca-slicer.exe` with its `resources` beside it |
| Anything else | Refused, saying what is published |

An install goes under `~/.apothecary/tools/orcaslicer/<version>/` (or
`$APOTHECARY_TOOLS_DIR`) with `install.json` saying what it is, and `current` names the
release in use. The program a slice runs is the first of:

1. `APOTHECARY_ORCASLICER`, when it is set (`none` means none)
2. that install
3. `orca-slicer` on `PATH`

A release other than the pinned one is used, and `slicer status` says so.

A program's version is what its `--help` names first. On Windows `orca-slicer.exe` is a
GUI-subsystem program, the only launcher the release ships, and may print nothing
through a pipe. One that runs and prints nothing is known by its version resource's
`ProductVersion` or `FileVersion`. OrcaSlicer 2.4.2 leaves both empty, and its fixed
version numbers say 2.0.0.0. So for the release `slicer install` put in place, the
version is the pinned asset's, which its digest vouched for. `install.json` records how
it was known (`identified_by`).

**The pin moves by hand.** The version and the digests move together, in a commit that
re-runs a real install and a real slice. Its body says what they did, and the hosts the
install reached.

## The printer's profile, kept with its part

`parts/ender3/slicer.json` is printer_1's. It names:

- the slicer a slice uses
- the OrcaSlicer profiles it starts from: Creality's Ender-3 0.4 nozzle machine, its
  0.20 mm Standard process and Creality Generic PLA. They are read from the installed
  release at each slice and flattened along their `inherits` chains. None of
  OrcaSlicer's profile files is copied here.
- the values the printer holds over them, each with its source
- what the bench measured, each with how a slice uses it:

| Measured | Source | Used |
|---|---|---|
| Firmware: Marlin TH3D UFW 2.94a | [the bench](../governance/qm/project/validation/2026-09-20-ender-bench.md), M115 | `gcode_flavor` marlin |
| Build volume 220 x 220 x 250 mm | Creality's figure (the part's `BUILD`) and the bench's pin of printer_1 | `printable_area`, `printable_height`; once its plate's two corners are kept with Here, the rectangle between them is the `printable_area` its slices take, origin measured ([bed-shims.md](bed-shims.md#where-the-screws-are)) |
| Probe offset X-44 Y-10 Z-3.15 | the bench, M851 | Held, nothing applied: the firmware applies it when G28 homes Z with the probe; the profile's `z_offset` is 0, and the [first-layer offset](#a-printers-first-layer-offset) kept for the printer stands in its place |
| The stored mesh, leveling off | the bench, M420 V | Held, nothing applied: the start is `home` alone |
| A bound on a probe's range: 0.3 mm | [the machine-setup record](../governance/qm/project/validation/2026-11-07-machine-setup.md#recommendations) of 2026-11-07, the Ender's first recommendation: after tramming, Probe bed is expected to find a range under it | The `stored-mesh` piece: the board's newest reading must be a probe under it |

## What a slice is composed from

The start of a print is composed from pieces (`apothecary/slicer/compose.py`). Each
says what it does, and `slicer status` and `GET /slicer/status` list them. A **stub**
exists, says what it will do, and is not chosen: a profile naming one is refused before
anything is built. The printer's profile names its pieces under `start` and `filament`,
each with its source.

| Kind | Piece | What it does | |
|---|---|---|---|
| start | `home` | The printer's own start, as its OrcaSlicer profile has it: heat, home every axis (G28), prime the nozzle; no levelling | printer_1's |
| start | `stored-mesh` | After the last G28, turn on the stored bed mesh (M420 S1), and have the board say it and the probe's offset (M420 V, M851), which the print keeps; refused unless the newest bed reading of the printer's board is a probe whose range is under the profile's bound | built; named in the profile |
| start | `probe-each-print` | After the last G28 and the wait for the bed, probe the bed before each print (G29 V3, saying each point), turn levelling on (M420 S1) and have the board say the mesh and the probe's offset (M420 V, M851), which the print keeps. The nozzle stands by until the probe is done, and the head goes back where the start had it ([below](#a-probe-before-the-nozzle-is-hot)); refused without the probe whose offset the profile holds | built; named in the profile |
| start | `first-layer-offset` | The nozzle raised or lowered by the [first-layer offset](#a-printers-first-layer-offset) kept for the printer in its Print window: OrcaSlicer's `z_offset`, added to every Z the slicer writes; 0 until one is kept. Writes nothing into the start | printer_1's |
| start | `parking` | The head parked clear of the part for a camera over the bed, every so many layers and at the end, as [kept for the printer](#a-printer-parked-for-the-camera) in its Print window | printer_1's |
| filament | `printer` | The printer's one filament, named in its profile | built |
| filament | `choose` | The filament loaded on the printer, chosen among OrcaSlicer's profiles of its vendor that fit its machine (`GET /slicer/filaments`, the Print window's filament row); the profile's own until one is loaded | printer_1's |
| declared | `word-print-settings` | A word declares print settings for the pieces made as it, in the shape a part declares them | stub |

**Levelling is named, never assumed.** printer_1's start stays `home`. Name
`stored-mesh` or `probe-each-print` (one, not both) after it in the profile's
`start.modules`, after the bench's levelling boxes.

Each levelling line follows the last `G28`, which turns levelling off in Marlin unless
the firmware restores it. A probe also follows the wait for the bed (`M190`) when one
follows that `G28`, so the bed is probed at the temperature it prints at.

`stored-mesh` is refused, before anything is read or built, unless the newest bed
reading of the printer's board is a probe whose range is under the profile's
`measured.mesh_range_bound`. The reading is the Machine's Bed level card,
`GET /firmware/printers/leveling?port=`. A read of what the board stores (`M420 V`) is
refused as one. The board is the one on the port a slice names, else the one pinned
under the site's printer and plugged in. A slice that names neither a port nor a site
has no board, and the piece says so. The host cannot see whether a probed mesh was
stored: Marlin keeps a probe in RAM until it is stored from the printer's screen. So
storing it is the bench's box, and the piece trusts the newest probe.

**One slice may level otherwise than its profile names.** Two rows of the Print window
go with the slice (`POST /slicer/slice`):

| Row | Its choices | Sent as | What the slice does |
|---|---|---|---|
| **levelling** | the part's own (what it declares, else its profile's start), probe first, or home only | `levelling` | The start is composed with that piece in place of the profile's levelling (`compose.levelled`). Each piece's precondition is checked as it is when the profile names it, before a task starts. The profile is not changed: the slice's `start` setting says the slice asked |
| **adhesion** | the part's own, a 5 mm brim, a raft of 3 layers, or neither | `adhesion` | It is set over what the part declares (`profiles.ADHESIONS`, `Declared.adhered`). Each value's source says the slice asked |

The ring's Print › Next slice › Levelling and Adhesion step the two rows. Each row's
first choice says what it comes to for the part under *makes* on this printer
(`GET /slicer/first-layer`):

- *the part's own: probe first* where the part declares it
- *the printer's: home only* where the profile's start names no levelling
- *the printer's own* adhesion where the part declares neither brim nor raft

Fixes' Make these chooses probe first ([bed-shims.md](bed-shims.md#in-the-page)). The
rows' choices are said in one set of words
(`apothecary/static/first_layer.js`). Part › Feedback's tries on a print that stopped
and its drawer's made row say them too
([cabinet.md](cabinet.md#a-print-that-stopped)).

## The nozzle fitted

A printer's part names its nozzle among what it is fitted with, its bore and what it is
made of ([cnc.md](cnc.md#the-machines-size-and-changing-it)). A printer standing in a
site keeps the one fitted to it as it keeps any of its numbers. The profile names
OrcaSlicer's machine for one bore, and OrcaSlicer ships that machine once for each bore
it knows: the same name with another figure, each naming the process that goes with it.

A slice follows the nozzle fitted (`apothecary/slicer/nozzle.py`):

- **The profile's own bore.** The profile is taken as it is. printer_1 with its 0.4
  slices as it always has.
- **Another bore.** The slice takes the machine of that name for that bore and that
  machine's own process, read from the installed release. Its *machine profile* and
  *process profile* settings say so: *for the 0.6 mm nozzle fitted to garage's
  printer_1*. Line widths and layer heights are that machine's, and the filaments
  offered in the Print window are the ones made for it.
- **A bore the release has no machine for** is refused, naming the bores it has.

A part that declares a nozzle is sliced only where that is the bore fitted, and is
refused otherwise, naming both. Most parts here declare 0.4 mm.

A part made to show what a nozzle lays follows the nozzle instead
(`BasePart.for_nozzle`). `first_layer_square` and `first_layer_ladder` do: a
first-layer offset is kept for each bore, so each is sliced on any. It declares the bore
fitted to its printer, and it is as thick as the first layer that printer's slicer lays
with that bore. The ladder's strips are stepped down from that layer as they are from
any. Its slice says so: *part first_layer_square, drawn for the 0.6 mm nozzle fitted*.
`nozzle.first_layer` reads that first layer from the process a slice takes: its height
and its line's width. In OrcaSlicer 2.4.2 the Ender-3's first layer is 0.2 mm for every
bore, with a line 0.22, 0.42, 0.63 or 0.82 mm wide.

`GET /slicer/nozzle?site=&printer=` says the nozzle fitted, the bore the profile is
for, the machine and process a slice takes, the bores the installed slicer has, and why
not where a slice would be refused.

## A printer's extrusion check

A slice asks the extruder for lengths of filament. Whether the printer feeds them is the
printer's: its board's steps for a millimetre, its gear's grip, a nozzle part blocked.
A first layer of thin, separate lines can be a nozzle standing high or a printer feeding
short. The check tells the two apart before a part is printed
(`apothecary/slicer/extrusion_check.py`). It is two things, in the Print window's
**extrusion** row:

The extrusion row and the first layer row are the printer's, so both stand in the Print
window with no part named under *makes*.

- **The feed.** Mark the filament 120 mm above where it enters the extruder. **Extrude
  100 mm** feeds that length through the hot nozzle in ten slow moves (`G1 E10 F100`).
  Measure what is left to the mark, type it under *mm left* and **Keep**. 20 mm left is
  all that was asked. Within 3 % the printer feeds what it is asked. Past that the row
  says how far short or over, that every slice lays that much too little or too much,
  and what to look at.
- **The return.** **Retract and return** draws the filament back 4 mm and returns it,
  five times at a slice's own speeds, then feeds 10 mm slowly. The server sends it as one
  act, relative extrusion said first ([firmware.md](firmware.md)). **Came at once** or
  **Hesitated** keeps what the nozzle showed.

Both buttons are refused where control is not armed, where a job is running, and where
the nozzle is under 180 °C, each saying which. What is kept is what a person measured
and saw, for the printer, with every check kept before (`extrusion/<site>/<printer>.json`
in the state folder). Nothing is worked out into a setting: a printer that feeds short
is put right at the printer.

Where a printer's extrusion is not checked, or no first-layer offset is kept for it,
the Print window says so over ▶ Print, in a line with a link to the journey that does
it: *Feed a printer*, then *Place a nozzle* ([the tour](tour.md)). It is a word and no
refusal.

| Route | |
|---|---|
| `GET /slicer/extrusion?site=&printer=` | The check as kept, what it says, and the lines each button sends |
| `POST /slicer/extrusion` | `{site, printer, left, retraction, note}`: what is left to the mark, in mm, and `steady` or `hesitates`; either alone keeps the other as it was |

## A printer's first-layer offset

The first-layer offset is how far a printer's nozzle stands on the first layer from
where its probe puts it (`apothecary/slicer/first_layer_offset.py`). It is kept for the
printer with the nozzle fitted to it, and every later slice for it takes it as
OrcaSlicer's `z_offset`, added to every Z the slicer writes. Negative lowers the nozzle and positive raises it. It is
taken where the printer's profile names the start piece `first-layer-offset`, as
printer_1's does, and it is 0 until one is kept.

Another nozzle stands at another height and lays another line, so each bore has an
offset of its own ([the nozzle fitted](#the-nozzle-fitted)). A printer whose nozzle is
changed takes the offset kept for the bore now fitted, 0 until one is kept, and a slice
says whose is missing. The first nozzle fitted again has its offset still.

The probe's own offset (`M851`) is the board's, applied when `G28` homes Z with the
probe. The first-layer offset stands on top of it, and is never written to the board.
The start's own lines, its prime among them, are the profile's and are not moved, but
for the two a probe moves (below).

### The feed rate and the flow as the file has them

Every composed start begins with `M220 S100` and `M221 S100`. Marlin keeps both
percentages until they are set again or the board restarts, so one left on the
printer's knob, or by a print before, would carry into the next print and nothing in
the file or its record would show it. A start that sets either itself is left as it is.

### A probe before the nozzle is hot

OrcaSlicer's start for the Ender sets the nozzle to its temperature and then waits for
the bed. That is sound when the two heat together. With the bed probed first
(`probe-each-print`) the nozzle would stand at its temperature through the bed's wait
and the probe, which is minutes on a slow bed: the plastic runs out of it, and the first
layer has too little. So `probe-each-print` puts two things right round the probe:

- A line between the homing and the probe that sets the nozzle past standby (`M104`,
  over 170 °C or the slice's own temperature) is moved to after the probe. The nozzle
  keeps the standby the start gave it, and the start's own `M109` brings it up after.
- The last move in the plane before the probe is made again after it. The probe leaves
  the head over its last point, and the prime lines name only the axis they move along,
  so without this the first prime line is drawn wherever the probe ended.

A start that levels by `home` or `stored-mesh` probes nothing and keeps the profile's
order: its nozzle is at temperature through the bed's wait.

**A ladder finds the offset in one print.** A square a print finds one step of 0.05 mm,
and a print's start, the bed's wait and the probe, is most of its time. A ladder lays
every step in one print: strips side by side, the first where the probe puts the
nozzle, each after it 0.05 mm lower. The strip whose lines are pressed flat into one
sheet names the offset to keep in the first layer row.

The strips are a part, [`first_layer_ladder`](../parts/first_layer_ladder/README.md),
drawn in OpenSCAD at one height and sliced as any part is. Where a slice is of that
part, `apothecary/slicer/first_layer_ladder.py` then lowers the nozzle strip by strip
in the sliced file. It finds the strips by where the first layer's plastic is laid
along X, and sets the nozzle's height for each before plastic is laid in it: the
slicer's own move down to the layer after a travel becomes the move down to the
strip's height. The plastic pushed is the slicer's, the same for every strip, as a kept
offset pushes it. A ladder whose lowest strip would be laid under 0.04 mm over where
the probe puts the bed is refused, as is a slice whose first layer lies in one strip.
The slice's values say the strips, left to right, under `ladder`.

The Print window's **Ladder** button, beside the first layer row, chooses the part
under makes and slices it for the printer in front, as the part declares: the bed
probed first, no brim and no raft, whatever the rows were left at. The ring's Print ›
Next slice › Ladder does the same.

`first_layer_square` says which way to go. It is a square one first layer thick that declares the first layer `bed_shims` prints with: the bed probed
first, no brim, no skirt ([its README](../parts/first_layer_square/README.md)).

| Its lines | Say |
|---|---|
| pressed flat into one sheet | the offset is right |
| round and standing apart, or not holding | the nozzle is high |
| thin, see-through, ridged or scraped | the nozzle is low |

The Print window's **first layer** row holds the offset kept for the printer, from
0.50 mm lower to 0.50 mm higher by 0.05 mm. Choosing one keeps it at once, with when it
was kept. The ring's Print › Next slice › First layer steps it by one and keeps it. A
slice's `z_offset` setting says the offset it took and when it was kept, origin
`measured`, or *no first-layer offset kept* where none was. Part › Feedback's made row
says it after the levelling: *the nozzle 0.05 mm lower*.

`POST /slicer/first-layer/offset` `{site, printer, offset, note}` keeps one. It is
refused outside 0.5 mm either way or past a hundredth of a mm, since an offset further
out is the probe's own to measure again. The state folder's
`first-layer-offset/<site>/<printer>.json` holds the one found with the nozzle the
printer's part ships with, and `<printer>@<bore>.json` the one found with any other
bore, each with every offset kept before. `GET /slicer/nozzle` lists them by bore.

## A printer parked for the camera

A printer whose profile names the start piece `parking`, as printer_1's does, is parked
clear of the part, so a camera looking down on it sees the part and not the head or the
gantry (`apothecary/slicer/parking.py`):

- **At the end**, its slices end (OrcaSlicer's `machine_end_gcode`) by lifting the head
  a few mm over the part's top, moving it to the park spot and holding it there. The
  heaters, the fan and the motors then go off as Creality's own end does. The head is
  not lifted to the top of the frame, where the gantry stands under the camera.
- **Every so many layers**, the slice is parked as OrcaSlicer wrote it. Before each
  such layer's change the filament is drawn back (the slice's own retraction), and the
  head is lifted, moved to the spot and held. It then returns to exactly where it left
  and the filament is pushed back, so the slicer's own moves after it are untouched. A
  park needs relative extrusion (`M83`) and a known position. Without either it is left
  out, and the slice's log says which layer and why. A slice's `parking` setting says
  how many parks it holds and about how long they add.

Each park says itself in the file. `;CAMERA_PARKED` comes once the head stands at its
spot, after `M400`, which the board answers only when the moves are done.
`;CAMERA_PARK_END` comes once it is back. The job's stage is `parked` between the two.
The Workspace takes a frame at that stage
([a job's recording](working-space.md#a-jobs-recording)), and alfred lines its pictures
against it.

The park spot is the plate's front-left, 5 mm in from its left edge, with the head over
its back edge, unless one is kept. On a printer whose bed carries Y, that brings the
bed forward and the part clear of the gantry.

The Print window's **camera** row holds:

- **When**: never, at the end, or every 5, 10 or 20 layers and at the end. It is every
  10 and at the end until one is kept.
- **How long the head holds**: 1, 2, 3 or 5 s. It is 3 until one is kept, longer than
  the Workspace's two seconds between polls.
- ⌖ **Park here**, which keeps where the nozzle stands now as the spot. Jog the nozzle
  first to where the camera sees the part clear. It is refused until the printer has
  homed X and Y.

Choosing keeps at once, and the ring's Print › Next slice › Parking, Hold and Park here
do as the row does. `POST /slicer/parking`
`{site, printer, every, at_end, here, default_spot, x, y, lift, hold}` keeps any of
them. Each is refused outside its bounds: every 0 to 100 layers, the spot on the plate,
lift 1 to 30 mm, hold 0.5 to 10 s. The state folder's `parking/<site>/<printer>.json`
holds it.

## Print settings from the part

A part's print settings are what its wrapper declares as `print_settings`, the shape
the *Print settings declared* readiness check reads. Only the fields it set are taken,
and the printer's profile fills the rest. A piece made from a picture slices with the
printer's values. A word declaring print settings (`Word.print_settings`, a
`PrintSettings`) is a stub, refused if set, and a piece's answer says so.

| Declared | What a slice does with it |
|---|---|
| `nozzle_diameter` | Must be the printer's; a slice cannot change a nozzle, so a part asking another is refused |
| `layer_height` | The process's `layer_height`, inside the machine's range |
| `wall_thickness` | The process's `wall_loops`: as many lines as wide as the nozzle as reach it |
| `tolerance` | Reported, not passed: the part's geometry already allows for it |
| `brim_width` | The process's brim round each piece's outside (`brim_type` `outer_only`) that wide, or none (`no_brim`) at 0 |
| `raft_layers` | The process's `raft_layers`: a raft that many layers under each piece, or none at 0 |
| `skirt_loops` | The process's `skirt_loops`: that many loops round the pieces, or none at 0; not declared, the printer's own |
| `levelling` | Not a process setting: the start's levelling piece (`home`, `stored-mesh`, `probe-each-print`), chosen as the Print window's levelling row chooses one, where the slice asks none; the start's `source` says the part asked |

Every slice's answer lists each value with its `origin` and its `source`. The origin is
`declared`, `printer`, or `measured` for a value measured for the printer: its tuning's, its
first-layer offset, its plate.

## Slicing

```bash
uv run apothecary slicer slice calibration_cube            # a part, for the one printer that keeps a profile
uv run apothecary slicer slice datum_core --json-out       # the slice record, as JSON
uv run apothecary slicer slice garage/disc_1               # a made piece, through the running server
uv run apothecary slicer slice hose_adapter -p step=false -p b_d=31.6   # a part at its parameters
```

A part is sliced at its defaults, from its own STL. With `-p` it is rendered at those
parameters into the cache of variants, as the page's Apply renders them, and that
variant is sliced, its record naming it. A render with
`apothecary parts generate-stl -p` is no way to it: the slice builds the part's own STL
at its defaults again. `apothecary parts adapter` gives the `-p` pairs of the adapter
it derives.

A piece made from a picture lives in the running server's memory, so
`apothecary slicer slice SITE/PATH` posts to that server's slice route, as the page
does, and echoes the task's log as it arrives. It asks the server at
`apothecary serve`'s own address, 127.0.0.1:6283, unless `--host` and `--port` (or
`APOTHECARY_PORT`) name another, on this machine only. With none there it says to start
one. `--printer` names the printer's node in the site, and without it the site's one
printer is used. The routes:

| Route | |
|---|---|
| `GET /slicer/status` | Each slicer module, the one a slice uses, and the printers that keep a profile |
| `POST /slicer/install` | Install the pinned release (a task) |
| `POST /slicer/slice` | `{part, port}` or `{part, site[, printer]}` or `{part, printer}`: slice a part or a made piece for a printer (a task). `part` is a node's path in the printer's site, as `GET /jobs/choices` lists it for the Print card, or a part's name; a site named without its printer slices for its one printer; `variant`, a part's cached variant, is sliced in place of its own STL |
| `GET /slicer/first-layer?part=...` | With the printer named as `POST /slicer/slice` names it: how a slice levels and holds where it asks neither, and whose each is. `levelling` is the part's declared, else the printer profile's start (homing alone where it names no levelling piece); `adhesion` is the part's declared `brim_width` and `raft_layers`, else the slicer profile's own. The Print window's rows say it as their first choice. `offset`: the printer's [first-layer offset](#a-printers-first-layer-offset), whether its profile takes one, the one kept and when, and the row's choices |
| `POST /slicer/first-layer/offset` | `{site, printer, offset, note}`: the printer's first-layer offset kept, mm, negative lower; its next slices take it |
| `GET /slicer/nozzle?site=&printer=` | The nozzle fitted to the printer, the slicer's machine and process its slices take for that bore, and the bores the installed slicer has |
| `GET /slicer/tasks/{id}?since=N` | The task's log; once it ends, `slice` is the answer: the record, or the error with the slicer's errors and warnings by line |
| `POST /slicer/tasks/{id}/cancel` | Stop a slice; nothing is kept |
| `GET /slicer/slices`, `GET /slicer/slices/{file_id}` | The slices whose files the Print card still keeps |
| `POST /slicer/slices/{file_id}/measured`, `GET /slicer/tuning`, ... | The piece a slice made, read, and the printer's tuning ([Print tuning](print-tuning.md#through-the-slicer-and-the-page)) |

**Every slice is kept**, each as its own file in the Print card's file box (the state
folder's `prints/`) until it is forgotten there. Slicing the same part again keeps
another. A slice is checked as an upload is, and is in the Print card's list at once.
Its record is the state folder's `slices/<file id>.json`, forgotten when the Print card
forgets the file. The record holds:

- what was sliced, and for which printer
- each value and its source
- OrcaSlicer's estimate of time and filament, from its own G-code
- its errors and warnings
- where the extruding moves reach

Slices run one at a time on their own task runner, so a slice and a flash never wait
for each other.

OrcaSlicer slices one plate. The part is arranged on the bed as it is turned (a part is
authored the way up it prints), and lifted onto the bed if it reaches below it. The
G-code kept is named for what was sliced, `<part>.gcode`. Slice slices the variant of a
part that the page draws (the route's `variant`, a key of the variant cache), and the
slice's record names it. What is sliced is the variant's STL, the way up it prints,
where the page draws a part as it rests
([How it rests](parts-authoring.md#how-it-rests)).

## In the page

Slice is a step of the loop from a picture to a print
([walkthrough 03](../walkthrough/03-a-picture-to-a-print.md)):

- **On the ring.** A made piece's ring has **Slice** beside Print, and a part from the
  parts folder standing in the site has it after Part. Both need a printer pinned in
  the site, and several printers get a cell each. Slice brings the printer's Machine
  forward with the piece chosen under **makes** and slices it there. A host, a camera,
  the printer and what is inside it have no Slice.
- **⚒ Make, in the header.** The piece chosen, or the part stepped into, is made on
  the first machine of any site that makes it, in the order
  [the viewer](viewer.md#the-header) gives. Its Machine
  opens, and the part is chosen under **makes** and sliced there, as the cells do
  ([the viewer](viewer.md#the-header)).
- **In the Print window.** **makes** lists the site's pieces, then every part of the
  apothecary by its name. Once a part is chosen there, **Slice** slices it for this
  printer, as the cell does. While it runs the card shows the slicer's log with
  **Cancel**. When it ends, the G-code it kept is chosen in the card's files, so
  ▶ Print follows. The card says what the slice took
  of what is measured for the printer, each with its value and its source: a turn or a look
  of its tuning, its first-layer offset, its plate. It says so when it took none of those.
  The printer's parking and the filament loaded on it are chosen, not measured, and are
  in the list under it. The status line names what was taken too. Under the slice, a change the printer's tuning proposes
  and that is not taken is named, as a slice made now is made without it. Under that is what the slice used:
  each value with `declared` (the part's own, in bold), `printer` or `measured` beside
  it and its source on hover, the slicer's estimate, and its errors and warnings by line. A kept
  file a slice made says, in the card's files, what it was sliced from and for which
  printer. Choosing it says that slice again under **makes**.
- **Measured, fed back, elsewhere.** What the piece measures and shows is filed in the
  piece's drawer in its part's cabinet, the Part's **Feedback** window
  ([cabinet.md](cabinet.md)), which a print's end opens on it. There the piece is read
  and kept as the next turn of the printer's tuning
  ([below](#a-printer-tuned-from-its-prints)). It is *Print a part*'s last stage.
- **Installing it.** The Bench's toolchain card shows the slicer after the toolchain
  modules, with its own **Install** (or Update), whose log is the Bench's task log. It
  is Panels › Tools › Bench › Install's
  last cell, **OrcaSlicer**, beside Arduino and Rust ESP32. The Machine's Slice says
  where to install it when none is found.

## A printer tuned from its prints

A piece a printer made is read with calipers and fed back into that printer's slices, a
turn at a time. [Print tuning](print-tuning.md) is the reference. Every slice records
what a turn needs of it:

- the plan of what it sliced (`plan`, a part's measurement plan)
- the size of its model (`size`, for a part with none)
- each tuned setting it used, from its profiles or, where they leave one out, from the
  configuration its G-code carries

Every later slice for the printer takes the settings its tuning holds, each with the
origin `measured` and the turn it came from.

## Another slicer

A slicer is a module (`apothecary/slicer/modules/`): a subclass of `SlicerModule` in
its own file, registered in `_registry`. A printer's profile has a section per module,
in that slicer's terms. The slicer a slice uses is the one named (`--slicer`, or the
route's `slicer`), else `APOTHECARY_SLICER`, else the `slicer` line of the printer's
profile. A printer changes slicer by changing that line.
