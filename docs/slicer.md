# The slicer

A part, or a piece made from a picture, sliced into G-code for the pinned
printer, and kept where the Print card keeps a file, so Print follows Slice.
A slice runs from the server, the command line and the page. Slicing writes
files only: nothing here opens a serial port or sends anything to a printer.

## Installing it

```bash
uv run apothecary slicer install     # the pinned OrcaSlicer, into the tools dir
uv run apothecary slicer status      # each slicer: what it slices, where it is, its version
```

`apothecary slicer install` fetches the release pinned in
`apothecary/slicer/orcaslicer_installer.py` from OrcaSlicer's GitHub releases
and nowhere else, and checks it before opening it: OrcaSlicer publishes no
checksum file, so the download is checked against the SHA-256 GitHub publishes
for the asset, which must be the one pinned beside the version.

| This machine | What an install is |
|---|---|
| Linux x86_64, arm64 | The release's AppImage, run as it is; its `resources/profiles` extracted beside it, since OrcaSlicer's own profiles are read at each slice. Where there is no FUSE the image is extracted whole and `squashfs-root/AppRun` runs. |
| macOS, Intel or Apple Silicon | `OrcaSlicer.app` copied out of the universal disk image, attached read-only and detached whatever happened |
| Windows x64, arm64 | The machine's portable zip, unpacked: `orca-slicer.exe` with its `resources` beside it |
| Anything else | Refused, saying what is published |

It goes under `~/.apothecary/tools/orcaslicer/<version>/` (or
`$APOTHECARY_TOOLS_DIR`) with `install.json` saying what it is, and `current`
names the release in use. The program a slice runs is `APOTHECARY_ORCASLICER`
when it is set (`none` means none), else that install, else `orca-slicer` on
`PATH`; a release other than the pinned one is used, and `slicer status` says
so.

Which version a program is, is what its `--help` names first. On Windows
`orca-slicer.exe` is a GUI-subsystem program, the only launcher the release
ships, and may print nothing through a pipe; one that runs and prints nothing
is known by its version resource's `ProductVersion` or `FileVersion`. OrcaSlicer
2.4.2 leaves both empty and its fixed version numbers say 2.0.0.0, so for the
release `slicer install` put in place the version is the pinned asset's, which
its digest vouched for; `install.json` records how it was known
(`identified_by`).

**The pin moves by hand**: the version and the digests together, in a commit
that re-runs a real install and a real slice and says in its body what they
did, the hosts the install reached among it.

## The printer's profile, kept with its part

`parts/ender3/slicer.json` is printer_1's. It names the slicer a slice uses,
OrcaSlicer's own profiles it starts from (Creality's Ender-3 0.4 nozzle
machine, its 0.20 mm Standard process and Creality Generic PLA, read from the
installed release at each slice and flattened along their `inherits` chains;
none of OrcaSlicer's profile files is copied here), the values the printer
holds over them, each with its source, and what the bench measured, each with
how a slice uses it:

