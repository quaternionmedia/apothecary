# Bed shims

Bed shims level a printer's bed on its mounts, so a print does not lean on mesh
compensation. The bed is probed heated, twice. The tilt of the plane through those
readings is taken at each levelling screw. The least shims that lift the low corners to
the highest are printed and fitted between each mount and the bed. Then the bed is
probed again.
[Walkthrough page 52](../walkthrough/52-shims-that-level-a-bed.md) runs it on a
recorded reading.

> [!CAUTION]
> A probe here heats and moves a real printer. Heaters, motors and a router's bit are real. Stay at the machine, with a hand
> near its own power switch. [The README's caution](../README.md) says the rest, and that
> the code comes with no warranty and no liability.

printer_1's bed stands on four solid mounts in place of its springs. A shim stacks on a
mount and raises its corner by its thickness. The code is `apothecary/bed_shims.py`,
the command is `apothecary bed`, the part is
[`bed_shims`](../parts/bed_shims/README.md), and the page has four windows of the
printer's Machine ([below](#in-the-page)).

## On the bench

Heating and probing are done at the printer, from its Machine. `apothecary bed` reads
what the bench kept and sends nothing to the printer.

Before the first print, measure the bed screw and a mount's outer diameter and keep
them, so the shims fit ([below](#what-a-shim-fits)).

1. **Heat and soak.** Turn the bed on at the temperature the loaded filament prints at,
   then wait about ten minutes once it gets there. Every reading keeps the bed's
   temperature, and one read at `HEATED_C` or above is heated (`apothecary bed runs`
   says which).
2. **Probe twice.** Press **▤ Probe bed** on the Bed level card, or Control › Level ›
   Probe (⌗748), then again at once. The two differ only by how well the probe
   repeats, and that difference is the floor a shim must clear.
3. **Compute.** `uv run apothecary bed shims --site garage --printer printer_1` takes
   the newest pair of heated probes and their mean. It says each shim, what the plane
   leaves that shims cannot fix, and the command that slices them.
4. **Print** them in a filament that holds its shape at the bed's temperature, PETG or
   ASA. PLA softens under a plate heated to print PLA. The filament is the one loaded
   in the printer's Print window ([the slicer](slicer.md)).
5. **Fit.** Read each shim's thickness with calipers, across its ring between the hole
   and the rim. The part names each as a feature to measure (`bed_shims`'s plan,
   `shim_fl` and so on by its label), so the reading is kept in its piece's drawer and
   checked against the thickness designed ([the cabinet](cabinet.md#dimensions)). Then,
   at the corner each label names, loosen the knob, lift the corner enough to slide
   the shim onto the mount, slot first, with its tab out past the mount, and tighten
   the knob.
6. **Heat, soak and probe twice again**, then set the two pairs side by side:
   `uv run apothecary bed compare --site garage --printer printer_1 --before A
   --before B --after C --after D`. `bed shims` with `--fitted LABEL=MM` for each shim
   in place says whether another set would do better. That set is one to fit in place
   of these, not on top of them.

## In the page

Four windows of the Machine's group show it for the printer whose Machine is open
(`widgets/bed_shims.js`). They are closed until asked for, from ⊞ Windows or the ring's
Panels › Machine › Bed. Everything in them is the server's answer to
`GET /bed/{site}/{printer}`, the same computation as `apothecary bed`.

| Window | What it shows |
|---|---|
| **Runs** | The readings of the printer's pinned board, newest first. Each has a small heatmap of its grid (the back row on top as the bed lies, blue low and amber high), its bed temperature marked *heated* or *cold*, its range and its note. A run chosen is drawn over the bed in the world, on the Bed mesh layer |
| **Differences** | Three heatmaps, blue below none and amber above: the newest heated pair's second run less its first, the repeatability floor; the newest pair less the pair before it, what was done between them; and what the plane leaves, the bow, set against the bound for a stored mesh |
| **Fixes** | The bed from above with each screw's shim, what each shim fits, and where the nozzle stands over each screw and the plate's corners |
| **History** | Each reading's range, oldest on the left, heated filled and cold hollow, a read of the stored mesh ringed, with the profile's bound drawn as a line |

**▤ Probe hot**, in Runs (Panels › Machine › Bed › Probe hot), heats the bed to the
temperature typed, with the Print window's filament's filled in. It holds the bed there
the seconds typed (90 unless typed), then homes and probes twice. The readings are
noted *heated … C, soaked … s, 1 of 2* and *2 of 2*. The bed is turned off after,
however it ends. It is the Machine's own probe (`POST /firmware/printers/level` with
`heat_c`, `soak_s` and `times`), so control must be armed. Runs lists each reading as it
is kept.

**Fixes** draws the bed from above: the probed grid dashed, the plate where its corners
are kept, and each screw where it is kept or the profile puts it, with its shim. A shim
is *none* at the highest corner and *skipped* where a layer or the floor leaves it out.
Each corner is said in words too. Under them:

- **What each shim fits**: the screw hole and the ring, each marked *default* until it
  is kept. **⇩ Keep mount** (Panels › Machine › Bed › Keep mount) keeps the hole and
  the ring Parameters holds for `bed_shims` as the printer's
  (`PUT /bed/{site}/{printer}/mount`).
- **Where the nozzle stands** over each screw and the plate's corners, each the
  printer's kept or marked *profile*. **⌖ Here**, beside the place chosen, keeps it
  where the nozzle stands now ([Where the screws are](#where-the-screws-are)).
- **⚒ Make these** (Panels › Machine › Bed › Make these) stands the shims on
  `bed_shims` if they are not standing yet, and slices the piece as drawn for the
  printer in its Print window, where Print a part goes on. The slice is at the shims'
  thicknesses and the mount kept. It has no brim, which would fill the slot that opens
  each shim's hole to its rim, and no skirt, which is dragged into a shim if it lifts.
  Make these chooses the Print window's levelling *probe first*, which `bed_shims` also
  declares, so a slice of it from anywhere probes first. The shims are printed on the
  bed they are to level, so the mesh is on for their print (docs/slicer.md).

The world draws the shims at their screws, on the Bed mesh layer, as wide as the
mount's ring and stretched as the relief is, at the stretch the layer's note says.
Fixes also stands the shims on `bed_shims`, the piece on the printer's bed, as soon as
it has them. The piece's Parameters show their thicknesses and labels, and the piece
drawn is them, not the part's defaults.

Each window ends with a button that opens the next step's window:

- Runs, once it holds a heated pair: *Differences ›*
- Differences: *Fixes ›*, for the shims the pair calls for
- Fixes, under ⚒ Make these: *Runs ›*, where the pair after the shims is probed once
  they are printed and fitted

A window short of what it reads, with no heated pair yet, names Runs and its Probe hot.

The newest pair and the pair before it are told by their order: heated probes taken two
at a time, newest first. A probe taken cold, or heated beside a cold one, is in no
pair. Fixes' shims are those of the newest pair as the bed stands in it, with any shims
already fitted. They are a set to add, where `bed shims --fitted` says a set to fit in
their place.

The garage holds a `bed_shims` piece on printer_1's bed. Its Parameters are where the
bed screw (`screw`, M3 or M4, or a hole typed over it where it needs another) and the
mount's outer diameter are set before Keep mount. The tour's Level a bed chooses the
piece at Measure. A ⚒ Make or a Slice of it makes the thicknesses and labels Fixes
stood on it. With Measure shown in Layers the piece wears each shim's thickness.
Clicking one brings its row in Part › Feedback, where what calipers read is kept and
checked ([viewer.md](viewer.md#measure)). Its tolerance is the default, said so, until
`bed_shims`' print settings state one.

The tour's **Level a bed** takes the page through it a stage at a time: Heat, Probe,
Compare, Measure, Shims, Print, Fit and After. A stage brings forward the window where
each is done or seen. It does not heat, probe, measure or fit
([the tour](tour.md)).
[Walkthrough page 53](../walkthrough/53-a-bed-levelled-in-the-page.md) walks it on a
simulated printer.

## A plate larger than the profile's

A probe touches the plate, and the screws stand at its corners. Where a probe said it
reached well past where the profile says the furthest screw stands, 25 mm or more in X
or Y, the plate is larger than the profile's, and the screws the profile places are
not where this machine has them. Fixes then says so first, in red, and `bed shims` says
it as its first line: shims worked out from those places are for another bed, and each
screw is to be kept with ⌖ Here before any are made. A screw kept with Here is not
doubted, and the word goes once all are kept. It is a word and no refusal.

## What is computed

| | |
|---|---|
| The readings | Their mean, point by point. When none is named, the newest probe and the probe before it when both are heated. A read of the mesh the board stores (`M420 V`) is never chosen unnamed, since it is not known to be the bed |
| The floor | The most the readings differ at any one point of the grid. A single reading has none, and says so |
| The tilt | The least-squares plane through the mean, placed on the bed as the grid lies (below) |
| At each screw | The plane's height where the nozzle stands over the screw. The screws sit outside the probed grid, so the plane is carried past its points, and the result says how far |
| Each shim | The highest corner, its fitted shim taken out, gets none. Each other gets what lifts it to that height, plus the shim it already has. It is rounded to a 0.1 mm layer over a 0.2 mm first layer, and it is none when that is under one layer or under the floor |
| What is left | The plane's residual, which no shim changes, set against the profile's bound for a stored mesh; and the tilt that rounding and the corners left without a shim leave between corners |

A shim stack only raises a corner, so the rule never lowers one: the highest stays
where it is. The part draws only the shims to print, as many as the corners that get
one.

## What a shim fits

A shim goes round its bed screw and bears on its mount, so its hole and its ring are
the machine's. Two figures are measured at the bench:

| | Kept as | With |
|---|---|---|
| The bed screw | `screw`, M3 or M4, which sets the clearance hole, and `hole_d`, a hole typed over it where the screw needs another | the screw, read off the printer or measured across its thread |
| A mount's outer diameter, where it meets the bed | `outer_d`, the ring at least that across | calipers |

Each is kept per machine, in the state folder's `bed/mounts.json` under the machine's
`site/printer`. It is machine state, never committed.
`apothecary bed mount --site S --printer P --screw M3 --outer 11.8` keeps them, and
with no option says what is kept. Until a figure is kept, the part's default stands: a
hole for an M4 and a 12 mm ring, which are not printer_1's measured screw and mount.
`bed shims`, the slice command it prints and the part's own Parameters each say which
figures are defaults. A figure kept goes into every later slice of the shims.

## Where the screws are

The printer's profile holds them as `measured.bed_screws` in
`parts/<printer>/slicer.json`. Each screw has its name, the label its shim carries, and
where the nozzle stands over it, in the reading's bed coordinates. Another printer says
its own, three screws or five, and gets as many shims.

printer_1's are where `parts/ender3/ender3.scad` draws the bed's mounts. That is the
frame model's figure, as its `source` says, and is not measured on the machine. A screw
placed a distance off along X moves its shim by that distance times the tilt along X,
and the same along Y.

Each screw is measured on the machine, where its nozzle stands over it. It is kept per
machine in the state folder's `bed/positions.json` under `site/printer`, in place of
the profile's. In Fixes:

1. Press **Home all** in the printer's Machine.
2. Jog the nozzle over a screw's head with the Machine's Control pad.
3. Choose that screw beside **⌖ Here** (Panels › Machine › Bed › Here) and press Here.

Here asks the board pinned at the printer where its nozzle is (`M114`) and keeps that
as the screw (`PUT /bed/{site}/{printer}/where/{name}` with `{"here": true}`, or with
`{"x", "y"}` to keep a place typed). It is refused while the board is not connected,
and until the board has homed X and Y since it started. The choice moves on to the next
screw once one is kept. Fixes marks
each screw still the profile's *profile*, and says where the screws come from. The
shims are taken at the kept screws from then on.

The plate's two corners are kept the same way, with the nozzle over the plate's
front-left corner and then its back-right (`plate_front_left`, `plate_back_right`).
They give where the plate lies under the nozzle's 0, 0, and its width and depth, which
Fixes says and draws the bed by. With both kept, the rectangle between them is the
printer's print area. Every later slice for the printer takes it as OrcaSlicer's
`printable_area`, origin measured, and is arranged at the plate's middle and not at the
middle of the profile's figure (`apothecary/slicer/print_area.py`). Two corners kept
less than 50 mm apart, or the wrong way round, are no plate, and the profile's area
stays.

## Where the grid lies

Marlin prints a stored mesh without its positions. Its probe does say where each point
lies as it probes it, at `G29 V3`, which is how **Probe bed** probes. A reading so
probed keeps where its first and last points lie (its `area`). The plane is fitted
there and the Bed mesh layer is drawn there.

A reading without an `area` is a read of the stored mesh, or a probe kept before the
probe said its points. It is placed by the first of:

1. a profile's `measured.mesh_area`, the grid's first and last points with their source
2. the estimate the viewer draws the Bed mesh layer by: the volume less what the
   probe's offset puts out of reach, with Marlin's default inset inside that
   (`grid_area_estimate`, `meshBounds` in `static/machine_marks.js`)

The result names which it used. The relief drawn over the bed in the world takes the
same two in the same order, from the machine's frame, so a reading is drawn where its
shims are worked out. The estimate insets the probe's reach as well as the
bed's edge, where Marlin insets only the edge, so it can stand short of the probed
grid. On printer_1's first heated pair the placements Marlin's rules allow move a shim
by up to 0.2 mm.

## What shims cannot fix

What the plane leaves is the plate's own shape, a bow or a twist. A level bed's reading
spans at least that much. When it is over the profile's `measured.mesh_range_bound`,
the `stored-mesh` start piece stays refused however well the shims are cut
([the slicer](slicer.md)). The bow is then a mesh's to follow, `probe-each-print`, or
the plate's to replace.

## Commands

| | |
|---|---|
| `apothecary bed runs --site S --printer P` | The readings of the printer's pinned board, newest first: bed temperature, heated or cold, range and note |
| `apothecary bed shims --site S --printer P` | The shims, from the newest heated pair, or from `--reading ID` repeated; `--fitted LABEL=MM` for the shims in place; `--json-out` |
| `apothecary bed mount --site S --printer P` | What the shims fit, kept or the part's defaults; `--screw M3` or `M4`, `--hole MM`, `--outer MM` keep it for the printer |
| `apothecary bed compare --site S --printer P --before ID --after ID` | What each corner needs before and after, the range and the residual of each, and how far the mean moved |
| `apothecary slicer slice bed_shims -p thicknesses=... -p 'labels=...'` | The shims sliced for the printer, as `bed shims` prints it |
