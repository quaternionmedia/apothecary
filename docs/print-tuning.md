# Print tuning

A printer's parts come out a little off what was drawn, and a slicer setting can take
some of that back out. Print tuning is the loop that finds how much:

1. Print a piece made to be measured.
2. Read it with calipers. Apothecary says what the readings imply for which setting,
   and how sure that is.
3. Press **Take turn** to take the change into the printer's next slices. The Print
   window says what each slice took, with the turn or look it is from.
4. Print the next piece, which confirms the change or does not.
5. Set the piece against the one before it: `apothecary cabinet PART DRAWER --against`
   says what changed between the two, and what a difference cannot be put down to
   ([the cabinet](cabinet.md#a-piece-against-the-one-before-it)).

Every turn is kept. These modules hold it:

| Module | |
|---|---|
| `apothecary/print_tuning.py` | The maths, standard library only: the error model, the least squares and what it cannot separate, a reading's uncertainty, the step, the trend over turns |
| `apothecary/slicer/tuning.py` | `print/tuning/1`, a printer's turns for one filament and process: the settings each term moves, the document and its validator, where it is kept, and what the next slice takes |
| `parts/print_coupon` | The piece made to be measured, its measurement plan in its wrapper |
| `apothecary/print_faults.py` | What a piece shows that calipers do not: the faults seen on it, the settings that govern each, and the one change a look makes |
| `apothecary/slicer/filaments.py` | The filament loaded on a printer, chosen among the slicer's profiles that fit it: what its next slices, and so its tuning, are for |

[Walkthrough page 46](../walkthrough/46-a-printer-tuned-from-its-prints.md) tunes a
made-up printer from its coupon, in doctests.
[Page 50](../walkthrough/50-a-printer-tuned-from-what-it-shows.md) tunes it from what
its pieces show.

## The error model

A feature is one size a caliper reads:

- `outside`: across two outer faces
- `inside`: across a hole or a slot
- `height`: a top's height over the bed face
- `wall`: a single wall's thickness

Along X or Y a feature is read **at the base**, where the jaws take in the first layer,
or **above** it, on faces that begin above the first layers. At the base the jaws read
the widest of an outer face and the narrowest of a hole. A feature's error, the mean of
its readings less its nominal, is taken to be a sum of terms:

| Term | Unit | What it is | An outside size `N` | An inside size `N` | A height `H` |
|---|---|---|---|---|---|
| `scale_x`, `scale_y` | share | every size along that axis is off by this share | `+N` | `+N` | |
| `scale_z` | share | every height is off by this share | | | `+H` |
| `contour` | mm | how far each outer face stands out of where it was drawn | `+2` | | |
| `hole` | mm | how far each face of a hole stands into it | | `-2` | |
| `foot` | mm | how far the first layer spreads past the faces above it, each side | `+2` at the base | `-2` at the base | |
| `first` | mm | how much higher every top stands for a first layer printed thicker than sliced | | | `+1` |

A face's offset moves an outside and an inside size in opposite directions, and a scale
moves them in the same direction. Two sizes of one kind tell a scale from an offset by
their difference. The model is linear and its terms are independent. What a scale does
to an offset, a product of two small errors, is left out.

**Solving.** The terms the readings touch are solved by weighted least squares, each
reading weighted by its uncertainty and each column scaled to unit length. The normal
matrix is decomposed by Jacobi's rotations. A direction whose eigenvalue is under `1e-9`
of the largest is a combination of terms the readings read the same. The terms in it
are **not determined** and get no value. The answer names them and, for one direction,
says how they trade ("scale_z +0.10%, first -0.01 mm together move none of them"). A
cube's three sizes determine nothing: its X is a scale, its walls and its first layer
at once. A term outside every such direction is determined, whatever else is not.

**Assuming.** A term can be **assumed**, held at a stated value, and the rest are
solved round it. The turn records what was assumed, and a solved term's basis says so.
The older walls-only correction is the cube with `scale_x`, `scale_y` and `foot`
assumed none. Its walls are half the mean of X's and Y's errors.

A `wall` reading is not in the model. See [the flow](#the-flow).

## Measurement quality

A reading's uncertainty has three parts, which add in quadrature:

- **Resolution** `q` is a step of the caliper's display, a standard uncertainty of
  `q / sqrt(12)`. Repeats round the same way and do not shrink it.
- **Repeatability** is the figure stated or the spread of repeated readings, whichever
  is larger. It shrinks with repeats, as `s / sqrt(n)`.
- **A layer's quantization**, `h / sqrt(12)`, is carried by a height whose top falls
  between two of the slice's layers.

A single reading with no repeatability stated carries the resolution's alone, which
understates it, and the turn says so.

Each determined term's **standard error** is the larger of what the readings'
uncertainties give and what the residuals give. Where there are more readings than
terms, the residuals' mean square over their uncertainties (`chi2`) scales the error
when it is over 1. With no reading to spare no residual checks the model, and the turn
says so. A `chi2` over 4 with two or more readings to spare is said too, with the
reading furthest off: a feature misread, or an error the model leaves out.

A term within **two standard errors** of zero is within what the readings resolve, and
no change is proposed for it.

A reading further from its nominal than 5 % or 1 mm, whichever is more, is refused.

## The settings, and where they were read

The settings, their names and their directions are read from the OrcaSlicer release
apothecary pins, 2.4.2, as `apothecary slicer install` installs it. The keys and values
are those its bundled profiles write (`resources/profiles/**/*.json`). The words are
those the program's own option list gives (`orca-slicer`). printer_1's profiles are
Creality's Ender-3 0.4 nozzle machine, its 0.20 mm Standard process and Creality
Generic PLA.

| Term | Setting | Profile | Unit | OrcaSlicer's words | printer_1's chain sets | Relation | Limits | Applied |
|---|---|---|---|---|---|---|---|---|
| `contour` | `xy_contour_compensation` | process | mm | "Contours of objects will expand or contract in the XY plane by the configured value. Positive values make contours bigger" | `0` | take out: `used - term` | -0.5 to 0.5 | yes |
| `hole` | `xy_hole_compensation` | process | mm | "Holes in objects will expand or contract ... Positive values make holes bigger" | `0` | put back: `used + term` | -0.5 to 0.5 | yes |
| `foot` | `elefant_foot_compensation` | process | mm | "Shrinks the first layer on build plate to compensate for elephant foot effect." | `0.1` | put back: `used + term` | 0 to 0.5 | yes |
| `scale_x`, `scale_y` | `filament_shrink` | filament | % | "Enter the shrinkage percentage that the filament will get after cooling (94% if you measure 94mm instead of 100mm). The part will be scaled in XY to compensate." | nothing (OrcaSlicer's own) | percent: `used x (1 + term)` | 95 to 105 | yes, where X and Y agree |
| `scale_z` | `filament_shrinkage_compensation_z` | filament | % | the same, "scaled in Z" | nothing (OrcaSlicer's own) | percent: `used x (1 + term)` | 95 to 105 | yes, where it moves a top half a layer |
| `first` | `z_offset` | machine | mm | "This value will be added (or subtracted) from all the Z coordinates in the output G-code." | `0`, held by printer_1's profile | take out: `used - term` | | **no**: said |

- **The units** are what the bundled profiles write, read across all of them. The two
  compensations and the foot are plain millimetres: `xy_contour_compensation` from
  -0.05 to 0.02, `xy_hole_compensation` from 0 to 0.25, `elefant_foot_compensation`
  from 0 to 1. The two shrinkages are percentages in the filament's lists (`["100%"]`,
  `["99.5%"]`, and a few write the number alone), from 98.994 % to 100 % in XY and
  99 % to 100 % in Z. The relation for a percentage is the tooltip's own example: a
  part 94 mm for 100 at 100 % wants 94 %.
- **Taken, not established.** A compensation is taken to move each edge by its value,
  a polygon offset, so a size across moves by twice it. The tooltips say "by the
  configured value" and no more. The foot's value is taken to be per side too. That
  OrcaSlicer fills 100 % where a profile leaves a shrinkage out is not taken: a slice
  records what its G-code's configuration block says it used, and a turn steps from
  that. The bench settles each. After a step of known size, the next turn's term has
  moved by it, or by half or twice it.
- **The XY shrinkage is one value.** `scale_x` and `scale_y` are solved apart. Where
  they agree, their weighted mean moves the shrinkage. Where they differ by more than
  they resolve, their difference is an axis's steps per millimetre (`M92`), which
  nothing here changes, and no shrinkage is proposed.
- **A Z scale under a layer** moves no top. A change that moves the tallest top under
  half a layer is not proposed.
- **The first layer is said, not applied.** printer_1's profile holds `z_offset` at 0
  because the board applies the probe's offset when `G28` homes Z. The first-layer
  offset its slices take is the one kept in its Print window from one-layer squares
  ([the slicer](slicer.md#a-printers-first-layer-offset)).
  `initial_layer_print_height` is not the first layer's term. It sets how thick the
  first layer is sliced. A turn records it, because a height's quantization depends
  on it.
- **The limits are apothecary's** until the owner sets them. An offset stays within
  0.5 mm. A shrinkage stays within the 5 % a reading is refused past. The foot is
  never negative, since no bundled profile sets it below 0 and so none grows the first
  layer. A turn moves a setting a fifth of its reach at most, which is 0.1 mm or 1 %.

### The flow

A single wall's thickness says how wide its line was, and so how much plastic went into
it, but only through the slicer's model of a line's section and the width it chose.
printer_1's process detects thin walls (`detect_thin_wall` 1), so the slicer chooses
how a fin narrower than two lines is printed, and at what width. That choice is not
established here, and a slice does not record the width. So the coupon's fin is read,
its error is kept and said, and it moves nothing. No flow ratio is proposed. Two things
would establish it: the fin's printed width read from the kept G-code's width comments,
and the flow model read from OrcaSlicer's source at the pinned release.

## The step, and when the loop says stop

A turn proposes a change for each setting whose term it determines and resolves: half
of what would leave none of the term (**damping** 0.5), never more than the setting's
most a turn, never past its limits. A setting the slice did not say it used gets no
proposal. Nothing is applied until **Take turn**. **Undo turn** drops the last turn and
what it applied.

Over the turns kept, each setting's term is set against the turn before, when a change
for it was applied between:

| The term | The loop |
|---|---|
| within two standard errors of none | done: nothing to take out |
| smaller, the same sign | shrinking: the next step as this one |
| turned past none, still resolved | oscillating: the next step takes half the share (down to an eighth) |
| moved less than the readings resolve, though the step meant more | not responding: **stop**, the setting does not govern this error |
| larger, the same sign, past what the readings resolve | growing: **stop**, the relation does not hold for this printer |

A stop proposes nothing for that setting at that turn, and says why. An undone turn or
another piece comes next.

## The document

`print/tuning/1` is one document per printer, filament and process. It holds:

- the printer: its site, node and part
- what it applies to: the slicer, the filament profile and the process profile. A
  correction learnt with one material or process is not another's.
- every turn
- the settings the next slices take

A turn holds:

- the slice it measured: its file, its part, its parameters, and each tuned setting and
  layer height as the slice recorded it
- the instrument
- every reading, with its nominal and its uncertainty
- what was assumed
- the terms, with their errors and whether each was determined
- the solve's design matrix, rank and residuals
- each wall's error
- the change proposed for each setting and why
- the change applied

Every figure says what it rests on:

| Basis | Means | Its source |
|---|---|---|
| `measured` | a reading, a wall, or a value the slice recorded | its turn |
| `solved` | a term from its turn's readings | its turn, which must have a reading the term moves |
| `assumed` | a term held at a stated value | its turn |
| `computed` | a proposal, a change applied, a setting held | its turn; a held setting, the turn whose change set it last |

The validator refuses:

- a figure resting on a turn the document lacks
- a term solved from no reading that moves it
- a change its turn did not propose
- a held setting that is not the last change applied

`GET /slicer/tuning/schema` and `apothecary tuning schema` publish the schema.
`POST /slicer/tuning/validate` and `apothecary tuning validate` read a document back.

The document is kept in the state folder at
`corrections/<site>/<printer>/<filament>--<process>.json`, written whole under a lock.

A correction in the older shape, `corrections/<site>/<printer>.json`, is read once, at
the first slice or turn for that printer, into the document for the printer's one
filament and process. Each measurement becomes a turn whose readings are its X, Y and
Z, with the scales and the foot assumed none, and whose change is the one it applied.
The older file is then removed. A router's correction, beside it, keeps its own shape
([cam](cam.md#measured-by-hand-fed-back)).

## The piece made to be measured

`parts/print_coupon` ([its README](../parts/print_coupon/README.md)) is a
54 × 36 × 2 mm plate. On it stand block A (20 square, its top at 12) and block B (12,
its top at 8), with a square pocket in each (12 and 6). A square window (8) goes
through the plate, and a 0.45 mm fin stands on it. The plate's top labels them A, B, W,
F and X.

The wrapper declares the measurement plan (`measures`): sixteen features in the order
to read them, each with its jaws and the line they close along. A feature's nominal is
the distance between the faces it meets, and `apothecary parts verify print_coupon`
finds each on the render. The plan's design matrix determines every term with any one
feature left out. A part that names no plan is read by its box, which determines
nothing.

## Through the slicer and the page

A printer's next slice takes the settings its document holds for the filament and
process its profile names. Each is a value whose origin is `measured` and whose source
names the turn. `tuning.applied` gives them, and `service.slice_into` calls it before
the slicer's values are resolved.

Every slice records the plan of what it sliced and each tuned setting it used, from its
profiles or, where they leave one out, from the configuration block its G-code carries.

| Route | |
|---|---|
| `POST /slicer/slices/{file_id}/measured` | `{readings, resolution, repeatability, assume}`: the piece that slice made, read, kept as the next turn; nothing applied |
| `GET /slicer/tuning?site=&printer=` | The printer's documents, each with its settings' trends |
| `POST /slicer/tuning/apply`, `/undo` | `{site, printer, filament, process}`: Apply, Undo turn |
| `GET /slicer/tuning/schema`, `POST /slicer/tuning/validate` | The schema; a document read back |

In the page, tuning is in the part's **Feedback** window ([cabinet.md](cabinet.md)). A
piece's ring opens it with Part › View › Feedback, and so does a print's end, on the
piece it made. Under the piece chosen there:

- **measured** has a row for each feature the slice's plan names, or for its box. Type
  each reading into its field, with repeats a space apart.
- **Keep** files the reading in the piece's drawer, keeps the turn and says what it
  implies.
- **Take turn** and **Undo turn** act for the printer that made the piece and the
  filament and process it used. They are greyed with the reason the tuning document
  gives. The ring has both under Part › View › Feedback.
- The turns and each setting's trend are listed beneath.

*Print a part*'s last stage, Measure, stands there on the footpedal's cabinet and gives
this page's walkthrough to try. The Print window measures nothing.

## The filament loaded

A printer whose profile names the filament piece `choose`, as printer_1's does, slices
with the filament loaded on it. Choose the filament in the Print window's **filament**
row, or send `POST /slicer/filaments/loaded` `{site, printer, filament, note}`. The note
is free words for the spool.

The choices are read from the installed release (`GET /slicer/filaments?site=&printer=`).
They are OrcaSlicer's filament profiles of the printer's vendor that can be chosen and
whose `compatible_printers` names the printer's machine, or names none.

The loaded filament is kept in the state folder's `filaments/<site>/<printer>.json`
with every filament loaded before it. Until one is loaded the profile's own is taken. A
slice's `filament` setting says which filament it used, and from where. Each filament
has its own document, so loading a filament takes that filament's corrections and
looks.

## What a piece shows: looks

A **look** is a piece read by eye. It gives each fault seen on the piece a severity,
and says where the fault shows:

| Severity | Means |
|---|---|
| 0 | none |
| 1 | slight, seen up close |
| 2 | clear, at arm's length |
| 3 | bad, the piece is not usable |

Each fault has what it looks like and its **levers**: the OrcaSlicer settings that
govern it, in the order they are tried, each with the step that takes the fault out and
its limits. They are `print_faults.FAULTS` (`GET /slicer/faults`):

| Fault | Levers, in order | When none governs it |
|---|---|---|
| Stringing | `filament_retraction_length` +0.5 mm (the machine's `retraction_length` where the filament says nil); `nozzle_temperature` -5 °C; `travel_speed` +20 mm/s | dry the spool |
| First layer does not hold | `initial_layer_speed` -5 mm/s; `first_layer_flow_ratio` +0.05; `cool_plate_temp_initial_layer` +5 °C; `nozzle_temperature_initial_layer` +5 °C | the Z offset on the printer's screen, a clean bed |
| Corners lift | `cool_plate_temp` +5 °C; `brim_width` +3 mm; `close_fan_the_first_x_layers` +1 | a draught, a cold room |
| Too little plastic | `filament_flow_ratio` +0.02; `nozzle_temperature` +5 °C; `filament_max_volumetric_speed` -2 mm³/s | a clog, the extruder, the e-steps |
| Too much plastic | `filament_flow_ratio` -0.02; `nozzle_temperature` -5 °C | the e-steps, the filament's diameter |
| Overhangs sag | `nozzle_temperature` -5 °C; `slow_down_layer_time` +2 s | the fan and its duct, supports |
| Layers split | `nozzle_temperature` +5 °C; `fan_max_speed` -10 % | a draught, wet filament |
| Ripples beside corners | `outer_wall_speed` -10 mm/s | a loose belt or wheel |
| A layer shifted | `travel_speed` -30 mm/s | a belt, a pulley, a collision: not a slicer's |

The bed's keys are the cool plate's. The Ender 3's profiles name no bed type, and
OrcaSlicer's own is the cool plate (`curr_bed_type = Cool Plate` in the G-code's
configuration). A temperature stays inside the filament's own printable range
(`nozzle_temperature_range_low` .. `_high`) where the slice recorded it.

**The first layer's own settings come before the bed's.** A slower and a fuller first
layer act on the first layer alone. A warmer bed also lengthens the wait for it and
softens the layers above. Two of them are written with a second setting, since
OrcaSlicer needs it for the first to act (`tuning.WITH`): a first layer's flow is read
only with `set_other_flow_ratios` on, and a first layer's speed moves its walls alone,
so `initial_layer_infill_speed` is set to the same. Both were found by slicing a box
each way with OrcaSlicer 2.4.2.

**A print that stopped on its first layer is read for its first layer alone.** A look
filed on such a piece steps only a lever that acts on the first layer: its speed, its
flow, the bed's and the nozzle's first-layer temperatures. A fault whose levers act on
every layer, such as too little plastic, steps nothing there and says its levers are
left for a piece that got past the first layer.

**The nozzle's height comes before any of them.** Where the worst fault is a first
layer that does not hold and the slice took no first-layer offset kept for its printer,
the look changes no setting. It says to print `first_layer_square` and keep the offset
it shows in the Print window's first layer row, 0 where the height is right
([slicer.md](slicer.md)). A slice made after that is looked at with the levers open.

A look proposes **one** setting's change, for the worst fault it saw, with ties in the
table's order (`print_faults.next_step`):

- **A fault never stepped** gets its first lever that can move, one step.
- **A fault stepped, read on a piece sliced with that step.** If the fault is less than
  when it was stepped, the same lever steps again. If it is the same or worse, the
  lever is put back and the next one is stepped in the same look. A lever put back is
  not tried again for that fault.
- **A piece sliced before the last look's change was taken** gets no change at all.
- **Every lever put back or at its limit** gets nothing, and the look says what to look
  at instead.

Looks are kept in the same `print/tuning/1` document as the caliper turns, under
`looks`. Each holds the slice it read and the values that slice used, what was seen
(basis `seen`), the steps proposed and the changes applied. **Take turn** and **Undo
turn** take the newest turn or look. Each setting held is the last change any turn or
look applied, in the order they were kept. A look is read with any piece: a cube read
with calipers proposes nothing, but what it shows does.

**A look undone stays as tried.** Undo turn on a look whose change was taken keeps the
look in the history, marked undone (`undone`, when). What it applied is held no longer,
and the lever it stepped is ruled out for that fault, so the next look that sees the
fault steps the lever after it and does not try the same change again. A look that
changed nothing, and a caliper turn, are dropped by Undo. Take turn and Undo turn act
on the last entry that still stands.

| Route | |
|---|---|
| `POST /slicer/slices/{file_id}/seen` | `{seen, where, note}`: the piece that slice made, looked at, kept as the next look; nothing applied |
| `GET /slicer/faults` | The faults, their levers, the severities |
| `GET /slicer/filaments`, `POST /slicer/filaments/loaded` | The filament loaded and the choices; another loaded |

In the page, the Feedback window's **seen** row has a choice of none to bad for each
fault. The window's one **Keep** files the look in the piece's drawer, with the
readings and the note where they are typed. Part › View › Feedback › Measure on the ring
is that Keep. The history beneath lists turns and looks in the order they were kept,
and each fault seen over the looks. The Print window's **filament** row loads the
filament chosen. A note of the spool is the route's alone.

## The command line

```bash
uv run apothecary tuning plan print_coupon                 # what to read, and what it separates
uv run apothecary tuning turn FILE_ID --read a_x=20.08,20.1 --read a_pocket_x=11.86 --explain
uv run apothecary tuning turn FILE_ID --csv readings.csv   # columns feature, value: a row per reading
uv run apothecary tuning show --site garage --printer printer_1 --explain
uv run apothecary tuning apply --site garage --printer printer_1
uv run apothecary tuning history --site garage --printer printer_1
uv run apothecary tuning undo --site garage --printer printer_1
```

`--assume TERM=VALUE` holds a term. `--resolution` and `--repeatability` state the
instrument. Nothing here opens a port or slices: a turn names a slice already kept.

## What calipers cannot tell

| Read here | Not here |
|---|---|
| A scale per axis, the outer faces' and the holes' offsets, the first layer's spread and its height, each from sizes and tops | Flow, from a wall's thickness: see [the flow](#the-flow) |
| Whether a setting's change took the error out, over turns | Temperature, retraction, cooling, flow: judged by eye, as a look ([above](#what-a-piece-shows-looks)); pressure advance, by nothing here |
| An axis's steps per millimetre, as X and Y disagreeing | Which of steps per millimetre and the material's shrinkage a common scale is |
| | A round hole's polygon facets, a seam's bump, a corner's bulge: the coupon is square to keep them out of its readings |

## At the bench

What only a bench can say, in order:

1. **The first coupon, unchanged.** Slice `print_coupon` for printer_1 with nothing
   applied, print it, read every feature twice or more, and keep the turn. Its terms
   and their errors are the first figures of this printer and filament. If `chi2` is
   over a few, read again before anything is applied.
2. **One step.** Apply, slice the coupon again, print it, read it, keep the turn. Each
   applied term should have moved by about the step. A move of half or twice the step
   says the compensations are not per side, or the foot is not, and the relation is
   corrected before another step.
3. **The second step, or stop.** Print a third coupon. Shrinking terms go on. A term
   that did not respond says its setting does not govern it on this printer, and is
   left.

The owner decides which material is tuned first, the limits of each setting, whether a
correction learnt with one material applies to another, and whether the router's tool
allowance joins this document.