| Measured | Source | Used |
|---|---|---|
| Firmware: Marlin TH3D UFW 2.94a | [the bench](validation/2026-09-20-ender-bench.md), M115 | `gcode_flavor` marlin |
| Build volume 220 x 220 x 250 mm | Creality's figure (the part's `BUILD`) and the bench's pin of printer_1 | `printable_area`, `printable_height`; once its plate's two corners are kept with Here, the rectangle between them is the `printable_area` its slices take, origin measured ([bed-shims.md](bed-shims.md#where-the-screws-are)) |
| Probe offset X-44 Y-10 Z-3.15 | the bench, M851 | Held, nothing applied: the firmware applies it when G28 homes Z with the probe; the profile's `z_offset` is 0, and the [first-layer offset](#a-printers-first-layer-offset) kept for the printer stands in its place |
| The stored mesh, leveling off | the bench, M420 V | Held, nothing applied: the start is `home` alone |
| A bound on a probe's range: 0.3 mm | [the machine-setup record](validation/2026-11-07-machine-setup.md#recommendations) of 2026-11-07, the Ender's first recommendation: after tramming, Probe bed is expected to find a range under it | The `stored-mesh` piece: the board's newest reading must be a probe under it |

## What a slice is composed from

The start of a print is composed from modules, as they are wanted. Each piece
a slice can be composed from says what it does (`apothecary/slicer/compose.py`;
`slicer status` and `GET /slicer/status` list them); a **stub** exists, says
what it will do, and is not chosen -- a profile naming one is refused, saying
what it will do, before anything is built. The printer's profile names its pieces under `start` and
`filament`, each with its source.

| Kind | Piece | What it does | |
|---|---|---|---|
| start | `home` | The printer's own start, as its OrcaSlicer profile has it: heat, home every axis (G28), prime the nozzle; no levelling | printer_1's |
| start | `stored-mesh` | After the last G28, turn on the stored bed mesh (M420 S1), and have the board say it and the probe's offset (M420 V, M851), which the print keeps; refused unless the newest bed reading of the printer's board is a probe whose range is under the profile's bound | built; a person names it |
| start | `probe-each-print` | After the last G28 and the wait for the bed, probe the bed before each print (G29 V3, saying each point), turn levelling on (M420 S1) and have the board say the mesh and the probe's offset (M420 V, M851), which the print keeps; refused without the probe whose offset the profile holds | built; a person names it |
| start | `first-layer-offset` | The nozzle raised or lowered by the [first-layer offset](#a-printers-first-layer-offset) kept for the printer in its Print window: OrcaSlicer's `z_offset`, added to every Z the slicer writes; 0 until one is kept. Writes nothing into the start | printer_1's |
| filament | `printer` | The printer's one filament, named in its profile | built |
| filament | `choose` | The filament loaded on the printer, chosen among OrcaSlicer's profiles of its vendor that fit its machine (`GET /slicer/filaments`, the Print window's filament row); the profile's own until one is loaded | printer_1's |
| declared | `word-print-settings` | A word declares print settings for the pieces made as it, in the shape a part declares them | stub |

**Levelling is named, never assumed.** printer_1's start stays `home`: a
person names `stored-mesh` or `probe-each-print` (one, not both) after it in
the profile's `start.modules`, after the bench's levelling boxes. Each
levelling line follows the last `G28`, which turns levelling off in Marlin
unless the firmware restores it; a probe also follows the wait for the bed
(`M190`) when one follows that `G28`, so the bed is probed at the temperature
it prints at. `stored-mesh` is refused, before anything is read or built,
unless the newest bed reading of the printer's board -- the Machine's Bed
level card, `GET /firmware/printers/leveling?port=` -- is a probe whose range
is under the profile's `measured.mesh_range_bound`; a read of what the board
stores (`M420 V`) is refused as one. The board is the one on the port a slice
names, else the one pinned under the site's printer and plugged in; a slice
that names neither a port nor a site has no board, and the piece says so. What
the host cannot see is whether a probed mesh was stored: Marlin keeps a probe
in RAM until it is stored from the printer's screen, so storing it is the
bench's box, and the piece trusts the newest probe.

One slice may level otherwise than its profile names: the Print window's
**levelling** row (the part's own -- what it declares, else its profile's start --
probe first, or home only) is sent with
the slice as `levelling` (`POST /slicer/slice`), and the start is composed with
that piece in place of the profile's levelling (`compose.levelled`), each piece's
precondition checked as it is when the profile names it, before a task starts.
The profile is not changed: the slice's `start` setting says the slice asked.
Beside it, the **adhesion** row (the part's own, a 5 mm brim, a raft of 3 layers,
or neither) is sent as `adhesion` and set over what the part declares
(`profiles.ADHESIONS`, `Declared.adhered`), each value's source saying the slice
asked. The ring's Print › Next slice › Levelling and Adhesion step the two rows. Each row's
first choice says what it comes to for the part under *makes* on this printer
(`GET /slicer/first-layer`): *the part's own: probe first* where the part declares
it, *the printer's: home only* where the profile's start names no levelling, and
*the printer's own* adhesion where the part declares neither brim nor raft.
Fixes' Make these chooses probe first, since the shims are printed on a bed not
yet level. The rows' choices are said in one set of words
(`apothecary/static/first_layer.js`), which Part › Feedback's tries on a print that stopped
and its drawer's made row say too ([cabinet.md](cabinet.md#a-print-that-stopped)).

## A printer's first-layer offset

How far a printer's nozzle stands on the first layer from where its probe puts
it is kept for the printer, and every slice made for it after takes it as
OrcaSlicer's `z_offset`, added to every Z the slicer writes: negative lowers the
nozzle, positive raises it (`apothecary/slicer/first_layer_offset.py`). It is
taken where the printer's profile names the start piece `first-layer-offset`, as
printer_1's does, and it is 0 until one is kept. The probe's own offset (`M851`)
is the board's, applied by the board when `G28` homes Z with the probe; this one
stands on top of it, and is never written to the board. The start's own lines,
its prime among them, are the profile's and are not moved.

A one-layer square says which way to go: `first_layer_square`, a square one
first layer thick that declares the first layer `bed_shims` prints with (the bed
probed first, no brim, no skirt). Lines pressed flat into one sheet are right;
lines round and standing apart, or not holding, say the nozzle is high; lines
thin, see-through, ridged or scraped say it is low
([its README](../parts/first_layer_square/README.md)).

The Print window's **first layer** row holds the offset kept for the printer,
from 0.50 mm lower to 0.50 mm higher by 0.05 mm, and choosing one keeps it at
once, with when it was kept; the ring's Print › Next slice › First layer steps it
by one and keeps it. A slice's `z_offset` setting says the offset it took and
when it was kept, origin `measured`, or *no first-layer offset kept* where none
was; Part › Feedback's made row says it after the levelling, *the nozzle 0.05 mm
lower*. `POST /slicer/first-layer/offset` `{site, printer, offset, note}` keeps
one, refused outside 0.5 mm either way or past a hundredth of a mm, since an
offset further out is the probe's own to measure again; the state folder's
`first-layer-offset/<site>/<printer>.json` holds it with every offset kept
before.

## A printer parked for the camera

A camera looking down on a printer sees the head over the part while it prints,
and the gantry over the plate once a print ends. A printer whose profile names the
start piece `parking`, as printer_1's does, is parked clear of the part instead
(`apothecary/slicer/parking.py`):

- **At the end**, its slices end (OrcaSlicer's `machine_end_gcode`) by lifting the
  head a few mm over the part's top -- not to the top of the frame, where the gantry
  stands under the camera -- moving it to the park spot and holding it there, then
  turning the heaters, the fan and the motors off as Creality's own end does.
- **Every so many layers**, the slice is parked as OrcaSlicer wrote it: before each
  such layer's change the filament is drawn back (the slice's own retraction), the
  head lifted and moved to the spot, held, and returned to exactly where it left, the
  filament pushed back, so the slicer's own moves after it are untouched. A park
  needs relative extrusion (`M83`) and a known position; where either is not so it
  is left out, and the slice's log says which layer and why. A slice's `parking`
  setting says how many parks it holds and about how long they add.

Each park says itself in the file: `;CAMERA_PARKED` once the head stands at its
spot, after `M400`, which the board answers only when the moves are done, and
`;CAMERA_PARK_END` once it is back. The job's stage is `parked` between the two,
which the Workspace takes a frame at ([a job's
recording](working-space.md#a-jobs-recording)) and alfred lines its pictures
against.

The park spot is the plate's front-left, 5 mm in from its left edge, with the head
over its back edge -- on a printer whose bed carries Y, the bed brought forward, the
part clear of the gantry -- unless one is kept. The Print window's **camera** row
holds when (never, at the end, or every 5, 10 or 20 layers and at the end; every
10 and at the end until one is kept), how long the head holds (1, 2, 3 or 5 s; 3
until one is kept, longer than the Workspace's two seconds between polls) and
⌖ **Park here**, which keeps where the nozzle stands now as the spot -- jog it
where the camera sees the part clear first; it is refused until the printer has
homed X and Y, as Fixes' Here is. Choosing keeps at once, and the ring's Print ›
Next slice › Parking, Hold and Park here do as the row does. `POST
/slicer/parking` `{site, printer, every, at_end, here, default_spot, x, y, lift,
hold}` keeps any of them, each refused outside its bounds (every 0 to 100 layers,
the spot on the plate, lift 1 to 30 mm, hold 0.5 to 10 s); the state folder's
`parking/<site>/<printer>.json` holds it.

## Print settings from the part

A part's print settings are what its wrapper declares as `print_settings` --
the shape the *Print settings declared* readiness check reads -- and only the
fields it set; the printer's profile fills the rest. A piece made from a
picture slices with the printer's values: a word declaring print settings
(`Word.print_settings`, a `PrintSettings`) is a stub, refused if set, and a
piece's answer says so.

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

Every slice's answer lists each value with its `origin` (`declared` or
`printer`) and its `source`.

## Slicing

```bash
uv run apothecary slicer slice calibration_cube            # a part, for the one printer that keeps a profile
uv run apothecary slicer slice datum_core --json-out       # the slice record, as JSON
uv run apothecary slicer slice garage/disc_1               # a made piece, through the running server
uv run apothecary slicer slice hose_adapter -p step=false -p b_d=31.6   # a part at its parameters
```

A part is sliced at its defaults, from its own STL; with `-p`, at those
parameters, rendered into the cache of variants as the page's Apply renders
them, and that variant is sliced, its record naming it. A render with
`apothecary parts generate-stl -p` is no way to it: the slice builds the part's
own STL at its defaults again. `apothecary parts adapter` gives the `-p` pairs of
the adapter it derives.

A piece made from a picture lives in the running server's memory, so
`apothecary slicer slice SITE/PATH` asks that server, as the page does: it
posts to the slice route and echoes the task's log as it arrives. No command
finds a running server for itself, so it asks the one at `apothecary serve`'s
own address, 127.0.0.1:6283, unless `--host` and `--port` (or `APOTHECARY_PORT`) name another, on
this machine only; with none there it says to start one. `--printer` names
the printer's node in the site, and without it the site's one printer is
used. The routes:

| Route | |
|---|---|
| `GET /slicer/status` | Each slicer module, the one a slice uses, and the printers that keep a profile |
| `POST /slicer/install` | Install the pinned release (a task) |
| `POST /slicer/slice` | `{part, port}` or `{part, site[, printer]}` or `{part, printer}`: slice a part or a made piece for a printer (a task). `part` is a node's path in the printer's site, as `GET /jobs/choices` lists it for the Print card, or a part's name; a site named without its printer slices for its one printer; `variant`, a part's cached variant, is sliced in place of its own STL |
| `GET /slicer/first-layer?part=...` | With the printer named as `POST /slicer/slice` names it: how a slice levels and holds where it asks neither, and whose each is -- `levelling` the part's declared, else the printer profile's start (homing alone where it names no levelling piece); `adhesion` the part's declared `brim_width` and `raft_layers`, else the slicer profile's own. The Print window's rows say it as their first choice. `offset`: the printer's [first-layer offset](#a-printers-first-layer-offset), whether its profile takes one, the one kept and when, and the row's choices |
| `POST /slicer/first-layer/offset` | `{site, printer, offset, note}`: the printer's first-layer offset kept, mm, negative lower; its next slices take it |
| `GET /slicer/tasks/{id}?since=N` | The task's log; once it ends, `slice` is the answer: the record, or the error with the slicer's errors and warnings by line |
| `POST /slicer/tasks/{id}/cancel` | Stop a slice; nothing is kept |
| `GET /slicer/slices`, `GET /slicer/slices/{file_id}` | The slices whose files the Print card still keeps |
| `POST /slicer/slices/{file_id}/measured`, `GET /slicer/tuning`, ... | The piece a slice made, read, and the printer's tuning ([Print tuning](print-tuning.md#through-the-slicer-and-the-page)) |

**Every slice is kept**, each a file of its own in the Print card's file box
(the state folder's `prints/`) until a person forgets it there; slicing the
same part again keeps another. It is checked as an upload is, and is in the
Print card's list at once. Its record -- what was sliced, for which printer, each value and its
source, OrcaSlicer's estimate of time and filament from its own G-code, its
errors and warnings, where the extruding moves reach -- is the state folder's
`slices/<file id>.json`, and is forgotten when the Print card forgets the
file. Slices run one at a time on a task runner of their own, so a slice and a
flash never wait for each other.

OrcaSlicer slices one plate: the part arranged on the bed as it is turned (a
part is authored the way up it prints) and lifted onto the bed if it reaches
below it. The G-code kept is named for what was sliced, `<part>.gcode`. A
part's variant, the one the page draws, is what its Slice slices -- the route's
`variant`, a key of the variant cache -- and the slice's record names it. What
is sliced is its STL, the way up it prints, where the page draws a part as it
rests ([How it rests](parts-authoring.md#how-it-rests)).

## In the page

Slice is a step of the loop from a picture to a print
([walkthrough 03](../walkthrough/03-a-picture-to-a-print.md)):

- **On the ring.** A made piece's ring has **Slice** beside Print, and a part
  from the parts folder standing in the site has it after Part, when a printer
  is pinned in the site (a cell each, with several). It brings the printer's
  Machine forward with the piece chosen under **makes** and slices it there. A
  host, a camera, the printer and what is inside it have no Slice; with no
  printer pinned there is nothing to slice for, and no Slice.
- **⚒ Make, in the header.** The piece selected, or the part stepped into, made
  on its first machine -- of any site, a printer whose board is connected first:
  its Machine opened, the part chosen under **makes** and sliced there, as the
  cells do ([the viewer](viewer.md#the-header)).
- **In the Print window.** **makes** lists the site's pieces, then every part of
  the apothecary by its name. **Slice**, beside it once a part is chosen
  there, slices it for this printer -- the cell does the same. While it runs the card
  shows the slicer's log with **Cancel**; when it ends, the G-code it kept is
  chosen in the card's files, so ▶ Print follows -- the row of ▶ Print, Pause,
  Resume and Abort stands at the window's foot when the card is taller than the
  window, so a small screen reaches it unscrolled -- and the card says what the
  slice used: each value, with `declared` (the part's own, in bold) or
  `printer` beside it and its source on hover, the slicer's estimate, and its
  errors and warnings by line. A kept file a slice made says, in the card's
  files, what it was sliced from and for which printer; choosing it says that
  slice again under **makes**.
- **Measured, fed back, elsewhere.** What the piece measures and shows is not the Print
  window's: it is filed in the piece's drawer in its part's cabinet, the Part's
  **Feedback** window ([cabinet.md](cabinet.md)), which a print's end opens on it. There,
  **measured** has a row for each feature the piece's plan names (or the box of what was
  sliced), and **Keep** keeps what they read as the next turn of the printer's tuning;
  **Take turn** and **Undo turn** take it into the next slices or drop it
  ([below](#a-printer-tuned-from-its-prints)). It is *Print a part*'s last step.
- **Installing it.** The Bench's toolchain card draws the slicer after the
  toolchain modules: what it slices, where it is, the release pinned, and its
  own **Install** (or Update), whose log is the Bench's task log. It is
  Panels › Tools › Bench › Install's last cell, **OrcaSlicer**, beside Arduino and Rust
  ESP32 -- the ring of modules for installs -- since installing a tool is the
  Bench's, and the Machine's Slice says where to install it when none is found.

## A printer tuned from its prints

A piece a printer made is read with calipers and fed back into that printer's slices,
a turn at a time: [Print tuning](print-tuning.md) is the reference -- the error model
and what calipers cannot tell, the OrcaSlicer settings each term moves and where they
were read, the `print/tuning/1` document, and when the loop says stop. Every slice
records what a turn needs of it: the plan of what it sliced (`plan`, a part's
measurement plan) and the size of its model (`size`, for a part with none), and each
tuned setting it used, from its profiles or, where they leave one out, from the
configuration its G-code carries. The settings a printer's tuning holds for the
filament and process its profile names are taken by every later slice for it, each
with the origin `measured` and the turn it came from.

## Another slicer

A slicer is a module (`apothecary/slicer/modules/`): a subclass of
`SlicerModule` in a file of its own, registered in `_registry`. A printer's
profile has a section per module, in that slicer's terms. The slicer a slice
uses is the one named (`--slicer`, or the route's `slicer`), else
`APOTHECARY_SLICER`, else the `slicer` line of the printer's profile, so a
printer changes slicer by changing that line.
